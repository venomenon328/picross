"""PE-EDIT2 current editor API/CLI. External migrations are separate commands."""
import argparse
import base64
from functools import cache
from html import escape
import json
from pathlib import Path
import tempfile

from . import editor_change as edit, catalog_io as io, operation_diagnostics as diagnostic
from . import editor_image_input, target_adapter, content_registry
from .authoring_package import require, relative
from .contract import exact_keys

REQUEST = 'picross-editor-request-v2'


def read(path, limit=edit.LIMIT):
    path = io.external(path)
    return io.json_bytes(io.read(path.parent, path.name, limit), limit)


def plan_file(root, request_path, output):
    root, request_path = io.external(root), io.external(request_path)
    output = diagnostic.report_target(output, [root, request_path])
    request = read(request_path, 256*1024)
    if isinstance(request, dict) and request.get("format") in (edit.RGB_REQUEST, edit.PALETTE_REQUEST):
        require(not request_path.is_relative_to(root), "Palette input must be outside checkout")
        with tempfile.TemporaryDirectory(prefix="pe-palette-") as work:
            value = edit.plan(root, request, work=Path(work))
        diagnostic.write_report(output, value)
        return {"status": "prepared", "output": str(output), "files": sorted(value["changes"]),
                "before": value["before"], "after": value["after"], "plan_hash": value["plan_hash"]}
    exact_keys(request, {'format', 'id', 'metadata', 'text', 'profile', 'reveal', 'background', 'imports'})
    require(request.pop('format') == REQUEST, 'Use picross-editor-request-v2 without provenance fields')
    imports = request.pop('imports')
    require(isinstance(imports, dict) and len(imports) <= 2, 'At most two image imports')
    used = {part['upload']: kind for kind in ('reveal', 'background')
            if (part := request[kind]) is not None and part.get('upload') is not None}
    require(set(imports) == set(used), 'Unrelated or missing image import')
    uploads = {}
    with tempfile.TemporaryDirectory(prefix='pe-edit2-plan-') as temporary:
        work = io.external(temporary)
        require(not work.is_relative_to(root), 'Private preparation must be outside checkout')
        for index, (key, name) in enumerate(imports.items()):
            relative(name)
            source = io.safe(request_path.parent, name)
            require(not source.is_relative_to(root), 'New imports must be outside content checkout')
            suffix = source.suffix
            require(suffix in ('.png', '.svg') and (used[key] != 'background' or suffix == '.png'), 'Unsupported image type')
            raw = io.read(request_path.parent, name, 32*1024*1024)
            checked = (editor_image_input.validate_background(raw) if used[key] == 'background'
                       else editor_image_input.validate_reveal(raw, suffix))
            require(checked['sha256'] == io.checksum(raw), 'Prepared import changed')
            uploads[key] = {'raw': raw, 'suffix': suffix[1:], 'checked': checked}
        value = edit.plan(root, request, uploads=uploads, work=work)
        diagnostic.write_report(output, value)
        return {'status': 'prepared', 'output': str(output), 'files': sorted(value['changes']), 'before': value['before'], 'after': value['after']}


@cache
def _references():
    from .palette_quality import quantized_oklab
    # Display vocabulary only. Never part of the assessment or saved palette.
    samples = {
        "Schwarz": "000000", "Anthrazit": "343638", "Dunkelgrau": "505050", "Grau": "808080",
        "Silbergrau": "bdbdbd", "Hellgrau": "dedede", "Weiß": "ffffff", "Cremeweiß": "fff4db",
        "Schokobraun": "542d1c", "Braun": "92522b", "Ocker": "c28930", "Sandbeige": "dfc49b",
        "Bordeauxrot": "761532", "Karminrot": "bf0030", "Rot": "ff0000", "Ziegelrot": "b64c37",
        "Korallenrot": "ff715f", "Lachsrosa": "fa9a89", "Pfirsich": "ffc39b", "Orange": "ff8700",
        "Goldgelb": "ffc000", "Gelb": "ffff00", "Hellgelb": "fff896", "Olivgrün": "808000",
        "Lindgrün": "b8ed77", "Gelbgrün": "92cc30", "Grün": "008000", "Leuchtgrün": "00ff00",
        "Waldgrün": "16532a", "Smaragdgrün": "008553", "Mintgrün": "94ebbc", "Petrol": "006267",
        "Türkis": "27c8bd", "Cyan": "00ffff", "Hellblau": "abe0ff", "Himmelblau": "58b7f1",
        "Stahlblau": "487da6", "Blaugrau": "747e95", "Dunkles Blaugrau": "434758",
        "Marineblau": "122f55", "Dunkelblau": "000080", "Blau": "0000ff", "Königsblau": "3855db",
        "Indigo": "480082", "Violett": "8b31c9", "Flieder": "c79be7", "Lavendel": "dfd7ff",
        "Aubergine": "592449", "Magenta": "ff00ff", "Pink": "f74493", "Rosa": "ffc0d9",
    }
    return [(name, quantized_oklab("#"+rgb)) for name, rgb in samples.items()]


def color_name(rgb):
    from .palette_quality import quantized_oklab
    q = quantized_oklab(rgb)
    return min(_references(), key=lambda item: sum((a-b)**2 for a, b in zip(q, item[1])))[0]


