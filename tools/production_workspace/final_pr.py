"""Fresh GitHub merge gates and read-back receipts for the bound Step 5 PR."""
from urllib.parse import quote

from tools import production_remote_reader as reader, work_publish as pw
from tools.puzzle_production import github_rest, writer_wait
from tools.puzzle_production.authoring_package import require


def pages(path):
    rows = []
    for page in range(1, 21):
        chunk = pw.api(f'{path}?per_page=100&page={page}')
        require(isinstance(chunk, list), 'Unvollständige GitHub-Liste.')
        rows.extend(chunk)
        if len(chunk) < 100:
            return rows
    raise ValueError('GitHub-Liste unvollständig. Vor dem Fortsetzen prüfen.')


def required_checks(settings):
    checks = {(row['context'], row.get('app_id') or row.get('integration_id'))
              for row in settings.get('checks', settings.get('required_status_checks', []))}
    return checks | {(name, None) for name in settings.get('contexts', [])
                     if not any(context == name for context, _ in checks)}


def check_context(sha, name, app):
    runs = pw.api(f'commits/{sha}/check-runs?filter=latest&per_page=100&check_name=' + quote(name, safe=''))
    require(len(runs['check_runs']) == runs['total_count'], 'Check-Liste unvollständig: ' + name)
    matches = [r for r in runs['check_runs'] if r['name'] == name and
               (app in (None, -1) or r['app']['id'] == app)]
    require(all(r['head_sha'] == sha for r in matches), 'Fremder Check-Head: ' + name)
    results = [r['status'] == 'completed' and r['conclusion'] in ('success', 'neutral', 'skipped') for r in matches]
    statuses = pw.api(f'commits/{sha}/status?per_page=100')
    require(statuses['sha'] == sha and len(statuses['statuses']) == statuses['total_count'],
            'Commitstatus-Liste unvollständig.')
    for row in statuses['statuses']:
        if row['context'] == name:
            results.append(row['state'] == 'success' and (app in (None, -1) or bool(matches)))
    return results


def resolved_threads(pr, ci):
    cursor = None
    for _ in range(20):
        reply = github_rest.review_threads(pr['node_id'], cursor)
        require(not reply.get('errors'), 'Reviewdiskussionen unvollständig.')
        node = reply['data']['node']
        require(node['id'] == pr['node_id'] and node['baseRefOid'] == ci['base'] and
                node['headRefOid'] == ci['head'], 'Reviewdiskussionen gehören zu einem anderen PR-Stand.')
        threads = node['reviewThreads']
        require(all(row['isResolved'] is True for row in threads['nodes']), 'Offene erforderliche Reviewdiskussion.')
        page = threads['pageInfo']
        if page['hasNextPage'] is False:
            return
        require(page['endCursor'] and page['endCursor'] != cursor, 'Reviewdiskussionen unvollständig.')
        cursor = page['endCursor']
    raise ValueError('Reviewdiskussionen unvollständig.')


