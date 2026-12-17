"""Inspect or resume one reviewed motif transfer. See docs/tools/MOTIF_INFO.md."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

from . import motif_info as desk
from .puzzle_production import catalog_io as io, editor_change as editor, puzzle_record as records
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import digest


def transfer(data):
    """Reject malformed envelopes and unpaired approvals before publishing any ID."""
    desk.fields(data, "format player internal")
    require(isinstance(data["internal"], list), "Expected internal entries")
    contexts = {row["id"]: row["context"] for row in data["internal"]}
    desk.verify(data, contexts)
    result = {}
    for public, private in zip(data["player"], data["internal"], strict=True):
        key = public["id"]
        records.path(key)
        info = dict(player=public, internal=private)
        records.validate_info(info, key)
        result[key] = info
    return result


def reviewed(event):
    if not event or event["status"] != "reviewed":
        return None
    player, internal = desk.package(event["context"], event["draft"])
    require(event["revision"] == player["revision"], "Invalid desk approval")
    return dict(player=player, internal=internal)


def inspect(root, key):
    inputs = editor.Inputs(root)
    _, cats, runtime = inputs.indices()
    record, _ = editor.selected(inputs, cats, runtime, key)
    for source in (record["definition"], record["reveal"]["asset"]):
        name = source["file"]
        require(editor.ref(name, inputs.read(name, source["bytes"])) == source, "Changed input: " + name)
    return inputs, record, records.context(record, cats)


def plan(inputs, record, info):
    key = record["id"]
    name = records.path(key)
    new = records.encode(dict(record, format=records.INFO_FORMAT, info=info))
    value = dict(format=editor.PLAN, action="info", id=key, entry=records.entry(record),
                 reads={k: io.checksum(v) for k, v in inputs.raw.items()},
                 changes={name: dict(old=editor.pack(inputs.raw[name]), new=editor.pack(new))},
                 before=record.get("info"), after=info, quality=None)
    value["plan_hash"] = digest(value)
    return value


@io.bounded
def process(root, db, keys=(), *, data=None, apply=False, corrections=None):
    """Use desk.session's IMMEDIATE transaction for the whole selection."""
    require(db.in_transaction, "Open a desk session")
    require(type(apply) is bool and (not apply or keys), "Select IDs explicitly for apply")
    require(not editor.pending(root), "Pending publication requires recovery")
    require(data is not None or not apply, "Transfer required")
    candidates = transfer(data) if data is not None else {}
    work = desk.Desk(db, root)
    keys = list(keys or (candidates if data is not None else sorted(work.stock.keys() | work.errors.keys()
                                                                 | work.history.keys())))
    require(len(keys) == len(set(keys)), "Duplicate selection")
    corrections = corrections or {}
    require(corrections.keys() <= set(keys), "Correction outside selection")
    if data is not None:
        require(keys and set(keys) <= candidates.keys(), "Empty or unknown selection")
        for key in keys:
            require(desk.encode(reviewed(work.latest(key))) == desk.encode(candidates[key]),
                    f"{key}: transfer differs from current desk review")
    rows = []
    for key in keys:
        row = dict(id=key, status="error", before=None, after=candidates.get(key), reason=None)
        rows.append(row)
        if editor.pending(root):
            row["reason"] = "Pending publication requires recovery"
            continue
        try:
            inputs, record, context = inspect(root, key)
            before = row["before"] = record.get("info")
            event = work.latest(key)
            after = row["after"] = reviewed(event)
            if data is not None:
                require(after == candidates[key], "Desk review changed")
            if after and after["internal"]["context"] != context:
                row.update(status="recheck", reason="Desk context changed")
            elif before and before == after:
                row.update(status="integrated", reason="Identical approval")
            elif data is None:
                if before and before["internal"]["context"] != context:
                    row.update(status="recheck", reason="Registered context changed")
                elif event and event["draft"] and not after:
                    row.update(status="recheck", reason=work.status(key))
                elif before and after:
                    row.update(status="different", reason="Explicit correction required")
                else:
                    row["status"] = "integrated" if before else "reviewed" if after else "missing"
            else:
                value = plan(inputs, record, after)
                if before:
                    binding = (before["player"]["revision"], after["player"]["revision"])
                    if corrections.get(key) != binding:
                        row.update(status="different", reason="Explicit old and new revisions required")
                        continue
                else:
                    require(key not in corrections, "Expected previous approval missing")
                if apply:
                    editor._apply(root, value)
                    row.update(status="integrated", reason="Written and read back")
                else:
                    editor.validate_targets(root, value, editor.validate(value), inputs.raw)
                    row.update(status="ready", reason="Current desk approval")
        except desk.ERRORS as error:
            row.update(status="error", reason=str(error))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--root", type=Path, default=desk.ROOT)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("status", "preview", "apply"):
        command = commands.add_parser(action)
        if action != "status":
            command.add_argument("file", type=Path)
            command.add_argument("--correct", nargs=3, metavar=("ID", "OLD", "NEW"), action="append")
        command.add_argument("ids", nargs="+" if action == "apply" else "*")
    args = parser.parse_args()
    try:
        corrections = {}
        for key, old, new in getattr(args, "correct", None) or []:
            require(key not in corrections, "Duplicate correction")
            corrections[key] = (old, new)
        root = io.external(args.root)
        require(not args.database.resolve().is_relative_to(root), "Keep desk outside content")
        data = None
        if args.action != "status":
            require(args.database.is_file(), "Missing desk")
            with args.file.open("rb") as stream:
                data = io.json_bytes(stream.read(editor.LIMIT + 1), editor.LIMIT)
            require(data is not None, "Transfer required")
        with desk.session(args.database) as db:
            rows = process(root, db, args.ids, data=data, apply=args.action == "apply", corrections=corrections)
        sys.stdout.buffer.write((json.dumps(rows, indent=2, ensure_ascii=False) + "\n").encode())
        return int(any(r["status"] in ("error", "recheck", "different") for r in rows))
    except desk.ERRORS + (sqlite3.Error,) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
