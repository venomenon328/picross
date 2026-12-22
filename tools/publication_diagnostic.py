"""Closed public Git publication evidence; no mutation or recovery authority."""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
import json
import re
import subprocess
import sys

try:
    from . import work_refs
except ImportError:
    import work_refs

FORMAT = 'pw-publication-diagnostic/v1'
MARKER = 'PW-Publication-Failure: '
LIMIT = 4096
_SHA = re.compile(r'[0-9a-f]{40}\Z')
_JOB = r'pz-[a-z0-9][a-z0-9-]{0,59}'
_KINDS = (
    (r'refs/heads/content/pw/' + _JOB, 'work'),
    (r'refs/heads/content/integrate-' + _JOB, 'product'),
    (r'refs/heads/work-prod-control/job/[1-9][0-9]{0,15}/' + _JOB, 'job_claim'),
    (r'refs/heads/work-prod-control/catalog', 'catalog_claim'),
    (r'refs/heads/work-prod-control/remote/' + _JOB + r'/[0-9a-f]{64}', 'request'),
    (r'refs/heads/work-prod-control/remove/' + _JOB + r'/[0-9a-f]{64}', 'removal_request'),
    (r'refs/tags/work-prod-' + _JOB, 'asset_tag'),
    (r'refs/heads/(?:fix|feat|chore|docs)/[a-z0-9][a-z0-9-]{0,79}', 'development'),
)
FAILURES = {'generation_conflict', 'authentication', 'access_denied', 'non_fast_forward',
            'policy_rejected', 'other_rejection', 'transport_unconfirmed', 'readback_unconfirmed', 'unknown'}
_ACTIVE = ContextVar('publication_diagnostic', default=None)
_ERRORS = (ValueError, OSError, subprocess.SubprocessError)
_WRITES = {'step3', 'step4', 'step5', 'recover-step5', 'retire'}
_READS = {'inspect', 'inspect-product'}
_FOLLOW_UP_LIMIT = 2


def kind(ref):
    if isinstance(ref, str):
        return next((name for pattern, name in _KINDS if re.fullmatch(pattern, ref)), None)
    return None


def sha(value):
    return value is None or isinstance(value, str) and _SHA.fullmatch(value) is not None


def observation(state='not_read', value=None):
    return {'state': state, 'sha': value}


def operation(rows):
    if len(rows) == 2:
        by_kind = {kind(row['ref']): row for row in rows}
        if set(by_kind) == {'work', 'product'}:
            work, product = by_kind['work'], by_kind['product']
            if (work['ref'].split('/')[-1] == product['ref'].removeprefix('refs/heads/content/integrate-')
                    and work['expected'] and work['target'] and product['target']):
                return 'pair_publish'
        return None
    if len(rows) != 1:
        return None
    row = rows[0]
    name = kind(row['ref'])
    if name is None or row['expected'] is None and row['target'] is None:
        return None
    if name in ('job_claim', 'catalog_claim'):
        return name + ('_release' if row['target'] is None else '_acquire')
    return name + ('_remove' if row['target'] is None else '_publish')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def valid_observation(seen):
    return (type(seen) is dict and set(seen) == {'state', 'sha'}
            and seen['state'] in ('not_read', 'unreadable', 'absent', 'present')
            and sha(seen['sha']) and (seen['state'] == 'present') == (seen['sha'] is not None))


def unconfirmed_readback(row):
    return any(seen['state'] not in ('present', 'absent') or seen['sha'] != row['target']
               for seen in [row['after'], *row.get('follow_up', [])])


def valid(value):
    try:
        if type(value) is not dict or set(value) != {
                'format', 'repository', 'operation', 'dispatch', 'response', 'failure', 'refs'}:
            return False
        assets = work_refs.EXTERNAL_ASSETS
        repo = value['repository']
        if value['format'] != FORMAT or not (
                repo == work_refs.REPOSITORY or assets is not None and repo == assets.repository):
            return False
        if (value['dispatch'] not in ('planned', 'begun') or value['response'] not in ('none', 'success', 'failure')
                or value['failure'] not in FAILURES or
                value['dispatch'] == 'planned' and value['response'] != 'none'):
            return False
        rows = value['refs']
        if type(rows) is not list or not 1 <= len(rows) <= 2:
            return False
        for row in rows:
            if (type(row) is not dict or set(row) - {'follow_up'} != {'ref', 'expected', 'target', 'before', 'after'}
                    or kind(row['ref']) is None or not sha(row['expected']) or not sha(row['target'])
                    or repo != work_refs.REPOSITORY and kind(row['ref']) != 'asset_tag'
                    or not valid_observation(row['before']) or not valid_observation(row['after'])):
                return False
            if value['dispatch'] == 'planned' and row['after']['state'] != 'not_read':
                return False
            if 'follow_up' in row:
                later = row['follow_up']
                if (row['after']['state'] == 'not_read' or type(later) is not list
                        or not 1 <= len(later) <= _FOLLOW_UP_LIMIT
                        or any(not valid_observation(seen) or seen['state'] == 'not_read' for seen in later)):
                    return False
        if len({row['ref'] for row in rows}) != len(rows) or operation(rows) is None:
            return False
        if value['failure'] == 'generation_conflict':
            if value['dispatch'] == 'planned':
                if not any(row['before']['state'] in ('present', 'absent') and
                           row['before']['sha'] != row['expected'] for row in rows):
                    return False
            elif value['response'] != 'failure':
                return False
        if value['failure'] in ('authentication', 'access_denied', 'non_fast_forward',
                                'policy_rejected', 'other_rejection') and value['response'] != 'failure':
            return False
        if value['failure'] == 'transport_unconfirmed' and (
                value['dispatch'] != 'begun' or value['response'] == 'success'):
            return False
        if value['failure'] == 'readback_unconfirmed' and (
                value['response'] != 'success' or not any(unconfirmed_readback(row) for row in rows)):
            return False
        return value['operation'] == operation(rows) and len(encoded(value)) <= LIMIT
    except (TypeError, KeyError, ValueError, RecursionError):
        return False


