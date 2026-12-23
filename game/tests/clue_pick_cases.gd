extends RefCounted
## FARBE-MAUS: plain right and middle clicks pick up a visible clue colour.
## Real Down/Move/Up events run through the viewport into the book work page.
const Session = preload("res://model/session.gd")
const Store = preload("res://model/save_store.gd")
const Definition = preload("res://model/definition.gd")
const Timing = preload("res://model/attempt_time.gd")
const Events = preload("res://ui/attempt_time_events.gd")
const Fixture = preload("res://tests/book_fixture.gd")
const Ruler = preload("res://tests/ruler_cases.gd")
const BUTTONS: Array[MouseButton] = [MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE]
const SIDE := 20
const EMPTY := 18

class CountingEvents extends Events:
	var seen: Array[int] = []

	func activity(session: RefCounted, action: AttemptTime.Action) -> void:
		seen.append(action)
		super.activity(session, action)

static func mask(button: MouseButton) -> int:
	return 1 << (button - 1)

## Every clue is one cell long; IDs 1 and 2 look the same. One line per axis is empty.
static func pattern() -> Dictionary:
	var data: Dictionary = preload("res://tests/multicolor_cases.gd").pattern(5)
	data.palette[1].color = data.palette[0].color
	data.width = SIDE
	data.height = SIDE
	data.solution = []
	data.rows = []
	data.columns = []
	for y: int in range(SIDE):
		var row: Array = []
		for x: int in range(SIDE): row.append(0 if EMPTY in [x, y] else (x + y) % 5 + 1)
		data.solution.append(row)
		data.rows.append(Definition.hints(row))
	for x: int in range(SIDE): data.columns.append(Definition.hints(Definition.column(data.solution, x)))
	return data

static func at(b: Control, axis: String, line: int, along: float) -> Vector2:
	var center: Vector2 = b.view.cell_rect(Vector2i(line, line)).get_center()
	return b.get_global_transform_with_canvas() * (Vector2(along, center.y) if axis == "row" else Vector2(center.x, along))

static func tokens(b: Control, axis: String, line: int) -> Array:
	return b.visual_hint_units(axis, line).units.filter(func(unit: Dictionary) -> bool: return unit.kind == "token")

static func id_of(b: Control, axis: String, line: int, unit: Dictionary) -> int:
	var clues: Array = b.session.definition.rows[line] if axis == "row" else b.session.definition.columns[line]
	return int(clues[unit.index].color)

static func press(t: SceneTree, point: Vector2, button: MouseButton, mods: int = 0) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = button
	event.pressed = true
	event.button_mask = mask(button)
	event.ctrl_pressed = (mods & KEY_MASK_CTRL) != 0
	event.shift_pressed = (mods & KEY_MASK_SHIFT) != 0
	event.alt_pressed = (mods & KEY_MASK_ALT) != 0
	event.meta_pressed = (mods & KEY_MASK_META) != 0
	t.root.push_input(event, true)

static func release(t: SceneTree, point: Vector2, button: MouseButton) -> void:
	Ruler.button(t, point, false, button, 0)

## A pending relayout would move the clues under the pointer.
static func settle(t: SceneTree) -> void:
	for frame: int in range(5): await t.process_frame

static func run(t: SceneTree) -> void:
	# Own slots: a save conflict with earlier cases would relayout the page.
	var old_root: String = Store.test_root_override
	Store.test_root_override = old_root + "-clue-pick"
	var app: Control = Fixture.attach(t.root)
	await t.process_frame
	app.sessions[1] = Session.new(pattern())
	app.select_puzzle(1)
	app.open_puzzle()
	await settle(t)
	var b: Control = app.board
	var picks: Array[int] = []
	b.color_picked.connect(func(id: int) -> void: picks.append(id))
	var events := CountingEvents.new()
	app.time_events = events
	await targets(t, app, picks, events)
	await states(t, app)
	misses(t, app, picks)
	ownership(t, app, picks)
	gates(t, app, picks)
	Fixture.dispose(app, true)
	await t.process_frame
	Store.test_root_override = old_root

