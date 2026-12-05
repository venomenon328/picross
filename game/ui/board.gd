extends Control
const Session = preload("res://model/session.gd")
const GridView = preload("res://ui/grid_view.gd")
const ClueLayout = preload("res://ui/clue_layout.gd")
const ClueCompletion = preload("res://model/clue_completion.gd")
const GestureCounter = preload("res://ui/gesture_counter.gd")
var gesture_counter: GestureCounter
const RulerBracket = preload("res://ui/ruler_bracket.gd")
var ruler_bracket: RulerBracket
enum RulerAxis { UNDECIDED, HORIZONTAL, VERTICAL }
var ruler_axis := RulerAxis.UNDECIDED
var ruler_start: Vector2i
var ruler_end: Vector2i
var ruler_button: MouseButton = MOUSE_BUTTON_NONE
var ruler_release_barrier: bool = false
const ClueOverlay = preload("res://ui/clue_overlay.gd")
const ClueStatusDrawing = preload("res://ui/clue_typography.gd")
signal color_picked(id: int)
var pick_allowed: Callable
var pick_owned := false
var reveal_held := false

signal edited
signal reveal_chosen(index: int)
var selecting_reveal := false
var reveal_press := Vector2i(-1,-1)
var help_locked := false
var error_cells: Array[int] = []
var error_layer := Node2D.new()
signal committed
signal view_changed
signal viewport_layout_requested
signal pointed(cell: Vector2i)
const BODY_FONT = preload("res://art/book/PlexSans.ttf")
const CLUE_FONT = preload("res://ui/clue_font.tres")
var book_layout: bool = false
var book_inset: Vector2 = Vector2(210,126)
var book_grid_size: Vector2 = Vector2(720,720)
var clue_tooltip_rect: Rect2
var clue_overlay_geometry: Dictionary = {}
var clue_overlay_key: String = ""
var clue_pointer_global: Vector2
var clue_pointer_known: bool = false
var session: Session
var view: GridView = GridView.new()
var eraser: bool = false
var hand: bool = false
var active_color: int = 1
var ui_scale: float = 1.0
var overview: bool = false
var held_button: MouseButton = MOUSE_BUTTON_NONE
const CELL_BUTTONS: int = MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_RIGHT
const POINTER_BUTTONS: int = CELL_BUTTONS | MOUSE_BUTTON_MASK_MIDDLE | MOUSE_BUTTON_MASK_MB_XBUTTON1 | MOUSE_BUTTON_MASK_MB_XBUTTON2
var cell_buttons_blocked: bool = false
var pan_button: MouseButton = MOUSE_BUTTON_NONE
var clue_press_owned: bool = false
var pan_target: String = ""
var pan_line_index: int = -1
var pan_last: Vector2
var pan_origin: Vector2
var pan_drag_distance: float = 0.0
var row_clue_steps: Array[int] = []
var column_clue_steps: Array[int] = []
var row_clue_reads: Array[Dictionary] = []
var column_clue_reads: Array[Dictionary] = []
var hover: Vector2i = Vector2i(-1, -1)
var clue_hover_axis: String = ""
var clue_hover_index: int = -1
var clue_context_axis: String = ""
var clue_context_index: int = -1
var row_slot_extent_cache: Dictionary = {}
var mark_completed_clues: bool = true
var completion_fade: bool = false
var completion_searches: int = 0
var completion_cache: Dictionary = {}
var completion_session: Session
var completion_cells: Array[int] = []
const INK: Color = Color("343f42")
const PAPER: Color = Color("faf6ec")
const ACCENT: Color = Color("be7446")
const PREVIEW_LINE: Color = Color("fffaf0")
const WORK_STEPS: Array[float] = [12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 40.0, 44.0, 48.0, 54.0, 60.0, 66.0, 72.0]

func _ready() -> void:
	error_layer.z_index = 5
	add_child(error_layer)
	ruler_bracket = RulerBracket.new()
	ruler_bracket.z_index = 6
	add_child(ruler_bracket)
	error_layer.draw.connect(_draw_errors)
	draw.connect(error_layer.queue_redraw)
	mouse_filter = Control.MOUSE_FILTER_STOP
	clip_contents = true
	resized.connect(_layout)
	mouse_exited.connect(clear_pointer_hover)
	var counter_layer: CanvasLayer = CanvasLayer.new()
	counter_layer.layer = 20
	add_child(counter_layer)
	gesture_counter = GestureCounter.new()
	gesture_counter.board = self
	counter_layer.add_child(gesture_counter)
	visibility_changed.connect(sync_gesture_counter)
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree():
			cancel_gesture()
			clear_pointer_hover())
	_layout()

func _layout() -> void:
	if session == null or size.x <= 1 or size.y <= 1:
		return
	var inset: Vector2 = Vector2(156, 126) * ui_scale
	view.configure(Rect2(book_inset, book_grid_size) if book_layout else Rect2(inset, (size - inset - Vector2(12, 12)).max(Vector2.ONE)), Vector2i(session.player.width, session.player.height))
	if overview:
		view.zoom_to(minf(view.viewport.size.x / view.dimensions.x, view.viewport.size.y / view.dimensions.y), view.viewport.get_center())
	ensure_clue_steps()
	normalize_clue_steps()
	cancel_gesture()

func _draw_errors() -> void:
	if session == null: return
	for index: int in error_cells:
		var box := view.cell_rect(Vector2i(index % session.player.width,index / session.player.width))
		if not view.viewport.encloses(box): continue
		var radius := box.size.x * 0.39
		var center := box.get_center()
		error_layer.draw_arc(center,radius,0,TAU,24,Color("fffaf0"),maxf(2,box.size.x*0.16),true)
		error_layer.draw_arc(center,radius,0,TAU,24,Color("8c3233"),maxf(1,box.size.x*0.08),true)

func cancel_gesture() -> void:
	end_ruler(true)
	if reveal_held:
		cell_buttons_blocked = true
	reveal_held = false
	selecting_reveal = false
	reveal_press = Vector2i(-1,-1)
	var was_clue: bool = clue_press_owned or pan_button != MOUSE_BUTTON_NONE
	var was_cell: bool = session != null and session.gesture.active
	if was_clue:
		cell_buttons_blocked = true
	clue_press_owned = false
	if session != null:
		session.gesture.cancel()
	held_button = MOUSE_BUTTON_NONE
	pan_button = MOUSE_BUTTON_NONE
	pan_target = ""
	pan_line_index = -1
	pan_drag_distance = 0.0
	if (was_clue or was_cell) and clue_pointer_known and is_visible_in_tree():
		update_pointer_hover(clue_pointer_global - global_position)
	sync_gesture_counter()
	queue_redraw()
	edited.emit()

func navigate_to(_normalized: Vector2) -> void:
	# Compatibility no-op: passive miniature and legacy callers cannot move a grid.
	pass

