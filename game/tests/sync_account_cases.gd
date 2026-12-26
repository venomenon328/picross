extends RefCounted
## Exercises the real settings controls, account controller and local publication.
const Transport = preload("res://model/sync_transport.gd")
const Book = preload("res://tests/time_book_cases.gd")
const KINDS := ["check","reveal"]
const ACCOUNT := "a8170001-0000-4000-8000-000000000001"
const DEVICE := "a8170001-0000-4000-8000-000000000002"
const GENERATION := "a8170001-0000-4000-8000-000000000003"
const NAME := "konto-mit-zweiunddreissig-zeichn"
const DISPLAY_CODE := "x000000000000000000000000000000000000000000"

class Replies extends Transport:
	signal issued
	var calls := 0
	var next := {}
	var delayed := false
	var account_status := 0
	var settled_inventory := false
	var paths: Array[String] = []

	func send(_server: String, path: String, _method: int, _raw: String, _session: Dictionary) -> Dictionary:
		paths.append(path)
		if path == "/v1/account":
			if not settled_inventory: return {"status":account_status,"retry_after":0,"generation":GENERATION,"body":{}}
			return {"status":account_status,"retry_after":0,"generation":GENERATION,
				"body":{"account_id":ACCOUNT,"device_id":DEVICE,"username":NAME}}
		if settled_inventory and path == "/v4/spaces/precampaign-v1/puzzles": return {"status":200,"generation":GENERATION,"body":{"progress_space":"precampaign-v1","items":[],"next_cursor":null}}
		if settled_inventory and path == "/v4/spaces/precampaign-v1/device/checkpoint":
			return {"status":200,"generation":GENERATION,"body":{"format":"picross-device-checkpoint/v4","progress_space":"precampaign-v1",
				"account_id":ACCOUNT,"device_id":DEVICE,"last_request_seq":0,"last_request_hash":null,
				"response_status":null,"response_body":null}}
		if settled_inventory and path.begins_with("/v4/spaces/precampaign-v1/puzzles/"):
			return {"status":404,"generation":GENERATION,"body":{}}
		if not path.begins_with("/v1/auth/"): return {"status":0,"retry_after":0}
		calls += 1
		if delayed: await issued
		return next

## Synthetic account service with a controllable inventory. A record without a
## local definition is listed only; reading it would count as an extra request.
class Stock extends Transport:
	const Protocol = preload("res://model/sync_protocol.gd")
	const Service = preload("res://tests/time_transition_cases.gd").Service
	var services := {}
	const SPACE := "/v4/spaces/precampaign-v1"
	var owner_client: Node
	var order: Array[String] = []
	var records := {}
	var conflicts := {}
	var offline := false
	var broken := ""
	var posts := 0
	var paths: Array[String] = []
	var checkpoint := {"format":"picross-device-checkpoint/v4","progress_space":"precampaign-v1",
		"account_id":ACCOUNT,"device_id":DEVICE,"last_request_seq":0,"last_request_hash":null,
		"response_status":null,"response_body":null}

	func send(_server: String, path: String, method: int, _raw: String, _session: Dictionary) -> Dictionary:
		paths.append(path)
		if offline: return {"status":0,"retry_after":0}
		if path == "/v1/account": return answer({"account_id":ACCOUNT,"device_id":DEVICE,"username":NAME})
		if path == SPACE+"/device/checkpoint": return answer(checkpoint.duplicate(true))
		if path == SPACE+"/puzzles":
			var items := []
			for id: String in order:
				items.append({"puzzle_id":id,"server_revision":records.get(id,{}).get("server_revision",1),"conflict_count":conflicts.get(id,0)})
			return answer({"progress_space":"precampaign-v1","items":items,"next_cursor":null})
		if method == HTTPClient.METHOD_POST:
			posts += 1
			var request: Dictionary = owner_client.profile.resume_request()
			var body: Dictionary = JSON.parse_string(request.body)
			var service: Service = services.get_or_add(body.save.definition_id, Service.new())
			service.revision = records[body.save.definition_id].server_revision
			var receipt: Dictionary = service.post(request).body
			assert(path.begins_with(SPACE + "/puzzles/") and body.format == "picross-sync/v4")
			records[body.save.definition_id] = service.record()
			checkpoint.merge({"last_request_seq":request.seq,"last_request_hash":Protocol.request_hash(request),
				"response_status":200,"response_body":JSON.stringify(receipt)},true)
			return answer(receipt)
		var id := path.get_file()
		if id == broken or not records.has(id): return {"status":500,"retry_after":0,"generation":GENERATION,"body":{}}
		return answer(records[id].duplicate(true))

	func answer(body: Dictionary) -> Dictionary:
		return {"status":200,"generation":GENERATION,"body":body}

static func reply(status: int, body: Dictionary = {}) -> Dictionary:
	return {"status":status,"generation":GENERATION,"body":body}

static func session(account: String, value: Variant = null) -> Dictionary:
	return {"account_id":account,"device_id":DEVICE,"token":"a".repeat(43),"username":NAME,
		"expires_at":"2099-01-01T00:00:00.123456Z","last_request_seq":0,"recovery_code":value}

static func press(r: SceneTree, control: Control) -> void:
	r.app.info_scroll.ensure_control_visible(control)
	await r.frames()
	# A focused field can scroll into view during layout. Click the part of
	# the requested action that is still inside the visible settings page.
	var visible := control.get_global_rect().intersection(r.app.info_scroll.get_global_rect())
	if not control.is_visible_in_tree() or not visible.has_area():
		r.check(false, "SYNC-UX requested action is visible: " + control.name)
		return
	r.click_at(visible.get_center())
	await r.frames()

static func cell_transport(r: SceneTree, fixture: Replies) -> void:
	var app: Control = r.app
	var client: Node = app.accounts
	client.access.server = "https://sync-perf-%d.invalid" % Time.get_ticks_usec()
	client.access.directory = client.Profile.ROOT.path_join(client.access.server.sha256_text())
	var identity := session(ACCOUNT)
	identity.merge({"server":client.access.server,"generation":GENERATION})
	fixture.account_status = 200
	fixture.settled_inventory = true
	if not await client.activate(identity,true):
		r.check(false,"SYNC-PERF isolated account opens")
		return
	await client.send_batch()
	app.show_album()
	app.select_puzzle(0)
	await r.frames()
	r.check(client.inventory_ready and not client.transport_busy and client.schedule.due == INF,
		"SYNC-PERF inventory and startup batch settled")
	var calls := fixture.paths.size()
	var version: int = client.profile.status().local
	var point: Vector2 = app.board.global_position + app.board.view.cell_rect(Vector2i.ZERO).get_center()
	r.click_at(point, MOUSE_BUTTON_RIGHT)
	r.click(app.undo_button)
	r.click(app.redo_button)
	await r.frames()
	r.check(app.session.player.cells[0] == 0 and client.profile.locally_confirmed(version + 3)
		and app.recent.record.get("id") == app.session.definition.id and fixture.paths.size() == calls
		and client.schedule.due == INF, "SYNC-PERF cell/undo/redo publish locally without arming or sending HTTP")

static func check_snapshot(r: SceneTree, message: String, marks: Array) -> void:
	var app: Control = r.app
	var button: Button = app.actions["help-check"]
	await r.frames()
	var remaining: int = button.remaining
	r.click(button)
	var point := button.get_global_rect().get_center()
	for cell: Vector2i in [Vector2i(5,6), Vector2i(7,8)]:
		var target: Vector2 = app.board.global_position + app.board.view.cell_rect(cell).get_center()
		r.pointer_move(point,target)
		point = target
		r.check(app.coordinate.is_visible_in_tree() and app.coordinate.text == "Zeile %d · Spalte %d" % [cell.y+1,cell.x+1],
			"pointer updates one-based coordinates")
		r.check(app.check_note.is_visible_in_tree() and app.check_note.text == message and app.board.error_cells == marks,
			"confirmed snapshot survives pointer movement: " + message)
		r.check(button.remaining == remaining-1 and app.session.remaining_help("check") == remaining-1,"one charge per explicit check")

static func cleared(app: Control) -> bool:
	return not app.check_note.visible and app.check_note.text.is_empty() and app.board.error_cells.is_empty()

