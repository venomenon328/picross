extends RefCounted
## Recovery is scoped to the freshly authenticated account and its exclusive journal.
const Timed = preload("res://model/time_archive_store.gd")
const Messages = preload("res://model/account_messages.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Store = preload("res://model/account_save_store.gd")
const Journal = preload("res://model/sync_journal.gd")
const Definition = preload("res://model/definition.gd")
const TimeTest = preload("res://model/time_test_mode.gd")
var space := ""
var root: String
var context: Dictionary
var generation: String
var journal: Journal
var store: Store
var image := {}
var original := {}
var source_hash := ""
var result := ""
var effect_key := ""
var old_epoch := false
var old_device := false
var unknown_bytes := false
## ZEIT-HÄRTUNG-B: rebuild a journal v6 (time test mode only).
var timed := false

func _init(server: String, account: String, device: String, gen: String, progress_space: String = "", v6: bool = false) -> void:
	context = {"server":server,"account":account,"device":device}
	generation = gen
	var base := TimeTest.base().path_join("accounts") if TimeTest.active() else "user://p1/accounts"
	root = base.path_join(server.sha256_text()).path_join(account)
	space = progress_space
	if not space.is_empty():
		if not Protocol.space_id(space): return
		context.progress_space = space
		root = root.path_join("spaces/v3" if space == Protocol.PRECAMPAIGN else "spaces").path_join(space)
	journal = Journal.new(root)
	journal.space = space
	timed = v6 and space == Protocol.PRECAMPAIGN
	journal.timed = timed
	store = Store.new(root.path_join("saves"))
	store.space = space

# Only the normal profile open can verify and clear an interrupted exchange.
static func migration_absent(path: String) -> bool:
	return Timed._read(path + ".migration").error == ERR_FILE_NOT_FOUND

func migration_clear() -> bool:
	return journal.locked and migration_absent(journal.path)

func inspect(checkpoint: Dictionary, new_device: bool) -> bool:
	if journal == null or not valid_checkpoint(checkpoint) or not journal.acquire(): return false
	if not migration_clear():
		journal.release()
		return false
	image = journal.read_image()
	source_hash = FileAccess.get_sha256(journal.path) if FileAccess.file_exists(journal.path) else ""
	journal.release()
	if image.is_empty():
		unknown_bytes = true
		effect_key = "effect.damaged"
		return true
	var bound: Variant = image.get("context")
	if not bound is Dictionary or bound.get("progress_space","") != space or bound.get("server") != context.server or bound.get("account") != context.account or not Protocol.uuid(bound.get("device")): return false
	old_device = bound.device != context.device
	old_epoch = image.get("generation") != generation
	if not Protocol.uuid(image.get("generation")) or (old_device and not new_device): return false
	if not image.get("request") is Dictionary: return false
	original = image.request.duplicate(true)
	if original.is_empty():
		effect_key = "effect.compare"
		return true
	if not original.has_all(["seq","local","body","method","path","base","context","device","generation"]) or original.context != root or original.device != bound.device or original.generation != image.generation: return false
	# A v6 journal may hold a prepared v3 request or a v4 (timed) one. Each keeps its own path and format.
	var timed: bool = space == Protocol.PRECAMPAIGN and str(original.get("path","")).begins_with("/v4/")
	var prefix := "/v1" if space.is_empty() else ("/v4/spaces/" if timed else "/v3/spaces/" if space == Protocol.PRECAMPAIGN else "/v2/spaces/") + space
	if original.method != "POST" or not Protocol.matches(original.path,"\\A" + prefix + "/puzzles/[A-Za-z0-9_-]{1,128}/mutations\\z") or not original.body is String or not Journal.Registry.unique_keys(original.body): return false
	var body: Variant = JSON.parse_string(original.body)
	if not body is Dictionary or not Protocol.count(original.seq,1) or original.seq != body.get("request_seq") or not Protocol.count(original.base) or original.base != body.get("base_server_revision") or body.get("progress_space","") != space or body.get("format") != (Protocol.FORMAT if space.is_empty() else Protocol.scoped_format("sync",space,timed)): return false
	if old_epoch or old_device or original.seq < checkpoint.last_request_seq:
		effect_key = "effect.expired"
	elif original.seq == checkpoint.last_request_seq:
		if not verify_receipt(checkpoint): return false
		effect_key = "effect.receipt"
	elif original.seq == checkpoint.last_request_seq+1:
		effect_key = "effect.abandon"
	else: return false
	return true

## v3 and v4 checkpoints share one device watermark per space.
func valid_checkpoint(cp: Dictionary) -> bool:
	return Protocol.valid_checkpoint(cp,context.account,context.device,space) \
		or (space == Protocol.PRECAMPAIGN and Protocol.valid_checkpoint(cp,context.account,context.device,space,true))

func verify_receipt(cp: Dictionary) -> bool:
	if not valid_checkpoint(cp) or original.is_empty() or cp.last_request_seq != original.seq or cp.last_request_hash != Protocol.request_hash(original): return false
	if not Journal.Registry.unique_keys(cp.response_body): return false
	var inner: Variant = JSON.parse_string(cp.response_body)
	return inner is Dictionary and Protocol.valid_reply(original,int(cp.response_status),inner,space) and inner.sequence_consumed

func archive(path: String) -> bool:
	if not Journal.Recent.safe_file(path): return false
	if not FileAccess.file_exists(path): return true
	var bytes := FileAccess.get_file_as_bytes(path)
	var hash := FileAccess.get_sha256(path)
	if hash.is_empty(): return false
	var dest := root.path_join("recovery").path_join(hash)
	if not Journal.Recent.safe_file(dest) or DirAccess.make_dir_recursive_absolute(dest.get_base_dir()) != OK: return false
	if not FileAccess.file_exists(dest):
		var file := FileAccess.open(dest,FileAccess.WRITE)
		if not file: return false
		if not file.store_buffer(bytes): return false
		file.flush()
		if file.get_error() != OK: return false
		file.close()
	return FileAccess.get_sha256(dest) == hash and FileAccess.get_sha256(path) == hash

func current_source() -> bool:
	if source_hash.is_empty(): return not FileAccess.file_exists(journal.path)
	return FileAccess.get_sha256(journal.path) == source_hash

func order() -> Dictionary:
	var raw := {"format":"picross-request-abandon/v1","request_seq":int(original.seq),"expected_last_request_seq":int(original.seq)-1,
		"request_hash":Protocol.request_hash(original),"puzzle_id":str(original.path).get_base_dir().get_file()}
	var prefix := "/v1"
	if not space.is_empty():
		# The abandon receipt follows the protocol of the held request.
		var v4 := timed and str(original.get("path","")).begins_with("/v4/")
		prefix = ("/v4/spaces/" if v4 else "/v3/spaces/" if space == Protocol.PRECAMPAIGN else "/v2/spaces/") + space
		raw.format = Protocol.scoped_format("request-abandon",space,v4)
		raw.progress_space = space
	return {"original":original.duplicate(true),"context":context.duplicate(),"generation":generation,
		"source_hash":source_hash,"path":prefix+"/device/abandon","method":"POST","body":JSON.stringify(raw,"",true,true)}

func finish(cp: Dictionary, listings: Dictionary) -> bool:
	if journal == null: return false
	if not journal.acquire(): return false
	var ok := finish_locked(cp,listings)
	journal.release()
	return ok

func finish_locked(cp: Dictionary, listings: Dictionary) -> bool:
	if not migration_clear(): return false
	if not space.is_empty():
		if listings.size() != 3 or listings.get("progress_space") != space or listings.get("generation") != generation or not listings.get("items") is Dictionary: return false
		listings = listings.items
		for id: Variant in listings:
			var row: Variant = listings[id]
			if not row is Dictionary or row.size() != 3 or row.get("puzzle_id") != id or not Protocol.count(row.get("server_revision")) or not Protocol.count(row.get("conflict_count")): return false
	if not valid_checkpoint(cp): return false
	var ok := current_source() and archive(journal.path) and archive(journal.path+".tmp")
	if ok: ok = publish_recovery(cp,listings)
	return ok

func publish_recovery(cp: Dictionary, listings: Dictionary) -> bool:
	if not original.is_empty() and not old_epoch and not old_device:
		if original.seq > cp.last_request_seq or (original.seq == cp.last_request_seq and not verify_receipt(cp)): return false
	var next := {"context":context.duplicate(),"generation":generation,"local":0,"sequence":cp.last_request_seq,
		"slots":{},"entries":{},"request":{},"receipt":{},"intent":{},"revisions":{},"archive":{},"reconcile":"","abandon":{}}
	if timed:
		# The recovered queue starts anew. Sheets outside the registry keep
		# their references; their files are not read.
		next.carried = true
		next.time_basis = {}
		var marks: Variant = image.get("time_basis",{})
		for id: String in image.get("slots",{}):
			if store.key_for_definition(id).is_empty():
				next.slots[id] = Journal.normalize_integers(image.slots[id].duplicate(true))
				next.local = maxi(int(next.local),int(image.slots[id].local))
				for attempt: String in marks if marks is Dictionary else {}:
					if marks[attempt].id == id: next.time_basis[attempt] = {"id":id,"rule":"max","free":0}
	if not space.is_empty():
		if space == Protocol.PRECAMPAIGN:
			if not Store.valid_typed_highs(image.get("highs",{})): return false
		elif not Store.valid_highs(image.get("highs",{})): return false
		next.highs = image.get("highs",{}).duplicate(true)
		store.highs = next.highs
		if not original.is_empty() and not old_epoch and not old_device and cp.last_request_seq == original.seq:
			var receipt: Dictionary = JSON.parse_string(cp.response_body)
			if receipt.has("achievement"):
				var request: Dictionary = JSON.parse_string(original.body)
				Store.reconcile(next.highs,request.save,receipt.achievement)
	next.archive["recovery"] = {"original_sha256":source_hash,"checkpoint":cp.duplicate(true),"effect":Messages.DE.get(effect_key,""),"prior_request":original.duplicate(true)}
	for key: String in store.registered_ids():
		var definition := Definition.load_fixture(key)
		var older := false
		for suffix: String in Store.SaveRevision.SUFFIXES:
			var path := store.path_for(key,suffix)
			if not archive(path): return false
			if FileAccess.file_exists(path):
				var existing := store._parse(path,definition)
				# v6: the next open starts a sheet of an earlier raster anew.
				if timed and suffix != ".tmp" and existing.status == "older": older = true
				elif existing.status != "valid": return false
				if not space.is_empty() and suffix in [".json",".bak"]:
					# v6 archives bind the frozen score of their bytes. Without a
					# readable journal the device's own saved score is the floor;
					# the service reconciles it on the next sync.
					Store.remember(next.highs,existing.data,false,int(existing.data.performance.best_stars) if timed else -1)
		if older:
			next.local = int(next.local)+1
			next.slots[definition.id] = {"local":next.local,"digest":"".sha256_text(),"primary":null,"backup":null}
			continue
		var primary := store._parse(store.path_for(key),definition)
		if primary.status == "missing":
			if FileAccess.file_exists(store.path_for(key,".bak")) or FileAccess.file_exists(store.path_for(key,".tmp")): return false
			continue
		var progress := Protocol.progress(store.with_highs(primary.data),space)
		var time := {}
		if timed:
			time = _recover_time(next, key, definition)
			if time.is_empty(): return false
		var version: int = int(next.local)+1
		next.local = version
		var digest := JSON.stringify(progress,"",true,true).sha256_text()
		next.slots[definition.id] = {"local":version,"digest":digest}
		next.slots[definition.id].merge(time)
		# The service can know more of a recovered attempt: the larger time counts.
		for role: String in time:
			if time[role] != null: next.time_basis[time[role].binding.attempt] = {"id":definition.id,"rule":"max","free":0}
		next.entries[str(version)] = {"local":version,"id":definition.id,"operation":"snapshot","value":progress,"status":"recovery_choice",
			"base_server_revision":listings.get(definition.id,{}).get("server_revision",0),"parent_local":0}
	journal.digest = source_hash
	if timed and not _shell(next)._valid_image(): return false
	return journal.publish(next)

# A bare v6 profile over the image under construction, for archives only.
func _shell(next: Dictionary) -> RefCounted:
	var shell = load("res://model/account_profile.gd").new()
	shell._root = root
	shell._space = space
	shell._context = context.duplicate()
	shell._timed = true
	shell._blocked = ""
	shell._store = store
	shell._journal = journal
	shell._state = Journal.normalize_integers(JSON.parse_string(JSON.stringify(next, "", true, true)))
	return shell

## The recovered journal names no archive yet. Each role gets a new
## reference (Backup first) from the fixed fallback: results of every
## readable archive of the sheet stay; an open attempt keeps the largest
## lower bound of its own archives, marked incomplete, else an unknown start.
## Recovery removes nothing: with a slot temp file it stops, and the file
## stays for the operator.
func _recover_time(next: Dictionary, key: String, definition: Dictionary) -> Dictionary:
	if FileAccess.file_exists(store.path_for(key, ".tmp")): return {}
	var shell = _shell(next)
	var repair = load("res://model/time_repair.gd").new(shell)
	var extra: Dictionary = repair.records(key, definition)
	var result := {"primary": null, "backup": null}
	for role: String in ["backup", "primary"]:
		var path := store.path_for(key, ".json" if role == "primary" else ".bak")
		if not FileAccess.file_exists(path): continue
		var bytes := FileAccess.get_file_as_bytes(path)
		var data: Dictionary = store._parse_bytes(bytes, definition).data
		var sources := _sources(shell, definition, data, bytes)
		var session = repair.fallback(definition, bytes, sources, extra, load("res://model/attempt_time.gd").Clock.new())
		if session == null: return {}
		# Backup first. The caller numbers the Primary slot with the next value.
		var generation: int = int(next.local) + 1
		if role == "backup": next.local = generation
		shell._state = Journal.normalize_integers(JSON.parse_string(JSON.stringify(next, "", true, true)))
		var prepared: Dictionary = repair._files._prepare_reference(session, repair._files._expected(session, generation, bytes, true))
		if prepared.error != OK: return {}
		result[role] = prepared.reference
	return result

func _sources(shell: RefCounted, definition: Dictionary, data: Dictionary, bytes: PackedByteArray) -> Array:
	var Session = load("res://model/session.gd")
	var sources := []
	var directory := root.path_join("time-archives")
	if not DirAccess.dir_exists_absolute(directory): return sources
	for name: String in DirAccess.get_files_at(directory):
		var raw := FileAccess.get_file_as_bytes(directory.path_join(name))
		var candidate = Session.new(definition)
		Store.apply(store._parse_bytes(bytes, definition).data, candidate)
		if candidate.attempt_id != data.attempt.id: continue
		if candidate.import_time(shell.time_profile(), raw) == OK and candidate.timing != null: sources.append(candidate)
	sources.sort_custom(func(a, b) -> bool: return int(a.timing.checkpoint().active_ms) > int(b.timing.checkpoint().active_ms))
	return sources
