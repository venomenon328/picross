"""Persistent local Step 5 operations. Each advance ends at a recoverable boundary."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4
import re
import sys
import subprocess
import threading
from time import monotonic

from tools.puzzle_production import categories, catalog_io as io, current_authoring as current, github_rest, writer_wait
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import Aborted, InvalidInput, InvalidProof, exact_keys
from . import final_writer, runtime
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


PHASES = {'source': 'Quellen und PR-Bindung', 'publish': 'Registrierung und Veröffentlichung',
          'ci-read': 'CI-Abfrage', 'ci-validate': 'CI-Validierung', 'receipt': 'Lieferbericht',
          'ready': 'Draft-Freigabe', 'gate': 'Vor-Merge-Prüfung', 'merge': 'Merge senden',
          'merge-read': 'Merge nachlesen', 'retire': 'Retirement'}
UNKNOWN = 'unbekannt'
FOLLOWUPS = 3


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
    if isinstance(exc, final_writer.pw.BasisAdvanced):
        return 'Mainbasis hat sich geändert. Aktuelle Quellen konnten nicht eindeutig gebunden werden.'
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
                 'Category missing before finalization': 'Kategorie fehlt. Neuen Schlussauftrag mit Kategorie erteilen.',
                 'Invalid category': 'Kategorie fehlt oder ist ungültig. Neuen Schlussauftrag mit gültiger Kategorie erteilen.',
                 'Exactly one explicit category_id is required': 'Kategorie fehlt. Neuen Schlussauftrag mit Kategorie erteilen.',
                 'Resume source changed': 'Arbeitsgeneration beim Laden verändert. Quellen und gebundenen Stand prüfen.',
                 'Work ref changed during resume': 'Arbeitsgeneration beim Laden verändert. Quellen und gebundenen Stand prüfen.',
                 'Publikationsausgang nicht eindeutig. Erneut zurücklesen.': 'Publikation nicht eindeutig. Alten Auftrag fortsetzen und Remotezustand prüfen.',
                 'Private Schlussvorbereitung nicht eindeutig. Originaljournal prüfen.': 'Private Schlussvorbereitung nicht eindeutig. Originaljournal prüfen.',
                 'Foreign product PR or changed head': 'Fremder Produkt-PR oder geänderter Head. Bindungen prüfen.'}
        known.update({
            'Ungültige lokale Operationsbindung.': 'Format oder Repository des gespeicherten Schlussauftrags weicht ab.',
            'Changed CI run or attempt: foreign specific run or attempt': 'Einzelabruf gehört zu einem anderen Lauf oder Versuch.',
            'Unexpected evidence delivery on the product PR': 'Der Belegjob des Produkt-PR hat einen unerwarteten Zustand.',
            'Unsuccessful bound CI job': 'Ein bereits sichtbarer Pflichtjob bestätigt den erfolgreichen Versuch nicht.',
            'Foreign CI run or source': 'Workflow, Quellrepository oder Head des CI-Laufs weicht ab.',
            'Incomplete or foreign CI jobs': 'Job gehört zu einem anderen Head, Lauf oder Versuch oder ist unvollständig.',
            'Package CI did not check this PR, head, basis and test merge': 'Checkout-Schritt bestätigt PR, Head, Basis und Testmerge nicht.',
            'Missing current test merge original': 'Testmerge der aktuellen PR-Generation ist nicht belegt.',
            'Missing bound CI test merge': 'GitHub hat das Testmerge-Original des gebundenen PR noch nicht bereitgestellt.',
            'Missing bound CI mergeability': 'GitHub hat die Mergefähigkeit des gebundenen PR noch nicht bestätigt.',
            'Missing bound CI jobs': 'Pflichtjobs des gebundenen erfolgreichen Versuchs fehlen.',
            'Missing bound CI steps': 'Checkout-Schritte des erfolgreichen docs-Jobs fehlen.',
            'Unexpected or duplicate CI job': 'Unerwarteter oder mehrfach vorhandener CI-Job.',
            'Foreign PR in CI run': 'CI-Lauf gehört zu einem anderen Produkt-PR.',
            'Draftstatus nicht bestätigt.': 'GitHub hat die Draft-Freigabe nicht bestätigt.',
            'Verified merged product PR required': 'Der gebundene PR bestätigt den Merge noch nicht.'})
        if len(exc.args) == 1 and type(exc.args[0]) is str:
            if re.fullmatch(r'Unknown category_id: [a-z][a-z0-9-]{0,63}', exc.args[0]):
                return 'Kategorie ist nicht mehr im Mainkatalog. Kategorie und Arbeitsstand prüfen.'
            return known.get(exc.args[0], 'Validierungsfehler. Technische Details prüfen.')
    return 'Unerwarteter Fehler. Technische Details prüfen.'


def positive(value):
    return value if type(value) is int and 0 < value < 2**53 else UNKNOWN


def hex_id(value, pattern):
    return value if type(value) is str and pattern.fullmatch(value) else UNKNOWN


def failure_detail(exc, op, job):
    reader = final_writer.reader
    ci = {**(op.get('ci') or {}), **(op.get('observed_ci') or {})}
    phase = op.get('phase', 'source')
    job = hex_id(job, reader.JOB)
    site = UNKNOWN
    trace = exc.__traceback__
    while trace:
        frame = trace.tb_frame
        module = frame.f_globals.get('__name__')
        # Render only code locations from loaded, shipped tools. No filenames or frame data.
        if (type(module) is str and module.startswith('tools.') and not module.startswith('tools.test')
                and getattr(sys.modules.get(module), '__dict__', None) is frame.f_globals
                and re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]{0,80}', frame.f_code.co_name)
                and frame.f_code.co_name != 'require'):
            name = frame.f_code.co_qualname.replace('.<locals>.', '.')
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]{0,150}', name):
                site = f'{module}.{name}:{trace.tb_lineno}'
        trace = trace.tb_next
    known_types = (InvalidInput, InvalidProof, Aborted, github_rest.Failure, reader.CIIncomplete, reader.BaseChanged, writer_wait.BusyTimeout,
                   final_writer.git.RefAccessDenied, final_writer.git.RefConflict, final_writer.git.PushUnconfirmed,
                   final_writer.pw.BasisAdvanced,
                   subprocess.CalledProcessError, subprocess.TimeoutExpired, ConnectionError, OSError,
                   PermissionError, FileNotFoundError, TimeoutError, ValueError, TypeError, KeyError,
                   IndexError, AttributeError, RuntimeError, AssertionError, UnicodeDecodeError)
    cls = type(exc)
    kind = cls.__name__ if cls in known_types else UNKNOWN
    http = UNKNOWN
    code = UNKNOWN
    if isinstance(exc, github_rest.Failure):
        if exc.kind in ('network', 'access', 'auth', 'rate_limit', 'source'):
            code = exc.kind
        if type(exc.status) is int and 100 <= exc.status <= 599:
            http = exc.status
    elif isinstance(exc, subprocess.CalledProcessError) and type(exc.returncode) is int:
        code = exc.returncode if -255 <= exc.returncode <= 255 else UNKNOWN
    elif isinstance(exc, OSError):
        code = positive(exc.errno)
    try:
        build = hex_id(runtime.build_id(), re.compile('[0-9a-f]{40}|[0-9a-f]{64}'))
    except (OSError, ValueError, KeyError, TypeError):
        build = UNKNOWN
    confirmed = op.get('confirmed')
    last = PHASES.get(confirmed, LABELS['retire'] if op.get('merge') else
                      'Produkt-PR gebunden' if op.get('pr') else 'Veröffentlichung bestätigt' if op.get('product') else
                      'Schlussauftrag angenommen')
    return dict(id=uuid4().hex, utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                app='Picross Produktionsassistent', build=build, job=job, phase=PHASES.get(phase, UNKNOWN),
                cause=diagnostic(exc, op), exception=kind, site=site, code=code, http=http, confirmed=last,
                next='Gebundenen Stand prüfen und „Fortsetzen“ wählen für ' + PHASES.get(phase, 'die offene Aktion') + '.',
                pr=positive(op.get('pr')), work_ref='content/pw/' + job if job != UNKNOWN else UNKNOWN,
                product_ref=reader.product_branch(job) if job != UNKNOWN else UNKNOWN,
                work=hex_id(op.get('work') or (op.get('request') or {}).get('expected'), reader.SHA), head=hex_id(op.get('product'), reader.SHA),
                base=hex_id(op.get('base'), reader.SHA), test_merge=hex_id(ci.get('test_merge'), reader.SHA),
                run=positive(ci.get('run')), attempt=positive(ci.get('attempt')))


def event(op, message):
    events = op.setdefault('events', [])
    if events and events[-1][1] == message:
        return
    events.append([datetime.now(timezone.utc).isoformat(timespec='seconds'), message])
    del events[:-HISTORY]


def timing_line(step, seconds, totals, elapsed, idle=None, created=None):
    """Only hard-coded labels, measured numbers and a validated UTC time."""
    parts = [f"Messung {LABELS[step]} {seconds:.2f} s"]
    if step in ('publish', 'pull'):
        parts.append('seit Start/Fortsetzen ' + (f'{elapsed:.2f} s' if elapsed is not None else UNKNOWN))
    if step == 'pull':
        parts.append('PR auf Server ' + (created if isinstance(created, str)
                     and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', created) else UNKNOWN))
    if idle is not None:
        parts.append(f'CI-Pause {idle:.2f} s')
    for key, value in totals.items():
        if not key.endswith('_s'):
            duration = totals.get(key + '_s')
            parts.append(f'{key} {value}' + (f'/{duration:.2f} s' if duration is not None else ''))
    return ' · '.join(parts)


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
        self.build = None
        self.started = {}
        self.waiting_since = {}
        self.thread = None
        self.stop = threading.Event()
        self.save_view()

    def start_worker(self):
        with self.lock:
            if self.running and self.thread is None and not self.stop.is_set():
                self.thread = threading.Thread(target=self.run, name='PW-Schlussauftrag')
                self.thread.start()

    def save_view(self):
        self.view = [dict(job=job, step=op['step'], label=LABELS[op['step']], pr=op['pr'], merge=op.get('merge'),
                          scope=op['execution']['scope'], running=job in self.running,
                          replace_basis=([op['request']['main'], op['request']['expected']]
                                         if job not in self.running and op['step'] == 'publish'
                                         and op['origin'] is None else None),
                          replaceable=(job not in self.running and op['step'] == 'publish'
                                       and not op.get('product') and not op.get('pr') and not op.get('replacement')),
                          replacement_selection=(dict(work=op['request']['expected'],
                              background=op['request']['input']['background'],
                              findings={d['expected']: dict(accepted=True, treatment=d['treatment'])
                                        for d in op['request']['input'].get('finding_decisions', [])},
                              category_id=op['request']['input'].get('category_id'))
                              if job not in self.running and op['step'] == 'publish' and not op.get('replacement') else None),
                          resume=job not in self.running and op['step'] not in TERMINAL,
                          resume_category=final_writer.resume_category(op) if job not in self.running else None,
                          phase=PHASES.get(op.get('phase'), UNKNOWN),
                          diagnosis=(deepcopy(op['diagnoses'][-1]) if job not in self.running and op.get('diagnoses')
                                     and op['step'] not in TERMINAL else None),
                          message=op.get('message', ''), events=list(op.get('events', [])))
                     for job, op in self.orders.items()]

    def save(self):
        current._atomic(self.root, STATE, current.encoded(self.orders))
        self.save_view()

    def start_decision(self, body):
        exact_keys(body, {'jid', 'snapshot', 'background', 'scope', 'auth', 'findings'} | ({'editorial', 'category_id', 'replace'} & body.keys()))
        row = self.service.selected(body['jid'], body['snapshot'])
        job = row['puzzle_id']
        status = self.service.status()
        require(github_identity(self.service.repository.remote) and status.get('remote_confirmed') and
                row['source'] == 'remote' and row['ref'] == 'content/pw/' + job and row.get('current_view'),
                'Aktuellen veröffentlichten Produktionsauftrag laden.')
        if 'info' in row['_record']:
            require(body.get('editorial') == row['_projection']['record']['sha256'],
                    'Gezeigte Textfassung ausdrücklich mit der Endabnahme bestätigen.')
        selected_category = body.get('category_id')
        require(selected_category is None or row['_record']['category_id'] is None,
                'Bereits gebundene Kategorie darf nicht geändert werden.')
        category = selected_category if selected_category is not None else row['_record']['category_id']
        require(category is not None, 'Kategorie vor Endabnahme wählen.')
        require(category in {c['id'] for c in status.get('categories', [])},
                'Kategorie nicht im gebundenen Mainkatalog.')
        require(type(body.get('replace', False)) is bool, 'Ungültige Ersetzungsentscheidung.')
        facts = self.service.detail(body['jid'])['facts']
        edits = io.json_bytes(body['findings'].encode(), 16384)
        require(isinstance(edits, dict), 'Ungültige Befunderklärungen.')
        choice = body['background']
        if choice not in ('standard', 'none'):
            card = facts['candidates'].get(choice)
            require(card and not card['missing'] and all(r['eligible'] for r in card['findings']),
                    'Qualifikation des Hintergrunds unvollständig.')
        return final_writer.decision(job, row['_record'], status['completion']['main_commit'], row['commit'],
                row['_projection']['record']['sha256'], choice, body['scope'], body['auth'], edits, selected_category)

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
            inbox = vars(self.service).get('inbox')
            require(not inbox or not any(o['puzzle_id'] == job and o['phase'] == 'info'
                                         for o in inbox.view['orders']), 'Textänderung zuerst abschließen.')
            if action == 'start':
                self.service.selected(body['jid'], body['snapshot'])
                status = self.service.status()
                require(status.get('remote_confirmed') and status['completion']['main_commit'] == op['request']['main'],
                        'Auswahl ist veraltet. Neueren Stand laden.')
                if existing:
                    require(job not in self.running and existing['step'] == 'publish'
                            and not existing.get('product') and not existing.get('pr') and not existing.get('replacement'),
                            'Der Schlussauftrag besteht bereits. Fortsetzen wählen.')
                    if body.get('replace'):
                        require(existing['request']['expected'] == op['request']['expected'] and
                                existing['request']['record_sha256'] == op['request']['record_sha256'],
                                'Arbeitsgeneration für neuen Schlussauftrag verändert.')
                        pending = deepcopy(existing)
                        pending['replacement'] = op
                        op = pending
                        event(op, 'Neue Endentscheidung beauftragt. Unveröffentlichte Vorbereitung wird geprüft.')
                    else:
                        require(existing['origin'] is None and
                                (existing['request']['main'], existing['request']['expected']) !=
                                (op['request']['main'], op['request']['expected']),
                                'Der Schlussauftrag besteht bereits. Fortsetzen wählen.')
                        event(op, 'Schlussauftrag angenommen.')
                else:
                    require(not body.get('replace'), 'Kein pausierter Schlussauftrag.')
                    event(op, 'Schlussauftrag angenommen.')
                self.orders[job] = op
            else:
                require(job in self.orders and job not in self.running, 'Kein pausierter Schlussauftrag.')
                require(self.orders[job]['step'] not in TERMINAL, 'Der Schlussauftrag ist beendet.')
                self.orders[job] = deepcopy(existing)
                self.orders[job].pop('ci_followup', None)
                category = final_writer.resume_category(existing)
                if category:
                    self.orders[job]['category_amendment'] = dict(category_id=category, actor='PW-Nutzer',
                        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z'))
                    event(self.orders[job], 'Fortsetzung mit Kategorie Mythen & Fantasie beauftragt.')
                else:
                    event(self.orders[job], 'Fortsetzung beauftragt.')
            self.running.add(job)
            self.orders[job].update(automatic=True, message='')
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
            self.writer.reset(job)
            self.started[job] = monotonic()
            self.waiting_since.pop(job, None)
            self.start_worker()
            return self.view

    def advance(self, job):
        # Only checkpoints enter the shared map. Concurrent admissions can persist
        # another job without serializing an unfinished writer transition.
        with self.lock:
            if job not in self.running:
                return
            op = deepcopy(self.orders[job])
            op['phase'] = 'source'

        def poll_later():
            with self.lock:
                self.poll_after[job] = monotonic() + POLL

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

        def measured_turn():
            step, start = op['step'], monotonic()
            last = self.waiting_since.pop(job, None)
            totals = {}
            with writer_wait.measuring(totals):
                try:
                    result = self.writer.advance(op, checkpoint)
                finally:
                    end = monotonic()
                    if totals:
                        elapsed = end - self.started[job] if job in self.started else None
                        if self.build is None:
                            try:
                                build = hex_id(runtime.build_id(), re.compile('[0-9a-f]{40}|[0-9a-f]{64}'))
                            except (OSError, ValueError, KeyError, TypeError):
                                build = UNKNOWN
                            self.build = build
                        if op.get('measurement_build') != self.build:
                            op['measurement_build'] = self.build
                            event(op, 'PW FINAL · Build ' + self.build)
                        message = timing_line(step, end - start, totals, elapsed,
                                              start - last if last is not None else None, op.get('server_created'))
                        # Keep only the latest consecutive waiting sample.
                        if step == 'ci' and op.get('events') and op['events'][-1][1].startswith('Messung ' + LABELS['ci']):
                            op['events'].pop()
                        event(op, message)
            if totals:
                persist()
            if result == 'wait':
                self.waiting_since[job] = end
                poll_later()

        try:
            with writer_wait.cooperative(self.stop.is_set, lock_status), writer_wait.observe(status=status):
                if op['step'] not in TERMINAL:
                    measured_turn()
            if op['step'] in TERMINAL:
                with self.lock:
                    self.end_turns(job)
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
            poll_later()
        except (final_writer.reader.CIChanged, final_writer.MainChanged) as exc:
            subject = 'Main ist fortgeschritten' if isinstance(exc, final_writer.MainChanged) else 'CI-Stand wechselt'
            op['message'] = subject + '. Automatische Fortsetzung nach frischer Prüfung.'
            event(op, op['message'])
            poll_later()
            persist()
        except Exception as exc:
            if isinstance(exc, final_writer.reader.CIIncomplete):
                retry = op.get('ci_followup') or {}
                binding = dict(exc.binding)
                if exc.missing in ('test merge', 'mergeability'):
                    # An intermittently visible SHA is still the same calculation.
                    binding['test_merge'] = None
                count = retry.get('count', 0) if retry.get('binding') == binding else 0
                if count < FOLLOWUPS:
                    op['ci_followup'] = dict(binding=binding, count=count + 1)
                    op['message'] = diagnostic(exc, op) + ' Automatische Nachprüfung.'
                    event(op, op['message'])
                    poll_later()
                    persist()
                    return
            try:
                detail = failure_detail(exc, op, job)
            except Exception:
                # Preserve the original halt and its confirmed checkpoints even if projection fails.
                detail = dict(id=uuid4().hex, phase=PHASES.get(op.get('phase'), UNKNOWN),
                              cause='Technische Ursache konnte nicht erfasst werden.', confirmed=UNKNOWN,
                              next='Gebundene Quellen prüfen und fortsetzen.')
            history = op.setdefault('diagnoses', [])
            history.append(detail)
            del history[:-8]
            op.update(automatic=False, message=f"{detail['phase']} · {detail['cause']} (Diagnose {detail['id']})")
            event(op, op['message'])
            with self.lock:
                self.end_turns(job)
                persist()

    def end_turns(self, job):
        self.running.remove(job)
        self.writer.reset(job)
        self.started.pop(job, None)
        self.waiting_since.pop(job, None)

    def run(self):
        while not self.stop.wait(2):
            with self.lock:
                ready = [job for job in self.orders if job in self.running
                         and monotonic() >= self.poll_after.get(job, 0)]
            for job in ready:
                self.service.start_job(job, self.advance)
