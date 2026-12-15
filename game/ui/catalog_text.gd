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
}
const FILTER_KEYS := {
	"all":"filter.all", "open":"filter.open", "new":"status.new", "started":"status.started", "solved":"status.solved",
}
var _overrides: Dictionary[String, String] = {}

func replace(locale: String, data: PackedByteArray) -> void:
	_overrides.clear()
	if locale == "de" or data.is_empty() or not Recent.valid_utf8(data): return
	var raw := data.get_string_from_utf8()
	var parser := JSON.new()
	if raw.to_utf8_buffer() != data or parser.parse(raw) != OK or not Registry.unique_keys(raw): return
	# Godot accepts trailing commas and raw control characters in strings.
	# Mask valid strings first so punctuation in a translation stays literal.
	var structure := RegEx.create_from_string(r'"(?:[^"\\\x00-\x1f]++|\\.)*"').sub(raw, "0", true)
	if '"' in structure or RegEx.create_from_string(r',\s*[\]}]').search(structure) != null: return
	var doc: Variant = parser.data
	if (not doc is Dictionary or doc.size() != 3
			or not doc.get("format") is String or doc.format != "picross-catalog-preview/v1"
			or not doc.get("locale") is String or doc.locale != locale
			or not doc.get("overrides") is Dictionary):
		return
	for key: String in DE:
		var value: Variant = doc.overrides.get(key)
		if not value is String or value.strip_edges().is_empty(): continue
		var literal: String = value
		if key == "sheet":
			if literal.count("{number}") != 1: continue
			literal = literal.replace("{number}", "")
		if not ("{" in literal or "}" in literal):
			_overrides[key] = value

func resolve(key: String) -> String:
	return _overrides.get(key, DE[key])

func statuses() -> Array[String]:
	return [resolve("status.new"), resolve("status.started"), resolve("status.solved"), resolve("status.invalid")]

func filters() -> Array[String]:
	var result: Array[String] = []
	for id: String in Filter.STATUSES: result.append(resolve(FILTER_KEYS[id]))
	return result

func sheet(number: int) -> String:
	return resolve("sheet").replace("{number}", "%02d" % number)
