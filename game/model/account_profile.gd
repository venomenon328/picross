extends RefCounted
## Native, explicitly opened account context. B2 supplies authenticated bindings and transport.
const Messages = preload("res://model/account_messages.gd")
const Store = preload("res://model/account_save_store.gd")
const Recent = preload("res://model/recent_puzzle.gd")
const Journal = preload("res://model/sync_journal.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Session = preload("res://model/session.gd")
const Definition = preload("res://model/definition.gd")
const Timed = preload("res://model/time_journal.gd")
const TimedHelp = preload("res://model/timed_help.gd")
const Timing = preload("res://model/attempt_time.gd")
const TimeTest = preload("res://model/time_test_mode.gd")
const CampaignTest = preload("res://model/campaign_test_mode.gd")
const Repair = preload("res://model/time_repair.gd")
const TimeBasis = preload("res://model/time_basis.gd")
const CampaignChoices = preload("res://model/campaign_choices.gd")
const ROOT = "user://p1/accounts"
var _timed := false
var _migration_result := ""
var _writer_ref: WeakRef
# The verified Primary checkpoint, usable as a baseline only after confirmation.
var _time_bases := {}
var _space := ""
var _session_binding := RefCounted.new()
var _guest := false
var _checkpoint_seen := false
var _timed_help: TimedHelp
var _retirement: Timed.Retirement
var _cleanup_failure := {}
## ZEIT-HÄRTUNG-B: one orphan sweep per open, once the open is confirmed.
var _sweep_due := false
var _sweep_report := {}
## ZEIT-BESTAND-B: sheets this open started anew because of their raster, until
## the page has read them once.
var _raster_resets := {}
## ZEIT-HÄRTUNG-B: fallback notices per sheet ID until the next load.
var _time_notices := {}
var _pending_help := {}
var _pending_attempt := {}
var _store: Store
var _recent: Recent
var _journal: Journal
var _state: Dictionary = {}
var _context: Dictionary = {}
var _durable: Dictionary = {}
var _awaiting: Dictionary = {}
var _blocked := "blocked.closed"
var _last_error := ""
var _adapter: RefCounted
var _root := ""
var _barrier := {}
var _barrier_error := false
var _choices: CampaignChoices

func open_space(space: String, server: String, account: String, device: String, generation: String, initialize: bool = false, adapter: RefCounted = null, timed: bool = false) -> bool:
	if not Protocol.space_id(space) or not _context.is_empty(): return false
	if timed and space != Protocol.PRECAMPAIGN: return false
	_timed = timed
	_space = space
	return open(server, account, device, generation, initialize, adapter)

func open_guest(space: String, initialize: bool = false, adapter: RefCounted = null, timed: bool = false) -> bool:
	if not _context.is_empty() or not Protocol.space_id(space): return false
	_guest = true
	# Guest identity is local and stable. It never authenticates or prepares requests.
	var local_id := "00000000-0000-4000-8000-000000000000"
	return open_space(space,"https://guest.invalid",local_id,local_id,local_id,initialize,adapter,timed)

func _profile_base() -> String:
	if CampaignTest.active(): return CampaignTest.base()
	return TimeTest.base() if TimeTest.active() else ROOT.get_base_dir()

## A timed account reads and writes v4: the v3 progress plus attempt time.
func api_path(suffix: String, timed: Variant = null) -> String:
	if _space.is_empty(): return "/v1" + suffix
	if _space != Protocol.PRECAMPAIGN: return "/v2/spaces/" + _space + suffix
	var v4: bool = _timed if timed == null else bool(timed)
	return ("/v4/spaces/" if v4 else "/v3/spaces/") + _space + suffix

func open(server: String, account: String, device: String, generation: String, initialize: bool = false, adapter: RefCounted = null) -> bool:
	if not _context.is_empty() or not Protocol.uuid(account) or not Protocol.uuid(device) or not Protocol.uuid(generation):
		return false
	# The configured HTTPS API base is an opaque identity, never a filesystem component.
	var https := Protocol.matches(server, "\\Ahttps://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9_-]+)*/?\\z")
	var loopback := Protocol.matches(server, "\\Ahttp://(?:127\\.0\\.0\\.1|localhost|\\[::1\\])(:[0-9]+)?(/[A-Za-z0-9_-]+)*/?\\z")
	if not (https or loopback): return false
	_context = {"server":server,"account":account,"device":device}
	_root = _profile_base().path_join("accounts").path_join(server.sha256_text()).path_join(account)
	if not _space.is_empty():
		_context.progress_space = _space
		_root = (_profile_base().path_join("guest-spaces") if _guest else _root.path_join("spaces")).path_join(_space)
	if _space == Protocol.PRECAMPAIGN:
		_root = _root.get_base_dir().path_join("v3").path_join(_space)
	_store = Store.new(_root.path_join("saves"))
	_store.space = _space
	_store.guest = _guest
	_recent = Recent.new(_root.path_join("recent-puzzle.json"))
	_store.profile_recent_path = _recent.path
	_journal = Journal.new(_root)
	_journal.space = _space
	_journal.timed = _timed
	_adapter = adapter if adapter != null else _journal
	_blocked = "blocked.inventory"
	if not Recent.safe_file(_journal.path):
		return false
	if initialize:
		if DirAccess.make_dir_recursive_absolute(_root.get_base_dir()) != OK or DirAccess.make_dir_absolute(_root) != OK:
			return false
	if not _journal.acquire():
		return false
	var success := _open_locked(generation, initialize)
	_journal.release()
	if success and _timed and not initialize and (_adapter != _journal or OS.has_feature("web")):
		# Register the entire reopen barrier before any synchronous reply.
		for key: String in _durable.keys(): _arm_confirmation(int(key))
		_sweep_due = true
		for ticket: Dictionary in _awaiting.values(): _send_confirmation(ticket)
	elif success and _timed and not initialize:
		_sweep_due = true
	_sweep_if_confirmed()
	return success

func _open_locked(generation: String, initialize: bool) -> bool:
	if initialize:
		_state = {"context":_context.duplicate(), "generation":generation, "local":0, "sequence":0,
			"slots":{}, "entries":{}, "request":{}, "receipt":{}, "intent":{}, "revisions":{}, "archive":{}, "reconcile":"","abandon":{}}
		if not _space.is_empty(): _state.highs = {}
		if _timed: _state.merge({"carried": false, "time_basis": {}})
		if not _journal.publish(_state):
			return false
	else:
		_state = _journal.read_image()
		if _space == Protocol.PRECAMPAIGN:
			_migration_result = load("res://model/time_migration.gd").resume_locked(self, generation)
			if _migration_result == "exchange_unknown":
				_blocked = "blocked.journal"
				return false
		if _journal.legacy:
			_blocked = "blocked.legacy"
			return false
		if not _valid_image() or _state.context != _context:
			return false
	if _journal.previous_format:
		var old_bytes := FileAccess.get_file_as_bytes(_journal.path)
		if old_bytes.is_empty() or old_bytes.get_string_from_utf8().sha256_text() != _journal.digest: return false
		var converted := _state.duplicate(true)
		converted.archive[_journal.digest] = {"format":"picross-local-sync/v2","bytes":Marshalls.raw_to_base64(old_bytes)}
		converted.abandon = {}
		for entry: Dictionary in converted.entries.values():
			if entry.local != converted.request.get("local",-1):
				_blocked = "blocked.base"
				return false
			entry.base_server_revision = converted.request.base
			entry.parent_local = 0
		if not converted.intent.is_empty(): return false
		if not _publish(converted): return false
		_journal.previous_format = false
	if not _space.is_empty(): _store.highs = _state.highs
	if _state.generation != generation:
		if not _timed or not _guest: _mark_generation(generation)
		return false
	if _state.reconcile != "": return false
	_blocked = ""
	# A timed transaction starts only after all older tickets were confirmed.
	# Its on-disk predecessor can therefore be compacted during recovery too.
	if _timed and not _state.intent.is_empty():
		for key: String in _state.entries: _durable[key] = true
	if not _recover_intent({}, true): return false
	if _timed and not initialize:
		# Loaded late: it extends the repair, which itself preloads this script.
		var settle: Variant = load("res://model/time_settle.gd").new(self)
		if not settle.run(): return false
		_raster_resets = settle.resets
	for key: String in _state.entries:
		_durable[key] = true
	for slot: Dictionary in _state.slots.values():
		_durable[str(int(slot.local))] = true
		if _timed and slot.backup != null: _durable[str(int(slot.backup.generation))] = true
	if not initialize and not _timed and not _space.is_empty() and OS.has_feature("web"):
		for key: String in _durable.keys(): _confirm(int(key))
	return true

func _valid_image() -> bool:
	if _space == Protocol.PRECAMPAIGN:
		if not Store.valid_typed_highs(_state.get("highs")): return false
	elif not _space.is_empty() and not Store.valid_highs(_state.get("highs")): return false
	if _state.size() != 2 * int(_timed) + (0 if _space.is_empty() else 1) + (12 if _journal.previous_format else 13) or not _state.has_all(["context","generation","local","sequence","slots","entries","request","receipt","intent","revisions","archive","reconcile"]):
		return false
	for field: String in ["context","slots","entries","request","receipt","intent","revisions","archive"]:
		if not _state[field] is Dictionary: return false
	if not Protocol.uuid(_state.generation) or not Protocol.count(_state.local) or not Protocol.count(_state.sequence) or not _state.reconcile is String:
		return false
	for id: String in _state.revisions:
		var rev: Variant = _state.revisions[id]
		if not rev is Dictionary or rev.size() != 2 or not Protocol.count(rev.get("server")) or not Protocol.count(rev.get("confirmed_local")) or rev.confirmed_local > _state.local: return false
	for id: String in _state.slots:
		var slot: Variant = _state.slots[id]
		if not slot is Dictionary or slot.size() != (4 if _timed else 2) or not Protocol.count(slot.get("local"),1) or slot.local > _state.local:
			return false
		if not Protocol.matches(slot.get("digest"),"\\A[0-9a-f]{64}\\z"): return false
	for key: String in _state.entries:
		var e: Variant = _state.entries[key]
		if not _valid_entry(e) or key != str(int(e.local)) or e.local > _state.local:
			return false
	var intent: Dictionary = _state.intent
	if not intent.is_empty():
		if not _valid_entry(intent,true) or intent.local != _state.local + 1 or intent.operation not in ["snapshot","reset"]:
			return false
	if not _journal.previous_format and (not _state.get("abandon") is Dictionary or (not _state.abandon.is_empty() and (_state.request.is_empty() or _state.abandon != abandon_order(_state.request)))):
		return false
	var req: Dictionary = _state.request
	if not req.is_empty():
		if not req.has_all(["context","device","generation","local","seq","base","method","path","body"]) or not Protocol.count(req.local,1):
			return false
		var entry: Dictionary = _state.entries.get(str(int(req.local)),{})
		if entry.is_empty() or not req.body is String or not Protocol.count(req.base): return false
		if not _journal.previous_format and entry.base_server_revision != req.base: return false
		var expected := _request_for(entry, int(_state.sequence)+1, int(req.base))
		# A conflict decision prepared before an account migration keeps its
		# exact v3 bytes and path (ZEIT-HÄRTUNG-B). Snapshots are v3 anyway
		# unless they carry a confirmed attempt time.
		if _timed and entry.operation != "snapshot" and str(req.path).begins_with("/v3/"):
			expected = _request_for(entry, int(_state.sequence)+1, int(req.base), false)
		if expected.is_empty() or not Journal.Registry.unique_keys(req.body) or JSON.parse_string(req.body) != JSON.parse_string(expected.body): return false
		if _timed:
			if req != expected: return false
		else:
			expected.body = req.body
			if req != JSON.parse_string(JSON.stringify(expected)): return false
	return not _timed or (TimeBasis.valid(_state, _guest) and Timed.new(_root, self).valid_image(_state))

func _valid_entry(entry: Variant, intent: bool = false) -> bool:
	if not entry is Dictionary or not entry.has_all(["local","id","operation","value","status"]) or not Protocol.count(entry.local,1):
		return false
	if not Protocol.matches(entry.id,"\\A[A-Za-z0-9_-]{1,128}\\z") or not entry.status is String:
		return false
	if not _space.is_empty():
		var fields := ["local","id","operation","value","status","base_server_revision","parent_local"]
		if intent:
			if entry.status != "pending": return false
			if entry.operation == "snapshot":
				fields.append("primary_sha256")
				if _timed:
					fields.append("time")
					if entry.has("previous_attempt"):
						if not Protocol.uuid(entry.previous_attempt): return false
						fields.append("previous_attempt")
				if not Protocol.matches(entry.get("primary_sha256"),"\\A[0-9a-f]{64}\\z"): return false
			if entry.has("received_revision"): fields.append("received_revision")
			if entry.has("received_stars"):
				if not entry.has("received_revision") or not Protocol.count(entry.received_stars) or entry.received_stars > 3: return false
				fields.append("received_stars")
		elif entry.status not in ["pending","recovery_choice"]:
			fields.append("response")
			var response: Variant = entry.get("response")
			if not response is Dictionary or response.get("progress_space") != _space or response.get("code") != entry.status: return false
		if not intent and entry.has("attempt_time"):
			# Queued v4 snapshots carry the confirmed time of their own generation.
			if not _timed or _guest or entry.operation != "snapshot": return false
			fields.append("attempt_time")
		if entry.size() != fields.size() or not entry.has_all(fields): return false
	if not _journal.previous_format:
		if not Protocol.count(entry.get("base_server_revision")) or not Protocol.count(entry.get("parent_local")) or entry.parent_local >= entry.local:
			return false
		if entry.has("received_revision") and (not intent or not Protocol.count(entry.received_revision,1)): return false
	if entry.operation == "snapshot":
		if intent:
			if _timed and _changed_raster(entry): return _valid_changed_raster(entry)
			var key := _store.key_for_definition(entry.id)
			return not key.is_empty() and entry.value is Dictionary and _store.validate_slot(entry.value,Definition.load_fixture(key)).is_empty()
		return Protocol.valid_progress(entry.value,entry.id,_space)
	return not Protocol.mutation(entry,1,0,_space).is_empty()

## v6: an interrupted save whose raster changed, or whose puzzle left the
## registry, before the next open. Its definition no longer exists.
func _changed_raster(entry: Dictionary) -> bool:
	if not entry.value is Dictionary: return false
	var key := _store.key_for_definition(entry.id)
	return key.is_empty() or Definition.load_fixture(key).get("revision") != entry.value.get("definition_revision")

func _valid_changed_raster(entry: Dictionary) -> bool:
	var data: Dictionary = entry.value
	return _store.space_fields(data) and data.has_all(Protocol.PROGRESS_FIELDS) and data.cells is Array and data.get("view") is Dictionary \
		and data.view.get("center") is Array and data.view.center.size() == 2 and Protocol.count(data.definition_revision, 1) \
		and Protocol.count(data.width, 1) and Protocol.count(data.height, 1) \
		and Protocol.valid_progress(Protocol.progress(data, _space), entry.id, _space)

func reconciliation() -> Dictionary:
	return {"reason":last_error() if not _blocked.is_empty() else "", "root":_root, "context":_context.duplicate(), "journal":_journal.path if _journal else "",
		"state":_state.duplicate(true) if _state.get("context") == _context else {}}

func last_error() -> String:
	return Messages.DE.get(_blocked, Messages.DE["sync.error"]) if _blocked != "" else _last_error

func status() -> Dictionary:
	if not _blocked.is_empty(): return {"error":_blocked}
	return _state.duplicate(true)

func _begin() -> bool:
	if _blocked != "" or not _journal.acquire():
		return false
	if FileAccess.get_sha256(_journal.path) != _journal.digest:
		_blocked = "blocked.changed"
		_journal.release()
		return false
	return true

func _publish(next: Dictionary) -> bool:
	if not _journal.publish(next):
		_blocked = "blocked.journal"
		return false
	_state = next
	if not _space.is_empty(): _store.highs = next.highs
	return true

func _mark_generation(generation: String) -> void:
	var next := _state.duplicate(true)
	next.reconcile = generation
	_publish(next)
	_blocked = "blocked.generation"

func observe_generation(generation: String) -> bool:
	if not Protocol.uuid(generation) or not _begin(): return false
	if generation != _state.generation:
		_mark_generation(generation)
	_journal.release()
	return _blocked.is_empty()

func _safe_slot(key: String) -> bool:
	if not _store.registered(key): return false
	for suffix: String in Store.SaveRevision.SUFFIXES:
		if not Recent.safe_file(_store.path_for(key, suffix)): return false
	return true

## Inspect a confirmed v5 slot without entering the mutating load/recovery path.
func preview_legacy_time(definition: Dictionary, clock: Timing.Clock = Timing.Clock.new()) -> Dictionary:
	if _timed or _space != Protocol.PRECAMPAIGN or _journal == null:
		return {"status":"not_v5"}
	if _blocked != "": return {"status":_blocked}
	if not Recent.safe_file(_journal.path) or not Recent.safe_file(_journal.path + ".tmp"):
		return {"status":"unsafe_path"}
	if not _journal.acquire(): return {"status":"locked"}
	var result := _legacy_source()
	if result.status == "ready":
		result = _legacy_slot(definition, result.image)
		if result.status == "ready":
			var primary: Dictionary = result.primary
			_store.with_highs(primary.data)
			if primary.data.attempt.uses != result.known.uses or primary.data.attempt.completion_uses != result.known.completion_uses \
					or not _store.validate_slot(primary.data, definition).is_empty():
				result = {"status":"attempt_mismatch"}
			else:
				result = _preview_archive(definition, primary.data, result.local, primary.sha256, clock)
	_journal.release()
	return result

func _legacy_source(with_temporary: bool = false) -> Dictionary:
	var source := Journal.new(_root)
	source.space = _space
	var image := source.read_image()
	if image.is_empty(): return {"status":"invalid_journal"}
	if source.digest != _journal.digest or FileAccess.get_sha256(source.path) != source.digest: return {"status":"stale"}
	if image.get("context") != _context or image != JSON.parse_string(JSON.stringify(_state, "", true, true)):
		return {"status":"context_mismatch"}
	if not image.intent.is_empty(): return {"status":"intent"}
	if not flush_confirmed() or not _pending_help.is_empty() or not _pending_attempt.is_empty():
		return {"status":"pending"}
	if not with_temporary and FileAccess.file_exists(source.path + ".tmp"): return {"status":"temporary"}
	return {"status":"ready", "image":image}

func _legacy_slot(definition: Dictionary, image: Dictionary) -> Dictionary:
	if not definition.get("id") is String: return {"status":"definition"}
	var key := _store.key_for_definition(definition.id)
	if key.is_empty() or definition != Definition.load_fixture(key): return {"status":"definition"}
	if not _safe_slot(key): return {"status":"unsafe_path"}
	for temporary: bool in [false, true]:
		var marker := Store.SaveRevision.marker_path(_store, key, temporary)
		if not Recent.safe_file(marker): return {"status":"unsafe_path"}
		if FileAccess.file_exists(marker): return {"status":"reset"}
	if FileAccess.file_exists(_store.path_for(key, ".tmp")):
		return {"status":"temporary"}
	return _preview_files(key, definition, image)

func _preview_files(key: String, definition: Dictionary, image: Dictionary) -> Dictionary:
	var slot: Dictionary = image.slots.get(definition.id, {})
	var backup := _preview_file(_store.path_for(key, ".bak"), definition)
	if backup.status == "revision": return {"status":"backup_revision"}
	if backup.status == "invalid": return {"status":"invalid_backup"}
	var primary := _preview_file(_store.path_for(key), definition)
	if primary.status == "missing" and backup.status == "missing":
		return {"status":"no_slot" if slot.is_empty() else "missing_primary"}
	if primary.status == "revision": return {"status":"revision"}
	if primary.status != "valid":
		return {"status":"recovery_required" if backup.status == "valid" else "invalid_primary"}
	if slot.is_empty(): return {"status":"untracked"}
	if not locally_confirmed(int(slot.local)): return {"status":"pending"}
	for id: String in image.slots:
		if id != definition.id and image.slots[id].local == slot.local:
			return {"status":"ambiguous_slot"}
	var data: Dictionary = primary.data
	# v5 binds the saved projection. Later server observations can raise the ledger.
	var progress := Protocol.progress(data, _space)
	if JSON.stringify(progress, "", true, true).sha256_text() != slot.digest:
		return {"status":"digest_mismatch"}
	var queued: Dictionary = image.entries.get(str(int(slot.local)), {})
	if not queued.is_empty() and (queued.id != definition.id or queued.operation != "snapshot"
			or Protocol.progress(queued.value, _space) != progress):
		return {"status":"ambiguous_slot"}
	var known: Dictionary = image.highs.get(definition.id, {}).get("typed", {}).get(data.attempt.id, {})
	if known.is_empty() or not Protocol.includes_uses(known.uses, data.attempt.uses):
		return {"status":"attempt_mismatch"}
	for id: String in image.highs:
		if id != definition.id and image.highs[id].typed.has(data.attempt.id):
			return {"status":"attempt_mismatch"}
	return {"status":"ready", "primary":primary, "backup":backup, "known":known, "local":int(slot.local)}

func _preview_file(path: String, definition: Dictionary) -> Dictionary:
	var file := Timed._read(path)
	if file.error == ERR_FILE_NOT_FOUND: return {"status":"missing"}
	if file.error != OK: return {"status":"invalid"}
	var parsed := _store._parse_bytes(file.bytes, definition, true)
	if parsed.status == "valid":
		parsed.sha256 = Timed._digest(file.bytes)
		parsed.bytes = file.bytes
	return parsed

func _preview_archive(definition: Dictionary, data: Dictionary, local: int, sha256: String, clock: Timing.Clock) -> Dictionary:
	var session := Session.new(definition)
	Store.apply(data, session)
	var origin := session.legacy_origin()
	var profile := time_profile()
	if not session.bind_time(profile, origin, clock): return {"status":"binding"}
	var archive := session.export_time()
	var check := Session.new(definition)
	Store.apply(data, check)
	if check.import_time(profile, archive, clock) != OK or check.export_time() != archive:
		return {"status":"archive"}
	return {"status":"ready", "origin":origin, "archive":archive, "data":data,
		"binding":session._time_binding(profile), "journal_sha256":_journal.digest,
		"local":local, "primary_sha256":sha256}

func load_slot(definition: Dictionary, clock: Timing.Clock = Timing.Clock.new()) -> Dictionary:
	if not _space.is_empty() and not flush_confirmed(): return {"status":"pending","error":"Lokale Sicherung ausstehend."}
	if not _begin(): return {"status":"error","error":last_error()}
	var key := _store.key_for_definition(str(definition.id))
	var result := {"status":"error","error":"Unsicherer Profilpfad."}
	if _safe_slot(key) and definition == Definition.load_fixture(key):
		if _timed:
			result = Timed.new(_root, self).load_slot(key, definition, clock)
			_journal.release()
			return result
		var protect := _preserve_old(key, definition)
		result = _store.load_slot(definition) if protect else {"status":"error","error":"Alte Rasterfassung nicht gesichert."}
		if result.has("data") and not _space.is_empty(): _store.with_highs(result.data)
	_journal.release()
	return result

func _preserve_old(key: String, definition: Dictionary) -> bool:
	var next := _state.duplicate(true)
	# Capture original bytes before PE can publish a marker or remove any slot file.
	for suffix: String in Store.SaveRevision.SUFFIXES:
		var path := _store.path_for(key,suffix)
		var previous := _store._parse(path,definition)
		if previous.status == "older":
			var bytes := FileAccess.get_file_as_bytes(path)
			var digest := FileAccess.get_sha256(path)
			var encoded := Marshalls.raw_to_base64(bytes)
			if bytes.is_empty() or encoded.is_empty() or digest != bytes.get_string_from_utf8().sha256_text(): return false
			next.archive[digest] = {"id":definition.id,"suffix":suffix,"bytes":encoded}
			if not _space.is_empty() and suffix in [".json",".bak"]: Store.remember(next.highs,previous.data,_guest)
	return next == _state or _publish(next)

func recent_record() -> Dictionary:
	if not _begin(): return {}
	_recent.load_record()
	_journal.release()
	return _recent.record.duplicate()

func update_recent(session: Session) -> bool:
	if _timed and not flush_confirmed(): return false
	if not _current_session(session) or not _begin(): return false
	_recent.load_record()
	var ok := _recent.edited(session)
	_journal.release()
	return ok

func clear_recent(id: String) -> bool:
	if not _begin(): return false
	_recent.load_record()
	var ok := _recent.clear_matching(id)
	_journal.release()
	return ok


func _owns_session(session: Session) -> bool:
	return session != null and session.progress_space == _space and (_space.is_empty() or session._profile_binding == _session_binding)


func _slot_generation(session: Session) -> int:
	return int(_state.slots.get(session.definition.id,{}).get("local",0))


func _current_session(session: Session) -> bool:
	return _owns_session(session) and (_space.is_empty() or session.slot_generation == _slot_generation(session))


func _time_writer() -> RefCounted:
	return _writer_ref.get_ref() if _writer_ref != null else null

func save(session: Session, view: Dictionary) -> int:
	if _time_writer() != null: return 0
	return _save(session, view)

func _save(session: Session, view: Dictionary) -> int:
	if _store == null or not _current_session(session) or not _pending_help.is_empty(): return 0
	if _timed and (not flush_confirmed() or session.timing == null): return 0
	var key := _store.key_for_definition(str(session.definition.id))
	if key.is_empty(): return 0
	var definition := Definition.load_fixture(key)
	if (_timed and session.definition != definition) or not _begin(): return 0
	var candidate := _store.slot_snapshot(session, view)
	if not _store.validate_slot(candidate, definition).is_empty():
		_journal.release()
		return 0
	if _timed: Timed.normalize_snapshot(candidate, definition)
	var verified := {}
	var version := _change_slot(key, {"id":session.definition.id,"operation":"snapshot","value":candidate},
		func() -> String: return _store._write_snapshot(candidate,session.definition,verified), verified, session)
	_journal.release()
	if version > 0 and not _space.is_empty():
		session.slot_generation = version
		if _space == Protocol.PRECAMPAIGN:
			session.help_uses = candidate.attempt.uses.duplicate()
			session.completion_uses = candidate.attempt.completion_uses
		session.help_count = int(candidate.attempt.help_count)
		session.completion_help_count = Protocol.completion_help(candidate)
		session.best_stars = int(candidate.performance.best_stars)
		session.refresh_time_result()
	return _confirm(version)

func reset(id: String) -> int:
	if not _space.is_empty(): return 0
	if not _begin(): return 0
	var key := _store.key_for_definition(id)
	var version := 0
	if _safe_slot(key):
		var definition := Definition.load_fixture(key)
		version = _change_slot(key, {"id":id,"operation":"reset","value":definition.revision},
			func() -> String: return _store._reset_slot(key))
	_journal.release()
	return _confirm(version)

## Apply only at a safe UI boundary, after validating against the bundled definition.
## A remote observation never changes a dirty entry's edit basis.
func confirm_equal(session: Session, record: Dictionary) -> bool:
	if _timed and _guest: return false
	if not _current_session(session): return false
	if not _space.is_empty() and (not valid_space_record(record,session.definition.id) or record.kind != "snapshot" or record.server_revision < _state.revisions.get(session.definition.id,{}).get("server",0)): return false
	var id: String = session.definition.id
	if not flush_confirmed() or not _begin(): return false
	var next := _state.duplicate(true)
	var ok: bool = next.request.is_empty() and next.abandon.is_empty() and record.get("puzzle_id") == id and Protocol.count(record.get("server_revision"),1)
	var disk := _store.load_slot(session.definition) if ok else {}
	ok = ok and disk.get("status") == "loaded" and not _store.received(record.get("save"),session).is_empty() and Protocol.progress(disk.data,_space) == Protocol.progress(record.save,_space)
	if ok:
		for key: String in next.entries.keys():
			var entry: Dictionary = next.entries[key]
			if entry.id != id: continue
			# Equal numbers prove nothing before the own time is settled.
			if entry.operation != "snapshot" or (_timed and TimeBasis.holds(next, entry)) or entry.status != "pending" or Protocol.progress(entry.value,_space) != Protocol.progress(record.save,_space) or entry.get("imported",false) \
					or (_timed and Protocol.integral(entry.get("attempt_time")) != Protocol.integral(record.time)):
				ok = false
				break
			next.entries.erase(key)
	if ok:
		next.revisions[id] = {"server":record.server_revision,"confirmed_local":next.slots[id].local}
		if not _space.is_empty(): Store.remember(next.highs,record.save,_guest,int(record.performance.best_stars))
		ok = _publish(next)
	_journal.release()
	if ok: _confirm_stage("comparison",int(next.slots[id].local))
	return ok

func accept_record(session: Session, record: Dictionary, clock: Timing.Clock = null) -> bool:
	if _timed: return _accept_timed(session, record, clock if clock != null else Timing.Clock.new())
	if not _current_session(session): return false
	var id: String = session.definition.id
	if record.get("puzzle_id") != id or record.get("definition_revision") != session.definition.revision or not Protocol.count(record.get("server_revision"),1): return false
	var reset: bool = record.get("kind") == "reset"
	if not _space.is_empty():
		if not valid_space_record(record,id) or record.server_revision < _state.revisions.get(id,{}).get("server",0): return false
	var candidate := {}
	var copy_session := Session.new(session.definition)
	if not _space.is_empty():
		copy_session.start_attempt(_space)
		copy_session.best_stars = int(record.performance.best_stars)
		if reset:
			candidate = _store.slot_snapshot(copy_session,copy_session.view_state)
			_store.with_highs(candidate,int(record.performance.best_stars))
			reset = false
	if reset:
		if record.get("save") != null or record.get("validation") != null: return false
	elif candidate.is_empty():
		if record.get("kind") != "snapshot" or record.get("validation") != "progress_structure_checked": return false
		candidate = _store.received(record.get("save"),session)
		if candidate.is_empty(): return false
	if not flush_confirmed() or not _begin(): return false
	var key := _store.key_for_definition(id)
	var ok := false
	var version := 0
	var dirty := false
	for entry: Dictionary in _state.entries.values():
		if entry.id == id and entry.status != "request_abandoned": dirty = true
	var prior := _store.load_slot(session.definition) if _safe_slot(key) else {"status":"error"}
	if not dirty and not session.gesture.active and prior.status in ["fresh","loaded"]:
		var same: bool = prior.status == "fresh" if reset else prior.status == "loaded" and record.get("save") is Dictionary and Protocol.progress(prior.data,_space) == Protocol.progress(record.save,_space)
		if not _space.is_empty() and record.kind == "reset" and prior.status == "loaded" and record.server_revision == _state.revisions.get(id,{}).get("server",0):
			same = prior.data.performance.best_stars >= record.performance.best_stars
		if same:
			var next := _state.duplicate(true)
			next.revisions[id] = {"server":record.server_revision,"confirmed_local":next.slots.get(id,{}).get("local",0)}
			if not _space.is_empty(): Store.remember(next.highs,candidate,_guest,int(record.performance.best_stars))
			ok = next == _state or _publish(next)
		else:
			var intent := {"id":id,"operation":"reset" if reset else "snapshot","value":session.definition.revision if reset else candidate,"received_revision":record.server_revision}
			if not _space.is_empty(): intent.received_stars = record.performance.best_stars
			version = _change_slot(key,intent,func() -> String: return _store._reset_slot(key) if reset else _store._write_snapshot(candidate,session.definition))
			ok = version > 0
	_journal.release()
	if version > 0:
		_confirm(version)
		if reset:
			Store.apply(_store.slot_snapshot(copy_session,copy_session.view_state),session)
		else:
			Store.apply(candidate,session)
	if ok and not _space.is_empty(): session.slot_generation = int(_state.slots.get(id,{}).get("local",0))
	return ok

## Adopt another device's progress, time and completions as a new local
## generation. The live session changes only after local confirmation, paused (Z2).
func _accept_timed(session: Session, record: Dictionary, clock: Timing.Clock) -> bool:
	var id: String = session.definition.id
	if _guest or not _current_session(session) or session.gesture.active: return false
	if not valid_space_record(record, id) or record.definition_revision != session.definition.revision: return false
	if record.server_revision < _state.revisions.get(id,{}).get("server",0) or not flush_confirmed(): return false
	if not _pending_attempt.is_empty() or not _pending_help.is_empty(): return false
	var writer := _time_writer()
	# Inventory can update a different sheet while the bound writer is idle.
	if writer != null and not writer.allows_sync(): return false
	for entry: Dictionary in _state.entries.values():
		if entry.id == id and entry.status != "request_abandoned": return false
	var key := _store.key_for_definition(id)
	if key.is_empty() or session.definition != Definition.load_fixture(key): return false
	var adopted := Session.new(session.definition)
	if record.kind == "reset":
		# The service has no attempt ID for a reset. Keep the local one on replay.
		var known: Dictionary = _state.revisions.get(id, {})
		if record.server_revision == known.get("server", 0) and session.slot_generation == known.confirmed_local:
			return true
		adopted.start_attempt(_space)
		adopted.best_stars = maxi(session.best_stars, int(record.performance.best_stars))
	else:
		var received := _store.received(record.save, session)
		if received.is_empty(): return false
		Store.apply(received, adopted)
	adopted._profile_binding = _session_binding
	var data := _store.slot_snapshot(adopted, adopted.view_state)
	Timed.normalize_snapshot(data, session.definition)
	if not _store.validate_slot(data, session.definition).is_empty(): return false
	Store.apply(data, adopted)
	var bytes := Timed.received_archive(adopted, time_profile(), Protocol.integral(record), session)
	if bytes.is_empty() or adopted.import_time(time_profile(), bytes, clock) != OK: return false
	if not _begin(): return false
	var verified := {}
	var entry := {"id": id, "operation": "snapshot", "value": data, "received_revision": int(record.server_revision),
		"received_stars": int(record.performance.best_stars)}
	var version := _change_slot(key, entry,
		func() -> String: return _store._write_snapshot(data, session.definition, verified), verified, adopted)
	if version > 0:
		adopted.slot_generation = version
		_pending_attempt = {"version": version, "session": session, "fresh": adopted}
	_journal.release()
	return _confirm(version) > 0

## The notice of the fixed time fallback of a sheet, else empty.
func time_notice(id: String) -> String:
	return str(_time_notices.get(id, ""))

func _repair_timed(definition: Dictionary, operation: String, target: Session = null, keep_edits: bool = false) -> Dictionary:
	_last_error = ""
	if _space != Protocol.PRECAMPAIGN or not flush_confirmed() or not _begin(): return {}
	var key := _store.key_for_definition(str(definition.id))
	var result := {}
	if _safe_slot(key) and definition == Definition.load_fixture(key):
		var repair := Repair.new(self)
		var clock: Timing.Clock = target.timing._clock if target != null and target.timing != null else Timing.Clock.new()
		match operation:
			"backup":
				# Edits of another attempt never move onto the adopted Backup.
				var slot: Dictionary = _state.slots.get(definition.id, {})
				if not keep_edits or (target != null and slot.get("backup") != null and target.attempt_id == slot.backup.binding.attempt):
					result = repair.adopt_backup(key, definition, clock)
			"drop":
				if repair.drop_backup(key, definition, clock): result = {"version": 0}
			"restart":
				result = repair.repair(key, definition, clock)
		if result == Repair.SKIPPED: result = {}
		if result.is_empty(): _last_error = "Reparatur nicht abgeschlossen. Der gültige Stand bleibt erhalten; bitte erneut versuchen."
		if result.has("session"):
			var session: Session = result.session
			_time_bases[definition.id] = session.timing.checkpoint() if session.timing != null else {}
			if not repair.notice.is_empty(): _time_notices[definition.id] = repair.notice
	_journal.release()
	if int(result.get("version", 0)) > 0: _confirm(int(result.version))
	return result

func repair_from_backup(definition: Dictionary, target: Session = null, keep_edits: bool = false) -> int:
	if _timed:
		var adopted := _repair_timed(definition, "backup", target, keep_edits)
		if adopted.is_empty(): return 0
		if target != null:
			_follow_adopted(target, adopted.session, keep_edits)
			target.slot_generation = adopted.version
		return adopted.version
	if target != null and (not _current_session(target) or target.definition != definition): return 0
	if not flush_confirmed() or not _begin(): return 0
	var key := _store.key_for_definition(str(definition.id))
	var version := 0
	if _safe_slot(key) and definition == Definition.load_fixture(key):
		var backup := _store._parse(_store.path_for(key,".bak"),definition)
		if backup.status == "valid" and _store._parse(_store.path_for(key),definition).status != "valid" and (not keep_edits or (target != null and target.attempt_id == backup.data.attempt.id)):
			version = _change_slot(key, {"id":definition.id,"operation":"snapshot","value":backup.data},
				func() -> String: return _store._repair_from_backup(definition))
			if version > 0 and target != null:
				if not keep_edits: Store.apply(_store.with_highs(backup.data),target)
				target.slot_generation = version
	_journal.release()
	return _confirm(version)

## The live session continues on the adopted pair: its attempt basis, records
## and clock. Kept edits stay on the board with their own running time, unless
## the attempt is already completed or its start became unknown.
func _follow_adopted(target: Session, adopted: Session, keep_edits: bool) -> void:
	var state := adopted.timing.checkpoint()
	var own: bool = keep_edits and not adopted._time_solved() and target.timing != null \
		and (target._time_solved() or not state.incomplete or target.timing.checkpoint().incomplete)
	var solved := {}
	if own and target._records.has(target.attempt_id): solved = target._records[target.attempt_id]
	if own:
		target.help_uses = adopted.help_uses.duplicate()
		target.help_count = adopted.help_count
		target.best_stars = maxi(target.best_stars, adopted.best_stars)
	elif keep_edits:
		# The adopted basis with the player's board, history and view.
		var data := _store.slot_snapshot(adopted, adopted.view_state)
		var edits := _store.slot_snapshot(target, target.view_state)
		for field: String in ["baseline", "cells", "history", "cursor", "undo_used", "completed", "view"]: data[field] = edits[field]
		Store.apply(data, target)
	else:
		Store.apply(_store.slot_snapshot(adopted, adopted.view_state), target)
	target._records = adopted._records.duplicate(true)
	if own and not solved.is_empty(): target._records[target.attempt_id] = solved
	elif not own: target.timing = adopted.timing

func discard_invalid_backup(definition: Dictionary) -> bool:
	if _timed: return not _repair_timed(definition, "drop").is_empty()
	if not _begin(): return false
	var key := _store.key_for_definition(str(definition.id))
	var ok := _safe_slot(key) and definition == Definition.load_fixture(key) and _store._discard_invalid_backup(definition).is_empty()
	_journal.release()
	return ok

func _change_slot(key: String, entry: Dictionary, action: Callable, verified: Dictionary = {}, session: Session = null) -> int:
	_last_error = ""
	if not _safe_slot(key) or _state.local >= Protocol.MAX_INTEGER:
		_last_error = "Slotpfad oder Generationsgrenze ungültig."
		return 0
	var next := _state.duplicate(true)
	entry.local = int(next.local) + 1
	entry.status = "pending"
	entry.base_server_revision = _state.revisions.get(entry.id,{}).get("server",0)
	entry.parent_local = 0
	# Inherit the actual local edit line, independently of later observations.
	var latest := 0
	for earlier: Dictionary in _state.entries.values():
		if not earlier.get("imported",false) and earlier.id == entry.id and earlier.operation == "snapshot" and earlier.status == "pending" and earlier.local > latest and entry.operation == "snapshot" and earlier.value.definition_revision == entry.value.definition_revision:
			latest = int(earlier.local)
			entry.base_server_revision = earlier.base_server_revision
			entry.parent_local = _state.request.get("local",0) if earlier.local == _state.request.get("local",-1) else earlier.parent_local
	if entry.operation == "snapshot":
		var raw := JSON.stringify(entry.value,"",true,true) + "\n"
		entry.primary_sha256 = raw.sha256_text()
		if _timed and not Timed.new(_root, self).stage(key, session, entry, raw.to_utf8_buffer()):
			_last_error = "Spielstand oder Zeitarchiv nicht bestätigt."
			return 0
	next.intent = entry
	if not _publish(next): return 0
	if _timed and not Timed.rotates(_state.slots.get(entry.id, {}), entry):
		return int(entry.local) if _finish_slot(verified) else 0
	var before := [] if _timed else _slot_hashes(key)
	var error: String = action.call()
	if not error.is_empty():
		_last_error = error
		# Only cancel when the committed files still form the complete prior state.
		var intact := Timed.new(_root, self).discard_unpublished_candidate() if _timed else before == _slot_hashes(key)
		if intact:
			next = _state.duplicate(true)
			next.intent = {}
			_publish(next)
		else:
			_blocked = "blocked.interrupted"
		return 0
	if not _finish_slot(verified): return 0
	return int(entry.local)

# Only an uninterrupted writer saw both validated predecessor pairs in stage().
# Capture after publication, including the unchanged-progress early return.
func _finish_slot(verified: Dictionary) -> bool:
	if not _timed: return _recover_intent(verified)
	var id: String = _state.intent.id
	var prior: Dictionary = _state.slots.get(id, {})
	if not _recover_intent(verified): return false
	if not prior.is_empty():
		var current: Dictionary = _state.slots[id]
		var displaced: Variant = prior.backup if current.backup == prior.primary else prior.primary
		if displaced != null:
			_retirement = Timed.Retirement.new(self, id, displaced)
	return true

# Consume once, before a recipient can synchronously publish a successor.
# A cleanup failure is diagnostic only. Never retry the booking for it.
func _retire_confirmed(version: int) -> void:
	if _retirement == null or _retirement.version != version: return
	var error := ERR_BUSY
	if _journal.acquire():
		error = Timed.new(_root, self).retire_confirmed()
		_journal.release()
	if error != OK:
		_cleanup_failure = {"local": version, "id": _retirement.id, "error": error}
	_retirement = null

func last_time_cleanup_failure() -> Dictionary:
	return _cleanup_failure.duplicate()

## The report of the last orphan sweep: removed names and kept names with
## their reason. Empty until a confirmed v6 open ran one.
func time_sweep_report() -> Dictionary:
	return _sweep_report.duplicate(true)

func _sweep_if_confirmed() -> void:
	if not _sweep_due or not flush_confirmed() or not _pending_attempt.is_empty() or _timed_help != null: return
	if not _begin(): return
	_sweep_due = false
	_sweep_report = Timed.new(_root, self).sweep_orphans()
	_journal.release()

func _slot_hashes(key: String) -> Array:
	var hashes := []
	for suffix: String in Store.SaveRevision.SUFFIXES:
		hashes.append(Store.SaveRevision.hash_file(_store.path_for(key,suffix)))
	return hashes

func _matches_primary(entry: Dictionary, verified: Dictionary) -> bool:
	var key := _store.key_for_definition(str(entry.id))
	if not _safe_slot(key): return false
	if entry.operation == "reset":
		for suffix: String in Store.SaveRevision.SUFFIXES:
			if FileAccess.file_exists(_store.path_for(key,suffix)): return false
		return true
	var path := _store.path_for(key)
	if OS.get_name() == "Windows" and not verified.is_empty():
		# Same locked transaction. The receipt covers the actual Primary
		# bytes and their complete, strictly validated local snapshot.
		return verified.path == path and verified.sha256 == entry.primary_sha256
	var primary := _store._parse(path, Definition.load_fixture(key))
	return FileAccess.get_sha256(path) == entry.get("primary_sha256") and primary.status == "valid" and primary.data == JSON.parse_string(JSON.stringify(entry.value,"",true,true))

func _recover_intent(verified: Dictionary = {}, reopening: bool = false) -> bool:
	if _state.intent.is_empty(): return true
	var entry: Dictionary = _state.intent
	var prior: Dictionary = _state.slots.get(entry.id, {})
	if _timed and _changed_raster(entry): return _recover_changed_raster(entry, prior)
	var matched := _matches_primary(entry, verified)
	var wire := {}
	var wire_before := {}
	if _timed:
		var files := Timed.new(_root, self)
		var key := _store.key_for_definition(entry.id)
		if reopening and not matched and files.discard_unpublished_candidate():
			# Restart before the exchange. Keep the entire old generation.
			var cancelled := _state.duplicate(true)
			cancelled.intent = {}
			return _publish(cancelled)
		# Restart inside the rotation. Finish the proven target, then share
		# the regular target check and publication below.
		if reopening and not matched and files.resume_rotation():
			matched = _matches_primary(entry, verified)
		matched = matched and files.matches_target(key, prior, entry)
		wire = files.target_time
		wire_before = files.prior_time
	if not matched:
		_blocked = "blocked.intent"
		return false
	return _commit_intent(entry, prior, wire, wire_before)

## The prepared bytes and their archive are complete, so a save to an earlier
## raster still counts wherever its file exchange stopped: ledger, results and
## queue follow, then the raster reset replaces the files. Without that proof,
## or without a current definition, the save is dropped and the files decide.
## Its exact bytes stay in recovery/ either way.
func _recover_changed_raster(entry: Dictionary, prior: Dictionary) -> bool:
	var files := Timed.new(_root, self)
	var key := _store.key_for_definition(entry.id)
	var current := 0 if key.is_empty() else int(Definition.load_fixture(key).get("revision", 0))
	var wire := files.stored_time(entry.time)
	var bytes := (JSON.stringify(entry.value, "", true, true) + "\n").to_utf8_buffer()
	# A full disk decides nothing: the intent stays and the next open retries.
	if files._publish(_root.path_join("recovery").path_join(entry.primary_sha256 + ".json"), bytes) != OK: return false
	if current > int(entry.value.definition_revision) and not wire.is_empty():
		return _commit_intent(entry, prior, wire, files.stored_time(prior.get("primary")))
	var next := _state.duplicate(true)
	next.intent = {}
	next.carried = true
	next.local = entry.local
	next.slots[entry.id] = {"local": entry.local, "digest": prior.get("digest", "".sha256_text()), "primary": null, "backup": null}
	return _publish(next)

func _commit_intent(entry: Dictionary, prior: Dictionary, wire: Dictionary, wire_before: Dictionary) -> bool:
	var next := _state.duplicate(true)
	next.local = entry.local
	next.intent = {}
	if entry.operation == "snapshot":
		entry = entry.duplicate(true)
		var slot := {"local": entry.local}
		if _timed:
			slot.primary = entry.time
			slot.backup = Timed.backup_after(prior, entry)
			entry.erase("time")
			entry.erase("previous_attempt")
		entry.erase("primary_sha256")
		if not _space.is_empty():
			Store.remember(next.highs,entry.value,_guest,int(entry.get("received_stars",-1)))
			if not entry.has("received_revision"): _store.with_highs(entry.value)
		entry.value = Protocol.progress(entry.value,_space)
		var digest := JSON.stringify(entry.value,"",true,true).sha256_text()
		var unchanged: bool = next.slots.get(entry.id,{}).get("digest") == digest
		slot.digest = digest
		next.slots[entry.id] = slot
		if _timed and not _guest and not entry.has("received_revision"):
			# Upload only new progress or newly measured time, never the same state twice.
			entry.attempt_time = Protocol.integral(wire)
			unchanged = unchanged and Protocol.integral(wire_before) == entry.attempt_time
		if unchanged and not entry.has("received_revision"): return _publish(next)
	else:
		next.slots.erase(entry.id)
	if entry.has("received_revision"):
		next.revisions[entry.id] = {"server":entry.received_revision,"confirmed_local":entry.local}
		if _timed: TimeBasis.forget(next, entry.id)
		return _publish(next)
	if _guest: return _publish(next)
	# A prepared request, a rejected/conflicting version or an old raster must
	# survive. Compact only superseded, already durable pending snapshots.
	for key: String in next.entries.keys():
		var previous: Dictionary = next.entries[key]
		if (entry.operation == "snapshot" and previous.operation == "snapshot"
				and previous.id == entry.id and previous.value.definition_revision == entry.value.definition_revision
				and (_space.is_empty() or previous.value.attempt.id == entry.value.attempt.id)
				and not previous.get("imported",false) and previous.status == "pending" and _durable.get(key,false)
				and previous.local != next.request.get("local",-1)):
			next.entries.erase(key)
	next.entries[str(int(entry.local))] = entry
	if _timed: TimeBasis.prune(next, entry.id)
	return _publish(next)

func _arm_confirmation(version: int) -> Dictionary:
	var ticket := {"context":_context.duplicate(),"generation":_state.generation,"local":version,"ticket":ResourceUID.id_to_text(ResourceUID.create_id())}
	if _timed_help != null and _timed_help.version == version:
		ticket.stage = "help_save" if _timed_help.published else "help_reservation"
	_awaiting[str(version)] = ticket
	_durable[str(version)] = false
	if _choices != null: _choices.stage(version, _ever_solved())
	return ticket

func _send_confirmation(ticket: Dictionary) -> void:
	_adapter.confirm_local(ticket.duplicate(true), _local_completed.bind(ticket.duplicate(true)))

func _confirm(version: int) -> int:
	if version > 0: _send_confirmation(_arm_confirmation(version))
	return version

func _local_completed(actual: Dictionary, success: bool, expected: Dictionary) -> void:
	var key := str(int(expected.local))
	if actual == expected and _awaiting.get(key) == expected:
		_awaiting.erase(key)
		if _timed_help != null and _timed_help.version == expected.local:
			if success: _advance_help(_timed_help)
			return
		if success and _pending_attempt.get("version") == expected.local:
			success = _release_attempt(int(expected.local))
		_durable[key] = success
		if success:
			if _timed: _retire_confirmed(int(expected.local))
			else: _release_help(int(expected.local))
			if _choices != null: _record_choices(int(expected.local))
		_sweep_if_confirmed()

func locally_confirmed(version: int) -> bool:
	return _blocked.is_empty() and _durable.get(str(version),false)


## Bound only by an explicit campaign caller. Until then the profile neither
## reads nor writes choices, and no failure here reaches the slot or journal.
func open_campaign_choices(chapters: Array) -> CampaignChoices:
	if _space.is_empty() or not flush_confirmed(): return null
	if _choices == null:
		_choices = CampaignChoices.new(_root, _space, chapters, _adapter)
		_choices.load_record()
		_choices.stage(0, _ever_solved())
	_record_choices(0)
	return _choices

func choose_campaign_bonus(id: String, access: Dictionary) -> bool:
	if _choices == null or not _choices.choose_bonus(id, access): return false
	_store_choices()
	return true

func _ever_solved() -> Dictionary:
	var result := {}
	for id: String in _state.highs:
		if Store.best(_state.highs[id], _guest) > 0: result[id] = true
	return result

func _record_choices(version: int) -> void:
	_choices.confirm(version)
	_store_choices()

func _store_choices() -> void:
	if not _choices.pending() or not _journal.acquire(): return
	_choices.store()
	_journal.release()

func decision(id: String, operation: String, value: Variant, basis: int = -1) -> int:
	if _timed and _guest: return 0
	if not operation in ["discard","resolve","restore"] or not _begin(): return 0
	var version := int(_state.local) + 1
	var entry := {"local":version,"id":id,"operation":operation,"value":value,"status":"pending",
		"base_server_revision":basis if basis >= 0 else _state.revisions.get(id,{}).get("server",0),"parent_local":0}
	var ok := Protocol.count(version,1) and not _store.key_for_definition(id).is_empty() and not Protocol.mutation(entry,1,0,_space,_timed).is_empty()
	if ok:
		var next := _state.duplicate(true)
		next.local = version
		next.entries[str(version)] = entry
		ok = _publish(next)
	_journal.release()
	return _confirm(version if ok else 0)

func _v4(entry: Dictionary) -> bool:
	return entry.has("attempt_time") or (_timed and entry.operation != "snapshot")

func _request_for(entry: Dictionary, sequence: int, base: int, v4: Variant = null) -> Dictionary:
	var timed: bool = _v4(entry) if v4 == null else bool(v4) and _timed
	var body := Protocol.mutation(entry, sequence, base, _space, timed)
	if body.is_empty(): return {}
	var raw := JSON.stringify(body, "", true, true)
	if raw.to_utf8_buffer().size() > 16*1024*1024: return {}
	return {"context":_root,"device":_context.device,"generation":_state.generation,"local":int(entry.local),
		"seq":sequence,"base":base,"method":"POST","path":api_path("/puzzles/%s/mutations" % entry.id, timed),"body":raw}

## Web writes can become durable together after the last edit. Coalesce only
## interchangeable snapshots. A different attempt may carry an unsent high.
func compact_confirmed() -> bool:
	if _space.is_empty() or not flush_confirmed() or not _begin(): return false
	var next := _state.duplicate(true)
	var entries: Array = next.entries.values()
	entries.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return a.local > b.local)
	var seen := {}
	for entry: Dictionary in entries:
		if entry.operation != "snapshot" or entry.status != "pending" or next.request.get("local") == entry.local: continue
		var identity := JSON.stringify([entry.id,entry.value.definition_revision,entry.value.attempt.id,entry.base_server_revision,entry.parent_local])
		if seen.has(identity): next.entries.erase(str(int(entry.local)))
		seen[identity] = true
	var ok: bool = next.entries.size() == _state.entries.size() or _publish(next)
	_journal.release()
	return ok

