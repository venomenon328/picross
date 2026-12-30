"""Local PW start events. No initialization or writes on import."""
import ctypes
from datetime import datetime, timezone
import os
from pathlib import Path
import stat
import sys
import time


EVENTS = frozenset("""
entry exit child arguments mode interlock preflight state first second setup port ready
send-identify send-open send-stop receive-identify receive-open receive-stop receive
activation initial manual requested adapter drain decision check candidate download
handoff helper handshake go abort-pipe recovery preference skip cancel location
""".split())
RESULTS = frozenset("""
begin ok failed refused unknown cancelled suppressed stopping accepted gate coalesced
gui headless no-browser both stop unavailable enabled disabled current newer
channel identity download handoff closed skip installed portable install-path pending interrupted
""".split())
WIDTH = 256
SLOTS = 3071
MAGIC = b'PW-START-1 '
NAME = 'Picross-PW-start-v1.log'


def _root():
    if os.name == 'nt':
        buffer = ctypes.create_unicode_buffer(32768)
        if ctypes.WinDLL('shell32').SHGetFolderPathW(None, 28, None, 0, buffer):
            return None
        root = Path(buffer.value)
        if root != Path(os.environ.get('LOCALAPPDATA', '')) or len(root.drive) != 2:
            return None
        if ctypes.WinDLL('kernel32').GetDriveTypeW(root.anchor) != 3:
            return None
        return root
    # Developer CLI. Do not follow a redirected HOME into another profile.
    import pwd
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    return home if home == Path.home() else None


def _safe(root):
    if not root or not root.is_absolute():
        return False
    for part in (*reversed(root.parents), root):
        info = part.lstat()
        if (not stat.S_ISDIR(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024
                or os.path.lexists(part / '.git')):
            return False
    return True


def _windows_file(path):
    # Exclusive, non-following open. Create with a protected ACL, verify it
    # again on the actual handle before touching any existing bytes.
    import msvcrt
    from ctypes import wintypes as w

    class Security(ctypes.Structure):
        _fields_ = [('size', w.DWORD), ('descriptor', w.LPVOID), ('inherit', w.BOOL)]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    adv = ctypes.WinDLL('advapi32')
    kernel.CreateFileW.restype = w.HANDLE
    kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.POINTER(Security),
                                   w.DWORD, w.DWORD, w.HANDLE]
    acl = 'D:P(A;;FA;;;SY)(A;;FA;;;OW)'
    descriptor = w.LPVOID()
    if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(acl, 1, ctypes.byref(descriptor), None):
        raise OSError
    try:
        security = Security(ctypes.sizeof(Security), descriptor, False)
        handle = kernel.CreateFileW(str(path), 0xc0000000, 0, ctypes.byref(security), 4, 0x00200000, None)
        error = ctypes.get_last_error()
    finally:
        kernel.LocalFree(descriptor)
    if handle == w.HANDLE(-1).value:
        if error == 32:
            raise BlockingIOError
        raise OSError
    try:
        if adv.GetSecurityInfo(w.HANDLE(handle), 1, 4, None, None, None, None, ctypes.byref(descriptor)):
            raise OSError
        try:
            actual = w.LPWSTR()
            if not adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(
                    descriptor, 1, 4, ctypes.byref(actual), None):
                raise OSError
            try:
                if actual.value != acl:
                    raise OSError
            finally:
                kernel.LocalFree(actual)
        finally:
            kernel.LocalFree(descriptor)
        fd = msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(w.HANDLE(handle))
        raise
    return fd, error != 183


def _open(path):
    if os.name == 'nt':
        return _windows_file(path)
    import fcntl
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        fd = os.open(path, flags | os.O_CREAT | os.O_EXCL, 0o600)
        new = True
    except FileExistsError:
        fd, new = os.open(path, flags), False
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise OSError
        # The creator alone can initialize an empty file. Never steal its
        # lock between O_EXCL and flock, or adopt an unrelated empty file.
        if not new and not info.st_size:
            raise BlockingIOError
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd, new
    except BaseException:
        os.close(fd)
        raise


def _line(raw):
    if len(raw) >= WIDTH:
        raise ValueError
    return raw.ljust(WIDTH - 1) + b'\n'


