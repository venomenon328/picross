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
	"colour": "{name} wählen (Taste {key}) · aktiviert Füllen",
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

# The ordered display-only reference samples match editor_cli._references().
# Coordinates are Oklab rounded to millionths for a stable nearest-name rule.
# The first reference wins an equal squared distance; RGB never changes.
const COLOUR_REFERENCES := {
	"colour.black": Vector3i(0, 0, 0), # 000000
	"colour.charcoal": Vector3i(331679, -1681, -4152), # 343638
	"colour.dark-grey": Vector3i(431281, 0, 0), # 505050
	"colour.grey": Vector3i(599871, 0, 0), # 808080
	"colour.silver-grey": Vector3i(798372, 0, 0), # bdbdbd
	"colour.light-grey": Vector3i(900601, 0, 0), # dedede
	"colour.white": Vector3i(1000000, 0, 0), # ffffff
	"colour.cream": Vector3i(969247, 1776, 34750), # fff4db
	"colour.chocolate": Vector3i(343574, 46102, 44124), # 542d1c
	"colour.brown": Vector3i(506259, 64447, 77214), # 92522b
	"colour.ochre": Vector3i(671304, 33339, 118580), # c28930
	"colour.sand": Vector3i(833092, 12896, 61028), # dfc49b
	"colour.burgundy": Vector3i(375679, 129332, 21145), # 761532
	"colour.carmine": Vector3i(509025, 192033, 70108), # bf0030
	"colour.red": Vector3i(627955, 224863, 125846), # ff0000
	"colour.brick": Vector3i(551741, 119515, 77508), # b64c37
	"colour.coral": Vector3i(717424, 154032, 86856), # ff715f
	"colour.salmon": Vector3i(780601, 101906, 60644), # fa9a89
	"colour.peach": Vector3i(861866, 49934, 71174), # ffc39b
	"colour.orange": Vector3i(742636, 101583, 150667), # ff8700
	"colour.gold": Vector3i(842181, 16327, 171932), # ffc000
	"colour.yellow": Vector3i(967983, -71369, 198570), # ffff00
	"colour.light-yellow": Vector3i(963751, -30771, 115938), # fff896
	"colour.olive": Vector3i(580665, -42812, 119116), # 808000
	"colour.lime": Vector3i(884293, -99667, 122477), # b8ed77
	"colour.yellow-green": Vector3i(777364, -116641, 146773), # 92cc30
	"colour.green": Vector3i(519752, -140302, 107676), # 008000
	"colour.bright-green": Vector3i(866440, -233888, 179498), # 00ff00
	"colour.forest": Vector3i(392499, -80022, 45395), # 16532a
	"colour.emerald": Vector3i(543396, -117325, 46359), # 008553
	"colour.mint": Vector3i(872127, -100588, 37641), # 94ebbc
	"colour.teal": Vector3i(451268, -71682, -27381), # 006267
	"colour.turquoise": Vector3i(753413, -123541, -16465), # 27c8bd
	"colour.cyan": Vector3i(905399, -149444, -39398), # 00ffff
	"colour.light-blue": Vector3i(880494, -40514, -56281), # abe0ff
	"colour.sky": Vector3i(745663, -64473, -104412), # 58b7f1
	"colour.steel": Vector3i(570277, -38169, -76268), # 487da6
	"colour.blue-grey": Vector3i(593026, -2137, -37099), # 747e95
	"colour.dark-blue-grey": Vector3i(401015, 2355, -29013), # 434758
	"colour.navy": Vector3i(305346, -18283, -74855), # 122f55
	"colour.dark-blue": Vector3i(271150, -19470, -186877), # 000080
	"colour.blue": Vector3i(452014, -32457, -311528), # 0000ff
	"colour.royal": Vector3i(513151, -5434, -206581), # 3855db
	"colour.indigo": Vector3i(334853, 89229, -154951), # 480082
	"colour.violet": Vector3i(520005, 133594, -176844), # 8b31c9
	"colour.lilac": Vector3i(757024, 74928, -88444), # c79be7
	"colour.lavender": Vector3i(898104, 22727, -50016), # dfd7ff
	"colour.aubergine": Vector3i(350190, 87242, -30713), # 592449
	"colour.magenta": Vector3i(701674, 274566, -169156), # ff00ff
	"colour.pink": Vector3i(667633, 222506, -6364), # f74493
	"colour.rose": Vector3i(871757, 77993, -9262), # ffc0d9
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

func colour_name(rgb: Color) -> String:
	var lab := _oklab(rgb)
	var best := ""
	var distance: int = 0
	for key: String in COLOUR_REFERENCES:
		var delta: Vector3i = lab - COLOUR_REFERENCES[key]
		# Scalar integer products (64 bit), not Vector3i.length_squared().
		var squared: int = delta.x*delta.x + delta.y*delta.y + delta.z*delta.z
		if best.is_empty() or squared < distance:
			best = key
			distance = squared
	return resolve(best)

func colour(rgb: Color, key: int) -> String:
	return resolve("colour", {"name":colour_name(rgb), "key":key})
