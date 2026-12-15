extends RefCounted
## Local catalog vocabulary. Overrides belong to one catalog instance.
const Recent = preload("res://model/recent_puzzle.gd")
const Registry = preload("res://model/content_registry.gd")
const Filter = preload("res://model/catalog_filter.gd")
const DE := {
	"status.new":"Neu", "status.started":"Begonnen", "status.solved":"Gelöst", "status.invalid":"Ungültig",
	"filter.all":"Alle", "filter.open":"Noch offen",
	"action.play":"Spielen", "action.resume":"Fortsetzen", "action.view":"Ansehen", "action.blocked":"Öffnen gesperrt",
	"sheet":"Blatt {number}",
	"nav.settings": "Einstellungen öffnen",
	"nav.info": "Einstellungen / Info",
	"nav.help": "Hilfe öffnen",
	"nav.quit": "Beenden",
	"nav.previous": "Vorherige Seite",
	"nav.next": "Nächste Seite",
	"page": "Seite {page} von {pages}",
	"category": "Kategorie",
	"category_all": "Alle Rätsel ({count})",
	"category_count": "{name} ({count})",
	"sort.label": "Sortieren nach",
	"sort.short": "Sortieren",
	"size": "Größe",
	"difficulty": "Schwierigkeit",
	"added": "Hinzugefügt",
	"sort.direction": "Sortierrichtung ({criterion}): {direction}",
	"sort.category.asc": "Kategorie A–Z",
	"sort.category.desc": "Kategorie Z–A",
	"sort.size.asc": "Kleinste zuerst",
	"sort.size.desc": "Größte zuerst",
	"sort.difficulty.asc": "Sehr leichte zuerst",
	"sort.difficulty.desc": "Sehr schwere zuerst",
	"sort.added.asc": "Älteste zuerst",
	"sort.added.desc": "Neueste zuerst",
	"sort.error": "Sortierung konnte nicht gespeichert werden.",
	"retry": "Erneut versuchen",
	"save.retry": "Speichern erneut versuchen",
	"filter.title": "Filter",
	"filter.active": "Filter ({count})",
	"filter.tip": "Status, Modus, Schwierigkeit sowie maximale Breite und Höhe filtern",
	"filter.status": "Status",
	"filter.mode": "Modus",
	"mode.mono": "Monochrom",
	"mode.color": "Farbe",
	"tip.mono": "Monochromes Rätsel",
	"tip.color": "Farbiges Rätsel",
	"filter.unlimited": "Ohne Grenze",
	"level.l1": "Sehr leicht",
	"level.l2": "Leicht",
	"level.l3": "Mittel",
	"level.l4": "Schwer",
	"level.l5": "Sehr schwer",
	"level.unrated": "Nicht eingestuft",
	"filter.from": "Von",
	"filter.to": "Bis",
	"filter.lower": "Schwierigkeit von",
	"filter.upper": "Schwierigkeit bis",
	"filter.maximum": "Maximale Größe",
	"filter.width": "Breite",
	"filter.height": "Höhe",
	"filter.width_hint": "Maximale Breite (1 bis 99, leer ohne Grenze)",
	"filter.height_hint": "Maximale Höhe (1 bis 99, leer ohne Grenze)",
	"filter.apply": "Übernehmen",
	"filter.reset": "Zurücksetzen",
	"filter.close": "Schließen",
	"filter.reset_tip": "Kategorie und alle Filter zurücksetzen, Sortierung behalten",
	"invalid.selection": "Bitte gültige Filterwerte wählen.",
	"invalid.range": "Schwierigkeit: Die Untergrenze darf nicht über der Obergrenze liegen.",
	"invalid.width": "Maximale Breite: ganze Zahl von 1 bis 99 oder leer.",
	"invalid.height": "Maximale Höhe: ganze Zahl von 1 bis 99 oder leer.",
	"empty.load": "Katalog konnte nicht geladen werden. Bitte prüfe die Spieldateien.",
	"empty.stock": "Hier gibt es noch keine Rätsel",
	"empty.matches": "Keine Rätsel passen zu diesen Filtern.",
	"save.failed": "{sheet} konnte nicht gespeichert werden.",
	"save.invalid": "{sheet}: Speicherdaten ungültig. Filter ggf. im Filterfenster zurücksetzen.",
	"save.locked": "Speicherdaten ungültig. Öffnen gesperrt. Bitte zurücksetzen.",
	"save.adopt": "Backup geladen. Zum Speichern bitte bewusst übernehmen.",
	"save.renew": "Backup beschädigt. Zum Speichern bitte erneuern.",
	"save.error": "Speicherfehler. Der aktuelle Stand konnte nicht gesichert werden. Prüfe den freien Speicherplatz und die Schreibrechte. Versuche anschließend erneut zu speichern, bevor du das Spiel beendest.",
	"action.adopt": "Backup übernehmen",
	"action.renew": "Backup erneuern",
	"action.reset": "Rätsel zurücksetzen",
	"action.restart": "Neuer Versuch",
	"summary": {"one":"{count} Treffer · {solved} von {total} gelöst","other":"{count} Treffer · {solved} von {total} gelöst"},
	"save.more": {"one":"{count} weiteres Speicherproblem","other":"{count} weitere Speicherprobleme"},
	"best": {"one":"Bestleistung: {count} Stern von 3","other":"Bestleistung: {count} Sterne von 3"},
}
const FILTER_KEYS := {
	"all":"filter.all", "open":"filter.open", "new":"status.new", "started":"status.started", "solved":"status.solved",
}
var _overrides: Dictionary = {}
var _names: Dictionary[String, String] = {}
static var _placeholder := RegEx.create_from_string(r"\{([a-z]+)\}")

