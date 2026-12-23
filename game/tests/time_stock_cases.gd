extends RefCounted
## ZEIT-BESTAND-B: real v5 stocks on journal v6 - raster changes, removed
## puzzles, damaged and leftover files. Synthetic registry rows and rasters
## only, isolated roots, an injected clock and no network.
const Hard = preload("res://tests/time_hardening_cases.gd")
const Legacy = Hard.Legacy
const J = Hard.J
const Profile = Hard.Profile
const Session = Hard.Session
const Protocol = Hard.Protocol
const Sync = Hard.Sync
const Clock = Hard.Clock
const Timing = Hard.Timing
const Migration = Hard.Migration
const TimeSync = Hard.TimeSync
const Help = Hard.Help
const Registry = preload("res://model/content_registry.gd")
const Definition = preload("res://model/definition.gd")
const SPACE := Hard.SPACE
const MINUTE := Hard.MINUTE
const X := "pz-stock-x"
const Y := "pz-stock-y"
const KEYS := {X: "stock_x", Y: "stock_y"}

## Test hook before the first step of the open: Profile creates its store there.
class Stopped extends Legacy.Local:
	var hook := ""
	func _open_locked(generation: String, initialize: bool) -> bool:
		_store.fail_step = hook
		return super._open_locked(generation, initialize)

static func at(area: String, hook: String = "") -> Stopped:
	var p := Stopped.new()
	p.area = "migration-test-stock-" + area
	p.hook = hook
	return p

## Diagonal raster whose size follows the revision.
static func raster(id: String, revision: int) -> void:
	var size := 3 + revision
	var solution := []
	var lines := []
	for y: int in size:
		var row := []
		row.resize(size)
		row.fill(0)
		row[y] = 1
		solution.append(row)
		lines.append([{"length": 1, "color": 1}])
	Sync.write("res://data/fixtures/%s.json" % KEYS[id], JSON.stringify({"schema": 2, "id": id, "revision": revision,
		"width": size, "height": size, "palette": [{"id": 1, "color": "#224466", "symbol": "A"}], "solution": solution,
		"rows": lines, "columns": lines, "reveal": {"version": 1, "definition_id": id, "name": id, "image": "res://art/fixtures/t01.svg"}}))

static func catalog(original: Dictionary, ids: Array) -> void:
	var data := original.duplicate(true)
	var row := {}
	for entry: Dictionary in data.entries:
		if entry.id == "T-01": row = entry
	for id: String in ids:
		data.entries.append(row.merged({"id": id, "key": KEYS[id], "save_slot": KEYS[id], "definition": "data/fixtures/%s.json" % KEYS[id]}, true))
	Registry.cached = data

static func sheet(id: String) -> Dictionary:
	return Definition.load_fixture(KEYS[id])

static func run(t: SceneTree) -> void:
	var original: Dictionary = Registry.cached
	for id: String in KEYS: raster(id, 1)
	catalog(original, [X, Y])
	t.check(Definition.validate(sheet(X)).is_empty() and Registry.keys().has(KEYS[Y]), "stock: synthetic sheets")
	for guest: bool in [true, false]:
		for kind: String in ["current", "changed", "changed-twice", "reset", "reset-saved", "changed-one-side", "removed", "backup", "primary",
				"both", "temporary", "changed-temporary", "marker", "identical", "attempt", "untracked", "digest", "foreign", "ledger", "ledger-closed"]:
			stock(t, original, guest, kind)
		successive(t, guest)
		for removed: bool in [true, false]: returning(t, original, guest, removed)
		reset_faults(t, guest, "settle:")
		reset_faults(t, guest, "settle+")
		tidy_faults(t, guest)
		migration_faults(t, guest)
		interrupted_save(t, original, guest)
		damaged_after_change(t, guest)
	untouched_newer(t)
	pending_account(t)
	backup_bound(t)
	device_recovery(t)
	web(t, original)
	Registry.cached = original
	for id: String in KEYS: DirAccess.remove_absolute("res://data/fixtures/%s.json" % KEYS[id])

static func start(t: SceneTree, s: Session, clock: Clock) -> void:
	if s.timing == null or s.timing.checkpoint().is_empty(): s.bind_time(s._time_profile, Timing.Origin.FRESH, clock)
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)

static func opened(p: Profile, guest: bool, create: bool = false, timed: bool = true, adapter: RefCounted = null) -> bool:
	return J.open(p, guest, create, adapter, timed)

## Slot files, journal references and archives of one sheet.
static func files_of(p: Profile, id: String) -> Dictionary:
	var found := {}
	for name: String in DirAccess.get_files_at(p._store.root):
		if name.begins_with(KEYS[id] + "."): found[name] = FileAccess.get_file_as_bytes(p._store.root.path_join(name))
	return found

