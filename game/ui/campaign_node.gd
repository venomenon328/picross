extends "res://ui/book_button.gd"
## One puzzle on the chapter map. The whole square is the hit area; outline,
## picture and milestones stay inside it.
const Ink = preload("res://ui/catalog_ink.gd")
const Reveal = preload("res://ui/reveal.gd")
const MUTED := Color("9c9382")
const WARM := Color("fffaf0")
const EARNED := Color("557250")
const NEWLY := Color("a5562f")
var role := "way"
var state := "locked"
var miles := 1
var emphasized := false
var picture: Reveal
var pencil: Ink

## `state` is locked, new, started or solved. Only an earned node gets a payload.
func present(node: Dictionary, shown: String, newly: bool, payload: Dictionary, profile: Dictionary) -> void:
	action_id = node.puzzle
	role = node.role
	state = shown
	miles = int(node.miles)
	emphasized = newly
	paper_transparent = true
	if not payload.is_empty():
		picture = Reveal.new()
		picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
		picture.paired = false
		picture.fit_available = true
		picture.catalog_profile = profile
		picture.payload = payload
		add_child(picture)
	elif state == "started":
		pencil = Ink.new()
		pencil.kind = "started"
		add_child(pencil)

func place(at: Vector2, side: float) -> void:
	ui_scale = side / 44.0
	custom_minimum_size = Vector2.ONE * side
	position = at
	size = Vector2.ONE * side
	var middle := center()
	if picture != null:
		var edge := 22.0 * ui_scale
		picture.position = middle - Vector2.ONE * edge / 2
		picture.size = Vector2.ONE * edge
		picture.queue_redraw()
	if pencil != null:
		pencil.ui_scale = ui_scale * 1.3
		pencil.position = middle - Vector2.ONE * 11 * ui_scale
		pencil.size = Vector2.ONE * 22 * ui_scale
	queue_redraw()

func center() -> Vector2:
	return Vector2(22, 18) * ui_scale

## Goals are gabled gates, masters diamonds, junctions rounded squares.
func outline(radius: float) -> PackedVector2Array:
	var result := PackedVector2Array()
	var middle := center()
	match role:
		"goal":
			for point: Vector2 in [Vector2(-0.95, 0.95), Vector2(-0.95, -0.3), Vector2(0, -1.08), Vector2(0.95, -0.3), Vector2(0.95, 0.95)]: result.append(middle + point * radius)
		"master":
			for point: Vector2 in [Vector2(0, -1.12), Vector2(1.2, 0), Vector2(0, 1.12), Vector2(-1.2, 0)]: result.append(middle + point * radius)
		_:
			var square := role == "junction"
			for index: int in 28:
				var angle := TAU * index / 28.0
				var way := Vector2.from_angle(angle)
				var reach: float = 1.0
				if square: reach = minf(1.12, 0.92 / maxf(absf(way.x), absf(way.y)))
				result.append(middle + way * radius * (reach + 0.025 * Scribble.unit(action_id, index)))
	result.append(result[0])
	return result

func _draw() -> void:
	var u := ui_scale
	var locked := state == "locked"
	var hovered: bool = is_hovered() or has_focus()
	var ink: Color = MUTED if locked else INK
	var body := outline(16.0 * u)
	draw_colored_polygon(body.slice(0, -1), Color(WARM, 0.55) if locked else Color("e0ece6") if hovered else WARM)
	draw_polyline(body, ink, (1.1 if locked else 1.8 if not hovered else 2.4) * u, true)
	if role in ["goal", "master"]: draw_polyline(outline(13.2 * u), Color(ink, 0.7), 0.8 * u, true)
	if emphasized:
		for index: int in 10:
			var way := Vector2.from_angle(TAU * (index + 0.5) / 10.0)
			draw_line(center() + way * 17.8 * u, center() + way * 21.0 * u, NEWLY, 1.8 * u, true)
	var left := 22.0 - (miles * 8.0 - 2.0) / 2.0
	for index: int in miles: _milestone(Vector2(left + index * 8.0, 36.2) * u, locked)
	if has_focus(): draw_polyline(points(Rect2(Vector2.ZERO, size).grow(-0.8 * u), 3 * u), INK, 1.2 * u, true)

## A small milestone with a rounded head. Filled once the miles are earned.
func _milestone(at: Vector2, locked: bool) -> void:
	var u := ui_scale
	var stone := PackedVector2Array()
	for point: Vector2 in [Vector2(0, 7), Vector2(0, 2.4), Vector2(0.9, 0.7), Vector2(3, 0), Vector2(5.1, 0.7), Vector2(6, 2.4), Vector2(6, 7)]: stone.append(at + point * u)
	draw_colored_polygon(stone, EARNED if state == "solved" else WARM)
	stone.append(stone[0])
	draw_polyline(stone, MUTED if locked else INK, 0.9 * u, true)
