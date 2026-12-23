extends "res://model/time_archive_store.gd"
## Short-lived view of one locked AccountProfile transaction.
const Store = preload("res://model/account_save_store.gd")
const Definition = preload("res://model/definition.gd")
const TimeArchive = preload("res://model/time_archive.gd")
## Archive or slot errors that prove damage. Any other read error proves nothing.
const DAMAGE: Array[Error] = [ERR_FILE_NOT_FOUND, ERR_FILE_CORRUPT, ERR_INVALID_DATA]

# Wire time (v4) of the verified target and of its predecessor, set by matches_target.
var target_time := {}
var prior_time := {}

## The v4 projection of a verified session: confirmed absolute time, never a delta.
static func wire_time(session: Session) -> Dictionary:
	var result := _open_time(session.attempt_id)
	var state := session.timing.checkpoint() if session.timing != null else {}
	return _wire(result, state, session._records.get(session.attempt_id, {}))

static func _wire(result: Dictionary, state: Dictionary, record: Dictionary) -> Dictionary:
	if not state.is_empty():
		for key: String in ["started", "incomplete", "start_unix", "active_ms"]: result[key] = state[key]
		return result
	if record.is_empty():
		result.merge({"status": "unknown", "active_ms": null}, true)
		return result
	for key: String in ["incomplete", "start_unix", "active_ms", "end_unix"]: result[key] = record[key]
	result.status = "measured"
	result.started = true
	return result

static func _open_time(attempt: String) -> Dictionary:
	return {"attempt_id": attempt, "status": "open", "started": false, "incomplete": false,
		"start_unix": null, "active_ms": 0, "end_unix": null}

## The same projection from the exact archive a reference names, without the
## definition of its raster. Empty if that archive is missing or damaged.
func stored_time(ref: Variant) -> Dictionary:
	if ref == null: return {}
	var file := _read(_path(ref))
	if file.error != OK or _digest(file.bytes) != ref.archive_sha256: return {}
	var archive := TimeArchive.decode(file.bytes)
	if archive.get("binding") != ref.binding: return {}
	var attempt: String = ref.binding.attempt
	var own := {}
	for record: Variant in archive.records:
		if not TimeArchive._valid_record(record, ref.binding): return {}
		if record.binding.attempt == attempt: own = record
	var point: Variant = archive.get("checkpoint")
	if point != null and not Timing.valid_checkpoint(point, ref.binding): return {}
	return _wire(_open_time(attempt), point if point != null else {}, own)

## The reference that names the sheet's raster revision, or null: neither side
## of the sheet is proven (ZEIT-BESTAND-B) and its files decide at the open.
static func base(slot: Dictionary) -> Variant:
	return slot.get("primary") if slot.get("primary") != null else slot.get("backup")

## Archive bytes for a received server state. Local records are kept and the
## service's completions are its final attribution. The open clock resumes paused.
static func received_archive(adopted: Session, profile: String, record: Dictionary, local: Session) -> PackedByteArray:
	var binding := adopted._time_binding(profile)
	if binding.is_empty(): return PackedByteArray()
	var records: Dictionary[String, Dictionary] = {}
	for id: String in local._records:
		records[id] = local._records[id].duplicate(true)
	for item: Dictionary in record.completions:
		if int(item.definition_revision) > binding.revision: continue
		var known := binding.duplicate()
		known.revision = int(item.definition_revision)
		known.attempt = item.attempt_id
		records[item.attempt_id] = {"binding": known, "first_solution": item.first_solution,
			"incomplete": item.incomplete, "start_unix": null if item.start_unix == null else int(item.start_unix),
			"active_ms": int(item.active_ms), "end_unix": int(item.end_unix), "checks": int(item.checks),
			"reveals": int(item.reveals), "stars": int(item.stars)}
	var time: Variant = record.time
	var state := {}
	if not adopted._time_solved():
		# A local result for this attempt cannot be reopened by an older server state.
		if records.has(adopted.attempt_id) or (time != null and time.status != "open"): return PackedByteArray()
		state = {"binding": binding, "started": false, "start_unix": null, "incomplete": false, "active_ms": 0}
		if time != null:
			state.merge({"started": time.started, "incomplete": time.incomplete, "active_ms": int(time.active_ms),
				"start_unix": null if time.start_unix == null else int(time.start_unix)}, true)
		if not state.started and adopted._has_work():
			# Work without a known start (a v3 writer): only the remainder can be measured.
			state.merge({"started": true, "incomplete": true, "start_unix": null}, true)
	elif records.has(adopted.attempt_id):
		# Counts follow the adopted frozen basis. The service already assigned them from it.
		var uses: Array = adopted.completion_uses.values()
		var own: Dictionary = records[adopted.attempt_id]
		own.checks = uses.count("check")
		own.reveals = uses.count("reveal")
		own.stars = Protocol.stars_for(uses.size())
	elif time != null and time.status == "measured":
		return PackedByteArray()
	return TimeArchive.encode(TimeArchive.document(binding, state, records))

