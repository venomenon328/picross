extends RefCounted
const DefinitionRegistry = preload("res://model/content_registry.gd")
const AttemptTime = preload("res://model/attempt_time.gd")
const TimeArchive = preload("res://model/time_archive.gd")
const Protocol = preload("res://model/sync_protocol.gd")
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
var timing: AttemptTime
var _time_profile := ""
var _time_import_hash := ""
var _records: Dictionary[String, Dictionary] = {}
var attempt_id := "":
	set(value):
		if value != attempt_id and timing != null:
			timing.close()
			timing = null
			_time_import_hash = ""
		attempt_id = value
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

func _time_binding(profile: String) -> Dictionary:
	if (_time_profile != "" and profile != _time_profile) or not Protocol.count(definition.get("revision"), 1):
		return {}
	return {"profile": profile, "space": progress_space, "puzzle": definition.get("id"),
		"revision": int(definition.revision), "attempt": attempt_id}

func _time_solved() -> bool:
	return completed or completion_help_count >= 0 or completion_uses != null

func _has_work() -> bool:
	return help_count > 0 or player.undo_used or not player.history.is_empty() or player.cells.count(-1) != player.cells.size()

func legacy_origin() -> AttemptTime.Origin:
	if _time_solved(): return AttemptTime.Origin.LEGACY_SOLVED
	return AttemptTime.Origin.LEGACY_STARTED if _has_work() else AttemptTime.Origin.FRESH

func _time_candidate(binding: Dictionary, origin: AttemptTime.Origin,
		clock: AttemptTime.Clock, state: Variant) -> AttemptTime:
	if binding.is_empty() or _time_solved() != (origin == AttemptTime.Origin.LEGACY_SOLVED):
		return null
	var candidate := AttemptTime.new(binding, clock)
	if not candidate._initialize(origin, state):
		return null
	if not _time_solved() and not candidate.checkpoint().started and _has_work():
		return null
	return candidate

## Bind once per UUID, after the caller has loaded the corresponding game state.
func bind_time(profile: String, origin: AttemptTime.Origin,
		clock: AttemptTime.Clock = AttemptTime.Clock.new(), state: Variant = null) -> bool:
	if timing != null or _records.has(attempt_id):
		return false
	var candidate := _time_candidate(_time_binding(profile), origin, clock, state)
	if candidate == null:
		return false
	_time_profile = profile
	timing = candidate
	return true

func export_time() -> PackedByteArray:
	if timing == null:
		return PackedByteArray()
	var binding := _time_binding(_time_profile)
	if binding.is_empty() or not timing.matches_binding(binding):
		return PackedByteArray()
	var state := timing.checkpoint()
	if not state.is_empty() and not state.started and _has_work():
		return PackedByteArray()
	var data := TimeArchive.document(binding, state, _records)
	if not TimeArchive.new().validate(data, binding, _time_solved(), completion_uses):
		return PackedByteArray()
	return TimeArchive.encode(data)

## Only the caller knows whether the local document was absent.
func import_time(profile: String, raw: Variant, clock: AttemptTime.Clock = AttemptTime.Clock.new()) -> Error:
	if raw == null:
		return ERR_FILE_NOT_FOUND
	if not raw is PackedByteArray:
		return ERR_INVALID_DATA
	var binding := _time_binding(profile)
	var data := TimeArchive.decode(raw)
	var archive := TimeArchive.new()
	if binding.is_empty() or not archive.validate(data, binding, _time_solved(), completion_uses):
		return ERR_INVALID_DATA
	var digest: String = raw.get_string_from_utf8().sha256_text()
	if timing != null:
		# A retry can arrive after more play. Never replace or pause the live timer.
		return OK if digest == _time_import_hash or raw == export_time() else ERR_ALREADY_IN_USE
	if not _records.is_empty() and _records != archive.records:
		return ERR_ALREADY_IN_USE
	var closed := archive.checkpoint.is_empty()
	var origin := AttemptTime.Origin.LEGACY_SOLVED if closed else AttemptTime.Origin.RESUME
	var candidate := _time_candidate(binding, origin, clock, null if closed else archive.checkpoint)
	if candidate == null:
		return ERR_INVALID_DATA
	_time_profile = profile
	_time_import_hash = digest
	_records = archive.records
	timing = candidate
	return OK

func time_records() -> Array:
	return _records.values().duplicate(true)

func _record_completion(previous_best: int) -> void:
	if timing == null or _records.has(attempt_id):
		return
	var record := timing.complete(previous_best == 0)
	if not record.is_empty():
		_records[attempt_id] = record
		refresh_time_result()

## Only the effective frozen basis can correct a provisional result.
func refresh_time_result() -> void:
	if timing == null or completion_uses == null:
		return
	timing.close()
	if _records.has(attempt_id):
		var record: Dictionary = _records[attempt_id]
		var uses: Array = completion_uses.values()
		record.checks = uses.count("check")
		record.reveals = uses.count("reveal")
		record.stars = Protocol.stars_for(uses.size())

## Confirmed help is applied from a staged session, bypassing live evaluate().
func help_applied(previous_best: int) -> void:
	if timing != null:
		timing.confirmed_help()
		if completed:
			_record_completion(previous_best)
		else:
			refresh_time_result()

func evaluate() -> void:
	completed = is_solution()
	if completed and not attempt_id.is_empty():
		if completion_help_count < 0:
			completion_help_count = help_count
			completion_uses = help_uses.duplicate()
			_record_completion(best_stars)
		best_stars = maxi(best_stars, Protocol.stars_for(completion_help_count))

func is_solution() -> bool:
	for y: int in range(player.height):
		for x: int in range(player.width):
			var actual: int = player.cells[y * player.width + x]
			var expected: int = int(definition.solution[y][x])
			if (expected > 0 and actual != expected) or (expected == 0 and actual > 0):
				return false
	return true

func _after_edit() -> void:
	if timing != null:
		timing.activity(AttemptTime.Action.CELL)
	evaluate()

func finish() -> bool:
	var changed: bool = gesture.finish(player)
	if changed:
		_after_edit()
	return changed

func undo() -> void:
	gesture.cancel()
	if player.undo():
		_after_edit()

func redo() -> void:
	gesture.cancel()
	if player.redo():
		_after_edit()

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
