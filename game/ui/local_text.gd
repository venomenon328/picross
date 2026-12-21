extends RefCounted
## Only the explicitly bundled resources can be opened. Availability is a
## separate language preference decision, independent of this inventory.
const Recent = preload("res://model/recent_puzzle.gd")
const Registry = preload("res://model/content_registry.gd")
const Preference = preload("res://model/language_preference.gd")
static var extra: Array[String] = Preference.additional()
const RESOURCES := {
	"info": {"de": "res://data/i18n-info-de.json", "en": "res://data/i18n-info-en.json", "en-US": "res://data/i18n-info-en-US.json", "es-ES": "res://data/i18n-info-es-ES.json"},
	"names": {"en": "res://data/i18n-names-en.json", "en-US": "res://data/i18n-names-en-US.json", "es-ES": "res://data/i18n-names-es-ES.json"},
	"play": {"en": "res://data/i18n-play-en.json", "en-US": "res://data/i18n-play-en-US.json", "es-ES": "res://data/i18n-play-es-ES.json"},
	"titles": {"en": "res://data/i18n-titles-en.json", "en-US": "res://data/i18n-titles-en-US.json", "es-ES": "res://data/i18n-titles-es-ES.json"},
	"account": {"en": "res://data/i18n-account-en.json", "en-US": "res://data/i18n-account-en-US.json", "es-ES": "res://data/i18n-account-es-ES.json"},
	"catalog": {"en": "res://data/i18n-catalog-en.json", "en-US": "res://data/i18n-catalog-en-US.json", "es-ES": "res://data/i18n-catalog-es-ES.json"},
	"categories": {"en": "res://data/i18n-categories-en.json", "en-US": "res://data/i18n-categories-en-US.json", "es-ES": "res://data/i18n-categories-es-ES.json"},
	"language": {"en": "res://data/i18n-language-en.json", "en-US": "res://data/i18n-language-en-US.json", "es-ES": "res://data/i18n-language-es-ES.json"},
	"settings": {"en": "res://data/i18n-settings-en.json", "en-US": "res://data/i18n-settings-en-US.json", "es-ES": "res://data/i18n-settings-es-ES.json"},
	"help": {"en": "res://data/i18n-help-en.json", "en-US": "res://data/i18n-help-en-US.json", "es-ES": "res://data/i18n-help-es-ES.json"},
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
	if RESOURCES.has(scope) and locale in extra:
		path = "res://data/i18n-%s-%s.json" % [scope, locale]
	if path.is_empty() or not FileAccess.file_exists(path): return PackedByteArray()
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > 16777216: return PackedByteArray()
	return file.get_buffer(file.get_length())

static func read_preview(data: PackedByteArray, format: String, locale: String) -> Dictionary:
	if data.is_empty() or data.size() > 16777216 or not Recent.valid_utf8(data): return {}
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

static func _info_row(row: Variant) -> bool:
	return (row is Dictionary and row.size() == 2 and row.get("source") is String
		and valid_text(row.get("text")))

# Recreate i18n_model.version for German puzzle info. Bind the exact ID and
# literal prose even if two rows with identical wording get swapped.
static func _info_version(id: String, text: String) -> String:
	return JSON.stringify({"context":"Earned motif description", "hint":null,
		"key":"puzzle." + id + ".info", "kind":"info", "plural":null, "role":null,
		"text":text, "variables":[]}).sha256_text()

static func motif_texts(locale: String, inputs: Dictionary[String, PackedByteArray]) -> Dictionary[String, String]:
	const FORMAT := "picross-info-preview/v1"
	var german := read_preview(source("info", "de", inputs), FORMAT, "de")
	var translated: Dictionary = {}
	if locale in ["en", "en-US", "es-ES"] or locale in extra:
		translated = read_preview(source("info", locale, inputs), FORMAT, locale)
	var result: Dictionary[String, String] = {}
	var puzzle_id := RegEx.create_from_string(r"^pz-[a-z0-9][a-z0-9-]{0,59}\z")
	for id: String in german:
		var row: Variant = german[id]
		if puzzle_id.search(id) == null or not _info_row(row): continue
		if row.source != _info_version(id, row.text): continue
		var target: Variant = translated.get(id)
		result[id] = target.text if _info_row(target) and target.source == row.source else row.text
	return result

# Validate both forms together. A partially valid countdown or rating must
# stay in the same language when the number changes.
static func overrides(messages: Dictionary, defaults: Dictionary) -> Dictionary:
	var result := {}
	for key: String in defaults:
		if not messages.has(key): continue
		var candidate: Variant = messages[key]
		if defaults[key] is Dictionary:
			if not candidate is Dictionary or candidate.size() != 2: continue
			if not valid_message(candidate.get("one"), defaults[key].one): continue
			if not valid_message(candidate.get("other"), defaults[key].other): continue
		elif not valid_message(candidate, defaults[key]): continue
		result[key] = candidate
	return result

static func render(template: Variant, values: Dictionary, locale := "de") -> String:
	if template is Dictionary:
		# Brazilian Portuguese uses the singular for integer zero as well.
		var one: bool = values.count == 1 or (locale == "pt-BR" and values.count == 0)
		template = template.one if one else template.other
	if values.is_empty(): return template
	# Substitute once. User-facing values (including braces) stay literal.
	var result := ""
	var start := 0
	for token: RegExMatch in placeholder.search_all(template):
		result += template.substr(start, token.get_start() - start) + str(values[token.get_string(1)])
		start = token.get_end()
	return result + template.substr(start)