func ensure_clue_steps() -> void:
	if session == null:
		return
	if row_clue_steps.size() != session.player.height or row_clue_reads.size() != session.player.height:
		row_clue_steps.clear()
		row_clue_steps.resize(session.player.height)
		row_clue_steps.fill(0)
		row_clue_reads.clear()
		for index: int in range(session.player.height):
			row_clue_reads.append(ClueLayout.grid_end_position())
	if column_clue_steps.size() != session.player.width or column_clue_reads.size() != session.player.width:
		column_clue_steps.clear()
		column_clue_steps.resize(session.player.width)
		column_clue_steps.fill(0)
		column_clue_reads.clear()
		for index: int in range(session.player.width):
			column_clue_reads.append(ClueLayout.grid_end_position())

func normalize_clue_steps() -> void:
	ensure_clue_steps()
	var row_capacity: int = clue_capacity("row")
	for index: int in range(row_clue_steps.size()):
		row_clue_steps[index] = ClueLayout.offset_for_read_position(clue_entry_count("row", index), row_capacity, row_clue_reads[index])
	var column_capacity: int = clue_capacity("column")
	for index: int in range(column_clue_steps.size()):
		column_clue_steps[index] = ClueLayout.offset_for_read_position(clue_entry_count("column", index), column_capacity, column_clue_reads[index])

func clue_step(axis: String, index: int) -> int:
	ensure_clue_steps()
	return row_clue_steps[index] if axis == "row" else column_clue_steps[index]

func set_clue_step(axis: String, index: int, value: int) -> void:
	ensure_clue_steps()
	var count: int = clue_entry_count(axis, index)
	var capacity: int = clue_capacity(axis)
	# Full visibility has no navigation intent; retain the last confirmed anchor.
	if count <= capacity:
		return
	var window: Dictionary = ClueLayout.select_window(count, capacity, value)
	var position: Dictionary = ClueLayout.read_position(count, capacity, int(window.offset))
	if axis == "row":
		row_clue_steps[index] = int(window.offset)
		row_clue_reads[index] = position
	else:
		column_clue_steps[index] = int(window.offset)
		column_clue_reads[index] = position

static func next_zoom_step(current: float, direction: int) -> float:
	if direction > 0:
		for candidate: float in WORK_STEPS:
			if candidate > current + 0.01:
				return candidate
	elif direction < 0:
		for i: int in range(WORK_STEPS.size() - 1, -1, -1):
			if WORK_STEPS[i] < current - 0.01:
				return WORK_STEPS[i]
	return current

func _zoom_to_with_layout(step: float, anchor: Vector2) -> void:
	var actual_anchor: Vector2 = anchor if view.viewport.has_point(anchor) else view.viewport.get_center()
	var centered: bool = actual_anchor.distance_to(view.viewport.get_center()) < 0.01
	var anchor_global: Vector2 = global_position + actual_anchor
	var coordinate: Vector2 = (actual_anchor - view.origin) / view.cell_size
	view.cell_size = step
	viewport_layout_requested.emit()
	var adjusted_anchor: Vector2 = view.viewport.get_center() if centered else anchor_global - global_position
	view.center = coordinate - (adjusted_anchor - view.viewport.get_center()) / view.cell_size
	view.reframe()

func zoom(direction: int, anchor: Vector2) -> void:
	if session.gesture.active or ruler_button != MOUSE_BUTTON_NONE:
		return
	var step: float = next_zoom_step(view.cell_size, direction)
	if is_equal_approx(step, view.cell_size):
		return
	overview = false
	_zoom_to_with_layout(step, anchor)
	normalize_clue_steps()
	view_changed.emit()
	edited.emit()
	queue_redraw()

func working_size() -> void:
	if session.gesture.active or ruler_button != MOUSE_BUTTON_NONE:
		return
	overview = false
	_zoom_to_with_layout(24.0, view.viewport.get_center())
	normalize_clue_steps()
	view_changed.emit()
	edited.emit()
	queue_redraw()

func fit_all() -> void:
	if session.gesture.active or ruler_button != MOUSE_BUTTON_NONE:
		return
	overview = true
	viewport_layout_requested.emit()
	_layout()
	view_changed.emit()

func capture_view() -> Dictionary:
	ensure_clue_steps()
	return {"center": [view.center.x, view.center.y], "zoom": 24 if overview else roundi(view.cell_size),
		"overview": overview, "active_color": active_color,
		"tool": "hand" if hand else ("erase" if eraser else "fill"),
		"row_clue_reads": row_clue_reads.duplicate(true), "column_clue_reads": column_clue_reads.duplicate(true)}

func restore_view(state: Dictionary) -> void:
	cancel_gesture()
	view.center = Vector2(float(state.center[0]), float(state.center[1]))
	overview = state.overview
	view.cell_size = float(state.zoom)
	active_color = int(state.active_color)
	eraser = state.tool == "erase"
	hand = state.tool == "hand"
	row_clue_reads.clear()
	column_clue_reads.clear()
	for read: Dictionary in state.row_clue_reads:
		row_clue_reads.append(read.duplicate(true))
	for read: Dictionary in state.column_clue_reads:
		column_clue_reads.append(read.duplicate(true))
	row_clue_steps.resize(session.player.height)
	column_clue_steps.resize(session.player.width)
	viewport_layout_requested.emit()
	_layout()
	view.reframe()
	clear_clue_hover()
	queue_redraw()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		cancel_gesture()
		clear_pointer_hover()
		# Releases can happen outside the application. A later fresh Down uses
		# its physical mask to detect a still-held opposite button.
		cell_buttons_blocked = false
		pick_owned = false

