extends Control
## KAMP-D: one chapter over the double page. Real nodes, paths, signs and
## heading over a passive drawing. All positions come from the chapter data.
const Campaign = preload("res://book/campaign.gd")
const CatalogText = preload("res://ui/catalog_text.gd")
const Registry = preload("res://model/content_registry.gd")
const State = preload("res://model/catalog_state.gd")
const BookButton = preload("res://ui/book_button.gd")
const MapNode = preload("res://ui/campaign_node.gd")
const Tip = preload("res://ui/campaign_tip.gd")
const Ink = preload("res://ui/catalog_ink.gd")
const Miniature = preload("res://ui/miniature.gd")
const Reveal = preload("res://ui/reveal.gd")
const Stars = preload("res://ui/performance_stars.gd")
const Scribble = preload("res://ui/scribble.gd")
const UiText = preload("res://ui/ui_text.gd")
const TITLE_FONT = preload("res://art/drawing/BaksoDaging-Regular.ttf")
## CAMPAIGN_MAP, map image profile. The node frame keeps one shape at every
## window size, so a drawing and its nodes stay in register.
const FRAME_ASPECT := 2.4
const PAGE_SHARE := 0.439
const IMAGE := Vector2(2112, 1148)
const FRAME_WIDTH := 823.0
const FIRM := Color("5b4a35")
const FAINT := Color("a99b80")
signal opened(id: String)
signal bonus_requested(id: String)
var campaign: Campaign
var labels: CatalogText
var ui_scale := 1.0
var nodes: Array[MapNode] = []
var offers: Array[BookButton] = []
var previous_button: BookButton
var next_button: BookButton
var chapter_title: Label
var miles_label: Label
var travel_label: Label
var tip: Tip
var tip_id := ""
var frame := Rect2()
var visible_area := Rect2()
var picture: Texture2D
var paths: Array[Dictionary] = []
var signs: Array[Dictionary] = []
var locked := false:
	set(value):
		locked = value
		if value: dismiss_tip()
var _hovered: MapNode
var _focused: MapNode
var _quiet := false
var _delay: Timer

func _init(owner: Campaign, words: CatalogText) -> void:
	campaign = owner
	labels = words

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	chapter_title = _label(28)
	chapter_title.add_theme_font_override("font", TITLE_FONT)
	miles_label = _label(18)
	travel_label = _label(15)
	previous_button = _pager("map-previous", preload("res://art/book/arrow-left.svg"))
	next_button = _pager("map-next", preload("res://art/book/arrow-right.svg"))
	_delay = Timer.new()
	_delay.one_shot = true
	_delay.wait_time = maxf(0.05, float(ProjectSettings.get_setting("gui/timers/tooltip_delay_sec", 0.5)))
	_delay.timeout.connect(func() -> void: if _hovered != null: show_tip(_hovered))
	add_child(_delay)
	visibility_changed.connect(dismiss_tip)

func _label(base: int) -> Label:
	var result := Label.new()
	result.mouse_filter = Control.MOUSE_FILTER_IGNORE
	result.set_meta("base_font", base)
	result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(result)
	return result

func _pager(id: String, image: Texture2D) -> BookButton:
	var result := BookButton.new()
	result.name = id
	result.action_id = id
	result.image = image
	result.paper_transparent = true
	result.focus_mode = Control.FOCUS_ALL
	add_child(result)
	return result

func page() -> int:
	return maxi(0, campaign.pages().find(campaign.chapter_id))

## Frees every node with its picture and draws the current chapter anew.
func render() -> void:
	var focus := focus_id()
	release()
	var row := campaign.row()
	previous_button.disabled = page() == 0
	next_button.disabled = page() + 1 >= campaign.pages().size()
	for item: Array in [[previous_button, "nav.previous"], [next_button, "nav.next"]]:
		item[0].tooltip_text = labels.resolve(item[1])
		item[0].accessibility_name = item[0].tooltip_text
	# The bonus page offers both chapters, so neither names it.
	var choice := not campaign.offers().is_empty()
	chapter_title.text = "" if row.is_empty() else labels.resolve("campaign.bonus.title") if choice else chapter_name(campaign.chapter_id)
	miles_label.text = "" if row.is_empty() or choice else labels.resolve("campaign.miles", {"earned":row.miles, "available":row.miles_available})
	travel_label.text = labels.resolve("campaign.error") if not campaign.error.is_empty() else condition() if not row.is_empty() else ""
	if row.is_empty(): return
	var key: Variant = campaign.chapter().map
	var path := "res://art/campaign/%s.png" % str(key)
	if key != null and ResourceLoader.exists(path): picture = load(path)
	if row.open: _add_nodes()
	for id: String in campaign.offers(): _add_offer(id)
	if frame.has_area(): _place_items()
	if not focus.is_empty(): focus_node(focus)

