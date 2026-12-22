extends RefCounted
const Replay = preload("res://model/solution_replay.gd")
const Profile = preload("res://model/account_profile.gd")
const Session = preload("res://model/session.gd")
const Store = preload("res://model/save_store.gd")
const Timing = preload("res://model/attempt_time.gd")


# In-memory profile identity and slot projection. No user paths or I/O.
static func profile() -> Profile:
	var result := Profile.new()
	result._guest = true
	result._space = "precampaign-v1"
	result._context = {"server": "https://guest.invalid", "account": "synthetic"}
	result._state = {"slots": {}, "highs": {}}
	return result


static func session(owner: Profile, solution: Array, colors: Array) -> Session:
	var palette: Array = []
	for color: int in colors:
		palette.append({"id": color})
	return owner.new_session({"id": "replay-test", "revision": 1, "width": solution[0].size(),
		"height": solution.size(), "palette": palette, "solution": solution}, {"status": "fresh"})


static func edit(t: SceneTree, game: Session, index: int, value: int) -> void:
	t.check(game.player.commit([{"index": index, "before": game.player.cells[index], "after": value}]),
		"replay fixture confirmed edit")
	game.evaluate()


static func state(game: Session, owner: Profile) -> Dictionary:
	return {"save": Store.snapshot(game, game.view_state), "baseline": game.account_baseline.duplicate(true),
		"space": game.progress_space, "attempt": game.attempt_id, "generation": game.slot_generation,
		"best": game.best_stars, "help_count": game.help_count, "uses": game.help_uses.duplicate(true),
		"completion_count": game.completion_help_count, "completion_uses": game.completion_uses.duplicate(true),
		"records": game.time_records(), "clock": game.export_time(),
		"profile_state": owner._state.duplicate(true), "durable": owner._durable.duplicate(true),
		"awaiting": owner._awaiting.duplicate(true)}


static func check_positions(t: SceneTree, game: Session, owner: Profile, expected: Array,
		order: Array, partial: bool = false) -> Replay.Snapshot:
	var replay := Replay.capture(game, owner)
	t.check(replay != null, "solved confirmed local prefix available")
	if replay == null:
		return null
	var before := state(game, owner)
	var info := replay.metadata(game, owner)
	t.check(info.profile == owner.time_profile() and info.space == game.progress_space \
		and info.puzzle == game.definition.id and info.revision == game.definition.revision \
		and info.attempt == game.attempt_id and info.width == game.player.width and info.height == game.player.height \
		and info.move_count == expected.size() - 1 and info.position == 0 and info.partial == partial,
		"replay bound to current profile, puzzle, attempt and local prefix")
	t.check(replay.cells(game, owner) == expected[0], "replay starts at basis")
	for k: int in order:
		t.check(replay.seek(game, owner, k) and replay.metadata(game, owner).position == k \
			and replay.cells(game, owner) == expected[k], "replay exact matrix at position %d" % k)
	var end := expected.size() - 1
	t.check(replay.seek(game, owner, end) and replay.cells(game, owner) == game.player.cells,
		"replay final matrix equals confirmed grid")
	t.check(not replay.forward(game, owner) and not replay.seek(game, owner, -1) \
		and replay.metadata(game, owner).position == end and replay.cells(game, owner) == expected[end],
		"out-of-range requests preserve final position")
	t.check(replay.backward(game, owner) and replay.cells(game, owner) == expected[end - 1],
		"back one whole move")
	t.check(replay.forward(game, owner) and replay.cells(game, owner) == expected[end], "forward one whole move")
	t.check(replay.seek(game, owner, 0) and not replay.backward(game, owner) \
		and replay.cells(game, owner) == expected[0], "lower bound preserves basis")
	var output := replay.cells(game, owner)
	output[0] = 123
	info = replay.metadata(game, owner)
	info.attempt = "other"
	t.check(replay.cells(game, owner) == expected[0] and replay.metadata(game, owner).attempt == game.attempt_id,
		"returned matrix and metadata are isolated copies")
	t.check(state(game, owner) == before, "replay leaves session, time, help, rating, view and profile state intact")
	return replay


