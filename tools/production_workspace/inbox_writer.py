"""Adapter from an activated inbox order to the installed PW-LOCAL writer."""
from pathlib import Path
import re

from tools import production_git_workspace as ws, publish_git as git, work_publish as publisher
from tools.production_worktree_publish import previous_operation
from tools.puzzle_production import catalog_io as io, current_authoring as current, writer_wait
from tools.puzzle_production.authoring_package import require
from . import deliveries
from .inbox_contract import REPOSITORY, correction_options, delta, envelope, offer_request
from .sources import GitSource, check_commit


# Strip only a complete raw modification record. Keep additions, removals and mode changes.
MOTIF_EDIT = re.compile(rb'(?:^|(?<=\0)):100644 100644 [0-9a-f]{40} [0-9a-f]{40} M\0docs/production/MOTIF_IDEAS\.md\0')

# Only these forward edits clarify budget reporting (#914) or describe the UI
# (#917). A second changed path, different mode or unknown blob cannot match.
IMPORT_913 = b'4573b0d872443737f771261ec2305bef2ef00fcc'
IMPORT_914 = b'8fe7dd048b1dc5b318c41bc3714852f26ac3e158'
IMPORT_917 = b'86449648233ed6fd453cd3019655f00ee4b1560a'
COMPATIBLE_RULE_DIFFS = {b''} | {
    b':100644 100644 ' + old + b' ' + new + b' M\0docs/tools/PW_IMPORT.md\0'
    for old, new in ((IMPORT_913, IMPORT_914), (IMPORT_913, IMPORT_917), (IMPORT_914, IMPORT_917))
}


def build_offer(order, stage, root, *, predecessor=None, delivery=None, local=None, values=None, synthetic=False,
                transport=None):
    """Isolated PW-IMPORT or local intake. The writer needs the confirmed builder mirror."""
    from tools.puzzle_production.authoring_build_contract import names
    from tools.puzzle_production import raster_offers
    from tools.production_remote_inspect import motif_raster

    require(synthetic is True and order.get('test_only') is True and order.get('raster_flow') == current.OFFER_FLOW,
            'Explicit synthetic order required')
    order = io.json_bytes(current.encoded(order), 4 * current.LIMIT)
    source = order['source']
    previous = prior = None
    if predecessor is not None:
        prior = raster_offers.reopen_checked(predecessor, source['record_sha256'],
                                             lambda n, limit: io.read(root, n, limit),
                                             published_sha256=source['published_sha256'], transport=transport)
        previous = prior.job
    images = order.get('images', [])
    if delivery is not None:
        require(local is None and values is None, 'Choose one input route')
        raw, filename = delivery
        request = envelope(raw, filename, order, synthetic=True)['request']
        request = delta(order, request, previous, synthetic=True)
    else:
        require(isinstance(local, dict) and set(local) == {i['asset']['id'] for i in images},
                'Expected local sources by ID')
        files = []
        for image in images:
            asset = image['asset']
            ref = asset['file']
            files.append(dict(path=ref['file'], source=local[asset['id']], bytes=ref['bytes'], sha256=ref['sha256']))
        request = offer_request(order, previous, files, values=values, synthetic=True)

    job = request['record']
    if job['format'] in current.findings.V5:
        from tools.puzzle_production.offer_delivery import fixture
        fixture(root, job)
    files = {f['path']: f['source'] for f in request['files']}
    require(len(files) == len(request['files']) == len(images)
            and set(files) == {i['asset']['file']['file'] for i in images}, 'Different new image inventory')

    # Reserve metadata as files, even before the builder creates its journal.
    require(not any(part.startswith('.') for path in files for part in path.split('/')),
            'Hidden image destination')
    names([current.INDEX, current.path(job['puzzle_id']), *(ref['file'] for ref in current.references(job))])

    def read(name, limit):
        return io.read(stage, files[name], limit) if name in files else io.read(root, name, limit)

    with current.qualification.operation(fresh=True):
        checked = current.Checked(job, read, synthetic=True)
    if previous:
        before = raster_offers._checked_result(prior, previous)
        if before['ready'] and raster_offers.selection_changed(previous, job):
            # The contract binds the basis and charge for either correction outcome.
            commissioned = 'correction' in order
            reassigned = 'assignment' in order
            reassessed = 'reassess' in order and order['reassess']['previous']['id'] in previous['offer']['pair']
            require(commissioned or reassigned or reassessed,
                    'Ready offer requires explicit source change or commissioned correction')
        if 'assignment' in order:
            require(all(checked.qualified(k) for k in job['offer']['pair']), 'Incomplete template evidence')
    assessments = list(images)
    if 'reassess' in order:
        item = order['reassess']
        assessments.append(dict(item, asset=current.findings.subjects(job)[item['previous']['id']]))
    for image in assessments:
        asset = image['asset']
        key = current.qualification.key(job, asset, asset['role'], [asset['file'], asset.get('profile')])
        require(checked.facts[key]['mime'] == 'image/png', 'Expected a PNG original')
        if 'reassess' in order:
            # Retained originals can lose approval. Still demand a complete
            # inspection and technical evidence before recording the verdict.
            require(not checked.candidates[asset['id']]['missing'], 'Incomplete reassessment')
        else:
            require(checked.qualified(asset['id']), 'Incomplete image evidence')
        if asset['role'] == 'motif':
            png = checked.bound(asset['file'], 32 * current.LIMIT)
            preview = motif_raster(png, job['parameters']['approved'][0])
            require(io.checksum(preview) == image['preview_sha256'], 'Different template preview')
    checked.recheck()
    request['files'].sort(key=lambda f: f['path'])
    return _save_intake(order, delivery, request, stage, root, checked, prior)


