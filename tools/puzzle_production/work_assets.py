"""Read published production originals by an immutable GitHub asset identity."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import re
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from . import current_content as content
from tools import work_refs
from . import github_rest
from .authoring_package import require, ID
from .contract import exact_keys

FORMAT = 'picross-authoring-current-v2'
REPOSITORY = github_rest.REPOSITORY
API = github_rest.API
FIELDS = {'repository', 'job', 'release_id', 'asset_id'}


def local_ref(ref):
    return {k: ref[k] for k in ('file', 'bytes', 'sha256')}


def validate(ref, job, limit, *, origin=None):
    exact_keys(ref, {'file', 'bytes', 'sha256', 'asset'})
    content.reference(local_ref(ref), limit=limit)
    identity = ref['asset']
    exact_keys(identity, FIELDS)
    require(identity['repository'] == (origin.repository if origin else REPOSITORY) and identity['job'] == job and ID.fullmatch(job)
            and ref['file'].startswith('content/authoring/' + job + '/')
            and ref['file'].split('/')[-1] not in ('record.json', '.current-operation.json'),
            'Foreign production asset')
    for key in ('release_id', 'asset_id'):
        require(type(identity[key]) is int and 0 < identity[key] < 2**63, 'Invalid release/asset identity')


class AssetRedirect(HTTPRedirectHandler):
    def __init__(self, origin=None):
        self.origin = origin

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        require(url.scheme == 'https' and url.netloc == 'release-assets.githubusercontent.com',
                'Unexpected asset redirect')
        if self.origin:
            prefix = '/github-production-release-asset/' + str(self.origin.repository_id) + '/'
            require(url.path.startswith(prefix) and re.fullmatch(r'[A-Za-z0-9_-]+', url.path[len(prefix):]),
                    'Foreign asset redirect repository')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(path, limit, *, binary=False, origin=None, anonymous=False):
    # A byte request is derived from a validated release row and a hash-based
    # name. Browser downloads do not consume one API request per offered file.
    headers = {'Accept': 'application/octet-stream' if binary else 'application/vnd.github+json',
               'Accept-Encoding': 'identity', 'User-Agent': 'picross-work-assets'}
    repository = REPOSITORY
    api = API
    options = {}
    if origin is not None:
        require(origin == work_refs.external_assets(), 'Unbound original reader')
        repository = origin.repository
        api = 'https://api.github.com/repos/' + repository
        options['origin'] = origin
        if not binary and not anonymous:
            options['token'] = github_rest.asset_metadata_token(origin)
    deadline = time.monotonic() + 60
    if binary and path.startswith('/releases/assets/'):
        with github_rest.open_api(api + path, headers, timeout=10, redirect=AssetRedirect(origin), **options) as response:
            return _read_response(response, limit, deadline)
    if binary:
        request = Request('https://github.com/' + repository + path, headers=headers)
        with github_rest.transport_errors():
            with build_opener(ProxyHandler({}), AssetRedirect(origin)).open(request, timeout=10) as response:
                return _read_response(response, limit, deadline)
    with github_rest.open_api(api + path, headers, timeout=10, **options) as response:
        return _read_response(response, limit, deadline)


def _read_response(response, limit, deadline):
    result = bytearray()
    while len(result) <= limit and time.monotonic() < deadline:
        part = response.read(min(65536, limit + 1 - len(result)))
        if not part:
            return bytes(result)
        result.extend(part)
    raise ValueError('Production asset exceeds its byte/time budget')


def cache_key(tag, release_id, origin):
    return (origin.repository if origin else REPOSITORY, origin.repository_id if origin else None,
            origin.anchor if origin else None, tag, release_id)


_originals = ContextVar('pw_local_originals', default=None)


@contextmanager
def local_originals(root, references, *, verified=None, anchor=None):
    """Allow only pinned inputs. A local request may also share verified physical bytes."""
    known = {r['file']: r for r in references if 'asset' in r}
    token = _originals.set((root, known, verified, anchor))
    try:
        yield
    finally:
        _originals.reset(token)


def read(ref, limit, *, releases=None):
    return _read(ref, limit, get, releases=releases)


def _read(ref, limit, transport, *, releases=None):
    ident = ref['asset']
    origin = None if ident['repository'] == REPOSITORY else work_refs.external_assets()
    validate(ref, ident['job'], limit, origin=origin)
    def fetch(path, budget, **options):
        if origin is not None:
            options['origin'] = origin
        return transport(path, budget, **options)
    tag = 'work-prod-' + ident['job']
    releases = {} if releases is None else releases
    key = cache_key(tag, ident['release_id'], origin)
    if key not in releases:
        if origin:
            info = json.loads(fetch('', 1024**2))
            require(info.get('full_name') == origin.repository and type(info.get('id')) is int
                    and info['id'] == origin.repository_id, 'Different original repository identity')
            tag_ref = json.loads(fetch('/git/ref/tags/' + tag, 65536))
            require(tag_ref.get('ref') == 'refs/tags/' + tag and tag_ref.get('object', {}).get('type') == 'commit'
                    and tag_ref['object']['sha'] == origin.anchor, 'Different original tag anchor')
        releases[key] = json.loads(fetch('/releases/tags/' + tag, 4 * 1024**2))
    release = releases[key]
    require(release['id'] == ident['release_id'] and release['tag_name'] == 'work-prod-' + ident['job']
            and release['prerelease'] and not release['draft'], 'Original work release missing')
    if origin:
        require(release['target_commitish'] == origin.anchor, 'Different asset anchor')
    rows = [a for a in release['assets'] if a['id'] == ident['asset_id']]
    if not rows:
        # GitHub may cache the tag response across an upload. A new physical ID
        # has a distinct metadata lookup; never substitute a similarly named file.
        fresh = json.loads(fetch('/releases/tags/' + tag + '?asset_id=' + str(ident['asset_id']), 4 * 1024**2))
        require(fresh['id'] == release['id'] and fresh['tag_name'] == tag and fresh['prerelease']
                and not fresh['draft'] and (not origin or fresh['target_commitish'] == origin.anchor), 'Work release changed')
        releases[key] = fresh
        rows = [a for a in fresh['assets'] if a['id'] == ident['asset_id']]
    require(len(rows) == 1 and rows[0]['size'] == ref['bytes'] and rows[0]['state'] == 'uploaded',
            'Original asset missing from bound release')
    name = 'original-' + ref['sha256']
    require(rows[0]['name'] == name, 'Unexpected physical asset name')
    if not origin and github_rest.publisher_token():
        path = '/releases/assets/' + str(ident['asset_id'])
    else:
        path = '/releases/download/' + tag + '/' + name
    local = _originals.get()
    raw = None
    physical = None
    if local:
        root, known, verified, anchor = local
        pinned = known.get(ref['file']) == ref
        if pinned or verified is not None:
            require(rows[0].get('digest') in (None, 'sha256:' + ref['sha256']), 'Different original digest')
        if verified is not None:
            require(releases[key].get('target_commitish') == anchor, 'Different original release anchor')
            if pinned:
                physical = (key, anchor, ident['asset_id'], ref['bytes'], ref['sha256'])
        if pinned and root is not None:
            from . import catalog_io
            raw = catalog_io.read(root, ref['file'], ref['bytes'], missing=True)
        if raw is None and physical is not None:
            raw = verified.get(physical)
            # Two roles can name one upload. Consider only paths bound to
            # that exact asset by this predecessor, even on partial loss.
            if raw is None and root is not None:
                for other in known.values():
                    if (other != ref and other['asset'] == ident and other['sha256'] == ref['sha256']
                            and other['bytes'] == ref['bytes']):
                        raw = catalog_io.read(root, other['file'], ref['bytes'], missing=True)
                        if raw is not None:
                            break
    if local is None:
        raw = fetch(path, ref['bytes'], binary=True)
    elif raw is None:
        from . import writer_wait
        with writer_wait.measure('Download'):
            raw = fetch(path, ref['bytes'], binary=True)
        writer_wait.count('Bytes', len(raw))
    else:
        from . import writer_wait
        require(content.ref(ref['file'], raw) == local_ref(ref), 'Local original changed')
        writer_wait.count('Original-Treffer')
    require(content.ref(ref['file'], raw) == local_ref(ref), 'Original asset bytes differ')
    if physical is not None:
        verified[physical] = raw
    return raw
