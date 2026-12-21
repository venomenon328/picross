extends RefCounted
## Local replay of the confirmed prefix of one solved attempt.
const Session = preload("res://model/session.gd")
const Profile = preload("res://model/account_profile.gd")
const Store = preload("res://model/save_store.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Player = preload("res://model/player.gd")


class Snapshot extends RefCounted:
	var _binding: Dictionary
	var _cells: Array[int]
	var _moves: Array[PackedInt64Array]
	var _position := 0
	var _partial: bool

	func _init(binding: Dictionary, basis: Array[int], moves: Array[PackedInt64Array], partial: bool) -> void:
		_binding = binding
		_cells = basis
		_moves = moves
		_partial = partial

	## Always supply the currently active session and profile. A switch, new
	## attempt or replacement generation invalidates this snapshot.
	func matches_context(session: Session, profile: Profile) -> bool:
		return _binding == _identity(session, profile)

	## A fresh dictionary for presentation. Empty for a foreign context.
	func metadata(session: Session, profile: Profile) -> Dictionary:
		if not matches_context(session, profile):
			return {}
		return {"profile": _binding.profile, "space": _binding.space, "puzzle": _binding.puzzle,
			"revision": _binding.revision, "attempt": _binding.attempt, "width": _binding.width,
			"height": _binding.height, "position": _position, "move_count": _moves.size(),
			"partial": _partial}

	## A fresh flat row-major matrix. Empty for a foreign context.
	func cells(session: Session, profile: Profile) -> Array[int]:
		if not matches_context(session, profile):
			return []
		return _cells.duplicate()

	## Position zero is the local basis. Position k follows k whole moves.
	## An invalid request changes neither position nor matrix.
	func seek(session: Session, profile: Profile, target: int) -> bool:
		if not matches_context(session, profile) or target < 0 or target > _moves.size():
			return false
		while _position < target:
			_apply(_moves[_position], 2)
			_position += 1
		while _position > target:
			_position -= 1
			_apply(_moves[_position], 1)
		return true

	func forward(session: Session, profile: Profile) -> bool:
		return seek(session, profile, _position + 1)

	func backward(session: Session, profile: Profile) -> bool:
		return seek(session, profile, _position - 1)

	func _apply(move: PackedInt64Array, value_offset: int) -> void:
		for i: int in range(0, move.size(), 3):
			_cells[move[i]] = move[i + value_offset]


	static func _identity(session: Session, profile: Profile) -> Dictionary:
		if session == null or profile == null or session.player == null or not session.completed \
				or session.gesture.active or profile._context.is_empty() or not profile._state.has("slots"):
			return {}
		var definition := session.definition
		if not Protocol.matches(definition.get("id"), "\\A[A-Za-z0-9_-]{1,128}\\z") \
				or not Protocol.count(definition.get("revision"), 1) or not Protocol.space_id(session.progress_space) \
				or not Protocol.uuid(session.attempt_id) or not profile._current_session(session):
			return {}
		var player := session.player
		if player.cursor <= 0 or player.cursor > player.history.size():
			return {}
		return {"profile": profile.time_profile(), "space": session.progress_space, "puzzle": definition.id,
			"revision": int(definition.revision), "attempt": session.attempt_id,
			"width": player.width, "height": player.height, "cursor": player.cursor,
			"generation": session.slot_generation, "owner": profile.get_instance_id(),
			"session": session.get_instance_id(), "player": player.get_instance_id()}

## No state is installed on a malformed or unconfirmed attempt. Only scalars
## and owned arrays cross the boundary into the returned snapshot.
## Fills-only playback still validates the full prefix, including all X marks.
static func capture(session: Session, profile: Profile, fills_only := false) -> Snapshot:
	var binding := Snapshot._identity(session, profile)
	if binding.is_empty():
		return null
	var player := session.player
	var definition := session.definition
	var count := player.cells.size()
	if not Store.integer(definition.get("width")) or not Store.integer(definition.get("height")) \
			or player.width <= 0 or player.height <= 0 or definition.width != player.width \
			or definition.height != player.height or count != player.width * player.height:
		return null
	var colors: Array[int] = []
	if not definition.get("palette") is Array or definition.palette.is_empty():
		return null
	for entry: Variant in definition.palette:
		if not entry is Dictionary or not Protocol.count(entry.get("id"), 1) or int(entry.id) in colors:
			return null
		colors.append(int(entry.id))
	if not definition.get("solution") is Array or definition.solution.size() != player.height:
		return null
	for row: Variant in definition.solution:
		if not row is Array or row.size() != player.width:
			return null
		for value: Variant in row:
			if not _valid_cell(value, colors) or value == Player.UNKNOWN:
				return null
	for value: int in player.cells:
		if not _valid_cell(value, colors):
			return null
	if not Store.solved(player.cells, definition):
		return null

	var basis: Array[int] = []
	basis.resize(count)
	basis.fill(Player.UNKNOWN)
	var received := session.account_baseline
	if not received.is_empty():
		if not Store.keys(received, ["cells", "undo_used", "completed"]) \
				or not received.cells is Array or received.cells.size() != count \
				or not received.undo_used is bool or not received.completed is bool \
				or (received.undo_used and not player.undo_used):
			return null
		for i: int in range(count):
			if not _valid_cell(received.cells[i], colors):
				return null
			basis[i] = int(received.cells[i])
		if received.completed != Store.solved(basis, definition):
			return null

	var replay: Array[int] = basis.duplicate()
	var moves: Array[PackedInt64Array] = []
	for action_index: int in range(player.cursor):
		var action: Array = player.history[action_index]
		if action.is_empty():
			return null
		var seen := {}
		var move := PackedInt64Array()
		for change: Variant in action:
			if not change is Dictionary or not Store.keys(change, ["index", "before", "after"]):
				return null
			if not Protocol.count(change.index) or change.index >= count:
				return null
			var index := int(change.index)
			if seen.has(index) or not _valid_cell(change.before, colors) or not _valid_cell(change.after, colors) \
					or change.before == change.after or replay[index] != int(change.before):
				return null
			seen[index] = true
			var before := replay[index]
			var after := int(change.after)
			replay[index] = after
			if fills_only:
				if before == Player.EMPTY: before = Player.UNKNOWN
				if after == Player.EMPTY: after = Player.UNKNOWN
				if before == after: continue
			move.append(index)
			move.append(before)
			move.append(after)
		if not move.is_empty():
			moves.append(move)
	if moves.is_empty() or replay != player.cells:
		return null
	var partial := basis.count(Player.UNKNOWN) != count or bool(received.get("undo_used", false))
	if fills_only:
		for i: int in range(count):
			if basis[i] == Player.EMPTY: basis[i] = Player.UNKNOWN
	return Snapshot.new(binding, basis, moves, partial)


static func _valid_cell(value: Variant, colors: Array[int]) -> bool:
	return Store.integer(value) and (value == Player.UNKNOWN or value == Player.EMPTY or value in colors)