def _save_intake(order, delivery, request, stage, root, checked, prior):
    from tools.puzzle_production import raster_offers
    from tools.puzzle_production.authoring_builder import authoring_writer, index_value
    from tools.puzzle_production.contract import digest

    job = request['record']
    # Re-derive intake on every retry. Unlike generated sweeps the original
    # delivery is available, so only its identity needs to enter the journal.
    identity = digest(['intake', order, delivery and io.checksum(delivery[0]), request])
    key = job['puzzle_id']
    path = current.path(key)
    root = io.external(root)

    def saved(name, limit):
        return io.read(root, name, limit)

    with authoring_writer(root, [key]) as db:
        checked.recheck()
        if prior:
            prior.recheck()
        pending = io.read(root, f'content/authoring/{key}/.current-operation.json', 20 * current.LIMIT, missing=True)
        built = None
        if pending is None:
            raw = io.read(db, current.offer_receipt(key), current.LIMIT, missing=True)
            receipt = io.json_bytes(raw, current.LIMIT) if raw else None
            if receipt and receipt['order_sha256'] == identity:
                require(any(row['record'] == path for row in index_value(saved(current.INDEX, 8 * current.LIMIT))['entries']),
                        'Missing saved offer index entry')
                built = dict(format=job['format'], status='reused', record=path, record_sha256=receipt['record_sha256'])
            else:
                require(all(io.read(root, f['path'], 32 * current.LIMIT, missing=True) is None
                            for f in request['files']), 'Expected unused image destinations')
        if built is None:
            recovery = dict(receipt=dict(order_sha256=identity, details={}))
            built = current._build_locked(request, stage, root, synthetic=True, recovery=recovery, receipt_root=db)
        fresh = raster_offers.reopen(saved(path, current.LIMIT), built['record_sha256'], saved)
        require(fresh == built.get('offer', fresh), 'Different saved offer')
        return dict(built, offer=fresh)


class StaleBuild(ValueError):
    """A verified foreign successor while the owned draft is still unpublished."""


