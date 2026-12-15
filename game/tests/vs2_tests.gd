extends SceneTree
const VisualCases = preload("res://tests/current_visual_cases.gd")
const Measurements = preload("res://tests/vs2_measurements.gd")
const Store = preload("res://model/save_store.gd")
const Session = preload("res://model/session.gd")
const Cases = preload("res://tests/vs2_scene.gd")
var app: Control
var canvas: SubViewport
var checks: int = 0
var failures: int = 0
var records: Array = []
var pictures: Array = []
var output: String

func _initialize() -> void:
	call_deferred("run")

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		if failures < 30: printerr("VS2 FAIL: ", message)

func point(cell: Vector2i) -> Vector2:
	return app.board.global_position + app.board.view.cell_rect(cell).get_center()

func motion(p: Vector2) -> void:
	var event: InputEventMouseMotion = InputEventMouseMotion.new()
	event.position = p
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if app.board.pan_button == MOUSE_BUTTON_LEFT else MOUSE_BUTTON_MASK_LEFT if app.board.held_button == MOUSE_BUTTON_LEFT else (MOUSE_BUTTON_MASK_RIGHT if app.board.held_button == MOUSE_BUTTON_RIGHT else 0)
	canvas.push_input(event, true)

func mouse(p: Vector2, button: MouseButton, down: bool) -> void:
	motion(p)
	app.board.clear_clue_hover()
	var event: InputEventMouseButton = InputEventMouseButton.new()
	event.position = p
	event.button_index = button
	event.pressed = down
	canvas.push_input(event, true)

func shot(name: String) -> void:
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	app.board.clear_pointer_hover()
	app.board.clear_effects()
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	var image: Image = canvas.get_texture().get_image()
	var frame: Dictionary = frame_pixels(image) if app.work.visible and app.board.layout_valid else {}
	pictures.append({"case":name, "client":[canvas.size.x,canvas.size.y],"frame_pixels":frame})

