extends RefCounted
const Session = preload("res://model/session.gd")
const Timing = preload("res://model/attempt_time.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Profile = preload("res://model/account_profile.gd")
const SyncCases = preload("res://tests/sync_cases.gd")

class Clock extends Timing.Clock:
	var ticks := 0
	var calendar := 1700000000

	func ticks_ms() -> int:
		return ticks

	func unix_seconds() -> int:
		return calendar

static func fresh() -> Session:
	var session := Session.new({"id": "test-sheet", "revision": 7, "width": 2, "height": 1, "solution": [[1, 0]]})
	session.start_attempt(Protocol.PRECAMPAIGN)
	return session

static func solve(session: Session) -> bool:
	session.gesture.begin(session.player, Vector2i.ZERO, 1)
	return session.finish() and session.completed

static func run(t: SceneTree) -> void:
	intervals(t)
	resume(t)
	invalid(t)
	legacy(t)
	history(t)
	results(t)
	archive_states(t)

static func intervals(t: SceneTree) -> void:
	var clock := Clock.new()
	var s := fresh()
	t.check(s.bind_time("guest", Timing.Origin.FRESH, clock), "attach clock")
	var timer := s.timing
	timer.activity(Timing.Action.COLOR)
	timer.set_playable(true)
	timer.activity(Timing.Action.VIEW)
	timer.activity(Timing.Action.POINTER)
	s.evaluate()
	clock.ticks += 10000
	var initial := timer.checkpoint()
	t.check(not initial.started and initial.active_ms == 0 and initial.start_unix == null, "viewing is passive")
	timer.set_blocked(Timing.Block.TRANSITION, true)
	timer.activity(Timing.Action.CELL)
	timer.set_blocked(Timing.Block.TRANSITION, false)
	t.check(timer.checkpoint() == initial, "ignore input during page transition")
	timer.activity(Timing.Action.RULER)
	clock.ticks += 601
	timer.set_blocked(Timing.Block.PLAYER_HELP, true)
	clock.ticks += 5000
	timer.set_blocked(Timing.Block.FOCUS, true)
	timer.set_blocked(Timing.Block.FOCUS, true)
	timer.set_blocked(Timing.Block.PLAYER_HELP, false)
	clock.ticks += 10000
	timer.set_playable(false)
	timer.set_blocked(Timing.Block.FOCUS, false)
	clock.ticks += 2000
	t.check(timer.checkpoint().active_ms == 601, "ruler alone starts, all blockers must clear")
	timer.set_playable(true)
	clock.ticks += 200
	timer.set_playable(true)
	timer.set_blocked(Timing.Block.FOCUS, false)
	timer.activity(Timing.Action.RULER)
	clock.ticks += 299
	s.start_attempt("other")
	clock.calendar -= 86400
	clock.ticks += 3600000
	t.check(s.timing == timer and timer.checkpoint().active_ms == 3601100, "rejected restart, remainders and thinking time")
	t.check(solve(s), "gesture completes")
	clock.ticks += 50000
	var record: Dictionary = s.time_records()[0]
	t.check(record.active_ms == 3601100 and record.start_unix == 1700000000 and record.end_unix == 1699913600,
		"calendar jump cannot change elapsed time")

static func resume(t: SceneTree) -> void:
	var clock := Clock.new()
	var a := fresh()
	a.bind_time("guest", Timing.Origin.FRESH, clock)
	a.timing.set_playable(true)
	a.timing.activity(Timing.Action.ZOOM)
	clock.ticks += 1200000
	var state := a.timing.checkpoint()
	t.check(state.active_ms == 1200000 and state.size() == 5, "zoom alone, only accumulated duration")
	var b := fresh()
	b.attempt_id = a.attempt_id
	clock = Clock.new()
	clock.ticks = 333
	t.check(b.bind_time("guest", Timing.Origin.RESUME, clock, state), "second model")
	t.check(b.timing.restore(state.duplicate(true)), "repeat identical checkpoint")
	clock.ticks += 86400000
	t.check(b.timing.checkpoint() == state, "paused on load")
	b.timing.set_playable(true)
	clock.ticks += 900000
	var next := b.timing.checkpoint()
	t.check(not b.timing.restore(state), "reject stale state")
	state.active_ms = 3000000
	t.check(not b.timing.restore(state) and b.timing.checkpoint() == next, "reject longer fork")
	var c := fresh()
	c.attempt_id = a.attempt_id
	clock = Clock.new()
	t.check(c.bind_time("guest", Timing.Origin.RESUME, clock, next), "third model")
	next.binding.profile = "other"
	c.timing.set_playable(true)
	clock.ticks += 600000
	t.check(solve(c) and c.time_records()[0].active_ms == 2700000 and c.time_records()[0].binding.profile == "guest",
		"20 + 15 + 10 minutes across three models")
	t.check(not c.timing.restore(b.timing.checkpoint()), "completion is terminal")

static func invalid(t: SceneTree) -> void:
	var s := fresh()
	var clock := Clock.new()
	t.check(not s.bind_time("", Timing.Origin.FRESH, clock) and s.timing == null, "reject missing profile")
	var id := s.attempt_id
	s.attempt_id = "invalid"
	t.check(not s.bind_time("guest", Timing.Origin.FRESH, clock), "reject non UUID")
	s.attempt_id = id
	s.bind_time("guest", Timing.Origin.FRESH, clock)
	var state := s.timing.checkpoint()
	var other := fresh()
	other.attempt_id = id
	var foreign := {"profile": "other", "puzzle": "other", "space": "other", "revision": 8, "attempt": Session.new_uuid()}
	for key: String in foreign:
		var changed := state.duplicate(true)
		changed.binding[key] = foreign[key]
		t.check(not other.bind_time("guest", Timing.Origin.RESUME, clock, changed) and other.timing == null,
			"reject foreign " + key)
	for edit: Dictionary in [{"active_ms": -1}, {"active_ms": 1.5}, {"active_ms": true}, {"active_ms": 1},
			{"started": true}, {"incomplete": true}, {"start_unix": 42}, {"started": 1},
			{"started": true, "start_unix": -1}, {"started": true, "incomplete": true, "start_unix": 1},
			{"started": true, "active_ms": 9007199254740992, "start_unix": 1}, {"ticks": 0}]:
		var broken := state.duplicate(true)
		broken.merge(edit, true)
		t.check(not s.timing.restore(broken) and s.timing.checkpoint() == state, "invalid state refused atomically")
	t.check(other.bind_time("guest", Timing.Origin.RESUME, clock, state), "resume viewed-only sheet")
	other.timing.set_playable(true)
	clock.ticks += 1000
	t.check(other.timing.checkpoint() == state, "still awaits first action")
	var edited := fresh()
	edited.attempt_id = id
	edited.player.commit([{"index": 1, "before": -1, "after": 0}])
	t.check(not edited.bind_time("guest", Timing.Origin.RESUME, clock, state) and edited.timing == null,
		"an untouched checkpoint contradicts a confirmed edit")

static func legacy(t: SceneTree) -> void:
	var clock := Clock.new()
	var s := fresh()
	t.check(s.bind_time("guest", Timing.Origin.LEGACY_STARTED, clock), "legacy started")
	s.timing.set_playable(true)
	clock.ticks += 1250
	var other := fresh()
	other.attempt_id = s.attempt_id
	other.bind_time("guest", Timing.Origin.RESUME, clock, s.timing.checkpoint())
	other.timing.set_playable(true)
	clock.ticks += 500
	t.check(solve(other), "complete resumed legacy")
	var record: Dictionary = other.time_records()[0]
	t.check(record.incomplete and record.start_unix == null and record.active_ms == 1750, "only known legacy remainder")
	var old := fresh()
	solve(old)
	t.check(not old.bind_time("guest", Timing.Origin.FRESH, clock), "no fresh clock on loaded completion")
	t.check(old.bind_time("guest", Timing.Origin.LEGACY_SOLVED, clock), "legacy solved")
	old.timing.set_playable(true)
	old.undo()
	clock.ticks += 3000
	old.redo()
	old.evaluate()
	t.check(old.time_records().is_empty() and old.timing.checkpoint().is_empty() and old.best_stars == 3,
		"unknown duration, no retroactive result")
	old.start_attempt(Protocol.PRECAMPAIGN)
	old.bind_time("guest", Timing.Origin.FRESH, clock)
	old.timing.set_playable(true)
	t.check(solve(old) and not old.time_records()[0].incomplete and not old.time_records()[0].first_solution,
		"new attempt can be fully measured")

static func history(t: SceneTree) -> void:
	for undo: bool in [true, false]:
		var s := fresh()
		var clock := Clock.new()
		s.bind_time("guest", Timing.Origin.FRESH, clock)
		s.timing.set_playable(true)
		s.timing.activity(Timing.Action.CLUE)
		# Prepare a solved predecessor or successor without evaluating it.
		s.player.commit([{"index": 0, "before": -1, "after": 1}])
		if undo:
			s.player.commit([{"index": 1, "before": -1, "after": 1}])
		else:
			s.player.undo()
		s.evaluate()
		clock.ticks += 888
		if undo: s.undo()
		else: s.redo()
		clock.ticks += 555
		t.check(s.completed and s.time_records()[0].active_ms == 888, "first completion through undo or redo")
		s.help_uses[Session.new_uuid()] = "check"
		s.help_count = 1
		s.undo()
		s.redo()
		s.evaluate()
		t.check(s.time_records().size() == 1 and s.time_records()[0].checks == 0 and s.time_records()[0].stars == 3,
			"later help and replay do not change the frozen result")
		s.completion_uses = s.help_uses.duplicate()
		s.completion_help_count = 1
		s.best_stars = 2
		s.refresh_time_result()
		var corrected: Dictionary = s.time_records()[0]
		t.check(s.time_records().size() == 1 and corrected.stars == 2 and corrected.checks == 1
			and corrected.active_ms == 888 and s.best_stars == 2, "effective correction updates only the result")

static func results(t: SceneTree) -> void:
	var p := Profile.new()
	t.check(p.open_space(Protocol.PRECAMPAIGN, SyncCases.HOST + "/timing", SyncCases.ACCOUNT,
		SyncCases.DEVICE, SyncCases.EPOCH, true), "isolated model profile")
	var s := p.new_session(t.fixture)
	var clock := Clock.new()
	t.check(not s.bind_time("guest", Timing.Origin.FRESH, clock), "reject wrong profile")
	t.check(s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock), "bind real session")
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.COLOR)
	var all := []
	for i: int in s.player.cells.size():
		var color := s.reveal_value(i)
		if color > 0: all.append({"index": i, "before": -1, "after": color})
	clock.ticks += 5000
	s.player.commit(all)
	s.evaluate()
	var first := s.attempt_id
	t.check(p.save(s, s.view_state) > 0 and s.time_records().size() == 1, "save first solution")
	var result: Dictionary = s.time_records()[0]
	t.check(result.binding == {"profile": p.time_profile(), "space": Protocol.PRECAMPAIGN, "puzzle": t.fixture.id,
		"revision": int(t.fixture.revision), "attempt": first} and result.first_solution and result.stars == 3
		and result.checks == 0 and result.reveals == 0 and result.active_ms == 5000, "first result and identity")
	result.binding.profile = "changed"
	t.check(p.new_attempt(s) > 0 and s.timing == null and s.attempt_id != first, "confirmed restart detaches")
	s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock)
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)
	var final: Dictionary = all.pop_back()
	s.player.commit(all)
	t.check(p.request_help(s, "check", -1, Callable()) > 0, "one real check")
	clock.ticks += 1234
	clock.calendar -= 3600
	t.check(p.request_help(s, "reveal", final.index, Callable()) > 0 and s.completed, "confirmed reveal solves")
	clock.ticks += 2000
	s.evaluate()
	var records := s.time_records()
	t.check(records.size() == 2 and records[0].binding.profile == p.time_profile() and s.best_stars == 3, "distinct records and best")
	var replay: Dictionary = records[1]
	t.check(not replay.first_solution and replay.binding.attempt == s.attempt_id and replay.stars == 1
		and replay.end_unix == 1699996400 and replay.start_unix == 1700000000
		and replay.checks == 1 and replay.reveals == 1 and replay.active_ms == 1234, "replay score and time")
	var reopened := p.new_session(t.fixture)
	t.check(reopened.completed and not reopened.bind_time(p.time_profile(), Timing.Origin.FRESH, clock), "cannot time reopened solution")
	archive_history(t, p, s, clock)
	s.start_attempt(Protocol.PRECAMPAIGN)
	s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock)
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.ZOOM)
	clock.ticks += 555
	s.start_attempt(Protocol.PRECAMPAIGN)
	t.check(s.timing == null and s.time_records() == records, "discard unfinished attempt only")

	# The staging session can solve before the live session receives confirmation.
	var delayed := Profile.new()
	var adapter := SyncCases.Deferred.new()
	t.check(delayed.open_space(Protocol.PRECAMPAIGN, SyncCases.HOST + "/timing-delay", SyncCases.ACCOUNT,
		SyncCases.DEVICE, SyncCases.EPOCH, true, adapter), "deferred local confirmation")
	var live := delayed.new_session(t.fixture)
	live.bind_time(delayed.time_profile(), Timing.Origin.FRESH, clock)
	live.timing.set_playable(true)
	live.timing.activity(Timing.Action.CELL)
	live.player.commit(all)
	t.check(delayed.request_help(live, "reveal", final.index, Callable()) > 0, "stage finishing reveal")
	var delivery: Array = adapter.deliveries.back()
	delivery[1].call(delivery[0], false)
	t.check(not live.completed and live.time_records().is_empty(), "failed confirmation does not book")
	clock.ticks += 700
	delayed.retry_local()
	delivery = adapter.deliveries.back()
	delivery[1].call(delivery[0], true)
	clock.ticks += 800
	delivery[1].call(delivery[0], true)
	var confirmed := live.time_records()
	t.check(live.completed and confirmed.size() == 1 and confirmed[0].active_ms == 700
		and confirmed[0].stars == 2 and confirmed[0].first_solution, "only matching release books the result once")
	first_reveal(t, all, final, false)
	first_reveal(t, all, final, true)

