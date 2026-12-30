"""Shared EXE/CMD lifecycle; data checkouts have no executable authority."""
import hashlib
import importlib
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import threading
import sys

from .instance import PROTOCOL, control, control_result, data, observe

ROOT = Path(__file__).parent
READER_ROOT = ROOT.parent / 'puzzle_production'
READER_RESOURCE_PREFIX = 'tools/puzzle_production/'
BUILD_MANIFEST = ROOT / 'build.json'


def build_id():
    manifest = ROOT / 'build.json'
    if manifest.is_file():
        return json.loads(manifest.read_text(encoding='utf-8'))['commit']
    digest = hashlib.sha256()
    for file in sorted(ROOT.rglob('*')):
        if file.suffix in ('.py', '.js', '.css', '.html', '.ico') and '__pycache__' not in file.parts:
            digest.update(file.relative_to(ROOT).as_posix().encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()


def preflight(gui=False):
    try:
        from tools.puzzle_production import catalog_method
        from tools.puzzle_production.difficulty_preview_rating import METHOD_FILE, method_identity
        for method in catalog_method.METHODS:
            catalog_method.method_hash(method)
        # Reads the definition and every hashed implementation source physically.
        identity = method_identity()
        manifest = BUILD_MANIFEST
        if getattr(sys, 'frozen', False) or manifest.exists():
            # v2 pins only its definition hash; the build binds every physical source.
            from .payload import pw_method_files
            bound = json.loads(manifest.read_text(encoding='utf-8'))['resources']
            actual = {READER_RESOURCE_PREFIX + name: value for name, value in identity['implementation'].items()}
            actual[READER_RESOURCE_PREFIX + METHOD_FILE] = identity['definition_sha256']
            names = pw_method_files(lambda name: (READER_ROOT / name.removeprefix(READER_RESOURCE_PREFIX)).read_bytes())
            if set(actual) != names or any(bound[name] != actual[name] for name in names):
                raise RuntimeError('Methodenressourcenbindung')
    except Exception as exc:
        raise ValueError('Programmpaket unvollständig oder beschädigt. Interne Dateien der Bewertungsmethoden '
                         'konnten nicht geprüft werden. Den gesamten App-Ordner neu entpacken.') from exc
    manifest = BUILD_MANIFEST
    resources = {}
    if getattr(sys, 'frozen', False) or manifest.exists():
        try:
            from .payload import PW_IMAGE_SOURCES

            resources = json.loads(manifest.read_text(encoding='utf-8'))['resources']
            for name in PW_IMAGE_SOURCES:
                expected = resources[name]
                source = READER_ROOT / name.removeprefix(READER_RESOURCE_PREFIX)
                if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                    raise RuntimeError('Bildleser-Ressourcenbindung')
            for name in ('editor_image_input', 'background_render', 'background_assets'):
                importlib.import_module('tools.puzzle_production.' + name)
            resources = {name: value for name, value in resources.items() if name not in PW_IMAGE_SOURCES}
        except Exception as exc:
            raise ValueError('Programmpaket unvollständig oder beschädigt. Interne Dateien der Bildprüfung '
                             'konnten nicht geladen werden. App erneut installieren oder vollständig entpacken.') from exc
    try:
        for module in ('presentation', 'repository', 'server', 'current_view', 'motifs', 'inbox_writer'):
            importlib.import_module('tools.production_workspace.' + module)
        importlib.import_module('tools.puzzle_production.authoring_workflow')
        from PIL import Image, __version__
        if __version__ != '12.3.0':
            raise RuntimeError('Pillowversion')
        for fmt in ('PNG', 'JPEG'):
            stream = BytesIO()
            Image.new('RGB', (2, 2), (30, 90, 80)).save(stream, format=fmt)
            stream.seek(0)
            with Image.open(stream) as image:
                image.load()
                if image.size != (2, 2):
                    raise RuntimeError('Bilddekodierung')
        for name in ('index.html', 'app.js', 'workflow.js', 'style.css'):
            if not (ROOT / 'ui' / name).read_bytes():
                raise RuntimeError('UI-Ressource')
        for name, expected in resources.items():
            relative = name.removeprefix(READER_RESOURCE_PREFIX)
            if relative == name:
                resource = ROOT / name
            else:
                if Path(relative).name != relative or not relative:
                    raise RuntimeError('Ungültiger Readerressourcenpfad')
                resource = READER_ROOT / relative
            if hashlib.sha256(resource.read_bytes()).hexdigest() != expected:
                raise RuntimeError('Ressourcenbindung')
        if gui:
            import tkinter
            import tkinter.ttk
            # Actual Tcl initialization, not merely importability.
            interpreter = tkinter.Tcl()
            interpreter.eval('info patchlevel')
            if getattr(sys, 'frozen', False):
                for name in ('_tk_data/tk.tcl', '_tk_data/ttk/ttk.tcl'):
                    if not (Path(sys._MEIPASS) / name).is_file():
                        raise RuntimeError('Tk-Ressource fehlt')
    except Exception as exc:
        raise ValueError('Programmpaket unvollständig oder inkompatibel. Den gesamten App-Ordner neu entpacken; '
                         'im Entwicklerfallback die dokumentierte Python-/Pillowumgebung verwenden.') from exc
    from .sources import git
    try:
        git(ROOT, '--version')  # Also exercises the global --no-lazy-fetch option.
    except (ValueError, OSError) as exc:
        raise ValueError('Git fehlt oder unterstützt --no-lazy-fetch nicht. Aktuelles Git für Windows installieren '
                         'und den Starter erneut öffnen. Die bestehende Git-Anmeldung bleibt zuständig.') from exc


class PortConflict(ValueError):
    pass


class Runtime:
    def __init__(self, lock, build, *, no_browser=False):
        self.lock, self.build, self.no_browser = lock, build, no_browser
        self.server = self.service = self.thread = None
        self.open_requested, self.stop_requested, self.stopped = (threading.Event() for _ in range(3))
        self.stop_thread = None
        self.error = None

    def start(self, port=None):
        from .repository import Repository
        from .server import Server, Service
        address = self.lock.directory / 'address.json'
        if address.exists():
            value = json.loads(address.read_text(encoding='utf-8'))
            if set(value) != {'format', 'port'} or value['format'] != PROTOCOL or type(value['port']) is not int or not 1 <= value['port'] <= 65535:
                raise ValueError('Gespeicherte Launcheradresse ist ungültig. Eigenen Launcherzustand prüfen.')
            saved = value['port']
        else:
            saved = 0
        if port is not None and not 0 <= port <= 65535:
            raise ValueError('Port muss zwischen 0 und 65535 liegen.')
        observe('port')
        self.service = Service(Repository(self.lock.state))
        try:
            self.server = Server(self.service, saved if port is None else port)
        except OSError as exc:
            observe('port', 'refused')
            raise PortConflict('Gespeicherter Port ist fremd belegt oder nicht verfügbar. Fremden Dienst regulär beenden '
                               'und wiederholen, oder ausdrücklich einen neuen Port wählen. Ein Portwechsel hat getrennte Browseroptionen/Entwürfe.') from exc
        self.metadata = {'protocol': PROTOCOL, 'build': self.build, 'instance': secrets.token_hex(24),
                         'key': secrets.token_urlsafe(32), 'port': self.server.server_address[1], 'pid': os.getpid()}
        self.server.lifecycle = self
        try:
            temporary = address.with_suffix('.tmp')
            temporary.write_bytes(data({'format': PROTOCOL, 'port': self.metadata['port']}))
            temporary.replace(address)
            self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.1}, name='PW-http')
            self.thread.start()
            self.lock.publish(self.metadata)
            # A stop can win between publication and self-identification.
            try:
                reply = control(self.metadata, 'identify')
            except Exception:
                observe('ready', 'unknown')
                raise
            observe('ready', control_result(reply))
        except BaseException:
            if self.thread:
                self.server.shutdown(); self.thread.join()
            self.server.server_close()
            raise

    def open(self):
        if self.no_browser:
            observe('adapter', 'suppressed')
            return
        from .processes import open_browser
        control(self.metadata, 'identify')
        observe('adapter')
        try:
            opened = open_browser(self.server.origin + '/#' + self.service.secret)
        except Exception:
            observe('adapter', 'failed')
            raise
        observe('adapter', 'ok' if opened else 'failed')
        if not opened:
            raise ValueError('Standardbrowser konnte nicht geöffnet werden. Windows-Standardbrowser einrichten und erneut öffnen.')

    def refresh(self):
        from .inbox import Inbox
        from .final import Final
        if self.service.final is None:
            self.service.final = Final(self.service)
        if self.service.inbox is None:
            self.service.inbox = Inbox(self.service)
        self.service.start_refresh()
        self.service.inbox.start()
        self.service.final.start_worker()

    def request_stop(self):
        if self.stop_thread is not None:
            return
        observe('drain')
        self.stop_requested.set()
        self.service.begin_stop()
        self.stop_thread = threading.Thread(target=self._stop, name='PW-stop')
        self.stop_thread.start()

    def _stop(self):
        try:
            # begin_stop closed admission. Keep the port and status handler alive during readback.
            with self.service.operation:
                pass  # Includes any already confirmed P2 transaction or source refresh.
            if self.service.update_thread:
                self.service.update_thread.join()
            if self.service.inbox and self.service.inbox.thread:
                self.service.inbox.thread.join()
            if self.service.final and self.service.final.thread:
                self.service.final.thread.join()
            self.service.drain_jobs()
            self.server.shutdown()
            self.thread.join()
            self.server.server_close()
            self.lock.close()
        except Exception:
            self.error = 'Beendigung nicht vollständig bestätigt. Instanzzustand und laufende eigene Arbeit prüfen.'
        finally:
            observe('drain', 'failed' if self.error else 'ok')
            self.stopped.set()
