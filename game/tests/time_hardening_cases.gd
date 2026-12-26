extends RefCounted
## ZEIT-HÄRTUNG-B: account migration v5 -> v6, mixed devices, orphans, storage
## limits, repair paths and the release lock of the time test mode. Isolated
## roots only; an injected clock and no network.
const Legacy = preload("res://tests/legacy_time_cases.gd")
const J = Legacy.J
const Profile = J.Profile
const Session = J.Session
const Protocol = Profile.Protocol
const Sync = J.Sync
const Clock = J.Clock
const Timing = J.Timing
const Migration = preload("res://model/time_migration.gd")
const TimeSync = preload("res://tests/time_sync_cases.gd")
const SPACE := "precampaign-v1"
const MINUTE := 60000
const Fixture = preload("res://tests/book_fixture.gd")
const Help = preload("res://tests/timed_help_cases.gd")
const Status = preload("res://model/time_saving.gd").Status

static func profile(area: String) -> Legacy.Local:
	var p := Legacy.Local.new()
	p.area = "migration-test-" + area
	return p

static func v3_checkpoint(last: int = 0, request: Dictionary = {}, status: Variant = null, reply: Variant = null) -> Dictionary:
	return {"format": "picross-device-checkpoint/v3", "progress_space": SPACE, "account_id": Sync.ACCOUNT,
		"device_id": Sync.DEVICE, "last_request_seq": last,
		"last_request_hash": null if request.is_empty() else Protocol.request_hash(request),
		"response_status": status, "response_body": null if reply == null else JSON.stringify(reply)}

static func v3_reply(request: Dictionary, code: String, revision: int, candidate: Variant = null) -> Dictionary:
	var body: Dictionary = JSON.parse_string(request.body)
	var result := Sync.reply(request, code, revision, candidate)
	result.format = "picross-sync/v3"
	result.progress_space = SPACE
	if body.operation == "snapshot" and code in ["ok", "conflict_saved"]:
		var score: Dictionary = body.save.attempt.duplicate(true)
		score.performance = body.save.performance.duplicate()
		result.achievement = score
	return result

static func play(s: Session, index: int, value: int) -> void:
	s.player.commit([{"index": index, "before": -1, "after": value}])

static func run(t: SceneTree) -> void:
	account_migration(t)
	unknown_time(t)
	mixed_devices(t)
	orphans(t)
	growth(t)
	quota(t)
	for damage: String in ["missing", "damaged"]: archive_fallback(t, damage)
	adopt_backup(t)
	drop_backup(t)
	restart_card(t)
	for role: String in ["guest", "pending", "held", "received"]: solved_behind_backup(t, role)
	for keep_edits: bool in [false, true]: live_adoption(t, keep_edits)
	queued_completion(t)
	help_after_backup(t)
	unbooked_completion(t)
	for guest: bool in [true, false]:
		for damage: String in ["missing", "damaged", "slot"]: unusable_backup(t, guest, damage)
		for damage: String in ["missing", "damaged"]: timeless_backup(t, guest, damage)
		help_on_timeless_backup(t, guest)
	for kind: String in ["open", "solved", "restart", "archive", "drop"]: repair_faults(t, kind)
	# The retry in the same process once per repair path; a reopen for all.
	for kind: String in ["backup-missing", "timeless-missing"]: repair_faults(t, kind)
	for kind: String in ["backup-missing", "timeless-missing", "timeless-damaged"]: repair_faults(t, kind, false, [true])
	for kind: String in ["timeless-damaged", "backup-slot", "timeless-both", "archives"]: repair_faults(t, kind, true, [true])
	failed_step_stops(t)
	abandon(t)
	device_recovery(t)
	web_upgrade(t)
	release_lock(t)

## A v5 account with a receipt, a saved conflict, a prepared v3 decision and a
## pending snapshot migrates without changing one request byte. The service
## books the held request once; the v5 edit line stays on v3.
static func account_migration(t: SceneTree) -> void:
	var p := profile("account")
	t.check(J.open(p, false, true, null, false) and p.bind_checkpoint(v3_checkpoint(), Sync.EPOCH), "v5 account")
	var first := Profile.Definition.load_fixture("t01")
	var second := Profile.Definition.load_fixture("t02")
	var s := p.new_session(first)
	play(s, 0, 1)
	t.check(p.save(s, s.view_state) == 1, "first snapshot")
	var request := p.prepare(1, 0)
	var candidate := Session.new_uuid()
	t.check(request.path.begins_with("/v3/") and p.receive(request, Sync.EPOCH, 409, v3_reply(request, "conflict_saved", 1, candidate)),
		"v3 conflict receipt")
	var decision := p.decision(first.id, "resolve", candidate, 1)
	var held := p.prepare(decision, 1)
	t.check(decision == 2 and held.path.begins_with("/v3/") and JSON.parse_string(held.body).format == "picross-sync/v3",
		"prepared v3 decision")
	var other := p.new_session(second)
	play(other, 1, 1)
	t.check(p.save(other, other.view_state) == 3, "pending snapshot of another sheet")
	var before: Dictionary = p.status()
	var result := Migration.new().migrate(p)
	t.check(result == "migrated", "account migration: " + result)
	if result != "migrated": return
	var v6 := profile("account")
	t.check(J.open(v6, false, false), "v6 reopen")
	var after: Dictionary = v6.status()
	for field: String in ["request", "receipt", "entries", "sequence", "revisions", "abandon", "archive", "highs", "generation"]:
		t.check(JSON.stringify(after[field]) == JSON.stringify(Profile.Journal.normalize_integers(before[field].duplicate(true)) if before[field] is Dictionary else before[field]),
			"carried " + field)
	t.check(after.local == before.local + 2 and after.slots[first.id].local == 4 and after.slots[second.id].local == 5,
		"new generations above the queue")
	var receipt: Dictionary = before.receipt
	t.check(v6.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE, 1).merged({"last_request_hash": Protocol.request_hash(receipt.request),
		"response_status": 409, "response_body": JSON.stringify(receipt.reply)}, true), Sync.EPOCH), "v4 watermark of the v3 receipt")
	var order: Variant = JSON.parse_string(v6.abandon_order(held).body)
	t.check(v6.abandon_order(held).path == "/v3/spaces/%s/device/abandon" % SPACE and order.format == "picross-request-abandon/v3",
		"a held v3 request is abandoned over v3")
	var resumed := v6.resume_request()
	t.check(resumed == held and resumed.body.to_utf8_buffer() == held.body.to_utf8_buffer() and resumed.path == held.path,
		"exact v3 bytes and path")
	var booked := v6.receive(resumed, Sync.EPOCH, 200, v3_reply(resumed, "ok", 2, candidate))
	t.check(booked and v6.status().sequence == 2
		and not v6.status().entries.has("1") and not v6.status().entries.has("2"), "held decision booked once")
	t.check(not v6.receive(resumed, Sync.EPOCH, 200, v3_reply(resumed, "ok", 2, candidate)) and v6.status().sequence == 2,
		"no second booking")
	var snapshot := v6.prepare(3, 0)
	t.check(snapshot.path.begins_with("/v3/") and not JSON.parse_string(snapshot.body).has("time"),
		"carried v5 snapshot stays v3: the service keeps the stored time")
	t.check(v6.receive(snapshot, Sync.EPOCH, 200, v3_reply(snapshot, "ok", 1)) and v6.status().entries.is_empty(), "v3 snapshot receipt")
	var clock := Clock.new()
	var again := v6.new_session(second, {}, clock)
	var records := again.time_records() if again != null else []
	t.check(again != null and again.player.cells[1] == 1 and again.timing != null and again.timing.checkpoint().started
		and again.timing.checkpoint().incomplete and again.timing.checkpoint().start_unix == null, "migrated work: start unknown, incomplete")
	again.timing.set_playable(true)
	again.timing.activity(Timing.Action.CELL)
	clock.ticks += 3 * MINUTE
	t.check(v6.save(again, again.view_state) == 6, "first v4 save after migration")
	# ZEIT-UEBERGANG-B: the first time upload reads the service's record first.
	t.check(v6.prepare(6, 1).is_empty(), "no time before the service's record")
	var known := TimeSync.record(snapshot, 1)
	t.check(v6.settle_time(second.id, JSON.parse_string(JSON.stringify(known)), again), "the service knows no time")
	var timed := v6.prepare(6, 1)
	var sent: Variant = JSON.parse_string(timed.get("body", "null"))
	t.check(timed.get("path", "").begins_with("/v4/") and sent is Dictionary and int(sent.time.active_ms) == 3 * MINUTE
		and sent.time.incomplete and sent.time.start_unix == null, "only the measured remainder, never an invented total")