func _first_pending_for_slot(entry: Dictionary) -> bool:
	for other: Dictionary in _state.entries.values():
		if other.id == entry.id and other.local < entry.local and other.status == "pending":
			return false
	return true

func prepare(version: int, base: int) -> Dictionary:
	if _guest or (_timed and not flush_confirmed()) or (not _space.is_empty() and not _checkpoint_seen): return {}
	if not locally_confirmed(version) or not _begin(): return {}
	var result := {}
	var entry: Dictionary = _state.entries.get(str(version),{})
	if _state.request.is_empty() and entry.get("status") == "pending" and _first_pending_for_slot(entry) \
			and not (_timed and TimeBasis.holds(_state, entry)):
		if base != entry.base_server_revision or not _barrier.is_empty():
			_journal.release()
			return {}
		result = _request_for(entry,int(_state.sequence)+1,base)
		if not result.is_empty():
			var next := _state.duplicate(true)
			next.request = result
			if entry.operation == "snapshot" and not entry.get("imported",false):
				for younger: Dictionary in next.entries.values():
					if not younger.get("imported",false) and younger.local > version and younger.id == entry.id and younger.status == "pending" and younger.operation == "snapshot" and younger.value.definition_revision == entry.value.definition_revision and younger.base_server_revision == base:
						younger.parent_local = version
			if not _publish(next): result = {}
	_journal.release()
	if not result.is_empty(): _confirm_stage("request",version)
	return result.duplicate(true) if _barrier.is_empty() else {}