func release() -> void:
	dismiss_tip()
	_hovered = null
	_focused = null
	picture = null
	paths.clear()
	signs.clear()
	for item: Control in nodes + offers:
		remove_child(item)
		item.queue_free()
	nodes.clear()
	offers.clear()
	queue_redraw()

func chapter_name(id: String) -> String:
	var key := "chapter." + id
	return labels.resolve(key) if CatalogText.DE.has(key) else id

## The condition for travelling on, or for reaching a locked chapter.
func condition() -> String:
	var row := campaign.row()
	if not row.open:
		if row.lock.condition == "choice":
			var bonus: Dictionary = campaign.access.tour.bonus
			return labels.resolve("campaign.bonus.prompt", {"current":campaign.access.tour.stars, "required":bonus.every})
		return lock_text(row.lock)
	if row.kind == "bonus": return ""
	if row.goal: return labels.resolve("campaign.travelled")
	return labels.resolve("campaign.travel", {"required":campaign.goal_gate()})

func lock_text(lock: Dictionary) -> String:
	var values := {"current":lock.current, "required":lock.required}
	if lock.condition == "goal": values["chapter"] = chapter_name(lock.chapter)
	return labels.resolve("campaign.lock." + lock.condition, values)

func _add_nodes() -> void:
	for node: Dictionary in campaign.chapter().nodes:
		var access: Dictionary = campaign.access.nodes[node.puzzle]
		var facts := campaign.facts(node.puzzle)
		var item := MapNode.new()
		var earned: bool = access.state == "solved"
		var shown: String = access.state if access.state != "open" else "started" if facts.status == "started" else "new"
		item.present(node, shown, campaign.opened.has(node.puzzle), _payload(node.puzzle) if earned else {}, _profile(node.puzzle))
		item.accessibility_name = " · ".join(tip_lines(node))
		item.focus_mode = Control.FOCUS_ALL
		item.pressed.connect(func() -> void: if shown != "locked" and not locked: opened.emit(node.puzzle))
		item.mouse_entered.connect(_enter.bind(item))
		item.mouse_exited.connect(_exit.bind(item))
		item.focus_entered.connect(_focus.bind(item))
		item.focus_exited.connect(_blur.bind(item))
		add_child(item)
		nodes.append(item)
	for junction: Dictionary in campaign.chapter().junctions:
		for arm: Dictionary in junction.arms:
			if arm.sign != null: node_of(arm.entry).accessibility_description = labels.resolve("campaign.sign." + arm.sign)

func _add_offer(id: String) -> void:
	var item := BookButton.new()
	item.action_id = "bonus-" + id
	item.text = chapter_name(id)
	item.accessibility_name = item.text
	item.paper_transparent = true
	item.focus_mode = Control.FOCUS_ALL
	item.pressed.connect(func() -> void: if not locked: bonus_requested.emit(id))
	add_child(item)
	offers.append(item)

func _payload(id: String) -> Dictionary:
	return campaign.app.sessions[campaign.app.session_indices[id]].reveal()

func _profile(id: String) -> Dictionary:
	return Registry.by_id(id).get("catalog_reveal", {})

func node_of(id: String) -> MapNode:
	for item: MapNode in nodes:
		if item.action_id == id: return item
	return null

func focus_id() -> String:
	for item: MapNode in nodes:
		if item.has_focus(): return item.action_id
	return ""

## Restoring a view keeps the focus without opening a tooltip by itself.
func focus_node(id: String) -> void:
	var item := node_of(id)
	if item == null or not is_visible_in_tree(): return
	_quiet = true
	item.grab_focus()
	_quiet = false