## A v4 record of a sheet that only v3 writers ever stored has no time. The
## adopted attempt becomes incomplete with an unknown start, never 0 complete.
static func unknown_time(t: SceneTree) -> void:
	var clock := Clock.new()
	var b := TimeSync.device("hardening-unknown", TimeSync.SECOND_DEVICE)
	var r := b.new_session(t.fixture, {}, clock) if b != null else null
	if r == null:
		t.check(false, "unknown: device opens")
		return
	# The progress bytes of another device; the service holds no time for them.
	var a := TimeSync.device("hardening-unknown-a", Sync.DEVICE)
	var w := a.new_session(t.fixture, {}, clock) if a != null else null
	if w == null or not w.bind_time(w._time_profile, Timing.Origin.FRESH, clock):
		t.check(false, "unknown: writer opens")
		return
	w.timing.set_playable(true)
	play(w, 22, int(t.fixture.solution[1][2]))
	w.timing.activity(Timing.Action.CELL)
	clock.ticks += MINUTE
	t.check(a.save(w, w.view_state) == 1 and a.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH), "unknown: writer saves")
	var record := TimeSync.record(a.prepare(1, 0), 4)
	record.time = null
	var normalized: Dictionary = JSON.parse_string(JSON.stringify(record))
	t.check(b.valid_space_record(normalized, t.fixture.id) and b.accept_record(r, normalized, clock), "v3 state without time adopted")
	var point := r.timing.checkpoint()
	t.check(point.started and point.incomplete and point.start_unix == null and int(point.active_ms) == 0
		and r.time_records().is_empty(), "unknown and incomplete, never a 0 result")
	r.timing.set_playable(true)
	r.timing.activity(Timing.Action.ZOOM)
	clock.ticks += MINUTE
	t.check(b.save(r, r.view_state) > 0 and b.status().entries.values().back().attempt_time.incomplete, "the remainder stays incomplete")

## A v6 device and a v5 device of one account: the v5 writer stores no time
## (v3 keeps it), the v6 device adopts the record and keeps its own minutes.
static func mixed_devices(t: SceneTree) -> void:
	var clock := Clock.new()
	var a := TimeSync.device("hardening-mixed-a", Sync.DEVICE)
	var s := a.new_session(t.fixture, {}, clock) if a != null else null
	if s == null or not s.bind_time(s._time_profile, Timing.Origin.FRESH, clock):
		t.check(false, "mixed: v6 device opens")
		return
	s.timing.set_playable(true)
	play(s, 22, int(t.fixture.solution[1][2]))
	s.timing.activity(Timing.Action.CELL)
	clock.ticks = 20 * MINUTE
	s.timing.set_playable(false)
	t.check(a.save(s, s.view_state) == 1 and a.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH), "v6 saves 20 min")
	var request := a.prepare(1, 0)
	t.check(a.receive(request, Sync.EPOCH, 200, TimeSync.timed_reply(request, "ok", 1)), "v4 receipt")
	# The v5 device writes over v3. The service keeps the stored 20 minutes.
	var v5 := TimeSync.record(request, 2)
	v5.save.cells[23] = 0
	v5.device_name = "v5"
	var r := a.new_session(t.fixture, {}, clock)
	t.check(a.accept_record(r, v5, clock), "v6 adopts the v3 write")
	var point := r.timing.checkpoint()
	t.check(int(point.active_ms) == 20 * MINUTE and not r.timing.running() and r.player.cells[23] == 0,
		"no time lost by the v3 write")
	r.timing.set_playable(true)
	r.timing.activity(Timing.Action.CELL)
	clock.ticks += 5 * MINUTE
	t.check(a.save(r, r.view_state) > 0, "own minutes added once")
	var entry: Dictionary = a.status().entries.values().back()
	t.check(int(entry.attempt_time.active_ms) == 25 * MINUTE and entry.base_server_revision == 2, "20 + 5, booked once")

## ZS-O2: a release binary without the editor or the test export feature
## never reads the switches.
static func release_lock(t: SceneTree) -> void:
	var TimeTest := Profile.TimeTest
	t.check(not TimeTest.readable(PackedStringArray(["release", "web", "template"]))
		and not TimeTest.readable(PackedStringArray(["release", "windows", "template"]))
		and TimeTest.readable(PackedStringArray(["web", TimeTest.FEATURE]))
		and TimeTest.readable(PackedStringArray(["editor"])), "release exports ignore the time test mode")

static func write(path: String, bytes: PackedByteArray) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_buffer(bytes)
	file.close()

## Only proven orphans go, at the confirmed open, with the exact hash.
static func orphans(t: SceneTree) -> void:
	var p := profile("orphans")
	var clock := Clock.new()
	t.check(J.open(p, true, true), "orphans: v6 guest")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	play(s, 0, 1)
	clock.ticks += MINUTE
	t.check(p.save(s, s.view_state) == 1, "orphans: saved")
	var files := Profile.Timed.new(p._root, p)
	var slot: Dictionary = p.status().slots[t.fixture.id]
	var directory := p._root.path_join("time-archives")
	var live := files._path(slot.primary).get_file()
	var bytes := FileAccess.get_file_as_bytes(directory.path_join(live))
	var archive := J.Session.TimeArchive.decode(bytes)
	t.check(not archive.is_empty(), "orphans: live archive")
	var copy := "a".repeat(64) + ".json"
	write(directory.path_join(copy), bytes)
	var temporary := Session.new_uuid() + ".tmp"
	write(directory.path_join(temporary), bytes)
	write(directory.path_join("notes.txt"), "keep".to_utf8_buffer())
	write(directory.path_join("b".repeat(64) + ".json"), "{".to_utf8_buffer())
	var foreign: Dictionary = archive.duplicate(true)
	foreign.binding.profile = "c".repeat(64) + "/" + Sync.ACCOUNT
	write(directory.path_join("c".repeat(64) + ".json"), J.Session.TimeArchive.encode(foreign))
	var other: Dictionary = archive.duplicate(true)
	other.binding.puzzle = "T-99"
	write(directory.path_join("d".repeat(64) + ".json"), J.Session.TimeArchive.encode(other))
	var busy := files.sweep_orphans()
	t.check(busy.kept.get("*") == "busy" and FileAccess.file_exists(directory.path_join(copy)), "no sweep without the writer lock")
	var reopened := profile("orphans")
	t.check(J.open(reopened, true, false), "orphans: confirmed reopen")
	var report := reopened.time_sweep_report()
	t.check(report.removed.size() == 2 and report.removed.has(copy) and report.removed.has(temporary), "proven orphans removed")
	t.check(report.kept.get("notes.txt") == "unknown" and report.kept.get("b".repeat(64) + ".json") == "invalid"
		and report.kept.get("c".repeat(64) + ".json") == "foreign" and report.kept.get("d".repeat(64) + ".json") == "no_slot",
		"doubtful files kept with a reason")
	t.check(FileAccess.get_file_as_bytes(directory.path_join(live)) == bytes, "referenced archive untouched")
	var again := profile("orphans")
	t.check(J.open(again, true, false) and again.time_sweep_report().removed.is_empty(), "a second open removes nothing more")

static func sheet_bytes(p: Profile, id: String) -> int:
	var files := Profile.Timed.new(p._root, p)
	var slot: Dictionary = p.status().slots[id]
	var total := 0
	for ref: Variant in [slot.primary, slot.backup]:
		if ref != null: total += FileAccess.get_file_as_bytes(files._path(ref)).size()
	return total

static func complete(p: Profile, s: Session, clock: Clock) -> int:
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += MINUTE
	J.Archive.solve(s)
	return p.save(s, s.view_state)

## Measured growth of one sheet: each completion adds one record to the
## archives. The contract limit must hold far beyond realistic replay counts.
static func growth(t: SceneTree) -> void:
	var p := profile("growth")
	var clock := Clock.new()
	t.check(J.open(p, true, true), "growth: v6 guest")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	var sizes := []
	for round: int in 6:
		if round > 0:
			t.check(p.new_attempt(s) > 0, "growth: new attempt")
		t.check(complete(p, s, clock) > 0, "growth: completion saved")
		sizes.append(sheet_bytes(p, t.fixture.id))
	var per: int = int(ceil(float(sizes[5] - sizes[1]) / 4.0))
	print("TIME_GROWTH sizes=", sizes, " per_completion=", per, " limit=", Profile.Timed.SHEET_LIMIT)
	t.check(per > 0 and per <= 640 and sizes.max() < Profile.Timed.SHEET_LIMIT, "growth per completion within budget")
	t.check(sizes[5] + 100 * per <= Profile.Timed.SHEET_LIMIT, "limit holds beyond 100 more completions")

## A full disk or quota fails before the journal changes: nothing is lost,
## nothing is half overwritten, the error is visible and a retry succeeds.
static func quota(t: SceneTree) -> void:
	var p := profile("quota")
	var clock := Clock.new()
	t.check(J.open(p, true, true), "quota: v6 guest")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	play(s, 0, 1)
	clock.ticks += MINUTE
	t.check(p.save(s, s.view_state) == 1, "quota: first save")
	var before := Legacy.inventory(p._root)
	var journal := FileAccess.get_file_as_bytes(p._journal.path)
	play(s, 1, 1)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += MINUTE
	p._store.fail_step = "time_quota"
	t.check(p.save(s, s.view_state) == 0 and not p.last_error().is_empty() and p._blocked.is_empty(), "quota: visible error")
	t.check(Legacy.inventory(p._root) == before and FileAccess.get_file_as_bytes(p._journal.path) == journal,
		"quota: every file byte-identical")
	p._store.fail_step = ""
	t.check(p.save(s, s.view_state) == 2, "quota: retry after space returns")
	var reopened := profile("quota")
	var r := reopened.new_session(t.fixture, {}, clock) if J.open(reopened, true, false) else null
	t.check(r != null and r.player.cells[1] == 1 and int(r.timing.checkpoint().active_ms) == 2 * MINUTE, "quota: no time lost")

## A completed first attempt, then a second attempt with two saves.
static func history(t: SceneTree, area: String, clock: Clock, guest: bool = true) -> Legacy.Local:
	var p := profile(area)
	t.check(J.open(p, guest, true) and (guest or p.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH)), area + ": v6 profile")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	t.check(complete(p, s, clock) == 1 and p.new_attempt(s) == 2, area + ": first completion")
	s.timing.set_playable(true)
	play(s, 0, 1)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += 2 * MINUTE
	t.check(p.save(s, s.view_state) == 3, area + ": open attempt saved")
	play(s, 1, 1)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += MINUTE
	t.check(p.save(s, s.view_state) == 4, area + ": second save")
	return p

