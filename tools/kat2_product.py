"""Bounded native KAT-2 evidence in disposable projects/profiles; all fixtures test_only."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
import json
from pathlib import Path
import shutil

import p1_preflight as toolchain
from product_fixtures import install_runtime_fixtures

LONG_MODES = ("layout", "pages", "information")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")


def fixture(project: Path, saves: Path, mode: str) -> dict:
    """Synthetic load only: no real catalog or solver/production runs and no real approvals."""
    registry_path = project / "data/registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    if mode == "empty":
        registry["entries"] = []
        registry["categories"] = []
    elif mode == "invalid":
        registry["entries"][0]["category_id"] = "missing-test-only-category"
    elif mode in ("layout", "pages"):
        registry['format'] = 'picross-runtime-registry-v4'
        source = json.loads((project / "data/fixtures/t01.json").read_text(encoding="utf-8"))
        old_save = json.loads((project / "tests/fixtures/runtime/t01.json").read_text(encoding="utf-8"))
        registry["entries"] = []
        for index in range(54):
            identifier, stem = f"pz-test-kat2-{index:03d}", f"kat2_{index:03d}"
            data = deepcopy(source)
            data.update(id=identifier, test_only=True)
            data["reveal"].update(definition_id=identifier, name=f"TEST ONLY Motiv {index}", image=f"res://art/{stem}.svg")
            write_json(project / f"data/{stem}.json", data)
            shutil.copyfile(project / "art/fixtures/t01.svg", project / f"art/{stem}.svg")
            registry["entries"].append(dict(id=identifier, key=stem, save_slot=stem, definition=f"data/{stem}.json",
                reveal=f"art/{stem}.svg", visible=True, difficulty=None,
                added_at=None if index % 5 == 0 else f"2024-01-{index % 28 + 1:02d}T00:00:00Z",
                category_id="gebaeude-bauwerke" if index < 48 else "voegel"))
            if index % 2 == 0:
                saved = deepcopy(old_save)
                cells = [n if n > 0 else -1 for row in data["solution"] for n in row]
                changes = [dict(index=i, before=-1, after=n) for i, n in enumerate(cells) if n > 0]
                saved.update(definition_id=identifier, definition_revision=data["revision"], cells=cells,
                             history=[changes], cursor=1, undo_used=False, completed=True)
                write_json(saves / f"{stem}.json", saved)
    elif mode != "regular":
        raise ValueError("Unknown KAT2 fixture mode")
    write_json(registry_path, registry)
    marker = dict(format="picross-kat2-fixture-v1", test_only=True, mode=mode,
                  entries=len(registry["entries"]), categories=len(registry["categories"]))
    write_json(project / "tests/kat2-fixture.json", marker)
    return marker


def run(root, workspace, output, engine, environment, run_phase, python_phase, host, imported_base, group):
    directory = output / "kat2"
    directory.mkdir()
    # Images for a named reviewer. Not part of the mandatory catalog evidence.
    review = output / "kat2-review"
    review.mkdir()
    import time
    from native_contract import CATALOG_GROUPS, CATALOG_SPLITS
    from native_results import bind_files
    began = time.monotonic()
    base_inventory = bind_files(imported_base)
    import hashlib
    base_hash = hashlib.sha256(json.dumps(base_inventory,sort_keys=True).encode()).hexdigest()
    modes = CATALOG_GROUPS[group]
    copies = []
    def copy_base(project):
        start = time.monotonic()
        shutil.copytree(imported_base, project)
        if bind_files(project) != base_inventory:
            raise toolchain.PreflightError("Imported base copy differs")
        copies.append(dict(project=str(project), base_sha256=base_hash, seconds=time.monotonic()-start,
                           files=len(base_inventory), bytes=sum(r['bytes'] for r in base_inventory)))
    def run_mode(mode):
        # Separate search ranges: two starts at once must not pick one display.
        display = str(100 + 20 * modes.index(mode))
        project = workspace / ("kat2-" + mode) / "game"
        copy_base(project)
        saves = workspace / ("kat2-" + ("regular" if mode == "restart" else mode) + "-saves")
        saves.mkdir(exist_ok=mode == "restart")
        if mode == "adapter":
            from tools.puzzle_production.za1_fixtures import isolated_checkout
            from tests.puzzle_production import current_fixtures as current_fixture
            from tools.puzzle_production import content_registry, current_content as current, target_adapter
            checkout = project.parent
            isolated_checkout(checkout)
            categories_path = checkout / "content/categories.json"
            categories = json.loads(categories_path.read_text(encoding="utf-8"))
            categories["categories"].append(dict(id="test-only-kat2-extra", name="Zusätzliche Testkategorie mit einer besonders langen deutschen Bezeichnung für die datenbasierte Katalogdarstellung", order=50))
            write_json(categories_path,categories)
            content_registry.sync_runtime(checkout)
            package = current_fixture.make(workspace/"kat2-adapter-input",identifier="pz-test-direct-mono")
            value=json.loads((package/"manifest.json").read_bytes())
            value["entry"]["save_slot"]="kat2_adapter"
            value["entry"]["category_id"]=value["metadata"]["category_id"]="test-only-kat2-extra"
            current_fixture.approve(package,value)
            exported=workspace/"kat2-adapter-export"
            python_phase("kat2-adapter-export",lambda:target_adapter.export(package,exported))
            python_phase("kat2-adapter-register",lambda:content_registry.registration(exported,checkout,apply=True))
            # The legacy T-* geometry fixtures require an explicit historical
            # test catalog. This rejects any edited metadata or real content.
            from tests.puzzle_production.catalog_fixtures import pre_metadata
            pre_metadata(checkout, runtime_version=5)
            install_runtime_fixtures(root, project, append=True)
        else:
            fixture(project, saves, "regular" if mode in ("restart", "information", "kb", "kk", "ke", "at") else mode)
        if mode == 'at':
            from web_tests.fixtures import adapt
            from at_fixtures import install
            adapt(project)
            binding = install(project)
            write_json(directory/'at-fixture.json',binding)
        # Each mode has its own project, saves and user directory; only restart
        # deliberately continues the state of regular.
        env = toolchain.isolated_environment(workspace / ("kat2-" + ("regular" if mode == "restart" else mode) + "-user"), host)
        env.update({key: value for key, value in environment.items() if key not in env})
        env.update(P1_TEST_SAVE_ROOT=str(saves), KAT2_OUTPUT=str(directory), KAT2_REVIEW=str(review), KAT2_MODE=mode)
        if mode in ("layout", "pages", "adapter", "at"):
            run_phase("kat2-" + mode + "-import", [engine, "--headless", "--path", str(project), "--import"], phase_env=env)
        if host == "Linux":
            env["LIBGL_ALWAYS_SOFTWARE"] = "1"
        # Keep the executable probe reader explicit for the lifecycle binding.
        run_phase("kat2-" + mode, (["xvfb-run", "-n", display, "-a"] if host == "Linux" else []) +
                  [engine, "--path", str(project), "--rendering-driver", "opengl3", "--audio-driver", "Dummy",
                   "--script", "res://tests/kat2_probe.gd", "--", "--p1-capture"],
                  "KAT2_PROBE_OK", phase_env=env)
        report = json.loads((directory / (mode + ".json")).read_text(encoding="utf-8"))
        if report["failures"] or not report["checks"]:
            raise toolchain.PreflightError("KAT2 native assertions failed")
        from native_results import validate_catalog_cases
        validate_catalog_cases(report)
        if mode == "information":
            after_quit = {p.name: toolchain.sha256_file(p) for p in (saves / "error-quit").iterdir() if p.is_file()}
            if not report["quit_slot_hashes"] or after_quit != report["quit_slot_hashes"]:
                raise toolchain.PreflightError("Catalog information quit changed damaged or foreign slot bytes")
            report["after_quit_slot_hashes"] = after_quit
            report["regular_quit"] = "success; process exit 0 and all slot bytes unchanged"
            write_json(directory / (mode + ".json"), report)
        return report
    def run_track(track):
        return {mode: run_mode(mode) for mode in track}
    # Godot probes are bound to one main thread each. Two at a time use a runner's
    # four CPUs; the longest tracks start first.
    tracks = [("regular", "restart")] + [(mode,) for mode in modes if mode not in ("regular", "restart")]
    tracks = sorted((track for track in tracks if track[0] in modes), key=lambda track: track[0] not in LONG_MODES)
    done = {}
    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(run_track, track) for track in tracks]
        try:
            for future in as_completed(futures):
                done.update(future.result())
        except BaseException:
            workers.shutdown(cancel_futures=True)
            raise
    reports = [done[mode] for mode in modes]
    copies.sort(key=lambda row: modes.index(Path(row["project"]).parent.name.removeprefix("kat2-")))
    def verified_copies():
        if bind_files(imported_base) != base_inventory:
            raise toolchain.PreflightError("Immutable imported base changed")
        return dict(format="picross-native-import-copies-v1", base_sha256=base_hash, base_files=len(base_inventory),
                    base_bytes=sum(r['bytes'] for r in base_inventory), copies=copies,
                    base_unchanged=True, elapsed_seconds=time.monotonic()-began)
    reuse = python_phase("kat2-imported-base-copies", verified_copies)
    write_json(directory/"import-copies.json", reuse)
    summary = dict(format="picross-kat2-product-v1", test_only=True, reports=reports)
    if group in CATALOG_SPLITS:
        # A split summary names its half, so no reader can take it for the full catalog.
        summary["part"] = group
    write_json(directory / "summary.json", summary)
    return summary, sorted(directory.iterdir())
