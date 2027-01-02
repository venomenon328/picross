"""One current production job. No manufacturing archive is read or written."""
from contextlib import nullcontext
from copy import deepcopy
from itertools import combinations
from pathlib import Path
import os
import re
import tempfile

from . import authoring_package as ap, catalog_io as io, current_content as content
from .contract import exact_keys, canonical_bytes, digest, Budget, integer

FORMAT = 'picross-authoring-current-v1'
from . import authoring_info as notes
from . import finding_decisions as findings, raster_inputs, raster_parameters, work_assets, current_qualification as qualification
PUBLISHED_FORMATS = (work_assets.FORMAT, findings.PUBLISHED, findings.PUBLISHED_V4, findings.PUBLISHED_V5)
FORMATS = (FORMAT, work_assets.FORMAT, *findings.FORMATS)
REQUEST = 'picross-authoring-current-request-v1'
OFFER_FLOW = 'pw-raster/v2'
NEW_RASTER_FLOW = OFFER_FLOW
CROP_DIAGNOSIS = 'picross-raster-crop-diagnosis-v1'
CROP_REFS = ('before', 'preview', 'protection')
LIMIT = 1024 * 1024
DATA_LIMIT = 512 * LIMIT
JOURNAL_LIMIT = 20 * LIMIT
INDEX = 'content/authoring/index.json'
FIELDS = set('format puzzle_id revision source_commit operation target title category_id state brief parameters assets rasters selected decisions budgets blockers test_only integration'.split())
PHASES = ('brief_ready', 'reveal_review', 'motif_review', 'motif_approved', 'raster_review',
          'raster_ready', 'background_review', 'content_ready', 'editorially_approved', 'registered')
SCOPES = ('reveal', 'motif', 'raster', 'background', 'final', 'integration', 'budget')
CRITERIA = findings.CRITERIA
OPTION = findings.OPTION


def encoded(value):
    return canonical_bytes(value) + b'\n'


def path(identifier):
    ap.require(isinstance(identifier,str) and ap.ID.fullmatch(identifier), 'Invalid job identity')
    return 'content/authoring/' + identifier + '/current/record.json'


def own(identifier, name):
    return name.startswith('content/authoring/' + identifier + '/')


def text(value, label, maximum=4096):
    ap.string(value, label, maximum)
    ap.require('\0' not in value, 'NUL in '+label)
    return value


def human(value):
    for key in ('actor','statement'):
        text(value[key], key)
    ap.timestamp(value['timestamp_utc'])


def identifier(value):
    ap.require(isinstance(value,str) and OPTION.fullmatch(value) and value not in ('none','standard'), 'Invalid candidate ID')


def identity(item):
    return {'id':item['id'], 'sha256':item['file']['sha256'], 'bytes':item['file']['bytes']}


def binding(job, scope):
    """Content identity excludes paths, labels, publication bytes and other history."""
    if job.get('raster_flow') == OFFER_FLOW:
        from . import raster_offers
        return raster_offers.decision_binding(job, scope)
    assets = {a['id']:a for a in job['assets']}
    rasters = {a['id']:a for a in job['rasters']}
    selected = job['selected']
    def image(role):
        chosen = selected[role]
        return chosen if chosen in (None,'none','standard') else identity(assets[chosen])
    reveal = image('reveal')
    motif = {'reveal':reveal,'motif':image('motif'),'parameters':job['parameters']['approved']}
    protection = next((d['crop_protection'] for d in job['decisions']
                       if d['scope'] == 'motif' and 'crop_protection' in d), None)
    if protection is not None:
        motif['crop_protection'] = protection
    def raster_content(r):
        return {'id':r['id'],'definition':{k:r['definition'][k] for k in ('sha256','bytes')},
                'difficulty':None if r['difficulty'] is None else {k:r['difficulty'][k] for k in ('sha256','bytes')}}
    chosen = selected['raster']
    raster = {'motif':motif,'raster':None if chosen is None else
              raster_content(rasters[chosen]),
              'offers':[raster_content(r) for r in job['rasters']] if chosen is None else []}
    if job['operation']=='background':
        raster={'target':{k:{f:job['target'][k][f] for f in ('sha256','bytes')} for k in ('definition','reveal')}}
    background = {'raster':raster,'background':image('background')}
    if job['format'] in findings.FORMATS and selected['background'] in assets:
        background['profile'] = assets[selected['background']]['profile']
    chosen_reviews={a['id']:{k:{f:v[f] for f in ('result','accepted','reason')} for k,v in a['review'].items()}
                    for a in job['assets'] if a['id'] in selected.values()}
    chosen_reviews.update({r['id']:{k:{f:v[f] for f in ('result','accepted','reason')} for k,v in r['review'].items()}
                           for r in job['rasters'] if r['id']==selected['raster']})
    final={'selection':background,'metadata':{k:job[k] for k in ('title','category_id','brief')},
           'rights':{a['id']:a['rights'] for a in job['assets'] if a['id'] in selected.values()},'judgments':chosen_reviews,
           'exceptions':[{**{k:v for k,v in e.items() if k!='evidence'},
                          'evidence':{k:e['evidence'][k] for k in ('sha256','bytes')}}
                         for r in job['rasters'] if r['id']==selected['raster'] for e in r['exceptions']]}
    if job['format'] in findings.FORMATS:
        if selected['background'] in assets:
            render = assets[selected['background']]['prepared']
            final['prepared'] = render and render['file']['sha256']
        final['instructions'] = {k: v for k, v in job['instructions'].items() if k in selected.values()}
        final['findings'] = [r for r in job['findings'] if r['target'] in (*selected.values(), findings.COMBINATION)]
    if 'info' in job:
        final['info'] = job['info']
    if scope == 'budget':
        return digest(job['budgets']['limits'])
    values = {'reveal':reveal,'motif':motif,'raster':raster,'background':background,
              'final':final,'integration':final}
    ap.require(scope in values, 'Unknown decision scope')
    return digest(values[scope])


def references(job, *, include_diagnostics=True):
    refs = [a['file'] for a in job['assets']]
    refs.extend(a['prepared']['file'] for a in job['assets'] if a.get('prepared') is not None)
    if job['target'] is not None: refs.extend(job['target'][k] for k in ('definition','reveal'))
    for raster in job['rasters']:
        refs.extend(raster[k] for k in ('definition','proof','difficulty','preview') if raster[k] is not None)
        if job.get('raster_flow') == OFFER_FLOW:
            refs.extend(ref for ref in raster.get('basis_proofs', []) if ref is not None)
        refs.extend(e['evidence'] for e in raster['exceptions']
                    if include_diagnostics or 'candidate_id' not in e)
        if include_diagnostics and 'crop_diagnosis' in raster:
            refs.extend(raster['crop_diagnosis'][key] for key in CROP_REFS)
    return refs


def check_crop_protection(protection):
    ap.require(isinstance(protection, dict) and 0 < len(protection) <= 20,
               'Invalid motif crop protection bindings')
    for before_sha, mask_sha in protection.items():
        ap.sha(before_sha); ap.sha(mask_sha)


class OfferCapacityError(ap.InvalidInput):
    """A synthetic result exceeds a hard size bound before journal installation."""


def _capacity(fits, message, offers):
    if offers and not fits:
        raise OfferCapacityError(message)
    ap.require(fits, message)


def validate(job, *, synthetic=False, offer_reader=False, offer_intake=False, offer_writer=False):
    offers = job.get('raster_flow') == OFFER_FLOW
    if offers:
        fixture = (synthetic is True and job.get('test_only') is True
                   and job.get('format') in (findings.LOCAL, findings.PUBLISHED, *findings.V5))
        regular = (offer_reader is True and synthetic is False and job.get('test_only') is False
                   and job.get('format') in findings.V5 and 'qualification' in job)
        intake = (offer_intake is True and synthetic is False and job.get('test_only') is False
                  and job.get('format') == findings.LOCAL_V5 and job.get('state') == 'reveal_review'
                  and job.get('selected', {}).get('reveal') is None and not job.get('integration'))
        writing = (offer_writer is True and NEW_RASTER_FLOW == OFFER_FLOW and synthetic is False
                   and job.get('test_only') is False and job.get('format') == findings.LOCAL_V5)
        ap.require(job.get('operation') == 'production' and (fixture or regular or intake or writing),
                   'Raster offers require a qualified v5 reader or the synthetic v3 or v5 reader')
    structured = job.get('format') in findings.FORMATS
    published = job.get('format') in PUBLISHED_FORMATS
    qualified = structured and job['operation'] == 'production' and 'qualification' in job
    exact_keys(job, FIELDS | ({'info'} if job['format'] in findings.V5 or
                             structured and job['operation'] == 'production' and 'info' in job
                             and not work_assets.work_refs.EXTERNAL_NEW_JOBS else set()) | ({'findings', 'instructions'} if structured else set()) | ({'work_release'} if published else set())
               | ({'asset_origin'} if job['format'] in (findings.LOCAL_V4, findings.LOCAL_V5) else set())
               | ({'qualification'} if qualified else set()) | ({'offer'} if offers else set())
               | ({'raster_flow'} if structured and job.get('operation') == 'production' and 'raster_flow' in job else set()))
    ap.require(offers or job.get('raster_flow', raster_inputs.FLOW) == raster_inputs.FLOW, 'Unknown raster flow')
    origin = None
    if job['format'] in findings.V4:
        origin = work_assets.work_refs.external_assets()
        field = 'work_release' if published else 'asset_origin'
        exact_keys(job[field], set(origin.binding()) | ({'id'} if published else set()))
        work_assets.work_refs.asset_role(job[field])
    if qualified:
        qualification.validate(job['qualification'])
    if published:
        release = job['work_release']
        if origin is None:
            exact_keys(release, {'id', 'anchor'})
        ap.require(type(release['id']) is int and 0 < release['id'] < 2**63 and
                   isinstance(release['anchor'],str) and re.fullmatch('[0-9a-f]{40}',release['anchor']),
                   'Invalid work release binding')
    ap.require(job['format'] in FORMATS and job['revision'] == 'current', 'Current job format required; legacy originals are not migrated')
    path(job['puzzle_id'])
    ap.require(job['operation'] in ('production','background'), 'Unknown current operation')
    ap.require(job['format'] not in findings.V5 or job['operation'] == 'production', 'Unexpected editorial scope')
    if job['operation']=='background':
        exact_keys(job['target'], {'definition','reveal','mode'})
        ap.require(job['target']['mode'] in ('mono','color') and not job['rasters'] and
                   job['state'] in ('background_review','content_ready','editorially_approved','registered'), 'Invalid background job')
    else: ap.require(job['target'] is None, 'Unexpected active target')
    ap.require(isinstance(job['source_commit'],str) and re.fullmatch('[0-9a-f]{40}',job['source_commit']), 'Full current source commit required')
    text(job['title'],'title',128); text(job['brief'],'brief',16384)
    ap.require(job['category_id'] is None or isinstance(job['category_id'],str) and
               re.fullmatch('[a-z0-9][a-z0-9-]{0,63}',job['category_id']), 'Invalid category')
    ap.require(job['state'] in PHASES and type(job['test_only']) is bool, 'Invalid current state/scope')
    exact_keys(job['budgets'], {'limits','used'})
    for counters in job['budgets'].values():
        exact_keys(counters, {'raster_candidates','repair_rounds','image_corrections'})
        for count in counters.values(): integer(count,0,1000000,'current budget counter')
    ap.require(all(job['budgets']['used'][k]<=v for k,v in job['budgets']['limits'].items()), 'Current operation budget exceeded')
    findings.validate_parameters(job['parameters'])
    raster_limit = job['budgets']['limits']['raster_candidates'] if offers else 20
    for key, maximum in (('assets',100),('rasters',raster_limit),('decisions',8),('blockers',64)):
        ap.require(isinstance(job[key],list) and len(job[key])<=maximum, 'Too many '+key)
    for blocker in job['blockers']:
        if structured:
            exact_keys(blocker, {'scope', 'message'})
            ap.require(blocker['scope'] in ('source', 'transport', 'job'), 'Candidate issues belong on the candidate')
            blocker = blocker['message']
        text(blocker, 'blocker')
    ids=set()
    for asset in job['assets']:
        exact_keys(asset, {'id','role','label','file','rights','review'}
                   | ({'template'} if offers and asset.get('role') == 'motif' else set()) | ({'profile', 'prepared'} if structured and asset.get('role')=='background' else set()))
        if structured and asset['role']=='background':
            from .background_contract import PROFILES
            ap.require(asset['profile'] in PROFILES, 'Invalid background profile')
            prepared = asset['prepared']
            if prepared is not None:
                exact_keys(prepared, {'original_sha256', 'profile', 'file'} | ({'inspection'} & prepared.keys()))
                ap.require(prepared['original_sha256'] == asset['file']['sha256'] and prepared['profile'] == asset['profile'], 'Stale prepared background')
                if prepared.get('inspection') is not None:
                    inspected = prepared['inspection']
                    exact_keys(inspected, {'sha256', 'review'} | ({'original_review'} & inspected.keys()))
                    judgments = inspected['review']
                    findings.check_summaries(judgments, CRITERIA['background'])
                    original = inspected.get('original_review', asset['review'])
                    findings.check_summaries(original, CRITERIA['background'])
                    order = ('erfüllt', 'Warnung', 'nicht erfüllt', 'nicht geprüft')
                    ap.require(set(original) == set(judgments) == set(asset['review']) == CRITERIA['background']
                               and all(max((original[k]['result'], judgments[k]['result']), key=order.index)
                                       == asset['review'][k]['result'] for k in judgments),
                               'Background summary differs from its two assessments')
                    ap.require(inspected['sha256'] == prepared['file']['sha256'] and set(judgments) == CRITERIA['background']
                               and all(v['timestamp_utc'] and v['result'] != 'nicht geprüft' for v in judgments.values()),
                               'Stale or incomplete prepared background assessment')
        identifier(asset['id']); text(asset['label'],'label',512)
        ap.require(asset['id']!='active-raster', 'Reserved active preview identity')
        ap.require(asset['id'] not in ids and asset['role'] in ('reveal','motif','background','input'), 'Invalid/duplicate image')
        ids.add(asset['id'])
        if asset['rights'] is not None:
            from .reveal_source import provenance
            provenance(asset['rights'])
        review(asset['review'], CRITERIA.get(asset['role'],set()), ready=False)
    raster_ids=set()
    for raster in job['rasters']:
        optional = {'crop_diagnosis'} if structured and 'crop_diagnosis' in raster else set()
        repair_result = {'last_repair'} & raster.keys()
        if offers:
            optional |= {'screening_revision'} | ({'profile_check', 'basis_proofs', 'inspection'} & raster.keys())
        exact_keys(raster, {'id','label','definition','proof','difficulty','preview','review','exceptions'} | optional | repair_result
                   | ({'origin', 'screening', 'correction_basis'} & raster.keys()))
        ap.require('origin' in raster or not raster_inputs.active(job), 'Activated raster flow requires a bound origin')
        ap.require(not ({'screening', 'correction_basis'} & raster.keys()) or 'origin' in raster, 'Screening or basis requires a bound origin')
        if repair_result:
            last = exact_keys(raster['last_repair'], {'plan', 'definition_sha256', 'outcome', 'reason', 'candidates', 'proposals'})
            ap.sha(last['plan'])
            ap.require(last['definition_sha256'] == raster['definition']['sha256'] and
                       last['outcome'] in ('found', 'budget_exhausted', 'aborted'), 'Stale repair summary')
            integer(last['candidates'], 0, 128, 'repair evaluations')
            integer(last['proposals'], 0, 1024, 'repair proposals')
            if last['reason'] is not None:
                text(last['reason'], 'repair end reason')
        if 'crop_diagnosis' in optional:
            crop = raster['crop_diagnosis']
            exact_keys(crop, {'format', 'parameters_sha256', 'rectangle', *CROP_REFS} | ({'edits'} & crop.keys()))
            ap.require(crop['format'] == CROP_DIAGNOSIS and PHASES.index(job['state']) >= 4,
                       'Invalid current crop diagnosis format or phase')
            ap.sha(crop['parameters_sha256'])
        identifier(raster['id']); text(raster['label'],'raster label',512)
        ap.require(raster['id'] not in raster_ids and raster['id'] not in ids, 'Duplicate raster ID')
        raster_ids.add(raster['id'])
        review(raster['review'],CRITERIA['raster'],ready=False)
        ap.require(isinstance(raster['exceptions'],list) and len(raster['exceptions'])<=29, 'Invalid exceptions')
        for exception in raster['exceptions']:
            fields = {'definition_sha256'} if structured else set()
            if structured and (offers or exception.get('criterion') == 'frame') and ('candidate_id' in exception or 'revision' in exception):
                fields |= {'candidate_id', 'revision'}
            exact_keys(exception, {'criterion','actor','timestamp_utc','statement','evidence'} | fields)
            if 'candidate_id' in exception:
                ap.sha(exception['definition_sha256'])
                identifier(exception['candidate_id'])
                integer(exception['revision'], 1, 1000000, 'frame exception revision')
            elif structured:
                ap.require(exception['definition_sha256'] == raster['definition']['sha256'], 'Stale technical exception')
            text(exception['criterion'],'criterion'); human(exception)
    exact_keys(job['selected'], {'reveal','motif','raster','background'})
    for role, selected in job['selected'].items():
        if selected is None: continue
        ap.require(isinstance(selected,str), 'Invalid selected identity')
        if role == 'raster':
            ap.require(selected in raster_ids, 'Selected raster missing')
        elif role == 'background' and selected in ('none','standard'): continue
        else:
            ap.require(any(a['id']==selected and a['role']==role for a in job['assets']), 'Selected image missing or swapped')
    if structured:
        findings.validate(job, CRITERIA)
    if offers:
        from . import raster_offers
        raster_offers.validate_record(job)
    seen=set()
    for decision in job['decisions']:
        scope = decision.get('scope')
        extra = {'crop_protection'} if structured and scope == 'motif' and 'crop_protection' in decision else set()
        exact_keys(decision, {'scope','binding','actor','timestamp_utc','statement'} | extra)
        if extra:
            check_crop_protection(decision['crop_protection'])
        ap.require(scope in SCOPES and scope not in seen, 'Invalid/duplicate decision scope')
        seen.add(scope); human(decision)
        ap.require(decision['binding']==binding(job,scope), 'Stale decision: '+scope)
    if offers and raster_limit > raster_inputs.LIMITS['raster_candidates']:
        ap.require('budget' in seen, 'Budget increase needs actual authorization')
    for role,selected in job['selected'].items():
        if selected is None or job['operation']=='background' and role=='reveal':continue
        ap.require(role in seen, 'Actual '+role+' choice required before selection')
    if not offers and any('origin' in r for r in job['rasters']):
        raster_inputs.validate_origins(job)
    if 'info' in job:
        notes.validate(job)
    all_refs={}
    for ref in references(job):
        if published and own(job['puzzle_id'], ref['file']):
            work_assets.validate(ref, job['puzzle_id'], 64*LIMIT, origin=origin)
            ap.require(ref['asset']['release_id'] == release['id'], 'Foreign release identity')
        else:
            content.reference(ref,limit=64*LIMIT)
        ap.require(own(job['puzzle_id'],ref['file']) or ref['file'].startswith(('game/art/content/','game/art/backgrounds/','game/data/content/')),
                   'Foreign production source')
        ap.require(all_refs.setdefault(ref['file'],ref)==ref, 'Conflicting file bindings')
    for raster in job['rasters']:
        if 'crop_diagnosis' in raster:
            ap.require(all(own(job['puzzle_id'], raster['crop_diagnosis'][key]['file']) for key in CROP_REFS) and
                       raster['crop_diagnosis']['preview']['file'].endswith('.png') and raster['preview']['file'].endswith('.png'),
                       'Crop comparison must use current own originals')
    from .authoring_build_contract import names
    names(list(all_refs))
    _capacity(len(all_refs) <= 2048 and sum(r['bytes'] for r in all_refs.values()) <= DATA_LIMIT,
              'Current data exceeds resources', offers)
    _capacity(len(encoded(job)) <= LIMIT, 'Current metadata exceeds 1 MiB', offers)
    if job['integration'] is not None:
        exact_keys(job['integration'], {'commit','result'})
        ap.require(isinstance(job['integration']['commit'],str) and re.fullmatch('[0-9a-f]{40}',job['integration']['commit']), 'Invalid registration commit')
        ap.require(job['state']=='registered', 'Unexpected completion')
    return job


