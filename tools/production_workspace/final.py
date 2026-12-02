"""Persistent local Step 5 operations. Each advance ends at a recoverable boundary."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4
import subprocess
import threading
from time import monotonic

from tools.puzzle_production import catalog_io as io, current_authoring as current, github_rest, writer_wait
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys
from . import final_writer
from .repository import github_identity

STATE = 'final-operations-v1.json'
LABELS = {'publish': 'Registrierung und Veröffentlichung', 'pull': 'Produkt-PR vorbereiten',
          'ci': 'CI und Merge', 'draft': 'Draft-PR bereit', 'retire': 'Integriert · Retirement offen',
          'retire-note': 'Integriert · Retirementstand im Produkt-PR bestätigen',
          'close-note': 'Retirement erfolgt · Abschlussmitteilung bestätigen',
          'draft-note': 'Draft-PR · Lieferbericht bestätigen', 'done': 'Produktion abgeschlossen'}


TERMINAL = ('done', 'draft')
HISTORY = 48
RESULTS = 16
POLL = 15
CI = {'missing-ci': 'Wartet auf den Start der Pflicht-CI. Bei ausbleibendem Start den PR-Auslöser prüfen.',
      'approval-or-start-pending': 'CI wartet auf Start oder Freigabe. Freigabe in GitHub Actions prüfen.',
      'pending': 'CI läuft oder ist eingereiht.', 'checks-passed': 'CI bestanden.',
      'checks-incomplete': 'Pflichtprüfungen fehlen oder sind fehlgeschlagen.',
      'conflict': 'Der Produkt-PR hat einen Mergekonflikt.'}


def diagnostic(exc, op):
    # Only closed classes and fixed text cross the browser / persisted log boundary.
    git = final_writer.git
    if isinstance(exc, github_rest.Failure) and exc.kind == 'auth':
        return ('GitHub-CLI-Anmeldung für github.com prüfen und fortsetzen.' if op['auth'] == 'gh' else
                'GH_TOKEN und GITHUB_TOKEN prüfen. Nach einer Änderung PW vollständig neu starten und fortsetzen.')
    if isinstance(exc, git.RefAccessDenied) or isinstance(exc, github_rest.Failure) and exc.kind == 'access':
        return 'Zugriff verweigert. Berechtigungen der gebundenen Git- und GitHub-Anmeldung prüfen.'
    if isinstance(exc, git.RefConflict):
        return 'Die Ref-Generation hat sich geändert. Arbeitsstand und Produkt-PR prüfen.'
    if isinstance(exc, github_rest.Failure) and exc.kind == 'rate_limit':
        return 'GitHub-Anfragelimit erreicht. Nach Ablauf der GitHub-Wartefrist fortsetzen.'
    if isinstance(exc, writer_wait.BusyTimeout):
        return 'Erwerbsprüfung ohne bestätigten Schreibzugriff abgelaufen. Bindung und eigenes Publikationsjournal prüfen.'
    if isinstance(exc, (git.PushUnconfirmed, ConnectionError, OSError, subprocess.SubprocessError, github_rest.Failure)):
        return 'Git-/GitHub-Vorgang unbestätigt. Verbindung und gebundene Remoteergebnisse vor dem Fortsetzen prüfen.'
    if isinstance(exc, ValueError):
        known = {'Schreibzugriff auf das gebundene Repository fehlt.': 'Schreibrecht für das Repository prüfen.',
                 'Pflichtprüfung blockiert den Merge: checks-incomplete': CI['checks-incomplete']+' Pflichtjobs im Produkt-PR prüfen.',
                 'Pflichtprüfung blockiert den Merge: conflict': CI['conflict']+' Produktbasis prüfen.',
                 'Offene erforderliche Reviewdiskussion.': 'Erforderliche Reviewdiskussion im Produkt-PR abschließen.',
                 'Gebundene Arbeits- oder Produktgeneration verändert.': 'Arbeits- oder Produktref verändert. Aktuelle Quellen vergleichen.',
                 'Der installierte Schlusswriter ist veraltet. Verifiziertes PW-Update ausführen.':
                     'Der installierte Schlusswriter ist veraltet. Verifiziertes PW-Update ausführen.',
                 'Git transport timed out': 'Git-Zeitüberschreitung. Verbindung prüfen und die gebundenen Refs nachlesen.',
                 'Owned catalog lease changed; inspect the original publication journal':
                     'Eigene Kataloglease verändert. Ursprüngliches Publikationsjournal prüfen.',
                 'Repositoryregeln oder Mergefähigkeit sperren die Integration.':
                     'Repositoryregeln oder Mergefähigkeit sperren die Integration. Produkt-PR prüfen.',
                 'Foreign product PR or changed head': 'Fremder Produkt-PR oder geänderter Head. Bindungen prüfen.'}
        if str(exc) in known:
            return known[str(exc)]
    code = uuid4().hex[:10]
    return f'Prüfung angehalten (Diagnose {code}). Quellen, Produkt-PR und letzten bestätigten Stand prüfen.'


def event(op, message):
    events = op.setdefault('events', [])
    if events and events[-1][1] == message:
        return
    events.append([datetime.now(timezone.utc).isoformat(timespec='seconds'), message])
    del events[:-HISTORY]


class Final:
    def __init__(self, service):
        self.service = service
        self.root = service.repository.state
        raw = io.read(self.root, STATE, 8 * current.LIMIT, missing=True)
        self.orders = io.json_bytes(raw, 8 * current.LIMIT) if raw else {}
        self.writer = final_writer.Writer(self.root)
        self.running = {job for job, op in self.orders.items() if op.get('automatic') is True}
        self.lock = threading.RLock()
        self.poll_after = {}
        self.thread = None
        self.stop = threading.Event()
        self.save_view()

    def start_worker(self):
        with self.lock:
            if self.running and self.thread is None and not self.stop.is_set():
                self.thread = threading.Thread(target=self.run, name='PW-Schlussauftrag')
                self.thread.start()

    def save_view(self):
        self.view = [dict(job=job, label=LABELS[op['step']], pr=op['pr'], merge=op.get('merge'),
                          scope=op['execution']['scope'], running=job in self.running,
                          replace_basis=([op['request']['main'], op['request']['expected']]
                                         if job not in self.running and op['step'] == 'publish'
                                         and op['origin'] is None else None),
                          resume=job not in self.running and op['step'] not in TERMINAL,
                          message=op.get('message', ''), events=list(op.get('events', [])))
                     for job, op in self.orders.items()]

    def save(self):
        current._atomic(self.root, STATE, current.encoded(self.orders))
        self.save_view()

    def start_decision(self, body):
        exact_keys(body, {'jid', 'snapshot', 'background', 'scope', 'auth', 'findings'})
        row = self.service.selected(body['jid'], body['snapshot'])
        job = row['puzzle_id']
        status = self.service.status()
        require(github_identity(self.service.repository.remote) and status.get('remote_confirmed') and
                row['source'] == 'remote' and row['ref'] == 'content/pw/' + job and row.get('current_view'),
                'Aktuellen veröffentlichten Produktionsauftrag laden.')
        facts = self.service.detail(body['jid'])['facts']
        edits = io.json_bytes(body['findings'].encode(), 16384)
        require(isinstance(edits, dict), 'Ungültige Befunderklärungen.')
        choice = body['background']
        if choice not in ('standard', 'none'):
            card = facts['candidates'].get(choice)
            require(card and not card['missing'] and all(r['eligible'] for r in card['findings']),
                    'Qualifikation des Hintergrunds unvollständig.')
        return final_writer.decision(job, row['_record'], status['completion']['main_commit'], row['commit'],
                row['_projection']['record']['sha256'], choice, body['scope'], body['auth'], edits)

    def action(self, action, body):
        if action == 'start':
            op = self.start_decision(body)
            job = op['request']['job']
        else:
            exact_keys(body, {'job'})
            job = body['job']
        # Bind the checked immutable selection at admission, without occupying the writer slot.
        with self.service.lock, self.lock:
            require(not self.service.stopping, 'Assistent wird beendet. Keine neue Arbeit gestartet.')
            existing = self.orders.get(job)
            if action == 'start':
                self.service.selected(body['jid'], body['snapshot'])
                status = self.service.status()
                require(status.get('remote_confirmed') and status['completion']['main_commit'] == op['request']['main'],
                        'Auswahl ist veraltet. Neueren Stand laden.')
                if existing:
                    require(job not in self.running and existing['step'] == 'publish' and existing['origin'] is None
                            and (existing['request']['main'], existing['request']['expected']) !=
                                (op['request']['main'], op['request']['expected']),
                            'Der Schlussauftrag besteht bereits. Fortsetzen wählen.')
                event(op, 'Schlussauftrag angenommen.')
                self.orders[job] = op
            else:
                require(job in self.orders and job not in self.running, 'Kein pausierter Schlussauftrag.')
                require(self.orders[job]['step'] not in TERMINAL, 'Der Schlussauftrag ist beendet.')
                self.orders[job] = deepcopy(existing)
                event(self.orders[job], 'Fortsetzung beauftragt.')
            self.running.add(job)
            message = ('Wartet auf den gemeinsamen Schreibplatz. Automatische Fortsetzung.'
                       if self.service.operation.locked() else '')
            self.orders[job].update(automatic=True, message=message)
            if message:
                event(self.orders[job], message)
            self.poll_after.pop(job, None)
            try:
                self.save()
            except OSError:
                self.running.remove(job)
                if existing is None:
                    del self.orders[job]
                else:
                    self.orders[job] = existing
                raise
            self.start_worker()
            return self.view

    def advance(self, job):
        # Only checkpoints enter the shared map. Concurrent admissions can persist
        # another job without serializing an unfinished writer transition.
        with self.lock:
            op = deepcopy(self.orders[job])

        def persist():
            with self.lock:
                self.orders[job] = deepcopy(op)
                self.save()

        def checkpoint():
            step = op['step']
            progress = [step, op.get('pr'), op.get('ci'), op.get('merge')]
            if progress != op.get('progress'):
                if step != 'publish' or op.get('origin'):
                    message = LABELS[step]
                    if step == 'pull':
                        message = 'Veröffentlichung bestätigt. ' + message
                    if op.get('pr'):
                        message += f" · Produkt-PR #{op['pr']}"
                    if op.get('merge'):
                        message += ' · main ' + op['merge']
                    if step == 'ci' and op.get('ci'):
                        ci = op['ci']
                        message += ' · ' + CI.get(ci['status'], 'CI-Stand prüfen.')
                        if ci.get('attempt'):
                            message += f" Versuch {ci['attempt']}."
                        if ci['status'] in ('missing-ci', 'approval-or-start-pending', 'pending'):
                            message += ' Automatische Fortsetzung.'
                    op['message'] = message
                    event(op, message)
                op['progress'] = progress
            persist()

        def lock_status(step, resource, acquired):
            if acquired:
                if op.get('waiting_resource') != resource:
                    return
                op.pop('waiting_resource')
                message = f'Schreibzugriff erhalten: {step}.'
            else:
                if op.get('waiting_resource') == resource:
                    return
                op['waiting_resource'] = resource
                message = f'Wartet auf {step}. Automatische Fortsetzung.'
            op.pop('waiting', None)  # Legacy display text did not identify a lock.
            op['message'] = message
            event(op, message)
            persist()

        def status(message):
            if message in ('Repository und Anmeldung geprüft.', 'Quellen gebunden. Registrierung und Veröffentlichung vorbereiten.'):
                milestones = op.setdefault('milestones', [])
                if message not in milestones:
                    milestones.append(message)
                    event(op, message)
                    persist()

        try:
            with writer_wait.cooperative(self.stop.is_set, lock_status), writer_wait.observe(status=status):
                if op['step'] not in TERMINAL and self.writer.advance(op, checkpoint) == 'wait':
                    self.poll_after[job] = monotonic() + POLL
            if op['step'] in TERMINAL:
                with self.lock:
                    self.running.remove(job)
                    self.orders[job] = {k: op[k] for k in ('step', 'pr', 'merge', 'execution', 'message', 'events') if k in op}
                    ended = sorted((v.get('events', [['', '']])[-1][0], k) for k, v in self.orders.items()
                                   if v['step'] in TERMINAL and k != job)
                    for _, old in ended[:max(0, len(ended) + 1 - RESULTS)]:
                        del self.orders[old]
                    self.poll_after.pop(job, None)
                    self.save()
        except writer_wait.AdmissionStopped:
            return
        except writer_wait.Contended:
            self.poll_after[job] = monotonic() + POLL
        except (final_writer.reader.CIChanged, final_writer.MainChanged) as exc:
            subject = 'Main ist fortgeschritten' if isinstance(exc, final_writer.MainChanged) else 'CI-Stand wechselt'
            op['message'] = subject + '. Automatische Fortsetzung nach frischer Prüfung.'
            event(op, op['message'])
            self.poll_after[job] = monotonic() + POLL
            persist()
        except Exception as exc:
            op.update(automatic=False, message=LABELS[op['step']] + ' · ' + diagnostic(exc, op))
            event(op, op['message'])
            with self.lock:
                self.running.remove(job)
                persist()

    def run(self):
        while not self.stop.wait(2):
            if not self.service.operation.acquire(blocking=False):
                continue
            try:
                if self.stop.is_set():
                    return
                with self.lock:
                    job = next((key for key in self.orders if key in self.running
                                and monotonic() >= self.poll_after.get(key, 0)), None)
                    if job is not None:
                        self.orders[job] = self.orders.pop(job)
                if job is not None:
                    self.advance(job)
            finally:
                self.service.operation.release()
