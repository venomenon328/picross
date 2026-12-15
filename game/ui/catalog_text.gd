extends RefCounted
## Local catalog vocabulary. Overrides belong to one catalog instance.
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
var overrides: Dictionary = {}

func resolve(key: String) -> String:
	var value: String = overrides.get(key, "")
	return DE[key] if value.strip_edges().is_empty() else value

func statuses() -> Array[String]:
	return [resolve("status.new"), resolve("status.started"), resolve("status.solved"), resolve("status.invalid")]

func filters() -> Array[String]:
	var result: Array[String] = []
	for id: String in Filter.STATUSES: result.append(resolve(FILTER_KEYS[id]))
	return result

func sheet(number: int) -> String:
	return resolve("sheet").replace("{number}", "%02d" % number)
