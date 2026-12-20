"""PE-LOKALABSCHLUSS-A: finish a publication locally that main integrated by another way (#1300).

A publication journal in phase `ci` can point to an own PR that was closed without
merge while a replacement PR brought the same changes into main. This module
proves that main holds the final bytes of every own path of the whole queue and
the matching shared index rows, then finishes the journal locally after a
separate confirmation that is bound to the shown preview.

GitHub stays read-only on this path: only GET requests, no push, PR, merge,
close or branch deletion. The comparison itself only fetches Git objects into
the stock's object store; it never changes the worktree, queue or journal.
"""
from datetime import datetime, timezone
from hashlib import sha1
import hmac
import os
from pathlib import Path
import re
import stat
import tempfile
import uuid

from tools.puzzle_production import catalog_io as io, categories, current_content, editor_change, github_rest
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import digest
from . import info_queue, publication, stock as stocks

FORMAT = "picross-pe-integrated-v1"
RECORD = re.compile(r"content/puzzles/(pz-[a-z0-9][a-z0-9-]{0,59})\.json")
BATCH = 64


def read(path):
    """The only GitHub access of this path: a GET through the publisher's authenticated reader."""
    return publication.api(path)


# --- Git objects --------------------------------------------------------------
def blob_sha(raw):
    return sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def local_blob(stock, path):
    raw = io.read(stock.data, path, 64*1024*1024, missing=True)
    return None if raw is None else blob_sha(raw)


def tree_blobs(stock, commit, paths):
    """Blob SHA per path in a commit or tree; None when absent. Non-regular entries fail."""
    result = dict.fromkeys(paths)
    ordered = sorted(paths)
    for start in range(0, len(ordered), BATCH):
        raw = stock.git("--no-replace-objects", "ls-tree", "-z", "--full-tree", commit, "--", *ordered[start:start+BATCH])
        for item in raw.split(b"\0"):
            if not item:
                continue
            meta, name = item.split(b"\t", 1)
            mode, kind, sha = meta.decode().split()
            name = name.decode("utf-8")
            if name in result:
                require(mode == "100644" and kind == "blob", "Nicht unterstützter Dateimodus auf main: " + name)
                result[name] = sha
    return result


def blob_json(stock, sha, limit):
    if sha is None:
        return None
    return io.json_bytes(stock.git("--no-replace-objects", "cat-file", "blob", sha, timeout=300), limit)


def head(stock):
    return stock.text("rev-parse", "--verify", "HEAD^{commit}", cwd=stock.data)


# --- Preconditions ------------------------------------------------------------
def journal(stock):
    """The current journal, its raw bytes and the bound queue. No change to either."""
    raw = io.read(stock.base, "veroeffentlichung.json", 1024*1024, missing=True)
    require(raw is not None, "Keine offene Veröffentlichung.")
    op = publication.load(stock)
    require(op["step"] == "ci" and type(op.get("pr")) is int and op["pr"] > 0,
            "Nur eine Veröffentlichung in Phase CI mit bestätigter PR-Nummer kann so geprüft werden.")
    for key in ("base", "tree", "commit"):
        require(isinstance(op.get(key), str) and stocks.SHA.fullmatch(op[key]), "Ungültiger Journalstand.")
    require(isinstance(op.get("branch"), str) and op["branch"].startswith("pe/pflege-"), "Ungültiger Journalstand.")
    return op, raw


def entry_files(stock, row):
    """Verify an entry and its stored import copies; return the entry."""
    entry = stock.entry(row["name"])
    if "seal" in row or "seal" in entry:
        require(row == info_queue.row(row["name"], entry), info_queue.ERROR)
        return entry
    require(row["summary"] == entry["summary"] and row["id"] == entry["request"]["id"], "Pflegeliste beschädigt: " + row["name"])
    for kind, item in entry["imports"].items():
        raw = io.read(stock.queue/row["name"], item["file"], 32*1024*1024, missing=True)
        require(raw is not None and io.checksum(raw) == item["sha256"], "Gespeicherter Import beschädigt: " + row["summary"])
    return entry


