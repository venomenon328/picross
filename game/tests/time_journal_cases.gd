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
	rotations(t)
	cleanup_failures(t)
	compatibility(t)
	for guest: bool in [true, false]: attempts(t, guest)
	attempt_callbacks(t)
	attempt_interruptions(t)

static func expected_empty(s: Session, guest: bool, zoom: int, best: int = 0) -> PackedByteArray:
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
		"performance": {"best_stars": best, "ever_solved": best > 0}}
	return (JSON.stringify(expected, "", true, true) + "\n").to_utf8_buffer()

# Derive names from the specified bytes, independently of the journal and store.
static func expected_file(s: Session, guest: bool, generation: int, primary: PackedByteArray, ms: int) -> Dictionary:
	var binding := {"profile": "guest" if guest else HOST.sha256_text() + "/" + Sync.ACCOUNT,
		"space": SPACE, "puzzle": s.definition.id, "revision": int(s.definition.revision), "attempt": s.attempt_id}
	var checkpoint := {"binding": binding, "active_ms": ms, "started": true, "incomplete": false, "start_unix": 1700000000}
	var archive := {"format": "picross-time-archive/v1", "binding": binding, "status": "open",
		"checkpoint": checkpoint, "records": []}
	var ref := {"format": "picross-time-ref/v1", "binding": binding, "generation": generation,
		"primary_sha256": primary.get_string_from_utf8().sha256_text(), "archive_sha256": JSON.stringify(archive).sha256_text()}
	return {"name": JSON.stringify(ref).sha256_text() + ".json", "hash": ref.archive_sha256}