static func help_presentation(r: SceneTree) -> void:
	var app: Control = r.app
	var profile = app.account_profile
	app.select_puzzle(0)
	var item = app.session
	item.player.commit([{"index":1,"before":-1,"after":0}])
	app._on_commit()
	item.player.commit([{"index":0,"before":-1,"after":1}])
	app._on_commit()
	app.refresh()
	await check_snapshot(r,"1 Fehler markiert",[0])
	var journal: int = profile.status().local
	var history: Array = item.player.history.duplicate(true)
	var view_before: Dictionary = app.board.capture_view()
	var attempt: String = item.attempt_id
	for locale: String in ["en-GB","de"]:
		app.language.choose(locale)
		r.check(app.check_note.text == ("1 mistake marked" if locale == "en-GB" else "1 Fehler markiert")
			and app.board.error_cells == [0] and app.coordinate.text == app.play_text.coordinates(app.board.hover)
			and app.session == item and item.attempt_id == attempt and item.player.history == history
			and app.board.capture_view() == view_before and profile.status().local == journal,
			"I18N live check without charge, edit or view save")
	var preview_point: Vector2 = app.board.global_position + app.board.view.cell_rect(Vector2i(4,4)).get_center()
	r.pointer_button(preview_point,MOUSE_BUTTON_LEFT,true,MOUSE_BUTTON_MASK_LEFT)
	r.check(item.gesture.active,"preview started")
	app._cancel_interaction()
	r.pointer_button(preview_point,MOUSE_BUTTON_LEFT,false)
	r.check(not item.gesture.active and app.check_note.is_visible_in_tree() and app.check_note.text == "1 Fehler markiert" and app.board.error_cells == [0],"cancel preserves check")
	app._undo()
	r.check(cleared(app),"undo clears marks and text without hover")
	await check_snapshot(r,"Keine Fehler gefunden",[])
	app._redo()
	r.check(cleared(app),"redo clears clean check")
	await check_snapshot(r,"1 Fehler markiert",[0])
	app.language.choose("en-GB")
	r.check(app.actions["help-check"].disabled and app.actions["help-check"].accessibility_name.ends_with("0 uses left")
		and app.actions["help-check"].accessibility_description == "No uses left."
		and app.play_text.result(0) == "No mistakes found" and app.play_text.result(2) == "2 mistakes marked"
		and app.play_text.resolve("help.reveal_left", {"count":1}).ends_with("1 use left")
		and app.actions["help-reveal"].accessibility_name.ends_with("3 uses left"), "I18N zero, singular and plural")
	app.language.choose("de")
	var reveal_button: Button = app.actions["help-reveal"]
	await r.frames()
	var cursor: int = item.player.cursor
	r.click(reveal_button)
	r.check(item.player.cursor == cursor + 1 and item.player.history.back().size() == 1 and item.remaining_help("reveal") == 2,
		"KR-C01 real button applies one reveal action")
	r.check(cleared(app),"reveal invalidates old check")
	app.show_album()
	app.select_puzzle(1)
	var other = app.session
	other.player.commit([{"index":0,"before":-1,"after":1}])
	app._on_commit()
	app.refresh()
	await check_snapshot(r,"1 Fehler markiert",[0])
	other.player.commit([{"index":1,"before":-1,"after":0}])
	app._on_commit()
	r.check(cleared(app),"edit outside marked cells clears check")
	await check_snapshot(r,"1 Fehler markiert",[0])
	app.show_information()
	app.return_to_work()
	r.check(app.work.visible and cleared(app),"information round trip clears snapshot")
	await check_snapshot(r,"1 Fehler markiert",[0])
	app.show_album()
	r.check(cleared(app),"leaving clears snapshot before switching")
	app.select_puzzle(0)
	r.check(cleared(app),"switch clears old check without hover")
	app._ask_reset_id(item.definition.id,"ending")
	app.reset_dialog.hide()
	app._reset_selected()
	var fills := []
	for i: int in item.player.cells.size():
		var value: int = item.definition.solution[i / item.player.width][i % item.player.width]
		if value > 0: fills.append({"index":i,"before":-1,"after":value})
	var last: Dictionary = fills.pop_back()
	item.player.commit(fills)
	app._on_commit()
	app._request_help("check")
	r.check(app.check_note.is_visible_in_tree() and app.check_note.text == "Keine Fehler gefunden","clean snapshot has a visible result")
	app._undo()
	r.check(cleared(app),"clean result invalidated without hover")
	app._redo()
	app._flush_current()
	var before: int = profile.status().local
	await r.frames()
	r.click(reveal_button)
	r.check(item.player.cells[last.index] == last.after and app.board.reveal_owner == null,
		"KR-C04 final target is coloured and transient bands are cleared")
	var view: Control = app.reveal_view
	var transition := {"active":view.active,"duration":view.DURATION,"name_hidden":not app.completion_title.visible,
		"reset_disabled":app.completion_reset.disabled,"switch_disabled":app.completion_switch.disabled,
		"charged":item.help_count,"publications":int(profile.status().local)-before}
	r.check(view.active and not app.completion_title.visible and app.completion_reset.disabled and app.completion_switch.disabled,"finishing reveal enters gated presentation")
	r.check(item.completed and item.help_count == 2 and item.best_stars == 1 and transition.publications == 1,"finishing reveal saves and charges exactly once")
	var start: int = view.started_usec
	app.refresh()
	r.check(view.active and view.started_usec == start,"refresh preserves the running transition")
	# Completion uses the monotonic clock. Scene timers may advance at a
	# different rate on a busy runner. Observe until settled or the deadline.
	var deadline := start + 5_000_000
	while view.active and Time.get_ticks_usec() < deadline:
		await r.process_frame
	transition["settled"] = {"active":view.active,"elapsed":view.elapsed,"name_visible":app.completion_title.visible,
		"switch_visible":app.completion_switch.visible,"reset_enabled":not app.completion_reset.disabled}
	r.check(not view.active and app.completion_switch.visible and app.completion_title.visible and not app.completion_reset.disabled,"transition settles to normal ending")
	app.show_album()
	app.select_puzzle(0)
	r.check(not view.active and app.ending.visible and item.completed,"solved reentry stays stable")
	transition["stable_reentry"] = app.ending.visible and not view.active
	transition["best_stars"] = item.best_stars
	r.help_transition = transition
	app.show_album()

## Confirms at once, but lets a case change the page during the save.
class Intruder extends RefCounted:
	var change: Callable
	func confirm_local(ticket: Dictionary, callback: Callable) -> void:
		if change.is_valid(): change.call()
		callback.call(ticket,true)

## HILFE-STATUS: the button shows exactly this reason (empty: usable).
static func help_shows(app: Control, kind: String, reason: String) -> bool:
	var button: Button = app.actions["help-"+kind]
	return button.disabled == not reason.is_empty() \
		and button.accessibility_description == ("" if reason.is_empty() else app.play_text.resolve(reason))

## The action itself must refuse too, without a use, a cell or a request.
static func help_refuses(app: Control, kind: String) -> bool:
	var uses: Dictionary = app.session.help_uses.duplicate()
	var cells: Variant = app.session.player.cells.duplicate()
	app._request_help(kind)
	return app.session.help_uses == uses and app.session.player.cells == cells and not app.help_pending()

static func both_blocked(r: SceneTree, reason: String, message: String) -> void:
	for kind: String in KINDS:
		r.check(help_shows(r.app,kind,reason) and help_refuses(r.app,kind) and help_shows(r.app,kind,reason),
			"HS "+message+": "+kind)

## One real zoom step in a direction this window and UI scale still allow.
static func zoom_once(r: SceneTree) -> void:
	var app: Control = r.app
	var before: float = app.board.view.cell_size
	app._update_actions()
	r.click(app.actions["plus" if app.actions["minus"].disabled else "minus"])
	r.check(app.board.view.cell_size != before and not app.save_timer.is_stopped(),"HS zoom leaves a view to save")

static func both_free(app: Control) -> bool:
	return help_shows(app,"check","") and help_shows(app,"reveal","")

static func edit(app: Control, index: int, after: int) -> void:
	app.session.player.commit([{"index":index,"before":app.session.player.cells[index],"after":after}])
	app._on_commit()
	app.refresh()

static func help_status(r: SceneTree) -> void:
	await help_reasons(r)
	await help_slots(r)
	for kind: String in KINDS: await help_save(r,kind)
	await help_intruders(r)
	await help_writer(r)

static func help_sheet(r: SceneTree, area: String, adapter: RefCounted = null) -> RefCounted:
	var profile := Book.local("help-status/"+area)
	r.check(profile.open_guest(Book.SPACE,true,adapter),"HS isolated guest: "+area)
	r.app.rebind_profile(profile)
	r.app.select_puzzle(0)
	await r.frames()
	return profile