def local_state(stock, op):
    """Journal, queue, stock and worktree must be exactly the published state."""
    require(not editor_change.pending(stock.data), "Inhalts-Recovery offen. Zuerst Recovery abschließen.")
    require(io.read(stock.base, info_queue.INTENT, 4096, missing=True) is None, "Motivübernahme offen. Zuerst Bestand prüfen.")
    rows = stock.entries()
    state = stock.state()
    require(rows, "Leere Pflegeliste ist kein Nachweis.")
    require([r["name"] for r in rows] == op["entries"] and [r["summary"] for r in rows] == op["summaries"],
            "Pflegeliste passt nicht zur Veröffentlichung.")
    require(state["base"] == op["base"] and state["applied"] == len(rows),
            "PE-Bestand passt nicht zur Veröffentlichung.")
    entries = {row["name"]: entry_files(stock, row) for row in rows}
    stock.check_own()
    require(head(stock) == op["base"], "Arbeitsstand passt nicht zur Veröffentlichung.")
    return rows, state, entries


# --- What the queue changed ---------------------------------------------------
def scope(rows, entries):
    """Own paths with their final hash and owning entries, plus affected puzzle and category IDs."""
    final, owners, puzzles, cats = {}, {}, {}, {}
    def note(target, key, name):
        target.setdefault(key, [])
        if name not in target[key]:
            target[key].append(name)
    for row in rows:
        name, entry = row["name"], entries[row["name"]]
        for path, pair in entry["changes"].items():
            final[path] = pair["new"]
            note(owners, path, name)
            match = RECORD.fullmatch(path)
            if match:
                note(puzzles, match[1], name)
        request = entry.get("request")
        if entry.get("format") == info_queue.FORMAT:
            note(puzzles, entry["id"], name)
        elif request["id"] is not None:
            note(puzzles, request["id"], name)
            metadata = request.get("metadata") or {}
            if "category_id" in metadata:
                note(cats, metadata["category_id"], name)
        else:
            for item in request["metadata"]:
                if item["op"] == "set_metadata":
                    note(puzzles, item["id"], name)
                    if "category_id" in item:
                        note(cats, item["category_id"], name)
                else:
                    note(cats, item["id"], name)
                    if item.get("reassign_to"):
                        note(cats, item["reassign_to"], name)
    return final, owners, puzzles, cats


def indexes(stock, original, main):
    """Categories and runtime registry of the published tree and of main."""
    blobs = tree_blobs(stock, main, list(stocks.INDEXES))
    require(all(original[p] and blobs[p] for p in stocks.INDEXES), "Gemeinsamer Index fehlt.")
    def parse(cats, runtime):
        return ({e["id"]: e for e in cats["categories"]},
                {e["id"]: e for e in runtime["entries"]},
                {e["id"]: e for e in runtime["categories"]})
    mine = parse(blob_json(stock, original[categories.PATH], categories.MAX_BYTES),
                 blob_json(stock, original[current_content.RUNTIME], current_content.RUNTIME_LIMIT))
    theirs = parse(blob_json(stock, blobs[categories.PATH], categories.MAX_BYTES),
                   blob_json(stock, blobs[current_content.RUNTIME], current_content.RUNTIME_LIMIT))
    return mine, theirs


def compare(stock, original, main, rows, entries):
    """Reasons per entry name why main does not hold its final state. Empty lists mean integrated."""
    final, owners, puzzles, cats = scope(rows, entries)
    require(final, "Leere Pfadmenge ist kein Nachweis.")
    reasons = {row["name"]: [] for row in rows}
    def fail(names, text):
        for name in names:
            if text not in reasons[name]:
                reasons[name].append(text)
    on_main = tree_blobs(stock, main, list(final))
    for path, expected in final.items():
        # original_tree bound the published bytes to the checked local final state.
        if expected is None and on_main[path] is not None:
            fail(owners[path], "auf main noch vorhanden, lokal gelöscht: " + path)
        elif expected is not None and on_main[path] is None:
            fail(owners[path], "fehlt auf main: " + path)
        elif expected is not None and on_main[path] != original[path]:
            fail(owners[path], "andere Bytes auf main: " + path)
    (my_cats, my_rows, my_runtime_cats), (main_cats, main_rows, main_runtime_cats) = indexes(stock, original, main)
    # Puzzles whose category changed tie both categories to their entries.
    for key, names in puzzles.items():
        for row in (my_rows.get(key), main_rows.get(key)):
            if row:
                for name in names:
                    if name not in cats.setdefault(row["category_id"], []):
                        cats[row["category_id"]].append(name)
    for key, names in sorted(puzzles.items()):
        if my_rows.get(key) != main_rows.get(key):
            fail(names, "Registryeintrag weicht auf main ab: " + key)
    for key, names in sorted(cats.items()):
        if my_cats.get(key) != main_cats.get(key) or my_runtime_cats.get(key) != main_runtime_cats.get(key):
            fail(names, "Kategorie weicht auf main ab: " + key)
        if key not in my_cats:
            users = sorted(r["id"] for r in main_rows.values() if r["category_id"] == key)
            if users:
                fail(names, "gelöschte Kategorie auf main noch verwendet: " + key + " · " + ", ".join(users[:3]))
    return reasons


