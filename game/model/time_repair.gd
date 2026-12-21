extends RefCounted
## ZEIT-HÄRTUNG-B: repair limits of journal v6. Every path keeps the damaged
## bytes in `recovery/<sha256>.<suffix>` before it changes a slot file, never
## invents time and never drops a completion record that a readable archive of
## the sheet still holds. A missing or damaged archive gets the fixed fallback:
## the valid Backup archive of the same attempt, marked incomplete, else an
## unknown start, marked incomplete. Both set a visible notice.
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
const NOTICE_UNKNOWN := "Zeitarchiv fehlt oder ist beschädigt: Zeit dieses Versuchs unbekannt und als unvollständig markiert."

var _p: Profile
var _files: Timed
## NOTICE_BACKUP or NOTICE_UNKNOWN after a fallback, else empty.
var notice := ""

func _init(profile: Profile) -> void:
	_p = profile
	_files = Timed.new(profile._root, profile)

## Copy the exact bytes of path beside the profile before any change.
func set_aside(path: String) -> bool:
	if not FileAccess.file_exists(path): return true
	var file := Timed._read(path)
	if file.error == ERR_FILE_CORRUPT and FileAccess.get_file_as_bytes(path).is_empty(): return true
	if file.error != OK: return false
	var target := _p._root.path_join("recovery").path_join(Timed._digest(file.bytes) + "." + path.get_extension())
	return _files._publish(target, file.bytes) == OK

## Records of all readable archives that name this sheet and revision.
func records(key: String, definition: Dictionary) -> Dictionary:
	var found := {}
	var directory := _p._root.path_join("time-archives")
	if not DirAccess.dir_exists_absolute(directory): return found
	for name: String in DirAccess.get_files_at(directory):
		if not Protocol.matches(name, "\\A[0-9a-f]{64}\\.json\\z"): continue
		var file := Timed._read(directory.path_join(name))
		if file.error != OK: continue
		var archive := TimeArchive.decode(file.bytes)
		var binding: Variant = archive.get("binding")
		if not binding is Dictionary or binding.get("profile") != _p.time_profile() or binding.get("space") != Protocol.PRECAMPAIGN \
				or binding.get("puzzle") != definition.id or binding.get("revision") != definition.revision:
			continue
		for record: Dictionary in archive.records:
			var attempt: String = record.binding.attempt
			# Two archives can only disagree after damage. Keep the first seen.
			if not found.has(attempt): found[attempt] = record
	return found