# The single outstanding v6 publication owns at most one displaced file.
# Restart has no such proof, even when it finishes an interrupted intent.
class Retirement:
	var owner: RefCounted
	var root: String
	var digest: String
	var id: String
	var version: int
	var reference: Dictionary
	var target_slot: Dictionary

	func _init(profile: Profile, sheet: String, old: Dictionary) -> void:
		owner = profile._session_binding
		root = profile._root
		digest = profile._journal.digest
		id = sheet
		version = profile._state.local
		reference = old.duplicate(true)
		target_slot = profile._state.slots[id].duplicate(true)

func retire_confirmed() -> Error:
	var candidate := _profile._retirement
	if candidate == null or not _profile.locally_confirmed(candidate.version): return ERR_UNAUTHORIZED
	var journal := _profile._journal
	var state := _profile._state
	if not journal.locked or not _profile._timed or _profile._space != Protocol.PRECAMPAIGN \
			or candidate.owner != _profile._session_binding or candidate.root != _root or _root != _profile._root \
			or journal.path != _root.path_join("journal.json") or state.context != _profile._context \
			or not state.intent.is_empty() or state.local != candidate.version \
			or journal.digest != candidate.digest or FileAccess.get_sha256(journal.path) != candidate.digest:
		return ERR_INVALID_DATA
	var slot: Dictionary = state.slots.get(candidate.id, {})
	var old := candidate.reference
	if slot != candidate.target_slot or slot.get("local") != candidate.version or old in [slot.primary, slot.backup] \
			or not _valid_reference(old, candidate.id, slot.primary.binding.revision) \
			or old.generation >= candidate.version:
		return ERR_INVALID_DATA
	# References bind the sheet and generation. No other sheet can name this
	# file in the pinned journal image. Only re-read this sheet's two pairs.
	var key := _profile._store.key_for_definition(candidate.id)
	if key.is_empty(): return ERR_INVALID_DATA
	var pairs := _pairs(key, slot.primary, slot.backup)
	if pairs.is_empty(): return ERR_FILE_CORRUPT
	var path := _path(old)
	var file := _read(path)
	if file.error == ERR_FILE_NOT_FOUND: return OK
	if file.error != OK: return file.error
	if _digest(file.bytes) != old.archive_sha256: return ERR_FILE_CORRUPT
	# Even a displaced Backup must not be the last copy of any result.
	var archive := Session.TimeArchive.decode(file.bytes)
	if archive.get("binding") != old.binding: return ERR_FILE_CORRUPT
	var target: Session = pairs.primary.session
	for record: Dictionary in archive.records:
		if target._records.get(record.binding.attempt) != record: return ERR_INVALID_DATA
	if not Recent.safe_file(path): return ERR_FILE_BAD_PATH
	if _profile._store.fail_step == "time_remove": return ERR_FILE_CANT_WRITE
	if OS.get_name() == "Windows":
		var publisher := Recent.windows_publisher()
		if publisher == null or not publisher.clear(path, old.archive_sha256): return ERR_FILE_CANT_WRITE
	elif FileAccess.get_sha256(path) != old.archive_sha256 or DirAccess.remove_absolute(path) != OK:
		return ERR_FILE_CANT_WRITE
	return OK if Store.SaveRevision.hash_file(path) == null else ERR_FILE_CANT_WRITE

func _valid_reference(ref: Variant, id: String, revision: int) -> bool:
	if not ref is Dictionary or ref.size() != 5 or ref.get("format") != FORMAT \
			or not Protocol.count(ref.get("generation"), 1) \
			or not Protocol.matches(ref.get("archive_sha256"), "\\A[0-9a-f]{64}\\z") \
			or not Protocol.matches(ref.get("primary_sha256"), "\\A[0-9a-f]{64}\\z"):
		return false
	var binding: Variant = ref.get("binding")
	return binding is Dictionary and binding.size() == 5 and binding.get("profile") == _profile.time_profile() \
		and binding.get("space") == Protocol.PRECAMPAIGN and binding.get("puzzle") == id \
		and Protocol.count(binding.get("revision"), 1) and binding.revision == revision \
		and Protocol.uuid(binding.get("attempt"))

# JSON.parse yields doubles even for indices. Use stable v3 bytes across
# restarts, including the original definition revision and real coordinates.
static func normalize_snapshot(data: Dictionary, definition: Dictionary) -> void:
	var center: Array = data.view.center
	Profile.Journal.normalize_integers(data)
	data.view.center = [float(center[0]), float(center[1])]
	data.definition_revision = definition.revision