# --- Remote proof (read-only) -------------------------------------------------
def closed_pr(op):
    """Only the own, closed and unmerged PR of this exact journal qualifies."""
    pr = read("pulls/" + str(op["pr"]))
    require(pr.get("number") == op["pr"] and pr["head"]["sha"] == op["commit"]
            and pr["head"]["ref"] == op["branch"] and pr["base"]["ref"] == "main"
            and all((pr[side].get("repo") or {}).get("full_name") == github_rest.REPOSITORY for side in ("base", "head")),
            "PR gehört zu einem anderen Stand. Lokaler Abschluss gesperrt.")
    require(pr["state"] != "open" and pr.get("merged") is not True,
            "PR ist offen oder gemergt. Bitte normal „Veröffentlichung fortsetzen“.")
    require(pr["state"] == "closed" and pr.get("merged") is False and pr.get("merged_at") is None,
            "PR-Zustand unklar. Lokaler Abschluss gesperrt.")
    commit = read("git/commits/" + op["commit"])
    require(commit.get("sha") == op["commit"] and commit["tree"]["sha"] == op["tree"]
            and [p["sha"] for p in commit["parents"]] == [op["base"]],
            "Veröffentlichter Commit passt nicht zum Journal.")
    return pr


def original_tree(stock, op, final):
    """Bind every own path and both indexes to the published tree."""
    if not stock.has_commit(op["commit"]):
        try:
            stock.text("cat-file", "-t", op["tree"])
        except ValueError:
            stock.fetch(op["commit"])
    require(stock.text("cat-file", "-t", op["tree"]) == "tree", "Ursprünglicher Baum fehlt.")
    blobs = tree_blobs(stock, op["tree"], set(final) | set(stocks.INDEXES))
    for path, expected in final.items():
        require(blobs[path] == (None if expected is None else local_blob(stock, path)),
                "Ursprünglicher Commit passt nicht zum PE-Bestand: " + path)
    for path in stocks.INDEXES:
        require(blobs[path] is not None and blobs[path] == local_blob(stock, path),
                "Gemeinsamer Index weicht vom ursprünglichen Journalbaum ab: " + path)
    return blobs


# --- Preview and binding ------------------------------------------------------
def token(secret, binding):
    return hmac.digest(secret.encode(), editor_change.encoded(binding), "sha256").hex()


def check(stock, secret, report=lambda text: None):
    """Read-only proof. Returns the preview with its bound selection token."""
    op, raw = journal(stock)
    if "integrated" in op:
        return resume_preview(stock, secret, op, raw)
    checkout_locks(stock, op)
    report("Journal und Pflegeliste prüfen …")
    rows, state, entries = local_state(stock, op)
    final = scope(rows, entries)[0]
    report("PR lesen …")
    pr = closed_pr(op)
    original = original_tree(stock, op, final)
    report("main abrufen …")
    main = stock.fetch(stock.remote_main())
    report("Endstand mit main vergleichen …")
    reasons = compare(stock, original, main, rows, entries)
    affected = [dict(id=row["id"], summary=row["summary"], imports=bool(entries[row["name"]].get("imports")),
                     integrated=not reasons[row["name"]], reasons=reasons[row["name"]]) for row in rows]
    complete = all(item["integrated"] for item in affected)
    # The journal digest binds the tree and therefore both verified index blobs.
    binding = [FORMAT, io.checksum(raw), state, rows, [digest(entries[r["name"]]) for r in rows], main,
               [pr["number"], pr["state"], pr["merged"], pr["head"]["sha"], pr.get("closed_at")], affected]
    return dict(format=FORMAT, resume=False, complete=complete, pr=op["pr"], branch=op["branch"],
                commit=op["commit"], base=op["base"], main=main, closed_at=pr.get("closed_at"),
                entries=affected, imports=sum(item["imports"] for item in affected),
                selection=token(secret, binding) if complete else None)