func run() -> void:
	output = OS.get_environment("VS2_CAPTURE_DIR")
	Store.test_root_override = OS.get_user_data_dir().path_join("vs2-regular-%d" % Time.get_ticks_usec())
	var sentinel: String = OS.get_user_data_dir().path_join("vs1/revision-1/study-view.json")
	DirAccess.make_dir_recursive_absolute(sentinel.get_base_dir())
	FileAccess.open(sentinel,FileAccess.WRITE).store_string("untouched VS2 sentinel")
	canvas = SubViewport.new()
	canvas.size = Vector2i(1920,1080)
	canvas.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(canvas)
	app = preload("res://tests/book_fixture.gd").attach(canvas)
	await process_frame
	check(app.album.visible and not app.work.visible and not app.ending.visible, "fresh regular startup is collection")
	check(app.board.mode == "G" and app.view_choice.item_count == 2 and not app.actions.has("hand"), "one named option, G default, no hand")
	check(app.sessions.size() == app.puzzle_definitions().size() and app.store.root == Store.test_root_override, "registered catalog and unchanged root")
	await shot("album")
	app.show_information("settings")
	check(app.information.visible and app.information_origin == "album" and not app.work.visible, "options from album never open a sheet")
	app.view_choice.item_selected.emit(1)
	check(app.board.mode == "V", "real named option selects V")
	await shot("options")
	app.return_to_work()
	check(app.album.visible and not app.work.visible, "options return to collection")
	for index: int in range(app.sessions.size()):
		app.select_puzzle(index)
		app._reset_selected()
		check(app.board.mode == "V", "view choice survives sheet/reset")
	app.set_puzzle_view(0)
	await matrix(false)
	app.select_puzzle(0)
	app.set_ui_scale(1.0)
	canvas.size = Vector2i(1920,1080)
	app.size = Vector2(canvas.size)
	await process_frame
	app._reset_selected()
	app.open_puzzle()
	await zoom_limits()
	app.board.restore_view(app.board.capture_view().merged({"zoom":24,"overview":false},true))
	var cells: Array = app.session.player.cells.duplicate()
	var history: Array = app.session.player.history.duplicate(true)
	var center: Vector2 = app.board.view.center
	var p: Vector2 = point(Vector2i(2,2))
	mouse(p,MOUSE_BUTTON_MIDDLE,true)
	motion(p+Vector2(100,80))
	mouse(p+Vector2(100,80),MOUSE_BUTTON_MIDDLE,false)
	app.board.hand = true # An injected obsolete state must have no input route.
	mouse(p,MOUSE_BUTTON_LEFT,true)
	motion(p+Vector2(100,80))
	mouse(p+Vector2(100,80),MOUSE_BUTTON_LEFT,false)
	app.board.hand = false
	var m: Vector2 = app.mini.global_position+app.mini.image_rect().get_center()
	mouse(m,MOUSE_BUTTON_LEFT,true)
	motion(m+Vector2(20,20))
	mouse(m+Vector2(20,20),MOUSE_BUTTON_LEFT,false)
	check(app.board.view.center == center and app.session.player.cells == cells and app.session.player.history == history, "native grid MMB, legacy hand and miniature cannot pan or paint")
	var legacy: Dictionary = app.board.capture_view()
	legacy.zoom = 72
	legacy.overview = false
	legacy.tool = "hand"
	legacy.center = [18.0,3.0]
	app.board.restore_view(legacy)
	check(not app.board.hand and not app.board.eraser and app.board.capture_view().zoom == 72 and app.board.view.cell_size <= app.board.fit_ceiling and app.board.view.center == Vector2(10,10), "legacy hand/pan/zoom maps after validation, desired step retained")
	check(app.session.player.cells == cells and app.session.player.history == history, "restore changes no gameplay")
	mouse(p,MOUSE_BUTTON_LEFT,true)
	app.show_information()
	check(not app.session.gesture.active and app.board.effects.is_empty() and app.session.player.cells == cells, "options cancel gesture/effects")
	app.return_to_work()
	canvas.size = Vector2i(1280,720)
	app.size = Vector2(canvas.size)
	app.set_ui_scale(1.25)
	app.select_puzzle(3)
	app.set_puzzle_view(0)
	app.board.restore_view(app.board.capture_view().merged({"zoom":24,"overview":false},true))
	await process_frame
	# Native component route keeps genuine overflow after HC compaction.
	app.board.size.x = 560
	app.board._layout()
	for axis: String in ["row","column"]:
		var lines: Array = app.session.definition.rows if axis == "row" else app.session.definition.columns
		var index: int = 0
		for i: int in range(lines.size()):
			if lines[i].size() > lines[index].size(): index=i
		var area: Rect2 = app.board.row_clue_area() if axis == "row" else app.board.column_clue_area()
		var cross: Vector2 = app.board.view.cell_rect(Vector2i(index,index)).get_center()
		var local: Vector2 = Vector2(area.get_center().x,cross.y) if axis == "row" else Vector2(cross.x,area.get_center().y)
		var start: Vector2 = app.board.global_position+local
		var prior: Array = app.board.row_clue_reads.duplicate(true) if axis == "row" else app.board.column_clue_reads.duplicate(true)
		mouse(start,MOUSE_BUTTON_LEFT,true)
		motion(start+(Vector2(100,60) if axis=="row" else Vector2(60,100)))
		check(app.board.pan_target == axis and app.board.pan_line_index == index, "left drag target freezes across lines")
		mouse(start+(Vector2(100,60) if axis=="row" else Vector2(60,100)),MOUSE_BUTTON_LEFT,false)
		var after: Array = app.board.row_clue_reads if axis == "row" else app.board.column_clue_reads
		check(after[index] != prior[index], "positive independent clue left drag")
		for i: int in range(prior.size()):
			if i != index: check(after[i] == prior[i], "other clue reads unchanged")
	await native_clue_boundaries()
	preload("res://tests/book_fixture.gd").dispose(app,true)
	await process_frame
	app = preload("res://tests/book_fixture.gd").attach(canvas,Cases)
	await process_frame
	await matrix(true)
	await rectangular_input()
	check(FileAccess.get_file_as_string(sentinel) == "untouched VS2 sentinel", "regular work leaves study root untouched")
	if not output.is_empty():
		FileAccess.open(output.path_join("vs2-matrix.json"),FileAccess.WRITE).store_string(JSON.stringify({"records":records,"pictures":pictures,"checks":checks,"failures":failures},"\t"))
	print("VS2_TESTS_", "OK" if failures == 0 else "FAILED", " checks=", checks, " failures=", failures)
	quit(0 if failures == 0 else 1)