func _input(event: InputEvent) -> void:
	if pick_owned and event is InputEventMouse:
		var mask: int = int(event.button_mask) & POINTER_BUTTONS
		# A new left Down with no other button held can follow an undelivered Up.
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and mask == MOUSE_BUTTON_MASK_LEFT:
			pick_owned = false
		else:
			pick_owned = mask != 0
			# Let Up clear the GUI mouse focus acquired by the board on Down.
			if event is InputEventMouseMotion or event.is_pressed():
				get_viewport().set_input_as_handled()
			return
	if reveal_held and event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
		reveal_held = false
	if reveal_held and event is InputEventMouseMotion and not (int(event.button_mask) & MOUSE_BUTTON_MASK_LEFT):
		reveal_held = false
		reveal_press = Vector2i(-1, -1)
	if route_ruler_input(event):
		return
	# This release barrier belongs to input, not to gesture state. Escape,
	# relayout and page changes must not turn a held chord into a new gesture.
	if cell_buttons_blocked and event is InputEventMouse:
		cell_buttons_blocked = (int(event.button_mask) & CELL_BUTTONS) != 0
		if event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			if event.pressed: get_viewport().set_input_as_handled()
			return
	if not is_visible_in_tree() or session == null:
		return
	if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		cancel_gesture()
		get_viewport().set_input_as_handled()
	if selecting_reveal and event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
		cancel_gesture()
		cell_buttons_blocked = true
		get_viewport().set_input_as_handled()
		return
	var local: InputEvent = make_input_local(event)
	if local is InputEventMouse and session.gesture.active:
		clue_pointer_global = global_position + local.position
		clue_pointer_known = true
	if pan_button != MOUSE_BUTTON_NONE or clue_press_owned:
		# Model ownership includes releases over another Control. Let Up reach
		# the GUI too: its native mouse focus still belongs to this Board.
		if local is InputEventMouseMotion or (local is InputEventMouseButton and local.pressed):
			get_viewport().set_input_as_handled()
		if local is InputEventMouseButton and local.pressed and local.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			# A second Down (including a lost prior Up) is ambiguous, not a
			# confirmation or a new gesture behind the owned route.
			cancel_gesture()
			return
		if local is InputEventMouseMotion:
			clue_pointer_global = global_position + local.position
			clue_pointer_known = true
			var mask: int = int(local.button_mask) & CELL_BUTTONS
			if mask != MOUSE_BUTTON_MASK_LEFT:
				cancel_gesture()
				cell_buttons_blocked = mask != 0
				return
			if pan_target in ["row", "column"] and pan_line_index >= 0:
				var total_delta: Vector2 = local.position - pan_origin
				pan_drag_distance = total_delta.x if pan_target == "row" else total_delta.y
				hover = Vector2i(-1, -1)
			else:
				# A fitting clue owns its press, but has no frozen navigation
				# source. Orientation still follows the current pointer context.
				update_pointer_hover(local.position)
			pan_last = local.position
			edited.emit()
			queue_redraw()
		elif local is InputEventMouseButton and not local.pressed and local.button_index == MOUSE_BUTTON_LEFT:
			if (int(local.button_mask) & CELL_BUTTONS) != 0:
				cancel_gesture()
				return
			if pan_target in ["row", "column"] and pan_line_index >= 0:
				var old_step: int = clue_step(pan_target, pan_line_index)
				set_clue_step(pan_target, pan_line_index, closest_clue_snap(pan_target, pan_line_index))
				if old_step != clue_step(pan_target, pan_line_index):
					view_changed.emit()
			pan_button = MOUSE_BUTTON_NONE
			pan_target = ""
			pan_line_index = -1
			pan_drag_distance = 0.0
			clue_press_owned = false
			update_pointer_hover(local.position)
			queue_redraw()
		return
	if not session.gesture.active:
		return
	if local is InputEventMouseButton and local.pressed and local.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT] and local.button_index != held_button:
		cancel_gesture()
		cell_buttons_blocked = true
		get_viewport().set_input_as_handled()
		return
	if local is InputEventMouseMotion:
		var origin_mask: int = MOUSE_BUTTON_MASK_LEFT if held_button == MOUSE_BUTTON_LEFT else MOUSE_BUTTON_MASK_RIGHT
		var chord: bool = (int(local.button_mask) & CELL_BUTTONS) == CELL_BUTTONS
		if chord or (int(local.button_mask) & origin_mask) == 0:
			# Missing release or ambiguous delivery: discard, never catch up.
			cancel_gesture()
			cell_buttons_blocked = chord
			get_viewport().set_input_as_handled()
			return
		pointer_move(local.position, get_viewport().gui_get_hovered_control() == self)
		get_viewport().set_input_as_handled()
	elif local is InputEventMouseButton and not local.pressed and local.button_index == held_button:
		pointer_release(local.position, get_viewport().gui_get_hovered_control() == self)
		# _input consumption clears Godot's button mask but leaves mouse_focus
		# on the Board. GUI delivery releases that owner before _gui_input;
		# otherwise later motion reaches the Board instead of button tooltips.

func _gui_input(event: InputEvent) -> void:
	if session == null or session.completed or help_locked:
		return
	if event is InputEventMouseButton and not clue_hover_axis.is_empty() and clue_tooltip_rect.has_point(event.position):
		# The visible clue box owns the click, including measurement shortcuts.
		if event.button_index == MOUSE_BUTTON_LEFT:
			reveal_press = Vector2i(-1, -1)
		clear_pointer_hover()
		accept_event()
		return
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and event.get_modifiers_mask() == KEY_MASK_CTRL:
		if not input_route_owned() and int(event.button_mask) == MOUSE_BUTTON_MASK_LEFT and pick_allowed.is_valid() and pick_allowed.call():
			pick_owned = true
			var id := pick_color_at(event.position)
			if id > 0: color_picked.emit(id)
		accept_event()
		return
	if event is InputEventMouseButton and start_ruler(event):
		accept_event()
		return
	if selecting_reveal:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
			var cell := view.hit(event.position)
			reveal_held = event.pressed
			if event.pressed:
				reveal_press = cell if not cell_buttons_blocked else Vector2i(-1,-1)
			else:
				var chosen: bool = cell == reveal_press and cell.x >= 0 and cell.y >= 0 and (int(event.button_mask) & CELL_BUTTONS) == 0
				reveal_press = Vector2i(-1, -1)
				if chosen and session.player.cells[cell.y * session.player.width + cell.x] == -1:
					cancel_gesture()
					reveal_chosen.emit(cell.y * session.player.width + cell.x)
			accept_event()
		return
	if event is InputEventMouseMotion and not session.gesture.active and pan_button == MOUSE_BUTTON_NONE:
		update_pointer_hover(event.position)
		queue_redraw()
	if event is InputEventMouseButton and event.pressed:
		if session.gesture.active or pan_button != MOUSE_BUTTON_NONE:
			return
		if event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			zoom(1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else -1, event.position)
		elif event.button_index == MOUSE_BUTTON_LEFT and not clue_source(event.position).is_empty():
			if (int(event.button_mask) & CELL_BUTTONS) == CELL_BUTTONS or cell_buttons_blocked:
				cell_buttons_blocked = true
				accept_event()
				return
			clue_press_owned = true
			update_pointer_hover(event.position)
			pan_target = navigation_target(event.position)
			if not pan_target.is_empty():
				pan_line_index = navigation_line(event.position, pan_target)
				if pan_line_index >= 0 and int(clue_layout(pan_target, pan_line_index).max_offset) > 0:
					pan_button = event.button_index
					hover = Vector2i(-1, -1)
					pan_last = event.position
					pan_origin = event.position
					pan_drag_distance = 0.0
				else:
					pan_target = ""
					pan_line_index = -1
		else:
			if (int(event.button_mask) & CELL_BUTTONS) == CELL_BUTTONS:
				cell_buttons_blocked = true
			if not cell_buttons_blocked:
				pointer_press(event.position, event.button_index)
		accept_event()

func input_route_owned() -> bool:
	return pick_owned or reveal_held or cell_buttons_blocked or ruler_release_barrier or ruler_button != MOUSE_BUTTON_NONE or clue_press_owned or pan_button != MOUSE_BUTTON_NONE or session.gesture.active

func pick_color_at(point: Vector2) -> int:
	var cell := view.hit(point)
	if cell.x < 0: return -1
	return session.player.cells[cell.y * session.player.width + cell.x]

