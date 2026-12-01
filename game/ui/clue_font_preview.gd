extends Control
## Both lines use the same number envelopes and ink as the board.
const Typography = preload("res://ui/clue_typography.gd")
const TOKENS: Array[String] = ["1", "7", "11", "18", "40", "68", "88"]
const COLORS: Array[Color] = [Color("19294e"), Color("f6dc68"), Color("2a1e23"),
	Color("fff7a4"), Color("396b56"), Color("f3ab7c"), Color("191b24")]

var samples: Array[Dictionary] = []

func configure(scale_value: float) -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	samples.clear()
	var y: float = 0.0
	for grade: int in [roundi(12 * scale_value), roundi(22 * scale_value)]:
		var bounds: Array[Rect2] = []
		var top: float = 0.0
		var bottom: float = 0.0
		for token: String in TOKENS:
			var box: Rect2 = Typography.number_envelope(token, grade, scale_value, true)
			bounds.append(box)
			top = minf(top, box.position.y)
			bottom = maxf(bottom, box.end.y)
		var x: float = 2.0 * scale_value
		for i: int in range(TOKENS.size()):
			samples.append({"origin": Vector2(x - bounds[i].position.x, y - top),
				"grade": grade, "index": i})
			x += bounds[i].size.x + 5.0 * scale_value
		y += bottom - top + 5.0 * scale_value
	custom_minimum_size.y = ceilf(y)
	queue_redraw()

func _draw() -> void:
	for sample: Dictionary in samples:
		var index: int = sample.index
		Typography.paint(self, sample.origin, TOKENS[index], sample.grade, COLORS[index],
			0, "", true, 1.0)