def review(value, criteria, *, ready, decisions=()):
    findings.check_summaries(value, criteria)
    if not ready:
        return
    ap.require(set(value)==criteria, 'Missing current visual judgments')
    recorded = decisions.values() if isinstance(decisions, dict) else decisions
    for criterion, finding in value.items():
        accepted=any(criterion in d['statement'] for d in recorded if d.get('scope') in ('background','final','motif','raster'))
        ap.require(finding['result']!='nicht geprüft', 'Visual criterion not checked: '+criterion)
        ap.require(finding['result']=='erfüllt' or criterion not in ('H-07','Q-HG01') and finding['accepted'] and accepted,
                   'Actual editorial acceptance required: '+criterion)


class Checked:
    """Fresh current files only. UI can omit proof execution but never byte checks."""
    def __init__(self, job, read, *, technical=True, synthetic=False, offer_reader=False, offer_intake=False, offer_writer=False):
        self.job = validate(deepcopy(job), synthetic=synthetic, offer_reader=offer_reader,
                            offer_intake=offer_intake, offer_writer=offer_writer)
        self.read=read; self.raw={}; self.rasters={}; self.releases={}
        if job.get('raster_flow') == OFFER_FLOW:
            ap.require(technical and job['format'] in (findings.LOCAL, findings.LOCAL_V5), 'Hydrate synthetic originals first')
        self.legacy_previews = set()
        self.candidates = {}
        self.facts = {}
        self.image_sizes = {}
        structured = self.job['format'] in findings.FORMATS
        j=self.job; phase=PHASES.index(j['state']); selected=j['selected']
        decisions={d['scope']:d for d in j['decisions']}
        for ref in references(j, include_diagnostics=False):
            self.bound(ref, 64*LIMIT)
        if phase>=2 and j['operation']=='production':
            ap.require(selected['reveal'] is not None and 'reveal' in decisions, 'Actual reveal approval required')
            ap.require(j.get('raster_flow') == OFFER_FLOW or any(a['role']=='motif' for a in j['assets']), 'Current motif required')
        if phase>=3 and j['operation']=='production' and j.get('raster_flow') != OFFER_FLOW:
            ap.require(selected['motif'] is not None and j['parameters']['approved'] and 'motif' in decisions,
                       'Actual motif and parameter approval required')
        for asset in j['assets']:
            raw=self.bound(asset['file'],32*LIMIT)
            ready=(asset['id'] in (selected['reveal'],selected['motif']) and phase>=5 and j['operation']=='production' or
                   asset['role']=='background' and phase>=7 and asset['id']==selected['background'])
            active_reveal = j['operation'] == 'background' and asset['id'] == selected['reveal']
            if structured and asset['role'] != 'input' and not active_reveal:
                binding = qualification.key(j, asset, asset['role'], [asset['file'], asset.get('profile')])
                fact = qualification.lookup(binding) or image_facts(j, asset, raw)
                self.save_fact(binding, fact)
                self.image_sizes[asset['id']] = (fact['width'], fact['height'])
                missing = list(fact['missing'])
                if asset['role'] == 'reveal' and fact['mime'] == 'image/png':
                    from io import BytesIO
                    from PIL import Image
                    # The shape fact in older records predates the alpha check.
                    # Inspect the verified original even when that fact was reused.
                    with Image.open(BytesIO(raw)) as original:
                        low, high = original.convert('RGBA').getchannel('A').getextrema()
                    opaque_allowed = 'Bildgrund: ausdrücklich deckend' in j['brief'].splitlines()
                    if high == 0 or low != 0 and not opaque_allowed:
                        missing.append('Geforderte freie oder sichtbare Motivbereiche fehlen')
                if not asset['rights']:
                    missing.append('Nutzungsrechte fehlen')
                if asset['role'] == 'motif' and not (j['parameters']['proposed'] or j['parameters']['approved']):
                    missing.append('Parametervorschlag für die Motivwahl fehlt')
                if asset['role'] == 'background':
                    prepared = asset['prepared']
                    if not prepared:
                        missing.append('Prepared background required in step 4')
                    else:
                        file = prepared['file']
                        key = qualification.key(j, asset, 'prepared', [asset['file'], file, asset['profile']])
                        output = qualification.lookup(key) or prepared_facts(j, asset, raw, self.bound(file, 32*LIMIT))
                        self.save_fact(key, output)
                        if not prepared.get('inspection') and ('inspection' in prepared or selected['background'] != asset['id']):
                            missing.append('Sichtung der fertigen PNG-Datei fehlt')
                pending_background = (asset['role'] == 'background' and phase in (6, 7) and missing in
                                      (['Prepared background required in step 4'], ['Sichtung der fertigen PNG-Datei fehlt']))
                self.candidate(asset, missing, required=asset['id'] in selected.values() and not pending_background)
            elif structured and j['operation'] == 'production' and asset['role'] == 'input':
                binding = qualification.key(j, asset, 'input', asset['file'])
                if not qualification.lookup(binding):
                    image_info(raw, asset['file']['file'], j)
                    qualification.remember(binding, True)
            else:
                image_info(raw, asset['file']['file'], j)
                if ready:
                    ap.require(asset['rights'] is not None, 'Current image rights unresolved')
                    review(asset['review'],CRITERIA[asset['role']],ready=True,decisions=decisions)
        for raster in j['rasters']:
            ready = phase>=5 and (not structured or selected['raster']==raster['id'])
            if structured and j['operation'] == 'production':
                self.current_raster(raster, technical, ready)
            else:
                self.raster(raster, technical=technical, ready=ready)
        if j.get('raster_flow') == OFFER_FLOW:
            from . import raster_offers
            self.offer_result = raster_offers.checked_offer(self)
        elif any('origin' in r for r in j['rasters']):
            raster_inputs.check_results(self)
        if phase>=5 and j['operation']=='production': ap.require(j['rasters'], 'Qualified raster offer required')
        if structured and phase == 5:
            ap.require(any(self.offerable(r['id']) for r in j['rasters']), 'At least one qualified raster required')
        if structured and phase >= 8:
            ap.require(all(findings.effective(r) for r in j['findings'] if r['target'] == findings.COMBINATION),
                       'Open final combination finding')
        if phase>=6 and j['operation']=='production':
            ap.require(selected['raster'] is not None and 'raster' in decisions, 'Actual qualified raster choice required')
        if j['operation']=='background':
            from . import catalog_rating
            from . import puzzle_record, categories
            key = j['puzzle_id']
            cats = categories.validate(io.json_bytes(read(categories.PATH,categories.MAX_BYTES),categories.MAX_BYTES))
            target = puzzle_record.load(None,key,category_catalog=cats,read=read)
            runtime = io.json_bytes(read(content.RUNTIME,content.RUNTIME_LIMIT),content.RUNTIME_LIMIT)
            row = next((r for r in runtime["entries"] if r["id"] == key),None)
            ap.require(row == puzzle_record.runtime_row(target) and target["mode"] == j["target"]["mode"] and
                       target["definition"] == j["target"]["definition"] and
                       target["reveal"]["asset"] == j["target"]["reveal"],
                       "Background target differs from registered record")
            definition,_,_,_=catalog_rating.definition(self.bound(j['target']['definition'],2*LIMIT))
            ap.require(definition['id']==j['puzzle_id'], 'Background target differs')
            ap.require(selected['reveal'] is not None and next(a for a in j['assets'] if a['id']==selected['reveal'])['file']==j['target']['reveal'], 'Active reveal reference differs')
        if phase>=7:
            ap.require(selected['background'] is not None and 'background' in decisions, 'Actual background choice or none/standard required')
            if not structured and selected['background'] not in ('none','standard'):
                from .catalog_publication import _validate_background_image
                asset=next(a for a in j['assets'] if a['id']==selected['background'])
                with tempfile.TemporaryDirectory(prefix='current-image-') as temp:
                    p=Path(temp)/'background.png'; p.write_bytes(self.bound(asset['file'],32*LIMIT))
                    _validate_background_image(p)
        if phase>=8:
            ap.require('final' in decisions and 'integration' in decisions and not j['blockers'], 'Actual final content/integration decisions required')
        if phase==9:
            ap.require(j['integration'] is not None, 'Registration result missing')
            self.matches(j['integration']['result'])

    def qualified(self, target):
        card = self.candidates[target]
        return not card['missing'] and all(findings.effective(row) for row in card['findings'])

    def choosable(self, target):
        """#1105: a raster the owner may choose before its editorial judgments exist.

        Only a technically complete raster with an independently certified proof
        qualifies; its judgments follow for exactly the chosen one before select.
        """
        if self.job.get('raster_flow') == OFFER_FLOW:
            return (self.offer_result['ready'] and target in self.job['offer']['shortlist']
                    and target in self.offer_result['eligible'])
        row = next((r for r in self.job['rasters'] if r['id'] == target), None)
        if row is not None and 'origin' in row and not (raster_inputs.active(self.job)
                                                       and raster_inputs.screening_state(self.job, row) == 'Geeignet'):
            return False
        return self._before_detail(target)

    def _before_detail(self, target):
        if self.qualified(target):
            return True
        card = self.candidates[target]
        certified = self.rasters.get(target, {}).get('diagnostics', {}).get('qualification', {}).get('certified') is True
        return (certified and not card['technical'] and
                all(findings.effective(r) or findings.eligible(r) for r in card['findings']))

    def offerable(self, target):
        if self.job.get('raster_flow') == OFFER_FLOW:
            return False
        card = self.candidates[target]
        return not card['missing'] and all(findings.effective(r) or findings.eligible(r) for r in card['findings'])

    def save_fact(self, key, fact):
        self.facts[key] = fact
        qualification.remember(key, fact)

    def current_raster(self, raster, technical, ready):
        job = self.job
        key = qualification.raster_key(job, raster)
        fact = qualification.lookup(key)
        if fact is None:
            fact = self.raster(raster, technical=technical, ready=ready)
            if technical:
                self.save_fact(key, fact)
                qualification.remember_raster_parts(raster, fact)
                if not fact['missing']:
                    qualification.bind_delivery(raster['definition']['sha256'], self.rasters[raster['id']]['difficulty'])
            return
        for ref in (raster.get('crop_diagnosis') or {}).values():
            if isinstance(ref, dict) and 'file' in ref:
                self.bound(ref, 64*LIMIT)
        for exception in raster['exceptions']:
            self.bound(exception['evidence'], 65536)
        definition = io.json_bytes(self.bound(raster['definition'], 2*LIMIT), 2*LIMIT)
        difficulty = (io.json_bytes(self.bound(raster['difficulty'], 8*LIMIT), 8*LIMIT,
                                    integer_digits=io.RATING_INTEGER_DIGITS) if raster['difficulty'] else None)
        self.rasters[raster['id']] = {'definition': definition, 'difficulty': difficulty,
                                      'mode': fact['mode'], 'diagnostics': deepcopy(fact['diagnostics'])}
        if fact['legacy_preview']:
            self.legacy_previews.add(raster['id'])
        if ready:
            ap.require(fact['diagnostics']['qualification']['parameter_match'],
                       'Raster requires one complete approved parameter option and an unambiguous explicit mode')
            ap.require(raster['proof'] and raster['difficulty'], 'Qualified raster needs proof and difficulty')
        self.candidate(raster, list(fact['missing']), required=ready or job['selected']['raster'] == raster['id'])
        if not fact['missing']:
            qualification.bind_delivery(raster['definition']['sha256'], difficulty)
        self.save_fact(key, fact)

    def candidate(self, item, missing, *, required):
        role = item.get('role', 'raster')
        rows = [r for r in self.job['findings'] if r['target'] == item['id']]
        technical = list(missing)
        if 'correction_basis' in item:
            missing.append('Historische Korrekturgrundlage, kein Angebot')
            technical.append('Historische Korrekturgrundlage, kein Angebot')
        if 'origin' in item:
            if raster_inputs.active(self.job) or self.job.get('raster_flow') == OFFER_FLOW:
                missing.extend(raster_inputs.screening_missing(self.job, item))
            else:
                missing.append('Interner Rasterentwurf ohne Sichtung')
        for key in sorted(CRITERIA[role]):
            if item['review'].get(key, {}).get('result', 'nicht geprüft') == 'nicht geprüft':
                missing.append('Prüfung fehlt: ' + key)
        self.candidates[item['id']] = {'missing': missing, 'technical': technical, 'findings': rows}
        if required:
            ap.require(self.qualified(item['id']), 'Selected candidate is blocked: ' + item['id'] + ' ' + ', '.join(missing))

    def bound(self, ref, limit):
        expected = work_assets.local_ref(ref)
        content.reference(expected,limit=limit)
        name=ref['file']
        if 'asset' in ref and name not in self.raw:
            self.raw[name] = work_assets.read(ref, limit, releases=self.releases)
        if name not in self.raw: self.raw[name]=self.read(name,limit)
        raw=self.raw[name]
        ap.require(len(raw)<=limit and content.ref(name,raw)==expected, 'Current source missing/stale: '+name)
        return raw

    def crop_diagnosis(self, raster, definition, mode):
        from . import catalog_rating

        crop = raster['crop_diagnosis']
        before, _, _, _ = catalog_rating.definition(self.bound(crop['before'], 2*LIMIT))
        ap.require(before['id'] == definition['id'] and before['revision'] < definition['revision'] and
                   before['width'] <= 50 and before['height'] <= 50 and before['palette'] == definition['palette'] and
                   before['reveal'] == definition['reveal'], 'Crop needs the earlier original and a fresh compatible definition')
        options = {digest(p): (i, p) for i, p in enumerate(self.job['parameters']['approved'])
                   if p.get('format') in raster_parameters.FORMATS}
        if 'correction_basis' in raster:
            options[digest(raster['correction_basis'])] = (raster['origin']['option'], raster['correction_basis'])
        ap.require(crop['parameters_sha256'] in options, 'Crop diagnosis belongs to stale parameters')
        index, option = options[crop['parameters_sha256']]
        len(definition['palette'])  # a palette is required
        raster_parameters.result(option, {**before, 'mode': mode}, before['solution'], empty=0)
        mask = io.json_bytes(self.bound(crop['protection'], LIMIT), LIMIT)
        exact_keys(mask, {'before_sha256', 'motif_sha256', 'cells'})
        motif = next(a for a in self.job['assets'] if a['id'] == self.job['selected']['motif'])
        ap.require(mask['before_sha256'] == crop['before']['sha256'] and mask['motif_sha256'] == motif['file']['sha256'],
                   'Crop protection belongs to another source or motif')
        approval = next(d for d in self.job['decisions'] if d['scope'] == 'motif')
        pinned = approval.get('crop_protection', {}).get(mask['before_sha256'])
        if pinned is not None or option['derivation']['protected_features']:
            ap.require(pinned == crop['protection']['sha256'], 'Crop mask lacks the current motif protection approval')
        permissions = raster_parameters.permissions(option)
        removed = raster_parameters.crop_rectangle(crop['rectangle'], before['width'], before['height'], mask['cells'],
                    permissions['empty_edge_crop'], before['solution'], empty=0)
        left, top, right, bottom = crop['rectangle']
        edits = crop.get('edits', [])
        expected = raster_parameters.edit_rectangle(before['solution'], mask['cells'], crop['rectangle'], edits,
                    permissions, 2500, {p['id'] for p in before['palette']}, empty=0)
        ap.require(any(removed.values()) and (right-left, bottom-top) == (definition['width'], definition['height']) and
                   expected == definition['solution'],
                   'End raster differs from the declared empty-edge crop')
        self.check_preview(crop['preview'], before, mode, allow_legacy=False)
        alternative = deepcopy(option)
        changes = {}
        for axis in ('width', 'height'):
            constraint = option['constraints'][axis]
            actual = definition[axis]
            if not raster_parameters.accepts_final(option, axis, actual):
                ap.require(not edits and constraint['kind'] == 'approximate' and constraint['minimum'] is not None and
                           actual < constraint['minimum'], 'Crop violates a hard axis or is not below an approximate minimum')
                changes[axis] = {'previous': constraint['minimum'], 'proposed': actual}
                alternative['constraints'][axis]['minimum'] = actual
        raster_parameters.validate(alternative)
        raster_parameters.result(alternative, {'width': definition['width'], 'height': definition['height'], 'mode': mode},
                                 definition['solution'], empty=0)
        return {'format': CROP_DIAGNOSIS, 'before': {axis: before[axis] for axis in ('width', 'height')},
                'after': {axis: definition[axis] for axis in ('width', 'height')}, 'removed': removed,
                'removed_cells': before['width'] * before['height'] - definition['width'] * definition['height'],
                'parameter': index, 'parameters_sha256': crop['parameters_sha256'],
                'constraints': option['constraints'], 'changes': changes, 'alternative': alternative}

    def raster(self, raster, *, technical, ready):
        from . import catalog_rating, current_rating, verifier, palette_quality
        from .editor_raster import check_end
        raw=self.bound(raster['definition'],2*LIMIT)
        definition,puzzle,_,_=catalog_rating.definition(raw)
        ap.require(definition['id']==self.job['puzzle_id'] and definition['width']<=50 and definition['height']<=50, 'Invalid current raster identity/size')
        used = raster_parameters.used_foreground(definition['solution'])
        params=self.job['parameters']['approved']
        modes = findings.matching_modes(params, definition, len(used))
        rating_value = None
        if raster['difficulty'] is not None:
            rating_value = io.json_bytes(self.bound(raster['difficulty'], 8*LIMIT), 8*LIMIT,
                                         integer_digits=io.RATING_INTEGER_DIGITS)
            if not qualification.lookup(('checked-rating', raster['definition']['sha256'], raster['difficulty']['sha256'])):
                rating_value = current_rating.validate(rating_value, definition_bytes=raw, active=False)
        structured = self.job['format'] in findings.FORMATS
        mode=rating_value.get('production_mode') if rating_value is not None else next(iter(modes)) if len(modes)==1 else None
        matches_parameters = mode in ('mono','color') and mode in modes
        if structured and not matches_parameters and not ready:
            # A draft outside the approved corridor can be viewed and corrected.
            mode = 'mono' if len(used) == 1 else 'color'
        else:
            ap.require(matches_parameters, 'Raster requires one complete approved parameter option and an unambiguous explicit mode')
        raster_parameters.require_color_count(mode, len(used))
        ap.require(used == {p['id'] for p in definition['palette']}, 'Palette must contain exactly used colors')
        ap.require(not ready or raster['proof'] is not None and raster['difficulty'] is not None, 'Qualified raster needs proof and difficulty')
        proof=io.json_bytes(self.bound(raster['proof'],64*LIMIT),64*LIMIT) if raster['proof'] is not None else None
        certified = False
        if technical and proof is not None:
            proof_key = ('verified-proof', puzzle.logic_hash, raster['proof']['sha256'])
            result = qualification.lookup(proof_key) or verifier.verify(puzzle, proof, Budget(300, 1000000))
            ap.require(result['proof_verified'] and (result['certified'] or not ready), 'Complete independently checked current proof required')
            certified = result['certified']
        if proof is not None and proof.get('status') == 'solved':
            ap.require(proof.get('logic_hash') == puzzle.logic_hash, 'Stale logic proof')
            if not qualification.lookup(('end-matrix', raster['definition']['sha256'], raster['proof']['sha256'])):
                check_end(definition, proof)
        if ready and not structured:
            review(raster['review'], CRITERIA['raster'], ready=True, decisions=self.job['decisions'])
        diagnostics = {}
        missing = []
        if ready or structured:
            measurements = qualification.lookup(('raster-measurements', raster['definition']['sha256']))
            if measurements is None:
                edges = raster_parameters.frame_edges(definition['solution'])
                pairs = []
                for a, b in combinations(definition['palette'], 2):
                    qa, qb = (palette_quality.quantized_oklab('#'+p['color']) for p in (a,b))
                    distance = sum((x-y)**2 for x,y in zip(qa,qb))
                    pairs.append({'ids': [a['id'], b['id']], 'distance_squared': distance,
                                  'status': palette_quality.pair_status(distance)})
            else:
                edges, pairs = measurements
            failed_axes = raster_parameters.frame_failures(edges)
            palette_needed = ['palette:' + ':'.join(map(str,p['ids'])) for p in pairs if p['status'] == 'negative']
            frame = [e for e in raster['exceptions'] if e['criterion'] == 'frame']
            palette = [e['criterion'] for e in raster['exceptions'] if e['criterion'] != 'frame']
            frame_ok = len(frame) == int(bool(failed_axes))
            for exception in raster['exceptions']:
                try:
                    if 'candidate_id' in exception:
                        ap.require((exception['candidate_id'], exception['revision'], exception['definition_sha256']) ==
                                   (raster['id'], definition['revision'], raster['definition']['sha256']),
                                   'Foreign or stale frame exception')
                    ap.require(self.bound(exception['evidence'], 65536).decode('utf8').strip(), 'Empty exception evidence')
                except (ValueError, OSError):
                    if technical or ready or self.job['selected']['raster'] == raster['id'] or 'candidate_id' not in exception:
                        raise
                    frame_ok = False
            palette_ok = sorted(palette) == sorted(palette_needed)
            if structured:
                diagnostics['qualification'] = {'logic_hash': puzzle.logic_hash, 'certified': certified,
                    'edges': edges, 'palette_pairs': pairs, 'parameter_match': matches_parameters}
                missing = [] if matches_parameters else ['Raster außerhalb der genehmigten Parameteralternative']
                if not proof or proof.get('status') != 'solved' or technical and not certified:
                    missing.append('Vollständiger Logiknachweis fehlt')
                reveal = self.image_sizes.get(self.job['selected']['reveal'])
                if reveal and (2 * definition['width'] > reveal[0] or 2 * definition['height'] > reveal[1]):
                    missing.append('Abschlussbild hat weniger als zwei Pixel je Rasterzelle')
                if definition['reveal']['name'] != self.job['title']:
                    missing.append('Abschlussbildname weicht vom aktuellen Titel ab')
                if rating_value is None:
                    missing.append('Schwierigkeitsbewertung fehlt')
                if not frame_ok:
                    missing.append('Passender technischer frame-Ausnahmebeleg fehlt oder ist ungültig')
                if not palette_ok:
                    missing.append('Gebundene palette-Ausnahme fehlt oder ist ungültig')
                if failed_axes:
                    diagnostics['frame'] = {'criterion': 'H-01', 'result': 'nicht erfüllt', 'edges': edges,
                                            'axes': failed_axes, 'exception': frame[0] if frame_ok else None}
                if 'crop_diagnosis' in raster:
                    try:
                        diagnostics['crop'] = self.crop_diagnosis(raster, definition, mode)
                    except (ValueError, OSError) as exc:
                        if technical or ready or self.job['selected']['raster'] == raster['id']:
                            raise
                        missing.append('Beschnittoriginal oder -bindung nicht prüfbar: ' + str(exc))
                    else:
                        if diagnostics['crop']['changes'] and matches_parameters:
                            missing.append('Diagnostischer Beschnitt braucht eine neue gebundene Parameteralternative')
                self.candidate(raster, list(missing), required=ready or self.job['selected']['raster'] == raster['id'])
            else:
                ap.require(frame_ok and palette_ok, 'Exact current frame/palette exceptions required')
        self.rasters[raster['id']] = {'definition': definition, 'mode': mode, 'difficulty': rating_value,
                                      'diagnostics': diagnostics}
        preview = qualification.lookup(('preview', raster['definition']['sha256'], raster['preview']['sha256'], mode))
        if preview is None:
            preview = self.check_preview(raster['preview'], definition, mode, allow_legacy=True)
        if not preview:
            self.legacy_previews.add(raster['id'])
        return {'kind': 'raster', 'mode': mode, 'diagnostics': diagnostics, 'missing': missing,
                'legacy_preview': raster['id'] in self.legacy_previews}

    def check_preview(self, ref, definition, mode, *, allow_legacy):
        from io import BytesIO
        from PIL import Image
        from tools.production_workspace.presentation import image

        preview = self.bound(ref, 32*LIMIT)
        image(preview)
        with Image.open(BytesIO(preview)) as actual:
            ap.require(actual.format == 'PNG' and actual.size == (definition['width'] * 12, definition['height'] * 12),
                       'Raster preview differs from current definition')
            pixels = actual.convert('RGBA').tobytes()
        if pixels == raster_image(definition, neutral=mode == 'mono').tobytes():
            return True
        ap.require(allow_legacy and mode == 'mono' and pixels == raster_image(definition, neutral=False).tobytes(),
                   'Raster preview differs from current definition')
        return False

    def check_new_previews(self, previous):
        # Reusing an established binding is allowed even when publishing a later phase.
        def identity(raster):
            return (raster['id'], raster['definition']['sha256'], raster['preview']['sha256'])
        old = {identity(raster) for raster in previous['rasters']} if previous else set()
        for raster in self.job['rasters']:
            if raster['id'] in self.legacy_previews:
                ap.require(identity(raster) in old, 'New mono raster preview must use neutral black')

    def matches(self,result):
        rating=self.rasters[self.job['selected']['raster']]['difficulty'] if self.job['operation']=='production' else None
        return matches(self.job,result,rating=rating)

    def recheck(self):
        external = {r['file'] for r in references(self.job) if 'asset' in r}
        for name,raw in self.raw.items():
            if name not in external:
                ap.require(self.read(name,max(len(raw),1))==raw, 'Current input changed: '+name)