## The journal rules never name the current raster. A sheet whose raster has
## changed since, or whose puzzle left the registry, keeps its references;
## time_settle.gd brings it to the current raster after the open. "carried"
## marks an image that a migration, a raster change or a recovery took over:
## its queue and ledger can hold attempts without a slot of their own.
func valid_image(state: Dictionary) -> bool:
	if not state.get("carried") is bool: return false
	var generations := {}
	var latest := 0
	for id: String in state.slots:
		var slot: Dictionary = state.slots[id]
		if not slot.has_all(["primary", "backup"]): return false
		latest = maxi(latest, int(slot.local))
		var named: Variant = base(slot)
		if slot.primary == null and not state.carried: return false
		if named == null: continue
		if not named is Dictionary or not named.get("binding") is Dictionary or not Protocol.count(named.binding.get("revision"), 1):
			return false
		var typed: Dictionary = state.highs.get(id, {}).get("typed", {})
		for ref: Variant in [slot.primary, slot.backup]:
			if ref == null: continue
			if not _valid_reference(ref, id, int(named.binding.revision)) or not typed.has(ref.binding.attempt) \
					or generations.has(ref.generation):
				return false
			generations[ref.generation] = ref.binding
		if slot.primary != null and slot.primary.generation != slot.local: return false
		if slot.backup != null and slot.backup.generation >= slot.local: return false
	# A conflict decision of an account uses a local number without a slot,
	# so the counter can exceed the newest slot generation.
	if latest > state.local or (not state.carried and state.highs.size() != state.slots.size()): return false
	if _profile._guest:
		# A guest has no queue. It keeps the bytes that v5 archived.
		if state.sequence != 0 or (not state.carried and not state.archive.is_empty()): return false
		for field: String in ["entries", "request", "receipt", "abandon", "revisions"]:
			if not state[field].is_empty(): return false
	elif _synced(state):
		if not _valid_receipt(state.receipt) or not _valid_synced_queue(state, generations): return false
	elif not _valid_queue(state, generations): return false
	var intent: Dictionary = state.intent
	if intent.is_empty(): return true
	if intent.operation != "snapshot" or (intent.has("received_revision") and (_profile._guest or intent.has("previous_attempt"))):
		return false
	var key := _profile._store.key_for_definition(intent.id)
	normalize_snapshot(intent.value, {"revision": float(intent.value.definition_revision)})
	if (JSON.stringify(intent.value, "", true, true) + "\n").sha256_text() != intent.primary_sha256: return false
	var target: Variant = intent.get("time")
	var prior: Dictionary = state.slots.get(intent.id, {})
	if not _valid_reference(target, intent.id, int(intent.value.definition_revision)) \
			or target.generation != intent.local or target.primary_sha256 != intent.primary_sha256 \
			or target.binding.attempt != intent.value.attempt.id or intent.value.definition_id != intent.id \
			or not _valid_basis(state, intent) or (not prior.is_empty() and prior.primary == null):
		return false
	if intent.has("received_revision"): return true
	if not intent.has("previous_attempt"):
		return prior.is_empty() or prior.primary.binding == target.binding
	return _profile._changed_raster(intent) or _fresh_snapshot(key, prior, intent)

# A carried image or one that holds a receipt or a server revision follows the
# synchronized queue rules below. Before that the strict local rules apply.
static func _synced(state: Dictionary) -> bool:
	return state.carried or state.sequence != 0 or not state.receipt.is_empty() or not state.revisions.is_empty()

func _valid_receipt(receipt: Dictionary) -> bool:
	if receipt.is_empty(): return true
	return receipt.size() == 3 and receipt.get("request") is Dictionary and receipt.get("reply") is Dictionary \
		and Protocol.count(receipt.get("status")) and int(receipt.status) in [200, 409] \
		and Protocol.valid_reply(receipt.request, int(receipt.status), receipt.reply, Protocol.PRECAMPAIGN)

# Terminal entries keep their offered state until reconciliation. Pending entries
# of one sheet follow their edit line: parent is zero, the prepared request or a
# terminal predecessor. A request is always the first pending entry of its sheet.
func _valid_synced_queue(state: Dictionary, generations: Dictionary) -> bool:
	var request: Dictionary = state.request
	for key: String in state.entries:
		var entry: Dictionary = state.entries[key]
		if entry.operation in ["discard", "resolve", "restore"]:
			# A conflict decision names a server version. It carries no local time.
			if entry.has("attempt_time"): return false
			continue
		if entry.operation != "snapshot": return false
		var slot: Dictionary = state.slots.get(entry.id, {})
		var attempt: Dictionary = entry.value.attempt
		var revision := int(entry.value.definition_revision)
		var known: Dictionary = state.highs.get(entry.id, {}).get("typed", {}).get(attempt.id, {})
		if known.is_empty() or not Protocol.includes_uses(known.uses, attempt.uses): return false
		var own: Variant = generations.get(entry.local)
		if own != null and (own.puzzle != entry.id or own.attempt != attempt.id or own.revision != revision): return false
		if slot.is_empty():
			if not state.carried: return false
		elif entry.local > slot.local: return false
		# An unsent entry of an earlier raster keeps its own revision.
		var named: Variant = base(slot)
		if named != null and revision != named.binding.revision and (not state.carried or revision > named.binding.revision): return false
		if not _valid_wire(entry): return false
		if entry.status != "pending": continue
		if not request.is_empty() and entry.local < request.local and state.entries[str(request.local)].id == entry.id:
			return false
		if entry.parent_local != 0:
			var parent: Dictionary = state.entries.get(str(entry.parent_local), {})
			if parent.get("id") != entry.id or (parent.local != request.get("local") and parent.status == "pending"):
				return false
		if slot.get("primary") != null and entry.local == slot.local and attempt.id == slot.primary.binding.attempt \
				and JSON.stringify(entry.value, "", true, true).sha256_text() != slot.digest:
			return false
	return true