func zoom_limits() -> void:
	# T-01 at UI100. Isolate real fit from the book's automatic board resize.
	var b := preload("res://ui/full_view_board.gd").new()
	b.session = Session.new(app.session.definition)
	b.book_layout = true
	canvas.add_child(b)
	var signals := [0,0]
	b.viewport_layout_requested.connect(func() -> void: signals[0] += 1)
	b.view_changed.connect(func() -> void: signals[1] += 1)
	b.size = Vector2(2200,570)
	check(b.fit_ceiling == 25.5 and b.view.cell_size == 24, "fractional fit fixture")
	b.zoom(1,Vector2.ZERO)
	check(b.view.cell_size == 25.5 and b.requested_cell == 26 and signals == [1,1], "last partial increase saves step")
	b.zoom(-1,Vector2.ZERO)
	check(b.view.cell_size == 24 and b.requested_cell == 24, "minus from fractional fit")
	b.requested_cell = 72
	b.size.y = 540
	var before := b.capture_view()
	var prior := signals.duplicate()
	check(b.view.cell_size == 24 and b.zoom_decision(1).limit == b.ZoomLimit.SPACE, "exact fit is a space limit")
	b.zoom(1,Vector2.ZERO)
	check(b.capture_view() == before and signals == prior, "query and rejected plus preserve wish, anchors and save signals")
	b.size.y = 1700
	check(b.view.cell_size == 72 and b.zoom_decision(1).limit == b.ZoomLimit.MAXIMUM, "resize restores maximum")
	b.size.y = 540
	check(b.view.cell_size == 24 and b.requested_cell == 72, "shrink retains wish")
	for height: int in [278,250,20]:
		b.size.y = height
		check(b.layout_valid == (height != 20) and b.view.cell_size <= 12, "single size or invalid")
		check(b.zoom_decision(1).limit == b.ZoomLimit.SPACE and b.zoom_decision(-1).limit == (b.ZoomLimit.SPACE if height == 20 else b.ZoomLimit.MINIMUM), "both directions blocked for their own reasons")
		b.zoom(-1,Vector2.ZERO)
		b.zoom(1,Vector2.ZERO)
		check(b.requested_cell == 72 and signals == prior, "neither direction writes at tiny fit")
	b.free()

	var minus: Button = app.actions.minus
	var plus: Button = app.actions.plus
	app.board.restore_view(app.board.capture_view().merged({"zoom":12},true))
	await process_frame
	check(minus.disabled and not plus.disabled and minus.accessibility_name == "Raster verkleinern" and minus.accessibility_description == "Kleinste Zoomstufe erreicht" and minus.tooltip_text.ends_with(minus.accessibility_description), "minimum has accessible reason")
	var p := point(Vector2i(2,2))
	mouse(p,MOUSE_BUTTON_MIDDLE,true)
	await process_frame
	check(plus.disabled and minus.disabled and plus.accessibility_description == "Zoom vorübergehend gesperrt", "ruler blocks both controls")
	app.board.zoom(1,Vector2.ZERO)
	mouse(p,MOUSE_BUTTON_MIDDLE,false)
	await process_frame
	check(app.board.requested_cell == 12 and not plus.disabled and plus.accessibility_description.is_empty() and plus.tooltip_text == "Raster vergrößern" and minus.disabled, "release restores geometry without replay")