static func kept(p: Profile, bytes: PackedByteArray) -> bool:
	var name := Profile.Timed._digest(bytes)
	for suffix: String in [".json", ".bak", ".tmp", ".journal"]:
		var path := p._root.path_join("recovery").path_join(name + suffix)
		if FileAccess.file_exists(path) and FileAccess.get_file_as_bytes(path) == bytes: return true
	return false

## Put every file of one profile back. A prepared request names its own root,
## so a copy under another name would not be the same profile.
static func restore(root: String, files: Dictionary) -> void:
	for name: String in DirAccess.get_files_at(root):
		if not files.has(name): DirAccess.remove_absolute(root.path_join(name))
	for name: String in DirAccess.get_directories_at(root):
		if not files.has(name):
			restore(root.path_join(name), {})
			DirAccess.remove_absolute(root.path_join(name))
	DirAccess.make_dir_recursive_absolute(root)
	for name: String in files:
		if files[name] is Dictionary: restore(root.path_join(name), files[name])
		else: Hard.write(root.path_join(name), files[name])

static func root_of(area: String) -> String:
	return "user://migration-test-stock-" + area

## A v5 profile: Y saved once; X solved with one help, then a second attempt
## with two different saves. Accounts have a held request for the first save.
static func v5(t: SceneTree, area: String, guest: bool) -> Stopped:
	var p := at(area)
	t.check(opened(p, guest, true, false) and (guest or p.bind_checkpoint(Hard.v3_checkpoint(), Sync.EPOCH)), area + ": v5 profile")
	var s := p.new_session(sheet(X))
	s.help_uses = {Session.new_uuid(): "check"}
	s.help_count = 1
	J.Archive.solve(s)
	t.check(p.save(s, s.view_state) == 1, area + ": v5 completion")
	if not guest: t.check(not p.prepare(1, 0).is_empty(), area + ": v5 request")
	t.check(p.new_attempt(s) == 2, area + ": v5 second attempt")
	for index: int in 2:
		Hard.play(s, index, 0)
		t.check(p.save(s, s.view_state) == 3 + index, area + ": v5 save")
	var other := p.new_session(sheet(Y))
	Hard.play(other, 2, 1)
	t.check(p.save(other, other.view_state) == 5 and p.update_recent(s), area + ": v5 neighbour")
	return p

static func damage(t: SceneTree, original: Dictionary, p: Stopped, guest: bool, kind: String) -> void:
	var primary := p._store.path_for(KEYS[X])
	var backup := p._store.path_for(KEYS[X], ".bak")
	var temporary := p._store.path_for(KEYS[X], ".tmp")
	var bytes := FileAccess.get_file_as_bytes(primary)
	match kind:
		"changed": raster(X, 2)
		"changed-twice": raster(X, 3)
		"changed-one-side":
			DirAccess.remove_absolute(primary)
			raster(X, 2)
		"reset", "reset-saved", "marker":
			raster(X, 2)
			var v := at(p.area.trim_prefix("migration-test-stock-"), "revision_after.json" if kind == "marker" else "")
			t.check(opened(v, guest, false, false), kind + ": v5 reopens")
			var loaded := v.load_slot(sheet(X))
			t.check(loaded.get("revision_reset", false) == (kind != "marker"), kind + ": v5 reset")
			if kind == "reset-saved":
				var s := v.new_session(sheet(X))
				Hard.play(s, 0, 0)
				t.check(v.save(s, s.view_state) > 0, "reset-saved: v5 saves")
		"removed": catalog(original, [Y])
		"backup": Sync.write(backup, "broken")
		"primary": Sync.write(primary, "broken")
		"both":
			Sync.write(primary, "broken")
			Sync.write(backup, "worse")
		"temporary":
			Sync.write(temporary, "partial")
			Sync.write(p._journal.path + ".tmp", "partial journal")
		"changed-temporary":
			Hard.write(temporary, bytes)
			raster(X, 2)
		"identical": Hard.write(backup, bytes)
		"attempt":
			var foreign: Dictionary = JSON.parse_string(bytes.get_string_from_utf8())
			foreign.attempt.id = Session.new_uuid()
			Sync.write(backup, JSON.stringify(foreign, "", true, true) + "\n")
		"untracked", "digest", "ledger", "ledger-closed":
			var v := at(p.area.trim_prefix("migration-test-stock-"))
			t.check(opened(v, guest, false, false), kind + ": v5 reopens")
			var state := v.status()
			# The service can know more help, or a completion of another device.
			var attempt := str(JSON.parse_string(bytes.get_string_from_utf8()).attempt.id)
			var known: Dictionary = state.highs[X].typed[attempt]
			match kind:
				"digest": state.slots[X].digest = "x".sha256_text()
				"untracked": state.slots.erase(X)
				"ledger": known.merge({"uses": {Session.new_uuid(): "check"}, "help_count": 1}, true)
				"ledger-closed":
					known.completion_uses = {}
					state.highs[X].completions[attempt] = 3
			t.check(v._begin() and v._publish(state), kind + ": v5 image")
			v._journal.release()
		"foreign":
			Sync.write(p._store.root.path_join("notes.txt"), "mine")
			DirAccess.make_dir_absolute(p._store.root.path_join("folder"))