func start_ruler(event: InputEventMouseButton) -> bool:
	if not event.pressed or (event.button_index != MOUSE_BUTTON_MIDDLE and not (event.button_index == MOUSE_BUTTON_LEFT and event.shift_pressed)):
		return false
	var cell: Vector2i = view.hit(event.position)
	if cell.x < 0:
		return false
	# The physical mask includes presses begun outside the Board or on an
	# invalid reveal cell. Reveal coordinates alone do not describe ownership.
	var other_buttons: int = int(event.button_mask) & POINTER_BUTTONS & ~(1 << (event.button_index - 1))
	if other_buttons != 0 or cell_buttons_blocked or ruler_release_barrier or ruler_button != MOUSE_BUTTON_NONE or session.gesture.active or clue_press_owned or pan_button != MOUSE_BUTTON_NONE:
		return true
	ruler_button = event.button_index
	ruler_axis = RulerAxis.UNDECIDED
	ruler_start = cell
	ruler_end = cell
	ruler_bracket.update_span(view, cell, cell, true)
	sync_gesture_counter(event.position)
	return true

func move_ruler(point: Vector2) -> void:
	var cell: Vector2i = view.unbounded_cell(point)
	var delta: Vector2i = (cell - ruler_start).abs()
	var previous_axis := ruler_axis
	if ruler_axis == RulerAxis.UNDECIDED and delta.x != delta.y:
		ruler_axis = RulerAxis.HORIZONTAL if delta.x > delta.y else RulerAxis.VERTICAL
	var endpoint: Vector2i = ruler_start
	if ruler_axis == RulerAxis.HORIZONTAL:
		endpoint.x = clampi(cell.x, 0, view.dimensions.x - 1)
	elif ruler_axis == RulerAxis.VERTICAL:
		endpoint.y = clampi(cell.y, 0, view.dimensions.y - 1)
	if endpoint != ruler_end or ruler_axis != previous_axis:
		ruler_end = endpoint
		ruler_bracket.update_span(view, ruler_start, ruler_end, ruler_axis != RulerAxis.VERTICAL)
	sync_gesture_counter(point)

func end_ruler(wait_for_release: bool) -> void:
	if ruler_button == MOUSE_BUTTON_NONE:
		return
	ruler_release_barrier = wait_for_release
	ruler_button = MOUSE_BUTTON_NONE
	ruler_bracket.hide()
	sync_gesture_counter()

func route_ruler_input(event: InputEvent) -> bool:
	if ruler_button != MOUSE_BUTTON_NONE and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		end_ruler(true)
		get_viewport().set_input_as_handled()
		return true
	if not event is InputEventMouse:
		return false
	var mask: int = int(event.button_mask) & POINTER_BUTTONS
	var button_mask: int = 0
	if event is InputEventMouseButton:
		button_mask = (1 << (event.button_index - 1)) & POINTER_BUTTONS
	if ruler_release_barrier:
		# A fresh Down can be the first event after releases outside the window.
		ruler_release_barrier = (mask & ~button_mask) != 0
		if ruler_release_barrier:
			if event is InputEventMouseMotion or event.is_pressed():
				get_viewport().set_input_as_handled()
			return true
	if ruler_button == MOUSE_BUTTON_NONE:
		return false
	var owner_mask: int = 1 << (ruler_button - 1)
	if event is InputEventMouseMotion:
		if mask == owner_mask:
			var local := make_input_local(event) as InputEventMouseMotion
			move_ruler(local.position)
		else:
			end_ruler(mask != 0)
	elif not event.is_pressed():
		if button_mask != 0:
			end_ruler(mask != 0)
		# Up must reach the GUI to release the Board's native mouse focus.
		return true
	elif button_mask != 0:
		end_ruler(true)
	get_viewport().set_input_as_handled()
	return true

func counter_length() -> int:
	if ruler_button != MOUSE_BUTTON_NONE:
		var delta: Vector2i = (ruler_end - ruler_start).abs()
		return delta.x + delta.y + 1
	var length: int = gesture_length()
	return length if length >= 2 else 0

func clear_clue_hover() -> void:
	clue_hover_axis = ""
	clue_hover_index = -1
	clue_tooltip_rect = Rect2()
	clue_overlay_geometry.clear()
	clue_overlay_key = ""
	queue_redraw()

func clear_pointer_hover() -> void:
	clue_pointer_known = false
	clue_context_axis = ""
	clue_context_index = -1
	clear_clue_hover()
	if not session.gesture.active:
		hover = Vector2i(-1, -1)
		queue_redraw()

func set_clue_hover(axis: String, index: int) -> void:
	clue_hover_axis = axis
	clue_hover_index = index
	clue_overlay_key = ""
	tooltip_geometry()
	queue_redraw()

func update_clue_hover(point: Vector2) -> void:
	clue_pointer_global = global_position + point
	clue_pointer_known = true
	clue_context_axis = clue_source(point)
	clue_context_index = navigation_line(point, clue_context_axis)
	var cell: Vector2i = Vector2i(((point - view.origin) / view.cell_size).floor())
	if row_clue_area().has_point(point) and cell.y >= 0 and cell.y < view.dimensions.y and row_hint_overflows(cell.y):
		set_clue_hover("row", cell.y)
	elif column_clue_area().has_point(point) and cell.x >= 0 and cell.x < view.dimensions.x and column_hint_overflows(cell.x):
		set_clue_hover("column", cell.x)
	else:
		clear_clue_hover()

func refresh_clue_hover() -> void:
	# Relayout can change capacity or source under an unmoved pointer.
	clue_overlay_key = ""
	clue_tooltip_rect = Rect2()
	if clue_pointer_known:
		update_pointer_hover(clue_pointer_global - global_position)
	elif not clue_hover_axis.is_empty():
		clear_clue_hover()
	if not clue_hover_axis.is_empty(): tooltip_geometry()
	queue_redraw()

func update_pointer_hover(point: Vector2) -> void:
	hover = view.hit(point)
	if hover.x >= 0:
		pointed.emit(hover)
	update_clue_hover(point)

func clue_source(point: Vector2) -> String:
	for axis: String in ["row", "column"]:
		var area: Rect2 = row_clue_area() if axis == "row" else column_clue_area()
		if area.has_point(point) and navigation_line(point, axis) >= 0:
			return axis
	return ""

func cursor_context() -> Vector2i:
	if session == null:
		return Vector2i(-1, -1)
	if session.gesture.active:
		return session.gesture.endpoint
	var axis: String = pan_target if pan_button != MOUSE_BUTTON_NONE else clue_context_axis
	var index: int = pan_line_index if pan_button != MOUSE_BUTTON_NONE else clue_context_index
	if axis == "row" and index >= 0 and index < view.dimensions.y:
		return Vector2i(-1, index)
	if axis == "column" and index >= 0 and index < view.dimensions.x:
		return Vector2i(index, -1)
	return hover

func navigation_target(point: Vector2) -> String:
	if row_clue_area().has_point(point):
		return "row"
	if column_clue_area().has_point(point):
		return "column"
	return ""