## The queue entries whose time waits for the service's record of their sheet
## (ZEIT-UEBERGANG-B), one per sheet, oldest first. Nothing of these sheets is
## sent until settle_time() has read that record.
func held_times() -> Array[Dictionary]:
	var held: Array[Dictionary] = []
	if not _timed or _guest or not _blocked.is_empty(): return held
	var stopped := {}
	for entry: Dictionary in _state.entries.values():
		if entry.operation == "snapshot" and entry.status != "pending": stopped[entry.id] = true
	for entry: Dictionary in _state.entries.values():
		if not stopped.has(entry.id) and TimeBasis.holds(_state, entry) and _first_pending_for_slot(entry):
			held.append({"id": entry.id, "local": int(entry.local)})
	held.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.local < b.local)
	return held

## record is the service's current v4 record of the sheet, or null if it has
## none (404). session is the page's session of the sheet, if it has one.
func settle_time(id: String, record: Variant, session: Session = null) -> bool:
	if not flush_confirmed() or not _pending_attempt.is_empty() or not _pending_help.is_empty() or _timed_help != null: return false
	if record != null and (not record is Dictionary or not valid_space_record(record, id)): return false
	var held := held_times().filter(func(row: Dictionary) -> bool: return row.id == id)
	if held.is_empty() or not _state.request.is_empty() or not _begin(): return false
	var done := false
	if _state.intent.is_empty() and (record == null or record.server_revision >= _state.revisions.get(id,{}).get("server",0)):
		done = load("res://model/time_rebase.gd").new(self).settle(_state.entries[str(held[0].local)], record, session)
	_journal.release()
	if done: _confirm_stage("time", held[0].local)
	return done