## Heading, node frame and pager. `left` and `right` are the free page areas.
func place(left: Rect2, right: Rect2, heading_top: float, scale_value: float) -> void:
	dismiss_tip()
	ui_scale = scale_value
	var u := ui_scale
	for label: Label in [chapter_title, miles_label, travel_label]: label.add_theme_font_size_override("font_size", roundi(float(label.get_meta("base_font")) * u))
	var hit := Vector2.ONE * 44 * u
	for button: BookButton in [previous_button, next_button]:
		button.ui_scale = u
		button.custom_minimum_size = hit
		button.size = hit
	_put(chapter_title, Rect2(left.position.x, heading_top, left.size.x, 44 * u))
	chapter_title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_put(miles_label, Rect2(left.position.x, heading_top + 46 * u, left.size.x, 24 * u))
	# A page without nodes has room for two lines, such as the goal of the chapter before.
	var room := 24 if campaign.row().get("open", false) else 46
	_put(travel_label, Rect2(left.position.x, heading_top + 74 * u, left.size.x, room * u))
	var top := heading_top + 108 * u
	var bottom := left.end.y - 52 * u
	previous_button.position = Vector2(left.position.x, left.end.y - 44 * u)
	next_button.position = right.end - hit
	visible_area = Rect2(left.position.x, top, right.end.x - left.position.x, bottom - top)
	var width := minf(visible_area.size.x, visible_area.size.y * FRAME_ASPECT)
	var extent := Vector2(width, width / FRAME_ASPECT)
	frame = Rect2(visible_area.get_center() - extent / 2, extent)
	_place_items()

func _place_items() -> void:
	var u := ui_scale
	for item: MapNode in nodes: item.place(node_position(campaign_node(item.action_id).at), node_side())
	for index: int in offers.size():
		var item := offers[index]
		var page_area := page_rect("left" if index % 2 == 0 else "right")
		item.ui_scale = u
		item.add_theme_font_override("font", UiText.small_font(roundi(18 * u)))
		item.add_theme_font_size_override("font_size", roundi(18 * u))
		var wide := minf(page_area.size.x, UiText.width(item.get_theme_font("font"), item.text, roundi(18 * u)) + 40 * u)
		_put(item, Rect2(page_area.get_center() - Vector2(wide, 64 * u) / 2 + Vector2(0, floorf(index / 2.0) * 80 * u), Vector2(wide, 64 * u)))
	_arrange_paths()
	queue_redraw()

func _put(item: Control, box: Rect2) -> void:
	item.position = box.position
	item.size = box.size

func campaign_node(id: String) -> Dictionary:
	for node: Dictionary in campaign.chapter().nodes:
		if node.puzzle == id: return node
	return {}

## Nodes grow with a larger page, but never beyond one and a half times 44×UI.
func node_side() -> float:
	return 44 * ui_scale * clampf(frame.size.x / (FRAME_WIDTH * ui_scale), 1.0, 1.5)

func page_rect(side: String) -> Rect2:
	var width := frame.size.x * PAGE_SHARE
	return Rect2(frame.position.x if side == "left" else frame.end.x - width, frame.position.y, width, frame.size.y)

func node_position(at: Dictionary) -> Vector2:
	var area := page_rect(at.side)
	return area.position + Vector2(at.x, at.y) * (area.size - Vector2.ONE * node_side())

func _arrange_paths() -> void:
	paths.clear()
	signs.clear()
	for item: MapNode in nodes:
		for before: String in campaign_node(item.action_id).after:
			var start := node_of(before)
			paths.append({"from":before, "to":item.action_id, "firm":start.state == "solved", "points":_curve(start, item)})
	for junction: Dictionary in campaign.chapter().junctions if not nodes.is_empty() else []:
		for arm: Dictionary in junction.arms:
			if arm.sign != null: _place_sign(junction.puzzle, arm)

func _middle(item: MapNode) -> Vector2:
	return item.position + item.center()

func _curve(start: MapNode, end: MapNode) -> PackedVector2Array:
	var a := _middle(start)
	var b := _middle(end)
	var along := (b - a).normalized()
	var radius := 18.5 * node_side() / 44.0
	a += along * radius
	b -= along * radius
	var identity := start.action_id + "/" + end.action_id
	var bend := along.orthogonal() * Scribble.unit(identity, 1) * minf(10 * ui_scale, a.distance_to(b) * 0.1)
	var result := PackedVector2Array()
	var count := maxi(6, ceili(a.distance_to(b) / (9 * ui_scale)))
	for index: int in count + 1:
		var t := float(index) / count
		var ripple := 0.0 if index in [0, count] else Scribble.unit(identity, index + 2) * 0.7 * ui_scale
		result.append(a.lerp(b, t) + bend * 4 * t * (1 - t) + along.orthogonal() * ripple)
	return result

