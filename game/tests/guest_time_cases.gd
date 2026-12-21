extends RefCounted
const Legacy = preload("res://tests/legacy_time_cases.gd")
const J = Legacy.J
const Profile = J.Profile
const Session = J.Session
const Migration = preload("res://model/time_migration.gd")

class WriteFailure extends Profile.Timed:
	var count := 0
	func _publish_verified(temporary: String, path: String, bytes: PackedByteArray) -> Error:
		count += 1
		if count == 2: return ERR_FILE_CANT_WRITE
		return super._publish_verified(temporary, path, bytes)

class Interrupted extends Migration:
	var stop := ""
	func _archives(target: Profile) -> Timed:
		if stop == "write": return WriteFailure.new(target._root, target)
		return super._archives(target)

	func _exchange(journal: Journal, state: Dictionary, digest: String) -> bool:
		if stop == "before": return false
		var ok := super._exchange(journal, state, digest)
		return ok and stop != "after"

static func profile(area: String) -> Legacy.Local:
	var p := Legacy.Local.new()
	p.area = "migration-test-" + area
	return p

static func redo_only(p: Profile, definition: Dictionary) -> Session:
	var s := p.new_session(definition)
	s.player.commit([{"index":0, "before":-1, "after":1}])
	s.undo()
	s.view_state.zoom = 36
	return s

static func run(t: SceneTree) -> void:
	var p := profile("empty")
	var m := Migration.new()
	t.check(J.open(p, true, true, null, false) and m.migrate(p) == "migrated", "empty migration")
	p = profile("empty")
	t.check(J.open(p, true, false) and p.status().local == 0 and m.migrate(p) == "not_v5", "empty v6")
	var real := Legacy.Local.new()
	real.area = "real-profile"
	t.check(J.open(real, false, true, null, false) and m.migrate(real) == "unsupported_profile", "only isolated roots")
	multiple(t)
	invalid(t)
	for stop: String in ["write", "before", "after"]: interruption(t, stop)

static func multiple(t: SceneTree) -> void:
	var p := profile("multiple")
	t.check(J.open(p, true, true, null, false), "v5 multi")
	var second := Profile.Definition.load_fixture("t02")
	var third := Profile.Definition.load_fixture("t06")
	var a := redo_only(p, t.fixture)
	var b := redo_only(p, second)
	var c := redo_only(p, third)
	var previous := c.attempt_id
	t.check(p.save(c, c.view_state) == 1 and p.new_attempt(c) == 2, "previous UUID")
	t.check(p.save(b, b.view_state) == 3, "open backup")
	b.help_uses = {Session.new_uuid():"check"}
	b.help_count = 1
	J.Archive.solve(b)
	b.undo()
	t.check(p.save(b, b.view_state) == 4 and p.save(a, a.view_state) == 5 and p.update_recent(a), "undo solution")
	var slots := Legacy.inventory(p._store.root)
	var marker := FileAccess.get_file_as_bytes(p._recent.path)
	var highs: Dictionary = p.status().highs
	var old := profile("multiple")
	t.check(J.open(old, true, false, null, false), "old writer")
	var stale := old.new_session(t.fixture)
	var before: Dictionary = p.status()
	var result := Migration.new().migrate(p)
	t.check(result == "migrated", "multiple: " + result)
	if result != "migrated": return
	t.check(old.save(stale, stale.view_state) == 0 and p.save(a, a.view_state) == 0, "v5 writers blocked")
	t.check(not J.open(profile("multiple"), true, false, null, false), "no v5 downgrade")
	p = profile("multiple")
	t.check(J.open(p, true, false) and p.status().local == 10 and p.status().entries.is_empty()
		and p.status().highs == Profile.Journal.normalize_integers(highs), "new generations and unchanged ledger")
	t.check(slots == Legacy.inventory(p._store.root) and not marker.is_empty()
		and marker == FileAccess.get_file_as_bytes(p._recent.path), "all slot and recent bytes")
	var generation := 5
	var ids: Array = before.slots.keys()
	ids.sort()
	for id: String in ids:
		var entry: Dictionary = p.status().slots[id]
		if entry.backup != null:
			generation += 1
			t.check(entry.backup.generation == generation, "backup first")
		generation += 1
		t.check(entry.local == generation and entry.digest == before.slots[id].digest, "stable order and digest")
	var files := Profile.Timed.new(p._root, p)
	var slot: Dictionary = p.status().slots[second.id]
	var pair := files._pairs("t02", slot.primary, slot.backup)
	var earlier: Session = pair.backup.session
	var solved := p.new_session(second)
	t.check(earlier.attempt_id == solved.attempt_id and earlier.completion_uses == null and earlier.help_count == 0
		and earlier.timing.checkpoint().started and solved.help_count == 1 and solved.best_stars == b.best_stars
		and solved.timing.checkpoint().is_empty() and solved.time_records().is_empty(), "separate completion origins")
	slot = p.status().slots[third.id]
	pair = files._pairs("t06", slot.primary, slot.backup)
	t.check(pair.backup.session.attempt_id == previous and pair.primary.session.attempt_id == c.attempt_id
		and not pair.primary.session.timing.checkpoint().started, "fresh and previous attempt")
	t.check(p.status().slots[t.fixture.id].backup == null, "no invented backup")
	var clock := J.Clock.new()
	var s := p.new_session(t.fixture, {}, clock)
	t.check(s.player.history == a.player.history and s.player.cursor == 0 and s.view_state.zoom == 36, "redo retained")
	s.timing.set_playable(true)
	clock.ticks += 12345
	t.check(p.save(s, s.view_state) == 11, "first remainder")
	p = profile("multiple")
	t.check(J.open(p, true, false), "restart after checkpoint")
	s = p.new_session(t.fixture, {}, clock)
	s.timing.set_playable(true)
	clock.ticks += 7655
	J.Archive.solve(s)
	s.undo()
	s.redo()
	t.check(p.save(s, s.view_state) == 12, "save once")
	s = p.new_session(t.fixture, {}, clock)
	var records := s.time_records()
	t.check(records.size() == 1 and records[0].active_ms == 20000 and records[0].incomplete
		and records[0].start_unix == null, "exact incomplete duration")
	t.check(p.new_attempt(s) == 13, "new timed attempt")
	s.timing.set_playable(true)
	s.timing.activity(J.Timing.Action.RULER)
	clock.ticks += 100
	J.Archive.solve(s)
	t.check(p.save(s, s.view_state) == 14 and s.time_records().size() == 2
		and not s._records[s.attempt_id].incomplete and s._records[s.attempt_id].active_ms == 100, "complete successor")