# Queued account snapshots carry the v4 time of their own generation.
static func _valid_wire(entry: Dictionary) -> bool:
	if not entry.has("attempt_time"): return true
	return Protocol.valid_time(entry.attempt_time, entry.value.attempt.id) \
		and (entry.attempt_time.status == "open") == (entry.value.attempt.completion_uses == null)

# Before any receipt every saved attempt still has its last pending
# projection. A prepared request may also pin an earlier one.
func _valid_basis(state: Dictionary, entry: Dictionary) -> bool:
	var request: Dictionary = state.request
	if _synced(state):
		return Protocol.count(entry.base_server_revision) and Protocol.count(entry.parent_local) and entry.parent_local < entry.local
	var parent := 0
	if not request.is_empty() and state.entries[str(request.local)].id == entry.id:
		if entry.local < request.local: return false
		if entry.local > request.local: parent = request.local
	return entry.base_server_revision == 0 and entry.parent_local == parent

func _valid_queue(state: Dictionary, generations: Dictionary) -> bool:
	var latest := {}
	var entries: Array = state.entries.values()
	entries.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.local < b.local)
	for entry: Dictionary in entries:
		var slot: Dictionary = state.slots.get(entry.id, {})
		# A device recovery offers the local state as a choice, before any receipt.
		if entry.operation != "snapshot" or entry.status not in ["pending", "recovery_choice"] or slot.is_empty() \
				or entry.local > slot.local or (entry.status == "pending" and not _valid_basis(state, entry)):
			return false
		var attempt: Dictionary = entry.value.attempt
		var known: Dictionary = state.highs[entry.id].typed.get(attempt.id, {})
		var binding: Dictionary = slot.primary.binding.duplicate()
		binding.attempt = attempt.id
		if known.is_empty() or entry.value.definition_revision != binding.revision \
				or generations.get(entry.local, binding) != binding or not _valid_wire(entry):
			return false
		if entry.local == state.request.get("local"):
			if not Protocol.includes_uses(known.uses, attempt.uses) \
					or (attempt.completion_uses != null and attempt.completion_uses != known.completion_uses):
				return false
		if not latest.has(entry.id): latest[entry.id] = {}
		var sheet: Dictionary = latest[entry.id]
		if sheet.has(attempt.id) and sheet[attempt.id].local != state.request.get("local"): return false
		sheet[attempt.id] = entry
	for id: String in state.slots:
		var sheet: Dictionary = latest.get(id, {})
		var slot: Dictionary = state.slots[id]
		if sheet.size() != state.highs[id].typed.size(): return false
		var current: Dictionary = sheet[slot.primary.binding.attempt]
		if JSON.stringify(current.value, "", true, true).sha256_text() != slot.digest: return false
		for entry: Dictionary in sheet.values():
			if entry.local > current.local or entry.value.attempt != state.highs[id].typed[entry.value.attempt.id]:
				return false
		if slot.backup != null and slot.backup.binding.attempt != slot.primary.binding.attempt:
			var previous: Dictionary = sheet[slot.backup.binding.attempt]
			if current.local < slot.backup.generation:
				# A migrated account numbers both roles above its carried v5 queue.
				if previous.local >= current.local: return false
			elif previous.local > slot.backup.generation or current.local <= slot.backup.generation: return false
	return true

func _fresh_snapshot(key: String, prior: Dictionary, entry: Dictionary) -> bool:
	if prior.is_empty() or prior.primary.binding.attempt != entry.previous_attempt: return false
	var id: String = entry.value.attempt.id
	for known: Dictionary in _profile._state.highs.values():
		if known.typed.has(id): return false
	var definition := Definition.load_fixture(key)
	var empty := Session.new(definition)
	empty.progress_space = Protocol.PRECAMPAIGN
	empty.attempt_id = id
	var expected := _profile._store.slot_snapshot(empty, empty.view_state)
	# On reopen the store's cache is populated only after image validation.
	var best := Store.best(_profile._state.highs[entry.id], _profile._guest)
	expected.performance = {"best_stars": best, "ever_solved": best > 0}
	normalize_snapshot(expected, definition)
	return entry.value == expected

# The committed slot remains in the same checksummed image throughout the
# intent. It is the entire precondition. Only a byte change rotates Primary.
static func rotates(prior: Dictionary, entry: Dictionary) -> bool:
	return prior.is_empty() or prior.primary.primary_sha256 != entry.primary_sha256

