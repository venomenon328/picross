extends "res://ui/book_choice.gd"
## Endonyms and decorative resources never decide availability or selection.
const LocalText = preload("res://ui/local_text.gd")
const Preference = preload("res://model/language_preference.gd")
const LANGUAGES := {
	"it-IT": {"name":"Italiano", "flag":"flag-it"},
	"pt-BR": {"name":"Português (Brasil)", "flag":"flag-br"},
	"pt-PT": {"name":"Português (Portugal)", "flag":"flag-pt"},
	"de": {"name":"Deutsch", "flag":"flag-de"},
	"en-GB": {"name":"English (UK)", "flag":"flag-gb"},
	"en-US": {"name":"English (US)", "flag":"flag-us"},
	"es-ES": {"name":"Español", "flag":"flag-es"},
	"fr-FR": {"name":"Français", "flag":"flag-fr"},
	"sv-SE": {"name":"Svenska", "flag":"flag-se"},
	"fil-PH": {"name":"Filipino", "flag":"flag-ph"},
	"da-DK": {"name":"Dansk", "flag":"flag-dk"},
	"uk-UA": {"name":"Українська", "flag":"flag-ua"},
}
const DE := {
	"language.label":"Sprache",
	"language.accessible":"Sprache: {name}",
	"language.pending":"Sprachwahl wird gespeichert …",
	"language.error":"Sprachwahl konnte nicht gespeichert werden.",
	"language.retry":"Sprachwahl erneut speichern",
}
var preference: Preference
var messages: Dictionary = DE
var caption: Label
var feedback: Label
var retry: Button

func configure(value: Preference, translations: Dictionary, label: Label, message: Label, button: Button) -> void:
	preference = value
	messages = translations
	caption = label
	feedback = message
	retry = button
	allow_reselect = true
	for locale: String in preference.available():
		add_item(LANGUAGES.get(locale, {}).get("name", locale))
		set_item_metadata(item_count-1, locale)
	item_selected.connect(_choose)
	retry.pressed.connect(_retry)
	sync()

func _style() -> void:
	super._style()
	# The native row also reserves the check column when the flag is absent.
	get_popup().theme.set_constant("v_separation", "PopupMenu", roundi(22*ui_scale))
	for index: int in item_count:
		var locale: String = get_item_metadata(index)
		var flag: String = LANGUAGES.get(locale, {}).get("flag", "")
		set_item_icon(index, Controls.flag(flag, ui_scale))

static func resolve(locale: String, data: PackedByteArray) -> Dictionary:
	if locale == "de": return DE
	var words := LocalText.read_preview(data, "picross-language-preview/v1", locale)
	var result := DE.duplicate()
	for key: String in DE:
		if LocalText.valid_message(words.get(key), DE[key]): result[key] = words[key]
	return result

func sync() -> void:
	for index: int in item_count:
		if get_item_metadata(index) == preference.active:
			select(index)
			break
	caption.text = messages["language.label"]
	accessibility_name = messages["language.accessible"].replace("{name}", text)
	retry.text = messages["language.retry"]
	retry.accessibility_name = retry.text
	update_feedback()

func _choose(index: int) -> void:
	preference.choose(get_item_metadata(index))
	# Reselecting the implicit default writes without a language change.
	update_feedback()

func _retry() -> void:
	preference.retry()
	update_feedback()

func update_feedback() -> void:
	var failed := not preference.error.is_empty()
	var pending := not preference.pending.is_empty()
	var message: String = messages["language.error"] if failed else (messages["language.pending"] if pending else "")
	if feedback.text != message:
		feedback.text = message
		feedback.accessibility_name = message
	feedback.visible = failed or pending
	if not failed and retry.has_focus(): grab_focus()
	retry.visible = failed
