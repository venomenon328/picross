#!/usr/bin/env python3
"""Offline setup checks, adapted from dev-rules@a662d3c2c1ba004de5bb65fbd16f8091c4abcce4.

Checks simple inline file links outside fenced/inline code, including fragments
into Markdown files (GitHub heading slugs with -N duplicates, HTML a id/name).
Reference links, external URLs and game behavior are not verified. Standard
library only.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlsplit

TEXT_SUFFIXES = {".md", ".py", ".yml", ".yaml", ".json", ".toml", ".txt"}
TEXT_NAMES = {"VERSION", ".gitignore", ".gitattributes"}
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}
# Per-puzzle documents/proofs are checked once in production, not on every CI run.
SKIP_CONTENT = {"content/authoring", "content/packages", "game/data/content", "game/art/content"}
# Byte-bound upstream notices retain their original whitespace/line endings.
ORIGINAL_NOTICES = {"game/art/drawing/balsamiq-sans/OFL.txt":
                    "0e82859672e549fd39554e2bfa97b5511e81f4f89394f2e696666d36b5d52144",
                    "game/art/drawing/patrick-hand/OFL.txt":
                    "377f4f9c19e935228552478eb68cc2ed82910988a60ba60e2ac73b09f32d02d1",
                    "game/art/drawing/dancing-script/OFL.txt":
                    "6f090277c00af96651ce6dbcc38ff1591047a3bffef486e80b6a32e8276a8201",
                    "game/art/drawing/delight-coffee/More Info.txt":
                    "b6a4bf8aa33a02a4f1cbbf5335db113bfad3e3171e9d733c2c1a4356b48a3da0",
                    "game/art/drawing/pangolin/OFL.txt":
                    "414e35e9875605ea0dfe549a6bdad6d1f1f3d5427c97af2060213adb6709484c"}
REQUIRED = (
    "README.md", "AGENTS.md", "docs/PROJECT_PROFILE.md",
    "docs/project/DEV_RULES_ADOPTION.md", "docs/project/CHATGPT_PROJECT_INSTRUCTIONS.md",
    "docs/dev-rules/WORKFLOW.md", "docs/dev-rules/MODEL_SELECTION.md",
    "docs/dev-rules/VERSION",
    "docs/dev-rules/CHANGELOG.md", ".github/workflows/ci-chromium.yml",
    "tools/check_docs.py", "tools/test_check_docs.py",
)
# Mandatory development reading (AGENTS.md routes). Estimate: 4 chars/token
# for English text. Keep the entry small; raise a budget only deliberately (#1020).
ROUTE_BUDGETS = {
    "development entry": (("AGENTS.md", "docs/dev-rules/WORKFLOW.md", "docs/PROJECT_PROFILE.md"), 7000),
    "development implement/review": (("AGENTS.md", "docs/dev-rules/WORKFLOW.md", "docs/PROJECT_PROFILE.md",
                                      "docs/ci/CI_WORKFLOW_V2.md"), 11500),
}
# Mandatory production reading: entry, shared card, phase card and image norm (#1054).
# German text runs a little denser than 4 chars/token; the budgets compare like with like.
# Raised once by 100 for steps 2, 3 and 5 for the correction-order rule (#1054).
# Raised for step 2 (raster preview, detail rule) and step 3 (contact-sheet choice) (#1105).
# Raised by 100 for step 3 when PALETTE-D (#1408) and PW-RASTER-B (#1397) met on card 3.
_CARDS = ("AGENTS.md", "docs/production/cards/GEMEINSAM.md")
for _step, _norm, _budget in ((1, "REVEAL", 3500), (2, "MOTIF", 3600), (3, "RASTER", 4200),
                              (4, "BACKGROUND", 5800), (5, None, 2800)):
    ROUTE_BUDGETS[f"production step {_step}"] = (
        _CARDS + (f"docs/production/cards/SCHRITT_{_step}.md",)
        + ((f"docs/production/images/{_norm}.md",) if _norm else ()), _budget)
CHARS_PER_TOKEN = 4
VERSION_RE = re.compile(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-rc\.[1-9]\d*)?")
LINK_RE = re.compile(r"!?\[[^\]\n]*\]\(([^)\n]*)\)")


HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
HTML_ANCHOR_RE = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"", re.IGNORECASE)


def outside_fences(text: str) -> list[str]:
    """Lines that are not part of a fenced code block."""
    output: list[str] = []
    fence_char = ""
    fence_length = 0
    for line in text.splitlines():
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if marker:
            run, rest = marker.groups()
            if not fence_char:
                fence_char, fence_length = run[0], len(run)
                continue
            if run[0] == fence_char and len(run) >= fence_length and not rest.strip():
                fence_char = ""
                continue
        if not fence_char:
            output.append(line)
    return output


def prose_only(text: str) -> str:
    """Remove fenced code and simple inline code before inspecting file links."""
    return "\n".join(re.sub(r"`+[^`\n]*`+", "", line) for line in outside_fences(text))


def github_slug(heading: str) -> str:
    """GitHub's heading anchor: rendered text, lowercased, punctuation removed."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"<[^>]+>", "", text).replace("`", "").replace("*", "")
    text = re.sub(r"(?<!\w)_+|_+(?!\w)", "", text)
    text = re.sub(r"[^\w\- ]", "", text.strip().lower())
    return text.replace(" ", "-")


def anchors(text: str) -> set[str]:
    """All heading anchors (with GitHub's -1/-2 duplicate suffixes) and HTML ids."""
    found: set[str] = set()
    seen: dict[str, int] = {}
    for line in outside_fences(text):
        found.update(HTML_ANCHOR_RE.findall(line))
        match = HEADING_RE.match(line)
        if not match:
            continue
        slug = github_slug(match.group(1))
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        found.add(slug if count == 0 else f"{slug}-{count}")
    return found


