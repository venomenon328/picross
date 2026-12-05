extends RefCounted

const Session = preload("res://model/session.gd")
const BookFixture = preload("res://tests/book_fixture.gd")

class CountingProfile extends "res://model/account_profile.gd":
	var saves: int = 0
	var publications: int = 0

	func save(session: Session, view: Dictionary) -> int:
		saves += 1
		return super.save(session, view)

	func _publish(next: Dictionary) -> bool:
		publications += 1
		return super._publish(next)

static func button(t: SceneTree, point: Vector2, down: bool, index: MouseButton, mask: int, shift: bool = false) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = index
	event.pressed = down
	event.button_mask = mask
	event.shift_pressed = shift
	t.root.push_input(event, true)

static func escape(t: SceneTree) -> void:
	var key := InputEventKey.new()
	key.keycode = KEY_ESCAPE
	key.pressed = true
	t.root.push_input(key, true)

static func point(board: Control, cell: Vector2i) -> Vector2:
	return board.get_global_transform_with_canvas() * board.view.cell_rect(cell).get_center()

static func state(app: Control, profile: CountingProfile) -> Array:
	var b: Control = app.board
	var s: Session = app.session
	return [profile._store.slot_snapshot(s, b.capture_view()), s.visible_cells(), s.player.history.duplicate(true),
		b.error_cells.duplicate(), app.mini.cells.duplicate(), b.completion_searches, b.effects.duplicate(true),
		profile.saves, profile.publications, profile._slot_hashes(profile._store.key_for_definition(s.definition.id)),
		FileAccess.get_sha256(profile._journal.path), app.save_timer.is_stopped()]