def new(repository, specs):
    rows = [{'ref': ref, 'expected': expected, 'target': target,
             'before': observation(), 'after': observation()} for ref, expected, target in specs]
    value = {'format': FORMAT, 'repository': repository, 'operation': operation(rows),
             'dispatch': 'planned', 'response': 'none', 'failure': 'unknown', 'refs': rows}
    return value if valid(value) else None


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate diagnostic field')
            result[key] = value
        return result
    if not isinstance(raw, str) or len(raw) > LIMIT:
        return None
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return None


def classify(raw):
    """Recognize only explicit status forms, never project external text."""
    if type(raw) is not bytes or len(raw) > 32768:
        return 'unknown'
    try:
        message = raw.decode('utf-8')
    except UnicodeError:
        return 'unknown'
    if any(ord(c) < 32 and c not in '\n\r\t' for c in message):
        return 'unknown'
    reasons = set()
    for line in message.splitlines():
        status = re.fullmatch(r'\s*!\s+\[(?:remote )?rejected\]\s+[^\r\n]+ \(([^()\r\n]{1,256})\)', line)
        if status:
            reason = status[1].lower()
            if reason == 'atomic push failed':
                continue
            reasons.add({'stale info': 'generation_conflict', 'non-fast-forward': 'non_fast_forward',
                         'fetch first': 'other_rejection', 'protected branch hook declined': 'policy_rejected',
                         'repository rule violations': 'policy_rejected'}.get(reason, 'other_rejection'))
        elif re.fullmatch(r"(?:remote: )?(?:error: )?cannot lock ref '[^'\r\n]+': "
                          r'(?:reference already exists|is at [0-9a-f]{40} but expected [0-9a-f]{40})', line):
            reasons.add('generation_conflict')
        elif re.fullmatch(r"fatal: Authentication failed for '[^'\r\n]+'", line, re.I):
            reasons.add('authentication')
        elif match := re.fullmatch(r"fatal: unable to access '[^'\r\n]+': The requested URL returned error: (401|403)", line):
            reasons.add('authentication' if match[1] == '401' else 'access_denied')
        elif line == 'remote: Write access to repository not granted.':
            reasons.add('access_denied')
        elif line in ('fatal: the remote end hung up unexpectedly',
                      'send-pack: unexpected disconnect while reading sideband packet'):
            reasons.add('transport_unconfirmed')
    return reasons.pop() if len(reasons) == 1 else 'unknown'


def specs(value):
    return sorted((row['ref'], row['expected'] or '', row['target'] or '') for row in value['refs'])


def active():
    return _ACTIVE.get()


def failure(exc):
    value = getattr(exc, 'publication_diagnostic', None)
    return deepcopy(value) if valid(value) else None


@contextmanager
def scope(value):
    token = _ACTIVE.set(value)
    try:
        yield value
    except _ERRORS as exc:
        if value is not None:
            if value['dispatch'] == 'planned' and any(
                    row['before']['state'] in ('present', 'absent') and
                    row['before']['sha'] != row['expected'] for row in value['refs']):
                value['failure'] = 'generation_conflict'
            elif value['response'] == 'success' and any(unconfirmed_readback(row) for row in value['refs']):
                value['failure'] = 'readback_unconfirmed'
            if valid(value) and (not failure(exc) or getattr(exc, 'publication_diagnostic') is value):
                exc.publication_diagnostic = value
        raise
    finally:
        _ACTIVE.reset(token)


def dispatch(value, call, *args, **kwargs):
    if value is None:
        return call(*args, **kwargs)
    value['dispatch'] = 'begun'
    try:
        result = call(*args, **kwargs)
    except subprocess.CalledProcessError as exc:
        value['response'] = 'failure'
        value['failure'] = classify(exc.stderr)
        raise
    except (OSError, subprocess.TimeoutExpired):
        value['failure'] = 'transport_unconfirmed'
        raise
    value['response'] = 'success'
    return result


