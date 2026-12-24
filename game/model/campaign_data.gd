extends RefCounted
## Closed reader of the campaign file. tools/campaign_data.py enforces the same
## form and rules, plus the editorial ones: planning IDs, derived miles of
## drafts and the promise that a released chapter never withdraws access.
## Dormant: only an explicit campaign caller loads the file.
const Registry = preload("res://model/content_registry.gd")
const Recent = preload("res://model/recent_puzzle.gd")
const PATH := "res://data/campaign.json"
const FORMAT := "picross-campaign-v1"
const MAX_BYTES := 2097152
const ROLES: Array[String] = ["start", "junction", "way", "goal", "master"]
const TOKEN := '[ \\t\\n]*("(?:[^"\\\\\\x00-\\x1f]|\\\\(?:["\\\\/bfnrt]|u[0-9a-fA-F]{4}))*"|-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?(?![0-9])|true|false|null|[\\[\\]{},:])'
## Minimum distance of the map contract at 1280×720 and UI 125, the tightest
## supported page. There the node frame of one page measures 452×428. A
## 55-pixel hit area stays inside it, so its centre moves over 397×373. Two centres need 55 + 8×1.25 pixels on at least one axis.
const TRAVEL := Vector2(397, 373)
const SPACING := 65.0

static func load_file(path: String = PATH) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null: return _rejected("json", "", "", "missing or unreadable campaign file")
	if file.get_length() > MAX_BYTES: return _rejected("json", "", "", "more than 2 MiB")
	var puzzles := {}
	for entry: Dictionary in Registry.entries(): puzzles[entry.id] = entry.visible
	return decode(file.get_buffer(file.get_length()), puzzles)

## `puzzles` maps every registered ID to its visibility.
static func decode(raw: PackedByteArray, puzzles: Dictionary) -> Dictionary:
	var parsed := parse(raw, MAX_BYTES)
	if not parsed.valid: return _rejected("json", "", "", "not strict UTF-8 JSON with LF")
	var issue := validate(parsed.value, puzzles)
	if not issue.is_empty(): return issue
	return {"error":"", "rule":"", "chapters":parsed.value.chapters}

static func released(chapters: Array) -> Array:
	return chapters.filter(func(chapter: Dictionary) -> bool: return chapter.status == "released")

## Strict JSON. Godot's parser alone also accepts trailing commas and more.
static func parse(raw: PackedByteArray, limit: int) -> Dictionary:
	var failed := {"valid":false, "value":null}
	if raw.is_empty() or raw.size() > limit or raw.has(13) or raw.has(0): return failed
	if not Recent.valid_utf8(raw): return failed
	var text := raw.get_string_from_utf8()
	if text.to_utf8_buffer() != raw: return failed
	var token := RegEx.create_from_string(TOKEN)
	var end := text.rstrip(" \t\n").length()
	var position := 0
	var previous := ""
	while position < end:
		var found := token.search(text, position)
		if found == null or found.get_start() != position: return failed
		var current := found.get_string(1)
		if previous == "," and current in ["]", "}"]: return failed
		previous = current
		position = found.get_end()
	if not Registry.unique_keys(text): return failed
	var parser := JSON.new()
	if parser.parse(text) != OK: return failed
	return {"valid":true, "value":parser.data}

static func valid_id(value: Variant, limit: int = 48) -> bool:
	if not value is String or value.is_empty() or value.length() > limit: return false
	if not value[0] in "abcdefghijklmnopqrstuvwxyz": return false
	for letter: String in value:
		if not letter in "abcdefghijklmnopqrstuvwxyz0123456789-": return false
	return true

static func _rejected(rule: String, chapter: String, subject: String, text: String) -> Dictionary:
	return {"error":"Campaign %s · %s · %s: %s" % [chapter if chapter else "-", subject if subject else "-", rule, text],
		"rule":rule, "chapters":[]}

static func _fields(value: Variant, expected: Array) -> bool:
	return value is Dictionary and value.size() == expected.size() and value.has_all(expected)

static func _unit(value: Variant) -> bool:
	return (value is int or value is float) and value >= 0 and value <= 1

