extends RefCounted
## KAMP-D: chapters, access and current chapter of the open campaign profile.
## Exists only in the campaign test mode. Nothing here depends on a chapter ID.
const Data = preload("res://model/campaign_data.gd")
const Access = preload("res://model/campaign_access.gd")
const State = preload("res://model/catalog_state.gd")
const Registry = preload("res://model/content_registry.gd")
## Neutral example chapters, shown only while the campaign file has none.
const EXAMPLE := "res://data/campaign-example.json"
## Tests replace the campaign file.
static var source := ""
var app: Control
var chapters: Array = []
var error := ""
var access := {}
var chapter_id := ""
## Puzzles opened by a completion since the map was last left.
var opened := {}
## A completion waits for its confirmed local version before access grows.
var dirty := true

func _init(owner: Control) -> void:
	app = owner
	var found := Data.load_file(source if not source.is_empty() else Data.PATH)
	if source.is_empty() and found.error.is_empty() and found.chapters.is_empty(): found = Data.load_file(EXAMPLE)
	error = found.error
	chapters = found.chapters
	if not error.is_empty(): push_warning(error)

## Derive access from the confirmed slots. An unconfirmed profile keeps the
## last result: access never shrinks and never runs ahead of the saved state.
func update() -> bool:
	var profile: RefCounted = app.account_profile
	if not error.is_empty() or profile == null or app.sessions.is_empty() or not profile.flush_confirmed(): return false
	var choices: RefCounted = profile.open_campaign_choices(chapters)
	if choices == null: return false
	dirty = false
	var states := {}
	for id: String in app.session_indices: states[id] = facts(id)
	var next := Access.evaluate(chapters, Access.progress(states, true), choices.record)
	if next == access: return false
	for id: String in next.nodes:
		if next.nodes[id].state != "open": opened.erase(id)
		elif not access.is_empty() and access.nodes[id].state == "locked": opened[id] = true
	access = next
	if not chapter_id in pages(): chapter_id = _first_chapter()
	return true

func facts(id: String) -> State:
	var index: int = app.session_indices[id]
	return State.new(app.sessions[index], app.slot_status[index], app.slot_errors[index])

func accessible(id: String) -> bool:
	return access.get("nodes", {}).get(id, {}).get("state", "locked") != "locked"

## Every open chapter and the next locked one. Later chapters stay unreachable.
func pages() -> Array[String]:
	var result: Array[String] = []
	var locked := false
	for row: Dictionary in access.get("chapters", []):
		if not row.open and locked: continue
		locked = locked or not row.open
		result.append(row.id)
	return result

func _first_chapter() -> String:
	var recent: String = app.recent_id()
	if access.nodes.has(recent): return access.nodes[recent].chapter
	var furthest := ""
	for row: Dictionary in access.chapters:
		if row.open: furthest = row.id
	return furthest

func turn(page: int) -> void:
	var available := pages()
	if page >= 0 and page < available.size(): chapter_id = available[page]

func chapter() -> Dictionary:
	for value: Dictionary in chapters:
		if value.id == chapter_id: return value
	return {}

func row() -> Dictionary:
	for value: Dictionary in access.get("chapters", []):
		if value.id == chapter_id: return value
	return {}

## The bonus page offers these chapters instead of the map of a locked one.
func offers() -> Array[String]:
	var result: Array[String] = []
	if row().get("lock", {}).get("condition") != "choice": return result
	for value: Dictionary in access.chapters:
		if value.kind == "bonus": result.append(value.id)
	return result

func choose_bonus(id: String) -> bool:
	if not app.account_profile.choose_campaign_bonus(id, access): return false
	chapter_id = id
	dirty = true
	update()
	return true

func leave() -> void:
	opened.clear()

## The gate of the first reachable goal, for the condition for travelling on.
func goal_gate() -> int:
	var result := 90
	for node: Dictionary in chapter().nodes:
		if node.role == "goal": result = mini(result, int(node.gate))
	return result