def crop_evidence(raster):
    # A corridor decision can rebind the same crop to newly approved parameters.
    # Checked verifies the new parameter digest, decision and measured bounds.
    crop = raster.get('crop_diagnosis')
    if crop is None:
        return None
    return qualification.content_identity({k: v for k, v in crop.items() if k != 'parameters_sha256'})


def external_draft(job):
    """Bind a new structured draft to the separately provisioned asset role."""
    ap.require(job.get('format') == findings.LOCAL and not job['assets'] and not job['rasters'],
               'Expected a new empty structured job')
    work_assets.work_refs.require_new_job(job['puzzle_id'])
    if job['operation'] == 'production':
        job = dict(job, info=notes.empty(job))
    return validate({**job, 'format': findings.LOCAL_V5 if 'info' in job else findings.LOCAL_V4, 'asset_origin': work_assets.work_refs.external_assets().binding()})


def new_draft(empty):
    """Choose the versioned origin before attaching any originals to a new job."""
    ap.require(empty.get('format') == findings.LOCAL and not empty['assets'] and not empty['rasters'],
               'Expected an empty new v3 draft')
    origin = work_assets.work_refs.new_asset_origin(empty['puzzle_id'])
    if empty.get('raster_flow') == OFFER_FLOW:
        ap.require(origin and empty['operation'] == 'production' and empty['test_only'] is False
                   and empty['state'] == 'brief_ready' and empty['budgets']['limits'] == raster_inputs.LIMITS
                   and not any(empty['budgets']['used'].values()), 'Expected a fresh regular v5 order')
        return validate(dict(empty, format=findings.LOCAL_V5, asset_origin=origin.binding(),
                             info=notes.empty(empty), state='reveal_review',
                             offer=dict(commission=None, context_revision=1, selection_revision=1,
                                        pair=[None, None], shortlist=[], decision=None)), offer_intake=True)
    if origin and empty['operation'] == 'production':
        empty = dict(empty, info=notes.empty(empty))
    return validate({**empty, 'format': findings.LOCAL_V5 if 'info' in empty else findings.LOCAL_V4, 'asset_origin': origin.binding()}) if origin else validate(empty)


