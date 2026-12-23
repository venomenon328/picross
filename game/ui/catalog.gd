extends VBoxContainer
## Session-local presentation of the validated KAT-1 registry. Never writes saves.
const Registry = preload("res://model/content_registry.gd")
const Session = preload("res://model/session.gd")
const Miniature = preload("res://ui/miniature.gd")
const Reveal = preload("res://ui/reveal.gd")
const BookButton = preload("res://ui/book_button.gd")
const BookChoice = preload("res://ui/book_choice.gd")
const PaperStyle = preload("res://ui/book_style.gd")
const Card = preload("res://ui/catalog_card.gd")
const CatalogGrid = preload("res://ui/catalog_grid.gd")
const Preference = preload("res://model/catalog_preference.gd")
const Filter = preload("res://model/catalog_filter.gd")
const State = preload("res://model/catalog_state.gd")
const CatalogText = preload("res://ui/catalog_text.gd")
const FilterPanel = preload("res://ui/catalog_filters.gd")
const BookControls = preload("res://ui/book_controls.gd")
const PAGE_SIZE: int = 24
const CARD_PAPER := Color("fff8e8")
const CARD_STROKES := {"normal": 1.15, "hover": 2.1, "pressed": 3.0, "hover_pressed": 3.0, "disabled": 1.15}
signal opened(id: String)
signal reset_requested(id: String)
signal repair_requested(id: String)
signal information_requested
signal quit_requested
## KATALOG-DIAGNOSE: the page first checks its locks and the current slots.
signal problems_requested
signal problem_chosen(id: String)
signal visit_return_requested
var labels := CatalogText.new()
var filters: Dictionary = Filter.DEFAULTS.duplicate()
var category_id: String:
	get: return filters.category
	set(value): filters.category = value
var filter_button: BookButton
var filter_panel: FilterPanel
var page_index: int = 0
var selected_id: String = ""
var ui_scale: float = 1.0
var category_keys: Dictionary[String, String] = {}
var header: HBoxContainer
var category_label: Label
var info_action: BookButton
var quit_action: BookButton
var sort_retry: BookButton
var category_choice: OptionButton
var sort_label: Label
var category_tooltip_layout := Vector2.ZERO
var preference: Preference = Preference.new()
var sort_choice: OptionButton
var direction_button: BookButton
var preference_row: HBoxContainer
var preference_feedback: Label
var summary: Label
var feedback: Label
var notice_row: BoxContainer
var problem_row: HBoxContainer
var problem_button: BookButton
var problem_menu: PopupMenu
var return_button: BookButton
## Where the visit of an affected card began; empty without a visit.
var visit: Dictionary = {}
## Every card shown by this visit stays until its end, whatever its new state.
var shown_ids: Array[String] = []
## Those of them the applied filter does not match. Never part of any count.
var extra_ids: Array[String] = []
## The card the next settled layout scrolls to and focuses.
var reveal_id: String = ""
var presented_status: Array[String] = []
var presented_errors: Array[String] = []
var empty_message: Label
var scroll: ScrollContainer
var grid: CatalogGrid
var previous_button: BookButton
var next_button: BookButton
var page_label: Label
var choices: Array[Button] = []
var previews: Array[Miniature] = []
var reveals: Array[Reveal] = []
var notes: Array[Label] = []
var reset_buttons: Dictionary = {}
var repair_buttons: Dictionary = {}
var visible_ids: Array[String] = []
var filtered_ids: Array[String] = []
var items: Dictionary = {}
var metadata: Dictionary = {}
var ordinals: Dictionary = {}
var categories: Array[Dictionary] = []
var statuses: Dictionary = {}
var card_text_identity: Array = []
var card_text_width: float = 0
var errors: Dictionary = {}
var load_error: String = ""
var generation: int = 0
var scroll_vertical: int:
	get: return scroll.scroll_vertical
	set(value): scroll.scroll_vertical = value

func _ready() -> void:
	preference.load_selection()
	_create_controls()
	_place_controls()
	resized.connect(_layout_cards)
	scroll.resized.connect(_layout_cards)