## The state that v5 itself shows for the same files. They are put back.
static func oracle(area: String, guest: bool) -> Dictionary:
	var files := Legacy.inventory(root_of(area))
	var found := shown(area, guest)
	restore(root_of(area), files)
	return found

static func shown(area: String, guest: bool) -> Dictionary:
	var p := at(area)
	if not opened(p, guest, false, false): return {"status": "closed"}
	if sheet(X).is_empty(): return {"status": "removed"}
	var loaded := p.load_slot(sheet(X))
	var s := p.new_session(sheet(X), loaded)
	return {"status": loaded.status, "reset": loaded.get("revision_reset", false), "session": s, "highs": p.status().highs}

static func act(p: Profile, id: String, clock: Clock) -> bool:
	match p.load_slot(sheet(id), clock).status:
		"recovered": return p.repair_from_backup(sheet(id)) > 0
		"backup_invalid": return p.discard_invalid_backup(sheet(id))
		"loaded", "fresh": return true
	return p.restart_error_slot(id) != null

## Play one cell and one minute, save, reopen: the attempt goes on.
static func usable(t: SceneTree, area: String, guest: bool, id: String, label: String) -> void:
	var clock := Clock.new()
	var p := at(area)
	var s := p.new_session(sheet(id), {}, clock) if opened(p, guest) else null
	if s == null:
		t.check(false, label + ": sheet opens")
		return
	start(t, s, clock)
	var before := int(s.timing.checkpoint().active_ms) if not s._time_solved() else 0
	var index := s.player.cells.size() - 2
	s.player.commit([{"index": index, "before": s.player.cells[index], "after": 0 if s.player.cells[index] != 0 else -1}])
	var cell: int = s.player.cells[index]
	clock.ticks += MINUTE
	var records := s._records.duplicate(true)
	var saved := p.save(s, s.view_state)
	t.check(saved > 0, label + ": saves " + p.last_error())
	p = at(area)
	var again := p.new_session(sheet(id), {}, clock) if opened(p, guest) else null
	t.check(again != null and again.attempt_id == s.attempt_id and again.player.cells[index] == cell
		and (s._time_solved() or int(again.timing.checkpoint().active_ms) == before + MINUTE) and again._records == records, label + ": reopens with progress and time")
	if again == null: return
	start(t, again, clock)
	t.check(p.new_attempt(again) > 0, label + ": new attempt")

static func stock(t: SceneTree, original: Dictionary, guest: bool, kind: String) -> void:
	var area := "%s-%s" % [kind, guest]
	var p := v5(t, area, guest)
	damage(t, original, p, guest, kind)
	var expected := oracle(area, guest)
	t.check(expected.status != "closed", area + ": v5 opens it")
	var slots := Legacy.inventory(p._store.root)
	var neighbour := files_of(p, Y)
	p = at(area)
	t.check(opened(p, guest, false, false), area + ": v5 source")
	var before := p.status()
	var result := Migration.new().migrate(p)
	t.check(result == "migrated", area + ": " + result)
	if result != "migrated":
		raster(X, 1)
		catalog(original, [X, Y])
		return
	t.check(Legacy.inventory(p._store.root) == slots, area + ": migration touches no slot file")
	if kind == "temporary": t.check(kept(p, "partial journal".to_utf8_buffer()) and not FileAccess.file_exists(p._journal.path + ".tmp"), area + ": journal temp kept as copy")
	p = at(area)
	var clock := Clock.new()
	t.check(opened(p, guest), area + ": v6 opens")
	var after := p.status()
	for field: String in ["entries", "request", "receipt", "sequence", "abandon", "archive"]:
		t.check(JSON.stringify(after[field]) == JSON.stringify(Profile.Journal.normalize_integers({"v": before[field]}.duplicate(true)).v), area + ": carried " + field)
	t.check(files_of(p, Y) == neighbour, area + ": neighbour files")
	if kind == "removed":
		t.check(files_of(p, X).size() == 2 and Legacy.inventory(p._store.root) == slots and after.slots.has(X), area + ": removed sheet untouched")
	else:
		var loaded := p.load_slot(sheet(X), clock)
		var reset: bool = kind.begins_with("changed") or kind == "marker"
		t.check(loaded.status == expected.status and loaded.get("revision_reset", false) == reset, "%s: card %s, v5 %s" % [area, loaded.status, expected.status])
		var s := p.new_session(sheet(X), loaded, clock)
		t.check((s == null) == (expected.session == null), area + ": same session as v5")
		if s != null and expected.session != null:
			var e: Session = expected.session
			t.check(s.best_stars == e.best_stars and s.best_stars > 0 and s.help_count == e.help_count and s.player.cells == e.player.cells, area + ": best, help and board as v5")
			t.check(s._records.is_empty() and (kind == "reset" or s.timing != null), area + ": no invented completion")
			if reset: t.check(s.timing.checkpoint().active_ms == 0 and not s.timing.checkpoint().incomplete, area + ": measurable clock")
		t.check(JSON.stringify(after.highs.get(X, {}).get("typed", {}).keys()).length() >= JSON.stringify(expected.highs.get(X, {}).get("typed", {}).keys()).length()
			or kind == "changed-one-side", area + ": ledger")
		if reset:
			for name: String in slots:
				if name.begins_with(KEYS[X] + ".") and not name.contains("revision-reset"): t.check(kept(p, slots[name]), area + ": old bytes kept " + name)
			t.check(p.recent_record().get("id", "") != X, area + ": old marker cleared")
		if kind == "temporary": t.check(kept(p, "partial".to_utf8_buffer()) and not FileAccess.file_exists(p._store.path_for(KEYS[X], ".tmp")), area + ": temp kept as copy")
		var repaired := 0
		while repaired < 3 and p.load_slot(sheet(X), clock).status not in ["loaded", "fresh"]:
			t.check(act(p, X, clock), area + ": card action " + p.last_error())
			repaired += 1
		usable(t, area, guest, X, area)
	usable(t, area, guest, Y, area + " neighbour")
	raster(X, 1)
	catalog(original, [X, Y])

