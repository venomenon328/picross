extends SceneTree
## Real main-scene event routes and original pixels; also runs externally on PCK.
const Session = preload("res://model/session.gd")
const Definition = preload("res://model/definition.gd")
const Store = preload("res://model/save_store.gd")
var app: Control
var output: String
var checks: int = 0
var failures: int = 0
var records: Array = []

func _initialize() -> void: call_deferred("run")
func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("HN192_FAIL: ", label)

func settle() -> void:
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw

func motion(p: Vector2, mask: int = 0) -> void:
	var e := InputEventMouseMotion.new()
	e.position = p
	e.button_mask = mask
	root.push_input(e, true)

func mouse(p: Vector2, down: bool, button: MouseButton = MOUSE_BUTTON_LEFT, mask: int = -1, shift: bool = false, ctrl: bool = false) -> void:
	var e := InputEventMouseButton.new()
	e.position = p
	e.button_index = button
	e.pressed = down
	e.shift_pressed = shift
	e.ctrl_pressed = ctrl
	e.button_mask = (MOUSE_BUTTON_MASK_LEFT if button == MOUSE_BUTTON_LEFT else MOUSE_BUTTON_MASK_RIGHT) if down else 0
	if mask >= 0: e.button_mask = mask
	root.push_input(e, true)

func source(axis: String, index: int) -> Vector2:
	var b: Control = app.board
	var area: Rect2 = b.row_clue_area() if axis == "row" else b.column_clue_area()
	var c: Vector2 = b.view.cell_rect(Vector2i(index,index)).get_center()
	return b.global_position + (Vector2(area.get_center().x,c.y) if axis == "row" else Vector2(c.x,area.get_center().y))

func fixture(mono: bool) -> Dictionary:
	var data: Dictionary = app.session.definition.duplicate(true)
	data.width = 50
	data.height = 50
	data.palette = [{"id":1,"color":"#343f42"}] if mono else [{"id":1,"color":"#343f42"},{"id":2,"color":"#f7dc74"}]
	data.solution = []
	data.rows = []
	data.columns = []
	for y: int in range(50):
		var row: Array = []
		for x: int in range(50): row.append((x+y)%2 if mono else 1+(x+y)%2)
		if y == 48: row.fill(0)
		if y == 49: row.fill(1)
		data.solution.append(row)
		data.rows.append(Definition.hints(row))
	for x: int in range(50): data.columns.append(Definition.hints(Definition.column(data.solution,x)))
	return data

func install(mono: bool = false) -> void:
	app.save_timer.stop()
	app.board.cancel_gesture()
	app.board.clear_pointer_hover()
	app.board.cell_buttons_blocked = false
	app.sessions[0] = Session.new(fixture(mono))
	app.session = app.sessions[0]
	app.board.session = app.session
	app.board.row_clue_reads.clear()
	app.board.column_clue_reads.clear()
	app.slot_status[0] = "fresh"
	app.board.mode = "G"
	app.board.requested_cell = 72
	app.open_puzzle()
	app.board.restore_view(app.session.view_state)
	app.board.requested_cell = 72
	app._layout_book()

func invariant(before: Dictionary, label: String) -> void:
	var now: Dictionary = Store.snapshot(app.session,app.board.capture_view())
	# Only confirmed clue reads may differ. All model/history/view fields remain.
	now.view.row_clue_reads = before.view.row_clue_reads
	now.view.column_clue_reads = before.view.column_clue_reads
	check(now == before, label)
	check(not app.session.gesture.active and app.board.preview.is_empty() and app.board.gesture_length() == 0, label+" no cell preview/counter")

func colour_targets() -> void:
	var b: Control = app.board
	var input = preload("res://tests/shortcut_cases.gd")
	app._update_palette()
	for axis: String in ["row", "column"]:
		var clues: Array = app.session.definition.rows[2] if axis == "row" else app.session.definition.columns[2]
		b.set_clue_step(axis, 2, int(b.clue_layout(axis, 2).max_offset) / 2)
		await settle()
		var units: Array = b.visual_hint_units(axis, 2).units
		var cell_center: Vector2 = b.view.cell_rect(Vector2i(2, 2)).get_center()
		var token_sampled := false
		for unit: Dictionary in units:
			if unit.kind == "token":
				if token_sampled: continue
				token_sampled = true
			var center := Vector2(unit.center, cell_center.y) if axis == "row" else Vector2(cell_center.x, unit.center)
			var point: Vector2 = b.get_global_transform_with_canvas() * center
			app.set_tool("erase")
			input.pick(root, point, true)
			input.pick(root, point, false)
			if unit.kind == "token":
				check(not b.eraser and b.active_color == clues[unit.index].color, "SK-A visible original token ID " + axis)
			else:
				check(b.eraser, "SK-A overflow marker ignored " + axis)
		check(token_sampled, "SK-A current read window exposes a token on " + axis)
		b.set_clue_step(axis, 2, 0)
	await status_targets()
	var empty_line: Vector2 = source("row", 48)
	app.set_tool("erase")
	input.pick(root, empty_line, true)
	input.pick(root, empty_line, false)
	check(b.eraser, "SK-A empty line has no colour")
	var cell: Vector2 = b.global_position + b.view.cell_rect(Vector2i(0, 0)).get_center()
	# At (0,0) the synthetic solution has ID 1. The committed player cell has ID 2.
	app.session.player.commit([{"index": 0, "before": -1, "after": 2}])
	input.pick(root, cell, true)
	check(b.active_color == 2 and not b.eraser, "SK-A wrong player fill supplies its own ID")
	motion(source("row", 0), MOUSE_BUTTON_MASK_LEFT)
	input.pick(root, source("row", 0), false)
	check(app.session.player.history.size() == 1 and not b.pick_owned, "SK-A pick release cannot edit")
	mouse(cell, true)
	mouse(cell, false)
	check(app.session.player.cells[0] == -1 and app.session.player.history.size() == 2, "SK-A fresh ordinary stroke after pick")