## The session of bytes with the fixed fallback time. sources are restored
## sessions of the same attempt (its own valid archives), largest first.
func fallback(definition: Dictionary, bytes: PackedByteArray, sources: Array, extra: Dictionary, clock: Timing.Clock) -> Session:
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
	for source: Session in sources:
		for attempt: String in source._records: history[attempt] = source._records[attempt].duplicate(true)
		if not state.is_empty() or source.attempt_id != session.attempt_id or source.timing == null: continue
		var point := source.timing.checkpoint()
		if point.is_empty() or not point.started: continue
		# The last confirmed lower bound. Its start no longer holds: incomplete.
		state = {"binding": binding, "started": true, "start_unix": null, "incomplete": true, "active_ms": int(point.active_ms)}
		notice = NOTICE_BACKUP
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
## a new reference for the same bytes. The queue is unchanged.
func rebuild_time(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	var id: String = definition.id
	var slot: Dictionary = _p._state.slots.get(id, {})
	if slot.is_empty() or not _p._state.intent.is_empty(): return {}
	var file := _primary_bytes(key)
	if file.error != OK or Timed._digest(file.bytes) != slot.primary.primary_sha256: return {}
	if not _files._read_session(_p._store.path_for(key), definition, slot.primary, clock).has("time_error"): return {}
	var sources := []
	if slot.backup != null:
		var backup := _files._read_session(_p._store.path_for(key, ".bak"), definition, slot.backup, clock)
		if backup.has("session"): sources.append(backup.session)
	var session := fallback(definition, file.bytes, sources, records(key, definition), clock)
	if session == null: return {}
	var generation := int(_p._state.local) + 1
	var prepared := _files._prepare_reference(session, _files._expected(session, generation, file.bytes, true))
	if prepared.error != OK: return {}
	var next: Dictionary = _p._state.duplicate(true)
	next.local = generation
	next.slots[id].primary = prepared.reference
	next.slots[id].local = generation
	if not _valid(next) or not _p._publish(next): return {}
	session.slot_generation = generation
	session.best_stars = maxi(session.best_stars, Store.best(_p._store.highs.get(id, {}), _p._guest))
	return {"session": session, "version": generation, "notice": notice}

## The journal image after a slot change to bytes with session's time. An
## account queues the changed progress over v3: its time stays the server's.
func _commit(definition: Dictionary, session: Session, bytes: PackedByteArray, backup: Variant) -> Dictionary:
	var id: String = definition.id
	var generation := int(_p._state.local) + 1
	var prepared := _files._prepare_reference(session, _files._expected(session, generation, bytes, true))
	if prepared.error != OK: return {}
	var data: Dictionary = _p._store._parse_bytes(bytes, definition).data
	var next: Dictionary = _p._state.duplicate(true)
	next.local = generation
	Store.remember(next.highs, data, _p._guest)
	var progress := Protocol.progress(data, _p._space)
	next.slots[id] = {"local": generation, "primary": prepared.reference, "backup": backup,
		"digest": JSON.stringify(progress, "", true, true).sha256_text()}
	if not _p._guest:
		var request := int(next.request.get("local", -1))
		var entry := {"local": generation, "id": id, "operation": "snapshot", "value": progress, "status": "pending",
			"base_server_revision": next.revisions.get(id, {}).get("server", 0), "parent_local": 0}
		var latest := 0
		for key: String in next.entries.keys():
			var earlier: Dictionary = next.entries[key]
			if earlier.id != id or earlier.operation != "snapshot" or earlier.status != "pending" or earlier.get("imported", false): continue
			if earlier.local > latest and earlier.value.definition_revision == progress.definition_revision:
				latest = int(earlier.local)
				entry.base_server_revision = earlier.base_server_revision
				entry.parent_local = request if earlier.local == request else earlier.parent_local
			# A superseded pending projection of the same attempt goes, never the request.
			if int(earlier.local) != request and earlier.value.attempt.id == data.attempt.id: next.entries.erase(key)
		next.entries[str(generation)] = entry
	if not _valid(next): return {}
	return {"next": next, "version": generation}

## Replace the Primary with bytes; Backup and temp go after their copy.
func _install(key: String, bytes: PackedByteArray, keep_backup: bool) -> bool:
	var store := _p._store
	for suffix: String in [".json", ".bak", ".tmp"]:
		if suffix == ".bak" and keep_backup: continue
		var path := store.path_for(key, suffix)
		if not set_aside(path): return false
		var sha: Variant = Store.SaveRevision.hash_file(path)
		if sha != null and (FileAccess.get_sha256(path) != sha or DirAccess.remove_absolute(path) != OK): return false
	return _files._publish(store.path_for(key), bytes) == OK

## The valid Backup pair replaces a damaged Primary. Also finishes an
## interrupted adoption: Backup bytes already in place and no .bak left.
func adopt_backup(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	var id: String = definition.id
	var slot: Dictionary = _p._state.slots.get(id, {})
	if slot.is_empty() or slot.backup == null or not _p._state.intent.is_empty(): return {}
	var store := _p._store
	var path := store.path_for(key, ".bak")
	var source := _files._read_session(path, definition, slot.backup, clock)
	if not source.has("session"):
		if Store.SaveRevision.hash_file(path) != null: return {}
		path = store.path_for(key)
		source = _files._read_session(path, definition, slot.backup, clock)
		if not source.has("session"): return {}
	elif _files._read_session(store.path_for(key), definition, slot.primary, clock).has("session"):
		return {}
	var bytes := Timed._read(path).bytes as PackedByteArray
	var session: Session = source.session
	var change := _commit(definition, session, bytes, null)
	if change.is_empty() or not _install(key, bytes, false) or not _p._publish(change.next): return {}
	session.slot_generation = change.version
	return {"session": session, "version": change.version}

## The damaged Backup goes after its copy. The Primary keeps every result.
func drop_backup(key: String, definition: Dictionary, clock: Timing.Clock) -> bool:
	var id: String = definition.id
	var slot: Dictionary = _p._state.slots.get(id, {})
	if slot.is_empty() or slot.backup == null or not _p._state.intent.is_empty(): return false
	var path := _p._store.path_for(key, ".bak")
	if not _files._read_session(_p._store.path_for(key), definition, slot.primary, clock).has("session"): return false
	if _files._read_session(path, definition, slot.backup, clock).has("session"): return false
	var next: Dictionary = _p._state.duplicate(true)
	next.slots[id].backup = null
	if not _valid(next) or not set_aside(path): return false
	var sha: Variant = Store.SaveRevision.hash_file(path)
	if sha != null and (FileAccess.get_sha256(path) != sha or DirAccess.remove_absolute(path) != OK): return false
	return _p._publish(next)

## Card reset of an unreadable sheet. A fresh attempt that keeps the best and
## every readable completion record of the sheet.
func restart(key: String, definition: Dictionary, clock: Timing.Clock) -> Session:
	if not _p._state.intent.is_empty(): return null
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
	var change := _commit(definition, fresh, bytes, null)
	if change.is_empty() or not _install(key, bytes, false) or not _p._publish(change.next): return null
	fresh.slot_generation = change.version
	return fresh

## The least destructive repair of a v6 sheet in error: rebuild only the
## time, else adopt the Backup pair, else restart the card.
func repair(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	notice = ""
	var rebuilt := rebuild_time(key, definition, clock)
	if not rebuilt.is_empty(): return rebuilt
	var adopted := adopt_backup(key, definition, clock)
	if not adopted.is_empty(): return adopted
	var fresh := restart(key, definition, clock)
	return {} if fresh == null else {"session": fresh, "version": fresh.slot_generation}
