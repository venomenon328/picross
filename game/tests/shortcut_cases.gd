extends RefCounted

const Session = preload("res://model/session.gd")
const Fixture = preload("res://tests/book_fixture.gd")
const Ruler = preload("res://tests/ruler_cases.gd")

static func key(viewport: Viewport, code: Key, mods: int = 0, repeat: bool = false) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	event.echo = repeat
	event.ctrl_pressed = (mods & KEY_MASK_CTRL) != 0
	event.shift_pressed = (mods & KEY_MASK_SHIFT) != 0
	event.alt_pressed = (mods & KEY_MASK_ALT) != 0
	event.meta_pressed = (mods & KEY_MASK_META) != 0
	viewport.push_input(event, true)

static func pick(viewport: Viewport, point: Vector2, down: bool, shift: bool = false) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	event.pressed = down
	event.shift_pressed = shift
	event.ctrl_pressed = down
	viewport.push_input(event, true)

static func lost_pick_release(t: SceneTree, app: Control, filled: Vector2, undo_point: Vector2) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var first := Ruler.point(b, Vector2i(1, 2))
	var last := Ruler.point(b, Vector2i(3, 2))
	var before := s.player.cells.duplicate()
	var expected := before.duplicate()
	for x in range(1, 4):
		expected[2 * s.player.width + x] = b.active_color
	var cursor := s.player.cursor
	var allowance := s.remaining_help("reveal")
	var picks: Array[int] = []
	b.color_picked.connect(func(id: int) -> void: picks.append(id))

	pick(t.root, filled, true)
	for button: MouseButton in [MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE]:
		var mask := MOUSE_BUTTON_MASK_LEFT | (1 << (button - 1))
		Ruler.button(t, first, true, button, mask)
		t.check(b.pick_owned and b.ruler_button == MOUSE_BUTTON_NONE and not s.gesture.active, "SK-A held pickup consumes another pointer Down")
		Ruler.button(t, first, false, button, MOUSE_BUTTON_MASK_LEFT)
	t.mouse_motion(undo_point, true)
	t.check(b.pick_owned and not s.gesture.active, "SK-A held pickup consumes motion after Ctrl up")
	pick(t.root, undo_point, false)
	t.check(not b.pick_owned and s.player.cursor == cursor, "SK-A pickup release over Undo has no action")

	for start: Vector2 in [filled, first]:
		picks.clear()
		pick(t.root, start, true)
		var expected_picks: Array[int] = []
		if start == filled:
			expected_picks.append(b.active_color)
		t.check(b.pick_owned and picks == expected_picks, "SK-A valid or invalid pickup owns Down before lost Up")
		# The next event is a new left Down. No release or zero-mask motion arrived.
		t.mouse_button(first, true)
		t.check(not b.pick_owned and s.gesture.active, "SK-A first fresh Down after lost pickup release starts the stroke")
		t.mouse_motion(last, true)
		t.mouse_button(last, false)
		t.mouse_button(undo_point, false)
		t.check(s.player.cursor == cursor + 1 and s.player.history.size() == cursor + 1 and s.player.cells == expected, "SK-A fresh drag commits exactly its cells once, including after a stray Up over Undo")
		t.check(picks == expected_picks and s.remaining_help("reveal") == allowance and b.ruler_button == MOUSE_BUTTON_NONE, "SK-A pickup recovery adds no pick, help or ruler action")
		t.mouse_button(undo_point, true)
		t.mouse_button(undo_point, false)
		t.check(s.player.cursor == cursor and s.player.cells == before, "SK-A fresh Undo click works after the drag releases GUI focus")