func native_clue_boundaries() -> void:
	var oracle = preload("res://tests/p12_cases.gd")
	var b = app.board
	var grid: Rect2 = b.view.bounds()
	var cells: Array = app.session.player.cells.duplicate()
	var history: Array = app.session.player.history.duplicate(true)
	for axis: String in ["row","column"]:
		var lines: Array[int] = oracle.overflowing_lines(b,axis)
		check(lines.size()>=2,"HC native two independent overflowing lines per axis")
		for index: int in lines.slice(0,2):
			var maximum: int = b.clue_layout(axis,index).max_offset
			var pitch: float = b.clue_layout(axis,index).slot_extent
			var area: Rect2 = b.row_clue_area() if axis=="row" else b.column_clue_area()
			var cross: Vector2 = b.view.cell_rect(Vector2i(index,index)).get_center()
			var start: Vector2 = b.global_position+(Vector2(area.get_center().x,cross.y) if axis=="row" else Vector2(cross.x,area.get_center().y))
			for anchor: int in [0,maximum/2,maximum]:
				for fraction: float in [-1.51,-1.49,-0.51,-0.49,0.49,0.51,1.49,1.51]:
					b.set_clue_step(axis,index,anchor)
					var confirmed: Dictionary = b.capture_view()
					mouse(start,MOUSE_BUTTON_LEFT,true)
					var finish: Vector2 = start+(Vector2(pitch*fraction,b.view.cell_size*3) if axis=="row" else Vector2(b.view.cell_size*3,pitch*fraction))
					motion(finish)
					check(b.pan_target==axis and b.pan_line_index==index and b.capture_view()==confirmed,"HC native frozen line and unsaved continuous read")
					var before: Dictionary = oracle.token_centers(b.visual_hint_units(axis,index))
					check(before.size()>=5,"HC native drag keeps five whole consecutive clues")
					var best: float = INF
					for candidate: int in range(maximum+1):
						best = minf(best,oracle.coordinate_distance(before,oracle.resting_centers(b,axis,index,candidate)).mean)
					mouse(finish,MOUSE_BUTTON_LEFT,false)
					var after: Dictionary = oracle.token_centers(b.visual_hint_units(axis,index))
					check(oracle.coordinate_distance(before,after).mean<=best+0.001,"HC native mouse-up chooses nearest token coordinates")
					var current: Dictionary = b.capture_view()
					for key: String in ["row_clue_reads","column_clue_reads"]:
						for neighbour: int in range(confirmed[key].size()):
							if key!=("row_clue_reads" if axis=="row" else "column_clue_reads") or neighbour!=index:
								check(current[key][neighbour]==confirmed[key][neighbour],"HC native neighbour read unchanged")
					check(b.view.bounds()==grid and app.session.player.cells==cells and app.session.player.history==history,"HC native clue drag preserves grid/game/history")
	var reads: Dictionary = b.capture_view()
	for dims: Vector2i in [Vector2i(1920,1080),Vector2i(1280,720)]:
		canvas.size = dims
		app.size = Vector2(dims)
		app.set_ui_scale(1 if dims.x==1920 else 1.25)
		b.requested_cell = 16 if dims.x==1920 else 24
		b._layout()
		await process_frame
		check(b.row_clue_reads==reads.row_clue_reads and b.column_clue_reads==reads.column_clue_reads,"HC native zoom/UI/resize retain independent semantic anchors")