## Creates and binds every shared control exactly once, without a layout parent.
## Variants address them only by these references, never by child position.
func _create_controls() -> void:
	category_label = _label("", 16)
	category_choice = BookChoice.new()
	category_choice.name = "catalog-category"
	category_choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	category_choice.fit_to_longest_item = false
	category_choice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	category_choice.item_selected.connect(func(index: int) -> void: choose_category(str(category_choice.get_item_metadata(index))))
	filter_button = _button("", open_filters)
	filter_button.action_id = "catalog-filters"
	filter_panel = FilterPanel.new()
	filter_panel.labels = labels
	filter_panel.submitted.connect(apply_filters)
	filter_panel.reset_requested.connect(reset_filters)
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree():
			filter_panel.hide()
			problem_menu.hide())
	sort_label = _label("", 16)
	sort_label.autowrap_mode = TextServer.AUTOWRAP_WORD
	sort_choice = BookChoice.new()
	sort_choice.name = "catalog-sort"
	for key: String in Preference.CRITERIA: sort_choice.add_item(labels.resolve(key))
	sort_choice.item_selected.connect(func(index: int) -> void: choose_sort(Preference.CRITERIA[index]))
	direction_button = _button("", reverse_sort)
	direction_button.name = "catalog-direction"
	direction_button.action_id = "catalog-direction"
	info_action = _button("", func() -> void: information_requested.emit(), "catalog-settings")
	quit_action = _button("", func() -> void: quit_requested.emit(), "catalog-quit")
	preference_row = HBoxContainer.new()
	preference_feedback = _label("", 15)
	preference_row.add_child(preference_feedback)
	sort_retry = _button("", _save_preference, "catalog-sort-retry")
	preference_row.add_child(sort_retry)
	summary = _label("", 18)
	feedback = _label("", 15)
	feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	feedback.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	feedback.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	problem_button = _button("", func() -> void: problems_requested.emit(), "catalog-problem")
	problem_menu = PopupMenu.new()
	problem_menu.name = "catalog-problems"
	problem_menu.index_pressed.connect(func(index: int) -> void: problem_chosen.emit(str(problem_menu.get_item_metadata(index))))
	problem_button.add_child(problem_menu)
	problem_row = HBoxContainer.new()
	for item: Control in [feedback, problem_button]: problem_row.add_child(item)
	return_button = _button("", func() -> void: visit_return_requested.emit(), "catalog-problem-return")
	return_button.size_flags_horizontal = Control.SIZE_SHRINK_END
	# A long message grows downwards; its actions stay at the top of the clip.
	for button: BookButton in [problem_button, return_button]: button.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	notice_row = BoxContainer.new()
	for item: Control in [problem_row, return_button]: notice_row.add_child(item)
	problem_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for item: Control in [feedback, return_button]: item.visibility_changed.connect(_notice_rows)
	feedback.hide()
	problem_button.hide()
	return_button.hide()
	empty_message = _label("", 22)
	empty_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	scroll = ScrollContainer.new()
	# Child widths are recomputed on resize; old grid minima must not force the
	# entire page beyond the client before that container sort can run.
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	grid = CatalogGrid.new()
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(grid)
	previous_button = _button("", turn_page.bind(-1))
	previous_button.action_id = "catalog-previous"
	previous_button.image = preload("res://art/book/arrow-left.svg")
	page_label = _label("", 16)
	next_button = _button("", turn_page.bind(1))
	next_button.action_id = "catalog-next"
	next_button.image = preload("res://art/book/arrow-right.svg")

## Single-page variant. The book spread overrides only this placement.
func _place_controls() -> void:
	add_theme_constant_override("separation", 10)
	header = HBoxContainer.new()
	add_child(header)
	for item: Control in [category_label, category_choice, filter_button, sort_label,
			sort_choice, direction_button, info_action, quit_action]:
		header.add_child(item)
	add_child(filter_panel)
	for item: Control in [preference_row, summary, notice_row, empty_message, scroll]: add_child(item)
	var pager := HBoxContainer.new()
	pager.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(pager)
	for item: Control in [previous_button, page_label, next_button]: pager.add_child(item)

func present(sessions: Array[Session], slot_status: Array[String], slot_errors: Array[String], error: String, selection: String) -> void:
	feedback.hide()
	load_error = error
	selected_id = selection
	items.clear()
	statuses.clear()
	errors.clear()
	metadata.clear()
	ordinals.clear()
	categories.clear()
	if error.is_empty(): categories = Registry.categories()
	for entry: Dictionary in Registry.entries() if error.is_empty() else []:
		ordinals[entry.id] = ordinals.size()
		metadata[entry.id] = entry
	for index: int in range(sessions.size()):
		var id: String = str(sessions[index].definition.id)
		if not _listed(id): continue
		items[id] = sessions[index]
		statuses[id] = slot_status[index]
		errors[id] = slot_errors[index]
	_remember_slots(slot_status, slot_errors)
	_refresh_menu()
	_render(scroll_vertical)

## Every list, count, filter and preview below works on the listed sessions.
func _listed(_id: String) -> bool:
	return true

static func _alphabetical(name: String) -> String:
	return name.to_lower().replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss")

func _category_before(a: Dictionary, b: Dictionary) -> bool:
	var left := category_keys[a.id]
	var right := category_keys[b.id]
	return a.id < b.id if left == right else left < right

