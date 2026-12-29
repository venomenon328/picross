"""One durable, explicit receipt per job. Only confirmed checkpoints enter the shared order file."""
from copy import copy, deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import threading
import unicodedata
from uuid import uuid4

from tools import work_refs
from tools.puzzle_production import catalog_io as io, current_authoring as current, writer_wait
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys
from . import inbox_contract as contract, inbox_files as files
from .inbox_writer import StaleBuild, Writer
from .repository import github_identity

STATE = 'inbox-v1.json'
ACTIVE = {'edit', 'scan', 'stage', 'build', 'publish', 'cleanup'}


def first_binding(order):
    """Keep the absence of a marker distinct from every marked generation."""
    require(order.get('raster_flow', current.raster_inputs.FLOW) in
            (current.raster_inputs.FLOW, current.OFFER_FLOW),
            'Unbekannter Rasterablauf. Passende PW-Version laden und Auftrag erneut öffnen.')
    require('limits' in order, 'Auftragslimits fehlen. Ursprünglichen Auftrag öffnen.')
    limits = order['limits']
    exact_keys(limits, set(current.raster_inputs.LIMITS))
    require(all(type(n) is int and 0 <= n <= 1000000 for n in limits.values()),
            'Ungültige Auftragslimits. Ursprüngliche Bindung prüfen.')
    return deepcopy({key: order[key] for key in ('limits', 'raster_flow') if key in order})


class OrderChanged(ValueError):
    """Another persisted activation won while this writer waited."""


