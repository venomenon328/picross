extends RefCounted
const ArchiveStore = preload("res://model/time_archive_store.gd")
const Store = preload("res://model/account_save_store.gd")
const Profile = preload("res://model/account_profile.gd")
const Session = preload("res://model/session.gd")
const Timing = preload("res://model/attempt_time.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Sync = preload("res://tests/sync_cases.gd")
const Cases = preload("res://tests/attempt_time_cases.gd")
const SERVER := Sync.HOST + "/archive-store"

class Interrupted extends ArchiveStore:
	var staged := ""
	func _publish_verified(temporary: String, _path: String, _bytes: PackedByteArray) -> Error:
		staged = temporary
		return ERR_FILE_CANT_WRITE

static func primary(profile: Profile, session: Session) -> PackedByteArray:
	var snapshot := profile._store.slot_snapshot(session, session.view_state)
	return (JSON.stringify(snapshot, "", true, true) + "\n").to_utf8_buffer()

static func reload_sheet(profile: Profile, definition: Dictionary, bytes: PackedByteArray) -> Session:
	var parsed := profile._store._parse_bytes(bytes, definition)
	if parsed.status != "valid":
		return null
	return profile.new_session(definition, {"status": "loaded", "data": parsed.data})

## The ordinary book in the same process now owns a v6 guest. These v5
## model fixtures need their own guest and server contexts across reopens.
class ArchiveProfile extends Profile:
	func _profile_base() -> String:
		return "user://archive-store-cases"

static func run(t: SceneTree) -> void:
	var account := ArchiveProfile.new()
	var guest := ArchiveProfile.new()
	t.check(guest.open_guest(Protocol.PRECAMPAIGN, true, null, false), "isolated v5 archive guest")
	if guest.status().has("error") or not account.open_space(
			Protocol.PRECAMPAIGN, SERVER, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true):
		t.check(false, "open isolated archive contexts")
		return
	var clock := Cases.Clock.new()
	var s := account.new_session(t.fixture)
	var store := ArchiveStore.new(account._root, account)
	var bytes := primary(account, s)
	t.check(store.prepare(s, 41, bytes).error == ERR_INVALID_DATA, "unbound session has no archive")
	t.check(s.bind_time(account.time_profile(), Timing.Origin.FRESH, clock), "attach account timer")
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.ZOOM)
	clock.ticks = 12345
	t.check(store.prepare(s, 41, bytes.slice(0, -1)).error == ERR_INVALID_DATA, "intent includes final LF")
	var directory := account._root.path_join("time-archives")
	Sync.write(directory, "blocked")
	var failure := store.prepare(s, 41, bytes)
	t.check(failure.error != OK and not failure.has("reference") and FileAccess.get_file_as_string(directory) == "blocked",
		"storage failure never confirms a reference or replaces existing files")
	t.check(DirAccess.remove_absolute(directory) == OK, "unblock isolated store")
	var prepared := store.prepare(s, 41, bytes)
	if prepared.error != OK:
		t.check(false, "retry after write failure %s" % prepared.error)
		return
	var first: Dictionary = prepared.reference
	var expected := {"profile": SERVER.sha256_text() + "/" + Sync.ACCOUNT, "space": "precampaign-v1",
		"puzzle": t.fixture.id, "revision": int(t.fixture.revision), "attempt": s.attempt_id}
	t.check(first.binding == expected and first.generation == 41 and first.format == "picross-time-ref/v1"
		and first.primary_sha256 == bytes.get_string_from_utf8().sha256_text()
		and first.archive_sha256 == s.export_time().get_string_from_utf8().sha256_text(), "exact reference values")
	var old_path := store._path(first)
	var old := FileAccess.get_file_as_bytes(old_path)
	t.check(old == s.export_time() and store.prepare(s, 41, bytes) == prepared, "identical verified retry")
	var orphan := directory.path_join("abandoned.tmp")
	Sync.write(orphan, "incomplete")
	clock.ticks = 19876
	var interrupted := Interrupted.new(account._root, account)
	failure = interrupted.prepare(s, 41, bytes)
	t.check(failure.error == ERR_FILE_CANT_WRITE and not failure.has("reference") and interrupted.staged != ""
		and not FileAccess.file_exists(interrupted.staged) and DirAccess.get_files_at(directory).size() == 2,
		"interruption after temp readback removes only the owned temp")
	var fork := store.prepare(s, 41, bytes)
	var next := store.prepare(s, 42, bytes)
	if fork.error != OK or next.error != OK:
		t.check(false, "prepare two independent candidates")
		return
	t.check(primary(account, s) == bytes and first.archive_sha256 != fork.reference.archive_sha256
		and FileAccess.get_file_as_bytes(store._path(fork.reference)) == s.export_time()
		and FileAccess.get_file_as_bytes(old_path) == old, "reused generation keeps both candidates")
	s.timing.set_playable(false)
	var second: Dictionary = next.reference
	var restarted := ArchiveProfile.new()
	t.check(restarted.open_space(Protocol.PRECAMPAIGN, SERVER, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH), "reopen account")
	var reader := ArchiveStore.new(restarted._root, restarted)
	var a := reload_sheet(restarted, t.fixture, bytes)
	var b := reload_sheet(restarted, t.fixture, bytes)
	var relabelled := first.duplicate(true)
	relabelled.generation = 42
	t.check(reader.restore(a, 42, bytes, relabelled) == ERR_FILE_NOT_FOUND and a.timing == null,
		"changing the generation cannot select an existing archive")
	var ref_a: Dictionary = JSON.parse_string(JSON.stringify(first))
	var ref_b: Dictionary = JSON.parse_string(JSON.stringify(second))
	t.check(reader.restore(a, 41, bytes, ref_b) == ERR_INVALID_DATA and reader.restore(b, 42, bytes, ref_a) == ERR_INVALID_DATA
		and a.timing == null and b.timing == null, "swapped references fail before import")
	if reader.restore(a, 41, bytes, ref_a, clock) != OK or reader.restore(b, 42, bytes, ref_b, clock) != OK:
		t.check(false, "JSON round trips into two new sessions")
		return
	clock.ticks += 1000
	t.check(a.timing.checkpoint().active_ms == 12345 and b.timing.checkpoint().active_ms == 19876,
		"only the referenced generation resumes, paused")
	a.timing.set_playable(true)
	clock.ticks += 500
	t.check(reader.restore(a, 41, bytes, ref_a, clock) == OK
		and reader.restore(a, 42, bytes, ref_b, clock) == ERR_ALREADY_IN_USE, "retry and live conflict")
	clock.ticks += 155
	t.check(a.timing.checkpoint().active_ms == 13000, "retry neither rewinds nor pauses")
	rejections(t, restarted, a, bytes, ref_a, guest)
	var path := store._path(second)
	t.check(DirAccess.remove_absolute(path) == OK, "simulate lost archive")
	var before := a.export_time()
	t.check(reader.restore(a, 42, bytes, ref_b) == ERR_FILE_NOT_FOUND, "missing file differs from missing reference")
	Sync.write(path, old.get_string_from_utf8())
	failure = store.prepare(s, 42, bytes)
	t.check(reader.restore(a, 42, bytes, ref_b) == ERR_FILE_CORRUPT and failure.error == ERR_FILE_CORRUPT
		and not failure.has("reference") and FileAccess.get_file_as_bytes(path) == old and a.export_time() == before,
		"wrong target is neither imported nor overwritten")
	var recovered := reload_sheet(restarted, t.fixture, bytes)
	t.check(reader.restore(recovered, 41, bytes, ref_a) == OK and recovered.export_time() == old
		and FileAccess.get_file_as_bytes(old_path) == old and FileAccess.get_file_as_string(orphan) == "incomplete",
		"old pair survives later corruption and orphan temp")
	later_best(t, restarted, bytes, ref_a, clock)
	completions(t, guest, clock)