func _refresh_menu() -> void:
	category_keys.clear()
	for category: Dictionary in categories:
		category_keys[category.id] = _alphabetical(labels.category_name(category))
	categories.sort_custom(_category_before)
	category_choice.clear()
	category_tooltip_layout = Vector2.ZERO
	category_choice.add_item(labels.resolve("category_all", {"count":items.size()}))
	category_choice.set_item_metadata(0, "")
	for category: Dictionary in categories:
		category_choice.add_item(labels.resolve("category_count", {
			"name":labels.category_name(category), "count":_ids(category.id).size()}))
		category_choice.set_item_metadata(category_choice.item_count - 1, category.id)
	category_choice.disabled = not load_error.is_empty()
	category_label.text = labels.resolve("category")
	filter_button.tooltip_text = labels.resolve("filter.tip")
	for index: int in range(Preference.CRITERIA.size()):
		sort_choice.set_item_text(index, labels.resolve(Preference.CRITERIA[index]))
	sort_retry.text = labels.resolve("retry")
	problem_button.text = labels.resolve("save.show")
	return_button.text = labels.resolve("save.return")
	for button: BookButton in [problem_button, return_button]: button.accessibility_name = button.text
	_preference_status()
	_icon_label(previous_button, "nav.previous")
	_icon_label(next_button, "nav.next")
	_navigation_text()

func _icon_label(button: Button, key: String) -> void:
	button.tooltip_text = labels.resolve(key)
	button.accessibility_name = button.tooltip_text

func _navigation_text() -> void:
	info_action.text = labels.resolve("nav.info")
	quit_action.text = labels.resolve("nav.quit")

func _ids(category: String) -> Array[String]:
	var result: Array[String] = []
	# Sessions arrive in canonical registry order; no sorting by label or page index.
	for id: String in items:
		if category.is_empty() or metadata.get(id, {}).get("category_id") == category:
			result.append(id)
	return result

func choose_category(id: String) -> void:
	if category_id == id: return
	var selection: Dictionary = filters.duplicate()
	selection.category = id
	_apply_selection(selection)

func open_filters() -> void:
	if not load_error.is_empty(): return
	filter_panel.open(filters, filter_button.get_global_rect(), ui_scale, matching_states, items.is_empty())

func apply_filters(status: String, mode: String, lower: int, upper: int, width: String, height: String, category: String = category_id) -> void:
	var result: Dictionary = Filter.validate(category,status,mode,lower,upper,width,height)
	if result.has("error"):
		filter_panel.invalid(result.error)
		return
	_apply_selection(result.selection)
	filter_panel.hide()

func reset_filters() -> void:
	_apply_selection(Filter.DEFAULTS.duplicate())
	filter_panel.hide()

func _apply_selection(selection: Dictionary) -> void:
	if filters == selection: return
	filters = selection
	end_visit()
	page_index = 0
	_render(0)

func _state(id: String) -> State:
	return State.new(items[id], statuses[id], errors[id])

## Evaluate a validated draft or applied selection over the current profile's
## supplied sessions. Keep registry order until the list sorts the whole result.
func matching_states(selection: Dictionary) -> Dictionary[String, State]:
	var hits: Dictionary[String, State] = {}
	for id: String in items:
		var item: Session = items[id]
		var entry: Dictionary = metadata.get(id, {})
		var state := _state(id)
		if Filter.matches(selection, entry.get("category_id", ""), state,
				item.definition.palette.size() > 1, item.player.width, item.player.height,
				entry.get("difficulty")):
			hits[id] = state
	return hits

func choose_sort(criterion: String) -> void:
	if not criterion in Preference.CRITERIA: return
	if preference.criterion != criterion:
		preference.criterion = criterion
		preference.direction = "desc" if criterion == "added" else "asc"
		end_visit()
		page_index = 0
		_render(0)
	_save_preference()

func reverse_sort() -> void:
	preference.direction = "desc" if preference.direction == "asc" else "asc"
	end_visit()
	page_index = 0
	_render(0)
	_save_preference()

func _save_preference() -> void:
	preference.save_selection()
	_preference_status()

func _process(_delta: float) -> void:
	_preference_status()

func _preference_status() -> void:
	if preference_feedback == null: return
	var message: String = preference.error
	if message.is_empty() and OS.has_feature("web"):
		message = str(JavaScriptBridge.eval("window.picrossStorage.preferenceError || ''", true))
	preference_feedback.text = "" if message.is_empty() else labels.resolve("sort.error")
	preference_row.visible = not message.is_empty()

func _primary(id: String) -> Variant:
	var entry: Dictionary = metadata.get(id, {})
	match preference.criterion:
		"size": return items[id].player.width * items[id].player.height
		"difficulty":
			var difficulty: Variant = entry.get("difficulty")
			return difficulty.get("level") if difficulty is Dictionary else null
		"added": return entry.get("added_at")
		_: return category_keys.get(entry.get("category_id", ""))

func _before(a: String, b: String) -> bool:
	var av: Variant = _primary(a)
	var bv: Variant = _primary(b)
	if av == null and bv != null: return false
	if bv == null and av != null: return true
	if av == bv: return int(ordinals.get(a, 0)) < int(ordinals.get(b, 0))
	return av < bv if preference.direction == "asc" else av > bv

func _direction_description() -> String:
	return labels.resolve("sort." + preference.criterion + "." + preference.direction)

