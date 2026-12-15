"""Validate START-PERF-A originals and emit per-cell observations and inclusive quartiles.

From a clean checkout on an interactive Windows x64 desktop with Google Chrome,
Pillow, Playwright and psutil, give the runner a directory with the two verified
p1_preflight Windows editor / export template ZIPs and a new private sibling
of the checkout. Use a short path. Allow disk space and several hours, keep the
desktop unlocked and avoid interacting with the player. Close other benchmarks.

    python tools/start_perf/run.py --cache ../cache --output ../study
    python tools/start_perf_report.py ../study MEASUREMENT_COMMIT --partial

The source argument is the full SHA recorded before starting the runner. Keep
the matching measurement scripts in the checkout. Putting a file named STOP in
the output directory interrupts the series between pairs. Temporary page and
profile copies are scoped to a pair, exports and engine to the series. Protect
the results directory and expire it and any copies within seven days.

The first run in each pair also measures switching after the cell edit. In an
unusable played Web guest catalog, try only the switch through Settings after
checking pending storage again. A switch_only row never supplies a start time.
Use .exc for additive attribution and .inc for inclusive time. Totals and
deltas are ms except byte fields and .n counts. 'start' is from the Windows
host or browser navigation clock. Browser marks are offsets on that clock.
All game intervals use Godot ticks. autoload is a Godot uptime offset, so
do not subtract it from a host interval. Delta pairs are detail on minus off.
Rejected traces and missing runs are never zero-filled. --partial permits output
for an incomplete series while keeping the exit status nonzero.
"""

import argparse
from collections import defaultdict
import json
from math import isfinite
from pathlib import Path
import re
from statistics import median, quantiles

from start_perf import recipe, run

FIRST = "pz-sp-000"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def number(value):
    require(
        type(value) in (float, int) and isfinite(value) and value >= 0,
        "Invalid measurement",
    )
    return value


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, f"Duplicate {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(
        path.read_bytes(), object_pairs_hook=unique, parse_constant=number
    )


def binding(data, source, size):
    require(re.fullmatch("[a-f0-9]{40}", source) and data["source"] == source, "Source")
    expected = dict(
        size=size,
        account=recipe.ACCOUNT,
        space=recipe.SPACE,
        server=recipe.SERVER,
        seed=recipe.SEED,
        save=3,
        journal=5,
        registry=9,
        version="start-perf/v1",
        mix=[recipe.mix(i) for i in range(30)],
        blocks=size // 30,
    )
    for k, v in expected.items():
        require(data[k] == v, k)
    for key, count in (
        ("game/data/content", size),
        ("game/art/content", size),
        ("game/art/catalog", size * 2),
        ("fresh", 4),
        ("played", size * 2 + 6),
    ):
        require(len(data[key]) == count, key)
    require(data["windows"] and data["web"] and data["tools"], "Builds")
    require(
        data["tools"]
        == {
            k: v
            for k, v in run.build.inventory(run.build.HERE).items()
            if k.endswith((".py", ".gd"))
        },
        "Measurement code",
    )
    for profile in ("guest-spaces/", f"/{recipe.ACCOUNT}/spaces/"):
        for state in ("fresh", "played"):
            files = [
                f for f in data[state] if profile + "v3/" + recipe.SPACE + "/" in f
            ]
            require(
                len(files) == (1 if state == "fresh" else size + 2), "Profile inventory"
            )