func status_targets() -> void:
	var b: Control = app.board
	var s: Session = app.session
	var input = preload("res://tests/shortcut_cases.gd")
	# Alternating singletons fill the entire row, so each token has one possible cell.
	var line := 2
	var tokens: Array = b.visual_hint_units("row", line).units.filter(func(u: Dictionary) -> bool: return u.kind == "token")
	check(tokens.size() >= 2, "SK-A status fixture exposes adjacent tokens")
	if tokens.size() < 2: return
	var target: Dictionary = tokens[0]
	var x: int = target.index
	var colour: int = s.definition.rows[line][x].color
	var y: float = b.view.cell_rect(Vector2i(x, line)).get_center().y
	var pos: Vector2 = b.global_position + Vector2(target.center, y)
	var gap: Vector2 = b.global_position + Vector2((target.center + tokens[1].center) / 2.0, y)
	var cursor: int = s.player.cursor
	for status: int in [b.ClueCompletion.Status.OPEN, b.ClueCompletion.Status.FILLED, b.ClueCompletion.Status.CLOSED]:
		if status == b.ClueCompletion.Status.FILLED:
			s.player.commit([{"index": line * 50 + x, "before": -1, "after": colour}])
		if status == b.ClueCompletion.Status.CLOSED:
			for adjacent: int in [x - 1, x + 1]:
				if adjacent >= 0 and adjacent < 50:
					s.player.commit([{"index": line * 50 + adjacent, "before": -1, "after": s.definition.rows[line][adjacent].color}])
		b.queue_redraw()
		await settle()
		check(b.clue_status("row", line, x) == status, "SK-A fixture renders requested clue status")
		app.set_tool("erase")
		input.pick(root, pos, true)
		input.pick(root, pos, false)
		check(b.active_color == colour and not b.eraser, "SK-A same semantic colour for all three rendered states")
	while s.player.cursor > cursor: s.undo()
	app.set_tool("erase")
	input.pick(root, gap, true)
	input.pick(root, gap, false)
	check(b.eraser, "SK-A gap between visible glyphs ignored")
	s.player.commit([{"index": 1, "before": -1, "after": 0}])
	var cross: Vector2 = b.global_position + b.view.cell_rect(Vector2i(1, 0)).get_center()
	input.pick(root, cross, true)
	input.pick(root, cross, false)
	check(b.eraser and s.player.cells[1] == 0, "SK-A X ignored")
	s.undo()
	b.queue_redraw()

