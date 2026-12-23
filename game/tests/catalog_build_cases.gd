extends RefCounted
## KATALOG-AUFBAU: both catalog variants bind every control by reference. A
## neutral extra header control and another order must not move any action.
const Main = preload("res://ui/main.gd")
const BookFixture = preload("res://tests/book_fixture.gd")
const Spread = preload("res://book/catalog.gd")
const Single = preload("res://ui/catalog.gd")
const PREFERENCE := "user://catalog-build-preference.json"

class Header:
	static func shuffle(row: Control) -> void:
		for child: Node in row.get_children(): row.move_child(child, 0)
		var extra := Button.new()
		extra.name = "neutral"
		extra.text = "?"
		row.add_child(extra)
		row.move_child(extra, 0)

class ShuffledSpread extends Spread:
	func _init() -> void: preference = Preference.new(PREFERENCE)
	func _place_controls() -> void:
		super._place_controls()
		for row: Control in [navigation, category_choice.get_parent(), sort_choice.get_parent()]: Header.shuffle(row)

class ShuffledSingle extends Single:
	func _init() -> void: preference = Preference.new(PREFERENCE)
	func _place_controls() -> void:
		super._place_controls()
		Header.shuffle(header)

class BookContent extends BookFixture.ImmediateContent:
	var quits := 0
	var sections: Array[String] = []
	func _init() -> void: language = Main.LanguagePreference.new(Main.LanguagePreference.RELEASED, "user://catalog-build-language.txt")
	func create_catalog() -> CatalogView: return ShuffledSpread.new()
	func leave_app() -> void: quits += 1
	func show_information(section: String = "settings") -> void:
		sections.append(section)
		super.show_information(section)

class SingleContent extends Main:
	var quits := 0
	var sections: Array[String] = []
	func _init() -> void: language = LanguagePreference.new(LanguagePreference.RELEASED, "user://catalog-build-language.txt")
	func create_catalog() -> CatalogView: return ShuffledSingle.new()
	func leave_app() -> void: quits += 1
	func show_information(section: String = "settings") -> void:
		sections.append(section)
		super.show_information(section)

## Every connection of the page's catalog controls, to find doubled bindings.
static func bindings(app: Control) -> Dictionary:
	var result := {}
	var album: Control = app.album
	for node: Node in [album, album.info_action, album.quit_action, album.category_choice, album.sort_choice,
			album.direction_button, album.filter_button, album.filter_panel, album.sort_retry,
			album.previous_button, album.next_button, album.scroll]:
		for item: Dictionary in node.get_signal_list():
			var count := node.get_signal_connection_list(item.name).size()
			if count > 0: result["%s/%s" % [node.get_instance_id(), item.name]] = count
	return result

static func counts(app: Control) -> Array:
	return [app.find_children("*", "", true, false).size(), int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)),
		bindings(app)]

## Real pointer clicks: each action once, also after repeated visits.
static func actions(r: SceneTree, targets: Array, variant: String) -> void:
	var app: Control = r.app
	var album: Control = app.album
	r.check(app.find_children("neutral", "Button", true, false).size() >= 1, variant + " neutral header control present")
	for name: String in ["catalog-category", "catalog-sort", "catalog-direction"]:
		r.check(app.find_children(name, "", true, false).size() == 1, variant + " builds one " + name)
	r.check(album.category_label.text == album.labels.resolve("category"), variant + " category caption bound by reference")
	var stable: Array = []
	for visit: int in 3:
		for target: Array in targets:
			app.sections.clear()
			r.click(target[0])
			await r.frames()
			r.check(app.sections == [target[1]] and app.information.visible and app.quits == visit,
				"%s %s action opens exactly once, visit %d" % [variant, target[1], visit])
			app.return_to_work()
			await r.frames()
			r.check(album.visible and not app.information.visible, variant + " information returns to the catalog")
		app.sections.clear()
		r.click(album.quit_action)
		await r.frames()
		r.check(app.quits == visit+1 and app.sections.is_empty() and album.visible, "%s quit acts exactly once, visit %d" % [variant, visit])
		# The first visit may create lazy help content; later ones add nothing.
		if visit == 0: stable = counts(app)
		else: r.check(counts(app) == stable, "%s visit %d adds no control, orphan or binding" % [variant, visit])
	r.click(album.direction_button)
	await r.frames()
	r.check(album.preference.direction == "desc", variant + " direction reverses once")
	r.click(album.direction_button)
	await r.frames()
	r.check(album.preference.direction == "asc", variant + " direction returns once")
	r.click(album.filter_button)
	await r.frames()
	r.check(album.filter_panel.visible, variant + " filter opens")
	album.filter_panel.hide()
	r.click(album.next_button)
	await r.frames()
	r.check(album.page_index == 1 and album.scroll_vertical == 0, variant + " next turns one page")
	r.click(album.previous_button)
	await r.frames()
	r.check(album.page_index == 0, variant + " previous turns one page")

## The wrapped empty message has its real height only after a container pass.
## A layout before that must not leave the footer below the paper.
static func empty(r: SceneTree) -> void:
	BookFixture.dispose(r.app)
	r.app = BookFixture.attach(r.surface, BookContent)
	r.app.language.choose("de")
	await r.frames()
	var paper: Rect2 = r.app.book.projected_paper(false, -1).merge(r.app.book.projected_paper(false, 1))
	for button: Control in [r.app.album.previous_button, r.app.album.next_button]:
		r.check(button.is_visible_in_tree() and paper.encloses(button.get_global_rect()),
			"Footer stays on the paper from the first start without cards")

static func run(r: SceneTree) -> void:
	DirAccess.remove_absolute(PREFERENCE)
	var saved: Dictionary = r.save_bytes()
	await r.new_app(BookContent)
	var app: Control = r.app
	var album: Control = app.album
	r.check(app.page.get_children().filter(func(node: Node) -> bool: return node is Single) == [album]
		and album.get_parent() == app.page, "Book builds its spread as the only catalog")
	r.check(album.header == null and album.get_children() == [album.filter_panel, album.spread], "Book spread holds no leftover header")
	for item: Control in [album.summary, album.notice_area, album.navigation]:
		r.check(item.get_parent() == app.page, "Book page owns the spread's header groups")
	await actions(r, [[album.settings_button, "settings"], [album.help_button, "help"]], "Book")
	album.scroll.scroll_vertical = 40
	album.right_scroll.scroll_vertical = 90
	await r.frames()
	r.check(album.positions() == Vector2i(40, 90), "Book halves scroll independently")
	album.locked = true
	var before: Array = [album.page_index, album.preference.direction, album.filters.duplicate(), album.positions()]
	for button: Control in [album.next_button, album.direction_button, album.filter_button]: r.click(button)
	await r.frames()
	r.check(before == [album.page_index, album.preference.direction, album.filters, album.positions()]
		and not album.filter_panel.visible, "Locked book catalog ignores paging, sorting and filter")
	album.locked = false
	BookFixture.dispose(app)
	# The single page is no book route. It starts from its own scene class.
	app = SingleContent.new()
	r.app = app
	r.surface.add_child(app)
	app.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	await r.frames()
	album = app.album
	r.check(album.visible and not album is Spread and album.header.is_ancestor_of(album.info_action)
		and r.app.choices.size() == 24, "Base scene starts in the single-page catalog")
	await actions(r, [[album.info_action, "settings"]], "Single page")
	app.free()
	r.app = null
	r.check(r.save_bytes() == saved, "Building and visiting either catalog writes no puzzle save")
	DirAccess.remove_absolute(PREFERENCE)