def check_links(path: Path, text: str, root: Path,
                anchors_of: Callable[[Path], set[str] | None] | None = None) -> list[str]:
    """Check local link targets and Markdown anchors.

    ``anchors_of`` returns the anchor set of a Markdown file (or None to skip).
    """
    errors: list[str] = []
    label = path.relative_to(root).as_posix()
    for match in LINK_RE.finditer(prose_only(text)):
        raw = match.group(1).strip()
        if raw.startswith("<") and ">" in raw:
            raw = raw[1:raw.index(">")]
        else:
            raw = raw.split(maxsplit=1)[0] if raw else ""
        try:
            url = urlsplit(raw)
        except ValueError:
            errors.append(f"{label}: invalid link target {raw!r}")
            continue
        if url.scheme in {"https", "http", "mailto"}:
            continue
        if url.scheme or url.netloc or url.path.startswith("/"):
            errors.append(f"{label}: unsupported/non-relative local link {raw!r}")
            continue
        if not url.path:
            target = path
        else:
            target = (path.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(root):
                errors.append(f"{label}: link leaves repository: {raw}")
                continue
            if not target.exists():
                errors.append(f"{label}: missing link target: {raw}")
                continue
        if url.fragment and anchors_of and target.suffix == ".md":
            known = anchors_of(target)
            if known is not None and unquote(url.fragment).lower() not in known:
                errors.append(f"{label}: missing anchor: {raw}")
    return errors


def check_tree(root: Path) -> list[str]:
    """Return structural problems without network calls or file mutations."""
    root = root.resolve()
    if not root.is_dir():
        return [f"Not a directory: {root}"]
    errors: list[str] = []
    texts: dict[str, str] = {}
    markdown: list[tuple[Path, str]] = []
    for required in REQUIRED:
        if not (root / required).is_file():
            errors.append(f"Missing required file: {required}")
    for directory, dirs, names in os.walk(root, followlinks=False):
        base = Path(directory)
        kept: list[str] = []
        for name in sorted(dirs):
            child = base / name
            if name in SKIP_DIRS or child.relative_to(root).as_posix() in SKIP_CONTENT:
                continue
            if child.is_symlink():
                errors.append(f"Symlink directory not supported: {child.relative_to(root)}")
            else:
                kept.append(name)
        dirs[:] = kept
        for name in sorted(names):
            path = base / name
            label = path.relative_to(root).as_posix()
            if path.is_symlink():
                errors.append(f"Symlink file not supported: {label}")
                continue
            if path.suffix not in TEXT_SUFFIXES and name not in TEXT_NAMES:
                continue
            try:
                data = path.read_bytes()
                if label in ORIGINAL_NOTICES:
                    if hashlib.sha256(data).hexdigest() != ORIGINAL_NOTICES[label]:
                        errors.append(f"{label}: original notice bytes differ")
                    continue
                text = data.decode("utf-8")
            except (OSError, UnicodeError) as exc:
                errors.append(f"{label}: cannot read UTF-8 text: {exc}")
                continue
            texts[label] = text
            if data.startswith(b"\xef\xbb\xbf"):
                errors.append(f"{label}: UTF-8 BOM is not allowed")
            if b"\r" in data:
                errors.append(f"{label}: use LF line endings")
            if not text or not text.endswith("\n"):
                errors.append(f"{label}: non-empty text and final newline required")
            for number, line in enumerate(text.splitlines(), 1):
                if line.rstrip(" \t") != line:
                    errors.append(f"{label}:{number}: trailing whitespace")
            if path.suffix == ".md":
                markdown.append((path, text))
    cache: dict[Path, set[str] | None] = {}

    def anchors_of(target: Path) -> set[str] | None:
        if target not in cache:
            try:
                cache[target] = anchors(target.read_text(encoding="utf-8"))
            except (OSError, UnicodeError):
                cache[target] = None
        return cache[target]

    for path, text in markdown:
        errors.extend(check_links(path, text, root, anchors_of))
    errors.extend(check_route_budgets(texts))
    version = texts.get("docs/dev-rules/VERSION", "").strip()
    if not VERSION_RE.fullmatch(version):
        errors.append("docs/dev-rules/VERSION: expected MAJOR.MINOR.PATCH or MAJOR.MINOR.PATCH-rc.N")
    elif not re.search(r"^## " + re.escape(version) + r"(?:\s|$)",
                       texts.get("docs/dev-rules/CHANGELOG.md", ""), flags=re.MULTILINE):
        errors.append("docs/dev-rules/CHANGELOG.md: current version heading is missing")
    return errors


def route_costs(texts: dict[str, str]) -> dict[str, tuple[int, int]]:
    """Estimated tokens and budget per mandatory reading route."""
    return {name: (sum(len(texts.get(f, "")) for f in files) // CHARS_PER_TOKEN, budget)
            for name, (files, budget) in ROUTE_BUDGETS.items()}


def check_route_budgets(texts: dict[str, str]) -> list[str]:
    return [f"route budget exceeded: {name} ~{cost} tokens > {budget}"
            for name, (cost, budget) in route_costs(texts).items() if cost > budget]


def main() -> int:
    if sys.version_info < (3, 11):
        print("Python 3.11 or newer is required", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    errors = check_tree(args.root)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        print(f"FAIL: {len(errors)} documentation problem(s)", file=sys.stderr)
        return 1
    print("PASS: text conventions, inline file links and Markdown anchors, and rules version")
    print("Not checked: reference links, external URLs, snapshot identity, game behavior")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
