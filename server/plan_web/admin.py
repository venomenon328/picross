"""Read-only migration plans, conditional initialization and verified inbox closure."""
import hashlib
from pathlib import Path
import tempfile
from uuid import uuid4

from tools.plan_web import model
from .contracts import (FORMATS, RES, INBOX, SHA, ID, PUZZLE, Fault, check, decode,
                        operation, reason, token, utc)
from .provider import BRANCH


def official(provider, tree):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        path = root / model.IDEAS
        path.parent.mkdir(parents=True)
        path.write_bytes(provider.bytes(tree[model.IDEAS]))
        category_data = decode(provider.bytes(tree["content/categories.json"]))
        return model.read_candidates(root, {row["id"] for row in category_data["categories"]})


def verify_closure(provider, snapshot, identifier, status, result):
    if status == "rejected":
        return
    if status == "duplicate" and result["kind"] == "inbox":
        seen = {identifier}
        ref = result["id"]
        while True:
            check(ref not in seen and ref in snapshot.docs[INBOX]["entries"])
            seen.add(ref)
            entry = snapshot.docs[INBOX]["entries"][ref]
            if entry["status"] != "duplicate" or entry["resolution"]["kind"] != "inbox":
                return
            ref = entry["resolution"]["id"]
    main = provider.head("main")
    commit = result["integration_commit"] if status == "accepted" else main
    check(provider.contains(commit, main))
    _, tree = provider.tree(commit)
    if status == "duplicate" and result["kind"] == "puzzle":
        ref = tree.get("content/puzzles/" + result["id"] + ".json", {})
        check(ref.get("mode") == "100644" and ref.get("type") == "blob")
        return
    candidates = official(provider, tree)
    if status == "accepted":
        key = result["candidate_id"]
        assessments = decode(provider.bytes(tree["tools/plan_web/candidates.json"]))
        chapters = model.chapter_data(decode(provider.bytes(tree[model.PLAN])))
        check(key in candidates and key in assessments)
        check(model.assessment(assessments[key], key, candidates[key]["basis"], chapters)["status"] != "stale")
    else:
        check(result["id"] in candidates)


def migration_plan(provider, main, puzzles, chapters):
    token(main, SHA)
    check(provider.contains(main, provider.head("main")))
    _, tree = provider.tree(main)
    binding = {"source_main": main}
    imports, issues = {}, {}
    for kind in ("puzzles", "candidates"):
        raw = provider.bytes(tree["tools/plan_web/" + kind + ".json"])
        binding[kind + "_sha256"] = hashlib.sha256(raw).hexdigest()
        rows = decode(raw)
        check(type(rows) is dict)
        for key, row in rows.items():
            value = row["preferred"]
            if value is None:
                continue
            try:
                token(key, PUZZLE if kind == "puzzles" else ID)
                token(value, ID)
                issue = "candidate_preferred" if kind == "candidates" else reason(puzzles, chapters, key, value)
            except ValueError:
                issue = "invalid_legacy_value"
            if issue:
                issues[kind + "/" + key] = {"value": value, "reason": issue}
            else:
                imports[key] = value
    return dict(binding=binding | {"imported_puzzles": len(imports)}, imports=imports, issues=issues)


def initialize(service, main, *, apply=False):
    runtime, provider = service.runtime, service.provider
    with runtime.report() as (report, puzzles, chapters), runtime.writer():
        plan = migration_plan(provider, main, puzzles, chapters)
        if not apply:
            return plan
        pending = runtime.pending()
        head = provider.head(optional=True)
        if head:
            snapshot = provider.read(head)
            if pending:
                service.recover(snapshot)
            root = snapshot
            while root.parents:
                check(len(root.parents) == 1)
                root = provider.read(root.parents[0])
            migration = snapshot.docs[RES]["migration"]
            check(root.docs[RES]["migration"] == migration and not root.docs[INBOX]["entries"])
            imported = root.docs[RES]["entries"]
            check(len(imported) == migration["imported_puzzles"])
            for key, entry in imported.items():
                payload = dict(kind="reservation", puzzle_id=key, chapter_id=entry["chapter_id"],
                               expected_revision=0, report=entry["report_context"])
                check(entry["revision"] == 1 and entry["chapter_id"] is not None
                      and entry["updated_at"] == migration["completed_at"]
                      and entry["last_operation"] == operation(entry["last_operation"]["id"], payload))
            # Compare original legacy values even if an eligibility changed later.
            legacy = dict(plan["imports"])
            legacy.update({k.split("/", 1)[1]: issue["value"] for k, issue in plan["issues"].items()
                           if k.startswith("puzzles/")})
            check(legacy == {k: entry["chapter_id"] for k, entry in imported.items()}
                  and not any(k.startswith("candidates/") for k in plan["issues"]))
            check(all(migration[k] == v for k, v in plan["binding"].items() if k != "imported_puzzles"))
            return {"head": head, "migration": migration}
        if pending:
            check(pending["kind"] == "initialization" and pending["source_main"] == main and pending["report"] == report)
            target = provider.read(pending["target_commit"])
            check(not target.parents and all(target.docs[RES]["migration"][key] == value
                                             for key, value in plan["binding"].items()))
        else:
            if plan["issues"]:
                raise ValueError("Ungeklärte Altvormerkungen: " + ", ".join(sorted(plan["issues"])))
            check(provider.head("main") == main)
            now = utc()
            entries = {}
            for key, chapter in plan["imports"].items():
                payload = dict(kind="reservation", puzzle_id=key, chapter_id=chapter, expected_revision=0, report=report)
                entries[key] = dict(chapter_id=chapter, revision=1, updated_at=now, report_context=report,
                                    last_operation=operation(str(uuid4()), payload))
            docs = {RES: dict(format=FORMATS[RES], migration=plan["binding"] | {"completed_at": now}, entries=entries),
                    INBOX: dict(format=FORMATS[INBOX], entries={})}
            target = provider.prepare_root(docs)
            runtime.write_marker(dict(kind="initialization", source_main=main, target_commit=target.head,
                                      report=report, started_at=now))
        try:
            provider.create_ref(target.head)
        except Fault:
            pass
        head = provider.head(optional=True)
        if head is None:
            raise Fault("write_unconfirmed", retryable=True)
        snapshot = provider.read(head)
        service.recover(snapshot)
        return {"head": head, "migration": snapshot.docs[RES]["migration"]}