func _confirm_stage(stage: String, version: int) -> void:
	_barrier = {"ticket":ResourceUID.id_to_text(ResourceUID.create_id()),"context":_context.duplicate(),"generation":_state.generation,"stage":stage,"local":version,"digest":_journal.digest}
	_barrier_error = false
	_journal.confirm_local(_barrier.duplicate(true), _stage_complete.bind(_barrier.duplicate(true)))

func _stage_complete(actual: Dictionary, success: bool, expected: Dictionary) -> void:
	if actual != expected or _barrier != expected: return
	_barrier_error = not success
	if success: _barrier = {}

func retry_local() -> void:
	if _timed and not _blocked.is_empty(): return
	if _barrier_error:
		_confirm_stage(_barrier.stage,int(_barrier.local))
	for key: String in _durable.keys():
		if not _durable[key] and not _awaiting.has(key): _confirm(int(key))
	if not _pending_help.is_empty() and locally_confirmed(_pending_help.version):
		_release_help(_pending_help.version)

func local_failed() -> bool:
	return _barrier_error or (_awaiting.is_empty() and _durable.values().has(false))

func flush_confirmed() -> bool:
	return _blocked.is_empty() and _awaiting.is_empty() and not _durable.values().has(false) and _barrier.is_empty()

func resume_request() -> Dictionary:
	if not _barrier.is_empty() or (not _space.is_empty() and not _checkpoint_seen) or not _begin(): return {}
	var request: Dictionary = _state.request.duplicate(true)
	if not _space.is_empty() and not _state.abandon.is_empty(): request = {}
	_journal.release()
	return request

