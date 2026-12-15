extends Node
# Runs only in the temporary export. Scalar clocks are Godot monotonic microseconds.
var detail := false
var account := false
var played := false
var switching := false
var size := 0
var step := 0
var requests := 0
var marks := {}
var spans := {}
var stack := []
var stage := "guest"
var cursor := 0
var generation := 0
var timed_out := 0
var audit := {}
const FIRST := "pz-sp-000"

func _ready() -> void:
	var raw := OS.get_environment("SP")
	if OS.has_feature("web"): raw = str(JavaScriptBridge.eval("location.search.slice(1)",true))
	if raw.is_empty(): return
	var parts := raw.split("-")
	size = int(parts[0])
	played = parts[1] == "played"
	account = parts[2] == "account"
	switching = parts[3] == "cold"
	detail = parts[4] == "on"
	mark("autoload")
	RenderingServer.frame_pre_draw.connect(before_draw)
	RenderingServer.frame_post_draw.connect(after_draw)

func before_draw() -> void:
	if detail: start("render")

func start(tag: String) -> void:
	stack.append([stage+"/"+tag,0,Time.get_ticks_usec()])

func stop() -> void:
	var now := Time.get_ticks_usec()
	var item: Array = stack.pop_back()
	var elapsed := now-int(item[2])
	var v: Array = spans.get(item[0],[0,0,0])
	v[0] += 1
	v[1] += elapsed
	v[2] += elapsed-int(item[1])
	spans[item[0]] = v
	if not stack.is_empty(): stack[-1][1] += elapsed

func mark(tag: String) -> void:
	if tag == "switch" and step == 0:
		stage = "account"
		tag = "startupSwitch"
	elif tag == "bound" and step == 0: tag = "startupBound"
	elif tag == "switch": stage = "switch"
	elif tag == "back": stage = "back"
	elif tag == "open": stage = "open"
	marks[tag] = Time.get_ticks_usec()
	if tag in ["autoload","catalog","grid","saved","settings","returned"]:
		audit[tag+"StaticBytes"] = OS.get_static_memory_usage()
		audit[tag+"PeakBytes"] = OS.get_static_memory_peak_usage()
	if tag in ["catalog","grid","settings","returned"]: stage = "outside"
	if size > 0 and OS.has_feature("web") and tag in ["autoload","catalog","grid","saved","settings","returned"]:
		JavaScriptBridge.eval("performance.mark('"+tag+"');window.spWasm=typeof HEAPU8==='undefined'?null:HEAPU8.byteLength")

func send(action: String, point := Vector2.ZERO) -> void:
	var row := {"action":action,"x":roundi(point.x),"y":roundi(point.y)}
	if action in ["done","failed","switch_only"]:
		audit.depth = stack.size()
		row.merge({"marks":marks,"spans":spans,"audit":audit,"requests":requests,"detail":detail})
		RenderingServer.frame_post_draw.disconnect(after_draw)
		RenderingServer.frame_pre_draw.disconnect(before_draw)
		step = -1
	if OS.has_feature("web"):
		JavaScriptBridge.eval("window.sp.push("+JSON.stringify(row)+")",true)
	else:
		print("SP ",JSON.stringify(row))

func click(control: Control) -> void:
	if not control.is_visible_in_tree() or control.disabled or not control.get_global_rect().has_area():
		fail("control")
		return
	send("click",control.get_global_rect().get_center())

func fail(reason: String) -> void:
	audit.error = reason
	send("failed")

func catalog(a: Variant, key: String, target: bool) -> bool:
	var p: Variant = a.account_profile
	audit[key] = {"count":a.sessions.size(),"errors":a.slot_status.count("error"),
		"loaded":a.slot_status.count("loaded"),"pending":p._awaiting.size(),"account":not p._guest,
		"recent":a.recent_id(),"visible":a.album.visible_ids,"space":p._space}
	if p._guest == target or p._space != "precampaign-v1" or a.sessions.size() != size or a.slot_status.has("error"):
		return false
	if not a.album.is_visible_in_tree() or a.album.page_index != 0 or a.album.visible_ids.size() != 24 or a.album.visible_ids[0] != FIRST:
		return false
	var item: Variant = a.sessions[0]
	if not p._current_session(item) or item != a.album.items[FIRST] or item.completed: return false
	if played:
		return a.recent_id() == FIRST and a.recent_panel.visible and item.player.cursor == 3 and item.player.history.size() == 4 and a.sessions[1].completed and a.sessions[2].best_stars == 3 and not a.sessions[2].completed and a.slot_status.count("loaded") == size*4/5
	return a.slot_status.count("fresh") == size and item.player.history.is_empty() and a.recent_id() == ""