def resume_preview(stock, secret, op, raw):
    mark = op["integrated"]
    affected = [dict(id=None, summary=s, imports=False, integrated=True, reasons=[]) for s in op["summaries"]]
    return dict(format=FORMAT, resume=True, complete=True, pr=op["pr"], branch=op["branch"], commit=op["commit"],
                base=op["base"], main=mark["main"], closed_at=mark.get("closed_at"), entries=affected, imports=0,
                selection=token(secret, [FORMAT, "resume", io.checksum(raw)]))


# --- Completion ---------------------------------------------------------------
def complete(stock, secret, selection, report=lambda text: None):
    """Re-check everything against the confirmed preview, then finish locally and idempotently."""
    require(isinstance(selection, str) and re.fullmatch(r"[0-9a-f]{64}", selection), "Bestätigung fehlt.")
    preview = check(stock, secret, report)
    require(preview["complete"] and preview["selection"] is not None
            and hmac.compare_digest(preview["selection"], selection),
            "Stand seit der Prüfung geändert. „Übernahme auf main prüfen“ erneut ausführen.")
    op = publication.load(stock)
    if not preview["resume"]:
        checkout_locks(stock, op)
        op["integrated"] = dict(main=preview["main"], pr=op["pr"], closed_at=preview["closed_at"],
                                entries=op["entries"], confirmed=now())
        publication.save(stock, op)  # From here a restart can only continue this exact completion.
    return finish(stock, op, report)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def between(stock, base, journal_tree, main, final):
    """Allow only the bound published state and the checked main checkout's bytes."""
    moved = stock.git("--no-replace-objects", "diff-tree", "-r", "-z", "--no-renames", "--name-only", base, main)
    paths = set(stock.changed_paths()) | {p.decode("utf-8") for p in moved.split(b"\0") if p} | set(final)
    paths |= set(stocks.INDEXES)
    old, new = tree_blobs(stock, base, list(paths)), tree_blobs(stock, main, list(paths))
    original = tree_blobs(stock, journal_tree, list(stocks.INDEXES))
    updates = {}
    for path in sorted(paths):
        local = local_blob(stock, path)
        if path in stocks.INDEXES:
            require(original[path] and new[path] and local in (original[path], new[path]),
                    "Fremde Änderung im PE-Bestand: " + path)
        elif local != new[path]:
            own = path in final and stocks.file_hash(stock.data, path) == final[path]
            require(own or (path not in final and local == old[path]), "Fremde Änderung im PE-Bestand: " + path)
        if local != new[path]:
            updates[path] = (local, new[path])
    return updates


def git_admin(stock):
    admin = io.external(Path(stock.text("rev-parse", "--absolute-git-dir", cwd=stock.data)))
    require(admin.parent == stock.db/"worktrees", "Ungültiger Git-Arbeitsstand des PE.")
    return admin


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024,
            "Fremde Git-Sperre im PE-Bestand: " + path.name)
    return info


def lock_identity(path):
    info = regular(path)
    require(info.st_ino != 0, "Git-Abschlussdatei hat keine belegbare Dateiidentität: " + path.name)
    return dict(device=format(info.st_dev, "x"), inode=format(info.st_ino, "x"), sha256=io.checksum(path.read_bytes()))


