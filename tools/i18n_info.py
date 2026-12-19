"""Build the literal motif resources and compare the actual Godot pack."""
from hashlib import sha256
from pathlib import Path
import struct

if __package__:
    from . import i18n_preview as preview
else:
    import i18n_preview as preview

sources = preview.sources
model = preview.model
io = sources.catalog_io
PATHS = {locale: f"data/i18n-info-{locale}.json" for locale in ("de", *preview.INSTALLED)}
TARGET = "content/i18n/en.json"


def paths_for(locales):
    if not PATHS.keys() <= set(locales):
        raise ValueError("Incomplete motif info projection")
    for locale in set(locales) - PATHS.keys():
        model._policy(locale, ["one", "other"])
    return {locale: f"data/i18n-info-{locale}.json" for locale in locales}


def project(root):
    """Use only the stock and public target. UI translation coverage is independent."""
    source = "stock"
    try:
        cats = sources.categories
        catalog = cats.validate(io.json_bytes(io.read(root, cats.PATH, cats.MAX_BYTES), cats.MAX_BYTES))
        current = sources._names(root, catalog, strict=True)
        result = {"de": preview.german_info(current)}
        for locale in (*preview.INSTALLED, *preview.extra_languages(root)):
            policy = dict(locale=locale, forms=["one", "other"])
            source = f"content/i18n/{locale}.json"
            target = model.decode(io.read(root, source, model.LIMIT), **policy)
            result[locale], _ = preview._project(current, target, scope="info", **policy)
        return result
    except (sources.Aborted, KeyError, TypeError, ValueError, OSError) as exc:
        raise ValueError(f"Cannot build motif info from {source}: {exc}") from exc


def stage(game, pair):
    """Write only inside a disposable project, replacing any copied old pair."""
    if game.resolve() == (preview.ROOT / "game").resolve():
        raise ValueError("Motif info requires an isolated project")
    paths = paths_for(pair)
    if pair.keys() != PATHS.keys() | set(preview.extra_in_game(game)):
        raise ValueError("Incomplete motif info projection")
    for path in (game / "data").glob("i18n-info-*.json"):
        if path.name not in {Path(name).name for name in paths.values()}:
            raise ValueError(f"Unexpected motif info resource: {path.name}")
    for locale, name in paths.items():
        path = io.safe(game, name)
        if len(pair[locale]) > model.LIMIT:
            raise ValueError(f"{name} exceeds 16 MiB")
        if path.exists():
            path.unlink()
        with path.open("xb") as stream:
            stream.write(pair[locale])


def fixtures(game):
    # Synthetic test registries have no approved records or public translations.
    pair = {"de": preview.german_info([])}
    for locale in (*preview.INSTALLED, *preview.extra_in_game(game)):
        pair[locale] = preview._project([], [], locale, ["one", "other"], "info")[0]
    stage(game, pair)
    return pair


def _read(stream, size):
    raw = stream.read(size)
    if len(raw) != size:
        raise ValueError("Truncated Godot pack")
    return raw


def packed(pack, paths=PATHS):
    """Read only the bounded info entries of the pinned, unencrypted standalone PCK v4."""
    with pack.open("rb") as stream:
        magic, version, flags, base, directory = struct.unpack("<4sI12xIQQ", _read(stream, 40))
        if (magic, version, flags) != (b"GDPC", 4, 2) or not 40 <= base <= directory < pack.stat().st_size:
            raise ValueError("Unexpected Godot pack header")
        stream.seek(directory)
        count, = struct.unpack("<I", _read(stream, 4))
        result = {}
        for _ in range(count):
            length, = struct.unpack("<I", _read(stream, 4))
            if not 0 < length <= 4096:
                raise ValueError("Invalid Godot pack path length")
            name = _read(stream, length).rstrip(b"\0").decode()
            offset, size, mode = struct.unpack("<QQ16xI", _read(stream, 36))
            if not name.startswith("data/i18n-info-"):
                continue
            if (name not in paths.values() or name in result or mode or
                    size > model.LIMIT or base + offset + size > directory):
                raise ValueError(f"Unexpected or invalid packed motif resource: {name}")
            pos = stream.tell()
            stream.seek(base + offset)
            result[name] = _read(stream, size)
            stream.seek(pos)
    return result


def verify(pack, pair):
    paths = paths_for(pair)
    actual = packed(pack, paths)
    for locale, name in paths.items():
        if actual.get(name) != pair[locale]:
            raise ValueError(f"{pack.name}: missing or different {name}")
    return {name: dict(bytes=len(data), sha256=sha256(data).hexdigest()) for name, data in actual.items()}
