extends RefCounted
## KATALOG-DIAGNOSE: from the header message to the affected card and back,
## with the 54 synthetic sheets of the pages process.
const Build = preload("res://tests/catalog_build_cases.gd")
const Main = preload("res://ui/main.gd")
const Single = preload("res://ui/catalog.gd")
const DAMAGED := [3, 29, 41]

class Plain extends Single:
	func _init() -> void: preference = Preference.new(Build.PREFERENCE)

class PlainContent extends Main:
	func _init() -> void: language = LanguagePreference.new(LanguagePreference.RELEASED, "user://catalog-problem-language.txt")
	func create_catalog() -> CatalogView: return Plain.new()

static func id(index: int) -> String:
	return "pz-test-kat2-%03d" % index

static func damage(probe, index: int) -> void:
	for suffix: String in [".json", ".bak"]:
		var file := FileAccess.open(probe.app.store.path_for("kat2_%03d" % index, suffix), FileAccess.WRITE)
		file.store_string("{TEST ONLY damaged")
		file.close()

static func repair(app, index: int) -> void:
	app.slot_status[index] = "fresh"
	app.slot_errors[index] = ""

## The reveal waits for the settled containers and restored offsets.
static func settle(probe) -> void:
	await probe.frames()
	await probe.frames()

static func click(probe, button: Control) -> void:
	var album = probe.app.album
	if "notice_area" in album and album.notice_area.is_ancestor_of(button):
		album.notice_area.ensure_control_visible(button)
		await probe.frames()
	probe.click(button)
	await settle(probe)

## Choose an entry of the open list through its keyboard route.
static func pick(probe, entry: int) -> void:
	probe.app.album.problem_menu.set_focused_item(entry)
	for down: bool in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_ENTER
		event.physical_keycode = KEY_ENTER
		event.pressed = down
		probe.surface.push_input(event, true)
	await settle(probe)

static func state(album) -> Array:
	return [album.page_index, album.positions(), album.selected_id, album.filtered_ids.duplicate(), album.summary.text]

## The whole diagnosis and action stay reachable: the card, or by the existing
## rule of ensure_in_scroll at least its picture, lies inside its half.
static func revealed(probe, target: String, half: ScrollContainer, label: String) -> void:
	var album = probe.app.album
	var index: int = album.visible_ids.find(target)
	probe.check(index >= 0, label + " shows the card")
	if index < 0: return
	var card: Control = album.choices[index]
	var part: Control = card if card.size.y <= half.size.y else card.picture
	probe.check(half.is_ancestor_of(card) and half.get_global_rect().grow(1).encloses(part.get_global_rect()), label + " scrolls its half to the card")
	probe.check((card.repair if card.repair != null else card.reset).has_focus(), label + " focuses the card action")

## Read the stock from disk again. A new application would show the same, but
## its start dominates the time of the shared process.
static func reload(probe) -> void:
	probe.app.rebind_profile(null)
	await probe.frames()

static func run(probe) -> void:
	var app = probe.app
	var album = app.album
	var before: Array = [probe.surface.size, app.ui_scale, app.language.active, album.filters.duplicate(), album.preference.criterion, album.preference.direction]
	var files: Dictionary = probe.save_bytes()
	# Layout, input and state only, no pixels: nothing here needs drawing.
	var drawing: int = probe.surface.render_target_update_mode
	probe.surface.render_target_update_mode = SubViewport.UPDATE_DISABLED
	for index: int in DAMAGED: damage(probe, index)
	probe.surface.size = Vector2i(1280, 720)
	app.set_ui_scale(1.0)
	app.language.choose("de")
	album.reset_filters()
	order(album, "size", "asc")
	await reload(probe)
	await settle(probe)
	var preference: PackedByteArray = FileAccess.get_file_as_bytes(album.preference.path)
	var bytes: Dictionary = probe.save_bytes()
	var held = app.session
	var marker: Dictionary = app.recent.record.duplicate()
	await several(probe)
	await filtered(probe)
	probe.check(FileAccess.get_file_as_bytes(album.preference.path) == preference, "KD jumps and returns keep the sort preference")
	await endings(probe)
	probe.check(app.session == held and app.recent.record == marker, "KD jumps and returns keep session and resume marker")
	await routes(probe)
	await stale(probe)
	probe.check(probe.save_bytes() == bytes, "KD jumps and returns keep every slot byte")
	await card_actions(probe)
	await base(probe)
	for name: String in probe.save_bytes():
		if not files.has(name): DirAccess.remove_absolute(probe.Store.test_root_override.path_join(name))
	probe.check(probe.save_bytes() == files, "KD cases leave the shared stock as found")
	probe.surface.size = before[0]
	probe.surface.render_target_update_mode = drawing
	app.set_ui_scale(before[1])
	app.language.choose(before[2])
	album._apply_selection(before[3])
	order(album, before[4], before[5])
	await reload(probe)
	probe.check(album.visit.is_empty() and album.problem_ids().is_empty(), "KD cases leave no visit or problem behind")