static func first_record(p: Profile, t: SceneTree) -> Dictionary:
	var files := Profile.Timed.new(p._root, p)
	for ref: Variant in [p.status().slots[t.fixture.id].primary, p.status().slots[t.fixture.id].backup]:
		if ref == null: continue
		var data := J.Session.TimeArchive.decode(FileAccess.get_file_as_bytes(files._path(ref)))
		for record: Dictionary in data.get("records", []): return record
	return {}

## A missing or damaged Primary archive: the fixed fallback with a notice.
static func archive_fallback(t: SceneTree, damage: String) -> void:
	var clock := Clock.new()
	var p := history(t, "fallback-" + damage, clock)
	var record := first_record(p, t)
	var files := Profile.Timed.new(p._root, p)
	var slot: Dictionary = p.status().slots[t.fixture.id]
	var archive := files._path(slot.primary)
	if damage == "missing": DirAccess.remove_absolute(archive)
	else: write(archive, "{\"records\":[]}".to_utf8_buffer())
	var reopened := profile("fallback-" + damage)
	t.check(J.open(reopened, true, false) and reopened.new_session(t.fixture, {}, clock) == null
		and reopened.load_slot(t.fixture, clock).has("time_error"), damage + ": error card, nothing written on load")
	var s := reopened.restart_error_slot(t.fixture.id)
	if s == null:
		t.check(false, damage + ": fallback session")
		return
	var point := s.timing.checkpoint()
	var backup_based: bool = slot.backup != null and slot.backup.binding.attempt == slot.primary.binding.attempt
	t.check(not reopened.time_notice(t.fixture.id).is_empty() and point.started and point.incomplete and point.start_unix == null
		and int(point.active_ms) <= 3 * MINUTE and (int(point.active_ms) > 0) == backup_based, damage + ": no invented time, notice")
	t.check(s.player.cells[0] == 1 and s.player.cells[1] == 1 and s._records.get(record.get("binding", {}).get("attempt", "")) == record,
		damage + ": progress and completion kept")
	t.check(FileAccess.file_exists(archive) == (damage == "damaged"), damage + ": damaged bytes stay")
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += MINUTE
	t.check(reopened.save(s, s.view_state) > 0 and J.open(profile("fallback-" + damage), true, false), damage + ": saves and reopens")

## A damaged Primary save: the Backup pair takes over, the bytes go aside.
static func adopt_backup(t: SceneTree) -> void:
	var clock := Clock.new()
	var p := history(t, "adopt", clock)
	var record := first_record(p, t)
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	var kept := FileAccess.get_file_as_bytes(backup)
	write(primary, "broken".to_utf8_buffer())
	var reopened := profile("adopt")
	t.check(J.open(reopened, true, false) and reopened.load_slot(t.fixture, clock).status == "recovered", "adopt: Backup offered")
	t.check(reopened.repair_from_backup(t.fixture) > 0, "adopt: repaired")
	t.check(FileAccess.get_file_as_bytes(primary) == kept and not FileAccess.file_exists(backup)
		and FileAccess.file_exists(p._root.path_join("recovery").path_join("broken".sha256_text() + ".json")), "adopt: exact bytes, copy kept")
	var again := profile("adopt")
	var s := again.new_session(t.fixture, {}, clock) if J.open(again, true, false) else null
	t.check(s != null and s._records.get(record.binding.attempt) == record and s.player.cells[0] == 1, "adopt: reopens with results")

## A damaged Backup goes after its copy; the Primary keeps every result.
static func drop_backup(t: SceneTree) -> void:
	var clock := Clock.new()
	var p := history(t, "drop", clock)
	write(p._store.path_for("t01", ".bak"), "broken backup".to_utf8_buffer())
	var reopened := profile("drop")
	t.check(J.open(reopened, true, false) and reopened.load_slot(t.fixture, clock).status == "backup_invalid", "drop: invalid Backup")
	t.check(reopened.discard_invalid_backup(t.fixture) and not FileAccess.file_exists(p._store.path_for("t01", ".bak"))
		and FileAccess.file_exists(p._root.path_join("recovery").path_join("broken backup".sha256_text() + ".bak")), "drop: copy kept")
	var again := profile("drop")
	t.check(J.open(again, true, false) and again.new_session(t.fixture, {}, clock) != null, "drop: reopens")

## Both saves unreadable: a fresh card that keeps best and completions.
static func restart_card(t: SceneTree) -> void:
	var clock := Clock.new()
	var p := history(t, "restart", clock)
	var record := first_record(p, t)
	var best: int = p.new_session(t.fixture, {}, clock).best_stars
	write(p._store.path_for("t01"), "x".to_utf8_buffer())
	write(p._store.path_for("t01", ".bak"), "y".to_utf8_buffer())
	var reopened := profile("restart")
	t.check(J.open(reopened, true, false) and reopened.new_session(t.fixture, {}, clock) == null, "restart: error card")
	var fresh := reopened.restart_error_slot(t.fixture.id)
	t.check(fresh != null and fresh.best_stars == best and best > 0 and fresh._records.get(record.binding.attempt) == record
		and fresh.player.cells.count(-1) == fresh.player.cells.size(), "restart: fresh card keeps best and completion")
	var again := profile("restart")
	var s := again.new_session(t.fixture, {}, clock) if J.open(again, true, false) else null
	t.check(s != null and s._records.size() == 1 and FileAccess.file_exists(p._root.path_join("recovery").path_join("x".sha256_text() + ".json")),
		"restart: reopens, damaged bytes kept")

## One attempt saved open, then solved: Primary solved, Backup still open.
static func solved_attempt(t: SceneTree, area: String, clock: Clock, guest: bool = true) -> Dictionary:
	var p := profile(area)
	t.check(J.open(p, guest, true) and (guest or p.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH)), area + ": v6 profile")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	# A marked empty cell, so that the same attempt can still be solved.
	play(s, 0, 0)
	clock.ticks += MINUTE
	t.check(p.save(s, s.view_state) == 1, area + ": open save")
	return {"profile": p, "session": s}

static func own_record(s: Session) -> Dictionary:
	return s._records.get(s.attempt_id, {}).duplicate(true)

## The v4 receipt of a measured upload names the booked completion.
static func booked_reply(request: Dictionary, code: String, revision: int) -> Dictionary:
	var body: Dictionary = JSON.parse_string(request.body)
	var uses: Array = body.save.attempt.completion_uses.values()
	return TimeSync.timed_reply(request, code, revision, {"attempt_id": body.time.attempt_id,
		"definition_revision": body.save.definition_revision, "first_solution": true, "incomplete": body.time.incomplete,
		"start_unix": body.time.start_unix, "active_ms": body.time.active_ms, "end_unix": body.time.end_unix,
		"checks": uses.count("check"), "reveals": uses.count("reveal"), "stars": Protocol.stars_for(uses.size())})

## ZH-B1 and ZH-B2: only the Primary slot file is damaged, its archive still
## holds the completion. The adopted Backup keeps it, and an account uploads
## it with its exact time exactly once: from the queue, behind a held request
## and after a receipt.
static func solved_behind_backup(t: SceneTree, role: String) -> void:
	var guest := role == "guest"
	var area := "solved-" + role
	var clock := Clock.new()
	var made := solved_attempt(t, area, clock, guest)
	var p: Profile = made.profile
	var s: Session = made.session
	t.check(complete(p, s, clock) == 2, area + ": solved save")
	var record := own_record(s)
	var held := {}
	if role in ["held", "received"]: held = p.prepare(2, 0)
	if role == "received":
		t.check(p.receive(held, Sync.EPOCH, 200, booked_reply(held, "ok", 1)) and p.status().entries.is_empty(), area + ": receipt")
	write(p._store.path_for("t01"), "broken".to_utf8_buffer())
	var reopened := profile(area)
	t.check(J.open(reopened, guest, false) and reopened.load_slot(t.fixture, clock).status == "recovered", area + ": Backup offered")
	t.check(reopened.repair_from_backup(t.fixture) == 3 and reopened.last_error().is_empty(), area + ": repaired")
	var again := profile(area)
	var r := again.new_session(t.fixture, {}, clock) if J.open(again, guest, false) else null
	if r == null or record.is_empty():
		t.check(false, area + ": reopens")
		return
	t.check(own_record(r) == record and r._records.size() == 1 and r._time_solved() and r.timing.checkpoint().is_empty(),
		area + ": completion referenced, attempt not open as well")
	t.check(r.player.cells[0] == 0 and not r.completed and r.best_stars == 3, area + ": Backup board, stars kept")
	if not guest:
		var last := 0 if role == "pending" else 1
		var seen: Dictionary = TimeSync.checkpoint(Sync.DEVICE)
		if role == "received":
			seen = TimeSync.checkpoint(Sync.DEVICE, 1).merged({"last_request_hash": Protocol.request_hash(held),
				"response_status": 200, "response_body": JSON.stringify(booked_reply(held, "ok", 1))}, true)
		t.check(again.bind_checkpoint(seen, Sync.EPOCH), area + ": checkpoint")
		var times := []
		if role == "held":
			t.check(again.resume_request() == held and again.receive(held, Sync.EPOCH, 200, booked_reply(held, "ok", 1)), area + ": held request unchanged")
			times.append(Protocol.integral(JSON.parse_string(held.body).time))
		t.check(again.status().entries.keys() == ["3"], area + ": one queued upload")
		# ZEIT-UEBERGANG-B: a repaired attempt reads the service's record first.
		t.check(again.prepare(3, last).is_empty(), area + ": no time before the service's record")
		var known: Variant = null
		if last == 1:
			known = TimeSync.record(held, 1, [booked_reply(held, "ok", 1).achievement.completion])
			known = JSON.parse_string(JSON.stringify(known))
		t.check(again.settle_time(t.fixture.id, known, r), area + ": record read")
		var request := again.prepare(3, last)
		var body: Variant = JSON.parse_string(request.get("body", "null"))
		t.check(body is Dictionary and body.save.attempt.completion_uses is Dictionary, area + ": completion uploaded")
		if not body is Dictionary: return
		times.append(Protocol.integral(body.time))
		# Equal offers: the service books the attempt once and returns that booking.
		for time: Dictionary in times:
			t.check(time.status == "measured" and time.active_ms == record.active_ms and time.start_unix == record.start_unix
				and time.end_unix == record.end_unix and time.incomplete == record.incomplete, area + ": exact recorded time")
		t.check(again.receive(request, Sync.EPOCH, 200, booked_reply(request, "ok", last + 1)) and again.status().entries.is_empty(),
			area + ": nothing left to upload")
	play(r, 1, 1)
	t.check(again.save(r, r.view_state) > 0 and again.new_attempt(r) > 0 and r._records.values().has(record), area + ": saves and starts anew")

