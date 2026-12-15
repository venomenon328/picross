"""Run from tools/start_perf/run.py. Windows x64, visible Google Chrome."""

import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from start_perf import recipe, build, driver, web


def pairs():
    for rep in range(5):
        for size in recipe.SIZES[rep % 3 :] + recipe.SIZES[: rep % 3]:
            for platform in ["web", "windows"] if rep % 2 == 0 else ["windows", "web"]:
                for i in range(4):
                    state = ("played", "fresh")[(i + rep) % 2]
                    profile = ("guest", "account")[(i // 2 + rep) % 2]
                    modes = ["on"]
                    if (
                        size == 510
                        and state == "played"
                        and profile == ("account" if platform == "web" else "guest")
                    ):
                        modes = ["on", "off"] if rep % 2 == 0 else ["off", "on"]
                    for mode in modes:
                        yield rep, size, platform, state, profile, mode


def head():
    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=build.ROOT, text=True
        ).strip()

    if git("status", "--porcelain", "--", "game", "tools/start_perf"):
        raise ValueError("Commit game and measurement sources first")
    return git("rev-parse", "HEAD")


def manifest(folder, commit):
    data = {
        "source": commit,
        "tools": {
            k: v
            for k, v in build.inventory(build.HERE).items()
            if k.endswith((".py", ".gd"))
        },
        "version": "start-perf/v1",
        "seed": recipe.SEED,
        "size": int(folder.name),
        "mix": [recipe.mix(i) for i in range(30)],
        "categories": recipe.CATEGORIES,
        "name_lengths": [len(recipe.mix(i)["name"]) for i in range(30)],
        "shapes": recipe.SHAPES,
        "blocks": int(folder.name) // 30,
        "reveals": [384, 112, 140],
        "sharing": "one distinct RGBA set per id",
        "guest": "00000000-0000-4000-8000-000000000000",
        "sort": "category asc, ordinal asc",
        "server": recipe.SERVER,
        "account": recipe.ACCOUNT,
        "space": recipe.SPACE,
        "save": 3,
        "journal": 5,
        "registry": 9,
        "engine": build.tc.EXPECTED_VERSION,
    }
    for path in [
        "windows",
        "web",
        "game/data/content",
        "game/art/content",
        "game/art/catalog",
    ]:
        data[path] = {
            k: v
            for k, v in build.inventory(folder / path).items()
            if not k.endswith(".import")
        }
    data["registry_sha256"] = recipe.digest(folder / "game/data/registry.json")
    for state in ("fresh", "played"):
        data[state] = build.inventory(build.snapshot(folder, state))
    return data


def measure(base, results, commit):
    for rep, size, platform, state, profile, mode in pairs():
        if (results / "STOP").exists():
            raise InterruptedError("Stopped between pairs")
        folder = base / str(size)
        binding = results / f"{size}.json"
        data = json.loads(binding.read_bytes())
        if (
            data["source"] != commit
            or data["tools"]
            != {
                k: v
                for k, v in build.inventory(build.HERE).items()
                if k.endswith((".py", ".gd"))
            }
            or data[state] != build.inventory(build.snapshot(folder, state))
            or data[platform] != build.inventory(folder / platform)
        ):
            raise ValueError("Changed inputs")
        files = driver.selected(folder, state, profile == "account")
        group = f"{rep}-{platform}-{size}-{state}-{profile}-{mode}"
        print(datetime.now().isoformat(), group, flush=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            work = Path(tmp)
            with (
                web.browser(folder, work) if platform == "web" else nullcontext()
            ) as context:
                for cache in ("cold", "warm"):
                    case = f"{size}-{state}-{profile}-{cache}-{mode}"
                    row = dict(
                        case=case,
                        platform=platform,
                        rep=rep,
                        manifest=recipe.digest(binding),
                        source=commit,
                        utc=datetime.now(timezone.utc).isoformat(),
                    )
                    try:
                        if platform == "windows":
                            row.update(driver.native(folder, work / cache, case, files))
                        else:
                            row.update(web.navigation(*context, case, files))
                            if row["action"] == "aborted":
                                break
                    except Exception as exc:
                        row.update(action="aborted", reason=type(exc).__name__)
                        print(type(exc).__name__, str(exc)[:650], flush=True)
                        break
                    finally:
                        recipe.write(results / f"{group}-{cache}.json", row)
                        print(case, row.get("action"), row.get("start_ms"), flush=True)
        if work.exists():
            raise RuntimeError("Incomplete teardown")


def controls(engine, folder):
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        work = Path(tmp)
        env = build.environment(work)
        dest = build.snapshot(work.parent, work.name)
        shutil.copytree(build.snapshot(folder, "played"), dest)
        env["SP_CONTROL"] = dest.parent.as_posix()
        return build.run(
            [
                engine,
                "--headless",
                "--path",
                folder / "game",
                "--script",
                build.HERE / "control.gd",
                "--quit-after",
                "3",
            ],
            env,
            "SP_CONTROL_OK",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache",
        type=Path,
        required=True,
        help="Verified p1_preflight Windows editor and template archives",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New private folder outside checkout"
    )
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(build.ROOT):
        raise ValueError("Keep evidence outside Git")
    commit = head()
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        base = Path(tmp) / "study"
        engine = build.prepare(base, args.cache.resolve())
        for size in recipe.SIZES:
            folder = base / str(size)
            build.private_copy(folder / "game", size)
            build.seed(engine, folder, size)
            if size == 150:
                (output / "controls.txt").write_text(
                    controls(engine, folder), encoding="utf8"
                )
            build.export(engine, folder, commit)
            recipe.write(output / f"{size}.json", manifest(folder, commit))
        measure(base, output, commit)
    if Path(tmp).exists():
        raise RuntimeError("Incomplete teardown")


if __name__ == "__main__":
    main()