def observe(row, key, seen):
    if key == 'before' or row['after']['state'] == 'not_read':
        row[key] = seen
    else:
        later = row.setdefault('follow_up', [])
        if len(later) < _FOLLOW_UP_LIMIT:
            later.append(seen)


def readback(repository, ref, call):
    value = active()
    if value is None:
        value = getattr(sys.exception(), 'publication_diagnostic', None)
    if not valid(value) or value['repository'] != repository:
        return call()
    rows = [row for row in value['refs'] if row['ref'] == ref]
    if not rows:
        return call()
    key = 'after' if value['dispatch'] == 'begun' else 'before'
    try:
        result = call()
    except _ERRORS as exc:
        observe(rows[0], key, observation('unreadable'))
        if valid(value):
            exc.publication_diagnostic = value
        raise
    observe(rows[0], key, observation('absent' if result is None else 'present', result))
    return result


def readback_many(repository, refs, call):
    """Record each bound ref of one bundled advertisement like a separate readback.

    `call` returns {ref: oid, None or an exception}. A ref with an exception is
    recorded as unreadable; the first such exception is raised afterwards.
    """
    value = active()
    if value is None:
        value = getattr(sys.exception(), 'publication_diagnostic', None)
    tracked = valid(value) and value['repository'] == repository
    key = 'after' if tracked and value['dispatch'] == 'begun' else 'before'
    rows = {}
    if tracked:
        for ref in refs:
            found = [row for row in value['refs'] if row['ref'] == ref]
            if found:
                rows[ref] = found[0]
    try:
        results = call()
    except _ERRORS as exc:
        for row in rows.values():
            observe(row, key, observation('unreadable'))
        if rows and valid(value):
            exc.publication_diagnostic = value
        raise
    failure = None
    for ref in refs:
        result = results[ref]
        if isinstance(result, Exception):
            failure = failure or result
            seen = observation('unreadable')
        else:
            seen = observation('absent' if result is None else 'present', result)
        if ref in rows:
            observe(rows[ref], key, seen)
    if failure is not None:
        if rows and valid(value):
            failure.publication_diagnostic = value
        raise failure
    return results


def for_request(value, req, binding, *, action, mode, phase):
    """Limit a worker report to the mutations of its actual request stage."""
    if mode not in ('execute', 'preflight') or not valid(value):
        return False
    try:
        op = req['operation']
        mutation = value['operation']
        rows = {kind(row['ref']): row for row in value['refs']}
        if mutation == 'request_remove':
            if action == 'inspect-ack':
                allowed = phase == 'inspect-ack' and (op in _READS or
                           mode == 'execute' and op in ('step3', 'step4') and 'delivery' in req)
            else:
                allowed = action == 'worker' and phase == 'acknowledgment' and op in _WRITES | {'status'}
            row = rows['request']
            return allowed and row['ref'] == binding['ref'] and row['expected'] == binding['commit']
        if action != 'worker' or mode != 'execute' or phase != 'publication' or op not in _WRITES:
            return False

        if op == 'step3' and 'diagnosis' in req['input']:
            return False
        job = req['job']
        refs = {'work': 'refs/heads/content/pw/' + job, 'product': 'refs/heads/content/integrate-' + job,
                'job_claim': 'refs/heads/work-prod-control/job/' + str(binding['repository_id']) + '/' + job,
                'catalog_claim': 'refs/heads/work-prod-control/catalog', 'asset_tag': 'refs/tags/work-prod-' + job}
        if any(row['ref'] != refs.get(name) for name, row in rows.items()):
            return False
        if mutation in ('job_claim_acquire', 'catalog_claim_acquire'):
            return value['refs'][0]['expected'] is None
        if mutation in ('job_claim_release', 'catalog_claim_release'):
            return True
        if op == 'retire':
            if mutation == 'asset_tag_remove':
                assets = work_refs.EXTERNAL_ASSETS
                return (value['repository'] == work_refs.REPOSITORY or
                        assets is not None and rows['asset_tag']['expected'] == assets.anchor)
            return mutation == 'work_remove' and rows['work']['expected'] == req['expected']
        if mutation == 'work_publish' and op in ('step3', 'step4'):
            row = rows['work']
            return row['expected'] == req['expected'] and row['target'] != row['expected']
        if mutation != 'pair_publish' or op not in ('step5', 'recover-step5'):
            return False
        work, product = rows['work'], rows['product']
        previous = req['input']['product'] if op == 'recover-step5' else None
        return (work['expected'] == req['expected'] and work['target'] != work['expected']
                and product['expected'] == previous and product['target'] != previous)
    except (TypeError, KeyError, ValueError):
        return False
