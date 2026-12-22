extends "res://ui/chalkboard_board.gd"
const UiText = preload("res://ui/ui_text.gd")
## Regular full view: one selected renderer, no study lifecycle or persistence.
const Typography = preload("res://ui/clue_typography.gd")
var type_size: int = 1
var type_minimum: float = 1
var slot_pitch: Vector2 = Vector2.ONE
var fit_pitch: Vector2 = Vector2.ONE
var fit_slots: Vector2i = Vector2i.ONE
var next_fit_pitch: Vector2 = Vector2.ONE
var next_fit_slots: Vector2i = Vector2i.ONE
var next_fit_minimum: float = 1
var type_tokens: Dictionary = {}
var type_cache: Dictionary = {}
const Scribble = preload("res://ui/scribble.gd")
const FRAME_MARGIN: float = 1.0 # 0.28 deviation + 0.82 half-width + 1 AA - 1.10 inward
const FIT_EPSILON: float = 0.00001 # Rect2 uses float32 even though the fit cell is scalar.
var composition_shift: Vector2 = Vector2.ZERO
var untranslated_occupied: Rect2
var untranslated_grid: Rect2
var mode: String = "G"
var requested_cell: float = 24.0 # valid desired work step; actual cell size may be fit-limited
var fit_ceiling: float = 24.0
var raw_fit: float = 24.0
var max_hints: Vector2i = Vector2i.ONE
var reserve_slots: Vector2i = Vector2i.ONE
var minimum_slots: Vector2i = Vector2i.ONE
var horizontal_budget: float = 0.0
var horizontal_used: float = 0.0
var vertical_budget: float = 0.0
var vertical_used: float = 0.0
var reserve_cache: Dictionary = {}
var ink_cache: Dictionary = {}
var layout_valid: bool = true
var glyph_risk: bool = false
var layout_key: String = ""
var layout_state: Array = []

func _ready() -> void:
	# Share immutable measurements for this process without retaining script/font
	# resources beyond the SceneTree's lifetime through static dictionaries.
	var tree: SceneTree = get_tree()
	if not tree.has_meta("full_view_measurements"):
		tree.set_meta("full_view_measurements", {"reserves":{},"ink":{}})
	var cache: Dictionary = tree.get_meta("full_view_measurements")
	reserve_cache = cache.reserves
	ink_cache = cache.ink
	super._ready()

