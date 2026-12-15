extends "res://ui/book_choice.gd"
## Endonyms and decorative resources never decide availability or selection.
const Preference = preload("res://model/language_preference.gd")
const LANGUAGES := {
	"de": {"name":"Deutsch", "flag":"flag-de"},
	"en": {"name":"English", "flag":"flag-gb"},
}
const DE := {
	"language.label":"Sprache",
	"language.accessible":"Sprache: {name}",
	"language.pending":"Sprachwahl wird gespeichert …",
	"language.error":"Sprachwahl konnte nicht gespeichert werden.",
	"language.retry":"Sprachwahl erneut speichern",
}
var preference: Preference
var sources: Dictionary[String, Dictionary] = {}
var caption: Label
var feedback: Label
var retry: Button

func configure(value: Preference, translations: Dictionary[String, Dictionary], label: Label, message: Label, button: Button) -> void:
	preference = value
	sources = translations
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

func _message(key: String) -> String:
	var value: Variant = sources.get(preference.active, {}).get(key)
	if not value is String or value.strip_edges().is_empty(): return DE[key]
	if key == "language.accessible" and value.count("{name}") != 1: return DE[key]
	return value

func sync() -> void:
	for index: int in item_count:
		if get_item_metadata(index) == preference.active:
			select(index)
			break
	caption.text = _message("language.label")
	accessibility_name = _message("language.accessible").replace("{name}", text)
	retry.text = _message("language.retry")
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
	var message := _message("language.error") if failed else (_message("language.pending") if pending else "")
	if feedback.text != message:
		feedback.text = message
		feedback.accessibility_name = message
	feedback.visible = failed or pending
	if not failed and retry.has_focus(): grab_focus()
	retry.visible = failed
