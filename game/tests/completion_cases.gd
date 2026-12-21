extends RefCounted
## AR-A: bounded synthetic cases in the existing EA native process.
const Atlas = preload("res://ui/cell_atlas.gd")

static func box(rect: Rect2) -> Array:
	return [rect.position.x,rect.position.y,rect.size.x,rect.size.y]

static func snapshot(app: Control) -> String:
	return JSON.stringify([app.session.player.cells,app.session.player.history,app.session.player.cursor,
		app.session.player.undo_used,app.session.completed,app.session.view_state,app.board.capture_view(),
		app.session.completion_help_count,app.session.best_stars])

static func hashes(bytes: Dictionary) -> Dictionary:
	var result: Dictionary = {}
	for name: String in bytes:
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		hash.update(bytes[name])
		result[name] = hash.finish().hex_encode()
	return result

static func run(p: SceneTree) -> Array:
	var result: Array = []
	var app: Control = p.app
	# Original Mono/Farbe, independent portrait artwork, plus the intermediate
	# window size and a dense minimum-cell case. No production definitions.
	for context: Array in [[2,1280,720,1.25],[1,1920,1080,1.0],[5,2560,1440,1.25],[5,1600,900,1.0],[3,1280,720,1.25]]:
		p.surface.size = Vector2i(context[1],context[2])
		app.set_ui_scale(context[3])
		var last: Vector2i = p.prepare(context[0])
		var ink: Control = app.puzzle_background
		var previous_backend: RefCounted = ink.backend
		if result.is_empty():
			# The geometry fixture predates selected backgrounds. Bind a synthetic
			# drawing to this visit, then drive the actual completion controls.
			var fixtures = preload("res://tests/background_tests.gd")
			var controlled = fixtures.ControlledLoader.new()
			ink.backend = controlled
			ink.begin_visit(fixtures.entry(),app.background_visit)
			var image := Image.create(2304,576,false,Image.FORMAT_RGBA8)
			image.fill(Color(0.2,0.1,0.1,0.5))
			image.generate_mipmaps()
			controlled.finish(ImageTexture.create_from_image(image))
			ink.publish(app.background_visit)
			app._layout_marginalia()
			p.check(ink.visible and ink.state == "visible","VIS-A selected work page")
		var binding: Dictionary = ink.binding.duplicate(true)
		var count: int = ink.request_count
		if context[0] == 5:
			app.session.definition.reveal.name = "TEST ONLY Ein besonders langer deutscher Motivname mit mehreren Wörtern für den sicheren Zeilenumbruch"
		await p.frames()
		p.check(not app.completion_switch.is_visible_in_tree() and app.reveal_view.payload.is_empty(),"AR unsolved spoiler boundary")
		var rated: bool = result.size() < 2
		if rated:
			# Model input for an already-best replay; the last real stroke
			# computes this attempt from the supplied two historical uses.
			app.session.attempt_id = "00000000-0000-4000-8000-000000000001"
			app.session.help_uses = {"00000000-0000-4000-8000-000000000002":"check","00000000-0000-4000-8000-000000000003":"reveal"}
			app.session.help_count = app.session.help_uses.size()
			app.session.best_stars = 3
		p.finish_stroke(last)
		var view: Control = app.reveal_view
		p.check(not app.completion_switch.visible and app.completion_switch.disabled,"AR switch unavailable during reveal")
		p.check(not app.replay_bar.is_visible_in_tree(), "Replay unavailable during reveal")
		app._select_completion(true)
		p.check(not view.grid_selected,"AR early selection rejected")
		if result.is_empty():
			view.elapsed = 1.1
			view.apply_time()
			p.check(ink.is_visible_in_tree() and ink.texture != null and ink.binding == binding and ink.request_count == count,"VIS-A same selected visit during reveal")
		var initial_area: Rect2 = view.area
		var gated: bool = not app.completion_switch.visible and app.completion_switch.disabled and not view.grid_selected
		view.finish()
		await p.frames()
		p.check(not view.grid_selected and not app.completion_switch.button_pressed and app.completion_switch.visible,"AR stable entry starts image")
		p.check(view.area == initial_area,"AR switch and caption space reserved from start")
		p.check(app.completion_ratings.visible == rated,"STERN-A completion without a valid basis has no rating")
		if rated: check_ratings(p,app)
		var before: String = snapshot(app)
		var bytes: Dictionary = p.save_bytes()
		if result.is_empty():
			var started: int = view.started_usec
			app._select_completion(true)
			var id: String = app.session.definition.id
			var german: String = app.session.album_title()
			var names := {id:{"source":("puzzle." + id + ".name\n" + german).sha256_text(), "text":"Giant Wētā"}}
			app.name_sources.en = JSON.stringify({"format":"picross-names-preview/v1",
				"locale":"en", "overrides":names}).to_utf8_buffer()
			app._apply_language("en")
			p.check(app.completion_title.text == "Giant Wētā" and app.completion_title.accessibility_name == "Giant Wētā",
				"I18N localized completion title on existing grid")
			p.check(app.completion_switch.captions == ["Picture","Grid"]
				and app.completion_switch.accessibility_description == "Selected: Grid"
				and app.attempt_rating_label.accessibility_name == "This attempt: 1 star out of 3"
				and app.best_rating_label.accessibility_name == "Best: 3 stars out of 3"
				and view.grid_selected and not view.active and view.started_usec == started
				and snapshot(app) == before and p.save_bytes() == bytes, "I18N rated grid stays selected and unchanged")
			app._apply_language("de")
			p.check(app.completion_title.text == german and app.completion_title.accessibility_name == german,
				"I18N German completion restored")
			app._select_completion(false)
			check_ratings(p,app)
		var row := {"window":context.slice(1),"width":app.session.player.width,"height":app.session.player.height,
			"palette":app.session.definition.palette.duplicate(true),"cells":app.session.player.cells.duplicate(),"samples":[],
			"gated":gated,"initial_image":not view.grid_selected,"selections":[],"slider_positions":[]}
		var original_dir: String = OS.get_environment("AR_REVIEW_DIR")
		var original_case: bool = result.size() < 3 and not original_dir.is_empty()
		for selected: bool in [false,true,false,true]:
			if view.grid_selected != selected: p.click(app.completion_switch)
			await p.frames()
			p.check(view.grid_selected == selected and not view.active and not view.is_processing(),"AR real pointer switch without replay")
			p.check_completion_shortcuts()
			if result.is_empty():
				p.check(ink.is_visible_in_tree() and ink.texture != null and ink.binding == binding and ink.request_count == count,"VIS-A selected image and raster share one request")
			row.selections.append(view.grid_selected)
			row.slider_positions.append(app.completion_switch.slider_rect().get_center().x/app.ui_scale)
			p.check(view.stable_ink.visible == selected and view.art.visible != selected and not app.work.visible,"AR passive layer only")
			p.check(view.area == initial_area,"AR switching preserves common layout")
			if rated:
				check_ratings(p,app)
			if original_case and not row.has("grid_file" if selected else "image_file"):
				var name: String = "ar-%d-%s.png" % [result.size(),"raster" if selected else "bild"]
				await RenderingServer.frame_post_draw
				p.check(preload("res://tests/native_png.gd").write(p.surface.get_texture().get_image(),original_dir.path_join(name)) == OK,"AR review original written")
				row["grid_file" if selected else "image_file"] = name
		var rect: Rect2 = view.raster_rect()
		var step: float = rect.size.x/app.session.player.width
		p.check(view.area.grow(0.01).encloses(rect) and rect.get_center().is_equal_approx(view.area.get_center()),"AR full centered proportional raster")
		p.check(is_equal_approx(rect.size.aspect(),float(app.session.player.width)/app.session.player.height),"AR original square cells")
		for item: Control in [app.completion_switch,app.completion_title,app.completion_reset]:
			p.check(app.surface.material_rect().encloses(item.get_rect()),"AR controls within safe paper")
		p.check(rect.end.y < app.completion_switch.position.y and app.completion_switch.get_rect().end.y < app.completion_title.position.y,"AR separate image switch caption rows")
		p.check(app.completion_switch.size.y == 44*app.ui_scale and app.completion_switch.size.x >= 44*app.ui_scale,"AR 44/55 switch target")
		p.check(app.ending.get_children().filter(func(node: Node) -> bool: return node is Button).size() == 2 and app.completion_switch.toggle_mode,"AR exactly one toggle plus reset")
		row.control = "single-rectangular-toggle"
		row.hatch_count = app.completion_switch.hatch_strokes().size()
		var commands: Array = view.stable_ink.commands
		p.check(commands.size() == app.session.player.cells.filter(func(v: int) -> bool: return v>0).size(),"AR only confirmed fills, no X")
		p.check(view.strokes.size() == app.session.player.width+app.session.player.height+2,"AR all normal five outer lines")
		var ordinal := 0
		for i: int in range(app.session.player.cells.size()):
			var value: int = app.session.player.cells[i]
			if value <= 0: continue
			var command: Array = commands[ordinal]
			ordinal += 1
			p.check(command[3] == app.board.cell_color(value) and command[0].resource_path.ends_with("fill-"+Atlas.level(step)+".png"),"AR original palette and correct atlas detail")
			p.check(command[2] == Atlas.region(Atlas.level(step),Atlas.variant(str(app.session.definition.id),int(app.session.definition.revision),Vector2i(i%app.session.player.width,i/app.session.player.width)),23),"AR original stable atlas variant")
		await RenderingServer.frame_post_draw
		var rendered: Image = p.surface.get_texture().get_image()
		var track: Rect2 = app.completion_switch.track_rect()
		track.position += app.completion_switch.global_position
		var dark := 0
		var light := 0
		for y: int in range(ceili(track.position.y+5*app.ui_scale),floori(track.end.y-5*app.ui_scale)):
			for x: int in range(ceili(track.position.x+6*app.ui_scale),floori(track.position.x+35*app.ui_scale)):
				var pixel: Color = rendered.get_pixel(x,y)
				if pixel.get_luminance() < 0.72: dark += 1
				if pixel.get_luminance() > 0.80: light += 1
		p.check(dark > 0 and light > 0,"AR dark toggle rail contains pencil and open paper, no solid fill")
		row.hatch_pixels = [dark,light]
		view.stable_ink.hide()
		view.stable_lines.hide()
		await RenderingServer.frame_post_draw
		var paper: Image = p.surface.get_texture().get_image()
		view.stable_ink.show()
		view.stable_lines.show()
		# Pixels from every foreground colour, unknown background and marked X.
		var seen: Dictionary = {}
		for i: int in range(app.session.player.cells.size()):
			var value: int = app.session.player.cells[i]
			if seen.has(value): continue
			seen[value] = true
			var point := Vector2i(rect.position+Vector2(i%app.session.player.width+0.5,i/app.session.player.width+0.5)*step)
			var actual: Color = rendered.get_pixelv(point)
			var background: Color = paper.get_pixelv(point)
			var expected: Color = app.board.cell_color(value) if value>0 else background
			p.check(maxf(absf(actual.r-expected.r),maxf(absf(actual.g-expected.g),absf(actual.b-expected.b)))<0.16,"AR rendered confirmed color or empty background")
			row.samples.append({"value":value,"actual":[actual.r,actual.g,actual.b],"paper":[background.r,background.g,background.b]})
		row.area = box(view.area)
		row.raster = box(rect)
		row.step = step
		row.lod = Atlas.level(step)
		row.fill_count = commands.size()
		row.line_count = view.strokes.size()
		# Compare actual framebuffer strokes with the same cells and no lines.
		await RenderingServer.frame_post_draw
		var with_lines: Image = p.surface.get_texture().get_image()
		view.stable_lines.hide()
		await RenderingServer.frame_post_draw
		var no_lines: Image = p.surface.get_texture().get_image()
		view.stable_lines.show()
		row.line_pixels = []
		for index: int in [0,1,mini(5,app.session.player.height),app.session.player.height,
			app.session.player.height+1,app.session.player.height+2,app.session.player.height+1+mini(5,app.session.player.width),view.strokes.size()-1]:
			var stroke: Dictionary = view.strokes[index]
			var point := Vector2i(stroke.points[stroke.points.size()/2])
			var difference := 0.0
			for dy: int in range(-2,3):
				for dx: int in range(-2,3):
					var at := point+Vector2i(dx,dy)
					var a: Color = with_lines.get_pixelv(at)
					var b: Color = no_lines.get_pixelv(at)
					difference = maxf(difference,maxf(absf(a.r-b.r),maxf(absf(a.g-b.g),absf(a.b-b.b))))
			p.check(difference > 0.02,"AR actual normal five and four outer edge pixels")
			row.line_pixels.append(difference)
		app.refresh()
		app.set_ui_scale(1.0 if app.ui_scale == 1.25 else 1.25)
		p.surface.size = Vector2i(1600,900)
		await p.frames()
		app._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
		p.check(view.grid_selected and not view.active,"AR refresh resize scale focus retain selection")
		if rated: check_ratings(p,app)
		row.retained = view.grid_selected
		# Reset cancellation keeps the view and bytes.
		p.click(app.completion_reset)
		await p.frames()
		p.click(app.reset_dialog.get_cancel_button())
		await p.frames()
		p.check(view.grid_selected and app.session.completed,"AR reset cancel retains grid")
		row.unchanged = snapshot(app) == before and p.save_bytes() == bytes
		row.state_before = before.sha256_text()
		row.state_after = snapshot(app).sha256_text()
		row.slots_before = hashes(bytes)
		row.slots_after = hashes(p.save_bytes())
		p.check(row.unchanged,"AR switch layout cancel preserve session history view and all disk bytes")
		app.show_album()
		if result.is_empty():
			p.check(not ink.visible and ink.texture == null and ink.binding.is_empty(),"VIS-A catalog releases drawing")
			ink.backend = previous_backend
		p.check(view.solved.is_empty() and view.stable_ink.commands.is_empty() and view.strokes.is_empty() and view.stable_ink.material == null,"AR leave releases stable data")
		app.select_puzzle(context[0])
		p.check(not view.grid_selected and not app.completion_switch.button_pressed,"AR catalog reentry image")
		if rated:
			check_ratings(p,app)
			p.check(p.save_bytes() == bytes,"STERN-A reopening a rated attempt preserves all slot bytes")
		app._select_completion(true)
		app.show_information("settings")
		p.check(not ink.visible and ink.binding.is_empty(),"VIS-A information releases puzzle drawing")
		app.return_to_work()
		p.check(not view.grid_selected,"AR information reentry image")
		row.reentry_image = not view.grid_selected
		if rated: await replay_visit(p, result.is_empty())
		result.append(row)
	return result