static func run(t: SceneTree) -> void:
	var identity := Session.new_uuid()
	var profile := CountingProfile.new()
	var opened := profile.open_space(profile.Protocol.PRECAMPAIGN, "https://ruler-test.invalid", identity, identity, identity, true)
	t.check(opened, "LI v3 test profile opens")
	if not opened:
		return
	var app: Control = BookFixture.attach(t.root)
	app.rebind_profile(profile)
	app.open_puzzle()
	await t.process_frame
	await t.process_frame
	var b: Control = app.board
	var s: Session = app.session
	t.check(profile.request_help(s, "reveal", 0, Callable()) > 0 and profile.request_help(s, "check", -1, Callable()) > 0,
		"LI starts with both typed help uses")
	s.player.commit([{"index": 1, "before": -1, "after": 1}])
	s.undo()
	t.check(profile.save(s, b.capture_view()) > 0 and s.player.cursor < s.player.history.size(),
		"LI saves a v3 slot with a redo branch")
	b.error_cells.assign([0])
	app.refresh()
	await t.process_frame
	var start := Vector2i(4, 4)
	var a := point(b, start)
	var outside := point(b, start + Vector2i(100, 8))
	var chosen: Array[int] = []
	b.reveal_chosen.connect(func(index: int) -> void: chosen.append(index))
	app._choose_reveal()
	t.mouse_motion(a, false)
	await t.process_frame
	var before := state(app, profile)

	button(t, a, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
	t.check(b.counter_length() == 1 and not s.gesture.active and b.ruler_bracket.visible, "LI middle Down owns a one-cell measurement")
	t.mouse_motion(point(b, start + Vector2i(2, 2)), true, MOUSE_BUTTON_MIDDLE)
	t.check(b.counter_length() == 1 and b.ruler_end == start, "LI diagonal tie stays at start")
	t.mouse_motion(outside, true, MOUSE_BUTTON_MIDDLE)
	t.check(b.ruler_end == Vector2i(s.player.width - 1, start.y), "LI horizontal jump clamps at the far raster edge")
	t.mouse_motion(point(b, start), true, MOUSE_BUTTON_MIDDLE)
	t.mouse_motion(point(b, start + Vector2i(-3, 8)), true, MOUSE_BUTTON_MIDDLE)
	t.check(b.ruler_end == start + Vector2i(-3, 0) and b.counter_length() == 4, "LI crossing start keeps horizontal lock")
	button(t, a, true, MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_MASK_MIDDLE)
	await t.process_frame
	t.check(state(app, profile) == before, "LI active measure preserves model, graphics caches, save calls, slot and journal")
	button(t, outside, false, MOUSE_BUTTON_MIDDLE, 0)
	t.check(b.counter_length() == 0 and not b.ruler_bracket.visible and b.selecting_reveal and chosen.is_empty(),
		"LI outside release clears both overlays and preserves reveal selection")

	button(t, a, true, MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_LEFT, true)
	t.mouse_motion(point(b, start + Vector2i(1, -100)), true)
	t.check(b.ruler_end == Vector2i(start.x, 0), "LI Shift release keeps vertical measurement to top edge")
	escape(t)
	button(t, a, false, MOUSE_BUTTON_LEFT, 0)
	t.check(not b.ruler_bracket.visible and b.selecting_reveal and chosen.is_empty() and state(app, profile) == before,
		"LI Escape and owner Up preserve pending reveal selection and persisted state")
	await ownership(t, app, a, chosen)
	BookFixture.dispose(app, true)
	await t.process_frame

static func ownership(t: SceneTree, app: Control, a: Vector2, chosen: Array[int]) -> void:
	var b: Control = app.board
	var s: Session = app.session
	var clue := point(b, Vector2i(-1, 4))
	t.mouse_motion(clue, false)
	button(t, clue, true, MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_LEFT)
	t.check(b.reveal_press.x < 0 and b.ruler_button == MOUSE_BUTTON_NONE, "LI invalid reveal press has no cell")
	button(t, a, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_MIDDLE)
	t.check(b.ruler_button == MOUSE_BUTTON_NONE, "LI held invalid reveal press blocks Middle")
	button(t, a, false, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_LEFT)
	button(t, a, false, MOUSE_BUTTON_LEFT, 0)
	t.check(chosen.is_empty() and b.selecting_reveal, "LI invalid press never becomes an outside release selection")

	b.help_locked = true
	t.mouse_motion(a, false)
	button(t, a, true, MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_LEFT, true)
	t.check(b.ruler_button == MOUSE_BUTTON_NONE, "LI locked assistance blocks Shift+Left")
	button(t, a, false, MOUSE_BUTTON_LEFT, 0)
	b.help_locked = false

	button(t, a, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
	button(t, a, true, MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_MIDDLE | MOUSE_BUTTON_MASK_LEFT)
	t.check(b.ruler_button == MOUSE_BUTTON_NONE and b.ruler_release_barrier and b.selecting_reveal,
		"LI competing Down cancels and holds release barrier without consuming help")
	button(t, a, false, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_LEFT)
	t.mouse_motion(a, true)
	button(t, a, false, MOUSE_BUTTON_LEFT, 0)
	t.check(chosen.is_empty() and not b.ruler_release_barrier and not s.gesture.active, "LI chord releases have no follow-up action")

	t.mouse_button(a, true)
	t.mouse_button(a, false)
	t.check(chosen.size() == 1, "LI fresh normal click reaches reveal route")
	await t.process_frame
	t.check(s.help_uses.values().count("reveal") == 2, "LI exactly one subsequent reveal spends help")
	t.mouse_motion(a, false)
	button(t, a, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
	t.mouse_motion(a, false)
	t.check(b.ruler_button == MOUSE_BUTTON_NONE and not b.gesture_counter.visible, "LI missing owner mask cancels without commit")
	button(t, a, false, MOUSE_BUTTON_MIDDLE, 0)

	button(t, a, true, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_MASK_MIDDLE)
	b.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	button(t, a, false, MOUSE_BUTTON_MIDDLE, 0)
	t.check(not b.ruler_bracket.visible and not b.selecting_reveal, "LI focus loss uses normal lifecycle cancellation")
	button(t, a, true, MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_LEFT, true)
	b.size -= Vector2(10, 0)
	button(t, a, false, MOUSE_BUTTON_LEFT, 0)
	t.check(not b.ruler_bracket.visible and not s.gesture.active, "LI relayout drops old raster geometry")

	a = point(b, Vector2i(5, 5))
	t.mouse_motion(a, false)
	t.mouse_button(a, true, MOUSE_BUTTON_RIGHT)
	t.mouse_button(a, false, MOUSE_BUTTON_RIGHT)
	t.check(s.player.cells[5 * s.player.width + 5] == 0, "LI fresh ordinary right stroke works after measurement and layout change")