## Empty when valid, otherwise the first violation.
static func validate(raw: Variant, puzzles: Dictionary) -> Dictionary:
	if not _fields(raw, ["format", "chapters"]) or not raw.format is String or raw.format != FORMAT or not raw.chapters is Array:
		return _rejected("form", "", "", "expected exactly format and chapters")
	# Check the closed form of the whole file before any rule reads it.
	for chapter: Variant in raw.chapters:
		var issue := _chapter_form(chapter)
		if not issue.is_empty(): return issue
	var seen := {}
	var junctions := {}
	var ids := {}
	var drafted := {}
	var bonus := false
	for chapter: Dictionary in raw.chapters:
		if ids.has(chapter.id): return _rejected("ids", chapter.id, "", "duplicate chapter ID")
		ids[chapter.id] = true
		if chapter.kind == "bonus": bonus = true
		elif bonus: return _rejected("order", chapter.id, "", "geographic chapters come before bonus chapters")
		if chapter.status == "draft": drafted[chapter.kind] = true
		elif chapter.map == null: return _rejected("release", chapter.id, "", "a released chapter needs a map")
		elif drafted.has(chapter.kind): return _rejected("release", chapter.id, "", "a draft of the same kind comes first")
		for node: Dictionary in chapter.nodes:
			if not puzzles.get(node.puzzle, false): return _rejected("puzzle", chapter.id, node.puzzle, "not registered and visible")
			if seen.has(node.puzzle): return _rejected("puzzle", chapter.id, node.puzzle, "used more than once")
			seen[node.puzzle] = true
		for junction: Dictionary in chapter.junctions:
			if junctions.has(junction.id): return _rejected("ids", chapter.id, junction.id, "duplicate junction ID")
			junctions[junction.id] = true
		var issue := _network(chapter)
		if not issue.is_empty(): return issue
	return {}

static func _chapter_form(chapter: Variant) -> Dictionary:
	if not _fields(chapter, ["id", "kind", "status", "map", "nodes", "junctions"]) or not valid_id(chapter.id, 64):
		return _rejected("form", "", "", "invalid chapter ID or fields")
	if not chapter.kind is String or not chapter.kind in ["geographic", "bonus"] or not chapter.status is String or not chapter.status in ["draft", "released"]:
		return _rejected("form", chapter.id, "", "invalid kind or status")
	if chapter.map != null and not valid_id(chapter.map, 64) or not chapter.nodes is Array or not chapter.junctions is Array:
		return _rejected("form", chapter.id, "", "invalid map, nodes or junctions")
	for node: Variant in chapter.nodes:
		if not _fields(node, ["puzzle", "role", "miles", "gate", "after", "at"]) or not node.puzzle is String or node.puzzle.is_empty():
			return _rejected("form", chapter.id, "", "invalid node puzzle or fields")
		if not node.role is String or not node.role in ROLES or not Registry.bounded_integer(node.miles, 1, 3) or not Registry.bounded_integer(node.gate, 0, 90):
			return _rejected("form", chapter.id, node.puzzle, "invalid role, miles or gate")
		if not node.after is Array or not node.after.all(func(id: Variant) -> bool: return id is String):
			return _rejected("form", chapter.id, node.puzzle, "invalid predecessors")
		if not _fields(node.at, ["side", "x", "y"]) or not node.at.side is String or not node.at.side in ["left", "right"] or not _unit(node.at.x) or not _unit(node.at.y):
			return _rejected("form", chapter.id, node.puzzle, "invalid position")
	for junction: Variant in chapter.junctions:
		if not _fields(junction, ["id", "puzzle", "arms"]) or not valid_id(junction.id) or not junction.puzzle is String:
			return _rejected("form", chapter.id, "", "invalid junction ID or fields")
		if not junction.arms is Array or not junction.arms.size() in [2, 3]:
			return _rejected("form", chapter.id, junction.id, "a junction has two or three arms")
		for arm: Variant in junction.arms:
			if not _fields(arm, ["id", "entry", "sign"]) or not valid_id(arm.id) or not arm.entry is String or not (arm.sign == null or arm.sign is String and arm.sign in ["familiar", "rare"]):
				return _rejected("form", chapter.id, junction.id, "invalid arm")
	return {}