## A v6 sheet with one measured completion and an open second attempt.
static func played(t: SceneTree, area: String, guest: bool, clock: Clock) -> Stopped:
	var p := at(area)
	t.check(opened(p, guest, true) and (guest or p.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH)), area + ": v6 profile")
	cycle(t, p, clock, area)
	var other := p.new_session(sheet(Y), {}, clock)
	start(t, other, clock)
	Hard.play(other, 2, 1)
	t.check(p.save(other, other.view_state) > 0, area + ": neighbour")
	return p

## One completion on the current raster, then two saves of an open attempt.
static func cycle(t: SceneTree, p: Profile, clock: Clock, area: String) -> void:
	var s := p.new_session(sheet(X), {}, clock)
	if s == null:
		t.check(false, area + ": playable")
		return
	start(t, s, clock)
	clock.ticks += MINUTE
	J.Archive.solve(s)
	t.check(p.save(s, s.view_state) > 0 and p.new_attempt(s) > 0, area + ": completion")
	for index: int in 2:
		start(t, s, clock)
		Hard.play(s, index + 1, 0)
		clock.ticks += MINUTE
		t.check(p.save(s, s.view_state) > 0, area + ": open attempt")
	t.check(p.update_recent(s), area + ": marker")

static func revisions(s: Session) -> Array:
	var found := []
	for record: Dictionary in s._records.values(): found.append(int(record.binding.revision))
	found.sort()
	return found

## Two raster changes with completions on each. Every result stays readable
## after sweeps, further saves, another attempt and each repair.
static func successive(t: SceneTree, guest: bool) -> void:
	var area := "successive-%s" % guest
	var clock := Clock.new()
	var p := played(t, area, guest, clock)
	var known := {}
	for revision: int in [2, 3]:
		known.merge(p.new_session(sheet(X), {}, clock)._records)
		var neighbour := files_of(p, Y)
		var queue: Dictionary = p.status().entries
		raster(X, revision)
		p = at(area)
		t.check(opened(p, guest) and p.time_sweep_report().has("removed"), "%s-%d: opens and sweeps" % [area, revision])
		var loaded := p.load_slot(sheet(X), clock)
		var s := p.new_session(sheet(X), loaded, clock)
		t.check(loaded.status == "fresh" and loaded.get("revision_reset", false) and s != null and s._records == known
			and s.best_stars == 3 and s.player.cells.count(-1) == s.player.cells.size(), "%s-%d: starts anew with every completion" % [area, revision])
		t.check(files_of(p, Y) == neighbour and p.status().entries == queue, "%s-%d: neighbour and queue" % [area, revision])
		t.check(not p.load_slot(sheet(X), clock).get("revision_reset", false), "%s-%d: one notice" % [area, revision])
		cycle(t, p, clock, area)
	known.merge(p.new_session(sheet(X), {}, clock)._records)
	for step: String in ["reopen", "archive", "primary", "both"]:
		match step:
			"archive": DirAccess.remove_absolute(Profile.Timed.new(p._root, p)._path(p.status().slots[X].primary))
			"primary": Sync.write(p._store.path_for(KEYS[X]), "broken")
			"both":
				Sync.write(p._store.path_for(KEYS[X]), "x")
				Sync.write(p._store.path_for(KEYS[X], ".bak"), "y")
		p = at(area)
		t.check(opened(p, guest) and act(p, X, clock), area + ": " + step)
		var s := p.new_session(sheet(X), {}, clock)
		t.check(s != null and s._records == known and revisions(s) == [1, 2, 3], area + ": all completions after " + step)
		if s == null: return
		for index: int in 2:
			start(t, s, clock)
			var cell := s.player.cells.size() - 2
			s.player.commit([{"index": cell, "before": s.player.cells[cell], "after": 0 if s.player.cells[cell] != 0 else -1}])
			clock.ticks += MINUTE
			t.check(p.save(s, s.view_state) > 0, area + ": saves after " + step)