func replace(locale: String, data: PackedByteArray, names: PackedByteArray = PackedByteArray()) -> void:
	_overrides.clear()
	_names.clear()
	if locale == "de": return
	var messages := _read(data, "picross-catalog-preview/v1", locale)
	for key: String in DE:
		if not messages.has(key): continue
		var candidate: Variant = messages[key]
		if DE[key] is Dictionary:
			if not candidate is Dictionary or candidate.size() != 2: continue
			if not _valid(candidate.get("one"), DE[key].one) or not _valid(candidate.get("other"), DE[key].other): continue
		elif not _valid(candidate, DE[key]): continue
		_overrides[key] = candidate
	var translated := _read(names, "picross-categories-preview/v1", locale)
	for category: Dictionary in Registry.categories():
		var name: Variant = translated.get(category.id)
		if _text(name): _names[category.id] = name

func category_name(category: Dictionary) -> String:
	return _names.get(category.id, category.name)

static func _text(value: Variant) -> bool:
	return value is String and not value.strip_edges().is_empty() and value.length() <= 16384

func _valid(value: Variant, source: String) -> bool:
	if not _text(value): return false
	var expected := _placeholder.search_all(source)
	if _placeholder.search_all(value).size() != expected.size(): return false
	for token: RegExMatch in expected:
		if value.count(token.get_string()) != 1: return false
	var rest := _placeholder.sub(value, "", true)
	return not ("{" in rest or "}" in rest)

static func _read(data: PackedByteArray, format: String, locale: String) -> Dictionary:
	if data.is_empty() or not Recent.valid_utf8(data): return {}
	var raw := data.get_string_from_utf8()
	var parser := JSON.new()
	if raw.to_utf8_buffer() != data or parser.parse(raw) != OK or not Registry.unique_keys(raw): return {}
	# Godot accepts trailing commas and raw control characters in strings.
	# Mask valid strings first so punctuation in a translation stays literal.
	var structure := RegEx.create_from_string(r'"(?:[^"\\\x00-\x1f]++|\\.)*"').sub(raw, "0", true)
	if '"' in structure or RegEx.create_from_string(r',\s*[\]}]').search(structure) != null: return {}
	var doc: Variant = parser.data
	if (not doc is Dictionary or doc.size() != 3
			or not doc.get("format") is String or doc.format != format
			or not doc.get("locale") is String or doc.locale != locale
			or not doc.get("overrides") is Dictionary):
		return {}
	return doc.overrides

func resolve(key: String, values: Dictionary = {}) -> String:
	var template: Variant = _overrides.get(key, DE[key])
	if template is Dictionary:
		template = template.one if values.count == 1 else template.other
	if values.is_empty(): return template
	# Substitute once. User-facing values (including braces) stay literal.
	var result := ""
	var start := 0
	for token: RegExMatch in _placeholder.search_all(template):
		result += template.substr(start, token.get_start() - start) + str(values[token.get_string(1)])
		start = token.get_end()
	return result + template.substr(start)

func levels() -> Array[String]:
	return [resolve("level.l1"), resolve("level.l2"), resolve("level.l3"), resolve("level.l4"), resolve("level.l5")]

func statuses() -> Array[String]:
	return [resolve("status.new"), resolve("status.started"), resolve("status.solved"), resolve("status.invalid")]

func filters() -> Array[String]:
	var result: Array[String] = []
	for id: String in Filter.STATUSES: result.append(resolve(FILTER_KEYS[id]))
	return result

func sheet(number: int) -> String:
	return resolve("sheet", {"number":"%02d" % number})
