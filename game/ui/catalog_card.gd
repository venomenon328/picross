extends "res://ui/book_button.gd"
## KK: content never contributes a minimum to the grid cell or its neighbours.
const CatalogState = preload("res://model/catalog_state.gd")
const CatalogText = preload("res://ui/catalog_text.gd")
const Miniature = preload("res://ui/miniature.gd")
const Reveal = preload("res://ui/reveal.gd")
const MOTIF_FONT = preload("res://art/drawing/BaksoDaging-Regular.ttf")
const LineBreak = preload("res://ui/catalog_line_break.gd")
const Ink = preload("res://ui/catalog_ink.gd")
const Tip = preload("res://ui/catalog_tip.gd")
const Difficulty = preload("res://model/catalog_difficulty.gd")
const PerformanceStars = preload("res://ui/performance_stars.gd")
signal recovery_activated
class CardLabel extends Label:
	# Label otherwise offers its clipped text as a replacement tooltip.
	func _get_tooltip(_at_position: Vector2) -> String: return ""
var caption: Label
var facts: CatalogState
var laid_out_title: String
var original_title: String
var detail: Label
var sheet_number: String
var note: Label
var stars: PerformanceStars
var preview: Miniature
var picture: Reveal
var reset: Button
var diagnosis: Label
var recovery: ScrollContainer
var recovery_content: VBoxContainer
var repair: Button
var repair_label: Label
var image_area: Rect2
var label_area: Rect2
var unknown: Ink
var paper: Ink
var mode_icon: Ink
var labels: CatalogText
var status_labels: Array[String] = []
var status_icon: Ink
var dimensions: Label
var difficulty: Label
var difficulty_icon: Ink
var mode_tip: Tip
var recovery_armed: bool = false
var recovery_press_position: Vector2 = Vector2.ZERO
var recovery_press_scroll: int = 0
var small_text_size: int = UiText.SMALL_SIZE
var side_by_side: bool = false
var text_width_budget: float = 0
var side_width_budget: float = 0
var styled_ui_scale: float = 0

func _make_custom_tooltip(_for_text: String) -> Object:
	# BookButton's custom factory also runs for empty native tooltip text.
	# The card has no popup at all; its reset child keeps the shared factory.
	return null

func _ready() -> void:
	super._ready()
	if labels == null: labels = CatalogText.new()
	status_labels = labels.statuses()
	clip_contents = true
	resized.connect(layout_content)

func configure(title: String, meta: String, number: String) -> void:
	# No hidden native Button text: it otherwise contributes its font minimum.
	text = ""
	tooltip_text = ""
	original_title = title
	sheet_number = number
	caption = label(title, 20, false)
	caption.accessibility_name = original_title
	caption.add_theme_font_override("font", MOTIF_FONT)
	caption.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	caption.add_theme_constant_override("line_spacing",3)
	caption.max_lines_visible = 2
	# Original Bakso's U+2026 glyph is a letter. An unsupported noncharacter
	# selects Godot's native three-period ellipsis fallback, preserving bytes.
	caption.ellipsis_char = "\uFFFF"
	detail = label(meta, small_text_size)
	detail.max_lines_visible = 2
	paper = Ink.new()
	paper.kind = "paper"
	add_child(paper)
	dimensions = label("", small_text_size, false)
	difficulty = label("", small_text_size, false)
	difficulty_icon = Ink.new()
	difficulty_icon.kind = "difficulty"
	add_child(difficulty_icon)
	mode_tip = Tip.new()
	add_child(mode_tip)
	mode_icon = Ink.new()
	mode_tip.add_child(mode_icon)
	status_icon = Ink.new()
	add_child(status_icon)
	note = label("", small_text_size, false)
	stars = PerformanceStars.new()
	stars.hide()
	add_child(stars)
	unknown = Ink.new()
	add_child(unknown)
	preview = Miniature.new()
	preview.draw_frame = false
	preview.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(preview)
	picture = Reveal.new()
	picture.paired = false
	picture.fit_available = true
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(picture)
	# Long filesystem diagnostics remain readable by scrolling within the image
	# area, never by adding a variable strip beneath the grid cell.
	recovery = ScrollContainer.new()
	recovery.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	# The scroll view owns wheel/scrollbar events. Plain left clicks on its
	# noninteractive text are relayed explicitly; repair buttons remain isolated.
	recovery.mouse_filter = Control.MOUSE_FILTER_STOP
	recovery.gui_input.connect(_recovery_input)
	add_child(recovery)
	recovery_content = VBoxContainer.new()
	recovery_content.mouse_filter = Control.MOUSE_FILTER_PASS
	recovery_content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	recovery.add_child(recovery_content)
	diagnosis = Label.new()
	diagnosis.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	diagnosis.mouse_filter = Control.MOUSE_FILTER_IGNORE
	recovery_content.add_child(diagnosis)