## The service stores the abandon receipt in the protocol version of the
## route. A v6 profile therefore abandons a held v3 request over v3 and its
## own v4 requests over v4, so the receipt matches the original request.
func abandon_order(original: Dictionary) -> Dictionary:
	var body := {"format":"picross-request-abandon/v1","request_seq":int(original.seq),"expected_last_request_seq":int(original.seq)-1,
		"puzzle_id":str(original.path).get_base_dir().get_file(),"request_hash":Protocol.request_hash(original)}
	var v4 := _timed and str(original.get("path","")).begins_with("/v4/")
	if not _space.is_empty():
		body.format = Protocol.scoped_format("request-abandon",_space,v4)
		body.progress_space = _space
	return {"path":api_path("/device/abandon",v4),"method":"POST","context":original.context,"device":original.device,
		"generation":original.generation,"body":JSON.stringify(body,"",true,true)}

func prepare_abandon(original: Dictionary) -> bool:
	if _timed and _guest: return false
	if not flush_confirmed() or original.is_empty() or not _begin(): return false
	var ok := false
	if _same_request(original) and _state.abandon.is_empty():
		var next := _state.duplicate(true)
		next.abandon = abandon_order(original)
		ok = _publish(next)
	_journal.release()
	if ok: _confirm_stage("abandon", int(original.local))
	return ok