static func targets(t: SceneTree, app: Control, picks: Array[int], events: CountingEvents) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var grid := Ruler.point(b, Vector2i(5, 5))
	var sizes: Array[float] = []
	for configuration: Array in [[72.0, Vector2(500, 520)], [12.0, Vector2(360, 360)]]:
		b.requested_cell = configuration[0]
		app._layout_book()
		await settle(t)
		# A narrow component boundary makes both axes overflow at every step.
		b.size = configuration[1]
		b._layout()
		await settle(t)
		t.check(b.size == configuration[1], "FM component boundary stays fixed")
		sizes.append(b.view.cell_size)
		grid = Ruler.point(b, Vector2i(5, 5))
		for axis: String in ["row", "column"]:
			var reach: int = b.clue_layout(axis, 2).max_offset
			t.check(reach > 1, "FM clue sequence overflows on %s, cell %s, reach %d" % [axis, b.view.cell_size, reach])
			for offset: int in [0, reach / 2, reach]:
				b.set_clue_step(axis, 2, offset)
				for unit: Dictionary in tokens(b, axis, 2):
					var id := id_of(b, axis, 2, unit)
					var point := at(b, axis, 2, unit.center)
					for button: MouseButton in BUTTONS:
						app.set_tool("erase")
						b.active_color = id % 5 + 1
						picks.clear()
						events.seen.clear()
						var cells := s.player.cells.duplicate()
						t.mouse_motion(point, false)
						press(t, point, button)
						var taken: bool = picks == [id] and b.active_color == id and not b.eraser and b.pick_owned
						t.mouse_motion(grid, true, button)
						release(t, grid, button)
						t.check(taken and picks == [id] and events.seen == [Timing.Action.COLOR], "FM one pickup with its own ID and one colour action on " + axis)
						t.check(not b.pick_owned and s.player.cells == cells and s.player.history.is_empty() and not s.gesture.active and b.ruler_button == MOUSE_BUTTON_NONE
							and b.clue_step(axis, 2) == offset, "FM drag into the grid and release change nothing on " + axis)
			b.set_clue_step(axis, 2, 0)
	t.check(sizes[0] > sizes[1], "FM both zoom steps differ: " + str(sizes))

## Faded and crossed-out numbers stay valid sources.
static func states(t: SceneTree, app: Control) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var status: Dictionary = {}
	for wanted: int in [b.ClueCompletion.Status.OPEN, b.ClueCompletion.Status.FILLED, b.ClueCompletion.Status.CLOSED]:
		if wanted != b.ClueCompletion.Status.OPEN:
			var changes: Array = []
			for x: int in range(SIDE):
				# First every second cell, then the rest: their neighbours close them.
				if x == EMPTY or (x % 2 == 0) != (wanted == b.ClueCompletion.Status.FILLED): continue
				changes.append({"index":4 * SIDE + x, "before":-1, "after":s.definition.solution[4][x]})
			s.player.commit(changes)
			app.refresh()
			b.queue_redraw()
			await t.process_frame
			await t.process_frame
		for unit: Dictionary in tokens(b, "row", 4):
			if b.clue_status("row", 4, unit.index) != wanted: continue
			status[wanted] = true
			var point := at(b, "row", 4, unit.center)
			for button: MouseButton in BUTTONS:
				app.set_tool("erase")
				press(t, point, button)
				release(t, point, button)
				t.check(not b.eraser and b.active_color == id_of(b, "row", 4, unit), "FM pickup from clue status %d" % wanted)
	t.check(status.size() == 3, "FM open, filled and closed numbers sampled: " + str(status.keys()))
	while s.player.cursor > 0: s.undo()
	s.player.history.clear()
	app.refresh()

