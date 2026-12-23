extends "res://model/time_repair.gd"
## ZEIT-BESTAND-B: brings the sheets of journal v6 to the current registry at
## each open, under the writer lock and before any confirmation is requested.
## - The raster changed: the sheet starts anew (PE 9.3) and keeps its results.
## - A migration or a returning puzzle left no proven references: the files of
##   the sheet decide, as in the v5 load.
## - Leftover temp files and v5 reset markers go after an exact copy.
## Files first, one journal image for all sheets last. The old reference is
## the resume marker: an interruption leaves the same sheets due, and the next
## open reaches the same result. A sheet that cannot be settled keeps its
## files and shows its own card. Sheets outside the registry are never touched.

var _next: Dictionary
## Sheet IDs that started anew because of their raster, for the notice.
var resets := {}

func _init(profile: Profile) -> void:
	super._init(profile)
	_tag = "settle"

## False only if the journal could not be published.
func run() -> bool:
	_next = _p._state.duplicate(true)
	var due := _due()
	if due.is_empty(): return true
	# Remember the results of older files durably before a reset removes them.
	for item: Dictionary in due: _remember_older(item)
	Profile.Journal.normalize_integers(_next)
	if _next.highs != _p._state.highs:
		_next.carried = true
		if not _valid(_next): _next = _p._state.duplicate(true)
		elif not _step(): return true
		elif not _p._publish(_next.duplicate(true)): return false
	_p._store.highs = _next.highs
	for item: Dictionary in due: _sheet(item)
	_p._store.highs = _p._state.highs
	Profile.Journal.normalize_integers(_next)
	if _next == _p._state: return true
	if not _valid(_next) or not _step():
		resets.clear()
		return true
	return _p._publish(_next)

func _due() -> Array[Dictionary]:
	var store := _p._store
	var due: Array[Dictionary] = []
	var names := {}
	var litter := false
	if DirAccess.dir_exists_absolute(store.root):
		for name: String in DirAccess.get_files_at(store.root):
			names[name] = true
			if name.ends_with(".tmp") or name.ends_with(".revision-reset.json"): litter = true
	var keys := {}
	var ids: Array = _next.slots.keys()
	ids.sort()
	for id: String in ids:
		var key := store.key_for_definition(id)
		if key.is_empty(): continue
		var definition := Definition.load_fixture(key)
		if definition.is_empty(): continue
		var slot: Dictionary = _next.slots[id]
		var named: Variant = Timed.base(slot)
		if named == null or named.binding.revision < int(definition.revision) \
				or (slot.backup == null and names.has(store.path_for(key, ".bak").get_file())):
			keys[key] = definition
	if litter:
		for key: String in store.registered_ids():
			for path: String in _leftovers(key):
				if names.has(path.get_file()) and not keys.has(key): keys[key] = Definition.load_fixture(key)
	for key: String in keys:
		var definition: Dictionary = keys[key]
		if not definition.is_empty() and _p._safe_slot(key): due.append({"key": key, "id": str(definition.id), "definition": definition})
	return due

func _leftovers(key: String) -> Array[String]:
	return [_p._store.path_for(key, ".tmp"), Store.SaveRevision.marker_path(_p._store, key), Store.SaveRevision.marker_path(_p._store, key, true)]

func _remember_older(item: Dictionary) -> void:
	for suffix: String in [".json", ".bak"]:
		var file := look(item.key, suffix, item.definition)
		if file.status == "older" and Store.compatible_uses(_next.highs, item.id, file.data.attempt):
			Store.remember(_next.highs, file.data, _p._guest)

func _sheet(item: Dictionary) -> bool:
	var slot: Dictionary = _next.slots.get(item.id, {})
	var named: Variant = Timed.base(slot)
	var behind: bool = named != null and named.binding.revision < int(item.definition.revision)
	var primary := look(item.key, ".json", item.definition)
	var backup := look(item.key, ".bak", item.definition)
	if named == null or behind:
		# The v5 rule: only older files, no valid or unreadable one. An empty
		# sheet of an unknown attempt is what an interrupted reset installed.
		var untouched: bool = primary.status == "valid" and _untouched(item.id, primary.data)
		if backup.status in ["older", "missing"] and (primary.status in ["older", "missing"] or untouched) \
				and (behind or untouched or "older" in [primary.status, backup.status] or Store.SaveRevision.pending(_p._store, item.key)):
			return _reset(item, slot)
		if not behind and not slot.is_empty() and not _track(item, slot, primary, backup): return false
	elif slot.backup == null and primary.status == "valid" and backup.status == "older":
		var path := _p._store.path_for(item.key, ".bak")
		if not set_aside(path) or not _remove(path): return false
	return _tidy(item.key)

func _untouched(id: String, data: Dictionary) -> bool:
	return not _next.highs.get(id, {}).get("typed", {}).has(data.attempt.id) and data.attempt.uses.is_empty() \
		and data.history.is_empty() and data.attempt.completion_uses == null and data.cells.count(-1.0) == data.cells.size()