func _recovery_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mouse: InputEventMouseButton = event
		if mouse.button_index != MOUSE_BUTTON_LEFT:
			# A wheel gesture is not a neutral click, even when reverse scrolling
			# returns to the original offset before the held left button is released.
			recovery_armed = false
			return
		if mouse.pressed:
			recovery_armed = true
			recovery_press_position = mouse.position
			recovery_press_scroll = recovery.scroll_vertical
		else:
			var can_open: bool = recovery_armed and not disabled and recovery.visible and Rect2(Vector2.ZERO,recovery.size).has_point(mouse.position) and recovery_press_position.distance_to(mouse.position) <= 8.0*ui_scale and recovery.scroll_vertical == recovery_press_scroll
			recovery_armed = false
			if can_open: recovery_activated.emit()
	elif event is InputEventMouseMotion and recovery_armed:
		var motion: InputEventMouseMotion = event
		if recovery_press_position.distance_to(motion.position) > 8.0*ui_scale: recovery_armed = false

func label(value: String, font_size: int, wrap: bool = true) -> Label:
	var result: Label = CardLabel.new()
	result.text = value
	result.clip_text = true
	result.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART if wrap else TextServer.AUTOWRAP_OFF
	result.mouse_filter = Control.MOUSE_FILTER_IGNORE
	result.set_meta("base_font", font_size)
	add_child(result)
	return result

func set_diagnosis(message: String, state: CatalogState) -> void:
	facts = state
	recovery_armed = false
	diagnosis.text = message
	recovery.visible = not message.is_empty()
	# A fresh replay still owns its reveal, regardless of the current status label.
	var available := not recovery.visible and not disabled
	picture.visible = available and not picture.payload.is_empty()
	preview.visible = available and not picture.visible and state.attempt == "started"
	unknown.visible = available and not picture.visible and state.attempt == "new"
	status_icon.kind = state.status
	status_icon.queue_redraw()
	if reset != null:
		reset.visible = state.reset_allowed
		reset.focus_mode = Control.FOCUS_ALL if reset.visible else Control.FOCUS_NONE
	layout_content()

func set_metadata(width: int, height: int, colored: bool, assessment: Variant) -> void:
	dimensions.text = "%d × %d" % [width, height]
	mode_icon.kind = "color" if colored else "mono"
	mode_tip.tooltip_text = labels.resolve("tip." + mode_icon.kind)
	mode_tip.accessibility_name = mode_tip.tooltip_text
	difficulty.text = labels.resolve("level.unrated" if assessment == null else "level." + str(assessment.level).to_lower())
	difficulty_icon.ink_color = Color("85857f") if assessment == null else Difficulty.accent(assessment)
	difficulty_icon.queue_redraw()
	mode_icon.queue_redraw()

func add_repair(button: Button, value: String) -> void:
	repair = button
	# The native button owns input/focus; a passive wrapping caption prevents
	# its one-line minimum from widening the fixed diagnostic/image column.
	repair_label = label(value,small_text_size,false)
	set_repair_caption(value)
	repair_label.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING
	repair_label.reparent(repair)
	repair_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	repair_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	repair_label.max_lines_visible = -1
	repair.resized.connect(_layout_repair)

func set_repair_caption(value: String) -> void:
	repair.set_meta("caption", value)
	repair_label.accessibility_name = value

func _layout_repair() -> void:
	if repair_label == null: return
	var u: float = ui_scale
	var text_width: float = maxf(1,repair.size.x-8*u)
	var pixels: int = roundi(small_text_size*u)
	UiText.small_label(repair_label,pixels,u)
	var lines: PackedStringArray = LineBreak.new(repair_label, text_width).lines(str(repair.get_meta("caption")))
	repair_label.text = "\n".join(lines)
	var height: float = maxf(roundf(44*u),UiText.label_height(repair_label,pixels,lines.size())+8*u)
	repair.custom_minimum_size = Vector2(0,height)
	repair_label.position = Vector2(4,4)*u
	repair_label.size = Vector2(text_width,height-8*u)

