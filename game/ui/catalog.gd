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
const FilterPanel = preload("res://ui/catalog_filters.gd")
const PAGE_SIZE: int = 24
const CARD_PAPER := Color("fff8e8")
const CARD_STROKES := {"normal": 1.15, "hover": 2.1, "pressed": 3.0, "hover_pressed": 3.0, "disabled": 1.15}
signal opened(id: String)
signal reset_requested(id: String)
signal repair_requested(id: String)
signal information_requested
signal quit_requested
var filters: Dictionary = Filter.DEFAULTS.duplicate()
var category_id: String:
	get: return filters.category
	set(value): filters.category = value
var filter_button: BookButton
var filter_panel: FilterPanel
var page_index: int = 0
var selected_id: String = ""
var ui_scale: float = 1.0
var category_choice: OptionButton
var sort_label: Label
var category_tooltip_layout := Vector2.ZERO
var preference: Preference = Preference.new()
var sort_choice: OptionButton
var direction_button: BookButton
var preference_feedback: Label
var summary: Label
var feedback: Label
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
	add_theme_constant_override("separation", 10)
	var top: HBoxContainer = HBoxContainer.new()
	add_child(top)
	var label: Label = _label("Kategorie", 16)
	top.add_child(label)
	category_choice = BookChoice.new()
	category_choice.name = "catalog-category"
	category_choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	category_choice.fit_to_longest_item = false
	category_choice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	category_choice.item_selected.connect(func(index: int) -> void: choose_category(str(category_choice.get_item_metadata(index))))
	top.add_child(category_choice)
	filter_button = _button("Filter", open_filters)
	filter_button.action_id = "catalog-filters"
	filter_button.tooltip_text = "Status, Modus, Schwierigkeit sowie maximale Breite und Höhe filtern"
	top.add_child(filter_button)
	filter_panel = FilterPanel.new()
	add_child(filter_panel)
	filter_panel.submitted.connect(apply_filters)
	filter_panel.reset_requested.connect(reset_filters)
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree(): filter_panel.hide())
	sort_label = _label("Sortieren nach", 16)
	sort_label.autowrap_mode = TextServer.AUTOWRAP_WORD
	top.add_child(sort_label)
	sort_choice = BookChoice.new()
	sort_choice.name = "catalog-sort"
	for title: String in ["Kategorie", "Größe", "Schwierigkeit", "Hinzugefügt"]: sort_choice.add_item(title)
	sort_choice.item_selected.connect(func(index: int) -> void: choose_sort(Preference.CRITERIA[index]))
	top.add_child(sort_choice)
	direction_button = _button("", reverse_sort)
	direction_button.name = "catalog-direction"
	direction_button.action_id = "catalog-direction"
	top.add_child(direction_button)
	top.add_child(_button("Einstellungen / Info", func() -> void: information_requested.emit()))
	top.add_child(_button("Beenden", func() -> void: quit_requested.emit()))
	var preference_row: HBoxContainer = HBoxContainer.new()
	add_child(preference_row)
	preference_feedback = _label("", 15)
	preference_row.add_child(preference_feedback)
	preference_row.add_child(_button("Erneut versuchen", _save_preference))
	summary = _label("", 18)
	add_child(summary)
	feedback = _label("", 15)
	feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	feedback.hide()
	add_child(feedback)
	empty_message = _label("", 22)
	empty_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(empty_message)
	scroll = ScrollContainer.new()
	# Child widths are recomputed on resize; old grid minima must not force the
	# entire page beyond the client before that container sort can run.
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(scroll)
	grid = CatalogGrid.new()
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 14)
	scroll.add_child(grid)
	var pager: HBoxContainer = HBoxContainer.new()
	pager.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(pager)
	previous_button = _button("", turn_page.bind(-1))
	previous_button.action_id = "catalog-previous"
	previous_button.tooltip_text = "Vorherige Seite"
	previous_button.accessibility_name = "Vorherige Seite"
	previous_button.image = preload("res://art/book/arrow-left.svg")
	pager.add_child(previous_button)
	page_label = _label("", 16)
	pager.add_child(page_label)
	next_button = _button("", turn_page.bind(1))
	next_button.action_id = "catalog-next"
	next_button.tooltip_text = "Nächste Seite"
	next_button.accessibility_name = "Nächste Seite"
	next_button.image = preload("res://art/book/arrow-right.svg")
	pager.add_child(next_button)
	resized.connect(_layout_cards)
	scroll.resized.connect(_layout_cards)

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
		items[id] = sessions[index]
		statuses[id] = slot_status[index]
		errors[id] = slot_errors[index]
	category_choice.clear()
	category_tooltip_layout = Vector2.ZERO
	category_choice.add_item("Alle Rätsel (%d)" % items.size())
	category_choice.set_item_metadata(0, "")
	for category: Dictionary in categories:
		category_choice.add_item("%s (%d)" % [category.name, _ids(str(category.id)).size()])
		category_choice.set_item_metadata(category_choice.item_count - 1, category.id)
	category_choice.disabled = not error.is_empty()
	_render(scroll_vertical)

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
	filter_panel.open(filters, filter_button.get_global_rect(), ui_scale)