static func misses(t: SceneTree, app: Control, picks: Array[int]) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var points: Dictionary[String, Vector2] = {}
	for axis: String in ["row", "column"]:
		b.set_clue_step(axis, 2, int(b.clue_layout(axis, 2).max_offset) / 2)
		var units: Array = b.visual_hint_units(axis, 2).units
		for unit: Dictionary in units:
			if unit.kind != "token": points["marker " + axis] = at(b, axis, 2, unit.center)
		points["empty line " + axis] = at(b, axis, EMPTY, tokens(b, axis, 2)[0].center)
		var pair := tokens(b, axis, 2)
		points["gap " + axis] = at(b, axis, 2, (float(pair[0].center) + float(pair[1].center)) / 2.0)
	t.check(points.size() == 6, "FM marker, gap and empty line exist on both axes")
	for label: String in points:
		for button: MouseButton in BUTTONS:
			app.set_tool("erase")
			picks.clear()
			press(t, points[label], button)
			t.check(picks.is_empty() and b.eraser and not b.pick_owned, "FM no colour from " + label)
			release(t, points[label], button)
	# The visible full clue box owns its click.
	t.mouse_motion(at(b, "row", 2, tokens(b, "row", 2)[0].center), false)
	for button: MouseButton in BUTTONS:
		b.set_clue_hover("row", 2)
		var box: Vector2 = b.get_global_transform_with_canvas() * b.clue_tooltip_rect.get_center()
		t.check(b.clue_tooltip_rect.has_area(), "FM full clue box visible")
		press(t, box, button)
		t.check(picks.is_empty() and not b.pick_owned and not b.clue_tooltip_rect.has_area(), "FM full clue box keeps its click")
		release(t, box, button)
	# Grid routes stay: a filled cell gives no colour, right sets X, middle measures.
	app.set_tool("fill")
	b.active_color = 3
	s.player.commit([{"index":5 * SIDE + 5, "before":-1, "after":2}])
	var filled := Ruler.point(b, Vector2i(5, 5))
	press(t, filled, MOUSE_BUTTON_MIDDLE)
	t.check(b.ruler_button == MOUSE_BUTTON_MIDDLE and picks.is_empty(), "FM middle in the grid stays the ruler")
	release(t, filled, MOUSE_BUTTON_MIDDLE)
	press(t, filled, MOUSE_BUTTON_RIGHT)
	release(t, filled, MOUSE_BUTTON_RIGHT)
	t.check(s.player.cells[5 * SIDE + 5] == 0 and picks.is_empty() and b.active_color == 3, "FM right in the grid stays X")
	# Modifiers never pick with these buttons; Ctrl+left still does.
	var unit: Dictionary = tokens(b, "row", 2)[0]
	var point := at(b, "row", 2, unit.center)
	for mods: int in [KEY_MASK_CTRL, KEY_MASK_SHIFT, KEY_MASK_ALT, KEY_MASK_META]:
		for button: MouseButton in BUTTONS:
			press(t, point, button, mods)
			release(t, point, button)
	t.check(picks.is_empty(), "FM modified right and middle clicks ignored")
	press(t, point, MOUSE_BUTTON_LEFT, KEY_MASK_CTRL)
	release(t, point, MOUSE_BUTTON_LEFT)
	t.check(picks == [id_of(b, "row", 2, unit)], "FM Ctrl+left still picks")