# EA normally loads legacy slots. Give the same real sheet an isolated,
# profile-bound attempt for this visit, without touching those disk slots.
static func replay_visit(p: SceneTree, received: bool) -> void:
	var fixtures := preload("res://tests/solution_replay_cases.gd")
	var app: Control = p.app
	var bar: Control = app.replay_bar
	var original: RefCounted = app.session
	var index: int = app.sessions.find(original)
	var owner := fixtures.profile()
	var game := owner.new_session(original.definition, {"status":"fresh"})
	game.view_state = original.view_state.duplicate(true)
	var target: Array = original.player.cells.duplicate()
	var basis: Array = game.player.cells.duplicate()
	var blank := target.find(-1)
	if blank < 0: blank = target.find(0)
	if received:
		basis[blank] = 0
		game.player.cells.assign(basis)
		game.account_baseline = {"cells":basis.duplicate(),"completed":false,"undo_used":false}
	if not received:
		fixtures.edit(p, game, blank, 0)
	fixtures.edit(p, game, blank, -1)
	fixtures.edit(p, game, blank, 0)
	basis[blank] = -1
	var marked := basis.duplicate()
	marked[blank] = 1
	fixtures.edit(p, game, blank, 1)
	fixtures.edit(p, game, blank, 0)
	fixtures.edit(p, game, blank, -1)
	var erased := marked.duplicate()
	erased[blank] = -1
	var changes: Array = []
	for i: int in range(target.size()):
		if erased[i] != target[i]:
			changes.append({"index":i,"before":erased[i],"after":target[i]})
	p.check(game.player.commit(changes), "Replay atomic fixture finish")
	game.evaluate()
	for i: int in range(target.size()):
		if target[i] == 0: target[i] = -1
	app.account_profile = owner
	app.sessions[index] = game
	app.session = game
	app.board.session = game
	app._notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	bar.discard()
	app.open_puzzle()
	await p.frames()
	p.check(not bar.visible, "Replay unavailable until profile confirmation")
	owner._blocked = ""
	await p.frames()
	p.check(bar.start.is_visible_in_tree() and bar.partial.visible == received, "Replay entry and local basis")
	app._ask_reset_id(str(game.definition.id), "ending")
	await p.frames()
	p.check(not bar.visible and app.reset_dialog.visible, "Replay blocked by pending restart")
	p.click(app.reset_dialog.get_cancel_button())
	await p.frames()
	var before := fixtures.state(game,owner)
	var bytes: Dictionary = p.save_bytes()
	var marker: Dictionary = app.recent.record.duplicate(true)
	var view: Control = app.reveal_view
	app._select_completion(true)
	var area: Rect2 = view.area
	p.click(bar.start)
	p.check(bar.playing and view.replay_cells == basis and not view.stable_ink.visible, "Replay starts at zero over grid")
	p.check(view.area.size.y > area.size.y and not app.completion_title.visible
		and not app.completion_ratings.visible, "Replay reserves caption space for cells")
	p.click(bar.toggle)
	p.check(bar.paused and bar.partial.visible == received, "Replay pause and partial label")
	p.check(bar.count == 3 and view.replay_ink.commands.is_empty(), "Replay omits X from basis and step count")
	for k: int in [1,2,3,2,0]:
		bar.slider.value = k
		p.check(view.replay_cells == [basis,marked,erased,target][k] and bar.paused, "Replay exact manual position %d" % k)
	p.click(bar.following)
	p.check(view.replay_cells == marked and view.replay_ink.commands.size() == 1, "Replay single step draws fill")
	p.click(bar.previous)
	p.check(view.replay_cells == basis, "Replay single step to basis")
	var rail: Rect2 = bar.slider.get_global_rect()
	p.event(Vector2(rail.end.x-1,rail.get_center().y),true)
	p.event(Vector2(rail.end.x-1,rail.get_center().y),false)
	p.check(view.replay_cells == target and bar.paused and not app.reset_dialog.visible, "Replay drag to N consumes release")
	p.check_completion_shortcuts()
	bar.jump(0)
	p.click(bar.toggle)
	app._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	p.check(bar.paused and bar.playing, "Replay focus loss pauses")
	app._notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	var escape := InputEventKey.new()
	escape.keycode = KEY_ESCAPE
	escape.pressed = true
	p.surface.push_input(escape,true)
	p.check(not bar.playing and view.grid_selected and view.replay_cells.is_empty(), "Replay Escape restores grid")
	p.check(view.area == area and app.completion_title.visible and app.completion_ratings.visible,
		"Replay restores caption, ratings and grid bounds")
	app._select_completion(false)
	p.click(bar.start)
	bar.advance(16.0)
	p.check(view.replay_cells == target and bar.playing, "Replay automatic end holds exact matrix")
	bar.advance(1.0)
	p.check(not bar.playing and view.art.visible, "Replay returns to picture")
	p.click(bar.start)
	p.click(bar.stop)
	p.check(not bar.playing and view.art.visible, "Replay explicit stop")
	p.check(before == fixtures.state(game,owner) and bytes == p.save_bytes() and marker == app.recent.record
		and app.save_timer.is_stopped(), "Replay preserves history, cursor, help, rating, time, profile, view, marker and disk")
	p.click(bar.start)
	game.slot_generation += 1
	bar.jump(1)
	p.check(not bar.visible and bar.snapshot == null and view.replay_ink.commands.is_empty(), "Replay slot change drops snapshot before seek")
	game.slot_generation -= 1
	await p.frames()
	p.click(bar.start)
	app.account_profile = fixtures.profile()
	await p.frames()
	p.check(not bar.visible and bar.snapshot == null and view.replay_cells.is_empty(), "Replay foreign profile discarded")
	app.account_profile = owner
	bar.discard()
	game.player.history[0][0].after = 9999
	await p.frames()
	p.check(not bar.visible, "Replay corrupt history rejected")
	bar.discard()
	app.account_profile = null
	app.sessions[index] = original
	app.session = original
	app.board.session = original
	app.open_puzzle()
	await p.frames()