def merge_rules(req, pr, ci):
    name = 'main'
    branch = pw.api('branches/main')
    require(branch['name'] == name and type(branch['protected']) is bool, 'Branchobjekt stimmt nicht mit der geprüften Basis überein.')
    reader.same_base(branch['commit']['sha'], req['main'])
    rules = pages('rules/branches/main')
    reply = github_rest.pull_gate(pr['node_id'])
    require(not reply.get('errors'), 'PR- oder Schutzregeln nicht vollständig lesbar.')
    gate = reply['data']['node']
    require(gate and gate['id'] == pr['node_id'] and gate['number'] == pr['number'] and
            gate['repository']['nameWithOwner'] == req['repository'] and gate['baseRefName'] == name and
            gate['headRefOid'] == ci['head'] == pr['head']['sha'] and
            ci['base'] == req['main'],
            'PR-Schutzprüfung gehört zu einem anderen Head, Testmerge oder Basisstand.')
    reader.same_base(gate['baseRefOid'], req['main'])
    require(ci['test_merge'] == pr['merge_commit_sha'], 'PR-Schutzprüfung gehört zu einem anderen Testmerge.')
    classic = gate['baseRef']['branchProtectionRule']
    require(not branch['protected'] or classic or rules, 'Gemeldeter Branchschutz nicht auflösbar.')
    checks = required_checks(branch['protection']['required_status_checks'])
    approvals = False
    discussions = False
    if classic:
        protection = pw.api('branches/main/protection')
        checks.update(required_checks(protection.get('required_status_checks') or {}))
        discussions = protection.get('required_conversation_resolution', {}).get('enabled', False)
        review = protection.get('required_pull_request_reviews', {})
        approvals = any(review.get(k) for k in ('required_approving_review_count', 'require_code_owner_reviews',
                                                'require_last_push_approval'))
        require(not protection.get('lock_branch', {}).get('enabled') and not protection.get('restrictions'),
                'Branch gesperrt oder Schreibbeschränkung erfordert gesonderten Nachweis.')
    if pr.get('draft'):
        # Drafts can be blocked precisely because they are drafts. Bind the
        # policy now and evaluate merge eligibility on the subsequent turn.
        return dict(draft=True, policy=reader.digest([branch['protection'], rules, classic,
                    protection if classic else None, gate['reviewDecision']]))
    kinds = []
    sources = []
    for rule in rules:
        kind = rule['type']
        kinds.append(kind)
        sources.append((kind, rule.get('ruleset_id'), rule.get('ruleset_source')))
        options = rule.get('parameters', {})
        if kind == 'required_status_checks':
            checks.update(required_checks(options))
        elif kind == 'pull_request':
            require('squash' in options.get('allowed_merge_methods', ['squash']), 'Squash durch Ruleset gesperrt.')
            discussions |= options.get('required_review_thread_resolution', False)
            approvals |= any(options.get(k) for k in ('required_approving_review_count', 'require_code_owner_review',
                                                      'require_last_push_approval', 'required_reviewers'))
        else:
            require(kind in ('creation', 'deletion', 'non_fast_forward', 'required_linear_history'),
                    f'Zusätzliche Schutzregel {kind} (Ruleset {rule.get("ruleset_id")}) gesondert klären.')
    authority = f"Branchschutz {classic}, Rulesets {sources}"
    require(not approvals or gate['reviewDecision'] == 'APPROVED', 'Erforderliche PR-Freigabe fehlt. ' + authority)
    if discussions:
        resolved_threads(pr, ci)
    for context, app in checks:
        results = check_context(ci['test_merge'], context, app) or check_context(ci['head'], context, app)
        require(results and all(results), 'Zusätzlicher Pflichtcheck fehlt oder blockiert: ' + context)
    require(gate['mergeable'] == 'MERGEABLE' and gate['mergeStateStatus'] == 'CLEAN' and
            gate['reviewDecision'] in (None, 'APPROVED'),
            f"GitHub: {gate['mergeable']}, {gate['mergeStateStatus']}, Review {gate['reviewDecision']}. {authority}")
    return dict(protected=branch['protected'], classic=classic['id'] if classic else None, rules=sorted(kinds),
                sources=sorted(sources, key=repr), discussions=bool(discussions),
                checks=sorted({n for n, _ in checks}), review=gate['reviewDecision'], mergeability='CLEAN')


def receipt(req, op, kind, message):
    """Reuse the authenticated actor's receipt after a lost response or a restart."""
    pr = pw.api('pulls/' + str(op['pr']))
    reader.associated({**req, 'main': op['base'], 'pr': op['pr']}, pr, op['product'], reader.digest(req),
                      merged=bool(op['merge']), repository_id=reader.REPOSITORIES[req['repository']])
    if op['merge']:
        require(pr['merge_commit_sha'] == op['merge'], 'Abschluss gehört zu einem anderen Merge.')
    marker = f'<!-- pw-final-report/v1 {kind} {op["origin"]} {op["product"]} -->'
    body = marker + '\n' + message
    path = f'issues/{op["pr"]}/comments'
    actor = github_rest.viewer_login()
    def read():
        found = [c for c in pages(path) if c['body'].splitlines()[:1] == [marker] and c['user']['login'] == actor]
        require(len(found) <= 1, 'Mehrdeutige Abschlussmitteilung im Produkt-PR.')
        return found[0] if found else None
    prior = read()
    if prior and prior['body'] == body:
        return
    writer_wait.admit_mutation()
    try:
        if prior:
            pw.api('issues/comments/' + str(prior['id']), 'PATCH', {'body': body})
        else:
            pw.api(path, 'POST', {'body': body})
    except (OSError, github_rest.Failure) as exc:
        if isinstance(exc, github_rest.Failure) and exc.kind != 'network':
            raise
        # A dropped response can follow a successful write. Only adopt the exact receipt.
        saved = read()
        if not saved or saved['body'] != body or (prior and saved['id'] != prior['id']):
            raise
        return
    saved = read()
    require(saved and saved['body'] == body and (not prior or saved['id'] == prior['id']),
            'Gebundene PR-Mitteilung noch nicht bestätigt.')