static func help_reasons(r: SceneTree) -> void:
	var app: Control = r.app
	await help_sheet(r,"reasons")
	r.check(help_shows(app,"check","help.blank") and help_refuses(app,"check") and help_shows(app,"reveal",""),
		"HS blank sheet blocks only the check")
	var item = app.session
	var empty: int = -1
	for i: int in item.player.cells.size():
		if item.reveal_value(i) == 0:
			empty = i
			break
	edit(app,empty,0)
	r.check(both_free(app),"HS a sheet with only X allows both helps")
	# Real input: a stroke and a held ruler, each up to its release.
	var point: Vector2 = app.board.global_position + app.board.view.cell_rect(Vector2i(4,4)).get_center()
	r.pointer_button(point,MOUSE_BUTTON_LEFT,true,MOUSE_BUTTON_MASK_LEFT)
	await r.frames()
	r.check(item.gesture.active,"HS stroke runs")
	both_blocked(r,"help.stroke","running stroke")
	r.check(item.gesture.active,"HS refused click keeps the stroke")
	app._cancel_interaction()
	r.pointer_button(point,MOUSE_BUTTON_LEFT,false)
	await r.frames()
	r.check(both_free(app),"HS ended stroke releases both")
	r.pointer_button(point,MOUSE_BUTTON_MIDDLE,true,MOUSE_BUTTON_MASK_MIDDLE)
	await r.frames()
	both_blocked(r,"help.stroke","held ruler")
	r.check(app.board.ruler_button == MOUSE_BUTTON_MIDDLE,"HS refused click keeps the ruler")
	r.pointer_button(point,MOUSE_BUTTON_MIDDLE,false)
	await r.frames()
	r.check(both_free(app),"HS released ruler releases both")
	for owner: String in ["clue_press_owned","pick_owned"]:
		app.board.set(owner,true)
		await r.frames()
		both_blocked(r,"help.stroke",owner)
		app.board.set(owner,false)
		await r.frames()
		r.check(both_free(app),"HS released again: "+owner)
	# Short blocks without a reason of their own stop only the click.
	app.application_focused = false
	for kind: String in KINDS:
		r.check(help_shows(app,kind,"") and help_refuses(app,kind),"HS lost focus refuses the click: "+kind)
	app.application_focused = true
	for count: int in 3:
		app._request_help("check")
		r.check(item.remaining_help("check") == 2-count,"HS X-only check is one use")
	r.check(help_shows(app,"check","help.empty") and help_refuses(app,"check") and help_shows(app,"reveal",""),
		"HS exhausted check leaves the reveal usable")
	# Every filled cell is marked, the last one wrongly: nothing left to reveal.
	var fills := []
	for i: int in item.player.cells.size():
		var value: int = item.reveal_value(i)
		if value > 0: fills.append({"index":i,"before":-1,"after":value})
	fills.back().after = 0
	item.player.commit(fills)
	app._on_commit()
	app.refresh()
	r.check(not item.completed and help_shows(app,"reveal","help.none") and help_refuses(app,"reveal"),"HS no candidate blocks the reveal")
	app.select_puzzle(1)
	await Book.solve(r)
	r.check(app.session.completed,"HS second sheet solved")
	both_blocked(r,"help.inactive","solved sheet")
	app.show_album()

## Recovered and invalid Backup states, reached on loading and by a late save.
static func help_slots(r: SceneTree) -> void:
	var app: Control = r.app
	var write: Callable = preload("res://tests/sync_cases.gd").write
	var profile := await help_sheet(r,"slots")
	var id: String = app.session.definition.id
	var key: String = profile._store.key_for_definition(id)
	edit(app,0,0)
	edit(app,1,0)
	r.check(both_free(app),"HS loaded slot allows both helps")
	for state: String in ["recovered","backup_invalid"]:
		app.show_album()
		write.call(profile._store.path_for(key) if state == "recovered" else profile._store.path_for(key,".bak"),"damaged")
		app.rebind_profile(profile)
		app.select_puzzle(0)
		await r.frames()
		r.check(app.slot_status[0] == state,"HS slot state "+state)
		both_blocked(r,"help.save",state)
		app._ask_repair_id(id)
		app.repair_dialog.hide()
		app.repair_dialog.confirmed.emit()
		app.select_puzzle(0)
		await r.frames()
		r.check(app.slot_status[0] == "loaded" and both_free(app),"HS repair releases both: "+state)
	# A late save finds the damage, by itself or through the click. No frame
	# passes before the display follows.
	for trigger: String in ["timer","check","reveal"]:
		var uses: Dictionary = app.session.help_uses.duplicate()
		write.call(profile._store.path_for(key),"damaged")
		zoom_once(r)
		if trigger == "timer": app.save_timer.timeout.emit()
		else: r.click(app.actions["help-"+trigger])
		r.check(app.slot_status[0] == "recovered" and app.session.help_uses == uses,"HS late save reports the damaged slot: "+trigger)
		both_blocked(r,"help.save","late slot change by "+trigger)
		app._ask_repair_id(id)
		app.repair_dialog.hide()
		app.repair_dialog.confirmed.emit()
		app.select_puzzle(0)
		await r.frames()
	app.show_album()

## The click after a zoom only starts the save. Nothing is caught up later.
static func help_save(r: SceneTree, kind: String) -> void:
	var app: Control = r.app
	var adapter := Book.Sync.Deferred.new()
	var profile := await help_sheet(r,"save-"+kind)
	edit(app,0,0)
	r.check(app._flush_current(),"HS saved base")
	await r.frames()
	profile._adapter = adapter
	var item = app.session
	var cells: Variant = item.player.cells.duplicate()
	var button: Button = app.actions["help-"+kind]
	zoom_once(r)
	r.check(adapter.deliveries.is_empty() and both_free(app),"HS zoom waits for its save")
	r.click(button)
	r.check(adapter.deliveries.size() == 1,"HS click starts the outstanding save")
	both_blocked(r,"help.pending","unconfirmed save")
	r.click(button)
	await r.frames()
	both_blocked(r,"help.pending","still unconfirmed")
	Book.Help.reply(adapter.deliveries[0],false)
	await r.frames()
	both_blocked(r,"help.pending","rejected confirmation")
	profile.retry_local()
	await r.frames()
	both_blocked(r,"help.pending","retried confirmation")
	Book.Help.reply(adapter.deliveries[1],true)
	await r.frames()
	r.check(both_free(app) and item.help_uses.is_empty() and item.player.cells == cells and adapter.deliveries.size() == 2,
		"HS confirmation releases both without a late help: "+kind)
	# The same for a save the page starts by itself.
	zoom_once(r)
	app.save_timer.timeout.emit()
	both_blocked(r,"help.pending","automatic save")
	Book.Help.reply(adapter.deliveries[2],true)
	await r.frames()
	# A double click reserves one use; the sheet cannot be left before it.
	r.click(button)
	r.click(button)
	app.show_album()
	r.check(app.help_pending() and app.work.visible and app.session == item and adapter.deliveries.size() == 4
		and item.help_uses.is_empty() and item.player.cells == cells and help_shows(app,"check","help.pending")
		and help_shows(app,"reveal","help.pending"),"HS double click waits as one hidden help: "+kind)
	Book.Help.reply(adapter.deliveries[3],true)
	await r.frames()
	r.check(item.help_uses.size() == 1 and item.remaining_help(kind) == 2 and adapter.deliveries.size() == 4,
		"HS double click is one use: "+kind)
	# A click that only saved never reaches the next sheet.
	var uses: Dictionary = item.help_uses.duplicate()
	zoom_once(r)
	r.click(button)
	app.show_album()
	app.select_puzzle(1)
	await r.frames()
	for index: int in range(4,adapter.deliveries.size()): Book.Help.reply(adapter.deliveries[index],true)
	await r.frames()
	r.check(app.session != item and app.session.help_uses.is_empty() and item.help_uses == uses,
		"HS sheet change drops the click: "+kind)
	profile._adapter = profile._journal
	app.show_album()

## The decision repeats after the save, on the state that then holds.
static func help_intruders(r: SceneTree) -> void:
	var app: Control = r.app
	var profile := await help_sheet(r,"intruder")
	edit(app,0,0)
	var item = app.session
	var other = app.sessions[1]
	var attempt: String = item.attempt_id
	var adapter := Intruder.new()
	var changes := {
		"attempt":func() -> void: item.attempt_id = other.attempt_id,
		"sheet":func() -> void: app.session = other}
	for name: String in changes:
		for kind: String in KINDS:
			app._flush_current()
			zoom_once(r)
			adapter.change = changes[name]
			profile._adapter = adapter
			app._request_help(kind)
			profile._adapter = profile._journal
			var changed: bool = item.attempt_id != attempt or app.session == other
			item.attempt_id = attempt
			app.session = item
			r.check(changed and not app.help_pending() and item.help_uses.is_empty() and other.help_uses.is_empty(),
				"HS change during the save ends the click: %s %s" % [name,kind])
	app.refresh()
	app._flush_current()
	zoom_once(r)
	app._request_help("check")
	r.check(item.help_uses.size() == 1,"HS an immediately confirmed save keeps the first click")
	app.show_album()