func routes() -> void:
	var b: Control = app.board
	# Explicit component boundary for both mono and colour; actual shared layout.
	b.size = Vector2(500,520)
	b._layout()
	var before: Dictionary = Store.snapshot(app.session,b.capture_view())
	for axis: String in ["row","column"]:
		var p: Vector2 = source(axis,2)
		var middle_before: Dictionary = b.capture_view()
		motion(p)
		mouse(p,true,MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
		motion(p+Vector2(30,30),MOUSE_BUTTON_MASK_MIDDLE)
		mouse(p,false,MOUSE_BUTTON_MIDDLE)
		check(b.pan_button == MOUSE_BUTTON_NONE and b.capture_view() == middle_before, "A01 middle never navigates "+axis)
		var maximum: int = b.clue_layout(axis,2).max_offset
		check(maximum > 2, "A01 genuine overflow "+axis)
		for sign_value: int in [1,-1]:
			b.set_clue_step(axis,2,0 if sign_value == 1 else maximum)
			var anchor: Dictionary = b.capture_view()
			motion(p)
			mouse(p,true)
			var pitch: float = b.clue_layout(axis,2).slot_extent
			var delta: Vector2 = Vector2(pitch*1.51*sign_value,b.view.cell_size*3) if axis == "row" else Vector2(b.view.cell_size*3,pitch*1.51*sign_value)
			motion(p+delta,MOUSE_BUTTON_MASK_LEFT)
			var erasing: bool = b.eraser
			preload("res://tests/shortcut_cases.gd").key(root, KEY_F if erasing else KEY_R)
			check(b.eraser == erasing, "SK-A hint drag protects tool on " + axis)
			check(b.pan_target == axis and b.pan_line_index == 2 and b.capture_view() == anchor, "A01 frozen continuous unsaved "+axis)
			check(b.cursor_context() == (Vector2i(-1,2) if axis == "row" else Vector2i(2,-1)), "A05 frozen source band")
			mouse(p+delta,false,MOUSE_BUTTON_RIGHT,MOUSE_BUTTON_MASK_LEFT)
			check(b.pan_button == MOUSE_BUTTON_LEFT, "A02 wrong Up cannot finish")
			var expected: int = b.closest_clue_snap(axis,2)
			var button: Control = app.actions.erase
			var tool_before: bool = b.eraser
			mouse(button.get_global_rect().get_center(),false)
			check(b.clue_step(axis,2) == expected and b.pan_button == MOUSE_BUTTON_NONE and b.eraser == tool_before, "A02 sidebar Up snaps only clue; no button")
			invariant(before,"A02 navigation leaves all other state")
	# No movement, fitting and empty starts cannot become painting on entry.
	for index: int in [2,48,49]:
		var p: Vector2 = source("row",index)
		motion(p)
		mouse(p,true)
		if index != 2: check(b.pan_button == MOUSE_BUTTON_NONE, "A01 fitting/empty no navigation")
		var grid: Vector2 = b.global_position+b.view.cell_rect(Vector2i(10,10)).get_center()
		if index != 2:
			motion(grid,MOUSE_BUTTON_MASK_LEFT)
			check(b.cursor_context() == Vector2i(10,10) and not app.session.gesture.active, "A04 fitting clue press updates orientation without painting")
		mouse(grid,false)
		invariant(before,"A02 clue click/entry cannot paint")
	for reason: String in ["escape","focus","missing","chord","repeated","releasechord","resize","ui","mode","page","session"]:
		var p: Vector2 = source("column",2)
		var confirmed: Dictionary = b.capture_view()
		motion(p)
		mouse(p,true)
		motion(p+Vector2(0,30),MOUSE_BUTTON_MASK_LEFT)
		match reason:
			"escape":
				var e := InputEventKey.new()
				e.keycode = KEY_ESCAPE
				e.pressed = true
				root.push_input(e,true)
			"focus": b.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
			"missing": motion(p+Vector2(0,50))
			"chord": mouse(p,true,MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MASK_LEFT|MOUSE_BUTTON_MASK_RIGHT)
			"repeated": mouse(p,true)
			"releasechord": mouse(p,false,MOUSE_BUTTON_LEFT,MOUSE_BUTTON_MASK_RIGHT)
			"resize":
				b.size.x -= 1
				b._layout()
			"ui": app.set_ui_scale(1.25 if b.ui_scale == 1 else 1)
			"mode": b.set_mode("V")
			"page":
				app.show_information("help")
				app.return_to_work()
			"session": b.restore_view(confirmed)
		check(b.pan_button == MOUSE_BUTTON_NONE and not b.clue_press_owned, "A03 abort ends ownership "+reason)
		check(b.capture_view().column_clue_reads == confirmed.column_clue_reads, "A03 abort keeps confirmed reads "+reason)
		mouse(p,false)
		mouse(p,false,MOUSE_BUTTON_RIGHT)
		b.set_mode("G")
		app.set_ui_scale(1)
		app._layout_book()
		b.size = Vector2(500,520)
		b._layout()
		p = source("row",2)
		motion(p)
		mouse(p,true)
		check(b.pan_button == MOUSE_BUTTON_LEFT, "A03 fresh Down usable "+reason)
		mouse(p,false)
	# A cell owns crossing into hints; normal L/R cells still commit once.
	for button: MouseButton in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT]:
		var p: Vector2 = b.global_position+b.view.cell_rect(Vector2i(10,10)).get_center()
		motion(p)
		mouse(p,true,button)
		motion(source("row",10),MOUSE_BUTTON_MASK_LEFT if button == MOUSE_BUTTON_LEFT else MOUSE_BUTTON_MASK_RIGHT)
		check(app.session.gesture.active and b.pan_button == MOUSE_BUTTON_NONE, "A02 cell owns hint crossing")
		mouse(source("row",10),false,button)
		check(app.session.player.history.size() == 1, "A02 normal cell route single commit")
		check(b.cursor_context() == Vector2i(-1,10), "A04 cell release resolves physical hint context")
		app._undo()
		app.session.player.history.clear()
		app.session.player.cursor = 0
	for reason: String in ["escape","chord","missing"]:
		var start: Vector2 = b.global_position+b.view.cell_rect(Vector2i(10,10)).get_center()
		var end: Vector2 = source("column",11)
		motion(start)
		mouse(start,true)
		motion(end if reason == "escape" else source("column",12),MOUSE_BUTTON_MASK_LEFT)
		if reason == "escape":
			var e := InputEventKey.new()
			e.keycode = KEY_ESCAPE
			e.pressed = true
			root.push_input(e,true)
		elif reason == "missing":
			motion(end)
		else:
			mouse(end,true,MOUSE_BUTTON_RIGHT,MOUSE_BUTTON_MASK_LEFT|MOUSE_BUTTON_MASK_RIGHT)
		check(not app.session.gesture.active and b.cursor_context() == Vector2i(11,-1), "A04 cell abort resolves physical hint context "+reason)
		mouse(end,false)
		mouse(end,false,MOUSE_BUTTON_RIGHT)
		check(app.session.player.history.is_empty(), "A02 cancelled cell creates no history "+reason)
	b.clear_effects()

