extends RefCounted
## ZEIT-HÄRTUNG-B: repair limits of journal v6. Every path keeps the damaged
## bytes in `recovery/<sha256>.<suffix>` before it changes a slot file, never
## invents time and never drops a completion record that a readable archive of
## the sheet still holds. A missing or damaged archive gets the fixed fallback:
## the valid other archive of the same attempt, marked incomplete, else an
## unknown start, marked incomplete. Both set a visible notice.
## Every step leaves files from which the next repair reaches the same result:
## the valid Backup file goes only once the new Primary is in place. A repair
## returns {} for any failure and SKIPPED only when it proved that it does not
## apply. Only SKIPPED lets a more destructive repair run.
const Profile = preload("res://model/account_profile.gd")
const Timed = Profile.Timed
const Store = Profile.Store
const Protocol = Profile.Protocol
const Session = Profile.Session
const Definition = Profile.Definition
const Timing = Profile.Timing
const TimeArchive = Timed.TimeArchive
## Shown through the slot's error message. Test mode only, so German only.
const NOTICE_BACKUP := "Zeitarchiv beschädigt: Zeit aus der Sicherung übernommen und als unvollständig markiert."
const NOTICE_PRIMARY := "Zeitarchiv der Sicherung fehlt oder ist beschädigt: Zeit aus dem letzten gültigen Archiv übernommen und als unvollständig markiert."
const NOTICE_UNKNOWN := "Zeitarchiv fehlt oder ist beschädigt: Zeit dieses Versuchs unbekannt und als unvollständig markiert."
const SKIPPED := {"skipped": true}
const DAMAGE := Timed.DAMAGE

var _p: Profile
var _files: Timed
var _steps := 0
var _tag := "repair"
var _archives := {}
## One of the notices above after a fallback, else empty.
var notice := ""

func _init(profile: Profile) -> void:
	_p = profile
	_files = Timed.new(profile._root, profile)

## Before each write, removal or rename. Test hook: "repair:<n>" refuses that
## step, "repair+<n>" every step from there on, like the end of the process.
func _step() -> bool:
	_steps += 1
	var hook: String = _p._store.fail_step
	return hook != "%s:%d" % [_tag, _steps] and not (hook.begins_with(_tag + "+") and _steps >= int(hook.trim_prefix(_tag + "+")))

## One side of a sheet as the v5 load reads it, with the exact bytes: "missing",
## "valid", "older" (an earlier raster), "invalid" (proven) or "unproven".
func look(key: String, suffix: String, definition: Dictionary) -> Dictionary:
	var file := Timed._read(_p._store.path_for(key, suffix))
	if file.error == ERR_FILE_NOT_FOUND: return {"status": "missing"}
	if file.error != OK: return {"status": "invalid" if file.error in DAMAGE else "unproven"}
	var parsed := _p._store._parse_bytes(file.bytes, definition)
	parsed.bytes = file.bytes
	return parsed

## Copy the exact bytes of path beside the profile before any change.
func set_aside(path: String) -> bool:
	if not FileAccess.file_exists(path): return true
	if not _step(): return false
	var file := Timed._read(path)
	if file.error == ERR_FILE_CORRUPT and FileAccess.get_file_as_bytes(path).is_empty(): return true
	if file.error != OK: return false
	var target := _p._root.path_join("recovery").path_join(Timed._digest(file.bytes) + "." + path.get_extension())
	return _files._publish(target, file.bytes) == OK

## The readable archives of a sheet by file name, up to the current raster.
## Read once: a settle run asks for many sheets.
func sheet_archives(definition: Dictionary) -> Dictionary:
	if _archives.is_empty():
		_archives[""] = {}
		var directory := _p._root.path_join("time-archives")
		if DirAccess.dir_exists_absolute(directory):
			for name: String in DirAccess.get_files_at(directory):
				if not Protocol.matches(name, "\\A[0-9a-f]{64}\\.json\\z"): continue
				var file := Timed._read(directory.path_join(name))
				if file.error != OK: continue
				var archive := TimeArchive.decode(file.bytes)
				var binding: Variant = archive.get("binding")
				if not binding is Dictionary or binding.get("profile") != _p.time_profile() or binding.get("space") != Protocol.PRECAMPAIGN \
						or not binding.get("puzzle") is String or not binding.get("revision") is int:
					continue
				if not _archives.has(binding.puzzle): _archives[binding.puzzle] = {}
				_archives[binding.puzzle][name] = archive
	var found: Dictionary = _archives.get(definition.id, {}).duplicate()
	for name: String in found.keys():
		if found[name].binding.revision > int(definition.revision): found.erase(name)
	return found

