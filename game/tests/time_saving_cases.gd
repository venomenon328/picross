extends RefCounted
const Journal = preload("res://tests/time_journal_cases.gd")
const Help = preload("res://tests/timed_help_cases.gd")
const Sync = preload("res://tests/sync_cases.gd")
const Clock = preload("res://tests/attempt_time_cases.gd").Clock
const Timing = preload("res://model/attempt_time.gd")
const Saving = preload("res://model/time_saving.gd")
const Status = Saving.Status

class Local extends Journal.Stop:
	var area := "periodic"
	func _profile_base() -> String:
		return "user://saving/" + area

static func run(t: SceneTree) -> void:
	periodic(t)
	overlap(t)
	retries(t)

static func periodic(t: SceneTree) -> void:
	var p := Local.new()
	var clock := Clock.new()
	t.check(Journal.open(p, false, true), "isolated timed account")
	var s := p.new_session(t.fixture)
	var writer := Saving.new()
	t.check(s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock) and writer.bind(p, s), "fresh writer")
	t.check(not Saving.new().bind(p, s) and p.save(s, s.view_state) == 0, "exclusive writer")
	s.timing.set_playable(true)
	clock.ticks = 100000
	t.check(writer.poll() == Status.IDLE and writer.flush() == Status.IDLE and p.status().slots.is_empty(),
		"viewing has no slot")
	s.timing.activity(Timing.Action.RULER)
	clock.ticks += 29999
	t.check(not writer.due() and writer.poll() == Status.IDLE, "below first threshold")
	var adapter := Sync.Deferred.new()
	p._adapter = adapter
	clock.ticks += 1
	t.check(writer.due() and writer.poll() == Status.PENDING and s.slot_generation == 1, "publish at 30000")
	clock.ticks += 7000
	Help.reply(adapter.deliveries.back(), true)
	t.check(writer.status() == Status.CONFIRMED and p.status().entries.keys() == ["1"], "first projection")
	var checkpoint := {"format":"picross-device-checkpoint/v4","progress_space":Journal.SPACE,
		"account_id":Sync.ACCOUNT,"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,
		"response_status":null,"response_body":null}
	t.check(p.bind_checkpoint(checkpoint, Sync.EPOCH), "device checkpoint")
	var request := p.prepare(1, 0)
	var queue: Dictionary = p.status().entries
	clock.ticks += 22999
	t.check(not writer.due(), "retain millisecond remainder")
	clock.ticks += 1
	t.check(writer.due() and writer.poll() == Status.PENDING and s.slot_generation == 2, "due at 60000")
	Help.reply(adapter.deliveries.back(), true)
	p._adapter = p._journal
	clock.ticks += 125678
	t.check(writer.poll() == Status.CONFIRMED and not writer.due() and s.slot_generation == 3,
		"one late save without catch-up")
	var primary := Journal.expected_empty(s, false, 24)
	t.check(Journal.inventory(p, [Journal.expected_file(s, false, 3, primary, 185678)])
		and FileAccess.get_file_as_bytes(p._store.path_for("t01")) == primary
		and not request.is_empty() and p.resume_request() == request and p.recent_record().is_empty()
		# ZEIT-SYNC-B: time alone queues one upload of the newest time beside the prepared request.
		and p.status().entries.keys() == ["1", "3"] and p.status().entries["1"] == queue["1"]
		and p.status().entries["3"].value == queue["1"].value and int(p.status().entries["3"].attempt_time.active_ms) == 185678,
		"time alone preserves game, prepared request and marker")
	clock.ticks += 29999
	s.view_state.zoom = 36
	t.check(writer.save() == Status.CONFIRMED and s.slot_generation == 4, "regular save before threshold")
	clock.ticks += 1
	t.check(not writer.due() and writer.poll() == Status.CONFIRMED and s.slot_generation == 4, "new basis")
	p._adapter = adapter
	t.check(p.request_help(s, "reveal", 22, Callable()) == 5
		and writer.interrupt(Timing.Block.FOCUS) == Status.PENDING, "pause during reservation")
	Help.reply(adapter.deliveries.back(), true)
	t.check(writer.poll() == Status.PENDING and not writer.detach(), "wait through final help ticket")
	Help.reply(adapter.deliveries.back(), true)
	t.check(writer.poll() == Status.CONFIRMED and s.slot_generation == 5, "help covers elapsed time")
	s.timing.set_blocked(Timing.Block.FOCUS, false)
	clock.ticks += 29999
	t.check(not writer.due() and p.new_attempt(s) == 6 and writer.poll() == Status.PENDING,
		"wait for new attempt")
	Help.reply(adapter.deliveries.back(), true)
	t.check(writer.poll() == Status.STALE, "new attempt invalidates binding")
	t.check(writer.detach() and writer.bind(p, s) and writer.poll() == Status.CONFIRMED
		and not s.timing.checkpoint().started and s.slot_generation == 6, "explicit fresh rebind")
	t.check(writer.detach() and DirAccess.remove_absolute(p._store.path_for("t01")) == OK, "simulate lost Primary")
	var backup := p.load_slot(t.fixture, clock)
	t.check(backup.status == "recovered" and not writer.bind(p, backup.session), "Backup stays read-only")