static func order(album, criterion: String, direction: String) -> void:
	album.choose_sort(criterion)
	if album.preference.direction != direction: album.reverse_sort()

static func several(probe) -> void:
	var app = probe.app
	var album = app.album
	probe.check(album.problem_button.visible and album.problem_button.text == "Betroffenes Blatt zeigen" and not album.return_button.visible,
		"KD header offers the jump and no return before it")
	probe.check(album.feedback.text == "Blatt 04: Speicherdaten ungültig. · 2 weitere Speicherprobleme", "KD header names the first sheet and counts the others")
	album.commit_page(2)
	await probe.frames()
	album.scroll.scroll_vertical = 30
	album.right_scroll.scroll_vertical = 50
	album.selected_id = id(49)
	await probe.frames()
	var origin := state(album)
	var fixed: Array = [album.get_global_rect(), album.sort_choice.get_global_rect(), album.scroll.get_global_rect(), album.right_scroll.get_global_rect()]
	await click(probe, album.problem_button)
	var menu: PopupMenu = album.problem_menu
	var entries: Array = []
	for index: int in menu.item_count: entries.append([menu.get_item_text(index), menu.get_item_metadata(index)])
	probe.check(menu.visible and entries == [["Blatt 04: Speicherdaten ungültig.", id(3)], ["Blatt 30: Speicherdaten ungültig.", id(29)], ["Blatt 42: Speicherdaten ungültig.", id(41)]],
		"KD choice lists sheet and problem in registry order without names")
	probe.check(state(album) == origin, "KD opening the choice moves nothing")
	await pick(probe, 1)
	probe.check(not menu.visible and album.page_index == 1 and album.right_scroll.scroll_vertical == 0, "KD choice jumps to the other spread")
	revealed(probe, id(29), album.scroll, "KD left half")
	probe.check(album.return_button.visible and app.book.state == app.book.State.CATALOG and app.book.motion_kind.is_empty(), "KD jump runs without a page motion")
	# A second jump keeps the first origin.
	album.problems_requested.emit()
	await pick(probe, 2)
	revealed(probe, id(41), album.right_scroll, "KD right half")
	probe.check(fixed == [album.get_global_rect(), album.sort_choice.get_global_rect(), album.scroll.get_global_rect(), album.right_scroll.get_global_rect()],
		"KD notices never move cards or controls")
	album.turn_page(1)
	await settle(probe)
	probe.check(album.page_index == 2 and album.return_button.visible, "KD paging keeps the visit")
	await click(probe, album.return_button)
	probe.check(state(album) == origin and not album.return_button.visible and album.visit.is_empty(), "KD return restores page, selection and both offsets")

static func filtered(probe) -> void:
	var app = probe.app
	var album = app.album
	# Solved sheets are the even ones, so none of the damaged odd ones matches.
	repair(app, 3)
	repair(app, 41)
	album.apply_filters("solved", "all", 0, 0, "", "")
	await probe.frames()
	album.commit_page(1)
	await probe.frames()
	var origin := state(album)
	var draft: Dictionary = album.matching_states(album.filters)
	var categories: Array = range(album.category_choice.item_count).map(func(index: int) -> String: return album.category_choice.get_item_text(index))
	await click(probe, album.problem_button)
	probe.check(not album.problem_menu.visible and album.extra_ids == [id(29)], "KD one remaining problem jumps directly to the filtered card")
	revealed(probe, id(29), album.right_scroll, "KD filtered")
	var expected: Array = origin[3].duplicate()
	expected.append(id(29))
	expected.sort_custom(func(a: String, b: String) -> bool: return album.items.keys().find(a) < album.items.keys().find(b))
	probe.check(album.filtered_ids == expected and album.preference.criterion == "size", "KD added card keeps its sorted place")
	probe.check(album.summary.text == origin[4] and album.matching_states(album.filters).keys() == draft.keys() and album.filters.status == "solved"
		and categories == range(album.category_choice.item_count).map(func(index: int) -> String: return album.category_choice.get_item_text(index)),
		"KD count, preview and filter ignore the added card")
	app.language.choose("en-GB")
	app.language.choose("de")
	await settle(probe)
	probe.check(id(29) in album.visible_ids and album.summary.text == origin[4], "KD language change keeps card and count")
	await click(probe, album.return_button)
	probe.check(state(album) == origin and album.extra_ids.is_empty(), "KD return removes the added card")
	# The page number counts the added card: 24 matches plus one need two pages.
	var trimmed: Array = []
	for solved: String in origin[3].slice(24):
		var item = album.items[solved]
		trimmed.append([item, item.completed, item.best_stars])
		item.completed = false
		item.best_stars = 0
	album.render_at(Vector2i.ZERO)
	probe.check(album.filtered_ids.size() == 24 and album.next_button.disabled, "KD synthetic full spread")
	await click(probe, album.problem_button)
	probe.check(album.page_label.text == "Seite 1 von 2" and album.summary.text.begins_with("24 Treffer"), "KD page count includes the added card")
	await click(probe, album.return_button)
	for entry: Array in trimmed:
		entry[0].completed = entry[1]
		entry[0].best_stars = entry[2]
	# No match at all.
	album.apply_filters("all", "all", 0, 0, "1", "1")
	await probe.frames()
	probe.check(album.empty_message.visible, "KD empty selection has its message")
	await click(probe, album.problem_button)
	probe.check(album.visible_ids == [id(29)] and not album.empty_message.visible and album.summary.text.begins_with("0 Treffer"), "KD empty selection shows only the affected card")
	await click(probe, album.return_button)
	probe.check(album.visible_ids.is_empty() and album.empty_message.visible, "KD return restores the empty selection")

