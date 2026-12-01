"""One-time A01 probe. Real mouse input is restricted to the isolated Windows player."""
import ctypes
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

from PIL import Image, ImageGrab

ROOT = Path(__file__).resolve().parents[1]
user = ctypes.windll.user32


def digest(path):
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def run(package, work, output, head):
    output.mkdir()
    player = work / "player"
    player.mkdir()
    original = next(p for p in package.glob("*.exe") if "console" not in p.name.lower())
    pck = original.with_suffix(".pck")
    for f in (original, pck):
        shutil.copy2(f, player / f.name)
        assert digest(f) == digest(player / f.name)
    observer = player / "observer.gd"
    shutil.copyfile(ROOT / "tools/kamp_b_windows_observer.gd", observer)
    (player/"override.cfg").write_text('[autoload]\nKampObserver="*'+observer.as_posix()+'"\n', encoding="utf-8")
    env = dict(os.environ, APPDATA=str(work/"roaming"), LOCALAPPDATA=str(work/"local"),
               KAMP_OBSERVATION=str(work/"state.json"))
    user.SetProcessDPIAware()
    trace, displays, assertions = [], [], []
    for folder in (work/"roaming",work/"local"):
        folder.mkdir(exist_ok=True)
    process = subprocess.Popen([str(player/original.name),"--windowed","--resolution","1280x720","--audio-driver","Dummy",
                                "--log-file",str(work/"player.log")], env=env, cwd=player)
    enum = ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    user.GetForegroundWindow.restype = w.HWND
    user.SetWindowPos.argtypes = [w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.UINT]
    user.GetWindowThreadProcessId.argtypes = [w.HWND,ctypes.POINTER(w.DWORD)]
    user.GetClientRect.argtypes = [w.HWND,ctypes.POINTER(w.RECT)]
    user.ClientToScreen.argtypes = [w.HWND,ctypes.POINTER(w.POINT)]
    user.ShowWindow.argtypes = [w.HWND,ctypes.c_int]
    user.SetForegroundWindow.argtypes = [w.HWND]
    user.GetWindowRect.argtypes = [w.HWND,ctypes.POINTER(w.RECT)]
    user.IsWindowVisible.argtypes = [w.HWND]

    def owned(handle):
        pid = w.DWORD()
        user.GetWindowThreadProcessId(handle,ctypes.byref(pid))
        return pid.value == process.pid

    def window():
        windows = []
        @enum
        def visit(hwnd, _):
            if owned(hwnd) and user.IsWindowVisible(hwnd):
                windows.append(hwnd)
            return True
        user.EnumWindows(visit,0)
        return windows[0] if windows else None

    def poll(fn, name, timeout=30):
        deadline = time.monotonic()+timeout
        while time.monotonic()<deadline and process.poll() is None:
            try:
                value = fn()
                if value:
                    return value
            except (FileNotFoundError,PermissionError,json.JSONDecodeError,KeyError):
                pass
            time.sleep(.07)
        log = work/"player.log"
        tail = log.read_text(encoding="utf-8",errors="replace")[-1400:] if log.exists() else ""
        state_file = work/"state.json"
        observed = state_file.read_bytes()[:180] if state_file.exists() else b"observer file missing"
        title = ctypes.create_unicode_buffer(256)
        if (handle := window()):
            user.GetWindowTextW(w.HWND(handle),title,len(title))
        raise RuntimeError(f"{name}, process={process.poll()}, owned window={title.value!r}, observation={observed!r}\n{tail}")

    def sample():
        return json.loads((work/"state.json").read_bytes())

    def state():
        return poll(sample,"observer sample",12)

    def wait(fn, name, timeout=30):
        result = poll(lambda: (s if fn(s) else None) if (s:=sample()) else None,name,timeout)
        assertions.append({"after_click":len(trace),"observed":name})
        return result

    def geometry():
        origin, rect = w.POINT(), w.RECT()
        user.ClientToScreen(hwnd,ctypes.byref(origin))
        user.GetClientRect(hwnd,ctypes.byref(rect))
        return origin,rect

    def resize(width,height):
        orig,client = geometry()
        frame = w.RECT()
        user.GetWindowRect(hwnd,ctypes.byref(frame))
        dw,dh = frame.right-frame.left-client.right,frame.bottom-frame.top-client.bottom
        user.SetWindowPos(hwnd,None,8,8,width+dw,height+dh,0x0040)
        wait(lambda s:s["client"]==[width,height],"resize")

    def move(point):
        if not owned(user.GetForegroundWindow()):
            raise RuntimeError("Player lost foreground")
        origin, r = geometry()
        x,y = map(round,point)
        if not (0 <= x < r.right and 0 <= y < r.bottom):
            raise ValueError(f"Outside player client: {point}")
        if not user.SetCursorPos(origin.x+x,origin.y+y):
            raise RuntimeError("OS pointer move failed")
        pos=w.POINT()
        user.GetCursorPos(ctypes.byref(pos))
        if (pos.x,pos.y)!=(origin.x+x,origin.y+y):
            raise RuntimeError("Desktop cannot reach client coordinate")
        time.sleep(.075)

    def click(point,right=False):
        move(point)
        user.mouse_event(8 if right else 2,0,0,0,0)
        time.sleep(.085)
        user.mouse_event(16 if right else 4,0,0,0,0)
        trace.append(dict(point=list(map(round,point)),button="right" if right else "left"))
        time.sleep(.13)

    def center(box):
        x,y,wid,hei=box
        return [x+wid/2,y+hei/2]

    def action(key):
        click(center(state()["controls"][key]["rect"]))

    def cell(index):
        s=state()
        width=len(s["solution"][0])
        x,y=s["origin"]
        return [x+(index%width+.5)*s["cell_size"], y+(index//width+.5)*s["cell_size"]]

    def capture(name):
        origin,r = geometry()
        xmax,ymax = user.GetSystemMetrics(0),user.GetSystemMetrics(1)
        if origin.x < 0 or origin.y < 0 or origin.x+r.right>xmax or origin.y+r.bottom>ymax:
            raise RuntimeError(f"Client not fully visible on {xmax}x{ymax} display")
        ImageGrab.grab((origin.x,origin.y,origin.x+r.right,origin.y+r.bottom)).save(output/(name+".png"))

    def toolbox(size,scale,name):
        s=wait(lambda s:s["work"] and s["client"]==size and s["ui"]==scale,"toolbox")
        print("Toolbox",size,scale,flush=True)
        boxes=[s["controls"][k]["rect"] for k in ("fill","erase","undo","redo","minus","plus","help-check","help-reveal")]
        for i,(x,y,width,height) in enumerate(boxes):
            assert min(width,height)>=44*scale and y+height<=size[1] and x+width<=size[0]
            if i>=2: assert y>=boxes[i-2][1]+boxes[i-2][3]+4*scale-.1
            if i%2: assert x>=boxes[i-1][0]+boxes[i-1][2]+4*scale-.1
        displays.append(dict(client=size,ui=scale,dpi=s["dpi"],display_scale=s["screen_scale"],boxes=boxes))
        capture(name)

    try:
        wait(lambda s:s.get("catalog") and s["cards"],"catalog",180)
        hwnd = poll(window,"owned player window",45)
        user.ShowWindow(hwnd,9)
        user.SetWindowPos(hwnd,-1,8,8,0,0,0x0051)
        time.sleep(.4)
        if not owned(user.GetForegroundWindow()):
            # Activate through a point on the visible player's own title bar.
            user.WindowFromPoint.argtypes = [w.POINT]
            user.WindowFromPoint.restype = w.HWND
            def owned_title():
                origin,_ = geometry()
                for dy in (10,16,6):
                    point = w.POINT(origin.x+130,origin.y-dy)
                    if owned(user.WindowFromPoint(point)):
                        return point
                return None
            point = poll(owned_title,"visible player title bar")
            user.SetCursorPos(point.x,point.y)
            user.mouse_event(2,0,0,0,0)
            time.sleep(.08)
            user.mouse_event(4,0,0,0,0)
        poll(lambda: owned(user.GetForegroundWindow()),"activate player")
        user.SetWindowPos(hwnd,-2,0,0,0,0,0x0013)
        resize(1920,1080)
        s=state()
        candidates=[]
        for c in s["cards"]:
            x,y,wid,hei=c["rect"]
            cx,cy,cw,ch=c["clip"]
            top,bottom=max(y,cy),min(y+hei,cy+ch)
            if bottom-top>15:
                candidates.append((c["area"],[x+8,(top+bottom)/2]))
        click(min(candidates)[1])
        toolbox([1920,1080],1,"kamp-b-toolbox-1080-ui100")
        s=state()
        values=[v for row in s["solution"] for v in row]
        empty=values.index(0)
        action("help-reveal")
        click(cell(empty),right=True)
        wait(lambda s:not s["selecting"] and not s["uses"],"cancel without use")
        click(cell(empty))
        action("help-check")
        wait(lambda s:s["errors"]==[empty],"error on colour board")
        capture("kamp-b-check-color")
        x,y = map(round,cell(empty))
        radius = round(state()["cell_size"]/2)
        with Image.open(output/"kamp-b-check-color.png") as screen:
            patch = screen.convert("RGB").crop((x-radius,y-radius,x+radius,y+radius))
            ink = sum(abs(r-140)+abs(g-50)+abs(b-51)<28 for r,g,b in patch.getdata())
            assert ink >= 8, "Confirmed error ring missing from the actual colour cell"
        action("undo")
        wait(lambda s:not s["errors"] and len(s["uses"])==1,"undo clears marks without refund")
        action("help-reveal")
        click(cell(empty))
        wait(lambda s:s["cells"][empty]==0 and len(s["uses"])==2,"reveal blank")
        for _ in range(2): action("help-check")
        wait(lambda s:s["controls"]["help-check"]["disabled"] and len(s["uses"])==4,"depleted checks")
        action("help-check")
        assert len(state()["uses"])==4
        # The real settings choice provides the second scale.
        action("menu")
        wait(lambda s:s["information"],"settings")
        click(center(state()["scale_control"]))
        s=wait(lambda s:s["popup"],"scale popup")
        x,y,wid,hei=s["popup_rect"]
        click([x+wid/2,y+hei*.72])
        wait(lambda s:s["ui"]==1.25,"UI125")
        action("nav-work")
        wait(lambda s:s["work"],"return to work")
        resize(1280,720)
        toolbox([1280,720],1.25,"kamp-b-toolbox-720-ui125")
        resize(1920,1080)
        # Fill the current colour puzzle with OS clicks, reserving its final cell for reveal.
        last=max(i for i,v in enumerate(values) if v)
        for color in sorted(set(values)-{0}):
            action("color-"+str(int(color)))
            for i,v in enumerate(values):
                if v==color and i!=last: click(cell(i))
        action("help-reveal")
        click(cell(last))
        s=wait(lambda s:s["completed"] and s["ending"] and s["settled"] and s["best"]==1,"completion stars")
        assert "1 / 3" in s["score"]
        capture("kamp-b-completion-stars")
        old=s["attempt"]
        click(center(s["reset"]))
        s=wait(lambda s:s["dialog"],"new attempt confirmation")
        click(s["confirm"])
        wait(lambda s:s["work"] and s["attempt"]!=old and not s["uses"] and s["best"]==1,"new attempt")
        report=dict(os=platform.platform(),head=head,tested_commit=os.environ.get("GITHUB_SHA"),run=os.environ.get("GITHUB_RUN_ID"),
                    run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),artifact={f.name:digest(f) for f in (original,pck)},
                    displays=displays,actions=trace,assertions=assertions,puzzle=s["id"],result="passed",
                    screenshots={p.name:dict(bytes=p.stat().st_size,sha256=digest(p)) for p in output.glob("*.png")})
        (output/"kamp-b-ui-evidence.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(15)


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