func navigation_line(point: Vector2, target: String) -> int:
	if target == "row":
		var row: int = floori((point.y - view.origin.y) / view.cell_size)
		return row if row >= 0 and row < view.dimensions.y else -1
	if target == "column":
		var column: int = floori((point.x - view.origin.x) / view.cell_size)
		return column if column >= 0 and column < view.dimensions.x else -1
	return -1

func row_clue_area() -> Rect2:
	var grid: Rect2 = view.visible_bounds()
	if book_layout:
		return Rect2(Vector2(0,grid.position.y),Vector2(grid.position.x,grid.size.y))
	return Rect2(Vector2(4.0 * ui_scale, grid.position.y), Vector2(maxf(1.0, grid.position.x - 14.0 * ui_scale), grid.size.y))

func column_clue_area() -> Rect2:
	var grid: Rect2 = view.visible_bounds()
	if book_layout:
		return Rect2(Vector2(grid.position.x,0),Vector2(grid.size.x,grid.position.y))
	return Rect2(Vector2(grid.position.x, 4.0 * ui_scale), Vector2(grid.size.x, maxf(1.0, grid.position.y - 14.0 * ui_scale)))

func pointer_press(point: Vector2, button: MouseButton) -> void:
	if session.completed or hand or (button != MOUSE_BUTTON_LEFT and button != MOUSE_BUTTON_RIGHT):
		return
	var target: int = 0 if button == MOUSE_BUTTON_RIGHT else (-1 if eraser else active_color)
	if session.gesture.begin(session.player, view.hit(point), target):
		clue_pointer_global = global_position + point
		clue_pointer_known = true
		held_button = button
		hover = session.gesture.endpoint
		sync_gesture_counter(point)
		queue_redraw()
		edited.emit()

func update_gesture_endpoint(point: Vector2) -> void:
	if session.gesture.active:
		clue_pointer_global = global_position + point
		clue_pointer_known = true
		session.gesture.move(view.unbounded_cell(point), view.hit(point) == session.gesture.start)
		sync_gesture_counter(point)

func sync_gesture_counter(point: Vector2 = Vector2.INF) -> void:
	if gesture_counter != null:
		if point != Vector2.INF:
			gesture_counter.cursor = get_global_transform_with_canvas() * point
		gesture_counter.refresh()

func pointer_move(point: Vector2, _over_board: bool) -> void:
	update_gesture_endpoint(point)
	if session.gesture.active:
		hover = session.gesture.endpoint
		pointed.emit(hover)
	queue_redraw()
	edited.emit()

func pointer_release(point: Vector2, over_board: bool) -> void:
	update_gesture_endpoint(point)
	finish_gesture()

func finish_gesture() -> void:
	var changed: bool = session.finish()
	held_button = MOUSE_BUTTON_NONE
	if clue_pointer_known:
		update_pointer_hover(clue_pointer_global - global_position)
	sync_gesture_counter()
	if changed:
		committed.emit()
	queue_redraw()
	edited.emit()

func cell_color(value: int) -> Color:
	for entry: Dictionary in session.definition.palette:
		if int(entry.id) == value:
			return Color(entry.color)
	return INK

func clipped_box(box: Rect2, color: Color) -> void:
	var clipped: Rect2 = box.intersection(view.viewport)
	if clipped.has_area():
		draw_rect(clipped, color)

static func clipped_segment(a: Vector2, b: Vector2, bounds: Rect2) -> PackedVector2Array:
	var delta: Vector2 = b - a
	var start: float = 0.0
	var finish: float = 1.0
	for edge: Vector2 in [Vector2(-delta.x, a.x - bounds.position.x), Vector2(delta.x, bounds.end.x - a.x), Vector2(-delta.y, a.y - bounds.position.y), Vector2(delta.y, bounds.end.y - a.y)]:
		if is_zero_approx(edge.x):
			if edge.y < 0.0:
				return PackedVector2Array()
		elif edge.x < 0.0:
			start = maxf(start, edge.y / edge.x)
		else:
			finish = minf(finish, edge.y / edge.x)
		if start > finish:
			return PackedVector2Array()
	return PackedVector2Array([a + delta * start, a + delta * finish])

func draw_clipped_x(box: Rect2) -> void:
	var bounds: Rect2 = view.viewport.grow(-0.65)
	for endpoints: Array in [[box.position + box.size * 0.3, box.position + box.size * 0.7], [box.position + box.size * Vector2(0.7, 0.3), box.position + box.size * Vector2(0.3, 0.7)]]:
		var segment: PackedVector2Array = clipped_segment(endpoints[0], endpoints[1], bounds)
		if segment.size() == 2 and segment[0].distance_to(segment[1]) > 0.01:
			draw_line(segment[0], segment[1], INK, 1.2, true)

func draw_clipped_preview_outline(box: Rect2) -> void:
	var bounds: Rect2 = view.viewport.grow(-0.8)
	for endpoints: Array in [[box.position, Vector2(box.end.x, box.position.y)], [Vector2(box.end.x, box.position.y), box.end], [box.end, Vector2(box.position.x, box.end.y)], [Vector2(box.position.x, box.end.y), box.position]]:
		var segment: PackedVector2Array = clipped_segment(endpoints[0], endpoints[1], bounds)
		if segment.size() == 2 and segment[0].distance_to(segment[1]) > 0.01:
			draw_line(segment[0], segment[1], PREVIEW_LINE, 1.5, true)

func gesture_length() -> int:
	if not session.gesture.active:
		return 0
	return maxi(absi(session.gesture.endpoint.x - session.gesture.start.x), absi(session.gesture.endpoint.y - session.gesture.start.y)) + 1

func _draw() -> void:
	if session == null:
		return
	if not book_layout:
		draw_style_box(_paper_style(), Rect2(Vector2.ZERO, size))
	var grid: Rect2 = view.visible_bounds()
	if not book_layout:
		draw_rect(grid, PAPER)
	var values: Array[int] = session.visible_cells()
	sync_clue_completion(values)
	var first: Vector2i = Vector2i(((grid.position - view.origin) / view.cell_size).floor()).max(Vector2i.ZERO)
	var last: Vector2i = Vector2i(((grid.end - view.origin) / view.cell_size).ceil()).min(view.dimensions)
	var active: Vector2i = cursor_context()
	draw_active_bands(grid, active)
	if active.y >= 0 and active.y < view.dimensions.y:
		var area: Rect2 = row_clue_area()
		draw_rect(area.intersection(Rect2(area.position.x, view.cell_rect(active).position.y, area.size.x, view.cell_size)), Color("d8ddcc"))
	if active.x >= 0 and active.x < view.dimensions.x:
		var area: Rect2 = column_clue_area()
		draw_rect(area.intersection(Rect2(view.cell_rect(active).position.x, area.position.y, view.cell_size, area.size.y)), Color("d8ddcc"))
	for y: int in range(first.y, last.y):
		for x: int in range(first.x, last.x):
			var box: Rect2 = view.cell_rect(Vector2i(x, y))
			var value: int = values[y * view.dimensions.x + x]
			draw_cell(box, value, y * view.dimensions.x + x)
	draw_preview()
	for x: int in range(first.x, last.x + 1):
		var px: float = view.origin.x + x * view.cell_size
		# Cull against the viewport: float rounding at the cell bounds must not
		# discard an outer line that lies inside the reserved drawing area.
		if px >= view.viewport.position.x and px <= view.viewport.end.x:
			draw_grid_line(Vector2(px, grid.position.y), Vector2(px, grid.end.y), "column", x)
	for y: int in range(first.y, last.y + 1):
		var py: float = view.origin.y + y * view.cell_size
		if py >= view.viewport.position.y and py <= view.viewport.end.y:
			draw_grid_line(Vector2(grid.position.x, py), Vector2(grid.end.x, py), "row", y)
	if not completion_fade or not uses_colored_clues():
		_draw_clues(first, last)
		_draw_clue_tooltip()
	_draw_gesture_counter()