func after_draw() -> void:
	if detail: stop()
	var book: Variant = get_tree().current_scene
	if book == null or book.app == null: return
	var a: Variant = book.app
	if a.album == null or a.accounts == null or book.release_barrier or a.presentation_locked or book.settling or a.accounts.changing: return
	if book.interrupted != "" and step > 0: return fail("interrupted")
	var active: bool = a.accounts.profile != null
	match step:
		0:
			if book.state != book.State.CATALOG or a.album.locked or not a.application_focused: return
			if account != active:
				if not a.accounts.dialog.message.text.is_empty(): fail("activation")
				return
			if OS.has_feature("web") and not JavaScriptBridge.eval("document.getElementById('message').hidden && document.visibilityState==='visible'",true): return
			mark("catalog")
			send("visible")
			audit.viewport = [get_viewport().size.x,get_viewport().size.y,a.ui_scale]
			if not catalog(a,"start",account):
				if OS.has_feature("web") and played and a.slot_status.has("error"):
					step = 7
					timed_out = Time.get_ticks_msec()+120000
					send("observe")
					return
				return fail("start state")
			step = 1
			click(a.album.choices[0])
		1:
			if not a.work_input_available(): return
			mark("grid")
			if book.selected_id != FIRST or a.session != a.sessions[0] or a.session.player.cells[99] != -1: return fail("grid")
			audit.motion = [book.preparation_started,book.wall_started,book.motion_wall_seconds,book.DURATION]
			cursor = a.session.player.cursor
			generation = a.session.slot_generation
			step = 2
			send("click",a.board.global_position+a.board.view.cell_rect(Vector2i(9,9)).get_center())
		2:
			if not marks.has("commit"): return
			var player: Variant = a.session.player
			audit.edit = [cursor,player.cursor,player.history.size(),player.cells[99],generation,a.session.slot_generation]
			if player.cells[99] != 1 or player.cursor != cursor+1 or player.cursor != player.history.size() or a.save_error != "": return fail("edit")
			if a.session.slot_generation <= generation or not a.account_profile.locally_confirmed(a.session.slot_generation): return
			if not marks.has("saved"): mark("saved")
			if not switching: return send("done")
			if OS.has_feature("web") and JavaScriptBridge.eval("picrossStorage.pending || picrossStorage.recentPending",true): return
			step = 3
			click(a.actions["menu"])
		3:
			if book.state != book.State.INFORMATION or not a.information.visible: return
			if a.accounts.dialog.choices.get_child_count() == 0: return fail("no profile action")
			var button: Variant = a.accounts.dialog.choices.get_child(0)
			if not a.info_scroll.get_global_rect().encloses(button.get_global_rect()):
				send("scroll",a.info_scroll.get_global_rect().get_center())
				return
			step = 4
			click(button)
		4:
			if active == account:
				if marks.has("switch"): fail("switch refused")
				return
			if book.state != book.State.INFORMATION or not a.information.visible or a.info.section != "settings": return fail("settings")
			mark("settings")
			step = 5
			click(a.info.right_return)
		5:
			if book.state != book.State.CATALOG or a.album.locked: return
			mark("returned")
			audit.returnMotion = [book.preparation_started,book.wall_started,book.motion_wall_seconds]
			if not catalog(a,"target",not account): return fail("target state")
			step = 6
			click(a.album.filter_button)
		6:
			if a.album.filter_panel.visible: send("switch_only" if audit.has("recheck") else "done")
		7:
			if not a.account_profile._awaiting.is_empty() and Time.get_ticks_msec() < timed_out: return
			mark("recheck")
			audit.disabled = a.album.choices[0].disabled
			catalog(a,"recheck",account)
			if not switching or account or not a.account_profile._awaiting.is_empty(): return fail("start state")
			# From the failed guest catalog only a separate switch can still succeed.
			step = 3
			click(a.album.direction_button.get_parent().get_child(a.album.direction_button.get_index()+1))