## The page repairs its live session: it goes on saving, with or without
## edits made on the offered Backup.
static func live_adoption(t: SceneTree, keep_edits: bool) -> void:
	for solved: bool in [false, true]:
		var area := "live-%s-%s" % [keep_edits, solved]
		var clock := Clock.new()
		var made := solved_attempt(t, area, clock)
		var p: Profile = made.profile
		var s: Session = made.session
		if solved: complete(p, s, clock)
		else:
			play(s, 1, 1)
			p.save(s, s.view_state)
		var record := own_record(s)
		write(p._store.path_for("t01"), "broken".to_utf8_buffer())
		var q := profile(area)
		var live := q.new_session(t.fixture, {}, clock) if J.open(q, true, false) else null
		if live == null:
			t.check(false, area + ": Backup session")
			continue
		live.timing.set_playable(true)
		play(live, 2, 1)
		live.timing.activity(Timing.Action.CELL)
		clock.ticks += MINUTE
		t.check(q.save(live, live.view_state) == 0 and q.repair_from_backup(t.fixture, live, keep_edits) > 0, area + ": repaired")
		t.check((live.player.cells[2] == 1) == keep_edits and own_record(live) == record, area + ": board and completion")
		play(live, 3, 1)
		t.check(q.save(live, live.view_state) > 0, area + ": live session saves")
		var again := profile(area)
		var r := again.new_session(t.fixture, {}, clock) if J.open(again, true, false) else null
		t.check(r != null and own_record(r) == record and r.player.cells[3] == 1
			and (solved or int(r.timing.checkpoint().active_ms) == (2 if keep_edits else 1) * MINUTE), area + ": time and completion")

## Primary slot and archive damaged: only the account's queue still holds the
## measured completion. It is uploaded unchanged; locally the time is unknown.
static func queued_completion(t: SceneTree) -> void:
	var clock := Clock.new()
	var made := solved_attempt(t, "queued", clock, false)
	var p: Profile = made.profile
	t.check(complete(p, made.session, clock) == 2, "queued: solved save")
	var time: Dictionary = p.status().entries["2"].attempt_time
	DirAccess.remove_absolute(Profile.Timed.new(p._root, p)._path(p.status().slots[t.fixture.id].primary))
	write(p._store.path_for("t01"), "broken".to_utf8_buffer())
	var q := profile("queued")
	t.check(J.open(q, false, false) and q.repair_from_backup(t.fixture) == 3, "queued: repaired")
	var r := q.new_session(t.fixture, {}, clock)
	t.check(r != null and r._records.is_empty() and r._time_solved() and r.timing.checkpoint().is_empty(), "queued: local time unknown, not open")
	t.check(q.status().entries.keys() == ["3"] and time.status == "measured" and q.status().entries["3"].attempt_time == time, "queued: exact time uploaded once")

## Help booked after an untouched Backup proves work: unknown start, never a
## complete measurement and no refused repair.
static func help_after_backup(t: SceneTree) -> void:
	var clock := Clock.new()
	var p := profile("help-lead")
	t.check(J.open(p, true, true), "help lead: v6 guest")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	t.check(complete(p, s, clock) == 1 and p.new_attempt(s) == 2, "help lead: untouched second attempt")
	s.timing.set_playable(true)
	t.check(p.request_help(s, "reveal", 22, Callable()) > 0 and s.help_count == 1, "help lead: help booked")
	write(p._store.path_for("t01"), "broken".to_utf8_buffer())
	var q := profile("help-lead")
	t.check(J.open(q, true, false) and q.repair_from_backup(t.fixture) > 0, "help lead: repaired")
	var r := q.new_session(t.fixture, {}, clock)
	t.check(r != null and r.help_count == 1 and r._records.size() == 1 and r.timing.checkpoint().started and r.timing.checkpoint().incomplete
		and not q.time_notice(t.fixture.id).is_empty(), "help lead: help kept, unknown start")

## A completion whose journal image was never published still counts.
static func unbooked_completion(t: SceneTree) -> void:
	var clock := Clock.new()
	var made := solved_attempt(t, "unbooked", clock)
	var p: Profile = made.profile
	var s: Session = made.session
	play(s, 1, 0)
	t.check(p.save(s, s.view_state) == 2, "unbooked: second save")
	s.timing.activity(Timing.Action.CELL)
	J.Archive.solve(s)
	p._store.fail_step = "after_temp"
	t.check(p.save(s, s.view_state) == 0, "unbooked: solve not published")
	var record := own_record(s)
	write(p._store.path_for("t01"), "broken".to_utf8_buffer())
	var q := profile("unbooked")
	t.check(J.open(q, true, false) and q.repair_from_backup(t.fixture) > 0, "unbooked: repaired")
	var r := q.new_session(t.fixture, {}, clock)
	t.check(r != null and not record.is_empty() and own_record(r) == record and r.best_stars == 3, "unbooked: completion kept")

## Make one role's archive unusable.
static func break_archive(p: Profile, t: SceneTree, role: String, damage: String) -> void:
	var path := Profile.Timed.new(p._root, p)._path(p.status().slots[t.fixture.id][role])
	if damage == "missing": DirAccess.remove_absolute(path)
	else: write(path, "{\"records\":[]}".to_utf8_buffer())

## ZH-B5: a valid Primary behind a Backup that only lacks its archive or slot
## file. The card offers the renewal; then saving and a new attempt work.
static func unusable_backup(t: SceneTree, guest: bool, damage: String) -> void:
	var area := "unusable-%s-%s" % [guest, damage]
	var clock := Clock.new()
	var p := history(t, area, clock, guest)
	var record := first_record(p, t)
	var path := p._store.path_for("t01", ".bak")
	var kept := FileAccess.get_file_as_bytes(path)
	if damage == "slot": DirAccess.remove_absolute(path)
	else: break_archive(p, t, "backup", damage)
	var q := profile(area)
	t.check(J.open(q, guest, false), area + ": opens")
	var files := Legacy.inventory(q._root)
	var s := q.new_session(t.fixture, {}, clock)
	t.check(s != null and q.load_slot(t.fixture, clock).status == "backup_invalid" and Legacy.inventory(q._root) == files,
		area + ": renewal offered, loading writes nothing")
	if s == null: return
	var point := s.timing.checkpoint()
	t.check(int(point.active_ms) == 3 * MINUTE and not point.incomplete, area + ": Primary time")
	play(s, 2, 1)
	t.check(q.save(s, s.view_state) == 0 and offered(t, q, clock) and not FileAccess.file_exists(path), area + ": renewed")
	t.check(damage == "slot" or FileAccess.get_file_as_bytes(q._root.path_join("recovery").path_join(Profile.Timed._digest(kept) + ".bak")) == kept,
		area + ": exact copy kept")
	t.check(q.save(s, s.view_state) == 5, area + ": live edit saved")
	q = profile(area)
	s = q.new_session(t.fixture, {}, clock) if J.open(q, guest, false) else null
	if s == null:
		t.check(false, area + ": reopens")
		return
	t.check(q.load_slot(t.fixture, clock).status == "loaded" and s.timing.checkpoint() == point and s.player.cells.slice(0, 3) == [1, 1, 1]
		and s._records.values() == [record], area + ": progress, time and completion kept")
	t.check(q.new_attempt(s) == 6 and s._records.values() == [record], area + ": new attempt")

