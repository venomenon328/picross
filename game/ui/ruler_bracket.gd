extends Node2D
## Passive overlay. Redraw only when the measured cells or axis change.
const GridView = preload("res://ui/grid_view.gd")
const Scribble = preload("res://ui/scribble.gd")
var segments: Array[PackedVector2Array] = []
var stroke_width: float = 1.0

func _ready() -> void:
	hide()

func update_span(view: GridView, start: Vector2i, end: Vector2i, horizontal: bool) -> void:
	var first: Rect2 = view.cell_rect(start.min(end))
	var last: Rect2 = view.cell_rect(start.max(end))
	var visible_grid: Rect2 = view.visible_bounds()
	var along: int = 0 if horizontal else 1
	var across: int = 1 - along
	var inset: float = clampf(view.cell_size * 0.11, 0.6, 2.4)
	var edge: float = first.position[across] + inset
	var low: float = maxf(first.position[along], visible_grid.position[along])
	var high: float = minf(last.end[along], visible_grid.end[along])
	segments.clear()
	if edge >= visible_grid.position[across] and edge < visible_grid.end[across] and high > low:
		var a: Vector2 = first.position
		a[along] = low
		a[across] = edge
		var b: Vector2 = a
		b[along] = high
		var tick: Vector2 = Vector2.ZERO
		tick[across] = minf(minf(5.5, view.cell_size * 0.29), visible_grid.end[across] - edge)
		var wobble: float = minf(0.35, view.cell_size * 0.035)
		var line: Dictionary = Scribble.stroke(a, b, "ruler", wobble, 1.0, maxi(2, ceili((high - low) / 18.0)))
		segments.append(line.points)
		if low == first.position[along]:
			segments.append(PackedVector2Array([a, a + tick]))
		if high == last.end[along]:
			segments.append(PackedVector2Array([b, b + tick]))
	stroke_width = clampf(view.cell_size * 0.067, 0.85, 1.45)
	show()
	queue_redraw()

func _draw() -> void:
	for segment: PackedVector2Array in segments:
		draw_polyline(segment, Color("fffaf0"), stroke_width + 1.3, true)
	for segment: PackedVector2Array in segments:
		draw_polyline(segment, Color("365d68"), stroke_width, true)
