extends RefCounted
const Profile = preload("res://model/account_profile.gd")
const Timing = preload("res://model/attempt_time.gd")
const Session = preload("res://model/session.gd")
const Clock = preload("res://tests/attempt_time_cases.gd").Clock
const Sync = preload("res://tests/sync_cases.gd")
const Archive = preload("res://tests/time_archive_store_cases.gd")
const SPACE := "precampaign-v1"
const HOST := Sync.HOST + "/journal"

# Separate from the v5 guest used elsewhere in this same disposable process.
class Isolated extends Profile:
	func _profile_base() -> String:
		return "user://journal-test/p1"

class Stop extends Isolated:
	var boundary := ""
	func _publish(next: Dictionary) -> bool:
		if boundary == "before" and not next.intent.is_empty(): return false
		if boundary == "finish" and next.intent.is_empty(): return false
		var ok := super._publish(next)
		if ok and boundary == "intent" and not next.intent.is_empty():
			_blocked = "blocked.interrupted"
			return false
		return ok

static func open(p: Profile, guest: bool, create: bool, adapter: RefCounted = null, timed: bool = true) -> bool:
	if guest: return p.open_guest(SPACE, create, adapter, timed)
	return p.open_space(SPACE, HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, create, adapter, timed)

static func start(t: SceneTree, s: Session, clock: Clock) -> void:
	t.check(s.bind_time(s._time_profile, Timing.Origin.FRESH, clock), "attach fresh timer")
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.RULER)

static func run(t: SceneTree) -> void:
	roundtrip(t, false)
	roundtrip(t, true)
	interruptions(t)
	for existing: bool in [false, true]:
		for recover: bool in [false, true]:
			retry_after_temp(t, existing, recover)
	callbacks(t)
	compatibility(t)

static func expected_empty(s: Session, guest: bool, zoom: int) -> PackedByteArray:
	var cells := []
	cells.resize(400)
	cells.fill(-1)
	var view := s.view_state.duplicate(true)
	view.zoom = zoom
	var expected := {"format": "picross-save/v3" if guest else "picross-account-save/v3",
		"definition_id": "T-01", "definition_revision": s.definition.revision, "width": 20, "height": 20,
		"progress_space": SPACE, "baseline": {"cells": cells, "undo_used": false, "completed": false},
		"cells": cells, "history": [], "cursor": 0, "undo_used": false, "completed": false, "view": view,
		"attempt": {"id": s.attempt_id, "help_count": 0, "uses": {}, "completion_uses": null},
		"performance": {"best_stars": 0, "ever_solved": false}}
	return (JSON.stringify(expected, "", true, true) + "\n").to_utf8_buffer()