static func backup_after(prior: Dictionary, entry: Dictionary) -> Variant:
	if prior.is_empty(): return null
	return prior.primary if rotates(prior, entry) else prior.backup

func _read_session(path: String, definition: Dictionary, ref: Dictionary, clock: Timing.Clock) -> Dictionary:
	var file := _read(path)
	if file.error != OK: return {"status": "error", "error": "Spielstand nicht lesbar."}
	return _restore_bytes(file.bytes, definition, ref, clock)

func _restore_bytes(bytes: PackedByteArray, definition: Dictionary, ref: Dictionary, clock: Timing.Clock, parsed: Dictionary = {}) -> Dictionary:
	if parsed.is_empty(): parsed = _profile._store._parse_bytes(bytes, definition)
	if parsed.status != "valid": return {"status": "error", "error": "Spielstand ungültig."}
	var session := Session.new(definition)
	Store.apply(parsed.data, session)
	session._profile_binding = _profile._session_binding
	session._time_profile = _profile.time_profile()
	session.slot_generation = int(ref.generation)
	var error := restore(session, session.slot_generation, bytes, ref, clock, parsed)
	if error != OK:
		return {"status": "time_error", "time_error": error, "error": "Zeitarchiv fehlt oder passt nicht zum Spielstand."}
	# A later completion can improve the profile best. Never graft its
	# completion_uses onto an earlier, still open Backup.
	session.best_stars = maxi(session.best_stars, Store.best(_profile._store.highs.get(definition.id, {}), _profile._guest))
	return {"session": session, "data": parsed.data}

# Verify the caller against the actual confirmed Primary, including local
# history/view and frozen results. Further open time can be discarded.
func successor(key: String, live: Session) -> Session:
	if not _profile._journal.locked or not _profile._safe_slot(key): return null
	var definition := Definition.load_fixture(key)
	if live.definition != definition: return null
	var slot: Dictionary = _profile._state.slots[definition.id]
	var file := _read(_profile._store.path_for(key))
	if file.error != OK or live.export_time().is_empty(): return null
	var saved := _restore_bytes(file.bytes, definition, slot.primary, live.timing._clock)
	if not saved.has("session") or live._time_profile != _profile.time_profile() or not _profile._owns_session(live): return null
	var old: Session = saved.session
	with_ledger(old, saved.data)
	if JSON.parse_string(JSON.stringify(_profile._store.slot_snapshot(live, live.view_state), "", true, true)) \
			!= JSON.parse_string(JSON.stringify(_profile._store.slot_snapshot(old, old.view_state), "", true, true)) \
			or live.help_uses != old.help_uses or live.completion_uses != old.completion_uses:
		return null
	if live.best_stars != old.best_stars or live._records != old._records: return null
	var before := old.timing.checkpoint()
	var current := live.timing.checkpoint()
	if before.is_empty() != current.is_empty(): return null
	if not before.is_empty() and before.started:
		if not current.started or current.start_unix != before.start_unix or current.active_ms < before.active_ms:
			return null
	var fresh := Session.new(definition)
	fresh.start_attempt(Protocol.PRECAMPAIGN)
	fresh._profile_binding = _profile._session_binding
	fresh.best_stars = old.best_stars
	fresh._records = old._records.duplicate(true)
	if not fresh.bind_time(_profile.time_profile(), Timing.Origin.FRESH, live.timing._clock): return null
	return fresh

## The ledger can be ahead of the saved bytes: the service added help or a
## completion of another device, or corrected a provisional score. Like v5, the
## loaded Primary follows it. Its own measured time never changes. A completion
## that this device did not measure closes the clock as unknown.
func with_ledger(session: Session, data: Dictionary) -> void:
	var known: Dictionary = Protocol.integral(_profile._store.with_highs(data.duplicate(true)))
	if known.attempt != Protocol.integral(data.attempt):
		session.help_uses = known.attempt.uses
		session.help_count = known.attempt.help_count
		session.completion_uses = known.attempt.completion_uses
		session.completion_help_count = Protocol.completion_help(known)
		session.refresh_time_result()
	session.best_stars = known.performance.best_stars

# Read each referenced pair once. Absence is also a precondition.
func _pairs(key: String, primary: Variant, backup: Variant, allow_temp: bool = false) -> Dictionary:
	var store := _profile._store
	if not _profile._safe_slot(key) or Store.SaveRevision.pending(store, key): return {}
	if not allow_temp and Store.SaveRevision.hash_file(store.path_for(key, ".tmp")) != null: return {}
	var definition := Definition.load_fixture(key)
	var pairs := {"primary": {}, "backup": {}}
	for role: String in pairs:
		var path := store.path_for(key, ".json" if role == "primary" else ".bak")
		var ref: Variant = primary if role == "primary" else backup
		if ref == null:
			if Store.SaveRevision.hash_file(path) != null: return {}
		else:
			var result := _read_session(path, definition, ref, Timing.Clock.new())
			if not result.has("session"): return {}
			pairs[role] = result
	return pairs

