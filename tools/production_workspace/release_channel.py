"""Fixed-repository PW release planner and draft-first publisher; no client updater.

GET failures fail closed. Mutations are never blindly retried: the next run
reconciles a bound draft and byte-identical assets without overwriting anything.
Sole exception (PG-PUB-STAU): PG deletes the assets of a superseded own draft and
own unfinished uploads (state=starter), never a release or tag.
"""
import argparse
from contextlib import contextmanager
import json
from http.client import HTTPException
import os
from pathlib import Path
import re
import time
from uuid import uuid4
import urllib.error
import urllib.parse
import urllib.request

from .payload import canonical, fingerprint, git
from .release import release, version_tuple
from .release_manifest import (FORMAT, SIGNED_FORMAT, REPOSITORY, check_sizes, require, digest, strict_json,
                               validate_manifest, verify_files)
from . import release_catalog, update_verifier

from tools import app_products
from tools.app_products import PE, PG, PW, SOURCE_REPOSITORY_ID as REPOSITORY_ID
MANIFEST = 'manifest.json'
PREFIX = '/repos/' + REPOSITORY
RESERVATION_PREFIX = 'refs/heads/picross-release-reserved/'

# Exact previously verified v2 originals. Reverify before the first publication.
# Deliberately refreshed only in a reviewed change after A02.
TAKEOVER = {
    'pw': (468021244, 'pw-v0.1.67',
           'd589f9f7da67363e14efc84aa4d441572011172e683709dabc9cab2286ba233a',
           '9ac056485df709acc62f58daf05253308f441165230f33bc61ad1ff23dc02f73'),
    'pe': (468022184, 'pe-v0.2.34',
           'b37ee366af69223879f2e5f6422f246146021870b4bff664f471d887dd96a84c',
           'c3739094456ba02e2bab3ad665ad0aefe62c249823d20962a047903b8f749615'),
}


def repository_prefix(api):
    return '/repos/' + api.distribution.repository if getattr(api, 'distribution', None) else PREFIX


def target_commitish(manifest):
    return manifest['distribution']['anchor'] if 'distribution' in manifest else manifest['source_commit']

# Published release ID and SHA-256 of its original manifest -> tree-identical source.
# Frozen REPO-SLIM-A transition, never consulted for a draft or a new publication.
MIGRATED_RELEASE_TAGS = {
    # pw-v0.1.23
    (450092258, 'a8565cf78cd45369a3d5264456b5b0af89553a15e0b955ff507c4b2d3e493ea7'):
        '00371996be76e525df8dfa7c93304d6c23273a94',
    # pe-v0.2.3
    (450092461, '9f1303e218a92f44b53f04ae30b4f28e34b76fd821fa356fc1ae6bfb49f97817'):
        '00371996be76e525df8dfa7c93304d6c23273a94',
    # pw-v0.1.22
    (448846180, '566c8d969a4aefbcc2fceeb3f96546ca914b7636c86c0b6bc81a865a3a5a7e49'):
        'a5d0e56b2628a12fcc6e3591f5f158db2bd427a5',
    # pw-v0.1.21
    (448598655, '78590f8208f8444cd4a431bcc7cb88f6809ba17a0ab7e2b8c55efa1fb918fc55'):
        'd8c7009d79cd2521a37bfe9645916560f5f0ce05',
    # pw-v0.1.20
    (447829175, '46a7ed660c4acf43468a56852efbfb4c84349c89e621f4f09b1d2caa039cc98f'):
        '761ca50ccf22f297329e8f1950cadae3d3542e0a',
    # pe-v0.2.2
    (448599104, '4bad747dcda7dcf5b0c0cf3fc238466a9726fb7becc3c31a0ff4be68175d4757'):
        'd8c7009d79cd2521a37bfe9645916560f5f0ce05',
    # pe-v0.2.1
    (448454776, '742a9d1c6cbe5ec20656b1ae88ca3796a7f3b0fc851d11dc0b39e5f288f177f9'):
        '6dbd58352c0db6713997a68fbae2f57d162fe6d3',
    # pw-v0.1.19
    (447760701, '981adc440ac80487c0a4a5e151bc3260cc00b25552d6a5b97a9588736d109f21'):
        'a210423eedab26890925873bfe971ef32d2b9fda',
    # pw-v0.1.18
    (447683712, '0c2a4d2795b95fb56eaad9e2f676e086f916b62c8e3b29efdde8e5a536bb8bfe'):
        '37f5eeb105ff38f05d038c6ac9a6262e5cd06917',
    # pw-v0.1.17
    (447333168, 'c63fe5ba76999eaf5872ed801b90a86773a87b20054f731d5e35c00372d68d2e'):
        '794856ede73bfaedeefd9b3f20c76c52bd271b3e',
    # pw-v0.1.16
    (447294688, '8811f888b872cbff6aefe555b60b20926afc66b0e4a99e0ee709903d5bb82a12'):
        'fe2afcca3e66e5a42d2f78420690a4a22c64ea4f',
    # pw-v0.1.15
    (446414366, '9674647f56a304068ca88ba3dd172ff63204cc7438c6f7a43b93a599d6767a04'):
        '0d2ea7a012246b2c0861e985b16c91d9a7f48b34',
    # pw-v0.1.14
    (446207747, 'c7d0bf05b738304743dde05abd37ac5d1192b8919caa68496c55728e420cb868'):
        '2b1faff4f9ad8fd03cd7b26681e26a4509543f85',
    # pw-v0.1.13
    (446069948, 'b03f7c42b11e831ae8198d4d1cc634bef401268db3cbb6687aec3d6c908ecfe5'):
        '0c2a194493c69de7045d0b5b01844f8e99e167c2',
    # pw-v0.1.12
    (446002618, 'a06ea9edf4bab5d0d90ca3365e287f3fcf78d146be216132a9e10fc0c44e2b37'):
        'd625c5aa3afee61d0e296bb29371678bb430b57f',
    # pw-v0.1.11
    (445924596, '027d10aea315e60bde6800a0f7abbfe7b0dce6786ce88d8b2d8600ec1360434c'):
        'd015bc0e694832d90c6a2232ff1a782c24bd69da',
    # pw-v0.1.10
    (445731468, 'f0c7f4a6367ab1c54b76705285a7cb5a315761f5c3d34b4c77c4e1447848b497'):
        '52dea4dae83a968f0e43243c31d1562b25986449',
    # pw-v0.1.9
    (445660244, '3660a390f66f871d3fe05eadbb43679e1819933bc8252625bafcee8caf1fc3d0'):
        '71f63f906837aee5880f6001f4bc9d585f964794',
    # pw-v0.1.8
    (445621888, '2a0c4e4411ba8934d89a0187b406e197902249b7be976c1962799db57d497049'):
        '694a894072e66f17bf7ea93e80edd3fdd8c9f46f',
    # pw-v0.1.7
    (445588978, 'bba409894fef07fc415177fa060766da4b36467b24626f97c4a46df952a1ba0d'):
        '26a0c5fa53fe9c90f8cebc2b0a672676eb0d70db',
    # pw-v0.1.6
    (445565018, 'aacc8a8752fb1c806da146ee3cf9bf3d88f0b8d2fcef8c7e4f500ed4cf565323'):
        'c9a97a7b5d0491195001e32d607eed0f694ae749',
    # pw-v0.1.5
    (445434781, '7565d876ed43a7ba9d00654e7d93678c76a8397a6ca2248a25c91d2aa46af2ea'):
        'f186c94b36475fd886d069923f81c79d54edbca7',
    # pw-v0.1.4
    (445343199, '8b60e3c8beb2259eb48da3aafc41481e2850288c0f442e38d5eafa33e76a3991'):
        'e462c6fc3e5841c621540f43dcfc8762f2bba3d0',
    # pw-v0.1.3
    (444653544, 'f4209df64ab24be18f3642a26b9f2ca1875af829c52ac111c7e87ec29af1adfd'):
        '0be7ee188e8ef1d28d03ed80476cbc237d87ba8e',
    # pw-v0.1.2
    (444471369, '8f64a83b79e6b4bcdcad430a5128dcf7c7f7af6a6eb3e689f4670aac60f517b3'):
        '3d97baecb32dd7da451aec785d32c2086627cd1a',
    # pw-v0.1.1
    (444365769, '522941cc8d1e4beadcf482ebc14e1f971f0e746110e0371a261a26738cc5e6a9'):
        '3579c9004770fd055c8a4ff62492570e405f121c',
}


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed):
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urlsplit(newurl)
        require(self.allowed and target.scheme == 'https' and target.netloc == 'release-assets.githubusercontent.com' and
                not target.fragment and re.fullmatch(r'/github-production-release-asset/[0-9]+/[A-Za-z0-9-]+', target.path),
                'Unexpected release asset redirect')
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        redirected.remove_header('Authorization')
        return redirected


class RefAlreadyExists(RuntimeError):
    """A competing publisher won atomic creation of the catalog ref."""


class GitHub:
    def __init__(self, token, *, distribution=None, read_only=False):
        require(token or distribution is not None, 'Source GitHub token required')
        require(distribution is None or distribution in (PW.distribution, PE.distribution), 'Unknown distribution')
        require(not read_only or distribution is not None, 'Read-only access is only for a distribution target')
        self.token = token
        self.distribution = distribution
        # Read-only targets authenticate GETs only for the API rate limit; they never write.
        self.read_only = read_only

    def request(self, path, *, method='GET', value=None, raw=None, binary=False, upload=False):
        prefix = repository_prefix(self)
        route = urllib.parse.urlsplit(path)
        require((route.path == prefix and method == 'GET' or route.path.startswith(prefix + '/')) and
                not route.scheme and not route.netloc and not route.fragment and '%' not in route.path and
                not any(part in ('.', '..') for part in route.path.split('/')), 'Fixed repository API only')
        require(method == 'GET' or (self.token and not getattr(self, 'read_only', False)), 'Target write credential required')
        host = 'https://uploads.github.com' if upload else 'https://api.github.com'
        headers = {'X-GitHub-Api-Version': '2022-11-28',
                   'Accept': 'application/octet-stream' if binary else 'application/vnd.github+json',
                   'User-Agent': 'picross-pw-release'}
        data = raw if raw is not None else (canonical(value) if value is not None else None)
        if data is not None:
            headers['Content-Type'] = 'application/octet-stream' if upload else 'application/json'
        req = urllib.request.Request(host + path, data=data, headers=headers, method=method)
        if self.token:
            req.add_unredirected_header('Authorization', 'Bearer ' + self.token)
        deadline = getattr(self, 'pg_read_deadline', None)
        for attempt in range(3):
            timeout = 90 if deadline is None else deadline - time.monotonic()
            require(timeout > 0, 'PG metadata deadline exceeded')
            try:
                with urllib.request.build_opener(SafeRedirect(binary)).open(req, timeout=timeout) as response:
                    if self.distribution is not None:
                        limit = 512 * 1024 * 1024 if binary else 4 * 1024 * 1024
                        result = response.read(limit + 1)
                        require(len(result) <= limit, 'GitHub response exceeds distribution limit')
                    else:
                        result = response.read()
                return result if binary or upload else (strict_json(result) if result else None)
            except urllib.error.HTTPError as error:
                if method == 'GET' and error.code in {429, 500, 502, 503, 504} and deadline is None and attempt < 2:
                    time.sleep(attempt + 1)
                    continue
                if method == 'POST' and path == prefix + '/git/refs' and error.code == 422:
                    # Only a positively identified collision is eligible for waiting.
                    if strict_json(error.read(8192)).get('message') == 'Reference already exists':
                        raise RefAlreadyExists('Catalog ref already exists') from None
                if error.code == 404 and method == 'GET':
                    return None
                if method == 'GET' and error.code in {403, 429} and error.headers.get('X-RateLimit-Remaining') == '0':
                    raise RuntimeError('GitHub API rate limit exhausted for the bound repository') from None
                raise RuntimeError(f'GitHub {method} failed ({error.code}); state must be reconciled on rerun') from None
            except (TimeoutError, urllib.error.URLError):
                if method == 'GET' and deadline is None and attempt < 2:
                    time.sleep(attempt + 1)
                    continue
                raise RuntimeError('GitHub request failed; no publication success assumed') from None

    def pages(self, path, key=None):
        rows = []
        for page in range(1, 10001):
            result = self.request(repository_prefix(self) + path + ('&' if '?' in path else '?') + f'per_page=100&page={page}')
            require(result is not None, 'Missing GitHub collection')
            batch = result[key] if key else result
            require(isinstance(batch, list), 'Invalid GitHub collection')
            rows.extend(batch)
            if len(batch) < 100:
                return rows
        raise ValueError('Unbounded GitHub collection')

    def asset(self, row):
        require(type(row['id']) is int and row['id'] > 0 and row['state'] == 'uploaded', 'Incomplete release asset')
        if self.distribution is not None and (not self.token or getattr(self, 'read_only', False)):
            download = urllib.parse.urlsplit(row['browser_download_url'])
            expected = '/' + self.distribution.repository + '/releases/download/'
            require(download.scheme == 'https' and download.netloc == 'github.com' and
                    re.fullmatch(re.escape(expected) + r'(?:pw|pe)-v[0-9.]+/[A-Za-z0-9.-]+', download.path) and
                    not download.query and not download.fragment, 'Unbound anonymous asset URL')
            request = urllib.request.Request(download.geturl(), headers={'User-Agent': 'picross-app-release'})
            with urllib.request.build_opener(SafeRedirect(True)).open(request, timeout=90) as response:
                raw = response.read(row['size'] + 1)
        else:
            raw = self.request(repository_prefix(self) + '/releases/assets/' + str(row['id']), binary=True)
        require(isinstance(raw, bytes) and len(raw) == row['size'], 'Release asset byte count mismatch')
        require(row.get('digest') == 'sha256:' + digest(raw), 'Release asset digest mismatch')
        return raw