func turn_page(delta: int) -> void:
	reveal_id = ""
	page_index = clampi(page_index + delta, 0, maxi(0, ceili(filtered_ids.size() / float(PAGE_SIZE)) - 1))
	_render(0)

func suspend() -> void:
	filter_panel.hide()
	# The completion screen may load its own reveal while the catalog is hidden.
	for picture: Reveal in reveals: picture.payload = {}

func show_error(id: String, message: String) -> void:
	errors[id] = message
	var index: int = visible_ids.find(id)
	if index >= 0: _diagnose(choices[index], _state(id))
	# A blocked quit/switch remains visible even if the active slot is filtered out.
	_update_feedback()

func _update_feedback() -> void:
	# Filtering never conceals a failed save/flush or an invalid slot. The
	# action beside the message leads to the card, also outside the filter.
	var affected := problem_ids()
	feedback.text = "" if affected.is_empty() else problem_text(affected[0])
	if affected.size() > 1:
		feedback.text += " · " + labels.resolve("save.more", {"count":affected.size()-1})
	feedback.visible = not affected.is_empty()
	problem_button.visible = feedback.visible and load_error.is_empty()
	return_button.visible = not visit.is_empty()
	_layout_notice()

## Affected sheets in registry order: the extent of the header message.
func problem_ids() -> Array[String]:
	var result: Array[String] = []
	for id: String in items:
		if not _problem(id).is_empty(): result.append(id)
	return result

func _problem(id: String) -> String:
	if not items.has(id): return ""
	if statuses.get(id) == "error": return "save.invalid"
	return "" if str(errors.get(id, "")).is_empty() else "save.failed"

## Only the sheet number, never a motif name, even for solved sheets.
func problem_text(id: String) -> String:
	return labels.resolve(_problem(id), {"sheet":labels.sheet(items[id].sheet_ordinal())})

func _remember_slots(slot_status: Array[String], slot_errors: Array[String]) -> void:
	presented_status = slot_status.duplicate()
	presented_errors = slot_errors.duplicate()

## Take over slots that changed since they were presented. Unchanged entries
## keep a message that only this view received through show_error().
func sync_slots(slot_status: Array[String], slot_errors: Array[String]) -> void:
	if slot_status == presented_status and slot_errors == presented_errors: return
	var ids: Array = items.keys()
	for index: int in mini(ids.size(), slot_status.size()):
		if index < presented_status.size() and slot_status[index] == presented_status[index] and slot_errors[index] == presented_errors[index]: continue
		statuses[ids[index]] = slot_status[index]
		errors[ids[index]] = slot_errors[index]
	_remember_slots(slot_status, slot_errors)
	render_at(positions())

## One affected sheet leads straight to its card, several open the choice.
func choose_problem() -> void:
	var affected := problem_ids()
	if affected.size() == 1:
		problem_chosen.emit(affected[0])
		return
	_update_feedback()
	if affected.is_empty(): return
	problem_menu.clear()
	for id: String in affected:
		problem_menu.add_item(problem_text(id))
		problem_menu.set_item_metadata(problem_menu.item_count - 1, id)
	problem_menu.theme = BookControls.popup_theme("catalog-problems", ui_scale, Card.UiText.small_font(Card.UiText.small_size(ui_scale)))
	BookControls.scroll_steps(problem_menu, ui_scale)
	problem_menu.prefer_native_menu = false
	var area := get_viewport_rect()
	var opener := problem_button.get_global_rect()
	problem_menu.max_size = Vector2i(roundi(area.size.x), roundi(minf(480 * ui_scale, area.end.y - opener.end.y)))
	problem_menu.reset_size()
	var place := Vector2(maxf(0, minf(opener.position.x, opener.end.x - problem_menu.size.x)), opener.end.y)
	problem_menu.position = Vector2i(place)
	problem_menu.popup()
	problem_menu.set_focused_item(0)

## Show an affected card without touching filter, order or any save. A sheet
## repaired in the meantime only refreshes the message.
func visit_problem(id: String) -> bool:
	if _problem(id).is_empty():
		_update_feedback()
		return false
	if visit.is_empty():
		visit = {"page":page_index, "positions":positions(), "selection":selected_id,
			"anchor":selected_id if selected_id in visible_ids else ""}
	if not id in shown_ids: shown_ids.append(id)
	selected_id = id
	reveal_id = id
	render_at(positions())
	return true

## Back to page, selection and scroll positions from before the first jump,
## clamped to the present stock.
func leave_visit() -> void:
	if visit.is_empty(): return
	var origin := visit
	var refocus := return_button.has_focus()
	end_visit()
	page_index = origin.page
	selected_id = origin.selection
	render_at(origin.positions)
	if refocus and problem_button.visible: problem_button.grab_focus()

## Forget the visit. The next rendering no longer adds its cards.
func end_visit() -> void:
	visit = {}
	shown_ids.clear()
	reveal_id = ""

func positions() -> Vector2i:
	return Vector2i(scroll_vertical, 0)

func render_at(pair: Vector2i) -> void:
	_render(pair.x)