func _same_request(original: Dictionary) -> bool:
	return JSON.parse_string(JSON.stringify(original)) == JSON.parse_string(JSON.stringify(_state.request))

func receive(original: Dictionary, generation: String, http_status: int, reply: Dictionary) -> bool:
	if _timed and _guest: return false
	if original.is_empty() or not _barrier.is_empty() or not _begin(): return false
	if _same_request(original) and Protocol.uuid(generation) and generation != _state.generation:
		_mark_generation(generation)
		_journal.release()
		return false
	var ok: bool = _same_request(original) and generation == _state.generation and Protocol.valid_reply(original,http_status,reply,_space)
	if ok:
		var next := _state.duplicate(true)
		var key := str(int(original.local))
		var entry: Dictionary = next.entries[key]
		next.receipt = {"request":original.duplicate(true),"status":http_status,"reply":reply.duplicate(true)}
		if reply.sequence_consumed:
			# v4 adds the attempt's effective time and booked completion. The
			# ledger keeps typed help only; the time follows by reconciliation.
			var score: Dictionary = reply.get("achievement", {}).duplicate(true)
			score.erase("time")
			score.erase("completion")
			if _space == Protocol.PRECAMPAIGN and reply.has("achievement") and not Store.compatible_uses(next.highs,entry.id,score):
				_journal.release()
				return false
			if reply.has("achievement"): Store.reconcile(next.highs,entry.value,score)
			next.sequence = original.seq
			if reply.code == "ok" and not entry.get("imported",false):
				next.revisions[entry.id] = {"server":reply.server_revision,"confirmed_local":entry.local if reply.code == "ok" and entry.operation in ["snapshot","reset"] else next.revisions.get(entry.id,{}).get("confirmed_local",0)}
			next.request = {}
			next.abandon = {}
			if reply.code == "ok":
				for younger: Dictionary in next.entries.values():
					if not younger.get("imported",false) and younger.id == entry.id and younger.status == "pending" and younger.operation == "snapshot" and entry.operation == "snapshot" and younger.value.definition_revision == entry.value.definition_revision and younger.parent_local == entry.local and younger.base_server_revision == original.base:
						younger.base_server_revision = reply.server_revision
						younger.parent_local = 0
				if entry.operation in ["resolve","discard"]:
					for prior_key: String in next.entries.keys():
						var prior: Dictionary = next.entries[prior_key]
						if prior.id == entry.id and prior.status == "conflict_saved" and prior.get("response",{}).get("candidate_id") == entry.value:
							next.entries.erase(prior_key)
				next.entries.erase(key)
			else:
				if reply.code == "request_abandoned":
					next.archive[Protocol.request_hash(original)] = {"request":original.duplicate(true),"receipt":next.receipt.duplicate(true)}
				entry.status = reply.code
				entry.response = reply.duplicate(true)
				if _timed and entry.operation == "snapshot" and reply.code != "request_abandoned": TimeBasis.conflicted(next, entry.id)
		else:
			next.reconcile = reply.code
		ok = _publish(next)
		if ok and reply.sequence_consumed: _confirm_stage("receipt",int(original.local))
		if ok and not reply.sequence_consumed:
			_blocked = "blocked.sequence"
	_journal.release()
	return ok

