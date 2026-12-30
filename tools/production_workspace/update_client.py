"""Bounded reads from the public GitHub update channel."""
from io import BytesIO
from tools import app_products
from tools.app_products import PG, PW
import hashlib
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .release import version_tuple
from .release_manifest import REPOSITORY, SizeLimit, check_sizes, require, strict_json
from . import update_verifier as verifier
from .update_storage import no_links

def repository_url(app):
    return 'https://api.github.com/repos/' + repository_name(app)


def repository_name(app):
    return app.distribution.repository if app.distribution else REPOSITORY


def repository_page(app):
    return 'https://github.com/' + repository_name(app)


def download_prefix(app):
    return repository_page(app) + '/releases/download/'


API = repository_url(PW) + '/releases'
DOWNLOAD = download_prefix(PW)
PAGE_LIMIT = 4
PAGE_BYTES = 4 * 1024 * 1024


class Cancelled(ValueError):
    pass


class InstallationMismatch(ValueError):
    pass


class UpdateTooLarge(ValueError):
    """An authenticated newer release that only a manual installation can provide."""
    def __init__(self, version):
        super().__init__('Authenticated update exceeds the client size limits')
        self.version = version


def checkpoint(cancel, deadline):
    if cancel.is_set():
        raise Cancelled('Update abgebrochen.')
    if time.monotonic() > deadline:
        raise TimeoutError('Update time budget exceeded')


def allowed_url(url, *, initial):
    p = urllib.parse.urlsplit(url)
    require(p.scheme == 'https' and p.port in (None, 443) and not p.username and not p.password and
            not p.fragment and not re.search(r'[\s\x00-\x1f\x7f\\]', url), 'Untrusted update URL')
    if initial:
        require(url == initial, 'Update source changed')
        return
    require(p.hostname == 'release-assets.githubusercontent.com' and
            re.fullmatch(r'/github-production-release-asset/[0-9]+/[A-Za-z0-9-]+', p.path),
            'Untrusted release redirect')


class Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 2
    max_repeats = 1

    def __init__(self, app):
        self.download = download_prefix(app)

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        require(request.full_url.startswith(self.download) or
                urllib.parse.urlsplit(request.full_url).hostname == 'release-assets.githubusercontent.com',
                'Release API redirect rejected')
        allowed_url(newurl, initial=None)
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def update_https():
    """Only Windows ROOT anchors. Never promote cached CA intermediates to trust anchors."""
    if sys.platform != 'win32':
        return urllib.request.HTTPSHandler(context=ssl.create_default_context())
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # Keep the strict validation enabled by the packaged Python 3.13 default.
    context.verify_flags |= ssl.VERIFY_X509_STRICT
    purpose = ssl.Purpose.SERVER_AUTH.oid
    roots = [ssl.DER_cert_to_PEM_cert(der) for der, encoding, trust in ssl.enum_certificates('ROOT')
             if encoding == 'x509_asn' and (trust is True or purpose in trust)]
    if not roots:
        raise ssl.SSLCertVerificationError('No server authentication roots')
    context.load_verify_locations(cadata=''.join(roots))
    context.set_alpn_protocols(['http/1.1'])
    return urllib.request.HTTPSHandler(context=context)


def certificate_error(error):
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    return isinstance(reason, ssl.SSLCertVerificationError)