func _layout() -> void:
	if session == null or size.x <= 1 or size.y <= 1:
		return
	var key: String = "%d/%s/%s/%s/%s/%s/%s" % [session.get_instance_id(), size, ui_scale, mode, overview, requested_cell, clue_geometry_key()]
	if key == layout_key and layout_state == [view.cell_size, view.center, view.viewport]:
		return
	layout_key = key
	mode = "V" if mode == "V" else "G"
	hand = false
	overview = false
	max_hints = Vector2i.ONE
	for line: Array in session.definition.rows:
		max_hints.x = maxi(max_hints.x, line.size())
	for line: Array in session.definition.columns:
		max_hints.y = maxi(max_hints.y, line.size())
	# Descend measured grade intervals. Hinting/reserve changes need not be
	# monotone: the first feasible interval gives the largest actual cell.
	type_tokens = {"row": {"…": true, "–": true}, "column": {"…": true, "–": true}}
	for axis: String in ["row", "column"]:
		for line: Array in (session.definition.rows if axis == "row" else session.definition.columns):
			for clue: Dictionary in line:
				type_tokens[axis][clue_token(clue)] = true
	var upper: int = floori(minf((size.x-14)/session.player.width, (size.y-14)/session.player.height)*100)
	var candidate: float = maxi(100,upper) / 100.0
	fit_ceiling = 1
	for attempt: int in range(maxi(1,ceili(candidate*4))+1):
		configure_typography(candidate)
		var slots: Vector2i = max_hints if mode == "V" else Vector2i(required_slots("row"), required_slots("column"))
		# Keep this quotient in scalar double precision; Vector2's float32 can
		# round an exact hundredth down and leave a feasible cell unused.
		var width_fit: float = (size.x-slots.x*slot_pitch.x-14)/session.player.width
		var height_fit: float = (size.y-slots.y*slot_pitch.y-14)/session.player.height
		var fit: float = floorf(minf(candidate,minf(width_fit,height_fit))*100+0.000001)/100
		if fit >= type_minimum - FIT_EPSILON:
			fit_ceiling = maxf(1,fit)
			break
		if type_size == 1: break
		candidate = (ceili((type_minimum - FIT_EPSILON)*100)-1)/100.0
	raw_fit = fit_ceiling
	configure_typography(fit_ceiling+0.01)
	next_fit_pitch = slot_pitch
	next_fit_minimum = type_minimum
	next_fit_slots = max_hints if mode == "V" else Vector2i(required_slots("row"), required_slots("column"))
	configure_typography(fit_ceiling)
	fit_pitch = slot_pitch
	fit_slots = max_hints if mode == "V" else Vector2i(required_slots("row"), required_slots("column"))
	view.cell_size = minf(requested_cell, fit_ceiling)
	configure_typography(view.cell_size)
	minimum_slots = max_hints if mode == "V" else Vector2i(required_slots("row"), required_slots("column"))
	reserve_slots = minimum_slots
	book_inset = Vector2(minimum_slots) * slot_pitch + Vector2(6, 6)
	var frame_space: Vector2 = Vector2.ONE * 2.0 * FRAME_MARGIN
	var available: Vector2 = size - book_inset - Vector2(6, 6) - frame_space
	layout_valid = view.cell_size > 4.0 and view.cell_size >= type_minimum - FIT_EPSILON and available.x+0.0001 >= session.player.width*view.cell_size and available.y+0.0001 >= session.player.height*view.cell_size
	book_grid_size = Vector2(session.player.width, session.player.height) * view.cell_size
	# One-way allocation: the displayed capacity never feeds back into fit.
	horizontal_budget = maxf(0.0, available.x - book_grid_size.x)
	horizontal_used = 0.0
	vertical_budget = maxf(0.0, available.y - book_grid_size.y)
	vertical_used = 0.0
	if mode == "G" and layout_valid:
		for axis_index: int in range(2):
			var axis: String = "row" if axis_index == 0 else "column"
			var pitch: float = slot_pitch[axis_index]
			var budget: float = horizontal_budget if axis_index == 0 else vertical_budget
			var offered: int = mini(max_hints[axis_index], minimum_slots[axis_index] + floori((budget + 0.000001) / pitch))
			for capacity: int in range(offered, minimum_slots[axis_index], -1):
				if suitable_slots(axis, capacity):
					reserve_slots[axis_index] = capacity
					break
		horizontal_used = (reserve_slots.x - minimum_slots.x) * slot_pitch.x
		vertical_used = (reserve_slots.y - minimum_slots.y) * slot_pitch.y
		book_inset += Vector2(horizontal_used, vertical_used)
	composition_shift = Vector2.ZERO
	view.configure(Rect2(book_inset, book_grid_size + frame_space), Vector2i(session.player.width, session.player.height))
	view.center = Vector2(view.dimensions) / 2.0
	view.reframe()
	untranslated_grid = view.bounds()
	untranslated_occupied = composition_envelope()
	if layout_valid:
		# Only the remaining space is balanced. Fit and real hint capacity are
		# final already; never introduce slots or shrink the board for symmetry.
		var desired: Vector2 = size / 2.0 - untranslated_occupied.get_center()
		var room: Vector2 = (size - untranslated_occupied.end).max(Vector2.ZERO)
		composition_shift = desired.round().max(Vector2.ZERO).min(room.floor())
		book_inset += composition_shift
		view.configure(Rect2(book_inset, book_grid_size + frame_space), Vector2i(session.player.width, session.player.height))
		view.center = Vector2(view.dimensions) / 2.0
		view.reframe()
	layout_state = [view.cell_size, view.center, view.viewport]
	if marks != null:
		marks.visible = layout_valid
	# Conservative real ink/status extents, including multi-digit columns. This
	# fast warning complements the exhaustive measured overlap test in delivery.
	glyph_risk = false
	var fs: int = clue_font_size()
	for axis: String in ["row", "column"]:
		for line: Array in (session.definition.rows if axis == "row" else session.definition.columns):
			for clue: Dictionary in line:
				var box: Rect2 = glyph_box(clue_token(clue), Vector2.ZERO, fs)
				if (box.size.y if axis == "row" else box.size.x) > view.cell_size or (box.size.x if axis == "row" else box.size.y) > pitch_for(axis):
					glyph_risk = true
	ensure_clue_steps()
	normalize_clue_steps()
	cancel_gesture()
	refresh_clue_hover()