def profile(data, size, account, played):
    require(
        data["count"] == size
        and data["space"] == recipe.SPACE
        and data["account"] is account
        and data["errors"] == 0
        and data["loaded"] == (size * 4 // 5 if played else 0)
        and data["recent"] == (FIRST if played else ""),
        "Profile",
    )
    ids = data["visible"]
    require(ids == [f"pz-sp-{i // 10 * 30 + i % 10:03}" for i in range(24)], "Page")


def durations(marks, names):
    values = [number(marks[key]) for key in names.split()]
    require(values == sorted(values), f"Reversed {names}")
    return (values[-1] - values[0]) / 1000


def motion(result, data, marks, start, end):
    prep, move, seconds = map(number, data[:3])
    require(marks[start] <= prep <= move and seconds > 0, "Preparation")
    result[start + ".prepare"] = (move - marks[start]) / 1000
    result[start + ".motion"] = seconds * 1000
    result[start + ".release"] = number((marks[end] - move) / 1000 - seconds * 1000)


def timing(result, spans, stages, size, detail):
    require(isinstance(spans, dict) and bool(spans) == detail, "Detail")
    if not detail:
        return
    used = defaultdict(float)
    for key, (count, inclusive, exclusive) in spans.items():
        stage, tag = key.split("/")
        require(
            type(count) is int and count > 0 and number(exclusive) <= number(inclusive),
            key,
        )
        require(stage in {*stages, "outside"} and tag, stage)
        if stage == "outside":
            continue
        result[key + ".n"] = count
        result[key + ".inc"] = inclusive / 1000
        result[key + ".exc"] = exclusive / 1000
        used[stage] += exclusive / 1000
    for stage, total in stages.items():
        if stage in ("guest", "account", "switch"):
            for name in ("first", "second", "slot"):
                require(
                    result[stage + "/" + name + ".n"] == size, "Constructor/slot count"
                )
        result[stage + ".rest"] = number(total - used[stage])


def metrics(row, size, platform, state, who, cache, mode):
    result = {}
    account = who == "account"
    played = state == "played"
    audit = row["audit"]
    marks = row["marks"]
    require(audit["step"] == (6 if cache == "cold" else 2), "Input sequence")
    require(
        row["detail"] is (mode == "on")
        and audit["depth"] == 0
        and row["requests"] == 0,
        "Probe",
    )
    require(row["action"] in ("done", "switch_only"), "Input proof")
    stages = {}
    if row["action"] == "done":
        profile(audit["start"], size, account, played)
        result["start"] = number(row["start_ms"])
        require(result["start"] > 0, "Startup")
        if account:
            result["guest"] = durations(marks, "autoload startupSwitch")
            result["account"] = durations(marks, "startupSwitch startupBound catalog")
            stages["account"] = result["account"]
        else:
            result["guest"] = durations(marks, "autoload catalog")
        stages["guest"] = result["guest"]
        result["autoload"] = number(marks["autoload"]) / 1000
        result["catalogInput"] = durations(marks, "catalog open")
        result["grid"] = durations(marks, "open grid")
        stages["open"] = result["grid"]
        motion(result, audit["motion"], marks, "open", "grid")
        require(audit["motion"][3] == 3, "Animation")
        result["down"] = durations(marks, "grid down")
        result["edit"] = durations(marks, "down commit")
        result["save"] = durations(marks, "commit saved")
        before, after, length, value, old, new = audit["edit"]
        require(
            before == (3 if played else 0)
            and after == length == before + 1
            and value == 1
            and new > old,
            "Edit",
        )
    else:
        require(
            (platform, state, who, cache) == ("web", "played", "guest", "cold")
            and audit["start"]["errors"] == audit["recheck"]["errors"] == size
            and audit["recheck"]["pending"] == 0
            and audit["disabled"] is True,
            "Fallback",
        )
        stages["guest"] = durations(marks, "autoload catalog")
    if cache == "cold":
        profile(audit["target"], size, not account, played)
        durations(
            marks, ("saved" if row["action"] == "done" else "recheck") + " switch"
        )
        result["binding"] = durations(marks, "switch bound")
        result["settings"] = durations(marks, "switch bound settings")
        stages["switch"] = result["settings"]
        durations(marks, "settings back")
        result["return"] = durations(marks, "back returned")
        stages["back"] = result["return"]
        motion(result, audit["returnMotion"], marks, "back", "returned")
    timing(result, row["spans"], stages, size, row["detail"])
    for key, value in audit.items():
        if key.endswith("Bytes") and number(value) > 0:
            result[key] = value
    if platform == "web":
        require(row["visible"] == "visible" and row["webgl"] is True, "Visible WebGL")
        browser = unique(row["browser_marks"])
        for name, value in browser.items():
            result["browser." + name] = number(value)
        for key, first, last in (
            ("openDB", "locked", "dbOpen"),
            ("hydrateDB", "hydrate", "hydrated"),
            ("engine", "dbOpen", "engineReady"),
            ("afterEngine", "engineReady", "catalog"),
        ):
            result["browser." + key] = number(browser[last] - browser[first])
        for file in ("index.wasm", "index.pck"):
            [(_, begin, end, transferred)] = [
                r for r in row["resources"] if r[0] == file
            ]
            result[file + ".download"] = number(number(end) - number(begin))
            result[file + ".transferBytes"] = number(transferred)
        for key in ("js_heap", "final_js_heap", "wasm_bytes"):
            if row.get(key) is not None:
                result[key] = number(row[key])
    else:
        events = row["memory"]
        require(events[0][0] == row["start_ms"], "Host startup")
        for index, label in enumerate(("player", "publisher"), 1):
            if all(len(event) > index for event in events):
                result[label + ".firstBytes"] = number(events[0][index][0])
                result[label + ".lastBytes"] = number(events[-1][index][0])
                result[label + ".peakBytes"] = max(
                    number(ev[index][1]) for ev in events
                )
    return result


def observations(root, source):
    digests = {}
    for size in recipe.SIZES:
        path = root / f"{size}.json"
        binding(read(path), source, size)
        digests[size] = recipe.digest(path)
    require("SP_CONTROL_OK" in (root / "controls.txt").read_text("utf8"), "Controls")
    expected = set()
    cells = defaultdict(dict)
    gaps = {}
    for rep, size, platform, state, who, mode in run.pairs():
        for cache in ("cold", "warm"):
            case = f"{size}-{state}-{who}-{cache}-{mode}"
            name = f"{rep}-{platform}-{size}-{state}-{who}-{mode}-{cache}.json"
            path = root / name
            require(name not in expected, "Duplicate case")
            expected.add(name)
            if not path.exists():
                gaps[name] = "missing"
                continue
            row = read(path)
            require(
                row["case"] == case
                and row["platform"] == platform
                and row["rep"] == rep
                and type(row["rep"]) is int
                and row["source"] == source
                and row["manifest"] == digests[size],
                name,
            )
            if row["action"] != "done":
                gaps[name] = (
                    row.get("reason")
                    or row.get("audit", {}).get("error")
                    or row["action"]
                )
                require(row["action"] in ("failed", "aborted", "switch_only"), "Action")
                if row["action"] != "switch_only":
                    continue
            cell = platform + "-" + case
            values = metrics(row, size, platform, state, who, cache, mode)
            cells[cell][rep] = values
    for cell, runs in list(cells.items()):
        if cell.endswith("-off"):
            for rep, values in runs.items():
                other = cells.get(cell[:-3] + "on", {}).get(rep)
                if other is not None:
                    cells[cell[:-3] + "delta"][rep] = {
                        key: other[key] - values[key] for key in ("start", "grid")
                    }
    unexpected = (
        {p.name for p in root.glob("*.json")}
        - expected
        - {f"{size}.json" for size in recipe.SIZES}
    )
    require(not unexpected, "Unexpected measurement files")
    return cells, gaps


def describe(series):
    values = list(series.values())
    result = dict(
        values=series,
        n=len(values),
        median=median(values),
        min=min(values),
        max=max(values),
    )
    if len(values) > 1:
        q1, _, q3 = quantiles(values, method="inclusive")
        result.update(q1=q1, q3=q3, iqr=q3 - q1)
    return result


def summarize(cells):
    result = {}
    for cell, runs in cells.items():
        keys = sorted(set().union(*(row.keys() for row in runs.values())))
        result[cell] = {
            k: describe({rep: v[k] for rep, v in runs.items() if k in v}) for k in keys
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("source")
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    cells, gaps = observations(args.directory, args.source)
    result = dict(source=args.source, failures=gaps)
    if not gaps or args.partial:
        result["cells"] = summarize(cells)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(bool(gaps))


if __name__ == "__main__":
    raise SystemExit(main())