func pixels(label: String, context: Vector2i, baseline: Image) -> void:
	var b: Control = app.board
	var image: Image = root.get_texture().get_image()
	var box: Rect2 = b.clue_tooltip_rect
	var marked: int = 0
	var unmarked: int = 0
	# Preserve every original pixel consumed by the band oracle, including its
	# baseline. No scaling/interpolation, full-paper duplicate or second render.
	var samples: Image = Image.create(50,100,false,Image.FORMAT_RGBA8)
	for y: int in range(50):
		for x: int in range(50):
			var p: Vector2 = b.view.cell_rect(Vector2i(x,y)).position+Vector2.ONE*b.view.cell_size*0.4
			var pixel: Vector2i = Vector2i(b.global_position.round()+p)
			samples.set_pixel(x,y,image.get_pixelv(pixel))
			samples.set_pixel(x,y+50,baseline.get_pixelv(pixel))
			if box.has_area() and box.grow(3).has_point(p): continue
			var expected: bool = x == context.x or y == context.y
			var changed: bool = image.get_pixelv(pixel) != baseline.get_pixelv(pixel)
			if expected:
				marked += 1
				check(changed,"A04 visible band "+label)
			else:
				unmarked += 1
				check(not changed,"A04 no orthogonal/phantom band "+label)
	check(marked > 0 and unmarked > 100, "A04 real exposed pixels sampled "+label)
	check(samples.save_png(output.path_join(label+".png")) == OK,"HN original sample pixels saved")
	var sources: Dictionary = {}
	for item: Array in [["frame",image],["baseline",baseline],["samples",samples]]:
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		var original: Image = item[1].duplicate()
		original.convert(Image.FORMAT_RGBA8)
		hash.update(original.get_data())
		sources[item[0]] = hash.finish().hex_encode()
	records.append({"kind":"pixels","file":label+".png","context":[context.x,context.y],"marked":marked,"unmarked":unmarked,"overlay":[box.position.x,box.position.y,box.size.x,box.size.y],"client":[root.size.x,root.size.y],"ui":b.ui_scale,"cell":b.view.cell_size,"board":[b.global_position.x,b.global_position.y,b.size.x,b.size.y],
		"evidence":"picross-hn-samples-v1","grid_origin":[b.view.origin.x,b.view.origin.y],"source_rgba_sha256":sources})

func ruler_overlay_clicks() -> void:
	var b: Control = app.board
	var before: Dictionary = Store.snapshot(app.session, b.capture_view())
	for button: MouseButton in [MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_LEFT]:
		var shift: bool = button == MOUSE_BUTTON_LEFT
		var mask: int = MOUSE_BUTTON_MASK_LEFT if shift else MOUSE_BUTTON_MASK_MIDDLE
		motion(source("column", 2))
		await settle()
		var overlap: Rect2 = b.clue_tooltip_rect.intersection(b.view.visible_bounds())
		check(b.clue_hover_axis == "column" and overlap.has_area(), "LI-A-B01 visible full clue covers the raster")
		if not overlap.has_area():
			continue
		var hit: Vector2 = b.get_global_transform_with_canvas() * overlap.get_center()
		# A direct click, with no preceding motion at the covered point.
		mouse(hit, true, button, mask, shift)
		check(b.clue_tooltip_rect == Rect2() and b.ruler_button == MOUSE_BUTTON_NONE and not b.ruler_bracket.visible
			and not b.gesture_counter.visible and not app.session.gesture.active, "LI-A-B01 full clue consumes measurement Down")
		mouse(hit, false, button)
		check(Store.snapshot(app.session, b.capture_view()) == before and b.ruler_button == MOUSE_BUTTON_NONE, "LI-A-B01 consumed Down/Up preserves board and help")
		mouse(hit, true, button, mask, shift)
		check(b.ruler_button == button and b.counter_length() == 1, "LI-A-B01 fresh Down on uncovered grid measures")
		mouse(hit, false, button)
		check(b.ruler_button == MOUSE_BUTTON_NONE and not b.gesture_counter.visible and Store.snapshot(app.session, b.capture_view()) == before,
			"LI-A-B01 fresh measurement Up releases overlay without spending help")