static func reload_sheet(s: Session) -> Session:
	var store := Profile.Store.new()
	store.space = Protocol.PRECAMPAIGN
	var loaded := Session.new(s.definition)
	store.apply(store.slot_snapshot(s, s.view_state), loaded)
	return loaded

static func archive_states(t: SceneTree) -> void:
	var clock := Clock.new()
	var s := fresh()
	t.check(s.import_time("guest", null) == ERR_FILE_NOT_FOUND
		and s.import_time("guest", PackedByteArray()) == ERR_INVALID_DATA and s.timing == null,
		"absence differs from invalid bytes")
	s.bind_time("guest", Timing.Origin.FRESH, clock)
	var viewed := reload_sheet(s)
	t.check(viewed.import_time("guest", s.export_time(), clock) == OK, "restore unstarted")
	viewed.timing.set_playable(true)
	clock.ticks += 123
	t.check(not viewed.timing.checkpoint().started and solve(viewed), "view only then immediate solution")
	var zero := reload_sheet(viewed)
	t.check(zero.import_time("guest", viewed.export_time(), clock) == OK and zero.time_records().size() == 1
		and zero.time_records()[0].active_ms == 0 and zero.time_records()[0].first_solution, "measured zero")
	var limit := viewed.export_time().get_string_from_utf8().replace('"active_ms":0', '"active_ms":9007199254740991')
	var maximum := reload_sheet(viewed)
	t.check(maximum.import_time("guest", limit.to_utf8_buffer(), clock) == OK
		and maximum.time_records()[0].active_ms == 9007199254740991, "largest safe duration is exact")
	var old := reload_sheet(viewed)
	old.bind_time("guest", Timing.Origin.LEGACY_SOLVED, clock)
	var unknown := reload_sheet(old)
	t.check(unknown.import_time("guest", old.export_time(), clock) == OK
		and unknown.timing.checkpoint().is_empty() and unknown.time_records().is_empty()
		and unknown.export_time() == old.export_time(), "legacy solution remains unknown")
	var partial := fresh()
	partial.bind_time("guest", Timing.Origin.LEGACY_STARTED, clock)
	partial.timing.set_playable(true)
	clock.ticks += 125
	var resumed := reload_sheet(partial)
	t.check(resumed.import_time("guest", partial.export_time(), clock) == OK, "restore partial")
	resumed.timing.set_playable(true)
	clock.ticks += 876
	solve(resumed)
	var closed := reload_sheet(resumed)
	t.check(closed.import_time("guest", resumed.export_time(), clock) == OK and closed.time_records()[0].incomplete
		and closed.time_records()[0].start_unix == null and closed.time_records()[0].active_ms == 1001,
		"unknown start survives completion and reload")
	closed.help_uses = {Session.new_uuid(): "check"}
	closed.help_count = 1
	closed.completion_uses = closed.help_uses.duplicate()
	closed.completion_help_count = 1
	closed.best_stars = 2
	closed.refresh_time_result()
	t.check(closed.time_records()[0].stars == 2 and closed.time_records()[0].checks == 1
		and resumed.time_records()[0].stars == 3 and not closed.export_time().is_empty(),
		"correct restored result in isolation")

