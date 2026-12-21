"""Visible Chrome, fresh persistent profile per pair, actual product IndexedDB hydration."""

import base64
from contextlib import contextmanager
from start_perf import build
from web_tests.serve import serve

RESTORE = """async rows => {
 const db=await new Promise((ok,fail)=>{
   const req=indexedDB.open('/userfs',21);
   req.onupgradeneeded=()=>req.result.createObjectStore('FILE_DATA').createIndex('timestamp','timestamp');
   req.onerror=()=>fail(req.error);
   req.onsuccess=()=>ok(req.result);
 });
 try {
   await new Promise((ok,fail)=>{
     const tx=db.transaction('FILE_DATA','readwrite'), store=tx.objectStore('FILE_DATA');
     tx.oncomplete=ok;
     tx.onabort=()=>fail(tx.error);
     const root='/userfs/godot/app_userdata/picross · P1/p1/';
     store.delete(IDBKeyRange.bound(root,root+'\uffff'));
     const dirs=new Set(), timestamp=new Date(1700000000000);
     for(const [path,data] of Object.entries(rows)){
       let parent='/userfs';
       const parts=(root.slice(8)+path).split('/');
       for(const dir of parts.slice(0,-1)){
         parent+='/'+dir;
         if(!dirs.has(parent)) store.put({timestamp,mode:16895},parent);
         dirs.add(parent);
       }
       store.put({timestamp,mode:33206,contents:Uint8Array.from(atob(data),c=>c.charCodeAt(0))},root+path);
     }
   });
 } finally {db.close()}
}"""


@contextmanager
def browser(folder, work):
    from playwright.sync_api import sync_playwright

    server, url = serve(folder / "web")
    try:
        with sync_playwright() as pw:
            ctx = pw.chromium.launch_persistent_context(
                work / "chrome",
                channel="chrome",
                headless=False,
                viewport={"width": 1920, "height": 1080},
                env=build.environment(work),
            )
            try:
                yield ctx, url
            finally:
                ctx.close()
    finally:
        server.shutdown()
        server.server_close()


def navigation(ctx, url, case, files):
    page = ctx.pages[0]
    errors = []

    def log(msg):
        if msg.type == "error" or "WebGL" in msg.text:
            if msg.text[:240] not in errors and len(errors) < 15:
                errors.append(msg.text[:240])

    timing = {}
    page.goto(url + "prepare.html")
    page.on("console", log)
    page.evaluate(
        RESTORE, {name: base64.b64encode(data).decode() for name, data in files.items()}
    )
    page.goto(url + "?" + case, wait_until="commit")
    for index in range(24):
        try:
            page.wait_for_function(
                "window.sp?.length > 0", timeout=1800000 if not index else 600000
            )
        except Exception as exc:
            page.remove_listener("console", log)
            return dict(
                action="aborted",
                reason=f"Event {index} {type(exc).__name__}",
                engine_log=errors[:8],
                **timing,
            )
        row = page.evaluate("sp.shift()")
        if index == 0:
            timing = page.evaluate("""() => ({
                 start_ms:window.firstSP, browser:navigator.userAgent,dpr:devicePixelRatio,
                 browser_marks:performance.getEntriesByType('mark').map(e=>[e.name,e.startTime]),
                 webgl:!!document.getElementById("canvas").getContext('webgl2'),visible:document.visibilityState,
                 resources:performance.getEntriesByType('resource').map(e=>[e.name.split('/').pop(),e.startTime,e.responseEnd,e.transferSize]),
                 wasm_bytes:window.spWasm,js_heap:performance.memory?.usedJSHeapSize
            })""")
        if row["action"] in ("done", "failed", "switch_only"):
            page.remove_listener("console", log)
            timing["browser_version"] = (
                ctx.browser.version if ctx.browser else timing["browser"]
            )
            timing["final_js_heap"] = page.evaluate(
                "performance.memory?.usedJSHeapSize"
            )
            return dict(row, **timing, engine_log=errors[:8])
        if row["action"] in ("visible", "observe"):
            continue
        box = page.locator("canvas").bounding_box()
        x, y = box["x"] + row["x"], box["y"] + row["y"]
        if row["action"] == "scroll":
            page.mouse.move(x, y)
            page.mouse.wheel(0, 600)
        else:
            page.mouse.click(x, y)
    raise RuntimeError("Too many inputs")