def checkout_locks(stock, op):
    """Only a hard link to this completion's prepared file proves a Git lock is ours."""
    admin = git_admin(stock)
    checkout = op.get("integrated", {}).get("checkout")
    anchors = {}
    if checkout is not None:
        require(isinstance(checkout, dict) and set(checkout) == {"id", "index", "HEAD"}
                and re.fullmatch(r"[0-9a-f]{32}", checkout["id"]), "Ungültiger Abschlusszustand.")
        anchors = {name: admin/("pe-integrated-" + checkout["id"] + "-" + name) for name in ("index", "HEAD")}
    for name in ("index", "HEAD"):
        lock = admin/(name + ".lock")
        anchor = anchors.get(name)
        if anchor is not None and os.path.lexists(anchor):
            require(lock_identity(anchor) == checkout[name], "Git-Abschlussdatei weicht ab: " + name)
        if os.path.lexists(lock):
            regular(lock)
            require(anchor is not None and os.path.lexists(anchor) and os.path.samefile(lock, anchor),
                    "Fremde oder nicht belegbare Git-Sperre im PE-Bestand: " + lock.name)
    return admin, anchors


def prepare_checkout(stock, op, admin):
    """Make a target index using Git without letting a child mutate the live worktree."""
    main = op["integrated"]["main"]
    key = uuid.uuid4().hex
    index = admin/("pe-integrated-" + key + "-index")
    target_head = admin/("pe-integrated-" + key + "-HEAD")
    try:
        # Git may outlive a terminated PE during this preparation, but it can
        # write only its isolated temporary index, never a live worktree lock.
        with tempfile.TemporaryDirectory(prefix="pe-integrated-index-", dir=stock.base) as folder:
            scratch = Path(folder)/"index"
            stock.git("-c", "core.splitIndex=false", "read-tree", main, cwd=stock.data,
                      env={"GIT_INDEX_FILE": str(scratch)})
            stocks.write_atomic(admin, index.name, scratch.read_bytes())
        stocks.write_atomic(admin, target_head.name, (main + "\n").encode("ascii"))
        op["integrated"]["checkout"] = dict(id=key, index=lock_identity(index), HEAD=lock_identity(target_head))
        publication.save(stock, op)
    except Exception:
        # A failed journal write could have committed the binding before its
        # error was reported. Preserve it in that case.
        saved = publication.load(stock) or {}
        if saved.get("integrated", {}).get("checkout", {}).get("id") != key:
            index.unlink(missing_ok=True)
            target_head.unlink(missing_ok=True)
        raise


