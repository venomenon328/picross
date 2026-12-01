"""One-time KAMP-B-T02 player probe for R01. The proxy drops a real service reply."""

import hashlib
import http.client
import json
import os
import platform
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


@contextmanager
def connection(service_port, trace):
    class Forward(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def forward(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            upstream = http.client.HTTPConnection("127.0.0.1", service_port, timeout=30)
            try:
                upstream.request(self.command, self.path, raw, dict(self.headers))
                response = upstream.getresponse()
                data = response.read()
                if self.path.endswith("/mutations"):
                    trace.append(hashlib.sha256(self.path.encode() + b"\n" + raw).hexdigest())
                    if len(trace) == 1:
                        self.close_connection = True
                        return
                self.send_response(response.status)
                for key in ("Content-Type", "Cache-Control", "X-Picross-Generation"):
                    if response.getheader(key):
                        self.send_header(key, response.getheader(key))
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            finally:
                upstream.close()

        do_GET = do_POST = forward

    with ThreadingHTTPServer(("127.0.0.1", 0), Forward) as proxy:
        thread = threading.Thread(target=proxy.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{proxy.server_port}"
        finally:
            proxy.shutdown()
            thread.join()


def run(project, client, work, cache, binding, editor=None):
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "tools"))
    import p1_preflight as tool
    from product_fixtures import copy_regression_game

    host = platform.system()
    if editor is None:
        asset = tool.EDITORS[host]
        archive = cache / asset.name
        if not archive.exists():
            urls = tool.official_asset_urls(tool.request_json(tool.RELEASE_API), (asset,))
            tool.download_asset(urls[asset.name], archive, asset.sha256, 600)
        tool.verify_sha256(archive, asset.sha256)
        editor = tool.extract_editor(archive, work / "b-editor", host)
    game = work / "b-game"
    copy_regression_game(ROOT, game)
    base = [str(editor), "--headless", "--path", str(game)]
    result = tool.run_command("import", base + ["--editor", "--import"], tool.isolated_environment(work/"b-import", host), 180)
    tool.require_success(result)
    client.register()
    path = "/v3/spaces/precampaign-v1/puzzles/T-01"
    trace, rows = [], []
    with connection(project.port, trace) as url:
        for stage, device in (("finish", "a"), ("resume", "b"), ("offline-a", "a"), ("offline-b", "b"), ("reconnect", "a")):
            env = tool.isolated_environment(work / ("b-profile-"+device), host)
            env.update(KAMP_STAGE=stage, KAMP_USER=client.name, KAMP_PASSWORD=client.password, KAMP_HOST=url)
            process = tool.run_command(stage, base + ["--script", str(HERE/"kamp_b_player.gd")], env, 100)
            if process["exit_code"] or "SCRIPT ERROR" in str(process["output"]):
                raise AssertionError(str(process["output"])[-5000:])
            tool.require_success(process, "KAMP_B_T02_OK "+stage)
            record = client.http("GET", path).body
            current = record["save"]
            assert current["performance"]["best_stars"] == 1
            if stage == "finish":
                assert current["completed"] and sorted(current["attempt"]["uses"].values()) == ["check","reveal"]
                original = current["attempt"]["id"]
            elif stage == "resume":
                assert current["attempt"]["id"] != original and not current["completed"] and current["attempt"]["uses"] == {}
            elif stage == "reconnect":
                conflicts = client.http("GET", path+"/conflicts").body["items"]
                assert len(conflicts) == 1 and current["attempt"]["help_count"] == 2
                candidate = client.http("GET",path+"/conflicts/"+conflicts[0]["candidate_id"]).body["save"]
                assert candidate["cells"] != current["cells"] and candidate["attempt"]["uses"] == current["attempt"]["uses"]
            rows.append(dict(stage=stage, device=device, revision=record["server_revision"], attempt=current["attempt"],
                             best_stars=current["performance"]["best_stars"], completed=current["completed"]))
    assert len(trace) >= 2 and trace[0] == trace[1]
    result = dict(binding=binding, stages=rows, repeated_request_sha256=trace[0], database=project.sql("SHOW server_version"))
    (work / "kamp-b-t02.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
