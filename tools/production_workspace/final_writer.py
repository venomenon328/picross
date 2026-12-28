"""Installed Step 5 operations over the shared PW-LOCAL store."""
from copy import deepcopy
from datetime import datetime, timezone
import re
import subprocess
import sys

from tools import production_remote as remote, production_remote_pr as prs, production_remote_reader as reader
from tools import production_recovery as recovery, production_final_prepare as preparation, work_refs
from tools.puzzle_production import categories, current_delivery, github_rest
from tools.puzzle_production.contract import exact_keys
from tools.puzzle_production import writer_wait
from . import final_pr
from .sources import GitSource

pw, ws, git, current, io, require = remote.pw, remote.ws, remote.git, remote.current, remote.io, remote.require
SCOPES = {'draft', 'integrate'}


class MainChanged(Exception):
    """Confirmed main fast-forward at a bound check. Re-enter through normal recovery."""


def check_main(db, expected):
    actual = git.remote_head(db, 'refs/heads/main')
    require(actual, 'Main konnte nicht gelesen werden.')
    if actual != expected:
        git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, expected, actual)
        ws.git(db, 'merge-base', '--is-ancestor', expected, actual)
        raise MainChanged()


def check_scope(job, scope):
    require(scope in SCOPES, 'Ausführung ausdrücklich wählen.')
    work_refs.require_new_job(job)