class Transport:
    def __init__(self, *, app=PW, use_workspace_token=False):
        self.app = app
        self.use_workspace_token = app == PW and use_workspace_token
        # PG/PE catalog reads and all downloads use the credential-free opener.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirects(app), update_https())

    def transfer(self, url, output, limit, cancel, deadline, *, expected=None, received=None):
        repo = repository_url(self.app)
        tag_prefix = repo + '/git/ref/tags/' + self.app.prefix
        api = (url.startswith(repo + '/releases?') or
               (self.app.distribution is not None and (url == repo or url.startswith(tag_prefix))))
        if self.app == PG and url.startswith(tag_prefix):
            api = PG.supports_line(version_tuple(url[len(tag_prefix):]))
        require(api or url.startswith(download_prefix(self.app)), 'Foreign channel')
        allowed_url(url, initial=url)
        checkpoint(cancel, deadline)
        headers = {'Accept': 'application/vnd.github+json' if api else 'application/octet-stream',
                   'User-Agent': 'Picross-ProductionWorkspace-Updater', 'Accept-Encoding': 'identity'}
        timeout = min(10, max(0.1, deadline - time.monotonic()))
        if api and self.use_workspace_token:
            from tools.puzzle_production import github_rest

            connection = github_rest.open_api(url, headers, timeout=timeout, app_update=True)
        else:
            connection = self.opener.open(urllib.request.Request(url, headers=headers), timeout=timeout)
        with connection as response:
            final = response.geturl()
            allowed_url(final, initial=url if api or final == url else None)
            require(response.status == 200 and response.headers.get('Content-Encoding', 'identity') == 'identity',
                    'Unexpected HTTP response')
            length = response.headers.get('Content-Length')
            if length is not None:
                require(length.isascii() and length.isdecimal() and int(length) <= limit and
                        (expected is None or int(length) == expected), 'Invalid HTTP length')
            count = 0
            while True:
                checkpoint(cancel, deadline)
                chunk = response.read(min(64 * 1024, limit + 1 - count))
                if not chunk:
                    break
                count += len(chunk)
                require(count <= limit, 'Update response exceeds limit')
                output.write(chunk)
                if received is not None:
                    checkpoint(cancel, deadline)
                    received(len(chunk))
            checkpoint(cancel, deadline)
            require((length is None or count == int(length)) and (expected is None or count == expected),
                    'Truncated update response')

    def read(self, url, limit, cancel, deadline):
        buffer = BytesIO()
        self.transfer(url, buffer, limit, cancel, deadline)
        return buffer.getvalue()


def latest_release(transport, cancel, deadline, *, app=PW):
    candidates, ids = {}, set()
    catalog = repository_url(app) + '/releases'
    for page in range(1, PAGE_LIMIT + 1):
        rows = strict_json(transport.read(catalog + '?per_page=100&page=' + str(page), PAGE_BYTES, cancel, deadline))
        require(type(rows) is list and len(rows) <= 100, 'Invalid release catalog')
        for row in rows:
            require(type(row) is dict and type(row.get('tag_name')) is str and
                    type(row.get('draft')) is bool and type(row.get('prerelease')) is bool, 'Invalid release row')
            if row['draft'] or not row['tag_name'].startswith(app.key + '-'):
                continue
            require(not row['prerelease'] and row['tag_name'].startswith(app.prefix),
                    'Unexpected application release in distribution')
            version = row['tag_name'].removeprefix(app.prefix)
            key = version_tuple(version)
            require(app.supports_line(key), 'Unexpected application release in distribution')
            require(key not in candidates and type(row.get('id')) is int and row['id'] > 0 and
                    row['id'] not in ids, 'Ambiguous release authority')
            candidates[key] = row; ids.add(row['id'])
        if len(rows) < 100:
            break
    else:
        raise ValueError('Release catalog limit reached; freshness is unknown')
    require(candidates, 'No published application release available')
    patches = {v[2] for v in candidates if v[:2] == app.build_line}
    if app == PW and patches and max(patches) >= 130:
        # PW-REC-130 applies only after the pinned public predecessor.
        predecessor = candidates.get((0, 7, 129))
        require(predecessor and predecessor['id'] == 504236059 and
                patches == set(range(app.first_patch, max(patches) + 1)) - {130},
                'Incomplete build line')
    else:
        require(not patches or len(patches) == max(patches) - app.first_patch + 1, 'Incomplete build line')
    if app == PG:
        old = {v[2] for v in candidates if v[:2] == PG.line}
        require(not old.intersection(app_products.PG_RESERVED_PATCHES), 'Published PG reservation')
        if patches:
            require(old == set(range(1, PG.first_patch + 1)) - app_products.PG_RESERVED_PATCHES,
                    'Incomplete PG history')
            app_products.check_pg_predecessor(candidates[version_tuple(app_products.PG_LAST)])
    return candidates[max(candidates)]


