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
	"colour": "{name} ({key})",
	"colour.black": "Schwarz",
	"colour.charcoal": "Anthrazit",
	"colour.dark-grey": "Dunkelgrau",
	"colour.grey": "Grau",
	"colour.silver-grey": "Silbergrau",
	"colour.light-grey": "Hellgrau",
	"colour.white": "Weiß",
	"colour.cream": "Cremeweiß",
	"colour.chocolate": "Schokobraun",
	"colour.brown": "Braun",
	"colour.ochre": "Ocker",
	"colour.sand": "Sandbeige",
	"colour.burgundy": "Bordeauxrot",
	"colour.carmine": "Karminrot",
	"colour.red": "Rot",
	"colour.brick": "Ziegelrot",
	"colour.coral": "Korallenrot",
	"colour.salmon": "Lachsrosa",
	"colour.peach": "Pfirsich",
	"colour.orange": "Orange",
	"colour.gold": "Goldgelb",
	"colour.yellow": "Gelb",
	"colour.light-yellow": "Hellgelb",
	"colour.olive": "Olivgrün",
	"colour.lime": "Lindgrün",
	"colour.yellow-green": "Gelbgrün",
	"colour.green": "Grün",
	"colour.bright-green": "Leuchtgrün",
	"colour.forest": "Waldgrün",
	"colour.emerald": "Smaragdgrün",
	"colour.mint": "Mintgrün",
	"colour.teal": "Petrol",
	"colour.turquoise": "Türkis",
	"colour.cyan": "Cyan",
	"colour.light-blue": "Hellblau",
	"colour.sky": "Himmelblau",
	"colour.steel": "Stahlblau",
	"colour.blue-grey": "Blaugrau",
	"colour.dark-blue-grey": "Dunkles Blaugrau",
	"colour.navy": "Marineblau",
	"colour.dark-blue": "Dunkelblau",
	"colour.blue": "Blau",
	"colour.royal": "Königsblau",
	"colour.indigo": "Indigo",
	"colour.violet": "Violett",
	"colour.lilac": "Flieder",
	"colour.lavender": "Lavendel",
	"colour.aubergine": "Aubergine",
	"colour.magenta": "Magenta",
	"colour.pink": "Pink",
	"colour.rose": "Rosa",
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

var _locale := "de"

func replace(locale: String, data: PackedByteArray) -> void:
	_locale = locale
	var words := {} if locale == "de" else LocalText.read_preview(data, "picross-play-preview/v1", locale)
	overrides = LocalText.overrides(words, DE)

func resolve(key: String, values: Dictionary = {}) -> String:
	return LocalText.render(overrides[key], values, _locale) if overrides.has(key) else LocalText.render(DE[key], values)

func sheet(item: RefCounted) -> String:
	return resolve("sheet", {"number":"%02d" % item.sheet_ordinal(),
		"width":item.player.width, "height":item.player.height})

func coordinates(cell: Vector2i) -> String:
	return resolve("coordinate", {"row":str(cell.y+1) if cell.y >= 0 else "–",
		"column":str(cell.x+1) if cell.x >= 0 else "–"})

func result(count: int) -> String:
	return resolve("check.clean") if count == 0 else resolve("check.marked", {"count":count})

