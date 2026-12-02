extends OptionButton
## Native OptionButton/PopupMenu with shared HZ-B paper and icon resources.
const Controls = preload("res://ui/book_controls.gd")
const Text = preload("res://ui/ui_text.gd")
var paper_transparent: bool = false:
	set(value):
		paper_transparent = value
		if is_inside_tree(): _style()
var ui_scale: float = 1.0:
	set(value):
		if ui_scale == value: return
		ui_scale = value
		get_popup().hide()
		if is_inside_tree(): _style()

func _ready() -> void:
	add_to_group("book-choices")
	_style()
	resized.connect(func() -> void: get_popup().hide())
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree(): get_popup().hide())
	get_viewport().size_changed.connect(func() -> void: get_popup().hide())

func _input(event: InputEvent) -> void:
	# Embedded PopupMenu closes on focus loss, deferred by Godot. The same
	# outside press can reach its parent before that close is applied.
	# Consume only that parent event; native popup selection/closing stays native.
	var popup := get_popup()
	if popup.visible and event is InputEventMouseButton:
		if not Rect2(Vector2(popup.position),Vector2(popup.size)).has_point(event.position):
			get_viewport().set_input_as_handled()

func _style() -> void:
	theme = Theme.new()
	var fs: int = Text.small_size(ui_scale)
	theme.set_font("font", "OptionButton", Text.small_font(fs))
	theme.set_font_size("font_size", "OptionButton", fs)
	# A caller's inherited old font-size override must not outlive a UI change.
	add_theme_font_override("font", Text.small_font(fs))
	add_theme_font_size_override("font_size", fs)
	Controls.styles(theme,"OptionButton",str(name),ui_scale)
	if paper_transparent:
		for state: String in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
			var style: StyleBox = theme.get_stylebox(state,"OptionButton").duplicate()
			style.paper = Color.TRANSPARENT
			if state in ["pressed","hover_pressed"]:
				style.selected = true
				style.selection_underline = false
			elif state == "hover": style.ink = Color("376a60")
			elif state == "disabled": style.ink = Color("8a887d")
			theme.set_stylebox(state,"OptionButton",style)
	theme.set_icon("arrow","OptionButton",Controls.icon("chevron-down",ui_scale))
	theme.set_constant("modulate_arrow","OptionButton",0)
	theme.set_constant("arrow_margin","OptionButton",roundi(10*ui_scale))
	get_popup().theme = Controls.popup_theme(str(name),ui_scale,Text.small_font(fs))
	Controls.scroll_steps(get_popup(),ui_scale)
	get_popup().prefer_native_menu = false

static func dismiss_all(tree: SceneTree) -> void:
	for item: Node in tree.get_nodes_in_group("book-choices"): item.get_popup().hide()
