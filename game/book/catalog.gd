extends "res://ui/catalog.gd"
## Shared spread: global filter/order/page, independent half-page scroll.
signal page_requested(target: int)
signal diagnosis_changed
signal help_requested
## The view pair of the campaign. Both stay null in the regular player.
signal view_changed
const Campaign = preload("res://book/campaign.gd")
const CampaignMap = preload("res://ui/campaign_map.gd")
var campaign: Campaign
var map: CampaignMap
var map_button: BookButton
var catalog_button: BookButton
var view := "catalog"
var locked: bool = false:
	set(value):
		locked = value
		if map != null: map.locked = value
var right_scroll: ScrollContainer
var right_grid: CatalogGrid
var spread: HBoxContainer
var left_page: VBoxContainer
var right_page: VBoxContainer
var arranging: bool = false
var next_right_position: int = 0
var fold_gap: float = 76.0
var right_pager: BoxContainer
var notice_area: ScrollContainer
var notices: VBoxContainer
var navigation: HBoxContainer
var help_button: BookButton
## The shared actions under their names in the book header.
var settings_button: BookButton:
	get: return info_action
var quit_button: BookButton:
	get: return quit_action

func _ready() -> void:
	super._ready()
	right_scroll.resized.connect(_layout_cards)
	visibility_changed.connect(func() -> void:
		notice_area.visible = is_visible_in_tree()
		navigation.visible = is_visible_in_tree())
	_layout_cards()

func _create_controls() -> void:
	super._create_controls()
	info_action.name = "catalog-settings"
	info_action.image = preload("res://art/book/menu.svg")
	quit_action.name = "catalog-quit"
	quit_action.image = preload("res://art/book/quit.svg")
	help_button = _button("",func() -> void: help_requested.emit(),"catalog-help")
	help_button.name = "catalog-help"
	help_button.image = preload("res://art/book/help.svg")
	for button: BookButton in [info_action,help_button,quit_action]: button.top_navigation = true
	# These live outside this node, so _finish_spread() never reaches them.
	for button: BookButton in [info_action,help_button,quit_action,sort_retry,problem_button,return_button]: button.paper_transparent = true
	preference_feedback.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	preference_feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right_scroll = ScrollContainer.new()
	right_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	right_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right_grid = CatalogGrid.new()
	right_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right_scroll.add_child(right_grid)
	for half: ScrollContainer in [scroll,right_scroll]: half.mouse_force_pass_scroll_events = false

func _place_controls() -> void:
	add_theme_constant_override("separation", 10)
	add_child(filter_panel)
	spread = HBoxContainer.new()
	spread.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(spread)
	left_page = VBoxContainer.new()
	right_page = VBoxContainer.new()
	for half: VBoxContainer in [left_page, right_page]:
		half.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		spread.add_child(half)
	var category_row := HBoxContainer.new()
	left_page.add_child(category_row)
	for item: Control in [category_label, category_choice]: category_row.add_child(item)
	left_page.add_child(scroll)
	var left_pager := HBoxContainer.new()
	left_page.add_child(left_pager)
	for item: Control in [previous_button, page_label]: left_pager.add_child(item)
	var sorting := HBoxContainer.new()
	right_page.add_child(sorting)
	for item: Control in [sort_label, sort_choice, direction_button, filter_button]: sorting.add_child(item)
	right_page.add_child(empty_message)
	right_page.add_child(right_scroll)
	right_pager = BoxContainer.new()
	right_pager.alignment = BoxContainer.ALIGNMENT_END
	right_page.add_child(right_pager)
	right_pager.add_child(next_button)
	next_button.size_flags_horizontal = Control.SIZE_SHRINK_END
	# Header groups for the page above the spread, see place_header().
	navigation = HBoxContainer.new()
	for item: Control in [info_action, help_button, quit_action]: navigation.add_child(item)
	notice_area = ScrollContainer.new()
	notice_area.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	notice_area.mouse_force_pass_scroll_events = false
	# Keyboard focus brings a clipped notice action into the fixed area.
	notice_area.follow_focus = true
	notices = VBoxContainer.new()
	notices.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	notice_area.add_child(notices)
	for item: Control in [preference_row, notice_row]: notices.add_child(item)

## Count, notices and navigation belong to the book page, not to the spread
## column. The content calls this once, as soon as the page accepts children.
func place_header(page: Control) -> void:
	for item: Control in [summary, notice_area, navigation]: page.add_child(item)