func matrix_selected(id: String, width: int, mode: int) -> bool:
	# P2-E-B / D02: deliberate sample, not the former 96-case cross product.
	var cases: Dictionary = {
		1280: {"T-01":[0], "T-02":[0,1], "T-06":[0,1], "VS06":[1], "VS09":[0]},
		1920: {"T-01":[0], "T-06":[0], "VS04":[0,1], "VS08":[0,1], "VS09":[0,1]},
		2560: {"T-02":[0,1], "VS07":[1]},
	}
	return mode in cases[width].get(id, [])

func matrix(corpus: bool) -> void:
	for configuration: Array in VisualCases.CONFIGURATIONS:
		var client: Vector2i = configuration[0]
		var ui: float = configuration[1]
		print("VS2_MATRIX corpus=",corpus," client=",client)
		canvas.size = client
		app.size = Vector2(client)
		app.set_ui_scale(ui)
		for index: int in range(app.sessions.size()):
			for mode: int in range(2):
				if not matrix_selected(app.sessions[index].definition.id, client.x, mode):
					continue
				app.select_puzzle(index)
				app.set_puzzle_view(mode)
				app.board.restore_view(app.board.capture_view().merged({"zoom":72,"overview":false},true))
				await process_frame
				var board = app.board
				var data: Dictionary = Measurements.capture(board)
				data.merge({"id":app.session.definition.id,"corpus":corpus,"client":[client.x,client.y],"ui_scale":ui,"board_rect":Measurements.rect_values(board.get_global_rect())})
				check(not data.layout_valid or data.grid_fit, "all four outer frame edges fit")
				check(mode == 0 or data.hidden_tokens == 0, "V retains all hints")
				check(app.actions.plus.disabled and not app.actions.plus.accessibility_description.is_empty(), "upper limit reaches the real button in both views")
				var old: float = board.view.cell_size
				for i: int in range(22): board.zoom(1,board.view.viewport.get_center())
				check(board.view.cell_size <= board.fit_ceiling and is_equal_approx(board.view.cell_size,old), "all zoom-up routes stop at fit")
				check(board.capture_view().zoom in Store.ZOOMS, "computed fractional fit is never saved as desired zoom")
				if data.layout_valid:
					for cell: Vector2i in [Vector2i.ZERO,Vector2i(board.session.player.width-1,0),Vector2i(0,board.session.player.height-1),Vector2i(board.session.player.width-1,board.session.player.height-1)]:
						check(board.view.hit(board.view.cell_rect(cell).get_center()) == cell, "four rectangular corner hits")
				else:
					var untouched: Array = board.session.player.cells.duplicate()
					var cursor: int = board.session.player.cursor
					board.pointer_press(board.view.viewport.get_center(),MOUSE_BUTTON_LEFT)
					board.pointer_release(board.view.viewport.get_center(),true)
					check(not board.session.gesture.active and board.session.player.cells==untouched and board.session.player.cursor==cursor,"undrawable geometry offers no broken cell input")
					check(board.view.cell_size>=1 and not board.marks.visible and board.navigation_target(board.view.viewport.get_center()).is_empty(),"undrawable geometry has no negative marks or pan escape")
				check(is_equal_approx(app.mini.image_rect().size.x/app.mini.image_rect().size.y,float(app.session.player.width)/app.session.player.height), "proportional passive own miniature")
				check(not app.mini.interactive and app.mini.cells == app.session.visible_cells(), "miniature exclusively own cells")
				data.v1 = preload("res://tests/vs2_v1_cases.gd").layout(app, check)
				data.v2 = preload("res://tests/vs2_v2_cases.gd").layout(app, check)
				records.append(data)
				if client.x == 1920 and (mode == 0 or corpus) and ((corpus and index in [3,7,8]) or (not corpus and index in [0,3])):
					await shot("%s-%s-%s-ui%d" % ["corpus" if corpus else "regular",app.session.definition.id,board.mode,roundi(ui*100)])


