extends RefCounted
## Only the explicitly bundled resources can be opened. Availability is a
## separate language preference decision, independent of this inventory.
const Recent = preload("res://model/recent_puzzle.gd")
const Registry = preload("res://model/content_registry.gd")
const RESOURCES := {
	"catalog": {"en": "res://data/i18n-catalog-en.json"},
	"categories": {"en": "res://data/i18n-categories-en.json"},
	"language": {"en": "res://data/i18n-language-en.json"},
	"help": {"en": "res://data/i18n-help-en.json"},
}
static var placeholder := RegEx.create_from_string(r"\{([a-z]+)\}")
static var invalid_control := RegEx.create_from_string(r"[\x00-\x08\x0b-\x1f]")
static var non_blank := RegEx.create_from_string(r"[^\s\p{Z}\x{85}]")

static func valid_text(value: Variant) -> bool:
	return (value is String and value.length() <= 16384
		and non_blank.search(value) != null and invalid_control.search(value) == null)

static func valid_message(value: Variant, source: String) -> bool:
	if not valid_text(value): return false
	var expected := placeholder.search_all(source)
	if placeholder.search_all(value).size() != expected.size(): return false
	for token: RegExMatch in expected:
		if value.count(token.get_string()) != 1: return false
	var rest := placeholder.sub(value, "", true)
	return not ("{" in rest or "}" in rest)

static func source(scope: String, locale: String, inputs: Dictionary[String, PackedByteArray]) -> PackedByteArray:
	# An explicit empty or malformed preview must exercise German fallback.
	return inputs[locale] if inputs.has(locale) else bundled(scope, locale)

static func bundled(scope: String, locale: String) -> PackedByteArray:
	var path: String = RESOURCES.get(scope, {}).get(locale, "")
	if path.is_empty() or not FileAccess.file_exists(path): return PackedByteArray()
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > 16777216: return PackedByteArray()
	return file.get_buffer(file.get_length())

static func read_preview(data: PackedByteArray, format: String, locale: String) -> Dictionary:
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