static func _network(chapter: Dictionary) -> Dictionary:
	var nodes := {}
	var roles := {}
	for node: Dictionary in chapter.nodes:
		nodes[node.puzzle] = node
		roles[node.role] = true
	for role: String in ["start", "junction", "goal"]:
		if not roles.has(role): return _rejected("roles", chapter.id, "", "missing role " + role)
	var successors := {}
	var masters := {}
	for node: Dictionary in chapter.nodes:
		if node.after.is_empty() != (node.role == "start"): return _rejected("after", chapter.id, node.puzzle, "only a start has no predecessor")
		var own := {}
		for id: String in node.after:
			if own.has(id) or not nodes.has(id): return _rejected("after", chapter.id, node.puzzle, "repeated or foreign predecessor")
			if nodes[id].role == "master": return _rejected("after", chapter.id, node.puzzle, "a master has no successor")
			if nodes[id].role == "goal" and node.role != "master": return _rejected("after", chapter.id, node.puzzle, "only a master follows a goal")
			own[id] = true
			if not successors.has(id): successors[id] = []
			successors[id].append(node.puzzle)
		if node.role == "master":
			if node.after.size() != 1 or nodes[node.after[0]].role != "goal": return _rejected("after", chapter.id, node.puzzle, "a master follows exactly one goal")
			if masters.has(node.after[0]): return _rejected("after", chapter.id, node.puzzle, "a goal has only one master")
			masters[node.after[0]] = true
		if (node.gate > 0) != (node.role in ["goal", "master"]): return _rejected("gate", chapter.id, node.puzzle, "exactly goals and masters have a gate")
	var looped := _cycle(chapter.nodes, successors)
	if not looped.is_empty(): return _rejected("after", chapter.id, looped, "cycle")
	var issue := _junctions(chapter, nodes, successors)
	if not issue.is_empty(): return issue
	var closed := _unreachable(chapter.nodes)
	if not closed.is_empty(): return _rejected("reach", chapter.id, closed, "stays closed after all other regular puzzles")
	for index: int in chapter.nodes.size():
		for other: int in index:
			var a: Dictionary = chapter.nodes[index].at
			var b: Dictionary = chapter.nodes[other].at
			if a.side == b.side and absf(a.x - b.x) * TRAVEL.x < SPACING and absf(a.y - b.y) * TRAVEL.y < SPACING:
				return _rejected("distance", chapter.id, chapter.nodes[index].puzzle, "too close to " + chapter.nodes[other].puzzle)
	return {}

static func _cycle(nodes: Array, successors: Dictionary) -> String:
	var waiting := {}
	var ready: Array = []
	for node: Dictionary in nodes:
		waiting[node.puzzle] = node.after.size()
		if node.after.is_empty(): ready.append(node.puzzle)
	while not ready.is_empty():
		var id: String = ready.pop_back()
		waiting.erase(id)
		for next: String in successors.get(id, []):
			waiting[next] -= 1
			if waiting[next] == 0: ready.append(next)
	return "" if waiting.is_empty() else str(waiting.keys()[0])

static func _junctions(chapter: Dictionary, nodes: Dictionary, successors: Dictionary) -> Dictionary:
	var rows := {}
	for junction: Dictionary in chapter.junctions:
		if nodes.get(junction.puzzle, {}).get("role") != "junction" or rows.has(junction.puzzle):
			return _rejected("junction", chapter.id, junction.id, "needs its own junction node")
		rows[junction.puzzle] = true
		var arms := {}
		var entries := {}
		for arm: Dictionary in junction.arms:
			if arms.has(arm.id): return _rejected("ids", chapter.id, junction.id, "duplicate arm ID")
			arms[arm.id] = true
			if entries.has(arm.entry) or nodes.get(arm.entry, {}).get("after") != [junction.puzzle]:
				return _rejected("junction", chapter.id, arm.entry, "an arm entry follows exactly its own junction")
			entries[arm.entry] = true
		if successors.get(junction.puzzle, []).size() != entries.size():
			return _rejected("junction", chapter.id, junction.id, "every successor of a junction is an arm")
	for node: Dictionary in chapter.nodes:
		if node.role == "junction" and not rows.has(node.puzzle): return _rejected("junction", chapter.id, node.puzzle, "junction without arms")
	return {}

## Solve every open regular puzzle until nothing opens. Access only grows, so
## the order does not matter and an empty result excludes every dead end.
static func _unreachable(nodes: Array) -> String:
	var solved := {}
	var miles := 0
	var grown := true
	while grown:
		grown = false
		for node: Dictionary in nodes:
			if node.role == "master" or solved.has(node.puzzle) or not open_node(node, solved, miles): continue
			solved[node.puzzle] = true
			miles += int(node.miles)
			grown = true
	for node: Dictionary in nodes:
		if not solved.has(node.puzzle) and not open_node(node, solved, miles): return node.puzzle
	return ""

## Path and gate of one node in an open chapter.
static func open_node(node: Dictionary, solved: Dictionary, miles: int) -> bool:
	return (node.after.is_empty() or node.after.any(func(id: String) -> bool: return solved.has(id))) and miles >= node.gate
