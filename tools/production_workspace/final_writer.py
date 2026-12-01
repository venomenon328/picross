"""Installed Step 5 operations over the shared PW-LOCAL store."""
from copy import deepcopy
from datetime import datetime, timezone
import sys

from tools import production_remote as remote, production_remote_pr as prs, production_remote_reader as reader
from tools import production_recovery as recovery, work_refs
from tools.puzzle_production import current_delivery, github_rest
from tools.puzzle_production.contract import exact_keys
from .sources import GitSource

pw, ws, git, current, io, require = remote.pw, remote.ws, remote.git, remote.current, remote.io, remote.require
SCOPES = {'draft', 'integrate'}


def decision(job, record, main, head, checksum, choice, scope, auth, edits):
    require(scope in SCOPES and auth in ('gh', 'env'), 'Ausführung und Anmeldung ausdrücklich wählen.')
    require(record['puzzle_id'] == job and record['operation'] == 'production' and
            record['format'] in (current.findings.PUBLISHED, current.findings.PUBLISHED_V4) and
            record['state'] in ('background_review', 'content_ready', 'editorially_approved') and
            record['test_only'] is work_refs.FIXTURE and record.get('qualification'),
            'Qualifizierter veröffentlichter Schritt-5-Auftrag erforderlich.')
    require(record['selected']['background'] in (None, choice), 'Hintergrundwahl ist bereits gebunden.')
    require(choice in ('none', 'standard') or any(a['role'] == 'background' and a['id'] == choice
            for a in record['assets']), 'Unbekannte Hintergrundwahl.')
    draft = deepcopy(record)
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
        input=dict(background=choice, decisions=decisions, finding_decisions=findings)))
    return dict(format='pw-local-final-v1', request=request, execution=dict(scope=scope, **declaration),
                auth=auth, step='publish', origin=None, work=None, product=None, base=main,
                pr=None, ci=None, recovery=None, merge=None)


def origin_message(req, execution):
    return 'PW local final v1\n\n' + reader.canonical({'request': req, 'execution': execution})


def original(req, execution):
    # A data-only commit on the unchanged tree. It has no trigger ref and cannot dispatch a second worker.
    basis = pw.api('git/commits/' + req['main'])
    require(basis['sha'] == req['main'], 'Andere Mainbasis.')
    identity = {'name': 'Picross PW', 'email': 'pw@picross.invalid', 'date': execution['timestamp_utc']}
    message = origin_message(req, execution)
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
    result = github_rest.ready_for_review(pr['node_id'])
    require(not result.get('errors') and result['data']['markPullRequestReadyForReview']['pullRequest'] ==
            {'id': pr['node_id'], 'isDraft': False}, 'Draftstatus nicht bestätigt.')


def compatible(db, main, record):
    """Check the data generation and installed writer contracts without importing checkout code."""
    cutover = ('90357a1fe85476ce2fb7cee36d26c07078805fc9' if work_refs.FIXTURE else
               'd63f0465263f072d3965e813a60bb806eb51872e')
    git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, main, record['source_commit'])
    ws.git(db, 'merge-base', '--is-ancestor', cutover, record['source_commit'])
    ws.git(db, 'merge-base', '--is-ancestor', record['source_commit'], main)
    if getattr(sys, 'frozen', False):
        from .runtime import build_id
        from .payload import PW_WRITER_MODULES
        build = remote.check_commit(build_id())
        git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, build)
        paths = ['tools/production_workspace/final.py', 'tools/production_workspace/final_writer.py',
                 'tools/work_refs.py', 'tools/puzzle_production', *sorted(n.replace('.', '/') + '.py'
                 for n in PW_WRITER_MODULES)]
        require(not git.git(db, 'diff', '--name-only', build, main, '--', *paths),
                'Der installierte Schlusswriter ist veraltet. Verifiziertes PW-Update ausführen.')