## The sign stands beside the start of its arm, clear of nodes and other signs.
func _place_sign(junction: String, arm: Dictionary) -> void:
	var text := labels.resolve("campaign.sign." + arm.sign)
	var font_size := UiText.small_size(ui_scale)
	var box := Vector2(UiText.width(UiText.small_font(font_size), text, font_size) + 14 * ui_scale, 24 * ui_scale)
	var line: PackedVector2Array
	for path: Dictionary in paths:
		if path.from == junction and path.to == arm.entry: line = path.points
	var best := Rect2()
	var best_cost := INF
	for share: float in [0.3, 0.45, 0.6]:
		var anchor := line[roundi((line.size() - 1) * share)]
		for step: int in 14:
			for way: Vector2 in [Vector2(0, 1), Vector2(0, -1), Vector2(1, 0), Vector2(-1, 0), Vector2(1, 1), Vector2(1, -1), Vector2(-1, 1), Vector2(-1, -1)]:
				var reach := (3 + step * 10) * ui_scale
				var candidate := Rect2(anchor + way * (box / 2 + Vector2.ONE * reach) - box / 2, box)
				var cost := reach + absf(share - 0.3) * 20 * ui_scale + _overlap(candidate) * 100
				if cost < best_cost:
					best_cost = cost
					best = candidate
	signs.append({"text":text, "rect":best, "arm":arm.entry, "anchor":line[roundi((line.size() - 1) * 0.3)]})

func _overlap(box: Rect2) -> float:
	var result := box.get_area()
	for side: String in ["left", "right"]: result -= box.intersection(page_rect(side)).get_area()
	for item: MapNode in nodes: result += box.grow(2 * ui_scale).intersection(Rect2(item.position, item.size)).get_area() * 100
	for sign: Dictionary in signs: result += box.grow(4 * ui_scale).intersection(sign.rect).get_area()
	for path: Dictionary in paths:
		for point: Vector2 in path.points:
			if box.has_point(point): result += ui_scale * ui_scale
	return result

func _draw() -> void:
	if campaign.row().is_empty() or frame.size.x <= 0: return
	_draw_picture()
	for firm: bool in [false, true]:
		for path: Dictionary in paths:
			if path.firm == firm: _draw_path(path.points, firm)
	var font_size := UiText.small_size(ui_scale)
	for sign: Dictionary in signs:
		var box: Rect2 = sign.rect
		draw_line(box.get_center(), sign.anchor, Color(FIRM, 0.55), 1.0 * ui_scale, true)
		draw_rect(box, Color("f3e6c8"))
		for line: Dictionary in Scribble.outline_strokes(box, "sign/" + sign.arm, 1.1 * ui_scale): Scribble.paint(self, line, FIRM)
		draw_string(UiText.small_font(font_size), box.position + Vector2(7 * ui_scale, UiText.line_baseline(UiText.small_font(font_size), font_size, box.size.y)), sign.text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, BookButton.INK)

func _draw_path(points: PackedVector2Array, firm: bool) -> void:
	if firm:
		draw_polyline(points, FIRM, 2.4 * ui_scale, true)
		return
	for index: int in range(0, points.size() - 1, 2): draw_line(points[index], points[index + 1], FAINT, 1.5 * ui_scale, true)

func image_rect() -> Rect2:
	var extent := Vector2(frame.size.x, frame.size.x * IMAGE.y / IMAGE.x)
	return Rect2(frame.get_center() - extent / 2, extent)

## Only the part between heading and footer shows. Without a drawing a neutral
## chart grid with a compass takes its place.
func _draw_picture() -> void:
	var whole := image_rect()
	var shown := whole.intersection(visible_area)
	if picture != null:
		var factor := Vector2(picture.get_size()) / whole.size
		draw_texture_rect_region(picture, shown, Rect2((shown.position - whole.position) * factor, shown.size * factor))
		return
	var ink := Color("cbbd9f", 0.5)
	for index: int in range(1, 8):
		var x := lerpf(shown.position.x, shown.end.x, index / 8.0)
		draw_polyline(Scribble.stroke(Vector2(x, shown.position.y), Vector2(x, shown.end.y), "map/x%d" % index, 0.8, 1, 24).points, ink, ui_scale, true)
	for index: int in range(1, 5):
		var y := lerpf(shown.position.y, shown.end.y, index / 5.0)
		draw_polyline(Scribble.stroke(Vector2(shown.position.x, y), Vector2(shown.end.x, y), "map/y%d" % index, 0.8, 1, 40).points, ink, ui_scale, true)
	_draw_compass(shown)

