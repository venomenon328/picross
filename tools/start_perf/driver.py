"""One visible player at a time. Only address windows of the launched process."""

import ctypes
import json
import queue
import subprocess
import threading
import time
from start_perf import build, recipe


def selected(folder, state, account):
    source = build.snapshot(folder, state)
    files = {
        f.relative_to(source).as_posix(): f.read_bytes()
        for f in source.rglob("*")
        if f.is_file()
    }
    name = (
        "accounts/"
        + recipe.sha256(recipe.SERVER.encode()).hexdigest()
        + "/selected.json"
    )
    if json.loads(files[name]) != dict(server=recipe.SERVER, account=""):
        raise ValueError("Selection")
    if account:
        files[name] = (
            json.dumps(dict(server=recipe.SERVER, account=recipe.ACCOUNT)) + "\n"
        ).encode()
    return files


def win_event(pid, row):
    from ctypes import wintypes as w

    user = ctypes.windll.user32
    handles = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd, _):
        actual = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(actual))
        if actual.value == pid and user.IsWindowVisible(hwnd):
            handles.append(hwnd)
        return True

    user.EnumWindows(visit, 0)
    if len(handles) != 1:
        raise RuntimeError("Ambiguous player window")
    hwnd = handles[0]
    x, y = row["x"], row["y"]
    rect = w.RECT()
    if not user.GetClientRect(hwnd, ctypes.byref(rect)) or not (
        0 <= x < rect.right and 0 <= y < rect.bottom
    ):
        raise ValueError("Offscreen")
    location = x + (y << 16)
    events = [(512, 0, location)]
    if row["action"] == "scroll":
        point = w.POINT(x, y)
        user.ClientToScreen(hwnd, ctypes.byref(point))
        events.append((522, -600 << 16, (point.x & 65535) + (point.y << 16)))
    else:
        events.extend([(513, 1, location), (514, 0, location)])
    for args in events:
        if not user.PostMessageW(hwnd, *args):
            raise OSError("Player mouse message refused")


def native(folder, work, case, files):
    import psutil

    env = build.environment(work)
    dest = build.snapshot(work.parent, work.name)
    dest.mkdir(parents=True)
    for name, body in files.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    if build.inventory(dest) != {
        k: [len(v), recipe.sha256(v).hexdigest()] for k, v in files.items()
    }:
        raise ValueError("Restore mismatch")
    events = queue.Queue()
    diagnostics = []
    if case.split("-")[3] == "warm":
        import shutil

        prior = build.snapshot(work.parent, "cold").parent / "shader_cache"
        if prior.is_dir():
            shutil.copytree(prior, dest.parent / "shader_cache")
    start = time.perf_counter_ns()
    proc = subprocess.Popen(
        [folder / "windows/picross.exe"],
        env=dict(env, SP=case),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    def collect():
        for raw in proc.stdout:
            line = raw.decode("utf8", "replace").strip()
            if line.startswith("SP "):
                events.put(
                    ((time.perf_counter_ns() - start) / 1e6, json.loads(line[3:]))
                )
            elif len(diagnostics) < 30:
                diagnostics.append(line)
        events.put((0, {"action": "exit"}))

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    player = psutil.Process(proc.pid)
    children = []
    memory = []
    try:
        for index in range(24):
            try:
                duration, row = events.get(timeout=900 if index == 0 else 600)
            except queue.Empty:
                raise RuntimeError("No player event", diagnostics[-12:])
            if row["action"] == "exit":
                raise RuntimeError("Early exit", diagnostics[-12:])
            if index == 0:
                startup = duration
                children = player.children()
            memory.append(
                [
                    duration,
                    *[
                        [p.memory_info().rss, p.memory_info().peak_wset]
                        for p in [player, *children]
                    ],
                ]
            )
            if row["action"] in ("done", "failed"):
                return dict(
                    row, start_ms=startup, memory=memory, engine_log=diagnostics[:8]
                )
            if row["action"] not in ("visible", "observe"):
                win_event(proc.pid, row)
        raise RuntimeError("Too many inputs")
    finally:
        if proc.poll() is None:
            # The evidence and local acknowledgement precede teardown.
            for child in player.children():
                if child not in children:
                    children.append(child)
            proc.terminate()
        proc.wait(timeout=10)
        reader.join(timeout=10)
        proc.stdout.close()
        for child in children:
            if child.is_running():
                child.wait(12)