## v6: a second save queues in the one writer behind the open ticket.
static func help_writer(r: SceneTree) -> void:
	var app: Control = r.app
	var adapter := Book.Sync.Deferred.new()
	var profile := Book.local("help-status/writer")
	r.check(Book.open(profile,true,true),"HS isolated v6 guest")
	await Book.bind_app(r,profile,Book.Clock.new())
	app.select_puzzle(0)
	await r.frames()
	await Book.cell(r,Vector2i.ZERO)
	r.check(app.time_writer != null and app.time_writer._session == app.session and both_free(app),"HS bound writer allows both helps")
	profile._adapter = adapter
	zoom_once(r)
	r.click(app.actions["help-reveal"])
	r.check(adapter.deliveries.size() == 1,"HS v6 click starts the save")
	both_blocked(r,"help.pending","v6 unconfirmed save")
	zoom_once(r)
	app.save_timer.timeout.emit()
	Book.Help.reply(adapter.deliveries[0],true)
	r.check(profile.flush_confirmed() and app._help_state() == "help.pending","HS queued writer job still blocks")
	await r.frames()
	r.check(adapter.deliveries.size() == 2,"HS writer publishes its queued view")
	both_blocked(r,"help.pending","v6 queued save")
	Book.Help.reply(adapter.deliveries[1],true)
	await r.frames()
	r.check(both_free(app) and app.session.help_uses.is_empty(),"HS v6 release without a late help")
	r.click(app.actions["help-reveal"])
	Book.Help.reply(adapter.deliveries[2],true)
	for index: int in range(3,adapter.deliveries.size()+3):
		if index < adapter.deliveries.size(): Book.Help.reply(adapter.deliveries[index],true)
		await r.frames()
	r.check(app.session.remaining_help("reveal") == 2 and app.session.help_uses.size() == 1,"HS v6 next click is one use")
	profile._adapter = profile._journal
	app.show_album()

static func recovery(r: SceneTree, profile: RefCounted) -> void:
	var app: Control = r.app
	var key: String = profile._store.key_for_definition(app.sessions[0].definition.id)
	var id: String = app.sessions[0].definition.id
	var primary: String = profile._store.path_for(key)
	var backup: String = profile._store.path_for(key,".bak")
	app.rebind_profile(profile)
	app.select_puzzle(0)
	if app.session.completed:
		app._ask_reset_id(id,"ending")
		app.reset_dialog.hide()
		app._reset_selected()
	app._save_current()
	app._save_current()
	app.show_album()
	var best: int = app.sessions[0].best_stars
	var writer = preload("res://tests/sync_cases.gd")
	writer.write(primary,"broken primary")
	app.rebind_profile(profile)
	r.check(app.slot_status[0] == "recovered","recovered card")
	app.select_puzzle(0)
	await r.frames()
	r.check(app.actions["help-reveal"].disabled, "KR-C02 recovery blocks reveal availability")
	var recovery_count: int = app.session.help_count
	app._request_help("reveal")
	r.check(app.session.help_count == recovery_count, "KR-C02 guarded recovery action spends nothing")
	app.show_album()
	app._ask_repair_id(id)
	app.language.choose("en-GB")
	r.check(app.repair_id == id and app.repair_dialog.dialog_text.contains("valid backup will replace")
		and app.repair_dialog.get_ok_button().text == "Restore backup", "I18N backup to primary")
	app.language.choose("de")
	app.repair_dialog.get_cancel_button().pressed.emit()
	app.repair_dialog.hide()
	r.check(app.repair_id.is_empty() and FileAccess.get_file_as_string(primary) == "broken primary","cancel keeps damaged primary")
	app._ask_repair_id(id)
	app.repair_dialog.hide()
	app.repair_dialog.confirmed.emit()
	app.select_puzzle(0)
	app._request_help("reveal")
	r.check(app._save_current() and profile.new_session(app.session.definition).help_uses == app.session.help_uses and app.session.help_count > 0,"bound backup supports help, save and fresh load")
	app.show_album()
	writer.write(primary,"unreadable")
	writer.write(backup,"damaged")
	app.rebind_profile(profile)
	app._ask_reset_id(id)
	app.language.choose("en-GB")
	r.check(app.reset_id == id and app.reset_dialog.dialog_text.contains("best result will be kept")
		and app.reset_dialog.get_ok_button().text == "Start over", "I18N restart keeps best")
	app.language.choose("de")
	app.reset_dialog.get_cancel_button().pressed.emit()
	app.reset_dialog.hide()
	r.check(app.reset_id.is_empty() and FileAccess.get_file_as_string(primary) == "unreadable" and FileAccess.get_file_as_string(backup) == "damaged","cancel keeps both originals")
	var marker: String = profile._store.SaveRevision.marker_path(profile._store,key)
	writer.write(marker,"pending")
	r.check(profile.restart_error_slot(id) == null and FileAccess.get_file_as_string(primary) == "unreadable","open revision marker blocks explicit restart")
	DirAccess.remove_absolute(marker)
	writer.write(backup,JSON.stringify({"definition_id":"foreign"}))
	r.check(profile.restart_error_slot(id) == null and FileAccess.get_file_as_string(backup).contains("foreign"),"foreign slot envelope protected")
	writer.write(backup,"damaged")
	app._ask_reset_id(id)
	app.reset_dialog.hide()
	app.reset_dialog.confirmed.emit()
	app.select_puzzle(0)
	app._request_help("reveal")
	var ok: bool = app._save_current()
	var reopened = profile.new_session(app.session.definition)
	r.check(ok and reopened != null and reopened.attempt_id == app.session.attempt_id and reopened.help_count == 1 and reopened.best_stars == best,"confirmed error-card restart supports help, save and reload with retained best")
	app.show_album()

static func language_cases(r: SceneTree, fixture: Replies) -> void:
	var app: Control = r.app
	var client: Node = app.accounts
	var panel: Control = client.dialog
	var group = app.settings_panel.get_node("account-settings")
	r.check(app.language.active == "en-GB" and not app.account_overrides.is_empty()
		and app.account_status.text == "Guest" and group.heading.text == "Player account"
		and panel.action_buttons.login.accessibility_name == "Sign in", "Account uses bundled English on first display")
	app.account_sources.en = PackedByteArray()
	app._apply_language("en")
	r.check(app.account_status.text == "Gast" and app.actions.menu.tooltip_text == "Open settings",
		"Explicit empty account source overrides only that bundle")
	app.account_sources.en = JSON.stringify({"format":"picross-account-preview/v1","locale":"en",
		"overrides":{"login":"Enter","local.open":"Open {wrong}","profile.online":"{name} in"}}).to_utf8_buffer()
	app._apply_language("en")
	r.check(panel.action_buttons.login.text == "Enter" and client.words("local.open",{"name":NAME}) == NAME+" lokal öffnen"
		and client.words("profile.online",{"name":NAME}) == NAME+" in", "Bad placeholder falls back per account entry")
	app.account_sources.clear()
	app.language.choose("de")
	var server: String = client.access.server
	client.access.server = ""
	client.refresh_status()
	app.language.choose("en-GB")
	r.check(panel.sync_status.text.contains("not configured") and not panel.actions.visible,
		"Unconfigured account service stays inactive")
	client.access.server = server
	client.refresh_status()
	client.problem = "unknown-private-error"
	client.refresh_status()
	r.check(not app.account_status.text.contains("private") and panel.sync_status.text.contains("Couldn’t check"),
		"Unknown reason cannot leak into either status")
	client.problem = ""
	app.language.choose("de")
	r.check(fixture.paths.is_empty() and group.accessibility_name == "Spielerkonto", "Guest language switches are local")

static func confirmations(r: SceneTree, fixture: Replies) -> void:
	var app: Control = r.app
	var client: Node = app.accounts
	var panel: Control = client.dialog
	var calls := fixture.paths.size()
	var accepted := []
	panel.confirm_choice("confirm.recovery",func() -> void: accepted.append(true), "effect.abandon")
	var modal: ConfirmationDialog = panel.question
	app.language.choose("en-GB")
	r.check(modal.visible and modal.title == "Confirm account action" and modal.dialog_text.contains("Both sets")
		and modal.get_ok_button().text == "Confirm" and modal.get_cancel_button().text == "Cancel",
		"Open recovery question retains its effect and both actions")
	modal.get_cancel_button().pressed.emit()
	await r.frames()
	r.check(accepted.is_empty(), "Cancel preserves protected data")
	panel.confirm_choice("confirm.device",func() -> void: accepted.append(true))
	app.language.choose("de")
	r.check(panel.question.dialog_text.contains("Gerätekennung"),"Device question updates in place")
	panel.question.get_ok_button().pressed.emit()
	await r.frames()
	r.check(accepted.size() == 1 and fixture.paths.size() == calls,"Only an explicit confirmation invokes the action")