## ZH-B6: the Primary slot is damaged and the valid Backup slot only lacks its
## archive. The card reset keeps the Backup's attempt and board.
static func timeless_backup(t: SceneTree, guest: bool, damage: String) -> void:
	for bound: bool in [true, false]:
		var area := "timeless-%s-%s-%s" % [guest, damage, bound]
		var clock := Clock.new()
		var p := history(t, area, clock, guest)
		var record := first_record(p, t)
		var attempt: String = p.status().slots[t.fixture.id].backup.binding.attempt
		write(p._store.path_for("t01"), "broken".to_utf8_buffer())
		break_archive(p, t, "backup", damage)
		if not bound: break_archive(p, t, "primary", damage)
		var q := profile(area)
		t.check(J.open(q, guest, false) and q.new_session(t.fixture, {}, clock) == null, area + ": error card")
		var s := q.restart_error_slot(t.fixture.id)
		t.check(s != null and not q.time_notice(t.fixture.id).is_empty() and q.load_slot(t.fixture, clock).status == "loaded", area + ": repaired with notice")
		q = profile(area)
		s = q.new_session(t.fixture, {}, clock) if J.open(q, guest, false) else null
		if s == null:
			t.check(false, area + ": reopens")
			continue
		var point := s.timing.checkpoint()
		t.check(s.attempt_id == attempt and s.player.cells[0] == 1 and s.player.cells[1] == -1, area + ": Backup attempt and board")
		t.check(point.started and point.incomplete and point.start_unix == null and int(point.active_ms) == (3 * MINUTE if bound else 0),
			area + ": confirmed lower bound or unknown")
		# Both archives gone: the first completion was readable nowhere else.
		t.check(s._records.values() == ([record] if bound else []), area + ": readable completions")
		play(s, 2, 1)
		t.check(q.save(s, s.view_state) > 0 and q.new_attempt(s) > 0, area + ": saves and starts anew")

## Help booked after the Backup changes its bytes on adoption. The Backup
## without an archive must then not stay referenced.
static func help_on_timeless_backup(t: SceneTree, guest: bool) -> void:
	var area := "timeless-help-%s" % guest
	var clock := Clock.new()
	var p := history(t, area, clock, guest)
	var s := p.new_session(t.fixture, {}, clock)
	s.timing.set_playable(true)
	t.check(p.request_help(s, "reveal", 22, Callable()) > 0 and s.help_count == 1, area + ": help booked")
	write(p._store.path_for("t01"), "broken".to_utf8_buffer())
	break_archive(p, t, "backup", "missing")
	var q := profile(area)
	t.check(J.open(q, guest, false) and q.restart_error_slot(t.fixture.id) != null, area + ": repaired")
	q = profile(area)
	s = q.new_session(t.fixture, {}, clock) if J.open(q, guest, false) else null
	t.check(s != null and s.help_count == 1 and s.player.cells[0] == 1 and s._records.size() == 1 and s.timing.checkpoint().incomplete
		and q.status().slots[t.fixture.id].backup == null and q.new_attempt(s) > 0, area + ": help and board kept, starts anew")

## The action the card offers for the current state of the sheet.
static func offered(t: SceneTree, p: Profile, clock: Clock) -> bool:
	match p.load_slot(t.fixture, clock).status:
		"recovered": return p.repair_from_backup(t.fixture) > 0
		"backup_invalid": return p.discard_invalid_backup(t.fixture)
		"loaded": return true
	# The book shows any unreadable sheet as the error card.
	return p.restart_error_slot(t.fixture.id) != null

## A sheet whose damage needs exactly the repair kind.
static func damaged(t: SceneTree, kind: String, area: String, clock: Clock, guest: bool = true) -> Legacy.Local:
	var p: Legacy.Local
	if kind == "solved":
		var made := solved_attempt(t, area, clock)
		p = made.profile
		complete(p, made.session, clock)
	else: p = history(t, area, clock, guest)
	var primary := p._store.path_for("t01")
	var backup := p._store.path_for("t01", ".bak")
	match kind:
		"open", "solved": write(primary, "broken".to_utf8_buffer())
		"drop": write(backup, "broken".to_utf8_buffer())
		"archive":
			DirAccess.remove_absolute(Profile.Timed.new(p._root, p)._path(p.status().slots[t.fixture.id].primary))
		"restart":
			write(primary, "x".to_utf8_buffer())
			write(backup, "y".to_utf8_buffer())
		"backup-missing": break_archive(p, t, "backup", "missing")
		"backup-slot": DirAccess.remove_absolute(backup)
		"timeless-missing", "timeless-damaged", "timeless-both":
			write(primary, "broken".to_utf8_buffer())
			break_archive(p, t, "backup", "damaged" if kind == "timeless-damaged" else "missing")
			if kind == "timeless-both": break_archive(p, t, "primary", "damaged")
		"archives":
			break_archive(p, t, "primary", "missing")
			break_archive(p, t, "backup", "damaged")
	if kind != "drop" and not kind.begins_with("backup-"): write(p._store.path_for("t01", ".tmp"), "partial".to_utf8_buffer())
	return p

## ZH-B3: stop before every single write, removal and rename of each repair.
## The next offered action reaches the full result, in the same process and
## after a reopen (a process end leaves the same files).
static func repair_faults(t: SceneTree, kind: String, guest: bool = true, reopens: Array = [false, true]) -> void:
	for reopen: bool in reopens:
		var step := 0
		var stopped := true
		while stopped and step < 20:
			step += 1
			var area := "fault-%s-%s-%s-%d" % [kind, guest, reopen, step]
			var clock := Clock.new()
			var record := first_record(damaged(t, kind, area, clock, guest), t)
			var p := profile(area)
			t.check(J.open(p, guest, false), area + ": opens")
			# The open removed the leftover temp file (ZEIT-BESTAND-B). The repair
			# still secures one that appears later.
			if not kind.begins_with("backup-"): write(p._store.path_for("t01", ".tmp"), "partial".to_utf8_buffer())
			p._store.fail_step = "repair:%d" % step
			var done := offered(t, p, clock)
			stopped = not done
			if stopped: t.check(not p.last_error().is_empty() and p._blocked.is_empty(), area + ": visible error")
			p._store.fail_step = ""
			if reopen:
				p = profile(area)
				t.check(J.open(p, guest, false), area + ": reopens")
			t.check(offered(t, p, clock), area + ": finished")
			var again := profile(area)
			var r := again.new_session(t.fixture, {}, clock) if J.open(again, guest, false) else null
			if r == null:
				t.check(false, area + ": readable")
				return
			var cells := [r.player.cells[0], r.player.cells[1]]
			var expected := [-1, -1] if kind == "restart" else ([0, -1] if kind == "solved" else [1, -1] if kind == "open" or kind.begins_with("timeless") else [1, 1])
			t.check(cells == expected, area + ": progress %s" % [cells])
			# Without any readable archive no completion record is left to keep.
			t.check(r._records.values() == ([] if record.is_empty() else [record]), area + ": completion")
			if kind.begins_with("timeless") or kind == "archives":
				t.check(r.timing.checkpoint().incomplete and int(r.timing.checkpoint().active_ms) == (0 if kind in ["timeless-both", "archives"] else 3 * MINUTE),
					area + ": incomplete time")
			play(r, 7, 1)
			r.timing.set_playable(true)
			r.timing.activity(Timing.Action.CELL)
			t.check(again.save(r, r.view_state) > 0, area + ": saves")
		t.check(not stopped and step > (1 if kind == "backup-slot" else 2), "fault-%s: all %d steps covered" % [kind, step - 1])

## ZH-B4: a failed repair ends the action. The valid files stay as they are;
## only a repair proven not to apply hands over to the next one.
static func failed_step_stops(t: SceneTree) -> void:
	for kind: String in ["archive", "open"]:
		var area := "stops-" + kind
		var clock := Clock.new()
		var p := damaged(t, kind, area, clock)
		var primary := FileAccess.get_file_as_bytes(p._store.path_for("t01"))
		var backup := FileAccess.get_file_as_bytes(p._store.path_for("t01", ".bak"))
		var q := profile(area)
		t.check(J.open(q, true, false), area + ": opens")
		var journal := FileAccess.get_file_as_bytes(q._journal.path)
		q._store.fail_step = "time_quota"
		t.check(q.restart_error_slot(t.fixture.id) == null and not q.last_error().is_empty(), area + ": visible error")
		t.check(FileAccess.get_file_as_bytes(p._store.path_for("t01")) == primary and FileAccess.get_file_as_bytes(p._store.path_for("t01", ".bak")) == backup
			and FileAccess.get_file_as_bytes(q._journal.path) == journal, area + ": no fall through")
		q._store.fail_step = ""
		var s := q.restart_error_slot(t.fixture.id)
		t.check(s != null and s.player.cells[0] == 1 and (s.player.cells[1] == 1) == (kind == "archive"), area + ": milder repair after the retry")
		t.check(q.restart_error_slot(t.fixture.id) == null, area + ": no restart over a valid Primary")

## Request abandon on v6: a v4 request over v4, the receipt archived.
static func abandon(t: SceneTree) -> void:
	var clock := Clock.new()
	var a := TimeSync.device("hardening-abandon", Sync.DEVICE)
	var s := a.new_session(t.fixture, {}, clock) if a != null else null
	if s == null or not s.bind_time(s._time_profile, Timing.Origin.FRESH, clock):
		t.check(false, "abandon: device opens")
		return
	s.timing.set_playable(true)
	play(s, 0, 1)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += MINUTE
	t.check(a.save(s, s.view_state) == 1 and a.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH), "abandon: saved")
	var request := a.prepare(1, 0)
	t.check(a.prepare_abandon(request), "abandon: order prepared")
	var order: Dictionary = a.status().abandon
	var body: Variant = JSON.parse_string(order.get("body", "null"))
	t.check(str(order.get("path", "")) == "/v4/spaces/%s/device/abandon" % SPACE and body is Dictionary
		and body.format == "picross-request-abandon/v4" and body.request_hash == Protocol.request_hash(request), "abandon: v4 order")
	var reply := TimeSync.timed_reply(request, "request_abandoned", 0)
	t.check(a.receive(request, Sync.EPOCH, 409, reply) and a.status().entries["1"].status == "request_abandoned"
		and a.status().archive.has(Protocol.request_hash(request)) and a.status().abandon.is_empty(), "abandon: receipt archived")
	t.check(TimeSync.device("hardening-abandon", Sync.DEVICE, false) != null, "abandon: v6 reopens with archive")