static func roundtrip(t: SceneTree, guest: bool) -> void:
	var p := Isolated.new()
	if not open(p, guest, true):
		t.check(false, "initialize isolated v6")
		return
	var initial := FileAccess.get_file_as_bytes(p._journal.path)
	t.check(not open(Isolated.new(), guest, false, null, false) and not open(Isolated.new(), guest, true)
		and FileAccess.get_file_as_bytes(p._journal.path) == initial, "v5 and reinitialization refuse v6")
	var s := p.new_session(t.fixture)
	var stale := p.new_session(t.fixture)
	var clock := Clock.new()
	var id: String = t.fixture.id
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	t.check(p.save(s, s.view_state) == 0 and not FileAccess.file_exists(primary), "missing timer")
	start(t, s, clock)
	start(t, stale, clock)
	clock.ticks = 12345
	var a := expected_empty(s, guest, 24)
	if p.save(s, s.view_state) != 1:
		t.check(false, "first paired save")
		return
	t.check(p.locally_confirmed(1) and FileAccess.get_file_as_bytes(primary) == a
		and not FileAccess.file_exists(backup) and p.status().slots[id].backup == null, "A has no backup")
	t.check(p.save(stale, stale.view_state) == 0 and p.new_attempt(s) == 0
		and p.request_help(s, "reveal", 21, Callable()) == 0, "stale session and unsupported changes")
	var request := {}
	var checkpoint := {"format":"picross-device-checkpoint/v3","progress_space":SPACE,"account_id":Sync.ACCOUNT,
		"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,"response_status":null,"response_body":null}
	if not guest:
		t.check(p.bind_checkpoint(checkpoint, Sync.EPOCH), "isolated checkpoint")
		request = p.prepare(1, 0)
		t.check(not request.is_empty() and not request.body.contains("archive") and not request.body.contains("time"),
			"ordinary v3 request")
	var queue: Dictionary = p.status().entries
	t.check(queue.keys() == ([] if guest else ["1"]), "only A queued for account")
	clock.ticks = 19876
	s.view_state.zoom = 36
	var b := expected_empty(s, guest, 36)
	t.check(a != b and p.save(s, s.view_state) == 2 and FileAccess.get_file_as_bytes(primary) == b
		and FileAccess.get_file_as_bytes(backup) == a, "B rotates exactly A")
	var at_b := p.new_session(t.fixture)
	t.check(at_b != null and at_b.timing.checkpoint().active_ms == 19876, "B owns its time")
	var other := p.new_session(Profile.Definition.load_fixture("t04"))
	start(t, other, clock)
	clock.ticks = 20000
	t.check(p.save(other, other.view_state) == 3, "second sheet")
	clock.ticks = 25000
	t.check(p.save(s, s.view_state) == 4 and FileAccess.get_file_as_bytes(primary) == b
		and FileAccess.get_file_as_bytes(backup) == a and p.status().slots[id].backup.generation == 1
		and p.status().slots[id].primary.generation == 4 and p.recent_record().is_empty()
		and s.player.history.is_empty(), "C updates only the reference")
	var restarted := Isolated.new()
	if not open(restarted, guest, false):
		t.check(false, "reopen C")
		return
	t.check(restarted.save(s, s.view_state) == 0, "reject another profile instance")
	var restored := restarted.new_session(t.fixture, {}, clock)
	var second := restarted.new_session(other.definition)
	clock.ticks += 700
	if restored == null or second == null:
		t.check(false, "both sheets restore")
		return
	t.check(restored.slot_generation == 4 and restored.timing.checkpoint().active_ms == 25000
		and restored.view_state.zoom == 36 and second.slot_generation == 3 and second.timing.checkpoint().active_ms == 124,
		"per-sheet generation and paused time")
	var entries: Dictionary = restarted.status().entries
	if guest:
		t.check(entries.is_empty(), "guest stays local")
	else:
		t.check(entries.size() == 2 and entries.has_all(["1","3"]) and entries["1"] == queue["1"]
			and restarted.bind_checkpoint(checkpoint, Sync.EPOCH)
			and restarted.resume_request() == request, "exact request and queue survive B and C")
	var path := Profile.Timed.new(p._root, p)._path(p.status().slots[id].primary)
	var saved := FileAccess.get_file_as_string(path)
	t.check(DirAccess.remove_absolute(path) == OK and restarted.load_slot(t.fixture).get("time_error") == ERR_FILE_NOT_FOUND
		and restarted.new_session(t.fixture) == null, "no rollback for a missing C archive")
	Sync.write(path, "broken")
	t.check(restarted.load_slot(t.fixture).get("time_error") == ERR_FILE_CORRUPT
		and restarted.save(restored, restored.view_state) == 0 and FileAccess.get_file_as_bytes(primary) == b,
		"corrupt time is separate from slot damage")
	Sync.write(path, saved)
	tamper(t, restarted, guest, id)
	Sync.write(primary, "broken")
	var fallback := restarted.new_session(t.fixture)
	t.check(fallback != null and fallback.slot_generation == 1 and fallback.timing.checkpoint().active_ms == 12345
		and fallback.view_state.zoom == 24 and restarted.save(fallback, fallback.view_state) == 0
		and restarted.repair_from_backup(t.fixture) == 0 and restarted.restart_error_slot(id) == null
		and FileAccess.get_file_as_string(primary) == "broken", "read-only A backup")

static func tamper(t: SceneTree, p: Profile, guest: bool, id: String) -> void:
	var path := p._journal.path
	var original := FileAccess.get_file_as_string(path)
	var envelope: Dictionary = JSON.parse_string(original)
	var payload: String = envelope.payload
	var binding: Dictionary = p.status().slots[id].primary.binding
	for bad: String in [
		payload.replace('"profile":"' + binding.profile + '"', '"profile":"stranger"'),
		payload.replace('"generation":4', '"generation":3'),
		payload.replace('"generation":4', '"generation":4.00000000000000001'),
		payload.replace('"generation":4', '"generation":4,"generation":4'),
		payload.replace('"generation":1', '"generation":3'),
		payload.replace('"backup":', '"extra":null,"backup":')]:
		envelope.payload = bad
		envelope.sha256 = bad.sha256_text()
		Sync.write(path, JSON.stringify(envelope) + "\n")
		t.check(bad != payload and not open(Isolated.new(), guest, false), "reject rechecksummed bad binding or generation")
	Sync.write(path, original)

static func interrupted_profile(t: SceneTree, create: bool) -> Stop:
	var p := Stop.new()
	t.check(p.open_space(SPACE, HOST + "/stop", Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, create, null, true),
		"open interrupted profile")
	return p

static func interruptions(t: SceneTree) -> void:
	var p := interrupted_profile(t, true)
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	start(t, s, clock)
	clock.ticks = 100
	t.check(p.save(s, s.view_state) == 1, "initial confirmed pair")
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var original := FileAccess.get_file_as_bytes(primary)
	# First leave an uncommitted archive, then cancel an unchanged pre-state,
	# then finish the byte-identical intent and the fully rotated target.
	for boundary: String in ["before", "intent", "same", "finish"]:
		p.boundary = "intent" if boundary == "same" else boundary
		s.timing.set_playable(true)
		clock.ticks += 100
		if boundary == "intent": s.view_state.zoom = 36
		if boundary == "finish": Archive.solve(s)
		var expected := 1
		if boundary == "same": expected = 2
		if boundary == "finish": expected = 3
		t.check(p.save(s, s.view_state) == 0 and not p.locally_confirmed(expected if expected > 1 else 2),
			"interruption never claims success " + boundary)
		if boundary == "same":
			var reference: Dictionary = p.reconciliation().state.intent.time
			var path := Profile.Timed.new(p._root, p)._path(reference)
			var exact := FileAccess.get_file_as_string(path)
			Sync.write(path, "damaged")
			var blocked := Isolated.new()
			t.check(not blocked.open_space(SPACE, HOST + "/stop", Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
				and FileAccess.get_file_as_string(path) == "damaged" and FileAccess.get_file_as_bytes(primary) == original,
				"identical bytes cannot confirm a damaged target")
			Sync.write(path, exact)
		for _retry: int in 2:
			p = interrupted_profile(t, false)
			s = p.new_session(t.fixture, {}, clock)
			if s == null:
				t.check(false, "reopen " + boundary)
				return
			t.check(s.slot_generation == expected and p.status().intent.is_empty()
				and p.status().entries.size() == 1, "idempotent recovery " + boundary)
			if expected < 3:
				t.check(s.timing.checkpoint().active_ms == expected * 100 and FileAccess.get_file_as_bytes(primary) == original
					and not FileAccess.file_exists(backup), "only committed time, no invented backup")
			else:
				t.check(s.completed and s.time_records().size() == 1 and s.time_records()[0].active_ms == 300
					and s.timing.checkpoint().is_empty() and FileAccess.get_file_as_bytes(backup) == original,
					"one frozen completion and real rotation")
	Sync.write(primary, "broken")
	p = interrupted_profile(t, false)
	s = p.new_session(t.fixture)
	t.check(s != null and s.best_stars == 3 and not s.completed and s.slot_generation == 2
		and s.timing.checkpoint().active_ms == 200 and p.save(s, s.view_state) == 0, "earlier clock, later best")

static func retry_after_temp(t: SceneTree, existing: bool, recover: bool) -> void:
	var server := HOST + ("/existing" if existing else "/first") + ("/recover" if recover else "/direct")
	var p := Stop.new()
	t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, null, true), server)
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	start(t, s, clock)
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var temp := p._store.path_for("t01", ".tmp")
	var original := expected_empty(s, false, 24)
	var previous := expected_empty(s, false, 32)
	# Derive canonical bytes before JSON decoding turns integer view fields into floats.
	var expected := expected_empty(s, false, 40)
	if existing:
		clock.ticks = 100
		t.check(p.save(s, s.view_state) == 1, "initial save")
		clock.ticks = 200
		s.view_state.zoom = 32
		t.check(p.save(s, s.view_state) == 2, "establish primary and backup")
	var prior := p.status()
	var attempt := s.attempt_id
	clock.ticks = 300
	s.view_state.zoom = 36
	var candidate := expected_empty(s, false, 36)
	p._store.fail_step = "after_temp"
	if recover: p.boundary = "finish"
	t.check(p.save(s, s.view_state) == 0, "abort after verified temp")
	if not recover: t.check(p.status() == prior, "direct failure cancels intent")
	if recover:
		# Replay the durable intent just before cleanup, then interrupt again
		# between removing its temp and publishing the cancellation.
		var journal := FileAccess.get_file_as_bytes(p._journal.path)
		t.check(not p.reconciliation().state.intent.is_empty(), "intent survives failed cancellation")
		Sync.write(temp, "damaged")
		t.check(not Isolated.new().open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
			and FileAccess.get_file_as_string(temp) == "damaged", "preserve unrelated temp")
		Sync.write(temp, candidate.get_string_from_utf8())
		var interrupted := Stop.new()
		interrupted.boundary = "finish"
		t.check(not interrupted.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
			and FileAccess.get_file_as_bytes(p._journal.path) == journal, "lost cancellation keeps intent")
	t.check(not FileAccess.file_exists(temp), "remove only verified candidate before clearing intent")
	for _retry: int in 2:
		p = Stop.new()
		t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
			and p.status() == prior, "restore exact prior journal " + server)
		s = p.new_session(t.fixture, {}, clock)
		if s == null:
			t.check(false, "load after cancellation")
			return
		if existing:
			t.check(s.slot_generation == 2 and s.timing.checkpoint().active_ms == 200 and s.attempt_id == attempt
				and FileAccess.get_file_as_bytes(primary) == previous and FileAccess.get_file_as_bytes(backup) == original,
				"no rotation or elapsed time from cancelled save")
		else:
			t.check(s.slot_generation == 0 and s.attempt_id != attempt and not FileAccess.file_exists(primary)
				and not FileAccess.file_exists(backup), "new attempt after cancelled first save")
	if existing:
		s.timing.set_playable(true)
	else:
		start(t, s, clock)
		expected = expected_empty(s, false, 40)
	clock.ticks += 57
	s.view_state.zoom = 40
	var version := 3 if existing else 1
	if not recover:
		Sync.write(temp, expected.get_string_from_utf8())
		t.check(p.save(s, s.view_state) == 0 and p.status() == prior and FileAccess.get_file_as_bytes(temp) == expected,
			"identical temp without an intent is not ours")
		t.check(DirAccess.remove_absolute(temp) == OK, "remove injected test file")
	if p.save(s, s.view_state) != version:
		t.check(false, "save different bytes after restart " + server)
		return
	for _retry: int in 2:
		p = Stop.new()
		t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true), "reopen retry")
		s = p.new_session(t.fixture)
		var state := p.status()
		t.check(s != null and s.slot_generation == version and p.locally_confirmed(version)
			and s.timing.checkpoint().active_ms == (257 if existing else 57) and s.time_records().is_empty(),
			"retry confirms exactly one time generation " + server)
		t.check(FileAccess.get_file_as_bytes(primary) == expected and state.intent.is_empty(), "exact retry bytes " + server)
		t.check(state.entries.keys() == ["1"] and state.entries["1"].value.attempt.id == s.attempt_id
			and (not existing or state.entries == prior.entries), "one pending progress entry " + server)
		var slot: Dictionary = state.slots[t.fixture.id]
		if existing:
			t.check(slot.backup == prior.slots[t.fixture.id].primary and FileAccess.get_file_as_bytes(backup) == previous,
				"only the committed primary rotates")
		else:
			t.check(slot.backup == null and not FileAccess.file_exists(backup), "no backup on first save")