def check_transition(previous, job, *, correction=None, profile_order=None, repair_order=None, change_order=None, detail_order=None):
    if job.get('raster_flow') == OFFER_FLOW or previous and previous.get('raster_flow') == OFFER_FLOW:
        from . import raster_offers
        raster_offers.transition(previous, job, profile_order=profile_order, repair_order=repair_order,
                                 change_order=change_order, detail_order=detail_order)
    if previous and (previous['format'] in findings.V4 or job['format'] in findings.V4):
        ap.require(previous['format'] in findings.V4 and job['format'] in findings.V4 and
                   work_assets.work_refs.asset_role(previous.get('work_release') or previous.get('asset_origin')) ==
                   work_assets.work_refs.asset_role(job.get('work_release') or job.get('asset_origin')),
                   'Cannot change production asset origin or transport generation')
    if previous:
        ap.require(('info' in previous) == ('info' in job), 'Changed editorial generation')
        if 'info' in job:
            ap.require(previous['source_commit'] == job['source_commit'], 'Changed editorial origin')
            old, new = previous['info'], job['info']
            if new != old and new['generation'] != old['generation'] + 1:
                ap.require(new['generation'] == old['generation'] and
                           (old['draft'] is None or old['draft'] == new['draft']) and
                           (old['proposal'] is None or old['proposal'] == new['proposal']),
                           'Bestehende Redaktion bewahren und Änderung als Vorschlag liefern.')
    elif job['operation'] == 'production' and job['format'] in findings.V4:
        ap.require('info' in job, 'Neue Produktion benötigt Motivinformationen.')
    findings.transition(previous, job, correction=correction,
                        first_inspection=detail_order is not None and bool(job['selected']['reveal'])
                        and not previous['selected']['raster'])
    if job['format'] in findings.FORMATS:
        if previous and previous['format'] in findings.FORMATS and job['operation'] == 'production':
            prior_items = findings.subjects(previous)
            items = findings.subjects(job)
            for role in ('reveal', 'motif', 'raster'):
                chosen = job['selected'][role]
                if chosen is None or previous['selected'][role] == chosen or role == 'raster' and detail_order:
                    continue
                fields = ('definition', 'proof', 'difficulty', 'preview', 'review') if role == 'raster' else ('file', 'rights', 'review')
                prior = prior_items.get(chosen)
                ap.require(prior and all(qualification.content_identity(prior.get(k)) ==
                                         qualification.content_identity(items[chosen].get(k)) for k in fields),
                           'Choose the previously assessed ' + role + ' offer')
                if role == 'raster':
                    ap.require(crop_evidence(prior) == crop_evidence(items[chosen]), 'Choose the previously assessed crop')
        chosen = job['selected']['background']
        if chosen not in (None, 'none', 'standard') and (not previous or previous['selected']['background'] != chosen):
            asset = findings.subjects(job)[chosen]
            prior = findings.subjects(previous).get(chosen) if previous else None
            ap.require(prior and prior.get('prepared') and prior['prepared'].get('inspection') and
                       qualification.content_identity(prior['prepared']) == qualification.content_identity(asset['prepared'])
                       and prior['review'] == asset['review'], 'Prepared and inspected background offer required before choice')
        old_rasters = {r['id']: r for r in previous['rasters']} if previous else {}
        for raster in job['rasters']:
            prior = old_rasters.get(raster['id'])
            if prior:
                old, new = prior.get('origin'), raster.get('origin')
                # B: a profile check may re-seal the evidence hashes of unchanged cells.
                resealed = (raster_inputs.active(job) and prior['definition'] == raster['definition']
                            and prior['preview'] == raster['preview'] and raster_inputs.resealed(old, new))
                profiled = (job.get('raster_flow') == OFFER_FLOW and profile_order is not None
                            and raster['id'] == profile_order['source']['candidate'])
                ap.require(old == new or resealed or profiled, 'Cannot replace raster origin')
                if raster_inputs.active(job) and prior.get('screening') and old['context'] != new['context']:
                    ap.require(not raster.get('screening') or raster['screening'].get('invalidated') is True,
                               'Context transition must invalidate the previous screening')
                old_basis, new_basis = prior.get('correction_basis'), raster.get('correction_basis')
                if old_basis != new_basis:
                    ap.require(previous['parameters']['approved'] != job['parameters']['approved']
                               and ((old_basis is None and new_basis == previous['parameters']['approved'][old['option']])
                                    or (old_basis is not None and new_basis is None)),
                               'Historical basis changes require actual corridor approval')
            elif 'correction_basis' in raster:
                raise ValueError('Historical correction basis requires a prior row')
            elif job.get('raster_flow') != OFFER_FLOW and raster.get('origin', {}).get('kind') == 'correction':
                parent = raster['origin']['parent']
                source = old_rasters.get(parent['id'])
                ap.require(source and source['definition']['sha256'] == parent['definition_sha256'],
                           'Expected existing correction basis')
                change = raster['origin'].get('palette_change')
                if change is not None:
                    pinned = next(d for d in job['decisions'] if d['scope'] == 'motif').get(
                        'crop_protection', {}).get(source['definition']['sha256'])
                    ap.require(change['approved'] == job['parameters']['approved'][raster['origin']['option']]
                               and change['pinned'] == pinned and not raster['review'] and not raster['exceptions'] and 'screening' not in raster
                               and not any(r['target'] == raster['id'] for r in job['findings']),
                               'New palette successor needs fresh evidence and current approval')
            for exception in raster['exceptions']:
                if exception['criterion'] == 'frame' and 'candidate_id' not in exception:
                    def legacy_frame(e):
                        return {**{k: v for k, v in e.items() if k != 'definition_sha256'},
                                'evidence': work_assets.local_ref(e['evidence'])}
                    ap.require(prior and prior['definition']['sha256'] == raster['definition']['sha256'] and
                               any(legacy_frame(e) == legacy_frame(exception) for e in prior['exceptions']),
                               'New frame exception requires explicit current candidate and revision')
            if prior and prior['definition']['sha256'] == raster['definition']['sha256'] and 'crop_diagnosis' in prior:
                old_crop = prior['crop_diagnosis']
                new_crop = raster.get('crop_diagnosis')
                ap.require(new_crop and new_crop['rectangle'] == old_crop['rectangle'] and
                           new_crop.get('edits') == old_crop.get('edits') and
                           all(work_assets.local_ref(new_crop[k]) == work_assets.local_ref(old_crop[k]) for k in CROP_REFS),
                           'Existing crop proof cannot be replaced for the same end raster')
    if job['format'] in findings.FORMATS and job['blockers']:
        prior = previous or {'state': PHASES[0], 'selected': {}}
        choosing = any(value is not None and value != prior['selected'].get(role)
                       for role, value in job['selected'].items())
        ap.require(not choosing and PHASES.index(job['state']) <= PHASES.index(prior['state']),
                   'Resolve job-wide blockers before choosing or advancing')