static func ownership(t: SceneTree, app: Control, picks: Array[int]) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var unit: Dictionary = tokens(b, "row", 2)[0]
	var id := id_of(b, "row", 2, unit)
	var clue := at(b, "row", 2, unit.center)
	var cell := Ruler.point(b, Vector2i(8, 8))
	for button: MouseButton in BUTTONS:
		# Another button during the held pickup belongs to it.
		picks.clear()
		press(t, clue, button)
		var other := MOUSE_BUTTON_LEFT
		var before := s.player.cells.duplicate()
		Ruler.button(t, cell, true, other, mask(button) | mask(other))
		Ruler.button(t, cell, false, button, mask(other))
		t.mouse_motion(cell + Vector2(30, 0), true, other)
		t.check(b.pick_owned and not s.gesture.active, "FM pickup owns the pointer until every button is up")
		release(t, cell, other)
		t.check(not b.pick_owned and s.player.cells == before, "FM last release ends the pickup without an edit")
		# A lost Up must not swallow the next click of any button.
		for fresh: MouseButton in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			picks.clear()
			press(t, clue, button)
			press(t, cell, fresh)
			t.check(picks == [id] and not b.pick_owned and s.gesture.active, "FM first click after a lost release starts its stroke")
			release(t, cell, fresh)
			t.check(s.player.cells != before, "FM click after a lost release commits")
			s.undo()
			t.check(s.player.cells == before, "FM exactly one stroke committed")
		picks.clear()
		press(t, clue, button)
		press(t, clue, button)
		release(t, clue, button)
		t.check(picks == [id, id] and not b.pick_owned, "FM second pickup after a lost release")
		press(t, clue, button)
		press(t, cell, MOUSE_BUTTON_MIDDLE)
		t.check(b.ruler_button == MOUSE_BUTTON_MIDDLE, "FM ruler after a lost release")
		release(t, cell, MOUSE_BUTTON_MIDDLE)
		# Focus loss, then the next ordinary click.
		press(t, clue, button)
		app.board.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
		t.check(not b.pick_owned, "FM focus loss ends the pickup")
		t.mouse_motion(cell, true, button)
		t.check(not s.gesture.active and s.player.cells == before, "FM return with a held button edits nothing")
		press(t, cell, MOUSE_BUTTON_LEFT)
		release(t, cell, MOUSE_BUTTON_LEFT)
		t.check(s.player.cells != before, "FM next click after focus loss arrives")
		s.undo()
		# Escape keeps the press owned until its own Up.
		press(t, clue, button)
		Ruler.escape(t)
		t.mouse_motion(cell, true, button)
		t.check(b.pick_owned and not s.gesture.active, "FM Escape cannot turn a held pickup into a stroke")
		release(t, cell, button)
	# Competing routes keep the pointer.
	picks.clear()
	for button: MouseButton in BUTTONS:
		t.mouse_button(cell, true)
		Ruler.button(t, clue, true, button, MOUSE_BUTTON_MASK_LEFT | mask(button))
		Ruler.button(t, clue, false, button, MOUSE_BUTTON_MASK_LEFT)
		t.check(picks.is_empty(), "FM no pickup during a stroke")
		Ruler.escape(t)
		t.mouse_button(cell, false)
		t.mouse_button(clue, true)
		Ruler.button(t, clue, true, button, MOUSE_BUTTON_MASK_LEFT | mask(button))
		Ruler.button(t, clue, false, button, MOUSE_BUTTON_MASK_LEFT)
		t.mouse_button(clue, false)
		t.check(picks.is_empty(), "FM no pickup during clue navigation")
	press(t, cell, MOUSE_BUTTON_MIDDLE)
	Ruler.button(t, clue, true, MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MASK_MIDDLE | MOUSE_BUTTON_MASK_RIGHT)
	Ruler.button(t, clue, false, MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MASK_MIDDLE)
	release(t, cell, MOUSE_BUTTON_MIDDLE)
	t.check(picks.is_empty() and not b.input_route_owned(), "FM no pickup during the ruler; all routes end")

static func gates(t: SceneTree, app: Control, picks: Array[int]) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var unit: Dictionary = tokens(b, "column", 2)[0]
	var point := at(b, "column", 2, unit.center)
	for button: MouseButton in BUTTONS:
		for gate: String in ["help", "book", "barrier", "text", "popup", "dialog", "focus", "completed"]:
			picks.clear()
			var edit := LineEdit.new()
			match gate:
				"help": b.help_locked = true
				"book": app.presentation_locked = true
				"barrier": app.book.release_barrier = true
				"text": app.work.add_child(edit); edit.grab_focus()
				"popup": app.view_choice.get_popup().popup()
				"dialog": app.reset_dialog.popup_centered()
				"focus": app.application_focused = false
				"completed": s.completed = true
			# Straight to the control: some gates also stop events before it.
			var event := InputEventMouseButton.new()
			event.position = b.get_global_transform_with_canvas().affine_inverse() * point
			event.button_index = button
			event.button_mask = mask(button)
			event.pressed = true
			b._gui_input(event)
			match gate:
				"help": b.help_locked = false
				"book": app.presentation_locked = false
				"barrier": app.book.release_barrier = false
				"popup": app.view_choice.get_popup().hide()
				"dialog": app.reset_dialog.hide()
				"focus": app.application_focused = true
				"completed": s.completed = false
			edit.free()
			t.check(picks.is_empty() and not b.pick_owned, "FM blocked by " + gate)
		press(t, point, button)
		release(t, point, button)
		t.check(picks == [id_of(b, "column", 2, unit)], "FM pickup works again after every gate")
