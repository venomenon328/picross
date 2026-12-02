"""Persistent local Step 5 operations. Each advance ends at a recoverable boundary."""
import threading
from time import monotonic

from tools.puzzle_production import catalog_io as io, current_authoring as current, github_rest
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys, InvalidInput
from . import final_writer
from .repository import github_identity

STATE = 'final-operations-v1.json'
LABELS = {'publish': 'Registrierung und Veröffentlichung', 'pull': 'Produkt-PR vorbereiten',
          'ci': 'CI und Merge', 'draft': 'Draft-PR bereit', 'retire': 'Integriert · Retirement offen',
          'retire-note': 'Integriert · Retirementstand im Produkt-PR bestätigen',
          'close-note': 'Retirement erfolgt · Abschlussmitteilung bestätigen',
          'draft-note': 'Draft-PR · Lieferbericht bestätigen', 'done': 'Produktion abgeschlossen'}


class Final:
    def __init__(self, service):
        self.service = service
        self.root = service.repository.state
        raw = io.read(self.root, STATE, 8 * current.LIMIT, missing=True)
        self.orders = io.json_bytes(raw, 8 * current.LIMIT) if raw else {}
        self.writer = final_writer.Writer(self.root)
        self.messages = {}
        self.running = {}
        self.poll_after = {}
        self.finished = {}
        self.view_lock = threading.Lock()
        self.thread = None
        self.stop = threading.Event()
        self.save_view()

    def save_view(self):
        rows = dict(self.finished)
        for job, op in self.orders.items():
            step = op['step']
            rows[job] = {'job': job, 'label': LABELS[step], 'pr': op['pr'], 'scope': op['execution']['scope'],
                         'running': job in self.running, 'ci': (op['ci'] or {}).get('status'),
                         'message': self.messages.get(job, ''), 'resume': job not in self.running}
        with self.view_lock:
            self.view = list(rows.values())

    def save(self):
        current._atomic(self.root, STATE, current.encoded(self.orders))
        self.save_view()

    def action(self, action, body):
        self.service.acquire_operation()
        try:
            if action == 'start':
                exact_keys(body, {'jid', 'snapshot', 'background', 'scope', 'auth', 'findings'})
                row = self.service.selected(body['jid'], body['snapshot'])
                job = row['puzzle_id']
                status = self.service.status()
                require(github_identity(self.service.repository.remote) and status.get('remote_confirmed') and
                        row['source'] == 'remote' and row['ref'] == 'content/pw/' + job and row.get('current_view'),
                        'Aktuellen veröffentlichten Produktionsauftrag laden.')
                existing = self.orders.get(job)
                if existing:
                    require(job not in self.running and existing['step'] == 'publish' and existing['origin'] is None
                            and (existing['request']['main'], existing['request']['expected']) !=
                                (status['completion']['main_commit'], row['commit']),
                            'Der Schlussauftrag besteht bereits. Fortsetzen wählen.')
                facts = self.service.detail(body['jid'])['facts']
                edits = io.json_bytes(body['findings'].encode(), 16384)
                require(isinstance(edits, dict), 'Ungültige Befunderklärungen.')
                choice = body['background']
                if choice not in ('standard', 'none'):
                    card = facts['candidates'].get(choice)
                    require(card and not card['missing'] and all(r['eligible'] for r in card['findings']),
                            'Qualifikation des Hintergrunds unvollständig.')
                op = final_writer.decision(job, row['_record'], status['completion']['main_commit'], row['commit'],
                     row['_projection']['record']['sha256'], choice, body['scope'], body['auth'], edits)
                self.orders[job] = op
                self.save()
            else:
                exact_keys(body, {'job'})
                job = body['job']
                require(job in self.orders and job not in self.running, 'Kein pausierter Schlussauftrag.')
            self.running[job] = monotonic() + 600
            self.messages.pop(job, None)
            self.poll_after.pop(job, None)
            self.save_view()
            if self.thread is None:
                self.thread = threading.Thread(target=self.run, name='PW-Schlussauftrag')
                self.thread.start()
            return self.view
        finally:
            self.service.operation.release()

    def run(self):
        while not self.stop.wait(2):
            if not self.service.operation.acquire(blocking=False):
                continue
            try:
                for job in list(self.running):
                    if self.stop.is_set():
                        break
                    if monotonic() < self.poll_after.get(job, 0):
                        continue
                    op = self.orders[job]
                    try:
                        if monotonic() >= self.running[job]:
                            raise InvalidInput('Wartezeit erreicht. Mit bestehendem Auftrag fortsetzen.')
                        if op['step'] not in ('done', 'draft'):
                            if self.writer.advance(op, self.save) == 'wait':
                                self.poll_after[job] = monotonic() + 15
                        if op['step'] in ('done', 'draft'):
                            self.finished[job] = {'job': job, 'label': LABELS[op['step']], 'pr': op['pr'],
                                                  'scope': op['execution']['scope'], 'running': False,
                                                  'resume': False, 'message': '', 'ci': None}
                            del self.running[job], self.orders[job]
                            self.save()
                    except Exception as exc:
                        self.running.pop(job, None)
                        # Process exceptions may contain arbitrary Git command-line text.
                        self.messages[job] = (str(exc) if isinstance(exc, (InvalidInput, github_rest.Failure))
                                              else 'Ausgang offen. Gebundenen Schritt erneut prüfen.')
                        self.save_view()
            finally:
                self.service.operation.release()
