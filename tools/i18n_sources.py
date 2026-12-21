"""Extract the German catalog, motif notes, motif and category names, player help, settings, play, accounts, language choice and illustrated headings offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

if __package__:
    from . import i18n_model as model
    from .puzzle_production import categories, catalog_io, catalog_publication, current_content, puzzle_catalog, puzzle_record
    from .puzzle_production.contract import Aborted
else:
    import i18n_model as model
    from puzzle_production import categories, catalog_io, catalog_publication, current_content, puzzle_catalog, puzzle_record
    from puzzle_production.contract import Aborted

CATALOG = "game/ui/catalog_text.gd"
HELP = "game/ui/help_text.gd"
PLAY = "game/ui/play_text.gd"
ACCOUNT = "game/model/account_messages.gd"
SETTINGS = "game/ui/settings_text.gd"
LANGUAGE = "game/ui/language_choice.gd"
TITLES = "game/ui/view_title.gd"
MANIFEST = "game/art/drawing/view_titles/manifest.json"
ART = {"catalog": "catalog.png", "help": "help.png", "settings": "settings.png"}
# Pin the inventories independently of editable text and of the PNGs themselves.
TITLE_MANIFESTS = {
    "en-US": ("game/art/drawing/view_titles/manifest-en-US.json",
              "64ee8dfc688a6a5e21de992041405b83a37403a9adcea4ec556483b370d3f3a0"),
    "de": (MANIFEST, "a7bdb114ae3cd37b77b962385aab924fe00dcac7af966f3e720189895c878c93"),
    "en": ("game/art/drawing/view_titles/manifest-en.json",
           "09eca602729ebf65f0e78ce23f13a3fec71261d6d3b4f773bcb27c4747013ebf"),
}
PNG_LIMIT = 4 * 1024 * 1024  # Largest measured RGBA original is just under 2.5 MiB.
FILTERS = {"all": "filter.all", "open": "filter.open", "new": "status.new",
           "started": "status.started", "solved": "status.solved", "improve": "filter.improve"}
CONTEXT = {
    "status.new": "New attempt, card and filter",
    "status.started": "Started attempt, card and filter",
    "status.solved": "Solved puzzle, card and filter",
    "status.invalid": "Invalid saved state on a puzzle card",
    "filter.all": "Show all puzzles",
    "filter.open": "Show unsolved puzzles",
    "filter.improve": "Show puzzles with a personal best of one or two stars",
    "action.play": "Start a puzzle from its card",
    "action.resume": "Continue an attempt from its card",
    "action.view": "View a completed puzzle",
    "action.blocked": "Opening this puzzle is disabled",
    "sheet": "Puzzle sheet label",
    "nav.settings": "Settings icon",
    "nav.info": "Standalone settings button",
    "nav.help": "Help icon",
    "nav.quit": "Quit game",
    "nav.previous": "Previous spread",
    "nav.next": "Next spread",
    "page": "Page counter",
    "category": "Filter and sort criterion",
    "category_all": "First menu item with puzzle count",
    "category_count": "Category name and puzzle count",
    "sort.label": "Ordering field",
    "sort.short": "Ordering field on narrow pages",
    "size": "Order by cell count",
    "difficulty": "Filter and sort criterion",
    "added": "Order by time added",
    "sort.direction": "Accessible current sort and direction",
    "sort.category.asc": "Ascending category names",
    "sort.category.desc": "Descending category names",
    "sort.size.asc": "Ascending size",
    "sort.size.desc": "Descending size",
    "sort.difficulty.asc": "Ascending difficulty",
    "sort.difficulty.desc": "Descending difficulty",
    "sort.added.asc": "Ascending date",
    "sort.added.desc": "Descending date",
    "sort.error": "Local sort preference failure",
    "retry": "Retry saving sort preference",
    "save.retry": "Retry saving progress",
    "filter.title": "Open filters",
    "filter.active": "Open filters with active count",
    "filter.tip": "Filter button tooltip",
    "filter.status": "Attempt status",
    "filter.mode": "Puzzle type",
    "mode.mono": "One colour",
    "mode.color": "Multiple colours",
    "tip.mono": "Card mode icon",
    "tip.color": "Card mode icon",
    "filter.unlimited": "Unbounded difficulty",
    "level.l1": "Difficulty L1",
    "level.l2": "Difficulty L2",
    "level.l3": "Difficulty L3",
    "level.l4": "Difficulty L4",
    "level.l5": "Difficulty L5",
    "level.unrated": "Missing difficulty",
    "filter.from": "Minimum",
    "filter.to": "Maximum",
    "filter.lower": "Accessible lower limit",
    "filter.upper": "Accessible upper limit",
    "filter.maximum": "Maximum grid dimensions",
    "filter.width": "Columns",
    "filter.height": "Rows",
    "filter.width_hint": "Accessible column limit",
    "filter.height_hint": "Accessible row limit",
    "filter.all_categories": "Draft after clearing the external category",
    "filter.matches": "Total matching sheets before applying draft filters",
    "filter.relax.category": "Remove category limit in draft",
    "filter.relax.status": "Remove status filter in draft",
    "filter.relax.mode": "Remove puzzle type filter in draft",
    "filter.relax.difficulty": "Clear both draft difficulty limits",
    "filter.relax.width": "Remove draft column limit",
    "filter.relax.height": "Remove draft row limit",
    "filter.apply": "Apply filters",
    "filter.reset": "Clear filters",
    "filter.close": "Discard edits",
    "filter.reset_tip": "Reset tooltip",
    "invalid.selection": "Unknown filter values",
    "invalid.range": "Reversed range",
    "invalid.width": "Invalid column limit",
    "invalid.height": "Invalid row limit",
    "empty.load": "Invalid catalog data",
    "empty.stock": "Valid empty collection",
    "empty.matches": "Empty selection",
    "save.failed": "Save failure even outside filters",
    "save.invalid": "Invalid slot even outside filters",
    "save.locked": "Blocked card",
    "save.adopt": "Recovery from valid backup",
    "save.renew": "Broken backup",
    "save.error": "Save failure on card",
    "action.adopt": "Accept restored progress",
    "action.renew": "Renew damaged backup",
    "action.reset": "Reset icon",
    "action.restart": "Replay icon",
    "summary": "Matching puzzles and solved fraction",
    "save.more": "Additional save failures",
    "best": "Best earned rating",
}
FILTER_COUNTS = (
    "filter.matches", "filter.relax.category", "filter.relax.status", "filter.relax.mode",
    "filter.relax.difficulty", "filter.relax.width", "filter.relax.height",
)
VARIABLES = {
    "sheet": ["number"],
    "page": ["page", "pages"],
    "category_all": ["count"],
    "category_count": ["name", "count"],
    "sort.direction": ["criterion", "direction"],
    **{key: ["count"] for key in FILTER_COUNTS},
    "filter.active": ["count"],
    "save.failed": ["sheet"],
    "save.invalid": ["sheet"],
    "summary": ["count", "solved", "total"],
    "save.more": ["count"],
    "best": ["count"],
}
SELECTORS = {**dict.fromkeys(FILTER_COUNTS, "count"), "summary": "count", "save.more": "count", "best": "count"}


PLAY_SELECTORS = {"help.check_left": "count", "help.reveal_left": "count", "check.marked": "count", "rating.value": "count"}
PLAY_METADATA = {
    "sheet": ("Neutral heading in work and resume", "Keep the padded number and grid dimensions.", ["number", "width", "height"]),
    "recent.open": ("Catalogue resume tile and tooltip", "One short line above sheet and size.", []),
    "recent.retry": ("Retry the marker alone", "Keep concise.", []),
    "recent.error": ("Failed to save resume marker", "Keep concise.", []),
    "recent.browser": ("Browser confirmation failed for the marker", "Keep concise.", []),
    "tool.fill": ("Fill tool", "Keep F and mouse buttons.", []),
    "tool.erase": ("Eraser", "Keep R.", []),
    "tool.undo": ("Undo stroke", "Keep Ctrl+Z.", []),
    "tool.redo": ("Redo stroke", "Keep both shortcuts.", []),
    "tool.minus": ("Zoom out button", "Keep concise.", []),
    "tool.plus": ("Zoom in button", "Keep concise.", []),
    "colour": ("Palette swatch and keyboard shortcut", "Insert the approximate colour name and keep the digit key.", ["name", "key"]),
    "colour.black": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.charcoal": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.dark-grey": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.grey": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.silver-grey": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.light-grey": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.white": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.cream": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.chocolate": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.brown": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.ochre": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.sand": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.burgundy": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.carmine": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.red": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.brick": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.coral": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.salmon": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.peach": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.orange": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.gold": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.yellow": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.light-yellow": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.olive": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.lime": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.yellow-green": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.green": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.bright-green": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.forest": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.emerald": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.mint": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.teal": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.turquoise": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.cyan": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.light-blue": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.sky": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.steel": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.blue-grey": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.dark-blue-grey": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.navy": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.dark-blue": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.blue": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.royal": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.indigo": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.violet": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.lilac": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.lavender": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.aubergine": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.magenta": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.pink": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "colour.rose": ("Approximate palette colour name", "Short standalone colour name, not a colour code.", []),
    "coordinate": ("One-based hovered cell", "One short line under the thumbnail. Dashes when idle.", ["row", "column"]),
    "zoom.minimum": ("Zoom out unavailable", "Keep concise.", []),
    "zoom.maximum": ("Zoom in unavailable", "Keep concise.", []),
    "zoom.space": ("Zoom limited by grid fit", "Keep concise.", []),
    "zoom.locked": ("Zoom input blocked", "Keep concise.", []),
    "layout.space": ("Highest priority layout warning", "Keep concise.", []),
    "clue.title": ("Heading above the full sequence of a clipped row or column clue", "Short, single line on the worksheet.", []),
    "layout.clues": ("Clue legibility warning", "Keep concise.", []),
    "layout.board": ("Grid cannot fit in the window", "Wrap inside the board.", []),
    "layout.stress": ("Test fixture warning", "Keep concise.", []),
    "help.check": ("Check mistakes tooltip", "Keep concise.", []),
    "help.reveal": ("Reveal tooltip", "Keep concise.", []),
    "help.check_left": ("Accessible check allowance", "Keep concise.", ["count"]),
    "help.reveal_left": ("Accessible reveal allowance", "Keep concise.", ["count"]),
    "help.pending": ("Help blocked by pending save", "Keep concise.", []),
    "help.inactive": ("Help unavailable", "Keep concise.", []),
    "help.empty": ("Help exhausted", "Keep concise.", []),
    "help.stroke": ("Help during gesture", "Keep concise.", []),
    "help.blank": ("Check on untouched grid", "Keep concise.", []),
    "help.save": ("Reveal blocked by save state", "Keep concise.", []),
    "help.none": ("No eligible cell", "Keep concise.", []),
    "check.clean": ("Check result without mistakes", "Keep concise.", []),
    "check.marked": ("Number of mistakes highlighted", "Short footer. Include the number in both forms.", ["count"]),
    "save.failed": ("Worksheet or completion save failure", "Keep concise.", []),
    "save.help": ("Unconfirmed help transaction", "Keep concise.", []),
    "save.browser": ("Browser save confirmation failed", "Keep concise.", []),
    "save.exit": ("Exit blocked by pending save", "Keep concise.", []),
    "save.adopt": ("Loaded backup", "Keep concise.", []),
    "save.renew": ("Loaded primary", "Keep concise.", []),
    "revision.title": ("Revision notification", "Keep concise.", []),
    "revision.body": ("Previous progress was reset", "Keep concise.", []),
    "revision.ok": ("Dismiss revision notice", "Keep concise.", []),
    "reset.title": ("Confirm erasing a single sheet", "Keep concise.", []),
    "reset.body": ("Reset without keeping progress", "Allow a long literal name or neutral sheet heading.", ["name"]),
    "restart.title": ("Confirm new attempt", "Keep concise.", []),
    "restart.body": ("Restart preserving best result", "Allow a long literal name or neutral sheet heading.", ["name"]),
    "adopt.title": ("Confirm restoring the main save", "Keep concise.", []),
    "adopt.body": ("Use the valid backup as the main save", "Keep the direction from backup to main save.", ["name"]),
    "renew.title": ("Confirm replacing the backup", "Keep concise.", []),
    "renew.body": ("Use the valid main save as the backup", "Keep the direction from main save to backup.", ["name"]),
    "view.picture": ("Left switch label", "Very short, beside slider.", []),
    "view.grid": ("Right switch label", "Very short, beside slider.", []),
    "view.name": ("Completion toggle accessible name", "Keep concise.", []),
    "view.selected": ("Completion toggle selection", "Keep concise.", ["view"]),
    "replay.start": ("Solution replay: Replay", "Keep concise.", []),
    "replay.partial": ("Solution replay: From local progress", "Keep concise.", []),
    "replay.pause": ("Solution replay: Pause", "Keep concise.", []),
    "replay.resume": ("Solution replay: Resume", "Keep concise.", []),
    "replay.stop": ("Solution replay: Stop", "Keep concise.", []),
    "replay.previous": ("Solution replay: Previous move", "Keep concise.", []),
    "replay.next": ("Solution replay: Next move", "Keep concise.", []),
    "replay.seek": ("Solution replay: Go to move", "Keep concise.", []),
    "replay.position": ("Solution replay: {current}/{total}", "Keep concise.", ["current", "total"]),
    "rating.attempt": ("Current attempt star row", "Keep concise.", []),
    "rating.best": ("Best result star row", "Keep concise.", []),
    "rating.value": ("Accessible star rating for each role", "Include the translated role and earned count.", ["role", "count"]),
}

SETTINGS_SELECTORS = {"display.countdown": "count"}
SETTINGS_METADATA = {
    "motion.title": ("Book transition duration selector", "Keep concise.", []),
    "motion.normal": ("Default transition duration", "Keep concise.", []),
    "motion.short": ("Reduced transition duration", "Keep concise.", []),
    "motion.help": ("Tooltip explaining which transitions change", "Keep concise.", []),
    "motion.pending": ("Waiting for browser confirmation", "Keep concise.", []),
    "motion.failed": ("Local preference write failed", "Keep concise.", []),
    "motion.browser": ("Browser flush failed", "Keep concise.", []),
    "display.title": ("Display group heading", "Keep concise.", []),
    "scale": ("Interface scale in per cent", "Keep concise.", []),
    "view.title": ("Puzzle group and view selector", "Keep concise.", []),
    "view.grid": ("Keep the full grid visible", "Keep concise.", []),
    "view.full": ("Show all clues at once", "Keep concise.", []),
    "view.explain": ("Accessible name of the view help button", "Keep concise.", []),
    "view.help": ("Puzzle view tooltip", "Explain both modes.", []),
    "font": ("Font selector", "Keep concise.", []),
    "contour.title": ("Clue outline selector", "Keep concise.", []),
    "contour.legacy": ("Default outline", "Keep concise.", []),
    "contour.fine": ("Thin outline on all sides", "Keep concise.", []),
    "contour.bold": ("Thick outline on all sides", "Keep concise.", []),
    "clues.preview": ("Accessible name of the two-size preview", "Keep concise.", []),
    "clues.mark": ("Session toggle for satisfied clues", "Keep concise.", []),
    "animate": ("Session toggle for cell effects", "Keep concise.", []),
    "clues.pending": ("Waiting for browser confirmation", "Keep concise.", []),
    "clues.failed": ("Writing clue appearance failed", "Keep concise.", []),
    "clues.browser": ("Browser flush failed", "Keep concise.", []),
    "web.title": ("Browser tab title", "Keep concise. Preserve placeholders.", ["product"]),
    "web.build": ("Header with product name and short commit ID", "Keep concise. Preserve placeholders.", ["product", "build"]),
    "web.guide": ("Link to the separate player guide", "Keep concise. Preserve placeholders.", []),
    "web.fullscreen": ("Button to toggle browser full screen", "Keep concise. Preserve placeholders.", []),
    "web.canvas": ("Canvas fallback and graphics requirement at startup", "Keep concise. Preserve placeholders.", []),
    "web.checking": ("Browser storage check before loading the profile", "Keep concise. Preserve placeholders.", []),
    "web.loading": ("Loading without a known total", "Keep concise. Preserve placeholders.", []),
    "web.progress": ("Loading progress with a whole number from 0 to 100", "Keep concise. Preserve placeholders.", ["percent"]),
    "web.tab": ("Another tab holds the exclusive storage lock", "Keep concise. Preserve placeholders.", ["product"]),
    "web.secure": ("Secure storage prerequisites", "Keep concise. Preserve placeholders.", []),
    "web.denied": ("Storage denied or unavailable before play", "Keep concise. Preserve placeholders.", []),
    "web.failed": ("Unexpected startup failure", "Keep concise. Preserve placeholders.", []),
    "web.unavailable": ("Failed full screen request", "Keep concise. Preserve placeholders.", []),
    "web.ended": ("Normal game exit", "Keep concise. Preserve placeholders.", []),
    "web.crash": ("Abnormal game exit", "Keep concise. Preserve placeholders.", []),
    "web.pending": ("Browser status while saving", "Keep concise.", []),
    "web.saved": ("Browser status after confirmation", "Keep concise.", []),
    "minimum": ("Minimum window size warning",
                     "Keep {width} and {height} in pixels.", ["width", "height"]),
    "mode.title": ("Windows mode selector", "Keep concise.", []),
    "mode.window": ("Movable window", "Keep concise.", []),
    "mode.borderless": ("Borderless full screen at desktop resolution", "Keep concise.", []),
    "mode.exclusive": ("Exclusive mode at desktop resolution", "Keep concise.", []),
    "size.title": ("Window preset selector", "Keep concise.", []),
    "size.desktop": ("Read-only desktop resolution",
                     "Keep {width} and {height} in pixels.", ["width", "height"]),
    "size.explain": ("Accessible name of the window size help button", "Keep concise.", []),
    "size.help": ("Window size tooltip", "Explain desktop resolution and the remembered window preset.", []),
    "display.apply": ("Start confirmation of the current fallback", "Keep concise.", []),
    "display.title_confirm": ("Display confirmation card heading", "Keep concise.", []),
    "display.checking": ("Waiting for the display to settle", "Keep concise.", []),
    "display.countdown": ("Display preview time remaining",
                          "Keep {count} seconds in both forms.", ["count"]),
    "display.keep": ("Confirm and save display settings", "Keep concise.", []),
    "display.cancel": ("Revert the display preview", "Keep concise.", []),
    "display.fallback": ("Temporary fallback to a safe size", "Keep concise.", []),
    "display.size_error": ("Unavailable window preset", "Keep concise.", []),
    "display.changed": ("Display changed during confirmation", "Keep concise.", []),
    "display.restored": ("Cancelled or expired preview", "Keep concise.", []),
    "display.unavailable": ("Failed mode check", "Keep concise.", []),
    "display.failed": ("No working fallback found", "Keep concise.", []),
    "display.monitor": ("Monitor changed during preview", "Keep concise.", []),
    "display.backup": ("Startup from display backup", "Keep concise.", []),
    "display.unreadable": ("Invalid display preference on startup", "Keep concise.", []),
    "display.write_error": ("Display write failed", "Keep concise.", []),
    "nav.catalog": ("Return from puzzle or information to catalogue", "Keep concise.", []),
    "nav.puzzle": ("Return to puzzle or completion", "Keep concise.", []),
    "nav.settings": ("Active settings icon", "Keep concise.", []),
    "nav.help": ("Active help icon", "Keep concise.", []),
}


LANGUAGE_METADATA = {
    "language.label": ("Settings language selector", "Short field label.", []),
    "language.accessible": ("Accessible name of the language selector",
                            "Keep concise. {name} is the unchanged language endonym.", ["name"]),
    "language.pending": ("Saving the language preference", "Brief progress message.", []),
    "language.error": ("Saving the language preference failed", "Short error message.", []),
    "language.retry": ("Retry saving the language preference", "Short button label.", []),
}


def _read(root, path):
    try:
        if path == categories.PATH:
            return categories.source_bytes(root / path).decode("utf-8")
        with (root / path).open("rb") as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError(f"{path}: exceeds 1 MiB")
        return raw.decode("utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"{path}: {error}") from error


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


# Consume complete declarations. Never search ahead for the next usable pair.
_HEADER = re.compile(r'^const[ \t]+(\w+)[ \t]*:?=[ \t]*\{\s*', re.M)
_LITERAL = r'"[^"\\\n]*"'
_FORM = rf"{_LITERAL}\s*:\s*{_LITERAL}"
_FORMS = rf"\{{\s*{_FORM}(?:\s*,\s*{_FORM})*\s*\}}"
_PAIR = re.compile(rf'"([^"\\\n]*)"\s*:\s*({_LITERAL}|{_FORMS})\s*([,}}])\s*')


def _dictionary(source, path, name):
    where = f"{path}:{name}"
    if '"' * 3 in source or "'" * 3 in source or "\\\n" in source:
        raise ValueError(f"{where}: multiline literals and line continuations unsupported")
    matches = list(re.finditer(rf"^[ \t]*const[ \t]+{name}\b", source, re.M))
    if len(matches) != 1:
        raise ValueError(f"{where}: expected one declaration, found {len(matches)}")
    header = _HEADER.match(source, matches[0].start())
    if not header:
        raise ValueError(f"{where}: unsupported declaration")
    pos = header.end()
    pairs = []
    while not source.startswith("}", pos):
        match = _PAIR.match(source, pos)
        if not match:
            raise ValueError(f"{where} line {source.count(chr(10), 0, pos) + 1}: expected literal pair")
        key, value, separator = match.groups()
        try:
            value = json.loads(value, object_pairs_hook=_unique)
        except ValueError as error:
            raise ValueError(f"{where}[{key}]: {error}") from error
        selectors = {CATALOG: SELECTORS, SETTINGS: SETTINGS_SELECTORS, PLAY: PLAY_SELECTORS}
        if isinstance(value, dict) and (name != "DE" or key not in selectors.get(path, {})):
            raise ValueError(f"{where}[{key}]: unexpected forms")
        pairs.append((key, value))
        if separator == "}":
            pos = match.end(3) - 1
            break
        pos = match.end()
    if not re.match(r"}[ \t]*(?:#[^\n]*)?(?:\n|$)", source[pos:]):
        raise ValueError(f"{where}: unsupported dictionary suffix")
    try:
        return _unique(pairs)
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from error


def _catalog(source):
    words = _dictionary(source, CATALOG, "DE")
    filters = _dictionary(source, CATALOG, "FILTER_KEYS")
    for key in sorted(filters.keys() | FILTERS.keys()):
        if key not in filters or filters[key] != FILTERS.get(key) or filters[key] not in words:
            raise ValueError(f"{CATALOG}:FILTER_KEYS[{key}] invalid reference {filters.get(key)!r}")
    metadata = {
        key: (context, "Short label for a catalog card or filter.", VARIABLES.get(key, []))
        for key, context in CONTEXT.items()
    }
    metadata["sheet"] = (CONTEXT["sheet"], "Keep short. {number} is the already formatted sheet number.",
                         ["number"])
    for key, hint in {
        "summary": "One short line. {count} and {total} both refer to the current matches.",
        "best": "Short rating for up to three stars. Include {count} in each form.",
        "save.more": "Short count of additional affected sheets.",
        "page": "Compact navigation label. {page} is current, {pages} is the total.",
        "category_count": "Keep room for a long literal {name}. {count} is the puzzle count.",
        "sort.direction": "Accessible name. Combine the active {criterion} and {direction}.",
    }.items():
        metadata[key] = (CONTEXT[key], hint, VARIABLES[key])
    yield from _ui(words, CATALOG, "ui.catalog.", metadata, SELECTORS)


def _ui(words, path, prefix, metadata, selectors=None):
    for key in sorted(words.keys() | metadata.keys()):
        location = f"{path}:DE[{key}]"
        if key not in words:
            raise ValueError(f"{location}: missing text")
        if key not in metadata:
            raise ValueError(f"{location}: missing translation metadata")
        context, hint, variables = metadata[key]
        try:
            yield model.ui(prefix + key, words[key], context, location=location,
                           hint=hint, variables=variables, plural=(selectors or {}).get(key))
        except ValueError as error:
            raise ValueError(f"{location}: {error}") from error


ACCOUNT_CONTEXT = {
    "title": "Settings group heading",
    "login": "Open or submit sign-in form",
    "register": "Open or submit registration",
    "recover": "Open or submit password reset",
    "recovery-code": "Signed-in action and form submission",
    "logout": "Return to guest profile",
    "username": "Field and accessible name",
    "password": "Sign-in or registration field",
    "password.new": "Password reset field",
    "password.current": "Confirm code replacement",
    "password.help": "Password tooltip",
    "password.explain": "Accessible name of help icon",
    "invitation": "Registration field",
    "code": "Field or issued code",
    "code.notice": "One-time notice",
    "copy": "Copy only the issued code",
    "copy.pending": "Waiting for clipboard",
    "copy.success": "Clipboard confirmed",
    "copy.manual": "Clipboard fallback",
    "code.close": "Dismiss one-time notice",
    "local.open": "Saved profile button",
    "local.guest": "Leave local account",
    "local.retry": "Settings button",
    "catalog.retry": "Catalogue button",
    "reconcile": "Start recovery checks",
    "abandon": "Open confirmation",
    "confirm.title": "Modal title",
    "confirm.ok": "Proceed with action",
    "confirm.cancel": "Dismiss without acting",
    "confirm.abandon": "Confirm cancelling a request",
    "confirm.device": "Confirm replacing device",
    "confirm.recovery": "Confirm protected recovery after explaining the effect",
    "effect.damaged": "Recovery with unreadable journal",
    "effect.compare": "Recovery without a request",
    "effect.expired": "Old device or server generation",
    "effect.receipt": "Previous request processed",
    "effect.abandon": "Pending original request",
    "action.flush": "Profile change blocked",
    "action.opening": "Offline access",
    "action.unreadable": "Credentials unreadable",
    "action.open_failed": "Profile unavailable",
    "action.length": "Password validation",
    "action.binding": "Device mismatch",
    "action.login": "Sign-in pending",
    "action.register": "Registration pending",
    "action.recover": "Password reset pending",
    "action.renew": "Code replacement pending",
    "action.invalid": "Invalid response",
    "action.changed": "Reset does not sign in",
    "action.renewed": "Code replacement succeeded",
    "action.created": "Registration and local activation succeeded",
    "action.signed_in": "Sign-in succeeded",
    "action.created_reconcile": "Registration succeeded, recovery available",
    "action.created_retry": "Registration succeeded, activation blocked",
    "action.activate_reconcile": "Sign-in failed, recovery available",
    "action.activate_retry": "Sign-in blocked",
    "action.unavailable": "Transport error",
    "action.password": "Session still valid",
    "action.expired": "Session invalid",
    "action.credentials": "Generic authentication failure",
    "action.invitation": "Registration rejected",
    "action.sign_in": "New reconciliation required",
    "action.input": "Invalid form",
    "action.limit": "Rate limit",
    "action.inspect": "Recovery check in progress",
    "action.checked": "Recovery confirmation required",
    "action.mismatch": "Recovery check failed",
    "action.restoring": "Recovery pending",
    "action.restored": "Recovery complete",
    "action.pending": "Recovery incomplete",
    "action.logout": "Sign-out pending",
    "action.logout_failed": "Local sign-out failed",
    "action.local_logout": "Server sign-out pending",
    "action.logged_out": "Server sign-out confirmed",
    "action.unconfirmed": "Server sign-out unconfirmed",
    "catalog.guest": "Catalogue without account",
    "catalog.guest_problem": "Catalogue with an account error",
    "catalog.profile": "Catalogue profile and sync state",
    "profile.guest": "Guest profile",
    "profile.online": "Active session",
    "profile.local": "Local account without session",
    "sync.status": "Settings sync line",
    "sync.none": "Guest status",
    "sync.disabled": "Missing service",
    "sync.choice": "Local profile selection",
    "sync.protocol": "Unsupported sync version",
    "sync.offline": "Network down",
    "sync.generation": "Changed or missing server generation",
    "sync.login": "Session expired",
    "sync.checkpoint": "Device checkpoint",
    "sync.unknown": "Puzzle missing locally",
    "sync.revision": "Grid mismatch",
    "sync.device": "Receipt mismatch",
    "sync.inventory": "Inventory pending",
    "sync.abandon": "Cancellation response",
    "sync.receipt": "Mutation response",
    "sync.pending": "Waiting for sync",
    "sync.failed": "Storage failure",
    "sync.busy": "Sync in progress",
    "sync.saving": "Unconfirmed local save",
    "sync.conflict": "No version selection available",
    "sync.combined": "Concurrent status and conflict",
    "sync.unconfirmed": "No successful receipt",
    "sync.upload": "Waiting for upload",
    "sync.review": "Unresolved inventory",
    "sync.success": "Fully synced",
    "sync.exit": "Exit blocked",
    "sync.error": "Unknown account error",
    "blocked.closed": "Unopened profile",
    "blocked.inventory": "Profile cannot open",
    "blocked.legacy": "Legacy journal",
    "blocked.base": "Legacy edit base",
    "blocked.changed": "Concurrent access",
    "blocked.journal": "Journal publication failed",
    "blocked.generation": "Server restored",
    "blocked.interrupted": "Interrupted write",
    "blocked.intent": "Save differs from pending write",
    "blocked.sequence": "Sequence mismatch",
}
ACCOUNT_VARIABLES = {
    "local.open": ["name"],
    "confirm.recovery": ["effect"],
    "catalog.guest_problem": ["detail"],
    "catalog.profile": ["name", "detail"],
    "profile.online": ["name"],
    "profile.local": ["name"],
    "sync.status": ["detail"],
    "sync.combined": ["detail", "conflict"],
}


def _account(source):
    metadata = {}
    for key, context in ACCOUNT_CONTEXT.items():
        variables = ACCOUNT_VARIABLES.get(key, [])
        hint = "Keep short for the book. Never include personal data or codes."
        if "name" in variables:
            hint = "Leave room for a username of up to 32 characters. Keep {name} literal."
        elif variables:
            hint = "Insert each complete localised message once. Keep the result compact."
        metadata[key] = (context, hint, variables)
    yield from _ui(_dictionary(source, ACCOUNT, "DE"), ACCOUNT, "ui.account.", metadata)


# Independent of the checkout's ordered blocks. Check every role and asset
# before deriving the keys used by HelpPanel, including the uncaptioned repeat.
HELP_CHAPTERS = {"basics": "How to play", "colours": "Colour puzzles",
                 "controls": "Controls", "tips": "Solving tips"}
HELP_BLOCKS = {
    "basics.tab": ("tab", ""),
    "basics.picture": ("section", ""),
    "basics.blocks": ("section", "Keep the block length 3 and the reading directions."),
    "basics.states": ("section", "Keep X for a cell marked empty."),
    "basics.unknown": ("legend:unknown", "An unmarked cell is undecided."),
    "basics.filled": ("legend:filled", "One filled cell."),
    "basics.empty": ("legend:empty", "Keep X for a cell marked empty."),
    "basics.exact": ("section", "Two blocks of 3 separated by one empty cell fill a row of 7."),
    "basics.exact_line": ("caption:e1", "3 filled + 1 empty + 3 filled = 7."),
    "basics.crossings": ("section", "The next three diagrams show the same 5 × 5 puzzle."),
    "basics.cross": ("caption:e2-cross", "Step 1. Centre row and column have clue 5."),
    "basics.outer": ("caption:e2-empty", "Step 2. Mark the remaining cells on all four edges empty."),
    "basics.complete": ("caption:e2-finish", "Step 3. Two blocks of 3 complete the picture."),
    "basics.solved": ("section", ""),
    "colours.tab": ("tab", ""),
    "colours.clues": ("section", ""),
    "colours.spacing": ("section", "3 red, 1 empty, 2 red."),
    "colours.same_colour": ("caption:e4-same", "3 red, 1 empty, 2 red."),
    "colours.contact": ("section", "3 red and 2 blue may touch."),
    "colours.adjacent": ("caption:e4-touch", "Red 1–3, blue 4–5, empty 6."),
    "colours.gap": ("caption:e4-gap", "Red 1–3, empty 4, blue 5–6."),
    "colours.intersections": ("paragraph", ""),
    "controls.tab": ("tab", ""),
    "controls.tools": ("section", ""),
    "controls.hints": ("section", "Three checks and three reveals per attempt. Separate counters."),
    "controls.check": ("paragraph", "Use the check button name. Include colours and X marks."),
    "controls.check_result": ("paragraph", "Match the clean result message. Distinguish viewing from checking again."),
    "controls.reveal": ("paragraph", "Use the reveal button name. The game picks a random eligible cell."),
    "controls.uses": ("paragraph", "Only completed actions use an allowance."),
    "controls.stars": ("paragraph", "Add both hint types. Zero, one, two or more uses earn three, two, one stars."),
    "controls.undo_hint": ("paragraph", "Undo does not refund a reveal. Redo restores the same move for free."),
    "controls.new_attempt": ("paragraph", "Resuming keeps usage. A fresh attempt preserves earned rewards."),
    "controls.stars_example": ("paragraph", "Use both rating labels. Two hints give one star, the previous best stays at three."),
    "controls.fill": ("action:fill", "Keep F for fill and X for empty. Left click."),
    "controls.right_click": ("legend:empty", "Right click toggles X or replaces a fill with X."),
    "controls.erase": ("action:erase", "Keep R for the eraser. Right click still uses X."),
    "controls.stroke": ("section", ""),
    "controls.protection": ("paragraph", ""),
    "controls.preview": ("paragraph", ""),
    "controls.ruler": ("section", "Middle button or Shift + left button. Escape cancels."),
    "controls.cancel": ("section", "Keep Escape and the opposite mouse button."),
    "controls.palette": ("action:fill", "Keep 1–8 and Ctrl + left click."),
    "controls.undo": ("action:undo", "Keep Ctrl+Z."),
    "controls.redo": ("action:redo", "Keep Ctrl+Y and Ctrl+Shift+Z."),
    "controls.zoom_out": ("action:minus", "Minus or wheel down."),
    "controls.zoom_in": ("action:plus", "Plus or wheel up."),
    "controls.scrolling": ("section", "Left drag along the clue line."),
    "controls.settings": ("action:menu", "Contrast the visible grid with seeing all clues at once. Cells may be smaller."),
    "controls.display": ("section", ""),
    "controls.markers": ("paragraph", "Keep – for an empty line and … for hidden clues."),
    "controls.clue_states": ("paragraph", ""),
    "controls.open": ("legend:clue-open", "Dark clue."),
    "controls.filled": ("legend:clue-filled", "Faded clue."),
    "controls.closed": ("legend:clue-closed", "Faded clue crossed out with X."),
    "controls.toggle": ("paragraph", ""),
    "controls.resume": ("action:nav-work", "Undo and redo remain available when resuming the puzzle."),
    "controls.quit": ("action:quit", "Pending moves are saved on exit. A failed save keeps the game open."),
    "controls.saving": ("paragraph", ""),
    "tips.tab": ("tab", ""),
    "tips.fit": ("section", "Keep 3 3 in seven cells and 5 in five."),
    "tips.full_line": ("repeat:e1", ""),
    "tips.overlap": ("section", "A block of 5 in seven cells."),
    "tips.leftmost": ("caption:e3-first", "Cells 1–5."),
    "tips.rightmost": ("caption:e3-last", "Cells 3–7."),
    "tips.certain": ("caption:e3-overlap", "Only 3–5 are certain. Do not mark the rest with X."),
    "tips.boundaries": ("section", ""),
    "tips.crossings": ("paragraph", "Refer to the chapter named by basics.tab."),
}


def _help(source):
    blocks = _dictionary(source, HELP, "BLOCKS")
    if list(blocks.items()) != [(key, role) for key, (role, _) in HELP_BLOCKS.items()]:
        raise ValueError(f"{HELP}:BLOCKS missing, unknown or mismatched teaching block")
    metadata = {}
    for key, block in blocks.items():
        role, _, asset = block.partition(":")
        chapter = key.partition(".")[0]
        context = f"Player help / {HELP_CHAPTERS[chapter]} / "
        hint = HELP_BLOCKS[key][1] or "Keep the explanation concise."
        if role == "repeat":
            continue
        if role in ("section", "action"):
            metadata[key + ".heading"] = (context + role + " heading", "Short heading.", [])
            suffix = "body" if role == "section" else "effect"
            metadata[key + "." + suffix] = (context + role + " " + suffix, hint, [])
        elif role == "tab":
            metadata[key] = (context + "chapter tab and accessible name", "Short single line.", [])
        else:
            detail = f"{role} for diagram {asset}" if asset else role
            metadata[key] = (context + detail, hint, [])
    yield from _ui(_dictionary(source, HELP, "DE"), HELP, "ui.help.", metadata)


def _title_file(root, name, limit, digest):
    try:
        raw = catalog_io.read(root, name, limit, missing=True)
    except (OSError, Aborted):
        return "invalid", None
    if raw is None:
        return "missing", None
    if sha256(raw).hexdigest() != digest:
        return "invalid", None
    return "verified", raw


def title_stock(root, locale):
    """Only registered, byte-pinned manifests can supply file names and artwork."""
    if locale not in TITLE_MANIFESTS:
        return {key: dict(file="unregistered", wording=None) for key in ART}
    name, digest = TITLE_MANIFESTS[locale]
    status, raw = _title_file(root, name, 1024 * 1024, digest)
    if raw is None:
        return {key: dict(file="manifest_" + status, wording=None) for key in ART}
    result = {}
    for asset in json.loads(raw)["assets"]:
        role = asset.get("role", Path(asset["file"]).stem)
        path = (Path(name).parent / asset["file"]).as_posix()
        status, _ = _title_file(root, path, PNG_LIMIT, asset["sha256"])
        result[role] = dict(file=status, wording=asset["title"], sha256=asset["sha256"])
    return result


def title_status(state, source, text, german, target):
    role = source["role"]
    original, drawing = german[role], target[role]
    matches = text is not None and drawing["wording"] == text
    ready = state["text_ready"] and state["image"] == "current" and matches and drawing["file"] == "verified"
    return dict(state, ready=ready, german=dict(original, text=source["text"],
                matches=original["wording"] == source["text"]), artwork=dict(drawing, text=text, matches=matches))


def _titles(source, manifest):
    titles = _dictionary(source, TITLES, "TITLES")
    if titles.keys() != ART.keys():
        raise ValueError(f"{TITLES}:TITLES missing or unknown roles {sorted(titles.keys() ^ ART.keys())}")
    try:
        data = json.loads(manifest, object_pairs_hook=_unique)
        if not isinstance(data, dict) or data.get("format") != "picross-view-title-art-v1":
            raise ValueError("unexpected title manifest format")
        if not isinstance(data.get("assets"), list):
            raise ValueError("expected assets array")
        assets = {}
        for index, asset in enumerate(data["assets"]):
            file = asset.get("file") if isinstance(asset, dict) else None
            if file not in ART.values() or file in assets:
                raise ValueError(f"assets[{index}]: unknown or duplicate file {file!r}")
            assets[file] = asset
        for role, file in ART.items():
            if file not in assets:
                raise ValueError(f"missing asset for {role}")
            asset = assets[file]
            if asset.get("role", role) != role or asset.get("title") != titles[role]:
                raise ValueError(f"{file}: inconsistent with {TITLES}:TITLES[{role}]")
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{MANIFEST}: {error}") from error
    for role, text in titles.items():
        location = f"{TITLES}:TITLES[{role}]"
        try:
            yield dict(model.title(role, text), location=location, hint="Short heading for title artwork")
        except ValueError as error:
            raise ValueError(f"{location}: {error}") from error


def _categories(data):
    for entry in data["categories"]:
        identifier = entry["id"]
        yield dict(model.category(identifier, entry["name"]),
                   location=f"{categories.PATH}:categories[id={identifier}].name",
                   context="Puzzle category in the catalog and its filter",
                   hint="Keep the category label short.")


@catalog_io.bounded
def motif_name(name):
    return dict(name, context="Earned motif title on the album card, completion page and in confirmations",
                hint="One short line, max 128 characters. Keep proper names and literal braces.")


def _names(root, catalog, *, strict=False):
    # The registry bounds membership. Only the leading record supplies copy.
    path = current_content.RUNTIME
    try:
        catalog_publication.require_idle(root)
        ids = puzzle_record.inventory(root)
        limit = current_content.RUNTIME_LIMIT
        runtime = catalog_io.json_bytes(catalog_io.read(root, path, limit), limit)
        puzzle_catalog.validate_runtime(runtime, catalog, ids)
        result = []
        for entry in runtime["entries"]:
            identifier = entry["id"]
            path = puzzle_record.path(identifier)
            raw = catalog_io.read(root, path, puzzle_record.LIMIT)
            record = puzzle_record.decode(raw, identifier)
            for field in puzzle_record.METADATA:
                if type(record[field]) is not type(entry[field]) or record[field] != entry[field]:
                    raise ValueError(f"{field} differs from {current_content.RUNTIME}")
            text = None
            if (strict or "info" in record) and puzzle_record.runtime_row(record) != entry:
                raise ValueError("Record projection differs from registry")
            if "info" in record:
                saved = record["info"]
                if saved["internal"]["context"] == puzzle_record.context(record, catalog):
                    text = saved["player"]["row"]["text"]
            name, info = model.puzzle(identifier, record["name"], text)
            result.append(info)
            result.append(dict(motif_name(name), location=path + ":name"))
        catalog_publication.require_idle(root)
        return result
    except (Aborted, ValueError, OSError, TypeError, KeyError) as error:
        raise ValueError(f"{path}: {error}") from error


def extract(root, *, read=_read):
    rows = list(_catalog(read(root, CATALOG)))
    rows.extend(_account(read(root, ACCOUNT)))
    play = _dictionary(read(root, PLAY), PLAY, "DE")
    rows.extend(_ui(play, PLAY, "ui.play.", PLAY_METADATA, PLAY_SELECTORS))
    settings = _dictionary(read(root, SETTINGS), SETTINGS, "DE")
    rows.extend(_ui(settings, SETTINGS, "ui.options.", SETTINGS_METADATA, SETTINGS_SELECTORS))
    rows.extend(_help(read(root, HELP)))
    rows.extend(_titles(read(root, TITLES), read(root, MANIFEST)))
    language = _dictionary(read(root, LANGUAGE), LANGUAGE, "DE")
    rows.extend(_ui(language, LANGUAGE, "ui.settings.", LANGUAGE_METADATA))
    try:
        catalog = categories.validate(json.loads(read(root, categories.PATH), object_pairs_hook=_unique))
        rows.extend(_categories(catalog))
    except (ValueError, RecursionError, OSError) as error:
        raise ValueError(f"{categories.PATH}: {error}") from error
    rows.extend(_names(root, catalog))
    return sorted(rows, key=lambda row: row["key"])


def export(root, destination):
    rows = extract(root)
    raw = model.encode(rows, locale="de")
    output = destination.open("xb")
    try:
        with output:
            output.write(raw)
    except OSError:
        destination.unlink()
        raise
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new UTF-8 JSON file")
    args = parser.parse_args()
    try:
        count = export(Path(__file__).resolve().parents[1], args.destination)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"German partial export (CatalogText.DE, motif names and notes, categories, player help, settings, play, accounts, LanguageChoice.DE and illustrated TITLES): {count} entries")


if __name__ == "__main__":
    main()
