extends Control
## One transient help visit; editorial navigation never touches a game session.
const Example = preload("res://ui/help_example.gd")
const Examples = preload("res://ui/help_examples.gd")
const BookButton = preload("res://ui/help_chapter_button.gd")
const Text = preload("res://ui/ui_text.gd")
const HelpText = preload("res://ui/help_text.gd")
var labels: Dictionary[String, Label] = {}
var tabs: Array[String] = []
var focused_tab: Button
var app: Control
var chapter: int = 0
# A measured paragraph column, independent of the wider diagram area.
class CopyColumn extends Container:
	var maximum: float = 0
	func _get_minimum_size() -> Vector2:
		return Vector2(0,get_child(0).get_combined_minimum_size().y)
	func _notification(what: int) -> void:
		if what == NOTIFICATION_SORT_CHILDREN:
			fit_child_in_rect(get_child(0),Rect2(Vector2.ZERO,Vector2(minf(size.x,maximum),size.y)))

var navigation: Control
var scroll: ScrollContainer
var article: VBoxContainer
var copy_columns: Array[CopyColumn] = []
var compact: bool = false
var ui_scale: float = 1.0
var paragraph_width: float = 0
var layout_size := Vector2.ZERO
var layout_scale: float = 0
var reading_anchor: Dictionary = {}
var restore_frames: int = 0
var advances: Dictionary = {}
var buttons: Array[Button] = []
var chapters: Array[VBoxContainer] = []
var figures: Array[Control] = []
var icons: Array[TextureRect] = []

func configure(owner: Control) -> void:
	app = owner
	mouse_filter = MOUSE_FILTER_PASS
	size_flags_horizontal = SIZE_EXPAND_FILL
	navigation = Control.new()
	add_child(navigation)
	visibility_changed.connect(_update_restoration)
	scroll = ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.mouse_force_pass_scroll_events = false
	scroll.follow_focus = true
	add_child(scroll)
	# Theme propagation updates native scrollbar minima after the scale call.
	scroll.get_v_scroll_bar().minimum_size_changed.connect(layout_content.call_deferred)
	article = VBoxContainer.new()
	article.size_flags_horizontal = SIZE_EXPAND_FILL
	scroll.add_child(article)
	for key: String in HelpText.BLOCKS:
		var block: String = HelpText.BLOCKS[key]
		var asset := block.get_slice(":", 1)
		match block.get_slice(":", 0):
			"tab": add_chapter(key)
			"section":
				chapters.back().add_child(heading(key+".heading"))
				paragraph(chapters.back(), key+".body")
			"legend": legend(chapters.back(), asset, key)
			"caption": figure(chapters.back(), asset, key)
			"repeat": figure(chapters.back(), asset)
			"paragraph": paragraph(chapters.back(), key)
			"action": action(asset, key+".heading", key+".effect")
	choose(0)
	set_process(false)
	set_ui_scale(app.ui_scale)

func add_chapter(key: String) -> void:
	var i := chapters.size()
	var button := BookButton.new()
	tabs.append(key)
	set_tab_text(button, key)
	button.action_id = "help/"+str(i)
	button.name = "chapter-"+str(i)
	button.paper_transparent = true
	button.size_flags_horizontal = SIZE_EXPAND_FILL
	button.focus_mode = FOCUS_ALL
	button.pressed.connect(choose.bind(i))
	button.focus_entered.connect(func() -> void: focused_tab = button)
	navigation.add_child(button)
	buttons.append(button)
	var page := VBoxContainer.new()
	page.name = "help-chapter-"+str(i)
	page.size_flags_horizontal = SIZE_EXPAND_FILL
	article.add_child(page)
	chapters.append(page)

func set_tab_text(button: BookButton, key: String) -> void:
	button.dismiss_tooltip()
	button.text = app.help_text.resolve(key)
	button.accessibility_name = button.text
	button.tooltip_text = button.text
	button.queue_redraw()