def upgrade(job, *, observations=(), backgrounds=None, job_blockers=None):
    """Start a v3 draft from verified current coverage and existing creative choices."""
    validate(job)
    result = deepcopy(job)
    result['format'] = findings.PUBLISHED if 'work_release' in job else findings.LOCAL
    ap.require(job['format'] not in findings.FORMATS, 'Expected a supported earlier current record')
    result['findings'] = deepcopy(list(observations))
    result['instructions'] = {}
    ap.require(not job['blockers'] or job_blockers is not None, 'Classify remaining job-wide blockers explicitly')
    result['blockers'] = deepcopy(list(job_blockers or []))
    for item in findings.subjects(result).values():
        if item.get('role') == 'background':
            ap.require(backgrounds and item['id'] in backgrounds, 'Identify the actual background profile and prepared bytes')
            supplied = exact_keys(backgrounds[item['id']], {'profile', 'prepared'})
            if job['selected']['background'] == item['id']:
                prepared = supplied['prepared']
                ap.require(prepared and prepared['file']['sha256'] == item['file']['sha256'],
                           'Earlier approval covers only its actual background bytes')
            item.update(deepcopy(supplied))
        for summary in item['review'].values():
            summary['accepted'] = False
    # New visual declarations require an actual new final decision. Keep earlier
    # choices only for their original bytes and parameter scope.
    if observations and any(d['scope'] in ('final','integration') for d in job['decisions']):
        ap.require(job['state'] != 'registered', 'Integrated content has a separate revision path')
        result['decisions'] = [d for d in result['decisions'] if d['scope'] not in ('final','integration')]
        result['state'] = 'content_ready'
    for raster in result['rasters']:
        for exception in raster['exceptions']:
            exception['definition_sha256'] = raster['definition']['sha256']
    for d in result['decisions']:
        d['binding'] = binding(result, d['scope'])
    return validate(result)


def operation_format(job):
    return 'picross-current-authoring-operation-v2' if job['format'] in findings.V4 else 'picross-current-authoring-operation-v1'


def checkpoint(name):
    io.tick()


def _atomic(root, name, raw):
    from .authoring_builder import write_new
    target=io.safe(root,name); target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.current-write-',dir=target.parent) as temporary:
        stage=Path(temporary)/'data'; write_new(stage,raw)
        ap.require(stage.read_bytes()==raw, 'Staged current bytes differ')
        os.replace(stage,io.safe(root,name))


def offer_receipt(identifier):
    return 'synthetic-offer-' + digest(path(identifier)) + '.json'


def build(request, source_root, root, *, correction=None, synthetic=False):
    from .authoring_builder import authoring_writer
    root = io.external(root)
    with authoring_writer(root, [request['record']['puzzle_id']]):
        return _build_locked(request, source_root, root, correction=correction, synthetic=synthetic)


@io.bounded
def _build_locked(request, source_root, root, *, correction=None, synthetic=False, recovery=None, receipt_root=None,
                  fixed_order=None, profile_order=None, repair_order=None, change_order=None, detail_order=None,
                  seal_receipt=False):
    """Current publication, compare-and-swap and bounded recovery under one writer."""
    from .authoring_builder import index_value, write_new
    exact_keys(request, {'format','record','expected','files'})
    ap.require(request['format']==REQUEST, 'Current publication request required')
    # Roundtrip rejects NaN, duplicate/schema surprises and caller mutation.
    request=io.json_bytes(encoded(request),4*LIMIT)

    intake = (synthetic is False and request['record'].get('raster_flow') == OFFER_FLOW
              and NEW_RASTER_FLOW == OFFER_FLOW and request['expected'] is None)
    writing = (synthetic is False and request['record'].get('raster_flow') == OFFER_FLOW
               and request['expected'] is not None and recovery is not None and receipt_root is not None)
    def validate_request(value):
        return validate(value, synthetic=synthetic, offer_intake=intake, offer_writer=writing)

    validate_request(request['record'])
    offers = request['record'].get('raster_flow') == OFFER_FLOW
    if recovery is not None:
        ap.require(offers and receipt_root is not None, 'Expected synthetic offer recovery under a writer')
    if offers:
        ap.require(request['record']['format'] in (findings.LOCAL, findings.LOCAL_V5), 'Local offer draft required')
        if synthetic and request['record']['format'] == findings.LOCAL_V5:
            from .offer_delivery import fixture
            fixture(root, request['record'])
    if (request['expected'] is None and request['record']['format'] == findings.LOCAL
            and not offers and not request['record']['assets'] and not request['record']['rasters']):
        request['record'] = new_draft(request['record'])
    ap.require(isinstance(request['files'],list) and len(request['files'])<=2048, 'Invalid current payload')
    for item in request['files']:exact_keys(item, {'path','source','sha256','bytes'})
    if request['expected'] is None:
        work_assets.work_refs.require_new_job(request['record']['puzzle_id'])
    original_refs={r['file'] for r in references(request['record'])}
    job=validate_request(compact(request['record'])); request['record']=job
    retained={r['file'] for r in references(job)}
    ap.require(all(i['path'] in original_refs for i in request['files']), 'Unreferenced current payload')
    request['files']=[i for i in request['files'] if i['path'] in retained]
    name=path(job['puzzle_id'])
    root=io.external(root); source_root=io.external(source_root)
    ap.require(root.is_dir() and source_root.is_dir(), 'Explicit roots required')
    ap.require(request['expected'] is None or isinstance(request['expected'],str) and re.fullmatch('[0-9a-f]{64}',request['expected']), 'Invalid expected record')
    ap.require(isinstance(request['files'],list) and len(request['files'])<=2048, 'Invalid current payload')
    wanted={ref['file']:ref for ref in references(job)}; payload={}; observed={}
    for item in request['files']:
        exact_keys(item, {'path','source','sha256','bytes'})
        ap.relative(item['source']); ap.relative(item['path'])
        ap.require(item['path'] in wanted and own(job['puzzle_id'],item['path']) and item['path']!=name, 'Only declared own current files may be published')
        ref={'file':item['path'],'sha256':item['sha256'],'bytes':item['bytes']}
        ap.require(ref==wanted[item['path']] and item['path'] not in payload, 'Payload binding differs')
        raw=io.read(source_root,item['source'],64*LIMIT)
        ap.require(content.ref(item['path'],raw)==ref, 'Changed current payload')
        payload[item['path']]=raw; observed[item['source']]=raw
    from tools import production_git_workspace as workspace
    with workspace.qualification(root, job['puzzle_id'], verify_parent=True):
        from tools.production_worktree_publish import JOURNAL
        worktree = workspace.read_binding(root)
        if writing:
            ap.require(worktree and Path(worktree['store']) == receipt_root,
                       'Use the owned worktree and its writer for a regular offer')
            if seal_receipt:
                # A private multi-call session shares the job lock, never
                # another request's intermediate receipts or pending seal.
                receipt_root = workspace.gitdir(root)
        elif intake:
            ap.require(worktree and job['budgets']['limits'] == raster_inputs.LIMITS and job['assets']
                       and not recovery and not job['budgets']['used']['raster_candidates']
                       and job['source_commit'] == workspace.git(root, 'rev-parse', 'HEAD'),
                       'Expected bound first intake on the managed job worktree')
        else:
            ap.require(not offers or worktree is None, 'Synthetic offers cannot use a production worktree')
        if worktree is not None:
            ap.require(worktree['role'] == 'job' and worktree['job'] == job['puzzle_id'], 'Wrong builder worktree')
            workspace.check_resume_complete(root)
            ap.require(not (workspace.gitdir(root) / JOURNAL).exists(), 'Finish the pending publish first')
            if not io.safe(root, 'content/authoring/'+job['puzzle_id']+'/.current-operation.json').exists():
                workspace.check_work(root, job['puzzle_id'])
        journal_name='content/authoring/'+job['puzzle_id']+'/.current-operation.json'
        pending_raw=io.read(root,journal_name,JOURNAL_LIMIT,missing=True)
        before=io.read(root,name,LIMIT,missing=True)
        if (not offers or intake) and before is None and pending_raw is None and request['expected'] is None:
            origin = work_assets.work_refs.asset_role(job.get('asset_origin') or job.get('work_release'))
            ap.require(origin == work_assets.work_refs.new_asset_origin(job['puzzle_id']),
                       'Use the active new_draft origin for a new job')
        previous = validate_request(io.json_bytes(before, LIMIT)) if before is not None else None
        if pending_raw is None and io.checksum(before) != request['expected']:
            # Only an exact retry may already have installed builder-owned facts.
            ap.require(recovery is None, 'Stale offer predecessor')
            requested = {k: v for k, v in job.items() if k != 'qualification'}
            ap.require(previous and requested == {k: v for k, v in previous.items() if k != 'qualification'},
                       'Current record conflict')
        if previous:
            ap.require(previous['puzzle_id'] == job['puzzle_id'], 'Different current job')
            if not offers:
                qualification._published(previous)
        journal = io.json_bytes(pending_raw, JOURNAL_LIMIT) if pending_raw is not None else None
        request_hash = digest(request)
        if recovery is not None:
            # Bind the original order and diagnostics as well as the normalized delta.
            request_hash = digest([request_hash, recovery['receipt']])
        if journal is not None:
            ap.require(journal.get('recovery') == recovery and journal['request_sha256'] == request_hash,
                       'Another current operation requires its identical request')
            if not offers:
                qualification._published(validate(journal['after']))
        def read(n,limit): return payload[n] if n in payload else io.read(root,n,limit)
        with qualification.operation(fresh=True) if offers else nullcontext():
            checked = Checked(job, read, synthetic=synthetic, offer_intake=intake, offer_writer=writing)
        if job['format'] in findings.FORMATS and job['operation'] == 'production':
            job = {**job, 'qualification': {'format': qualification.FORMAT, 'facts': checked.facts}}
        if offers:
            validate_request(job)
        after=encoded(job)
        index_raw=io.read(root,INDEX,8*LIMIT,missing=True)
        index=index_value(index_raw) if index_raw is not None else {'format':'picross-authoring-index-v1','entries':[]}
        row={'puzzle_id':job['puzzle_id'],'revision':'current','record':name}
        next_index={**index,'entries':[r for r in index['entries'] if r['record']!=name]+[row]}
        next_index['entries'].sort(key=lambda r:(r['puzzle_id'],r['revision']))
        index_after=encoded(next_index)
        def exclusive(prior_job):
            if not prior_job or offers and not (detail_order and ('handover' in job['offer'] or not job['selected']['reveal'])):
                return {}
            remove = {r['file']: r for r in references(prior_job) if own(job['puzzle_id'], r['file'])
                      and 'asset' not in r and r['file'] not in wanted}
            for other in index['entries']:
                if other['record'] == name:
                    continue
                other_value = io.json_bytes(io.read(root, other['record'], LIMIT), LIMIT)
                if other_value.get('format') in (FORMAT, findings.LOCAL, findings.LOCAL_V4, findings.LOCAL_V5):
                    for ref in references(validate(other_value, synthetic=synthetic, offer_reader=writing)):
                        remove.pop(ref['file'], None)
                elif offers:
                    ap.require(not remove, 'Unknown shared record')
            return remove

        if pending_raw is not None:
            keys = {'format','request_sha256','before','after','index_before','index_after','remove','writes'}
            exact_keys(journal, keys if recovery is None else keys | {'recovery'})
            ap.require(journal['format']==operation_format(job) and journal['request_sha256']==request_hash and journal['after']==job,
                       'Another current operation requires its identical request')
            old=journal['before']; prior=encoded(old) if old is not None else None
            ap.require(io.checksum(prior)==request['expected'], 'Journal predecessor does not match request')
            if old is not None: validate_request(old)
            expected_remove={r['file']:r for r in references(old) if own(job['puzzle_id'],r['file']) and r['file'] not in wanted} if old and not offers else {}
            if detail_order:
                expected_remove = exclusive(old)
                ap.require(journal['remove'] == list(expected_remove.values()), 'Different exclusive files')
            ap.require(all(r==expected_remove.get(r['file']) for r in journal['remove']) and
                       journal['writes']==[wanted[n] for n in sorted(payload)], 'Foreign current journal paths')
            old_index=journal['index_before'] or {'format':'picross-authoring-index-v1','entries':[]}
            index_value(encoded(old_index)); index_value(encoded(journal['index_after']))
            allowed_index={**old_index,'entries':sorted([r for r in old_index['entries'] if r['record']!=name]+[row],key=lambda r:(r['puzzle_id'],r['revision']))}
            ap.require(journal['index_after']==allowed_index, 'Foreign current index delta')
            ap.require(before in (prior,after) and index_raw in (None if journal['index_before'] is None else encoded(journal['index_before']),encoded(journal['index_after'])), 'Foreign current operation bytes')
            next_index=journal['index_after']; index_after=encoded(next_index)
        else:
            ap.require(io.checksum(before)==request['expected'] or before==after, 'Current record conflict')
            old=previous
            if old is not None:
                ap.require(old['test_only']==job['test_only'], 'Cannot change production scope')
                ap.require(old.get('raster_flow')==job.get('raster_flow'), 'Cannot change the raster flow of an existing job')
                ap.require(old['operation']==job['operation'] and all(job['budgets']['used'][k]>=v for k,v in old['budgets']['used'].items()), 'Current job cannot reset consumed budgets')
                if any(job['budgets']['limits'][k]>v for k,v in old['budgets']['limits'].items()):
                    ap.require(any(d['scope']=='budget' and d['binding']==binding(job,'budget') for d in job['decisions']), 'Budget increase needs actual authorization')
            remove = exclusive(old)
            journal={'format':operation_format(job),'request_sha256':request_hash,'before':old,'after':job,
                     'index_before':index if index_raw is not None else None,'index_after':next_index,
                     'remove':list(remove.values()),'writes':[wanted[n] for n in sorted(payload)]}
        # Local resume mirrors the exact remote record before editing. For a
        # retry, the journal above supplies the original predecessor.
        check_transition(old, job, correction=correction, profile_order=profile_order, repair_order=repair_order,
                         change_order=change_order, detail_order=detail_order)
        checked.check_new_previews(old)
        result = {}
        if offers:
            from . import raster_offers
            if profile_order is not None:
                key = profile_order['source']['candidate']
                row = findings.subjects(job)[key]
                paths = {row[k]['file'] for k in ('proof', 'difficulty') if row[k]}
                ap.require(recovery and key in checked.offer_groups and set(payload) == paths,
                           'Expected only commissioned profile evidence')
                if pending_raw is None:
                    ap.require(all(io.read(root, n, 64*LIMIT, missing=True) is None for n in paths),
                               'Occupied profile path')
            if repair_order is not None:
                from . import offer_repair
                ap.require(recovery and repair_order is offer_repair.COMMISSION
                           and recovery['receipt']['details'] == {'repair': job['offer']['repair']['result']},
                           'Expected authorized repair receipt')
                candidate = job['offer']['repair']['result'].get('candidate')
                paths = {r[k]['file'] for r in job['rasters'] if r['id'] == candidate
                         for k in ('definition', 'preview', 'proof', 'difficulty')}
                ap.require(set(payload) == paths and (not candidate or candidate in checked.offer_groups),
                           'Different repair payload')
            if change_order:
                _, order, details = change_order
                ap.require(recovery and recovery['receipt'] == dict(order_sha256=digest(order), details=details)
                           and not fixed_order, 'Expected commissioned change receipt')
                candidate = details.get('palette', {}).get('candidate')
                paths = {r[k]['file'] for r in job['rasters'] if r['id'] == candidate
                         for k in ('definition', 'preview', 'proof', 'difficulty') if r[k]}
                ap.require(set(payload) == paths and (not candidate or candidate in checked.offer_groups),
                           'Different palette payload or origin')
                if pending_raw is not None:
                    seal = io.read(receipt_root, offer_receipt(job['puzzle_id']) + '.pending', LIMIT)
                    ap.require(seal == encoded([digest(order), io.checksum(pending_raw)]), 'Changed offer journal')
            prior_ids = findings.subjects(old) if old else {}
            for row in job['rasters']:
                if row['id'] not in prior_ids and row['origin']['kind'] == 'correction':
                    ap.require((change_order or repair_order is not None or fixed_order and digest(fixed_order) == digest(row['origin']['fixed']))
                               and row['id'] in checked.offer_groups, 'Expected a checked commissioned correction')
            result['offer'] = raster_offers._checked_result(checked, old)
            result['record_sha256'] = io.checksum(after)
        for source,raw in observed.items(): ap.require(io.read(source_root,source,max(len(raw),1))==raw, 'Payload source changed')
        for ref in journal['remove']:
            raw=io.read(root,ref['file'],64*LIMIT,missing=True)
            ap.require(raw is None and pending_raw is not None or raw is not None and content.ref(ref['file'],raw)==ref, 'Retired current file changed')
        for n,raw in payload.items():
            existing=io.read(root,n,64*LIMIT,missing=True)
            ap.require(existing is None or existing==raw, 'Existing current payload conflict')
        if before==after and index_raw==index_after and pending_raw is None and recovery is None:
            checked.recheck(); return {'format':FORMAT,'status':'reused','record':name, **result}
        checked.recheck()
        if pending_raw is None:
            target=io.safe(root,journal_name); target.parent.mkdir(parents=True,exist_ok=True)
            if recovery is not None:
                journal['recovery'] = recovery
            pending_raw = encoded(journal)
            if recovery is not None:
                _capacity(len(pending_raw) <= JOURNAL_LIMIT, 'Offer exceeds journal recovery limit', offers)
            if seal_receipt or profile_order or repair_order or change_order or detail_order:
                _atomic(receipt_root, offer_receipt(job['puzzle_id']) + '.pending',
                        encoded([recovery['receipt']['order_sha256'], io.checksum(pending_raw)]))
            _create(root,journal_name,pending_raw)
        checkpoint('journal')
        for n,raw in payload.items():
            target=io.safe(root,n); existing=io.read(root,n,64*LIMIT,missing=True)
            ap.require(existing is None or existing==raw, 'Current payload changed')
            if existing is None:
                target.parent.mkdir(parents=True,exist_ok=True); _create(root,n,raw)
            ap.require(io.read(root,n,len(raw))==raw, 'Written current file differs')
        checkpoint('files')
        checked.recheck()
        ap.require(io.read(root,name,LIMIT,missing=True)==before, 'Current record changed')
        if before!=after: _atomic(root,name,after)
        checkpoint('record')
        ap.require(io.read(root,name,LIMIT)==after, 'Published current record changed')
        for ref in references(job):
            if 'asset' not in ref: ap.require(content.ref(ref['file'],io.read(root,ref['file'],64*LIMIT))==ref,'Published current input changed')
        ap.require(io.read(root,INDEX,8*LIMIT,missing=True)==index_raw, 'Current index changed')
        if index_raw!=index_after: _atomic(root,INDEX,index_after)
        checkpoint('index')
        ap.require(io.read(root,name,LIMIT)==after and io.read(root,INDEX,8*LIMIT)==index_after,'Published current state changed')
        for ref in references(job):
            if 'asset' not in ref: ap.require(content.ref(ref['file'],io.read(root,ref['file'],64*LIMIT))==ref,'Published current input changed')
        if detail_order:
            ap.require(io.read(root,journal_name,JOURNAL_LIMIT)==pending_raw and
                       list(exclusive(old).values()) == journal['remove'], 'Changed cleanup authority')
        for ref in journal['remove']:
            raw=io.read(root,ref['file'],64*LIMIT,missing=True)
            if raw is not None:
                ap.require(content.ref(ref['file'],raw)==ref, 'Foreign discarded file'); io.safe(root,ref['file']).unlink()
                if detail_order:
                    checkpoint('discard')
        checkpoint('pruned')
        ap.require(io.read(root,journal_name,JOURNAL_LIMIT)==pending_raw, 'Operation journal changed')
        if recovery is not None:
            completed = dict(recovery['receipt'], record_sha256=result['record_sha256'])
            if seal_receipt or change_order or detail_order:
                completed['request_id'] = (change_order[1]['request_id'] if change_order else recovery['receipt']['request_id'])
                completed['binding'] = digest(completed)
            receipt = encoded(completed)
            _atomic(receipt_root, offer_receipt(job['puzzle_id']), receipt)
            if detail_order:
                checkpoint('receipt')
        io.safe(root,journal_name).unlink()
        if seal_receipt or profile_order or repair_order or change_order or detail_order:
            io.safe(receipt_root, offer_receipt(job['puzzle_id']) + '.pending').unlink()
        return {'format':job['format'],'status':'built','record':name, **result}