## A puzzle leaves the registry of a v6 profile and returns, on the same or
## on a changed raster.
static func returning(t: SceneTree, original: Dictionary, guest: bool, same: bool) -> void:
	var area := "returning-%s-%s" % [guest, same]
	var clock := Clock.new()
	var p := played(t, area, guest, clock)
	var before := p.new_session(sheet(X), {}, clock)
	var files := files_of(p, X)
	var slot: Dictionary = p.status().slots[X]
	var archives := DirAccess.get_files_at(p._root.path_join("time-archives")).size()
	catalog(original, [Y])
	for _again: int in 2:
		p = at(area)
		t.check(opened(p, guest) and files_of(p, X) == files and p.status().slots[X] == slot
			and DirAccess.get_files_at(p._root.path_join("time-archives")).size() == archives, area + ": untouched while removed")
	usable(t, area, guest, Y, area + " neighbour")
	if not same: raster(X, 2)
	catalog(original, [X, Y])
	p = at(area)
	var s := p.new_session(sheet(X), {}, clock) if opened(p, guest) else null
	t.check(s != null and s._records == before._records and (not same or (s.attempt_id == before.attempt_id and s.player.cells == before.player.cells
		and s.timing.checkpoint() == before.timing.checkpoint())), area + ": usable again")
	usable(t, area, guest, X, area)
	raster(X, 1)

static func settled(t: SceneTree, source: String, area: String, guest: bool, records: Dictionary, old: Dictionary, neighbour: Dictionary) -> void:
	var clock := Clock.new()
	var p := at(source)
	var s := p.new_session(sheet(X), {}, clock) if opened(p, guest) else null
	t.check(s != null and s._records == records and s.best_stars == 3 and s.player.cells.count(-1) == s.player.cells.size()
		and s.timing.checkpoint().active_ms == 0 and not s.timing.checkpoint().incomplete, area + ": same result")
	t.check(files_of(p, X).keys() == [KEYS[X] + ".json"] and files_of(p, Y) == neighbour, area + ": files")
	for name: String in old: t.check(kept(p, old[name]), area + ": copy of " + name)
	t.check(p.recent_record().get("id", "") != X, area + ": marker")

## Stop before each write, removal and rename of the reset; once the step
## alone fails, once everything after it (the process ends).
static func reset_faults(t: SceneTree, guest: bool, hook: String) -> void:
	var source := "faults-%s-%s" % [guest, hook.right(1).uri_encode().trim_prefix("%").to_lower()]
	var clock := Clock.new()
	var p := played(t, source, guest, clock)
	var records := p.new_session(sheet(X), {}, clock)._records
	Sync.write(p._store.path_for(KEYS[X], ".tmp"), "partial")
	var old := files_of(p, X)
	var neighbour := files_of(p, Y)
	raster(X, 2)
	var step := 0
	var stopped := true
	var files := Legacy.inventory(root_of(source))
	while stopped and step < 40:
		step += 1
		restore(root_of(source), files)
		var q := at(source, hook + str(step))
		opened(q, guest)
		stopped = not q._raster_resets.has(X)
		# A second stop at the same place changes nothing either.
		if stopped: opened(at(source, hook + str(step)), guest)
		settled(t, source, "%s-%d" % [source, step], guest, records, old, neighbour)
	t.check(not stopped and step > 8, "%s: all %d steps" % [source, step - 1])
	raster(X, 1)

## The leftover temp file of an unchanged sheet: copy, remove, or stop there.
static func tidy_faults(t: SceneTree, guest: bool) -> void:
	var area := "tidy-%s" % guest
	var clock := Clock.new()
	var p := played(t, area, guest, clock)
	Sync.write(p._store.path_for(KEYS[X], ".tmp"), "partial")
	var files := Legacy.inventory(root_of(area))
	for step: int in range(1, 4):
		restore(root_of(area), files)
		p = at(area, "settle:%d" % step)
		t.check(opened(p, guest) and p.load_slot(sheet(X), clock).status == "loaded", "%s-%d: stays usable" % [area, step])
		var s := p.new_session(sheet(X), {}, clock)
		start(t, s, clock)
		s.view_state.zoom = 36
		clock.ticks += MINUTE
		p._store.fail_step = ""
		# Without its copy the file stays, and a save never runs into it.
		var saved := p.save(s, s.view_state) > 0
		t.check(saved == (step == 3) and (saved or not p.last_error().is_empty()), "%s-%d: save %s" % [area, step, p.last_error()])
		p = at(area)
		t.check(opened(p, guest) and p.load_slot(sheet(X), clock).status == "loaded" and kept(p, "partial".to_utf8_buffer())
			and not FileAccess.file_exists(p._store.path_for(KEYS[X], ".tmp")), "%s-%d: gone after its copy" % [area, step])