func shared_clue_slot_extent(axis: String, _font: Font, _fs: int) -> float:
	return pitch_for(axis)

func refresh_clue_hover() -> void:
	if not layout_valid:
		# Keep the known physical point so a later valid layout can resolve it
		# without requiring mouse motion; discard only its invalid context.
		hover = Vector2i(-1,-1)
		clue_context_axis = ""
		clue_context_index = -1
		clear_clue_hover()
		if marks != null: marks.sync_cursor()
		return
	super.refresh_clue_hover()
	if marks != null: marks.sync_cursor()

func row_clue_area() -> Rect2:
	var area: Rect2 = super.row_clue_area()
	area.position.x += composition_shift.x
	area.size.x -= composition_shift.x
	return area

func column_clue_area() -> Rect2:
	var area: Rect2 = super.column_clue_area()
	area.position.y += composition_shift.y
	area.size.y -= composition_shift.y
	return area

func composition_envelope() -> Rect2:
	# State-independent ink/status envelope. Complete lines use actual glyphs,
	# never empty slots. Overflow can bring whole glyphs to the clipping edge
	# during continuous reading, so its full travel area belongs to the block.
	var result: Rect2 = view.bounds().grow(FRAME_MARGIN)
	var fs: int = clue_font_size()
	for axis: String in ["row", "column"]:
		var lines: Array = session.definition.rows if axis == "row" else session.definition.columns
		var capacity: int = clue_capacity(axis)
		var area: Rect2 = row_clue_area() if axis == "row" else column_clue_area()
		for index: int in range(lines.size()):
			var entries: Array = clue_entries(lines[index])
			if entries.size() > capacity:
				result = result.merge(area)
				continue
			var layout: Dictionary = ClueLayout.select_window(entries.size(), capacity, 0)
			layout.slot_extent = shared_clue_slot_extent(axis, clue_font(), fs)
			var cross: float = (view.origin.y if axis == "row" else view.origin.x) + (index + 0.5) * view.cell_size
			for unit: Dictionary in layout.units:
				var text: String = str(entries[int(unit.index)].text)
				var width: float = clue_text_font(clue_font(), text).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
				var along: float = clue_slot_center(axis, area, layout, int(unit.slot))
				var baseline: Vector2 = Vector2(along-width/2.0, cross+clue_baseline_offset(fs)) if axis == "row" else Vector2(cross-width/2.0, along+clue_baseline_offset(fs))
				result = result.merge(glyph_box(text, baseline, fs))
	return result

func set_mode(value: String) -> void:
	value = "G" if value == "R" else value
	if not value in ["G", "V"]:
		return
	cancel_gesture()
	mode = value
	hand = false
	viewport_layout_requested.emit()
	_layout()
	view_changed.emit()

func navigation_target(point: Vector2) -> String:
	if mode == "G" and layout_valid:
		var target: String = super.navigation_target(point)
		if target in ["row", "column"]:
			var index: int = navigation_line(point, target)
			if index >= 0 and int(clue_layout(target, index).max_offset) > 0:
				return target
	return ""

func navigate_to(_normalized: Vector2) -> void:
	pass

enum ZoomLimit { NONE, MINIMUM, MAXIMUM, SPACE, LOCKED }
var zoom_allowed: Callable

func zoom_locked() -> bool:
	return session == null or session.completed or help_locked or input_route_owned() or (zoom_allowed.is_valid() and not zoom_allowed.call())

# Read only the finished layout. The wish stays on the step ladder even when
# the last visible increase ends between steps.
func zoom_decision(direction: int) -> Dictionary:
	if not layout_valid or size.x <= 1 or size.y <= 1:
		return {"limit": ZoomLimit.SPACE}
	var current := view.cell_size
	var step := next_zoom_step(current, direction)
	var actual := minf(step, fit_ceiling)
	if (actual - current) * direction > 0 and not is_equal_approx(actual, current):
		return {"limit": ZoomLimit.NONE, "step": step}
	if direction < 0:
		return {"limit": ZoomLimit.MINIMUM}
	return {"limit": ZoomLimit.MAXIMUM if current >= WORK_STEPS.back() else ZoomLimit.SPACE}