## Records of all readable archives of this sheet, each with its own raster
## revision (ZEIT-BESTAND-B), or only of the archives named in only. The
## archives the journal references win over unreferenced ones.
func records(_key: String, definition: Dictionary, only: Array = []) -> Dictionary:
	var found := {}
	var archives := sheet_archives(definition)
	var names: Array = []
	var slot: Dictionary = _p._state.get("slots", {}).get(definition.id, {})
	for role: String in ["primary", "backup"]:
		if slot.get(role) != null: names.append(_files._path(slot[role]).get_file())
	for name: String in archives:
		if not names.has(name): names.append(name)
	for name: String in (names if only.is_empty() else only):
		if not archives.has(name): continue
		var archive: Dictionary = archives[name]
		var binding: Dictionary = archive.binding
		for record: Variant in archive.records:
			if not TimeArchive._valid_record(record, binding): continue
			var id: String = record.binding.attempt
			# Two archives can only disagree after damage. Keep the first seen.
			if not found.has(id): found[id] = record
	return found

## The attempt's own time in every readable archive, the largest first.
func sources(definition: Dictionary, bytes: PackedByteArray) -> Array:
	var found := []
	var parsed := _p._store._parse_bytes(bytes, definition)
	var archives := sheet_archives(definition)
	for name: String in archives:
		var archive: Dictionary = archives[name]
		if archive.binding.get("attempt") != parsed.data.attempt.id: continue
		var candidate := Session.new(definition)
		Store.apply(parsed.data, candidate)
		if candidate.import_time(_p.time_profile(), TimeArchive.encode(archive)) == OK: found.append(candidate)
	found.sort_custom(func(a: Session, b: Session) -> bool:
		return int(a.timing.checkpoint().get("active_ms", 0)) > int(b.timing.checkpoint().get("active_ms", 0)))
	return found

## Counts and stars follow the attempt's frozen help, as in a live session
## (refresh_time_result). The recorded time is never touched.
static func _settle(history: Dictionary, attempt: String, basis: Dictionary) -> void:
	if not history.has(attempt): return
	var uses: Array = basis.values()
	var record: Dictionary = history[attempt]
	record.checks = uses.count("check")
	record.reveals = uses.count("reveal")
	record.stars = Protocol.stars_for(uses.size())

## The session of bytes with the fixed fallback time. sources are restored
## sessions of the same attempt (its own valid archives), largest first.
## bound is a confirmed time of it whose own slot file is gone (ZH-O2).
func fallback(definition: Dictionary, bytes: PackedByteArray, restored: Array, extra: Dictionary, clock: Timing.Clock, bound: Variant = null) -> Session:
	var parsed := _p._store._parse_bytes(bytes, definition)
	if parsed.status != "valid": return null
	var session := Session.new(definition)
	Store.apply(parsed.data, session)
	session._profile_binding = _p._session_binding
	session._time_profile = _p.time_profile()
	# The frozen score of exactly these bytes, as the archive binds it.
	session.best_stars = int(parsed.data.performance.best_stars)
	var binding := session._time_binding(_p.time_profile())
	if binding.is_empty(): return null
	var history := extra.duplicate(true)
	var state := {}
	notice = NOTICE_UNKNOWN
	for source: Session in restored:
		for attempt: String in source._records: history[attempt] = source._records[attempt].duplicate(true)
		if not state.is_empty() or source.attempt_id != session.attempt_id or source.timing == null: continue
		var point := source.timing.checkpoint()
		if point.is_empty() or not point.started: continue
		# The last confirmed lower bound. Its start no longer holds: incomplete.
		state = {"binding": binding, "started": true, "start_unix": null, "incomplete": true, "active_ms": int(point.active_ms)}
		notice = NOTICE_BACKUP
	if state.is_empty() and bound != null:
		state = {"binding": binding, "started": true, "start_unix": null, "incomplete": true, "active_ms": int(bound)}
		notice = NOTICE_BACKUP
	if session._time_solved(): _settle(history, session.attempt_id, session.completion_uses)
	if not session._time_solved():
		history.erase(session.attempt_id)
		if state.is_empty():
			var work := session._has_work()
			state = {"binding": binding, "started": work, "start_unix": null, "incomplete": work, "active_ms": 0}
	else:
		state = {}
	var raw := TimeArchive.encode(TimeArchive.document(binding, state, history))
	if session.import_time(_p.time_profile(), raw, clock) != OK: return null
	return session