static func run(t: SceneTree) -> void:
	var profile := Ruler.CountingProfile.new()
	var identity := Session.new_uuid()
	t.check(profile.open_space(profile.Protocol.PRECAMPAIGN, "https://shortcuts.invalid", identity, identity, identity, true), "SK-A isolated v3 profile")
	var app: Control = Fixture.attach(t.root)
	app.rebind_profile(profile)
	app.open_puzzle()
	await t.process_frame
	var b: Control = app.board
	var s = app.session
	var palette: Array = s.definition.palette.duplicate(true)
	s.definition.palette = preload("res://tests/multicolor_cases.gd").pattern(8).palette
	app._update_palette()
	for id in range(1, 9):
		key(t.root, KEY_R)
		key(t.root, KEY_1 + id - 1)
		t.check(not b.eraser and b.active_color == id and app.actions["color-%d" % id].selected, "SK-A palette ID %d" % id)
	s.definition.palette.resize(1)
	app._update_palette()
	key(t.root, KEY_1)
	key(t.root, KEY_R)
	for mods in [KEY_MASK_CTRL, KEY_MASK_ALT, KEY_MASK_SHIFT, KEY_MASK_META]:
		key(t.root, KEY_F, mods)
	key(t.root, KEY_F, 0, true)
	key(t.root, KEY_8)
	t.check(b.eraser and b.active_color == 1, "SK-A absent ID, echo and modified tool keys ignored")
	key(t.root, KEY_F)
	t.check(not b.eraser and b.active_color == 1, "SK-A F preserves colour")
	s.definition.palette = palette
	app._update_palette()
	var a := Ruler.point(b, Vector2i(1, 1))
	var end := Ruler.point(b, Vector2i(3, 1))
	t.mouse_motion(a, false)
	t.mouse_button(a, true)
	key(t.root, KEY_R)
	t.mouse_motion(end, true)
	t.mouse_button(end, false)
	t.check(not b.eraser and s.player.cursor == 1, "SK-A active cell stroke protects tool, commits once")
	var cells: Array = s.player.cells.duplicate()
	b.error_cells.assign([0])
	key(t.root, KEY_Z, KEY_MASK_CTRL)
	t.check(s.player.undo_used and s.player.cursor == 0 and b.error_cells.is_empty(), "SK-A undo clears feedback")
	key(t.root, KEY_Y, KEY_MASK_CTRL, true)
	t.check(s.player.cursor == 0, "SK-A held redo does not replay")
	key(t.root, KEY_Y, KEY_MASK_CTRL)
	t.check(s.player.cells == cells, "SK-A redo restores exact cells")
	var undo_point: Vector2 = app.undo_button.get_global_rect().get_center()
	t.mouse_motion(undo_point, false)
	t.mouse_button(undo_point, true)
	t.mouse_button(undo_point, false)
	t.check(s.player.cursor == 0 and s.player.cells.count(-1) == cells.size(), "SK-A actual Undo control restores the same pre-stroke cells")
	key(t.root, KEY_Z, KEY_MASK_CTRL | KEY_MASK_SHIFT)
	t.check(s.player.cells == cells and s.player.cursor == 1, "SK-A control undo and alternate redo share history")
	key(t.root, KEY_Z, KEY_MASK_CTRL | KEY_MASK_ALT)
	t.check(s.player.cursor == 1, "SK-A modified history ignored")
	var clue := Ruler.point(b, Vector2i(-1, 1))
	t.mouse_button(clue, true)
	key(t.root, KEY_R)
	t.check(b.clue_press_owned and not b.eraser, "SK-A fitting clue owns keyboard interval")
	t.mouse_button(clue, false)
	Ruler.button(t, a, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
	key(t.root, KEY_R)
	Ruler.escape(t)
	key(t.root, KEY_R)
	t.check(not b.eraser and b.ruler_release_barrier, "SK-A ruler and cancelled ruler protect tool")
	Ruler.button(t, a, false, MOUSE_BUTTON_MIDDLE, 0)
	pick(t.root, a, true, true)
	t.check(b.ruler_button == MOUSE_BUTTON_LEFT and not b.pick_owned, "SK-A Ctrl+Shift+Left retains existing ruler route")
	pick(t.root, a, false)
	t.mouse_button(a, true)
	Ruler.button(t, a, true, MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_RIGHT)
	key(t.root, KEY_R)
	t.check(b.cell_buttons_blocked and not b.eraser, "SK-A competing buttons protect tool until release")
	Ruler.button(t, a, false, MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MASK_LEFT)
	t.mouse_button(a, false)
	pick(t.root, a, true)
	t.mouse_motion(end, false)
	t.check(not b.pick_owned and s.player.cursor == 1, "SK-A missing release mask ends the pickup")
	pick(t.root, end, false)
	lost_pick_release(t, app, a, undo_point)
	var saved := profile._store.load_slot(s.definition)
	t.check(saved.status == "loaded" and app.recent_id() == s.definition.id, "SK-A history saved and recent puzzle resolves")
	var best: int = s.best_stars
	var allowance: int = s.remaining_help("reveal")
	b.selecting_reveal = true
	for start: Vector2 in [a, clue]:
		t.mouse_button(start, true)
		key(t.root, KEY_R)
		t.check(b.reveal_held and not b.eraser, "SK-A held valid/invalid reveal blocks keyboard")
		t.mouse_button(clue, false)
	key(t.root, KEY_R)
	t.check(b.eraser and b.selecting_reveal, "SK-A idle reveal selection permits shortcuts")
	pick(t.root, a, true)
	key(t.root, KEY_R)
	t.mouse_motion(end, true)
	pick(t.root, end, false)
	t.check(not b.eraser and b.selecting_reveal and s.player.cells == cells and s.player.cursor == 1, "SK-A player colour route survives Ctrl up and movement")
	key(t.root, KEY_R)
	var unknown := Ruler.point(b, Vector2i(1, 2))
	pick(t.root, unknown, true)
	pick(t.root, unknown, false)
	t.check(b.eraser and b.selecting_reveal and s.remaining_help("reveal") == allowance and s.best_stars == best and s.player.cells == cells, "SK-A invalid pick never spends selected reveal")
	b.selecting_reveal = false
	for gate in ["help", "book", "barrier", "preparation", "text", "popup", "dialog", "focus"]:
		var edit := LineEdit.new()
		match gate:
			"help": b.help_locked = true
			"book": app.presentation_locked = true
			"barrier": app.book.release_barrier = true
			"preparation": app.book.state = app.book.State.PREPARING
			"text": app.work.add_child(edit); edit.grab_focus()
			"popup": app.view_choice.get_popup().popup()
			"dialog": app.reset_dialog.popup_centered()
			"focus": app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
		key(t.root, KEY_F)
		match gate:
			"help": b.help_locked = false
			"book": app.presentation_locked = false
			"barrier": app.book.release_barrier = false
			"preparation": app.book.state = app.book.State.WORK
			"popup": app.view_choice.get_popup().hide()
			"dialog": app.reset_dialog.hide()
			"focus": app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
		edit.free()
		t.check(b.eraser, "SK-A blocked key discarded: " + gate)
	app.show_information("help")
	key(t.root, KEY_F)
	t.check(b.eraser, "SK-A information scope")
	app.show_album()
	key(t.root, KEY_F)
	t.check(b.eraser, "SK-A catalog scope")
	Fixture.dispose(app, true)
	await t.process_frame