static func migration_faults(t: SceneTree, guest: bool) -> void:
	var source := "migration-%s" % guest
	var p := v5(t, source, guest)
	Sync.write(p._journal.path + ".tmp", "partial journal")
	raster(X, 2)
	var journal := FileAccess.get_file_as_bytes(p._journal.path)
	var slots := Legacy.inventory(p._store.root)
	var step := 0
	var result := ""
	var files := Legacy.inventory(root_of(source))
	while result != "migrated" and step < 20:
		step += 1
		var area := "%s-%d" % [source, step]
		restore(root_of(source), files)
		var q := at(source)
		t.check(opened(q, guest, false, false), area + ": v5")
		q._store.fail_step = "migrate:%d" % step
		result = Migration.new().migrate(q)
		t.check(Legacy.inventory(q._store.root) == slots, area + ": slot files")
		if result != "migrated":
			t.check(FileAccess.get_file_as_bytes(q._journal.path) == journal, area + ": still v5 after " + result)
			q = at(source)
			t.check(opened(q, guest, false, false) and Migration.new().migrate(q) == "migrated", area + ": retry")
		q = at(source)
		var loaded := q.load_slot(sheet(X)) if opened(q, guest) else {}
		t.check(loaded.get("revision_reset", false) and q.status().slots.size() == 2, area + ": same result")
	t.check(result == "migrated" and step > 3, "%s: all %d steps" % [source, step - 1])
	raster(X, 1)

## A save stops anywhere, then the raster changes or the puzzle goes.
static func interrupted_save(t: SceneTree, original: Dictionary, guest: bool) -> void:
	for stop: String in ["after_temp", "after_rotation", "intent", "finish"]:
		for change: String in ["raster", "removed"]:
			var area := "save-%s-%s-%s" % [guest, stop, change]
			var clock := Clock.new()
			var p := played(t, area, guest, clock)
			var s := p.new_session(sheet(X), {}, clock)
			var before: Dictionary = p.status()
			start(t, s, clock)
			clock.ticks += MINUTE
			J.Archive.solve(s)
			var image := interrupt(p, s, stop)
			t.check(not image.is_empty() and image.intent.id == X, area + ": interrupted")
			var solved: Dictionary = s._records.duplicate(true)
			if change == "raster": raster(X, 2)
			else: catalog(original, [Y])
			p = at(area, "time_quota")
			t.check(not opened(p, guest) and Profile.Journal.normalize_integers(p._journal.read_image()).intent == image.intent, area + ": a full disk keeps the save")
			p = at(area)
			t.check(opened(p, guest) and p.status().intent.is_empty()
				and FileAccess.get_sha256(p._root.path_join("recovery").path_join(image.intent.primary_sha256 + ".json")) == image.intent.primary_sha256, area + ": opens")
			usable(t, area, guest, Y, area + " neighbour")
			if change == "removed":
				catalog(original, [X, Y])
				p = at(area)
				t.check(opened(p, guest) and act(p, X, clock), area + ": returns " + p.last_error())
				s = p.new_session(sheet(X), {}, clock)
				t.check(s != null and s._records.size() >= 1, area + ": completion of the last confirmed save")
				usable(t, area, guest, X, area)
			else:
				p = at(area)
				t.check(opened(p, guest), area + ": reopens")
				s = p.new_session(sheet(X), {}, clock)
				t.check(s != null and s._records == solved and s._records.size() == 2, area + ": prepared completion counts")
				if s == null: continue
				if not guest:
					var entries: Dictionary = p.status().entries
					t.check(entries.size() > before.entries.size() or entries.values().any(func(e: Dictionary) -> bool:
						return e.id == X and e.value.completed and int(e.value.definition_revision) == 1), area + ": queued once")
				usable(t, area, guest, X, area)
			raster(X, 1)

static func interrupt(p: Stopped, s: Session, stop: String) -> Dictionary:
	var real := p._journal
	if stop in ["intent", "finish"]:
		var journal := StopJournal.new(p._root)
		journal.space = real.space
		journal.timed = true
		journal.digest = real.digest
		journal.after_intent = stop == "intent"
		p._journal = journal
	else: p._store.fail_step = stop
	if stop == "after_temp":
		# A process end at this point: the writer no longer cancels.
		var journal := StopJournal.new(p._root)
		journal.space = real.space
		journal.timed = true
		journal.digest = real.digest
		p._journal = journal
	p.save(s, s.view_state)
	p._journal.release()
	return Profile.Journal.normalize_integers(real.read_image())

