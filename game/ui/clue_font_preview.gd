extends Control
## Both lines use the same number envelopes, status fading and cross as the board.
const Typography = preload("res://ui/clue_typography.gd")
const ClueCompletion = preload("res://model/clue_completion.gd")
const STATES: Array[int] = [ClueCompletion.Status.OPEN, ClueCompletion.Status.FILLED, ClueCompletion.Status.CLOSED]
const GROUPS: Array[Dictionary] = [
	{"token": "5", "color": Color("7a2230")},
	{"token": "40", "color": Color("fff7a4")}]
const SMALL_GRADE: int = 12
const LARGE_GRADE: int = 22
const MARGIN: float = 2.0
const TOKEN_GAP: float = 5.0
const GROUP_GAP: float = 20.0

var samples: Array[Dictionary] = []
var ui_scale: float = 1.0
# Actual clue grade of the active puzzle, 0 without one.
var board_grade: int = 0
var layout_key: Array = []

func _init() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	resized.connect(_layout)

func configure(scale_value: float, puzzle_grade: int = 0) -> void:
	ui_scale = scale_value
	board_grade = puzzle_grade
	_layout()

func _layout() -> void:
	var key: Array = [size.x, board_grade, ui_scale, Typography.geometry_key(ui_scale, true)]
	if key == layout_key:
		return
	layout_key = key
	var small: Dictionary = _line(roundi(SMALL_GRADE * ui_scale))
	var large: Dictionary = _line(roundi(LARGE_GRADE * ui_scale))
	# The example size and its bottom gap reserve the height, so no grade moves the settings.
	var reserved: float = small.extent.y + large.extent.y + 2 * TOKEN_GAP * ui_scale
	if board_grade > 0:
		var actual: Dictionary = _line(board_grade)
		if actual.extent.x <= size.x and actual.extent.y <= large.extent.y + TOKEN_GAP * ui_scale:
			large = actual
	samples.clear()
	samples.append_array(small.samples)
	for sample: Dictionary in large.samples:
		sample.origin.y += small.extent.y + TOKEN_GAP * ui_scale
		samples.append(sample)
	custom_minimum_size.y = ceilf(reserved)
	queue_redraw()

func _line(grade: int) -> Dictionary:
	var top: float = 0.0
	var bottom: float = 0.0
	var x: float = MARGIN * ui_scale
	var line: Array[Dictionary] = []
	for group: int in range(GROUPS.size()):
		if group > 0:
			x += (GROUP_GAP - TOKEN_GAP) * ui_scale
		var box: Rect2 = Typography.number_envelope(GROUPS[group].token, grade, ui_scale, true)
		top = minf(top, box.position.y)
		bottom = maxf(bottom, box.end.y)
		for state: int in STATES:
			line.append({"origin": Vector2(x - box.position.x, 0), "grade": grade, "group": group, "state": state})
			# Whole steps rasterize the three glyphs alike; only the state differs.
			x += ceilf(box.size.x + TOKEN_GAP * ui_scale)
	for sample: Dictionary in line:
		sample.origin.y = -top
	return {"samples": line, "extent": Vector2(x + (MARGIN - TOKEN_GAP) * ui_scale, bottom - top)}

func _draw() -> void:
	for sample: Dictionary in samples:
		var group: Dictionary = GROUPS[sample.group]
		Typography.paint(self, sample.origin, group.token, sample.grade, group.color,
			sample.state, "preview/%d" % sample.group, true, ui_scale)