def trusted_run(api, run_id, source):
    require(type(run_id) is int and run_id > 0 and re.fullmatch('[0-9a-f]{40}', source), 'Invalid CI source binding')
    workflow = api.request(PREFIX + '/actions/workflows/ci-modular.yml')
    run = api.request(PREFIX + '/actions/runs/' + str(run_id))
    require(run is not None and workflow is not None, 'Missing source CI')
    require(run['workflow_id'] == workflow['id'] and run['path'] == '.github/workflows/ci-modular.yml' and
            run['name'] == 'Package CI' and run['event'] == 'push' and run['head_branch'] == 'main' and
            run['head_sha'] == source and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Only successful completed Package CI main pushes are publication sources')
    for key in ('repository', 'head_repository'):
        require(run[key]['full_name'] == REPOSITORY and run[key]['id'] == REPOSITORY_ID,
                'Foreign CI repository')
    jobs = api.pages(f'/actions/runs/{run_id}/attempts/{run["run_attempt"]}/jobs', 'jobs')
    for name in ('docs', 'ci-required'):
        matches = [j for j in jobs if j['name'] == name]
        require(len(matches) == 1 and matches[0]['conclusion'] == 'success' and matches[0]['status'] == 'completed',
                'Missing successful required check: ' + name)
    main = api.request(PREFIX + '/git/ref/heads/main')
    require(main is not None and main['object']['type'] == 'commit' and main['object']['sha'] == source,
            'Source has been superseded on main')
    return run['run_attempt']


def release_files(api, entry, *, app=PW, authority_record=False):
    assets = api.pages('/releases/' + str(entry['id']) + '/assets')
    require(len({a['name'] for a in assets}) == len(assets), 'Duplicate release assets')
    if app == PG or (app == PW and getattr(api, 'distribution', None)):
        direct = api.request(repository_prefix(api) + '/releases/' + str(entry['id']))
        require(direct and pg_identity(entry) == pg_identity(direct) == pg_identity(dict(entry, assets=assets)),
                f'{app.key.upper()} release or asset inventory mismatch')
    by_name = {a['name']: a for a in assets}
    require(MANIFEST in by_name, 'Published application release missing manifest')
    raw = api.asset(by_name[MANIFEST])
    manifest = validate_manifest(strict_json(raw), app=app)
    require(canonical(manifest) == raw and entry['tag_name'] == manifest['tag'] and
            entry['target_commitish'] == target_commitish(manifest) and not entry['prerelease'], 'Release identity mismatch')
    distribution = getattr(api, 'distribution', None)
    expected = (app.distribution_signed,) if distribution else (app.provenance, app.signed)
    require(manifest['format'] in expected, 'Manifest does not belong to this catalog')
    signed = manifest['format'] != app.provenance
    require(app != PG or signed, 'PG authority requires signed releases')
    require(set(by_name) == set(manifest['assets']) | {MANIFEST} |
            ({update_verifier.SIGNATURE} if signed else set()), 'Unexpected release assets')
    migrated = None
    if signed and not entry['draft'] and not distribution:
        migrated = MIGRATED_RELEASE_TAGS.get((entry['id'], digest(raw)))
    verify_tag(api, manifest, allow_missing=entry['draft'], migrated_source=migrated)
    files = {name: api.asset(by_name[name]) for name in manifest['assets']}
    signature = None
    if signed:
        signature = api.asset(by_name[update_verifier.SIGNATURE])
        update_verifier.verify_candidate(raw, signature, files, app=app)
    else:
        verify_files(manifest, files, app=app)  # Historical version authority, never installation authority.
    if authority_record:
        return {'id': entry['id'], 'manifest': manifest, 'sha256': digest(raw),
                'signature_sha256': digest(signature) if signature else None}
    return manifest


# PG-060-C: both superseded drafts consume their numbers permanently.
PG_BASE = (483172876, 'ab285c450eb0b5fa8cf1ec613b2ee7cdca1cb0102776d8ef94bb749a863a1d55')
PG_RESERVED = (483213447, 'f8b85f4d4dd341114abcedab8a7e7fb65638ba40ddb65ebb0e435fed55a2d053',
               '3697bc1050a33bde99615e8040ffc714dda159e7e951ea7d40f62e7d21943c86')
PG_TRUST = '660c39f48dbc186e4a9fccdd79ddf6d618fc235728b7c70a7c5e61c7e0a8498c'


# Signing completed, but publication stopped before uploading any bytes.
PG_EMPTY_SOURCE = '81b1226aebd7b9d1608c2c05ae3484aa2ac647d7'
PG_EMPTY_BODY = (
    f"PG APP-A pg-v0.1.127\nSource: {PG_EMPTY_SOURCE}\n"
    "Fingerprint: 2794cd6fb8038ecafe4f40e2e31065e8088827b2a8c3c989db55aad4aa59f16e\n"
    "Manifest: b1c314c36f315d4208b49a02e4281f3e54121a3836c6927f36ddf7c79201ccbd\n"
    f"Trust: {PG_TRUST}\nSignature: 1f0272a964e534147c97c76aafc7b8b7d2a4875636b06c80ef3b514d9ea85ded")
PG_128 = (487220688, 'd97a578d6cab91ec2bc689e07126b7dacf177814c5e5cbc3263933256501400f',
          'd1fe6e35bf4a3e88c0bcf741d7ba7e6046a4201ffdf3839923a6710f4b4efde8')
PG_129_SOURCE = '9a69ae26bb37dc802889f2aaffc00c728c73a889'
PG_129_BODY = (
    f"PG APP-A pg-v0.1.129\nSource: {PG_129_SOURCE}\n"
    "Fingerprint: b6f45be08e1664e647cc1f5703acf6b007b57f537a755f30b4c0290dff9443bf\n"
    "Manifest: b43fc7216d6a2068f199a859c4975763aa651c48594c315b8866cdf649984861\n"
    f"Trust: {PG_TRUST}\nSignature: 05971572c77a5bd0c2bbb708fb9c92511720d42c99089bb52b9d981a3f6130d1")
PG_RESERVED_TAGS = frozenset(f'pg-v0.1.{i}' for i in app_products.PG_RESERVED_PATCHES)


def pg_tags(api):
    refs = api.request(PREFIX + '/git/matching-refs/tags/pg-')
    require(isinstance(refs, list), 'Missing PG tag inventory')
    tags = {r['ref'].removeprefix('refs/tags/'): r['object']['sha'] for r in refs}
    require(len(tags) == len(refs) and all(r['object']['type'] == 'commit' for r in refs),
            'Conflicting PG tag identity')
    for tag in PG_RESERVED_TAGS:
        require(tag not in tags and api.request(PREFIX + '/git/ref/tags/' + tag) is None,
                'Reserved PG tag exists')
    return tags


def check_pg_empty(api, empty, tag, identity, source, body):
    require(empty is not None, 'Missing empty PG reservation')
    expected = dict(id=identity, tag_name=tag, name=tag, target_commitish=source, body=body,
                    draft=True, prerelease=False, published_at=None, assets=[])
    for view, row in [('catalog', empty), ('release', api.request(PREFIX + f'/releases/{identity}'))]:
        for key, value in expected.items():
            require(row and key in row and type(row[key]) is type(value) and row[key] == value,
                    f'PG reservation {tag} {view} {key} changed')
    require(api.pages(f'/releases/{identity}/assets') == [], 'PG reservation asset inventory changed')


def pg_cut(by_tag):
    tag = PG.prefix + app_products.PG_LAST
    require(tag in by_tag, 'Missing final PG 0.1 release')
    app_products.check_pg_predecessor(by_tag[tag])


def pg_history(api, catalog, *, public):
    rows = [r for r in catalog if r['tag_name'].startswith('pg-')]
    by_tag = {r['tag_name']: r for r in rows}
    require(len(rows) == len(by_tag) == len({r['id'] for r in rows}), 'Ambiguous PG history')
    base = by_tag.get('pg-v0.1.125')
    require(base and base['id'] == PG_BASE[0] and base['draft'] is False, 'Missing PG predecessor')
    published = {t for t, r in by_tag.items() if not r['draft']}
    last = max(version_tuple(t.removeprefix(PG.prefix))[2] for t in published if t.startswith('pg-v0.1.'))
    active = {t for t in published if t.startswith('pg-v0.6.')}
    expected = {f'pg-v0.1.{i}' for i in range(1, last + 1)} - PG_RESERVED_TAGS
    expected.update(PG.prefix + PG.build_version(i) for i in range(len(active)))
    require(published == expected,
            'Unexpected PG publication gap')
    require(pg_tags(api) == {t: by_tag[t]['target_commitish'] for t in published}, 'PG tag inventory changed')
    if last >= 130:
        predecessor = by_tag['pg-v0.1.128']
        hashes = {a['name']: a['digest'] for a in predecessor['assets']}
        require(predecessor['id'] == PG_128[0] and len(hashes) == len(predecessor['assets']) == 7 and
                hashes.get(MANIFEST) == 'sha256:' + PG_128[1] and
                hashes.get(update_verifier.SIGNATURE) == 'sha256:' + PG_128[2], 'Changed PG 128 history')
    pg_cut(by_tag)
    successor = (PG.build_version(len(active)) if last == PG.first_patch
                 else '0.1.' + str({125: 128, 128: 130}.get(last, last + 1)))
    require(set(by_tag) - published <= PG_RESERVED_TAGS | {PG.prefix + successor}, 'Unexpected PG draft')
    for tag, identity, source, body in (
            ('pg-v0.1.127', 487184982, PG_EMPTY_SOURCE, PG_EMPTY_BODY),
            ('pg-v0.1.129', 487247862, PG_129_SOURCE, PG_129_BODY)):
        if tag.endswith('.129') and last == 125:
            require(tag not in by_tag, 'Unexpected early PG reservation')
            continue
        if tag not in by_tag and public:
            print(f'PG {tag[-3:]} draft hidden or missing. Authenticated verification required before signing.')
        else:
            check_pg_empty(api, by_tag.get(tag), tag, identity, source, body)
    entry = by_tag.get('pg-v0.1.126')
    if entry is None and public:
        print('PG 126 draft hidden or missing. Authenticated verification required before signing.')
        return
    require(entry and entry['id'] == PG_RESERVED[0] and entry['draft'] is True and
            entry['published_at'] is None and entry['name'] == entry['tag_name'] and
            entry['prerelease'] is False, 'Missing or changed PG reservation')
    record = release_files(api, entry, app=PG, authority_record=True)
    # The canonical manifest digest binds the source, fingerprint, MSI and all sidecars.
    require((record['id'], record['sha256'], record['signature_sha256']) == PG_RESERVED and
            entry['body'] == pg_reserved_body(record['manifest']), 'Changed PG originals')


def pg_reserved_body(manifest):
    return (f"PG APP-A {manifest['tag']}\nSource: {manifest['source_commit']}\n"
            f"Fingerprint: {manifest['payload_fingerprint']}\nManifest: {PG_RESERVED[1]}\n"
            f"Trust: {PG_TRUST}\nSignature: {PG_RESERVED[2]}")


def authority(api, *, app=PW, bound=False, public=False, catalog=None):
    if catalog is None:
        catalog = (release_catalog.catalog(lambda path: api.request(repository_prefix(api) + '/' + path))[0]
                   if bound or app == PG else api.pages('/releases'))
    if getattr(api, 'distribution', None):
        require(all(not r['tag_name'].startswith(tuple(p.key + '-' for p in (PW, PE, PG) if p.key != app.key))
                    for r in catalog), 'Foreign application in distribution catalog')
    entries = [r for r in catalog if r['tag_name'].startswith(app.key + '-') and not r['draft']]
    seen = set()
    for entry in entries:
        tag = entry['tag_name']
        require(tag.startswith(app.prefix) and entry['prerelease'] is False, 'Invalid published application release')
        version = version_tuple(tag.removeprefix(app.prefix))
        require(version[:2] == app.line if app != PG else app.supports_line(version),
                'Invalid published application release')
        require(version > version_tuple(app.anchor), 'Published version is not above the start anchor')
        require(entry['tag_name'] not in seen, 'Duplicate published version')
        seen.add(entry['tag_name'])
    if app == PG:
        pg_history(api, catalog, public=public)
    if not entries:
        return None
    latest = max(entries, key=lambda r: version_tuple(r['tag_name'][len(app.prefix):]))
    result = release_files(api, latest, app=app, authority_record=True)
    if app == PG and result['manifest']['version'] == '0.1.125':
        require((result['id'], result['sha256']) == PG_BASE, 'Changed PG predecessor')
    if app == PG and result['manifest']['version'] == '0.1.128':
        require((result['id'], result['sha256'], result['signature_sha256']) == PG_128,
                'Changed PG 128 authority')
    elif app == PG and result['manifest']['version'] == app_products.PG_LAST:
        check_pg_authority(result)
    elif not bound:
        del result['signature_sha256']
    return result


def check_pg_authority(record):
    manifest = record['manifest']
    require((record['id'], record['sha256'], record.get('signature_sha256')) == app_products.PG_PIN and
            manifest['source_commit'] == app_products.PG_SOURCE and
            manifest['tag'] == PG.prefix + app_products.PG_LAST and
            digest(canonical(manifest)) == record['sha256'], 'Unbound final PG authority')


def next_version(inputs, previous, *, app=PW):
    require(release(app=app)['version'] == app.anchor, 'The release start anchor must remain ' + app.anchor)
    if previous:
        require(app.supports_line(version_tuple(previous['manifest']['version'])), 'Foreign version authority')
    if previous and app.distribution and BUILD_CUT[app.key] is not None:
        version, identity, manifest_hash = BUILD_CUT[app.key]
        if previous['manifest']['version'] == version:
            require((previous['id'], previous['sha256']) == (identity, manifest_hash),
                    'Unbound build transition authority')
            return app.build_version()
    if app == PG and previous:
        if previous['manifest']['version'] == app_products.PG_LAST:
            check_pg_authority(previous)
            return None if previous['manifest']['payload_fingerprint'] == inputs['sha256'] else PG.build_version()
        require(PG.prefix + previous['manifest']['version'] not in PG_RESERVED_TAGS, 'Reserved PG authority')
    if previous and previous['manifest']['payload_fingerprint'] == inputs['sha256']:
        return None
    current = previous['manifest']['version'] if previous else release(app=app)['version']
    if app == PG and current == '0.1.125':
        require((previous['id'], previous['sha256']) == PG_BASE, 'Unbound PG predecessor')
        return '0.1.128'
    if app == PG and current == '0.1.128':
        require((previous['id'], previous['sha256'], previous.get('signature_sha256')) == PG_128,
                'Unbound PG 128 authority')
        return '0.1.130'
    major, minor, patch = version_tuple(current)
    require(app.supports_line((major, minor, patch)) and patch < 65535, 'Application publication line exhausted')
    return f'{major}.{minor}.{patch + 1}'


def validate_distribution(api, app):
    require(app.distribution is not None and getattr(api, 'distribution', None) == app.distribution,
            'Wrong distribution adapter')
    prefix = repository_prefix(api)
    repo = api.request(prefix)
    require(repo and repo['full_name'] == app.distribution.repository and
            type(repo['id']) is int and repo['id'] == app.distribution.repository_id and repo['private'] is False,
            'Distribution repository identity changed')
    anchor = api.request(prefix + '/git/commits/' + app.distribution.anchor)
    require(anchor and anchor['sha'] == app.distribution.anchor and anchor['parents'] == [] and
            re.fullmatch('[0-9a-f]{40}', anchor['tree']['sha']), 'Distribution anchor is missing or foreign')
    return anchor['tree']['sha']


def legacy_authority(source_api, app, *, diagnostic=False):
    identity, tag, raw_hash, signature_hash = TAKEOVER[app.key]
    repo = source_api.request(PREFIX)
    require(repo and (repo['full_name'], repo['id']) == (REPOSITORY, REPOSITORY_ID),
            'Legacy source repository identity changed')
    if diagnostic:
        entry = source_api.request(PREFIX + '/releases/' + str(identity))
        require(entry and entry['draft'] is False, 'Diagnostic takeover release is not published')
        previous = release_files(source_api, entry, app=app, authority_record=True)
    else:
        previous = authority(source_api, app=app, bound=True)
    require(previous is not None and
            (previous['id'], previous['manifest']['tag'], previous['sha256'], previous['signature_sha256']) ==
            (identity, tag, raw_hash, signature_hash), 'Legacy release authority changed; refresh the reviewed takeover')
    return previous


def distribution_refs(target, app, namespace):
    path = '/git/matching-refs/' + namespace.removeprefix('refs/')
    rows = target.request(repository_prefix(target) + path)
    require(isinstance(rows, list) and len(rows) < release_catalog.PAGE_SIZE * release_catalog.PAGE_LIMIT,
            'Invalid distribution ref inventory')
    names = set()
    for row in rows:
        ref, obj = row['ref'], row['object']
        require(ref.startswith(namespace) and obj['type'] == 'commit' and obj['sha'] == app.distribution.anchor,
                'Unexpected distribution ref or target')
        names.add(ref.removeprefix(namespace))
    require(len(names) == len(rows), 'Duplicate distribution ref')
    return names


# PW-REC-130 (#1515). Signed manifest and signature pin all seven byte
# streams, including source, fingerprint, MSI, delivery and input inventory.
PW_BASE = (504236059, 'bab7f992e33b7bd6d9a9ee980785ff523accb5af28e8d4338240fbe3234253f5',
           'd727fd3268942ed7911b2f58ef48dd018f39fd56b33564e85d8d9273a1ab5bed')
PW_RESERVED = (504268025, 'b41ec725ddeefc6f173cc726f43cc02c039a2a51152413e1bbd9ee18f3617072',
               'd210f4a14275e29cdf378a1d189a5d605d1a1cfc4c73d50586e8eb7a4a462239')
PW_TRUST = 'ef7fa4846c6a48220fcbea3b5ff0a81e24e1d7f77aa3ec54a9dd38c0c0e4a90c'
PW_DRAFT_ASSETS = {
    'delivery.json': 973028096, 'inputs.json': 973028182, MANIFEST: 973028265,
    update_verifier.SIGNATURE: 973028349, 'START.txt': 973028001,
    'Picross-Produktionsassistent-0.7.130-windows-x64.msi': 973027200,
    'Picross-Produktionsassistent-0.7.130-windows-x64.msi.sha256': 973027897,
}


def pw_history(target, published, drafts, tags, reservations):
    base, tag = 'pw-v0.7.129', 'pw-v0.7.130'
    require(base in published and reservations.get(base) == PW_BASE[:2] and
            published[base]['id'] == PW_BASE[0], 'Missing or changed PW predecessor')
    require(tag in tags and tag not in published and reservations.get(tag) == PW_RESERVED[:2] and
            all(row['id'] != PW_RESERVED[0] for t, row in {**published, **drafts}.items() if t != tag),
            'Changed PW historical reservation')
    entry = drafts.pop(tag, None)
    if not target.token or getattr(target, 'read_only', False):
        require(entry is None, 'Unexpected visible PW draft')
        print('PW 130 ref pair only. Publisher must verify the hidden draft before signing.')
    else:
        require(entry and entry['id'] == PW_RESERVED[0] and entry.get('name') == tag and
                entry.get('published_at', False) is None and
                {a['name']: a['id'] for a in entry['assets']} == PW_DRAFT_ASSETS,
                'Missing or replaced PW historical draft')
        record = release_files(target, entry, authority_record=True)
        manifest = record['manifest']
        verify_tag(target, manifest, allow_missing=False)
        body = (f"PW APP-B1 {tag}\nSource: {manifest['source_commit']}\n"
                f"Fingerprint: {manifest['payload_fingerprint']}\nManifest: {PW_RESERVED[1]}\n"
                f"Trust: {PW_TRUST}\nSignature: {PW_RESERVED[2]}")
        require((record['sha256'], record['signature_sha256']) == PW_RESERVED[1:] and
                entry['body'] == body, 'Changed PW historical originals')
    tags.remove(tag)
    del reservations[tag]


# PE-REC-066. These are historical identities, never alternate update authorities.
PE_BASE = (485392333, '2ac3f53629846ce9e221bcb240585e21c75b4c6aa79fd214987e5ad645f2c79f')
PE_RESERVED = (486337810, 'bdc924a91a5cbf642c1ce33e10d786bc2a26ba2fdd923268ba4026522183d6c5')
PE_SIGNATURE = '1427345d7883b2628e6e5067d27b7e5838487ed8db297faf02861b6613cfd007'
PE_TRUST = '560cc713fe2eb81c47f8c2c0545bdeaa9c94346c050387d525dc821dc69fc06f'


def pe_history(target, published, drafts, tags, reservations):
    tag = 'pe-v0.2.66'
    require(reservations.get('pe-v0.2.65') == PE_BASE and 'pe-v0.2.65' in published,
            'Missing or changed PE predecessor')
    require(tag in tags and tag not in published and reservations.get(tag) == PE_RESERVED,
            'Changed PE historical reservation')
    require(all(row['id'] != PE_RESERVED[0] for t, row in {**published, **drafts}.items() if t != tag),
            'Reused PE historical release ID')
    entry = drafts.pop(tag, None)
    if entry is None and (not target.token or getattr(target, 'read_only', False)):
        print('PE 66 reservation only. Publisher must verify the hidden draft before signing.')
    else:
        require(entry and entry['id'] == PE_RESERVED[0] and entry.get('name') == tag and
                entry.get('published_at', False) is None, 'Missing or replaced PE historical draft')
        record = release_files(target, entry, app=PE, authority_record=True)
        manifest = record['manifest']
        verify_tag(target, manifest, allow_missing=False)
        # The signed digest binds source, fingerprint, distribution, MSI and sidecars.
        body = (f"PE APP-B1 {tag}\nSource: {manifest['source_commit']}\n"
                f"Fingerprint: {manifest['payload_fingerprint']}\nManifest: {PE_RESERVED[1]}\n"
                f"Trust: {PE_TRUST}\nSignature: {PE_SIGNATURE}")
        require(record['sha256'] == PE_RESERVED[1] and record['signature_sha256'] == PE_SIGNATURE and
                entry['body'] == body, 'Changed PE historical originals')
    # Strip only the proved historical pair from these in-memory sets. Keep
    # every other draft and ref under the ordinary recovery rules.
    tags.remove(tag)
    del reservations[tag]


# Last stable releases before the manual MSI transition. Keep these separate
# from TAKEOVER, which binds the original source-to-distribution cut.
BUILD_CUT = {
    'pw': ('0.1.94', 487848963, '7a9ced10f07e7db8500b48233d15d44b290ec30f1bfd658b20db1e23f3fbf3c4'),
    'pe': ('0.2.68', 487848757, '029e58642b7e00ced9a7249a40a391c4d0b2fbcdf4761369f0331e07abbe11bc'),
}


def distribution_sequence(app, published, reservations):
    floor = version_tuple(TAKEOVER[app.key][1].removeprefix(app.prefix))[2]
    old = app.prefix + '.'.join(map(str, app.line)) + '.'
    active = app.prefix + '.'.join(map(str, app.build_line)) + '.'
    skipped = {66} if app == PE else set()
    cut = BUILD_CUT[app.key]
    if cut:
        version, identity, manifest_hash = cut
        last = version_tuple(version)[2]
        require(reservations.get(app.prefix + version) == (identity, manifest_hash),
                'Missing or changed build transition authority')
        patches = {version_tuple(tag.removeprefix(app.prefix))[2] for tag in published if tag.startswith(active)}
        highest = max(patches, default=app.first_patch - 1)
        latest = active + str(highest) if patches else app.prefix + version
        following = highest + (2 if app == PW and highest == 129 else 1)
        successor = active + str(following) if following <= 65535 else None
    else:
        # Historical inventory used by the original takeover diagnostics.
        last = max((version_tuple(t.removeprefix(app.prefix))[2] for t in published), default=floor)
        latest = old + str(last) if published else None
        following = last + (2 if last + 1 in skipped else 1)
        successor = old + str(following) if following <= 65535 else None
    expected = {old + str(i) for i in range(floor + 1, last + 1) if i not in skipped}
    if cut:
        expected.update(active + str(i) for i in range(app.first_patch, highest + 1)
                        if app != PW or i != 130)
    require(set(published) == expected, 'Distribution release history has a version gap')
    return latest, successor


def distribution_inventory(target, app):
    prefix = repository_prefix(target)
    rows, _ = release_catalog.catalog(lambda path: target.request(prefix + '/' + path))
    prefixes = [app.prefix + '.'.join(map(str, line)) + '.' for line in (app.line, app.build_line)]
    tag_pattern = '(?:' + '|'.join(map(re.escape, prefixes)) + r')(?:0|[1-9][0-9]{0,4})'
    tags = distribution_refs(target, app, 'refs/tags/')
    require(all(re.fullmatch(tag_pattern, tag) for tag in tags), 'Unexpected distribution tag')
    reservations = {}
    for name in distribution_refs(target, app, RESERVATION_PREFIX):
        reservation = re.fullmatch(rf'({tag_pattern})/([1-9][0-9]{{0,19}})/([0-9a-f]{{64}})', name)
        require(reservation is not None, 'Invalid distribution version reservation')
        tag, release_id, manifest_hash = reservation.groups()
        require(tag not in reservations, 'Duplicate distribution version reservation')
        reservations[tag] = (int(release_id), manifest_hash)

    published, drafts, ids = {}, {}, set()
    for row in rows:
        tag, release_id = row['tag_name'], row['id']
        require(re.fullmatch(tag_pattern, tag) and tag not in published and tag not in drafts and
                type(release_id) is int and release_id > 0 and release_id not in ids and
                row['target_commitish'] == app.distribution.anchor and row['prerelease'] is False and
                type(row['draft']) is bool and (not row['draft'] or row.get('published_at') is None),
                'Invalid distribution release inventory')
        ids.add(release_id)
        (drafts if row['draft'] else published)[tag] = row

    if app == PE:
        pe_history(target, published, drafts, tags, reservations)
    if app == PW:
        pw_history(target, published, drafts, tags, reservations)
    latest, next_tag = distribution_sequence(app, published, reservations)
    require(not drafts or (next_tag and set(drafts) == {next_tag}), 'Unexpected distribution draft version')
    published_tags = set(published)
    require(published_tags <= tags <= reservations.keys() <= published_tags | drafts.keys(),
            'Distribution tag, version reservation and release inventories disagree')
    for tag, (release_id, _) in reservations.items():
        entry = published.get(tag) or drafts[tag]
        require(entry['id'] == release_id, 'Distribution version is reserved for a different release')

    previous = None
    if published:
        tag = latest
        previous = release_files(target, published[tag], app=app, authority_record=True)
        require(previous['sha256'] == reservations[tag][1], 'Published manifest differs from its version reservation')
        if app == PW and tag == 'pw-v0.7.129':
            require(previous['signature_sha256'] == PW_BASE[2], 'Changed PW predecessor signature')
    return previous, drafts.get(next_tag), reservations.get(next_tag)


def distribution_authority(source_api, target, app):
    validate_distribution(target, app)
    previous, draft, reservation = distribution_inventory(target, app)
    if previous is None:
        previous = legacy_authority(source_api, app)
    return previous, draft, reservation


def plan_version(inputs, previous, *, app):
    if BUILD_CUT[app.key] is not None:
        require(previous and 'distribution' in previous['manifest'], 'Missing distribution predecessor')
        current = previous['manifest']['version']
        require(current == BUILD_CUT[app.key][0] or version_tuple(current)[:2] == app.build_line,
                'Unexpected distribution predecessor')
    if previous and app.distribution and 'distribution' not in previous['manifest']:
        # A first distribution release always advances, even with an identical payload.
        inputs = {'sha256': None}
    if app == PW and previous:
        current = previous['manifest']['version']
        require(current != '0.7.130', 'Reserved PW authority')
        if current == '0.7.129':
            require((previous['id'], previous['sha256'], previous['signature_sha256']) == PW_BASE and
                    digest(canonical(previous['manifest'])) == PW_BASE[1], 'Unbound PW predecessor')
            return None if inputs['sha256'] == previous['manifest']['payload_fingerprint'] else '0.7.131'
    version = next_version(inputs, previous, app=app)
    if app == PE and version == '0.2.66':
        require((previous['id'], previous['sha256']) == PE_BASE, 'Unbound PE predecessor')
        return '0.2.67'
    return version


def distribution_binding(app):
    return {'repository': REPOSITORY, 'repository_id': REPOSITORY_ID, 'distribution': app.distribution.binding()}


def validate_plan(planned, *, app, target):
    if target is not None:
        require(type(planned) is dict and set(planned) == set(distribution_binding(app)) | {
            'format', 'source_commit', 'run_id', 'run_attempt', 'payload_fingerprint',
            'authority', 'version', 'diagnostic', 'trust_sha256'} and
            planned['format'] == 'picross-' + app.key + '-plan-v2' and
            all(planned[k] == v for k, v in distribution_binding(app).items()), 'Invalid distribution plan')


def plan(api, root, source, run_id=None, *, app=PW, target=None):
    require(git(root, 'rev-parse', 'HEAD').decode().strip() == source and not git(root, 'status', '--porcelain'),
            'Clean pinned source checkout required')
    attempt = trusted_run(api, run_id, source) if run_id else None
    inputs = fingerprint(root, app=app)
    if target is not None:
        # A diagnostic build uses a checked, fixed old baseline. It cannot
        # authorize a publish and is independent of anonymous target API quotas.
        previous = (legacy_authority(api, app, diagnostic=True) if run_id is None
                    else distribution_authority(api, target, app)[0])
        # Dispatch only: test the first automatic patch against an installed
        # first build. Production uses the manual MSI transition via plan_version.
        version = (app.build_version(1) if run_id is None and BUILD_CUT[app.key] is not None
                   else plan_version(inputs, previous, app=app))
        binding = distribution_binding(app)
    else:
        previous = None if app == PG and run_id is None else authority(api, app=app, public=app == PG)
        version = PG.build_version(1) if app == PG and run_id is None else next_version(inputs, previous, app=app)
        binding = {}
    return {**binding, 'format': 'picross-' + app.key + ('-plan-v2' if binding else '-plan-v1'), 'source_commit': source, 'run_id': run_id, 'run_attempt': attempt,
            'payload_fingerprint': inputs['sha256'], 'authority': previous, 'version': version,
            'diagnostic': run_id is None, 'trust_sha256': digest(canonical(update_verifier.production_trust(app=app)))}


def check_candidate_sizes(build, names, *, app):
    """Stop a PG candidate its own client would refuse, before reading or writing it."""
    if app == PG:
        sizes = {name: (build / name).stat().st_size for name in names}
        check_sizes(sizes, app=app)
        return sum(sizes.values())


def seal(build, inspection, planned, *, app=PW):
    require(planned['version'] is not None, 'No changed payload to seal')
    product = release(version=planned['version'], app=app)
    names = (product['filename'], product['filename'] + '.sha256', 'delivery.json', 'START.txt', 'inputs.json')
    size = check_candidate_sizes(build, names, app=app)
    files = {name: (build / name).read_bytes() for name in names}
    binding = distribution_binding(app) if 'distribution' in planned else {}
    validate_plan(planned, app=app, target=app.distribution if binding else None)
    manifest = {'format': app.distribution_provenance if binding else app.provenance,
                'repository': REPOSITORY, **binding, 'status': 'production',
                'version': planned['version'], 'tag': app.prefix + planned['version'],
                'source_commit': planned['source_commit'], 'payload_fingerprint': planned['payload_fingerprint'],
                'product_code': product['product_code'], 'upgrade_code': product['upgrade_code'],
                'assets': {name: {'bytes': len(raw), 'sha256': digest(raw)} for name, raw in files.items()},
                'inspection': strict_json(inspection.read_bytes())}
    verify_files(manifest, files, app=app)
    manifest_raw = canonical(manifest)
    (build / MANIFEST).write_bytes(manifest_raw)
    if app == PG:
        print(f'PG candidate assets: {size} of {app.update_bytes} bytes allowed for automatic updates')
        if size > 512 * app_products.MIB:
            print('PG clients without PG-UPDATE-SIZE-A (including 0.6.135) need a manual MSI installation')
    return manifest


def verify_tag(api, manifest, *, allow_missing, migrated_source=None):
    ref = api.request(repository_prefix(api) + '/git/ref/tags/' + manifest['tag'])
    if ref is None:
        require(allow_missing, 'Published release tag missing')
        return
    obj = ref['object']
    # The publisher only creates lightweight tags; reject foreign/annotated refs.
    expected = {target_commitish(manifest)}
    if migrated_source is not None:
        expected.add(migrated_source)
    product = manifest['tag'].split('-', 1)[0].upper()
    require(obj['type'] == 'commit' and obj['sha'] in expected and
            ('distribution' not in manifest or ref.get('ref') == 'refs/tags/' + manifest['tag']),
            f'Conflicting {product} release tag')


def _candidate(build, planned, *, app=PW, target=None):
    validate_plan(planned, app=app, target=target)
    manifest_raw = (build / MANIFEST).read_bytes()
    manifest = validate_manifest(strict_json(manifest_raw), app=app)
    expected = app.distribution_provenance if target is not None else app.provenance
    require(manifest['format'] == expected and manifest_raw == canonical(manifest), 'Noncanonical build provenance')
    require(all(manifest[k] == planned[k] for k in ('source_commit', 'version', 'payload_fingerprint')), 'Candidate differs from plan')
    check_candidate_sizes(build, manifest['assets'], app=app)
    files = {name: (build / name).read_bytes() for name in manifest['assets']}
    verify_files(manifest, files, app=app)
    return manifest, files


def check_pw_approval(planned, target):
    if planned['version'] == '0.7.131':
        require(target is not None and os.environ.get('PW_RECOVERY_PLAN_SHA256') == digest(canonical(planned)),
                'PW recovery needs approval for this exact plan')


def _fresh(api, planned, *, app=PW, target=None, public=False, rows=None):
    require(trusted_run(api, planned['run_id'], planned['source_commit']) == planned['run_attempt'], 'Source CI attempt changed')
    if app == PG:
        if rows is None:
            rows, _ = release_catalog.catalog(lambda path: api.request(PREFIX + '/' + path))
        current = authority(api, app=PG, public=public, catalog=rows)
        drafts = [r for r in rows if r['tag_name'] == PG.prefix + planned['version']]
        require(len(drafts) <= 1, 'Duplicate PG candidate')
        draft, reservation = (drafts[0] if drafts else None), rows
    else:
        current, draft, reservation = (distribution_authority(api, target, app) if target is not None
                                       else (authority(api, app=app, public=public), None, None))
    require(current == planned['authority'], 'Published release authority changed; replan')
    select = plan_version if target is not None else next_version
    require(select({'sha256': planned['payload_fingerprint']}, current, app=app) == planned['version'],
            'Candidate version is not the next changed-payload version')
    if app == PW:
        check_pw_approval(planned, target)
    if app == PE and planned['version'] == '0.2.67':
        require(os.environ.get('PE_RECOVERY_PLAN_SHA256') == digest(canonical(planned)),
                'PE recovery needs approval for this exact plan')
    require(digest(canonical(update_verifier.production_trust(app=app))) == planned['trust_sha256'],
            'Signing/trust configuration changed; replan')
    return draft, reservation


def authorize(api, build, planned, *, enabled, signing_enabled, app=PW, target=None, public=False):
    """Secret-free checks BEFORE a job may reference the signing environment."""
    require(enabled and signing_enabled and not planned['diagnostic'], 'Publication activation/source gate is closed')
    manifest, _ = _candidate(build, planned, app=app, target=target)
    if app == PG and planned['version'] in ('0.1.128', '0.1.130'):
        require(os.environ.get('PG_RECOVERY_PLAN_SHA256') == digest(canonical(planned)),
                'PG recovery needs approval for this exact plan')
    pending = _fresh(api, planned, app=app, target=target, public=public)
    verify_tag(target if target is not None else api, manifest, allow_missing=True)
    trust = update_verifier.production_trust(app=app)
    require(trust['active_signer'] is not None, 'Production signing trust is unprovisioned')
    update_verifier._public_key(trust, trust['active_signer'], app=app)
    environment = api.request(PREFIX + '/environments/' + app.environment)
    require(environment is not None and environment.get('name') == app.environment and
            environment.get('deployment_branch_policy') == {'protected_branches': False, 'custom_branch_policies': True},
            'Pre-existing signing environment with explicit main-only policy required')
    rules = api.pages('/environments/' + app.environment + '/deployment-branch-policies', 'branch_policies')
    require(len(rules) == 1 and rules[0].get('name') == 'main' and rules[0].get('type') == 'branch',
            'Signing environment must allow only the main branch')
    return pending


class CatalogLeaseChanged(ValueError):
    """The catalog claim is no longer ours to release."""


@contextmanager
def app_catalog_writer(api, source):
    ref = 'heads/' + release_catalog.LOCK_BRANCH
    deadline = time.monotonic() + 300
    while True:
        if api.request(PREFIX + '/git/ref/' + ref) is None:
            try:
                # The pinned main commit is already on GitHub. Creating this ref
                # uploads no objects and cannot replace a work or app owner's ref.
                api.request(PREFIX + '/git/refs', method='POST', value={'ref': 'refs/' + ref, 'sha': source})
                break
            except RefAlreadyExists:
                pass
        require(time.monotonic() < deadline, 'Catalog lease busy; retry publication')
        time.sleep(2)

    lost = False

    def confirm():
        nonlocal lost
        owner = api.request(PREFIX + '/git/ref/' + ref)
        if not owner or owner['object']['sha'] != source:
            lost = True
            raise CatalogLeaseChanged('Catalog lease changed')

    try:
        confirm()
        yield confirm
    finally:
        # Never reclaim a lost lease or mask the original ownership failure.
        if not lost:
            confirm()
            api.request(PREFIX + '/git/refs/' + ref, method='DELETE')


@contextmanager
def distribution_writer(api, planned, app, *, before_claim=None):
    prefix = repository_prefix(api)
    ref = 'heads/' + release_catalog.LOCK_BRANCH
    read_path = prefix + '/git/ref/' + ref
    if app in (PE, PW):
        require(api.request(read_path) is None, 'Distribution catalog claim busy')
    tree = validate_distribution(api, app)
    nonce = uuid4().hex
    message = f'Picross {app.key} distribution claim {digest(canonical(planned))} {nonce}'
    created = api.request(prefix + '/git/commits', method='POST', value={
        'message': message, 'tree': tree, 'parents': [app.distribution.anchor]})
    sha = created['sha']
    require(re.fullmatch('[0-9a-f]{40}', sha), 'Invalid claim commit')
    commit = api.request(prefix + '/git/commits/' + sha)
    require(commit and commit['sha'] == sha and commit['message'] == message and commit['tree']['sha'] == tree and
            [row['sha'] for row in commit['parents']] == [app.distribution.anchor], 'Unbound claim commit')

    def confirm():
        owner = api.request(read_path)
        require(owner and owner['ref'] == 'refs/' + ref and owner['object']['type'] == 'commit' and
                owner['object']['sha'] == sha, 'Distribution claim is no longer owned')

    if before_claim:
        before_claim()
    deadline = time.monotonic() + 300
    while True:
        if api.request(read_path) is None:
            try:
                api.request(prefix + '/git/refs', method='POST', value={'ref': 'refs/' + ref, 'sha': sha})
            except RefAlreadyExists:
                if app in (PE, PW):
                    raise
            except RuntimeError:
                confirm()  # A lost response only recovers this exact generation.
                break
            else:
                confirm()
                break
        require(app not in (PE, PW) and time.monotonic() < deadline, 'Distribution catalog claim busy')
        time.sleep(2)

    print(f'{app.key.upper()} distribution claim {sha}', flush=True)
    try:
        yield confirm
    finally:
        confirm()
        try:
            api.request(prefix + '/git/refs/' + ref, method='DELETE')
        except RuntimeError:
            if api.request(read_path) is not None:
                raise
        # A competing writer may acquire after release; its generation is never released here.
        owner = api.request(read_path)
        require(owner is None or owner['object']['sha'] != sha, 'Distribution claim release not confirmed')


def draft_body(app, manifest, manifest_raw, signature_raw, planned):
    stage = 'APP-A' if app == PG else 'APP-B1'
    return (f'{app.key.upper()} {stage} {manifest["tag"]}\nSource: {manifest["source_commit"]}\n'
            f'Fingerprint: {manifest["payload_fingerprint"]}\nManifest: {digest(manifest_raw)}\n'
            f'Trust: {planned["trust_sha256"]}\nSignature: {digest(signature_raw)}')


def confirm_distribution_ref(api, ref, anchor, mutate):
    path = repository_prefix(api) + '/git/ref/' + ref.removeprefix('refs/')
    current = api.request(path)
    if current is None:
        try:
            mutate('/git/refs', method='POST', value={'ref': ref, 'sha': anchor})
        except RuntimeError:
            current = api.request(path)
            if current is None and api.distribution != PW.distribution:
                raise
        else:
            current = api.request(path)
        # One POST, including on an uncertain response. Only absence
        # permits another observation. A conflicting ref fails immediately.
        if api.distribution == PW.distribution:
            for delay in (1, 2):
                if current is not None:
                    break
                time.sleep(delay)
                current = api.request(path)
    require(current and current['ref'] == ref and current['object']['type'] == 'commit' and
            current['object']['sha'] == anchor, 'Conflicting distribution ref')


def check_distribution_assets(target, draft, uploads, *, complete):
    assets = draft['assets']
    if target.distribution == PW.distribution:
        path = '/releases/' + str(draft['id'])
        direct = target.request(repository_prefix(target) + path)
        require(direct and pg_identity(draft) == pg_identity(direct) ==
                pg_identity(dict(draft, assets=target.pages(path + '/assets'))),
                'PW draft views disagree')
    names = {a['name'] for a in assets}
    require(len(names) == len(assets) and names <= uploads.keys() and
            (not complete or names == uploads.keys()), 'Changed distribution candidate inventory')
    for asset in assets:
        require(target.asset(asset) == uploads[asset['name']], 'Changed distribution candidate bytes')
    return names


def pw_snapshot(target, rows, tag):
    # A reservation hash can change without altering a release row.
    refs = distribution_refs(target, PW, RESERVATION_PREFIX)
    return (sorted(pg_identity(r) for r in rows if r['tag_name'] != tag),
            {ref for ref in refs if not ref.startswith(tag + '/')})


def publish(api, build, planned, *, enabled, signing_enabled=False, secret=None, app=PW, target=None):
    if target is not None:
        require(getattr(target, 'token', None) and not getattr(target, 'read_only', False) and
                target.token != getattr(api, 'token', None), 'Separate target write credential required')
    draft, reservation = authorize(api, build, planned, enabled=enabled, signing_enabled=signing_enabled,
                                   app=app, target=target)
    if app == PW and target is not None:
        require(target.request(repository_prefix(target) + '/git/ref/heads/' + release_catalog.LOCK_BRANCH)
                is None, 'PW catalog claim busy')
    provenance, files = _candidate(build, planned, app=app, target=target)
    if app == PW:
        check_pw_approval(planned, target)
    manifest_raw, signature_raw = update_verifier.sign_candidate(provenance, files, secret, app=app)
    manifest = validate_manifest(strict_json(manifest_raw), app=app)

    if target is not None:
        if draft is not None:
            require(draft['tag_name'] == manifest['tag'] and
                    draft['body'] == draft_body(app, manifest, manifest_raw, signature_raw, planned),
                    'Existing release is not this recoverable draft')
            if reservation is not None:
                require(reservation[1] == digest(manifest_raw) and
                        release_files(target, draft, app=app, authority_record=True)['sha256'] == reservation[1],
                        'Draft differs from its version reservation')
            if app in (PE, PW):
                require(draft.get('name') == manifest['tag'], 'Changed distribution draft title')
                uploads = {**files, MANIFEST: manifest_raw, update_verifier.SIGNATURE: signature_raw}
                check_distribution_assets(target, draft, uploads, complete=reservation is not None)

        history = None

        def before_claim():
            # Recheck after signing and again before acquiring the claim ref.
            nonlocal history
            active, reserved = _fresh(api, planned, app=app, target=target)
            require(release_identity(active) == release_identity(draft) and reserved == reservation,
                    'PW candidate changed before claim')
            rows, elapsed = release_catalog.catalog(
                lambda path: target.request(repository_prefix(target) + '/' + path))
            release_catalog.capacity(rows, elapsed, manifest['tag'],
                                     release_catalog.SIGNED_ASSETS - (len(draft['assets']) if draft else 0),
                                     reserved_apps=0)
            snapshot = pw_snapshot(target, rows, manifest['tag'])
            require(history is None or history == snapshot, 'PW history changed before claim')
            history = snapshot
            require(trusted_run(api, planned['run_id'], manifest['source_commit']) == planned['run_attempt'],
                    'Source CI attempt changed')
            check_pw_approval(planned, target)

        if app == PW:
            before_claim()
        with distribution_writer(target, planned, app, before_claim=before_claim if app == PW else None) as confirm:
            return _publish_locked(api, build, planned, enabled, signing_enabled, app,
                                   manifest, manifest_raw, signature_raw, files, target=target, confirm=confirm,
                                   expected_draft=draft, expected_reservation=reservation,
                                   expected_history=history)

    with app_catalog_writer(api, manifest['source_commit']) as confirm:
        if app == PG:
            confirm()
            active, rows = authorize(api, build, planned, enabled=enabled, signing_enabled=signing_enabled, app=PG)
            require(sorted(map(pg_identity, rows)) == sorted(map(pg_identity, reservation)),
                    'PG catalog changed during claim acquisition')
            update_verifier.verify_candidate(manifest_raw, signature_raw, files, app=PG)
            return PGPublication(api, planned, manifest, manifest_raw, signature_raw, files, confirm, rows).run(active)
        return _publish_locked(api, build, planned, enabled, signing_enabled, app, manifest, manifest_raw,
                               signature_raw, files, confirm=confirm)


def release_identity(row):
    return None if row is None else pg_identity(row)


def pg_identity(row):
    # Exclude mutable download counters and API links.
    assets = sorted((a['id'], a['name'], a['state'], a['size'], a['digest']) for a in row['assets'])
    return canonical([row.get(k) for k in ('id', 'tag_name', 'name', 'target_commitish', 'draft',
                                            'prerelease', 'published_at', 'body')] + [assets])


# PG-PUB-STAU: every PG release and asset is written by the Actions bot.
PG_WRITER = 'github-actions[bot]'
PG_RESERVED_IDS = frozenset((PG_RESERVED[0], 487184982, 487247862))


def pg_starter(asset):
    # D4: GitHub's state for an upload that never finished.
    return asset.get('state') == 'starter'


def pg_uploader(asset):
    return (asset.get('uploader') or {}).get('login')


def pg_own_asset(asset):
    # Size and digest of an unfinished upload prove nothing and may differ between views.
    keys = ('id', 'name', 'state') + (() if pg_starter(asset) else ('size', 'digest'))
    return canonical([asset.get(k) for k in keys] + [pg_uploader(asset)])


class PGPublication:
    """One signed candidate under the catalog claim. Only reads may repeat."""

    def __init__(self, api, planned, manifest, raw, signature, files, confirm, rows):
        self.api = api
        self.planned = planned
        self.manifest = manifest
        self.confirm = confirm
        self.uploads = {**files, MANIFEST: raw, update_verifier.SIGNATURE: signature}
        self.tag = manifest['tag']
        self.source = manifest['source_commit']
        self.fields = dict(tag_name=self.tag, name=self.tag, target_commitish=self.source,
                           prerelease=False, body=draft_body(PG, manifest, raw, signature, planned))
        history = [r for r in rows if r['tag_name'] != self.tag]
        self.snapshot = {r['id']: pg_identity(r) for r in history}
        require(len(self.snapshot) == len(history), 'Ambiguous PG catalog snapshot')
        self.tags = {r['tag_name']: r['target_commitish'] for r in rows
                     if r['tag_name'].startswith('pg-') and not r['draft']}
        self.identity = None
        self.present = {}
        self.unfinished = {}  # D4: own starter assets of this source's draft, by name.
        self.deleted = set()
        self.rows = None
        self.prior = None  # Exact pre-retarget draft identity; only it may lag after the PATCH.
        self.orphan = None
        self.phase = 'resume'
        self.attempt = 1

    def stable_catalog(self):
        """D1: one release-list observation, tolerant to page shifts after own writes."""
        rows, elapsed = release_catalog.catalog(lambda path: self.api.request(PREFIX + '/' + path))
        by_id = {}
        for row in rows:
            identity = row.get('id')
            self.check(type(identity) is int and identity > 0, 'catalog', 'id')
            if identity in by_id:
                # A row repeated across a page boundary is the same entry, never a variant.
                self.check(pg_identity(by_id[identity]) == pg_identity(row), 'catalog', 'duplicate id')
            else:
                by_id[identity] = row
        for identity, row in by_id.items():
            expected = self.snapshot.get(identity)
            self.check(expected == pg_identity(row) if expected else row['tag_name'] == self.tag,
                       'catalog', 'history')
        missing = [i for i in self.snapshot if i not in by_id]
        if len(missing) > release_catalog.PAGE_LIMIT - 1:
            return list(by_id.values()), elapsed, True
        for identity in missing:
            direct = self.api.request(PREFIX + f'/releases/{identity}')
            self.check(direct is not None and pg_identity(direct) == self.snapshot[identity], 'catalog', 'history')
            by_id[identity] = direct
        return list(by_id.values()), elapsed, False

    def check(self, condition, view, field):
        require(condition, f'PG {self.phase} view={view} attempt={self.attempt} field={field}')

    def bind(self, row, view):
        for key, value in self.fields.items():
            self.check(key in row and row[key] == value and type(row[key]) is type(value), view, key)
        identity = row.get('id')
        self.check(type(identity) is int and identity > 0 and self.identity in (None, identity), view, 'id')
        self.identity = identity
        self.check(type(row.get('draft')) is bool and (row['draft'] or self.phase == 'publish'), view, 'draft')
        self.check('published_at' in row and (row['published_at'] is None if row['draft']
                                              else bool(row['published_at'])), view, 'published_at')
        return row['draft'] and self.phase == 'publish'

    def assets(self, rows, view, added=None, *, resume=False, single=False):
        """Check one view; returns the field that still lags, if any."""
        names, lag = set(), None
        for asset in rows:
            name = asset['name']
            self.check(name not in names and name in self.uploads, view, 'asset.name')
            names.add(name)
            starter = pg_starter(asset)
            self.check(asset.get('state') == 'uploaded' or
                       starter and (name in self.unfinished or name == added), view, 'asset.state')
            self.check(resume or name in self.present or name in self.unfinished or name == added, view, 'asset.name')
            if starter:
                self.check(pg_uploader(asset) == PG_WRITER, view, 'asset.uploader')
            else:
                raw = self.uploads[name]
                for key, value in [('size', len(raw)), ('digest', 'sha256:' + digest(raw))]:
                    self.check(asset.get(key) == value, view, 'asset.' + key)
            identity = asset.get('id')
            self.check(type(identity) is int and identity > 0 and
                       (self.present.get(name) == identity or
                        (name not in self.present and identity not in self.present.values())), view, 'asset.id')
            if name in self.unfinished:
                self.check(pg_own_asset(asset) == self.unfinished[name], view, 'asset.identity')
                if name in self.deleted:
                    lag = lag or 'asset.deleted'
                continue
            self.present[name] = identity
            if starter:
                lag = 'asset.state'  # D7: only the file just uploaded gets here.
        self.check(single or self.present.keys() - names <= {added}, view, 'asset.inventory')
        # D5: only the asset view must show an unfinished upload.
        self.check(view != 'assets' or self.unfinished.keys() - self.deleted <= names, view, 'asset.inventory')
        return lag or ('asset.missing' if added is not None and added not in names else None)

    def read(self, added):
        self.confirm()
        rows, elapsed, shifted = self.stable_catalog()
        candidates = [r for r in rows if r['tag_name'] == self.tag]
        self.check(len(candidates) <= 1, 'catalog', 'duplicate')
        lag = [('catalog', 'history')] if shifted else []
        if candidates:
            self.check(self.identity is not None or self.phase == 'create', 'catalog', 'unexpected draft')
            entry = candidates[0]
            if self.prior is not None and pg_identity(entry) == self.prior:
                lag.append(('catalog', 'retarget'))
            else:
                if self.bind(entry, 'catalog'):
                    lag.append(('catalog', 'draft'))
                if field := self.assets(entry['assets'], 'catalog', added):
                    lag.append(('catalog', field))
        elif self.phase == 'create':
            lag.append(('catalog', 'release.missing'))
        else:
            self.check(self.identity is None, 'catalog', 'release.missing')

        direct, inventory = None, []
        if self.identity is not None:
            path = f'/releases/{self.identity}'
            direct = self.api.request(PREFIX + path)
            if direct is None and self.phase == 'create':
                lag.append(('release', 'missing'))
            else:
                self.check(direct is not None, 'release', 'missing')
                if self.prior is not None and pg_identity(direct) == self.prior:
                    lag.append(('release', 'retarget'))
                else:
                    if self.bind(direct, 'release'):
                        lag.append(('release', 'draft'))
                    if field := self.assets(direct['assets'], 'release', added):
                        lag.append(('release', field))
                if candidates and not entry['draft'] and not direct['draft']:
                    self.check(entry['published_at'] == direct['published_at'], 'release', 'published_at')
            if direct is not None or self.phase != 'create':
                inventory = self.api.pages(path + '/assets')
                if field := self.assets(inventory, 'assets', added):
                    lag.append(('assets', field))

        tags = pg_tags(self.api)
        ref = self.api.request(PREFIX + '/git/ref/tags/' + self.tag)
        if self.phase == 'publish':
            target = tags.pop(self.tag, None)
            if target is None:
                lag.append(('tags', 'missing'))
            else:
                self.check(target == self.source, 'tags', 'target')
            if ref is None:
                lag.append(('tag', 'missing'))
            else:
                self.check(ref['object']['type'] == 'commit' and ref['object']['sha'] == self.source, 'tag', 'target')
        else:
            self.check(ref is None, 'tag', 'unexpected')
        self.check(tags == self.tags, 'tags', 'history')
        release_catalog.capacity(rows, elapsed, self.tag,
                                 len(self.uploads) - (len(entry['assets']) if candidates else 0), reserved_apps=0)
        self.confirm()
        self.rows = rows
        return lag, direct, inventory

    def reconcile(self, phase, added=None, observe=None):
        self.phase = phase
        deadline = time.monotonic() + 45
        for self.attempt, delay in enumerate((0, 1, 2, 4), 1):
            if delay:
                self.check(time.monotonic() + delay < deadline, 'clock', 'deadline')
                time.sleep(delay)
            self.check(time.monotonic() < deadline, 'clock', 'deadline')
            self.api.pg_read_deadline = deadline
            try:
                if delay and phase != 'publish':
                    self.check_source()
                lag, entry, inventory = observe() if observe else self.read(added)
            finally:
                self.api.pg_read_deadline = None
            self.check(time.monotonic() < deadline, 'clock', 'deadline')
            if not lag:
                for asset in inventory:
                    # Never read the bytes of an unfinished upload.
                    if asset['name'] not in self.unfinished and (phase == 'resume' or asset['name'] == added):
                        try:
                            raw = self.api.asset(asset)
                        except ValueError:
                            raise ValueError(f'PG {phase} view=assets attempt={self.attempt} field=bytes') from None
                        self.check(raw == self.uploads[asset['name']], 'assets', 'bytes')
                return entry
        # Other views may merely omit an unfinished upload; its state is the cause.
        self.check(False, *next((row for row in lag if row[1] == 'asset.state'), lag[0]))

    def check_source(self):
        self.check(digest(canonical(update_verifier.production_trust(app=PG))) == self.planned['trust_sha256'],
                   'trust', 'sha256')
        if self.planned['version'] in ('0.1.128', '0.1.130'):
            self.check(os.environ.get('PG_RECOVERY_PLAN_SHA256') == digest(canonical(self.planned)),
                       'plan', 'approval')
        try:
            attempt = trusted_run(self.api, self.planned['run_id'], self.source)
        except ValueError:
            raise ValueError(f'PG {self.phase} view=ci attempt={self.attempt} field=main/push') from None
        self.check(attempt == self.planned['run_attempt'], 'ci', 'run_attempt')
        self.confirm()

    def write(self, phase, path, *, added=None, **options):
        self.phase, self.attempt = phase, 1
        # Binary downloads can outlast the metadata snapshot.
        if self.present and phase == 'upload':
            self.reconcile('preflight')
            self.phase = phase
        self.check_source()
        try:
            response = self.api.request(PREFIX + path, **options)
        except (RuntimeError, OSError, HTTPException, json.JSONDecodeError, UnicodeDecodeError):
            # A transport failure says nothing about whether GitHub applied the write.
            response = None
        if response is not None:
            if added:
                try:
                    asset = strict_json(response)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    return self.reconcile(phase, added)
                self.check(asset.get('name') == added, 'response', 'asset.name')
                self.assets([asset], 'response', added, single=True)
            else:
                self.bind(response, 'response')
                self.assets(response['assets'], 'response')
        return self.reconcile(phase, added)

    def delete_asset(self, identity):
        self.attempt = 1
        self.check_source()
        try:
            self.api.request(PREFIX + f'/releases/assets/{identity}', method='DELETE')
        except (RuntimeError, OSError, HTTPException, json.JSONDecodeError, UnicodeDecodeError):
            pass  # Unknown outcome: only the following reads decide.

    def clean_unfinished(self, starters):
        """D6: delete only the verified unfinished uploads of this source's own draft."""
        for name in sorted(starters):
            # The resume downloads can outlast the observed state.
            self.reconcile('cleanup')
            self.delete_asset(starters[name])
            self.deleted.add(name)
            self.reconcile('cleanup')
            del self.unfinished[name]
            self.deleted.remove(name)

    def run(self, draft):
        try:
            return self.publish(draft)
        except CatalogLeaseChanged:
            raise ValueError(f'PG {self.phase} view=claim attempt={self.attempt} field=owner.sha') from None
        except (KeyError, TypeError, IndexError, UnicodeError, OSError, HTTPException, RuntimeError) as error:
            raise ValueError(f'PG {self.phase} view=api attempt={self.attempt} field={type(error).__name__}') from None

    def orphan_fields(self, row, view):
        """D2-1/2/4 for one view of a superseded own draft; returns the old source."""
        tag = self.tag
        for key, value in dict(tag_name=tag, name=tag, draft=True, prerelease=False, published_at=None).items():
            self.check(key in row and row[key] == value and type(row[key]) is type(value), view, key)
        self.check(tag not in PG_RESERVED_TAGS, view, 'reserved')
        identity = row.get('id')
        self.check(type(identity) is int and identity > 0 and identity not in PG_RESERVED_IDS and
                   self.identity in (None, identity), view, 'id')
        body = row.get('body')
        match = re.fullmatch(
            f'PG APP-A {re.escape(tag)}\nSource: ([0-9a-f]{{40}})\nFingerprint: [0-9a-f]{{64}}\n'
            f'Manifest: ([0-9a-f]{{64}})\nTrust: {re.escape(self.planned["trust_sha256"])}\n'
            'Signature: ([0-9a-f]{64})', body) if isinstance(body, str) else None
        self.check(match is not None and match[1] != self.source, view, 'body')
        self.check(row.get('target_commitish') == match[1], view, 'target_commitish')
        self.check((row.get('author') or {}).get('login') == PG_WRITER, view, 'author')
        if self.orphan is not None:
            self.check(pg_identity(dict(row, assets=[])) == self.orphan['identity'], view, 'identity')
        return match

    def orphan_assets(self, rows, view, remaining, deleted):
        """D2-5/D4 for one view while own assets are removed; a deleted asset may still be visible."""
        names, lag = set(), False
        for asset in rows:
            name = asset.get('name')
            self.check(name not in names and name in self.uploads, view, 'asset.name')
            names.add(name)
            self.check(asset.get('state') == 'uploaded' or pg_starter(asset), view, 'asset.state')
            self.check(pg_uploader(asset) == PG_WRITER, view, 'asset.uploader')
            self.check(type(asset.get('id')) is int and asset['id'] > 0, view, 'asset.id')
            if self.orphan is not None:
                self.check(self.orphan['assets'].get(name) == pg_own_asset(asset), view, 'asset.identity')
                lag |= name in deleted
        # D5: only the asset view must show an unfinished upload.
        optional = self.orphan['unfinished'] if self.orphan is not None and view != 'assets' else set()
        self.check(remaining - optional <= names, view, 'asset.inventory')
        return lag

    def orphan_read(self, remaining, deleted):
        self.confirm()
        rows, elapsed, shifted = self.stable_catalog()
        lag = [('catalog', 'history')] if shifted else []
        candidates = [r for r in rows if r['tag_name'] == self.tag]
        self.check(len(candidates) == 1, 'catalog', 'duplicate' if candidates else 'release.missing')
        direct = self.api.request(PREFIX + f'/releases/{self.identity}')
        self.check(direct is not None, 'release', 'missing')
        inventory = self.api.pages(f'/releases/{self.identity}/assets')
        for view, row, assets in (('catalog', candidates[0], candidates[0]['assets']),
                                  ('release', direct, direct['assets']), ('assets', None, inventory)):
            if row is not None:
                self.orphan_fields(row, view)
            if self.orphan_assets(assets, view, remaining, deleted):
                lag.append((view, 'asset.deleted'))
        tags = pg_tags(self.api)
        self.check(self.tag not in tags and self.api.request(PREFIX + '/git/ref/tags/' + self.tag) is None,
                   'tag', 'unexpected')
        self.check(tags == self.tags, 'tags', 'history')
        release_catalog.capacity(rows, elapsed, self.tag, len(self.uploads), reserved_apps=0)
        self.confirm()
        self.rows = rows
        return lag, direct, []

    def adopt(self, draft):
        """D2: take over a superseded own unpublished draft of the planned tag.

        Only its own assets are deleted, one by one, then the draft is retargeted.
        Every intermediate state stays adoptable by the next run; nothing else is deleted.
        """
        self.phase, self.attempt = 'adopt', 1
        match = self.orphan_fields(draft, 'resume')
        old = match[1]
        self.identity = draft['id']
        self.orphan_assets(draft['assets'], 'resume', set(), set())
        # D5: the catalog and release views may omit an unfinished upload.
        rows = self.api.pages(f'/releases/{self.identity}/assets')
        self.orphan_assets(rows, 'assets', set(), set())
        inventory = {a['name']: a for a in rows}
        unfinished = {name for name, a in inventory.items() if pg_starter(a)}
        self.orphan = {'identity': pg_identity(dict(draft, assets=[])), 'unfinished': unfinished,
                       'assets': {name: pg_own_asset(a) for name, a in inventory.items()}}
        self.reconcile('adopt', observe=lambda: self.orphan_read(set(self.orphan['assets']), set()))
        self.phase, self.attempt = 'adopt', 1
        # D2-5: finished originals still bind the old source, the planned version and this tag.
        if MANIFEST in inventory.keys() - unfinished:
            raw = self.api.asset(inventory[MANIFEST])
            self.check(digest(raw) == match[2], 'manifest', 'sha256')
            manifest = strict_json(raw)
            self.check(isinstance(manifest, dict) and manifest.get('source_commit') == old and
                       manifest.get('version') == self.planned['version'] and manifest.get('tag') == self.tag,
                       'manifest', 'binding')
        if update_verifier.SIGNATURE in inventory.keys() - unfinished:
            self.check(digest(self.api.asset(inventory[update_verifier.SIGNATURE])) == match[3],
                       'signature', 'sha256')
        # D2-3: the old source is a real ancestor of this main source.
        compare = self.api.request(PREFIX + f'/compare/{old}...{self.source}?per_page=1')
        self.check(isinstance(compare, dict) and compare.get('status') == 'ahead' and
                   compare.get('behind_by') == 0 and type(compare.get('ahead_by')) is int and
                   compare['ahead_by'] > 0 and (compare.get('merge_base_commit') or {}).get('sha') == old,
                   'compare', 'ancestor')
        remaining, deleted = set(inventory), set()
        for name in sorted(inventory):
            self.delete_asset(inventory[name]['id'])
            remaining.discard(name)
            deleted.add(name)
            self.reconcile('adopt', observe=lambda: self.orphan_read(set(remaining), set(deleted)))
        self.prior = pg_identity(dict(draft, assets=[]))
        # Without tag_name GitHub drops the draft's tag and renames it to untagged-*.
        self.write('retarget', f'/releases/{self.identity}', method='PATCH',
                   value={'tag_name': self.tag, 'target_commitish': self.source, 'name': self.tag,
                          'body': self.fields['body'], 'draft': True})
        self.prior = None

    def publish(self, draft):
        starters = {}
        if draft and draft.get('target_commitish') != self.source:
            self.adopt(draft)
        elif draft:
            self.bind(draft, 'resume')
            for asset in self.api.pages(f'/releases/{self.identity}/assets'):
                if pg_starter(asset):
                    self.check(asset['name'] not in starters, 'assets', 'asset.name')
                    self.unfinished[asset['name']] = pg_own_asset(asset)
                    starters[asset['name']] = asset['id']
            self.assets(draft['assets'], 'resume', resume=True)
        self.reconcile('resume')
        self.clean_unfinished(starters)
        if not draft:
            self.write('create', '/releases', method='POST', value=dict(self.fields, draft=True, make_latest='false'))
        path = f'/releases/{self.identity}'
        for name, raw in self.uploads.items():
            if name not in self.present:
                self.write('upload', path + '/assets?name=' + urllib.parse.quote(name),
                           method='POST', raw=raw, upload=True, added=name)
        self.check(release_files(self.api, self.api.request(PREFIX + path), app=PG) == self.manifest,
                   'draft', 'signed bytes')
        self.reconcile('visibility')
        # D1: the final authority check reads the stabilized catalog of this observation.
        _fresh(self.api, self.planned, app=PG, rows=self.rows)
        published = self.write('publish', path, method='PATCH', value={'draft': False, 'make_latest': 'true'})
        self.check(release_files(self.api, published, app=PG) == self.manifest, 'published', 'signed bytes')
        self.confirm()
        return published['html_url']


def _publish_locked(api, build, planned, enabled, signing_enabled, app, manifest, manifest_raw, signature_raw, files,
                    *, target=None, confirm=None, expected_draft=None, expected_reservation=None, expected_history=None):
    catalog_api = api if target is None else target
    prefix = repository_prefix(catalog_api)
    guarded = target is not None and app in (PE, PW)
    target_commit = target_commitish(manifest)

    def fresh():
        pending = authorize(api, build, planned, enabled=enabled, signing_enabled=signing_enabled,
                            app=app, target=target)
        # The signed bytes must still be trusted at the final publication check.
        update_verifier.verify_candidate(manifest_raw, signature_raw, files, app=app)
        verify_tag(catalog_api, manifest, allow_missing=True)
        return pending

    def check_distribution_write(path, options):
        active, reserved = _fresh(api, planned, app=app, target=target)
        if path == '/releases':
            require(active is None, 'distribution draft appeared')
        else:
            require(active and active['id'] == release_id and active['body'] == body and
                    active['name'] == manifest['tag'], 'Changed distribution candidate')
            if options.get('upload'):
                require(reserved is None, 'distribution candidate reserved during upload')
            final = options['method'] == 'PATCH'
            names = check_distribution_assets(target, active, uploads, complete=path == '/git/refs' or final)
            require(names == present, 'distribution upload inventory changed')
            if reserved or expected_reservation or final or (
                    path == '/git/refs' and options['value']['ref'].startswith('refs/tags/')):
                require(reserved == (release_id, digest(manifest_raw)), 'Changed distribution candidate reservation')
            if final:
                verify_tag(target, manifest, allow_missing=False)
        current_rows, duration = catalog()
        stable = [release_identity(r) for r in current_rows if r['tag_name'] != manifest['tag']]
        require(sorted(stable) == snapshot, 'distribution catalog changed during publication')
        if expected_history is not None:
            require(pw_snapshot(target, current_rows, manifest['tag']) == expected_history,
                    'PW history changed during publication')
        candidates = [r for r in current_rows if r['tag_name'] == manifest['tag']]
        require(list(map(release_identity, candidates)) == ([release_identity(active)] if active else []),
                'distribution draft changed during preflight')
        release_catalog.capacity(current_rows, duration, manifest['tag'], len(uploads) - len(present), reserved_apps=0)
        require(trusted_run(api, planned['run_id'], manifest['source_commit']) == planned['run_attempt'],
                'Source CI attempt changed')

    def mutate(path, **options):
        if confirm is not None:
            if guarded:
                try:
                    confirm()
                    check_distribution_write(path, options)
                    confirm()
                    if app == PW:
                        check_pw_approval(planned, target)
                except RuntimeError as error:
                    # A failed preflight is never a lost response to a mutation.
                    raise ValueError(f'{app.key.upper()} preflight failed') from error
            else:
                confirm()
        try:
            return catalog_api.request(prefix + path, **options)
        except (HTTPException, OSError) as error:
            if app != PW or target is None:
                raise
            raise RuntimeError('Unconfirmed PW write response') from error

    def catalog():
        return release_catalog.catalog(lambda path: catalog_api.request(prefix + '/' + path))

    if guarded:
        confirm()
    rows, elapsed = catalog()
    active, reserved = fresh()

    if guarded:
        snapshot = sorted(release_identity(r) for r in rows if r['tag_name'] != manifest['tag'])
        if expected_history is not None:
            require(pw_snapshot(target, rows, manifest['tag']) == expected_history,
                    'PW history changed during claim acquisition')
    # Read by tag including drafts. Never overwrite or delete a foreign draft/tag.
    matches = [r for r in rows if r['tag_name'] == manifest['tag']]
    require(len(matches) <= 1, 'Ambiguous release candidate')
    if guarded:
        require(release_identity(matches[0] if matches else None) == release_identity(active) ==
                release_identity(expected_draft) and reserved == expected_reservation,
                'distribution candidate changed during claim acquisition')
    body = draft_body(app, manifest, manifest_raw, signature_raw, planned)
    uploads = {**files, MANIFEST: manifest_raw, update_verifier.SIGNATURE: signature_raw}
    present = {a['name'] for a in matches[0]['assets']} if matches else set()
    release_catalog.capacity(rows, elapsed, manifest['tag'], len(uploads.keys() - present), reserved_apps=0)
    if matches:
        entry = matches[0]
    else:
        try:
            entry = mutate('/releases', method='POST', value={'tag_name': manifest['tag'],
                'target_commitish': target_commit, 'name': manifest['tag'], 'body': body,
                'draft': True, 'prerelease': False, 'make_latest': 'false'})
        except RuntimeError:
            if target is None:
                raise
            matches = [row for row in catalog()[0] if row['tag_name'] == manifest['tag']]
            if len(matches) != 1:
                raise
            entry = matches[0]
    require(entry['draft'] is True and entry['target_commitish'] == target_commit and
            entry['tag_name'] == manifest['tag'] and entry['body'] == body and not entry['prerelease'],
            'Existing release is not this recoverable draft')
    release_id = entry['id']
    existing = catalog_api.pages(f'/releases/{release_id}/assets')
    require(len({a['name'] for a in existing}) == len(existing), 'Duplicate draft assets')
    existing = {a['name']: a for a in existing}
    require(set(existing) <= set(uploads), 'Foreign assets on candidate draft')
    for name, raw in uploads.items():
        if name in existing:
            require(catalog_api.asset(existing[name]) == raw, 'Conflicting existing asset; no overwrite')
        else:
            try:
                mutate(f'/releases/{release_id}/assets?name=' + urllib.parse.quote(name),
                       method='POST', raw=raw, upload=True)
            except RuntimeError:
                if target is None:
                    raise
                recovered = [row for row in catalog_api.pages(f'/releases/{release_id}/assets') if row['name'] == name]
                if len(recovered) != 1 or catalog_api.asset(recovered[0]) != raw:
                    raise
            present.add(name)
    # Round-trip every uploaded byte before publication, not only metadata.
    path = f'/releases/{release_id}'
    current = catalog_api.request(prefix + path)
    require(current['draft'] is True and current['body'] == body, 'Draft changed during upload')
    require(release_files(catalog_api, current, app=app) == manifest,
            'Candidate round-trip mismatch')
    if target is not None:
        # Keep the version reserved independently of its release entry and ordinary tag.
        ref = f'{RESERVATION_PREFIX}{manifest["tag"]}/{release_id}/{digest(manifest_raw)}'
        confirm_distribution_ref(target, ref, target_commit, mutate)
        confirm_distribution_ref(target, 'refs/tags/' + manifest['tag'], target_commit, mutate)
    fresh()
    rows, elapsed = catalog()
    release_catalog.capacity(rows, elapsed, manifest['tag'], 0, reserved_apps=0)
    try:
        published = mutate(path, method='PATCH', value={'draft': False, 'make_latest': 'true'})
    except RuntimeError:
        if target is None:
            raise
        published = catalog_api.request(prefix + path)
    if target is not None:
        published = catalog_api.request(prefix + path)
    require(published and published['id'] == release_id and published['body'] == body and
            not published['draft'] and release_files(catalog_api, published, app=app) == manifest,
            'Publication not confirmed')
    if app == PW and target is not None:
        confirm()
        require(published.get('name') == manifest['tag'] and published.get('published_at') and
                pw_snapshot(target, catalog()[0], manifest['tag']) == expected_history,
                'PW release or history changed at visibility')
        latest, pending, reserved = distribution_authority(api, target, app)
        require(latest['id'] == release_id and latest['sha256'] == digest(manifest_raw) and
                latest['signature_sha256'] == digest(signature_raw) and pending is None and reserved is None,
                'PW publication inventory not confirmed')
    return published['html_url']


def main(*, app=PW):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('plan', 'seal', 'authorize', 'publish'))
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--build', type=Path)
    parser.add_argument('--inspection', type=Path)
    args = parser.parse_args()
    if args.command == 'plan':
        source = git(args.root, 'rev-parse', 'HEAD').decode().strip()
        event = strict_json(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
        run_id = None
        require(os.environ['GITHUB_REPOSITORY'] == REPOSITORY, 'Foreign workflow repository')
        if os.environ['GITHUB_EVENT_NAME'] == 'workflow_run':
            run_id = event['workflow_run']['id']
            require(event['action'] == 'completed' and event['workflow_run']['head_sha'] == source,
                    'Wrong triggering source')
        else:
            require(os.environ['GITHUB_EVENT_NAME'] == 'workflow_dispatch', 'Unsupported release event')
        target = (GitHub(os.environ['GH_TOKEN'], distribution=app.distribution, read_only=True)
                  if app.distribution else None)
        result = plan(GitHub(os.environ['GH_TOKEN']), args.root, source, run_id, app=app, target=target)
        args.plan.write_bytes(canonical(result))
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('version=' + (result['version'] or '') + '\n')
            output.write('changed=' + str(result['version'] is not None).lower() + '\n')
        print(json.dumps({k: result[k] for k in ('source_commit', 'payload_fingerprint', 'version', 'diagnostic')}))
    elif args.command == 'seal':
        seal(args.build, args.inspection, strict_json(args.plan.read_bytes()), app=app)
    else:
        require(os.environ['GITHUB_EVENT_NAME'] == 'workflow_run' and os.environ['GITHUB_REF'] == 'refs/heads/main' and
                os.environ['GITHUB_REPOSITORY'] == REPOSITORY, 'Publisher must run from repository main')
        operation = authorize if args.command == 'authorize' else publish
        plan_bytes = args.plan.read_bytes()
        planned = strict_json(plan_bytes)
        if app in (PG, PW):
            require(plan_bytes == canonical(planned), f'Noncanonical {app.key.upper()} plan')
        require(git(args.root, 'rev-parse', 'HEAD').decode().strip() == planned['source_commit'],
                'Publisher code must match the pinned main source')
        options = {'enabled': os.environ.get(app.key.upper() + '_RELEASE_ENABLED') == 'true',
                   'signing_enabled': os.environ.get(app.key.upper() + '_UPDATE_SIGNING_ENABLED') == 'true'}
        if app == PG and args.command == 'authorize':
            options['public'] = True
        if app.distribution:
            options['enabled'] &= os.environ.get(app.key.upper() + '_DISTRIBUTION_ENABLED') == 'true'
            if args.command == 'publish':
                token = os.environ.get('DISTRIBUTION_TOKEN')
                require(token and token.startswith('ghs_') and token != os.environ['GH_TOKEN'],
                        'Separate scoped installation token required')
                options['target'] = GitHub(token, distribution=app.distribution)
            else:
                options['target'] = GitHub(os.environ['GH_TOKEN'], distribution=app.distribution, read_only=True)
        if args.command == 'publish':
            options['secret'] = os.environ.get(app.key.upper() + '_UPDATE_SIGNING_KEY')
        result = operation(GitHub(os.environ['GH_TOKEN']), args.build, planned, app=app, **options)
        if args.command == 'authorize':
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
                output.write('authorized=true\n')
        else:
            print(result)


if __name__ == '__main__':
    main()