func _valid_transition(key: String, prior: Dictionary, entry: Dictionary, old: Dictionary, target: Session) -> bool:
	if prior.is_empty(): return not entry.has("previous_attempt")
	var progress := Protocol.progress(old.data, Protocol.PRECAMPAIGN)
	if JSON.stringify(progress, "", true, true).sha256_text() != prior.digest: return false
	var previous: Session = old.session
	if entry.has("received_revision"):
		if entry.has("previous_attempt") or _profile._guest: return false
		for id: String in previous._records:
			if not target._records.has(id): return false
		return true
	if entry.has("previous_attempt"):
		var checkpoint := target.timing.checkpoint()
		# The predecessor as the ledger completes it, see with_ledger.
		var known: Dictionary = Protocol.integral(_profile._store.with_highs(old.data.duplicate(true)))
		return _fresh_snapshot(key, prior, entry) and not checkpoint.is_empty() and not checkpoint.started \
			and known.attempt == Protocol.integral(_profile._state.highs[entry.id].typed[entry.previous_attempt]) \
			and Protocol.integral(entry.value.performance) == known.performance and _same_results(previous, target)
	if target.attempt_id != previous.attempt_id: return false
	# A regular save may append a first completion for this UUID only.
	return _same_results(previous, target)

# Every result stays. The effective frozen help can correct the counts of the
# predecessor's own result (refresh_time_result), never its time.
static func _same_results(previous: Session, target: Session) -> bool:
	var retained := target._records.duplicate()
	var own: String = previous.attempt_id
	if not previous._time_solved(): retained.erase(own)
	elif retained.has(own) and previous._records.has(own):
		retained[own] = retained[own].duplicate()
		for field: String in ["checks", "reveals", "stars"]: retained[own][field] = previous._records[own][field]
	return retained == previous._records

func matches_target(key: String, prior: Dictionary, entry: Dictionary) -> bool:
	var pairs := _pairs(key, entry.time, backup_after(prior, entry))
	if pairs.is_empty(): return false
	# Rotation puts the predecessor in Backup. An identical-byte save
	# needs its old archive with the same Primary bytes.
	var old: Dictionary = pairs.backup
	if not rotates(prior, entry):
		old = _read_session(_profile._store.path_for(key), Definition.load_fixture(key), prior.primary, Timing.Clock.new())
		if not old.has("session"): return false
	if not _valid_transition(key, prior, entry, old, pairs.primary.session): return false
	# Sample the restored, paused target. The live clock may already be ahead.
	_profile._time_bases[entry.id] = pairs.primary.session.timing.checkpoint()
	target_time = wire_time(pairs.primary.session)
	prior_time = wire_time(old.session) if old.has("session") else {}
	return true

# Keep the durable intent until its verified temp is gone. An interruption
# before the journal update then leaves the same cancellable intent.
func discard_unpublished_candidate() -> bool:
	if not _profile._journal.locked or _profile._state.intent.is_empty(): return false
	var entry: Dictionary = _profile._state.intent
	var prior: Dictionary = _profile._state.slots.get(entry.id, {})
	var key := _profile._store.key_for_definition(entry.id)
	if not rotates(prior, entry): return false
	var pairs := _pairs(key, prior.get("primary"), prior.get("backup"), true)
	if pairs.is_empty(): return false
	var bytes := (JSON.stringify(entry.value, "", true, true) + "\n").to_utf8_buffer()
	var target := _restore_bytes(bytes, Definition.load_fixture(key), entry.time, Timing.Clock.new())
	if not target.has("session") or not _valid_transition(key, prior, entry, pairs.primary, target.session): return false
	var path := _profile._store.path_for(key, ".tmp")
	var digest: Variant = Store.SaveRevision.hash_file(path)
	if digest == null: return true
	if digest != entry.primary_sha256: return false
	return DirAccess.remove_absolute(path) == OK and Store.SaveRevision.hash_file(path) == null

# Restart inside the slot writer's rotation. Only two states between its
# renames are resumable: the old Backup already removed, or the predecessor
# already moved to Backup. Each step first proves the committed predecessor
# and the exact prepared target again, then rereads the actual files. Any
# contradiction stops without touching a file. Absence means a true absence.
func resume_rotation() -> bool:
	var entry: Dictionary = _profile._state.intent
	if not _profile._journal.locked or entry.get("operation") != "snapshot": return false
	var prior: Dictionary = _profile._state.slots.get(entry.id, {})
	if prior.is_empty() or not rotates(prior, entry): return false
	var key := _profile._store.key_for_definition(entry.id)
	for _step: int in 2:
		var found := _rotation_state(key, prior, entry)
		if found.is_empty(): return false
		var store := _profile._store
		if found == "installed": return true
		var source := store.path_for(key, ".json" if found == "dropped" else ".tmp")
		var target := store.path_for(key, ".bak" if found == "dropped" else ".json")
		if DirAccess.rename_absolute(store._absolute(source), store._absolute(target)) != OK: return false
		if found == "dropped" and store.fail_step == "resume_rotation": return false
	return _rotation_state(key, prior, entry) == "installed"