def release_assets(row, *, app=PW):
    require(row.get('url') == repository_url(app) + '/releases/' + str(row['id']) and
            row.get('html_url') == 'https://github.com/' + repository_name(app) + '/releases/tag/' + row['tag_name'] and
            isinstance(row.get('published_at'), str) and row['published_at'] and
            type(row.get('assets')) is list, 'Foreign/incomplete release')
    assets, ids = {}, set()
    for asset in row['assets']:
        require(type(asset) is dict and type(asset.get('name')) is str, 'Invalid release asset')
        name = asset['name']
        require(re.fullmatch(r'[A-Za-z0-9.-]+', name) and name not in assets and
                type(asset.get('id')) is int and asset['id'] > 0 and asset['id'] not in ids and
                type(asset.get('size')) is int and asset['size'] > 0 and asset.get('state') == 'uploaded' and
                asset.get('url') == repository_url(app) + '/releases/assets/' + str(asset['id']) and
                asset.get('browser_download_url') == download_prefix(app) + row['tag_name'] + '/' + name,
                'Unbound/duplicate release asset')
        assets[name] = asset; ids.add(asset['id'])
    return assets


def discover(local_version, cancel, *, transport=None, installation=None, app=PW):
    return _discover(local_version, cancel, transport or Transport(app=app, use_workspace_token=app == PW),
                     lambda raw, sig: verifier.verify_metadata(raw, sig, app=app),
                     installation=installation, app=app)


def _discover(local_version, cancel, transport, authenticate, *, installation=None, app=PW):
    """Internal seam used by the excluded synthetic adapter, never user settings."""
    deadline = time.monotonic() + 60
    distribution = app.distribution
    base = repository_url(app)
    if distribution:
        repository = strict_json(transport.read(base, PAGE_BYTES, cancel, deadline))
        require(type(repository) is dict and repository.get('full_name') == distribution.repository and
                type(repository.get('id')) is int and repository['id'] == distribution.repository_id and repository.get('private') is False,
                'Foreign distribution repository')
    row = latest_release(transport, cancel, deadline, app=app)
    assets = release_assets(row, app=app)
    if distribution or app == PG:
        tag = 'refs/tags/' + row['tag_name']
        ref = strict_json(transport.read(base + '/git/ref/tags/' + row['tag_name'], PAGE_BYTES, cancel, deadline))
        target = distribution.anchor if distribution else row.get('target_commitish')
        require(type(ref) is dict and ref.get('ref') == tag and row.get('target_commitish') == target and
                isinstance(ref.get('object'), dict) and ref['object'].get('type') == 'commit' and
                ref['object'].get('sha') == target, 'Foreign distribution release tag')
    for name, limit in (('manifest.json', verifier.MANIFEST_LIMIT), (verifier.SIGNATURE, verifier.SIGNATURE_LIMIT)):
        require(name in assets and assets[name]['size'] <= limit, 'Signed release metadata missing/too large')
    raw = transport.read(assets['manifest.json']['browser_download_url'], verifier.MANIFEST_LIMIT, cancel, deadline)
    signature = transport.read(assets[verifier.SIGNATURE]['browser_download_url'], verifier.SIGNATURE_LIMIT, cancel, deadline)
    metadata = authenticate(raw, signature)
    manifest = strict_json(metadata.manifest_bytes)
    require(manifest['format'] == (app.distribution_signed if distribution else app.signed) and
            row['tag_name'] == manifest['tag'] and
            (app != PG or row['target_commitish'] == manifest['source_commit']) and
            set(assets) == set(manifest['assets']) | {'manifest.json', verifier.SIGNATURE} and
            len(raw) == assets['manifest.json']['size'] and len(signature) == assets[verifier.SIGNATURE]['size'],
            'Release/manifest identity changed')
    for name, binding in manifest['assets'].items():
        require(assets[name]['size'] == binding['bytes'], 'Asset size mismatch')
    checkpoint(cancel, deadline)
    if installation is not None and metadata.version == local_version:
        # Publication status only, NEVER an authenticated local manifest binding
        # or permission to download/install the same version. The caller obtains
        # this identity from update_windows.installation(), not preferences/Git.
        if not all(getattr(installation, field, None) == expected for field, expected in (
                ('version', metadata.version), ('commit', metadata.source_commit),
                ('payload_fingerprint', metadata.payload_fingerprint),
                ('product_code', manifest['product_code']), ('upgrade_code', manifest['upgrade_code']))):
            raise InstallationMismatch('Installed identity differs from the signed release')
    else:
        verifier.assess_update(metadata, local_version, app=app)  # Original same/old guard remains intact.
        # Only an installation needs the payload. Size never decides whether the build is current.
        try:
            check_sizes({name: row['bytes'] for name, row in manifest['assets'].items()}, app=app)
        except SizeLimit:
            raise UpdateTooLarge(metadata.version) from None
    return metadata, assets