func metadata_widths(u: float) -> Vector2:
	var pixels: int = roundi(small_text_size*u)
	# New cards are measured before their first scaled layout. Derive the
	# requested role's padding here instead of reading a stale UI100 override.
	var margins: float = UiText.label_style(u).get_minimum_size().x
	var font: Font = UiText.small_font(pixels)
	var longest: float = UiText.width(font, labels.resolve("level.unrated"), pixels) + margins
	for value: String in labels.levels():
		longest = maxf(longest, UiText.width(font, value, pixels) + margins)
	return Vector2(UiText.dimensions_width(pixels) + margins, ceilf(longest))

func minimum_card_width(u: float) -> float:
	# Insets, strip padding, two gaps, circle plus gap, and the visible mode
	# drawing are reserved in addition to the measured, unabridged text.
	var measured: Vector2 = metadata_widths(u)
	return ceilf(maxf(20*u+14*u+measured.x+measured.y+20*u+20*u+34*u,2*roundf(10*u)+text_width_budget))

func _two_line_width(value: String, font: Font, pixels: int, u: float) -> float:
	# Measure the same adaptive word wrapping as Label. The complete category
	# fits its two reserved lines; motif titles retain their existing ellipsis.
	var low: int = 1
	var high: int = ceili(UiText.width(font,value,pixels))
	while low < high:
		var middle: int = (low+high)/2
		var paragraph := TextParagraph.new()
		paragraph.width = middle
		paragraph.break_flags = TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE
		paragraph.add_string(value,font,pixels)
		if paragraph.get_line_count() <= 2: high = middle
		else: low = middle+1
	return high + UiText.label_style(u).get_minimum_size().x + 2*u

func minimum_text_width(u: float, categories: Array[String], leaves: Array[String]) -> float:
	var pixels: int = roundi(small_text_size*u)
	var font: Font = UiText.small_font(pixels)
	var margin: float = UiText.label_style(u).get_minimum_size().x
	var status_width: float = 0
	for value: String in status_labels:
		status_width = maxf(status_width,UiText.width(font,value,pixels)+margin)
	var text_width: float = 0
	for number: String in leaves:
		# Keep the established fit boundary. The former sheet suffix's
		# reservation now also accommodates the stars after the status.
		text_width = maxf(text_width,20*u+status_width+4*u+UiText.width(font,"· "+number,pixels)+margin)
		text_width = maxf(text_width,UiText.width(MOTIF_FONT,number,roundi(20*u))+44*u+8*u)
	for value: String in categories:
		text_width = maxf(text_width,_two_line_width(value,font,pixels,u))
	return ceilf(text_width)