# The ordered display-only reference samples match editor_cli._references().
# Coordinates are Oklab rounded to millionths for a stable nearest-name rule.
# The first reference wins an equal squared distance; RGB never changes.
const COLOUR_SAMPLES := {
	"colour.black": Color("000000"),
	"colour.charcoal": Color("343638"),
	"colour.dark-grey": Color("505050"),
	"colour.grey": Color("808080"),
	"colour.silver-grey": Color("bdbdbd"),
	"colour.light-grey": Color("dedede"),
	"colour.white": Color("ffffff"),
	"colour.cream": Color("fff4db"),
	"colour.chocolate": Color("542d1c"),
	"colour.brown": Color("92522b"),
	"colour.ochre": Color("c28930"),
	"colour.sand": Color("dfc49b"),
	"colour.burgundy": Color("761532"),
	"colour.carmine": Color("bf0030"),
	"colour.red": Color("ff0000"),
	"colour.brick": Color("b64c37"),
	"colour.coral": Color("ff715f"),
	"colour.salmon": Color("fa9a89"),
	"colour.peach": Color("ffc39b"),
	"colour.orange": Color("ff8700"),
	"colour.gold": Color("ffc000"),
	"colour.yellow": Color("ffff00"),
	"colour.light-yellow": Color("fff896"),
	"colour.olive": Color("808000"),
	"colour.lime": Color("b8ed77"),
	"colour.yellow-green": Color("92cc30"),
	"colour.green": Color("008000"),
	"colour.bright-green": Color("00ff00"),
	"colour.forest": Color("16532a"),
	"colour.emerald": Color("008553"),
	"colour.mint": Color("94ebbc"),
	"colour.teal": Color("006267"),
	"colour.turquoise": Color("27c8bd"),
	"colour.cyan": Color("00ffff"),
	"colour.light-blue": Color("abe0ff"),
	"colour.sky": Color("58b7f1"),
	"colour.steel": Color("487da6"),
	"colour.blue-grey": Color("747e95"),
	"colour.dark-blue-grey": Color("434758"),
	"colour.navy": Color("122f55"),
	"colour.dark-blue": Color("000080"),
	"colour.blue": Color("0000ff"),
	"colour.royal": Color("3855db"),
	"colour.indigo": Color("480082"),
	"colour.violet": Color("8b31c9"),
	"colour.lilac": Color("c79be7"),
	"colour.lavender": Color("dfd7ff"),
	"colour.aubergine": Color("592449"),
	"colour.magenta": Color("ff00ff"),
	"colour.pink": Color("f74493"),
	"colour.rose": Color("ffc0d9"),
}

static func _linear(channel: float) -> float:
	var srgb := roundi(channel * 255.0) / 255.0
	return srgb / 12.92 if srgb <= 0.04045 else pow((srgb + 0.055) / 1.055, 2.4)

static func _oklab(rgb: Color) -> Vector3i:
	var r := _linear(rgb.r)
	var g := _linear(rgb.g)
	var b := _linear(rgb.b)
	var l := pow(0.4122214708*r + 0.5363325363*g + 0.0514459929*b, 1.0/3.0)
	var m := pow(0.2119034982*r + 0.6806995451*g + 0.1073969566*b, 1.0/3.0)
	var s := pow(0.0883024619*r + 0.2817188376*g + 0.6299787005*b, 1.0/3.0)
	return Vector3i(
		roundi((0.2104542553*l + 0.7936177850*m - 0.0040720468*s) * 1000000.0),
		roundi((1.9779984951*l - 2.4285922050*m + 0.4505937099*s) * 1000000.0),
		roundi((0.0259040371*l + 0.7827717662*m - 0.8086757660*s) * 1000000.0))

static func _references() -> Dictionary[String, Vector3i]:
	var result: Dictionary[String, Vector3i] = {}
	for key: String in COLOUR_SAMPLES:
		result[key] = _oklab(COLOUR_SAMPLES[key])
	return result

static var colour_references := _references()

func colour_name(rgb: Color) -> String:
	var lab := _oklab(rgb)
	var best := ""
	var distance: int = 0
	for key: String in colour_references:
		var delta: Vector3i = lab - colour_references[key]
		# Scalar integer products (64 bit), not Vector3i.length_squared().
		var squared: int = delta.x*delta.x + delta.y*delta.y + delta.z*delta.z
		if best.is_empty() or squared < distance:
			best = key
			distance = squared
	return resolve(best)

func colour(rgb: Color, key: int) -> String:
	# Some languages store the names in lower case. The caption starts with one.
	var caption := resolve("colour", {"name":colour_name(rgb), "key":key})
	return caption.left(1).to_upper() + caption.substr(1)
