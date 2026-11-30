extends RefCounted
## Called by a collection event. Local moves, undo and help publication do no I/O here.
const Profile = preload("res://model/account_profile.gd")
const Transport = preload("res://model/sync_transport.gd")
const Protocol = preload("res://model/sync_protocol.gd")
var busy := false

func collect(profile: Profile, transport: Transport, credentials: Dictionary) -> String:
	if busy or profile._guest or profile._space.is_empty() or not profile.flush_confirmed(): return "pending"
	if credentials.get("account_id") != profile._context.account or credentials.get("device_id") != profile._context.device or credentials.get("generation") != profile._state.generation: return "binding"
	busy = true
	var result := await _collect(profile,transport,credentials)
	busy = false
	return result

func _collect(profile: Profile, transport: Transport, credentials: Dictionary) -> String:
	var server: String = profile._context.server
	var gen: String = credentials.generation
	var checkpoint := await transport.send(server,profile.api_path("/device/checkpoint"),HTTPClient.METHOD_GET,"",credentials)
	if checkpoint.status == 404: return "unsupported"
	if checkpoint.generation != gen and Protocol.uuid(checkpoint.generation):
		profile.observe_generation(checkpoint.generation)
		return "reconciliation"
	if checkpoint.status != 200 or checkpoint.generation != gen: return "pending"
	if not profile.bind_checkpoint(checkpoint.body,gen): return "reconciliation"
	var inventory := {}
	var suffix := "/puzzles"
	var cursors := {}
	while true:
		var page := await transport.send(server,profile.api_path(suffix),HTTPClient.METHOD_GET,"",credentials)
		if page.status != 200 or page.generation != gen: return "pending"
		var content: Dictionary = page.body
		if content.size() != 3 or content.get("progress_space") != profile._space or not content.get("items") is Array or not content.has("next_cursor"): return "invalid"
		for item: Variant in content.items:
			if not item is Dictionary or item.size() != 3 or not Protocol.matches(item.get("puzzle_id"),"\\A[A-Za-z0-9_-]{1,128}\\z") or not Protocol.count(item.get("server_revision")) or not Protocol.count(item.get("conflict_count")) or inventory.has(item.puzzle_id): return "invalid"
			inventory[item.puzzle_id] = item
		if content.next_cursor == null: break
		if not Protocol.matches(content.next_cursor,"\\A[A-Za-z0-9_-]{1,1024}\\z") or cursors.has(content.next_cursor): return "invalid"
		cursors[content.next_cursor] = true
		suffix = "/puzzles?cursor=" + str(content.next_cursor)
	var order: Dictionary = profile.status().get("abandon",{})
	if not order.is_empty():
		var answer := await transport.send(server,order.path,HTTPClient.METHOD_POST,order.body,credentials)
		if answer.status != 200 or not profile.bind_checkpoint(answer.body,answer.generation): return "reconciliation"
		return "conflict"
	# Dirty rows keep their original edit base. A conflicting grid stays a candidate.
	var pending: Array = profile.status().entries.values()
	pending.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return a.local < b.local)
	for entry: Dictionary in pending:
		if entry.status != "pending": continue
		var request := profile.resume_request()
		if request.is_empty():
			var live: Dictionary = profile.status().entries.get(str(int(entry.local)),{})
			if live.is_empty(): continue
			request = profile.prepare(int(live.local),int(live.base_server_revision))
		if request.is_empty(): return "pending"
		var response := await transport.send(server,request.path,HTTPClient.METHOD_POST,request.body,credentials)
		if not profile.receive(request,response.generation,int(response.status),response.body): return "pending"
		if response.body.code != "ok": return "conflict"
	for id: String in inventory:
		var row: Dictionary = inventory[id]
		if row.conflict_count > 0: return "conflict"
		if row.server_revision < profile.status().revisions.get(id,{}).get("server",0): continue
		var key := profile._store.key_for_definition(id)
		if key.is_empty() or row.server_revision == 0: continue
		var record := await transport.send(server,profile.api_path("/puzzles/"+id),HTTPClient.METHOD_GET,"",credentials)
		if record.status != 200 or record.generation != gen: return "pending"
		var session := profile.new_session(Profile.Definition.load_fixture(key))
		if session == null or not profile.accept_record(session,record.body): return "conflict"
	for entry: Dictionary in profile.status().get("entries",{}).values():
		if entry.status != "pending": return "conflict"
	return "ok" if profile.flush_confirmed() else "pending"