func _input(event: InputEvent) -> void:
	# As in BookChoice: the press that closes the menu must not reach a control.
	if problem_menu.visible and event is InputEventMouseButton:
		if not Rect2(Vector2(problem_menu.position), Vector2(problem_menu.size)).has_point(event.position):
			get_viewport().set_input_as_handled()

func _render(position: int) -> void:
	problem_menu.hide()
	filter_panel.hide()
	BookButton.dismiss_all(get_tree())
	BookChoice.dismiss_all(get_tree())
	generation += 1
	_clear_cards()
	var hits := matching_states(filters)
	filtered_ids.assign(hits.keys())
	var solved := 0
	for state: State in hits.values():
		if state.earned: solved += 1
	extra_ids.clear()
	for id: String in shown_ids:
		if items.has(id) and not hits.has(id): extra_ids.append(id)
	filtered_ids.append_array(extra_ids)
	filtered_ids.sort_custom(_before)
	if not selected_id in filtered_ids: selected_id = ""
	if reveal_id in filtered_ids:
		var target: int = floori(filtered_ids.find(reveal_id) / float(PAGE_SIZE))
		if target != page_index: position = 0
		page_index = target
	_refresh_header(solved)
	for id: String in _page_ids(): _add_card(id, hits[id] if hits.has(id) else _state(id))
	_layout_cards()
	_restore_scroll.call_deferred(position, generation)
	if not reveal_id.is_empty(): _reveal.call_deferred(generation)

## Scroll and focus follow only after the containers and the restored offsets
## have settled. A newer rendering schedules its own pass.
func _reveal(expected: int) -> void:
	for frame: int in 2:
		if not is_inside_tree(): return
		await get_tree().process_frame
		if generation != expected: return
	var index := visible_ids.find(reveal_id)
	reveal_id = ""
	if index < 0 or not is_visible_in_tree(): return
	var card: Card = choices[index]
	ensure_control_visible(card)
	var action: Control = card.repair if card.repair != null else card.reset
	if action.visible: action.grab_focus()

func _page_ids() -> Array[String]:
	return filtered_ids.slice(page_index * PAGE_SIZE, (page_index + 1) * PAGE_SIZE)

func _clear_cards() -> void:
	for child: Node in grid.get_children():
		# Synchronous release bounds live cards AND reveal textures during page turns.
		grid.remove_child(child)
		child.free()
	choices.clear()
	previews.clear()
	reveals.clear()
	notes.clear()
	reset_buttons.clear()
	repair_buttons.clear()
	visible_ids.clear()

func _refresh_header(solved: int) -> void:
	filter_button.disabled = not load_error.is_empty()
	var active: int = int(not category_id.is_empty()) + int(filters.status != "all") + int(filters.mode != "all") + int(filters.lower>0 or filters.upper>0) + int(filters.width>0 or filters.height>0)
	filter_button.text = labels.resolve("filter.title") if active == 0 else labels.resolve("filter.active", {"count":active})
	filter_button.accessibility_name = filter_button.text
	_update_feedback()
	sort_choice.select(Preference.CRITERIA.find(preference.criterion))
	sort_choice.text = labels.resolve(preference.criterion)
	sort_choice.accessibility_name = labels.resolve("sort.label") + " · " + sort_choice.text
	direction_button.image = load("res://art/book/arrow-up.svg" if preference.direction == "asc" else "res://art/book/arrow-down.svg")
	direction_button.tooltip_text = _direction_description()
	direction_button.accessibility_name = labels.resolve("sort.direction", {"criterion":sort_choice.text, "direction":direction_button.tooltip_text})
	sort_choice.disabled = not load_error.is_empty()
	direction_button.disabled = not load_error.is_empty()
	var page_count: int = maxi(1, ceili(filtered_ids.size() / float(PAGE_SIZE)))
	page_index = clampi(page_index, 0, page_count - 1)
	var count: int = filtered_ids.size() - extra_ids.size()
	summary.text = labels.resolve("summary", {"count":count, "solved":solved, "total":count})
	summary.visible = visible and load_error.is_empty()
	for index: int in range(category_choice.item_count):
		if str(category_choice.get_item_metadata(index)) == category_id: category_choice.select(index)
	category_choice.accessibility_name = category_label.text + " · " + category_choice.text
	empty_message.text = labels.resolve("empty.load" if not load_error.is_empty() else "empty.stock" if items.is_empty() else "empty.matches")
	empty_message.visible = load_error != "profile" and (not load_error.is_empty() or filtered_ids.is_empty())
	page_label.text = labels.resolve("page", {"page":page_index+1, "pages":page_count})
	previous_button.disabled = page_index == 0
	next_button.disabled = page_index + 1 >= page_count
	previous_button.get_parent().visible = page_count > 1

func _restore_scroll(position: int, expected_generation: int) -> void:
	# Container sorting precedes deferred calls; a stale rebuild cannot move a newer page.
	if generation == expected_generation: scroll_vertical = position

