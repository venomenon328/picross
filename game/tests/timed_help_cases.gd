extends RefCounted
const JournalCases = preload("res://tests/time_journal_cases.gd")
const Sync = preload("res://tests/sync_cases.gd")
const Clock = preload("res://tests/attempt_time_cases.gd").Clock
const Profile = preload("res://model/account_profile.gd")
const Timing = preload("res://model/attempt_time.gd")
const Session = preload("res://model/session.gd")

class HelpProfile extends JournalCases.Stop:
	func _profile_base() -> String:
		return "user://timed-help/p1"

static func run(t: SceneTree) -> void:
	for guest: bool in [true, false]:
		replay(t, guest)
	for solve: bool in [true, false]: delayed(t, solve)
	limits(t)
	interruptions(t)
	detached(t)

# The remaining T-01 cell is unknown, with solution colour 1.
static func almost_solved(s: Session) -> void:
	var action := []
	for i: int in s.player.cells.size():
		var color := int(s.definition.solution[i / 20][i % 20])
		if color > 0 and i != 22:
			action.append({"index": i, "before": -1, "after": color})
	s.player.commit(action)

static func replay(t: SceneTree, guest: bool) -> void:
	var p := HelpProfile.new()
	t.check(JournalCases.open(p, guest, true), "isolated v6 help profile")
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	var a := s.attempt_id
	JournalCases.start(t, s, clock)
	clock.ticks = 12345
	clock.calendar = 1700000012
	JournalCases.Archive.solve(s)
	t.check(p.save(s, s.view_state) == 1, "A saved")
	var checkpoint := {"format":"picross-device-checkpoint/v4","progress_space":JournalCases.SPACE,
		"account_id":Sync.ACCOUNT,"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,
		"response_status":null,"response_body":null}
	var request := {}
	if not guest:
		t.check(p.bind_checkpoint(checkpoint, Sync.EPOCH), "bind initial request")
		request = p.prepare(1, 0)
		t.check(not request.is_empty() and not request.body.contains("archive") and request.path.begins_with("/v4/"), "v4 prepared A")
	t.check(p.new_attempt(s) == 2, "switch to B")
	var b := s.attempt_id
	clock.calendar = 1700000100
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.COLOR)
	almost_solved(s)
	var calls := []
	var callback := func(v: int) -> void:
		t.check(p.locally_confirmed(v) and s.slot_generation == v, "release after confirmation")
		calls.append(v)
	clock.ticks += 1000
	if p.request_help(s, "check", -1, callback) != 3:
		t.check(false, "check unsaved B")
		return
	var check_id: String = s.help_uses.keys()[0]
	t.check(s.player.cursor == 1 and s.player.history.size() == 1 and s.help_uses == {check_id: "check"}
		and Profile.Protocol.uuid(check_id) and s.checked_errors().is_empty(), "one check without a move")
	var prior := FileAccess.get_file_as_bytes(p._store.path_for("t01"))
	t.check(not prior.is_empty() and p.request_help(s, "reveal", 23, callback) == 0, "reject filled cell")
	clock.ticks += 18876
	var adapter := Sync.Deferred.new()
	if guest: p._adapter = adapter
	var files := Profile.Timed.new(p._root, p)
	var displaced := files._path(p.status().slots[t.fixture.id].backup)
	var directory := displaced.get_base_dir()
	t.check(DirAccess.get_files_at(directory).size() == 2, "check retired first attempt file, kept result")
	clock.calendar = 1700000119 if guest else 1700000120
	if p.request_help(s, "reveal", 22, callback) != 4:
		t.check(false, "solve B by reveal")
		return
	if guest:
		clock.ticks += 1000
		clock.calendar += 1
		t.check(FileAccess.file_exists(displaced), "reservation alone cannot retire Backup")
		reply(adapter.deliveries.back(), true)
		t.check(not s.completed and s.time_records().size() == 1 and calls == [3]
			and FileAccess.file_exists(displaced), "hold solving reveal and old archive")
		var failed: Array = adapter.deliveries.back()
		reply(failed, false)
		p.retry_local()
		reply(failed, true)
		t.check(not p.locally_confirmed(4) and FileAccess.file_exists(displaced),
			"retry waits for its own final confirmation")
		clock.ticks += 3000
		clock.calendar += 3
		reply(adapter.deliveries.back(), true)
	t.check(not FileAccess.file_exists(displaced) and DirAccess.get_files_at(directory).size() == 2,
		"final reveal retires only the displaced Backup")
	var reveal_id: String = s.help_uses.find_key("reveal")
	var basis := {check_id: "check", reveal_id: "reveal"}
	t.check(calls == [3, 4] and s.completed and s.best_stars == 3 and s.attempt_id == b and a != b
		and Profile.Protocol.uuid(reveal_id) and check_id != reveal_id and s.completion_uses == basis
		and s.help_uses == basis and s.player.history.size() == 2
		and s.player.history[1] == [{"index": 22, "before": -1, "after": 1}], "typed solving move")
	var records := s.time_records()
	t.check(records.size() == 2 and records[0].binding.attempt == a and records[0].first_solution
		and records[0].active_ms == 12345 and records[0].start_unix == 1700000000 and records[0].end_unix == 1700000012
		and records[0].stars == 3 and records[0].checks == 0 and records[0].reveals == 0
		and records[1].binding.attempt == b and not records[1].first_solution and records[1].active_ms == 19876
		and records[1].start_unix == 1700000100 and records[1].end_unix == 1700000120
		and records[1].stars == 1 and records[1].checks == 1 and records[1].reveals == 1, "three stars then one")
	s.undo()
	t.check(s.player.cells[22] == -1 and not s.completed and s.help_count == 2 and s.time_records() == records,
		"undo preserves charged result")
	s.redo()
	t.check(s.completed and s.player.cells[22] == 1 and s.help_uses == basis and s.time_records() == records,
		"redo restores only the cell")
	var restart := HelpProfile.new()
	t.check(JournalCases.open(restart, guest, false), "restart after reveal")
	var loaded := restart.new_session(t.fixture, {}, clock)
	t.check(loaded != null and loaded.time_records() == records and loaded.best_stars == 3
		and loaded.completed and loaded.completion_uses == basis and loaded.help_count == 2
		and loaded.slot_generation == 4 and restart.status().slots[t.fixture.id].backup.generation == 3
		and FileAccess.get_file_as_bytes(p._store.path_for("t01", ".bak")) == prior, "restart B and exact Backup")
	var entries: Dictionary = restart.status().entries
	if guest:
		t.check(entries.is_empty(), "guest help stays local")
	else:
		t.check(entries.size() == 2 and entries.has_all(["1", "4"]) and entries["1"].value.attempt.id == a
			and entries["4"].value.attempt.id == b and entries["4"].value.attempt.uses == basis
			and entries["4"].parent_local == 1 and entries["4"].base_server_revision == 0
			and not JSON.stringify(entries["4"]).contains("archive") and entries["4"].attempt_time.status == "measured"
			and int(entries["4"].attempt_time.active_ms) == 19876 and restart.bind_checkpoint(checkpoint, Sync.EPOCH)
			and restart.resume_request() == request, "A bytes and B edit basis survive")
	loaded.undo()
	t.check(restart.request_help(loaded, "reveal", 22, Callable()) == 5 and loaded.completed
		and loaded.help_count == 3 and loaded.remaining_help("reveal") == 1 and loaded.completion_uses == basis
		and restart.new_session(t.fixture).time_records() == records, "later reveal cannot rescore B")