func refresh_text() -> void:
	remember_reading()
	for i: int in range(buttons.size()):
		set_tab_text(buttons[i], tabs[i])
	for key: String in labels:
		labels[key].text = app.help_text.resolve(key)
	advances.clear()
	layout_content(true)

func heading(key: String, fs: int = 22) -> Label:
	# Explicit information-heading role, including sizes below label()'s old
	# 26px threshold. No global change to settings or other text roles.
	var item: Label = app.label(app.help_text.resolve(key),26)
	labels[key] = item
	item.add_theme_font_override("font",app.WORK_TITLE_FONT)
	item.set_meta("base_font",fs)
	item.set_meta("help_heading",true)
	item.add_theme_font_size_override("font_size",fs)
	item.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return item

func paragraph(parent: Node, key: String) -> Label:
	var item: Label = app.label(app.help_text.resolve(key),20)
	labels[key] = item
	item.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	item.size_flags_horizontal = SIZE_EXPAND_FILL
	item.mouse_filter = MOUSE_FILTER_IGNORE
	var column := CopyColumn.new()
	column.size_flags_horizontal = SIZE_EXPAND_FILL
	column.mouse_filter = MOUSE_FILTER_IGNORE
	column.add_child(item)
	parent.add_child(column)
	copy_columns.append(column)
	return item

func figure(parent: Node, key: String, caption: String = "") -> Control:
	var group := VBoxContainer.new()
	group.size_flags_horizontal = SIZE_EXPAND_FILL
	parent.add_child(group)
	if not caption.is_empty(): paragraph(group,caption)
	var item := Example.new()
	item.configure(key,Examples.all()[key])
	group.add_child(item)
	figures.append(item)
	return item

func legend(parent: Node, key: String, text: String) -> void:
	var row := HBoxContainer.new()
	row.size_flags_horizontal = SIZE_EXPAND_FILL
	parent.add_child(row)
	figure(row,key)
	# A fixed diagram plus a wrapping text column; never put the caption in
	# the diagram's numeric ink layer or invent a new cell meaning.
	row.get_child(0).size_flags_horizontal = SIZE_SHRINK_BEGIN
	paragraph(row,text)

func action(icon: String, input: String, effect: String) -> void:
	var row := HBoxContainer.new()
	row.size_flags_horizontal = SIZE_EXPAND_FILL
	chapters.back().add_child(row)
	var image := TextureRect.new()
	image.texture = load("res://art/book/"+icon+".svg")
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	image.modulate = BookButton.INK
	image.mouse_filter = MOUSE_FILTER_IGNORE
	row.add_child(image)
	icons.append(image)
	var copy := VBoxContainer.new()
	copy.size_flags_horizontal = SIZE_EXPAND_FILL
	row.add_child(copy)
	copy.add_child(heading(input,19))
	paragraph(copy,effect)

func choose(index: int) -> void:
	chapter = index
	for i: int in range(chapters.size()):
		chapters[i].visible = i == index
		buttons[i].selected = i == index
	reading_anchor = {}
	restore_frames = 0
	set_process(false)
	scroll.scroll_vertical = 0
	# Let the new chapter invalidate the article minimum before updating the range.
	scroll.queue_sort.call_deferred()

func begin_visit() -> void:
	focused_tab = null
	choose(0)

func set_ui_scale(value: float) -> void:
	if value != ui_scale: remember_reading()
	ui_scale = value
	article.add_theme_constant_override("separation",roundi(20*value))
	for button: BookButton in buttons:
		button.ui_scale = value
		button.add_theme_font_size_override("font_size",roundi(20*value))
		button.custom_minimum_size = Vector2(44,44)*value
	for box: Node in find_children("*","BoxContainer",true,false):
		box.add_theme_constant_override("separation",roundi((12 if box is HBoxContainer else 8)*value))
	for page: VBoxContainer in chapters: page.add_theme_constant_override("separation",roundi(14*value))
	for item: Control in figures: item.set_ui_scale(value)
	for icon: TextureRect in icons: icon.custom_minimum_size = Vector2(44,44)*value

	layout_content()

