extends RefCounted
## Called by a collection event. Local moves, undo and help publication do no I/O here.
const Profile = preload("res://model/account_profile.gd")
const Transport = preload("res://model/sync_transport.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Schedule = preload("res://model/sync_schedule.gd")
var schedule := Schedule.new()
var busy := false
var _profile: WeakRef
var _session_token := ""
var _inventoried := false
var _inventory_conflicts := {}
var _refused_records := {}
var _retry_after := 0

## Bind one scheduler to the currently opened profile and authenticated session.
## Enter/leave, completion and reconnect use the existing D04 scheduler.
func poll(profile: Profile, transport: Transport, credentials: Dictionary) -> String:
	if not schedule.ready(): return "idle"
	schedule.due = INF
	return await collect(profile,transport,credentials)

func collect(profile: Profile, transport: Transport, credentials: Dictionary) -> String:
	if busy or profile._guest or profile._space.is_empty() or not profile.flush_confirmed(): return "pending"
	if credentials.get("account_id") != profile._context.account or credentials.get("device_id") != profile._context.device or credentials.get("generation") != profile._state.generation: return "binding"
	if _profile == null or _profile.get_ref() != profile or _session_token != credentials.get("token",""):
		_profile = weakref(profile)
		_session_token = credentials.get("token","")
		_inventoried = false
		_inventory_conflicts.clear()
		_refused_records.clear()
		schedule.auth_paused = false
		schedule.success()
	if schedule.auth_paused or schedule.now() < schedule.retry_at: return "pending"
	_retry_after = 0
	busy = true
	var result := await _collect(profile,transport,credentials)
	busy = false
	if result in ["pending","unsupported"]: schedule.transient(_retry_after)
	elif result in ["ok","conflict"]:
		_inventoried = true
		schedule.success()
	return result

func _collect(profile: Profile, transport: Transport, credentials: Dictionary) -> String:
	var server: String = profile._context.server
	var gen: String = credentials.generation
	var inventory := {}
	if not _inventoried:
		var result := await _inventory(profile,transport,credentials,inventory)
		if result != "ok": return result
		_inventory_conflicts.clear()
		_refused_records.clear()
		for id: String in inventory:
			if inventory[id].conflict_count > 0: _inventory_conflicts[id] = true
	var order: Dictionary = profile.status().get("abandon",{})
	if not order.is_empty():
		var answer := await _send(transport,server,order.path,HTTPClient.METHOD_POST,order.body,credentials)
		if answer.status != 200 or not profile.bind_checkpoint(answer.body,answer.generation): return "reconciliation"
	# Settle the one immutable request before considering any queued changes.
	var request := profile.resume_request()
	if not request.is_empty():
		if await _upload(profile,transport,credentials,request) == "pending": return "pending"
	# Dirty rows keep their original edit base. A conflicting grid stays a candidate.
	if not profile.compact_confirmed(): return "pending"
	var conflicts := _inventory_conflicts.duplicate()
	var pending: Array = profile.status().entries.values()
	pending.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return a.local < b.local)
	for entry: Dictionary in pending:
		if entry.status != "pending": conflicts[entry.id] = true
	for entry: Dictionary in pending:
		if entry.status != "pending" or (entry.operation == "snapshot" and (conflicts.has(entry.id) or _refused_records.has(entry.id))): continue
		var live: Dictionary = profile.status().entries.get(str(int(entry.local)),{})
		if live.is_empty(): continue
		request = profile.prepare(int(live.local),int(live.base_server_revision))
		if request.is_empty(): return "pending"
		var result := await _upload(profile,transport,credentials,request)
		if result == "pending": return result
		if result == "conflict": conflicts[entry.id] = true
	var records := _refused_records.duplicate()
	for id: String in inventory:
		var revision: int = int(inventory[id].server_revision)
		if revision > 0 and revision >= profile.status().revisions.get(id,{}).get("server",0):
			records[id] = {}
	for id: String in records:
		if conflicts.has(id): continue
		var key := profile._store.key_for_definition(id)
		if key.is_empty(): continue
		var record: Dictionary = records[id]
		var revision: int = int(profile.status().revisions.get(id,{}).get("server",0))
		var observed: Variant = record.get("server_revision")
		if not _refused_records.has(id) or (Protocol.count(observed) and revision > int(observed)):
			var answer := await _send(transport,server,profile.api_path("/puzzles/"+id),HTTPClient.METHOD_GET,"",credentials)
			if answer.status != 200 or answer.generation != gen: return "pending"
			record = answer.body
		if not profile.flush_confirmed(): return "pending"
		if _accept(profile,key,record): _refused_records.erase(id)
		else: _refused_records[id] = record
	if not profile.flush_confirmed(): return "pending"
	return "ok" if conflicts.is_empty() and _refused_records.is_empty() else "conflict"

func _accept(profile: Profile, key: String, record: Dictionary) -> bool:
	var definition := Profile.Definition.load_fixture(key)
	if definition.is_empty() or record.get("definition_revision") != definition.revision: return false
	var session := profile.new_session(definition)
	return session != null and profile.accept_record(session,record)


func _upload(profile: Profile, transport: Transport, credentials: Dictionary, request: Dictionary) -> String:
	var response := await _send(transport,profile._context.server,request.path,HTTPClient.METHOD_POST,request.body,credentials)
	if not profile.receive(request,response.generation,int(response.status),response.body): return "pending"
	if not profile.flush_confirmed(): return "pending"
	return "ok" if response.body.code == "ok" else "conflict"

func _send(transport: Transport, server: String, path: String, method: int, body: String, credentials: Dictionary) -> Dictionary:
	var response := await transport.send(server,path,method,body,credentials)
	_retry_after = maxi(_retry_after,int(response.retry_after))
	if response.status == 401: schedule.auth_paused = true
	return response

func _inventory(profile: Profile, transport: Transport, credentials: Dictionary, inventory: Dictionary) -> String:
	var server: String = profile._context.server
	var gen: String = credentials.generation
	var checkpoint := await _send(transport,server,profile.api_path("/device/checkpoint"),HTTPClient.METHOD_GET,"",credentials)
	if checkpoint.status == 404: return "unsupported"
	if checkpoint.generation != gen and Protocol.uuid(checkpoint.generation):
		profile.observe_generation(checkpoint.generation)
		return "reconciliation"
	if checkpoint.status != 200 or checkpoint.generation != gen: return "pending"
	if not profile.bind_checkpoint(checkpoint.body,gen): return "reconciliation"
	var suffix := "/puzzles"
	var cursors := {}
	while true:
		var page := await _send(transport,server,profile.api_path(suffix),HTTPClient.METHOD_GET,"",credentials)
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
	return "ok"
