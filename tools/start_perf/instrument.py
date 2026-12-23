"""Exact source anchors. No hook or alternate scene in the repository game."""

from pathlib import Path
import shutil
from start_perf.recipe import SERVER


def edit(root, name, before, after):
    path = root / name
    source = path.read_text("utf8")
    if source.count(before) != 1:
        raise ValueError(f"Stale study anchor {name}: {before}")
    path.write_text(source.replace(before, after), encoding="utf8", newline="\n")


def instrument(game):
    if (game / "project.godot").read_text("utf8").count(
        f'sync/api_base="{SERVER}"'
    ) != 1:
        raise ValueError("Isolated configuration required")
    shutil.copyfile(Path(__file__).with_name("probe.gd"), game / "probe.gd")
    edit(game, "project.godot", "[autoload]", '[autoload]\nStudy="*res://probe.gd"')

    def span(file, tag, first, last=None):
        path = game / file
        lines = path.read_text("utf8").splitlines()

        def anchor(value):
            (index,) = [i for i, line in enumerate(lines) if line.strip() == value]
            return index

        a, b = anchor(first), anchor(last or first)
        indent = lines[a][: len(lines[a]) - len(lines[a].lstrip())]
        lines.insert(b + 1, indent + "if Study.detail: Study.stop()")
        lines.insert(a, indent + f'if Study.detail: Study.start("{tag}")')
        path.write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n")

    ui, p, cat = "ui/main.gd", "model/account_profile.gd", "ui/catalog.gd"
    span(
        "model/windows_publisher.gd",
        "publisher",
        "var script := worker % [OS.get_process_id(), OS.get_user_data_dir().to_lower().sha256_text()]",
        'available = not child.is_empty() and _reply(START_MS) == "ready"',
    )
    span(p, "profile", "var success := _open_locked(generation, initialize)")
    span(p, "journal", "_state = _journal.read_image()")
    span(ui, "definitions", "var definitions: Array[Dictionary] = puzzle_definitions()")
    span(ui, "validate", "var error: String = validate_definition(data)")
    span(ui, "first", "var item: Session = Session.new(data)")
    span(
        ui,
        "slot",
        "var result: Dictionary = account_profile.load_slot(data) if account_profile else store.load_slot(data)",
    )
    span(p, "revision", "var protect := _preserve_old(key, definition)")
    span(
        p,
        "backup",
        'result = _store.load_slot(definition) if protect else {"status":"error","error":"Alte Rasterfassung nicht gesichert."}',
    )
    # Registry access: membership lookups, index rebuilds, ordered key lists
    # and every deep copy of all rows.
    edit(
        game,
        "model/save_store.gd",
        "\treturn not id.is_empty() and Registry.has_key(id)",
        '\tif Study.detail: Study.start("membership")\n\tvar member := not id.is_empty() and Registry.has_key(id)\n\tif Study.detail: Study.stop()\n\treturn member',
    )
    reg = "model/content_registry.gd"
    span(reg, "registryIndex", "var ids: Dictionary = {}", "indexed_generation = generation")
    span(reg, "registryKeys", "for item: Dictionary in _index():", "result.append(str(item.key))")
    edit(
        game,
        reg,
        'var result: Array[Dictionary] = []\n\tfor item: Dictionary in _load().get("entries", []):\n\t\tresult.append(item.duplicate(true))\n\treturn result',
        'if Study.detail: Study.start("registryEntries")\n\tvar result: Array[Dictionary] = []\n\tfor item: Dictionary in _load().get("entries", []):\n\t\tresult.append(item.duplicate(true))\n\tif Study.detail: Study.stop()\n\treturn result',
    )
    # Since #1262 the v5 archive preview builds a session with the same line.
    edit(
        game,
        p,
        'return slot.get("session")\n\tvar session := Session.new(definition)',
        'return slot.get("session")\n\tif Study.detail: Study.start("second")\n\tvar session := Session.new(definition)\n\tif Study.detail: Study.stop()',
    )
    span(p, "apply", "Store.apply(slot.data,session)")
    # Since #1237 one render filters, sorts and adds the page cards in one loop.
    span(
        cat,
        "filter",
        "var hits := matching_states(filters)",
        "filtered_ids.assign(hits.keys())",
    )
    edit(
        game,
        cat,
        "\tfiltered_ids.sort_custom(_before)\n\tif not selected_id in filtered_ids",
        '\tif Study.detail: Study.start("sort")\n\tfiltered_ids.sort_custom(_before)\n\tif Study.detail: Study.stop()\n\tif not selected_id in filtered_ids',
    )
    span(cat, "cards", "for id: String in _page_ids(): _add_card(id, hits[id] if hits.has(id) else _state(id))")
    span("ui/reveal.gd", "image", "artwork = load(path) as Texture2D")
    span("book/main.gd", "layout", "add_child(app)")
    span(
        "book/account_client.gd",
        "rebind",
        "app.rebind_profile(profile if profile != null else app.guest_profile,profile_changed)",
    )
    edit(
        game,
        p,
        "var next := _state.duplicate(true)\n\t# Capture",
        'if Study.detail: Study.start("stateCopy")\n\tvar next := _state.duplicate(true)\n\tif Study.detail: Study.stop()\n\t# Capture',
    )
    for file, line, mark in [
        ("book/main.gd", "var prior: Dictionary = context()\n\t# Resolve", "open"),
        (
            "book/account_client.gd",
            "changing = true\n\tshow_feedback(feedback)",
            "switch",
        ),
        ("book/information_routes.gd", 'book._begin("info-return")', "back"),
        (
            "ui/main.gd",
            "_clear_check_feedback()\n\tpending_edits[str(session.definition.id)] = true\n\t_present_commit(true)",
            "commit",
        ),
    ]:
        edit(game, file, "\n\t" + line, f'\n\tStudy.mark("{mark}")\n\t' + line)
    edit(
        game,
        "book/account_client.gd",
        "\tif profile:\n\t\tschedule.auth_paused",
        '\tStudy.mark("bound")\n\tif profile:\n\t\tschedule.auth_paused',
    )
    edit(
        game,
        "ui/board.gd",
        "if session.gesture.begin(session.player, view.hit(point), target):",
        'if session.gesture.begin(session.player, view.hit(point), target):\n\t\tStudy.mark("down")',
    )
    edit(
        game,
        "model/sync_transport.gd",
        "var http := HTTPRequest.new()",
        "Study.requests += 1\n\tvar http := HTTPRequest.new()",
    )
    edit(
        game,
        p,
        "if FileAccess.get_sha256(_journal.path) != _journal.digest:",
        'if Study.detail: Study.start("journalHash")\n\tvar mismatch := FileAccess.get_sha256(_journal.path) != _journal.digest\n\tif Study.detail: Study.stop()\n\tif mismatch:',
    )
    edit(
        game,
        "web/shell.html",
        "const canvas =",
        "window.sp = []; sp.push=function(r){window.firstSP ??= performance.now(); return Array.prototype.push.call(this,r)}; const canvas =",
    )
    for line, tag in [
        ("await withUserFsLock(async () => {", "locked"),
        ("const engine = new Engine($GODOT_CONFIG);", "dbOpen"),
        ("message.hidden = true;", "engineReady"),
    ]:
        edit(game, "web/shell.html", line, line + f' performance.mark("{tag}");')