func zoom(direction: int, _anchor: Vector2) -> void:
	if zoom_locked(): return
	var decision := zoom_decision(direction)
	if decision.limit != ZoomLimit.NONE: return
	overview = false
	requested_cell = decision.step
	# Reuse the book's actual-hull sidebar correction after a capacity change.
	viewport_layout_requested.emit()
	_layout()
	time_action.emit(AttemptTime.Action.ZOOM)
	view_changed.emit()

func capture_view() -> Dictionary:
	var state: Dictionary = super.capture_view()
	# Schema 1 stores the user's valid work step, never a calculated fractional fit.
	state.zoom = roundi(requested_cell)
	state.overview = false
	state.tool = "erase" if eraser else "fill"
	state.center = [session.player.width / 2.0, session.player.height / 2.0]
	return state

func restore_view(state: Dictionary) -> void:
	# SaveStore validates the ENTIRE legacy save before this presentation mapping.
	var normalized: Dictionary = state.duplicate(true)
	normalized.tool = "fill" if normalized.get("tool") == "hand" else normalized.get("tool", "fill")
	normalized.overview = false
	normalized.center = [session.player.width / 2.0, session.player.height / 2.0]
	requested_cell = float(state.zoom)
	super.restore_view(normalized)
	_layout()

func _gui_input(event: InputEvent) -> void:
	if layout_valid:
		super._gui_input(event)

func pointer_press(point: Vector2, button: MouseButton) -> void:
	if layout_valid:
		super.pointer_press(point, button)

var space_warning: String = preload("res://ui/play_text.gd").DE["layout.board"]

func _draw() -> void:
	if not layout_valid:
		if marks != null:
			marks.hide()
		var font: Font = UiText.font()
		var fs: int = roundi(16 * ui_scale)
		var paragraph := TextParagraph.new()
		paragraph.width = maxf(1, size.x - 24 * ui_scale)
		paragraph.break_flags = TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE
		paragraph.add_string(space_warning, font, fs)
		paragraph.draw(get_canvas_item(), Vector2.ONE * 12 * ui_scale, INK)
		return
	super._draw()
	if marks != null:
		marks.visible = layout_valid

func grid_stroke(start: Vector2, end: Vector2, axis: String, index: int) -> Dictionary:
	var limit: int = session.player.height if axis == "row" else session.player.width
	return Scribble.grid_stroke(start,end,axis,index,limit,view.cell_size,str(session.definition.id),int(session.definition.revision))

func draw_grid_line(start: Vector2, end: Vector2, axis: String, index: int) -> void:
	var line: Dictionary = grid_stroke(start,end,axis,index)
	Scribble.paint(self,line,line.color)

func clue_capacity(axis: String, _available_override: float = -1.0) -> int:
	return reserve_slots.x if axis == "row" else reserve_slots.y

# Full glyph + C1/AA + status-X bounds in the moving direction. Status
# never reduces the geometry; the reserve is stable while solving or zooming.
func token_ink(text: String, axis: String, fs: int) -> Vector2:
	var key: String = "%s/%s/%d/%s" % [text, axis, fs, clue_geometry_key()]
	if ink_cache.has(key):
		return ink_cache[key]
	var width: float = clue_text_font(clue_font(), text).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var box: Rect2 = glyph_box(text, Vector2(-width / 2.0, clue_baseline_offset(fs)), fs)
	var result: Vector2 = Vector2(-box.position.x, box.end.x) if axis == "row" else Vector2(-box.position.y, box.end.y)
	ink_cache[key] = result
	return result