func draw_grid_line(start: Vector2, end: Vector2, _axis: String, index: int) -> void:
	draw_line(start, end, INK if index % 5 == 0 else Color("b5b6ab"), 2.0 if index % 5 == 0 else 1.0)

func draw_active_bands(grid: Rect2, active: Vector2i) -> void:
	var has_row: bool = active.y >= 0 and active.y < view.dimensions.y
	var has_column: bool = active.x >= 0 and active.x < view.dimensions.x
	if has_row or has_column:
		var active_box: Rect2 = view.cell_rect(active)
		var row: Rect2 = Rect2(Vector2(grid.position.x, active_box.position.y), Vector2(grid.size.x, active_box.size.y)).intersection(grid) if has_row else Rect2()
		var column: Rect2 = Rect2(Vector2(active_box.position.x, grid.position.y), Vector2(active_box.size.x, grid.size.y)).intersection(grid) if has_column else Rect2()
		var band: Color = Color("e8e9d9")
		if row.has_area(): draw_rect(row, band)
		if column.has_area():
			if row.has_area():
				draw_rect(Rect2(column.position, Vector2(column.size.x, maxf(0.0, row.position.y - column.position.y))), band)
				draw_rect(Rect2(Vector2(column.position.x, row.end.y), Vector2(column.size.x, maxf(0.0, column.end.y - row.end.y))), band)
			else: draw_rect(column, band)

# Rendering seams shared by the isolated ZS-1 study; regular defaults unchanged.
func clue_font() -> Font:
	return CLUE_FONT

func draw_cell(box: Rect2, value: int, _index: int) -> void:
	if value > 0:
		clipped_box(box.grow(-2.0 if not overview else -0.4), cell_color(value))
	elif value == 0:
		draw_clipped_x(box)

func draw_preview() -> void:
	for change: Dictionary in session.gesture.changes():
		var box: Rect2 = view.cell_rect(Vector2i(change.index % view.dimensions.x, change.index / view.dimensions.x)).grow(-2)
		if box.intersects(view.viewport):
			draw_clipped_preview_outline(box)

func _draw_gesture_counter() -> void:
	sync_gesture_counter()

func _draw_clues(first: Vector2i, last: Vector2i) -> void:
	var font: Font = clue_font()
	var fs: int = clue_font_size()
	for y: int in range(first.y, last.y):
		var py: float = view.cell_rect(Vector2i(0, y)).get_center().y
		if py < view.viewport.position.y or py > view.viewport.end.y:
			continue
		_draw_row_hint(y, py, font, fs)
	for x: int in range(first.x, last.x):
		var px: float = view.cell_rect(Vector2i(x, 0)).get_center().x
		if px < view.viewport.position.x or px > view.viewport.end.x:
			continue
		_draw_column_hint(x, px, font, fs)

## One entry per complete row/column, never a growing cache of past previews.
## Definitions are immutable within a Session. Full snapshots also detect old
## preview arms, in-place restore and undo without changing gameplay signals.
func sync_clue_completion(values: Array[int]) -> void:
	if completion_session != session:
		completion_session = session
		completion_cache.clear()
		completion_cells.clear()
	if values == completion_cells:
		return
	completion_cells = values.duplicate()
	for axis: String in ["row", "column"]:
		var lines: Array = session.definition.rows if axis == "row" else session.definition.columns
		for index: int in range(lines.size()):
			var cells: Array[int] = []
			var length: int = session.player.width if axis == "row" else session.player.height
			for p: int in range(length):
				cells.append(values[index * session.player.width + p] if axis == "row" else values[p * session.player.width + index])
			var key: String = "%s/%d" % [axis, index]
			if completion_cache.has(key) and completion_cache[key].cells == cells:
				continue
			completion_cache[key] = {"cells": cells, "states": ClueCompletion.analyze_states(cells, lines[index])}
			completion_searches += 1

func completion_flags(axis: String, index: int) -> Array[bool]:
	var flags: Array[bool] = []
	for status: int in completion_states(axis, index):
		flags.append(status != ClueCompletion.Status.OPEN)
	return flags

func completion_states(axis: String, index: int) -> Array[int]:
	sync_clue_completion(session.visible_cells())
	return completion_cache["%s/%d" % [axis, index]].states.duplicate()

func clue_is_marked(axis: String, index: int, token: int) -> bool:
	return clue_status(axis, index, token) == ClueCompletion.Status.CLOSED

func clue_status(axis: String, index: int, token: int) -> int:
	if not mark_completed_clues or token < 0:
		return ClueCompletion.Status.OPEN
	var states: Array[int] = completion_cache["%s/%d" % [axis, index]].states
	return states[token] if token < states.size() else ClueCompletion.Status.OPEN

func clue_identity(axis: String, line: int, token: int) -> String:
	return "%s/%s/%d/%d" % [session.definition.id, axis, line, token]

func set_completion_fade(active: bool) -> void:
	if completion_fade != active:
		completion_fade = active
		queue_redraw()

func uses_colored_clues() -> bool:
	return session != null and session.definition.palette.size() > 1

func draw_clue_number(font: Font, baseline: Vector2, text: String, fs: int, color: Color, status: int, identity: String = "") -> void:
	font = clue_text_font(font,text)
	var colored: bool = uses_colored_clues()
	ClueStatusDrawing.paint_number(self, baseline, text, fs, color, status, colored, font)
	if text.is_valid_int() and status == ClueCompletion.Status.CLOSED:
		draw_clue_cross(font, baseline, text, fs, color, colored, identity)

func refresh_clue_appearance() -> void:
	clue_overlay_key = ""
	_layout()
	refresh_clue_hover()
	sync_gesture_counter()
	queue_redraw()

func draw_clue_cross(font: Font, baseline: Vector2, text: String, fs: int, color: Color, colored: bool, identity: String) -> void:
	ClueStatusDrawing.paint_cross(self, baseline, text, fs, color, identity, colored, ui_scale, font)

func clue_font_size() -> int:
	if book_layout:
		return mini(roundi((13 if view.cell_size < 24 else 14)*ui_scale),maxi(8,floori(view.cell_size-4)))
	return mini(roundi(14 * ui_scale), maxi(8, floori(view.cell_size - 4.0)))

