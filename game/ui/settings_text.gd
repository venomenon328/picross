extends RefCounted
## Display, puzzle view and book navigation. The language selector owns its
## separate resource, and the catalogue supplies shared open and retry actions.
const LocalText = preload("res://ui/local_text.gd")
const DE := {
	"display.title": "Anzeige",
	"scale": "UI-Skalierung",
	"view.title": "Rätselansicht",
	"view.grid": "Rasteransicht",
	"view.full": "Gesamtansicht mit allen Hinweisen",
	"view.explain": "Rätselansicht erklären",
	"view.help": "Rasteransicht hält das ganze Raster sichtbar; lange Hinweise lassen sich einzeln verschieben. Die Gesamtansicht zeigt alle Hinweise und kann kleinere Zellen benötigen.",
	"font": "Schrift für Hinweiszahlen",
	"contour.title": "Kontur der Hinweiszahlen",
	"contour.legacy": "Klassische Kontur",
	"contour.fine": "Rundum (fein)",
	"contour.bold": "Rundum (kräftig)",
	"clues.preview": "Vorschau der Hinweiszahlen",
	"clues.mark": "Erfüllte Hinweise markieren",
	"animate": "Zellanimationen",
	"clues.pending": "Hinweiseinstellungen werden gespeichert …",
	"clues.failed": "Hinweiseinstellungen konnten nicht gespeichert werden.",
	"clues.browser": "Hinweiseinstellungen konnten nicht im Browser gespeichert werden.",
	"web.pending": "Speichern läuft …",
	"web.saved": "Im Browser gespeichert",
	"minimum": "Mindestens {width} × {height} logische Fensterfläche benötigt. Bitte das Fenster vergrößern oder die Anzeigeskalierung prüfen.",
	"mode.title": "Anzeigemodus",
	"mode.window": "Fenster",
	"mode.borderless": "Rahmenloses Fenster",
	"mode.exclusive": "Exklusives Vollbild",
	"size.title": "Fenstergröße",
	"size.desktop": "{width} × {height} (Desktop)",
	"size.explain": "Fenstergröße erklären",
	"size.help": "Im rahmenlosen und exklusiven Vollbild wird die aktuelle Desktopauflösung verwendet; der ausgewählte Fensterpreset gilt erst wieder im Fenstermodus.",
	"display.apply": "Aktuelle Anzeige übernehmen",
	"display.title_confirm": "Anzeige beibehalten?",
	"display.checking": "Anzeige wird geprüft …",
	"display.countdown": {"one":"Diese Anzeige innerhalb von {count} Sekunde bestätigen. Danach wird die vorherige Anzeige wiederhergestellt.","other":"Diese Anzeige innerhalb von {count} Sekunden bestätigen. Danach wird die vorherige Anzeige wiederhergestellt."},
	"display.keep": "Beibehalten",
	"display.cancel": "Abbrechen",
	"display.fallback": "Fenstergröße passt nicht in den Arbeitsbereich. Sichere Anzeige aktiv; gespeicherte Präferenz bleibt erhalten.",
	"display.size_error": "Diese Fenstergröße passt samt Rahmen nicht in den aktuellen Arbeitsbereich.",
	"display.changed": "Anzeige hat sich geändert. Vorherige Anzeige wird wiederhergestellt.",
	"display.restored": "Vorherige Anzeige wiederhergestellt.",
	"display.unavailable": "Anzeigemodus nicht verfügbar. Sichere Anzeige wird wiederhergestellt.",
	"display.failed": "Anzeige konnte nicht angewandt werden. Bitte eine andere Einstellung wählen.",
	"display.monitor": "Monitor oder Arbeitsbereich geändert. Vorherige Anzeige wird sicher wiederhergestellt.",
	"display.backup": "Vorherige Anzeige-Präferenz wiederhergestellt.",
	"display.unreadable": "Anzeige-Präferenz nicht lesbar. Sichere Starteinstellung wird verwendet.",
	"display.write_error": "Anzeige konnte nicht gespeichert werden. Die vorherige Einstellung bleibt erhalten.",
	"nav.catalog": "Zurück zum Katalog",
	"nav.puzzle": "Zurück zum Rätsel",
	"nav.settings": "Einstellungen (aktuelle Ansicht)",
	"nav.help": "Hilfe (aktuelle Ansicht)",
}
var overrides: Dictionary = {}

func replace(locale: String, data: PackedByteArray) -> void:
	var words := {} if locale == "de" else LocalText.read_preview(data, "picross-settings-preview/v1", locale)
	overrides = LocalText.overrides(words, DE)

func resolve(key: String, values: Dictionary = {}) -> String:
	return LocalText.render(overrides.get(key, DE[key]), values)