static func callbacks(t: SceneTree) -> void:
	var p := Isolated.new()
	var adapter := Sync.Deferred.new()
	var server := HOST + "/callbacks"
	t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, adapter, true), "defer confirmation")
	var s := p.new_session(t.fixture)
	var clock := Clock.new()
	start(t, s, clock)
	clock.ticks = 50
	t.check(p.save(s, s.view_state) == 1 and p.new_session(t.fixture) == null, "pending generation hidden")
	var first: Array = adapter.deliveries.back()
	var journal := FileAccess.get_file_as_bytes(p._journal.path)
	first[1].call(first[0], false)
	t.check(p.local_failed() and p.save(s, s.view_state) == 0, "failure requires retry")
	p.retry_local()
	p.retry_local()
	var retry: Array = adapter.deliveries.back()
	first[1].call(first[0], true)
	retry[1].call(first[0], true)
	t.check(not p.locally_confirmed(1) and adapter.deliveries.size() == 2, "stale and foreign ticket")
	retry[1].call(retry[0], true)
	t.check(p.locally_confirmed(1) and p.flush_confirmed() and FileAccess.get_file_as_bytes(p._journal.path) == journal,
		"retry identical generation")
	clock.ticks += 60
	t.check(p.save(s, s.view_state) == 2, "new time generation")
	var latest: Array = adapter.deliveries.back()
	retry[1].call(retry[0], true)
	t.check(not p.locally_confirmed(2), "late callback cannot confirm successor")
	latest[1].call(latest[0], true)
	t.check(p.new_session(t.fixture).timing.checkpoint().active_ms == 110, "exact total after retry")
	s.view_state.zoom = 32
	p._store.fail_step = "after_temp"
	for _retry: int in 2:
		t.check(p.save(s, s.view_state) == 0 and p.status().intent.is_empty() and p.status().local == 2,
			"retryable failure leaves committed pair")
	p._store.fail_step = ""
	t.check(p.save(s, s.view_state) == 3, "retry after verified temp")
	var accepted: Array = adapter.deliveries.back()
	accepted[1].call(accepted[0], true)
	p._store.fail_step = "after_rotation"
	s.view_state.zoom = 36
	t.check(p.save(s, s.view_state) == 0, "stop inside rotation")
	var path := p._store.path_for("t01", ".bak")
	var old := FileAccess.get_file_as_bytes(path)
	for _retry: int in 2:
		t.check(not Isolated.new().open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
			and not old.is_empty() and FileAccess.get_file_as_bytes(path) == old
			and not FileAccess.file_exists(p._store.path_for("t01")), "partial rotation stays blocked and preserved")

static func compatibility(t: SceneTree) -> void:
	var p := Isolated.new()
	var server := HOST + "/standard"
	t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true), "default v5")
	var s := p.new_session(t.fixture)
	t.check(p.save(s, s.view_state) == 1, "v5 without time binding")
	var raw := FileAccess.get_file_as_string(p._journal.path)
	var reopened := Isolated.new()
	t.check(JSON.parse_string(raw).format == "picross-local-sync/v5"
		and not Isolated.new().open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
		and reopened.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH)
		and reopened.new_session(t.fixture).attempt_id == s.attempt_id
		and FileAccess.get_file_as_string(p._journal.path) == raw, "v5 round trip and no conversion")