## Writes one intent image; "intent" also fails the file exchange behind it.
class StopJournal extends "res://model/sync_journal.gd":
	var after_intent := false
	func publish(state: Dictionary) -> bool:
		if state.intent.is_empty(): return false
		var ok := super.publish(state)
		return ok and not after_intent

## Damaged files of an earlier raster stay a card, with the v5 actions.
static func damaged_after_change(t: SceneTree, guest: bool) -> void:
	for kind: String in ["backup", "primary", "both"]:
		var area := "late-%s-%s" % [kind, guest]
		var clock := Clock.new()
		var p := played(t, area, guest, clock)
		var records := p.new_session(sheet(X), {}, clock)._records
		if kind != "primary": Sync.write(p._store.path_for(KEYS[X], ".bak"), "broken")
		if kind != "backup": Sync.write(p._store.path_for(KEYS[X]), "worse")
		var files := files_of(p, X)
		raster(X, 2)
		p = at(area)
		t.check(opened(p, guest) and p.new_session(sheet(X), {}, clock) == null and files_of(p, X) == files, area + ": card, files stay")
		var s := p.restart_error_slot(X)
		t.check(s != null and s._records == records and s.best_stars == 3, area + ": card reset keeps results " + p.last_error())
		usable(t, area, guest, X, area)
		usable(t, area, guest, Y, area + " neighbour")
		raster(X, 1)

## A save of a newer raster than this player knows is never replaced.
static func untouched_newer(t: SceneTree) -> void:
	raster(X, 2)
	var clock := Clock.new()
	var p := played(t, "newer", true, clock)
	raster(X, 1)
	var files := files_of(p, X)
	p = at("newer")
	t.check(opened(p, true) and p.new_session(sheet(X), {}, clock) == null and p.restart_error_slot(X) == null and files_of(p, X) == files, "newer: protected")
	usable(t, "newer", true, Y, "newer neighbour")
	raster(X, 2)
	p = at("newer")
	var s := p.new_session(sheet(X), {}, clock) if opened(p, true) else null
	t.check(s != null and s._records.size() == 1, "newer: readable again")
	raster(X, 1)

## Account: requests and pending entries of the old raster go out unchanged
## and in order; each is booked once and the new raster follows.
static func pending_account(t: SceneTree) -> void:
	var area := "pending"
	var p := v5(t, area, false)
	var held: Dictionary = p.status().request
	var old: Dictionary = p.status().entries
	raster(X, 2)
	p = at(area)
	t.check(opened(p, false, false, false) and Migration.new().migrate(p) == "migrated", "pending: migrates")
	p = at(area)
	var checkpoint := TimeSync.checkpoint(Sync.DEVICE)
	t.check(opened(p, false) and p.bind_checkpoint(checkpoint, Sync.EPOCH), "pending: v6 with old queue")
	var clock := Clock.new()
	var s := p.new_session(sheet(X), {}, clock)
	start(t, s, clock)
	Hard.play(s, 0, 0)
	clock.ticks += MINUTE
	var fresh := p.save(s, s.view_state)
	t.check(fresh > 0 and p.status().entries.size() == old.size() + 1, "pending: new raster queued behind")
	var resumed := p.resume_request()
	t.check(resumed == Profile.Journal.normalize_integers(held.duplicate(true)) and resumed.body == held.body, "pending: exact request")
	t.check(p.receive(resumed, Sync.EPOCH, 200, Hard.v3_reply(resumed, "ok", 1)), "pending: booked")
	t.check(not p.receive(resumed, Sync.EPOCH, 200, Hard.v3_reply(resumed, "ok", 1)) and p.status().sequence == 1, "pending: not twice")
	var sent := [1]
	var keys: Array = p.status().entries.keys()
	keys.sort_custom(func(a: String, b: String) -> bool: return int(a) < int(b))
	for key: String in keys:
		var entry: Dictionary = p.status().entries[key]
		var base := int(entry.base_server_revision)
		var request := p.prepare(int(key), base)
		var body: Variant = JSON.parse_string(request.get("body", "null"))
		t.check(body is Dictionary and int(body.save.definition_revision) == int(entry.value.definition_revision)
			and request.path.begins_with("/v4/" if int(key) == fresh else "/v3/"), "pending: request " + key)
		if not body is Dictionary: return
		var reply := TimeSync.timed_reply(request, "ok", base + 1) if int(key) == fresh else Hard.v3_reply(request, "ok", base + 1)
		t.check(p.receive(request, Sync.EPOCH, 200, reply), "pending: reply " + key)
		sent.append(int(key))
	t.check(p.status().entries.is_empty() and sent.size() == old.size() + 1 and p.status().sequence == sent.size(), "pending: all once, in order")
	p = at(area)
	t.check(opened(p, false) and p.new_session(sheet(X), {}, clock).attempt_id == s.attempt_id, "pending: reopens")
	raster(X, 1)