class Inbox:
    def __init__(self, service):
        self.service = service
        self.root = service.repository.state
        raw = io.read(self.root, STATE, 8 * current.LIMIT, missing=True)
        self.data = io.json_bytes(raw, 8 * current.LIMIT) if raw else {'folder': None, 'orders': {}}
        self.data.setdefault('drafts', {})
        self.data.setdefault('cancelled_bindings', {})
        self.data.setdefault('generations', {})
        self.data.setdefault('abandoned_work', {})
        # Existing receipts used the flat configured folder. Freeze it before any edit.
        for order in self.data['orders'].values():
            order.setdefault('folder', self.data['folder'])
        self.writer = Writer(self.root)
        self.stop = threading.Event()
        self.thread = None
        self.state_lock = threading.RLock()
        self.view_lock = threading.Lock()
        self.update_view()

    def update_view(self):
        with self.view_lock:
            self.view = {'new_flow': current.NEW_RASTER_FLOW,
                         'bindings': deepcopy(self.data['cancelled_bindings']),
                         'folder': self.data['folder'], 'drafts': dict(self.data['drafts']),
                         'text_receipts': dict(self.data.get('text_receipts', {})),
                         'generations': dict(self.data['generations']), 'orders': [
                {**{k: order.get(k) for k in ('puzzle_id', 'request_id', 'draft_id', 'phase', 'step', 'status',
                                              'paused', 'result', 'prompt', 'brief', 'inputs', 'intent', 'local')},
                 **({'edit': order['edit']} if 'edit' in order else {}),
                 'work_head': order['source']['work_head']}
                for order in self.data['orders'].values()]}

    def confirmed_successors(self, listing):
        """Bind descendants during source refresh. Polling only reads the resulting snapshot."""
        from .motifs import Relations
        if not listing.get('remote_confirmed') or not github_identity(self.service.repository.remote):
            return {}
        with self.view_lock:
            heads = {o['puzzle_id']: o['result']['head'] for o in self.view['orders']
                     if o.get('result') and o['step'] in ('cleanup', 'done')}
        history = Relations(self.service.repository)
        successors = {}
        for row in listing['jobs']:
            job, tip = row['puzzle_id'], row['commit']
            head = heads.get(job)
            if (head and tip != head and row['source'] == 'remote' and row['ref'] == 'content/pw/' + job
                    and row.get('current_view') and history.compare(tip, head) == 'ahead'):
                successors[job, tip] = head
        return successors

    def save(self):
        raw = current.encoded(self.data)
        require(len(raw) <= 8 * current.LIMIT, 'Empfangsspeicher voll. Bestätigte Eingänge abschließen.')
        current._atomic(self.root, STATE, raw)
        self.update_view()

    def start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self.run, name='PW-Originaleingang')
            self.thread.start()

    def run(self):
        while not self.stop.wait(2):
            with self.state_lock:
                ready = [job for job, order in self.data['orders'].items()
                         if order['step'] in ACTIVE and not order.get('paused')]
            for job in ready:
                self.service.start_job(job, self.advance_job)

    def advance_job(self, job):
        with self.state_lock:
            previous = deepcopy(self.data['orders'].get(job))
            if not previous or previous['step'] not in ACTIVE or previous.get('paused'):
                return
            order = deepcopy(previous)
            actor = copy(self)
            actor.data = dict(folder=deepcopy(self.data['folder']))
        def checkpoint():
            nonlocal previous
            with self.state_lock:
                if self.data['orders'].get(job) != previous:
                    raise OrderChanged('Empfangsauftrag verändert oder widerrufen.')
                updated = deepcopy(order)
                self.data['orders'][job] = updated
                try:
                    self.save()
                except BaseException:
                    self.data['orders'][job] = previous
                    raise
                previous = updated
        actor.save = checkpoint
        actor.check_order = self.check_order
        actor.waiting = self.waiting
        if actor.advance(order) and not self.stop.is_set():
            try:
                self.service.start_refresh()
            except ValueError:
                pass

    def action(self, action, body):
        self.service.acquire_operation()
        try:
            if action not in ('start', 'bind'):
                with self.service.lock, self.state_lock:
                    require(body.get('puzzle_id') not in self.service.active_jobs,
                            'Aktive Schreiboperation zuerst abschließen.')
                    return self.apply_action(action, body)
            # Selection, original checks and access probes can take time. Commit just
            # this admission's changes against the last confirmed state of its job.
            with self.state_lock:
                before = deepcopy(self.data)
            actor = copy(self)
            actor.data = deepcopy(before)
            job = actor.bind_draft(body) if action == 'bind' else actor.start_order(body)
            with self.service.lock, self.state_lock:
                require(not self.stop.is_set(), 'Assistent wird beendet.')
                status = self.service.status()
                require(status['snapshot'] == body['snapshot'] and status.get('remote_confirmed'),
                        'Auswahl ist veraltet. Neueren Stand laden.')
                require(self.data['folder'] == before['folder'] and
                        self.data['orders'].get(job) == before['orders'].get(job) and
                        self.data['drafts'] == before['drafts'] and self.data['generations'] == before['generations'],
                        'Empfangsauftrag inzwischen verändert.')
                key = 'cancelled_bindings' if action == 'bind' else 'orders'
                require(self.data[key].get(job) == before[key].get(job) and
                        (job not in self.service.active_jobs or
                         action == 'start' and actor.data[key][job] == before[key].get(job)),
                        'Aktive Schreiboperation zuerst abschließen.')
                if action == 'bind' and job in before[key]:
                    return self.view
                self.data[key][job] = actor.data[key][job]
                self.data['drafts'] = actor.data['drafts']
                try:
                    self.save()
                except BaseException:
                    self.data['drafts'] = before['drafts']
                    if job in before[key]:
                        self.data[key][job] = before[key][job]
                    else:
                        del self.data[key][job]
                    raise
                return self.view if action == 'bind' else {**self.view, 'started': job}
        finally:
            self.service.operation.release()

    def bind_draft(self, body):
        exact_keys(body, {'draft_id', 'brief', 'snapshot'})
        draft = contract.uuid4_text(body['draft_id'])
        require(isinstance(body['brief'], str) and len(body['brief']) <= 16384, 'Ungültiges Briefing.')
        status = self.service.status()
        require(status['snapshot'] == body['snapshot'] and status.get('remote_confirmed'),
                'Aktuellen Remote-Stand vor der lokalen Bindung bestätigen.')
        job = self.data['drafts'].get(draft)
        if job:
            require(job not in self.data['orders'] and job in self.data['cancelled_bindings'],
                    'Ursprünglichen Auftrag öffnen oder fehlende Altbindung wiederherstellen.')
            binding = first_binding(self.data['cancelled_bindings'][job])
            require(binding.get('raster_flow') != current.OFFER_FLOW or current.NEW_RASTER_FLOW == current.OFFER_FLOW,
                    'Für diesen Auftrag den passenden v2-Client und Worker laden.')
            repo = self.service.removal
            main = repo.main_state(job)
            require(main['commit'] == status['completion']['main_commit'], 'Main hat sich geändert. Quellen neu laden.')
            require(not main['registered'] and not main['revisions'] and not repo.remote_head('refs/heads/content/pw/' + job),
                    'Auftrag bereits veröffentlicht. Aktuellen Stand öffnen.')
        else:
            job = self.free_id(body['brief'], status)
            self.data['drafts'][draft] = job
            self.data['cancelled_bindings'][job] = dict(raster_flow=current.NEW_RASTER_FLOW,
                                                        limits=dict(current.raster_inputs.LIMITS))
        return job

    def editorial_order(self, body):
        exact_keys(body, {'puzzle_id', 'jid', 'snapshot', 'draft', 'expected'})
        row = self.service.selected(body['jid'], body['snapshot'])
        status = self.service.status()
        job = body['puzzle_id']
        record = row['_record']
        require(github_identity(self.service.repository.remote) and status.get('remote_confirmed') and
                row['source'] == 'remote' and row['ref'] == 'content/pw/' + job and row.get('current_view') and
                row['puzzle_id'] == job and row['commit'] == body['expected'] and 'info' in record and
                record['test_only'] is work_refs.FIXTURE, 'Aktuellen veröffentlichten Auftrag laden.')
        require(job not in self.data['orders'], 'Offenen Empfang zuerst abschließen oder widerrufen.')
        final = self.service.final.orders.get(job) if self.service.final else None
        require(not final or final['step'] == 'publish' and final.get('origin') is None and
                job not in self.service.final.running, 'Schlussveröffentlichung bereits begonnen.')
        offer = record.get('raster_flow') == current.OFFER_FLOW
        if offer:
            from tools.work_publish import local_record
            current.saved(record)
            current.validate(current.notes.edit(local_record(record), body['draft']), offer_writer=True)
        else:
            current.validate(current.notes.edit(record, body['draft']))
        source = dict(main_commit=status['completion']['main_commit'], work_head=row['commit'],
                      record_sha256=row['_projection']['record']['sha256'])
        self.data['orders'][job] = dict(request_id=str(uuid4()), puzzle_id=job, phase='info', intent='edit',
                                        source=source, step='edit', paused=False, status='Motivtext wird gespeichert.',
                                        edit=body['draft'], prompt='', folder=None)
        if offer:
            self.data['orders'][job].update(raster_flow=current.OFFER_FLOW, test_only=False,
                                           declarations={}, choice=None, manifest_hash=current.digest(body['draft']))

    def apply_action(self, action, body):
        before = deepcopy(self.data)
        try:
            if action == 'edit':
                self.editorial_order(body)
            elif action == 'configure':
                exact_keys(body, {'folder_id', 'directory'})
                require(re.fullmatch('[A-Za-z0-9_-]{1,160}', body['folder_id']), 'Drive-Ordner-ID erforderlich.')
                supplied = Path(body['directory'])
                require(supplied.is_absolute(), 'Absolutes lokales Eingangsverzeichnis erforderlich.')
                folder = io.external(supplied)
                require(folder.is_dir() and folder != Path(folder.anchor), 'Eigenen privaten Eingangsordner wählen.')
                for own in (self.root, self.service.repository.local.root):
                    require(not folder.is_relative_to(own) and not own.is_relative_to(folder), 'Git- und Eingangsordner müssen getrennt sein.')
                # Legacy flat operations keep their original root across reconfiguration.
                for order in self.data['orders'].values():
                    order.setdefault('folder', self.data['folder'])
                self.data['folder'] = {'id': body['folder_id'], 'directory': str(folder)}
            else:
                exact_keys(body, {'puzzle_id', 'request_id'})
                order = self.data['orders'].get(body['puzzle_id'])
                require(order and order['request_id'] == body['request_id'], 'Empfangsauftrag ist abgelaufen.')
                if action in ('cancel', 'acknowledge'):
                    allowed = ('done',) if action == 'acknowledge' else ('edit', 'scan', 'stage', 'blocked', 'stale')
                    require(order['step'] in allowed, 'Begonnene Veröffentlichung zuerst fortsetzen.')
                    if action == 'acknowledge':
                        source = self.service.status()
                        completed = source.get('completion', {})
                        job = order['puzzle_id']
                        jid = next((m['current_job'] for m in source.get('motifs', []) if m['puzzle_id'] == job), None)
                        row = next((j for j in source.get('jobs', []) if jid and j['id'] == jid), None)
                        matched = (row and row['source'] == 'remote' and row['ref'] == 'content/pw/' + job
                                   and row['puzzle_id'] == job and order['result']['head'] in
                                   (row['commit'], row.get('receipt_ancestor')))
                        registered = completed.get('confirmed') and job in completed.get('completed_ids', [])
                        require(source.get('remote_confirmed') and (matched or registered),
                                'Bestätigten Arbeitsstand zuerst aus den Gitquellen laden.')
                    cancelled = action == 'cancel' and not order['source']['work_head']
                    if cancelled:
                        binding = first_binding(order)
                    if order['step'] == 'stale':
                        superseded = order.get('superseded_work')
                        if superseded is None and 'work_leaf' in order and 'build_parent' in order:
                            superseded = {'leaf': order['work_leaf'], 'parent': order['build_parent']}
                        if superseded is not None:
                            self.data['abandoned_work'][order['puzzle_id']] = superseded
                    else:
                        self.discard_stage(order)
                        if action == 'acknowledge':
                            local = order.get('draft_id')
                            if matched and local and not order['source']['work_head'] and self.data['drafts'].get(local) == job:
                                self.data.setdefault('text_receipts', {})[job] = dict(
                                    key=local, id=job, request=order['request_id'], head=order['result']['head'])
                            self.data['abandoned_work'].pop(order['puzzle_id'], None)
                    if cancelled:
                        job = order['puzzle_id']
                        self.data['cancelled_bindings'][job] = binding
                        if job not in self.data['drafts'].values():
                            self.data['drafts'][str(uuid4())] = job
                    elif action == 'acknowledge':
                        self.data['cancelled_bindings'].pop(order['puzzle_id'], None)
                    self.data['generations'][order['puzzle_id']] = str(uuid4())
                    del self.data['orders'][order['puzzle_id']]
                elif action == 'retry':
                    require(order['step'] in ACTIVE, 'Auftrag kann nicht fortgesetzt werden.')
                    order['paused'] = False
                else:
                    raise ValueError('Unbekannte Empfangsaktion.')
            self.save()
            return self.view
        except Exception:
            self.data = before
            raise

    def start_order(self, body):
        local = body.get('transport') == 'local'
        exact_keys(body, {'snapshot', 'jid', 'draft_id', 'action', 'candidate', 'inputs', 'findings', 'expected'}
                   | ({'transport'} if local else set()))
        require(not local or body['jid'], 'Lokaler Bildeingang braucht einen veröffentlichten v2-Auftrag.')
        status = self.service.status()
        require(status.get('remote_confirmed') and status['snapshot'] == body['snapshot'], 'Aktuelle Remotequellen laden.')
        require(local or self.data['folder'], 'Privaten Drive-Stammordner in den Einstellungen speichern.')
        require(github_identity(self.service.repository.remote), 'Produktionsremote einrichten.')
        require(isinstance(body['inputs'].get('brief'), str), 'Motivbriefing erforderlich.')
        draft = body['draft_id']
        action = body['action']
        require(action in ('continue', 'rework', 'assessment', 'resume'), 'Unbekannte Bildhandlung.')
        # Resuming an offer never declares a candidate choice or a new finding decision.
        candidate = '' if action == 'resume' else body['candidate']
        findings = '{}' if action == 'resume' else body['findings']
        if body['jid']:
            require(not draft, 'Ein veröffentlichter Auftrag hat keinen lokalen Entwurf.')
            row = self.service.selected(body['jid'], body['snapshot'])
            require(row.get('_record') and row['_record']['format'] in (current.findings.PUBLISHED, current.findings.PUBLISHED_V4, current.findings.PUBLISHED_V5),
                    'Aktuelle veröffentlichte strukturierte Quelle erforderlich.')
            job, record = row['puzzle_id'], row['_record']
            head = row['commit']
            require(not local or record.get('raster_flow') == current.OFFER_FLOW,
                    'Lokaler Bildeingang braucht einen veröffentlichten v2-Auftrag.')
        else:
            contract.uuid4_text(draft)
            require(action in ('continue', 'resume') and not candidate, 'Neuer Entwurf beginnt mit dem Abschlussbild.')
            job = self.data['drafts'].get(draft)
            if not job:
                job = self.free_id(body['inputs']['brief'], status)
            record = None
            head = None
        prior = self.data['orders'].get(job)
        if not record:
            binding = prior or self.data['cancelled_bindings'].get(job)
            require(binding or job not in self.data['drafts'].values(),
                    'Alte Auftragsbindung fehlt. Originalauftrag wiederherstellen oder ein neues Motiv mit eigener ID beginnen.')
            if binding:
                first_binding(binding)
                require(binding.get('raster_flow') != current.OFFER_FLOW or current.NEW_RASTER_FLOW == current.OFFER_FLOW,
                        'Für diesen Auftrag den passenden v2-Client und Worker laden.')
        generation = prior['request_id'] if prior else self.data['generations'].get(job, '')
        signature = io.checksum(current.encoded([head, action, candidate, body['inputs'], findings]))
        if prior:
            require(bool(prior.get('local')) == local,
                    'Erst den gebundenen Eingang abschließen oder den Auftrag widerrufen.')
        if prior and action == 'resume' and prior['step'] != 'done':
            require(prior['source']['work_head'] == head, 'Quelle des offenen Auftrags hat sich geändert. Gebundenen Auftrag prüfen.')
            return job
        if prior and (signature == prior.get('signature') or action == 'resume' and prior['source']['work_head'] == head):
            require(prior['step'] != 'done' or action != 'resume', 'Veröffentlichten Stand für die Fortsetzung öffnen.')
            return job
        require(body['expected'] == generation, 'Auftrag inzwischen geändert. Aktuellen Auftrag prüfen.')
        require(not prior or prior['step'] in ('scan', 'stage', 'blocked', 'done'), 'Begonnene Veröffentlichung zuerst fortsetzen.')
        require(not prior or prior['step'] != 'done',
                'Auftrag bereits veröffentlicht. Aktuellen Stand öffnen.')
        role, intent, selection, target = 'reveal', 'offer', '', ''
        if record:
            state = record['state']
            assets = {a['id']: a['role'] for a in record['assets']}
            require(action != 'continue' or not record['blockers'], 'Auftragsweite Voraussetzung zuerst klären.')
            if action in ('rework', 'assessment'):
                role = assets.get(candidate)
                require(role in contract.PHASES, 'Konkretes Bild für diese Handlung wählen.')
                require(action != 'assessment' or role != 'background', 'Hintergrund am veröffentlichten Stand über PW-REMOTE bewerten.')
                target = candidate
                intent = 'correction' if action == 'rework' else 'assessment'
            elif action == 'resume' and record.get('raster_flow') == current.OFFER_FLOW:
                role = 'background' if record['selected']['raster'] else 'motif' if record['selected']['reveal'] else 'reveal'
            elif action == 'resume':
                require(state in ('brief_ready', 'reveal_review', 'motif_review'),
                        'Diese Handlung verwendet den regulären Folgeauftrag.')
                if state == 'motif_review':
                    role = 'motif'
            elif state == 'reveal_review' and candidate:
                require(assets.get(candidate) == 'reveal', 'Abschlussbild wählen.')
                role, selection = 'motif', candidate
            elif state in ('raster_review', 'raster_ready'):
                require(candidate in {r['id'] for r in record['rasters']}, 'Qualifiziertes Raster wählen.')
                role, selection = 'background', candidate
            else:
                require(state in ('brief_ready', 'reveal_review') and not candidate,
                        'Diese Handlung verwendet den regulären Folgeauftrag.')
        self.writer.check_access()
        self.activate({'snapshot': body['snapshot'], 'jid': body['jid'], 'puzzle_id': job,
                       'phase': role, 'intent': intent, 'selection': selection, 'target': target,
                       'inputs': body['inputs'], 'findings': findings}, local=local)
        order = self.data['orders'][job]
        order.update(signature=signature, draft_id=draft or None)
        if draft:
            self.data['drafts'][draft] = job
        return job

    def free_id(self, brief, status):
        title = unicodedata.normalize('NFKD', brief).encode('ascii', 'ignore').decode().lower()
        stem = re.sub('[^a-z0-9]+', '-', title).strip('-')[:48].rstrip('-') or 'motiv'
        used = set(self.data['orders']) | set(self.data['drafts'].values()) | {work_refs.RETIRED_JOB}
        used.update(row['puzzle_id'] for row in status.get('jobs', []))
        repo = self.service.removal
        job = 'pz-' + stem
        while True:
            if job not in used:
                main = repo.main_state(job)
                require(main['commit'] == status['completion']['main_commit'], 'Main hat sich geändert. Quellen neu laden.')
                if not main['registered'] and not main['revisions'] and not repo.remote_head('refs/heads/content/pw/' + job):
                    return job
            job = 'pz-' + stem + '-' + uuid4().hex[:8]

    def activate(self, body, *, local=False):
        exact_keys(body, {'snapshot', 'jid', 'puzzle_id', 'phase', 'intent', 'target', 'inputs', 'selection', 'findings'})
        folder = self.data['folder']
        status = self.service.status()
        require(status.get('remote_confirmed') and status['snapshot'] == body['snapshot'], 'Aktuelle Remotequellen laden.')
        job, phase, intent = body['puzzle_id'], body['phase'], body['intent']
        current.path(job)
        require(phase in contract.PHASES and intent in ('offer', 'assessment', 'correction'), 'Ungültiger Auftragsumfang.')
        # Replacement authority was checked against the observed request ID.
        repo = self.service.removal
        main = repo.main_state(job)
        require(not main['registered'] and not main['revisions'], 'ID bereits auf main. Registrierte IDs im Bestandseditor pflegen.')
        require(main['commit'] == status['completion']['main_commit'], 'Main hat sich geändert. Quellen neu laden.')
        head = repo.remote_head('refs/heads/content/pw/' + job)
        if head is None:
            work_refs.require_new_job(job)
        now = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        choice = None
        declarations = {}
        edits = io.json_bytes(body['findings'].encode('utf-8'), 16384)
        require(isinstance(edits, dict), 'Ungültige Befunderklärungen.')
        target = body['target']
        brief = contract.creative_brief(body['inputs'], phase, intent, new=not body['jid'])
        if body['jid']:
            row = self.service.selected(body['jid'], body['snapshot'])
            require(not repo.availability(row) and row['puzzle_id'] == job and row['commit'] == head and
                    row['_record']['format'] in (current.findings.PUBLISHED, current.findings.PUBLISHED_V4, current.findings.PUBLISHED_V5), 'Aktuelle veröffentlichte strukturierte Quelle erforderlich.')
            record = row['_record']
            require(record['operation'] == 'production' and not record['test_only'] and not record['integration'], 'Unzulässiger Produktionstyp.')
            if record.get('raster_flow') == current.OFFER_FLOW:
                reveal_correction = (phase == 'reveal' and intent == 'correction' and target
                                     and target == record['selected']['reveal'])
                require(current.NEW_RASTER_FLOW == current.OFFER_FLOW and not record['blockers']
                        and not body['selection'] and not edits
                        and (reveal_correction or phase == ('background' if record['selected']['raster'] else
                                                           'motif' if record['selected']['reveal'] else 'reveal')),
                        'Erst die gebundene Wahl sichern und den aktuellen v2-Bildauftrag öffnen.')
                if phase == 'background':
                    display = record['offer'].get('handover', {}).get('display', {})
                    require(display.get('candidate') == record['selected']['raster']
                            and type(display.get('revision')) is int
                            and (intent != 'offer' or 'context' not in record['offer']),
                            'Bestätigte Rasterrevision laden und bestehende Kontextzeichnungen fortsetzen.')
            source_hash = row['_projection']['record']['sha256']
            limits = record['budgets']['limits']
            for finding in record['findings']:
                binding = current.findings.binding(finding)
                if binding not in edits:
                    continue
                edit = exact_keys(edits.pop(binding), {'accepted', 'treatment'})
                require(type(edit['accepted']) is bool and finding['target'] in (body['selection'], target),
                        'Befundentscheidung gehört nicht zur gewählten Variante.')
                row_copy = dict(finding)
                current.findings.declare(row_copy, expected=binding, action='accept' if edit['accepted'] else 'revoke',
                    treatment=edit['treatment'] or current.findings.DEFAULT, actor='PW-Nutzer', timestamp_utc=now,
                    statement='Erklärung beim Start des gebundenen Empfangsauftrags.')
                declarations[binding] = row_copy['decision']
            if phase in contract.PRIOR and not record['selected'][contract.PRIOR[phase]]:
                scope = contract.PRIOR[phase]
                key = body['selection']
                card = self.service.detail(body['jid'])['facts']['candidates'].get(key)
                require(card and not card['missing'] and all(r['eligible'] and
                        (declarations.get(r['binding']) or r['decision'] or {}).get('action') == 'accept' for r in card['findings']) and key in {a['id'] for a in
                        (record['rasters'] if scope == 'raster' else record['assets']) if a.get('role', 'raster') == scope},
                        'Eine qualifizierte bestehende Variante ausdrücklich auswählen.')
                choice = {'id': key, 'decision': {'scope': scope, 'actor': 'PW-Nutzer', 'timestamp_utc': now,
                          'statement': 'Ausdrückliche Auswahl von ' + key + ' für diesen Folgeauftrag.'}}
            else:
                require(not body['selection'] or phase in contract.PRIOR and
                        record['selected'][contract.PRIOR[phase]] == body['selection'], 'Andere Vorauswahl ist bereits gebunden.')
            if intent != 'offer':
                require(target in {a['id'] for a in record['assets'] if a['role'] == phase}, 'Konkrete Korrektur-/Bewertungsgrundlage erforderlich.')
            reopening = intent == 'correction' and target == record['selected'][phase]
            require(reopening or not record['selected'][phase] and current.PHASES.index(record['state']) <= current.PHASES.index(contract.PHASES[phase]),
                    'Die gewählte Produktionsphase ist abgeschlossen.')
        else:
            require(head is None and phase == 'reveal' and intent == 'offer' and not body['selection'], 'Neue unbenutzte Produktions-ID erforderlich.')
            source_hash = None
            previous = self.data['orders'].get(job) or self.data['cancelled_bindings'].get(job)
            initial = first_binding(previous) if previous else dict(
                raster_flow=current.NEW_RASTER_FLOW, limits=dict(current.raster_inputs.LIMITS))
            limits = initial['limits']
        brief_length = len(brief)
        if body['jid']:
            brief_length += len(record['brief']) + (2 if brief else 0)
        require(brief_length <= 16384, 'Gesamtes Motivbriefing zu lang. Neue Eingaben kürzen.')
        require(not edits, 'Befund ist veraltet oder gehört nicht zu dieser Auswahl.')
        require(intent != 'offer' or not target, 'Angebot enthält eine unerwartete Zielvariante.')
        order = {'request_id': str(uuid4()), 'puzzle_id': job, 'phase': phase, 'intent': intent, 'target': target,
                 'source': {'main_commit': main['commit'], 'work_head': head, 'record_sha256': source_hash},
                 'choice': choice, 'declarations': declarations, 'limits': limits, 'brief': brief, 'inputs': body['inputs'], 'test_only': False, 'step': 'scan',
                 'status': 'Wartet auf die Lieferung.', 'files': {}, 'paused': False}
        if not body['jid']:
            order.update(initial)
        elif record.get('raster_flow') == current.OFFER_FLOW:
            order['raster_flow'] = current.OFFER_FLOW
        binding = {k: order[k] for k in ('request_id', 'puzzle_id', 'phase', 'intent', 'target', 'source', 'brief', 'choice',
                                         'declarations', 'limits', 'raster_flow') if k in order}
        if local:
            directory = io.safe(self.root, 'inbox-local/' + order['request_id'])
            folder = {'id': None, 'directory': str(directory)}
            order['local'] = True
        order['folder'] = dict(folder)
        order['child'] = job
        if job in self.data['abandoned_work']:
            order['abandoned_work'] = self.data['abandoned_work'][job]
        key = choice['id'] if choice else target
        candidate = current.findings.subjects(record)[key] if key else None
        order['prompt'] = contract.producer_prompt(
            folder['id'], binding, body['inputs']['reference'], candidate=candidate,
            local_directory=folder['directory'] if local else None)
        if order.get('raster_flow') == current.OFFER_FLOW and phase == 'background':
            order['prompt'] += f"\n\nBestätigtes Raster {display['candidate']}, Revision {display['revision']}."
        self.data['orders'][job] = order

    def stage(self, order):
        return io.safe(self.root, 'inbox-stage/' + contract.uuid4_text(order['request_id']))

    def discard_stage(self, order):
        directory = self.stage(order)
        if directory.is_dir():
            for name in order.get('files', {}):
                path = io.safe(directory, name)
                if path.exists():
                    require(io.file_hash(directory, name, 32 * current.LIMIT) == order['files'][name]['sha256'],
                            'Eigene Arbeitskopie verändert.')
                    path.unlink()
            directory.rmdir()

    def receive(self, order, folder):
        matches = []
        candidates = 0
        for entry in files.entries(folder):
            if not re.fullmatch(r'[0-9a-fA-F-]{36}\.json', entry.name, re.I):
                continue
            candidates += 1
            require(candidates <= 32, 'Zu viele Liefermanifeste im privaten Eingang.')
            try:
                raw, identity = files.read(folder, entry.name, 2 * current.LIMIT)
            except files.Waiting:
                continue
            try:
                # Route a bounded parse. Duplicate-key deliveries with a bound
                # request are errors, even if the last occurrence claims a different ID.
                route = io.json_bytes(raw, 2 * current.LIMIT)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            except ValueError:
                if order['request_id'].encode('ascii') in raw:
                    raise
                continue
            if entry.name == order.get('manifest'):
                require(identity['sha256'] == order['manifest_hash'], 'Lieferkennung mit geänderten Manifestbytes.')
            if isinstance(route, dict) and route.get('request_id') == order['request_id']:
                matches.append((entry.name, raw, identity))
                require(len(matches) == 1, 'Konflikt: mehrere Lieferungen für diesen Auftrag.')
        if not matches:
            raise files.Waiting
        name, raw, manifest_id = matches[0]
        value = contract.envelope(raw, name, order)
        require(order.get('manifest', name) == name and order.get('manifest_hash', manifest_id['sha256']) == manifest_id['sha256'],
                'Lieferkennung oder Manifestbytes wurden ausgetauscht.')
        if 'manifest' not in order:
            order.update(manifest=name, manifest_hash=manifest_id['sha256'], step='stage',
                         status='Liefermanifest eingetroffen. Originaldateien werden geprüft.')
            self.save()
        directory = self.stage(order)
        directory.mkdir(parents=True, exist_ok=True)
        def copy(filename, content, binding):
            prior = order['files'].get(filename)
            require(not prior or prior == binding, 'Identität einer gebundenen Datei verändert.')
            if not prior:
                order['files'][filename] = binding
                self.save()
            path = io.safe(directory, filename)
            if path.exists():
                require(io.file_hash(directory, filename, len(content)) == binding['sha256'], 'Eigene Arbeitskopie verändert.')
            else:
                current._atomic(directory, filename, content)
        copy(name, raw, manifest_id)
        for item in value['request']['files']:
            content, observed = files.read(folder, item['source'], 32 * current.LIMIT, item)
            suffix = Path(item['source']).suffix
            if suffix == '.svg':
                from tools.puzzle_production.editor_image_input import validate_reveal
                validate_reveal(content, suffix)
            else:
                from .presentation import image
                expected_mime = 'image/png' if suffix == '.png' else 'image/jpeg'
                require(image(content)['mime'] == expected_mime, 'Bildformat weicht vom Dateieintrag ab.')
            copy(item['source'], content, observed)
        for filename, expected in order['files'].items():
            _, observed = files.read(folder, filename, expected['bytes'], expected)
            require(observed == expected, 'Eingang während der Prüfung geändert.')
        return value

    def check_order(self, order):
        require(not self.stop.is_set(), 'Empfang gestoppt. Identischen Auftrag fortsetzen.')
        with self.state_lock:
            saved = io.json_bytes(io.read(self.root, STATE, 8 * current.LIMIT), 8 * current.LIMIT)
            if saved['orders'].get(order['puzzle_id']) != order:
                self.data = saved
                self.update_view()
                raise OrderChanged('Empfangsauftrag verändert oder widerrufen.')

    def waiting(self, order, message):
        with self.view_lock:
            for row in self.view['orders']:
                if row['request_id'] == order['request_id']:
                    row['status'] = message

    def advance(self, order):
        if order.get('paused'):
            return False
        binding = order.get('folder', self.data['folder'])
        published = False
        try:
            if order['phase'] == 'info':
                with writer_wait.observe(status=lambda msg: self.waiting(order, msg),
                                         check=lambda: self.check_order(order)):
                    result = self.writer.publish(order, None, self.root, self.save)
                order.update(step='done', result=result, status='Motivtext gespeichert. Aktuellen Stand laden.')
                self.save()
                return True
            folder = None
            if order['step'] in ('scan', 'stage', 'cleanup'):
                folder = files.destination(binding, order.get('child'))
            if order['step'] != 'cleanup':
                if order['step'] in ('scan', 'stage'):
                    value = self.receive(order, folder)
                else:
                    raw = io.read(self.stage(order), order['manifest'], 2 * current.LIMIT)
                    require(io.checksum(raw) == order['manifest_hash'], 'Gesicherte Lieferbytes verändert.')
                    value = contract.envelope(raw, order['manifest'], order)
                self.message(order, 'Übernahme läuft. Arbeitsstand und Originale werden geprüft und veröffentlicht.')
                with writer_wait.observe(status=lambda msg: self.waiting(order, msg),
                                         check=lambda: self.check_order(order)):
                    result = self.writer.publish(order, value['request'], self.stage(order), self.save)
                order.update(step='cleanup', result=result, remaining=list(order['files']),
                             status='GitHub-Veröffentlichung bestätigt. Eingangsbereinigung läuft.')
                self.save()
                published = True
            folder = files.destination(binding, order.get('child'))
            for name in order['remaining'][:]:
                files.retire(folder, name, order['files'][name])
                order['remaining'].remove(name)
                self.save()
            self.discard_stage(order)
            order.update(step='done', status='Veröffentlicht. Lokaler Eingang bereinigt. Drive synchronisiert separat.')
            order.pop('files')
            self.save()
        except OrderChanged:
            return False
        except StaleBuild as exc:
            order.update(step='stale', paused=True)
            self.message(order, str(exc))
        except writer_wait.BusyTimeout as exc:
            order['paused'] = True
            self.message(order, str(exc))
        except files.Waiting as exc:
            self.message(order, str(exc) or 'Wartet auf vollständige Dateien.')
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            if order['step'] == 'edit':
                message = 'Speichern unterbrochen. ' + str(exc)[:240]
            elif order['step'] == 'cleanup':
                message = 'Veröffentlicht. Bereinigungsrest: ' + ', '.join(order['remaining'])
            elif order['step'] in ('build', 'publish'):
                detail = str(exc)[:240] if isinstance(exc, ValueError) else type(exc).__name__
                message = f'Writer unterbrochen ({detail}). Identischen Auftrag nach Quellenprüfung fortsetzen.'
            elif isinstance(exc, (OSError, subprocess.SubprocessError)):
                message = 'Eingang oder Quelle nicht erreichbar. Verbindung prüfen und fortsetzen.'
            else:
                order['step'] = 'blocked'
                message = 'Lieferung gesperrt: ' + str(exc)[:320]
            order['paused'] = True
            self.message(order, message)
        return published

    def message(self, order, message):
        if order['status'] != message or order.get('paused'):
            order['status'] = message
            self.save()