def install_path(stock, path, before, sha, stage):
    target = io.safe(stock.data, path)
    if sha is None:
        require(local_blob(stock, path) in (before, sha), "Fremde Änderung im PE-Bestand: " + path)
        target.unlink(missing_ok=True)
    else:
        raw = stock.git("--no-replace-objects", "cat-file", "blob", sha, timeout=300)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Stage outside the worktree. A crash cannot leave partial or temporary
        # content bytes in the catalog or obscure the next transition check.
        with stage.open("wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        require(local_blob(stock, path) in (before, sha), "Fremde Änderung im PE-Bestand: " + path)
        os.replace(stage, target)


def bound_git_state(stock, op, admin):
    main = op["integrated"]["main"]
    commits = (op["base"], main)
    regular(admin/"HEAD")
    regular(admin/"index")
    require((admin/"HEAD").read_bytes() in tuple((commit + "\n").encode() for commit in commits),
            "Fremder Git-HEAD im PE-Bestand.")
    require(any(not stock.git("diff", "--cached", "--name-only", commit, cwd=stock.data)
                for commit in commits), "Fremder Git-Index im PE-Bestand.")


def checkout_main(stock, op, final):
    """Use Git's lock/rename protocol with journal-bound, prebuilt lock contents.

    Unlike a checkout subprocess, the live transition has no child writer that
    can outlive the PE's OS-owned instance lock. A hard interruption can leave
    both Git locks, but their identities and bytes are recoverable independently.
    """
    mark = op["integrated"]
    admin, anchors = checkout_locks(stock, op)
    if not anchors:
        prepare_checkout(stock, op, admin)
        admin, anchors = checkout_locks(stock, op)
    # A previous attempt can have committed either Git lock already. The
    # corresponding anchor remains until the entire checkout is verified.
    for name, anchor in anchors.items():
        require(os.path.lexists(anchor), "Git-Abschlussdatei fehlt: " + name)
    require(anchors["HEAD"].read_bytes() == (mark["main"] + "\n").encode("ascii") and
            not stock.git("diff", "--cached", "--name-only", mark["main"], cwd=stock.data,
                          env={"GIT_INDEX_FILE": str(anchors["index"]), "GIT_OPTIONAL_LOCKS": "0"}),
            "Git-Abschlussdateien passen nicht zum bestätigten main-Stand.")
    for name, anchor in anchors.items():
        lock = admin/(name + ".lock")
        if not os.path.lexists(lock):
            try:
                os.link(anchor, lock)
            except FileExistsError:
                raise ValueError("Fremde Git-Sperre im PE-Bestand: " + lock.name) from None
    checkout_locks(stock, op)
    bound_git_state(stock, op, admin)
    paths = between(stock, op["base"], op["tree"], mark["main"], final)
    # The stage name is unique to the confirmed journal. It never contains an
    # original, and may be incomplete after a crash during a write.
    stage = io.safe(admin, "pe-integrated-" + mark["checkout"]["id"] + "-payload")
    for path, (before, sha) in paths.items():
        install_path(stock, path, before, sha, stage)
    for name in ("index", "HEAD"):
        checkout_locks(stock, op)
        lock, target = admin/(name + ".lock"), admin/name
        if not os.path.samefile(lock, target):
            os.replace(lock, target)
    stage.unlink(missing_ok=True)


def finish_checkout(stock, op):
    """Retire only our proven locks and anchors, after the target is clean."""
    admin, anchors = checkout_locks(stock, op)
    for name, anchor in anchors.items():
        lock = admin/(name + ".lock")
        if os.path.lexists(lock):
            checkout_locks(stock, op)
            lock.unlink()
        anchor.unlink(missing_ok=True)
    if anchors:
        io.safe(admin, "pe-integrated-" + op["integrated"]["checkout"]["id"] + "-payload").unlink(missing_ok=True)


def finish(stock, op, report):
    mark = op["integrated"]
    main = mark["main"]
    require(stocks.SHA.fullmatch(main) and mark["entries"] == op["entries"], "Ungültiger Abschlusszustand.")
    admin, _ = checkout_locks(stock, op)
    bound_git_state(stock, op, admin)
    rows = stock.entries()
    if head(stock) != main or stock.changed_paths():
        report("Bestand auf den geprüften main-Stand setzen …")
        require([r["name"] for r in rows] == op["entries"], "Pflegeliste passt nicht zum bestätigten Abschluss.")
        entries = {row["name"]: entry_files(stock, row) for row in rows}
        final = scope(rows, entries)[0]
        stock.fetch(main)
        on_main = tree_blobs(stock, main, list(final))
        for path, expected in final.items():
            raw = None if on_main[path] is None else stock.git("--no-replace-objects", "cat-file", "blob", on_main[path], timeout=300)
            require((raw is None) == (expected is None) and (raw is None or io.checksum(raw) == expected),
                    "Geprüfter main-Stand passt nicht mehr: " + path)
        between(stock, op["base"], op["tree"], main, final)
        checkout_main(stock, op, final)
        require(head(stock) == main and not stock.changed_paths(), "PE-Bestand nach dem Umstellen nicht sauber.")
    for path, sha in tree_blobs(stock, main, stocks.INDEXES).items():
        require(sha is not None and local_blob(stock, path) == sha,
                "Gemeinsamer Index weicht vom bestätigten main-Stand ab: " + path)
    finish_checkout(stock, op)
    report("Pflegeliste abschließen …")
    stock.clear()
    stock.save_state(main, 0)
    history = {k: op.get(k) for k in ("branch", "pr", "summaries")}
    history.update(merge=None, finished=now(),
                   integrated=dict(main=main, pr=op["pr"], closed_at=mark.get("closed_at"), commit=op["commit"]))
    stocks.write_atomic(stock.base, "letzte-veroeffentlichung.json", stocks.dump(history))
    publication.operation_path(stock).unlink(missing_ok=True)
    return {"status": "integrated", "pr": op["pr"], "main": main, "summaries": op["summaries"]}