def decision(job, record, main, head, checksum, choice, scope, auth, edits, category_id=None):
    check_scope(job, scope)
    require(auth in ('gh', 'env'), 'Anmeldung ausdrücklich wählen.')
    require(record['puzzle_id'] == job and record['operation'] == 'production' and
            record['format'] in (current.findings.PUBLISHED, current.findings.PUBLISHED_V4, current.findings.PUBLISHED_V5) and
            record['state'] in ('background_review', 'content_ready', 'editorially_approved') and
            record['test_only'] is work_refs.FIXTURE and record.get('qualification'),
            'Qualifizierter veröffentlichter Schritt-5-Auftrag erforderlich.')
    require(record['selected']['background'] in (None, choice), 'Hintergrundwahl ist bereits gebunden.')
    require(choice in ('none', 'standard') or any(a['role'] == 'background' and a['id'] == choice
            for a in record['assets']), 'Unbekannte Hintergrundwahl.')
    if record.get('raster_flow') == current.OFFER_FLOW:
        require(current.NEW_RASTER_FLOW == current.OFFER_FLOW and record['state'] == 'editorially_approved'
                and record['selected']['background'] == choice and not edits and category_id is None
                and scope == 'draft' and not record['test_only'] and not work_refs.FIXTURE,
                'Erst die Schlussabnahme und den Integrationsauftrag am gebundenen v2-Stand sichern.')
        current.saved(record)
        request = remote.request(dict(format='pw-remote-v2', repository=pw.REPO, job=job, operation='step5',
            expected=head, record_sha256=checksum, tools=main, main=main, issue=None,
            input=dict(raster_flow=current.OFFER_FLOW, action='integrate')))
        return dict(format='pw-local-final-v1', request=request,
                    execution=dict(scope=scope, actor='PW-Nutzer',
                                   timestamp_utc=datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')),
                    auth=auth, step='publish', origin=None, work=None, product=None, base=main,
                    pr=None, ci=None, recovery=None, merge=None)
    draft = deepcopy(record)
    if category_id is not None:
        from tools.production_remote_steps import complete_category
        complete_category(draft, category_id)
    draft['selected']['background'] = choice
    now = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
    declaration = {'actor': 'PW-Nutzer', 'timestamp_utc': now}
    findings = []
    remaining = dict(edits)
    for row in draft['findings']:
        binding = current.findings.binding(row)
        if binding not in remaining:
            continue
        edit = exact_keys(remaining.pop(binding), {'accepted', 'treatment'})
        require(edit['accepted'] is True and row['target'] in (*draft['selected'].values(), current.findings.COMBINATION)
                and row['decision'] is None, 'Befunderklärung passt nicht zur Schlussauswahl.')
        fields = dict(expected=binding, action='accept', treatment=edit['treatment'], **declaration,
                      statement='Befund mit der angegebenen Behandlung für den lokalen Schlussauftrag angenommen.')
        current.findings.declare(row, **fields)
        findings.append(dict(target=row['target'], id=row['id'], **fields))
    require(not remaining, 'Veraltete Befundbindung. Quellen aktualisieren.')
    statements = {'background': 'Ich wähle den Hintergrund ' + choice + '.',
                  'final': 'Ich erteile die Endabnahme für die angezeigte Kombination.',
                  'integration': 'Ich beauftrage die Registrierung dieser Lieferung.'}
    if 'info' in draft:
        current.notes.ready(draft['info'])
        statements['final'] += ' ' + current.notes.CONSENT
    decisions = []
    for key, statement in statements.items():
        binding = current.binding(draft, key)
        saved = next((d for d in draft['decisions'] if d['scope'] == key), None)
        if saved:
            require(saved['binding'] == binding, 'Veraltete Erklärung für ' + key)
        else:
            decisions.append(dict(scope=key, binding=binding, statement=statement, **declaration))
    request = remote.request(dict(format='pw-remote-v2', repository=pw.REPO, job=job, operation='step5',
        expected=head, record_sha256=checksum, tools=main, main=main, issue=None,
        input=dict(background=choice, decisions=decisions, finding_decisions=findings,
                   **({'category_id': category_id} if category_id is not None else {}))))
    return dict(format='pw-local-final-v1', request=request, execution=dict(scope=scope, **declaration),
                auth=auth, step='publish', origin=None, work=None, product=None, base=main,
                pr=None, ci=None, recovery=None, merge=None)



# Explicit owner decision for the existing, still unpublished production generation.
# No other job or later generation inherits this scope.
CATEGORY_AMENDMENT = ('pz-tibetische-gebetsfahnen', '1e652bc45d3418fedb5f1e4c6e2a738be5f0f61c', 'mythen-fantasie')


def resume_category(op):
    req = op.get('request') or {}
    job, generation, category = CATEGORY_AMENDMENT
    if (op['step'] == 'publish' and (req.get('job'), req.get('expected')) == (job, generation)
            and not req['input'].get('category_id') and not op.get('replacement')
            and not op.get('product') and not op.get('pr')):
        return category
    return None


def category_replacement(op, record, main, catalog):
    """Renew only the final/integration declarations, on an explicitly resumed order."""
    from tools.production_remote_steps import complete_category, final_decisions
    req = op['request']
    amendment = exact_keys(op['category_amendment'], {'category_id', 'actor', 'timestamp_utc'})
    category = resume_category(op)
    require(category is not None and amendment['category_id'] == category and amendment['actor'] == 'PW-Nutzer',
            'Ungebundene Kategorieergänzung.')
    categories.lookup(catalog, category)
    # First prove the old approvals against their actual predecessor. Preserve the
    # original background and finding declarations, including their actor and time.
    draft = final_decisions(req, record)
    complete_category(draft, category)
    fresh = {k: amendment[k] for k in ('actor', 'timestamp_utc')}
    statements = {'final': 'Ich bestätige die angezeigte Endauswahl mit der ergänzten Kategorie.',
                  'integration': 'Ich beauftrage die Registrierung dieser Lieferung mit der ergänzten Kategorie.'}
    if 'info' in draft:
        current.notes.ready(draft['info'])
        statements['final'] += ' ' + current.notes.CONSENT
    data = deepcopy(req['input'])
    data['category_id'] = category
    data['decisions'] = [d for d in data['decisions'] if d['scope'] not in statements]
    data['decisions'].extend(dict(scope=scope, binding=current.binding(draft, scope), statement=statement, **fresh)
                             for scope, statement in statements.items())
    replacement = remote.request({**req, 'main': main, 'tools': main, 'input': data})
    final_decisions(replacement, record)
    return dict(format=op['format'], request=replacement, execution=dict(scope=op['execution']['scope'], **fresh),
                auth=op['auth'], step='publish', origin=None, work=None, product=None, base=main,
                pr=None, ci=None, recovery=None, merge=None)

def origin_message(req, execution):
    return 'PW local final v1\n\n' + reader.canonical({'request': req, 'execution': execution})


def original(req, execution):
    # A data-only commit on the unchanged tree. It has no trigger ref and cannot dispatch a second worker.
    basis = pw.api('git/commits/' + req['main'])
    require(basis['sha'] == req['main'], 'Andere Mainbasis.')
    identity = {'name': 'Picross PW', 'email': 'pw@picross.invalid', 'date': execution['timestamp_utc']}
    message = origin_message(req, execution)
    writer_wait.admit_mutation()
    result = pw.api('git/commits', 'POST', dict(tree=basis['tree']['sha'], parents=[req['main']], message=message,
                                                author=identity, committer=identity))
    oid = remote.check_commit(result['sha'])
    observed = pw.api('git/commits/' + oid)
    reader.commit_parents(observed, oid, [req['main']])
    require(observed['tree']['sha'] == basis['tree']['sha'] and observed['message'] == message,
            'Ursprungsauftrag nicht bestätigt.')
    return oid


def ready(pr):
    # GitHub exposes ready-for-review only through GraphQL.
    writer_wait.admit_mutation()
    result = github_rest.ready_for_review(pr['node_id'])
    require(not result.get('errors') and result['data']['markPullRequestReadyForReview']['pullRequest'] ==
            {'id': pr['node_id'], 'isDraft': False}, 'Draftstatus nicht bestätigt.')


def compatible(db, main, record):
    """Check the data generation and installed writer contracts without importing checkout code."""
    cutover = ('90357a1fe85476ce2fb7cee36d26c07078805fc9' if work_refs.FIXTURE else
               'd63f0465263f072d3965e813a60bb806eb51872e')
    ws.ensure_objects(db, main, record['source_commit'])
    ws.git(db, 'merge-base', '--is-ancestor', cutover, record['source_commit'])
    ws.git(db, 'merge-base', '--is-ancestor', record['source_commit'], main)
    if getattr(sys, 'frozen', False):
        from .runtime import build_id
        from .payload import PW_WRITER_MODULES
        build = remote.check_commit(build_id())
        ws.ensure_objects(db, build)
        paths = ['tools/production_workspace/processes.py', 'tools/production_workspace/final.py', 'tools/production_workspace/final_writer.py', 'tools/production_workspace/final_pr.py',
                 'tools/work_refs.py', 'tools/puzzle_production', *sorted(n.replace('.', '/') + '.py'
                 for n in PW_WRITER_MODULES),
                 # Documentation never runs; a README change must not mark the installed writer stale.
                 ':(exclude,glob)tools/puzzle_production/**/*.md']
        require(not git.git(db, 'diff', '--name-only', build, main, '--', *paths),
                'Der installierte Schlusswriter ist veraltet. Verifiziertes PW-Update ausführen.')


def read_ci(op, bound, pr):
    op['phase'] = 'ci-read'
    op.pop('observed_ci', None)

    def validate(evidence):
        op['phase'] = 'ci-validate'
        attempt = evidence.get('attempt', {})
        merge = pr.get('merge_commit_sha')
        op['observed_ci'] = {'test_merge': merge if type(merge) is str and reader.SHA.fullmatch(merge) else None}
        for source, field in (('id', 'run'), ('run_attempt', 'attempt')):
            value = attempt.get(source)
            op['observed_ci'][field] = value if type(value) is int and 0 < value < 2**53 else None

    return prs.ci_status(bound, pr, remote.workflow(prs.WORKFLOW), recovered=True, validate=validate)


def delivery_proof(db, req, op):
    work, product, base, job = op['work'], op['product'], op['base'], req['job']
    ws.ensure_objects(db, work, product, base)
    source = GitSource(db)
    record = pw.bound_record(source.read(work, current.path(job)), job)
    result = record['integration']['result']
    require(record['state'] == 'registered' and record['integration']['commit'] == product and
            current_delivery.same(result, current_delivery.from_source(source, product, job)), 'Lieferbindung fehlt.')
    recovery.product_diff(db, job, base, product, request=req)
    declarations = {d['scope']: d for d in record['decisions']}
    for key in ('background', 'final', 'integration'):
        require(declarations[key]['binding'] == current.binding(record, key), 'Endabnahmebindung veraltet.')
    end = declarations['final']
    return record, (f"**Schlussauftrag {job}** · `{op['execution']['scope']}`\n\n"
            f"Endabnahme durch {end['actor']} am {end['timestamp_utc']}, Bindung `{end['binding']}`. "
            f"Ausführungsauftrag durch {op['execution']['actor']} am {op['execution']['timestamp_utc']}, "
            f"Integrationsbindung `{declarations['integration']['binding']}`. "
            f"Ursprung `{op['origin']}`, Arbeitshead `{work}`.\n\n"
            f"Maschinelles Selbstreview von Basis `{base}` zu Produkthead `{product}`: "
            f"vollständiger Registrierungsdiff, Dateimodi und registrierte Lieferbytes geprüft. "
            f"Lieferfingerprint `{reader.digest(result)}`.\n\n")


def asset_generation(db, job, record):
    binding = record['work_release']
    origin = work_refs.asset_role(binding)
    tag = pw.asset_head(db, 'refs/tags/work-prod-' + job, origin)
    release = pw.owned_release(pw.asset_api(origin, 'releases/' + str(binding['id'])), job)
    require(release['id'] == binding['id'] and tag == binding['anchor'] == release['target_commitish']
            and isinstance(release['assets'], list), 'Arbeitsgeneration der Originale verändert.')
    signature = pw.release_signature(release, origin)
    recovery.check_assets(record, {'release': signature}, job)
    return reader.digest(signature)


def verify_generation(db, job, cache):
    require(asset_generation(db, job, cache['record']) == cache['generation'], 'Originalgeneration verändert.')


def delivery_note(db, req, op, ci, rules, cache):
    # The process owns the validation code. Neither proof nor receipt is hydrated
    # from a journal. The work commit pins the record and all original identities.
    from . import runtime
    key = (db, delivery_proof, runtime.build_id() if getattr(sys, 'frozen', False) else None,
           reader.digest(req), reader.digest(op['execution']), op['origin'], op['work'], op['base'],
           op['product'], op['pr'], op['auth'])
    if cache.get('key') != key:
        cache.clear()
        record, prefix = delivery_proof(db, req, op)
        generation = asset_generation(db, req['job'], record)
        cache.update(key=key, record=record, prefix=prefix, generation=generation)
        writer_wait.count('Lieferprüfung')
    else:
        verify_generation(db, req['job'], cache)
        writer_wait.count('Liefer-Treffer')
    return (cache['prefix'] +
            f"Package CI: {ci['status']}, Testmerge `{ci.get('test_merge')}`, "
            f"Lauf {ci.get('run_url') or 'noch nicht vorhanden'}, Versuch {ci.get('attempt')}. "
            f"Pflichtjobs: {reader.canonical(ci.get('checks', {}))}. "
            f"Vor-Merge-Schutzprüfung: {reader.canonical(rules) if rules is not None else 'noch nicht ausgeführt'}.")


def closure_note(op, rest):
    state = (f"Retirement offen. Arbeitsref: {rest['work_head']}, Tag: {rest['tag_anchor']}, "
             f"Release-ID: {rest['release_id']}." if any(rest.values()) else
             'Retirement bestätigt. Arbeitsref, gebundenes Arbeitsrelease und Tag sind abwesend.')
    return (f"**Produktionsabschluss {op['request']['job']}** · bestätigter Maincommit `{op['merge']}`. "
            f"Lieferung von `{op['product']}` und Arbeitsgeneration `{op['work']}` nachgelesen. {state}")


class Writer:
    def __init__(self, state):
        self.root = state / 'import-writer'
        self.proofs = {}

    def reset(self, job):
        self.proofs.pop(job, None)

    def advance(self, op, save):
        op['phase'] = 'source'
        req, authority = op['request'], op['execution']
        require(op['format'] == 'pw-local-final-v1' and req['repository'] == pw.REPO,
                'Ungültige lokale Operationsbindung.')
        check_scope(req['job'], authority['scope'])
        remote.request(req)
        if 'raster_flow' in req['input']:
            require(authority['scope'] == 'draft' and current.NEW_RASTER_FLOW == current.OFFER_FLOW,
                    'Nur der bestätigte v2-Draftauftrag darf fortgesetzt werden.')
        token = pw.select_token(op['auth'])
        self.root.mkdir(exist_ok=True)
        with pw.publisher_auth(op['auth'], token), current.qualification.operation(), pw.final_reads():
            metadata = pw.api('')
            require(metadata['id'] == reader.REPOSITORIES[pw.REPO] and metadata['full_name'] == pw.REPO and
                    metadata['permissions'].get('push') is True, 'Schreibzugriff auf das gebundene Repository fehlt.')
            writer_wait.report('Repository und Anmeldung geprüft.')
            _, db = ws.store_for(self.root, pw.REPO)
            try:
                return self._advance(op, save, db, token)
            except (reader.BaseChanged, pw.BasisAdvanced):
                # A stale API response alone does not authorize a new basis.
                check_main(db, op['base'])
                raise

    def _advance(self, op, save, db, token):
        req, auth, scope = op['request'], op['auth'], op['execution']['scope']
        job = req['job']
        work_ref, product_ref = 'refs/heads/content/pw/' + job, 'refs/heads/' + prs.product_branch(job)
        # One start observation of main, work and product. It is reused only until the
        # first saved transition; writes and later gates read again.
        main, *start = git.remote_heads(db, 'refs/heads/main', work_ref, product_ref)
        require(main, 'Main konnte nicht gelesen werden.')
        persist = save

        def save():
            start.clear()
            persist()

        def pair():
            return tuple(start) if start else git.remote_heads(db, work_ref, product_ref)
        def check_basis():
            check_main(db, main)
        if op['origin']:
            evidence = pw.api('git/commits/' + op['origin'])
            reader.commit_parents(evidence, op['origin'], [req['main']])
            require(evidence['message'] == origin_message(req, op['execution']), 'Abweichender Schlussauftrag.')
        if op['step'] == 'publish':
            op['phase'] = 'publish'
            replacement = op.get('replacement')
            if op.get('category_amendment') and not replacement:
                require(resume_category(op) is not None, 'Ungebundene Kategorieergänzung.')
                work, product = pair()
                if work == req['expected'] and product is None and prs.lookup(job) is None:
                    raw = pw.pinned_record(work, job)
                    require(io.checksum(raw) == req['record_sha256'], 'Quellrecord der Schlussentscheidung verändert.')
                    record = pw.bound_record(raw, job)
                    compatible(db, main, record)
                    catalog = io.json_bytes(GitSource(db).read(main, categories.PATH, categories.MAX_BYTES),
                                            categories.MAX_BYTES)
                    op['replacement'] = category_replacement(op, record, main, catalog)
                    del op['category_amendment']
                    save()
                    return
                # A formerly uncertain successful publication still belongs to the old request.
                require(op['origin'] and work and work != req['expected'] and product and
                        remote.owner(work, parent=req['expected']) == reader.digest(req) and
                        remote.owner(product, parent=req['main']) == reader.digest(req),
                        'Publikationsausgang nicht eindeutig. Erneut zurücklesen.')
                del op['category_amendment']
                save()
                return
            if replacement:
                require(replacement['request']['expected'] == req['expected'] and
                        replacement['request']['record_sha256'] == req['record_sha256'],
                        'Arbeitsgeneration für neuen Schlussauftrag verändert.')
                work, product = pair()
                if op['origin'] and work and work != req['expected'] and product:
                    # If the original atomic publication won the race, only its exact
                    # confirmed pair may proceed. Never install a replacement over it.
                    marker = reader.digest(req)
                    require(remote.owner(work, parent=req['expected']) == marker and
                            remote.owner(product, parent=req['main']) == marker,
                            'Publikationsausgang nicht eindeutig. Erneut zurücklesen.')
                    completed = pw.bound_record(pw.pinned_record(work, job), job)
                    require(completed['state'] == 'registered' and completed['integration']['commit'] == product,
                            'Arbeitsgeneration bestätigt die Produktlieferung nicht.')
                    del op['replacement']
                    save()
                    return
                require(work == req['expected'] and product is None and prs.lookup(job) is None,
                        'Publikationsausgang nicht eindeutig. Erneut zurücklesen.')
                before = preparation.predecessor(req)
                compatible(db, main, before)
                with preparation.writer(self.root, req):
                    preparation.rebind(self.root, req, main)
                check_basis()
                require(git.remote_heads(db, work_ref, product_ref) == (req['expected'], None) and
                        prs.lookup(job) is None, 'Publikationsausgang nicht eindeutig. Erneut zurücklesen.')
                history = {k: op[k] for k in ('events', 'diagnoses', 'automatic') if k in op}
                replacement['request'].update(main=main, tools=main)
                replacement['base'] = main
                op.clear()
                op.update(replacement, **history)
                save()
                return
            if main != req['main']:
                work, product = pair()
                if work == req['expected'] and product is None:
                    require(prs.lookup(job) is None, 'Produkt-PR bereits belegt.')
                    before = preparation.predecessor(req)
                    compatible(db, main, before)
                    with preparation.writer(self.root, req):
                        preparation.rebind(self.root, req, main)
                    check_basis()
                    op.update(request={**req, 'main': main, 'tools': main}, base=main, origin=None)
                    save()
                    return
            if op['origin'] is None:
                require(main == req['main'] and pair()[0] == req['expected']
                        and io.checksum(pw.pinned_record(req['expected'], job)) == req['record_sha256'],
                        'Arbeitsstand oder Main vor Ausführung verändert. Quellen aktualisieren.')
                raw = pw.pinned_record(req['expected'], job)
                prior = pw.bound_record(raw, job)
                require(prior.get('qualification') and all(current.qualification.documented(row)
                        for row in prior['qualification']['facts'].values()), 'Kandidatenqualifikation fehlt.')
                origin = work_refs.asset_role(prior['work_release'])
                pw.check_asset_access(db, origin)
                with writer_wait.measure('Kompatibilität'):
                    compatible(db, main, prior)
                op['origin'] = original(req, op['execution'])
                save()
            if main == req['main']:
                writer_wait.report('Quellen gebunden. Registrierung und Veröffentlichung vorbereiten.')
                result = remote.local_step5(self.root, req, auth, token)
                if 'raster_flow' in req['input']:
                    ws.ensure_objects(db, result['head'], result['work'])
                op.update(work=result['work'], product=result['head'], step='pull')
                # One reachability root per job, even while CI waits across GC.
                git.git(db, 'update-ref', '--no-deref', 'refs/pw-final/' + job, op['product'])
            else:
                # A confirmed atomic publication may have lost its response before Main advanced.
                work, product = git.remote_heads(db, work_ref, product_ref)
                require(work and product and remote.owner(work, parent=req['expected']) == reader.digest(req)
                        and remote.owner(product, parent=req['main']) == reader.digest(req),
                        'Ursprüngliche Publikation am alten Main nicht bestätigt.')
                completed = pw.bound_record(pw.pinned_record(work, job), job)
                require(completed['state'] == 'registered' and completed['integration']['commit'] == product,
                        'Arbeitsgeneration bestätigt die Produktlieferung nicht.')
                with preparation.writer(self.root, req):
                    preparation.finish_pair(self.root, req, main, work, product)
                pw.verify_published_assets(db, job, req['expected'], work, pw.pinned_record(work, job))
                op.update(work=work, product=product, step='pull')
            save()
            return
        marker = reader.digest(req)
        bound = dict(req, main=op['base'], product=op['product'], expected=op['work'], pr=op['pr'])
        if op['step'] in ('retire', 'retire-note', 'close-note'):
            op['phase'] = 'retire'
            require(scope == 'integrate' and op['merge'], 'Retirement benötigt bestätigte Integration.')
            read = lambda commit, job: GitSource(db, fetch_commit=lambda oid: git.git(
                db, 'fetch', '--no-tags', '--', git.REMOTE, oid)).read(commit, current.path(job))
            observed = pw.observe(db, 'retire', job, op['work'], pw.REPO, auth, read_record=read)
            remaining = {k: observed[k] for k in ('work_head', 'tag_anchor', 'release_id')}
            if op['step'] == 'close-note':
                require(not any(remaining.values()), 'Arbeitsgeneration nach Retirement wieder belegt.')
                final_pr.receipt(req, op, 'closure', closure_note(op, remaining))
                op['step'] = 'done'
            elif op['step'] == 'retire-note':
                final_pr.receipt(req, op, 'closure', closure_note(op, remaining))
                op['step'] = 'retire'
            else:
                try:
                    remote.retire(self.root, {**bound, 'main': main}, auth, token)
                except writer_wait.Contended:
                    raise
                except (ValueError, OSError, subprocess.SubprocessError):
                    op['step'] = 'retire-note'
                    save()
                    # A partial removal changes what the reviewer must see. Retry this same
                    # receipt on resume if either its observation or its update is interrupted.
                    latest = pw.observe(db, 'retire', job, op['work'], pw.REPO, auth, read_record=read)
                    final_pr.receipt(req, op, 'closure', closure_note(op, {k: latest[k] for k in remaining}))
                    raise
                op['step'] = 'close-note'
            save()
            return
        slot = prs.lookup(job)
        pr = pw.api('pulls/' + str(slot['number'])) if slot else None
        if pr and op['pr'] is None:
            # Recover a lost create response before binding any subsequent recovery request.
            reader.product_pr_identity(req, pr, op['product'], marker, reader.REPOSITORIES[pw.REPO])
            require(pr['state'] == 'open' and pr.get('draft') is True, 'Unerwarteter PR-Zustand.')
            op.update(pr=pr['number'])
            save()
        if pr and pr.get('merged'):
            op['phase'] = 'merge-read'
            require(scope == 'integrate' and op['pr'] == pr['number'], 'Unerwartete Integration.')
            reader.associated(bound, pr, op['product'], marker, merged=True, repository_id=reader.REPOSITORIES[pw.REPO])
            merge = pr['merge_commit_sha']
            ws.ensure_objects(db, main, merge, op['work'])
            ws.git(db, 'merge-base', '--is-ancestor', merge, main)
            source = GitSource(db)
            record = pw.bound_record(source.read(op['work'], current.path(job)), job)
            require(record['integration']['commit'] == op['product'] and all(current_delivery.same(
                current_delivery.from_source(source, commit, job), record['integration']['result'])
                for commit in (merge, main)), 'Integrierte Lieferung auf main weicht ab.')
            op.update(step='retire-note', merge=merge)
            save()
            return
        if op['recovery'] or main != op['base']:
            change = op['recovery']
            if change and change['main'] != main:
                work, product = git.remote_heads(db, work_ref, product_ref)
                if (work, product) != (op['work'], op['product']):
                    # A lost publication response can leave the prior pair on the remote.
                    # Its immutable originals must prove the pair before it becomes a predecessor.
                    require(work and product, 'Unvollständige Recoverypublikation.')
                    successor = pw.bound_record(pw.pinned_record(work, job), job)
                    proof = pw.api('git/commits/' + product)
                    reader.verify_pair(change, successor, pw.api('git/commits/' + work), proof,
                                       recovery.pair_originals(pw.api, change, proof), marker)
                    require(successor['integration']['commit'] == product, 'Fremder Recovery-Nachfolger.')
                    op.update(base=change['main'], product=product, work=work)
                op.update(recovery=None, ci=None)
                save()
            if not op['recovery']:
                op['recovery'] = reader.recovery_input(dict(format=reader.RECOVERY, operation='recover-step5',
                    repository=pw.REPO, job=job, expected=op['work'], main=main, tools=main, issue=None,
                    record_sha256=io.checksum(pw.pinned_record(op['work'], job)),
                    input=dict(product=op['product'], pr=op['pr'], origin_request=op['origin'])))
                save()
            change = op['recovery']
            report = recovery.inspect(self.root, change, auth)
            result = recovery.execute(self.root, change, report, auth, check_basis)
            op.update(base=change['main'], product=result['head'], work=result['work'], ci=None, recovery=None)
            save()
            return
        require(pair() == (op['work'], op['product']), 'Gebundene Arbeits- oder Produktgeneration verändert.')
        if not pr:
            require(op['pr'] is None, 'Gebundener Produkt-PR fehlt.')
            binding = pw.bound_record(pw.pinned_record(op['work'], job), job)['work_release']
            pr = prs.create_bound(db, bound, op['work'], op['product'], marker, binding)
        reader.associated(bound, pr, op['product'], marker, draft=scope == 'draft',
                          repository_id=reader.REPOSITORIES[pw.REPO])
        if op['pr'] is None or op['step'] == 'pull':
            created = pr.get('created_at')
            if isinstance(created, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', created):
                op['server_created'] = created
            op.update(pr=pr['number'], step='ci' if scope == 'integrate' else 'draft-note')
            save()
            return
        require((scope, op['step']) in (('integrate', 'ci'), ('draft', 'draft-note')), 'Befugnis für den Merge fehlt.')
        op['confirmed'] = 'source'
        with writer_wait.measure('CI'):
            ci = read_ci(op, bound, pr)
        op['confirmed'] = 'ci-validate'
        op['ci'] = {k: ci[k] for k in ('status', 'head', 'base', 'test_merge', 'run', 'attempt') if k in ci}
        save()
        rules = None
        if scope == 'integrate' and ci['status'] == 'checks-passed':
            op['phase'] = 'gate'
            rules = final_pr.merge_rules(bound, pr, ci)
        op['phase'] = 'receipt'
        cache = self.proofs.setdefault(job, {})
        note = delivery_note(db, req, op, ci, rules, cache)
        waiting = ci['status'] in ('missing-ci', 'pending', 'approval-or-start-pending')
        receipt = (op['pr'], op['product'], pr['draft'], note)
        if waiting and cache.get('receipt') == receipt:
            writer_wait.count('Bericht-Treffer')
        else:
            cache.pop('receipt', None)
            final_pr.receipt(req, op, 'delivery', note)
            if waiting:
                cache['receipt'] = receipt
        op['confirmed'] = 'receipt'
        if scope == 'draft':
            op['step'] = 'draft'
            save()
            return
        if ci['status'] != 'checks-passed':
            op['phase'] = 'ci-validate'
            require(ci['status'] in ('missing-ci', 'pending', 'approval-or-start-pending'),
                    'Pflichtprüfung blockiert den Merge: ' + ci['status'])
            return 'wait'
        op['phase'] = 'gate'
        check_basis()
        fresh = pw.api('pulls/' + str(pr['number']))
        reader.associated(bound, fresh, op['product'], marker, repository_id=reader.REPOSITORIES[pw.REPO])
        with writer_wait.measure('CI'):
            observed_ci = read_ci(op, bound, fresh)
        op['phase'] = 'gate'
        if observed_ci != ci or fresh['draft'] != pr['draft'] or fresh.get('merge_commit_sha') != pr.get('merge_commit_sha'):
            raise reader.CIChanged('Changed CI run or attempt; refresh the original reads')
        require(final_pr.merge_rules(bound, fresh, ci) == rules,
                'PR, Schutzregeln oder CI seit dem Lieferbericht verändert.')
        require(git.remote_heads(db, work_ref, product_ref) == (op['work'], op['product']),
                'Gebundene Arbeits- oder Produktgeneration verändert.')
        verify_generation(db, job, cache)
        check_basis()
        if pr['draft']:
            op['phase'] = 'ready'
            # Only an exact, same-generation readback can settle a lost mutation reply.
            try:
                ready(fresh)
            except (OSError, github_rest.Failure) as exc:
                if isinstance(exc, github_rest.Failure) and exc.kind != 'network':
                    raise
            observed = pw.api('pulls/' + str(pr['number']))
            reader.associated(bound, observed, op['product'], marker, repository_id=reader.REPOSITORIES[pw.REPO])
            require(observed['draft'] is False, 'Draftstatus nicht bestätigt.')
            op['confirmed'] = 'ready'
            save()
            return
        require(fresh['mergeable'] is True and fresh['mergeable_state'] == 'clean',
                'Repositoryregeln oder Mergefähigkeit sperren die Integration.')
        op['confirmed'] = 'gate'
        op['phase'] = 'merge'
        writer_wait.admit_mutation()
        try:
            with writer_wait.measure('Merge'):
                pw.api('pulls/' + str(pr['number']) + '/merge', 'PUT', dict(sha=op['product'], merge_method='squash'))
        except (OSError, github_rest.Failure) as exc:
            if isinstance(exc, github_rest.Failure) and exc.kind != 'network':
                raise
        op['phase'] = 'merge-read'
        actual = pw.api('pulls/' + str(pr['number']))
        reader.associated(bound, actual, op['product'], marker, merged=True,
                          repository_id=reader.REPOSITORIES[pw.REPO])