class HashingWriter:
    """Bind the received bytes without reading a large staged file into memory."""
    def __init__(self, stream):
        self.stream = stream
        self.count = 0
        self.sha256 = hashlib.sha256()

    def write(self, chunk):
        self.count += len(chunk)
        self.sha256.update(chunk)
        return self.stream.write(chunk)


def download(metadata, assets, stage, cancel, *, transport=None, app=PW, progress=None):
    if app == PG:
        def authenticate(raw, sig, open_asset, check):
            return verifier.verify_staged(raw, sig, open_asset, app=app, checkpoint=check)[0]
    else:
        def authenticate(raw, sig, files):
            return verifier.verify_candidate(raw, sig, files, app=app)
    return _download(metadata, assets, stage, cancel, transport or Transport(app=app), authenticate,
                     app=app, progress=progress)


def _download(metadata, assets, stage, cancel, transport, authenticate, *, app=PW, progress=None):
    """PG authenticates its staged files as streams, PW and PE the collected bytes."""
    require(type(metadata) is verifier.VerifiedMetadata, 'Authenticated metadata required')
    manifest = strict_json(metadata.manifest_bytes)
    check_sizes({name: row['bytes'] for name, row in manifest['assets'].items()}, app=app)
    deadline = time.monotonic() + app.download_seconds
    total = sum(asset['bytes'] for asset in manifest['assets'].values())
    count = 0
    transfer_options = {}

    if progress is not None:
        def received(size):
            nonlocal count
            count += size
            progress('download', count, total)

        checkpoint(cancel, deadline)
        progress('download', 0, total)
        transfer_options['received'] = received

    stage.write('manifest.json', metadata.manifest_bytes)
    stage.write(verifier.SIGNATURE, metadata.signature_bytes)
    files = {}
    for name, binding in manifest['assets'].items():
        checkpoint(cancel, deadline)
        path = stage.target(name)
        with path.open('xb') as stream:
            output = HashingWriter(stream)
            transport.transfer(assets[name]['browser_download_url'], output, binding['bytes'], cancel, deadline,
                               expected=binding['bytes'], **transfer_options)
            stream.flush()
        no_links(path)
        require(output.count == binding['bytes'] and output.sha256.hexdigest() == binding['sha256'], 'Download hash mismatch')
        if app != PG:
            files[name] = path.read_bytes()
    checkpoint(cancel, deadline)
    if progress is not None:
        progress('verify', count, total)
    if app == PG:
        candidate = authenticate(metadata.manifest_bytes, metadata.signature_bytes, stage.open,
                                 lambda: checkpoint(cancel, deadline))
    else:
        candidate = authenticate(metadata.manifest_bytes, metadata.signature_bytes, files)
    require(type(candidate) is verifier.VerifiedCandidate and candidate.binding == metadata.binding, 'Candidate changed')
    return candidate