# Typography hooks preserve the regular geometry; the isolated study can
# normalize an owner's different em metrics without changing slot allocation.
func clue_text_font(font: Font, _text: String) -> Font:
	return font

func clue_vertical_extents(fs: int) -> Vector2:
	return Vector2(float(fs) * (0.6 if book_layout else 1.0), float(fs) * (0.4 if book_layout else 0.35))

func clue_baseline_offset(fs: int) -> float:
	return fs * 0.35

func clue_tooltip_font_size() -> int:
	return roundi(16 * ui_scale)

func clue_token(clue: Dictionary) -> String:
	return str(int(clue.length))

func hint_text(clues: Array) -> String:
	var texts: PackedStringArray = []
	for clue: Dictionary in clues:
		texts.append(clue_token(clue))
	return "  ".join(texts) if not texts.is_empty() else "–"

func clue_color(clue: Dictionary) -> Color:
	if uses_colored_clues():
		return cell_color(int(clue.color))
	return INK

func row_hint_overflows(index: int) -> bool:
	var layout: Dictionary = clue_layout("row", index)
	return layout.prefix_hidden or layout.suffix_hidden

func column_hint_overflows(index: int) -> bool:
	var layout: Dictionary = clue_layout("column", index)
	return layout.prefix_hidden or layout.suffix_hidden

func clue_layout(axis: String, index: int, available_override: float = -1.0) -> Dictionary:
	var clues: Array = session.definition.rows[index] if axis == "row" else session.definition.columns[index]
	var entries: Array = clue_entries(clues)
	var capacity: int = clue_capacity(axis, available_override)
	var result: Dictionary = ClueLayout.select_window(entries.size(), capacity, clue_step(axis, index))
	result.entries = entries
	result.slot_extent = shared_clue_slot_extent(axis, clue_font(), clue_font_size())
	return result

func visible_clue_layout(axis: String, index: int) -> Dictionary:
	var result: Dictionary = clue_layout(axis, index)
	result.visual_shift = 0.0
	if pan_button != MOUSE_BUTTON_NONE and pan_target == axis and pan_line_index == index:
		var pitch: float = maxf(float(result.slot_extent), 1.0)
		# Marker reservations make read offsets non-linear in screen space.
		# Clamp in the same token coordinates used by drawing and drop scoring.
		var grid: Dictionary = ClueLayout.select_window(result.entries.size(), int(result.slot_count), 0)
		var outer: Dictionary = ClueLayout.select_window(result.entries.size(), int(result.slot_count), int(result.max_offset))
		var origin_slot: int = int(result.token_slot) - int(result.start)
		var low: float = float(int(grid.token_slot) - int(grid.start) - origin_slot) * pitch
		var high: float = float(int(outer.token_slot) - int(outer.start) - origin_slot) * pitch
		result.visual_shift = clampf(pan_drag_distance, low, high)
	return result

func clue_entry_count(axis: String, index: int) -> int:
	var clues: Array = session.definition.rows[index] if axis == "row" else session.definition.columns[index]
	return maxi(1, clues.size())

func clue_capacity(axis: String, available_override: float = -1.0) -> int:
	var font: Font = clue_font()
	var fs: int = clue_font_size()
	var area: Rect2 = row_clue_area() if axis == "row" else column_clue_area()
	var available: float = available_override if available_override >= 0.0 else (area.size.x if axis == "row" else area.size.y)
	var slot_extent: float = shared_clue_slot_extent(axis, font, fs)
	return maxi(3, floori(available / slot_extent))

func clue_entries(clues: Array) -> Array:
	var entries: Array = []
	if clues.is_empty():
		entries.append({"text": "–", "color": INK})
	for clue: Dictionary in clues:
		entries.append({"text": clue_token(clue), "color": clue_color(clue)})
	return entries