static func pending_upload(r: SceneTree, fixture: Replies) -> void:
	var app: Control = r.app
	var client: Node = app.accounts
	var panel: Control = client.dialog
	client.schedule.due = INF
	# The edits started offline. Confirm the missing service time first.
	for row: Dictionary in client.profile.held_times():
		r.check(await client.settle_times(),"v4 time basis confirmed before preparing "+str(row.id))
	var request: Dictionary = client.next_request()
	app.show_information("settings")
	client.refresh_status()
	await r.frames()
	var button: Button = r.caption_button(panel.choices,"Offenen Auftrag abbrechen …") as Button
	if request.is_empty() or button == null:
		r.check(false,"Pending upload can be cancelled")
		return
	var before := fixture.paths.size()
	var digest: String = client.profile._journal.digest
	await press(r,button)
	app.language.choose("en-GB")
	r.check(panel.question.dialog_text.contains("Cancel this pending upload") and button.text == "Cancel pending upload …",
		"Open cancellation and its source action switch together")
	panel.question.get_cancel_button().pressed.emit()
	await r.frames()
	r.check(client.profile._journal.digest == digest and client.profile.resume_request() == request
		and fixture.paths.size() == before,"Switch and cancel keep the original upload intact")
	await press(r,button)
	app.language.choose("de")
	panel.question.get_ok_button().pressed.emit()
	r.check(fixture.paths.size() == before+1 and fixture.paths.back().ends_with("/device/checkpoint")
		and not client.profile.status().abandon.is_empty(),"Only confirmation checks the receipt and records cancellation")
	client.schedule.due = INF
	app.show_album()
	await r.frames()

static func guest_binding(r: SceneTree, guest: RefCounted) -> void:
	var app: Control = r.app
	var item = app.sessions[0]
	var id: String = item.definition.id
	var adapter := preload("res://tests/sync_cases.gd").Deferred.new()
	guest._adapter = adapter
	guest._confirm(item.slot_generation)
	app.rebind_profile(guest)
	var first: Array = adapter.deliveries[0]
	r.check(app.session == null and app.choices.is_empty() and not app.recent_panel.visible and not app.accounts.safe_switch(),
		"Reopening a guest offers neither replacement play nor reset before confirmation")
	var foreign: Dictionary = first[0].duplicate(true)
	foreign.context.server = "https://foreign.invalid"
	first[1].call(foreign,true)
	await r.frames()
	r.check(app.sessions.is_empty() and not guest.flush_confirmed(),"Foreign completion cannot release slots")
	first[1].call(first[0],false)
	await r.frames()
	r.check(app.choices.is_empty() and app.save_retry.is_visible_in_tree(),"Failed reopen offers local retry")
	if not app.save_retry.is_visible_in_tree(): return
	app.save_retry.pressed.emit()
	first[1].call(first[0],true)
	await r.frames()
	r.check(app.session == null and adapter.deliveries.size() == 2,"Old success cannot acknowledge retry")
	var retry: Array = adapter.deliveries[1]
	retry[1].call(retry[0],true)
	await r.frames()
	var bound = app.session
	r.check(bound != null and app.slot_status[0] == "loaded" and app.album.items.get(id) == bound
		and bound.player.cells == item.player.cells and guest._current_session(bound),
		"Matching retry automatically binds the saved guest and card")
	retry[1].call(retry[0],false)
	await r.frames()
	r.check(app.session == bound and guest.flush_confirmed(),"Late duplicate never rebuilds play")
	guest._adapter = guest._journal

static func filled(item: RefCounted) -> Array:
	var changes := []
	for i: int in item.player.cells.size():
		var value: int = item.definition.solution[i / item.player.width][i % item.player.width]
		if value > 0 and item.player.cells[i] != value: changes.append({"index":i,"before":item.player.cells[i],"after":value})
	return changes

## A server version of one puzzle with its first cell filled correctly.
static func stored(client: Node, item: RefCounted, revision: int) -> Dictionary:
	var copy = client.Session.new(item.definition)
	copy.start_attempt("precampaign-v1")
	copy.player.commit([filled(copy).front()])
	var save: Dictionary = client.Protocol.progress(client.profile._store.slot_snapshot(copy,copy.view_state),"precampaign-v1")
	save.definition_revision = revision
	return {"save":save,"time":null,"completions":[],"validation":"progress_structure_checked","progress_space":"precampaign-v1","performance":save.performance,
		"puzzle_id":item.definition.id,"definition_revision":revision,"server_revision":1,"kind":"snapshot",
		"device_id":DEVICE,"device_name":"Test","updated_at":"2026-01-01T00:00:00Z"}

static func inventory_pass(client: Node) -> void:
	client.inventory_ready = false
	await client.send_batch()

static func case_texts(client: Node) -> Array[String]:
	var result: Array[String] = []
	for line: Label in client.dialog.find_children("*","Label",true,false):
		if line.is_visible_in_tree(): result.append(line.text)
	return result

static func shows(client: Node, part: String) -> bool:
	return case_texts(client).any(func(text: String) -> bool: return text.contains(part))

static func case_layout(r: SceneTree, size: Vector2i, scale: float) -> void:
	var app: Control = r.app
	var client: Node = app.accounts
	r.surface.size = size
	app.set_ui_scale(scale)
	app.show_information("settings")
	await r.frames()
	var scroll: Rect2 = app.info_scroll.get_global_rect()
	var bottom := -INF
	for line: Label in client.dialog.case_lines.get_children():
		var box := line.get_global_rect()
		r.check(box.position.x >= scroll.position.x and box.end.x <= scroll.end.x+1 and box.position.y >= bottom
			and line.get_minimum_size().y <= box.size.y+1 and line.get_minimum_size().x <= box.size.x+1,
			"SYNC-DIAG S05 wrapped case stays inside the settings at %s" % size)
		bottom = box.end.y
	r.check(client.dialog.ids_button.get_global_rect().position.y >= bottom,"SYNC-DIAG S05 ID switch follows the cases at %s" % size)
	app.show_album()
	await r.frames()
	var status: Rect2 = app.account_status.get_global_rect()
	r.check(app.account_status.get_minimum_size().y <= status.size.y+1 and Rect2(Vector2.ZERO,size).encloses(status)
		and status.end.y <= app.album.summary.global_position.y and not status.intersects(app.album.navigation.get_global_rect())
		and app.album.summary.get_global_rect().end.y <= app.album.notice_area.global_position.y+1,
		"SYNC-DIAG S05 catalog status never covers the hit count at %s" % size)

