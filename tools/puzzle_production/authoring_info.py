"""One versioned editorial component of the current production record."""
from copy import deepcopy

from .authoring_package import require, sha
from .contract import digest, exact_keys, integer

if __package__ == 'puzzle_production':
    import motif_info as desk
else:
    from .. import motif_info as desk

FORMAT = 'pw-motif-info/v1'
CONSENT = 'Ich habe Motivbezug, Text und Belege geprüft und gebe diese Fassung frei.'
# Last open work generation at cutover. No user-controlled compatibility flag.
PRIOR = ('pz-eiffelturm', 'f436992e82800ba11e317f0a0ae9ee8713bc1f63')
PRIOR_REVEAL = 'edc5fb791e75819948393df81f75398a1cd0e939d4a0c28372b71e1f73516c66'


def subject(job):
    chosen = job['selected']['reveal']
    image = None
    if chosen:
        asset = next(a for a in job['assets'] if a['id'] == chosen and a['role'] == 'reveal')
        image = dict(id=chosen, **{k: asset['file'][k] for k in ('sha256', 'bytes')})
    return dict(id=job['puzzle_id'], source=job['source_commit'], name=job['title'],
                category_id=job['category_id'], image=image)


def empty(job):
    return dict(format=FORMAT, subject=subject(job), draft=None, proposal=None, generation=0)


def shape(draft):
    exact_keys(draft, {'kind', 'text', 'sources', 'exception'})
    require(draft['kind'] in ('fact', 'mixed', 'fiction') and isinstance(draft['sources'], list),
            'Textart oder Quellenliste ungültig.')
    fields = [draft['text']]
    if draft['exception'] is not None:
        fields.append(draft['exception'])
    for row in draft['sources']:
        exact_keys(row, {'title', 'locator', 'claim'})
        fields.extend(row.values())
    require(all(isinstance(s, str) and len(s) <= 16384 and '\0' not in s for s in fields),
            'Ungültiges Textfeld oder mehr als 16.384 Zeichen.')


def ready(note):
    require(note['draft'] is not None, 'Deutscher Motivtext fehlt.')
    require(note['subject']['image'] is not None, 'Abschlussbild wählen und Text daran prüfen.')
    require(note['proposal'] is None, 'Vorschlag mit dem bisherigen Text vergleichen und Fassung speichern.')
    desk.validate(note['subject'], note['draft'])


def validate(job):
    note = exact_keys(job['info'], set(empty(job)))
    require(note['format'] == FORMAT and type(note['generation']) is int and note['generation'] >= 0
            and note['subject'] == subject(job), 'Veralteter Motivbezug.')
    for draft in (note['draft'], note['proposal']):
        if draft is not None:
            shape(draft)
    if note['proposal'] is not None:
        desk.validate(note['subject'], note['proposal'])
    for decision in job['decisions']:
        if decision['scope'] in ('final', 'integration'):
            ready(note)
            if decision['scope'] == 'final':
                require(decision['statement'].endswith(CONSENT), 'Redaktionelle Endabnahme fehlt.')


def edit(job, draft):
    """Manual save, including incomplete text. Leave every visual choice intact."""
    shape(draft)
    require(job['state'] != 'registered' and job['integration'] is None, 'Registrierten Bestand im PE ändern.')
    result = deepcopy(job)
    result.pop('qualification', None)
    result['info'] = dict(empty(job), draft=deepcopy(draft), generation=job['info']['generation'] + 1)
    result['decisions'] = [d for d in job['decisions'] if d['scope'] not in ('final', 'integration')]
    if job['state'] == 'editorially_approved':
        result['state'] = 'content_ready'
    return result


def suggest(job, draft):
    """For image suppliers. A changed reply beside existing prose is only a proposal."""
    note = job['info']
    desk.validate(subject(job), draft)
    require(note['proposal'] is None, 'Offenen Vorschlag zuerst bearbeiten.')
    field = 'proposal' if note['draft'] is not None and draft != note['draft'] else 'draft'
    return {**note, 'subject': subject(job), field: deepcopy(draft)}