func captures() -> void:
	for config: Vector3 in [Vector3(1280,720,1.25)]:
		root.size = Vector2i(config.x,config.y)
		DisplayServer.window_set_size(root.size)
		app.set_ui_scale(config.z)
		install()
		await settle()
		var b: Control = app.board
		b.clear_pointer_hover()
		b.marks.sync_cursor()
		await settle()
		# Deliberately different underlying tones at the sampled cell centres.
		var contrast := ColorRect.new()
		contrast.color = Color("ad9476")
		contrast.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.get_parent().add_child(contrast)
		b.get_parent().move_child(contrast,b.get_index())
		contrast.position = b.position+b.view.visible_bounds().position
		contrast.size = b.view.visible_bounds().size*Vector2(0.5,1)
		await settle()
		var baseline: Image = root.get_texture().get_image()
		var prefix: String = "hn-%d-ui%d" % [config.x,roundi(config.z*100)]
		for axis: String in ["row","column"]:
			motion(source(axis,2))
			await settle()
			check(b.hover == Vector2i(-1,-1) and b.clue_tooltip_rect.has_area(), "A04 hint is not editable cell; overlay open")
			pixels(prefix+"-"+axis,Vector2i(-1,2) if axis == "row" else Vector2i(2,-1),baseline)
			# The reused frame has naturally transparent outer corners. Its safe
			# paper/text interior must be fully opaque to the cursor underneath.
			var overlay: Rect2i = Rect2i(Rect2(b.global_position.round()+b.clue_tooltip_rect.position,b.clue_tooltip_rect.size).grow(-22*b.ui_scale))
			var covered: PackedByteArray = root.get_texture().get_image().get_region(overlay).get_data()
			b.marks.cursor_layer.hide()
			await settle()
			check(root.get_texture().get_image().get_region(overlay).get_data() == covered, "A05 opaque overlay paper/text hides underlying band")
			b.marks.cursor_layer.show()
			await settle()
		# Frozen drag source stays visibly marked after crossing into the grid.
		var start: Vector2 = source("row",2)
		motion(start)
		mouse(start,true)
		motion(b.global_position+b.view.cell_rect(Vector2i(12,18)).get_center(),MOUSE_BUTTON_MASK_LEFT)
		await settle()
		pixels(prefix+"-drag-row",Vector2i(-1,2),baseline)
		mouse(start,false)
		motion(source("column",2))
		await settle()
		var overlay_center: Vector2 = b.global_position+b.clue_tooltip_rect.get_center()
		var cells_before: Array = app.session.player.cells.duplicate()
		mouse(overlay_center,true)
		mouse(overlay_center,false)
		check(app.session.player.cells == cells_before and not app.session.gesture.active and b.clue_tooltip_rect == Rect2(), "A05 visible box click consumed; hit box removed")
		var inputs = preload("res://tests/shortcut_cases.gd")
		motion(source("column", 2))
		await settle()
		var covered_cell: Vector2 = b.global_position + b.clue_tooltip_rect.get_center()
		app.set_tool("erase")
		inputs.pick(root, covered_cell, true)
		check(not b.pick_owned and not app.session.gesture.active, "SK-A overlay has priority over pickup at Down")
		inputs.pick(root, covered_cell, false)
		check(b.eraser and not b.pick_owned and b.clue_tooltip_rect == Rect2(), "SK-A overlay consumes Ctrl click")
		app.set_tool("fill")
		await ruler_overlay_clicks()
		motion(b.global_position+b.view.cell_rect(Vector2i(2,2)).get_center())
		await settle()
		pixels(prefix+"-grid",Vector2i(2,2),baseline)
		# Pure source changes use only cursor commands and cached H1 results.
		var rest: int = b.marks.stats.rest_draws
		var searches: int = b.completion_searches
		for i: int in range(8):
			motion(source("row" if i%2 == 0 else "column",i))
			await settle()
		check(b.marks.stats.rest_draws == rest and b.completion_searches == searches, "A06 source hover no resting rebuild/H1")
		# Deliberately couple full chunk invalidation; the same counter detects it.
		for chunk: Control in b.marks.chunks: chunk.queue_redraw()
		await settle()
		check(b.marks.stats.rest_draws > rest, "A06 negative control detects full rebuild")
		records.append({"kind":"cache","client":[root.size.x,root.size.y],"rest_before":rest,"rest_after_negative":b.marks.stats.rest_draws,"searches":searches,"searches_after":b.completion_searches})
		# Complete hint still orients; mode transition refreshes stationary pointer.
		motion(source("row",49))
		check(b.cursor_context() == Vector2i(-1,49) and b.clue_hover_axis.is_empty(), "A04 complete hint single axis without overlay")
		motion(source("row",2))
		b.set_mode("V")
		await settle()
		check(b.clue_tooltip_rect == Rect2(), "A05 stationary full view removes hit box")
		b.set_mode("G")
		b.clear_pointer_hover()
		b.marks.sync_cursor()
		await settle()
		baseline = root.get_texture().get_image()
		motion(source("row",49))
		await settle()
		pixels(prefix+"-complete-row",Vector2i(-1,49),baseline)
		var size_before: Vector2 = b.size
		b.size = Vector2(100,100)
		b._layout()
		check(not b.layout_valid and b.cursor_context() == Vector2i(-1,-1) and b.clue_tooltip_rect == Rect2(), "A05 invalid layout clears bands and hit box")
		b.size = size_before
		b._layout()
		check(b.cursor_context() == Vector2i(-1,49), "A05 valid layout re-resolves stationary pointer")
		contrast.free()