class Writer:
    repository = REPOSITORY

    def __init__(self, state):
        self.root = Path(state) / 'import-writer'

    def check_access(self):
        with publisher.publisher_auth('env'):
            metadata = publisher.request('', 'GET')
        require(metadata.get('full_name') == self.repository and metadata.get('permissions', {}).get('push') is True,
                'Der gewählte Windows-Umgebungstoken benötigt Schreibzugriff auf das Produktionsrepository.')

    def bound_work(self, db, order):
        job = order['puzzle_id']
        leaf = order.get('work_leaf', 'job-' + job)
        if leaf != 'job-' + job:
            prefix = 'inbox-' + job + '.'
            require(leaf.startswith(prefix), 'Abweichender Arbeitsbaum.')
            check_commit(leaf[len(prefix):])
        work = io.safe(self.root, 'picross-production/' + leaf)
        owner = ws.read_binding(work)
        require(owner and owner['job'] == job and owner['role'] == 'job' and owner['store'] == str(db) and
                owner['branch'] is None and ws.git(work, 'rev-parse', '--abbrev-ref', 'HEAD') == 'HEAD',
                'Eigener Writer-Arbeitsstand fehlt.')
        return work

    def check_build_successor(self, db, order, actual):
        job = order['puzzle_id']
        expected = order['source']['work_head']
        parent = order.get('build_parent', expected or order['source']['main_commit'])
        with ws.job_writer(db, job):
            work = self.bound_work(db, order)
            require(ws.git(work, 'rev-parse', 'HEAD') == parent and not previous_operation(work, job, expected),
                    'Publikationsausgang zuerst anhand des lokalen Journals klären.')
            git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, actual)
            git.git(db, 'merge-base', '--is-ancestor', parent, actual)
            raw = publisher.remote_record(actual, job)
            publisher.bound_record(raw, job)
            require(raw == GitSource(db).read(actual, current.path(job), current.LIMIT),
                    'Nachfolgerrecord nicht unabhängig bestätigt.')
            require(git.remote_head(db, 'refs/heads/content/pw/' + job) == actual, 'Arbeitsstand erneut prüfen.')
        order['superseded_work'] = {'leaf': work.name, 'parent': parent}
        raise StaleBuild(f'Konflikt: Ein anderer Arbeitsstand ({actual}) ist veröffentlicht. '
                         f'Der eigene Build ist unveröffentlicht. Arbeitsbaum {work.name} und '
                         f'Eingangskopie inbox-stage/{order["request_id"]} bleiben erhalten. '
                         'Auftrag widerrufen, Quellen aktualisieren und neu binden.')

    def publish(self, order, request, stage, save):
        require(order.get('raster_flow') != current.OFFER_FLOW and (request is None or
                request.get('record', {}).get('raster_flow') != current.OFFER_FLOW),
                'Synthetic offers cannot publish')
        require(publisher.REPO == self.repository and git.REMOTE == 'https://github.com/' + self.repository + '.git',
                'Abweichender Writer oder Git-Zielort.')
        job = order['puzzle_id']
        expected = order['source']['work_head']
        if expected is None:
            publisher.work_refs.require_new_job(job)
        self.root.mkdir(exist_ok=True)
        with publisher.publisher_auth('env'), current.qualification.operation():
            _, db = ws.store_for(self.root, self.repository)
            with ws.job_writer(db, job):
                return self.publish_locked(db, order, request, stage, save, job, expected)

    def publish_locked(self, db, order, request, stage, save, job, expected):
        main = git.remote_head(db, 'refs/heads/main')
        actual = git.remote_head(db, 'refs/heads/content/pw/' + job)
        require(main, 'GitHub-main ist nicht erreichbar.')
        git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, main)
        source = GitSource(db)
        require(job not in deliveries.registered_ids(source, main), 'ID ist registriert. Bitte den Bestandseditor verwenden.')
        if main != order['source']['main_commit']:
            # Re-evaluate the pinned contracts and any catalog entry for this job.
            pinned = order['source']['main_commit']
            git.git(db, 'fetch', '--no-tags', '--', git.REMOTE, pinned)
            git.git(db, 'merge-base', '--is-ancestor', pinned, main)
            rules_delta = git.git(db, 'diff', '--raw', '-z', '--no-abbrev', '--no-renames', pinned, main, '--', 'AGENTS.md',
                                  'docs/production', 'docs/tools/PW_B_CONTRACT.md', 'docs/tools/PW_IMPORT.md', 'docs/tools/MOTIF_INFO.md',
                                  'content/authoring/' + job, 'content/puzzles/' + job + '.json')
            require(MOTIF_EDIT.sub(b'', rules_delta, count=1) in COMPATIBLE_RULE_DIFFS,
                    'Auftragsgrundlage auf main verändert. Auftrag aktualisieren.')
        require(not source.read(main, current.path(job), current.LIMIT, missing=True),
                'Der Job hat bereits einen Arbeitsrecord auf main.')
        name = current.path(job)
        options = correction_options(order)
        if order['step'] == 'publish':
            work = self.bound_work(db, order)
            op = previous_operation(work, job, expected)
            require(not op or op['draft'] == order['draft_sha256'], 'Publikationsjournal gehört zu einem anderen Draft.')
            require(actual == expected or op and op['target'] == actual, 'Ein anderer Arbeitsstand wurde veröffentlicht.')
            if actual == expected:
                require(io.file_hash(work, name, current.LIMIT) == order['draft_sha256'], 'Lokaler Draft verändert.')
        else:
            if order['step'] == 'build' and actual and actual != expected:
                self.check_build_successor(db, order, actual)
            require(actual == expected, 'Arbeitsbranch ist fortgeschritten. Auftrag erneut binden.')
            previous = None
            raw = publisher.remote_record(expected, job) if expected else None
            if order['phase'] == 'info':
                require(raw and io.checksum(raw) == order['source']['record_sha256'], 'Motivtextquelle geändert.')
                previous = publisher.local_record(publisher.bound_record(raw, job))
                request = dict(format=current.REQUEST, record=current.notes.edit(previous, order['edit']),
                               files=[], expected=order['source']['record_sha256'])
            require(io.checksum(raw) == request['expected'], 'Gebundener Vorgängerrecord stimmt nicht überein.')
            if raw:
                previous = publisher.local_record(publisher.bound_record(raw, job))
            if order['phase'] != 'info':
                delta(order, request, previous)
            if order['step'] == 'build':
                work = self.bound_work(db, order)
            else:
                paths = ws.prepare(self.root, job, main, main, expected, originals=expected is not None,
                                   inbox=True, abandoned=order.get('abandoned_work'))
                work = Path(paths['job'])
                order.update(step='build', work_leaf=work.name, build_parent=expected or main)
                save()
            # Hydration strips release locators. Translate the verified remote
            # hash to the canonical local predecessor before the builder CAS.
            local_hash = io.checksum(current.encoded(previous)) if previous else None
            def check_build():
                require(git.remote_head(db, 'refs/heads/main') == main and
                        git.remote_head(db, 'refs/heads/content/pw/' + job) == expected,
                        'Main oder Arbeitsbranch während des Wartens verändert.')
            with writer_wait.checking(check_build):
                current.build({**request, 'expected': local_hash}, stage, work, **options)
            order.update(step='publish', draft_sha256=io.file_hash(work, name, current.LIMIT))
            save()
        context = {'main': main, 'id': order['request_id'], 'draft_sha256': order['draft_sha256']}
        head = publisher.push_job(work, job, expected, auth='env', remote_request=context, **options)
        raw = publisher.remote_record(head, job)
        result = publisher.bound_record(raw, job)
        require(io.checksum(current.encoded(publisher.local_record(result))) == order['draft_sha256'] and
                raw == GitSource(work).read(head, name, current.LIMIT), 'Record-Readback weicht vom eigenen Draft ab.')
        current.Checked(result, lambda n, limit: GitSource(work).read(head, n, limit))
        require(git.remote_head(db, 'refs/heads/content/pw/' + job) == head, 'Arbeitsref nach Veröffentlichung fortgeschritten.')
        return {'head': head, 'record_sha256': io.checksum(raw), 'release_id': result['work_release']['id']}