func _rotation_state(key: String, prior: Dictionary, entry: Dictionary) -> String:
	var journal := _profile._journal
	var store := _profile._store
	if not journal.locked or FileAccess.get_sha256(journal.path) != journal.digest \
			or _profile._state.intent != entry or not _profile._safe_slot(key) \
			or Store.SaveRevision.pending(store, key):
		return ""
	var old: String = prior.primary.primary_sha256
	var primary: Variant = Store.SaveRevision.hash_file(store.path_for(key))
	var backup: Variant = Store.SaveRevision.hash_file(store.path_for(key, ".bak"))
	var temporary: Variant = Store.SaveRevision.hash_file(store.path_for(key, ".tmp"))
	if temporary == null and primary == entry.primary_sha256 and backup == old: return "installed"
	var found := ""
	if primary == old and backup == null and prior.backup != null: found = "dropped"
	elif primary == null and backup == old: found = "moved"
	if found.is_empty() or temporary != entry.primary_sha256: return ""
	var definition := Definition.load_fixture(key)
	var file := _read(store.path_for(key, ".tmp"))
	var exact := (JSON.stringify(entry.value, "", true, true) + "\n").to_utf8_buffer()
	if file.error != OK or file.bytes != exact: return ""
	var target := _restore_bytes(exact, definition, entry.time, Timing.Clock.new())
	var path := store.path_for(key, ".json" if found == "dropped" else ".bak")
	var before := _read_session(path, definition, prior.primary, Timing.Clock.new())
	if not target.has("session") or not before.has("session") \
			or not _valid_transition(key, prior, entry, before, target.session):
		return ""
	return found

func stage(key: String, session: Session, entry: Dictionary, bytes: PackedByteArray) -> bool:
	var prior: Dictionary = _profile._state.slots.get(entry.id, {})
	var pairs := _pairs(key, prior.get("primary"), prior.get("backup"))
	if pairs.is_empty() or not _valid_transition(key, prior, entry, pairs.primary, session): return false
	var result := prepare(session, entry.local, bytes, entry.value.view)
	if result.error != OK: return false
	entry.time = result.reference
	return true

## One side of a slot, read and validated once for the whole load, with its
## bytes and the read error. The status words are those of the store.
func _look(path: String, definition: Dictionary) -> Dictionary:
	var file := _read(path)
	if file.error != OK:
		return {"status": "missing" if file.error == ERR_FILE_NOT_FOUND else "invalid", "read": file.error, "error": "Datei nicht lesbar."}
	var parsed := _profile._store._parse_bytes(file.bytes, definition)
	parsed.read = OK
	parsed.bytes = file.bytes
	return parsed