func sequence_units(entries: Array, capacity: int, origin_slot: int, shift: float, axis: String, fs: int, low: float, high: float, ink_bound: Vector2 = Vector2(-1,-1)) -> Dictionary:
	var pitch: float = pitch_for(axis)
	var origin: float = high - capacity * pitch
	var candidates: Array[Dictionary] = []
	if ink_bound.x < 0:
		ink_bound = Vector2.ZERO
		for entry: Dictionary in entries:
			ink_bound = ink_bound.max(token_ink(str(entry.text),axis,fs))
	# Exclude only centers whose measured maximum ink cannot intersect the area.
	# This keeps the exact whole-glyph oracle linear in visible capacity rather
	# than scanning a hundred hidden tokens at every continuous boundary.
	var base: float = origin + (origin_slot+0.5)*pitch + shift
	var first: int = maxi(0,floori((low-ink_bound.y-base)/pitch))
	var last: int = mini(entries.size(),ceili((high+ink_bound.x-base)/pitch)+1)
	for i: int in range(first,last):
		var center: float = origin + (origin_slot + i + 0.5) * pitch + shift
		var ink: Vector2 = token_ink(str(entries[i].text), axis, fs)
		if center - ink.x >= low and center + ink.y <= high:
			candidates.append({"kind": "token", "index": i, "center": center, "before": ink.x, "after": ink.y})
	var prefix: bool = candidates.is_empty() or int(candidates[0].index) > 0
	var suffix: bool = candidates.is_empty() or int(candidates[-1].index) < entries.size() - 1
	var marker: Vector2 = token_ink("…", axis, fs)
	var start: float = origin + 0.5 * pitch
	var finish: float = origin + (capacity - 0.5) * pitch
	var units: Array[Dictionary] = []
	if prefix:
		units.append({"kind": "prefix", "index": -1, "center": start})
	for unit: Dictionary in candidates:
		if prefix and unit.center - unit.before < start + marker.y:
			continue
		if suffix and unit.center + unit.after > finish - marker.x:
			continue
		units.append(unit)
	if suffix:
		units.append({"kind": "suffix", "index": -1, "center": finish})
	return {"units": units, "prefix_hidden": prefix, "suffix_hidden": suffix}

# Visibility changes only at these glyph/area/marker boundaries. Testing both
# sides and each open interval proves the entire continuous drag, not samples.
func sequence_transitions(entries: Array, capacity: int, axis: String, fs: int) -> Array[float]:
	var pitch: float = pitch_for(axis)
	var high: float = capacity * pitch + 6.0
	var maximum: float = (entries.size() - capacity + 1) * pitch
	var start: float = 6.0 + pitch * 0.5
	var finish: float = high - pitch * 0.5
	var marker: Vector2 = token_ink("…", axis, fs)
	var boundaries: Dictionary = {0.0: true, maximum: true}
	for i: int in range(entries.size()):
		var center: float = 6.0 + (capacity - entries.size() + i + 0.5) * pitch
		var ink: Vector2 = token_ink(str(entries[i].text), axis, fs)
		for boundary: float in [ink.x - center, high - ink.y - center, start + marker.y + ink.x - center, start - marker.x - ink.y - center, finish + marker.y + ink.x - center, finish - marker.x - ink.y - center]:
			if boundary > 0.0 and boundary < maximum:
				boundaries[boundary] = true
	var points: Array = boundaries.keys()
	points.sort()
	var result: Array[float] = []
	for i: int in range(points.size()):
		result.append(points[i])
		if i > 0:
			result.append((points[i-1] + points[i]) / 2.0)
	return result

func required_slots(axis: String) -> int:
	var lines: Array = session.definition.rows if axis == "row" else session.definition.columns
	var key: String = "%s/%s/%s/%s/%s" % [JSON.stringify(lines), axis, clue_geometry_key(), type_size, slot_pitch]
	if reserve_cache.has(key):
		return int(reserve_cache[key])
	var maximum: int = max_hints.x if axis == "row" else max_hints.y
	var chosen: int = maximum
	for capacity: int in range(mini(maximum, 5), maximum + 1):
		if suitable_slots(axis, capacity):
			chosen = capacity
			break
	reserve_cache[key] = chosen
	return chosen