static func diagnoses(r: SceneTree) -> void:
	const FOREIGN := "pz-geheimes-motiv"
	const CAUSE := "Inkompatible Rasterrevision."
	const WARNING := "Ungeklärte Rätselstände: %d"
	const LONG := "Ein ausgesprochen langer Motivname mit Donaudampfschifffahrtsgesellschaftskapitänsmütze"
	var app: Control = r.app
	var client: Node = app.accounts
	var panel: Control = client.dialog
	var transport = client.transport
	var stock := Stock.new()
	stock.owner_client = client
	client.add_child(stock)
	client.transport = stock
	client.set_process(false)
	client.access.server = "https://sync-diag-%d.invalid" % Time.get_ticks_usec()
	client.access.directory = client.Profile.ROOT.path_join(client.access.server.sha256_text())
	var guest_text: String = app.account_status.text
	app.show_information("settings")
	r.check(guest_text == "Gast" and not shows(client,"ID"),"SYNC-DIAG S05 guest shows no diagnosis")
	var identity := session(ACCOUNT)
	identity.merge({"server":client.access.server,"generation":GENERATION})
	if not await client.activate(identity,true):
		r.check(false,"SYNC-DIAG isolated account opens")
		return
	var a = app.sessions[0]
	var b = app.sessions[1]
	var first: String = a.definition.id
	var second: String = b.definition.id
	var local: int = a.definition.revision
	var sheet: String = app.catalog_text.sheet(app.Registry.ordinal(first))
	stock.records[first] = stored(client,a,local+7)
	stock.records[second] = stored(client,b,b.definition.revision)
	stock.order.assign([first,second])
	var before: Array = a.player.cells.duplicate()
	app.show_information("settings")
	await inventory_pass(client)
	await r.frames()
	a = app.sessions[0]
	b = app.sessions[1]
	r.check(a.player.cells == before and app.slot_status[0] == "fresh" and b.player.cells == Array(stock.records[second].save.cells) and app.slot_status[1] == "loaded",
		"SYNC-DIAG S01/S06 only the compatible version is adopted")
	r.check(stock.paths.size() == 5 and stock.posts == 0,"SYNC-DIAG S01 needs no request beyond the regular pass")
	r.check(shows(client,CAUSE) and shows(client,"Lokal: Revision %d · Server: Revision %d" % [local,local+7]) and shows(client,sheet),
		"SYNC-DIAG S01 names the sheet, cause and both revisions")

	# Solve and upload B. This block also runs against older clients.
	app.show_album()
	app.select_puzzle(1)
	b.player.commit(filled(b))
	b.evaluate()
	app._on_commit()
	app.show_album()
	await r.frames()
	await client.send_batch()
	await r.frames()
	r.check(b.completed and stock.posts == 1 and client.profile.status().entries.is_empty(),"SYNC-DIAG S02 B is solved and its upload confirmed")
	r.check(app.account_status.visible and app.account_status.text.contains(WARNING % 1) and not app.account_status.text.contains("Synchronisiert"),
		"SYNC-DIAG S02 catalog warning survives the upload of B")
	app.show_information("settings")
	await r.frames()
	r.check(shows(client,CAUSE) and shows(client,"Server: Revision %d" % (local+7)) and not shows(client,"Synchronisiert"),
		"SYNC-DIAG S02 the cause of A survives the upload of B")
	if client.get("unresolved") == null: return

	# Both inventory orders keep both cases, without reading the unknown record.
	for order: Array in [[FOREIGN,first,second],[second,first,FOREIGN]]:
		stock.order.assign(order)
		stock.paths.clear()
		await inventory_pass(client)
		r.check(client.unresolved.size() == 2 and client.unresolved[first] == {"reason":"revision","local":local,"server":local+7}
			and client.unresolved[FOREIGN].reason == "unknown" and not stock.paths.any(func(path: String) -> bool: return path.contains(FOREIGN)),
			"SYNC-DIAG S03 both causes recorded for "+str(order))
		r.check(panel.case_rows.size() == 2 and panel.case_rows[0].begins_with(sheet+": ") and panel.case_rows[1] == "Unbekanntes Rätsel: Unbekannte Rätseldefinition.",
			"SYNC-DIAG D4 known sheets precede unknown puzzles")
	var rows: Array = panel.case_rows.duplicate()
	var name: String = a.definition.reveal.name
	r.check(not shows(client,first) and not shows(client,FOREIGN) and not shows(client,name) and not app.account_status.text.contains(first),
		"SYNC-DIAG D5 no name or ID before revealing")

	# Transient states precede the warning and never remove a case.
	stock.offline = true
	await inventory_pass(client)
	r.check(app.account_status.text.contains("Offline") and app.account_status.text.ends_with(WARNING % 2) and panel.case_rows == rows,
		"SYNC-DIAG S03 offline keeps warning and details")
	stock.offline = false
	stock.broken = second
	stock.order.assign([second])
	await inventory_pass(client)
	r.check(not client.inventory_ready and panel.case_rows == rows,"SYNC-DIAG S03 an aborted pass settles nothing")
	stock.broken = ""
	stock.order.assign([first,second,FOREIGN])
	stock.conflicts[second] = 1
	await inventory_pass(client)
	r.check(app.account_status.text.count("Konflikt") == 1 and app.account_status.text.count(WARNING % 2) == 1 and panel.case_rows == rows,
		"SYNC-DIAG S03 a conflict elsewhere stands beside the warning once")
	client.transport_busy = true
	client.refresh_status()
	r.check(app.account_status.text.contains("Abgleich läuft") and app.account_status.text.contains(WARNING % 2) and panel.case_rows == rows,
		"SYNC-DIAG S03 a running transfer keeps the details")
	client.transport_busy = false
	stock.conflicts.clear()
	await inventory_pass(client)
	app.show_album()
	await r.frames()
	r.check(app.account_status.text == NAME+" · "+WARNING % 2,"SYNC-DIAG S03 the warning stands alone back in the catalog")

	# Explicit ID switch, earned names, live language and both target sizes.
	app.show_information("settings")
	await r.frames()
	await press(r,panel.ids_button)
	r.check(panel.ids_visible and panel.case_rows[0].ends_with("ID: "+first) and panel.case_rows[1].ends_with("ID: "+FOREIGN)
		and panel.ids_button.text == "Rätsel-IDs ausblenden" and not app.account_status.text.contains(first),
		"SYNC-DIAG D5 IDs appear only on request and only in the details")
	var stars: int = a.best_stars
	a.best_stars = 3
	a.definition.reveal.name = LONG
	app.language.choose("en-GB")
	r.check(panel.case_rows[0].begins_with(LONG+": Incompatible grid version. Local: version ") and panel.case_rows[1].begins_with("Unidentified entry: Unknown puzzle.")
		and panel.ids_button.accessibility_name == "Hide puzzle IDs" and app.account_status.text.ends_with("Puzzles needing review: 2"),
		"SYNC-DIAG S05 earned name and language refresh in place")
	app.language.choose("de")
	stock.order.append("pz-"+"unbekannt-".repeat(12))
	stock.conflicts[second] = 1
	await inventory_pass(client)
	# End at the tight size that this process already uses for the later cases.
	for view: Array in [[Vector2i(1920,1080),1.0],[Vector2i(1280,720),1.25]]:
		await case_layout(r,view[0],view[1])
	stock.conflicts.clear()
	a.definition.reveal.name = name
	a.best_stars = stars
	app.show_information("settings")
	await r.frames()
	await press(r,panel.ids_button)
	r.check(not panel.ids_visible and not shows(client,first) and not shows(client,LONG),"SYNC-DIAG D5 IDs can be hidden again")

	# Only a complete pass settles a case, one by one.
	stock.order.assign([first,second])
	await inventory_pass(client)
	r.check(client.unresolved.keys() == [first] and app.account_status.text.contains(WARNING % 1),"SYNC-DIAG S04 only the settled case leaves")
	stock.records[first] = stored(client,a,local)
	await inventory_pass(client)
	await r.frames()
	r.check(client.unresolved.is_empty() and not panel.cases.visible and app.account_status.text == NAME+" · Synchronisiert"
		and app.sessions[0].player.cells == Array(stock.records[first].save.cells),"SYNC-DIAG S04 full settlement reports success again")

	# A v3 reset appears in v4 with null time and the retained completions.
	var reset: Dictionary = stock.records[second].duplicate(true)
	reset.merge({"kind":"reset", "server_revision":3, "save":null, "validation":null, "time":null}, true)
	stock.records[second] = reset
	var solved: String = b.attempt_id
	var best: int = b.best_stars
	app.show_album()
	app.select_puzzle(0)
	a.player.commit(filled(a))
	a.evaluate()
	app._on_commit()
	app.show_album()
	await r.frames()
	r.check(not client.profile.status().entries.is_empty(), "another sheet awaits upload")
	await inventory_pass(client)
	await r.frames()
	r.check(client.inventory_ready and stock.posts == 2 and client.profile.status().entries.is_empty(),
		"reset permits inventory and pending upload with v4 checkpoint")
	r.check(not b.completed and b.attempt_id != solved and not b.timing.checkpoint().get("started", true)
		and b._records.has(solved) and best > 0 and b.best_stars == best, "reset preserves completion and best")
	var fresh_id: String = b.attempt_id
	var generation: int = b.slot_generation
	await inventory_pass(client)
	r.check(client.inventory_ready and b.attempt_id == fresh_id and b.slot_generation == generation
		and stock.posts == 2, "repeated reset keeps the fresh attempt and generation")
	app.show_information("settings")
	await r.frames()

	# No binding inherits a diagnosis or the visible IDs of another one.
	stock.order.append(FOREIGN)
	await inventory_pass(client)
	panel.toggle_ids()
	r.check(client.unresolved.size() == 1 and panel.ids_visible,"SYNC-DIAG S04 prepares a case before sign-out")
	stock.offline = true
	await client.logout()
	r.check(client.unresolved.is_empty() and not panel.ids_visible and not panel.cases.visible and app.account_status.text == guest_text,
		"SYNC-DIAG S04 sign-out leaves no diagnosis with the guest")
	var other := session("a8170001-0000-4000-8000-000000000009")
	other.merge({"server":client.access.server,"generation":GENERATION})
	r.check(await client.activate(other,true) and client.unresolved.is_empty() and not panel.cases.visible and not app.account_status.text.contains("Ungeklärt"),
		"SYNC-DIAG S04 another account starts without foreign diagnoses")
	client.bind(null,{})
	client.set_process(true)
	client.transport = transport
	stock.queue_free()

