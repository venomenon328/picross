extends Node
const Access = preload("res://model/sync_access.gd")
const Profile = preload("res://model/account_profile.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const SPACE = Protocol.PRECAMPAIGN
const SPACE_API = "/v3/spaces/" + SPACE
const Recovery = preload("res://model/account_recovery.gd")
const Migration = preload("res://model/time_migration.gd")
const Transport = preload("res://model/sync_transport.gd")
const Schedule = preload("res://model/sync_schedule.gd")
const Dialog = preload("res://book/account_dialog.gd")
const Session = preload("res://model/session.gd")
var app: Control
var profile: Profile
var access := Access.new()
var transport: Transport
var schedule := Schedule.new()
var identity := {}
var session_expiry := 0
var inventory := {}
var transport_busy := false
var changing := false
var inventory_ready := false
var problem := ""
var feedback_key := ""
var dialog: Dialog
var recovery_session := {}
var recovery_device := false
var epoch := 0
var status_key := []
## Unresolved inventory by puzzle ID: reason ("unknown" or "revision") and both
## grid revisions (0 when unknown). Kept in memory for this profile binding.
var unresolved := {}
var device_schedules := {}
## ZEIT-SYNC-B: book accounts use v6 over v4 by default.
## Its legacy journal switch keeps a synthetic account on v5 over v3.
var timed := Profile.TimeTest.timed()
## ZEIT-HÄRTUNG-B: the last migration status of an activated account.
var time_migration := ""

func space_api() -> String:
	return "/v4/spaces/" + SPACE if timed else SPACE_API

func words(key: String, values: Dictionary = {}) -> String:
	return app.account_text(key, values)

func configure(owner: Control) -> void:
	app = owner
	transport = app.book.account_transport
	dialog = Dialog.new()
	var group: VBoxContainer = app._settings_group(words("title"),"account-settings")
	group.add_child(dialog)
	dialog.configure(self)
	refresh_status()
	if not access.server.is_empty() and not access.active().is_empty(): _startup.call_deferred(access.active())

func _startup(id: String) -> void:
	if OS.has_feature("web"):
		var storage: JavaScriptObject = JavaScriptBridge.get_interface("window").picrossStorage
		while storage.pending and storage.error == "": await get_tree().process_frame
	while app.presentation_locked or (app.waiting_profile != null and not app._confirmation_failed()):
		await get_tree().process_frame
	if epoch == 0 and not changing: await resume_local(id)

func safe_switch() -> bool:
	if app.presentation_locked or app.help_pending(): return false
	app._cancel_interaction()
	if not app._flush_current(): return false
	if app.waiting_profile != null or app.guest_flush_pending(): return false
	if profile != null and not profile.flush_confirmed():
		profile.retry_local()
		return false
	if OS.has_feature("web"):
		var storage: JavaScriptObject = JavaScriptBridge.get_interface("window").picrossStorage
		if storage.pending or storage.error != "" or storage.recentPending: return false
	return true

func activate(data: Dictionary, _fresh: bool) -> bool:
	if Profile.TimeTest.active() and not Profile.TimeTest.synthetic(str(data.get("username",""))):
		problem = "sync.error"
		return false
	var target := Profile.new()
	var root := access.directory.path_join(data.account_id).path_join("spaces/v3").path_join(SPACE)
	# BS-O3: an outgoing writer of this root with an open ticket refuses the reopen.
	if app.time_reopen_blocked(root):
		problem = "action.flush"
		return false
	time_migration = Migration.upgrade(Profile.new(), root, func(old: Profile, adapter: RefCounted) -> bool:
		return old.open_space(SPACE,access.server,data.account_id,data.device_id,data.generation,false,adapter,false))
	if time_migration not in ["", "migrated"]:
		problem = "blocked.journal"
		return false
	var opened := target.open_space(SPACE,access.server,data.account_id,data.device_id,data.generation,not DirAccess.dir_exists_absolute(root),null,timed)
	if target._migration_result != "": time_migration = target._migration_result
	if not opened:
		# A fresh open can only fail with a profile block, never a slot write.
		problem = target._blocked if not target._blocked.is_empty() else "sync.error"
		return false
	var marker := {"server":data.server,"account_id":data.account_id,"device_id":data.device_id,"username":data.username}
	if not await access.publish(access.session_path(data.account_id),data) or not await access.publish(access.directory.path_join(data.account_id).path_join("identity.json"),marker) or not await access.choose(data.account_id):
		problem = "sync.choice"
		return false
	bind(target,data)
	return true

func bind(target: Profile, data: Dictionary) -> void:
	var profile_changed: bool = identity.get("account_id","") != data.get("account_id","")
	epoch += 1
	recovery_session = {}
	identity = data
	session_expiry = Time.get_unix_time_from_datetime_string(data.expires_at) if target != null else 0
	dialog.reset_form()
	profile = target
	inventory = {}
	unresolved = {}
	dialog.hide_ids()
	inventory_ready = false
	if profile:
		var key := "%s/%s/%s" % [data.server,data.account_id,data.device_id]
		if not device_schedules.has(key): device_schedules[key] = Schedule.new()
		schedule = device_schedules[key]
		schedule.active_since = INF
	else: schedule = Schedule.new()
	transport_busy = false
	problem = ""
	app.recent_signature = ""
	app.rebind_profile(profile if profile != null else app.guest_profile,profile_changed)
	if profile:
		schedule.auth_paused = identity.token.is_empty() or session_expiry <= Time.get_unix_time_from_system()
		schedule.connected()
	refresh_status()

func resume_local(account: String) -> void:
	if changing or dialog.has_code(): return
	if not safe_switch():
		show_feedback("action.flush")
		return
	start_action("action.opening")
	var data := access.credentials(account)
	if data.is_empty():
		finish_action("action.unreadable")
	elif await activate(data,false):
		finish_action("")
	else:
		finish_action("action.open_failed")

func signed_in() -> bool:
	return profile != null and not identity.token.is_empty() and not schedule.auth_paused and session_expiry > Time.get_unix_time_from_system()

func can_authenticate(action: String) -> bool:
	if access.server.is_empty(): return false
	if action == "recovery-code": return signed_in()
	return action in ["login","register","recover"] and not signed_in()

func authenticate(action: String, username: String, password: String, code: String, replace_lost: bool = false) -> void:
	if changing or dialog.has_code() or not can_authenticate(action): return
	if Profile.TimeTest.active() and not Profile.TimeTest.synthetic(username):
		# The time test mode never signs in a real account.
		show_feedback("action.open_failed")
		return
	if password.length() < 8 or password.length() > 128 or password.to_utf8_buffer().size() > 1024:
		show_feedback("action.length")
		return
	if not can_auth_switch():
		show_feedback("action.flush")
		return
	var saved := access.login_binding(username.to_lower()) if action == "login" else {}
	if saved.has("error"):
		show_feedback("action.binding")
		return
	if action == "login" and not saved.is_empty() and saved.device_id == "" and not replace_lost:
		dialog.confirm_choice("confirm.device",authenticate.bind(action,username,password,code,true))
		return
	var body := {}
	var running := ""
	match action:
		"login":
			running = "action.login"
			body = {"username":username,"password":password,"device_id":saved.get("device_id") if not replace_lost else null,"device_name":OS.get_name()}
		"register":
			running = "action.register"
			body = {"username":username,"password":password,"invitation":code,"device_name":OS.get_name()}
		"recover":
			running = "action.recover"
			body = {"username":username,"new_password":password,"recovery_code":code}
		"recovery-code":
			running = "action.renew"
			body = {"password":password}
	var stamp := epoch
	start_action(running)
	var session_headers := identity.duplicate() if action == "recovery-code" else {}
	var response := await transport.send(access.server,"/v1/auth/"+action,HTTPClient.METHOD_POST,JSON.stringify(body),session_headers)
	if stamp != epoch:
		finish_action("")
		return
	dialog.clear_secrets()
	var expected_status := 201 if action == "register" else 200
	if response.status != expected_status:
		if action == "recovery-code" and response.status == 401:
			# A wrong password and an invalid session have the same auth response.
			await read("/v1/account")
			if stamp != epoch:
				finish_action("")
				return
		finish_action(auth_error(action,response))
		return
	var result: Dictionary = response.body
	if not Protocol.uuid(response.generation):
		finish_action("action.invalid")
		return
	var issued: Variant = result.get("recovery_code")
	var valid_code := Protocol.matches(issued,"\\A[A-Za-z0-9_-]{43}\\z")
	if action in ["recover","recovery-code"]:
		if result.size() != 1 or not valid_code:
			finish_action("action.invalid")
			return
		if action == "recover":
			if identity.get("username") == username.to_lower(): schedule.auth_paused = true
			finish_action("action.changed")
		else:
			finish_action("action.renewed")
		dialog.show_code(issued)
		return
	if not valid_session(result,username,saved,replace_lost) or (not valid_code if action == "register" else issued != null):
		finish_action("action.invalid")
		return
	var data := {"server":access.server,"account_id":result.account_id,"device_id":result.device_id,"username":result.username,
		"generation":response.generation,"token":result.token,"expires_at":result.expires_at}
	var feedback := ""
	if can_auth_switch():
		var fresh := not DirAccess.dir_exists_absolute(access.directory.path_join(data.account_id))
		if await activate(data,fresh):
			feedback = "action.created" if action == "register" else "action.signed_in"
		else:
			var root := access.directory.path_join(data.account_id).path_join("spaces/v3").path_join(SPACE)
			recovery_session = data if Recovery.migration_absent(root.path_join("journal.json")) else {}
			recovery_device = replace_lost
	if feedback.is_empty():
		if action == "register":
			feedback = "action.created_retry" if recovery_session.is_empty() else "action.created_reconcile"
		else:
			feedback = "action.activate_retry" if recovery_session.is_empty() else "action.activate_reconcile"
	finish_action(feedback)
	if action == "register": dialog.show_code(issued)
	elif signed_in(): dialog.focus_actions()

func valid_session(result: Dictionary, username: String, saved: Dictionary, replace_lost: bool) -> bool:
	return (result.size() == 7 and result.has_all(["account_id","device_id","token","username","expires_at","last_request_seq","recovery_code"])
		and Protocol.uuid(result.account_id) and Protocol.uuid(result.device_id)
		and Protocol.matches(result.token,"\\A[A-Za-z0-9_-]{43}\\z") and result.username == username.to_lower()
		and Protocol.matches(result.expires_at,"\\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:[.][0-9]{6})?Z?\\z")
		and Protocol.count(result.last_request_seq)
		and (saved.is_empty() or (saved.account_id == result.account_id and (saved.device_id == result.device_id or replace_lost))))

func auth_error(action: String, response: Dictionary) -> String:
	match response.status:
		0,503:
			return "action.unavailable"
		401:
			if action == "recovery-code":
				return "action.password" if signed_in() else "action.expired"
			return "action.credentials"
		409:
			if action == "register": return "action.invitation"
			return "action.sign_in"
		422:
			return "action.input"
		429:
			return "action.limit"
	return "action.invalid"

func can_auth_switch() -> bool:
	if app.presentation_locked or app.help_pending(): return false
	return safe_switch() or (profile != null and not profile._blocked.is_empty() and app._flush_current())

func navigation_locked() -> bool:
	if dialog == null: return false
	if dialog.has_code():
		dialog.focus_code.call_deferred()
		return true
	return changing or app.help_pending()

func start_action(feedback: String) -> void:
	changing = true
	show_feedback(feedback)

func finish_action(feedback: String) -> void:
	changing = false
	show_feedback(feedback)

func show_feedback(feedback: String) -> void:
	feedback_key = feedback
	refresh_status()

func recover_inventory(session_data: Dictionary) -> Dictionary:
	var listing := {}
	var cursor := ""
	var seen := {}
	while true:
		var url := SPACE_API+"/puzzles"+("?cursor="+cursor.uri_encode() if cursor != "" else "")
		var response := await transport.send(access.server,url,HTTPClient.METHOD_GET,"",session_data)
		if response.status != 200 or response.generation != session_data.generation: return {}
		var page: Dictionary = response.body
		if page.size() != 3 or page.get("progress_space") != SPACE or not page.has_all(["items","next_cursor"]) or not page.items is Array or page.items.size() > 100: return {}
		for row: Variant in page.items:
			if not row is Dictionary or row.size() != 3 or not Protocol.matches(row.get("puzzle_id"),"\\A[A-Za-z0-9_-]{1,128}\\z") or not Protocol.count(row.get("server_revision")) or not Protocol.count(row.get("conflict_count")) or listing.has(row.puzzle_id): return {}
			listing[row.puzzle_id] = row
		if page.next_cursor == null: return {"listing":listing}
		if not Protocol.matches(page.next_cursor,"\\A[A-Za-z0-9_-]{1,1024}\\z") or page.items.is_empty() or seen.has(page.next_cursor) or seen.size() >= 2000: return {}
		cursor = page.next_cursor
		seen[cursor] = true
	return {}

func recovery_checkpoint(data: Dictionary) -> Dictionary:
	var result := await transport.send(access.server,SPACE_API+"/device/checkpoint",HTTPClient.METHOD_GET,"",data)
	if result.status == 200 and result.generation == data.generation and Protocol.valid_checkpoint(result.body,data.account_id,data.device_id,SPACE): return result.body
	return {}

func inspect_recovery() -> void:
	if changing or recovery_session.is_empty(): return
	start_action("action.inspect")
	var data := recovery_session.duplicate()
	# ZEIT-HÄRTUNG-B: the timed client rebuilds a journal v6.
	var reader := Recovery.new(access.server,data.account_id,data.device_id,data.generation,SPACE,timed)
	var pages := await recover_inventory(data)
	var cp := await recovery_checkpoint(data)
	if not pages.is_empty() and reader.inspect(cp,recovery_device):
		finish_action("action.checked")
		dialog.confirm_choice("confirm.recovery",finish_recovery.bind(reader,data),reader.effect_key)
	else: finish_action("action.mismatch")

func finish_recovery(reader: Recovery, data: Dictionary) -> void:
	if changing or data != recovery_session: return
	if not can_auth_switch():
		show_feedback("action.flush")
		return
	start_action("action.restoring")
	if await recover_bound(reader,data) and await activate(data,false):
		finish_action("action.restored")
	else:
		finish_action("action.pending")

func recover_bound(reader: Recovery, data: Dictionary) -> bool:
	var pages := await recover_inventory(data)
	var cp := await recovery_checkpoint(data)
	if pages.is_empty() or cp.is_empty() or not reader.journal.acquire(): return false
	# Keep the writer fence from confirmation through abandon and receipt.
	var ok := await restore_locked(reader,data,pages,cp)
	reader.journal.release()
	return ok

func restore_locked(reader: Recovery, data: Dictionary, pages: Dictionary, cp: Dictionary) -> bool:
	if not reader.migration_clear() or not reader.current_source(): return false
	if not reader.original.is_empty() and not reader.old_epoch and not reader.old_device and reader.original.seq == cp.last_request_seq+1:
		var order := reader.order()
		var path := reader.root.path_join("recovery-abandon.json")
		if FileAccess.file_exists(path):
			# Match the v6 journal's integer decoding after a failed send or reload.
			var saved := access.read(path)
			if reader.timed: Profile.Journal.normalize_integers(saved)
			if saved != order: return false
		if not await access.publish(path,order) or not reader.current_source(): return false
		var result := await transport.send(access.server,order.path,HTTPClient.METHOD_POST,order.body,data)
		if result.status != 200 or result.generation != data.generation or not reader.verify_receipt(result.body): return false
		cp = result.body
	if not reader.finish_locked(cp,{"progress_space":SPACE,"generation":data.generation,"items":pages.listing}): return false
	# Publishing the exact receipt and new sequence precedes reopening the sender.
	return await access.publish(reader.root.path_join("recovery-receipt.json"),{"generation":data.generation,"checkpoint":cp,"source_hash":reader.source_hash})

func logout() -> void:
	if changing or dialog.has_code() or profile == null: return
	if not safe_switch():
		show_feedback("action.flush")
		return
	start_action("action.logout")
	var original := identity.duplicate()
	var offline := original.duplicate()
	offline.token = ""
	if not await access.choose("") or not await access.publish(access.session_path(original.account_id),offline):
		finish_action("action.logout_failed")
		return
	bind(null,{})
	show_feedback("action.local_logout")
	var confirmed := false
	if not original.token.is_empty():
		var stamp := epoch
		var result := await transport.send(access.server,"/v1/auth/logout",HTTPClient.METHOD_POST,"",original)
		if epoch != stamp:
			finish_action("")
			return
		confirmed = result.status == 204 and result.generation == original.generation
	finish_action("action.logged_out" if confirmed else "action.unconfirmed")
	dialog.focus_actions()

func read(path: String, method: int = HTTPClient.METHOD_GET, raw: String = "") -> Dictionary:
	var stamp := epoch
	var result := await transport.send(access.server,path,method,raw,identity.duplicate())
	if epoch != stamp: return {}
	var api := space_api()
	# An older service without v4 leaves the work locally pending.
	if path.begins_with(api) and result.status == 404 and (path in [api+"/puzzles",api+"/device/checkpoint"] or (timed and method == HTTPClient.METHOD_POST)) \
			and not (result.body is Dictionary and result.body.has("request_seq")):
		problem = "sync.protocol"
		schedule.transient(0)
		return {}
	if result.status == 0 or result.status == 429 or result.status >= 500:
		schedule.transient(result.retry_after)
		problem = "sync.offline"
		return {}
	if Protocol.uuid(result.generation) and result.generation != identity.generation:
		profile.observe_generation(result.generation)
		schedule.auth_paused = true
		problem = "sync.generation"
		return {}
	if result.status == 401:
		schedule.auth_paused = true
		problem = "sync.login"
		return {}
	if result.generation != identity.generation:
		schedule.auth_paused = true
		problem = "sync.generation"
		return {}
	return result

func fetch_pages(path: String) -> Dictionary:
	var cursor := ""
	var seen := {}
	var items := []
	while true:
		var result := await read(path+("?cursor="+cursor.uri_encode() if cursor != "" else ""))
		if result.get("status") != 200: return {}
		var page: Dictionary = result.body
		if page.size() != 3 or page.get("progress_space") != SPACE or not page.has_all(["items","next_cursor"]) or not page.items is Array or page.items.size() > 100: return {}
		items.append_array(page.items)
		if page.next_cursor == null: break
		if not Protocol.matches(page.next_cursor,"\\A[A-Za-z0-9_-]{1,1024}\\z") or seen.has(page.next_cursor) or page.items.is_empty() or seen.size() >= 2000: return {}
		cursor = page.next_cursor
		seen[cursor] = true
	return {"items":items}

func reconcile() -> bool:
	var own := await read("/v1/account")
	if own.get("status") != 200 or own.body.get("account_id") != identity.account_id or own.body.get("device_id") != identity.device_id or own.body.get("username") != identity.username: return false
	var pages := await fetch_pages(space_api()+"/puzzles")
	if pages.is_empty(): return false
	var listing := {}
	for row: Variant in pages.items:
		if not row is Dictionary or row.size() != 3 or not Protocol.matches(row.get("puzzle_id"),"\\A[A-Za-z0-9_-]{1,128}\\z") or not Protocol.count(row.get("server_revision")) or not Protocol.count(row.get("conflict_count")) or listing.has(row.puzzle_id): return false
		listing[row.puzzle_id] = row
	var checkpoint := await read(space_api()+"/device/checkpoint")
	if checkpoint.get("status") != 200 or not profile.bind_checkpoint(checkpoint.body,identity.generation):
		if problem.is_empty(): problem = "sync.checkpoint"
		return false
	inventory = listing
	var found := {}
	for id: String in inventory:
		if not app.session_indices.has(id):
			report_unresolved(id,"unknown",0,0,found)
			continue
		if not await pull(id,found): return false
	if not await wait_for_disk(profile): return false
	inventory_ready = true
	# Only this complete pass proves that an earlier case is settled.
	unresolved = found
	problem = ""
	return true

func report_unresolved(id: String, reason: String, local: int, server: int, found: Dictionary) -> void:
	found[id] = {"reason":reason,"local":local,"server":server}
	unresolved[id] = found[id]

func wait_for_disk(owner: Profile) -> bool:
	if owner == null: return false
	while owner == profile and not owner.flush_confirmed():
		if not owner._blocked.is_empty() or owner.local_failed(): return false
		await get_tree().process_frame
	return owner == profile

func pull(id: String, found: Dictionary) -> bool:
	if not await wait_for_disk(profile): return false
	var result := await read(space_api()+"/puzzles/"+id)
	if result.get("status") == 404 and inventory[id].server_revision == 0: return true
	if result.get("status") != 200: return false
	var record: Dictionary = result.body
	var index: int = app.session_indices[id]
	var slot: Session = app.sessions[index]
	if not profile.valid_space_record(record,id): return false
	if record.get("definition_revision") != slot.definition.revision:
		report_unresolved(id,"revision",slot.definition.revision,int(record.definition_revision),found)
		return true
	if record.get("kind") == "snapshot" and profile._store.received(record.get("save"),slot).is_empty(): return false
	var state := profile.status()
	for entry: Dictionary in state.entries.values():
		if entry.id == id and entry.status != "request_abandoned":
			if record.kind == "snapshot": profile.confirm_equal(slot,record)
			return true
	if app.presentation_locked or (slot == app.session and app._puzzle_view_active()): return false
	if not (profile.accept_record(slot,record,app.time_clock) if timed else profile.accept_record(slot,record)): return false
	app.slot_status[index] = "fresh" if record.kind == "reset" else "loaded"
	if slot == app.session: app._bind_session(index)
	if app.album.visible: app.album.present(app.sessions,app.slot_status,app.slot_errors,app.catalog_error,id)
	return true

func take_checkpoint(req: Dictionary, cp: Dictionary) -> bool:
	if not Protocol.valid_checkpoint(cp,identity.account_id,identity.device_id,SPACE,timed) or cp.last_request_seq != req.seq or cp.last_request_hash != Protocol.request_hash(req): return false
	if not Access.Registry.unique_keys(cp.response_body): return false
	var receipt: Variant = JSON.parse_string(cp.response_body)
	return receipt is Dictionary and profile.receive(req,identity.generation,int(cp.response_status),receipt)

func abandon(req: Dictionary) -> void:
	if changing or transport_busy or not inventory_ready or not profile: return
	changing = true
	var cp := await read(space_api()+"/device/checkpoint")
	if cp.get("status") == 200 and Protocol.valid_checkpoint(cp.body,identity.account_id,identity.device_id,SPACE,timed):
		if cp.body.last_request_seq == req.seq:
			if not take_checkpoint(req,cp.body): problem = "sync.device"
		elif cp.body.last_request_seq == int(req.seq)-1 and profile.prepare_abandon(req):
			schedule.connected()
	changing = false

func next_request() -> Dictionary:
	var req := profile.resume_request()
	if not req.is_empty(): return req
	if not profile.compact_confirmed(): return {}
	var state := profile.status()
	if not state.has("entries"): return {}
	var chosen := {}
	var held := profile.held_times().map(func(row: Dictionary) -> String: return row.id)
	for entry: Dictionary in state.entries.values():
		if entry.status != "pending" or not profile.locally_confirmed(int(entry.local)): continue
		if entry.operation == "snapshot" and state.entries.values().any(func(row: Dictionary) -> bool: return row.id == entry.id and row.status != "pending"): continue
		if held.has(entry.id): continue
		if chosen.is_empty() or entry.local < chosen.local: chosen = entry
	if chosen.is_empty(): return {}
	return profile.prepare(int(chosen.local),int(chosen.base_server_revision))

## ZEIT-UEBERGANG-B: an attempt whose time did not start from the service's state
## reads the v4 record before its first time upload. Other sheets go first.
## False: nothing was settled, the entries stay pending and a later run retries.
func settle_times() -> bool:
	var stamp := epoch
	for row: Dictionary in profile.held_times():
		var result := await read(space_api()+"/puzzles/"+row.id)
		if epoch != stamp or result.is_empty(): return false
		if result.status not in [200,404]: continue
		var item: Session = app.sessions[app.session_indices[row.id]] if app.session_indices.has(row.id) else null
		if profile.settle_time(row.id, result.body if result.status == 200 else null, item): return true
	return false

func send_batch() -> void:
	if transport_busy or changing or app.waiting_profile != null or profile == null or not profile.flush_confirmed() or not signed_in(): return
	transport_busy = true
	var stamp := epoch
	schedule.due = INF
	if not inventory_ready and not await reconcile():
		if stamp != epoch: return
		if not schedule.auth_paused and schedule.due == INF: schedule.transient(0)
		if problem.is_empty(): problem = "sync.inventory"
	else:
		if stamp != epoch: return
		var req := next_request()
		if not req.is_empty() and not profile.status().abandon.is_empty():
			var order: Dictionary = profile.status().abandon
			var result := await read(order.path,HTTPClient.METHOD_POST,order.body)
			if epoch != stamp: return
			if result.get("status") == 200 and take_checkpoint(req,result.body):
				inventory_ready = false
				schedule.connected()
			elif not result.is_empty(): problem = "sync.abandon"
		elif not req.is_empty():
			var response := await read(req.path,HTTPClient.METHOD_POST,req.body)
			if stamp != epoch: return
			if not response.is_empty():
				if profile.receive(req,response.generation,response.status,response.body):
					var sent: Dictionary = JSON.parse_string(req.body)
					if response.body.has("achievement") and app.session_indices.has(sent.save.definition_id):
						var item: Session = app.sessions[app.session_indices[sent.save.definition_id]]
						profile.refresh_achievement(item)
						app.refresh()
					if sent.operation in ["resolve","discard","restore"] or response.body.get("outcome") == "conflict":
						inventory_ready = false
					problem = ""
					schedule.success()
					schedule.connected()
				else: problem = "sync.receipt"
		elif not profile.flush_confirmed(): schedule.connected()
		elif not profile.held_times().is_empty():
			var settled := await settle_times()
			if stamp != epoch: return
			if settled: schedule.connected()
			elif not schedule.auth_paused and schedule.due == INF: schedule.transient(0)
		else: schedule.success()
	transport_busy = false
	refresh_status()

func _process(_delta: float) -> void:
	if app == null or profile == null: return
	if not signed_in(): schedule.auth_paused = true
	if schedule.ready() and not transport_busy: send_batch()
	refresh_status()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_IN and profile != null and schedule.failures > 0: schedule.connected()

func exiting() -> void:
	if profile and inventory_ready and schedule.now() >= schedule.retry_at: send_batch()

func refresh_status() -> void:
	if app == null or dialog == null or app.account_status == null: return
	var authenticated := signed_in()
	var server_conflict := inventory.values().any(func(row: Dictionary) -> bool: return row.conflict_count > 0)
	var guest_issue: String = app.guest_problem()
	var key := [app.account_revision,guest_issue,feedback_key,profile._blocked if profile else "",epoch,changing,recovery_session.is_empty(),access.server,problem,inventory_ready,unresolved.hash(),unresolved.keys().filter(app._earned),dialog.ids_visible,transport_busy,authenticated,server_conflict,
		profile._journal.digest if profile else "",profile.flush_confirmed() if profile else true,profile.local_failed() if profile else false]
	if key == status_key: return
	status_key = key
	if OS.has_feature("web"):
		var storage: JavaScriptObject = JavaScriptBridge.get_interface("window").picrossStorage
		storage.guestStatus(words(guest_issue),guest_issue == "sync.failed")
	app.account_retry.visible = profile != null and profile.local_failed()
	var value := words("catalog.guest")
	var mode := words("profile.guest")
	var detail := words("sync.none")
	if profile:
		mode = words("profile.online" if authenticated else "profile.local", {"name":identity.username})
		var state: Dictionary = profile.status()
		var entries: Dictionary = state.get("entries",{})
		var conflict := server_conflict or entries.values().any(func(entry: Dictionary) -> bool: return entry.status in ["conflict_saved","recovery_choice","revision_conflict","conflict_limit"])
		var reason := sync_reason(state, entries, authenticated, conflict)
		detail = words(reason)
		if conflict and reason != "sync.conflict":
			detail = words("sync.combined", {"detail":detail, "conflict":words("sync.conflict")})
		if not unresolved.is_empty():
			var warning := words("sync.unresolved", {"count":unresolved.size()})
			detail = warning if reason == "sync.success" else words("sync.combined", {"detail":detail, "conflict":warning})
		value = words("catalog.profile", {"name":identity.username, "detail":detail})
	elif not guest_issue.is_empty() or not problem.is_empty():
		detail = words(guest_issue if not guest_issue.is_empty() else problem)
		value = words("catalog.guest_problem", {"detail":detail})
	if access.server.is_empty(): detail = words("sync.disabled")
	dialog.profile_status.text = mode
	dialog.sync_status.text = words("sync.status", {"detail":detail})
	dialog.show_cases(unresolved_rows())
	dialog.message.text = words(feedback_key)
	dialog.refresh_choices()
	dialog.update_interaction()
	if app.account_status.text != value:
		app.account_status.text = value
		app._layout_book()

## Known puzzles by sheet number, then unknown ones by ID. The motif name
## follows the catalog card and IDs stay out until the player shows them.
func unresolved_rows() -> Array[String]:
	var known := []
	var unknown := []
	for id: String in unresolved:
		if unresolved[id].reason == "unknown": unknown.append(id)
		else: known.append(id)
	known.sort_custom(func(a: String, b: String) -> bool: return app.Registry.ordinal(a) < app.Registry.ordinal(b))
	unknown.sort()
	var rows: Array[String] = []
	for id: String in known+unknown:
		var row: Dictionary = unresolved[id]
		var text := ""
		if row.reason == "unknown":
			text = words("sync.case", {"puzzle":words("sync.case.unknown"), "cause":words("sync.unknown")})
		else:
			var title: String = app.catalog_text.sheet(app.Registry.ordinal(id))
			if app._earned(id): title = app.catalog_text.earned_name(id,app.sessions[app.session_indices[id]].album_title())
			text = words("sync.case.revision", {"puzzle":title, "cause":words("sync.revision"), "local":row.local, "server":row.server})
		if dialog.ids_visible: text = words("sync.case.id", {"detail":text, "id":id})
		rows.append(text)
	return rows

func sync_reason(state: Dictionary, entries: Dictionary, authenticated: bool, conflict: bool) -> String:
	if profile.local_failed(): return "sync.failed"
	if not problem.is_empty(): return problem
	if state.has("error"): return state.error
	if not authenticated: return "sync.login"
	if transport_busy: return "sync.busy"
	if not profile.flush_confirmed(): return "sync.saving"
	if conflict: return "sync.conflict"
	if entries.values().any(func(entry: Dictionary) -> bool: return entry.status != "pending"): return "sync.unconfirmed"
	if not entries.is_empty(): return "sync.upload"
	return "sync.success" if inventory_ready else "sync.pending"