static func check_ratings(p: SceneTree, app: Control) -> void:
	var ratings: Rect2 = app.completion_ratings.get_rect()
	p.check(app.completion_ratings.visible and app.attempt_stars.earned == 1 and app.best_stars.earned == 3,
		"STERN-A presents attempt one and persistent best three")
	p.check(app.attempt_rating_label.text == "Dieser Versuch" and app.best_rating_label.text == "Bestleistung"
		and app.attempt_rating_label.accessibility_name == "Dieser Versuch: 1 von 3 Sternen"
		and app.best_rating_label.accessibility_name == "Bestleistung: 3 von 3 Sternen","STERN-A role labels and accessible values")
	p.check(app.attempt_stars.size.y > app.best_stars.size.y
		and app.attempt_stars.get_rect().end.y < app.best_stars.position.y
		and app.completion_switch.get_rect().end.y < ratings.position.y
		and ratings.end.y < app.completion_title.position.y,
		"STERN-A distinct rows fit between switch and title")
	p.check(app.attempt_stars.mouse_filter == Control.MOUSE_FILTER_IGNORE and app.attempt_stars.focus_mode == Control.FOCUS_NONE
		and app.best_stars.mouse_filter == Control.MOUSE_FILTER_IGNORE and app.best_stars.focus_mode == Control.FOCUS_NONE,
		"STERN-A drawings never own input")