static func run(r: SceneTree) -> void:
	var app: Control = r.app
	var client: Node = app.accounts
	var settings: Control = client.dialog
	var original_transport = client.transport
	var original_access = client.access
	client.access = client.Access.new()
	var fixture := Replies.new()
	client.add_child(fixture)
	client.transport = fixture
	client.access.server = "https://sync-ux-%d.invalid" % Time.get_ticks_usec()
	client.access.directory = client.Profile.ROOT.path_join(client.access.server.sha256_text())
	client.refresh_status()
	language_cases(r,fixture)

	app.show_album()
	app.select_puzzle(0)
	await r.frames()
	app.show_information("settings")
	await r.frames()
	r.check(app.info.section == "settings" and app.information_origin == "work","SYNC-UX opens settings from a puzzle")
	await confirmations(r,fixture)
	var original: Variant = app.session
	r.check(not settings.auth_form.visible and not settings.logout_button.visible and
		not settings.action_buttons["recovery-code"].visible and settings.find_children("*","OptionButton",true,false).is_empty(),
		"SYNC-UX starts with the three guest actions, no fields or dropdowns")
	for id: String in ["register","recover","login"]:
		await press(r,settings.action_buttons[id])
		r.check(settings.auth_form.visible and settings.action == id and settings.username.visible and
			settings.password_row.visible and settings.code.visible == (id != "login") and
			settings.password.text.is_empty() and settings.code.text.is_empty() and fixture.calls == 0,
			"SYNC-UX opens exactly the requested form without sending or retaining secrets: "+id)
		settings.password.text = "synthetic-pass"
		settings.code.text = "synthetic-code"
		settings.username.text = NAME
		settings.password.grab_focus()
		settings.password.select(1,4)
		app.language.choose("en-GB")
		await r.frames()
		r.check(settings.action == id and settings.password.has_focus() and settings.password.has_selection()
			and settings.password.text == "synthetic-pass" and settings.password.secret and settings.code.secret
			and settings.code.text == "synthetic-code" and settings.username.text == NAME
			and settings.password_help.tooltip_text == "At least 8 characters" and settings.username.accessibility_name == "Username"
			and settings.submit_button.text == settings.action_buttons[id].text and fixture.calls == 0,
			"Language refresh retains form, selection and masked inputs: "+id)
		app.language.choose("de")
	settings.code.clear()
	settings.username.text = NAME
	settings.password.text = "synthetic-pass"
	r.surface.size = Vector2i(1280,720)
	app.set_ui_scale(1.25)
	await r.frames()
	r.check(settings.password.text == "synthetic-pass" and settings.password.size.y >= 55,
		"SYNC-UX tight settings preserve input and 55 px controls")
	var scroll: Rect2 = app.info_scroll.get_global_rect()
	r.check(settings.get_global_rect().position.x >= scroll.position.x and settings.get_global_rect().end.x <= scroll.end.x+1,
		"SYNC-UX tight settings fit the scroll width")

	r.check(settings.password_help.tooltip_text == "Mindestens 8 Zeichen" and settings.password_help.text.is_empty() and
		settings.password_help.size.x >= 55 and settings.password_help.size.y >= 55,
		"SYNC-UX password help uses a scaled icon-only hit target")
	app.info_scroll.ensure_control_visible(settings.password_help)
	settings.password_help.grab_focus()
	await r.frames()
	r.check(is_instance_valid(settings.password_help.focus_tip),"SYNC-UX password help is reachable by focus")

	fixture.next = reply(401)
	fixture.delayed = true
	await press(r,settings.submit_button)
	r.check(settings.message.text.contains("Anmeldung läuft") and settings.submit_button.disabled,
		"SYNC-UX pending request is visible and disables submission")
	r.click(settings.submit_button)
	r.check(fixture.calls == 1 and not app.book.information_routes.request_return(),
		"SYNC-UX pending action prevents duplicate requests and invalidated return")
	app.language.choose("en-GB")
	r.check(settings.message.text == "Signing in …" and settings.submit_button.disabled, "Live pending state translated")
	fixture.issued.emit()
	await r.frames()
	r.check(settings.message.text.contains("Invalid sign-in") and fixture.calls == 1, "Late rejection uses current language")
	app.language.choose("de")
	r.check(settings.message.text.contains("Zugangsdaten ungültig") and not settings.submit_button.disabled and app.session == original,
		"SYNC-UX rejected credentials show retry and keep the original profile")
	fixture.delayed = false

	settings.password.text = "synthetic-pass"
	fixture.next = reply(0)
	await press(r,settings.submit_button)
	r.check(settings.message.text.contains("nicht erreichbar") and not settings.submit_button.disabled,
		"SYNC-UX failed or timed-out transport gives a retry in settings")
	settings.password.text = "synthetic-pass"
	fixture.next = reply(200,{"token":"malformed"})
	await press(r,settings.submit_button)
	r.check(settings.message.text.contains("Ungültige Antwort") and client.profile == null,
		"SYNC-UX malformed success cannot activate an account")

	await press(r,settings.action_buttons["register"])
	r.check(not is_instance_valid(settings.password_help.focus_tip),"SYNC-UX changing forms dismisses the password tooltip")
	settings.password.text = "synthetic-pass"
	settings.code.text = "synthetic-invitation"
	fixture.next = reply(201,session(ACCOUNT,DISPLAY_CODE))
	var denied_path: String = client.access.session_path(ACCOUNT)
	# Force the real publish path to fail after HTTP success. Freshness is derived
	# from this partial account directory, so open an actual journal first.
	var broken = client.Profile.new()
	r.check(broken.open(client.access.server,ACCOUNT,DEVICE,GENERATION,true),"SYNC-UX prepares isolated journal")
	DirAccess.make_dir_absolute(denied_path)
	await press(r,settings.submit_button)
	r.check(settings.message.text.contains("Konto erstellt, lokale Aktivierung fehlgeschlagen") and client.profile == null and settings.recovery_code.text == DISPLAY_CODE,
		"SYNC-UX publish failure leaves guest bound and presents the issued code")
	await r.frames()
	r.check(not app.book.information_routes.request("help") and not app.book.information_routes.request_return(),
		"SYNC-UX one-time code stays until closed")
	settings.recovery_code.grab_focus()
	settings.recovery_code.select_all()
	settings.set_copy_status("copy.pending")
	app.language.choose("en-GB")
	await r.frames()
	r.check(settings.recovery_code.has_focus() and settings.recovery_code.get_selected_text() == DISPLAY_CODE
		and settings.copy_status.text == "Copying …" and settings.message.text.contains("local activation failed")
		and settings.recovery_code.accessibility_name == "Recovery code" and not app.book.information_routes.request_return(),
		"Registration failure retains selectable code, feedback and navigation lock")
	settings.copy_result(false,settings.copy_stamp)
	r.check(settings.copy_status.text.contains("manually"), "Clipboard rejection offers manual copying")
	app.language.choose("de")
	r.check(settings.copy_status.text.contains("manuell"), "Unconfirmed copy switches with the open notice")
	settings.copy_result(true,settings.copy_stamp)
	app.language.choose("en-GB")
	r.check(settings.copy_status.text == "Copied.", "Clipboard success remains localised")
	app.language.choose("de")
	app.set_ui_scale(1.0)
	app.set_ui_scale(1.25)
	await r.frames()
	r.check(settings.recovery_code.text == DISPLAY_CODE and not settings.recovery_code.editable,
		"SYNC-UX reflow retains the exact selectable code")
	await press(r,r.caption_button(settings.notice,"Code schließen"))
	r.check(settings.recovery_code.text.is_empty() and settings.password.text.is_empty() and settings.code.text.is_empty(),
		"SYNC-UX closing clears transient fields")

	app.language.choose("en-GB")
	r.check(not settings.has_code() and settings.recovery_code.text.is_empty() and settings.copy_status.text.is_empty(),
		"Language change never restores dismissed code")
	app.language.choose("de")
	r.check(DirAccess.remove_absolute(denied_path) == OK,"SYNC-UX removes the synthetic publication obstruction")
	await press(r,settings.action_buttons["register"])
	settings.username.text = NAME
	settings.password.text = "synthetic-pass"
	settings.code.text = "synthetic-invitation"
	fixture.next = reply(201,session(ACCOUNT,DISPLAY_CODE))
	fixture.delayed = true
	await press(r,settings.submit_button)
	app.language.choose("en-GB")
	fixture.issued.emit()
	fixture.delayed = false
	await r.frames()
	r.check(settings.message.text == "Account created. You’re signed in." and settings.has_code()
		and settings.profile_status.text == "Signed in as "+NAME,"Valid delayed registration uses current language")
	app.language.choose("de")
	r.check(client.profile != null and client.access.active() == ACCOUNT and app.session != original and
		app.information.visible and app.information_origin == "album" and client.dialog.profile_status.text.contains(NAME) and
		settings.message.text == "Konto erstellt und angemeldet." and settings.recovery_code.text == DISPLAY_CODE and
		not settings.auth_form.visible and settings.sync_status.text.begins_with("Sync: "),
		"SYNC-UX persisted registration binds the new profile and keeps action and sync status separate")
	if client.profile == null:
		client.transport = original_transport
		client.access = original_access
		return
	await press(r,r.caption_button(settings.notice,"Code schließen"))
	r.check(settings.logout_button.has_focus() and settings.action_buttons["recovery-code"].visible and
		not settings.action_buttons["login"].visible and not settings.action_buttons["register"].visible and
		not settings.action_buttons["recover"].visible and not settings.auth_form.visible,
		"SYNC-UX closing registration code focuses a visible authenticated action")
	var count := fixture.calls
	await client.authenticate("login",NAME,"synthetic-pass","")
	r.check(fixture.calls == count,"SYNC-UX authenticated controller rejects guest actions")

	fixture.account_status = 0
	await client.read("/v1/account")
	client.refresh_status()
	r.check(client.signed_in() and settings.logout_button.visible and settings.sync_status.text.contains("Offline"),
		"SYNC-UX transport outage preserves the authenticated actions")
	await press(r,settings.action_buttons["recovery-code"])
	r.check(settings.password.visible and not settings.username.visible and not settings.code.visible,
		"SYNC-UX code renewal asks only for the current password")
	settings.password.text = "synthetic-pass"
	app.language.choose("en-GB")
	r.check(settings.password.accessibility_name == "Current password" and settings.password.text == "synthetic-pass"
		and settings.submit_button.text == "Generate a new recovery code", "Renewal keeps its password and action")
	app.language.choose("de")
	fixture.account_status = 200
	fixture.next = reply(401)
	await press(r,settings.submit_button)
	r.check(client.signed_in() and settings.message.text.contains("Passwort prüfen") and settings.password.text.is_empty(),
		"SYNC-UX a wrong renewal password preserves a valid session")
	settings.password.text = "synthetic-pass"
	fixture.next = reply(200,{"recovery_code":DISPLAY_CODE})
	await press(r,settings.submit_button)
	r.check(settings.has_code() and settings.recovery_code.text == DISPLAY_CODE,"SYNC-UX code renewal shows the issued code")
	await press(r,r.caption_button(settings.notice,"Code schließen"))

	app.return_to_work()
	await r.frames()
	app.select_puzzle(0)
	await r.frames()
	app.show_information("settings")
	await r.frames()
	var same_id: String = app.session.definition.id
	await press(r,settings.action_buttons["recovery-code"])
	settings.password.text = "synthetic-pass"
	fixture.account_status = 401
	fixture.next = reply(401)
	await press(r,settings.submit_button)
	count = fixture.calls
	await client.authenticate("recovery-code",NAME,"synthetic-pass","")
	r.check(fixture.calls == count and not client.signed_in() and client.profile != null and
		not settings.auth_form.visible and settings.password.text.is_empty() and
		not settings.action_buttons["recovery-code"].visible and settings.action_buttons["login"].visible,
		"SYNC-UX rejected session enables login without discarding the local profile")
	await press(r,settings.action_buttons["login"])
	settings.username.text = NAME
	fixture.next = reply(200,session(ACCOUNT))
	settings.password.text = "synthetic-pass"
	await press(r,settings.submit_button)
	r.check(settings.message.text == "Angemeldet." and app.information_origin == "work" and app.session.definition.id == same_id,
		"SYNC-UX same-profile login keeps the original puzzle return route")
	count = fixture.calls
	client.profile._awaiting["test"] = true
	await press(r,settings.logout_button)
	r.check(settings.message.text.contains("Lokale Sicherung") and fixture.calls == count and client.profile != null,
		"SYNC-UX pending local flush blocks logout with feedback")
	client.profile._awaiting.erase("test")

	var prior_digest: String = client.profile._journal.digest
	var path_count := fixture.paths.size()
	client.inventory[same_id] = {"conflict_count":1,"server_revision":1}
	client.inventory_ready = true
	client.refresh_status()
	r.check(settings.sync_status.text.contains("Konflikt – Lösung derzeit nicht verfügbar") and
		not settings.sync_status.text.contains("Synchronisiert") and settings.find_children("*","OptionButton",true,false).is_empty(),
		"SYNC-UX reports an unresolved server conflict without a puzzle or version selector")
	client.problem = "sync.offline"
	client.refresh_status()
	var retry: Button = settings.choices.get_child(0)
	retry.grab_focus()
	app.language.choose("en-GB")
	r.check(settings.sync_status.text.count("Conflict") == 1 and app.account_status.text.count("Conflict") == 1
		and settings.sync_status.text.contains("Offline") and retry.has_focus() and retry.text == "Retry local save"
		and settings.message.text.contains("local save") and client.profile._journal.digest == prior_digest,
		"Unchanged conflict, focused choices and action feedback are refreshed independently")
	app.language.choose("de")
	client.problem = ""
	client.refresh_status()
	var captions: Array[String] = []
	for button: Button in settings.find_children("*","Button",true,false):
		captions.append(button.text)
	for caption: String in ["Gaststand übernehmen","Alle Gaststände übernehmen","Konflikte und Versionen","Lokale Fassung erneut anbieten","Serverfassung laden"]:
		r.check(caption not in captions,"SYNC-UX removed action is unavailable: "+caption)
	r.check(client.profile._journal.digest == prior_digest and fixture.paths.size() == path_count,
		"SYNC-UX displaying the conflict leaves local journal and transport untouched")

	fixture.next = reply(0)
	await press(r,settings.logout_button)
	r.check(client.profile == null and app.information.visible and settings.message.text.contains("nicht bestätigt"),
		"SYNC-UX local logout distinguishes missing server confirmation")
	var local: Button = settings.choices.get_child(0)
	local.grab_focus()
	app.language.choose("en-GB")
	r.check(local.has_focus() and local.text == "Open "+NAME+" locally" and settings.message.text.contains("hasn’t confirmed"),
		"Existing profile button retains binding and focus")
	r.click(app.actions["nav-work"])
	await r.frames()
	r.check(app.account_status.text == "Guest" and app.account_status.visible,"Language survives return to catalogue")
	app.language.choose("de")
	r.check(app.album.visible and not app.work.visible,"SYNC-UX return leads to the active catalog after profile changes")

	app.show_information("settings")
	await r.frames()
	await press(r,settings.action_buttons["recover"])
	settings.username.text = NAME
	settings.password.text = "synthetic-pass"
	settings.code.text = "synthetic-code"
	fixture.next = reply(200,{"recovery_code":DISPLAY_CODE})
	await press(r,settings.submit_button)
	r.check(client.profile == null and settings.has_code() and settings.recovery_code.text == DISPLAY_CODE and
		settings.message.text.contains("mit dem neuen Passwort anmelden"),"SYNC-UX password recovery issues a code without login")
	await press(r,r.caption_button(settings.notice,"Code schließen"))
	r.check(settings.action_buttons["login"].has_focus() and not settings.auth_form.visible,
		"SYNC-UX closing the recovery code returns focus to the login action")
	await press(r,settings.action_buttons["login"])
	settings.password.text = "synthetic-pass"
	fixture.next = reply(200,session(ACCOUNT))
	fixture.delayed = true
	await press(r,settings.submit_button)
	app.language.choose("en-GB")
	client.bind(null,{})
	fixture.issued.emit()
	r.check(settings.message.text.is_empty() and client.profile == null, "Superseded English reply is ignored")
	app.language.choose("de")
	await r.frames()
	r.check(not settings.message.text.contains("Angemeldet") and client.profile == null,
		"SYNC-UX response from a superseded context cannot report success")
	await cell_transport(r,fixture)
	await recovery(r,client.profile)
	await pending_upload(r,fixture)
	client.bind(null,{})
	# The v5 guest directly injects a single-stage adapter below.
	# Its two-slot recovery, help and deferred reopen remain legacy coverage.
	var guest := Book.local("sync-account/legacy-guest")
	r.check(guest.open_guest(guest.Protocol.PRECAMPAIGN,true),"isolated v5 guest for legacy slot recovery and deferred confirmation")
	app.rebind_profile(guest)
	await help_presentation(r)
	await recovery(r,guest)
	await guest_binding(r,guest)
	await help_status(r)
	app.rebind_profile(null)
	await diagnoses(r)
	app.rebind_profile(null)
	client.transport = original_transport
	client.access = original_access
	client.refresh_status()
	fixture.queue_free()
	app.show_album()