func apply_filters(status: String, mode: String, lower: int, upper: int, width: String, height: String) -> void:
	var result: Dictionary = Filter.validate(category_id,status,mode,lower,upper,width,height)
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
	page_index = 0
	_render(0)

func _filter_status(id: String) -> String:
	if statuses.get(id) == "error": return "error"
	if items[id].best_stars > 0 and filters.status != "started": return "solved"
	match progress(items[id]):
		"Gelöst": return "solved"
		"Begonnen": return "started"
	return "new"

func _matches(id: String) -> bool:
	var item: Session = items[id]
	var entry: Dictionary = metadata.get(id,{})
	return Filter.matches(filters,str(entry.get("category_id","")),_filter_status(id),item.definition.palette.size()>1,item.player.width,item.player.height,entry.get("difficulty"))

func choose_sort(criterion: String) -> void:
	if not criterion in Preference.CRITERIA: return
	if preference.criterion != criterion:
		preference.criterion = criterion
		preference.direction = "desc" if criterion == "added" else "asc"
		page_index = 0
		_render(0)
	_save_preference()

func reverse_sort() -> void:
	preference.direction = "desc" if preference.direction == "asc" else "asc"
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
	preference_feedback.text = message
	preference_feedback.get_parent().visible = not message.is_empty()

func _primary(id: String) -> Variant:
	var entry: Dictionary = metadata.get(id, {})
	match preference.criterion:
		"size": return items[id].player.width * items[id].player.height
		"difficulty":
			var difficulty: Variant = entry.get("difficulty")
			return difficulty.get("level") if difficulty is Dictionary else null
		"added": return entry.get("added_at")
		_:
			for category: Dictionary in categories:
				if category.id == entry.get("category_id"): return category.order
	return null

func _before(a: String, b: String) -> bool:
	var av: Variant = _primary(a)
	var bv: Variant = _primary(b)
	if av == null and bv != null: return false
	if bv == null and av != null: return true
	if av == bv: return int(ordinals.get(a, 0)) < int(ordinals.get(b, 0))
	return av < bv if preference.direction == "asc" else av > bv

func _direction_description() -> String:
	var ascending: bool = preference.direction == "asc"
	match preference.criterion:
		"size": return "Kleinste zuerst" if ascending else "Größte zuerst"
		"difficulty": return "Sehr leichte zuerst" if ascending else "Sehr schwere zuerst"
		"added": return "Älteste zuerst" if ascending else "Neueste zuerst"
		_: return "Kategorienfolge" if ascending else "Umgekehrte Kategorienfolge"

func turn_page(delta: int) -> void:
	page_index = clampi(page_index + delta, 0, maxi(0, ceili(filtered_ids.size() / float(PAGE_SIZE)) - 1))
	_render(0)

func suspend() -> void:
	filter_panel.hide()
	# The completion screen may load its own reveal while the catalog is hidden.
	for picture: Reveal in reveals: picture.payload = {}

func show_error(id: String, message: String) -> void:
	errors[id] = message
	var index: int = visible_ids.find(id)
	if index >= 0: _diagnose(choices[index], id)
	# A blocked quit/switch remains visible even if the active slot is filtered out.
	_update_feedback()

func _update_feedback() -> void:
	# Filtering never conceals a failed save/flush or an invalid slot. The
	# reset control neutralizes all axes to expose its original recovery card.
	var messages: Array[String] = []
	for id: String in items:
		if not str(errors.get(id,"")).is_empty():
			messages.append(items[id].neutral_title() + ": Speicherfehler: " + str(errors[id]))
		elif statuses.get(id) == "error":
			messages.append(items[id].neutral_title() + ": Speicherdaten ungültig. Filter ggf. im Filterfenster zurücksetzen.")
	feedback.text = messages[0] + (" · %d weitere Speicherprobleme" % (messages.size()-1) if messages.size()>1 else "") if not messages.is_empty() else ""
	feedback.visible = not messages.is_empty()