func suitable_slots(axis: String, capacity: int) -> bool:
	var lines: Array = session.definition.rows if axis == "row" else session.definition.columns
	var minimum_key: String = "%s/%s/%s/%s/%s" % [JSON.stringify(lines),axis,clue_geometry_key(),type_size,slot_pitch]
	if reserve_cache.has(minimum_key) and capacity >= int(reserve_cache[minimum_key]):
		# Increasing capacity moves the prefix marker outward, keeps the suffix
		# edge fixed and shortens the shift interval. Every previously whole
		# token remains whole; a proven minimum therefore proves all supersets.
		return true
	var key: String = "safe/%s/%s/%s/%d/%s/%s" % [JSON.stringify(lines), axis, clue_geometry_key(), capacity, type_size, slot_pitch]
	if reserve_cache.has(key):
		return bool(reserve_cache[key])
	var suitable: bool = true
	var seen: Dictionary = {}
	for line: Array in lines:
		if line.size() <= capacity:
			continue
		var entries: Array = clue_entries(line)
		# Ink bounds depend on tokens, not color or row identity. Large stress
		# sheets repeat the same sequence on many lines; prove it once.
		var tokens: String = str(entries.map(func(entry: Dictionary) -> String: return entry.text))
		if seen.has(tokens):
			continue
		seen[tokens] = true
		for fs: int in [type_size]:
			var ink_bound: Vector2 = Vector2.ZERO
			for entry: Dictionary in entries:
				ink_bound = ink_bound.max(token_ink(str(entry.text),axis,fs))
			for shift: float in sequence_transitions(entries, capacity, axis, fs):
				var drawn: Array = sequence_units(entries, capacity, capacity - entries.size(), shift, axis, fs, 0.0, capacity * pitch_for(axis) + 6.0, ink_bound).units
				if drawn.filter(func(unit: Dictionary) -> bool: return unit.kind == "token").size() < mini(5, line.size()):
					suitable = false
					break
			if not suitable: break
		if not suitable: break
	reserve_cache[key] = suitable
	return suitable

func visual_hint_units(axis: String, index: int) -> Dictionary:
	var layout: Dictionary = visible_clue_layout(axis, index)
	if is_zero_approx(float(layout.visual_shift)):
		return super.visual_hint_units(axis, index)
	var area: Rect2 = row_clue_area() if axis == "row" else column_clue_area()
	return sequence_units(layout.entries, int(layout.slot_count), int(layout.token_slot) - int(layout.start), float(layout.visual_shift), axis, clue_font_size(), area.position.x if axis == "row" else area.position.y, area.end.x if axis == "row" else area.end.y)

func _draw_row_hint(index: int, py: float, font: Font, fs: int) -> void:
	draw_hint_units("row", index, py, font, fs)

func _draw_column_hint(index: int, px: float, font: Font, fs: int) -> void:
	draw_hint_units("column", index, px, font, fs)

func draw_hint_units(axis: String, index: int, cross: float, font: Font, fs: int) -> void:
	var layout: Dictionary = visible_clue_layout(axis, index)
	for unit: Dictionary in visual_hint_units(axis, index).units:
		var text: String = "…" if unit.kind != "token" else str(layout.entries[int(unit.index)].text)
		var color: Color = ACCENT if unit.kind != "token" else Color(layout.entries[int(unit.index)].color)
		var baseline := hint_baseline(axis, cross, unit.center, text, fs)
		draw_clue_number(font, baseline, text, fs, color, clue_status(axis, index, int(unit.index)), clue_identity(axis, index, int(unit.index)))

func hint_baseline(axis: String, cross: float, center: float, text: String, fs: int) -> Vector2:
	var width := clue_text_font(clue_font(), text).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var point := Vector2(center, cross) if axis == "row" else Vector2(cross, center)
	return point + Vector2(-width / 2.0, clue_baseline_offset(fs))

func pick_color_at(point: Vector2) -> int:
	var axis := clue_source(point)
	if axis.is_empty(): return super.pick_color_at(point)
	var line := navigation_line(point, axis)
	var clues: Array = session.definition.rows[line] if axis == "row" else session.definition.columns[line]
	var cell_center := view.cell_rect(Vector2i(line, line)).get_center()
	var cross := cell_center.y if axis == "row" else cell_center.x
	if cross < (view.viewport.position.y if axis == "row" else view.viewport.position.x) or cross > (view.viewport.end.y if axis == "row" else view.viewport.end.x):
		return -1
	var fs := clue_font_size()
	for unit: Dictionary in visual_hint_units(axis, line).units:
		if unit.kind != "token" or int(unit.index) >= clues.size(): continue
		var clue: Dictionary = clues[unit.index]
		var text := clue_token(clue)
		if glyph_box(text, hint_baseline(axis, cross, unit.center, text, fs), fs).has_point(point):
			return int(clue.color)
	return -1

func glyph_box(text: String, baseline: Vector2, fs: int) -> Rect2:
	var result: Rect2 = Typography.envelope(text, fs, ui_scale, uses_colored_clues())
	var width: float = clue_text_font(clue_font(), text).get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	result.position += baseline + Vector2(width / 2.0, -clue_baseline_offset(fs))
	return result

