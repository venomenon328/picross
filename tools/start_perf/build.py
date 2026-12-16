"""Private measurement projects. Use the same debug presets and shell as build_web_player."""

from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import p1_preflight as tc
import build_web_player
from start_perf import recipe


def run(cmd, env, marker=None):
    result = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, timeout=600
    )
    output = result.stdout.decode("utf8", "replace")
    if (
        result.returncode
        or "ERROR:" in output
        or "SCRIPT ERROR" in output
        or (marker and marker not in output)
    ):
        raise RuntimeError(result.returncode, output[-2200:])
    return output


def prepare(folder, cache):
    folder.mkdir()
    editor = tc.EDITORS["Windows"]
    for asset in (editor, tc.TEMPLATES):
        tc.verify_sha256(cache / asset.name, asset.sha256)
    engine = tc.extract_editor(cache / editor.name, folder / "engine", "Windows")
    templates = tc.template_directory(folder, "Windows")
    tc.extract_windows_templates(cache / tc.TEMPLATES.name, templates)
    build_web_player.extract_web_templates(cache / tc.TEMPLATES.name, templates)
    run([engine, "--version"], environment(folder), tc.EXPECTED_VERSION)
    return engine


def environment(folder):
    env = tc.isolated_environment(folder.resolve(), "Windows")
    for key in ("APPDATA", "LOCALAPPDATA"):
        Path(env[key]).mkdir(parents=True, exist_ok=True)
    return env


def private_copy(game, size):
    def ignore(path, names):
        skip = {".godot", "build", "tests"}
        area = Path(path).relative_to(ROOT / "game").as_posix()
        if area == "data":
            skip.update(("content", "registry.json"))
        if area == "art":
            skip.update(("content", "catalog", "backgrounds"))
        return skip

    shutil.copytree(ROOT / "game", game, ignore=ignore)
    project = game / "project.godot"
    lines = project.read_text("utf8").splitlines()
    if sum(line.startswith("sync/api_base=") for line in lines) != 1:
        raise ValueError("Unexpected server configuration")
    project.write_text(
        "\n".join(
            f'sync/api_base="{recipe.SERVER}"\nsync/loopback_test=true'
            if line.startswith("sync/api_base=")
            else line
            for line in lines
        )
        + "\n",
        encoding="utf8",
        newline="\n",
    )
    recipe.generate(game, size)


def seed(engine, folder, size):
    game = folder / "game"
    args = [engine, "--headless", "--path", game]
    run([*args, "--import"], environment(folder.parent))
    missing = [
        p
        for p in (game / "art").rglob("*.png")
        if not p.with_suffix(".png.import").exists()
    ]
    if missing:
        raise ValueError(f"Incomplete import: {missing[0].name}")
    for state in ("fresh", "played"):
        env = environment(folder / state)
        result = run(
            [*args, "--script", HERE / "seed.gd", "--quit-after", "3"],
            dict(env, SP_COUNT=str(size), SP_STATE=state),
            f"SP_VALID {size}",
        )
        print(result[-160:], flush=True)


def snapshot(folder, state):
    return folder / state / "appdata" / "Godot" / "app_userdata" / "picross · P1" / "p1"


def inventory(root):
    return {
        f.relative_to(root).as_posix(): [f.stat().st_size, recipe.digest(f)]
        for f in sorted(root.rglob("*"))
        if f.is_file()
    }


def export(engine, folder, commit):
    from start_perf.instrument import instrument

    game = folder / "game"
    instrument(game)
    env = environment(folder.parent)
    args = [engine, "--headless", "--path", game]
    run([*args, "--import"], env)
    win = folder / "windows"
    win.mkdir(exist_ok=True)
    run([*args, "--export-debug", "P1 Windows x86_64", win / "picross.exe"], env)
    web = folder / "web"
    name = commit + "-study"
    release = web / "releases" / name
    release.mkdir(parents=True, exist_ok=True)
    run([*args, "--export-debug", "P1 Web", release / "index.html"], env)
    html = (
        (release / "index.html")
        .read_text("utf8")
        .replace("@@BUILD@@", name)
        .replace("@@SHORT@@", commit[:12])
    )
    html = build_web_player.i18n_web.embed(html, ROOT)
    (web / "prepare.html").write_text(
        '<!doctype html><link rel="icon" href="data:,"><title>Restore</title>',
        encoding="utf8",
    )
    (web / "index.html").write_text(html, encoding="utf8")
    (release / "index.html").unlink()
    shutil.copyfile(game / "web/storage.js", release / "storage.js")
    glue = release / "index.js"
    call = "FS.syncfs(true,function(err){"
    if glue.read_text("utf8").count(call) != 1:
        raise ValueError("IDBFS hydration anchor")
    glue.write_text(
        glue.read_text("utf8").replace(
            call,
            'performance.mark("hydrate");' + call + 'performance.mark("hydrated");',
        ),
        encoding="utf8",
    )
    print("exported", folder.name, flush=True)