static func archive_history(t: SceneTree, p: Profile, solved: Session, clock: Clock) -> void:
	var profile := p.time_profile()
	var expected := solved.time_records()
	var raw := solved.export_time()
	solved.undo()
	t.check(not solved.completed and p.save(solved, solved.view_state) > 0, "persist undo after completion")
	var restored := p.new_session(t.fixture)
	t.check(restored.import_time("guest", raw, clock) != OK and restored.timing == null, "bound profile required")
	t.check(restored.import_time(profile, raw, clock) == OK and restored.timing.checkpoint().is_empty()
		and not restored.completed and restored.best_stars == 3, "frozen completion beats unsolved grid")
	restored.redo()
	t.check(restored.completed and restored.time_records() == expected and restored.export_time() == raw,
		"three-star first and one-star repeat survive redo")
	archive_invalid(t, restored, profile, raw)
	t.check(p.new_attempt(restored) > 0 and restored.bind_time(profile, Timing.Origin.FRESH, clock), "restart after import")
	restored.timing.set_playable(true)
	restored.timing.activity(Timing.Action.COLOR)
	clock.ticks += 700
	t.check(p.new_attempt(restored) > 0 and restored.bind_time(profile, Timing.Origin.FRESH, clock), "discard unfinished")
	restored.timing.set_playable(true)
	restored.timing.activity(Timing.Action.ZOOM)
	clock.ticks += 345
	restored.timing.set_playable(false)
	clock.ticks += 4000
	raw = restored.export_time()
	var live := p.new_session(t.fixture)
	var untouched := raw.get_string_from_utf8().replace('"started":true', '"started":false')
	t.check(live.import_time(profile, untouched.to_utf8_buffer(), clock) == ERR_INVALID_DATA
		and live.timing == null and live.time_records().is_empty(), "bad checkpoint publishes no history")
	t.check(live.import_time(profile, raw, clock) == OK, "restore zoom-only repeat")
	clock.ticks += 5000
	t.check(live.timing.checkpoint().active_ms == 345 and live.player.history.is_empty()
		and live.best_stars == 3 and live.time_records() == expected, "paused with only two completions")
	live.timing.set_playable(true)
	clock.ticks += 600
	t.check(live.import_time(profile, raw, clock) == OK, "retry after more play")
	var before := live.export_time()
	var fork := raw.get_string_from_utf8().replace('"active_ms":345', '"active_ms":346')
	t.check(live.import_time(profile, fork.to_utf8_buffer(), clock) == ERR_ALREADY_IN_USE
		and live.export_time() == before, "divergent clock cannot overwrite live state")
	clock.ticks += 56
	t.check(live.timing.checkpoint().active_ms == 1001 and live.time_records() == expected, "retry never pauses or rewinds")

