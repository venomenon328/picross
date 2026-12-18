extends RefCounted
const J = preload("res://tests/time_journal_cases.gd")
const Sync = J.Sync
const Session = J.Session
const Origin = J.Timing.Origin

class Local extends J.Profile:
	var area := "legacy"
	func _profile_base() -> String:
		return "user://" + area

static func inventory(root: String) -> Dictionary:
	var files := {}
	for name: String in DirAccess.get_files_at(root):
		files[name] = FileAccess.get_file_as_bytes(root.path_join(name))
	for name: String in DirAccess.get_directories_at(root):
		files[name] = inventory(root.path_join(name))
	return files

static func preview(t: SceneTree, p: Local, expected: String) -> Dictionary:
	var before := inventory(p._root)
	var state := p.status()
	var result := p.preview_legacy_time(t.fixture, J.Clock.new())
	t.check(result.status == expected and (expected == "ready" or result.size() == 1),
		"legacy expected %s got %s" % [expected, result.status])
	t.check(inventory(p._root) == before and p.status() == state, "unchanged profile and files")
	t.check(p._journal.acquire(), "lock released")
	p._journal.release()
	return result

static func run(t: SceneTree) -> void:
	var p := Local.new()
	t.check(J.open(p, true, true, null, false), "v5 guest")
	preview(t, p, "no_slot")
	var s := p.new_session(t.fixture)
	s.player.commit([{"index":0, "before":-1, "after":1}])
	s.undo()
	s.view_state.zoom = 36
	t.check(p.save(s, s.view_state) == 1 and p.update_recent(s), "redo only")
	var r := preview(t, p, "ready")
	if r.status != "ready": return
	t.check(r.origin == Origin.LEGACY_STARTED and r.binding.attempt == s.attempt_id
		and r.local == 1 and r.journal_sha256 == FileAccess.get_sha256(p._journal.path)
		and r.primary_sha256 == FileAccess.get_sha256(p._store.path_for("t01")), "source binding")
	remainder(t, p, r)
	var stale := Local.new()
	t.check(J.open(stale, true, false, null, false), "second instance")
	J.Archive.solve(s)
	s.undo()
	t.check(p.save(s, s.view_state) == 2, "frozen zero-help completion after undo")
	preview(t, stale, "stale")
	r = preview(t, p, "ready")
	var old := Session.new(t.fixture)
	Sync.Store.apply(r.data, old)
	t.check(r.origin == Origin.LEGACY_SOLVED and old.import_time("guest", r.archive) == OK, "unknown")
	old.redo()
	t.check(old.completed and old.time_records().is_empty() and old.timing.checkpoint().is_empty(),
		"redo cannot invent a result")
	t.check(p.new_attempt(s) == 3, "new v5 attempt")
	r = preview(t, p, "ready")
	var fresh := Session.new(t.fixture)
	Sync.Store.apply(r.data, fresh)
	var clock := J.Clock.new()
	t.check(r.origin == Origin.FRESH and fresh.best_stars == 3 and fresh.import_time("guest", r.archive, clock) == OK
		and not fresh.timing.checkpoint().started, "prior stars do not start a new attempt")
	fresh.timing.set_playable(true)
	fresh.timing.activity(J.Timing.Action.RULER)
	clock.ticks += 100
	J.Archive.solve(fresh)
	t.check(not fresh.time_records()[0].incomplete and fresh.time_records()[0].active_ms == 100, "fully measured")
	account(t)
	reject(t, p)

static func remainder(t: SceneTree, p: Local, r: Dictionary) -> void:
	var clock := J.Clock.new()
	var a := Session.new(t.fixture)
	Sync.Store.apply(r.data, a)
	t.check(a.import_time("guest", r.archive, clock) == OK and a.player.history.size() == 1
		and a.player.cursor == 0 and a.view_state.zoom == 36 and not p._owns_session(a), "detached redo")
	clock.ticks += 99999
	t.check(a.timing.checkpoint().active_ms == 0 and p.preview_legacy_time(t.fixture, clock).archive == r.archive,
		"paused and deterministic")
	a.timing.set_playable(true)
	clock.ticks += 12345
	a.timing.set_playable(false)
	var b := Session.new(t.fixture)
	Sync.Store.apply(r.data, b)
	t.check(b.import_time("guest", a.export_time(), clock) == OK, "resume measured remainder")
	b.timing.set_playable(true)
	clock.ticks += 7655
	J.Archive.solve(b)
	b.undo()
	b.redo()
	var records := b.time_records()
	t.check(records.size() == 1 and records[0].active_ms == 20000 and records[0].incomplete
		and records[0].start_unix == null, "exact incomplete remainder once")

static func account(t: SceneTree) -> void:
	var p := Local.new()
	var adapter := Sync.Deferred.new()
	t.check(J.open(p, false, true, adapter, false), "v5 account")
	var s := p.new_session(t.fixture)
	s.help_uses = {Session.new_uuid():"check"}
	s.help_count = 1
	t.check(p.save(s, s.view_state) == 1, "help without moves")
	preview(t, p, "pending")
	preload("res://tests/timed_help_cases.gd").reply(adapter.deliveries.front(), true)
	var checkpoint := {"format":"picross-device-checkpoint/v3","progress_space":J.SPACE,
		"account_id":Sync.ACCOUNT,"device_id":Sync.DEVICE,"last_request_seq":0,"last_request_hash":null,
		"response_status":null,"response_body":null}
	t.check(p.bind_checkpoint(checkpoint, Sync.EPOCH) and not p.prepare(1, 0).is_empty(), "prepared")
	# Simulate a later confirmed server best without rewriting the local projection.
	var next := p.status()
	next.highs[s.definition.id].best_stars = 3
	t.check(p._begin() and p._publish(next), "new ledger observation")
	p._journal.release()
	var r := preview(t, p, "ready")
	t.check(r.data.performance.best_stars == 3, "verify digest before applying best")
	t.check(r.origin == Origin.LEGACY_STARTED and r.data.attempt.uses == s.help_uses, "help proves work")
	var changed: Dictionary = r.data.duplicate(true)
	changed.performance.best_stars = 0
	changed.performance.ever_solved = false
	changed.attempt.uses = {}
	changed.attempt.help_count = 0
	Sync.write(p._store.path_for("t01"), JSON.stringify(changed))
	preview(t, p, "digest_mismatch")

static func reject(t: SceneTree, p: Local) -> void:
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var saved := FileAccess.get_file_as_string(primary)
	Sync.write(primary, "broken")
	preview(t, p, "recovery_required")
	Sync.write(primary, saved)
	var other: Dictionary = JSON.parse_string(saved)
	other.definition_revision += 1
	Sync.write(primary, JSON.stringify(other))
	preview(t, p, "revision")
	Sync.write(primary, saved)
	Sync.write(backup, JSON.stringify(other))
	preview(t, p, "backup_revision")
	Sync.write(backup, "broken")
	preview(t, p, "invalid_backup")
	var timed := Local.new()
	timed.area = "legacy-v6"
	t.check(J.open(timed, true, true), "v6 guest")
	var s := timed.new_session(t.fixture)
	J.start(t, s, J.Clock.new())
	t.check(timed.save(s, s.view_state) == 1, "v6 save")
	var archives := timed._root.path_join("time-archives")
	t.check(DirAccess.get_files_at(archives).size() == 1, "one archive before loss")
	for name: String in DirAccess.get_files_at(archives):
		t.check(DirAccess.remove_absolute(archives.path_join(name)) == OK, "simulate missing archive")
	preview(t, timed, "not_v5")
