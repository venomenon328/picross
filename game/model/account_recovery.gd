extends RefCounted
## Recovery is scoped to the freshly authenticated account and its exclusive journal.
const Messages = preload("res://model/account_messages.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Store = preload("res://model/account_save_store.gd")
const Journal = preload("res://model/sync_journal.gd")
const Definition = preload("res://model/definition.gd")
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

func _init(server: String, account: String, device: String, gen: String, progress_space: String = "") -> void:
	context = {"server":server,"account":account,"device":device}
	generation = gen
	root = "user://p1/accounts".path_join(server.sha256_text()).path_join(account)
	space = progress_space
	if not space.is_empty():
		if not Protocol.space_id(space): return
		context.progress_space = space
		root = root.path_join("spaces/v3" if space == Protocol.PRECAMPAIGN else "spaces").path_join(space)
	journal = Journal.new(root)
	journal.space = space
	store = Store.new(root.path_join("saves"))
	store.space = space

func inspect(checkpoint: Dictionary, new_device: bool) -> bool:
	if journal == null or not valid_checkpoint(checkpoint) or not journal.acquire(): return false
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
		prefix = ("/v3/spaces/" if space == Protocol.PRECAMPAIGN else "/v2/spaces/") + space
		raw.format = Protocol.scoped_format("request-abandon",space)
		raw.progress_space = space
	return {"original":original.duplicate(true),"context":context.duplicate(),"generation":generation,
		"source_hash":source_hash,"path":prefix+"/device/abandon","method":"POST","body":JSON.stringify(raw,"",true,true)}

func finish(cp: Dictionary, listings: Dictionary) -> bool:
	if journal == null: return false
	if not space.is_empty():
		if listings.size() != 3 or listings.get("progress_space") != space or listings.get("generation") != generation or not listings.get("items") is Dictionary: return false
		listings = listings.items
		for id: Variant in listings:
			var row: Variant = listings[id]
			if not row is Dictionary or row.size() != 3 or row.get("puzzle_id") != id or not Protocol.count(row.get("server_revision")) or not Protocol.count(row.get("conflict_count")): return false
	if not Protocol.valid_checkpoint(cp,context.account,context.device,space) or not journal.acquire(): return false
	var ok := current_source() and archive(journal.path) and archive(journal.path+".tmp")
	if ok: ok = publish_recovery(cp,listings)
	journal.release()
	return ok

func publish_recovery(cp: Dictionary, listings: Dictionary) -> bool:
	if not original.is_empty() and not old_epoch and not old_device:
		if original.seq > cp.last_request_seq or (original.seq == cp.last_request_seq and not verify_receipt(cp)): return false
	var next := {"context":context.duplicate(),"generation":generation,"local":0,"sequence":cp.last_request_seq,
		"slots":{},"entries":{},"request":{},"receipt":{},"intent":{},"revisions":{},"archive":{},"reconcile":"","abandon":{}}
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
		for suffix: String in Store.SaveRevision.SUFFIXES:
			var path := store.path_for(key,suffix)
			if not archive(path): return false
			if FileAccess.file_exists(path):
				var existing := store._parse(path,definition)
				if existing.status != "valid": return false
				if not space.is_empty() and suffix in [".json",".bak"]: Store.remember(next.highs,existing.data,false)
		var primary := store._parse(store.path_for(key),definition)
		if primary.status == "missing":
			if FileAccess.file_exists(store.path_for(key,".bak")) or FileAccess.file_exists(store.path_for(key,".tmp")): return false
			continue
		var progress := Protocol.progress(store.with_highs(primary.data),space)
		var version: int = int(next.local)+1
		next.local = version
		var digest := JSON.stringify(progress,"",true,true).sha256_text()
		next.slots[definition.id] = {"local":version,"digest":digest}
		next.entries[str(version)] = {"local":version,"id":definition.id,"operation":"snapshot","value":progress,"status":"recovery_choice",
			"base_server_revision":listings.get(definition.id,{}).get("server_revision",0),"parent_local":0}
	journal.digest = source_hash
	return journal.publish(next)
