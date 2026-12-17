extends "res://model/time_archive_store.gd"
## Short-lived view of one locked AccountProfile transaction.
const Store = preload("res://model/account_save_store.gd")
const Definition = preload("res://model/definition.gd")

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

func valid_image(state: Dictionary) -> bool:
	var generations := {}
	var latest := 0
	for id: String in state.slots:
		var slot: Dictionary = state.slots[id]
		var key := _profile._store.key_for_definition(id)
		if key.is_empty() or not slot.has_all(["primary", "backup"]): return false
		var revision := int(Definition.load_fixture(key).get("revision", 0))
		if not _valid_reference(slot.primary, id, revision) or slot.primary.generation != slot.local:
			return false
		if not state.highs.get(id, {}).get("typed", {}).has(slot.primary.binding.attempt): return false
		if slot.backup != null:
			if not _valid_reference(slot.backup, id, revision) or slot.backup.generation >= slot.local \
					or slot.backup.binding != slot.primary.binding or slot.backup.primary_sha256 == slot.primary.primary_sha256:
				return false
		for ref: Variant in [slot.primary, slot.backup]:
			if ref == null: continue
			if generations.has(ref.generation): return false
			generations[ref.generation] = id
		latest = maxi(latest, int(slot.local))
	if latest != state.local or state.highs.size() != state.slots.size(): return false
	for entry: Dictionary in state.entries.values():
		var slot: Dictionary = state.slots.get(entry.id, {})
		if entry.operation != "snapshot" or entry.status != "pending" or slot.is_empty() \
				or entry.local > slot.local or generations.get(entry.local, entry.id) != entry.id \
				or entry.value.attempt.id != slot.primary.binding.attempt:
			return false
	# Only local snapshots and preparing an immutable request are enabled.
	if _profile._guest and not state.entries.is_empty(): return false
	if state.sequence != 0 or not state.receipt.is_empty() or not state.abandon.is_empty() \
			or not state.revisions.is_empty() or not state.archive.is_empty(): return false
	var intent: Dictionary = state.intent
	if intent.is_empty(): return true
	if intent.operation != "snapshot" or intent.has("received_revision"): return false
	var key := _profile._store.key_for_definition(intent.id)
	normalize_snapshot(intent.value, Definition.load_fixture(key))
	if (JSON.stringify(intent.value, "", true, true) + "\n").sha256_text() != intent.primary_sha256: return false
	var target: Variant = intent.get("time")
	var prior: Dictionary = state.slots.get(intent.id, {})
	return _valid_reference(target, intent.id, int(intent.value.definition_revision)) \
		and target.generation == intent.local and target.primary_sha256 == intent.primary_sha256 \
		and target.binding.attempt == intent.value.attempt.id and intent.value.definition_id == intent.id \
		and (prior.is_empty() or prior.primary.binding == target.binding)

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

func _restore_bytes(bytes: PackedByteArray, definition: Dictionary, ref: Dictionary, clock: Timing.Clock) -> Dictionary:
	var parsed := _profile._store._parse_bytes(bytes, definition)
	if parsed.status != "valid": return {"status": "error", "error": "Spielstand ungültig."}
	var session := Session.new(definition)
	Store.apply(parsed.data, session)
	session._profile_binding = _profile._session_binding
	session._time_profile = _profile.time_profile()
	session.slot_generation = int(ref.generation)
	var error := restore(session, session.slot_generation, bytes, ref, clock)
	if error != OK:
		return {"status": "time_error", "time_error": error, "error": "Zeitarchiv fehlt oder passt nicht zum Spielstand."}
	# A later completion can improve the profile best. Never graft its
	# completion_uses onto an earlier, still open Backup.
	session.best_stars = maxi(session.best_stars, Store.best(_profile._store.highs.get(definition.id, {}), _profile._guest))
	return {"session": session, "data": parsed.data}

func _matches(path: String, definition: Dictionary, ref: Variant) -> bool:
	if ref == null: return Store.SaveRevision.hash_file(path) == null
	return _read_session(path, definition, ref, Timing.Clock.new()).has("session")

func _matches_pairs(key: String, primary: Variant, backup: Variant) -> bool:
	var store := _profile._store
	if not _profile._safe_slot(key) or Store.SaveRevision.pending(store, key): return false
	var definition := Definition.load_fixture(key)
	return _matches(store.path_for(key), definition, primary) \
		and _matches(store.path_for(key, ".bak"), definition, backup)

func matches_slot(key: String, primary: Variant, backup: Variant) -> bool:
	return _matches_pairs(key, primary, backup) \
		and Store.SaveRevision.hash_file(_profile._store.path_for(key, ".tmp")) == null

# Keep the durable intent until its verified temp is gone. An interruption
# before the journal update then leaves the same cancellable intent.
func discard_unpublished_candidate() -> bool:
	if not _profile._journal.locked or _profile._state.intent.is_empty(): return false
	var entry: Dictionary = _profile._state.intent
	var prior: Dictionary = _profile._state.slots.get(entry.id, {})
	var key := _profile._store.key_for_definition(entry.id)
	if not rotates(prior, entry) or not _matches_pairs(key, prior.get("primary"), prior.get("backup")):
		return false
	var bytes := (JSON.stringify(entry.value, "", true, true) + "\n").to_utf8_buffer()
	if not _restore_bytes(bytes, Definition.load_fixture(key), entry.time, Timing.Clock.new()).has("session"):
		return false
	var path := _profile._store.path_for(key, ".tmp")
	var digest: Variant = Store.SaveRevision.hash_file(path)
	if digest == null: return true
	if digest != entry.primary_sha256: return false
	return DirAccess.remove_absolute(path) == OK and Store.SaveRevision.hash_file(path) == null

func stage(key: String, session: Session, entry: Dictionary, bytes: PackedByteArray) -> bool:
	var prior: Dictionary = _profile._state.slots.get(entry.id, {})
	if not prior.is_empty() and prior.primary.binding.attempt != session.attempt_id: return false
	if not matches_slot(key, prior.get("primary"), prior.get("backup")): return false
	var result := prepare(session, entry.local, bytes, entry.value.view)
	if result.error != OK: return false
	entry.time = result.reference
	return true

func load_slot(key: String, definition: Dictionary, clock: Timing.Clock) -> Dictionary:
	var store := _profile._store
	var slot: Dictionary = _profile._state.slots.get(definition.id, {})
	var chosen := store.load_slot(definition, false)
	if chosen.status == "fresh" and slot.is_empty(): return chosen
	if chosen.status == "error": return chosen
	var recovered: bool = chosen.status == "recovered"
	var ref: Variant = slot.get("backup" if recovered else "primary")
	if ref == null:
		return {"status": "error", "error": "Spielstand und Journal widersprechen sich."}
	var path := store.path_for(key, ".bak" if recovered else ".json")
	var result := _read_session(path, definition, ref, clock)
	if not result.has("session"): return result
	if not recovered:
		var progress := Protocol.progress(result.data, Protocol.PRECAMPAIGN)
		if JSON.stringify(progress, "", true, true).sha256_text() != slot.digest:
			return {"status": "error", "error": "Fortschritt und Journal widersprechen sich."}
	result.status = chosen.status
	result.error = chosen.get("error", "")
	result.data.performance = {"best_stars": result.session.best_stars, "ever_solved": result.session.best_stars > 0}
	return result