## Device recovery rebuilds a journal v6 from the slot files: results stay,
## the open attempt keeps its largest own lower bound, marked incomplete.
static func device_recovery(t: SceneTree) -> void:
	var TimeTest := Profile.TimeTest
	TimeTest.configure("hardening-recovery")
	var clock := Clock.new()
	var p := Profile.new()
	t.check(p.open_space(SPACE, TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, null, true), "recovery: v6 account")
	var s := p.new_session(t.fixture, {}, clock)
	J.start(t, s, clock)
	t.check(complete(p, s, clock) == 1 and p.new_attempt(s) == 2, "recovery: completion")
	s.timing.set_playable(true)
	play(s, 0, 1)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += 3 * MINUTE
	t.check(p.save(s, s.view_state) == 3, "recovery: open attempt")
	var record := first_record(p, t)
	var best := s.best_stars
	# Valid JSON, no journal envelope: unknown bytes without an engine parse error.
	write(p._journal.path, "{\"damaged\":true}".to_utf8_buffer())
	var leftover := p._store.path_for(p._store.key_for_definition(t.fixture.id), ".tmp")
	write(leftover, "partial".to_utf8_buffer())
	var Recovery = load("res://model/account_recovery.gd")
	var recovery = Recovery.new(TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, SPACE, true)
	var cp := v3_checkpoint()
	var inspected: bool = recovery.inspect(cp, false)
	var listing := {"progress_space": SPACE, "generation": Sync.EPOCH, "items": {}}
	t.check(inspected and not recovery.finish(cp, listing) and FileAccess.get_file_as_string(leftover) == "partial"
		and FileAccess.get_file_as_string(p._journal.path) == "{\"damaged\":true}", "recovery removes nothing: a slot temp file stops it")
	t.check(DirAccess.remove_absolute(leftover) == OK, "operator resolves the temp file")
	recovery = Recovery.new(TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, SPACE, true)
	t.check(recovery.inspect(cp, false) and recovery.unknown_bytes and recovery.finish(cp, listing), "recovery: v6 journal rebuilt")
	var again := Profile.new()
	var r := again.new_session(t.fixture, {}, clock) if again.open_space(SPACE, TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true) else null
	if r == null:
		t.check(false, "recovery: reopens on v6")
		TimeTest.configure("")
		return
	var point := r.timing.checkpoint()
	t.check(r._records.get(record.binding.attempt) == record and r.best_stars == best and r.player.cells[0] == 1, "recovery: results and progress kept")
	t.check(point.started and point.incomplete and point.start_unix == null and int(point.active_ms) == 3 * MINUTE, "recovery: lower bound, incomplete")
	t.check(again.status().entries.values().all(func(e: Dictionary) -> bool: return e.status == "recovery_choice")
		and again.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH), "recovery: choice and v4 watermark")
	TimeTest.configure("")

## BS-O3 on the real book root (native.core), with deferred confirmations, and
## the card actions of ZH-B5 and ZH-B6.
static func book(t: SceneTree) -> void:
	await forced_marker(t)
	await failed_retire(t)
	await card_repairs(t)

# Leave the checksummed v6 journal in place but hide its Primary until
# the synthetic fault is removed. An ordinary open would settle this slot.
class Uncertain extends Migration:
	var path: String
	func _exchange(journal: Journal, state: Dictionary, digest: String) -> bool:
		if not super._exchange(journal, state, digest): return false
		return DirAccess.rename_absolute(path, path + ".held") == OK

static func interrupt_exchange(t: SceneTree, source: Profile) -> String:
	var fault := Uncertain.new()
	fault.path = source._store.path_for(source._store.key_for_definition(t.fixture.id))
	t.check(fault.migrate(source) == "exchange_unknown" and not Migration.pending(source._root)
		and FileAccess.file_exists(fault.path + ".held"), "unconfirmed pair after v6 exchange")
	return fault.path

# Stop before readback, with the lock released by migrate(). No in-memory
# result or profile survives the writer process.
class Interrupted extends Migration:
	var before := false
	func _exchange(journal: Journal, state: Dictionary, digest: String) -> bool:
		return not before and super._exchange(journal, state, digest)
	func _outcome(_p: Profile, _target: Profile, _digest: String, _reported: bool) -> String:
		return "exchange_unknown"

static func seed_exchange(t: SceneTree) -> void:
	if not OS.get_user_data_dir().replace("\\", "/").contains("/time-user/"):
		t.check(false, "disposable restart writer required")
		return
	Profile.Store.test_root_override = ""
	Profile.TimeTest.configure("exchange")
	for guest: bool in [true, false]:
		var p := Profile.new()
		var opened := p.open_guest(SPACE, true) if guest else p.open_space(SPACE, Sync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true)
		if not opened:
			t.check(false, "new restart writer")
			return
		var session := p.new_session(t.fixture)
		play(session, 0, 1)
		t.check(p.save(session, session.view_state) == 1, "restart writer saves")
		if guest:
			interrupt_exchange(t, p)
		else:
			t.check(Interrupted.new().migrate(p) == "exchange_unknown" and not Migration.pending(p._root), "stop immediately after exchange")
			var path := p._store.path_for("t01")
			t.check(DirAccess.rename_absolute(path, path + ".held") == OK, "withhold account pair")
	Profile.TimeTest.configure("")
	Profile.CampaignTest.configure("startup-upgrade")
	var campaign := Profile.new()
	var fault := Interrupted.new()
	fault.before = true
	t.check(campaign.open_guest(SPACE, true) and fault.migrate(campaign) == "exchange_unknown"
		and Migration.pending(campaign._root), "stop immediately before campaign exchange")

class RecoveryService extends "res://model/sync_transport.gd":
	var checkpoint := {}
	var login := {}
	var abandons := 0

	func send(_server: String, path: String, _method: int, _raw: String, _session: Dictionary) -> Dictionary:
		var body := {}
		if path == "/v1/auth/login":
			body = login
		elif path.ends_with("/puzzles"):
			body = {"progress_space":SPACE, "items":[], "next_cursor":null}
		elif path.ends_with("/device/checkpoint"):
			body = checkpoint
		else:
			abandons += 1
			return {"status":503}
		return {"status":200, "generation":Sync.EPOCH, "body":body}

static func blocked_recovery(t: SceneTree, client: Node, data: Dictionary, journal: String, prepared: bool) -> void:
	var service := RecoveryService.new()
	service.checkpoint = v3_checkpoint()
	service.login = {"account_id":Sync.ACCOUNT, "device_id":Sync.DEVICE, "username":data.username,
		"token":"a".repeat(43), "expires_at":"2099-01-01T00:00:00Z", "last_request_seq":0, "recovery_code":null}
	var previous: Node = client.transport
	client.transport = service
	# The synthetic login has no device binding outside its scoped journal.
	await client.authenticate("login", data.username, "synthetic-pass", "", true)
	t.check(client.feedback_key == "action.activate_retry" and client.recovery_session.is_empty()
		and client.profile == null, "login offers retry only during uncertain exchange: " + client.feedback_key + "/" + client.time_migration)
	# A stale dialog may still have the same source hash when a marker appears.
	client.recovery_session = data
	await client.inspect_recovery()
	t.check(client.feedback_key == "action.mismatch", "no recovery confirmation for interrupted exchange")
	var marker := journal + ".migration"
	var digest := FileAccess.get_sha256(marker)
	t.check(DirAccess.rename_absolute(marker, marker + ".held") == OK, "simulate earlier unmarked inspection")
	var reader := preload("res://model/account_recovery.gd").new(Sync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, SPACE, true)
	t.check(reader.inspect(v3_checkpoint(), false) and reader.original.is_empty() != prepared, "ordinary recovery can inspect")
	t.check(DirAccess.rename_absolute(marker + ".held", marker) == OK, "marker returns before confirmation")
	t.check(not reader.finish(v3_checkpoint(), {"progress_space":SPACE, "generation":Sync.EPOCH, "items":{}}),
		"standalone recovery rechecks marker under writer lock")
	await client.finish_recovery(reader, data)
	var root := journal.get_base_dir()
	t.check(client.feedback_key == "action.pending" and service.abandons == 0 and not reader.journal.locked
		and not FileAccess.file_exists(root.path_join("recovery-abandon.json"))
		and not FileAccess.file_exists(root.path_join("recovery-receipt.json"))
		and not DirAccess.dir_exists_absolute(root.path_join("recovery"))
		and FileAccess.get_sha256(marker) == digest and FileAccess.get_sha256(journal) == reader.source_hash
		and not FileAccess.file_exists(client.access.session_path(Sync.ACCOUNT)), "confirmation cannot abandon, archive or replace migration")
	client.transport = previous
	service.free()