def crop_asset_ids(job):
    used = {a['id'] for a in [*job['assets'], *job['rasters']]}
    ids = {}
    index = 0
    for raster in job['rasters']:
        if 'crop_diagnosis' not in raster:
            continue
        while f'crop-before-{index}' in used:
            index += 1
        ids[raster['id']] = f'crop-before-{index}'
        index += 1
    return ids


def projection(job, record_raw):
    """Transient view only: no workspace or pointer file, no second data authority."""
    validate(job, offer_reader=True)
    from tools.production_workspace import presentation as p
    ref={'commit':None,**content.ref(path(job['puzzle_id']),record_raw)}
    structured = job['format'] in findings.FORMATS
    active_role = {'reveal_review': 'reveal', 'motif_review': 'motif', 'background_review': 'background'}.get(job['state'])
    assets=[]; offers=[]
    for asset in job['assets']:
        if asset['role']=='input': continue
        displayed = asset['prepared']['file'] if asset.get('prepared') else asset['file']
        assets.append({'id':asset['id'],'role':asset['role'],'caption':asset['label'],
                       'location':{'commit':None,'storage':'repository','container':None,**displayed}})
        if (asset['role'] == active_role if structured else asset['role'] in ('reveal','background')) and job['selected'][asset['role']] is None:
            offers.append({'id':asset['id'],'kind':asset['role'],'label':asset['label'],'record':ref,'asset_ids':[asset['id']]})
    if job['operation']=='background':
        assets.append({'id':'active-raster','role':'raster','caption':'Aktives unverändertes Raster',
                       'location':{'commit':None,'storage':'definition','container':None,**job['target']['definition']}})
    qualified=PHASES.index(job['state'])>=5
    before_ids = crop_asset_ids(job)
    for raster in job['rasters']:
        crop = raster.get('crop_diagnosis')
        asset = {'storage': 'definition', **raster['definition']}
        if structured and job.get('qualification'):
            fact = job['qualification']['facts'].get(qualification.raster_key(job, raster))
            if fact and not fact['legacy_preview']:
                asset = {'storage': 'repository', **raster['preview']}
        if crop:
            asset = {'storage': 'repository', **raster['preview']}
            assets.append({'id': before_ids[raster['id']], 'role': 'raster_draft', 'caption': 'Vor Beschnitt',
                           'location': {'commit': None, 'container': None, 'storage': 'repository', **crop['preview']}})
        assets.append({'id':raster['id'],'role':'raster' if qualified else 'raster_draft','caption':raster['label'],
                       'location':{'commit':None,'container':None,**asset}})
        if raster_inputs.active(job):
            offered = raster_inputs.screening_state(job, raster) == 'Geeignet'
        else:
            offered = 'origin' not in raster
        if offered and (qualified or structured and job['state']=='raster_review') and job['selected']['raster'] is None:
            offers.append({'id':raster['id'],'kind':'raster','label':raster['label'],'record':ref,'asset_ids':[raster['id']]})
    return {'format':p.INFO_FORMAT if job['format'] in findings.V5 else p.ORIGIN_FORMAT if job['format'] in findings.V4 else p.FINDING_FORMAT if structured else p.CURRENT_FORMAT,'puzzle_id':job['puzzle_id'],'revision':'current','record':ref,
            'title':job['title'],'assets':assets,'offers':offers}


def saved(job):
    """Writer and resume admission for records, never for incoming drafts."""
    return validate(job, offer_reader=NEW_RASTER_FLOW == OFFER_FLOW)


def checked_saved(job, read, *, technical=True):
    if job.get('raster_flow') == OFFER_FLOW:
        from . import raster_offers
        saved(job)
        return raster_offers.read_current(job, read)
    return Checked(job, read, technical=technical)


def phase_label(job, labels):
    if job.get('raster_flow') == OFFER_FLOW and job['selected']['reveal'] and not job['selected']['raster']:
        return 'Motivabstraktion und Rasterangebote'
    return labels.get(job['state'], job['state'])


def detail(source, commit, value):
    raw=source.read(commit,value['record']['file'],LIMIT)
    ap.require(content.ref(value['record']['file'],raw)=={k:value['record'][k] for k in ('file','sha256','bytes')}, 'Current view changed')
    job=io.json_bytes(raw,LIMIT)
    ap.require(projection(job,raw)==value, 'View does not match current offers')
    def read(name, limit):
        return source.read(commit, name, limit)
    if job.get('raster_flow') == OFFER_FLOW:
        from . import raster_offers
        checked = raster_offers.read_current(job, read)
    else:
        checked = Checked(job, read, technical=False)
    selected=job['selected']; raster=checked.rasters.get(selected['raster'])
    if raster is None and len(checked.rasters)==1: raster=next(iter(checked.rasters.values()))
    from . import catalog_rating
    metadata=dict.fromkeys(('width','height','mode','used_colors','difficulty'))
    if raster:
        d=raster['definition']; metadata.update(width=d['width'],height=d['height'],mode=raster['mode'],
                used_colors=len(d['palette']),difficulty=catalog_rating.project(raster['difficulty']) if raster['difficulty'] else None)
    from tools.production_workspace.motifs import PHASES as labels
    composition=None
    if selected['raster'] is not None or job['operation']=='background':
        composition={'raster':'active-raster' if job['operation']=='background' else selected['raster'],'reveal':selected['reveal'],
                     'background':None if selected['background'] in (None,'none','standard') else selected['background']}
    raster_modes = {identifier: raster['mode'] for identifier, raster in checked.rasters.items()}
    if job['operation'] == 'background':
        raster_modes['active-raster'] = job['target']['mode']
    checked.recheck()
    finding_view = {}
    if job['format'] in findings.FORMATS:
        cards = dict(checked.candidates)
        combination = [r for r in job['findings'] if r['target'] == findings.COMBINATION]
        if combination:
            cards[findings.COMBINATION] = {'missing': [], 'findings': combination}
        finding_view['candidates'] = {k: {'missing': v['missing'], 'instructions': job['instructions'].get(k, []), 'findings': [
            {**r, 'eligible': findings.eligible(r), 'binding': findings.binding(r)} for r in v['findings']]}
            for k, v in cards.items()}
        before_ids = crop_asset_ids(job)
        finding_view['hidden_assets'] = []
        for candidate in job['rasters']:
            key = candidate['id']
            end = checked.rasters[key]
            if 'origin' in candidate:
                finding_view['candidates'][key]['origin'] = candidate['origin']
                if raster_inputs.active(job):
                    finding_view['candidates'][key]['screening'] = raster_inputs.screening_state(job, candidate)
            diagnostics = end['diagnostics']
            if key in before_ids:
                if 'crop' in diagnostics:
                    diagnostics['crop']['before_asset'] = before_ids[key]
                else:
                    finding_view['hidden_assets'].append(before_ids[key])
            finding_view['candidates'][key].update({
                'qualified': checked.qualified(key),
                'choosable': checked.choosable(key),
                'diagnostics': diagnostics,
                'definition_sha256': candidate['definition']['sha256'],
                'revision': end['definition']['revision'],
                'width': end['definition']['width'], 'height': end['definition']['height'],
            })
    if job.get('raster_flow') == OFFER_FLOW and selected['reveal'] and not selected['raster']:
        from tools.production_offer import comparison
        finding_view['comparison'] = comparison(checked)
    if raster_inputs.active(job):
        finding_view['raster_sources'] = {**raster_inputs.sources(job),
                                          'targets': {'sweep': raster_inputs.SWEEP, 'direct': raster_inputs.DIRECT}}
    if 'info' in job:
        try:
            notes.ready(job['info'])
        except ValueError as exc:
            finding_view['info_error'] = str(exc)
    return {**finding_view, 'state':job['state'],'blockers':[b['message'] if isinstance(b, dict) else b for b in job['blockers']],'raster_modes':raster_modes,
            'published':{'brief':{'text':job['brief']},'role':'approved' if job['parameters']['approved'] else 'proposed' if job['parameters']['proposed'] else 'absent',
                         'approved':job['parameters']['approved'],'proposed':job['parameters']['proposed']},
            'metadata':metadata,'composition':composition,'originals':{'record':job},'authoring_version':'0.8.0',
            'background_status':'pending' if selected['background'] is None else 'ready',
            'background_choice':selected['background'],'next_step':phase_label(job, labels),
            'test_only':job['test_only'],'verification':'Aktuelle Datei-/Angebotsbindungen geprüft; keine neue Bildfreigabe.'}