## Validate a candidate image like an ordinary open of the written bytes.
func _valid(next: Dictionary) -> bool:
	var live := _p._state
	_p._state = Profile.Journal.normalize_integers(JSON.parse_string(JSON.stringify(next, "", true, true)))
	var ok := _p._valid_image()
	_p._state = live
	return ok

func _primary_bytes(key: String) -> Dictionary:
	return Timed._read(_p._store.path_for(key))

## Primary bytes match the journal, only their archive is missing or broken:
## a new reference for the same bytes. The queue is unchanged. An unusable
## Backup leaves with the same journal image: it would refuse every save.
func rebuild_time(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	var id: String = definition.id
	var slot: Dictionary = _p._state.slots.get(id, {})
	if not _p._state.intent.is_empty(): return {}
	if slot.is_empty() or slot.primary == null: return SKIPPED
	var file := _primary_bytes(key)
	if file.error != OK: return SKIPPED if file.error in DAMAGE else {}
	if Timed._digest(file.bytes) != slot.primary.primary_sha256: return SKIPPED
	var stored := _files._restore_bytes(file.bytes, definition, slot.primary, clock)
	if not stored.has("time_error"): return SKIPPED
	if stored.time_error not in DAMAGE: return {}
	var restored := []
	var bound: Variant = null
	var backup_path := _p._store.path_for(key, ".bak")
	var backup := _files.backup_state(key, definition, slot)
	if backup == "unproven": return {}
	if backup == "valid":
		var pair := _files._read_session(backup_path, definition, slot.backup, clock)
		if not pair.has("session"): return {}
		restored.append(pair.session)
	elif backup == "unusable" and slot.backup != null:
		# ZH-O2: only the Backup's slot file is gone. The archive the journal
		# names still proves the same attempt's lower bound.
		var proven := _bound(slot.backup, slot.primary.binding)
		if proven.error == OK: bound = proven.active_ms
		elif proven.error not in DAMAGE: return {}
	var session := fallback(definition, file.bytes, restored, records(key, definition), clock, bound)
	if session == null: return {}
	var generation := int(_p._state.local) + 1
	if not _step(): return {}
	var prepared := _files._prepare_reference(session, _files._expected(session, generation, file.bytes, true))
	if prepared.error != OK: return {}
	var next: Dictionary = _p._state.duplicate(true)
	next.local = generation
	if not _p._guest: Profile.TimeBasis.mark(next, id, session.attempt_id, "max")
	next.slots[id].primary = prepared.reference
	next.slots[id].local = generation
	if backup == "unusable":
		next.slots[id].backup = null
		if not set_aside(backup_path): return {}
	# A leftover temp file would refuse every later save.
	var temporary := _p._store.path_for(key, ".tmp")
	if not _valid(next) or not set_aside(temporary) or not _remove(temporary): return {}
	if not _step() or not _p._publish(next): return {}
	# A file left behind shows the invalid Backup, whose action removes it.
	if backup == "unusable": _remove(backup_path)
	session.slot_generation = generation
	session.best_stars = maxi(session.best_stars, Store.best(_p._store.highs.get(id, {}), _p._guest))
	return {"session": session, "version": generation, "notice": notice}

## The journal image after a slot change to bytes with session's time. An
## account queues changed open progress over v3: its time stays the server's.
## A known completion goes with its exact recorded time over v4: the queued
## upload it replaces may be the only one, and the service books it once.
func _commit(definition: Dictionary, session: Session, bytes: PackedByteArray, backup: Variant, fresh: bool = false) -> Dictionary:
	var id: String = definition.id
	var generation := int(_p._state.local) + 1
	if not _step(): return {}
	var prepared := _files._prepare_reference(session, _files._expected(session, generation, bytes, true))
	if prepared.error != OK: return {}
	var data: Dictionary = _p._store._parse_bytes(bytes, definition).data
	var next: Dictionary = _p._state.duplicate(true)
	next.local = generation
	Store.remember(next.highs, data, _p._guest)
	# Entries of an earlier raster or of unproven files stay beside the slot.
	var named: Variant = Timed.base(next.slots.get(id, {}))
	if named == null or named.binding.revision != int(definition.revision): next.carried = true
	var progress := Protocol.progress(data, _p._space)
	next.slots[id] = {"local": generation, "primary": prepared.reference, "backup": backup,
		"digest": JSON.stringify(progress, "", true, true).sha256_text()}
	if not _p._guest:
		var request := int(next.request.get("local", -1))
		var entry := {"local": generation, "id": id, "operation": "snapshot", "value": progress, "status": "pending",
			"base_server_revision": next.revisions.get(id, {}).get("server", 0), "parent_local": 0}
		if session._records.has(session.attempt_id): entry.attempt_time = Protocol.integral(Timed.wire_time(session))
		var latest := 0
		for key: String in next.entries.keys():
			var earlier: Dictionary = next.entries[key]
			if earlier.id != id or earlier.operation != "snapshot" or earlier.status != "pending" or earlier.get("imported", false): continue
			if earlier.local > latest and earlier.value.definition_revision == progress.definition_revision:
				latest = int(earlier.local)
				entry.base_server_revision = earlier.base_server_revision
				entry.parent_local = request if earlier.local == request else earlier.parent_local
			# A superseded pending projection of the same attempt goes, never the request.
			if int(earlier.local) != request and earlier.value.attempt.id == data.attempt.id:
				# With a damaged archive its exact measured time is the last copy.
				if session._time_solved() and not entry.has("attempt_time") and earlier.get("attempt_time", {}).get("status") == "measured":
					entry.attempt_time = earlier.attempt_time
				next.entries.erase(key)
		next.entries[str(generation)] = entry
		# An adopted Backup continues an attempt the service may know further.
		if not fresh: Profile.TimeBasis.mark(next, id, session.attempt_id, "max")
		Profile.TimeBasis.prune(next, id)
	if not _valid(next): return {}
	return {"next": next, "version": generation}

func _remove(path: String) -> bool:
	var sha: Variant = Store.SaveRevision.hash_file(path)
	if sha == null: return true
	return _step() and FileAccess.get_sha256(path) == sha and DirAccess.remove_absolute(path) == OK \
		and Store.SaveRevision.hash_file(path) == null

## Exact copies of all slot files first, then the leftover temp file goes.
func _secure(key: String) -> bool:
	for suffix: String in [".json", ".bak", ".tmp"]:
		if not set_aside(_p._store.path_for(key, suffix)): return false
	return _remove(_p._store.path_for(key, ".tmp"))

## Exchange the Primary for bytes, staged and verified beside it. The Backup
## file is untouched, so an interruption leaves it as the recoverable state.
func _install(key: String, bytes: PackedByteArray) -> bool:
	var path := _p._store.path_for(key)
	var temporary := _p._store.path_for(key, ".tmp")
	if Timed._verify(path, bytes) == OK: return true
	if not _step(): return false
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null: return false
	var written := file.store_buffer(bytes)
	file.flush()
	var error := file.get_error()
	file.close()
	if not written or error != OK or Timed._verify(temporary, bytes) != OK or not _step(): return false
	return Store.SaveRevision.Recent.new(path)._replace(temporary, FileAccess.file_exists(path)) and Timed._verify(path, bytes) == OK

## The Backup's progress with everything the ledger and the readable archives
## know about its attempt (v5: with_highs). A known completion closes the
## clock with its own record; without one its time is unknown, never invented.
## source is null if the Backup's own archive is unusable: an open attempt then
## takes the lower bound of the Primary's archive, else an unknown start.
func _adopted(key: String, definition: Dictionary, raw: PackedByteArray, source: Session, clock: Timing.Clock) -> Dictionary:
	var parsed := _p._store._parse_bytes(raw, definition)
	if parsed.status != "valid": return {}
	var data := _p._store.with_highs(parsed.data.duplicate(true))
	var id: String = data.attempt.id
	var history := records(key, definition)
	if source != null:
		for attempt: String in source._records:
			if not history.has(attempt): history[attempt] = source._records[attempt].duplicate(true)
	var own: Dictionary = history.get(id, {})
	if data.attempt.completion_uses != null: _settle(history, id, data.attempt.completion_uses)
	elif not own.is_empty() and (own.checks != data.attempt.uses.values().count("check")
			or own.reveals != data.attempt.uses.values().count("reveal")):
		# Never booked and older than the known help: it stays in its file only.
		history.erase(id)
	elif not own.is_empty():
		# Solved in a valid archive whose journal image was never published.
		data.attempt.completion_uses = data.attempt.uses.duplicate()
		var best := maxi(int(data.performance.best_stars), Protocol.stars_for(data.attempt.uses.size()))
		data.performance = {"best_stars": best, "ever_solved": true}
	var bytes := raw
	if data != parsed.data:
		Timed.normalize_snapshot(data, definition)
		bytes = (JSON.stringify(data, "", true, true) + "\n").to_utf8_buffer()
		parsed = _p._store._parse_bytes(bytes, definition)
		if parsed.status != "valid": return {}
	var session := Session.new(definition)
	Store.apply(parsed.data, session)
	session._profile_binding = _p._session_binding
	session._time_profile = _p.time_profile()
	var binding := session._time_binding(_p.time_profile())
	var state := {}
	if source == null:
		if session._time_solved():
			if not history.has(id): notice = NOTICE_UNKNOWN
		else:
			var bound := _bound(_p._state.slots[definition.id].primary, binding) if _p._state.slots.has(definition.id) else {"error": ERR_FILE_NOT_FOUND}
			if bound.error != OK and bound.error not in DAMAGE: return {}
			notice = NOTICE_PRIMARY if bound.error == OK else NOTICE_UNKNOWN
			state = {"binding": binding, "started": true, "start_unix": null, "incomplete": true, "active_ms": bound.get("active_ms", 0)}
	elif not session._time_solved():
		state = source.timing.checkpoint()
		if state.is_empty(): return {}
		if not state.started and session._has_work():
			# Help booked after this Backup proves work of unknown start.
			state.merge({"started": true, "incomplete": true, "start_unix": null}, true)
			notice = NOTICE_UNKNOWN
	if binding.is_empty() or session.import_time(_p.time_profile(), TimeArchive.encode(TimeArchive.document(binding, state, history)), clock) != OK:
		return {}
	return {"session": session, "bytes": bytes}

## The confirmed active time of the attempt in the archive of one role. Only the
## exact bytes the journal names count: another file could invent time.
func _bound(ref: Variant, binding: Dictionary) -> Dictionary:
	if ref == null or ref.binding != binding: return {"error": ERR_FILE_NOT_FOUND}
	var file := Timed._read(_files._path(ref))
	if file.error != OK: return {"error": file.error}
	if Timed._digest(file.bytes) != ref.archive_sha256: return {"error": ERR_FILE_CORRUPT}
	var data := TimeArchive.decode(file.bytes)
	var point: Variant = data.get("checkpoint")
	if data.get("binding") != binding or not Timing.valid_checkpoint(point, binding) or not point.started:
		return {"error": ERR_INVALID_DATA}
	return {"error": OK, "active_ms": int(point.active_ms)}

## A Backup slot worth adopting: the whole pair, or exactly the bytes the
## journal names with only their archive missing or damaged.
static func _adoptable(bytes: PackedByteArray, pair: Dictionary, ref: Dictionary) -> bool:
	return pair.has("session") or (pair.get("time_error", OK) in DAMAGE and Timed._digest(bytes) == ref.primary_sha256)

## The valid Backup slot replaces a damaged Primary. Also finishes an
## interrupted adoption: Backup bytes already in place and no .bak left.
func adopt_backup(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	var id: String = definition.id
	var slot: Dictionary = _p._state.slots.get(id, {})
	if not _p._state.intent.is_empty(): return {}
	if slot.is_empty() or slot.backup == null: return SKIPPED
	var store := _p._store
	var primary := store.path_for(key)
	var path := store.path_for(key, ".bak")
	var file := Timed._read(path)
	if file.error == ERR_FILE_NOT_FOUND:
		var moved := _primary_bytes(key)
		if moved.error != OK: return SKIPPED if moved.error in DAMAGE else {}
		var pair := _files._restore_bytes(moved.bytes, definition, slot.backup, clock)
		if not _adoptable(moved.bytes, pair, slot.backup): return SKIPPED if pair.get("time_error", ERR_INVALID_DATA) in DAMAGE else {}
		# Back to the plain recoverable state, then the one regular path.
		if not _step() or DirAccess.rename_absolute(store._absolute(primary), store._absolute(path)) != OK: return {}
		file = Timed._read(path)
	if file.error != OK: return SKIPPED if file.error in DAMAGE else {}
	var source := _files._restore_bytes(file.bytes, definition, slot.backup, clock)
	if not _adoptable(file.bytes, source, slot.backup): return SKIPPED if source.get("time_error", ERR_INVALID_DATA) in DAMAGE else {}
	var current := _primary_bytes(key)
	# Without a Primary reference its file was already unusable (migrated), or
	# an interrupted adoption has installed the Backup bytes there.
	if current.error == OK and slot.primary != null:
		var newer := _files._restore_bytes(current.bytes, definition, slot.primary, clock)
		if newer.has("session"): return SKIPPED
		if newer.get("time_error", ERR_INVALID_DATA) not in DAMAGE: return {}
	elif current.error not in DAMAGE + [OK]: return {}
	var adopted := _adopted(key, definition, file.bytes, source.get("session"), clock)
	if adopted.is_empty(): return {}
	var session: Session = adopted.session
	# Merged bytes keep the Backup pair. Equal bytes replace it. Without its
	# archive it is no pair: the reference goes first, then the file, so that a
	# file left behind shows the invalid Backup, whose action removes it.
	var paired := source.has("session")
	var same: bool = paired and adopted.bytes == file.bytes
	var change := _commit(definition, session, adopted.bytes, slot.backup if paired and not same else null)
	if change.is_empty() or not _secure(key) or not _install(key, adopted.bytes): return {}
	if same and not _remove(path): return {}
	if not _step() or not _p._publish(change.next): return {}
	if not paired: _remove(path)
	session.slot_generation = change.version
	return {"session": session, "version": change.version}

## The unusable Backup goes after its copy. The Primary keeps every result.
## The reference goes first: a file left behind still shows the invalid
## Backup, and the same action then only removes it.
func drop_backup(key: String, definition: Dictionary, clock: Timing.Clock) -> bool:
	var id: String = definition.id
	var slot: Dictionary = _p._state.slots.get(id, {})
	if slot.is_empty() or slot.primary == null or not _p._state.intent.is_empty(): return false
	var path := _p._store.path_for(key, ".bak")
	if not _files._read_session(_p._store.path_for(key), definition, slot.primary, clock).has("session"): return false
	if _files.backup_state(key, definition, slot) != "unusable": return false
	if not set_aside(path): return false
	if slot.backup != null:
		var next: Dictionary = _p._state.duplicate(true)
		next.slots[id].backup = null
		if not _valid(next) or not _step() or not _p._publish(next): return false
	return _remove(path)

## Card reset of an unreadable sheet. A fresh attempt that keeps the best and
## every readable completion record of the sheet. Never over a valid Primary.
func restart(key: String, definition: Dictionary, clock: Timing.Clock) -> Session:
	if not _p._state.intent.is_empty(): return null
	var slot: Dictionary = _p._state.slots.get(definition.id, {})
	if slot.get("primary") != null:
		if _files._read_session(_p._store.path_for(key), definition, slot.primary, clock).has("session"): return null
	elif not slot.is_empty() and look(key, ".json", definition).status == "valid": return null
	# A newer raster than this player knows is not damage (PE 9.3).
	for suffix: String in [".json", ".bak"]:
		var file := Timed._read(_p._store.path_for(key, suffix))
		if file.error != OK or not Store.SaveRevision.Recent.valid_utf8(file.bytes): continue
		var parser := JSON.new()
		if parser.parse(file.bytes.get_string_from_utf8()) == OK and parser.data is Dictionary and parser.data.get("definition_id") == definition.id \
				and Store.integer(parser.data.get("definition_revision")) and parser.data.definition_revision > definition.revision:
			return null
	var fresh := Session.new(definition)
	fresh.start_attempt(_p._space)
	fresh._profile_binding = _p._session_binding
	fresh.best_stars = Store.best(_p._state.highs.get(definition.id, {}), _p._guest)
	var history := records(key, definition)
	for attempt: String in history: fresh._records[attempt] = history[attempt]
	if not fresh.bind_time(_p.time_profile(), Timing.Origin.FRESH, clock): return null
	var data := _p._store.slot_snapshot(fresh, fresh.view_state)
	Timed.normalize_snapshot(data, definition)
	var bytes := (JSON.stringify(data, "", true, true) + "\n").to_utf8_buffer()
	var change := _commit(definition, fresh, bytes, null, true)
	if change.is_empty() or not _secure(key) or not _remove(_p._store.path_for(key, ".bak")) \
			or not _install(key, bytes) or not _step() or not _p._publish(change.next): return null
	fresh.slot_generation = change.version
	return fresh

## The least destructive repair of a v6 sheet in error: rebuild only the
## time, else adopt the Backup slot, else restart the card. A failed repair
## ends here with every valid file still recoverable.
func repair(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	notice = ""
	var result := rebuild_time(key, definition, clock)
	if result == SKIPPED: result = adopt_backup(key, definition, clock)
	if result != SKIPPED: return result
	var fresh := restart(key, definition, clock)
	return {} if fresh == null else {"session": fresh, "version": fresh.slot_generation}