func layout_content() -> void:
	if caption == null: return
	var u: float = ui_scale
	var inset: float = roundf(10*u)
	var gap: float = roundf(8*u)
	var hit: float = roundf(44*u)
	# Reflow changes geometry, not typefaces. Replacing identical label styles
	# at every resize invalidates their layout again; refresh only on UI change.
	var scale_changed: bool = styled_ui_scale != u
	if scale_changed:
		styled_ui_scale = u
		for control: Label in [caption, detail, note, dimensions, difficulty]:
			control.add_theme_font_size_override("font_size", roundi(float(control.get_meta("base_font"))*u))
		for control: Label in [detail, note, dimensions, difficulty]:
			UiText.small_label(control, roundi(small_text_size*u), u)
	mode_tip.ui_scale = u
	var title_height: float = UiText.label_height(caption, roundi(20*u), 2)
	var meta_height: float = UiText.label_height(detail, roundi(small_text_size*u), 2)
	var footer_height: float = UiText.label_height(note, roundi(small_text_size*u))
	var width: float = size.x - 2*inset
	var text_x: float = inset + roundf(112*u) + gap if side_by_side else inset
	var text_width: float = size.x-inset-text_x
	caption.position = Vector2(text_x, inset)
	var caption_width: float = maxf(1, text_width-hit-gap)
	if scale_changed or caption.custom_maximum_size.x != caption_width or laid_out_title != original_title:
		laid_out_title = original_title
		caption.accessibility_name = original_title
		caption.text = "\n".join(LineBreak.new(caption, caption_width).lines(original_title, 2))
	caption.custom_maximum_size = Vector2(caption_width, title_height)
	caption.size = caption.custom_maximum_size
	if reset != null:
		reset.ui_scale = u
		reset.custom_minimum_size = Vector2.ONE*hit
		reset.size = Vector2.ONE*hit
		reset.position = Vector2(size.x-inset-hit, inset)
	detail.position = Vector2(text_x, inset+maxf(title_height,hit)+gap)
	detail.custom_maximum_size = Vector2(text_width, meta_height)
	detail.size = detail.custom_maximum_size
	var status_y: float = detail.position.y+meta_height+gap
	var status_width: float = 0
	for value: String in status_labels:
		status_width = maxf(status_width,UiText.label_width(note,value,roundi(small_text_size*u)))
	status_icon.position = Vector2(text_x,status_y)
	status_icon.size = Vector2(16*u,footer_height)
	status_icon.trailing_text_width = -1
	note.position = Vector2(text_x+20*u,status_y)
	note.size = Vector2(status_width,footer_height)
	note.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	if stars.visible:
		var actual_width := UiText.label_width(note, note.text, roundi(small_text_size*u))
		stars.size = PerformanceStars.row_size(13*u)
		stars.position = Vector2(note.position.x+actual_width+4*u, status_y+(footer_height-stars.size.y)/2)
	var content_end: float = status_y+footer_height
	image_area = Rect2(Vector2(inset,inset if side_by_side else content_end+gap),Vector2(roundf(112*u) if side_by_side else width,roundf(112*u)))
	content_end = maxf(content_end,image_area.end.y)
	unknown.position = image_area.position
	unknown.size = image_area.size
	# The miniature's own regular draw/hit projection stays unchanged. Give it
	# the proportional rectangle, centred in the shared bounded image area.
	var fitted: Vector2 = Vector2(preview.width, preview.height)
	fitted *= minf(image_area.size.x/fitted.x, image_area.size.y/fitted.y)
	preview.position = image_area.position+(image_area.size-fitted)/2
	preview.size = fitted
	picture.position = image_area.position
	picture.size = image_area.size
	recovery.position = image_area.position
	recovery.size = image_area.size
	diagnosis.add_theme_font_size_override("font_size", roundi(14*u))
	diagnosis.custom_maximum_size.x = maxf(1,image_area.size.x-recovery.get_v_scroll_bar().get_combined_minimum_size().x)
	recovery_content.add_theme_constant_override("separation", roundi(6*u))
	if repair != null:
		repair.ui_scale = u
		repair.add_theme_font_override("font", UiText.small_font(UiText.small_size(u)))
		repair.add_theme_font_size_override("font_size", UiText.small_size(u))
		_layout_repair()
	# One passive strip, with identical reservations for every card and state.
	var row_height: float = maxf(36*u,UiText.label_height(difficulty, roundi(small_text_size*u)))
	label_area = Rect2(Vector2(inset,content_end+gap),Vector2(width,row_height+10*u))
	paper.position = label_area.position
	paper.size = label_area.size
	var measured: Vector2 = metadata_widths(u)
	var origin: Vector2 = label_area.position+Vector2(7,5)*u
	dimensions.position = origin
	dimensions.size = Vector2(measured.x,row_height)
	difficulty_icon.position = origin+Vector2(measured.x+10*u,0)
	difficulty_icon.size = Vector2(14*u,row_height)
	difficulty.position = difficulty_icon.position+Vector2(20*u,0)
	difficulty.size = Vector2(measured.y,row_height)
	mode_tip.position = Vector2(label_area.end.x-41*u,origin.y)
	mode_tip.size = Vector2(34*u,row_height)
	mode_icon.size = mode_tip.size
	for control: Label in [dimensions,difficulty,note]: control.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	for drawing: Ink in [paper,mode_icon,status_icon,unknown,difficulty_icon]:
		drawing.ui_scale = u
		drawing.queue_redraw()
	custom_minimum_size.y = label_area.end.y+inset
	preview.queue_redraw()
	picture.queue_redraw()