def compact(job):
    """Retain offered alternatives until an actual choice, then just active inputs."""
    result=deepcopy(job)
    if job.get('raster_flow') == OFFER_FLOW:
        return result
    for role in ('reveal','motif','background'):
        selected=result['selected'][role]
        if selected is not None:
            result['assets']=[a for a in result['assets'] if a['role']!=role or a['id']==selected]
    if result['selected']['raster'] is not None:
        keep = (raster_inputs.lineage(result['rasters'], result['selected']['raster'])
                if raster_inputs.active(result) else {result['selected']['raster']})
        result['rasters']=[r for r in result['rasters'] if r['id'] in keep]
    if result['format'] in findings.FORMATS:
        keep = set(findings.subjects(result)) | {findings.COMBINATION}
        result['findings'] = [r for r in result['findings'] if r['target'] in keep]
        result['instructions'] = {k:v for k,v in result['instructions'].items() if k in keep}
    return result


@io.bounded
def prepare(root, record_path, output, *, entry=None):
    """Derive the sole RI-ONE input from the chosen current result and real decisions."""
    from tools import production_git_workspace as workspace
    root = io.external(root)
    managed = (root / '.git').is_file() and workspace.read_binding(root) is not None
    result = prepare_input(root, record_path, output, entry=entry, bind_worktree=managed)
    if isinstance(result, dict):
        return result
    return {'status': 'exported', 'id': result.entry['id'], 'output': str(result.root)}


@io.bounded
def prepare_input(root, record_path, output, *, entry=None, bind_worktree=False, synthetic=False):
    root=io.external(root); output=io.external(output)
    raw=io.read(root,record_path,LIMIT); job=io.json_bytes(raw,LIMIT)
    ap.require(record_path==path(job['puzzle_id']) and job['state'] in ('editorially_approved','registered'), 'Final approved current job required')
    if synthetic is True:
        from . import offer_delivery
        with qualification.operation(fresh=True):
            source = offer_delivery.source(root, job, raw)
            return _prepare_input(root, record_path, output, raw, job, entry, False, source)
    from tools import production_git_workspace as workspace
    with workspace.qualification(root, job['puzzle_id'], verify_parent=bind_worktree):
        qualification._published(job)
        return _prepare_input(root, record_path, output, raw, job, entry, bind_worktree)


def _prepare_input(root, record_path, output, raw, job, entry, bind_worktree, fixture=None):
    from . import integration_input
    bound = bind_worktree and job['format'] in findings.FORMATS and job['operation'] == 'production'
    source = worktree_source(root, job, raw) if bound else fixture
    managed_offer = job.get('raster_flow') == OFFER_FLOW and fixture is None
    if managed_offer:
        ap.require(bound, 'Use the owned PW source for offer registration')
        checked = checked_saved(job, lambda n, limit: io.read(root, n, limit))
    else:
        checked = Checked(job, lambda n, limit: io.read(root, n, limit), synthetic=fixture is not None)
    if job['operation']=='background':
        return prepare_background_change(job,checked,output)
    manifest, files = delivery_files(job, checked, entry)
    if source:
        files[integration_input.PW_SOURCE] = encoded(source)
    ap.require(not output.exists(), 'Integration output already exists')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.current-export-', dir=output.parent) as temporary:
        stage = Path(temporary) / 'input'
        stage.mkdir()
        for name, data in files.items():
            io.safe(stage, name).write_bytes(data)
        incoming = integration_input.from_current(stage, manifest, files, checked)
        incoming.recheck()
        checked.recheck()
        ap.require(io.read(root, record_path, LIMIT) == raw, 'Current job changed during export')
        from .catalog_publication import rename
        rename(stage, output, replace=False)
    incoming.root = output
    if managed_offer:
        from .offer_delivery import attach_managed
        return attach_managed(incoming, root, checked, source)
    if fixture:
        from .offer_delivery import attach
        return attach(incoming, root, checked, source)
    return incoming


def worktree_source(root, job, raw):
    from tools import production_git_workspace as workspace
    owner = workspace.read_binding(root)
    ap.require(owner and owner['role'] == 'job' and owner['job'] == job['puzzle_id'],
               'Expected the owned PW job worktree')
    workspace.check_work(root, job['puzzle_id'])
    inventory = qualification.inventory(job)
    ap.require(job.get('qualification') and all(qualification.lookup(key) for key in inventory),
               'Complete current candidate qualification required before delivery')
    return {'job': job['puzzle_id'], 'record_sha256': io.checksum(raw),
            'work_commit': workspace.git(root, 'rev-parse', 'HEAD')}


def open_worktree_input(directory, root, job_id):
    """Reconstruct the selected input from the actor's current PW worktree."""
    from tools import production_git_workspace as workspace
    from . import integration_input
    root, directory = io.external(root), io.external(directory)
    name = path(job_id)
    raw = io.read(root, name, LIMIT)
    job = io.json_bytes(raw, LIMIT)
    if job.get('raster_flow') == OFFER_FLOW and job.get('test_only') is True:
        from . import offer_delivery
        return offer_delivery.reopen(directory, root, job_id, raw)
    job = saved(job)
    ap.require(job['puzzle_id'] == job_id and job['operation'] == 'production' and
               job['state'] in ('editorially_approved', 'registered'), 'Expected approved PW source')
    with workspace.qualification(root, job_id, verify_parent=True):
        qualification._published(job)
        source = encoded(worktree_source(root, job, raw))
        ap.require(io.read(directory, integration_input.PW_SOURCE, 4096) == source, 'Stale PW delivery source')
        checked = checked_saved(job, lambda n, limit: io.read(root, n, limit))
        manifest, files = delivery_files(job, checked)
        files[integration_input.PW_SOURCE] = source
        incoming = integration_input.from_current(directory, manifest, files, checked)
        if job.get('raster_flow') == OFFER_FLOW:
            from .offer_delivery import attach_managed
            return attach_managed(incoming, root, checked, io.json_bytes(source, 4096))
        def recheck_source():
            ap.require(io.read(root, name, LIMIT) == raw, 'Current PW record changed during delivery')
            checked.recheck()
        incoming.recheck_source = recheck_source
        incoming.recheck()
        return incoming


def delivery_files(job, checked, entry=None):
    from . import integration_input
    files = {}
    def put(name, data):
        files[name] = data
        return content.ref(name, data)
    selected=job['selected']; raster=next(r for r in job['rasters'] if r['id']==selected['raster'])
    facts=checked.rasters[raster['id']]; definition=facts['definition']
    reveal=next(a for a in job['assets'] if a['id']==selected['reveal'])
    if entry is None:
        entry={'id':job['puzzle_id'],'key':job['puzzle_id'],'save_slot':job['puzzle_id'],
               'definition':'data/content/'+job['puzzle_id']+'.json',
               'reveal':definition['reveal']['image'].removeprefix('res://'),'visible':True,
               'mode':facts['mode'],'category_id':job['category_id']}
    content.entries([entry])
    ap.require(entry['id']==job['puzzle_id'] and entry['mode']==facts['mode'] and entry['category_id']==job['category_id'], 'Integration target differs')
    def image(asset,stem):
        rights=asset['rights']; ap.require(rights is not None,'Actual usage basis required')
        # These are the supplied actual rights, not invented provenance.
        notice='\n'.join(k+': '+rights[k] for k in sorted(rights)).encode('utf8')+b'\n'
        ref = asset['prepared']['file'] if asset.get('prepared') else asset['file']
        ext=Path(ref['file']).suffix
        return {'asset':put(stem+ext,checked.bound(ref,32*LIMIT)),
                'notice':put(stem+'.txt',notice),'rights':rights}
    bg=selected['background']; background={'status':bg if bg in ('none','standard') else 'selected','image':None}
    if background['status']=='selected':
        background['image']=image(next(a for a in job['assets'] if a['id']==bg),'background')
    decisions={d['scope']:d for d in job['decisions']}; final=decisions['final']; order=decisions['integration']
    offer = job.get('raster_flow') == OFFER_FLOW
    if offer:
        from . import offer_delivery
        quality = offer_delivery.review(job, checked, put)
    elif job['format'] in findings.FORMATS:
        quality = {**findings.selected_review(job), **{k: final[k] for k in ('actor', 'timestamp_utc', 'statement')}}
        if 'info' in job:
            assets = findings.subjects(job)
            motif = assets[selected['motif']]
            quality['final'] = dict(binding=final['binding'], motif_bytes=motif['file']['bytes'],
                                    motif_rights=motif['rights'], crop_protection=decisions['motif'].get('crop_protection'),
                                    background_bytes=assets[bg]['file']['bytes'] if bg in assets else None)
    else:
        quality={'criteria':{k:{'result':{'erfüllt':'fulfilled','Warnung':'borderline','nicht erfüllt':'failed'}[raster['review'][k]['result']],
                              'accepted':raster['review'][k]['accepted'],'reason':raster['review'][k]['reason']}
                         for k in ('Q-R04','Q-H01','Q-H02')},
             **{k:final[k] for k in ('actor','timestamp_utc','statement')}}

    exceptions=[]
    for i,e in enumerate(raster['exceptions']):
        exceptions.append({**e,'evidence':put('exception-'+str(i)+'.txt',checked.bound(e['evidence'],65536))})
    manifest={'format':integration_input.FINDING_FORMAT if job['format'] in findings.FORMATS else integration_input.FORMAT,'entry':entry,
              'metadata':{'id':job['puzzle_id'],'name':job['title'],'category_id':job['category_id']},
              'definition':put('definition.json',checked.bound(raster['definition'],2*LIMIT)),
              'reveal':image(reveal,'reveal'),'background':background,
              'proof':put('proof.json',checked.bound(raster['proof'],64*LIMIT)),
              'difficulty':put('difficulty.json',checked.bound(raster['difficulty'],8*LIMIT)),
              'quality':{'review':put('review.json',encoded(quality)),'exceptions':exceptions},'test_only':job['test_only']}
    if 'info' in job:
        manifest.update(format=integration_input.OFFER_FORMAT if offer else integration_input.INFO_FORMAT,
                        editorial=notes.transfer(job))
        notes.verify(manifest, job)
    elif (job['puzzle_id'], job['source_commit']) == notes.PRIOR:
        manifest['legacy_source'] = job['source_commit']
    manifest['approval']={**{k:order[k] for k in ('actor','timestamp_utc','statement')},
                          'selection_sha256':integration_input.selection(manifest),
                          'evidence':put('approval.txt',(final['statement']+'\n'+order['statement']+'\n').encode('utf8')),
                          'checks':({key: d['binding'] for key, d in decisions.items()} if offer
                                    else dict.fromkeys(integration_input.CHECKS,True))}
    put('manifest.json',encoded(manifest))
    return manifest, files


def matches(job, result, *, rating=None):
    """A completion is bound to current selected bytes, never an arbitrary same-ID result."""
    selected=job['selected']
    raster=({'definition':job['target']['definition']} if job['operation']=='background' else next(r for r in job['rasters'] if r['id']==selected['raster']))
    reveal=next(a for a in job['assets'] if a['id']==selected['reveal'])
    ap.require(result['entry']['id']==job['puzzle_id'] and result['metadata']==
               {'id':job['puzzle_id'],'name':job['title'],'category_id':job['category_id']}, 'Completion metadata differs')
    if 'info' in job:
        context = result.get('info_context')
        ap.require(context and digest(notes.pair(context, job['info'])) == result.get('info_digest'),
                   'Completion contains different motif information')
    def same(ref, path):
        actual=result['files'].get(path)
        return actual is not None and all(actual[k]==ref[k] for k in ('sha256','bytes'))
    ap.require(same(raster['definition'],'game/'+result['entry']['definition']) and
               same(reveal['file'],'game/'+result['runtime']['reveal']), 'Completion contains different selected bytes')
    if job['operation']=='production':
        from . import catalog_rating
        ap.require(rating is not None,'Current selected assessment required')
        mode=rating['production_mode']
        rights=reveal['rights'];ap.require(rights is not None,'Current reveal rights missing')
        notice=('\n'.join(k+': '+rights[k] for k in sorted(rights))+'\n').encode('utf8')
        notice_path=content.notice_path(result['entry'])
        ap.require(same(content.ref(notice_path,notice),notice_path),'Completion reveal rights differ')
        from .puzzle_catalog import difficulty_fields
        active = catalog_rating.active_record(rating)
        ap.require(result['difficulty_sha256'] == digest(difficulty_fields(active)) and
                   result['runtime']['difficulty'] == catalog_rating.project(rating),'Completion assessment differs')
    else:mode=job['target']['mode']
    ap.require(result['mode']==mode, 'Completion mode differs')
    bg=selected['background']; actual=result['runtime']['background']
    ap.require(actual['status']==(bg if bg in ('none','standard') else 'selected'), 'Completion background differs')
    if actual['status']=='selected':
        a=next(a for a in job['assets'] if a['id']==bg)
        ap.require(same(a['prepared']['file'] if a.get('prepared') else a['file'],'game/'+actual['asset']['file']), 'Completion selected another background')
        rights=a['rights']
        ap.require(rights is not None,'Current background rights missing')
        notice=('\n'.join(k+': '+rights[k] for k in sorted(rights))+'\n').encode('utf8')
        notice_path='game/art/backgrounds/'+job['puzzle_id']+'.txt'
        ap.require(same(content.ref(notice_path,notice),notice_path),'Completion background rights differ')
    return True


@io.bounded
def complete(root, record_path, commit, *, current_input, verify_product=None, before_build=None):
    from tools.production_workspace.sources import LocalSource, check_commit
    root=io.external(root); check_commit(commit)
    source=LocalSource(root)
    raw=source.read(None,record_path); job=io.json_bytes(raw,LIMIT)
    ap.require(record_path==path(job['puzzle_id']) and job['state'] in ('editorially_approved','registered'), 'Current final approval required')
    from tools import production_git_workspace as workspace
    with workspace.qualification(root, job['puzzle_id']):
        qualification._published(job)
        return _complete(root, record_path, commit, current_input, raw, job, source, verify_product, before_build)