static func run(t: SceneTree) -> void:
	var owner := profile()
	var mono := session(owner, [[1, 1, 0, 0]], [1])
	t.check(mono.bind_time(owner.time_profile(), Timing.Origin.FRESH), "fixture timer bound")
	mono.timing.set_playable(true)
	edit(t, mono, 2, 0)
	edit(t, mono, 2, -1)
	edit(t, mono, 3, 0)
	t.check(mono.gesture.begin(mono.player, Vector2i.ZERO, 1), "multi-cell gesture begins")
	mono.gesture.move(Vector2i(1, 0))
	t.check(mono.finish() and mono.completed, "whole stroke solves mono fixture")
	var mono_expected := [[-1,-1,-1,-1], [-1,-1,0,-1], [-1,-1,-1,-1], [-1,-1,-1,0], [1,1,-1,0]]
	var replay := check_positions(t, mono, owner, mono_expected, [3,1,4,0,2,1,3,4])
	if replay == null:
		return
	# Mutating the originating history after capture cannot change the copy.
	mono.player.history[0][0].after = 1
	t.check(replay.seek(mono, owner, 1) and replay.cells(mono, owner) == mono_expected[1],
		"captured history is independent of later input mutations")
	mono.player.history[0][0].after = 0

	var multi := session(owner, [[1,2,0], [0,2,0]], [1,2])
	edit(t, multi, 1, 1)
	edit(t, multi, 2, 0)
	multi.undo()
	edit(t, multi, 3, 0)
	edit(t, multi, 1, -1)
	edit(t, multi, 0, 1)
	edit(t, multi, 1, 2)
	# Confirmed reveal is an ordinary history action and can finish an attempt.
	t.check(multi.reveal_value(4) == 2, "reveal fixture eligible")
	multi.help_uses[Session.new_uuid()] = "reveal"
	multi.help_count = 1
	edit(t, multi, 4, 2)
	t.check(multi.completed and multi.best_stars == 2, "revealed cell completes fixture")
	edit(t, multi, 5, 1)
	multi.undo()
	t.check(multi.completed and multi.player.cursor < multi.player.history.size(), "undo solves with redo suffix")
	var multi_expected := [[-1,-1,-1,-1,-1,-1], [-1,1,-1,-1,-1,-1], [-1,1,-1,0,-1,-1],
		[-1,-1,-1,0,-1,-1], [1,-1,-1,0,-1,-1], [1,2,-1,0,-1,-1], [1,2,-1,0,2,-1]]
	check_positions(t, multi, owner, multi_expected, [6,4,2,5,1,3,0,6])

	var partial := session(owner, [[1,0,2,0]], [1,2])
	partial.account_baseline = {"cells": [1,0,-1,-1], "completed": false, "undo_used": false}
	partial.player.cells.assign(partial.account_baseline.cells)
	edit(t, partial, 2, 2)
	var received := check_positions(t, partial, owner, [[1,0,-1,-1],[1,0,2,-1]], [1,0,1], true)
	if received != null:
		partial.account_baseline.cells[0] = -1
		t.check(received.cells(partial, owner) == [1,0,-1,-1], "received basis held independently")
		t.check(Replay.capture(partial, owner) == null, "wrong received basis rejected")
		partial.account_baseline.cells[0] = 1
	partial.account_baseline = {}
	t.check(Replay.capture(partial, owner) == null, "missing nonempty basis rejected")

	var x_only := session(owner, [[0,1]], [1])
	x_only.account_baseline = {"cells": [0,-1], "completed": false, "undo_used": false}
	x_only.player.cells.assign(x_only.account_baseline.cells)
	edit(t, x_only, 1, 1)
	check_positions(t, x_only, owner, [[0,-1],[0,1]], [1,0,1], true)

	var empty := session(owner, [[1]], [1])
	empty.player.cells[0] = 1
	empty.evaluate()
	t.check(Replay.capture(empty, owner) == null, "solved empty history unavailable")
	empty.start_attempt(owner._space)
	t.check(empty.best_stars == 3 and Replay.capture(empty, owner) == null, "prior stars do not authorize repeat")
	empty.gesture.begin(empty.player, Vector2i.ZERO, 1)
	t.check(Replay.capture(empty, owner) == null, "preview cannot authorize replay")

	invalid_cases(t, mono, owner, replay)


static func invalid_cases(t: SceneTree, game: Session, owner: Profile, replay: Replay.Snapshot) -> void:
	var original := game.player.history[0]
	var malformed: Array = [[], [17], [{"index": 2, "before": -1}],
		[{"index": 4, "before": -1, "after": 0}], [{"index": 2, "before": 0, "after": -1}],
		[{"index": 2, "before": -1, "after": -1}], [{"index": 2, "before": -1, "after": 2}],
		[original[0], original[0]]]
	for action: Array in malformed:
		game.player.history[0] = action
		t.check(Replay.capture(game, owner) == null, "malformed history prefix rejected")
	game.player.history[0] = original
	var cursor := game.player.cursor
	for invalid: int in [-1, 0, game.player.history.size() + 1]:
		game.player.cursor = invalid
		t.check(Replay.capture(game, owner) == null, "invalid or empty cursor rejected")
	game.player.cursor = cursor
	game.player.cells[2] = 0
	t.check(Replay.capture(game, owner) == null, "solved but different final X rejected")
	game.player.cells[2] = -1
	game.player.cells[0] = -1
	t.check(Replay.capture(game, owner) == null, "completion flag alone cannot authorize replay")
	game.player.cells[0] = 1
	game.completed = false
	t.check(Replay.capture(game, owner) == null, "actual solution alone cannot authorize replay")
	game.completed = true
	game.gesture.begin(game.player, Vector2i.ZERO, -1)
	t.check(Replay.capture(game, owner) == null and replay.cells(game, owner).is_empty(),
		"active preview cannot be captured or displayed")
	game.gesture.cancel()
	game.definition.width = 3
	t.check(Replay.capture(game, owner) == null, "dimension mismatch rejected")
	game.definition.width = 4
	game.definition.palette[0].id = 2
	t.check(Replay.capture(game, owner) == null, "unknown palette value rejected")
	game.definition.palette[0].id = 1

	var other := profile()
	t.check(Replay.capture(game, other) == null and replay.cells(game, other).is_empty() \
		and replay.metadata(game, other).is_empty() and not replay.seek(game, other, 0), "foreign profile denied")
	var attempt := game.attempt_id
	game.attempt_id = Session.new_uuid()
	t.check(replay.cells(game, owner).is_empty() and not replay.forward(game, owner), "new attempt denied")
	game.attempt_id = attempt
	game.definition.revision = 2
	t.check(replay.metadata(game, owner).is_empty(), "changed revision denied")
	game.definition.revision = 1
	game.definition.id = "different-puzzle"
	t.check(replay.cells(game, owner).is_empty(), "changed puzzle denied")
	game.definition.id = "replay-test"
	game.progress_space = "different-space"
	t.check(replay.cells(game, owner).is_empty(), "changed space denied")
	game.progress_space = owner._space
	game.slot_generation += 1
	t.check(not replay.seek(game, owner, 0), "changed generation denied")
	game.slot_generation -= 1
	t.check(replay.metadata(game, owner).position == 1, "failed context operations preserve position")
