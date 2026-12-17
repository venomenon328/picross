extends PopupPanel
## Draft controls are separate from the catalog's last valid applied selection.
const Filter = preload("res://model/catalog_filter.gd")
const Choice = preload("res://ui/book_choice.gd")
const BookButton = preload("res://ui/book_button.gd")
const Paper = preload("res://ui/book_style.gd")
const Text = preload("res://ui/ui_text.gd")
const CatalogText = preload("res://ui/catalog_text.gd")
signal submitted(status: String, mode: String, lower: int, upper: int, width: String, height: String, category: String)
signal reset_requested
const AXES := ["category", "status", "mode", "difficulty", "width", "height"]
var draft_category: String
var matching_states: Callable
var empty_stock: bool
var preview: Label
var all_categories: Label
var offers: Dictionary[String, BookButton] = {}
var labels: CatalogText
var captions: Dictionary[Label, String] = {}
var error_key := ""
var status: Choice
var mode_choice: Choice
var lower: Choice
var upper: Choice
var width_input: LineEdit
var height_input: LineEdit
var error: Label
var body: VBoxContainer
var form: GridContainer
var main_labels: Array[Label] = []
var outer: VBoxContainer
var scroller: ScrollContainer
var actions: HBoxContainer
var ui_scale: float = 1.0

func _ready() -> void:
	name = "catalog-filter-panel"
	wrap_controls = true
	outer = VBoxContainer.new()
	add_child(outer)
	scroller = ScrollContainer.new()
	scroller.follow_focus = true
	scroller.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroller.size_flags_vertical = Control.SIZE_EXPAND_FILL
	outer.add_child(scroller)
	body = VBoxContainer.new()
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroller.add_child(body)
	all_categories = _label("filter.all_categories", body)
	all_categories.hide()
	form = GridContainer.new()
	form.columns = 2
	form.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.add_child(form)
	status = _choice("filter.status", labels.filters(), "catalog-filter-Status")
	mode_choice = _choice("filter.mode", _modes(), "catalog-filter-Modus")
	# Shared columns keep each narrow dimension field against the right edge
	# of its difficulty dropdown, with no pixel offsets or stretched inputs.
	var pairs := GridContainer.new()
	pairs.columns = 5
	pairs.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.add_child(pairs)
	main_labels.append(_label("difficulty", pairs))
	var levels := _bounds()
	lower = _choice("filter.from", levels, "catalog-filter-Von", pairs)
	upper = _choice("filter.to", levels, "catalog-filter-Bis", pairs)
	lower.item_selected.connect(func(_index: int) -> void: _bounds_changed(true))
	upper.item_selected.connect(func(_index: int) -> void: _bounds_changed(false))
	main_labels.append(_label("filter.maximum", pairs))
	width_input = _dimension("filter.width", "catalog-filter-Breite", pairs)
	height_input = _dimension("filter.height", "catalog-filter-Höhe", pairs)
	status.item_selected.connect(func(_index: int) -> void: _preview())
	mode_choice.item_selected.connect(func(_index: int) -> void: _preview())
	for axis: String in AXES:
		var offer := BookButton.new()
		offer.action_id = "catalog-relax-" + axis
		offer.pressed.connect(_relax.bind(axis))
		offer.hide()
		body.add_child(offer)
		offers[axis] = offer
	error = Label.new()
	error.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	error.add_theme_color_override("font_color", Color("863c32"))
	error.hide()
	body.add_child(error)
	body.move_child(error,0)
	preview = Label.new()
	preview.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	preview.add_theme_color_override("font_color", Color("293e3d"))
	outer.add_child(preview)
	actions = HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_CENTER
	outer.add_child(actions)
	for spec: Array in [["filter.apply", submit, "catalog-filter-Übernehmen"], ["filter.reset", func() -> void: reset_requested.emit(), "catalog-filter-reset"], ["filter.close", hide, "catalog-filter-Schließen"]]:
		var button := BookButton.new()
		button.set_meta("caption_key", spec[0])
		button.action_id = spec[2]
		button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		button.pressed.connect(spec[1])
		actions.add_child(button)
	refresh_text()
	get_parent().get_viewport().size_changed.connect(hide)

func _modes() -> Array[String]:
	return [labels.resolve("filter.all"), labels.resolve("mode.mono"), labels.resolve("mode.color")]

func _bounds() -> Array[String]:
	var result := labels.levels()
	result.push_front(labels.resolve("filter.unlimited"))
	return result

func _refresh_choice(choice: Choice, key: String, entries: Array[String]) -> void:
	choice.accessibility_name = labels.resolve(key)
	for index: int in range(entries.size()):
		choice.set_item_text(index, entries[index])
	if choice.selected >= 0: choice.text = entries[choice.selected]