func valid_space_record(record: Dictionary, id: String) -> bool:
	if record.size() != (13 if _timed else 11) or not record.has_all(["save","validation","progress_space","performance","puzzle_id","definition_revision","server_revision","kind","device_id","device_name","updated_at"]): return false
	if _timed:
		# v4 records add the effective attempt time and the account's completions.
		if not record.has("time") or not record.get("completions") is Array: return false
		for item: Variant in record.completions:
			if not Protocol.valid_completion(item): return false
		if record.time != null and (record.kind != "snapshot" or not record.save is Dictionary or not record.save.get("attempt") is Dictionary \
				or not Protocol.valid_time(record.time, record.save.attempt.get("id"))): return false
	if record.progress_space != _space or record.puzzle_id != id or not Protocol.performance(record.performance): return false
	if not Protocol.count(record.definition_revision,1) or not Protocol.count(record.server_revision,1) or not Protocol.uuid(record.device_id): return false
	if not record.device_name is String or record.device_name.is_empty() or record.device_name.length() > 64 or not record.updated_at is String or record.updated_at.is_empty(): return false
	if record.kind == "reset": return record.save == null and record.validation == null
	return record.kind == "snapshot" and record.validation == "progress_structure_checked" and Protocol.valid_progress(record.save,id,_space) and record.save.performance == record.performance and record.save.definition_revision == record.definition_revision

func bind_checkpoint(checkpoint: Dictionary, generation: String) -> bool:
	_checkpoint_seen = false
	if _space.is_empty() or _guest or not flush_confirmed() or generation != _state.generation: return false
	if not Protocol.valid_checkpoint(checkpoint,_context.account,_context.device,_space,_timed): return false
	var request: Dictionary = _state.request
	if checkpoint.last_request_seq == _state.sequence:
		if _state.sequence > 0:
			var last: Dictionary = _state.receipt
			if last.is_empty():
				# The same device watermark, read over v3 before a migration or v4.
				var stored: Variant = _state.archive.get("recovery",{}).get("checkpoint")
				if not stored is Dictionary or _watermark(stored) != _watermark(checkpoint): return false
			elif Protocol.request_hash(last.request) != checkpoint.last_request_hash or last.status != checkpoint.response_status or not Journal.Registry.unique_keys(checkpoint.response_body) or Protocol.integral(JSON.parse_string(checkpoint.response_body)) != Protocol.integral(last.reply): return false
		_checkpoint_seen = true
		return true
	if not request.is_empty():
		if checkpoint.last_request_seq != request.seq or checkpoint.last_request_hash != Protocol.request_hash(request): return false
		if not Journal.Registry.unique_keys(checkpoint.response_body): return false
		var receipt: Variant = JSON.parse_string(checkpoint.response_body)
		_checkpoint_seen = receipt is Dictionary and receive(request,generation,int(checkpoint.response_status),receipt)
	return _checkpoint_seen

static func _watermark(checkpoint: Dictionary) -> Dictionary:
	var result: Dictionary = Protocol.integral(checkpoint)
	result.erase("format")
	return result

func time_profile() -> String:
	return "guest" if _guest else str(_context.server).sha256_text() + "/" + str(_context.account)

func new_session(definition: Dictionary, loaded: Dictionary = {}, clock: Timing.Clock = Timing.Clock.new()) -> Session:
	if _space.is_empty(): return null
	# A caller's cached projection cannot prove the current bytes or generation.
	return bound_session(definition, load_slot(definition, clock) if _timed or loaded.is_empty() else loaded, clock)

## The page load only: slot is the result that load_slot() has just returned for
## this definition in the same step, so v6 does not read the files again.
func bound_session(definition: Dictionary, slot: Dictionary, clock: Timing.Clock) -> Session:
	if _timed and slot.has("session") and slot.session.timing != null: slot.session.timing._clock = clock
	if _timed and (slot.has("session") or slot.status != "fresh"):
		_last_error = slot.get("error", "")
		if slot.has("session"): _raster_resets.erase(definition.id)
		return slot.get("session")
	var session := Session.new(definition)
	if slot.status == "fresh":
		session.start_attempt(_space)
		session.best_stars = Store.best(_state.highs.get(definition.id,{}),_guest)
	elif slot.status in ["loaded","recovered","backup_invalid"]:
		Store.apply(slot.data,session)
	else: return null
	session._profile_binding = _session_binding
	session._time_profile = time_profile()
	session.slot_generation = _slot_generation(session)
	return session