func contour_switch() -> void:
	var b: Control = app.board
	var typography: Script = b.Typography
	b.size = Vector2(500, 520)
	b._layout()
	b.set_clue_step("row", 2, 2)
	var before: Dictionary = Store.snapshot(app.session, b.capture_view())
	var old_key: String = b.clue_geometry_key()
	typography.active_contour = typography.Contour.ROUND_BOLD
	b.refresh_clue_appearance()
	check(b.layout_valid and b.clue_geometry_key() != old_key, "HKB contour change refits G")
	check(Store.snapshot(app.session, b.capture_view()) == before, "HKB keeps confirmed hint reads, zoom, color and progress")
	for axis: String in ["row", "column"]:
		var p: Vector2 = source(axis, 2)
		b.update_clue_hover(p - b.global_position)
		check(b.clue_tooltip_rect.has_area(), "HKB contour overlay appears on " + axis)
		var entries: Array = b.clue_layout(axis, 2).entries
		var overlay: Dictionary = b.tooltip_geometry()
		check(overlay.get("positions", []).size() == entries.size() and Rect2(Vector2.ZERO, b.size).encloses(overlay.get("rect", Rect2())),
			"HKB contour overlay fits the complete sequence")
		motion(p)
		mouse(p, true)
		motion(p + (Vector2(18, 0) if axis == "row" else Vector2(0, 18)), MOUSE_BUTTON_MASK_LEFT)
		await settle()
		check(b.pan_button == MOUSE_BUTTON_LEFT and b.pan_target == axis and
			not b.visual_hint_units(axis, 2).units.is_empty(), "HKB contour keeps live drag geometry on " + axis)
		mouse(p, false)
		invariant(before, "HKB hint drag preserves gameplay")
	b.set_mode("V")
	await settle()
	check(b.clue_tooltip_rect == Rect2() and b.clue_layout("row", 2).max_offset == 0,
		"HKB full view reveals the entire sequence without overlay")
	typography.active_contour = typography.Contour.LEGACY
	install()
	await settle()

func work_click(control: Control) -> void:
	var point := control.get_global_rect().get_center()
	motion(point)
	mouse(point, true)
	mouse(point, false)

func reveal_review_requested() -> bool:
	var workspace := OS.get_environment("GITHUB_WORKSPACE")
	if workspace.is_empty(): return false
	var plan: Variant = JSON.parse_string(FileAccess.get_file_as_string(workspace.path_join(".ci/package.json")))
	return plan is Dictionary and plan.get("package") == "KAMP-REVEAL-A" and plan.get("evidence", {}).get("mode") == "review"