def _paper_view(view):
    data = view["definition"]
    report = view["assessment"]
    colors = {item["id"]: "#"+item["color"] for item in data["palette"]}
    used = {item["id"]: item["cells"] for item in report["used"]}
    parts = [f'<p>Revision {data["revision"]} · {view.get("mode", "mono" if len(colors) == 1 else "color")}</p>']
    symbols = {item["id"]: escape(item["symbol"]) for item in data["palette"]}
    for key, rgb in sorted(colors.items()):
        label = f"{key} ({symbols[key]}) · ≈ {color_name(rgb)} · {rgb} · {used.get(f'c{key}', 0)} Zellen"
        parts.append(f'<div><span title="{label}" style="background:{rgb}"></span> {label}</div>')
    parts.append(f'<p>0 · leer · {report["empty_cells"]} Zellen</p>')
    warnings = []
    for pair in report["negative_pairs"] + report["warning_pairs"]:
        warnings.append(f'<p>{pair["status"]} · {"/".join(pair["ids"])} · D {pair["D"]} · Abstand erhöhen</p>')
    left = max(map(len, data["rows"]))
    top = max(map(len, data["columns"]))
    parts.append(f'<svg width="{(left+data["width"])*18}" height="{(top+data["height"])*18}">')
    for y, row in enumerate(data["solution"], top):
        for x, key in enumerate(row, left):
            parts.append(f'<rect x="{x*18}" y="{y*18}" width="18" height="18" '
                         f'fill="{colors.get(key, "none")}" stroke="#34261544"/>')
    for vertical, lines in enumerate((data["rows"], data["columns"])):
        for line, clues in enumerate(lines):
            for n, clue in enumerate(clues, -len(clues)):
                x, y = (line, n) if vertical else (n, line)
                parts.append(f'<text x="{(left+x)*18+9}" y="{(top+y)*18+13}" text-anchor="middle" '
                             f'fill="{colors[clue["color"]]}">{clue["length"]}</text>')
    return "".join(parts) + "</svg>" + "".join(warnings)


def preview(root, value):
    """Render only an intact, current plan. No writes or external resources."""
    sides = edit.validate(value)
    require(value["action"] in ("palette", "palette-raster"), "Expected a palette plan")
    inputs = edit.Inputs(root)
    inputs.indices()
    for name, expected in value["reads"].items():
        require(io.checksum(inputs.read(name)) == expected, "Stale preview")
    edit.validate_targets(inputs.root, value, sides, inputs.raw)
    return palette_paper(value)


def palette_paper(value):
    """Render a validated PE plan or the two measured views of a PW preview."""
    paper = io.read(Path(__file__).resolve().parents[2], "game/book/paper.png", edit.FILE_LIMIT)
    texture = base64.b64encode(paper).decode("ascii")
    after = value["after"]
    message = "Spielstand und Hinweise bleiben erhalten."
    if after["save"] == "unregistered":
        source, target = (escape(value[k]["assessment"]["candidate"]["id"]) for k in ("before", "after"))
        message = f"{source} → {target}. Noch nicht registriert. Kein Spielstand betroffen. Neue Sichtung und Wahl erforderlich."
    if after["save"] == "restart":
        assignments = " · ".join(f'{a["from"]} → {", ".join(map(str, a["to"])) or "unbenutzt"}'
                                 for a in after["assignments"])
        message = ("Neue Hinweise und Bewertung. Ältere Spielstände dieses Rätsels starten beim nächsten Laden "
                   "neu. Fortschritt, Verlauf und Ansicht gehen verloren. Andere Rätsel bleiben erhalten. "
                   f"Zuordnung der Zellen (alt → neu) {assignments}.")
    cells = ", ".join(f"{y}/{x}" for y, x in after["affected_cells"])
    return (f'<!doctype html><meta charset="utf-8"><title>RGB · {escape(value["id"])}</title>'
            f'<style>body{{font:16px sans-serif;background:#fff8e9 url(data:image/png;base64,{texture})}}'
            'span{vertical-align:middle;border:1px solid #554b43;display:inline-block;width:24px;height:24px}svg{display:block;font:bold 11px sans-serif}'
            'main{display:flex;gap:32px}section{min-width:max-content}</style>'
            f'<h1>{escape(value["id"])} · Revision {after["definition"]["revision"]}</h1>'
            f'<p>Plan {value["plan_hash"]}</p><p>{len(after["affected_cells"])} betroffene Zellen. '
            f'{message} Sichtprüfung offen.</p>'
            f'<details><summary>Betroffene Zellen (Zeile/Spalte)</summary>{cells}</details>'
            f'<main><section><h2>Vorher</h2>{_paper_view(value["before"])}</section>'
            f'<section><h2>Nachher</h2>{_paper_view(after)}</section></main>')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('list', 'detail', 'plan', 'preview', 'apply', 'recover'):
        p = commands.add_parser(name); p.add_argument('--target-root', required=True, type=Path)
        if name == 'detail': p.add_argument('--id', required=True)
        if name == 'plan':
            p.add_argument('--request', required=True, type=Path); p.add_argument('--output', required=True, type=Path)
        if name in ('preview', 'apply'): p.add_argument('--plan', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'list': result = edit.listing(args.target_root)
        elif args.command == 'detail':
            result = edit.detail(args.target_root, args.id, include_record_hash=True); result.pop('_resources')
        elif args.command == 'plan': result = plan_file(args.target_root, args.request, args.output)
        elif args.command == 'preview':
            print(preview(args.target_root, read(args.plan)).encode("ascii", "xmlcharrefreplace").decode())
            return 0
        elif args.command == 'apply': result = edit.apply(args.target_root, read(args.plan))
        else: result = content_registry.recover(args.target_root)
        print(json.dumps(result, ensure_ascii=True)); return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}, ensure_ascii=True)); return 2


if __name__ == '__main__': raise SystemExit(main())