## ZH-O2: Primary archive and Backup slot file are gone. The Backup archive
## the journal names still proves a lower bound of the same attempt.
static func backup_bound(t: SceneTree) -> void:
	for guest: bool in [true, false]:
		for damage: String in ["missing", "damaged", "other"]:
			var area := "bound-%s-%s" % [guest, damage]
			var clock := Clock.new()
			var p := played(t, area, guest, clock)
			var before := p.new_session(sheet(X), {}, clock)
			var slot: Dictionary = p.status().slots[X]
			var files := Profile.Timed.new(p._root, p)
			DirAccess.remove_absolute(files._path(slot.primary))
			if damage == "damaged": Sync.write(p._store.path_for(KEYS[X], ".bak"), "broken")
			else: DirAccess.remove_absolute(p._store.path_for(KEYS[X], ".bak"))
			if damage == "other": Sync.write(files._path(slot.backup), "{\"records\":[]}")
			p = at(area)
			t.check(opened(p, guest) and p.new_session(sheet(X), {}, clock) == null and p.restart_error_slot(X) != null, area + ": repaired")
			var s := p.new_session(sheet(X), {}, clock)
			var point := s.timing.checkpoint() if s != null else {}
			t.check(not point.is_empty() and s.attempt_id == before.attempt_id and s.player.cells == before.player.cells and point.incomplete
				and point.start_unix == null and int(point.active_ms) == (0 if damage == "other" else MINUTE), area + ": lower bound " + str(point.get("active_ms")))
			t.check(not p.time_notice(X).is_empty() and s != null and s._records.size() == (0 if damage == "other" else 1), area + ": notice and completions")
			usable(t, area, guest, X, area)

## Device recovery rebuilds the journal while a sheet still has files of an
## earlier raster: the next open starts it anew with every completion.
static func device_recovery(t: SceneTree) -> void:
	var TimeTest := Profile.TimeTest
	TimeTest.configure("stock-recovery")
	var clock := Clock.new()
	var p := Profile.new()
	t.check(p.open_space(SPACE, TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, null, true), "recovery: v6 account")
	cycle(t, p, clock, "recovery")
	var records := p.new_session(sheet(X), {}, clock)._records
	raster(X, 2)
	Hard.write(p._journal.path, "{\"damaged\":true}".to_utf8_buffer())
	var recovery = load("res://model/account_recovery.gd").new(TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, SPACE, true)
	var checkpoint := Hard.v3_checkpoint()
	t.check(recovery.inspect(checkpoint, false) and recovery.finish(checkpoint, {"progress_space": SPACE, "generation": Sync.EPOCH, "items": {}}), "recovery: rebuilt")
	p = Profile.new()
	t.check(p.open_space(SPACE, TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true), "recovery: v6 opens " + p._blocked)
	var loaded := p.load_slot(sheet(X), clock)
	var s := p.new_session(sheet(X), loaded, clock)
	t.check(loaded.get("revision_reset", false) and s != null and s._records == records and s.best_stars == 3 and records.size() == 1, "recovery: starts anew with its completion")
	TimeTest.configure("")
	raster(X, 1)

## Web: nothing counts before the storage callback, also after a failure.
static func web(t: SceneTree, _original: Dictionary) -> void:
	for source: String in ["v5", "v6"]:
		for failed: bool in [false, true]:
			var area := "web-%s-%s" % [source, failed]
			var clock := Clock.new()
			var p := v5(t, area, true) if source == "v5" else played(t, area, true, clock)
			var records := {} if source == "v5" else p.new_session(sheet(X), {}, clock)._records
			raster(X, 2)
			if source == "v5":
				p = at(area)
				t.check(p.open_guest(SPACE, false, Migration.Loaded.new(), false) and Migration.new().migrate(p) == "migrated", area + ": migrated")
			var adapter := Sync.Deferred.new()
			p = at(area)
			t.check(opened(p, true, false, true, adapter) and not adapter.deliveries.is_empty() and not p.flush_confirmed()
				and p.new_session(sheet(X), {}, clock) == null and p.time_sweep_report().is_empty(), area + ": waits for the callback")
			if failed:
				var open: Array = adapter.deliveries.duplicate()
				for index: int in open.size(): Help.reply(open[index], index > 0)
				t.check(p.local_failed() and p.new_session(sheet(X), {}, clock) == null, area + ": failure stays visible")
				p.retry_local()
			for delivery: Array in adapter.deliveries.duplicate(): Help.reply(delivery, true)
			var loaded := p.load_slot(sheet(X), clock)
			var s := p.new_session(sheet(X), loaded, clock)
			t.check(p.flush_confirmed() and loaded.get("revision_reset", false) and s != null and s._records == records, area + ": confirmed")
			usable(t, area, true, X, area)
			raster(X, 1)