func reveal_feedback_case(index: int, config: Vector3, target: Vector2i, review: String) -> Dictionary:
	root.size = Vector2i(int(config.x), int(config.y))
	app.set_ui_scale(config.z)
	app.select_puzzle(index)
	await settle()
	var b: Control = app.board
	var s: Session = app.session
	var width := s.player.width
	var height := s.player.height
	var chosen := target.y * width + target.x
	var blocked := (height - 2) * width + width - 2
	var fills := []
	for i: int in range(s.player.cells.size()):
		var color := s.reveal_value(i)
		if color > 0 and i != chosen:
			fills.append({"index":i, "before":-1, "after":0 if i == blocked else color})
	var expected := s.reveal_value(chosen)
	check(expected > 0 and s.player.commit(fills), "KR-C01 seeded one eligible filled cell and a wrong X")
	app._on_commit()
	app.refresh()
	var clock: Array[int] = [10_000_000]
	b.animation_clock = func() -> int: return clock[0]
	b.set_animations(false)
	var button: Control = app.actions["help-reveal"]
	app.tools_scroll.ensure_control_visible(button)
	await settle()
	var toolbox := button.get_global_rect().get_center()
	motion(toolbox)
	await settle()
	var row_pixel: Vector2i = Vector2i(b.global_position + b.view.cell_rect(Vector2i(width - 1, target.y)).get_center())
	var col_pixel: Vector2i = Vector2i(b.global_position + b.view.cell_rect(Vector2i(target.x, height - 1)).get_center())
	var baseline := root.get_texture().get_image()
	var before := s.player.cells.duplicate()
	var cursor := s.player.cursor
	check(not button.disabled and button.tooltip_text == "Zufälliges gefülltes Feld aufdecken"
		and button.accessibility_name.begins_with("Feld aufdecken"), "KR-C06 tooltip and accessible stock")
	var profile = app.account_profile
	check(app._flush_current(), "KR-C03 baseline is durably saved")
	var delayed := preload("res://tests/sync_cases.gd").Deferred.new()
	profile._adapter = delayed
	work_click(button)
	await settle()
	check(app.help_pending() and button.disabled and button.remaining == 3 and s.player.cells == before
		and s.help_count == 0 and not b.marks.reveal_layer.visible, "KR-C03 pending click leaves the grid, count and feedback hidden")
	if delayed.deliveries.size() != 1:
		check(false, "KR-C03 one local confirmation requested")
		profile._adapter = profile._journal
		return {}
	var first: Array = delayed.deliveries[0]
	var foreign: Dictionary = first[0].duplicate(true)
	foreign.local += 1
	first[1].call(foreign, true)
	first[1].call(first[0], false)
	check(s.player.cells == before and not b.marks.reveal_layer.visible, "KR-C03 failed and foreign callbacks cannot show a target")
	profile.retry_local()
	var retry: Array = delayed.deliveries.back()
	clock[0] += 500_000
	var confirmed_at := clock[0]
	first[1].call(first[0], true)
	check(s.player.cells == before and not b.marks.reveal_layer.visible, "KR-C03 stale callback cannot release the retry")
	retry[1].call(retry[0], true)
	retry[1].call(retry[0], true)
	profile._adapter = profile._journal
	await settle()
	before[chosen] = expected
	check(s.player.cells == before and s.player.cursor == cursor + 1 and s.help_count == 1
		and b.reveal_cell == target and b.reveal_started == clock[0], "KR-C01 real click publishes precisely one coloured target and its bands")
	check(b.cursor_context() == Vector2i(-1, -1) and b.marks.reveal_layer.visible, "KR-C05 toolbox pointer does not own reveal")
	var initial := root.get_texture().get_image()
	check(initial.get_pixelv(row_pixel) != baseline.get_pixelv(row_pixel)
		and initial.get_pixelv(col_pixel) != baseline.get_pixelv(col_pixel), "KR-C05 both active-atlas bands change rendered pixels")
	var filename := "kamp-reveal-1080-ui100.png" if config.z == 1.0 else "kamp-reveal-720-ui125.png"
	if not review.is_empty():
		check(initial.get_size() == Vector2i(int(config.x), int(config.y))
			and initial.save_png(review.path_join(filename)) == OK, "KR-T01 original native page " + filename)
	check(button.disabled and not s.completed, "KR-C02 wrong X leaves an unsolved, ineligible grid")
	work_click(button)
	check(s.help_count == 1 and s.player.cursor == cursor + 1, "KR-C02 disabled click spends nothing")
	var another := Vector2i(2, 2)
	var other_point: Vector2 = b.global_position + b.view.cell_rect(another).get_center()
	motion(other_point)
	await settle()
	check(b.cursor_context() == another and b.reveal_cell == target, "KR-C05 live cursor follows the pointer independently")
	mouse(other_point, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
	check(b.counter_length() == 1 and b.marks.reveal_layer.visible, "KR-C05 ruler works during feedback")
	mouse(other_point, false, MOUSE_BUTTON_MIDDLE)
	var target_point: Vector2 = b.global_position + b.view.cell_rect(target).get_center()
	mouse(target_point, true, MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_LEFT, false, true)
	mouse(target_point, false, MOUSE_BUTTON_LEFT, 0)
	check(b.active_color == expected and s.player.cells == before, "KR-C05 colour pickup owns its release during feedback")
	var background := Vector2i(width - 1, height - 1)
	var grid_point: Vector2 = b.global_position + b.view.cell_rect(background).get_center()
	motion(grid_point)
	mouse(grid_point, true, MOUSE_BUTTON_RIGHT)
	mouse(grid_point, false, MOUSE_BUTTON_RIGHT)
	check(s.player.cells.back() == 0 and s.help_count == 1, "KR-C01 next grid click is an ordinary edit")
	app._undo()
	check(s.player.cells.back() == -1 and b.reveal_cell == target, "KR-C05 undo works during feedback")
	app._redo()
	check(s.player.cells.back() == 0 and b.reveal_cell == target and s.help_count == 1, "KR-C05 redo works during feedback")
	var old_geometry: Array = b.marks.reveal_geometry.duplicate()
	b.zoom(-1, b.view.viewport.get_center())
	await settle()
	var zoom_changed: bool = b.marks.reveal_geometry != old_geometry
	if config.z == 1.0:
		check(zoom_changed, "KR-C05 zoom changes the geometry during feedback")
	if not zoom_changed:
		root.size += Vector2i(128, 96) # The narrow variant is already at its fitted limit.
		await settle()
	check(b.reveal_cell == target and b.marks.reveal_geometry != old_geometry
		and b.marks.reveal_geometry[1] == b.view.origin, "KR-C05 geometry changes realign retained feedback")
	var syncs: int = b.marks.stats.syncs
	var searches: int = b.completion_searches
	var alphas: Array[float] = []
	for elapsed: int in [0, 1_500_000, 1_750_000]:
		clock[0] = confirmed_at + elapsed
		await settle()
		alphas.append(b.marks.reveal_layer.self_modulate.a)
	check(alphas == [1.0, 1.0, 0.5] and b.marks.stats.syncs == syncs and b.completion_searches == searches,
		"KR-C05 fade starts after 1.5s and touches only the transient layer")

	# Create one different candidate by editing during the first fade.
	app.set_tool("erase")
	other_point = b.global_position + b.view.cell_rect(another).get_center()
	motion(other_point)
	mouse(other_point, true)
	mouse(other_point, false)
	await settle()
	app.tools_scroll.ensure_control_visible(button)
	await settle()
	work_click(button)
	await settle()
	check(s.help_count == 2 and b.reveal_cell == another and b.reveal_started == clock[0]
		and b.marks.reveal_layer.self_modulate.a == 1.0, "KR-C05 later confirmation replaces the old target and clock")
	var start: int = clock[0]
	var before_expiry: int = b.marks.stats.syncs
	clock[0] = start + 1_999_999
	await settle()
	check(b.marks.reveal_layer.visible, "KR-C05 effect is present just before 2s")
	clock[0] = start + 2_000_000
	await settle()
	check(not b.marks.reveal_layer.visible and not b.is_processing() and b.marks.stats.syncs == before_expiry,
		"KR-C05 expiry stops effect-driven processing")
	var uses := s.help_uses.duplicate()
	var alternate := another.y * width + another.x
	app._undo()
	check(s.player.cells[alternate] == -1 and s.help_uses == uses, "KR-C04 undo removes the reveal and retains both uses")
	app._redo()
	check(s.player.cells[alternate] > 0 and s.help_uses == uses, "KR-C04 redo restores the target without booking")
	app._undo()
	app.tools_scroll.ensure_control_visible(button)
	await settle()
	work_click(button)
	check(s.help_count == 3 and button.disabled and b.reveal_cell == another, "KR-C04 new reveal after undo spends one fresh use")
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(not b.marks.reveal_layer.visible, "KR-C05 focus loss clears feedback")
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	b.show_reveal_feedback(chosen, b.reveal_context)
	b.restore_view(b.capture_view())
	check(not b.marks.reveal_layer.visible, "KR-C05 restore clears feedback")
	b.show_reveal_feedback(chosen, b.reveal_context)
	app.show_album()
	app.select_puzzle(index)
	await settle()
	check(not b.marks.reveal_layer.visible, "KR-C05 page departure and reopen clear feedback")
	b.animation_clock = Time.get_ticks_usec
	b.set_animations(true)
	return {"file":filename, "client":[int(config.x), int(config.y)], "ui_scale":config.z,
		"target":[target.x,target.y], "expected_colour":expected, "samples_us":[0,1_500_000,1_750_000],
		"alphas":alphas, "expiry_us":2_000_000, "pointer":"toolbox and independent grid cursor",
		"geometry_change":"zoom" if zoom_changed else "window resize at zoom limit",
		"observed":["mouse reveal","pending/failed/stale/retried confirmation","ordinary X","ruler","colour pickup","undo","redo","replacement","expiry","focus loss","restore","navigation"]}

func reveal_feedback() -> void:
	# The native harness generates these test-only fixtures in its isolated project.
	var edge_path := "res://data/fixtures/t01.json"
	var original := FileAccess.get_file_as_bytes(edge_path)
	var mono: Dictionary = Definition.load_fixture("t01")
	if not mono.get("test_only", false) or original.is_empty(): return
	var target := Vector2i(10, 0)
	mono.solution[target.y][target.x] = 1
	mono.rows[target.y] = Definition.hints(mono.solution[target.y])
	mono.columns[target.x] = Definition.hints(Definition.column(mono.solution, target.x))
	var fixture_file := FileAccess.open(edge_path, FileAccess.WRITE)
	check(fixture_file != null, "KR-T01 isolated mono edge fixture writable")
	if fixture_file == null: return
	fixture_file.store_string(JSON.stringify(mono) + "\n")
	fixture_file.close()
	var profile := preload("res://model/account_profile.gd").new()
	var id := Session.new_uuid()
	var opened := profile.open_space(profile.Protocol.PRECAMPAIGN, "https://kamp-reveal.invalid", id, id, id, true)
	check(opened, "KR-C01 isolated campaign profile")
	if opened:
		app.rebind_profile(profile)
		var review := ""
		if reveal_review_requested():
			review = output.path_join("kamp-reveal-review")
			check(DirAccess.make_dir_recursive_absolute(review) == OK, "KR-T01 review directory")
		var mono_sample := await reveal_feedback_case(app.session_indices["T-01"], Vector3(1920,1080,1.0), target, review)
		var color_sample := await reveal_feedback_case(app.session_indices["T-02"], Vector3(1280,720,1.25), Vector2i(3,1), review)
		if not review.is_empty():
			var report := {"source_head":OS.get_environment("P1_PREFLIGHT_SOURCE_COMMIT"),
				"base":OS.get_environment("P1_BASE_COMMIT"), "test_merge":OS.get_environment("GITHUB_SHA"),
				"run":OS.get_environment("GITHUB_RUN_ID"), "attempt":OS.get_environment("GITHUB_RUN_ATTEMPT"),
				"engine":Engine.get_version_info().string, "os":OS.get_name(), "renderer":RenderingServer.get_video_adapter_name(),
				"limits":"Isolated synthetic puzzles and native viewport mouse events. Deterministic clock samples. Final-cell transition is verified in native.catalog.",
				"samples":[mono_sample,color_sample], "failures":failures}
			FileAccess.open(review.path_join("kamp-reveal-feedback.json"), FileAccess.WRITE).store_string(JSON.stringify(report, "\t") + "\n")
	fixture_file = FileAccess.open(edge_path, FileAccess.WRITE)
	if fixture_file != null:
		fixture_file.store_buffer(original)
		fixture_file.close()
	check(FileAccess.get_file_as_bytes(edge_path) == original, "KR-T01 mono fixture bytes restored")

func run() -> void:
	output = OS.get_environment("HN192_OUTPUT")
	if output.is_empty(): quit(2); return
	Store.test_root_override = output.path_join("isolated-saves")
	root.size = Vector2i(1920,1080)
	app = preload("res://tests/book_fixture.gd").attach(root)
	await settle()
	install()
	await settle()
	await colour_targets()
	install()
	await settle()
	await contour_switch()
	routes()
	install(true)
	await settle()
	routes()
	await captures()
	await reveal_feedback()
	FileAccess.open(output.path_join("hn-native.json"),FileAccess.WRITE).store_string(JSON.stringify({"checks":checks,"failures":failures,"records":records,"os":OS.get_name(),"display":DisplayServer.get_name(),"dpi":DisplayServer.screen_get_dpi(),"screen_scale":DisplayServer.screen_get_scale(),"screen":[DisplayServer.screen_get_size().x,DisplayServer.screen_get_size().y],"renderer":RenderingServer.get_video_adapter_name()})+"\n")
	print("HN192_NATIVE_", "OK" if failures == 0 else "FAILED", " checks=",checks," failures=",failures)
	quit(0 if failures == 0 else 1)