static func invalid(t: SceneTree) -> void:
	var p := profile("invalid")
	t.check(J.open(p, true, true, null, false), "invalid setup")
	for key: String in ["t01", "t02"]:
		var s := redo_only(p, Profile.Definition.load_fixture(key))
		t.check(p.save(s, s.view_state) > 0, "save " + key)
	var m := Migration.new()
	var primary := p._store.path_for("t02")
	var backup := p._store.path_for("t02", ".bak")
	var original := FileAccess.get_file_as_string(primary)
	J.Sync.write(primary, "broken")
	t.check(m.migrate(p) == "invalid_primary", "broken second")
	J.Sync.write(primary, original)
	var foreign: Dictionary = JSON.parse_string(original)
	foreign.attempt.id = Session.new_uuid()
	J.Sync.write(backup, JSON.stringify(foreign) + "\n")
	t.check(m.migrate(p) == "backup_mismatch", "unlisted attempt")
	J.Sync.write(backup, original)
	t.check(m.migrate(p) == "identical_slots", "identical roles")
	t.check(DirAccess.remove_absolute(backup) == OK, "restore fixture")
	var state := p.status()
	state.local = Profile.Protocol.MAX_INTEGER - 1
	t.check(p._begin() and p._publish(state), "near limit")
	p._journal.release()
	t.check(m.migrate(p) == "overflow" and not DirAccess.dir_exists_absolute(p._root.path_join("time-archives")),
		"reject before preparing any archive")

static func interruption(t: SceneTree, stop: String) -> void:
	var p := profile(stop)
	t.check(J.open(p, true, true, null, false), "interruption setup")
	var s := redo_only(p, t.fixture)
	t.check(p.save(s, s.view_state) == 1 and p.new_attempt(s) == 2, "two roles")
	var m := Interrupted.new()
	m.stop = stop
	var result := m.migrate(p)
	t.check(result == {"write":"archive_error", "before":"exchange_failed", "after":"migrated"}[stop],
		stop + " outcome " + result)
	var root := p._root.path_join("time-archives")
	t.check(DirAccess.get_files_at(root).size() == (1 if stop == "write" else 2), "prepared count")
	p = profile(stop)
	if stop != "after":
		t.check(J.open(p, true, false, null, false) and p.new_session(t.fixture).attempt_id == s.attempt_id,
			"still complete v5")
		t.check(Migration.new().migrate(p) == "migrated", "reuse candidates")
		p = profile(stop)
	t.check(J.open(p, true, false) and Migration.new().migrate(p) == "not_v5" and p.status().local == 4
		and p.new_session(t.fixture).attempt_id == s.attempt_id and DirAccess.get_files_at(root).size() == 2,
		"one migration after " + stop)

static func restart(writer: bool) -> bool:
	var p := profile("restart")
	var definition := Profile.Definition.load_fixture("t01")
	if not J.open(p, true, writer, null, not writer): return false
	var clock := J.Clock.new()
	if writer:
		var s := redo_only(p, definition)
		if p.save(s, s.view_state) != 1: return false
		s.view_state.zoom = 24
		if p.save(s, s.view_state) != 2 or Migration.new().migrate(p) != "migrated": return false
		p = profile("restart")
		if not J.open(p, true, false): return false
		var resumed := p.new_session(definition, {}, clock)
		resumed.timing.set_playable(true)
		clock.ticks += 12345
		return p.save(resumed, resumed.view_state) == 5
	var slot: Dictionary = p.status().slots[definition.id]
	var pair := Profile.Timed.new(p._root, p)._pairs("t01", slot.primary, slot.backup)
	if pair.is_empty(): return false
	var s := p.new_session(definition, {}, clock)
	if s.attempt_id != pair.backup.session.attempt_id or slot.backup.generation != 3 \
			or pair.backup.session.view_state.zoom != 36 or s.player.history != [[{"index":0, "before":-1, "after":1}]] or s.player.cursor != 0 \
			or s.view_state.zoom != 24 or s.timing.checkpoint().active_ms != 12345: return false
	s.timing.set_playable(true)
	clock.ticks += 7655
	J.Archive.solve(s)
	return p.save(s, s.view_state) == 6 and s.time_records().size() == 1 \
		and s.time_records()[0].incomplete and s.time_records()[0].active_ms == 20000