static func restart_exchange(t: SceneTree) -> void:
	var output := []
	var code := OS.execute(OS.get_executable_path(), ["--headless", "--path", ProjectSettings.globalize_path("res://"),
		"--script", "res://tests/run_tests.gd", "--", "--seed-exchange"], output, true)
	var log := "".join(output)
	if code != 0 or not log.contains("P1_TESTS_OK") or log.contains("ERROR:"):
		t.check(false, "restart writer failed: " + log)
		return
	Profile.TimeTest.configure("exchange")
	var base := Profile.TimeTest.base()
	var guest := base.path_join("guest-spaces/v3").path_join(SPACE)
	var directory := base.path_join("accounts").path_join(Sync.HOST.sha256_text())
	var account := directory.path_join(Sync.ACCOUNT).path_join("spaces/v3").path_join(SPACE)
	var path := Profile.Store.new(guest.path_join("saves")).path_for("t01")
	var journal := guest.path_join("journal.json")
	var digest := FileAccess.get_sha256(journal)
	var app := Fixture.attach(t.root)
	t.check(app.time_migration == "exchange_unknown" and app.guest_problem() == "blocked.journal"
		and app.sessions.is_empty() and not FileAccess.file_exists(path) and FileAccess.get_sha256(journal) == digest,
		"new process blocks incomplete guest before settlement")
	Fixture.dispose(app)
	t.check(DirAccess.rename_absolute(path + ".held", path) == OK, "restore guest after restart")
	app = Fixture.attach(t.root)
	await frames(t)
	t.check(app.time_migration == "migrated" and app.guest_profile._timed and FileAccess.get_sha256(journal) == digest
		and not FileAccess.file_exists(journal + ".migration"), "restart accepts exact guest once")
	var client: Node = app.accounts
	client.set_process(false)
	client.access.server = Sync.HOST
	client.access.directory = directory
	var data := {"server":Sync.HOST, "account_id":Sync.ACCOUNT, "device_id":Sync.DEVICE, "generation":Sync.EPOCH,
		"username":"timetest-restart", "token":"", "expires_at":"2026-01-01T00:00:00Z"}
	path = Profile.Store.new(account.path_join("saves")).path_for("t01")
	journal = account.path_join("journal.json")
	digest = FileAccess.get_sha256(journal)
	t.check(not await client.activate(data, false) and client.time_migration == "exchange_unknown"
		and client.profile == null and app.account_profile == app.guest_profile and not FileAccess.file_exists(path)
		and not FileAccess.file_exists(client.access.session_path(Sync.ACCOUNT)) and FileAccess.get_sha256(journal) == digest,
		"new process refuses incomplete account before selection")
	await blocked_recovery(t, client, data, journal, false)
	t.check(not FileAccess.file_exists(path), "recovery leaves missing Primary untouched")
	t.check(DirAccess.rename_absolute(path + ".held", path) == OK, "restore account after restart")
	# Still a valid checksummed v6 envelope, but not the exchanged bytes.
	var exact := FileAccess.get_file_as_string(journal)
	Sync.write(journal, exact + "\n")
	var reader := Profile.Journal.new(account)
	reader.space = SPACE
	reader.timed = true
	t.check(not reader.read_image().is_empty() and not await client.activate(data, false)
		and client.time_migration == "exchange_unknown" and client.profile == null
		and FileAccess.get_sha256(journal) == reader.digest, "restart rejects a different readable v6 image")
	Sync.write(journal, exact)
	t.check(await client.activate(data, false) and client.time_migration == "migrated" and client.profile._timed
		and FileAccess.get_sha256(journal) == digest and not FileAccess.file_exists(journal + ".migration"),
		"restart accepts exact account once")
	Fixture.dispose(app)
	Profile.TimeTest.configure("")

## The time suite runs with its own empty APPDATA/XDG tree. Exercise the
## regular book routes without a profile switch or the slot-only test store.
static func player_start(t: SceneTree) -> void:
	var override := Profile.Store.test_root_override
	var guest := Profile.new()
	var user_dir := OS.get_user_data_dir().replace("\\", "/")
	if not user_dir.contains("/time-user/") or DirAccess.dir_exists_absolute(Profile.ROOT.get_base_dir()):
		t.check(false, "regular start requires an empty disposable profile")
		return
	Profile.Store.test_root_override = ""
	if Profile.TimeTest.active() or not guest.open_guest(SPACE, true):
		t.check(false, "regular v5 guest seed")
		Profile.Store.test_root_override = override
		return
	var s := guest.new_session(t.fixture)
	play(s, 0, 1)
	t.check(guest.save(s, s.view_state) == 1 and guest.update_recent(s), "regular guest edit")
	var path := guest._store.path_for(guest._store.key_for_definition(t.fixture.id))
	var digest := FileAccess.get_sha256(path)
	var marker := FileAccess.get_sha256(guest._recent.path)
	var journal := guest._journal.digest
	t.check(guest._journal.acquire(), "hold guest lock")
	var app := Fixture.attach(t.root)
	t.check(app.time_migration == "blocked.inventory" and not app.guest_problem().is_empty()
		and FileAccess.get_sha256(guest._journal.path) == journal, "guest refuses locked migration")
	Fixture.dispose(app)
	guest._journal.release()
	var hidden := interrupt_exchange(t, guest)
	var exchanged := FileAccess.get_sha256(guest._journal.path)
	app = Fixture.attach(t.root)
	t.check(app.time_migration == "exchange_unknown" and app.guest_problem() == "blocked.journal" and app.sessions.is_empty()
		and FileAccess.get_sha256(guest._journal.path) == exchanged and not FileAccess.file_exists(hidden),
		"guest refuses settlement of an unconfirmed v6 exchange")
	Fixture.dispose(app)
	t.check(DirAccess.rename_absolute(hidden + ".held", hidden) == OK, "restore exact guest pair")
	app = Fixture.attach(t.root)
	await frames(t)
	t.check(app.time_migration == "migrated" and app.guest_profile._timed and app.guest_profile._root == guest._root
		and FileAccess.get_sha256(path) == digest and FileAccess.get_sha256(guest._recent.path) == marker
		and app.guest_profile.new_session(t.fixture).timing.checkpoint().incomplete, "book migrates guest without changing progress")
	Fixture.dispose(app)
	app = Fixture.attach(t.root)
	await frames(t)
	t.check(app.time_migration.is_empty() and app.guest_profile._timed, "guest v6 restart")
	var client: Node = app.accounts
	client.set_process(false)
	client.access.server = Sync.HOST
	client.access.directory = Profile.ROOT.path_join(Sync.HOST.sha256_text())
	var data := {"server":Sync.HOST, "account_id":Sync.ACCOUNT, "device_id":Sync.DEVICE, "generation":Sync.EPOCH,
		"username":"ordinary", "token":"", "expires_at":"2026-01-01T00:00:00Z"}
	var account := Profile.new()
	t.check(account.open_space(SPACE, Sync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true)
		and account.bind_checkpoint(v3_checkpoint(), Sync.EPOCH), "regular v5 account seed")
	s = account.new_session(t.fixture)
	play(s, 1, 1)
	t.check(account.save(s, s.view_state) == 1, "legacy pending upload")
	var request := account.prepare(1, 0)
	t.check(request.path.begins_with("/v3/") and account._journal.acquire(), "lock prepared v3 request")
	var prior := account._journal.digest
	t.check(not await client.activate(data, false) and client.profile == null and app.account_profile == app.guest_profile
		and not client.problem.is_empty() and FileAccess.get_sha256(account._journal.path) == prior, "failed upgrade keeps guest and account")
	account._journal.release()
	hidden = interrupt_exchange(t, account)
	exchanged = FileAccess.get_sha256(account._journal.path)
	t.check(not await client.activate(data, false) and client.time_migration == "exchange_unknown"
		and client.problem == "blocked.journal" and client.profile == null and app.account_profile == app.guest_profile
		and not FileAccess.file_exists(client.access.session_path(data.account_id))
		and FileAccess.get_sha256(account._journal.path) == exchanged and not FileAccess.file_exists(hidden),
		"account leaves guest selected and v6 files untouched until verification")
	await blocked_recovery(t, client, data, account._journal.path, true)
	t.check(DirAccess.rename_absolute(hidden + ".held", hidden) == OK, "restore exact account pair")
	t.check(await client.activate(data, false) and client.time_migration == "migrated" and client.profile._timed
		and client.profile.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH)
		and client.profile.resume_request() == request and client.space_api() == "/v4/spaces/" + SPACE, "retry keeps exact prepared v3 request on v4 account")
	client.bind(null, {})
	data.account_id = Sync.OTHER
	t.check(await client.activate(data, true) and client.profile._timed and client.time_migration.is_empty()
		and client.profile.status().entries.is_empty(), "fresh account switch starts empty on v6")
	Fixture.dispose(app)
	await restart_exchange(t)
	await isolated_starts(t)
	Profile.Store.test_root_override = override

