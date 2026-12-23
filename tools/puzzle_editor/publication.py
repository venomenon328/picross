"""PE-PFLEGE-B: update the own stock and publish queued changes to main (#1115).

Publication creates exactly one commit whose only parent is the freshly read
main, through the GitHub Git Data API. Blob and tree hashes are computed
locally first and must match GitHub's results exactly (as in the direct
connector path of GIT_PUBLICATION). The PR is squash merged after the
package CI succeeded, bound to the current PR, base, head, test merge and plan.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from hashlib import sha256
import base64
import json
import os
import subprocess
import time

from tools import ci_plan
from tools.production_workspace import processes
from tools.puzzle_production import catalog_io as io, github_rest
from tools.puzzle_production.authoring_package import require
from . import stock as stocks

OPERATION = "picross-pe-publication-v1"
ISSUE = "https://github.com/venomenon328/picross/issues/1115"
CI_POLL_SECONDS = 20
CI_LIMIT_SECONDS = 90 * 60
GOOD = ("success", "neutral", "skipped")
MAX_ATTEMPTS = 3


_token = ContextVar("pe_publisher_token", default=None)


def select_token(auth):
    require(auth in ("gh", "env"), "Unbekannte Anmeldung.")
    if auth == "env":
        return github_rest.publisher_environment_token()
    env = {k: v for k, v in os.environ.items() if k.upper() not in (*github_rest.TOKEN_NAMES, "GH_DEBUG")}
    try:
        return processes.check_output(["gh", "auth", "token", "--hostname", "github.com"], env=env,
                                      stderr=subprocess.PIPE, timeout=15).decode("ascii").strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        raise github_rest.Failure("auth", "GitHub-CLI-Anmeldung nicht verfügbar. Einmalig „gh auth login“ ausführen.") from None


@contextmanager
def publisher_auth(auth):
    scope = _token.set(select_token(auth))
    try:
        yield
    finally:
        _token.reset(scope)


def api(path, method="GET", value=None):
    token = _token.get()
    require(token, "GitHub-Anmeldung fehlt.")
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "Cache-Control": "no-cache", "User-Agent": "picross-pe"}
    data = None
    if value is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(value).encode("utf-8")
    with github_rest.open_api(github_rest.API + "/" + path, headers, timeout=120, token=token,
                              method=method, data=data) as response:
        raw = response.read(8*1024*1024 + 1)
    require(len(raw) <= 8*1024*1024, "GitHub-Antwort zu groß.")
    return json.loads(raw) if raw.strip() else None


def update(stock, replay_entry, report, *, rebuild=False):
    """Bring the stock to the current main and replay all queued entries."""
    from . import info_queue
    info_queue.reconcile(stock)
    state = stock.check_own()
    report("main abrufen …")
    main = stock.fetch(stock.remote_main())
    rows = stock.entries()
    stock.expected(rows)  # Validate even unapplied receipts before resetting.
    if state["base"] != main or rebuild:
        report("Bestand auf den neuen main-Stand setzen …")
        stock.reset(main)
        state = stock.state()
    for index in range(state["applied"], len(rows)):
        row = rows[index]
        report("Änderung %d/%d erneut anwenden: %s" % (index + 1, len(rows), row["summary"]))
        try:
            if "seal" in row:
                info_queue.begin_replay(stock, rows, row)
            try:
                replay_entry(row["name"])
            finally:
                if "seal" in row and not info_queue.change.pending(stock.data):
                    info_queue.reconcile(stock)
        except stocks.Conflict as exc:
            raise stocks.Conflict(str(exc) + " · Änderung: " + row["summary"] + " · Eintrag " + row["name"]) from None
        if "seal" in row:
            require(stock.state()["applied"] == index + 1, info_queue.ERROR)
        else:
            stock.save_state(main, index + 1)
    return main


def operation_path(stock):
    return stock.base/"veroeffentlichung.json"


def load(stock):
    raw = io.read(stock.base, "veroeffentlichung.json", 1024*1024, missing=True)
    if raw is None:
        return None
    value = io.json_bytes(raw, 1024*1024)
    require(value.get("format") == OPERATION, "Ungültiger Veröffentlichungszustand.")
    return value


def save(stock, op):
    stocks.write_atomic(stock.base, "veroeffentlichung.json", stocks.dump(op))


def finish_record(stock, op):
    history = {k: op.get(k) for k in ("branch", "pr", "merge", "summaries", "finished")}
    stocks.write_atomic(stock.base, "letzte-veroeffentlichung.json", stocks.dump(history))
    operation_path(stock).unlink(missing_ok=True)


def last(stock):
    raw = io.read(stock.base, "letzte-veroeffentlichung.json", 1024*1024, missing=True)
    return io.json_bytes(raw, 1024*1024) if raw else None


def package_plan(summaries, stamp):
    plan = {"format": "development-ci-plan/v1", "issue": ISSUE, "package": "PE-Pflege " + stamp,
            "modules": [], "purpose": "Pflege aus dem PE: " + "; ".join(summaries),
            "omitted": "Inhaltspflege aus dem PE-Bestand. Writer, Logik- und Bildprüfungen liefen im PE; "
                       "jede Änderung wurde auf diesem main-Stand erneut angewendet und bytegleich bestätigt.",
            "test_changes": [], "core_change": None, "evidence": {"mode": "none", "purpose": None, "expires": None}}
    return (json.dumps(plan, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def plan_path(branch):
    return ci_plan.plan_path(github_rest.REPOSITORY, branch)


def local_tree(stock, main, branch, plan):
    """Tree of main plus the verified worktree changes and the CI plan, without touching the worktree index."""
    path = plan_path(branch)
    ci_plan.inventory(stock.git, main, addition=(path, plan))
    index = stock.base/".publish-index"
    index.unlink(missing_ok=True)
    env = {"GIT_INDEX_FILE": str(index)}
    try:
        stock.git("read-tree", main, cwd=stock.data, env=env)
        stock.git("add", "-A", "--", ".", *(":(exclude)" + p for p in stocks.TRANSIENT), cwd=stock.data, env=env, timeout=1800)
        blob = stock.text("hash-object", "-w", "--stdin", data=plan)
        stock.git("update-index", "--add", "--cacheinfo", "100644," + blob + "," + path, cwd=stock.data, env=env)
        tree = stock.text("write-tree", cwd=stock.data, env=env)
        raw = stock.git("diff-index", "--cached", "--no-renames", "-z", "--raw", main, cwd=stock.data, env=env)
    finally:
        index.unlink(missing_ok=True)
    rows = raw.split(b"\0")
    changes = []
    for meta, name in zip(rows[0:-1:2], rows[1::2], strict=True):
        _, mode, _, sha, status = meta.decode().split()
        changes.append({"path": name.decode("utf-8"), "mode": mode, "sha": sha, "status": status})
    return tree, changes


def check_changes(stock, changes, branch):
    selected = plan_path(branch)
    require([r["status"] for r in changes if r["path"] == selected] == ["A"], "Neuer CI-Plan fehlt.")
    expected = stock.expected()
    allowed = set(expected) | set(stocks.INDEXES) | {selected}
    for row in changes:
        path = row["path"]
        require(path in allowed, "Unerwartete Datei in der Veröffentlichung: " + path)
        require(path == selected or path.startswith(("content/", "game/data/", "game/art/")),
                "Pfad außerhalb des Pflegebereichs: " + path)
        require(row["status"] == "D" or row["mode"] == "100644", "Nicht unterstützter Dateimodus: " + path)
        if path in expected:
            require((expected[path] is None) == (row["status"] == "D"), "Löschung passt nicht zur Pflegeliste: " + path)
    require(any(row["path"] != selected for row in changes), "Keine veröffentlichbare Änderung.")


def remote_commit(stock, op, main, tree, changes, message, report):
    sha = verified_commit(stock, main, tree, changes, message, report)
    op.update(step="ref", commit=sha)
    save(stock, op)


def verified_commit(stock, main, tree, changes, message, report):
    """Create blobs, tree and commit on GitHub and require exact hash equality."""
    main_commit = api("git/commits/" + main)
    require(main_commit["sha"] == main, "Main-Commit stimmt nicht.")
    entries = []
    for number, row in enumerate(changes, 1):
        if row["status"] == "D":
            entries.append({"path": row["path"], "mode": "100644", "type": "blob", "sha": None})
            continue
        report("Datei %d/%d hochladen: %s" % (number, len(changes), row["path"]))
        raw = stock.git("cat-file", "blob", row["sha"], timeout=300)
        created = api("git/blobs", "POST", {"content": base64.b64encode(raw).decode("ascii"), "encoding": "base64"})
        require(created.get("sha") == row["sha"], "GitHub-Blob weicht ab: " + row["path"])
        entries.append({"path": row["path"], "mode": "100644", "type": "blob", "sha": row["sha"]})
    report("Commit auf GitHub anlegen …")
    made = api("git/trees", "POST", {"base_tree": main_commit["tree"]["sha"], "tree": entries})
    require(made.get("sha") == tree, "GitHub-Baum weicht vom geprüften Baum ab.")
    commit = api("git/commits", "POST", {"message": message, "tree": tree, "parents": [main]})
    read = api("git/commits/" + commit["sha"])
    require(read["tree"]["sha"] == tree and [p["sha"] for p in read["parents"]] == [main] and read["message"] == message,
            "GitHub-Commit weicht ab.")
    return commit["sha"]


def ref_sha(branch):
    try:
        value = api("git/ref/heads/" + branch)
    except github_rest.Failure as exc:
        if exc.status == 404:
            return None
        raise
    return value["object"]["sha"]


def create_ref(stock, op):
    if ref_sha(op["branch"]) is None:
        try:
            api("git/refs", "POST", {"ref": "refs/heads/" + op["branch"], "sha": op["commit"]})
        except github_rest.Failure as exc:
            if exc.kind != "network" and exc.status not in (422,):
                raise
    require(ref_sha(op["branch"]) == op["commit"], "Branch auf GitHub nicht bestätigt.")
    op["step"] = "pr"
    save(stock, op)


def find_pr(op):
    rows = api("pulls?state=all&head=venomenon328:" + op["branch"] + "&per_page=10")
    rows = [r for r in rows if r["head"]["ref"] == op["branch"] and r["base"]["ref"] == "main"]
    require(len(rows) <= 1, "Mehrere PRs für den PE-Branch.")
    return rows[0] if rows else None


def pr_state(number, branch):
    """Read-only state of one own PR: open, merged, closed (unmerged) or None if unverified."""
    try:
        pr = api("pulls/" + str(number))
        own = (pr["number"] == number and pr["head"]["ref"] == branch and pr["base"]["ref"] == "main"
               and pr["base"]["repo"]["full_name"] == github_rest.REPOSITORY)
        if not own or type(pr["merged"]) is not bool or pr["state"] not in ("open", "closed"):
            return None
        return "merged" if pr["merged"] else pr["state"]
    except (ValueError, OSError, KeyError, TypeError):
        return None


def create_pr(stock, op):
    pr = find_pr(op)
    if pr is None:
        body = ("Pflege aus dem PE-Bestand (#1115).\n\n" + "\n".join("- " + s for s in op["summaries"]) +
                "\n\nJede Änderung wurde im PE geprüft und auf main `" + op["base"] + "` erneut angewendet.")
        try:
            pr = api("pulls", "POST", {"title": op["title"], "head": op["branch"], "base": "main", "body": body})
        except github_rest.Failure as exc:
            if exc.kind != "network":
                raise
            pr = find_pr(op)
            require(pr is not None, "PR nicht bestätigt.")
    require(pr["head"]["sha"] == op["commit"], "PR gehört zu einem anderen Stand.")
    op.update(step="ci", pr=pr["number"])
    save(stock, op)


def checks(sha):
    runs = api("commits/" + sha + "/check-runs?per_page=100")
    require(len(runs["check_runs"]) == runs["total_count"], "Prüfliste unvollständig.")
    return runs["check_runs"]


def journal_plan(stock, op):
    """Read the exact plan from the tree saved before publishing any ref."""
    path = plan_path(op["branch"])
    tree = op["tree"]
    require(stocks.SHA.fullmatch(tree) and stocks.SHA.fullmatch(op["base"]), "Ungültiger Journalstand.")
    entry = stock.git("--no-replace-objects", "ls-tree", "-z", tree, "--", path)
    require(entry.startswith(b"100644 blob ") and
            not stock.git("--no-replace-objects", "ls-tree", "-z", op["base"], "--", path),
            "Neuer Branchplan fehlt. Veröffentlichung angehalten. Altjournal nach PE §16 sichern "
            "und die Pflegeliste auf aktuellem main neu veröffentlichen.")
    head = api("git/commits/" + op["commit"])
    require(head["sha"] == op["commit"] and head["tree"]["sha"] == tree
            and [parent["sha"] for parent in head["parents"]] == [op["base"]],
            "Veröffentlichter Commit passt nicht zum Journal.")
    raw = stock.git("--no-replace-objects", "cat-file", "blob", tree + ":" + path)
    return f"Plan {path} / {sha256(raw).hexdigest()}"


def own_pr(op):
    pr = api("pulls/" + str(op["pr"]))
    require(pr["number"] == op["pr"] and pr["head"]["sha"] == op["commit"]
            and pr["head"]["ref"] == op["branch"] and pr["base"]["ref"] == "main"
            and all(pr[side]["repo"]["full_name"] == github_rest.REPOSITORY for side in ("base", "head")),
            "PR gehört zu einem anderen Stand.")
    require(pr["merged"] or pr["state"] == "open",
            "PR #%d ohne Merge geschlossen. Wurden die Änderungen auf anderem Weg in main übernommen, "
            "klärt „Übernahme auf main prüfen“ den lokalen Abschluss (PE §16)." % op["pr"])
    return pr


def latest_attempt(op):
    head = op["commit"]
    runs = api(f"actions/workflows/ci-modular.yml/runs?event=pull_request&head_sha={head}&per_page=1")
    if not runs["workflow_runs"]:
        return None
    run, = runs["workflow_runs"]
    require(run["path"] == ".github/workflows/ci-modular.yml" and run["event"] == "pull_request"
            and run["head_sha"] == head and run["head_branch"] == op["branch"]
            and all(run[key]["full_name"] == github_rest.REPOSITORY for key in ("repository", "head_repository"))
            and all(type(run[k]) is int and run[k] > 0 for k in ("id", "run_attempt")),
            "Fremder Package-CI-Lauf.")
    if run["status"] != "completed":
        return None
    require(run["conclusion"] == "success", f"CI fehlgeschlagen · PR #{op['pr']}")
    return run["id"], run["run_attempt"]


def verify_attempt(op, pr, attempt, checks, plan):
    run, number = attempt
    head, base, test_merge = op["commit"], pr["base"]["sha"], pr["merge_commit_sha"]
    require(stocks.SHA.fullmatch(base) and stocks.SHA.fullmatch(test_merge or ""), "Testmerge fehlt.")
    commit = api("git/commits/" + test_merge)
    require(commit["sha"] == test_merge and [p["sha"] for p in commit["parents"]] == [base, head],
            "Testmerge gehört zu einer anderen Basis oder einem anderen Head.")
    result = api(f"actions/runs/{run}/attempts/{number}/jobs?per_page=100")
    jobs = {j["name"]: j for j in result["jobs"]}
    require(len(jobs) == len(result["jobs"]) == result["total_count"]
            and all(j["run_id"] == run and j["run_attempt"] == number and j["head_sha"] == head
                    and j["status"] == "completed" for j in jobs.values()), "CI-Versuch unvollständig oder fremd.")
    # PE requests no modules. The core decides whether the one part needs a build.
    parts = jobs.keys() - {"docs", "ci-required", "review-attachment"}
    require(parts in ({"verify (source)"}, {"verify (player)"})
            and ("review-attachment" not in jobs or jobs["review-attachment"]["conclusion"] == "skipped"),
            "Unerwartete Package-CI-Auswahl.")
    for name in {"docs", "ci-required"} | parts:
        job = jobs.get(name)
        matching = [c for c in checks if c["name"] == name]
        require(job and job["conclusion"] == "success" and len(matching) == 1
                and matching[0]["id"] == job["id"] and matching[0]["conclusion"] == "success",
                "Aktueller Pflichtcheck fehlt oder ist fehlgeschlagen: " + name)
    checkout = f"PR {op['pr']} / {head} / {base} / {test_merge}"
    for name, prefix, expected in (("docs", "PR ", checkout), ("ci-required", "Plan ", plan)):
        steps = [s for s in jobs[name]["steps"] if s["name"].startswith(prefix)]
        require(len(steps) == 1 and steps[0]["name"] == expected
                and steps[0]["status"] == "completed" and steps[0]["conclusion"] == "success",
                "Package CI passt nicht zu PR, Basis, Head, Testmerge oder Branchplan. Frischer PR-Lauf nötig.")


def wait_ci(stock, op, report):
    started = time.monotonic()
    pr = own_pr(op)
    if pr["merged"]:
        return pr  # Lost merge response. Only finish the confirmed publication.
    plan = journal_plan(stock, op)
    while True:
        rows = checks(op["commit"])
        failed = [r["name"] for r in rows if r["status"] == "completed" and r["conclusion"] not in GOOD]
        require(not failed, "CI fehlgeschlagen: " + ", ".join(failed) + " · PR #" + str(op["pr"]))
        done = rows and all(r["status"] == "completed" for r in rows)
        required = [r for r in rows if r["name"] == "ci-required"]
        if done and pr["mergeable"] is False and required and all(r["conclusion"] == "success" for r in required):
            return None
        if done and pr["mergeable"] is True:
            attempt = latest_attempt(op)
            if attempt:
                verify_attempt(op, pr, attempt, rows, plan)
                report("Mergen …")
                require(latest_attempt(op) == attempt, "CI-Versuch gewechselt. Erneut veröffentlichen.")
                current = own_pr(op)
                require(current["merged"] or (current["mergeable"] is True
                        and current["merge_commit_sha"] == pr["merge_commit_sha"]
                        and current["base"]["sha"] == pr["base"]["sha"] == ref_sha("main")),
                        "PR-Basis oder Testmerge gewechselt. Frischen PR-Lauf prüfen und erneut veröffentlichen.")
                return current
        elapsed = time.monotonic() - started
        require(elapsed < CI_LIMIT_SECONDS, "CI läuft länger als 90 Minuten. Später erneut veröffentlichen.")
        report("Warten auf CI · PR #%d · %d min" % (op["pr"], elapsed // 60))
        time.sleep(CI_POLL_SECONDS)
        pr = own_pr(op)
        if pr["merged"]:
            return pr


def merge(stock, op, report):
    pr = wait_ci(stock, op, report)
    if pr is None:
        return False
    if not pr["merged"]:
        try:
            api("pulls/" + str(op["pr"]) + "/merge", "PUT",
                   {"sha": op["commit"], "merge_method": "squash", "commit_title": op["title"] + " (#" + str(op["pr"]) + ")"})
        except github_rest.Failure as exc:
            if exc.kind != "network":
                raise
        pr = own_pr(op)
    require(pr.get("merged") is True and pr["merge_commit_sha"], "Merge nicht bestätigt.")
    op.update(step="merged", merge=pr["merge_commit_sha"])
    save(stock, op)
    return True


def abandon(stock, op):
    """Close the own conflicting PR and remove the own branch before a fresh attempt."""
    if op.get("pr"):
        pr = own_pr(op)
        require(not pr["merged"] and pr["mergeable"] is False, "PR-Konflikt nicht mehr bestätigt.")
        api("pulls/" + str(op["pr"]), "PATCH", {"state": "closed"})
    if ref_sha(op["branch"]) == op.get("commit"):
        api("git/refs/heads/" + op["branch"], "DELETE")


def finish(stock, op, report):
    report("Bestand auf den integrierten main-Stand setzen …")
    stock.fetch(op["merge"])
    for path, digest in stock.expected().items():
        line = stock.text("ls-tree", op["merge"], "--", path)
        if digest is None:
            require(not line, "Integrierter Stand enthält gelöschte Datei: " + path)
        else:
            sha = stock.text("hash-object", "--", str(io.safe(stock.data, path)))
            require(line.split()[2] == sha, "Integrierter Stand weicht ab: " + path)
    stock.reset(stock.fetch(stock.remote_main()))
    stock.clear()
    if ref_sha(op["branch"]) == op["commit"]:
        try:
            api("git/refs/heads/" + op["branch"], "DELETE")
        except github_rest.Failure:
            pass  # Branch cleanup is cosmetic; the merge is confirmed.
    op["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    finish_record(stock, op)


def publish(stock, replay_entry, report, auth):
    with publisher_auth(auth):
        op = load(stock)
        require(not op or "integrated" not in op,
                "Lokaler Abschluss bereits bestätigt. Mit „Lokalen Abschluss fortsetzen“ beenden.")
        attempt = op["attempt"] if op else 1
        while True:
            if op is None:
                rows = stock.entries()
                require(rows, "Keine unveröffentlichten Änderungen.")
                main = update(stock, replay_entry, report)
                rows = stock.entries()
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                summaries = [row["summary"] for row in rows]
                branch = "pe/pflege-%s-v%d" % (stamp, attempt)
                plan = package_plan(summaries, stamp)
                tree, changes = local_tree(stock, main, branch, plan)
                check_changes(stock, changes, branch)
                title = "PE-Pflege: " + (summaries[0] if len(summaries) == 1 else str(len(summaries)) + " Änderungen")
                op = {"format": OPERATION, "step": "commit", "base": main, "tree": tree, "branch": branch,
                      "title": title[:120], "summaries": summaries, "entries": [r["name"] for r in rows],
                      "commit": None, "pr": None, "merge": None, "attempt": attempt}
                save(stock, op)
                remote_commit(stock, op, main, tree, changes, op["title"] + "\n\nPflege aus dem PE-Bestand (#1115).", report)
            require([r["name"] for r in stock.entries()] == op["entries"], "Pflegeliste seit Beginn der Veröffentlichung verändert.")
            if op["step"] == "commit":
                # A lost commit response leaves only an unreferenced object; start a fresh attempt.
                operation_path(stock).unlink(missing_ok=True)
                op = None
                continue
            if op["step"] in ("ref", "pr"):
                journal_plan(stock, op)
            if op["step"] == "ref":
                report("Branch anlegen …")
                create_ref(stock, op)
            if op["step"] == "pr":
                report("PR anlegen …")
                create_pr(stock, op)
            if op["step"] == "ci":
                if not merge(stock, op, report):
                    require(op["attempt"] < MAX_ATTEMPTS, "main ändert sich laufend. Später erneut veröffentlichen.")
                    report("main hat sich geändert. Neuer Versuch auf aktuellem Stand …")
                    abandon(stock, op)
                    attempt += 1
                    operation_path(stock).unlink(missing_ok=True)
                    op = None
                    continue
            if op["step"] == "merged":
                finish(stock, op, report)
                return {"status": "merged", "pr": op["pr"], "merge": op["merge"], "summaries": op["summaries"]}
