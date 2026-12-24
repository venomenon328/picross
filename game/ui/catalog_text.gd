extends RefCounted
## Local catalog vocabulary. Overrides belong to one catalog instance.
const LocalText = preload("res://ui/local_text.gd")
const Registry = preload("res://model/content_registry.gd")
const Filter = preload("res://model/catalog_filter.gd")
const DE := {
	"status.new":"Neu", "status.started":"Begonnen", "status.solved":"Gelöst", "status.invalid":"Ungültig",
	"filter.all":"Alle", "filter.open":"Noch offen", "filter.improve":"Sterne verbessern",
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
	"filter.all_categories": "Alle Kategorien",
	"filter.matches": {"one": "{count} Treffer", "other": "{count} Treffer"},
	"filter.relax.category": {"one": "Alle Kategorien · {count} Treffer", "other": "Alle Kategorien · {count} Treffer"},
	"filter.relax.status": {"one": "Alle Status · {count} Treffer", "other": "Alle Status · {count} Treffer"},
	"filter.relax.mode": {"one": "Alle Modi · {count} Treffer", "other": "Alle Modi · {count} Treffer"},
	"filter.relax.difficulty": {"one": "Ohne Stufengrenzen · {count} Treffer", "other": "Ohne Stufengrenzen · {count} Treffer"},
	"filter.relax.width": {"one": "Ohne Breitenlimit · {count} Treffer", "other": "Ohne Breitenlimit · {count} Treffer"},
	"filter.relax.height": {"one": "Ohne Höhenlimit · {count} Treffer", "other": "Ohne Höhenlimit · {count} Treffer"},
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
	"save.invalid": "{sheet}: Speicherdaten ungültig.",
	"save.show": "Betroffenes Blatt zeigen",
	"save.return": "Zurück zur vorherigen Ansicht",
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
	"nav.map": "Karte",
	"nav.catalog": "Katalog",
	"campaign.miles": "{earned} von {available} Meilen",
	"campaign.value": {"one":"{level} · {count} Meile","other":"{level} · {count} Meilen"},
	"campaign.travel": "Weiterreise: Löse ein Ziel. Ziele öffnen ab {required} Meilen.",
	"campaign.travelled": "Ziel erreicht. Die Weiterreise ist offen.",
	"campaign.lock.path": "Gesperrt: Löse zuerst ein Rätsel auf dem Weg hierher ({current} von {required}).",
	"campaign.lock.miles": "Gesperrt: {current} von {required} Meilen in diesem Kapitel.",
	"campaign.lock.goal": "Gesperrt: Löse zuerst ein Ziel in „{chapter}“ ({current} von {required}).",
	"campaign.lock.tour": "Gesperrt: Schließe zuerst die Weltreise ab ({current} von {required}).",
	"campaign.lock.stars": "Gesperrt: {current} von {required} Sternen.",
	"campaign.sign.familiar": "vertraut",
	"campaign.sign.rare": "selten gezeichnet",
	"campaign.bonus.prompt": "{current} Sterne: Wähle ein Bonuskapitel. Das andere öffnet ab {required} Sternen.",
	"campaign.bonus.title": "Bonuskapitel wählen",
	"campaign.bonus.body": "Möchtest du „{chapter}“ als erstes Bonuskapitel öffnen? Die Wahl ist endgültig. Das andere Bonuskapitel öffnet ab {required} Sternen.",
	"campaign.bonus.confirm": "Kapitel öffnen",
	"campaign.error": "Kampagnendaten konnten nicht geladen werden. Bitte prüfe die Spieldateien.",
	"campaign.refused.time": "Kampagnen-Testmodus und Zeit-Testmodus lassen sich nicht zusammen starten. Starte das Spiel mit nur einem der beiden Parameter.",
	"campaign.refused.name": "Der Name des Kampagnen-Testprofils ist ungültig. Erlaubt sind 1 bis 32 Kleinbuchstaben, Ziffern und Bindestriche. Das erste Zeichen ist kein Bindestrich.",
	"chapter.nordeuropa": "Nordeuropa",
	"chapter.westeuropa": "Westeuropa",
	"chapter.mitteleuropa": "Mitteleuropa",
	"chapter.suedeuropa": "Südeuropa",
	"chapter.osteuropa": "Osteuropa",
	"chapter.nordafrika": "Nordafrika und Arabien",
	"chapter.afrika-suedlich-sahara": "Subsahara-Afrika",
	"chapter.west-zentralasien": "West- und Zentralasien",
	"chapter.suedasien-himalaya": "Südasien und Himalaya",
	"chapter.suedostasien-festland": "Südostasien – Festland",
	"chapter.suedostasien-inselwelten": "Südostasien – Inselwelten",
	"chapter.japan": "Japan",
	"chapter.china-korea-mongolei": "China, Korea und Mongolei",
	"chapter.ozeanien-pazifik": "Ozeanien und Pazifik",
	"chapter.nordamerika": "Nordamerika",
	"chapter.mittelamerika-karibik": "Mittelamerika und Karibik",
	"chapter.suedamerika": "Südamerika",
	"chapter.fantasy": "Fantasy",
	"chapter.science-fiction-alienwelten": "Science Fiction & Alienwelten",
	"chapter.example-coast": "Beispiel: Küstenpfad",
	"chapter.example-hills": "Beispiel: Hügelland",
	"best": {"one":"Bestleistung: {count} Stern von 3","other":"Bestleistung: {count} Sterne von 3"},
}
const FILTER_KEYS := {
	"all":"filter.all", "open":"filter.open", "new":"status.new", "started":"status.started", "solved":"status.solved",
	"improve":"filter.improve",
}
var _overrides: Dictionary = {}
var _names: Dictionary[String, String] = {}
var _motifs: Dictionary = {}
static var invalid_name := RegEx.create_from_string(r"[\t\n\x7f-\x9f\x{2028}\x{2029}]")

var _locale := "de"

func replace(locale: String, data: PackedByteArray, names: PackedByteArray = PackedByteArray(),
		motifs: PackedByteArray = PackedByteArray()) -> void:
	_locale = locale
	_overrides = {}
	_names.clear()
	_motifs = {}
	if locale == "de": return
	_motifs = LocalText.read_preview(motifs, "picross-names-preview/v1", locale)
	var messages := LocalText.read_preview(data, "picross-catalog-preview/v1", locale)
	_overrides = LocalText.overrides(messages, DE)
	var translated := LocalText.read_preview(names, "picross-categories-preview/v1", locale)
	for category: Dictionary in Registry.categories():
		var name: Variant = translated.get(category.id)
		if LocalText.valid_text(name): _names[category.id] = name

# Only called after checking the slot and the player's earned reveal.
func earned_name(id: String, german: String) -> String:
	var row: Variant = _motifs.get(id)
	if not row is Dictionary or row.size() != 2 or not row.get("source") is String: return german
	if row.source != ("puzzle." + id + ".name\n" + german).sha256_text(): return german
	if not LocalText.valid_text(row.get("text")) or row.text.length() > 128: return german
	return german if invalid_name.search(row.text) != null else row.text

func category_name(category: Dictionary) -> String:
	return _names.get(category.id, category.name)

func resolve(key: String, values: Dictionary = {}) -> String:
	return LocalText.render(_overrides[key], values, _locale) if _overrides.has(key) else LocalText.render(DE[key], values)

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