func _draw_compass(area: Rect2) -> void:
	var radius := 30 * node_side() / 44.0
	var best := area.position
	var distance := -1.0
	for x: float in [0.06, 0.2, 0.36, 0.64, 0.8, 0.94]:
		for y: float in [0.14, 0.38, 0.62, 0.86]:
			var candidate := area.position + area.size * Vector2(x, y)
			var nearest := INF
			for item: MapNode in nodes: nearest = minf(nearest, _middle(item).distance_to(candidate))
			if nearest > distance:
				distance = nearest
				best = candidate
	var ink := Color("a08f6e", 0.75)
	draw_arc(best, radius * 0.72, 0, TAU, 40, ink, ui_scale, true)
	for index: int in 8:
		var way := Vector2.from_angle(TAU * index / 8.0 - PI / 2)
		var reach := radius * (1.0 if index % 2 == 0 else 0.6)
		var side := way.orthogonal() * radius * 0.13
		draw_polyline(PackedVector2Array([best + side + way * radius * 0.13, best + way * reach, best - side + way * radius * 0.13]), ink, 1.1 * ui_scale, true)

## Exactly the lines of the map contract, never sheet, category or puzzle ID.
func tip_lines(node: Dictionary) -> Array[String]:
	var id: String = node.puzzle
	var access: Dictionary = campaign.access.nodes[id]
	var facts := campaign.facts(id)
	var item: RefCounted = campaign.app.sessions[campaign.app.session_indices[id]]
	var result: Array[String] = []
	if access.state == "solved": result.append(labels.earned_name(id, item.album_title()))
	# A fresh new attempt keeps the lasting result of the first completion.
	result.append(labels.resolve("status.solved" if access.state == "solved" and facts.status == "new" else "status." + facts.status))
	result.append("%d × %d" % [item.player.width, item.player.height])
	var rating: Variant = Registry.by_id(id).get("difficulty")
	var level := labels.resolve("level." + str(rating.level).to_lower()) if rating is Dictionary else labels.resolve("level.unrated")
	result.append(labels.resolve("campaign.value", {"level":level, "count":int(node.miles)}))
	if access.state == "locked": result.append(lock_text(access.lock))
	return result

func _preview(id: String) -> Control:
	var access: Dictionary = campaign.access.nodes[id]
	var item: RefCounted = campaign.app.sessions[campaign.app.session_indices[id]]
	if access.state == "solved":
		var earned := Reveal.new()
		earned.paired = false
		earned.fit_available = true
		earned.catalog_profile = _profile(id)
		earned.payload = item.reveal()
		return earned
	if campaign.facts(id).status == "started" and access.state != "locked":
		var own := Miniature.new()
		own.cells = item.player.cells.duplicate()
		own.width = item.player.width
		own.height = item.player.height
		own.palette = item.definition.palette
		own.style_identity = id + "/map"
		return own
	var unknown := Ink.new()
	unknown.kind = "unknown"
	return unknown

func show_tip(item: MapNode) -> void:
	dismiss_tip()
	if locked or not is_visible_in_tree(): return
	var node := campaign_node(item.action_id)
	var rows := tip_lines(node)
	var title := ""
	var stars: Stars
	var access: Dictionary = campaign.access.nodes[node.puzzle]
	if access.state == "solved":
		title = rows.pop_front()
		stars = Stars.new()
		stars.earned = access.stars
	tip = Tip.new()
	tip.present(title, _preview(node.puzzle), rows, stars, ui_scale, 300 * ui_scale)
	tip_id = node.puzzle
	add_child(tip)
	tip.place(Rect2(item.position, item.size), size)

func dismiss_tip() -> void:
	if _delay != null: _delay.stop()
	tip_id = ""
	if tip == null: return
	remove_child(tip)
	tip.queue_free()
	tip = null

func _enter(item: MapNode) -> void:
	_hovered = item
	dismiss_tip()
	if not locked: _delay.start()

func _exit(item: MapNode) -> void:
	if _hovered != item: return
	_hovered = null
	dismiss_tip()
	if _focused != null: show_tip(_focused)

func _focus(item: MapNode) -> void:
	# A press focuses its node too, but the pointer already owns that tooltip.
	if _quiet or item == _hovered: return
	_focused = item
	show_tip(item)

func _blur(item: MapNode) -> void:
	if _focused != item: return
	_focused = null
	if _hovered == null: dismiss_tip()