class Writer:
    def __init__(self, state):
        self.root = state / 'import-writer'

    def advance(self, op, save):
        req, authority = op['request'], op['execution']
        require(op['format'] == 'pw-local-final-v1' and req['repository'] == pw.REPO and
                authority['scope'] in SCOPES, 'Ungültige lokale Operationsbindung.')
        remote.request(req)
        token = pw.select_token(op['auth'])
        self.root.mkdir(exist_ok=True)
        with pw.publisher_auth(op['auth'], token), current.qualification.operation():
            metadata = pw.api('')
            require(metadata['id'] == reader.REPOSITORIES[pw.REPO] and metadata['full_name'] == pw.REPO and
                    metadata['permissions'].get('push') is True, 'Schreibzugriff auf das gebundene Repository fehlt.')
            _, db = ws.store_for(self.root, pw.REPO)
            return self._advance(op, save, db, token)

    def _advance(self, op, save, db, token):
        req, auth, scope = op['request'], op['auth'], op['execution']['scope']
        job = req['job']
        main = git.remote_head(db, 'refs/heads/main')
        require(main, 'Main konnte nicht gelesen werden.')
        def check_main():
            require(git.remote_head(db, 'refs/heads/main') == main, 'Main ist fortgeschritten. Fortsetzen.')
        if op['origin']:
            evidence = pw.api('git/commits/' + op['origin'])
            reader.commit_parents(evidence, op['origin'], [req['main']])
            require(evidence['message'] == origin_message(req, op['execution']), 'Abweichender Schlussauftrag.')
        if op['step'] == 'publish':
            if op['origin'] is None:
                require(main == req['main'] and git.remote_head(db, 'refs/heads/content/pw/' + job) == req['expected']
                        and io.checksum(pw.remote_record(req['expected'], job)) == req['record_sha256'],
                        'Arbeitsstand oder Main vor Ausführung verändert. Quellen aktualisieren.')
                raw = pw.remote_record(req['expected'], job)
                prior = pw.bound_record(raw, job)
                require(prior.get('qualification') and all(current.qualification.documented(row)
                        for row in prior['qualification']['facts'].values()), 'Kandidatenqualifikation fehlt.')
                compatible(db, main, prior)
                op['origin'] = original(req, op['execution'])
                save()
            if main == req['main']:
                result = remote.local_step5(self.root, req, auth, token, check_main)
                op.update(work=result['work'], product=result['head'], step='pull')
            else:
                # A confirmed atomic publication may have lost its response before Main advanced.
                work = git.remote_head(db, 'refs/heads/content/pw/' + job)
                product = git.remote_head(db, 'refs/heads/' + prs.product_branch(job))
                require(work and product and remote.owner(work, parent=req['expected']) == reader.digest(req)
                        and remote.owner(product, parent=req['main']) == reader.digest(req),
                        'Ursprüngliche Publikation am alten Main nicht bestätigt.')
                op.update(work=work, product=product, step='pull')
            save()
            return
        marker = reader.digest(req)
        bound = dict(req, main=op['base'], product=op['product'], expected=op['work'], pr=op['pr'])
        if op['step'] == 'retire':
            require(scope == 'integrate' and op['merge'], 'Retirement benötigt bestätigte Integration.')
            remote.retire(self.root, {**bound, 'main': main}, auth, token)
            op['step'] = 'done'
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
            require(scope == 'integrate' and op['pr'] == pr['number'], 'Unerwartete Integration.')
            reader.associated(bound, pr, op['product'], marker, merged=True, repository_id=reader.REPOSITORIES[pw.REPO])
            merge = pr['merge_commit_sha']
            git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, main, merge, op['work'])
            ws.git(db, 'merge-base', '--is-ancestor', merge, main)
            source = GitSource(db)
            record = pw.bound_record(source.read(op['work'], current.path(job)), job)
            require(record['integration']['commit'] == op['product'] and all(current_delivery.same(
                current_delivery.from_source(source, commit, job), record['integration']['result'])
                for commit in (merge, main)), 'Integrierte Lieferung auf main weicht ab.')
            op.update(step='retire', merge=merge)
            save()
            return
        if op['recovery'] or main != op['base']:
            change = op['recovery']
            if change and change['main'] != main:
                work = git.remote_head(db, 'refs/heads/content/pw/' + job)
                product = git.remote_head(db, 'refs/heads/' + prs.product_branch(job))
                if (work, product) != (op['work'], op['product']):
                    # A lost publication response can leave the prior pair on the remote.
                    # Its immutable originals must prove the pair before it becomes a predecessor.
                    require(work and product, 'Unvollständige Recoverypublikation.')
                    successor = pw.bound_record(pw.remote_record(work, job), job)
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
                    record_sha256=io.checksum(pw.remote_record(op['work'], job)),
                    input=dict(product=op['product'], pr=op['pr'], origin_request=op['origin'])))
                save()
            change = op['recovery']
            report = recovery.inspect(self.root, change, auth)
            result = recovery.execute(self.root, change, report, auth, check_main)
            op.update(base=change['main'], product=result['head'], work=result['work'], ci=None, recovery=None)
            save()
            return
        require(git.remote_head(db, 'refs/heads/content/pw/' + job) == op['work'] and
                git.remote_head(db, 'refs/heads/' + prs.product_branch(job)) == op['product'],
                'Gebundene Arbeits- oder Produktgeneration verändert.')
        if not pr:
            require(op['pr'] is None, 'Gebundener Produkt-PR fehlt.')
            pr = prs.product_pr(bound, op['product'], marker, create=True)
        reader.associated(bound, pr, op['product'], marker, draft=scope == 'draft',
                          repository_id=reader.REPOSITORIES[pw.REPO])
        if op['pr'] is None or op['step'] == 'pull':
            op.update(pr=pr['number'], step='ci' if scope == 'integrate' else 'draft')
            save()
            return
        require(scope == 'integrate' and op['step'] == 'ci', 'Befugnis für den Merge fehlt.')
        ci = prs.ci_status(bound, pr, remote.workflow(prs.WORKFLOW), recovered=True)
        op['ci'] = {k: ci[k] for k in ('status', 'head', 'base', 'test_merge', 'run', 'attempt') if k in ci}
        save()
        if ci['status'] != 'checks-passed':
            require(ci['status'] in ('missing-ci', 'pending', 'approval-or-start-pending'),
                    'Pflichtprüfung blockiert den Merge: ' + ci['status'])
            return 'wait'
        check_main()
        if pr['draft']:
            ready(pr)
            return
        require(pr['mergeable'] is True and pr['mergeable_state'] == 'clean',
                'Repositoryregeln oder Mergefähigkeit sperren die Integration.')
        pw.api('pulls/' + str(pr['number']) + '/merge', 'PUT', dict(sha=op['product'], merge_method='squash'))
        # Even a successful PUT is followed by the same independent readback as a lost response.
