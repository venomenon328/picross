extends RefCounted
## One per player. Keep sheet identity and substitution outside the translations.
const LocalText = preload("res://ui/local_text.gd")
const DE := {
	"sheet": "Blatt {number} · {width} × {height}",
	"recent.open": "Zuletzt bearbeitetes Rätsel fortsetzen",
	"recent.retry": "Fortsetzen-Merker: erneut versuchen",
	"recent.error": "Fortsetzen-Merker nicht gespeichert. Erneut versuchen.",
	"recent.browser": "Fortsetzen-Merker nicht im Browser gespeichert. Erneut versuchen.",
	"tool.fill": "Füllen (F) · links Farbe setzen, rechts leer markieren",
	"tool.erase": "Radierer (R) · Markierungen entfernen",
	"tool.undo": "Letzten Strich rückgängig machen (Strg+Z)",
	"tool.redo": "Zurückgenommenen Strich wiederholen (Strg+Y oder Strg+Umschalt+Z)",
	"tool.minus": "Raster verkleinern",
	"tool.plus": "Raster vergrößern",
	"colour": "Farbe {number} wählen (Taste {key}) · aktiviert Füllen",
	"coordinate": "Zeile {row} · Spalte {column}",
	"zoom.minimum": "Kleinste Zoomstufe erreicht",
	"zoom.maximum": "Größte Zoomstufe erreicht",
	"zoom.space": "Zoom durch Platz begrenzt",
	"zoom.locked": "Zoom vorübergehend gesperrt",
	"layout.space": "Zu wenig Platz",
	"clue.title": "Vollständiger Hinweis",
	"layout.clues": "Kleine / eng stehende Hinweise",
	"layout.board": "Zu wenig Platz für Raster und Hinweise. Fenster vergrößern oder UI / Rätselansicht in Einstellungen ändern.",
	"layout.stress": "UI-Testdatensatz – Rätselqualität nicht abgenommen",
	"help.check": "Falsche Einträge markieren",
	"help.reveal": "Zufälliges gefülltes Feld aufdecken",
	"help.check_left": {"one": "Fehler prüfen · {count} Einsatz übrig", "other": "Fehler prüfen · {count} Einsätze übrig"},
	"help.reveal_left": {"one": "Feld aufdecken · {count} Einsatz übrig", "other": "Feld aufdecken · {count} Einsätze übrig"},
	"help.pending": "Lokale Sicherung ausstehend.",
	"help.inactive": "Kein laufender Versuch.",
	"help.empty": "Vorrat erschöpft.",
	"help.stroke": "Zeichengeste beenden.",
	"help.blank": "Noch keine bestätigten Einträge.",
	"help.save": "Lokalen Spielstand prüfen.",
	"help.none": "Kein geeignetes Feld.",
	"check.clean": "Keine Fehler gefunden",
	"check.marked": {"one": "{count} Fehler markiert", "other": "{count} Fehler markiert"},
	"save.failed": "Speicherfehler. Bitte erneut speichern, bevor du das Spiel beendest.",
	"save.help": "Hilfe noch nicht lokal bestätigt. Sicherung erneut versuchen.",
	"save.browser": "Browserspeicher fehlgeschlagen. Nicht schließen. Speichern erneut versuchen.",
	"save.exit": "Beenden nicht möglich. Sicherung ausstehend. Erneut versuchen.",
	"save.adopt": "Backup geladen. Primärstand fehlt oder ist beschädigt. Bitte Backup übernehmen.",
	"save.renew": "Backup beschädigt. Gültiger Primärstand geladen. Bitte Backup erneuern.",
	"revision.title": "Rätsel überarbeitet",
	"revision.body": "Ein überarbeitetes Rätsel beginnt neu. Sein bisheriger Fortschritt wurde zurückgesetzt.",
	"revision.ok": "OK",
	"reset.title": "Arbeitsstand zurücksetzen?",
	"reset.body": "{name} vollständig zurücksetzen? Nur dieses Blatt wird verändert.",
	"restart.title": "Neuer Versuch?",
	"restart.body": "{name} neu beginnen? Die Bestleistung bleibt erhalten.",
	"adopt.title": "Backup übernehmen?",
	"adopt.body": "{name} – Der beschädigte oder fehlende Primärstand wird durch das gültige Backup ersetzt.",
	"renew.title": "Backup erneuern?",
	"renew.body": "{name} – Das beschädigte Backup wird aus dem gültigen Primärstand neu erstellt.",
	"view.picture": "Bild",
	"view.grid": "Raster",
	"view.name": "Abschlussansicht: Bild links, Raster rechts",
	"view.selected": "Ausgewählt: {view}",
	"replay.start": "Lösungsweg",
	"replay.partial": "Ab lokalem Stand",
	"replay.pause": "Pause",
	"replay.resume": "Fortsetzen",
	"replay.stop": "Beenden",
	"replay.previous": "Ein Zug zurück",
	"replay.next": "Ein Zug weiter",
	"replay.seek": "Zum Zug springen",
	"replay.position": "{current}/{total}",
	"rating.attempt": "Dieser Versuch",
	"rating.best": "Bestleistung",
	"rating.value": {"one": "{role}: {count} von 3 Sternen", "other": "{role}: {count} von 3 Sternen"},
}
var overrides: Dictionary = {}

func replace(locale: String, data: PackedByteArray) -> void:
	var words := {} if locale == "de" else LocalText.read_preview(data, "picross-play-preview/v1", locale)
	overrides = LocalText.overrides(words, DE)

func resolve(key: String, values: Dictionary = {}) -> String:
	return LocalText.render(overrides.get(key, DE[key]), values)

func sheet(item: RefCounted) -> String:
	return resolve("sheet", {"number":"%02d" % item.sheet_ordinal(),
		"width":item.player.width, "height":item.player.height})

func coordinates(cell: Vector2i) -> String:
	return resolve("coordinate", {"row":str(cell.y+1) if cell.y >= 0 else "–",
		"column":str(cell.x+1) if cell.x >= 0 else "–"})

func result(count: int) -> String:
	return resolve("check.clean") if count == 0 else resolve("check.marked", {"count":count})