static func archive_invalid(t: SceneTree, source: Session, profile: String, raw: PackedByteArray) -> void:
	var target := reload_sheet(source)
	var before := Profile.Store.snapshot(target, target.view_state)
	var last: Dictionary = source.time_records().back()
	var old: Dictionary = source.time_records().front()
	var text := raw.get_string_from_utf8()
	var broken := [PackedByteArray([255]), raw.slice(0, -1)]
	for pair: Array in [['"format":', '"extra":1,"format":'], ['"format":', '"format":0,"format":'],
			['"status":"measured"', '"status":false'], ['"picross-time-archive/v1"', '[]'],
			["archive/v1", "archive/v2"], ["measured", "unknown"], ["measured", "open"],
			[profile, "other"], [last.binding.attempt, Session.new_uuid()], [old.binding.attempt, "bad"],
			[old.binding.attempt, last.binding.attempt], ['"revision":%d' % int(source.definition.revision), '"revision":99'],
			['"active_ms":1234', '"active_ms":1.5'], ['"active_ms":1234', '"active_ms":9007199254740992'],
			['"active_ms":1234', '"active_ms":1234.00000000000001'], ['"checks":1', '"checks":true'],
			['"checks":1', '"checks":2'], ['"stars":1', '"stars":3'], ['"incomplete":false', '"incomplete":true'],
			['"first_solution":false', '"first_solution":null']]:
		broken.append(text.replace(pair[0], pair[1]).to_utf8_buffer())
	for index: int in broken.size():
		var bytes: PackedByteArray = broken[index]
		t.check(target.import_time(profile, bytes) == ERR_INVALID_DATA and target.timing == null
			and target.time_records().is_empty() and Profile.Store.snapshot(target, target.view_state) == before,
			"invalid archive %d refused before publication" % index)
	t.check(target.import_time(profile, raw) == OK, "valid retry after corrupt last record")
	var conflict := text.replace('"active_ms":5000', '"active_ms":5001').to_utf8_buffer()
	t.check(target.import_time(profile, conflict) == ERR_ALREADY_IN_USE and target.export_time() == raw,
		"refuse conflict in historical record")

