extends "res://ui/book_tooltip.gd"
## The common tooltip paper with a picture area. The map owns its lifetime.
const PICTURE := 96.0
var picture: Control
var lines: Array[Label] = []

## `rows` are the visible lines in order. The picture follows an optional title.
func present(title: String, shown: Control, rows: Array[String], stars: Control, scale_value: float, maximum: float) -> void:
	ui_scale = scale_value
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	picture = shown
	var paper := StyleBoxFlat.new()
	paper.bg_color = Color("fffaf0")
	paper.set_content_margin_all(12 * ui_scale)
	add_theme_stylebox_override("panel", paper)
	var column := VBoxContainer.new()
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_theme_constant_override("separation", roundi(5 * ui_scale))
	add_child(column)
	if not title.is_empty(): column.add_child(_line(title, 18, maximum))
	shown.mouse_filter = Control.MOUSE_FILTER_IGNORE
	shown.custom_minimum_size = Vector2.ONE * PICTURE * ui_scale
	shown.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	column.add_child(shown)
	for index: int in rows.size():
		var label := _line(rows[index], 16, maximum)
		if index > 0 or stars == null:
			column.add_child(label)
			continue
		var row := HBoxContainer.new()
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_theme_constant_override("separation", roundi(8 * ui_scale))
		column.add_child(row)
		row.add_child(label)
		stars.custom_minimum_size = stars.row_size(17 * ui_scale)
		stars.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		row.add_child(stars)

func _line(text: String, font_size: int, maximum: float) -> Label:
	var label := Label.new()
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.text = text
	label.add_theme_font_override("font", UiText.font())
	label.add_theme_stylebox_override("normal", UiText.label_style(ui_scale))
	label.add_theme_font_size_override("font_size", roundi(font_size * ui_scale))
	label.add_theme_color_override("font_color", Color("293e3d"))
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.custom_minimum_size.x = minf(UiText.label_width(label, text, roundi(font_size * ui_scale)), maximum)
	lines.append(label)
	return label

## Beside the node when possible, always completely inside the window.
func place(target: Rect2, window: Vector2) -> void:
	size = get_combined_minimum_size()
	var gap := 6 * ui_scale
	var middle := target.get_center() - size / 2
	var inside := Rect2(Vector2.ONE * gap, window - size - Vector2.ONE * 2 * gap)
	for candidate: Vector2 in [Vector2(target.end.x + gap, middle.y), Vector2(target.position.x - gap - size.x, middle.y), Vector2(middle.x, target.position.y - gap - size.y), Vector2(middle.x, target.end.y + gap)]:
		var fitted := candidate.clamp(inside.position, inside.end)
		position = fitted
		if not Rect2(fitted, size).intersects(target): return