static func _has_moves(item: Session) -> bool:
	return not item.player.history.is_empty() or item.player.cells.count(-1) != item.player.cells.size()

static func progress(item: Session) -> String:
	if item.completed: return "Gelöst"
	if _has_moves(item): return "Begonnen"
	return "Neu"

func _render(position: int) -> void:
	filter_panel.hide()
	BookButton.dismiss_all(get_tree())
	BookChoice.dismiss_all(get_tree())
	generation += 1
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
	filtered_ids.clear()
	for id: String in items:
		if _matches(id): filtered_ids.append(id)
	filtered_ids.sort_custom(_before)
	if not selected_id in filtered_ids: selected_id = ""
	filter_button.disabled = not load_error.is_empty()
	var active: int = int(not category_id.is_empty()) + int(filters.status != "all") + int(filters.mode != "all") + int(filters.lower>0 or filters.upper>0) + int(filters.width>0 or filters.height>0)
	filter_button.text = "Filter" if active == 0 else "Filter (%d)" % active
	_update_feedback()
	sort_choice.select(Preference.CRITERIA.find(preference.criterion))
	direction_button.image = load("res://art/book/arrow-up.svg" if preference.direction == "asc" else "res://art/book/arrow-down.svg")
	direction_button.tooltip_text = _direction_description()
	direction_button.accessibility_name = "Sortierrichtung (%s): %s" % [sort_choice.text, direction_button.tooltip_text]
	sort_choice.disabled = not load_error.is_empty()
	direction_button.disabled = not load_error.is_empty()
	var page_count: int = maxi(1, ceili(filtered_ids.size() / float(PAGE_SIZE)))
	page_index = clampi(page_index, 0, page_count - 1)
	var solved: int = 0
	for id: String in filtered_ids:
		if (items[id].completed or items[id].best_stars > 0) and statuses[id] != "error": solved += 1
	summary.text = "%d Treffer · %d von %d gelöst" % [filtered_ids.size(), solved, filtered_ids.size()]
	summary.visible = load_error.is_empty()
	for index: int in range(category_choice.item_count):
		if str(category_choice.get_item_metadata(index)) == category_id: category_choice.select(index)
	category_choice.tooltip_text = category_choice.text
	empty_message.text = "Katalog konnte nicht geladen werden.\n" + load_error if not load_error.is_empty() else "Hier gibt es noch keine Rätsel" if items.is_empty() else "Keine Rätsel passen zu diesen Filtern."
	empty_message.visible = not load_error.is_empty() or filtered_ids.is_empty()
	for id: String in filtered_ids.slice(page_index * PAGE_SIZE, (page_index + 1) * PAGE_SIZE):
		_add_card(id)
	page_label.text = "Seite %d von %d" % [page_index + 1, page_count]
	previous_button.disabled = page_index == 0
	next_button.disabled = page_index + 1 >= page_count
	previous_button.get_parent().visible = page_count > 1
	_layout_cards()
	_restore_scroll.call_deferred(position, generation)

func _restore_scroll(position: int, expected_generation: int) -> void:
	# Container sorting precedes deferred calls; a stale rebuild cannot move a newer page.
	if generation == expected_generation: scroll_vertical = position

static func reset_allowed(item: Session, state: String, error: String) -> bool:
	return progress(item) != "Neu" or state in ["error", "recovered", "backup_invalid"] or not error.is_empty()