## KAMP-D: the map shares header, navigation, page motion and view context
## with the catalog spread. It is the first view of the campaign.
func bind_campaign(owner: Campaign, page: Control) -> void:
	campaign = owner
	map = CampaignMap.new(owner, labels)
	page.add_child(map)
	map.opened.connect(func(id: String) -> void: opened.emit(id))
	map.previous_button.pressed.connect(turn_page.bind(-1))
	map.next_button.pressed.connect(turn_page.bind(1))
	map_button = _button("", choose_view.bind("map"), "campaign-map")
	map_button.image = preload("res://art/campaign/nav-map.svg")
	catalog_button = _button("", choose_view.bind("catalog"), "campaign-catalog")
	catalog_button.image = preload("res://art/book/nav-album.svg")
	for button: BookButton in [catalog_button, map_button]:
		button.name = button.action_id
		button.top_navigation = true
		button.paper_transparent = true
		navigation.add_child(button)
		navigation.move_child(button, 0)
	visibility_changed.connect(_show_view)
	view = "map"
	_show_view()

func map_shown() -> bool:
	return map != null and view == "map"

func choose_view(value: String) -> void:
	if locked or view == value: return
	campaign.leave()
	end_visit()
	_set_view(value)
	_render(0)
	view_changed.emit()

func _set_view(value: String) -> void:
	view = value
	_show_view()

func _show_view() -> void:
	if map == null: return
	map.visible = is_visible_in_tree() and map_shown()
	spread.visible = not map_shown()
	map_button.selected = map_shown()
	catalog_button.selected = not map_shown()
	if map_shown(): filter_panel.hide()
	if not map.visible: map.release()

## The current double page of either view, for page motion and return.
var spread_index: int:
	get: return map.page() if map_shown() else page_index

func spread_count() -> int:
	return campaign.pages().size() if map_shown() else ceili(filtered_ids.size() / float(PAGE_SIZE))

func page_button(step: int) -> BookButton:
	if map_shown(): return map.next_button if step == 1 else map.previous_button
	return next_button if step == 1 else previous_button

func view_context() -> Dictionary:
	return {} if map == null else {"view":view, "chapter":campaign.chapter_id, "focus":map.focus_id()}

## Show a remembered visit again: view, page or chapter, scroll and selection.
func restore(target: Dictionary) -> void:
	selected_id = target.get("selection", "")
	if map != null and target.has("view"):
		_set_view(target.view)
		if target.chapter in campaign.pages(): campaign.chapter_id = target.chapter
		if map_shown():
			_render(0)
			map.focus_node(target.focus)
			return
	commit_page(int(target.get("page", page_index)), int(target.get("scroll", 0)), int(target.get("right_scroll", 0)))

## The map has no cards. A save problem leads to the catalog, and the return
## from there leads back to the map.
func visit_problem(id: String) -> bool:
	var from_map := map_shown()
	if from_map and not _problem(id).is_empty(): choose_view("catalog")
	var shown := super.visit_problem(id)
	if from_map and shown: visit.view = "map"
	return shown

func leave_visit() -> void:
	var target: String = visit.get("view", view)
	super.leave_visit()
	choose_view(target)

func _listed(id: String) -> bool:
	return campaign == null or campaign.accessible(id)

func _page_ids() -> Array[String]:
	if not map_shown(): return super._page_ids()
	var none: Array[String] = []
	return none

func _refresh_header(solved: int) -> void:
	super._refresh_header(solved)
	# Every render ends here, also a page turn or a return without a new layout.
	if map_shown(): summary.hide()

func _navigation_text() -> void:
	if map != null:
		_icon_label(map_button, "nav.map")
		_icon_label(catalog_button, "nav.catalog")
	_icon_label(settings_button, "nav.settings")
	_icon_label(help_button, "nav.help")
	_icon_label(quit_button, "nav.quit")

func refresh_text() -> void:
	var pair := positions()
	super.refresh_text()
	if map_shown() and is_visible_in_tree(): map.render()
	_finish_spread()
	# Restore the second half before the base makes the focus target visible.
	restore_positions(pair, generation)

func _clear_cards() -> void:
	if right_grid != null:
		for child: Node in right_grid.get_children():
			right_grid.remove_child(child)
			child.free()
	super._clear_cards()

func positions() -> Vector2i:
	return Vector2i(scroll.scroll_vertical,right_scroll.scroll_vertical)

func render_at(pair: Vector2i) -> void:
	next_right_position = pair.y
	super.render_at(pair)

