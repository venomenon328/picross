extends RefCounted
## Pure access model. Everything follows from the given chapters, the ever
## solved puzzles with their best stars and the recorded bonus choice. It reads
## no files and stores nothing.
const Data = preload("res://model/campaign_data.gd")
const State = preload("res://model/catalog_state.gd")
const FIRST_BONUS := 330
const EVERY_BONUS := 420

## Best stars by puzzle ID from the catalog projection, or null while the
## profile has no confirmed local slots. A blocked slot counts as unsolved.
static func progress(states: Dictionary, confirmed: bool) -> Variant:
	if not confirmed: return null
	var result := {}
	for id: String in states:
		var state: State = states[id]
		if state.earned: result[id] = state.stars
	return result

## `stars` holds exactly the ever solved puzzles. Without it the result is empty.
static func evaluate(chapters: Array, stars: Variant, choices: Dictionary = {}) -> Dictionary:
	if not stars is Dictionary: return {}
	var result := {"chapters":[], "nodes":{}, "tour":{}}
	var totals := {"solved":0, "puzzles":0, "stars":0}
	for chapter: Dictionary in chapters:
		var row := _summary(chapter, stars)
		result.chapters.append(row)
		totals.solved += row.solved
		totals.puzzles += row.puzzles
		totals.stars += row.stars
	var last := {}
	for row: Dictionary in result.chapters:
		if row.kind != "geographic": continue
		# A chapter with a solved puzzle was visited and stays open.
		row.open = last.is_empty() or last.goal or row.solved > 0
		if not row.open: row.lock = _lock("goal", 0, 1, last.id)
		last = row
	var toured: bool = not last.is_empty() and last.goal
	var bonus := _bonus(result.chapters, toured, totals.stars, choices.get("bonus"))
	result.tour = {"completed":toured, "all_solved":totals.puzzles > 0 and totals.solved == totals.puzzles,
		"all_stars":totals.puzzles > 0 and totals.stars == 3 * int(totals.puzzles),
		"solved":totals.solved, "puzzles":totals.puzzles, "stars":totals.stars, "bonus":bonus}
	for index: int in chapters.size():
		var row: Dictionary = result.chapters[index]
		for node: Dictionary in chapters[index].nodes:
			result.nodes[node.puzzle] = _node(node, row, stars)
	return result

static func _lock(condition: String, current: int, required: int, chapter: String = "") -> Dictionary:
	return {"condition":condition, "current":current, "required":required, "chapter":chapter}

static func _summary(chapter: Dictionary, stars: Dictionary) -> Dictionary:
	var row := {"id":chapter.id, "kind":chapter.kind, "open":false, "lock":{}, "miles":0, "miles_available":0,
		"solved":0, "puzzles":chapter.nodes.size(), "stars":0, "goal":false}
	for node: Dictionary in chapter.nodes:
		row.miles_available += int(node.miles)
		if not stars.has(node.puzzle): continue
		row.miles += int(node.miles)
		row.solved += 1
		row.stars += int(stars[node.puzzle])
		if node.role == "goal": row.goal = true
	return row

## State `choice` offers the first bonus chapter, `chosen` means it is spent.
## A solved puzzle also spends it, for example on a second device.
static func _bonus(rows: Array, toured: bool, stars: int, recorded: Variant) -> Dictionary:
	var spent: bool = recorded != null
	var present := false
	for row: Dictionary in rows:
		if row.kind == "bonus":
			present = true
			spent = spent or row.solved > 0
	var state := "none"
	if present:
		state = "locked" if not toured or stars < FIRST_BONUS else "all" if stars >= EVERY_BONUS else "chosen" if spent else "choice"
	for row: Dictionary in rows:
		if row.kind != "bonus": continue
		row.open = row.solved > 0 or state == "all" or state == "chosen" and recorded == row.id
		if row.open: continue
		if not toured: row.lock = _lock("tour", 0, 1)
		elif state == "choice": row.lock = _lock("choice", 0, 1)
		else: row.lock = _lock("stars", stars, FIRST_BONUS if stars < FIRST_BONUS else EVERY_BONUS)
	return {"state":state, "chosen":recorded, "first":FIRST_BONUS, "every":EVERY_BONUS}

static func _node(node: Dictionary, chapter: Dictionary, stars: Dictionary) -> Dictionary:
	var result := {"state":"locked", "chapter":chapter.id, "stars":int(stars.get(node.puzzle, 0)), "lock":{}}
	if stars.has(node.puzzle): result.state = "solved"
	elif not chapter.open: result.lock = _lock("chapter", 0, 1, chapter.id)
	elif not node.after.is_empty() and not node.after.any(func(id: String) -> bool: return stars.has(id)): result.lock = _lock("path", 0, 1, chapter.id)
	elif chapter.miles < node.gate: result.lock = _lock("miles", chapter.miles, int(node.gate), chapter.id)
	else: result.state = "open"
	return result