func _tidy(key: String) -> bool:
	for path: String in _leftovers(key):
		if not set_aside(path) or not _remove(path): return false
	return true

## Reference what the files of the sheet hold, as the v5 load would use them.
## Without a readable side the slot stays unproven and shows its card.
func _track(item: Dictionary, slot: Dictionary, primary: Dictionary, backup: Dictionary) -> bool:
	if primary.status == "missing" and backup.status == "missing":
		_next.slots.erase(item.id)
		return true
	# An unproven read error decides nothing. The next open looks again.
	if primary.status == "unproven": return true
	var tracked := {"primary": null, "backup": null}
	var local := int(_next.local)
	for role: String in ["backup", "primary"]:
		var file := primary if role == "primary" else backup
		if file.status != "valid": continue
		var known: Dictionary = _next.highs.get(item.id, {}).get("typed", {})
		if not known.has(file.data.attempt.id): Store.remember(_next.highs, file.data, _p._guest)
		var session := fallback(item.definition, file.bytes, sources(item.definition, file.bytes), records(item.key, item.definition), Timing.Clock.new())
		if session == null or not _step(): return false
		local += 1
		var prepared := _files._prepare_reference(session, _files._expected(session, local, file.bytes, true))
		if prepared.error != OK: return false
		tracked[role] = prepared.reference
		if not _p._guest:
			# Without time of its own the attempt continues like a migrated one.
			var own := int(session.timing.checkpoint().get("active_ms", 0)) if not session._time_solved() else -1
			Profile.TimeBasis.mark(_next, item.id, session.attempt_id, "add" if own == 0 else "max")
	if Timed.base(tracked) == null: return true
	if tracked.primary == null: local += 1
	else: slot.digest = JSON.stringify(Protocol.progress(primary.data, _p._space), "", true, true).sha256_text()
	slot.merge(tracked, true)
	slot.local = local
	_next.local = local
	_next.carried = true
	return true

## A fresh attempt on the current raster. It keeps the best, the ledger and
## every booked result with its own revision; an account queues nothing.
func _reset(item: Dictionary, slot: Dictionary) -> bool:
	var store := _p._store
	var definition: Dictionary = item.definition
	for path: String in [store.path_for(item.key), store.path_for(item.key, ".bak")] + _leftovers(item.key):
		if not set_aside(path): return false
	var fresh := Session.new(definition)
	fresh.start_attempt(_p._space)
	fresh._profile_binding = _p._session_binding
	fresh.best_stars = Store.best(_next.highs.get(item.id, {}), _p._guest)
	var history := _booked(item, slot)
	for attempt: String in history: fresh._records[attempt] = history[attempt]
	if not fresh.bind_time(_p.time_profile(), Timing.Origin.FRESH): return false
	var data := store.slot_snapshot(fresh, fresh.view_state)
	Timed.normalize_snapshot(data, definition)
	var bytes := (JSON.stringify(data, "", true, true) + "\n").to_utf8_buffer()
	var local := int(_next.local) + 1
	if not _step(): return false
	var prepared := _files._prepare_reference(fresh, _files._expected(fresh, local, bytes, true))
	if prepared.error != OK or not _forget_recent(definition) or not _remove(store.path_for(item.key, ".tmp")) \
			or not _install(item.key, bytes) or not _remove(store.path_for(item.key, ".bak")) or not _tidy(item.key):
		return false
	Store.remember(_next.highs, data, _p._guest)
	_next.local = local
	_next.carried = true
	_next.slots[item.id] = {"local": local, "primary": prepared.reference, "backup": null,
		"digest": JSON.stringify(Protocol.progress(data, _p._space), "", true, true).sha256_text()}
	Profile.TimeBasis.prune(_next, item.id)
	resets[item.id] = true
	return true

## The pair the journal names holds every booked result. Only without its
## Primary archive do all readable archives of the sheet count. The open
## attempt of the earlier raster never becomes a result.
func _booked(item: Dictionary, slot: Dictionary) -> Dictionary:
	var named: Array = []
	if slot.get("primary") != null and not _files.stored_time(slot.primary).is_empty():
		for role: String in ["primary", "backup"]:
			if slot[role] != null and not _files.stored_time(slot[role]).is_empty(): named.append(_files._path(slot[role]).get_file())
	var found := records(item.key, item.definition, named)
	var typed: Dictionary = _next.highs.get(item.id, {}).get("typed", {})
	for attempt: String in found.keys():
		if typed.has(attempt) and typed[attempt].completion_uses == null: found.erase(attempt)
	return found

## The marker to continue names a raster that no longer exists.
func _forget_recent(definition: Dictionary) -> bool:
	_p._recent.load_record()
	var record: Dictionary = _p._recent.record
	if record.get("id") != definition.id or int(record.get("revision", 0)) >= int(definition.revision): return true
	return _step() and _p._recent.clear_matching(str(definition.id))