static func account(t: SceneTree, suffix: String, create: bool, adapter: RefCounted = null) -> HelpProfile:
	var p := HelpProfile.new()
	t.check(p.open_space(JournalCases.SPACE, JournalCases.HOST + "/" + suffix, Sync.ACCOUNT,
		Sync.DEVICE, Sync.EPOCH, create, adapter, true), "isolated timed help " + suffix)
	return p

static func reply(delivery: Array, success: bool) -> void:
	delivery[1].call(delivery[0], success)

static func delayed(t: SceneTree, solve: bool) -> void:
	var adapter := Sync.Deferred.new()
	var name := "solve" if solve else "open"
	var p := account(t, name, true, adapter)
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	var calls := []
	var callback := func(v: int) -> void: calls.append(v)
	t.check(p.request_help(s, "reveal", 22, callback) == 0, "missing timer")
	t.check(s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock), "bind first help")
	s.timing.set_playable(true)
	var other := account(t, name, false)
	s.timing._binding.profile = "foreign"
	t.check(p.request_help(s, "reveal", 22, callback) == 0, "wrong clock binding")
	s.timing._binding.profile = p.time_profile()
	s.gesture.begin(s.player, Vector2i.ZERO, 1)
	t.check(p.request_help(s, "reveal", 22, callback) == 0, "gesture owns input")
	s.gesture.cancel()
	t.check(other.request_help(s, "reveal", 22, callback) == 0 and p.request_help(s, "check", -1, callback) == 0
		and p.request_help(s, "reveal", -1, callback) == 0 and p.request_help(s, "reveal", 0, callback) == 0
		and p.request_help(s, "reveal", 400, callback) == 0 and p.request_help(s, "invalid", 22, callback) == 0
		and not s.timing.checkpoint().started and adapter.deliveries.is_empty(), "invalid help has no effect")
	if solve: almost_solved(s)
	var id := s.attempt_id
	var primary := p._store.path_for("t01")
	t.check(p.request_help(s, "reveal", 22, callback) == 1 and not FileAccess.file_exists(primary)
		and p.status().local == 0 and p.new_session(t.fixture) == null, "reservation alone publishes nothing")
	s.timing.set_blocked(Timing.Block.FOCUS, true)
	var first: Array = adapter.deliveries.back()
	t.check(first[0].stage == "help_reservation" and first[0].local == 1, "reservation ticket")
	reply(first, false)
	t.check(p.local_failed() and s.help_count == 0 and not s.timing.checkpoint().started, "failed reservation")
	p.retry_local()
	var accepted: Array = adapter.deliveries.back()
	reply(first, true)
	accepted[1].call(first[0], true)
	t.check(not FileAccess.file_exists(primary) and adapter.deliveries.size() == 2, "foreign reservation ignored")
	clock.ticks = 30000
	clock.calendar = 1700000030
	reply(accepted, true)
	var final: Array = adapter.deliveries.back()
	t.check(adapter.deliveries.size() == 3 and final[0].stage == "help_save" and final[0].local == 1
		and final[0].ticket != accepted[0].ticket and p.status().local == 1
		and not p.locally_confirmed(1) and s.help_count == 0 and not s.timing.checkpoint().started
		and s.player.cells[22] == -1 and calls.is_empty(), "confirmed timestamp precedes release")
	var journal := FileAccess.get_file_as_bytes(p._journal.path)
	var ref: Dictionary = p.status().slots[t.fixture.id].primary
	var archive := Profile.Timed.new(p._root, p)._path(ref)
	var attempt: Dictionary = p.status().entries["1"].value.attempt
	for i: int in 2:
		var old := final
		reply(old, false)
		t.check(p.local_failed() and p.save(s, s.view_state) == 0 and p.new_attempt(s) == 0
			and p.request_help(s, "reveal", 22, callback) == 0, "failed final blocks competition")
		p.retry_local()
		p.retry_local()
		final = adapter.deliveries.back()
		reply(old, true)
		final[1].call(accepted[0], true)
		t.check(adapter.deliveries.size() == 4 + i and not p.locally_confirmed(1)
			and calls.is_empty() and s.player.cells[22] == -1, "late or foreign final ignored")
	clock.calendar += 60
	clock.ticks += 60000
	reply(final, true)
	reply(final, true)
	reply(accepted, true)
	t.check(calls == [1] and p.locally_confirmed(1) and p.flush_confirmed() and s.help_count == 1
		and s.help_uses == attempt.uses and s.attempt_id == id and s.player.cells[22] == 1
		and FileAccess.get_file_as_bytes(p._journal.path) == journal and FileAccess.get_sha256(primary) == ref.primary_sha256
		and FileAccess.get_sha256(archive) == ref.archive_sha256 and not FileAccess.file_exists(p._store.path_for("t01", ".bak")),
		"two retries release original generation once without rotation")
	var restored := account(t, name, false).new_session(t.fixture)
	t.check(restored != null and restored.export_time() == s.export_time() and restored.help_uses == s.help_uses
		and restored.player.history == s.player.history, "first reveal restarts exactly")
	if solve:
		var records := s.time_records()
		t.check(s.completed and records.size() == 1 and records[0].first_solution and records[0].active_ms == 0
			and records[0].stars == 2 and records[0].checks == 0 and records[0].reveals == 1
			and records[0].start_unix == 1700000030 and records[0].end_unix == 1700000030, "instant first solve")
		return
	s.timing.set_blocked(Timing.Block.HIDDEN, true)
	s.timing.set_blocked(Timing.Block.FOCUS, false)
	clock.ticks += 500
	t.check(s.timing.checkpoint().active_ms == 0 and s.timing.checkpoint().start_unix == 1700000030, "still hidden")
	s.timing.set_blocked(Timing.Block.HIDDEN, false)
	clock.ticks += 123
	t.check(s.timing.checkpoint().active_ms == 123, "resume only after final blocker")
	t.check(p.request_help(s, "check", -1, callback) == 2 and p.new_attempt(s) == 0
		and p.request_help(s, "check", -1, callback) == 0 and p.save(s, s.view_state) == 0, "reserve running check")
	clock.ticks += 2500
	reply(adapter.deliveries.back(), true)
	clock.ticks += 4000
	reply(adapter.deliveries.back(), true)
	t.check(calls == [1, 2] and s.timing.checkpoint().active_ms == 123 and s.player.cursor == 1
		and p.new_session(t.fixture).timing.checkpoint().active_ms == 123, "running check excludes both waits")
	p._store.fail_step = "after_temp"
	t.check(p.request_help(s, "reveal", 23, callback) == 3, "reserve before write error")
	var aborted: Array = adapter.deliveries.back()
	clock.ticks += 2000
	reply(aborted, true)
	clock.ticks += 10
	t.check(p.flush_confirmed() and not p.locally_confirmed(3) and p.status().local == 2
		and calls == [1, 2] and s.help_count == 2 and s.timing.checkpoint().active_ms == 133, "safe deferred abort")
	p._store.fail_step = ""
	t.check(p.request_help(s, "reveal", 24, callback) == 3, "new reservation after safe abort")
	reply(aborted, true)
	reply(adapter.deliveries.back(), true)
	reply(adapter.deliveries.back(), true)
	t.check(calls == [1, 2, 3] and s.player.cells[23] == -1 and s.player.cells[24] == 1,
		"aborted ticket cannot release the new target")
	var files := Profile.Timed.new(p._root, p)
	var before := files._path(p.status().slots[t.fixture.id].backup)
	var nested := func(v: int) -> void:
		t.check(v == 4 and not p._journal.locked and not FileAccess.file_exists(before), "retire before recipient")
		t.check(p.save(s, s.view_state) == 5, "immediate nested time save")
	t.check(p.request_help(s, "check", -1, nested) == 4, "reserve before nested save")
	reply(adapter.deliveries.back(), true)
	var final_help: Array = adapter.deliveries.back()
	var predecessor := files._path(p.status().slots[t.fixture.id].primary)
	reply(final_help, true)
	reply(final_help, true)
	t.check(FileAccess.file_exists(predecessor) and not p.locally_confirmed(5), "duplicate cannot affect nested save")
	reply(adapter.deliveries.back(), true)
	t.check(not FileAccess.file_exists(predecessor) and p.locally_confirmed(5) and p.new_session(t.fixture).help_count == 4,
		"nested save retires only its own predecessor")