## Only the confirmed error-card action may replace unreadable current-slot files.
## Archive the exact bytes before staging the fresh snapshot in the normal journal.
## v6: the least destructive repair first (time fallback, Backup, fresh card).
func restart_error_slot(id: String) -> Session:
	if _timed:
		var key := _store.key_for_definition(id)
		if key.is_empty(): return null
		var repaired := _repair_timed(Definition.load_fixture(key), "restart")
		return repaired.get("session")
	if _space != Protocol.PRECAMPAIGN or not flush_confirmed() or not _begin(): return null
	var key := _store.key_for_definition(id)
	var fresh: Session
	if _safe_slot(key) and not Store.SaveRevision.pending(_store,key):
		var definition := Definition.load_fixture(key)
		if _archive_error_slot(key,definition):
			fresh = Session.new(definition)
			fresh.start_attempt(_space)
			fresh._profile_binding = _session_binding
			var data := _store.slot_snapshot(fresh,fresh.view_state)
			var verified := {}
			var version := _change_slot(key,{"id":id,"operation":"snapshot","value":data},func() -> String:
				var error := _store._reset_slot(key)
				if not error.is_empty(): return error
				return _store._write_snapshot(data,definition,verified), verified)
			if version > 0:
				Store.apply(data,fresh)
				fresh.slot_generation = version
				fresh._time_profile = time_profile()
			else: fresh = null
	_journal.release()
	if fresh != null: _confirm(fresh.slot_generation)
	return fresh

## A readable envelope for a different sheet is never restartable damage.
func _belongs_to_sheet(bytes: PackedByteArray, definition: Dictionary) -> bool:
	var format := Protocol.scoped_format("save" if _guest else "account-save",_space)
	var parser := JSON.new()
	var raw := bytes.get_string_from_utf8() if Recent.valid_utf8(bytes) else ""
	if parser.parse(raw) == OK and parser.data is Dictionary:
		if not Journal.Registry.unique_keys(raw): return false
		var envelope: Dictionary = parser.data
		if envelope.get("definition_id", definition.id) != definition.id: return false
		var revision: Variant = envelope.get("definition_revision", definition.revision)
		if revision != definition.revision and not (_timed and Store.integer(revision) and revision < definition.revision): return false
		if envelope.get("progress_space",_space) != _space or envelope.has("schema") or envelope.get("format",format) != format: return false
	return true

func _archive_error_slot(key: String, definition: Dictionary) -> bool:
	var next := _state.duplicate(true)
	var damaged := false
	for suffix: String in Store.SaveRevision.SUFFIXES:
		var path := _store.path_for(key,suffix)
		var parsed := _store._parse(path,definition)
		if parsed.status == "missing": continue
		if parsed.status != "invalid": return false
		var digest: Variant = Store.SaveRevision.hash_file(path)
		if not Protocol.matches(digest,"\\A[0-9a-f]{64}\\z"): return false
		var bytes := FileAccess.get_file_as_bytes(path)
		if FileAccess.get_open_error() != OK: return false
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		if not bytes.is_empty(): hash.update(bytes)
		if hash.finish().hex_encode() != digest: return false
		if not _belongs_to_sheet(bytes, definition): return false
		next.archive[digest] = {"id":definition.id,"suffix":suffix,"bytes":Marshalls.raw_to_base64(bytes)}
		if suffix != ".tmp": damaged = true
	return damaged and _publish(next)

func new_attempt(session: Session) -> int:
	var writer := _time_writer()
	if writer != null and not writer.allows_action(session): return 0
	if _space.is_empty() or not _current_session(session) or not flush_confirmed(): return 0
	if _timed:
		if session.timing == null or session.gesture.active or not locally_confirmed(session.slot_generation):
			return 0
		if not _begin(): return 0
		var version := _stage_attempt(session)
		_journal.release()
		return _confirm(version)
	var fresh := Session.new(session.definition)
	fresh.start_attempt(_space)
	fresh.best_stars = session.best_stars
	fresh._profile_binding = _session_binding
	fresh.slot_generation = session.slot_generation
	var version := save(fresh,fresh.view_state)
	if version > 0:
		Store.apply(_store.slot_snapshot(fresh,fresh.view_state),session)
		session.slot_generation = version
	return version

# Build under the same lock as the intent. The caller keeps its original
# session (including the running clock) until the matching ticket succeeds.
func _stage_attempt(session: Session) -> int:
	var key := _store.key_for_definition(session.definition.id)
	var fresh := Timed.new(_root, self).successor(key, session)
	if fresh == null: return 0
	var data := _store.slot_snapshot(fresh, fresh.view_state)
	Timed.normalize_snapshot(data, fresh.definition)
	if not _store.validate_slot(data, fresh.definition).is_empty(): return 0
	var verified := {}
	var entry := {"id": fresh.definition.id, "operation": "snapshot", "value": data,
		"previous_attempt": session.attempt_id}
	var version := _change_slot(key, entry,
		func() -> String: return _store._write_snapshot(data, fresh.definition, verified), verified, fresh)
	if version > 0:
		_pending_attempt = {"version": version, "session": session, "fresh": fresh}
	return version

func _release_attempt(version: int) -> bool:
	var session: Session = _pending_attempt.session
	var fresh: Session = _pending_attempt.fresh
	if not _owns_session(session) or session.definition != fresh.definition or _slot_generation(session) != version:
		return false
	if not _begin(): return false
	Store.apply(_store.slot_snapshot(fresh, fresh.view_state), session)
	session.slot_generation = version
	session._records = fresh._records.duplicate(true)
	session.timing = fresh.timing
	_pending_attempt = {}
	_journal.release()
	return true

## The caller releases the help content only after locally_confirmed(version).
## A failed callback retries the same publication, without a second charge.
func request_help(session: Session, kind: String, index: int, confirmed: Callable) -> int:
	var writer := _time_writer()
	if writer != null and not writer.allows_action(session): return 0
	if _space != Protocol.PRECAMPAIGN or not _current_session(session) or session.completed or kind not in Protocol.HELP_TYPES: return 0
	if not flush_confirmed(): return 0
	var changes := []
	if kind == "check":
		if session.player.cells.count(-1) == session.player.cells.size(): return 0
	else:
		var value := session.reveal_value(index)
		if value <= 0: return 0
		changes.append({"index":index,"before":-1,"after":value})
	if not _timed: return _publish_help(session,changes,confirmed,kind)
	if session.gesture.active or not _begin(): return 0
	var action := TimedHelp.new()
	var reserved := action.reserve(self, session, kind, changes, confirmed)
	_journal.release()
	if not reserved: return 0
	_timed_help = action
	_confirm(action.version)
	return action.version

# _confirm installs the ticket before calling even a synchronous adapter.
# A negative reply leaves _durable false. retry_local reissues only that stage.
func _advance_help(action: TimedHelp) -> void:
	var key := str(action.version)
	if not action.published:
		var instant := action.confirmation_time()
		var locked := _begin()
		var saved := locked and action.publish(self, instant)
		if locked: _journal.release()
		if saved:
			_confirm(action.version)
		else:
			if not _state.intent.is_empty(): _blocked = "blocked.interrupted"
			_durable.erase(key)
			_timed_help = null
			action.version = 0
			action.cancel()
		return
	if not _begin(): return
	var released := action.release(self)
	_journal.release()
	if not released:
		_timed_help = null
		_blocked = "blocked.changed"
		return
	_timed_help = null
	_durable[key] = true
	_retire_confirmed(action.version)
	if _choices != null: _record_choices(action.version)
	if action.confirmed.is_valid(): action.confirmed.call(action.version)

func consume_help(session: Session, changes: Array = [], confirmed: Callable = Callable()) -> int:
	if _space == Protocol.PRECAMPAIGN: return 0
	return _publish_help(session,changes,confirmed,"")

func _publish_help(session: Session, changes: Array, confirmed: Callable, kind: String) -> int:
	if _space.is_empty() or not _current_session(session) or not flush_confirmed() or session.gesture.active or session.help_count >= Protocol.MAX_INTEGER: return 0
	var changed := Session.new(session.definition)
	Store.apply(_store.slot_snapshot(session,session.view_state),changed)
	if not kind.is_empty() and changed.remaining_help(kind) == 0: return 0
	if not changes.is_empty() and not changed.player.commit(changes): return 0
	changed._profile_binding = _session_binding
	changed.slot_generation = session.slot_generation
	if kind.is_empty(): changed.help_count += 1
	else:
		changed.help_uses[Session.new_uuid()] = kind
		changed.help_count = changed.help_uses.size()
	changed.evaluate()
	var version := save(changed,changed.view_state)
	if version > 0:
		_pending_help = {"version":version,"session":session,"prior_slot":session.slot_generation,
			"data":_store.slot_snapshot(changed,changed.view_state),"confirmed":confirmed}
		if locally_confirmed(version): _release_help(version)
	return version

func refresh_achievement(session: Session) -> void:
	if _timed: return
	# The ledger already contains the staged local charge. Publish it to this
	# session only through its own matching durability callback.
	if not _current_session(session) or _pending_help.get("session") == session: return
	var effective := _store.slot_snapshot(session,session.view_state)
	session.help_uses = effective.attempt.uses.duplicate()
	session.help_count = session.help_uses.size()
	session.completion_uses = effective.attempt.completion_uses
	session.completion_help_count = Protocol.completion_help(effective)
	session.best_stars = effective.performance.best_stars
	session.refresh_time_result()

func _release_help(version: int) -> void:
	if _pending_help.get("version") != version: return
	var delivery := _pending_help
	var session: Session = delivery.session
	if not _owns_session(session) or session.slot_generation != delivery.prior_slot or _slot_generation(session) != version:
		_pending_help = {}
		return
	if not _begin(): return
	_pending_help = {}
	var previous_best := session.best_stars
	Store.apply(_store.with_highs(delivery.data),session)
	session.slot_generation = version
	_journal.release()
	session.help_applied(previous_best)
	var confirmed: Callable = delivery.confirmed
	if confirmed.is_valid(): confirmed.call(version)