func frame_pixels(image: Image) -> Dictionary:
	# Sample between intersections: vertical lines/cell ink cannot mask a missing
	# horizontal frame. All corpus dimensions end on a two-pixel major line.
	var grid: Rect2 = app.board.view.bounds()
	grid.position += app.board.global_position
	var result: Dictionary = {}
	for side: String in ["top", "bottom", "left", "right"]:
		var horizontal: bool = side in ["top", "bottom"]
		var edge: float = (grid.position.y if side == "top" else grid.end.y) if horizontal else (grid.position.x if side == "left" else grid.end.x)
		var minimum: int = 5
		var count: int = app.session.player.width if horizontal else app.session.player.height
		for i: int in range(count):
			var along: int = floori((grid.position.x if horizontal else grid.position.y) + (i + 0.5) * app.board.view.cell_size)
			var dark: int = 0
			for across: int in range(floori(edge) - 2, floori(edge) + 3):
				var pixel: Color = image.get_pixel(along, across) if horizontal else image.get_pixel(across, along)
				# N03 uses 1.4..1.64px antialiased strokes instead of opaque 2px.
				# Require a dark core on every sample, including all four sides.
				if Vector3(pixel.r, pixel.g, pixel.b).distance_to(Vector3(app.board.INK.r, app.board.INK.g, app.board.INK.b)) < 0.28:
					dark += 1
			minimum = mini(minimum, dark)
		result[side] = {"samples": count, "minimum_ink_pixels": minimum}
		check(minimum >= 1, "%s/%s %s frame fully drawn (%d pixels)" % [app.session.definition.id, app.board.mode, side, minimum])
	return result

func rectangular_input() -> void:
	canvas.size = Vector2i(1920,1080)
	app.size = Vector2(canvas.size)
	app.set_ui_scale(1.0)
	for index: int in [0,2,4,6,8]:
		app.select_puzzle(index)
		app._reset_selected()
		app.open_puzzle()
		app.set_tool("fill")
		for mode: int in range(2):
			app.set_puzzle_view(mode)
			app.board.restore_view(app.board.capture_view().merged({"zoom":24,"overview":false},true))
			await process_frame
			var player = app.session.player
			var expected: Array = player.cells.duplicate()
			for cell: Vector2i in [Vector2i.ZERO,Vector2i(player.width-1,0),Vector2i(0,player.height-1),Vector2i(player.width-1,player.height-1)]:
				var p: Vector2 = point(cell)
				mouse(p,MOUSE_BUTTON_LEFT,true)
				mouse(p,MOUSE_BUTTON_LEFT,false)
				expected[cell.y*player.width+cell.x] = 1
				check(player.cells == expected,"rectangular native corner input hits only row-major target")
			for i: int in range(4): app._undo()
			check(player.cells.all(func(value: int)->bool:return value == -1),"rectangular exact undo")
			for i: int in range(4): app._redo()
			check(player.cells == expected,"rectangular exact redo")
			check(app._save_current(),"rectangular normal compatible writer")
			var saved: Dictionary = app.store.load_slot(app.session.definition).data
			var restored: Array[int] = []
			for value: Variant in saved.cells: restored.append(int(value))
			check(restored == player.cells and saved.width==player.width and saved.height==player.height and saved.cursor == 4 and saved.history==JSON.parse_string(JSON.stringify(player.history)),"rectangular saved dimensions/history/cursor")
			for i: int in range(4): app._undo()
		var changes: Array[Dictionary] = []
		for y: int in range(app.session.player.height):
			for x: int in range(app.session.player.width):
				var i: int = y*app.session.player.width+x
				changes.append({"index":i,"before":-1,"after":app.session.definition.solution[y][x]})
		check(app.session.player.commit(changes) and app.session.is_solution(),"rectangular completion checks exact width/height")
		app.session.completed = true
		app.refresh()
		check(app.ending.visible and app.reveal_view.solved.size()==app.session.player.height and app.reveal_view.solved[0].size()==app.session.player.width,"rectangular reveal retains proportional own matrix")
		await shot("rectangular-%s-reveal" % app.session.definition.id)
