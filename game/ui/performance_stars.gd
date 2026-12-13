extends Control
## Original pen strokes in a 20×20 drawing space, shared by book and catalog.
const INK := Color("181614")
const HATCH := Color("3c3834")
const ANGLES: Array[float] = [-0.06, 0.045, -0.02]
const COMPACT_LINES: Array[float] = [12.0, 15.5, 19.1, 22.2]
const FULL_LINES: Array[float] = [10.5, 13.0, 15.4, 17.9, 20.5, 23.0]
const OUTLINE := [
	Vector2(9.8, 1.1), Vector2(11.5, 4.7), Vector2(12.8, 7.3),
	Vector2(15.8, 7.1), Vector2(18.9, 7.6), Vector2(16.6, 9.5),
	Vector2(14.1, 11.9), Vector2(14.6, 14.8), Vector2(15.5, 18.4),
	Vector2(12.3, 16.4), Vector2(9.8, 14.9), Vector2(6.6, 16.8),
	Vector2(3.9, 18.1), Vector2(4.5, 15.4), Vector2(5.5, 11.8),
	Vector2(2.6, 9.9), Vector2(1.2, 7.8), Vector2(4.4, 7.4), Vector2(7.2, 7.5),
	Vector2(8.5, 4.1), Vector2(9.8, 1.1),
]
const RETRACE := [Vector2(12.8, 7.8), Vector2(15.7, 7.6), Vector2(18.1, 7.7)]

var earned: int = 0:
	set(value):
		if earned != value:
			earned = value
			queue_redraw()

func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	focus_mode = Control.FOCUS_NONE

static func rating_text(role: String, value: int) -> String:
	return "%s: %d von 3 Sternen" % [role, value]

static func row_size(diameter: float) -> Vector2:
	return Vector2(diameter * 3.24, diameter)

func _draw() -> void:
	if size.y <= 0.0: return
	var unit: float = size.y / 20.0
	var outline := PackedVector2Array(OUTLINE)
	var interior := PackedVector2Array()
	for point: Vector2 in OUTLINE:
		interior.append(Vector2(10, 10).lerp(point, 0.94))
	for index: int in range(3):
		var center := Vector2(size.y * (0.5 + 1.12 * index), size.y * 0.5)
		var angle: float = ANGLES[index]
		draw_set_transform(center - (Vector2(10, 10) * unit).rotated(angle), angle, Vector2.ONE * unit)
		if index < earned:
			var compact: bool = size.y < 17.0
			var offsets: Array[float] = COMPACT_LINES if compact else FULL_LINES
			for offset: float in offsets:
				var y: float = offset + index * 0.28
				var line := PackedVector2Array([Vector2(0, y), Vector2(20, y - 15.7)])
				for stroke: PackedVector2Array in Geometry2D.intersect_polyline_with_polygon(line, interior):
					draw_polyline(stroke, HATCH, 0.83 if compact else 0.72, true)
		draw_polyline(outline, INK, 1.1, true)
		draw_line(outline[8], outline[9], INK, 1.48, true)
		draw_line(outline[14], outline[15], INK, 1.35, true)
		if size.y >= 17.0:
			draw_polyline(PackedVector2Array(RETRACE), HATCH, 0.52, true)
