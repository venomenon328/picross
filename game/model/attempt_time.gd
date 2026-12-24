extends RefCounted
## One attempt. Only the accumulated duration crosses a session boundary.
const Protocol = preload("res://model/sync_protocol.gd")

enum Origin { FRESH, LEGACY_STARTED, LEGACY_SOLVED, RESUME }
enum Action { VIEW, POINTER, CELL, COLOR, ZOOM, RULER, CLUE, HELP }
enum Block { CATALOG, PLAYER_HELP, SETTINGS, SHEET, PROFILE, TRANSITION, FOCUS, MINIMIZED, HIDDEN, CLOSED, HELP_PENDING }

class Clock extends RefCounted:
	func ticks_ms() -> int:
		return Time.get_ticks_msec()

	func unix_seconds() -> int:
		return int(Time.get_unix_time_from_system())

var _clock: Clock
var _binding: Dictionary
var _started := false
var _restored := false
var _start_unix: Variant = null
var _elapsed_ms := 0
var _running_since := -1
var _playable := false
var _blocks := {}
var _closed := false

func _init(binding: Dictionary, clock: Clock) -> void:
	_binding = binding.duplicate()
	_clock = clock

func _initialize(origin: Origin, state: Variant) -> bool:
	if _clock == null or not Protocol.matches(_binding.profile, "\\A[A-Za-z0-9_][A-Za-z0-9_.:/-]{0,255}\\z"):
		return false
	if not Protocol.space_id(_binding.space) or not Protocol.uuid(_binding.attempt):
		return false
	if not Protocol.matches(_binding.puzzle, "\\A[A-Za-z0-9_-]{1,128}\\z") or not Protocol.count(_binding.revision, 1):
		return false
	if origin == Origin.RESUME:
		return restore(state)
	if state != null or origin not in [Origin.FRESH, Origin.LEGACY_STARTED, Origin.LEGACY_SOLVED]:
		return false
	_started = origin == Origin.LEGACY_STARTED
	_closed = origin == Origin.LEGACY_SOLVED
	return true

func set_playable(value: bool) -> void:
	_playable = value
	_update()

func set_blocked(reason: Block, value: bool) -> void:
	if value:
		_blocks[reason] = true
	else:
		_blocks.erase(reason)
	_update()

func activity(action: Action) -> void:
	if not _playable or not _blocks.is_empty():
		return
	if action not in [Action.CELL, Action.COLOR, Action.ZOOM, Action.RULER, Action.CLUE, Action.HELP]:
		return
	_start()

## A confirmed help action was already accepted before the local save.
## A new blocker can pause the clock but cannot undo that action.
func confirmed_help() -> void:
	_start()

## The live timer has stayed blocked at the candidate's exact duration.
## Keep its playability and every blocker raised during the wait.
func release_help(state: Dictionary) -> void:
	if state.is_empty():
		close()
	else:
		_started = state.started
		_start_unix = state.start_unix
	set_blocked(Block.HELP_PENDING, false)

func _start() -> void:
	if _closed or _started:
		return
	_started = true
	_start_unix = _clock.unix_seconds()
	_update()

func _update() -> void:
	var running := _started and _playable and _blocks.is_empty() and not _closed
	if running and _running_since < 0:
		_running_since = _clock.ticks_ms()
	elif not running and _running_since >= 0:
		_elapsed_ms = _duration()
		_running_since = -1

## Whether the clock currently counts. Pure observation, no sample is taken.
func running() -> bool:
	return _running_since >= 0

func _duration() -> int:
	if _running_since < 0:
		return _elapsed_ms
	return _elapsed_ms + (_clock.ticks_ms() - _running_since)

func checkpoint() -> Dictionary:
	if _closed:
		return {}
	return {"binding": _binding.duplicate(), "started": _started, "start_unix": _start_unix,
		"incomplete": _started and _start_unix == null, "active_ms": _duration()}

func matches_binding(expected: Dictionary) -> bool:
	return _binding == expected

static func valid_checkpoint(state: Variant, binding: Dictionary) -> bool:
	if not state is Dictionary or state.size() != 5 or not state.get("binding") is Dictionary:
		return false
	var identity: Dictionary = state.binding
	if identity.size() != binding.size():
		return false
	for key: String in binding:
		if typeof(identity.get(key)) != typeof(binding[key]) or identity[key] != binding[key]:
			return false
	if not state.get("started") is bool or not state.get("incomplete") is bool or not state.has("start_unix"):
		return false
	if not state.get("active_ms") is int or not Protocol.count(state.active_ms):
		return false
	if not state.started:
		return state.active_ms == 0 and not state.incomplete and state.start_unix == null
	if state.incomplete:
		return state.start_unix == null
	return state.start_unix is int and Protocol.count(state.start_unix)

func restore(state: Variant) -> bool:
	if _closed or not valid_checkpoint(state, _binding):
		return false
	# Once started there is no safe ordering between distinct snapshots.
	if (_started or _restored) and state != checkpoint():
		return false
	_restored = true
	_playable = false
	_running_since = -1
	_elapsed_ms = state.active_ms
	_started = state.started
	_start_unix = state.start_unix
	return true

## Time of the same attempt measured elsewhere now counts too. The start is
## unknown from here on. A running clock keeps running.
func rebase(active_ms: int) -> void:
	if _closed: return
	_elapsed_ms += active_ms - _duration()
	_started = true
	_start_unix = null
	_update()

func close() -> void:
	_closed = true
	_update()

func complete(first: bool) -> Dictionary:
	if _closed:
		return {}
	close()
	if not _started:
		return {}
	return {"binding": _binding.duplicate(), "start_unix": _start_unix,
		"incomplete": _start_unix == null, "active_ms": _elapsed_ms,
		"end_unix": _clock.unix_seconds(), "first_solution": first}