func _diagnose(card: Card, id: String) -> void:
	var state: String = str(statuses[id])
	var item: Session = items[id]
	card.note.text = "Ungültig" if state == "error" else progress(item)
	card.stars.earned = item.best_stars if state != "error" else 0
	card.stars.visible = card.stars.earned > 0
	var message: String = ""
	if state == "error": message = "Speicherdaten ungültig. Öffnen gesperrt; bitte zurücksetzen."
	elif state == "recovered": message = "Backup geladen. Zum Speichern bitte bewusst übernehmen."
	elif state == "backup_invalid": message = "Backup beschädigt. Zum Speichern bitte erneuern."
	if not str(errors[id]).is_empty():
		message += ("\n" if not message.is_empty() else "") + "Speicherfehler: " + str(errors[id])
	card.set_diagnosis(message, reset_allowed(item,state,str(errors[id])), _has_moves(item))
	var action: String = "Öffnen gesperrt" if state == "error" else "Ansehen" if item.completed else "Fortsetzen" if card.note.text == "Begonnen" else "Spielen"
	card.accessibility_name = "%s · %s · %s · %s · %s · %s" % [card.original_title,card.detail.text,card.dimensions.text,card.mode_tip.tooltip_text,card.difficulty.text,card.note.text]
	if card.original_title != card.sheet_number:
		card.accessibility_name += " · " + card.sheet_number
	card.accessibility_name += " · " + action
	if card.stars.earned > 0:
		card.accessibility_name += " · " + Card.PerformanceStars.rating_text("Bestleistung", card.stars.earned)
	card.reset.accessibility_name = card.reset.tooltip_text + " · " + card.sheet_number + " · " + card.note.text
	if card.repair != null: card.repair.accessibility_name = str(card.repair.get_meta("caption")) + " · " + card.sheet_number + " · " + card.note.text

func _add_card(id: String) -> void:
	var item: Session = items[id]
	visible_ids.append(id)
	var column: VBoxContainer = VBoxContainer.new()
	grid.add_child(column)
	var card: Card = Card.new()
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
	card.disabled = statuses[id] == "error"
	column.add_child(card)
	choices.append(card)
	var leaf: String = item.neutral_title().split(" · ")[0]
	var meta: String = ""
	for category: Dictionary in categories:
		if category.id == metadata.get(id, {}).get("category_id"): meta = str(category.name)
	var earned: bool = (item.completed or item.best_stars > 0) and statuses[id] != "error"
	card.configure(item.album_title() if earned else leaf,meta,leaf)
	card.set_metadata(item.player.width,item.player.height,item.definition.palette.size() > 1,metadata.get(id,{}).get("difficulty"))
	var reset: BookButton = _button("",func() -> void: reset_requested.emit(id))
	reset.action_id = "reset"
	reset.name = "reset-" + id
	reset.image = preload("res://art/book/reset.svg")
	reset.tooltip_text = "Neuer Versuch" if not item.progress_space.is_empty() else "Rätsel zurücksetzen"
	reset.accessibility_name = reset.tooltip_text + " · " + leaf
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
	var earned_payload: Dictionary = item.reveal() if statuses[id] != "error" else {}
	if not earned_payload.is_empty():
		card.picture.catalog_profile = metadata.get(id, {}).get("catalog_reveal", {})
	card.picture.payload = earned_payload
	reveals.append(card.picture)
	notes.append(card.note)
	if statuses[id] in ["recovered", "backup_invalid"]:
		var repair: BookButton = _button("",func() -> void: repair_requested.emit(id))
		card.recovery_content.add_child(repair)
		card.add_repair(repair,"Backup erneuern" if statuses[id] == "backup_invalid" else "Backup übernehmen")
		repair_buttons[id] = repair
	_diagnose(card,id)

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
	for category: Dictionary in categories: category_names.append(str(category.name))
	var leaf_names: Array[String] = []
	for item: Session in items.values(): leaf_names.append(item.neutral_title().split(" · ")[0])
	var identity: Array = [ui_scale,category_names,leaf_names]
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
	category_choice.custom_minimum_size.y = 44 * ui_scale
	category_choice.ui_scale = ui_scale
	sort_choice.ui_scale = ui_scale
	# Wrap the two-word label at narrow widths; every action and the usual
	# category names keep their budgets without adding another toolbar row.
	sort_label.custom_minimum_size.x = Card.UiText.label_width(sort_label, "Sortieren" if size.x < 1100 * ui_scale else "Sortieren nach", roundi(16 * ui_scale))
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

func _style_controls(parent: Node) -> void:
	for node: Node in parent.find_children("*", "Label", true, false):
		if node.has_meta("base_font"): node.add_theme_font_size_override("font_size", roundi(float(node.get_meta("base_font")) * ui_scale))
	for node: Node in parent.find_children("*", "Button", true, false):
		if node is BookButton:
			node.ui_scale = ui_scale
			if node.content_surface: continue
			node.add_theme_font_override("font", Card.UiText.small_font(Card.UiText.small_size(ui_scale)))
			node.add_theme_font_size_override("font_size", Card.UiText.small_size(ui_scale))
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

static func _button(text: String, action: Callable) -> BookButton:
	var result: BookButton = BookButton.new()
	result.text = text
	result.action_id = text
	result.focus_mode = Control.FOCUS_ALL
	result.pressed.connect(action)
	return result
