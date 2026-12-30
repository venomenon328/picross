"""One opt-in startup operation, owned by the native GUI and its stop lifecycle."""
from tools.app_products import PG, PW
import errno
from http.client import HTTPException
import ssl
import threading
import subprocess
import urllib.error

from . import update_client as client, update_windows as windows
from .instance import observe
from .update_storage import Preferences, Stage, recover, recover_result
from .update_verifier import production_trust


NETWORK = (urllib.error.URLError, HTTPException, ConnectionError, TimeoutError, ssl.SSLError)
INSTALLATION = ('App-Update nicht bestätigt: Installationsidentität passt nicht zum signierten Release. '
                'Vorhandene App bleibt verfügbar; Installation prüfen.')
FAILURE = ('App-Update nicht möglich: Kanal, Signatur, Version, Download oder Übergabe nicht bestätigt. '
           'Vorhandene App bleibt verfügbar; beim nächsten Start erneut prüfen oder manuell installieren.')


def game_failure(exc, phase):
    """PG status by cause. Never includes the exception text."""
    playable = ' Die installierte Fassung bleibt spielbar.'
    if isinstance(exc, client.UpdateTooLarge):
        return (f'Update zu groß für die automatische Installation: Version {exc.version}.' + playable +
                ' MSI herunterladen und über die vorhandene Installation installieren: ' +
                client.repository_page(PG) + '/releases/tag/' + PG.prefix + exc.version)
    if isinstance(exc, OSError) and (exc.errno in (errno.ENOSPC, errno.EDQUOT) or
                                     getattr(exc, 'winerror', None) in (39, 112)):
        return ('App-Update nicht möglich: Zu wenig Speicherplatz.' + playable +
                ' Platz schaffen und Picross neu öffnen.')
    if (phase == 'channel' and isinstance(exc, OSError)) or (
            phase in ('channel', 'download') and isinstance(exc, NETWORK)):
        return ('App-Update nicht möglich: Netzwerkfehler oder Zeitlimit erreicht.' + playable +
                ' Verbindung prüfen und Picross neu öffnen.')
    return {
        'channel': 'App-Update nicht bestätigt: Signatur, Kanal oder Version des Releases passt nicht.' + playable +
                   ' Später erneut prüfen.',
        'identity': INSTALLATION,
        'download': 'App-Update nicht möglich: Download unvollständig, verändert oder nicht speicherbar.' + playable +
                    ' Picross neu öffnen und erneut versuchen.',
        'handoff': 'App-Update nicht möglich: Übergabe an die Installation nicht bestätigt.' + playable +
                   ' Picross neu öffnen und erneut versuchen.',
    }.get(phase, FAILURE)