static func later_best(t: SceneTree, p: Profile, bytes: PackedByteArray, ref: Dictionary, clock: Cases.Clock) -> void:
	var store := ArchiveStore.new(p._root, p)
	var winner := p.new_session(t.fixture, {"status": "fresh"})
	winner.bind_time(p.time_profile(), Timing.Origin.FRESH, clock)
	winner.timing.set_playable(true)
	winner.timing.activity(Timing.Action.CELL)
	clock.ticks += 700
	solve(winner)
	var newer := primary(p, winner)
	var prepared := store.prepare(winner, 43, newer)
	if prepared.error != OK or winner.attempt_id == ref.binding.attempt:
		t.check(false, "prepare a different winning attempt")
		return
	Store.remember(p._store.highs, JSON.parse_string(newer.get_string_from_utf8()), false)
	var path := store._path(prepared.reference)
	Sync.write(path, "damaged")
	t.check(store.restore(reload_sheet(p, t.fixture, newer), 43, newer, prepared.reference) == ERR_FILE_CORRUPT,
		"later winning archive is corrupt")
	var old := reload_sheet(p, t.fixture, bytes)
	var current := primary(p, old)
	t.check(store.restore(old, 41, current, ref) == ERR_INVALID_DATA and old.timing == null,
		"same attempt with updated performance still needs its own Primary hash")
	var reconciled := reload_sheet(p, t.fixture, current)
	t.check(reconciled.best_stars == 3 and store.restore(reconciled, 41, bytes, ref, clock) == OK
		and reconciled.best_stars == 3, "restore preserves the reconciled session best")
	old.best_stars = 1
	t.check(store.restore(old, 41, bytes, ref) == ERR_INVALID_DATA, "reject unrelated session score")
	old.best_stars = 0
	old.help_uses = {Session.new_uuid(): "check"}
	old.help_count = 1
	t.check(store.restore(old, 41, bytes, ref) == ERR_INVALID_DATA and old.timing == null,
		"later best cannot mask changed help")
	old = reload_sheet(p, t.fixture, bytes)
	old.completion_uses = {}
	old.completion_help_count = 0
	t.check(store.restore(old, 41, bytes, ref) == ERR_INVALID_DATA and old.timing == null,
		"later best cannot mask a different frozen completion")
	old = reload_sheet(p, t.fixture, bytes)
	old.view_state.zoom = 36
	t.check(store.restore(old, 41, bytes, ref) == ERR_INVALID_DATA and old.timing == null,
		"later best cannot mask a different session view")
	old = reload_sheet(p, t.fixture, bytes)
	t.check(old.best_stars == 0 and store.restore(old, 41, bytes, ref, clock) == OK,
		"later best does not invalidate the original pair")
	t.check(store.prepare(old, 44, bytes).error == ERR_INVALID_DATA, "preparation still requires current performance")
	clock.ticks += 1000
	t.check(old.timing != null and old.timing.checkpoint().active_ms == 12345
		and p._store.slot_snapshot(old, old.view_state).performance.best_stars == 3,
		"old clock stays paused and the profile keeps the later best")