func remember_reading() -> void:
	if not reading_anchor.is_empty() or chapters.is_empty(): return
	var offset: float = scroll.scroll_vertical
	if offset <= 0: return # A newly shown chapter may still have overlapping initial child positions.
	for item: Control in chapters[chapter].get_children():
		if item.size.y > 0 and item.position.y <= offset:
			reading_anchor = {"item":item,"fraction":(offset-item.position.y)/maxf(1,item.size.y)}

func layout_content(text_changed: bool = false) -> void:
	if scroll == null or size.x <= 0: return
	var changed: bool = text_changed or size != layout_size or ui_scale != layout_scale
	if changed: remember_reading()
	var u: float = ui_scale
	var register_width: float = 44*u
	for button: Button in buttons:
		button.add_theme_font_override("font",Text.font())
		button.add_theme_font_size_override("font_size",roundi(20*u))
		register_width = maxf(register_width,Text.width(button.get_theme_font("font"),button.text,button.get_theme_font_size("font_size"))+24*u)
	# Average advance of the real copy at its actual font size, rather than
	# a window breakpoint or a fixed number of assumed monospace pixels.
	var fs: int = roundi(20*u)
	if not advances.has(fs):
		var sample: String = ""
		for column: CopyColumn in copy_columns: sample += column.get_child(0).text
		advances[fs] = Text.font().get_string_size(sample,HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x/maxi(1,sample.length())
	var advance: float = advances[fs]
	# The upper target leaves room for word-boundary raggedness (usually
	# 60–75 actual characters). Two AA pixels separate register and article.
	paragraph_width = ceilf(75*advance)+4*u
	var diagram_width: float = 0
	for item: Control in figures: diagram_width = maxf(diagram_width,item.get_combined_minimum_size().x)
	var gutter: float = scroll.get_v_scroll_bar().get_combined_minimum_size().x+4*u
	compact = size.x < register_width+34*u+maxf(paragraph_width,diagram_width)+gutter
	var article_x: float = 0
	var article_y: float = 0
	if compact:
		var pen := Vector2.ZERO
		for button: Button in buttons:
			var width: float = maxf(44*u,Text.width(button.get_theme_font("font"),button.text,button.get_theme_font_size("font_size"))+24*u)
			if pen.x > 0 and pen.x+width > size.x:
				pen.x = 0
				pen.y += 48*u
			button.position = pen
			button.size = Vector2(width,44*u)
			pen.x += width+8*u
		article_y = pen.y+56*u
		navigation.size = Vector2(size.x,article_y-8*u)
	else:
		for i: int in range(buttons.size()):
			buttons[i].position = Vector2(0,i*52*u)
			buttons[i].size = Vector2(register_width,44*u)
		navigation.size = Vector2(register_width,4*52*u)
		article_x = register_width+34*u
	var target := Rect2(Vector2(article_x,article_y),Vector2(size.x-article_x,maxf(1,size.y-article_y)))
	if scroll.get_rect() != target and not changed:
		remember_reading()
		changed = true
	scroll.position = target.position
	scroll.size = target.size
	for column: CopyColumn in copy_columns:
		column.maximum = paragraph_width
		column.queue_sort()
	layout_size = size
	layout_scale = u
	if changed:
		restore_frames = 4
		_update_restoration()

func _update_restoration() -> void:
	set_process(restore_frames > 0 and is_visible_in_tree())

func _process(_delta: float) -> void:
	restore_reading()

func restore_reading() -> void:
	# Containers settle over several deferred sorts. Keep a semantic paragraph
	# anchor while width/font changes, even if settings hid the page during the change.
	if restore_frames <= 0 or not is_visible_in_tree(): return
	if not reading_anchor.is_empty():
		var item: Control = reading_anchor.item
		scroll.scroll_vertical = roundi(item.position.y+reading_anchor.fraction*item.size.y)
	restore_frames -= 1
	if restore_frames <= 0:
		reading_anchor = {}
		set_process(false)