static func inventory(p: Profile, expected: Array) -> bool:
	var directory := p._root.path_join("time-archives")
	if DirAccess.get_files_at(directory).size() != expected.size(): return false
	for item: Dictionary in expected:
		if FileAccess.get_sha256(directory.path_join(item.name)) != item.hash: return false
	return true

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
	t.check(p.save(stale, stale.view_state) == 0 and p.new_attempt(stale) == 0
		and p.request_help(stale, "reveal", 22, Callable()) == 0, "stale session cannot save, switch or reveal")
	t.check(p.request_help(s, "reveal", 21, Callable()) == 0, "current session rejects a background cell")
	var request := {}
	# ZEIT-SYNC-B: a v6 account uploads over v4, with the confirmed absolute time.
	var checkpoint := {"format":"picross-device-checkpoint/v4","progress_space":SPACE,"account_id":Sync.ACCOUNT,
		"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,"response_status":null,"response_body":null}
	if not guest:
		t.check(p.bind_checkpoint(checkpoint, Sync.EPOCH), "isolated checkpoint")
		request = p.prepare(1, 0)
		var sent: Variant = JSON.parse_string(request.get("body", "null"))
		t.check(not request.is_empty() and not request.body.contains("archive") and request.path.begins_with("/v4/spaces/")
			and sent.format == "picross-sync/v4" and sent.time.attempt_id == sent.save.attempt.id
			and sent.time.status == "open" and sent.time.end_unix == null
			and int(sent.time.active_ms) == int(p._time_bases[t.fixture.id].active_ms),
			"v4 request with absolute time")
	var queue: Dictionary = p.status().entries
	t.check(queue.keys() == ([] if guest else ["1"]), "only A queued for account")
	clock.ticks = 19876
	s.view_state.zoom = 36
	var b := expected_empty(s, guest, 36)
	t.check(a != b and p.save(s, s.view_state) == 2 and FileAccess.get_file_as_bytes(primary) == b
		and FileAccess.get_file_as_bytes(backup) == a, "B rotates exactly A")
	var file_a := expected_file(s, guest, 1, a, 12345)
	var file_b := expected_file(s, guest, 2, b, 19876)
	t.check(inventory(p, [file_a, file_b]), "only A and B")
	var at_b := p.new_session(t.fixture)
	t.check(at_b != null and at_b.timing.checkpoint().active_ms == 19876, "B owns its time")
	var other := p.new_session(Profile.Definition.load_fixture("t04"))
	start(t, other, clock)
	clock.ticks = 20000
	t.check(p.save(other, other.view_state) == 3, "second sheet")
	var second_file := expected_file(other, guest, 3, FileAccess.get_file_as_bytes(p._store.path_for("t04")), 124)
	clock.ticks = 25000
	var adapter := Sync.Deferred.new()
	p._adapter = adapter
	var file_c := expected_file(s, guest, 4, b, 25000)
	t.check(p.save(s, s.view_state) == 4 and inventory(p, [file_a, file_b, file_c, second_file]),
		"C keeps B until the final ticket")
	var ticket: Array = adapter.deliveries.back()
	ticket[1].call(ticket[0], false)
	p.retry_local()
	var retry: Array = adapter.deliveries.back()
	ticket[1].call(ticket[0], true)
	retry[1].call(ticket[0], true)
	t.check(not p.locally_confirmed(4) and inventory(p, [file_a, file_b, file_c, second_file]),
		"failed, stale and foreign replies keep B")
	retry[1].call(retry[0], true)
	t.check(p.locally_confirmed(4) and inventory(p, [file_a, file_c, second_file])
		and FileAccess.get_file_as_bytes(primary) == b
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
		# ZEIT-SYNC-B: C changed only time. It replaces B's upload, never the request.
		t.check(entries.size() == 3 and entries.has_all(["1","3","4"]) and entries["1"] == queue["1"]
			and entries["4"].value == queue["1"].value and int(entries["4"].attempt_time.active_ms) == 25000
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
		and FileAccess.get_file_as_string(primary) == "broken", "read-only A backup")
	# ZEIT-HÄRTUNG-B: v6 repairs exist; their cases are in time_hardening_cases.gd.

	Sync.write(primary, b.get_string_from_utf8())
	restored.view_state.zoom = 40
	# Use the original typed view. JSON loading changes numeric field types.
	var d := expected_empty(s, guest, 40)
	var file_d := expected_file(restored, guest, 5, d, 25000)
	t.check(restarted.save(restored, restored.view_state) == 5 and inventory(restarted, [file_c, file_d, second_file])
		and FileAccess.get_file_as_bytes(primary) == d and FileAccess.get_file_as_bytes(backup) == b,
		"D displaces only A with the clock paused")
	var again := Isolated.new()
	t.check(open(again, guest, false), "restart after D")
	var current := again.new_session(t.fixture)
	Sync.write(primary, "broken")
	fallback = again.new_session(t.fixture)
	Sync.write(primary, d.get_string_from_utf8())
	t.check(current != null and current.slot_generation == 5 and current.view_state.zoom == 40
		and fallback != null and fallback.slot_generation == 4 and fallback.view_state.zoom == 36
		and current.timing.checkpoint().active_ms == 25000 and fallback.timing.checkpoint().active_ms == 25000,
		"both D and C restore with their own generation")
	var file_e := expected_file(restored, guest, 6, d, 25000)
	t.check(again.save(current, current.view_state) == 6 and inventory(again, [file_c, file_e, second_file])
		and again.status().entries == entries and again.status().request == request
		and again.last_time_cleanup_failure().is_empty(), "identical game and time still retire D")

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
	var predecessor := Profile.Timed.new(p._root, p)._path(p.status().slots[t.fixture.id].primary)
	var hash := FileAccess.get_sha256(predecessor)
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
	# ZEIT-HÄRTUNG-B: intent recovery removes nothing; the damaged target above
	# stayed. Once a confirmed open no longer references the predecessor, its
	# orphan sweep removes it with the exact hash.
	t.check(hash != "" and not FileAccess.file_exists(predecessor) and p.time_sweep_report().get("kept", {}).is_empty(),
		"recovery cannot infer disposal from an intent")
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
		# ZEIT-SYNC-B: a view save with newer time replaces the older upload of the same attempt.
		var key := str(version)
		t.check(state.entries.keys() == [key] and state.entries[key].value.attempt.id == s.attempt_id
			and int(state.entries[key].attempt_time.active_ms) == (257 if existing else 57)
			and (not existing or (prior.entries.size() == 1 and state.entries[key].value == prior.entries.values()[0].value)),
			"one pending progress entry " + server)
		var slot: Dictionary = state.slots[t.fixture.id]
		if existing:
			t.check(slot.backup == prior.slots[t.fixture.id].primary and FileAccess.get_file_as_bytes(backup) == previous,
				"only the committed primary rotates")
		else:
			t.check(slot.backup == null and not FileAccess.file_exists(backup), "no backup on first save")

class ReopenAdapter extends Sync.Deferred:
	var owner: WeakRef
	var locked := false
	func confirm_local(ticket: Dictionary, callback: Callable) -> void:
		locked = locked or owner.get_ref()._journal.locked
		super.confirm_local(ticket, callback)

static func cleanup_failures(t: SceneTree) -> void:
	for fault: String in ["lock", "bytes", "remove", "missing", "journal", "binding", "target", "abandon"]:
		var server := HOST + "/" + fault
		var p := Isolated.new()
		t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, null, true), fault)
		var s := p.new_session(t.fixture)
		var clock := Clock.new()
		start(t, s, clock)
		clock.ticks = 10
		t.check(p.save(s, s.view_state) == 1, "initial pair " + fault)
		var directory := p._root.path_join("time-archives")
		var foreign := directory.path_join("a".repeat(64) + ".json")
		var temp := directory.path_join("other.tmp")
		var old := Profile.Timed.new(p._root, p)._path(p.status().slots[t.fixture.id].primary)
		var original := FileAccess.get_file_as_string(old)
		Sync.write(foreign, original)
		Sync.write(temp, original)
		var adapter := Sync.Deferred.new()
		p._adapter = adapter
		clock.ticks = 20
		t.check(p.save(s, s.view_state) == 2, "pending pair " + fault)
		var delivery: Array = adapter.deliveries.back()
		var journal := FileAccess.get_file_as_string(p._journal.path)
		var target := Profile.Timed.new(p._root, p)._path(p.status().slots[t.fixture.id].primary)
		var committed := FileAccess.get_file_as_string(target)
		match fault:
			"lock": t.check(DirAccess.make_dir_absolute(p._journal.path + ".lock") == OK, "competing lock")
			"bytes": Sync.write(old, "other")
			"remove": p._store.fail_step = "time_remove"
			"missing": t.check(DirAccess.remove_absolute(old) == OK, "already absent")
			"journal": Sync.write(p._journal.path, journal + " ")
			"binding": p._session_binding = RefCounted.new()
			"target": Sync.write(target, "broken")
		if fault != "abandon":
			delivery[1].call(delivery[0], true)
			t.check(p.locally_confirmed(2) and p.flush_confirmed() and p.status().local == 2
				and p.last_time_cleanup_failure().is_empty() == (fault == "missing"), "separate result " + fault)
			if fault == "lock": t.check(DirAccess.remove_absolute(p._journal.path + ".lock") == OK, "release test lock")
			if fault == "journal": Sync.write(p._journal.path, journal)
			if fault == "target": Sync.write(target, committed)
			p._store.fail_step = ""
			p.retry_local()
			delivery[1].call(delivery[0], true)
		var restart := Isolated.new()
		var reader := ReopenAdapter.new()
		reader.owner = weakref(restart)
		t.check(restart.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, reader, true), "reopen " + fault)
		# ZEIT-SYNC-B: generation 2 carries newer time, so it replaced the upload of 1.
		t.check(not reader.locked and not restart.flush_confirmed() and reader.deliveries.size() == 1
			and restart.status().entries.keys() == ["2"], "reopen dispatches every generation outside the lock")
		for item: Array in reader.deliveries: item[1].call(item[0], true)
		var loaded := restart.new_session(t.fixture)
		# ZEIT-HÄRTUNG-B: no replay on restart. The confirmed open sweeps only
		# proven orphans: the copy and the displaced archive. A foreign name
		# and bytes that are no archive stay.
		t.check(loaded != null and loaded.slot_generation == 2 and loaded.timing.checkpoint().active_ms == 20
			and FileAccess.get_file_as_string(p._journal.path) == journal and adapter.deliveries.size() == 1
			and not FileAccess.file_exists(foreign) and FileAccess.get_file_as_string(temp) == original
			and (FileAccess.get_file_as_string(old) == "other" if fault == "bytes" else not FileAccess.file_exists(old)),
			"no replay, only proven orphans removed on restart " + fault)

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
	var temp := p._store.path_for("t01", ".tmp")
	var old := FileAccess.get_file_as_bytes(path)
	var candidate := FileAccess.get_file_as_bytes(temp)
	Sync.write(temp, candidate.get_string_from_utf8().replace('"zoom":36', '"zoom":40'))
	var manipulated := FileAccess.get_file_as_bytes(temp)
	for _retry: int in 2:
		t.check(not Isolated.new().open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
			and not old.is_empty() and manipulated != candidate and FileAccess.get_file_as_bytes(path) == old
			and FileAccess.get_file_as_bytes(temp) == manipulated
			and not FileAccess.file_exists(p._store.path_for("t01")), "manipulated temp keeps partial rotation blocked")
	write_bytes(temp, candidate)
	for _retry: int in 2:
		var resumed := Isolated.new()
		t.check(resumed.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
			and resumed.status().local == 4 and resumed.status().intent.is_empty()
			and FileAccess.get_file_as_bytes(path) == old and not FileAccess.file_exists(temp)
			and FileAccess.get_file_as_bytes(p._store.path_for("t01")) == candidate, "proven partial rotation finishes once")