static func endings(probe) -> void:
	var album = probe.app.album
	for action: Callable in [
			func() -> void: album.apply_filters("solved", "all", 0, 0, "", ""),
			func() -> void: album.choose_category("voegel"),
			func() -> void: album.reverse_sort(),
			func() -> void: album.choose_sort("category"),
			func() -> void: album.reset_filters()]:
		album.problems_requested.emit()
		await settle(probe)
		var same: Array = [album.page_index, album.positions(), album.visible_ids.duplicate()]
		album.choose_sort(album.preference.criterion)
		album.choose_category(album.category_id)
		await probe.frames()
		probe.check(album.return_button.visible and same == [album.page_index, album.positions(), album.visible_ids], "KD unchanged choices keep the visit")
		action.call()
		await settle(probe)
		probe.check(album.visit.is_empty() and album.extra_ids.is_empty() and not album.return_button.visible
			and album.page_index == 0 and album.positions() == Vector2i.ZERO, "KD a real filter or sort change ends the visit on page one")
	order(album, "size", "asc")

static func information(probe, section: String, shown: Array) -> void:
	var app = probe.app
	var album = app.album
	app.show_information(section)
	await probe.frames()
	probe.check(not album.visible, "KD " + section + " covers the visit")
	app.return_to_work()
	await settle(probe)
	probe.check([album.page_index, album.positions(), album.filtered_ids] == [shown[0], shown[1], shown[3]] and album.return_button.visible,
		"KD " + section + " returns to the added card")

static func routes(probe) -> void:
	var app = probe.app
	var album = app.album
	album.apply_filters("solved", "all", 0, 0, "", "")
	album.choose_sort("category")
	album.commit_page(1)
	await probe.frames()
	album.selected_id = album.visible_ids[1]
	var origin := state(album)
	album.problems_requested.emit()
	await settle(probe)
	var shown := state(album)
	await information(probe, "settings", shown)
	# Another category order moves origin and shown card alike.
	var anchor: String = album.visit.anchor
	app.category_sources.en = JSON.stringify({"format":"picross-categories-preview/v1", "locale":"en",
		"overrides":{"voegel":"Aves", "gebaeude-bauwerke":"Buildings"}}).to_utf8_buffer()
	app.show_information("settings")
	app.language.choose("en-GB")
	app.return_to_work()
	await settle(probe)
	probe.check(id(29) in album.filtered_ids and album.return_button.visible, "KD hidden language change keeps the visit")
	album.leave_visit()
	await settle(probe)
	probe.check(anchor in album.visible_ids and album.selected_id == anchor and album.filtered_ids.size() == origin[3].size(), "KD origin follows its sheet through a new category order")
	app.language.choose("de")
	# The same ways with three solved birds, so few cards are built again.
	album.apply_filters("solved", "all", 0, 0, "", "", "voegel")
	album.problems_requested.emit()
	await settle(probe)
	shown = state(album)
	await information(probe, "help", shown)
	var opened: String = album.visible_ids[0] if album.visible_ids[0] != id(29) else album.visible_ids[1]
	app.book.request_open(opened)
	await probe.frames()
	probe.check(app.work.visible or app.ending.visible, "KD another sheet opens during the visit")
	app.book.request_return()
	await settle(probe)
	probe.check(album.visible and [album.page_index, album.positions(), album.filtered_ids] == [shown[0], shown[1], shown[3]] and album.return_button.visible,
		"KD opened sheet returns to the added card")
	album.leave_visit()
	await settle(probe)
	# Locks: page motion, account and dialogs refuse both actions.
	for closing: bool in [false, true]:
		if closing:
			album.problems_requested.emit()
			await settle(probe)
		var signal_name := "visit_return_requested" if closing else "problems_requested"
		var held := state(album)
		album.locked = true
		album.emit_signal(signal_name)
		album.locked = false
		app.presentation_locked = true
		album.emit_signal(signal_name)
		app.presentation_locked = false
		app.accounts.changing = true
		album.emit_signal(signal_name)
		app.accounts.changing = false
		app._ask_reset_id(id(29))
		album.emit_signal(signal_name)
		app.reset_dialog.hide()
		await settle(probe)
		probe.check(state(album) == held and album.return_button.visible == closing, "KD locked input keeps " + ("the visit" if closing else "the view"))
	app.rebind_profile(null)
	await settle(probe)
	probe.check(album.visit.is_empty() and album.extra_ids.is_empty() and not album.return_button.visible, "KD profile change ends the visit")