static func overlap(t: SceneTree) -> void:
	var p := Local.new()
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	t.check(Journal.open(p, true, true, adapter), "isolated timed guest")
	var s := p.new_session(t.fixture)
	Journal.start(t, s, clock)
	var writer := Saving.new()
	clock.ticks = 30000
	t.check(writer.bind(p, s) and writer.poll() == Status.PENDING, "background ticket")
	clock.ticks = 32345
	t.check(writer.interrupt(Timing.Block.FOCUS) == Status.PENDING
		and writer.interrupt(Timing.Block.HIDDEN) == Status.PENDING and adapter.deliveries.size() == 1,
		"two blockers retain one follow-up")
	clock.ticks += 90000000
	clock.calendar -= 86400
	Help.reply(adapter.deliveries.front(), true)
	t.check(writer.status() == Status.PENDING and writer.poll() == Status.PENDING
		and adapter.deliveries.size() == 2, "old confirmation cannot authorize transition")
	Help.reply(adapter.deliveries.back(), true)
	t.check(writer.flush() == Status.CONFIRMED and writer.detach() and s.slot_generation == 2,
		"unchanged pause needs no third save")
	var restart := Local.new()
	t.check(Journal.open(restart, true, false), "restart paused guest")
	var loaded := restart.new_session(t.fixture, {}, clock)
	t.check(loaded.timing.checkpoint().active_ms == 32345 and not writer.bind(p, loaded)
		and writer.bind(restart, loaded), "exact paused checkpoint with owner")
	loaded.timing.set_blocked(Timing.Block.HIDDEN, true)
	loaded.timing.set_blocked(Timing.Block.FOCUS, true)
	loaded.timing.set_playable(true)
	loaded.timing.set_blocked(Timing.Block.FOCUS, false)
	clock.ticks += 999999
	loaded.timing.set_blocked(Timing.Block.HIDDEN, false)
	t.check(writer.flush() == Status.CONFIRMED and loaded.slot_generation == 2, "no resume write")
	clock.ticks += 7655
	restart._adapter = adapter
	Journal.Archive.solve(loaded)
	t.check(writer.poll() == Status.PENDING and loaded.slot_generation == 3, "closed clock forces save")
	loaded.undo()
	t.check(writer.save() == Status.PENDING, "queue undo behind completion")
	Help.reply(adapter.deliveries.back(), true)
	t.check(writer.poll() == Status.PENDING and loaded.slot_generation == 4, "save undo once")
	Help.reply(adapter.deliveries.back(), true)
	var last := Local.new()
	t.check(writer.flush() == Status.CONFIRMED and Journal.open(last, true, false), "restart after undo")
	var final_session := last.new_session(t.fixture)
	var records := final_session.time_records()
	t.check(not final_session.completed and final_session.slot_generation == 4 and records.size() == 1
		and records[0].active_ms == 40000 and records[0].stars == 3 and final_session.best_stars == 3
		and last.status().entries.is_empty() and last.recent_record().is_empty(), "one frozen guest result")

static func retries(t: SceneTree) -> void:
	var p := Local.new()
	p.area = "retry"
	var adapter := Sync.Deferred.new()
	t.check(Journal.open(p, true, true, adapter), "retry guest")
	var s := p.new_session(t.fixture)
	var clock := Clock.new()
	Journal.start(t, s, clock)
	var writer := Saving.new()
	t.check(writer.bind(p, s) and s.gesture.begin(s.player, Vector2i(2, 1), 1)
		and writer.interrupt(Timing.Block.FOCUS) == Status.PENDING and s.slot_generation == 0, "defer preview")
	s.gesture.cancel()
	p.boundary = "before"
	t.check(writer.poll() == Status.FAILED, "rejected before publication")
	p.boundary = ""
	t.check(writer.poll() == Status.FAILED and adapter.deliveries.is_empty(), "no frame retry")
	t.check(writer.retry() == Status.PENDING and s.slot_generation == 1, "retry zero duration start")
	var first: Array = adapter.deliveries.front()
	var foreign: Dictionary = first[0].duplicate(true)
	foreign.ticket = "foreign"
	first[1].call(foreign, true)
	t.check(writer.status() == Status.PENDING, "ignore foreign callback")
	Help.reply(first, false)
	t.check(writer.status() == Status.FAILED and writer.retry() == Status.PENDING, "retry same ticket stage")
	Help.reply(first, true)
	t.check(writer.status() == Status.PENDING and adapter.deliveries.size() == 2, "ignore stale callback")
	Help.reply(adapter.deliveries.back(), true)
	Help.reply(adapter.deliveries.back(), false)
	t.check(writer.flush() == Status.CONFIRMED and s.slot_generation == 1 and s.player.history.is_empty()
		and Journal.inventory(p, [Journal.expected_file(s, true, 1, Journal.expected_empty(s, true, 24), 0)]),
		"only one zero-ms generation without preview")