static func isolated_starts(t: SceneTree) -> void:
	var campaign := Profile.CampaignTest
	var map := preload("res://book/campaign.gd")
	var original := map.source
	map.source = "user://startup-campaign.json"
	var file := FileAccess.open(map.source, FileAccess.WRITE)
	file.store_string(JSON.stringify({"format":map.Data.FORMAT,"chapters":[]}))
	file.close()
	for name: String in ["fresh", "upgrade"]:
		campaign.configure("startup-" + name)
		var root := campaign.base()
		if name == "upgrade":
			var old := root.path_join("guest-spaces/v3").path_join(SPACE)
			var journal := old.path_join("journal.json")
			t.check(Migration.pending(old) and FileAccess.file_exists(journal + ".migration"), "campaign v5 seed")
			var v5_bytes := FileAccess.get_file_as_string(journal)
			Sync.write(journal, v5_bytes + "\n")
			var blocked := Fixture.attach(t.root)
			t.check(blocked.time_migration == "exchange_unknown" and blocked.guest_problem() == "blocked.journal"
				and Migration.pending(old), "campaign refuses a different v5 before retry")
			Fixture.dispose(blocked)
			Sync.write(journal, v5_bytes)
		var app := Fixture.attach(t.root)
		await frames(t)
		t.check(app.guest_profile._timed and app.guest_profile._guest and app.guest_profile._root.begins_with(root + "/")
			and app.accounts.access.server.is_empty() and not app.accounts.can_authenticate("login")
			and app.time_migration == ("migrated" if name == "upgrade" else ""), "campaign guest " + name)
		Fixture.dispose(app)
	campaign.configure("")
	DirAccess.remove_absolute(map.source)
	map.source = original
	var test := Profile.TimeTest
	test.configure("activation", true)
	var legacy := Fixture.attach(t.root)
	await frames(t)
	t.check(not legacy.guest_profile._timed and legacy.accounts.space_api().begins_with("/v3/")
		and legacy.guest_profile._root.begins_with(test.base() + "/"), "isolated legacy book fixture")
	Fixture.dispose(legacy)
	test.configure("activation")
	var migrated := Fixture.attach(t.root)
	await frames(t)
	t.check(migrated.guest_profile._timed and migrated.time_migration == "migrated", "isolated fixture migrates")
	Fixture.dispose(migrated)
	test.configure("", true)
	t.check(test.timed() and not test.active(), "legacy argument alone never downgrades")
	var regular := Fixture.attach(t.root)
	await frames(t)
	t.check(regular.guest_profile._root.begins_with("user://p1/") and regular.guest_profile._timed
		and regular.time_migration.is_empty(), "ordinary guest stays distinct after test switches")
	Fixture.dispose(regular)

static func frames(t: SceneTree, count: int = 4) -> void:
	for _i: int in count: await t.process_frame

static func drain(t: SceneTree, adapter: RefCounted, start: int = 0) -> void:
	var index := start
	while index < adapter.deliveries.size():
		Help.reply(adapter.deliveries[index], true)
		index += 1
		await frames(t)

## An open sheet with one edit whose publication waits for confirmation.
static func edited_app(t: SceneTree, area: String, adapter: RefCounted, clock: Clock) -> Control:
	var p := profile(area)
	t.check(J.open(p, true, true, adapter), area + ": deferred v6 guest")
	var app: Control = Fixture.attach(t.root)
	await frames(t)
	app.time_clock = clock
	app.rebind_profile(p)
	await frames(t)
	app.open_puzzle()
	await frames(t)
	# A real cell input starts the clock through the page; the same action here.
	app.session.timing.set_playable(true)
	app.session.timing.activity(Timing.Action.CELL)
	play(app.session, 0, 1)
	app._on_commit()
	await frames(t)
	if app.time_writer != null and adapter.deliveries.is_empty(): app.time_writer.save()
	await frames(t)
	t.check(app.time_writer != null and adapter.deliveries.size() == 1 and app.pending_edits.has(str(app.session.definition.id)),
		area + ": edit published, confirmation open")
	return app

## A switch forced past safe_switch keeps the old edit's marker update and
## applies it only after the old writer's confirmation.
static func forced_marker(t: SceneTree) -> void:
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var app: Control = await edited_app(t, "bs-marker", adapter, clock)
	var old: Profile = app.account_profile
	var id := str(app.session.definition.id)
	t.check(old.recent_record().get("id", "") != id, "BS-O3 marker waits")
	var other := profile("bs-marker-new")
	t.check(J.open(other, true, true), "BS-O3 second guest")
	app.rebind_profile(other)
	await frames(t)
	t.check(app.time_retiring.size() == 1 and app.time_retiring[0].marker and not app.pending_edits.has(id),
		"BS-O3 forced switch carries the marker update")
	await drain(t, adapter)
	var reader := profile("bs-marker")
	t.check(app.time_retiring.is_empty() and J.open(reader, true, false) and reader.recent_record().get("id", "") == id,
		"BS-O3 old marker follows the confirmation")
	t.check(other.recent_record().get("id", "") != id, "BS-O3 new profile marker untouched")
	Fixture.dispose(app)

## An outgoing writer whose ticket failed keeps it. Reopening its root
## retries once and is refused visibly until the ticket is confirmed.
static func failed_retire(t: SceneTree) -> void:
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var app: Control = await edited_app(t, "bs-failed", adapter, clock)
	var old: Profile = app.account_profile
	var id := str(app.session.definition.id)
	var other := profile("bs-failed-new")
	t.check(J.open(other, true, true), "BS-O3 failed second guest")
	app.rebind_profile(other)
	await frames(t)
	Help.reply(adapter.deliveries[0], false)
	await frames(t, 6)
	t.check(app.time_retiring.size() == 1 and app.time_retiring[0].writer.status() == Status.FAILED
		and adapter.deliveries.size() == 1, "BS-O3 failed ticket kept, no retry loop")
	t.check(app.time_reopen_blocked(old._root) and adapter.deliveries.size() == 2, "BS-O3 reopen refused, one retry")
	t.check(not app.time_reopen_blocked(other._root), "BS-O3 another root opens")
	await drain(t, adapter, 1)
	t.check(not app.time_reopen_blocked(old._root) and app.time_retiring.is_empty(), "BS-O3 reopen after the confirmed retry")
	var reader := profile("bs-failed")
	var s := reader.new_session(Profile.Definition.load_fixture(reader._store.key_for_definition(id)), {}, clock) \
		if J.open(reader, true, false) else null
	t.check(s != null and s.player.cells[0] == 1 and reader.recent_record().get("id", "") == id, "BS-O3 edit and marker kept")
	Fixture.dispose(app)

## The page offers and runs both Backup repairs: the renewal beside a valid
## Primary (ZH-B5) and the card reset that keeps the Backup board (ZH-B6).
static func card_repairs(t: SceneTree) -> void:
	for kind: String in ["backup-missing", "timeless-missing", "archives"]:
		var area := "card-" + kind
		var clock := Clock.new()
		damaged(t, kind, area, clock)
		var p := profile(area)
		t.check(J.open(p, true, false), area + ": opens")
		var app: Control = Fixture.attach(t.root)
		await frames(t)
		app.time_clock = clock
		app.rebind_profile(p)
		await frames(t)
		var id := str(t.fixture.id)
		var index: int = app.session_indices[id]
		if kind == "backup-missing":
			t.check(app.slot_status[index] == "backup_invalid", area + ": renewal offered")
			app._ask_repair_id(id)
			app._repair_selected()
		else:
			t.check(app.slot_status[index] == "error", area + ": card reset offered")
			app.reset_id = id
			app._reset_selected()
			t.check(not p.time_notice(id).is_empty() and app.album.errors.get(id) == p.time_notice(id), area + ": notice shown")
		await frames(t)
		t.check(app.slot_status[index] == "loaded", area + ": usable")
		app.select_puzzle(index)
		await frames(t)
		app.session.timing.set_playable(true)
		app.session.timing.activity(Timing.Action.CELL)
		play(app.session, 2, 1)
		app._on_commit()
		app._save_current()
		await frames(t)
		t.check(app.session.definition.id == id and app.slot_errors[index].is_empty(), area + ": saves without an error")
		Fixture.dispose(app)
		var again := profile(area)
		var s := again.new_session(t.fixture, {}, clock) if J.open(again, true, false) else null
		t.check(s != null and s.player.cells.slice(0, 3) == [1, -1 if kind == "timeless-missing" else 1, 1], area + ": edit kept after reopen")

## The web path of the test-mode upgrade: a v5 guest of this mode migrates
## before the v6 open; v6 confirms only after the (deferred) storage callback;
## a reload shows exactly the confirmed state; a second start migrates nothing.
static func web_upgrade(t: SceneTree) -> void:
	var TimeTest := Profile.TimeTest
	TimeTest.configure("hardening-web", true)
	var v5 := Profile.new()
	t.check(TimeTest.legacy() and v5.open_guest(SPACE, true, null, false), "web: v5 guest of the test mode")
	var s := v5.new_session(t.fixture)
	play(s, 0, 1)
	play(s, 5, 1)
	t.check(v5.save(s, s.view_state) == 1 and v5.update_recent(s), "web: v5 progress and marker")
	var root := v5._root
	var marker := FileAccess.get_file_as_bytes(v5._recent.path)
	TimeTest.configure("hardening-web")
	var status := Migration.upgrade(Profile.new(), root, func(old: Profile, _adapter: RefCounted) -> bool:
		return old.open_guest(SPACE, false, Migration.Loaded.new(), false))
	t.check(status == "migrated", "web: upgrade " + status)
	var adapter := Sync.Deferred.new()
	var v6 := Profile.new()
	t.check(v6.open_guest(SPACE, false, adapter, true) and not v6.flush_confirmed() and not adapter.deliveries.is_empty()
		and v6.time_sweep_report().is_empty() and v6.new_session(t.fixture) == null, "web: nothing confirmed before the callback")
	for delivery: Array in adapter.deliveries.duplicate(): Help.reply(delivery, true)
	t.check(v6.flush_confirmed() and v6.time_sweep_report().has("removed"), "web: confirmed after the callback, then swept")
	var clock := Clock.new()
	var reload := Profile.new()
	var r := reload.new_session(t.fixture, {}, clock) if reload.open_guest(SPACE, false, null, true) else null
	t.check(r != null and r.player.cells[0] == 1 and r.player.cells[5] == 1 and r.timing.checkpoint().incomplete
		and FileAccess.get_file_as_bytes(reload._recent.path) == marker, "web: reload shows the confirmed state")
	t.check(Migration.upgrade(Profile.new(), root, func(old: Profile, _adapter: RefCounted) -> bool:
		return old.open_guest(SPACE, false, null, false)) == "", "web: a second start migrates nothing")
	TimeTest.configure("")