def _append(root, row):
    if not _safe(root):
        return
    path = root / NAME
    # Short contention window, including simultaneous cold starts.
    for attempt in range(26):
        try:
            fd, new = _open(path)
            break
        except BlockingIOError:
            if attempt == 25:
                return
            time.sleep(.002)
    with os.fdopen(fd, 'r+b', buffering=0) as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or getattr(info, 'st_file_attributes', 0) & 1024
                or not os.path.samestat(info, path.lstat()) or not _safe(root)):
            return
        index = 0
        if not new:
            if not WIDTH <= info.st_size <= WIDTH * (SLOTS + 1) or info.st_size % WIDTH:
                return
            header = stream.read(WIDTH)
            index = int(header[len(MAGIC):])
            if (not 0 <= index < SLOTS or header != _line(MAGIC + str(index).encode())
                    or info.st_size not in ((index + 1) * WIDTH, (SLOTS + 1) * WIDTH)):
                return
        stream.seek((index + 1) * WIDTH)
        if stream.write(_line(row)) == WIDTH:
            stream.seek(0)
            stream.write(_line(MAGIC + str((index + 1) % SLOTS).encode()))


def _birth(handle):
    values = [ctypes.c_ulonglong() for _ in range(4)]
    if not ctypes.WinDLL('kernel32').GetProcessTimes(ctypes.c_void_p(handle),
                                                    *(ctypes.byref(v) for v in values)):
        raise OSError
    return values[0].value


def _parent(birth):
    # Query only the immediate parent, never enumerate processes.
    kernel = ctypes.WinDLL('kernel32')
    kernel.OpenProcess.restype = ctypes.c_void_p
    basic = (ctypes.c_size_t * 6)()
    if ctypes.WinDLL('ntdll').NtQueryInformationProcess(
            ctypes.c_void_p(-1), 0, ctypes.byref(basic), ctypes.sizeof(basic), None):
        return 'unknown'
    pid = basic[5]
    handle = kernel.OpenProcess(0x101000, False, pid)
    if handle:
        try:
            created = _birth(handle)
            name, size = ctypes.create_unicode_buffer(32768), ctypes.c_uint(32768)
            if (created < birth and kernel.QueryFullProcessImageNameW(
                    ctypes.c_void_p(handle), 0, name, ctypes.byref(size))
                    and kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 258):
                kind = {'python.exe': 'python', 'pythonw.exe': 'python',
                        'python3.exe': 'python', 'python3.13.exe': 'python', 'cmd.exe': 'shell',
                        'pwsh.exe': 'shell', 'powershell.exe': 'shell', 'explorer.exe': 'shell',
                        'updatehelper.exe': 'helper', 'picross-start.exe': 'app'}.get(Path(name.value).name.lower())
                if kind:
                    return f'{kind}/{pid}/{created}'
        finally:
            kernel.CloseHandle(ctypes.c_void_p(handle))
    return 'unknown'


class Trace:
    def __init__(self, component):
        self.component = component
        self.parent = 'unknown'
        self.birth = 0
        self.root = None
        try:
            self.root = _root()
            if os.name == 'nt':
                self.birth = _birth(-1)
                self.parent = _parent(self.birth)
            else:
                self.birth = time.time_ns()
        except Exception:
            pass

    def location(self):
        try:
            if self.component == 'app' and self.root:
                expected = self.root / 'Programs' / 'Picross-Produktionsassistent' / 'Picross-Start.exe'
                self('location', 'install-path' if Path(sys.executable) == expected else 'portable')
        except Exception:
            pass

    def __call__(self, event, result='begin', child=None):
        try:
            if (event not in EVENTS or result not in RESULTS or
                    self.component not in ('cli', 'cmd', 'child', 'app')):
                return
            utc = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            target = 'unknown'
            if child is not None and os.name == 'nt':
                try:
                    target = f'{int(child.pid)}/{_birth(int(child._handle))}'
                except Exception:
                    pass
            row = (f'v1 {utc} {self.component} {os.getpid()}/{self.birth} {self.parent} '
                   f'{event} {result} {target}')
            _append(self.root, row.encode('ascii'))
        except Exception:
            pass  # No logging fallback, including stderr.


def traced(component, run):
    trace = Trace(component)
    trace('entry')
    trace.location()
    try:
        code = run(trace)
    except SystemExit as exc:
        trace('exit', 'ok' if exc.code in (0, None) else 'refused')
        raise
    except KeyboardInterrupt:
        trace('exit', 'interrupted')
        raise
    except Exception:
        trace('exit', 'failed')
        raise
    trace('exit', 'ok' if code == 0 else 'refused')
    return code