static func write_bytes(path: String, bytes: PackedByteArray) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_buffer(bytes)
	file.close()

# ZEIT-ROTATION-A: restart between the slot writer's renames.
class Rotation extends Stop:
	var base := ""
	var fail := ""
	func _profile_base() -> String:
		return base
	func _open_locked(generation: String, initialize: bool) -> bool:
		_store.fail_step = fail
		return super._open_locked(generation, initialize)

static func rotation(name: String, guest: bool, create := false, boundary := "", fail := "",
		adapter: RefCounted = null) -> Rotation:
	var p := Rotation.new()
	p.base = "user://rotation-test/" + name
	p.boundary = boundary
	p.fail = fail
	return p if open(p, guest, create, adapter) else null

static func device_checkpoint() -> Dictionary:
	return {"format":"picross-device-checkpoint/v4","progress_space":SPACE,"account_id":Sync.ACCOUNT,
		"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,"response_status":null,"response_body":null}

# Exact bytes of every file the profile can own. Absence is null.
static func profile_files(p: Profile) -> Dictionary:
	var result := {}
	var paths: Array[String] = [p._journal.path, p._recent.path]
	for suffix: String in [".json", ".bak", ".tmp"]: paths.append(p._store.path_for("t01", suffix))
	var directory := p._root.path_join("time-archives")
	for name: String in DirAccess.get_files_at(directory): paths.append(directory.path_join(name))
	for path: String in paths:
		result[path] = FileAccess.get_file_as_bytes(path) if FileAccess.file_exists(path) else null
	return result

static func restore_files(files: Dictionary) -> void:
	for path: String in files:
		if files[path] == null:
			if FileAccess.file_exists(path): DirAccess.remove_absolute(path)
		else: write_bytes(path, files[path])

static func remove_tree(path: String) -> void:
	for name: String in DirAccess.get_files_at(path): DirAccess.remove_absolute(path.path_join(name))
	for name: String in DirAccess.get_directories_at(path): remove_tree(path.path_join(name))
	DirAccess.remove_absolute(path)

static func copy_tree(from: String, to: String) -> void:
	DirAccess.make_dir_recursive_absolute(to)
	for name: String in DirAccess.get_files_at(from): DirAccess.copy_absolute(from.path_join(name), to.path_join(name))
	for name: String in DirAccess.get_directories_at(from): copy_tree(from.path_join(name), to.path_join(name))

static func archive_names(p: Profile) -> Dictionary:
	var result := {}
	var directory := p._root.path_join("time-archives")
	for name: String in DirAccess.get_files_at(directory):
		result[name] = FileAccess.get_file_as_bytes(directory.path_join(name))
	return result

static func almost_solved(s: Session) -> void:
	var action := []
	for i: int in s.player.cells.size():
		var color := int(s.definition.solution[i / 20][i % 20])
		if color > 0 and i != 22: action.append({"index": i, "before": -1, "after": color})
	s.player.commit(action)

static func interrupt(p: Rotation, s: Session, kind: String, clock: Clock) -> bool:
	p._store.fail_step = "after_rotation"
	clock.ticks += 50
	var version := 0
	match kind:
		"view":
			s.view_state.zoom = 36
			version = p.save(s, s.view_state)
		"help": version = p.request_help(s, "reveal", 22, Callable())
		"attempt": version = p.new_attempt(s)
	p._store.fail_step = ""
	return version == 0 and not p.reconciliation().state.intent.is_empty()

static func rotations(t: SceneTree) -> void:
	# Kind, guest, earlier Backup, old Backup already removed, interruptions while resuming.
	resumed_rotation(t, "view", false, true, true, ["resume", "finish"])
	resumed_rotation(t, "view", true, true, false, ["finish"])
	resumed_rotation(t, "view", false, false, false, [])
	resumed_rotation(t, "view", true, false, true, [])
	resumed_rotation(t, "help", true, false, false, ["finish"])
	resumed_rotation(t, "help", false, true, true, [])
	resumed_rotation(t, "attempt", true, true, true, ["resume"])
	resumed_rotation(t, "attempt", false, false, false, [])
	rotation_faults(t)

static func resumed_rotation(t: SceneTree, kind: String, guest: bool, earlier: bool, dropped: bool, stops: Array) -> void:
	var name := "%s-%s-%s-%s" % [kind, "guest" if guest else "account", earlier, dropped]
	var label := "rotation " + name + ": "
	var p := rotation(name, guest, true)
	if p == null:
		t.check(false, label + "create")
		return
	var id: String = t.fixture.id
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	start(t, s, clock)
	if kind == "help": almost_solved(s)
	clock.ticks = 100
	t.check(p.save(s, s.view_state) == 1, label + "first pair")
	if earlier:
		clock.ticks = 200
		s.view_state.zoom = 32
		t.check(p.save(s, s.view_state) == 2, label + "earlier Backup")
	var request := {}
	if not guest:
		t.check(p.bind_checkpoint(device_checkpoint(), Sync.EPOCH), label + "bind request")
		# A view-only save keeps the queue. Pin the latest progress snapshot.
		var latest: Array = p.status().entries.keys()
		latest.sort()
		request = p.prepare(int(latest.back()), 0)
		t.check(not request.is_empty(), label + "prepared request")
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var temp := p._store.path_for("t01", ".tmp")
	var prior := p.status()
	var old := FileAccess.get_file_as_bytes(primary)
	var records := s.time_records()
	var history := s.player.history.duplicate(true)
	var reference := {}
	if kind == "view":
		# The same save without interruption in the same root. Requests bind
		# the root. Afterwards restore the exact prior files.
		var twin := "user://rotation-test/" + name + "-prior"
		copy_tree(p.base, twin)
		var undisturbed := rotation(name, guest)
		var other := Clock.new()
		var live := undisturbed.new_session(t.fixture, {}, other)
		live.timing.set_playable(true)
		other.ticks = 50
		live.view_state.zoom = 36
		t.check(undisturbed.save(live, live.view_state) == prior.local + 1, label + "undisturbed reference")
		reference = {"state": undisturbed.status(), "journal": FileAccess.get_file_as_bytes(p._journal.path),
			"primary": FileAccess.get_file_as_bytes(primary), "archives": archive_names(undisturbed)}
		remove_tree(p.base)
		copy_tree(twin, p.base)
		remove_tree(twin)
	if not interrupt(p, s, kind, clock):
		t.check(false, label + "interrupt inside rotation")
		return
	var at := clock.ticks
	var intent: Dictionary = p.reconciliation().state.intent
	var candidate := FileAccess.get_file_as_bytes(temp)
	t.check(not FileAccess.file_exists(primary) and FileAccess.get_file_as_bytes(backup) == old
		and FileAccess.get_sha256(temp) == intent.primary_sha256, label + "stopped after rotation")
	if dropped:
		# The state right after the writer removed the earlier Backup.
		t.check(DirAccess.rename_absolute(backup, primary) == OK, label + "restore removal state")
	if dropped and not earlier:
		# An intact pre-state without any Backup is cancelled as before.
		for _retry: int in 2:
			var intact := rotation(name, guest)
			t.check(intact != null and intact.status() == prior and FileAccess.get_file_as_bytes(primary) == old
				and not FileAccess.file_exists(backup) and not FileAccess.file_exists(temp), label + "cancel intact pre-state")
		return
	for stop: String in stops:
		var journal := FileAccess.get_file_as_bytes(p._journal.path)
		var stopped := rotation(name, guest, false, "finish" if stop == "finish" else "",
			"resume_rotation" if stop == "resume" else "")
		t.check(stopped == null and FileAccess.get_file_as_bytes(p._journal.path) == journal
			and FileAccess.get_file_as_bytes(backup) == old, label + "stop while resuming " + stop)
		if stop == "resume":
			t.check(not FileAccess.file_exists(primary) and FileAccess.get_file_as_bytes(temp) == candidate,
				label + "first resumed move only")
		else:
			t.check(FileAccess.get_file_as_bytes(primary) == candidate and not FileAccess.file_exists(temp),
				label + "installed before journal")
	var first := {}
	var restored: Session
	for retry: int in 2:
		var adapter := Sync.Deferred.new() if retry == 0 and not guest and kind == "view" else null
		var q := rotation(name, guest, false, "", "", adapter)
		if q == null:
			t.check(false, label + "resume rotation")
			return
		if adapter != null:
			for item: Array in adapter.deliveries: item[1].call(item[0], item[0].local != intent.local)
			t.check(q.local_failed() and not q.locally_confirmed(intent.local) and q.new_session(t.fixture) == null,
				label + "negative confirmation keeps the target pending")
			q.retry_local()
			var retried: Array = adapter.deliveries.back()
			retried[1].call(retried[0], true)
			t.check(retried[0].local == intent.local and q.locally_confirmed(intent.local) and q.flush_confirmed(),
				label + "retry confirms the same generation")
		var state := q.status()
		var slot: Dictionary = state.slots[id]
		var files := Profile.Timed.new(q._root, q)
		if retry == 0: first = state
		t.check(state == first and state.intent.is_empty() and state.local == intent.local
			and slot.primary == intent.time and slot.backup == prior.slots[id].primary
			and FileAccess.get_file_as_bytes(primary) == candidate and FileAccess.get_file_as_bytes(backup) == old
			and not FileAccess.file_exists(temp), label + "finish exactly once")
		t.check(FileAccess.get_sha256(files._path(slot.primary)) == slot.primary.archive_sha256
			and FileAccess.get_sha256(files._path(slot.backup)) == slot.backup.archive_sha256,
			label + "both archive bindings")
		var keys: Array = prior.entries.keys()
		# ZEIT-SYNC-B: a view save with newer time is uploaded like any other change.
		if not guest: keys.append(str(int(intent.local)))
		t.check(state.entries.keys() == keys, label + "one booking in the queue")
		if not guest:
			t.check(q.bind_checkpoint(device_checkpoint(), Sync.EPOCH) and q.resume_request() == request
				and q.resume_request().body.to_utf8_buffer() == request.body.to_utf8_buffer(), label + "unchanged request bytes")
		restored = q.new_session(t.fixture, {}, clock)
		if restored == null:
			t.check(false, label + "load resumed target")
			return
		t.check(restored.slot_generation == intent.local, label + "generation")
		match kind:
			"view":
				t.check(restored.view_state.zoom == 36 and restored.player.history == history
					and restored.timing.checkpoint().active_ms == at and restored.time_records() == records,
					label + "history and active time")
			"help":
				var done := restored.time_records()
				t.check(restored.completed and restored.help_count == 1 and done.size() == 1
					and done[0].active_ms == at and done[0].stars == 2 and restored.remaining_help("reveal") == 2,
					label + "help completion booked once")
			"attempt":
				t.check(fresh(restored, intent.local, 0) and restored.attempt_id == intent.time.binding.attempt
					and restored.attempt_id != s.attempt_id and restored.time_records() == records, label + "confirmed new attempt")
		p = q
	if kind == "view":
		t.check(p.status() == reference.state and FileAccess.get_file_as_bytes(p._journal.path) == reference.journal
			and candidate == reference.primary, label + "same result as an undisturbed save")
		var actual := archive_names(p)
		if earlier:
			# ZEIT-HÄRTUNG-B: the confirmed open removes the proven earlier Backup archive.
			var displaced := Profile.Timed.new(p._root, p)._path(prior.slots[id].backup).get_file()
			t.check(not reference.archives.has(displaced) and not actual.has(displaced), label + "orphan removed at the confirmed open")
		t.check(actual == reference.archives, label + "same archives")
	restored.timing.set_playable(true)
	clock.ticks += 7
	restored.view_state.zoom = 40
	t.check(p.save(restored, restored.view_state) == intent.local + 1
		and p.status().slots[id].backup == intent.time and FileAccess.get_file_as_bytes(backup) == candidate,
		label + "regular save afterwards")

static func rotation_faults(t: SceneTree) -> void:
	var name := "faults"
	var p := rotation(name, false, true)
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	start(t, s, clock)
	clock.ticks = 100
	t.check(p.save(s, s.view_state) == 1, "fault source")
	clock.ticks = 200
	s.view_state.zoom = 32
	t.check(p.save(s, s.view_state) == 2 and interrupt(p, s, "view", clock), "fault rotation")
	var state: Dictionary = p.reconciliation().state
	var id: String = t.fixture.id
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var temp := p._store.path_for("t01", ".tmp")
	var files := Profile.Timed.new(p._root, p)
	var pristine := profile_files(p)
	var old := FileAccess.get_file_as_bytes(backup)
	var candidate := FileAccess.get_file_as_bytes(temp)
	var foreign := old.get_string_from_utf8().replace(s.attempt_id, Session.new_uuid())
	for fault: String in ["missing_temp", "foreign_temp", "temp_lf", "predecessor_archive", "foreign_backup",
			"unexpected_primary", "dropped_primary", "missing_intent"]:
		match fault:
			"missing_temp": DirAccess.remove_absolute(temp)
			"foreign_temp": write_bytes(temp, old)
			"temp_lf": write_bytes(temp, candidate.slice(0, candidate.size() - 1))
			"predecessor_archive":
				write_bytes(files._path(state.slots[id].primary), FileAccess.get_file_as_bytes(files._path(state.slots[id].backup)))
			"foreign_backup": Sync.write(backup, foreign)
			"unexpected_primary": Sync.write(primary, foreign)
			"dropped_primary":
				DirAccess.rename_absolute(backup, primary)
				Sync.write(primary, foreign)
			"missing_intent":
				var cleared: Dictionary = state.duplicate(true)
				cleared.intent = {}
				write_image(p, cleared)
		var before := profile_files(p)
		var opened := []
		for _retry: int in 2:
			var q := rotation(name, false)
			opened.append(q != null)
			if fault == "missing_intent":
				# Without an intent the temp file is a leftover: its exact copy stays.
				t.check(not FileAccess.file_exists(temp) and FileAccess.get_file_as_bytes(p._root.path_join("recovery").path_join(
					Profile.Timed._digest(candidate) + ".tmp")) == candidate and FileAccess.get_file_as_bytes(backup) == old, "only the leftover temp goes")
				continue
			t.check(profile_files(p) == before, "no file change with " + fault)
		t.check(opened == [false, false] or fault == "missing_intent", "stay blocked with " + fault)
		restore_files(pristine)
	t.check(profile_files(p) == pristine and rotation(name, false) != null and FileAccess.get_file_as_bytes(primary) == candidate,
		"restored proof resumes")

# Writer stops inside the rotation; an independent process resumes it.
static func rotation_restart(writer: bool) -> bool:
	var definition := Profile.Definition.load_fixture("t01")
	var clock := Clock.new()
	var p := rotation("restart", false, writer)
	if p == null: return false
	var expected := p._root.get_base_dir().path_join("rotation-expected.txt")
	if writer:
		var s := p.new_session(definition)
		if not s.bind_time(s._time_profile, Timing.Origin.FRESH, clock): return false
		s.timing.set_playable(true)
		s.timing.activity(Timing.Action.RULER)
		s.player.commit([{"index": 0, "before": -1, "after": 1}])
		clock.ticks = 1000
		if p.save(s, s.view_state) != 1: return false
		s.player.commit([{"index": 1, "before": -1, "after": 1}])
		clock.ticks = 2000
		if p.save(s, s.view_state) != 2: return false
		Sync.write(expected, FileAccess.get_sha256(p._store.path_for("t01")))
		clock.ticks = 2500
		return interrupt(p, s, "view", clock) and not FileAccess.file_exists(p._store.path_for("t01"))
	var state := p.status()
	var slot: Dictionary = state.slots.get(definition.id, {})
	var files := Profile.Timed.new(p._root, p)
	if slot.is_empty() or state.local != 3 or not state.intent.is_empty() or slot.primary.generation != 3 \
			or slot.backup == null or slot.backup.generation != 2 \
			or FileAccess.get_sha256(p._store.path_for("t01", ".bak")) != FileAccess.get_file_as_string(expected) \
			or slot.backup.primary_sha256 != FileAccess.get_file_as_string(expected) \
			or FileAccess.get_sha256(files._path(slot.primary)) != slot.primary.archive_sha256 \
			or FileAccess.get_sha256(files._path(slot.backup)) != slot.backup.archive_sha256:
		return false
	var s := p.new_session(definition, {}, clock)
	if s == null or s.slot_generation != 3 or s.view_state.zoom != 36 or s.player.cursor != 2 \
			or s.player.history != [[{"index": 0, "before": -1, "after": 1}], [{"index": 1, "before": -1, "after": 1}]] \
			or s.timing.checkpoint().active_ms != 2550:
		return false
	var again := rotation("restart", false)
	if again == null or again.status() != state: return false
	s = again.new_session(definition, {}, clock)
	s.timing.set_playable(true)
	clock.ticks += 450
	s.view_state.zoom = 40
	return again.save(s, s.view_state) == 4 and again.status().slots[definition.id].backup == slot.primary \
		and again.new_session(definition).timing.checkpoint().active_ms == 3000

class Attempts extends Stop:
	func _profile_base() -> String:
		return "user://attempt-test/p1"

static func fresh(s: Session, version: int, stars: int) -> bool:
	return s != null and s.slot_generation == version and not s.completed and s.best_stars == stars \
		and s.player.history.is_empty() and s.player.cursor == 0 and not s.player.undo_used \
		and s.player.cells.count(-1) == 400 and s.remaining_help("check") == 3 and s.remaining_help("reveal") == 3 \
		and s.completion_uses == null and s.completion_help_count == -1 and s.timing != null \
		and not s.timing.checkpoint().started and s.timing.checkpoint().active_ms == 0

static func attempts(t: SceneTree, guest: bool) -> void:
	var p := Attempts.new()
	t.check(open(p, guest, true), "isolated attempt profile")
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	var id: String = t.fixture.id
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	start(t, s, clock)
	var a := s.attempt_id
	t.check(p.new_attempt(s) == 0 and p.save(s, s.view_state) == 1, "require an existing Primary")
	clock.ticks = 12345
	Archive.solve(s)
	if guest: s.undo()
	t.check(p.new_attempt(s) == 0 and s.attempt_id == a, "unsaved completion must be saved first")
	t.check(p.save(s, s.view_state) == 2, "commit A including completion before undo")
	var first := s.time_records()
	var ref: Dictionary = p.status().slots[id].primary
	var displaced := Profile.Timed.new(p._root, p)._path(p.status().slots[id].backup)
	var a_bytes := FileAccess.get_file_as_bytes(primary)
	var checkpoint := {"format":"picross-device-checkpoint/v4","progress_space":SPACE,"account_id":Sync.ACCOUNT,
		"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,"response_status":null,"response_body":null}
	var request := {}
	if not guest:
		t.check(p.bind_checkpoint(checkpoint, Sync.EPOCH), "bind A request")
		request = p.prepare(2, 0)
		# ZEIT-SYNC-B: the completed A carries its measured time, never an archive.
		var sent: Variant = JSON.parse_string(request.get("body", "null"))
		t.check(not request.is_empty() and not request.body.contains("archive") and sent.time.status == "measured"
			and int(sent.time.active_ms) == int(first[0].active_ms), "prepare A with measured v4 time")
	var stale := p.new_session(t.fixture)
	var wrong := p.new_session(t.fixture)
	wrong.timing._binding.profile = "foreign"
	t.check(p.new_attempt(wrong) == 0, "foreign clock")
	var unbound := p.new_session(t.fixture)
	unbound.timing = null
	t.check(p.new_attempt(unbound) == 0, "missing clock")
	var forged := p.new_session(t.fixture)
	forged.start_attempt(SPACE)
	start(t, forged, clock)
	t.check(p.save(forged, forged.view_state) == 0 and p.new_attempt(forged) == 0, "no substituted UUID")
	s.view_state.zoom = 36
	t.check(p.new_attempt(s) == 0 and FileAccess.get_file_as_bytes(primary) == a_bytes, "unsaved view")
	s.view_state.zoom = 24
	if p.new_attempt(s) != 3 or not fresh(s, 3, 3):
		t.check(false, "confirmed B starts fresh")
		return
	t.check(not FileAccess.file_exists(displaced), "confirmed attempt switch retires old Backup")
	var b := s.attempt_id
	var b_bytes := FileAccess.get_file_as_bytes(primary)
	t.check(b_bytes == expected_empty(s, guest, 24, 3), "exact new v3 slot including retained best")
	t.check(b != a and p.locally_confirmed(3) and p.new_attempt(stale) == 0 and s.time_records() == first
		and p.status().slots[id].backup == ref and FileAccess.get_file_as_bytes(backup) == a_bytes,
		"B retains A and rotates its actual pair")
	stale._records[a].active_ms = 9
	t.check(s.time_records() == first, "archive is independent")
	Sync.write(primary, "broken")
	var fallback := p.new_session(t.fixture)
	t.check(fallback != null and fallback.attempt_id == a and fallback.completed != guest
		and fallback.time_records() == first and fallback.slot_generation == 2 and p.new_attempt(fallback) == 0,
		"read A with its own generation and frozen time only")
	Sync.write(primary, b_bytes.get_string_from_utf8())
	var reopened := Attempts.new()
	if not open(reopened, guest, false):
		t.check(false, "restart B")
		return
	t.check(reopened.new_attempt(s) == 0, "foreign owner")
	p = reopened
	s = p.new_session(t.fixture, {}, clock)
	s.timing.set_playable(true)
	clock.ticks += 700
	t.check(fresh(s, 3, 3) and s.attempt_id == b, "B does not start on reopen")
	var missing := p.new_session(t.fixture)
	missing._records.clear()
	t.check(p.new_attempt(missing) == 0 and p.save(missing, missing.view_state) == 0, "reject lost A")
	s.timing.activity(Timing.Action.ZOOM)
	clock.ticks += 19876
	Archive.solve(s)
	t.check(p.save(s, s.view_state) == 4 and FileAccess.get_file_as_bytes(backup) == b_bytes, "normal B rotation")
	t.check(p.new_attempt(s) == 5 and fresh(s, 5, 3), "start C")
	var c := s.attempt_id
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.RULER)
	clock.ticks += 271
	t.check(p.save(s, s.view_state) == 6 and s.timing.checkpoint().active_ms == 271, "retain clock source")
	clock.ticks += 100
	t.check(p.new_attempt(s) == 7 and fresh(s, 7, 3), "discard unfinished C after more thought")
	var d := s.attempt_id
	t.check(b != c and c != a and d not in [a, b, c] and p.compact_confirmed(), "unique attempts")
	var last := Attempts.new()
	if not open(last, guest, false):
		t.check(false, "restart D")
		return
	s = last.new_session(t.fixture)
	var records := s.time_records()
	t.check(fresh(s, 7, 3) and s.attempt_id == d and records.size() == 2 and records[0] == first[0]
		and records[0].binding.attempt == a and records[0].first_solution and records[0].active_ms == 12345
		and records[0].stars == 3 and records[1].binding.attempt == b and not records[1].first_solution
		and records[1].active_ms == 19876 and records[1].stars == 3 and last.recent_record().is_empty(),
		"only A and B survive in D")
	var entries: Dictionary = last.status().entries
	if guest:
		t.check(entries.is_empty(), "no guest requests")
	else:
		t.check(last.bind_checkpoint(checkpoint, Sync.EPOCH) and last.resume_request() == request
			and last.resume_request().body.to_utf8_buffer() == request.body.to_utf8_buffer(),
			"identical prepared A bytes after D")
		# ZEIT-SYNC-B: C's ruler time (6) is new measured time and replaces its fresh upload (5).
		var expected := {"2": a, "4": b, "6": c, "7": d}
		t.check(entries.size() == 4 and int(entries["6"].attempt_time.active_ms) == 271, "only superseded B compacted")
		for key: String in expected:
			t.check(entries.has(key) and entries[key].value.attempt.id == expected[key]
				and entries[key].parent_local == (0 if key == "2" else 2) and entries[key].base_server_revision == 0,
				"queue order and edit line " + key)

		# B is no longer Backup. An unrelated UUID or edit parent still fails.
		var original := FileAccess.get_file_as_string(last._journal.path)
		for field: String in ["id", "parent"]:
			var bad := last.status()
			if field == "id": bad.entries["4"].value.attempt.id = Session.new_uuid()
			else: bad.entries["4"].parent_local = 0
			write_image(last, bad)
			t.check(not open(Attempts.new(), false, false), "reject unrelated historical queue " + field)
		Sync.write(last._journal.path, original)

static func write_image(p: Profile, state: Dictionary) -> void:
	var payload := p._journal._payload(state)
	Sync.write(p._journal.path, JSON.stringify({"format": "picross-local-sync/v6", "payload": payload,
		"sha256": payload.sha256_text()}) + "\n")

static func attempt_callbacks(t: SceneTree) -> void:
	var p := Attempts.new()
	var adapter := Sync.Deferred.new()
	t.check(p.open_space(SPACE, HOST + "/wait", Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, adapter, true), "defer attempt")
	var s := p.new_session(t.fixture)
	var clock := Clock.new()
	start(t, s, clock)
	var old := s.attempt_id
	clock.ticks = 321
	t.check(p.save(s, s.view_state) == 1 and p.new_attempt(s) == 0, "wait for prior ticket")
	var prior: Array = adapter.deliveries.back()
	prior[1].call(prior[0], true)
	t.check(p.new_attempt(s) == 2 and s.attempt_id == old and p.new_session(t.fixture) == null, "hide candidate")
	var delivery: Array = adapter.deliveries.back()
	var ref: Dictionary = p.status().slots[t.fixture.id].primary
	var journal := FileAccess.get_file_as_bytes(p._journal.path)
	t.check(p.new_attempt(s) == 0, "no double click while pending")
	delivery[1].call(delivery[0], false)
	p.retry_local()
	p.retry_local()
	var retry: Array = adapter.deliveries.back()
	delivery[1].call(delivery[0], true)
	retry[1].call(prior[0], true)
	t.check(adapter.deliveries.size() == 3 and not p.locally_confirmed(2) and s.attempt_id == old,
		"late and mismatched confirmations")
	retry[1].call(retry[0], true)
	retry[1].call(retry[0], true)
	t.check(p.locally_confirmed(2) and fresh(s, 2, 0) and s.attempt_id == ref.binding.attempt
		and s.attempt_id != old and s.time_records().is_empty() and FileAccess.get_file_as_bytes(p._journal.path) == journal
		and FileAccess.get_sha256(p._store.path_for("t01")) == ref.primary_sha256
		and FileAccess.get_sha256(Profile.Timed.new(p._root, p)._path(ref)) == ref.archive_sha256,
		"same first unsolved switch released once")

static func attempt_interruptions(t: SceneTree) -> void:
	var server := HOST + "/switch"
	var p := Attempts.new()
	t.check(p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, null, true), "switch boundaries")
	var clock := Clock.new()
	var s := p.new_session(t.fixture)
	start(t, s, clock)
	clock.ticks = 80
	t.check(p.save(s, s.view_state) == 1, "initial switch source")
	var a := s.attempt_id
	p.boundary = "before"
	t.check(p.new_attempt(s) == 0, "before intent")
	clock.ticks += 10
	t.check(s.timing.checkpoint().active_ms == 90 and s.attempt_id == a, "rejected switch leaves timer running")
	p.boundary = ""
	Archive.solve(s)
	t.check(p.save(s, s.view_state) == 2, "save A before interruption")
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var original := FileAccess.get_file_as_bytes(primary)
	var state := p.status()
	for boundary: String in ["intent", "temp", "finish"]:
		p.boundary = "intent" if boundary == "intent" else "finish"
		if boundary == "temp": p._store.fail_step = "after_temp"
		t.check(p.new_attempt(s) == 0 and s.attempt_id == a, "interrupted switch " + boundary)
		var intent: Dictionary = p.reconciliation().state.intent
		var b: String = intent.time.binding.attempt
		var journal := FileAccess.get_file_as_string(p._journal.path)
		var disguised: Dictionary = p.reconciliation().state
		disguised.intent.erase("previous_attempt")
		write_image(p, disguised)
		t.check(not Attempts.new().open_space(SPACE, server, Sync.ACCOUNT,
			Sync.DEVICE, Sync.EPOCH, false, null, true), "normal intent cannot change UUID")
		Sync.write(p._journal.path, journal)
		if boundary == "finish":
			# A valid v1 target with a matching hash is insufficient if it lost A.
			var files := Profile.Timed.new(p._root, p)
			var bad: Dictionary = p.reconciliation().state
			var target: Dictionary = bad.intent.time
			var data := Session.TimeArchive.decode(FileAccess.get_file_as_bytes(files._path(target)))
			data.records.clear()
			var bytes := JSON.stringify(data)
			target.archive_sha256 = bytes.sha256_text()
			Sync.write(files._path(target), bytes)
			write_image(p, bad)
			t.check(not Attempts.new().open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
				and FileAccess.get_file_as_string(files._path(target)) == bytes, "preserve incomplete target")
			Sync.write(p._journal.path, journal)
			Sync.write(backup, "broken")
			t.check(not Attempts.new().open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true)
				and FileAccess.get_file_as_string(backup) == "broken", "preserve damaged predecessor")
			Sync.write(backup, original.get_string_from_utf8())
		for _retry: int in 2:
			p = Attempts.new()
			if not p.open_space(SPACE, server, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true):
				t.check(false, "recover switch " + boundary)
				return
			s = p.new_session(t.fixture, {}, clock)
			t.check(not FileAccess.file_exists(p._store.path_for("t01", ".tmp")) and p.status().intent.is_empty()
				and s.time_records().size() == 1 and s.time_records()[0].active_ms == 90, "one archive, clean intent")
			if boundary == "finish":
				t.check(fresh(s, 3, 3) and s.attempt_id == b and p.status().entries.keys() == ["2", "3"]
					and p.status().slots[t.fixture.id].primary == intent.time and FileAccess.get_file_as_bytes(backup) == original,
					"complete switch once")
			else:
				t.check(p.status() == state and s.attempt_id == a and FileAccess.get_file_as_bytes(primary) == original,
					"cancel switch before rotation")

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