def _complete(root, record_path, commit, current_input, raw, job, source, verify_product, before_build):
    from . import integration_input
    from tools.production_git_workspace import check_product
    verify = verify_product or check_product
    verify(root, job['puzzle_id'], commit)
    checked = checked_saved(job, lambda n, limit: source.read(None, n, limit))
    incoming=None
    if job['operation']=='production':
        directory = io.external(current_input)
        supplied = io.json_bytes(io.read(directory, 'manifest.json', LIMIT), LIMIT)
        manifest, files = delivery_files(job, checked, supplied['entry'])
        ap.require(supplied == manifest, 'Input differs from current approved result')
        if job.get('raster_flow') == OFFER_FLOW:
            ap.require(verify_product is None and before_build is None, 'Use the managed product verifier')
            incoming = open_worktree_input(directory, root, job['puzzle_id'])
        else:
            incoming = integration_input.from_current(directory, manifest, files, checked)
        incoming.recheck()
    else:
        prepared=io.json_bytes(io.read(io.external(current_input),'request.json',LIMIT),LIMIT)
        with tempfile.TemporaryDirectory(prefix='current-completion-') as temporary:
            expected=Path(temporary)/'input'
            prepare(root,record_path,expected)
            ap.require(prepared==io.json_bytes((expected/'request.json').read_bytes(),LIMIT), 'Background handoff differs')
            for name in prepared['imports'].values():
                ap.require(io.read(io.external(current_input),name,32*LIMIT)==(expected/name).read_bytes(), 'Background input changed')
    after = completed_record(checked, source, commit, incoming)
    if incoming is not None: incoming.recheck()
    source.recheck()
    verify(root, job['puzzle_id'], commit)
    request={'format':REQUEST,'record':after,'expected':io.checksum(raw),'files':[]}
    if before_build is not None:
        before_build(request)
    if job.get('raster_flow') == OFFER_FLOW:
        from .authoring_builder import authoring_writer
        from tools.production_offer_context import COMMISSION
        with authoring_writer(root, [job['puzzle_id']]) as db:
            incoming.recheck()
            verify(root, job['puzzle_id'], commit)
            after.pop('qualification')
            identity = digest([request['expected'], commit])
            recovery = dict(receipt=dict(order_sha256=identity, request_id=identity, details={}))
            return _build_locked(request, root, root, receipt_root=db, recovery=recovery,
                                 detail_order=(COMMISSION, digest(job), digest(after)))
    return build(request,root,root)


def completed_record(checked, source, commit, incoming):
    from . import catalog_integration, current_delivery
    job = checked.job
    result=current_delivery.from_source(source,commit,job['puzzle_id'])
    checked.matches(result)
    if incoming is not None:
        from . import puzzle_catalog
        read = lambda n,limit,missing=False:source.read(commit,n,limit,missing)
        cats,runtime = puzzle_catalog.index(read,source.history.puzzle_ids(commit))
        actual = puzzle_catalog.delivery(read,job['puzzle_id'],cats,result['runtime'])
        ap.require(catalog_integration.same(actual,incoming), 'Commit differs from selected current integration input')
    if job['integration'] is not None:
        ap.require(job['integration']=={'commit':commit,'result':result}, 'Conflicting current completion')
    after=deepcopy(job);after.update(state='registered',integration={'commit':commit,'result':result},blockers=[])
    return after


def retire(root, ids, integrated_commit, *, source_commits=None):
    """Close selected work at its own work ref; require only final product in main."""
    from tools.production_workspace.sources import git, check_commit
    from .authoring_builder import authoring_writer, index_value
    from . import current_delivery
    root=io.external(root); check_commit(integrated_commit)
    ap.require(ids and len(ids)==len(set(ids)), 'Select unique current jobs')
    git(root,'merge-base','--is-ancestor',integrated_commit,'origin/main')
    removals={}; selected=[]
    source_commits=source_commits or {}
    ap.require(set(source_commits)<=set(ids), 'Foreign work source')
    with authoring_writer(root, ids), io.budget():
        main=git(root,'rev-parse','origin/main').decode().strip()
        index_raw=io.read(root,INDEX,8*LIMIT); index=index_value(index_raw)
        for identity_id in ids:
            record_path=path(identity_id)
            rows=[r for r in index['entries'] if r['puzzle_id']==identity_id]
            if not rows:
                ap.require(io.read(root,record_path,LIMIT,missing=True) is None, 'Unindexed current work remains')
                continue
            ap.require(rows==[{'puzzle_id':identity_id,'revision':'current','record':record_path}], 'Legacy or other open work requires explicit treatment')
            ap.require(io.read(root,'content/authoring/'+identity_id+'/.current-operation.json',20*LIMIT,missing=True) is None, 'Current publication is incomplete')
            work_commit=source_commits.get(identity_id,git(root,'rev-parse','HEAD').decode().strip())
            check_commit(work_commit); git(root,'merge-base','--is-ancestor',work_commit,'HEAD')
            # Optional background TXT is genuinely allowed to be absent.
            from tools.production_workspace.sources import GitSource
            source=GitSource(root)
            result=current_delivery.from_source(source,main,identity_id)
            raw=io.read(root,record_path,LIMIT,missing=True)
            if raw is None: raw=source.read(work_commit,record_path,LIMIT)
            job=io.json_bytes(raw,LIMIT)
            validate(job); ap.require(job['state']=='registered' and job['integration'] is not None, 'Current work has not completed')
            ap.require(current_delivery.same(result,job['integration']['result']), 'Confirmed main contains different selected data')
            def current_work(name,limit):
                data=io.read(root,name,limit,missing=True)
                if data is None:
                    ap.require(own(identity_id,name),'Missing active retirement input: '+name)
                    data=source.read(work_commit,name,limit)
                return data
            checked=Checked(job,current_work,technical=False)
            checked.matches(result);checked.recheck()
            expected={record_path:io.read(root,record_path,LIMIT,missing=True)}
            for ref in references(job):
                if own(identity_id,ref['file']) and 'asset' not in ref:
                    data=io.read(root,ref['file'],64*LIMIT,missing=True)
                    # A prior interrupted removal may have deleted only own declared files.
                    if data is not None: ap.require(content.ref(ref['file'],data)==ref,'Completed current file changed')
                    expected[ref['file']]=data
            directory=io.safe(root,'content/authoring/'+identity_id)
            for child in directory.rglob('*'):
                name=child.relative_to(root).as_posix(); checked=io.safe(root,name)
                if checked.is_file(): ap.require(name in expected,'Unknown/open file in selected work: '+name)
            for name,data in expected.items():
                saved=source.read(work_commit,name,64*LIMIT)
                if data is not None: ap.require(data==saved,'Work differs from its committed source')
            ap.require(not git(root,'diff','--cached','--name-only','--','content/authoring/'+identity_id).strip(), 'Staged work edit')
            removals.update({n:b for n,b in expected.items() if b is not None}); selected.append(identity_id)
        if not selected: return {'status':'no-op','main_commit':main,'retired':[],'registered':True}
        ap.require(io.read(root,INDEX,8*LIMIT)==index_raw,'Current index changed')
        # Delete data first, records last; retry can verify missing declared data against work_commit.
        for name in sorted(removals,key=lambda n:n.endswith('/record.json')):
            ap.require(io.read(root,name,64*LIMIT)==removals[name],'Completed work changed')
            io.safe(root,name).unlink()
        updated={**index,'entries':[r for r in index['entries'] if r['puzzle_id'] not in selected]}
        ap.require(io.read(root,INDEX,8*LIMIT)==index_raw,'Current index changed')
        _atomic(root,INDEX,encoded(updated))
    return {'status':'retired','main_commit':main,'retired':sorted(removals),'registered':True}


def image_facts(job, asset, raw):
    missing = []
    if asset['role'] == 'reveal':
        from .editor_image_input import validate_reveal
        suffix = Path(asset['file']['file']).suffix
        shape = validate_reveal(raw, suffix)
        info = {'width': shape['width'], 'height': shape['height'], 'mime': 'image/png' if suffix == '.png' else 'image/svg+xml'}
    else:
        info = image_info(raw, asset['file']['file'], job)
    if asset['role'] == 'background':
        from .background_contract import PROFILES
        from io import BytesIO
        from PIL import Image
        with Image.open(BytesIO(raw)) as original:
            low, high = original.convert('RGBA').getchannel('A').getextrema()
        if low != 0 or high == 0:
            missing.append('Echte freie und gezeichnete Bildbereiche fehlen')
        if info['mime'] != 'image/png' or (PROFILES[asset['profile']]['height'] == 768 and info['width'] != 3 * info['height']):
            missing.append('Original passt nicht zum gewählten Hintergrundprofil')
    return {'kind': 'image', **{k: info[k] for k in ('mime', 'width', 'height')}, 'missing': missing}


def prepared_facts(job, asset, original, raw):
    from .background_contract import SIZES
    from .catalog_publication import _validate_background_image
    binding = ('render', asset['file']['sha256'], asset['profile'])
    expected_hash = qualification.lookup(binding)
    if expected_hash is None:
        expected_hash = io.checksum(render_background(original, asset['profile']))
        qualification.remember(binding, expected_hash)
    ap.require(expected_hash == io.checksum(raw), 'Prepared bytes differ from the bound original and profile')
    with tempfile.TemporaryDirectory(prefix='current-image-') as temp:
        p = Path(temp) / 'background.png'
        p.write_bytes(raw)
        _validate_background_image(p)
    info = image_info(raw, asset['prepared']['file']['file'], job)
    ap.require(SIZES.get((info['width'], info['height'])) == asset['profile'], 'Prepared profile differs')
    return {'kind': 'prepared', **{k: info[k] for k in ('mime', 'width', 'height')}, 'missing': []}


def image_info(raw, name, job):
    if (job['operation']=='background' and name==job['target']['reveal']['file'] and name.endswith('.svg')):
        from .editor_image_input import validate_reveal
        result=validate_reveal(raw,'.svg')
        return {'width':result['width'],'height':result['height'],'mime':'image/svg+xml'}
    from tools.production_workspace.presentation import image
    return image(raw)


def raster_image(definition, *, neutral):
    from PIL import Image
    palette = {p['id']: (0, 0, 0, 255) if neutral else tuple(bytes.fromhex(p['color'])) + (255,)
               for p in definition['palette']}
    palette[0] = (0, 0, 0, 0)
    image = Image.new('RGBA', (definition['width'], definition['height']))
    image.putdata([palette[cell] for row in definition['solution'] for cell in row])
    return image.resize((image.width * 12, image.height * 12), Image.Resampling.NEAREST)


def raster_preview(definition, *, mode):
    from io import BytesIO
    ap.require(mode in ('mono', 'color'), 'Raster preview requires a bound production mode')
    stream = BytesIO()
    raster_image(definition, neutral=mode == 'mono').save(stream, format='PNG')
    return stream.getvalue()


def prepare_background_change(job, checked, output):
    """Existing content uses the shared current editor, never a second integrator."""
    ap.require(not output.exists(), 'Background handoff already exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    choice=job['selected']['background']; status=choice if choice in ('none','standard') else 'selected'
    request={'format':'picross-editor-request-v2','id':job['puzzle_id'],'metadata':None,'text':None,'profile':None,
             'reveal':None,'background':{'status':status,'upload':'background' if status=='selected' else None},'imports':{}}
    with tempfile.TemporaryDirectory(prefix='.current-background-',dir=output.parent) as temporary:
        stage=Path(temporary)/'input';stage.mkdir()
        if status=='selected':
            asset=next(a for a in job['assets'] if a['id']==choice)
            (stage/'background.png').write_bytes(checked.bound(asset['prepared']['file'] if asset.get('prepared') else asset['file'],32*LIMIT))
            request['imports']={'background':'background.png'}
            request['background']['rights']=asset['rights']
        (stage/'request.json').write_bytes(encoded(request))
        checked.recheck()
        from .catalog_publication import rename
        rename(stage,output,replace=False)
    return {'status':'exported','operation':'background','id':job['puzzle_id'],'output':str(output)}


def render_background(raw, profile_id):
    from .background_render import _render
    from .background_contract import PROFILES
    ap.require(profile_id in PROFILES, 'Unknown explicit background profile')
    class Deadline:
        def check(self): io.tick()
    return _render(raw,Deadline(),PROFILES[profile_id])[0]


@io.bounded
def prepare_background(source, output, *, profile_id='picross-background-png2304x768-v1'):
    """Prepare the actual output used for presentation and registration."""
    source=io.external(source);output=io.external(output)
    raw=io.read(source.parent,source.name,32*LIMIT)
    rendered = render_background(raw, profile_id)
    qualification.remember(('render', io.checksum(raw), profile_id), io.checksum(rendered))
    ap.require(not output.exists() and output.parent.is_dir(), 'New explicit current image path required')
    ap.require(io.read(source.parent,source.name,32*LIMIT)==raw,'Source changed during current preparation')
    _create(output.parent,output.name,rendered)
    ap.require(io.read(output.parent,output.name,32*LIMIT)==rendered,'Current prepared image differs')
    return content.ref(output.name,rendered)


def _create(root, name, raw):
    """Atomic no-replace payload publication; a partial write never becomes active."""
    from .catalog_publication import rename
    target = io.safe(root, name)
    # A link followed by unlink can leave both names live after process death.
    # Move the stage itself so the installed file always has a single link.
    stream = tempfile.NamedTemporaryFile(dir=target.parent, prefix='.current-payload-', delete=False)
    stage = Path(stream.name)
    try:
        with stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        ap.require(stage.read_bytes() == raw, 'Staged payload differs')
        rename(stage, io.safe(root, name), replace=False)
    except BaseException:
        stage.unlink(missing_ok=True)
        raise
