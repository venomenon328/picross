"""Read-only, on-demand comparison of editorial sources and bundled player bytes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from . import i18n_info, i18n_preview as preview
else:
    import i18n_info
    import i18n_preview as preview

model = preview.model


def audit(locale, forms, pack=None):
    root = preview.ROOT
    if locale == "en-GB":
        locale = "en"
    model._policy(locale, forms)
    if locale in (*preview.INSTALLED, *preview.extra_languages(root)) and set(forms) != {"one", "other"}:
        raise ValueError("Installed languages require one and other")
    sources = preview.sources.extract(root)
    target = model.decode((root / f"content/i18n/{locale}.json").read_bytes(), locale=locale, forms=forms)
    states, retired = model.evaluate(sources, target, locale=locale, forms=forms)
    flags = {flag: sorted(k for k, s in states.items() if s[flag])
             for flag in ("missing_source", "missing", "stale", "unchecked")}
    unmapped, collisions, mismatches = [], {}, []
    for key in states:
        scopes = [name for name, (area, _, suffix, _) in preview.PREVIEWS.items()
                  if key.startswith(area) and key.endswith(suffix)]
        if not scopes:
            unmapped.append(key)
        elif len(scopes) > 1:
            collisions[key] = scopes

    counts, titles = {}, {}
    files = set()
    german = preview.german_info(sources)
    info = dict(german=len(json.loads(german)["overrides"]), german_sha256=sha256(german).hexdigest())
    for scope in preview.PREVIEWS:
        data, report = preview._project(sources, target, locale, forms, scope)
        if scope == "titles":
            titles = report["titles"]
        counts[scope] = len(report["included"])
        path = root / f"game/data/i18n-{scope}-{locale}.json"
        if scope == "info":
            info["target_sha256"] = sha256(data).hexdigest()
            info["fallback"] = sorted(k for k in report["omitted"] if k.startswith("puzzle.") and k.endswith(".info")
                                      and not states[k]["missing_source"])
            if pack is not None:
                if locale not in (*preview.INSTALLED, *preview.extra_languages(root)):
                    raise ValueError("Player pack comparison requires an installed language")
                info["packed"] = i18n_info.verify(pack, i18n_info.project(root))
            continue
        files.add(path)
        if not path.is_file() or path.read_bytes() != data:
            mismatches.append(path.name)
    extra = sorted(path.name for path in (root / "game/data").glob(f"i18n-*-{locale}.json") if path not in files)
    images = {"de": [], locale: []}
    for key, title in titles.items():
        original = title["german"]
        if not original["matches"] or original["file"] != "verified":
            images["de"].append(key)
        if not title["ready"]:
            images[locale].append(key)
    complete = not (any(flags.values()) or unmapped or collisions or mismatches or extra or any(images.values()))
    return dict(locale=locale, sources=len(sources), targets=len(target), projected=counts, info=info,
                **flags, retired=retired, unmapped=unmapped, collisions=collisions, images=images,
                different=mismatches, unexpected=extra, complete=complete)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, help="compare generated info bytes in a Windows or web PCK")
    parser.add_argument("--locale", default="en")
    parser.add_argument("--forms", nargs="+", default=["one", "other"])
    try:
        result = audit(**vars(parser.parse_args()))
    except (ValueError, OSError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