func present(sessions: Array[Session], slot_status: Array[String], slot_errors: Array[String], error: String, selection: String) -> void:
	# Base present passes only its legacy left property to _render. Preserve the
	# right half explicitly on redisplay; a real filter/sort still resets both.
	next_right_position = right_scroll.scroll_vertical
	super.present(sessions,slot_status,slot_errors,error,selection)

func show_error(id: String, message: String) -> void:
	var changed: bool = errors.get(id,"") != message
	super.show_error(id,message)
	if changed: diagnosis_changed.emit()

func restore_positions(pair: Vector2i, expected_generation: int) -> void:
	# A partial -> full spread changes Grid minima in a deferred container pass.
	# Wait for that pass before clamping; the preceding ranges can still be zero.
	await get_tree().process_frame
	if generation != expected_generation: return
	# Each ScrollContainer clamps against its own current content and viewport.
	scroll.scroll_vertical = pair.x
	right_scroll.scroll_vertical = pair.y

func open_filters() -> void:
	if not locked: super.open_filters()

func apply_filters(status: String, mode: String, lower: int, upper: int, width: String, height: String, category: String = category_id) -> void:
	if not locked: super.apply_filters(status,mode,lower,upper,width,height,category)

func reset_filters() -> void:
	if not locked: super.reset_filters()

func choose_category(id: String) -> void:
	if not locked: super.choose_category(id)

func choose_sort(criterion: String) -> void:
	if not locked: super.choose_sort(criterion)

func reverse_sort() -> void:
	if not locked: super.reverse_sort()

func turn_page(delta: int) -> void:
	if locked: return
	var target: int = clampi(spread_index + delta, 0, maxi(0, spread_count()-1))
	if target != spread_index: page_requested.emit(target)

func commit_page(target: int, position: int = 0, right_position: int = 0) -> void:
	reveal_id = ""
	if map_shown(): campaign.turn(target)
	else: page_index = target
	next_right_position = right_position
	_render(position)

func _render(position: int) -> void:
	var pair := Vector2i(position,next_right_position)
	var old_page: int = page_index
	next_right_position = 0
	super._render(position)
	if notices != null:
		var destination: Control = notices if not load_error.is_empty() else right_page
		if empty_message.get_parent() != destination: empty_message.reparent(destination)
		if destination == right_page: right_page.move_child(empty_message,1)
	if page_index != old_page: pair = Vector2i.ZERO
	_finish_spread()
	if map_shown(): map.render()
	if right_scroll != null: restore_positions.call_deferred(pair,generation)

func _finish_spread() -> void:
	for item: Node in find_children("*","Button",true,false):
		if item is BookButton: item.paper_transparent = true
	if right_scroll != null:
		# The page number and both boundary arrows remain visible for one page.
		previous_button.get_parent().show()
		next_button.show()

func _shared_card_width() -> float:
	var width: float = super._shared_card_width()
	return minf(width, _available_card_width(right_scroll)) if right_scroll != null else width

func _layout_cards() -> void:
	if arranging: return
	arranging = true
	if right_grid != null:
		var split: int = mini(12,choices.size())
		for i: int in range(choices.size()):
			var column: Node = choices[i].get_parent()
			var target: Node = grid if i < split else right_grid
			if column.get_parent() != target: column.reparent(target)
		spread.add_theme_constant_override("separation", roundi(fold_gap))
		for half: VBoxContainer in [left_page, right_page]: half.add_theme_constant_override("separation", roundi(8*ui_scale))
	super._layout_cards()
	if notice_area != null:
		_style_controls(notice_area)
		_layout_notice()
		notices.add_theme_constant_override("separation",roundi(4*ui_scale))
	if navigation != null:
		_style_controls(navigation)
		navigation.add_theme_constant_override("separation",roundi(14*ui_scale))
	if right_grid != null:
		right_grid.add_theme_constant_override("h_separation", roundi(12*ui_scale))
		right_grid.add_theme_constant_override("v_separation", roundi(12*ui_scale))
		right_grid.arrange(grid.columns, _available_card_width(right_scroll))
	arranging = false

func _notice_width() -> float:
	return notice_area.size.x - notice_area.get_v_scroll_bar().get_combined_minimum_size().x if notice_area != null else super._notice_width()

func ensure_control_visible(control: Control) -> void:
	if right_grid.is_ancestor_of(control): ensure_in_scroll(right_scroll,control)
	else: super.ensure_control_visible(control)