def transfer(job):
    note = job['info']
    validate(job)
    ready(note)
    final = next(d for d in job['decisions'] if d['scope'] == 'final')
    return dict(note=note, decision=final, binding=digest([note, final]))


def complete_review_scope(value, review, job):
    """Complete the selected review with the inputs to the original PW final binding."""
    from . import current_authoring, finding_decisions
    from .reveal_source import provenance
    final = exact_keys(review['final'], {'binding', 'motif_bytes', 'motif_rights', 'crop_protection', 'background_bytes'})
    require(final['binding'] == value['editorial']['decision']['binding'], 'Abweichende Endabnahme im Prüfbeleg.')
    job.update(format=finding_decisions.LOCAL_V5, title=value['metadata']['name'], brief=review['brief'],
               category_id=value['metadata']['category_id'], info=value['editorial']['note'], decisions=[])
    integer(final['motif_bytes'], 1, 32 * current_authoring.LIMIT, 'Motif bytes')
    if final['motif_rights'] is not None:
        provenance(final['motif_rights'])
    if value['background']['status'] == 'selected':
        integer(final['background_bytes'], 1, 32 * current_authoring.LIMIT, 'Background bytes')
    else:
        require(final['background_bytes'] is None, 'Unexpected background bytes')
    if final['crop_protection'] is not None:
        current_authoring.check_crop_protection(final['crop_protection'])
        job['decisions'].append(dict(scope='motif', crop_protection=final['crop_protection']))
    for asset in job['assets']:
        role = asset['role']
        if role == 'reveal':
            asset.update(file=value['reveal']['asset'], rights=value['reveal']['rights'])
        elif role == 'motif':
            asset['file']['bytes'] = final['motif_bytes']
            asset['rights'] = final['motif_rights']
        else:
            asset['file']['bytes'] = final['background_bytes']
            asset['rights'] = value['background']['image']['rights']
    job['rasters'][0].update(definition=value['definition'], difficulty=value['difficulty'],
                             exceptions=value['quality']['exceptions'])


def verify(value, job, *, review=None):
    from .current_authoring import binding
    approval = exact_keys(value['editorial'], {'note', 'decision', 'binding'})
    note, final = approval['note'], approval['decision']
    exact_keys(final, {'scope', 'actor', 'statement', 'timestamp_utc', 'binding'})
    exact_keys(note, {'format', 'subject', 'draft', 'proposal', 'generation'})
    ctx = exact_keys(note['subject'], {'id', 'source', 'name', 'category_id', 'image'})
    image = exact_keys(ctx['image'], {'id', 'sha256', 'bytes'})
    sha(final['binding'])
    if review is not None:
        complete_review_scope(value, review, job)
    require(note == job['info'] and final['binding'] == binding(job, 'final'),
            'Die Endabnahme gilt nicht für diese Fassung.')
    require(type(note['generation']) is int and note['generation'] >= 0 and
            isinstance(ctx['source'], str) and len(ctx['source']) == 40 and
            all(c in '0123456789abcdef' for c in ctx['source']), 'Ungültige Auftragsgeneration.')
    require(note['format'] == FORMAT and final['scope'] == 'final' and final['statement'].endswith(CONSENT)
            and approval['binding'] == digest([note, final])
            and all(ctx[k] == v for k, v in value['metadata'].items())
            and all(image[k] == value['reveal']['asset'][k] for k in ('bytes', 'sha256')),
            'Motivtext, Bild oder Endabnahme weicht ab.')
    shape(note['draft'])
    ready(note)


def pair(context, note):
    image = note['subject']['image']
    require(context['revision'] == 1 and all(context[k] == note['subject'][k] for k in ('id', 'name', 'category_id'))
            and all(context['image'][k] == image[k] for k in ('bytes', 'sha256')),
            'Registriertes Abschlussbild oder Motiv weicht ab.')
    player, internal = desk.package(context, note['draft'])
    return dict(player=player, internal=internal)