func refresh_text() -> void:
	# Leave the draft and its input controls in place, even across a page change.
	generation += 1
	problem_menu.hide()
	BookChoice.dismiss_all(get_tree())
	BookButton.dismiss_all(get_tree())
	var focus := get_viewport().gui_get_focus_owner()
	var anchor := selected_id if selected_id in _page_ids() else ""
	var part := ""
	for card: Card in choices:
		if focus != null and (card == focus or card.is_ancestor_of(focus)):
			anchor = card.action_id
			part = "reset" if focus == card.reset else "repair" if focus == card.repair else "card"
			break
	var offset := scroll_vertical
	filter_panel.refresh_text()
	_refresh_menu()
	if preference.criterion == "category":
		filtered_ids.sort_custom(_before)
		if anchor in filtered_ids:
			page_index = floori(filtered_ids.find(anchor) / float(PAGE_SIZE))
		if not visit.is_empty():
			# The visit began without its added cards.
			var own := filtered_ids.filter(func(id: String) -> bool: return not id in extra_ids)
			var origin: int = own.find(visit.anchor)
			if origin >= 0: visit.page = floori(origin / float(PAGE_SIZE))
	var solved := 0
	for id: String in filtered_ids:
		if not id in extra_ids and _state(id).earned: solved += 1
	_refresh_header(solved)
	var ids := _page_ids()
	if ids != visible_ids:
		_clear_cards()
		# Hidden pages are populated by present() before capture. Never load
		# another spread of reveals while the worksheet owns the textures.
		if visible:
			for id: String in ids: _add_card(id, _state(id))
	else:
		for card: Card in choices: _diagnose(card, card.facts)
	_layout_cards()
	if not part.is_empty() and anchor in visible_ids:
		var target: Control = choices[visible_ids.find(anchor)]
		if part == "reset": target = reset_buttons[anchor]
		if part == "repair": target = repair_buttons[anchor]
		target.grab_focus()
		_restore_focus.call_deferred(weakref(target), generation)
	_restore_scroll.call_deferred(offset, generation)
	if not reveal_id.is_empty(): _reveal.call_deferred(generation)

func _restore_focus(reference: WeakRef, expected: int) -> void:
	if generation != expected or not is_inside_tree(): return
	await get_tree().process_frame
	var target: Control = reference.get_ref()
	if generation == expected and target != null and target.has_focus():
		ensure_control_visible(target)

func _diagnose(card: Card, state: State) -> void:
	card.disabled = state.locked
	card.stars.earned = state.stars
	card.stars.visible = card.stars.earned > 0
	var message: String = ""
	if state.locked: message = labels.resolve("save.locked")
	elif not state.repair.is_empty(): message = labels.resolve("save." + state.repair)
	if not state.save_error.is_empty():
		message += ("\n" if not message.is_empty() else "") + labels.resolve("save.error")
	card.set_diagnosis(message, state)
	_label_card(card)

func _label_card(card: Card) -> void:
	var state := card.facts
	var item: Session = items[card.action_id]
	var entry: Dictionary = metadata.get(card.action_id, {})
	card.sheet_number = labels.sheet(item.sheet_ordinal())
	card.original_title = labels.earned_name(card.action_id, item.album_title()) if state.earned else card.sheet_number
	for category: Dictionary in categories:
		if category.id == entry.get("category_id"): card.detail.text = labels.category_name(category)
	card.set_metadata(item.player.width, item.player.height, item.definition.palette.size() > 1, entry.get("difficulty"))
	card.reset.tooltip_text = labels.resolve("action.restart" if not item.progress_space.is_empty() else "action.reset")
	if card.repair != null: card.set_repair_caption(labels.resolve("action." + state.repair))
	card.status_labels = labels.statuses()
	card.note.text = labels.resolve("status." + state.status)
	var action := labels.resolve("action." + state.action)
	card.accessibility_name = "%s · %s · %s · %s · %s · %s" % [card.original_title,card.detail.text,card.dimensions.text,card.mode_tip.tooltip_text,card.difficulty.text,card.note.text]
	if state.earned:
		card.accessibility_name += " · " + card.sheet_number
	card.accessibility_name += " · " + action
	if card.stars.earned > 0:
		card.accessibility_name += " · " + labels.resolve("best", {"count":card.stars.earned})
	card.reset.accessibility_name = card.reset.tooltip_text + " · " + card.sheet_number + " · " + card.note.text
	if card.repair != null: card.repair.accessibility_name = str(card.repair.get_meta("caption")) + " · " + card.sheet_number + " · " + card.note.text