static func rejections(t: SceneTree, p: Profile, s: Session, bytes: PackedByteArray, ref: Dictionary, guest: Profile) -> void:
	var store := ArchiveStore.new(p._root, p)
	var before := s.export_time()
	var game_before := primary(p, s)
	t.check(store.restore(s, 41, bytes, null) == ERR_DOES_NOT_EXIST, "missing reference")
	for bad: Variant in [0, -1, 41.5, true, "41", 9007199254740992]:
		t.check(store.prepare(s, bad, bytes).error == ERR_INVALID_DATA, "invalid target generation")
	for patch: Dictionary in [{"format": "unknown"}, {"path": "../other"}, {"generation": 41.5},
			{"generation": true}, {"archive_sha256": "../bad"}, {"primary_sha256": "0".repeat(64)}]:
		var broken := ref.duplicate(true)
		broken.merge(patch, true)
		t.check(store.restore(s, 41, bytes, broken) == ERR_INVALID_DATA, "reject malformed reference")
	for patch: Dictionary in [{"revision": 99}, {"revision": 1.5}, {"attempt": Session.new_uuid()},
			{"profile": "guest"}, {"space": "elsewhere"}, {"puzzle": "other"}, {"extra": 1}]:
		var broken := ref.duplicate(true)
		broken.binding.merge(patch, true)
		t.check(store.restore(s, 41, bytes, broken) == ERR_INVALID_DATA, "reject foreign binding")
	var wrong := ArchiveStore.new(guest._root, p)
	t.check(wrong.prepare(s, 41, bytes).error == ERR_INVALID_DATA
		and ArchiveStore.new(guest._root, guest).restore(s, 41, bytes, ref) == ERR_INVALID_DATA, "profile switch")
	var other := reload_sheet(p, t.fixture, bytes)
	other.view_state.zoom = 36
	var changed := primary(p, other)
	t.check(Protocol.progress(JSON.parse_string(changed.get_string_from_utf8()), Protocol.PRECAMPAIGN)
		== Protocol.progress(JSON.parse_string(bytes.get_string_from_utf8()), Protocol.PRECAMPAIGN)
		and store.restore(other, 41, changed, ref) == ERR_INVALID_DATA and other.timing == null,
		"view-only change invalidates the full primary digest")
	t.check(store.prepare(s, 41, changed).error == ERR_INVALID_DATA, "reject primary from a different view")
	t.check(store.prepare(s, 41, bytes.slice(0, 20)).error == ERR_INVALID_DATA, "reject truncated primary")
	t.check(s.export_time() == before and primary(p, s) == game_before, "bad pair never mutates the session")