func shared_clue_slot_extent(axis: String, font: Font, fs: int) -> float:
	if book_layout:
		return (30.0 if axis == "row" else 18.0)*ui_scale
	if axis == "column":
		return maxf(16.0 * ui_scale, float(fs) + 6.0 * ui_scale)
	# Every visible row requests the same slot width. Measuring all tokens for
	# each row on every redraw made F-03 take hundreds of milliseconds per frame.
	# Definitions are immutable within a Session; scale and font size form the
	# remaining geometry inputs.
	var key: String = "%d/%d/%s" % [session.get_instance_id(), fs, str(ui_scale)]
	if row_slot_extent_cache.has(key):
		return float(row_slot_extent_cache[key])
	var width: float = clue_text_font(font, "…").get_string_size("…", HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	for line: Array in session.definition.rows:
		if line.is_empty():
			width = maxf(width, clue_text_font(font, "–").get_string_size("–", HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x)
		for clue: Dictionary in line:
			width = maxf(width, clue_text_font(font, clue_token(clue)).get_string_size(clue_token(clue), HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x)
	var extent: float = maxf(24.0 * ui_scale, width + 8.0 * ui_scale)
	row_slot_extent_cache[key] = extent
	return extent

func clue_slot_origin(axis: String, area: Rect2, layout: Dictionary) -> float:
	var finish: float = area.end.x if axis == "row" else area.end.y
	return finish - float(layout.slot_count) * float(layout.slot_extent)

func clue_slot_center(axis: String, area: Rect2, layout: Dictionary, slot: int) -> float:
	return clue_slot_origin(axis, area, layout) + (float(slot) + 0.5) * float(layout.slot_extent)

func tooltip_entries(axis: String, index: int) -> Array:
	sync_clue_completion(session.visible_cells())
	var clues: Array = session.definition.rows[index] if axis == "row" else session.definition.columns[index]
	var result: Array = []
	if clues.is_empty():
		result.append({"text": "–", "color": INK})
	for i: int in range(clues.size()):
		result.append({"text": clue_token(clues[i]), "color": clue_color(clues[i]), "status": clue_status(axis, index, i), "marked": clue_is_marked(axis, index, i)})
	return result

## The snapped read stays unchanged during a drag. Derive both the moving
## tokens and the edge markers from the same temporary screen positions.
func visual_hint_units(axis: String, index: int) -> Dictionary:
	var layout: Dictionary = visible_clue_layout(axis, index)
	var area: Rect2 = row_clue_area() if axis == "row" else column_clue_area()
	var font: Font = clue_font()
	var fs: int = clue_font_size()
	var units: Array[Dictionary] = []
	if is_zero_approx(float(layout.visual_shift)):
		for unit: Dictionary in layout.units:
			units.append({"kind": unit.kind, "index": unit.get("index", -1),
				"center": clue_slot_center(axis, area, layout, int(unit.slot))})
		return {"units": units, "prefix_hidden": layout.prefix_hidden, "suffix_hidden": layout.suffix_hidden}
	var low: float = area.position.x if axis == "row" else area.position.y
	var high: float = area.end.x if axis == "row" else area.end.y
	var candidates: Array[Dictionary] = []
	var first_visible: int = layout.entries.size()
	var last_visible: int = -1
	for token_index: int in range(layout.entries.size()):
		var token: Dictionary = layout.entries[token_index]
		var slot: int = int(layout.token_slot) + token_index - int(layout.start)
		var center: float = clue_slot_center(axis, area, layout, slot) + float(layout.visual_shift)
		var before: float = clue_text_font(font, str(token.text)).get_string_size(str(token.text), HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x / 2.0 if axis == "row" else clue_vertical_extents(fs).x
		var after: float = before if axis == "row" else clue_vertical_extents(fs).y
		if center - before >= low and center + after <= high:
			candidates.append({"kind": "token", "index": token_index, "center": center, "before": before, "after": after})
			first_visible = mini(first_visible, token_index)
			last_visible = token_index
	var prefix_hidden: bool = first_visible > 0
	var suffix_hidden: bool = last_visible < layout.entries.size() - 1
	var marker_before: float = clue_text_font(font, "…").get_string_size("…", HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x / 2.0 if axis == "row" else clue_vertical_extents(fs).x
	var marker_after: float = marker_before if axis == "row" else clue_vertical_extents(fs).y
	var prefix_center: float = clue_slot_center(axis, area, layout, 0)
	var suffix_center: float = clue_slot_center(axis, area, layout, int(layout.slot_count) - 1)
	if prefix_hidden:
		units.append({"kind": "prefix", "index": -1, "center": prefix_center})
	for candidate: Dictionary in candidates:
		var center: float = float(candidate.center)
		if prefix_hidden and center - float(candidate.before) < prefix_center + marker_after and center + float(candidate.after) > prefix_center - marker_before:
			continue
		if suffix_hidden and center - float(candidate.before) < suffix_center + marker_after and center + float(candidate.after) > suffix_center - marker_before:
			continue
		units.append(candidate)
	if suffix_hidden:
		units.append({"kind": "suffix", "index": -1, "center": suffix_center})
	return {"units": units, "prefix_hidden": prefix_hidden, "suffix_hidden": suffix_hidden}

## Compare the same rendered tokens before mouse-up with every valid resting
## window. Marker slots make clue offsets non-linear in screen coordinates.
func closest_clue_snap(axis: String, index: int) -> int:
	var visible: Dictionary = visual_hint_units(axis, index)
	var layout: Dictionary = visible_clue_layout(axis, index)
	var area: Rect2 = row_clue_area() if axis == "row" else column_clue_area()
	var best_offset: int = clue_step(axis, index)
	var best_distance: float = INF
	var best_count: int = -1
	var best_total: float = INF
	for offset: int in range(int(layout.max_offset) + 1):
		var candidate: Dictionary = ClueLayout.select_window(layout.entries.size(), int(layout.slot_count), offset)
		var total: float = 0.0
		var shared: int = 0
		for unit: Dictionary in visible.units:
			if unit.kind != "token" or int(unit.index) < int(candidate.start) or int(unit.index) >= int(candidate.end):
				continue
			var slot: int = int(candidate.token_slot) + int(unit.index) - int(candidate.start)
			var delta: float = clue_slot_center(axis, area, layout, slot) - float(unit.center)
			total += delta * delta
			shared += 1
		if shared == 0:
			continue
		var distance: float = total / float(shared)
		if distance < best_distance - 0.001 or (absf(distance - best_distance) <= 0.001 and (shared > best_count or (shared == best_count and (total < best_total - 0.001 or (absf(total - best_total) <= 0.001 and offset < best_offset))))):
			best_offset = offset
			best_distance = distance
			best_count = shared
			best_total = total
	return best_offset

func _draw_row_hint(index: int, py: float, font: Font, fs: int) -> void:
	var layout: Dictionary = visible_clue_layout("row", index)
	var area: Rect2 = row_clue_area()
	for unit: Dictionary in visual_hint_units("row", index).units:
		var text: String = "…" if unit.kind != "token" else str(layout.entries[int(unit.index)].text)
		var color: Color = ACCENT if unit.kind != "token" else Color(layout.entries[int(unit.index)].color)
		var center: float = float(unit.center)
		var width: float = clue_text_font(font, text).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		if center - width / 2.0 >= area.position.x and center + width / 2.0 <= area.end.x:
			draw_clue_number(font, Vector2(center - width / 2.0, py + clue_baseline_offset(fs)), text, fs, color, clue_status("row", index, int(unit.index)), clue_identity("row", index, int(unit.index)))

func _draw_column_hint(index: int, px: float, font: Font, fs: int) -> void:
	var layout: Dictionary = visible_clue_layout("column", index)
	var area: Rect2 = column_clue_area()
	for unit: Dictionary in visual_hint_units("column", index).units:
		var text: String = "…" if unit.kind != "token" else str(layout.entries[int(unit.index)].text)
		var color: Color = ACCENT if unit.kind != "token" else Color(layout.entries[int(unit.index)].color)
		var center: float = float(unit.center)
		var width: float = clue_text_font(font, text).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		if center - clue_vertical_extents(fs).x >= area.position.y and center + clue_vertical_extents(fs).y <= area.end.y:
			draw_clue_number(font, Vector2(px - width / 2.0, center + clue_baseline_offset(fs)), text, fs, color, clue_status("column", index, int(unit.index)), clue_identity("column", index, int(unit.index)))

func _draw_clue_tooltip() -> void:
	if clue_hover_axis.is_empty() or clue_hover_index < 0:
		return
	var entries: Array = tooltip_entries(clue_hover_axis, clue_hover_index)
	var geometry: Dictionary = tooltip_geometry()
	var box: Rect2 = geometry.rect
	ClueOverlay.paint(self, box, ui_scale)
	draw_string(ClueOverlay.title_font(), box.position + geometry.title_baseline, ClueOverlay.TITLE, HORIZONTAL_ALIGNMENT_LEFT, -1, geometry.title_size, INK)
	for i: int in range(entries.size()):
		draw_clue_number(clue_font(), box.position + geometry.positions[i], entries[i].text, geometry.font_size, entries[i].color, entries[i].get("status", ClueCompletion.Status.OPEN), clue_identity(clue_hover_axis, clue_hover_index, i))

func tooltip_geometry() -> Dictionary:
	if clue_hover_axis.is_empty() or clue_hover_index < 0: return {}
	var entries: Array = clue_entries(session.definition.rows[clue_hover_index] if clue_hover_axis == "row" else session.definition.columns[clue_hover_index])
	var key: String = str([entries, ClueStatusDrawing.geometry_key(ui_scale, uses_colored_clues()), size, view.viewport, clue_tooltip_font_size(), clue_font().get_instance_id()])
	if clue_overlay_key != key:
		clue_overlay_geometry = ClueOverlay.measure(self, entries)
		clue_overlay_key = key
	clue_tooltip_rect = clue_overlay_geometry.rect
	return clue_overlay_geometry

static func _paper_style() -> StyleBoxFlat:
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = Color("f4efdf")
	style.corner_radius_top_left = 12
	style.corner_radius_bottom_right = 12
	return style