func load_slot(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	var store := _profile._store
	var slot: Dictionary = _profile._state.slots.get(definition.id, {})
	var files := {"primary": _look(store.path_for(key), definition), "backup": _look(store.path_for(key, ".bak"), definition)}
	var chosen := store.load_slot(definition, false, files)
	if chosen.status == "fresh" and slot.is_empty(): return chosen
	if chosen.status == "error": return chosen
	var recovered: bool = chosen.status == "recovered"
	var ref: Variant = slot.get("backup" if recovered else "primary")
	if ref == null:
		return {"status": "error", "error": "Spielstand und Journal widersprechen sich."}
	var file: Dictionary = files.backup if recovered else files.primary
	if file.read != OK: return {"status": "error", "error": "Spielstand nicht lesbar."}
	var result := _restore_bytes(file.bytes, definition, ref, clock, file)
	if not result.has("session"): return result
	if not recovered:
		var progress := Protocol.progress(result.data, Protocol.PRECAMPAIGN)
		if JSON.stringify(progress, "", true, true).sha256_text() != slot.digest:
			return {"status": "error", "error": "Fortschritt und Journal widersprechen sich."}
		_profile._time_bases[definition.id] = result.session.timing.checkpoint()
		with_ledger(result.session, result.data)
	result.status = chosen.status
	result.error = chosen.get("error", "")
	# Every save needs the whole Backup pair, not only a readable slot file.
	# Name an unusable one here, so that the card offers its renewal.
	if result.status == "loaded" and _profile._state.intent.is_empty() \
			and backup_state(key, definition, slot, files.backup) not in ["none", "valid"]:
		result.status = "backup_invalid"
		result.error = "Primärstand geladen; Backup unbrauchbar und Speichern bis zur bewussten Erneuerung gesperrt."
	# The page shows the raster change once, like the v5 reset.
	if result.status == "loaded" and _profile._raster_resets.has(definition.id):
		result.status = "fresh"
		result.revision_reset = true
	result.data.performance = {"best_stars": result.session.best_stars, "ever_solved": result.session.best_stars > 0}
	return result

## The Backup side of a sheet as every save requires it: "none", "valid",
## "unusable" (proven: slot file or archive missing or damaged, or a file the
## journal does not name) or "unproven" for any other read error.
func backup_state(key: String, definition: Dictionary, slot: Dictionary, file: Dictionary = {}) -> String:
	if file.is_empty(): file = _look(_profile._store.path_for(key, ".bak"), definition)
	if slot.backup == null: return "none" if file.status == "missing" else "unusable"
	if file.read != OK: return "unusable" if file.read in DAMAGE else "unproven"
	var pair := _restore_bytes(file.bytes, definition, slot.backup, Timing.Clock.new(), file)
	if pair.has("session"): return "valid"
	return "unusable" if pair.get("time_error", ERR_INVALID_DATA) in DAMAGE else "unproven"

## ZEIT-HÄRTUNG-B: remove proven orphan archives at fixed points only: the
## first confirmed open after a migration and every confirmed open. Under
## the writer lock, with no open intent and no outstanding retirement. A file
## is proven when no slot names it, it belongs to this profile and a current
## sheet, and every result it holds is still in that sheet's pair. Anything
## else stays, with its reason in the report. Recovery never calls this.
func sweep_orphans() -> Dictionary:
	var report := {"removed": [], "kept": {}}
	var state: Dictionary = _profile._state
	var journal := _profile._journal
	if not journal.locked or not _profile._timed or not state.intent.is_empty() or _profile._retirement != null \
			or _root != _profile._root or FileAccess.get_sha256(journal.path) != journal.digest:
		report.kept["*"] = "busy"
		return report
	var directory := _root.path_join("time-archives")
	if not DirAccess.dir_exists_absolute(directory): return report
	var referenced := {}
	for id: String in state.slots:
		for ref: Variant in [state.slots[id].primary, state.slots[id].backup]:
			if ref != null: referenced[_path(ref).get_file()] = true
	var sheets := {}
	for name: String in DirAccess.get_files_at(directory):
		if referenced.has(name): continue
		var path := directory.path_join(name)
		var checked := _orphan(path, name, state, sheets)
		if checked.reason == "":
			checked.reason = _remove_exact(path, checked.sha256)
		if checked.reason == "": report.removed.append(name)
		else: report.kept[name] = checked.reason
	return report

func _orphan(path: String, name: String, state: Dictionary, sheets: Dictionary) -> Dictionary:
	var temporary := Protocol.matches(name, "\\A[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.tmp\\z")
	if not temporary and not Protocol.matches(name, "\\A[0-9a-f]{64}\\.json\\z"): return {"reason": "unknown"}
	var file := _read(path)
	if file.error != OK: return {"reason": "unreadable"}
	var sha := _digest(file.bytes)
	# A temporary file only lives inside one locked publication.
	if temporary: return {"reason": "", "sha256": sha}
	var archive := TimeArchive.decode(file.bytes)
	var binding: Variant = archive.get("binding")
	if not binding is Dictionary: return {"reason": "invalid"}
	if binding.get("profile") != _profile.time_profile() or binding.get("space") != Protocol.PRECAMPAIGN:
		return {"reason": "foreign"}
	var slot: Dictionary = state.slots.get(binding.get("puzzle"), {})
	if slot.is_empty(): return {"reason": "no_slot"}
	# Another raster: its results live on in the pair, its open time only here.
	if base(slot) == null: return {"reason": "pair"}
	if binding.get("revision") != base(slot).binding.revision: return {"reason": "revision"}
	if not sheets.has(binding.puzzle):
		var key := _profile._store.key_for_definition(binding.puzzle)
		sheets[binding.puzzle] = {} if key.is_empty() else _pairs(key, slot.primary, slot.backup)
	var pairs: Dictionary = sheets[binding.puzzle]
	if pairs.is_empty(): return {"reason": "pair"}
	for record: Dictionary in archive.records:
		var attempt: String = record.binding.attempt
		var kept := false
		for role: String in ["primary", "backup"]:
			var pair: Dictionary = pairs[role]
			if not pair.is_empty() and _superseded(record, pair.session._records.get(attempt)): kept = true
		if not kept: return {"reason": "results"}
	return {"reason": "", "sha256": sha}

## The same result, or the same completion after the service's time was counted
## in (time_rebase.gd): incomplete and never smaller.
static func _superseded(record: Dictionary, current: Variant) -> bool:
	if current == record: return true
	return current is Dictionary and current.binding == record.binding and current.end_unix == record.end_unix \
		and current.incomplete and current.active_ms >= record.active_ms

func _remove_exact(path: String, sha256: String) -> String:
	if not Recent.safe_file(path) or _profile._store.fail_step == "time_sweep": return "remove_failed"
	if OS.get_name() == "Windows":
		var publisher := Recent.windows_publisher()
		if publisher == null or not publisher.clear(path, sha256): return "remove_failed"
	elif FileAccess.get_sha256(path) != sha256 or DirAccess.remove_absolute(path) != OK:
		return "remove_failed"
	return "" if Store.SaveRevision.hash_file(path) == null else "remove_failed"
