extends RefCounted
const DefinitionRegistry = preload("res://model/content_registry.gd")
const Player = preload("res://model/player.gd")
const Gesture = preload("res://model/gesture.gd")
const ClueLayout = preload("res://ui/clue_layout.gd")
var definition: Dictionary
var player: Player
var gesture: Gesture = Gesture.new()
var completed: bool = false
var view_state: Dictionary = {}
var progress_space := ""
var _profile_binding: RefCounted
var slot_generation := 0
var attempt_id := ""
var help_uses := {}
var completion_uses: Variant = null
var help_count := 0
var completion_help_count := -1
var best_stars := 0
var account_baseline: Dictionary = {}

func _init(data: Dictionary) -> void:
	definition = data.duplicate(true)
	player = Player.new(int(data.width), int(data.height))
	var rows: Array[Dictionary] = []
	var columns: Array[Dictionary] = []
	for _y: int in range(player.height):
		rows.append(ClueLayout.grid_end_position())
	for _x: int in range(player.width):
		columns.append(ClueLayout.grid_end_position())
	view_state = {"center": [float(player.width) / 2.0, float(player.height) / 2.0],
		"zoom": 24, "overview": false, "active_color": 1, "tool": "fill",
		"row_clue_reads": rows, "column_clue_reads": columns}

func start_attempt(space: String) -> void:
	if not progress_space.is_empty() and progress_space != space: return
	attempt_id = new_uuid()
	help_uses = {}
	completion_uses = null
	progress_space = space
	help_count = 0
	completion_help_count = -1
	gesture.cancel()
	player = Player.new(int(definition.width), int(definition.height))
	completed = false
	account_baseline = {}

static func new_uuid() -> String:
	var bytes := Crypto.new().generate_random_bytes(16)
	bytes[6] = (bytes[6] & 15) | 64
	bytes[8] = (bytes[8] & 63) | 128
	var hex := bytes.hex_encode()
	return "%s-%s-%s-%s-%s" % [hex.left(8),hex.substr(8,4),hex.substr(12,4),hex.substr(16,4),hex.substr(20)]

func remaining_help(kind: String) -> int:
	return maxi(0, 3 - help_uses.values().count(kind))

## A positive value is both the eligibility predicate and the exact reveal colour.
func reveal_value(index: int) -> int:
	if index < 0 or index >= player.cells.size() or player.cells[index] != -1:
		return 0
	return int(definition.solution[index / player.width][index % player.width])

func has_reveal_candidate() -> bool:
	for index: int in range(player.cells.size()):
		if reveal_value(index) > 0:
			return true
	return false

func random_reveal_index(draw_index: Callable = Callable()) -> int:
	var candidates: Array[int] = []
	for index: int in range(player.cells.size()):
		if reveal_value(index) > 0:
			candidates.append(index)
	if candidates.is_empty():
		return -1
	var last := candidates.size() - 1
	var choice := int(draw_index.call(0, last)) if draw_index.is_valid() else randi_range(0, last)
	return candidates[choice]

func checked_errors() -> Array[int]:
	var errors: Array[int] = []
	for i: int in range(player.cells.size()):
		var actual := player.cells[i]
		var expected := int(definition.solution[i / player.width][i % player.width])
		if actual >= 0 and actual != expected: errors.append(i)
	return errors

func evaluate() -> void:
	completed = is_solution()
	if completed and not attempt_id.is_empty():
		if completion_help_count < 0:
			completion_help_count = help_count
			completion_uses = help_uses.duplicate()
		best_stars = maxi(best_stars, maxi(1, 3 - completion_help_count))

func is_solution() -> bool:
	for y: int in range(player.height):
		for x: int in range(player.width):
			var actual: int = player.cells[y * player.width + x]
			var expected: int = int(definition.solution[y][x])
			if (expected > 0 and actual != expected) or (expected == 0 and actual > 0):
				return false
	return true

func finish() -> bool:
	var changed: bool = gesture.finish(player)
	if changed:
		evaluate()
	return changed

func undo() -> void:
	gesture.cancel()
	if player.undo():
		evaluate()

func redo() -> void:
	gesture.cancel()
	if player.redo():
		evaluate()

func visible_cells() -> Array[int]:
	var result: Array[int] = player.cells.duplicate()
	for change: Dictionary in gesture.changes():
		result[change.index] = change.after
	return result

func sheet_ordinal() -> int:
	return DefinitionRegistry.ordinal(str(definition.id))

func neutral_title() -> String:
	var number: String = "%02d" % sheet_ordinal()
	return "Blatt %s · %d × %d" % [number, player.width, player.height]

func album_title() -> String:
	return str(definition.reveal.name) if completed or best_stars > 0 else neutral_title()

func reveal() -> Dictionary:
	return definition.reveal.duplicate(true) if completed or best_stars > 0 else {}