static func completions(t: SceneTree, p: Profile, clock: Cases.Clock) -> void:
	var s := p.new_session(t.fixture, {"status": "fresh"})
	var store := ArchiveStore.new(p._root, p)
	s.bind_time(p.time_profile(), Timing.Origin.FRESH, clock)
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += 731
	solve(s)
	s.undo()
	var bytes := primary(p, s)
	var mismatch := p._store.slot_snapshot(s, s.view_state)
	var uses := {Session.new_uuid(): "check"}
	mismatch.attempt = {"id": s.attempt_id, "uses": uses, "help_count": 1, "completion_uses": uses}
	var invalid := (JSON.stringify(mismatch, "", true, true) + "\n").to_utf8_buffer()
	t.check(p._store.validate_slot(mismatch, t.fixture).is_empty() and store.prepare(s, 5, invalid).error == ERR_INVALID_DATA,
		"valid v3 snapshot with a different frozen basis rejected")
	var closed := store.prepare(s, 5, bytes)
	var restored := reload_sheet(p, t.fixture, bytes)
	if closed.error != OK or store.restore(restored, 5, bytes, closed.reference, clock) != OK:
		t.check(false, "guest completion after undo")
		return
	var records := restored.time_records()
	t.check(restored.timing.checkpoint().is_empty() and records.size() == 1 and records[0].active_ms == 731
		and records[0].binding.profile == "guest", "frozen guest completion")
	restored.start_attempt(Protocol.PRECAMPAIGN)
	restored.bind_time(p.time_profile(), Timing.Origin.FRESH, clock)
	restored.timing.set_playable(true)
	restored.timing.activity(Timing.Action.RULER)
	clock.ticks += 215
	bytes = primary(p, restored)
	var open := store.prepare(restored, 6, bytes)
	var replay := reload_sheet(p, t.fixture, bytes)
	t.check(open.error == OK and ArchiveStore.new(p._root, p).restore(replay, 6, bytes, open.reference) == OK
		and replay.timing.checkpoint().active_ms == 215 and replay.time_records() == records,
		"new attempt retains the earlier guest completion")

static func solve(s: Session) -> void:
	var action := []
	for i: int in s.player.cells.size():
		if s.reveal_value(i) > 0:
			action.append({"index": i, "before": -1, "after": s.reveal_value(i)})
	s.player.commit(action)
	s.evaluate()