static func first_reveal(t: SceneTree, prior: Array, target: Dictionary, finishing: bool) -> void:
	var profile := Profile.new()
	var adapter := SyncCases.Deferred.new()
	var clock := Clock.new()
	t.check(profile.open_space(Protocol.PRECAMPAIGN, SyncCases.HOST + "/timing-first-" + str(finishing),
		SyncCases.ACCOUNT, SyncCases.DEVICE, SyncCases.EPOCH, true, adapter), "first reveal profile")
	var live := profile.new_session(t.fixture)
	t.check(live.bind_time(profile.time_profile(), Timing.Origin.FRESH, clock), "fresh reveal timer")
	if finishing:
		# Prepare a one-cell finish without signalling any prior activity.
		live.player.commit(prior)
	live.timing.set_playable(true)
	t.check(profile.request_help(live, "reveal", target.index, Callable()) > 0, "reveal as first action")
	live.timing.set_blocked(Timing.Block.FOCUS, true)
	live.timing.activity(Timing.Action.POINTER)
	live.timing.activity(Timing.Action.HELP)
	clock.ticks += 100
	t.check(not live.timing.checkpoint().started and live.help_count == 0
		and live.player.cells[target.index] == -1, "pending reveal and blocked input do not start")
	var delivery: Array = adapter.deliveries.back()
	delivery[1].call(delivery[0], false)
	t.check(not live.timing.checkpoint().started and live.help_count == 0
		and live.player.cells[target.index] == -1, "failed first reveal does not start")
	profile.retry_local()
	delivery = adapter.deliveries.back()
	clock.calendar += 1
	delivery[1].call(delivery[0], true)
	clock.ticks += 500
	clock.calendar += 1
	delivery[1].call(delivery[0], true)
	t.check(live.help_count == 1 and live.player.cells[target.index] == target.after, "first reveal applied once")
	if finishing:
		var records := live.time_records()
		t.check(live.completed and records.size() == 1 and records[0].reveals == 1
			and records[0].active_ms == 0, "blocked first reveal records an immediate solution once")
		return
	var state := live.timing.checkpoint()
	t.check(state.started and state.start_unix == clock.calendar - 1 and state.active_ms == 0,
		"first confirmation starts while blocked without charging time")
	var paused := profile.new_session(t.fixture)
	t.check(paused.bind_time(profile.time_profile(), Timing.Origin.RESUME, clock, state)
		and paused.timing.checkpoint() == state, "zero-time checkpoint matches saved reveal before focus returns")
	live.timing.set_blocked(Timing.Block.HIDDEN, true)
	live.timing.set_blocked(Timing.Block.FOCUS, false)
	clock.ticks += 400
	t.check(live.timing.checkpoint().active_ms == 0, "focus alone cannot resume a hidden sheet")
	live.timing.set_blocked(Timing.Block.HIDDEN, false)
	clock.ticks += 321
	state = live.timing.checkpoint()
	t.check(state.active_ms == 321, "thinking time after last unblock without another action")
	var reopened := profile.new_session(t.fixture)
	var bound := reopened.bind_time(profile.time_profile(), Timing.Origin.RESUME, clock, state)
	t.check(bound, "resume confirmed first reveal from the saved slot")
	if bound:
		clock.ticks += 100
		reopened.timing.set_playable(true)
		clock.ticks += 222
		t.check(reopened.timing.checkpoint().active_ms == 543, "resumed first reveal starts paused")