class Updates:
    def __init__(self, runtime, *, app=PW, cancelled=None, expected_nonce=None):
        self.runtime = runtime
        self.app = app
        self.record = observe if app == PW else lambda *_: None
        self.app_args = {} if app == PW else {"app": app}
        self.cancelled = threading.Event() if cancelled is None else cancelled
        # GUI owns choose/start/cancel/take; the worker shares only the short
        # helper-spawn/publication transition. Never hold this over network I/O.
        self.transition = threading.Lock()
        self.thread = None
        self.offer = None
        self.recovery = None
        self.handoff = None
        self.stage = None
        self.started = False
        self.taken = False
        self.status = 'App-Updates sind ausgeschaltet.'
        self.progress = None
        self.enabled = None
        self.identity = None
        self.preferences = None
        self.recovery_attempts = 0
        try:
            self.identity = windows.installation(**self.app_args)
            self.record('location', 'installed')
            if runtime.lock.state.is_relative_to(self.identity.executable.parent):
                raise ValueError('Updatezustand muss außerhalb des installierten Programms liegen.')
            self.preferences = Preferences(runtime.lock.directory)
            try:
                self.enabled = self.preferences.read()
            except (ValueError, OSError):
                if app != PG:
                    raise
                self.status = 'Gespeicherte Updateentscheidung ungültig. Bitte erneut entscheiden.'
            previous = self.recovery = recover_result(runtime.lock.directory, expected_nonce=expected_nonce, **self.app_args)
            if previous:
                self.record('recovery', 'installed' if previous.status == 'installed' else 'unknown')
                self.status = previous.message
                self.started = app != PG or previous.status != 'installed'
                if self.started:
                    self.status += ' Nächster automatischer Versuch erst nach erneutem Start.'
            if not production_trust(**self.app_args)['accepted']:
                self.status = 'Updatekanal inaktiv: Vertrauensschlüssel fehlt. Erste vertrauenswürdige Version manuell installieren.'
                self.started = True
        except (ValueError, OSError, KeyError, TypeError):
            self.record('decision', 'unavailable')
            self.status = 'App-Updates in diesem Start nicht verfügbar. Installierte App und geschützten Updatezustand prüfen.'
            self.started = True

    def save_preference(self, enabled):
        if self.preferences is None or self.taken or self.runtime.stop_requested.is_set():
            return False
        try:
            self.preferences.write(enabled)
        except (ValueError, OSError):
            self.enabled = False
            self.status = 'Updateentscheidung konnte nicht sicher gespeichert werden. Automatik bleibt aus.'
            return False
        self.record('preference', 'enabled' if enabled else 'disabled')
        self.enabled = enabled
        return True

    def choose(self, enabled):
        if self.preferences is None or self.taken or self.runtime.stop_requested.is_set():
            return
        if not self.save_preference(enabled):
            self.cancel()
            return
        if not enabled:
            self.cancel()
            self.status = 'App-Updates ausgeschaltet. Ein laufender Download wird verworfen.'
        elif self.started:
            self.status = 'App-Updates aktiviert. Prüfung beim nächsten regulären Start; Kanal muss freigegeben sein.'
        else:
            self.start()

    def start(self):
        if (self.started or self.cancelled.is_set() or self.runtime.stop_requested.is_set() or
                self.enabled is not True or self.identity is None):
            self.record('decision', 'disabled' if self.enabled is not True else 'skip')
            return False
        self.record('decision', 'enabled')
        self.started = True
        self.launch_worker()
        return True

    def install_offer(self):
        if (self.app != PG or self.offer is None or self.thread.is_alive() or
                self.cancelled.is_set() or self.runtime.stop_requested.is_set()):
            return False
        offer, self.offer = self.offer, None
        self.launch_worker(offer)
        return True

    def launch_worker(self, offer=None):
        self.thread = threading.Thread(target=self._run, args=(offer,), name=self.app.key.upper()+'-app-update')
        self.thread.start()

    @property
    def pending(self):
        with self.transition:
            # A worker can finish between take() and this read. A published
            # handoff must keep the gate closed until the next GUI take().
            return bool(not self.cancelled.is_set() and not self.taken and
                        (self.thread and self.thread.is_alive() or self.handoff))

    def report_progress(self, phase, received, total):
        # Publish a single immutable snapshot for the GUI thread.
        self.progress = (phase, received, total)

    def _run(self, offer=None):
        phase = None
        try:
            if offer is None:
                if self.app == PG and self.preferences.read() is not True:
                    raise client.Cancelled()
                self.status = 'Signierten App-Updatekanal prüfen …'
                phase = 'channel'
                self.record('check')
                metadata, assets = client.discover(self.identity.version, self.cancelled,
                                                  installation=self.identity, **self.app_args)
                if self.cancelled.is_set():
                    raise client.Cancelled()
                if self.app == PG or metadata.version == self.identity.version:
                    phase = 'identity'
                    if windows.installation(**self.app_args) != self.identity:
                        raise client.InstallationMismatch('Installed application changed during check')
                    phase = None
                    with self.transition:
                        if (self.cancelled.is_set() or self.preferences.read() is not True or
                                self.runtime.stop_requested.is_set()):
                            raise client.Cancelled()
                        if metadata.version == self.identity.version:
                            self.record('check', 'current')
                            self.status = 'Keine neuere Appversion veröffentlicht.'
                        else:
                            self.offer = (metadata, assets)
                            self.status = f'Version {metadata.version} ist verfügbar.'
                    return
            else:
                metadata, assets = offer
                if self.preferences.read() is not True or self.cancelled.is_set():
                    raise client.Cancelled()
                phase = 'identity'
                if windows.installation(**self.app_args) != self.identity:
                    raise client.InstallationMismatch('Installed application changed before download')
            self.record('candidate', 'newer')
            phase = 'download'
            self.stage = Stage(self.runtime.lock.directory)
            self.status = 'Geprüfte neuere Appversion herunterladen …'
            progress = {'progress': self.report_progress} if self.app == PG else {}
            self.record('download')
            candidate = client.download(metadata, assets, self.stage, self.cancelled, **self.app_args, **progress)
            if self.cancelled.is_set() or self.preferences.read() is not True or self.runtime.stop_requested.is_set():
                raise client.Cancelled()
            self.status = 'Vollständigen Kandidaten und unabhängigen Updatehelfer prüfen …'
            self.record('download', 'ok')
            phase = 'handoff'
            self.record('handoff')
            handoff = windows.prepare(candidate, self.stage, self.identity, self.runtime,
                                      cancelled=self.cancelled, transition=self.transition, **self.app_args)
            with self.transition:
                self.handoff = handoff
                if self.cancelled.is_set() or self.preferences.read() is not True or self.runtime.stop_requested.is_set():
                    handoff.abort()
                    raise client.Cancelled()
                self.status = ('Spiel-Update bereit …' if self.app == PG else
                               'App-Update bereit. Laufende Arbeit wird geordnet abgeschlossen …')
        except client.Cancelled:
            self.record('check', 'cancelled')
            self.cancelled.set()
            self.status = 'App-Update abgebrochen; vorhandene App bleibt verfügbar.'
        except client.InstallationMismatch:
            self.record('check', 'identity')
            self.cancel()
            self.status = INSTALLATION
        except Exception as exc:
            self.record('check', phase or 'failed')
            self.cancel()
            self.status = game_failure(exc, phase) if self.app == PG else FAILURE
            certificate = client.certificate_error(exc)
            if self.app == PW:
                from tools.puzzle_production import github_rest

                if isinstance(exc, github_rest.Failure):
                    self.status = 'App-Updateprüfung fehlgeschlagen. ' + str(exc) + ' Vorhandene App bleibt verfügbar.'
                    certificate = exc.kind == 'certificate'
            if phase in ('channel', 'download'):
                step = 'Update-Suche' if phase == 'channel' else 'Update-Download'
                if certificate:
                    self.status = (step + ' nicht möglich: TLS-Zertifikatsprüfung fehlgeschlagen. '
                                   'Systemzeit und Windows-Vertrauensspeicher prüfen. Vorhandene App bleibt verfügbar.')
                elif isinstance(exc, urllib.error.HTTPError) and exc.code in (403, 429):
                    self.status = f'{step} nicht möglich: Zugriff verweigert oder Anfragelimit erreicht (HTTP {exc.code}).'
                elif self.app != PG and isinstance(exc, NETWORK) and not isinstance(exc, urllib.error.HTTPError):
                    self.status = step + ' nicht möglich: Netzwerkfehler oder Zeitlimit erreicht.'
        finally:
            self.progress = None
            # A started helper owns its lifetime. Pending staging is recovered only
            # after its actual exit; never delete files from under an unknown child.
            if self.stage and self.stage.path.exists() and not (self.runtime.lock.directory / 'update-pending.json').exists():
                try:
                    self.stage.cleanup()
                except (OSError, ValueError):
                    self.status += ' Eigene Updateablage konnte noch nicht entfernt werden.'

    def take(self):
        with self.transition:
            if (self.thread and not self.thread.is_alive() and self.handoff and not self.taken and
                    not self.cancelled.is_set() and self.enabled is True and not self.runtime.stop_requested.is_set()):
                if self.app == PG:
                    try:
                        if self.preferences.read() is not True:
                            return None
                    except (ValueError, OSError):
                        return None
                self.record('handoff', 'accepted')
                self.taken = True
                return self.handoff
        return None

    def poll_result(self):
        # Bounded completion cleanup after restart, never a recurring update check.
        if self.recovery_attempts < 10:
            self.recovery_attempts += 1
            if not self.preferences or self.thread is not None:
                return
            try:
                result = recover(self.runtime.lock.directory, **self.app_args)
                if result:
                    self.status = result
            except (OSError, ValueError):
                pass  # The still-running helper may hold its exclusive stage lock.

    def cancel(self):
        with self.transition:
            if self.taken:
                return False  # The GUI now owns the drain/GO or explicit abort.
            if self.thread and self.thread.is_alive() and not self.cancelled.is_set():
                self.record('cancel', 'accepted')
            self.cancelled.set()
            self.offer = None
            self.started = True  # Skip/opt-out cannot restart this attempt.
            if self.handoff:
                self.handoff.abort()
            return True

    def close(self):
        if not (self.handoff and self.handoff.committed):
            if self.taken:
                self.handoff.abort()
            else:
                self.cancel()
        if self.thread:
            self.thread.join()  # HTTP time/byte budgets bound exit; no detached downloader.
        if self.handoff and not self.handoff.committed:
            try:
                self.handoff.process.wait(timeout=5)
                recover(self.runtime.lock.directory, **self.app_args)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