static func limits(t: SceneTree) -> void:
	var p := account(t, "limits", true)
	var s := p.new_session(t.fixture)
	var clock := Clock.new()
	t.check(s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock), "stock timer")
	for i: int in 3:
		t.check(p.request_help(s, "reveal", 22 + i, Callable()) == 1 + 2 * i
			and p.request_help(s, "reveal", 22 + i, Callable()) == 0
			and p.request_help(s, "check", -1, Callable()) == 2 + 2 * i, "charge one of each")
	t.check(p.request_help(s, "reveal", 25, Callable()) == 0 and p.request_help(s, "check", -1, Callable()) == 0
		and s.help_uses.size() == 6 and s.player.cursor == 3 and p.status().local == 6, "independent limits")
	Sync.write(p._store.path_for("t01"), "damaged")
	var backup := p.new_session(t.fixture)
	t.check(backup != null and backup.slot_generation == 5 and backup.remaining_help("check") == 1
		and p.request_help(backup, "check", -1, Callable()) == 0, "backup retains its own uses and is read-only")

static func interruptions(t: SceneTree) -> void:
	var p := account(t, "abort", true)
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	var calls := []
	var callback := func(v: int) -> void: calls.append(v)
	t.check(s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock), "abort timer")
	s.timing.set_playable(true)
	p._store.fail_step = "after_temp"
	t.check(p.request_help(s, "reveal", 22, callback) == 0 and p.flush_confirmed() and p.status().local == 0
		and not s.timing.checkpoint().started and s.help_count == 0 and s.player.cursor == 0, "safe first abort")
	p._store.fail_step = ""
	s.timing.activity(Timing.Action.ZOOM)
	almost_solved(s)
	clock.ticks = 321
	t.check(p.save(s, s.view_state) == 1, "save before interrupted reveal")
	var primary := p._store.path_for("t01")
	var original := FileAccess.get_file_as_bytes(primary)
	var prior := p.status()
	var id := s.attempt_id
	for boundary: String in ["before", "intent", "finish"]:
		p.boundary = boundary
		clock.ticks += 10
		clock.calendar += 1
		t.check(p.request_help(s, "reveal", 22, callback) == 0 and s.help_count == 0 and not s.completed
			and s.player.cells[22] == -1 and calls.is_empty() and not p.locally_confirmed(2), "no release " + boundary)
		if boundary == "before":
			t.check(p.flush_confirmed() and p.status() == prior and s.timing.checkpoint().active_ms == 331,
				"safe failure leaves live game usable")
			continue
		var pending: Dictionary = p.reconciliation().state.intent
		for _retry: int in 2:
			p = account(t, "abort", false)
			s = p.new_session(t.fixture, {}, clock)
			t.check(s != null and s.attempt_id == id and p.status().intent.is_empty(), "reopen interrupted help")
			if boundary == "intent":
				t.check(p.status() == prior and s.help_count == 0 and s.timing.checkpoint().active_ms == 321
					and FileAccess.get_file_as_bytes(primary) == original, "recover old pair")
			else:
				var records := s.time_records()
				t.check(p.status().local == 2 and p.status().entries.keys() == ["2"] and s.completed
					and records.size() == 1 and records[0].active_ms == 331 and records[0].stars == 2
					and records[0].end_unix == 1700000003 and s.help_uses == pending.value.attempt.uses
					and s.help_count == 1 and FileAccess.get_file_as_bytes(p._store.path_for("t01", ".bak")) == original,
					"finish exchanged pair exactly once")
		s.timing.set_playable(true)

static func detached(t: SceneTree) -> void:
	var adapter := Sync.Deferred.new()
	var p := account(t, "detach", true, adapter)
	var s := p.new_session(t.fixture)
	var calls := []
	t.check(s.bind_time(p.time_profile(), Timing.Origin.FRESH, Clock.new()), "detached timer")
	t.check(p.request_help(s, "reveal", 22, func(v: int) -> void: calls.append(v)) == 1, "reserve before detach")
	reply(adapter.deliveries.back(), true)
	s.start_attempt(JournalCases.SPACE)
	var replacement := s.attempt_id
	reply(adapter.deliveries.back(), true)
	t.check(s.attempt_id == replacement and s.help_count == 0 and s.timing == null and s.player.cells[22] == -1
		and not p.locally_confirmed(1) and calls.is_empty(), "never overwrite a replaced attempt")