func _add_card(id: String, facts: State) -> void:
	var item: Session = items[id]
	visible_ids.append(id)
	var column: VBoxContainer = VBoxContainer.new()
	grid.add_child(column)
	var card: Card = Card.new()
	card.labels = labels
	card.action_id = id
	card.content_surface = true
	card.focus_mode = Control.FOCUS_ALL
	card.pressed.connect(func() -> void: opened.emit(id))
	card.recovery_activated.connect(func() -> void: opened.emit(id))
	for state: String in CARD_STROKES:
		var paper = PaperStyle.make("card/"+id, ui_scale, CARD_PAPER)
		paper.stroke_width = CARD_STROKES[state]
		if state == "disabled": paper.ink = Color("a59486")
		card.add_theme_stylebox_override(state, paper)
	# Native focus still drives keyboard input. Only the card overlay is empty.
	card.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	column.add_child(card)
	choices.append(card)
	var leaf: String = labels.sheet(item.sheet_ordinal())
	card.configure(leaf,"",leaf)
	var reset: BookButton = _button("",func() -> void: reset_requested.emit(id))
	reset.action_id = "reset"
	reset.name = "reset-" + id
	reset.image = preload("res://art/book/reset.svg")
	card.add_child(reset)
	card.reset = reset
	reset_buttons[id] = reset
	card.preview.cells = item.player.cells.duplicate()
	card.preview.width = item.player.width
	card.preview.height = item.player.height
	card.preview.palette = item.definition.palette
	card.preview.style_identity = id + "/miniature"
	previews.append(card.preview)
	# Session.reveal remains the only gate; unearned resources are never loaded.
	var earned_payload: Dictionary = item.reveal() if facts.earned else {}
	if not earned_payload.is_empty():
		card.picture.catalog_profile = metadata.get(id, {}).get("catalog_reveal", {})
	card.picture.payload = earned_payload
	reveals.append(card.picture)
	notes.append(card.note)
	if not facts.repair.is_empty():
		var repair: BookButton = _button("",func() -> void: repair_requested.emit(id))
		card.recovery_content.add_child(repair)
		card.add_repair(repair,labels.resolve("action." + facts.repair))
		repair_buttons[id] = repair
	_diagnose(card, facts)

func _available_card_width(half: ScrollContainer) -> float:
	# Keep the same safe band whether the scrollbar is visible or not.
	return maxf(1, half.size.x - half.get_v_scroll_bar().get_combined_minimum_size().x - 2*ui_scale)

func _shared_card_width() -> float:
	return _available_card_width(scroll)

func _layout_cards() -> void:
	if grid == null: return
	if filter_panel != null and filter_panel.visible and filter_panel.ui_scale != ui_scale: filter_panel.hide()
	var gap: int = roundi(12 * ui_scale)
	grid.add_theme_constant_override("h_separation", gap)
	grid.add_theme_constant_override("v_separation", gap)
	# Reserve the actual scrollbar width even before the first container sort.
	var available: float = _shared_card_width()
	var category_names: Array[String] = []
	for category: Dictionary in categories: category_names.append(labels.category_name(category))
	var leaf_names: Array[String] = []
	for item: Session in items.values(): leaf_names.append(labels.sheet(item.sheet_ordinal()))
	var identity: Array = [ui_scale,category_names,leaf_names,labels.statuses()]
	if not choices.is_empty() and identity != card_text_identity:
		card_text_width = choices[0].minimum_text_width(ui_scale,category_names,leaf_names)
		card_text_identity = identity
	for card: Card in choices: card.text_width_budget = card_text_width
	# Complete one-line metadata and two-line categories also bound fallback.
	var minimum_width: float = choices[0].minimum_card_width(ui_scale) if not choices.is_empty() else 280*ui_scale
	var capacity: int = clampi(floori((available + gap) / (minimum_width + gap)), 1, 3)
	grid.arrange(capacity, _available_card_width(scroll))
	var cell_width: float = floorf((available-(capacity-1)*gap)/capacity)
	# One decision for both halves, measured from the entire catalog rather
	# than the current page/status/title. Reflow keeps every control and ID.
	var side_minimum: float = 2*roundf(10*ui_scale)+roundf(112*ui_scale)+roundf(8*ui_scale)+card_text_width
	var sideways: bool = cell_width >= side_minimum
	var desired: float = maxf(minimum_width+8*ui_scale,side_minimum) if sideways else minimum_width+8*ui_scale
	var card_width: float = maxf(minimum_width,minf(desired,cell_width))
	_style_controls(self)
	# The filter opener reserves 16 logical pixels on each side of its text,
	# including the inward HZ focus/pressed contour. Other buttons keep theirs.
	filter_button.custom_minimum_size.x = maxf(44*ui_scale,Card.UiText.width(filter_button.get_theme_font("font"),filter_button.text,Card.UiText.small_size(ui_scale))+32*ui_scale)
	for card: Card in choices:
		card.ui_scale = ui_scale
		card.side_by_side = sideways
		card.side_width_budget = side_minimum
		for state: String in CARD_STROKES:
			card.get_theme_stylebox(state).ui_scale = ui_scale
		card.custom_minimum_size.x = card_width
		card.size.x = card_width
		card.layout_content()
	_layout_notice()
	category_choice.custom_minimum_size.y = 44 * ui_scale
	category_choice.ui_scale = ui_scale
	sort_choice.ui_scale = ui_scale
	# Narrow spreads have their own short label and measurement.
	sort_label.text = labels.resolve("sort.short" if size.x < 1100 * ui_scale else "sort.label")
	sort_label.custom_minimum_size.x = Card.UiText.label_width(sort_label, sort_label.text, roundi(16 * ui_scale))
	# Native OptionButton measures every item, style padding and its arrow.
	# Keep that complete budget instead of a second fixed-width reservation.
	sort_choice.custom_minimum_size = Vector2(44, 44) * ui_scale
	sort_choice.add_theme_font_size_override("font_size", Card.UiText.small_size(ui_scale))
	sort_choice.get_popup().prefer_native_menu = false
	category_choice.get_popup().max_size = Vector2i(roundi(size.x), roundi(minf(480 * ui_scale, size.y * 0.8)))
	category_choice.get_popup().prefer_native_menu = false
	# PopupMenu scrolls vertically but clips overlong individual entries.
	# Its existing tooltip route exposes the entire measured, wrapped label.
	var tooltip_layout := Vector2(roundi(14 * ui_scale), minf(420 * ui_scale, size.x - 56 * ui_scale))
	if category_tooltip_layout != tooltip_layout:
		category_tooltip_layout = tooltip_layout
		for index: int in range(category_choice.item_count):
			var text: String = category_choice.get_item_text(index)
			var full: String = Card.UiText.wrapped(text, int(tooltip_layout.x), tooltip_layout.y)
			category_choice.get_popup().set_item_tooltip(index, full)
	category_choice.tooltip_text = category_choice.get_popup().get_item_tooltip(category_choice.selected) if category_choice.selected >= 0 else ""