func refresh_text() -> void:
	for label: Label in captions: label.text = labels.resolve(captions[label])
	_refresh_choice(status, "filter.status", labels.filters())
	_refresh_choice(mode_choice, "filter.mode", _modes())
	_refresh_choice(lower, "filter.lower", _bounds())
	_refresh_choice(upper, "filter.upper", _bounds())
	width_input.accessibility_name = labels.resolve("filter.width_hint")
	height_input.accessibility_name = labels.resolve("filter.height_hint")
	for field: LineEdit in [width_input, height_input]:
		field.placeholder_text = labels.resolve("filter.all")
	for button: BookButton in actions.get_children():
		button.text = labels.resolve(button.get_meta("caption_key"))
		button.accessibility_name = button.text
	actions.get_child(1).tooltip_text = labels.resolve("filter.reset_tip")
	if not error_key.is_empty(): error.text = labels.resolve(error_key)
	if visible:
		_preview()
		_measure()

func _label(title: String, parent: Container) -> Label:
	var label := Label.new()
	captions[label] = title
	label.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	parent.add_child(label)
	return label

func _choice(title: String, entries: Array, identifier: String, parent: Container = null) -> Choice:
	if parent == null: parent = form
	var label := _label(title, parent)
	if parent == form: main_labels.append(label)
	var choice := Choice.new()
	choice.name = identifier
	choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	choice.fit_to_longest_item = false
	for title_text: String in entries: choice.add_item(title_text)
	parent.add_child(choice)
	return choice

func _dimension(title: String, identifier: String, parent: Container) -> LineEdit:
	_label(title, parent)
	var field := LineEdit.new()
	field.name = identifier
	field.max_length = 2
	field.add_theme_constant_override("minimum_character_width", 2)
	field.add_theme_color_override("font_color", Color("293e3d"))
	field.add_theme_color_override("font_placeholder_color", Color("64685f"))
	field.add_theme_color_override("caret_color", Color("293e3d"))
	field.add_theme_color_override("selection_color", Color("b4c6b5"))
	field.add_theme_color_override("font_selected_color", Color("293e3d"))
	field.size_flags_horizontal = Control.SIZE_SHRINK_END
	field.text_changed.connect(func(_value: String) -> void: _preview())
	field.text_submitted.connect(func(_value: String) -> void: submit())
	parent.add_child(field)
	return field

func open(selection: Dictionary, anchor: Rect2, scale: float, evaluate: Callable, empty: bool) -> void:
	matching_states = evaluate
	empty_stock = empty
	draft_category = selection.category
	all_categories.hide()
	ui_scale = scale
	status.select(Filter.STATUSES.find(selection.status))
	mode_choice.select(Filter.MODES.find(selection.mode))
	lower.select(selection.lower)
	upper.select(selection.upper)
	width_input.text = "" if selection.width == 0 else str(selection.width)
	height_input.text = "" if selection.height == 0 else str(selection.height)
	_bounds_changed(true)
	scroller.scroll_vertical = 0
	var fs: int = Text.small_size(scale)
	var paper := Paper.make("catalog/filter-panel",scale,Color("fff8e8"))
	paper.set_content_margin_all(14*scale)
	paper.opaque_bounds = true
	add_theme_stylebox_override("panel", paper)
	for node: Node in find_children("*", "Control", true, false):
		if node is Label or node is LineEdit:
			node.add_theme_font_override("font", Text.small_font(fs))
			node.add_theme_font_size_override("font_size", fs)
		if node is Choice:
			node.ui_scale = scale
			node.custom_minimum_size = Vector2(140 if node in [lower,upper] else 170,44)*scale
		if node is BookButton:
			node.ui_scale = scale
			node.custom_minimum_size = Vector2(120,44)*scale
		if node is BoxContainer: node.add_theme_constant_override("separation",roundi(8*scale))
		if node is GridContainer:
			node.add_theme_constant_override("h_separation",roundi(8*scale))
			node.add_theme_constant_override("v_separation",roundi(8*scale))
		if node is LineEdit:
			node.custom_minimum_size = Vector2(60,44)*scale
			for state: String in ["normal","focus","read_only"]:
				var frame := Paper.make("catalog/filter-input/"+state,scale,Color("fff8e8"))
				frame.content_margin_left = 12*scale
				frame.content_margin_right = 12*scale
				frame.content_margin_top = 6*scale
				frame.content_margin_bottom = 6*scale
				if state == "focus":
					frame.focus = true
					frame.paper = Color.TRANSPARENT
					frame.ink = Color("376a60")
				node.add_theme_stylebox_override(state,frame)
	_measure()
	var viewport_size := Vector2i(get_parent().get_viewport().get_visible_rect().size)
	position = Vector2i(clampi(roundi(anchor.position.x),16,viewport_size.x-size.x-16),clampi(roundi(anchor.end.y+8*scale),16,viewport_size.y-size.y-16))
	popup()
	status.grab_focus()