func clue_font() -> Font:
	return Typography.selected()

func clue_text_font(_font: Font, text: String) -> Font:
	return Typography.text_font(text)

func clue_font_size() -> int:
	return type_size

## Grade of the current cell size, 0 without a valid layout. A hidden board is
## fitted again only on return, so measure a changed UI scale without touching it.
func current_cell_grade() -> int:
	if session == null or not layout_valid or not layout_key.begins_with("%d/" % session.get_instance_id()):
		return 0
	var kept: Array = [type_size, type_minimum, slot_pitch]
	configure_typography(view.cell_size)
	var grade: int = type_size
	type_size = kept[0]
	type_minimum = kept[1]
	slot_pitch = kept[2]
	return grade

func clue_baseline_offset(fs: int) -> float:
	return Typography.baseline(fs)

func clue_vertical_extents(fs: int) -> Vector2:
	var bounds: Vector2 = Typography.vertical(fs)
	return Vector2(-bounds.x - Typography.baseline(fs), bounds.y + Typography.baseline(fs))

func clue_tooltip_font_size() -> int:
	return Fonts.pixel_size(roundi(16 * ui_scale))

func pitch_for(axis: String) -> float:
	return slot_pitch.x if axis == "row" else slot_pitch.y

func clue_geometry_key() -> String:
	return Typography.geometry_key(ui_scale, uses_colored_clues())

func within_cell(box: Rect2, axis: String, limit: float) -> bool:
	var tolerance: float = limit + FIT_EPSILON
	return 2.0 * maxf(-box.position.y, box.end.y) <= tolerance and (axis == "row" or 2.0 * maxf(-box.position.x, box.end.x) <= tolerance)

func configure_typography(cell: float) -> void:
	var key: String = "%s/%s/%s" % [type_tokens, cell, clue_geometry_key()]
	if type_cache.has(key):
		type_size = type_cache[key].fs
		type_minimum = type_cache[key].minimum
		slot_pitch = type_cache[key].pitch
		return
	# The search scales with the available cell, without a fixed font cap.
	var padding: float = 2.0 * ui_scale
	var limit: float = maxf(1, cell - padding)
	var colored: bool = uses_colored_clues()
	type_size = 1
	for fs: int in range(maxi(1, ceili(cell * 4.0)), 0, -1):
		var fits: bool = true
		# HS measures the actual glyph/X envelope on both native and web paths.
		# The former advance-width strike is no longer a valid lower bound.
		for axis: String in ["row", "column"]:
			for text: String in type_tokens[axis]:
				if colored and text.is_valid_int():
					# The fill bitmap itself is a lower bound for the complete
					# envelope, so oversized grades need no silhouette atlases.
					var fill: Rect2 = Typography.ink(text, fs, null, true)
					fill.position += Typography.centered_origin(text, fs)
					if not within_cell(fill, axis, limit):
						fits = false
						break
				var box: Rect2 = Typography.envelope(text, fs, ui_scale, colored)
				if not within_cell(box, axis, limit):
					fits = false
					break
			if not fits: break
		if fits:
			type_size = fs
			break
	slot_pitch = Vector2.ZERO
	type_minimum = 0
	for axis: String in ["row", "column"]:
		for text: String in type_tokens[axis]:
			var box: Rect2 = Typography.envelope(text, type_size, ui_scale, uses_colored_clues())
			type_minimum = maxf(type_minimum,2.0*maxf(-box.position.y,box.end.y)+padding)
			if axis == "column": type_minimum = maxf(type_minimum,2.0*maxf(-box.position.x,box.end.x)+padding)
			if axis == "row":
				slot_pitch.x = maxf(slot_pitch.x, 2.0 * maxf(-box.position.x, box.end.x) + padding)
			else:
				slot_pitch.y = maxf(slot_pitch.y, 2.0 * maxf(-box.position.y, box.end.y) + padding)
	slot_pitch = slot_pitch.ceil()
	# Geometry caches are transient and bounded across zoom/resize/session changes.
	if type_cache.size() >= 128: type_cache.clear()
	if reserve_cache.size() >= 512: reserve_cache.clear()
	if ink_cache.size() >= 2048: ink_cache.clear()
	type_cache[key] = {"fs":type_size, "minimum":type_minimum, "pitch":slot_pitch}