func _notice_rows() -> void:
	problem_row.visible = feedback.visible
	notice_row.visible = feedback.visible or return_button.visible

func _notice_width() -> float:
	return size.x

## Keep message and actions in one line while the message stays readable.
func _layout_notice() -> void:
	if notice_row == null: return
	var gap: int = roundi(12 * ui_scale)
	for row: BoxContainer in [notice_row, problem_row]: row.add_theme_constant_override("separation", gap)
	var rest: float = _notice_width() - gap - return_button.get_combined_minimum_size().x
	if problem_button.visible: rest -= gap + problem_button.get_combined_minimum_size().x
	var pixels: int = roundi(float(feedback.get_meta("base_font")) * ui_scale)
	var needed: float = 0
	for word: String in feedback.text.split(" "): needed = maxf(needed, Card.UiText.label_width(feedback, word, pixels))
	needed = maxf(needed, Card.UiText.label_width(feedback, feedback.text, pixels) / 1.7)
	notice_row.vertical = feedback.visible and return_button.visible and rest < needed

func _style_controls(parent: Node) -> void:
	for node: Node in parent.find_children("*", "Label", true, false):
		if node.has_meta("base_font"): node.add_theme_font_size_override("font_size", roundi(float(node.get_meta("base_font")) * ui_scale))
	for node: Node in parent.find_children("*", "Button", true, false):
		if node is BookButton:
			node.ui_scale = ui_scale
			if node.content_surface: continue
			node.add_theme_font_override("font", Card.UiText.small_font(Card.UiText.small_size(ui_scale)))
			node.add_theme_font_size_override("font_size", Card.UiText.small_size(ui_scale))
			# The filter dialog sizes its own footer when opened.
			if filter_panel != null and filter_panel.is_ancestor_of(node): continue
			node.custom_minimum_size = Vector2(44,44)*ui_scale if node.text.is_empty() else Vector2(maxf(44*ui_scale,Card.UiText.width(node.get_theme_font("font"),node.text,Card.UiText.small_size(ui_scale))+(56 if node.image != null else 16)*ui_scale),44*ui_scale)

func ensure_control_visible(control: Control) -> void:
	ensure_in_scroll(scroll,control)

func ensure_in_scroll(scroller: ScrollContainer, control: Control) -> void:
	# A tall card cannot fit entirely. Book and keyboard navigation must still
	# bring its picture into view without clipping the top of the artwork.
	if control is Card and control.size.y > scroller.size.y:
		scroller.ensure_control_visible(control.picture)
	else:
		scroller.ensure_control_visible(control)

static func _ignore_pointer(control: Control) -> void:
	# Only decoration passes through. Each action consumes its own down/up route.
	if control is BaseButton: return
	control.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for child: Node in control.get_children():
		if child is Control: _ignore_pointer(child)

static func _label(text: String, font_size: int) -> Label:
	var result: Label = Label.new()
	result.text = text
	result.set_meta("base_font", font_size)
	result.add_theme_font_size_override("font_size", font_size)
	return result

static func _button(text: String, action: Callable, identifier: String = "") -> BookButton:
	var result: BookButton = BookButton.new()
	result.text = text
	result.action_id = identifier
	result.focus_mode = Control.FOCUS_ALL
	result.pressed.connect(action)
	return result