func _measure() -> void:
	var fs := Text.small_size(ui_scale)
	var label_width: float = 0
	for label: Label in main_labels: label_width = maxf(label_width,Text.width(Text.small_font(fs),label.text,fs))
	for label: Label in main_labels: label.custom_minimum_size.x = ceilf(label_width)
	min_size = Vector2i.ZERO
	_fit_content()

func _fit_content() -> void:
	var viewport_size := Vector2i(get_parent().get_viewport().get_visible_rect().size)
	var frame: float = 28*ui_scale
	var panel_width: int = mini(roundi(540*ui_scale),viewport_size.x-32)
	var button_width: int = floori((panel_width-frame-2*actions.get_theme_constant("separation"))/3.0)
	for button: Control in actions.get_children(): button.custom_minimum_size.x = button_width
	var footer := (actions.get_combined_minimum_size().y + preview.get_combined_minimum_size().y
			+ 2*outer.get_theme_constant("separation") + frame)
	var content_height: float = body.get_combined_minimum_size().y
	var panel_height: int = mini(ceili(content_height+footer),maxi(1,viewport_size.y-32))
	scroller.custom_minimum_size = Vector2(0,maxf(1,panel_height-footer))
	size = Vector2i(panel_width,panel_height)
	position.y = clampi(position.y,16,maxi(16,viewport_size.y-size.y-16))

func _bounds_changed(changed_lower: bool) -> void:
	# The changed endpoint wins. The opposite endpoint follows if necessary;
	# each menu keeps only compatible levels selectable, including equality.
	if lower.selected > 0 and upper.selected > 0 and lower.selected > upper.selected:
		if changed_lower: upper.select(lower.selected)
		else: lower.select(upper.selected)
	for index: int in range(1,6):
		lower.set_item_disabled(index,upper.selected > 0 and index > upper.selected)
		upper.set_item_disabled(index,lower.selected > 0 and index < lower.selected)
	_preview()

func _validate() -> Dictionary:
	return Filter.validate(draft_category, Filter.STATUSES[status.selected], Filter.MODES[mode_choice.selected],
			lower.selected, upper.selected, width_input.text, height_input.text)

func _preview() -> void:
	var result := _validate()
	if result.has("error"):
		invalid(result.error)
		return
	error_key = ""
	error.hide()
	actions.get_child(0).disabled = false
	var suggestions := {}
	if empty_stock:
		preview.text = labels.resolve("empty.stock")
	else:
		var selection: Dictionary = result.selection
		var count: int = matching_states.call(selection).size()
		preview.text = labels.resolve("filter.matches", {"count":count})
		if count == 0: suggestions = _suggestions(selection)
	for axis: String in AXES:
		var offer := offers[axis]
		offer.visible = suggestions.has(axis)
		if offer.visible:
			offer.text = labels.resolve("filter.relax." + axis, {"count":suggestions[axis]})
			offer.accessibility_name = offer.text
	preview.accessibility_name = preview.text
	if visible: _fit_content()

func _suggestions(selection: Dictionary) -> Dictionary:
	var counts := {}
	for axis: String in AXES:
		var alternative := selection.duplicate()
		if axis == "difficulty":
			alternative.lower = 0
			alternative.upper = 0
		else:
			alternative[axis] = Filter.DEFAULTS[axis]
		if alternative == selection: continue
		var count: int = matching_states.call(alternative).size()
		if count > 0: counts[axis] = count
	return counts

func _relax(axis: String) -> void:
	if not visible or not offers[axis].visible: return
	match axis:
		"category":
			draft_category = ""
			all_categories.show()
			scroller.scroll_vertical = 0
		"status": status.select(0)
		"mode": mode_choice.select(0)
		"difficulty":
			lower.select(0)
			upper.select(0)
		"width": width_input.text = ""
		"height": height_input.text = ""
	_bounds_changed(true)
	actions.get_child(0).grab_focus()

func submit() -> void:
	if not visible: return
	submitted.emit(Filter.STATUSES[status.selected], Filter.MODES[mode_choice.selected],
			lower.selected, upper.selected, width_input.text, height_input.text, draft_category)

func invalid(key: String) -> void:
	for offer: BookButton in offers.values(): offer.hide()
	preview.text = ""
	preview.accessibility_name = ""
	actions.get_child(0).disabled = true
	error_key = key
	error.text = labels.resolve(key)
	error.show()
	if visible: _reveal_error.call_deferred()

func _reveal_error() -> void:
	# The newly wrapped error changes the container range during its next sort.
	await get_tree().process_frame
	if visible and error.visible:
		_fit_content()
		scroller.ensure_control_visible(error)