static func stale(probe) -> void:
	var app = probe.app
	var album = app.album
	# Three solved birds: one card matters, not a full spread.
	album.apply_filters("solved", "all", 0, 0, "", "", "voegel")
	await probe.frames()
	probe.check(album.problem_ids().size() == DAMAGED.size(), "KD reloaded stock reports every damaged sheet again")
	album.problems_requested.emit()
	await probe.frames()
	repair(app, 3)
	var held: int = album.page_index
	await pick(probe, 0)
	probe.check(album.page_index == held and album.visit.is_empty() and not album.return_button.visible
		and album.feedback.text == "Blatt 30: Speicherdaten ungültig. · 1 weiteres Speicherproblem", "KD a repaired entry jumps nowhere and refreshes the header")
	# A failed save outside the filter, repeated successfully during the visit.
	repair(app, 29)
	repair(app, 41)
	app.slot_errors[5] = "TEST ONLY write failed"
	album.problems_requested.emit()
	await settle(probe)
	probe.check(album.feedback.text == "Blatt 06 konnte nicht gespeichert werden." and album.visible_ids.has(id(5)), "KD failed save leads to its card")
	repair(app, 5)
	app.present_album()
	await settle(probe)
	var card: Control = album.choices[album.visible_ids.find(id(5))] if id(5) in album.visible_ids else null
	probe.check(card != null and not card.recovery.visible and not album.problem_button.visible and album.return_button.visible, "KD saved card stays with its new state until the return")
	await click(probe, album.return_button)
	probe.check(not id(5) in album.visible_ids and not album.notice_row.visible, "KD return works after the problem is gone")

static func card_actions(probe) -> void:
	var app = probe.app
	var album = app.album
	await reload(probe)
	var origin := state(album)
	album.problems_requested.emit()
	await pick(probe, 1)
	var foreign: Dictionary = probe.save_bytes("kat2_029")
	album.ensure_control_visible(album.reset_buttons[id(29)])
	await probe.frames()
	probe.click(album.reset_buttons[id(29)])
	await probe.frames()
	probe.check(app.reset_dialog.visible and app.reset_id == id(29), "KD reset of the added card asks first")
	probe.click(app.reset_dialog.get_ok_button())
	await settle(probe)
	var index: int = album.visible_ids.find(id(29))
	probe.check(app.slot_status[29] == "fresh" and index >= 0 and not album.choices[index].disabled and album.choices[index].facts.status == "new",
		"KD reset card stays visible with its new state")
	probe.check(probe.save_bytes("kat2_029") == foreign, "KD reset touches no other slot")
	await click(probe, album.return_button)
	probe.check([album.page_index, album.positions(), album.filtered_ids] == [origin[0], origin[1], origin[3]], "KD return after the reset restores the view")

## The single page has no book, but the same actions.
static func base(probe) -> void:
	DirAccess.remove_absolute(Build.PREFERENCE)
	var book_app = probe.app
	var mode: int = book_app.book.process_mode
	book_app.book.process_mode = Node.PROCESS_MODE_DISABLED
	book_app.hide()
	var app := PlainContent.new()
	probe.app = app
	probe.surface.add_child(app)
	app.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	app.language.choose("de")
	var album = app.album
	album.apply_filters("solved", "all", 0, 0, "", "")
	await settle(probe)
	album.scroll_vertical = 60
	await probe.frames()
	var origin := state(album)
	probe.check(album.problem_button.is_visible_in_tree(), "KD base catalog offers the jump")
	await click(probe, album.problem_button)
	await pick(probe, 1)
	revealed(probe, id(41), album.scroll, "KD base")
	await click(probe, album.return_button)
	probe.check(state(album) == origin, "KD base return restores the view")
	app.free()
	book_app.show()
	book_app.book.process_mode = mode
	probe.app = book_app
	DirAccess.remove_absolute(Build.PREFERENCE)
