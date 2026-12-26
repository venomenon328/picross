extends RefCounted
## KAMP-D: the real book on the chapter map, in its own test profile. Chapters
## and English texts are fixed examples, never the delivered ones.
const CampaignTest = preload("res://model/campaign_test_mode.gd")
const Campaign = preload("res://book/campaign.gd")
const Data = preload("res://model/campaign_data.gd")
const Access = preload("res://model/campaign_access.gd")
const Registry = preload("res://model/content_registry.gd")
const Store = preload("res://model/save_store.gd")
const BookFixture = preload("res://tests/book_fixture.gd")
const Archive = preload("res://tests/time_archive_store_cases.gd")
const Miniature = preload("res://ui/miniature.gd")
const Reveal = preload("res://ui/reveal.gd")
const Ink = preload("res://ui/catalog_ink.gd")
const CatalogText = preload("res://ui/catalog_text.gd")
const NAME := "kartentest"
const FILE := "user://campaign-map-cases.json"
const CHAPTERS := "res://tests/fixtures/campaign/map.json"
const SIZES := [[Vector2i(1280, 720), 1.25], [Vector2i(1920, 1080), 1.0], [Vector2i(2560, 1440), 1.0]]

static func run(r: SceneTree) -> void:
	var saves: String = Store.test_root_override
	var size: Vector2i = r.surface.size
	var drawing: SubViewport.UpdateMode = r.surface.render_target_update_mode
	# The product's own profile opening, isolated only by the test mode.
	Store.test_root_override = ""
	_remove("user://campaign-test-" + NAME)
	var before := _files("user://p1")
	Campaign.source = FILE
	# The cases read state, not pixels: draw only for the review images.
	r.surface.render_target_update_mode = SubViewport.UPDATE_DISABLED
	await refused(r)
	await play(r, chapters())
	await layouts(r)
	await bonus(r)
	r.check(_files("user://p1") == before, "KAMP-D the regular profile gets no file")
	_remove("user://campaign-test-" + NAME)
	DirAccess.remove_absolute(FILE)
	Campaign.source = ""
	CampaignTest.configure("")
	Store.test_root_override = saves
	r.surface.size = size
	r.surface.render_target_update_mode = drawing
	await r.new_app()
	r.check(r.app.campaign == null and r.app.album.map == null and r.app.album.navigation.get_child_count() == 3 and r.app.album.view == "catalog"
		and not DirAccess.dir_exists_absolute("user://campaign-test-" + NAME), "KAMP-D the regular start has no map, no view pair and no test profile")

static func _files(path: String) -> Dictionary:
	var result := {}
	if not DirAccess.dir_exists_absolute(path): return result
	for name: String in DirAccess.get_files_at(path): result[path.path_join(name)] = FileAccess.get_sha256(path.path_join(name))
	for name: String in DirAccess.get_directories_at(path): result.merge(_files(path.path_join(name)))
	return result

static func _remove(path: String) -> void:
	if not DirAccess.dir_exists_absolute(path): return
	for name: String in DirAccess.get_directories_at(path): _remove(path.path_join(name))
	for name: String in DirAccess.get_files_at(path): DirAccess.remove_absolute(path.path_join(name))
	DirAccess.remove_absolute(path)

## Two example layouts over the visible synthetic puzzles, in catalog order.
static func chapters() -> Array:
	return JSON.parse_string(FileAccess.get_file_as_string(CHAPTERS)).chapters

## The map shows the bare ID of a chapter without a German source name.
static func named(id: String, text: String) -> String:
	return text if CatalogText.DE.has("chapter." + id) else id

static func write(value: Array) -> void:
	var file := FileAccess.open(FILE, FileAccess.WRITE)
	file.store_string(JSON.stringify({"format":Data.FORMAT, "chapters":value}))
	file.close()

static func start(r: SceneTree, value: Array) -> void:
	write(value)
	CampaignTest.configure(NAME)
	await r.new_app(r.CampaignContent)
	await r.frames()

static func fit(r: SceneTree, size: Vector2i, scale: float) -> void:
	r.surface.size = size
	await r.frames()
	r.app.set_ui_scale(scale)
	await r.frames()

static func motion(r: SceneTree, point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	r.surface.push_input(event, true)
	await r.frames()

static func key(r: SceneTree, code: Key) -> void:
	for down: bool in [true, false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = down
		r.surface.push_input(event, true)
	await r.frames()

## D-01 combined and invalid switches start nothing.
static func refused(r: SceneTree) -> void:
	for row: Array in [["karte", true, "time"], ["Karte 1", false, "name"], ["-a", false, "name"], ["../p1", false, "name"]]:
		CampaignTest.configure(row[0], row[1])
		r.check(CampaignTest.problem() == row[2] and not CampaignTest.active() and CampaignTest.base().is_empty(), "KAMP-D refused switch: %s" % row[0])
	CampaignTest.configure("karte", true)
	BookFixture.dispose(r.app)
	r.app = BookFixture.attach(r.surface, r.CampaignContent)
	await r.frames()
	var message: Label = r.app.get_node("start-refused")
	r.check(r.app.album == null and r.app.account_profile == null and message.text.contains("time test mode") and not DirAccess.dir_exists_absolute("user://campaign-test-karte"), "KAMP-D a combined start is refused with a reason and opens no profile")

static func solve(r: SceneTree) -> void:
	r.app._time_action(r.app.TimeAction.CELL)
	Archive.solve(r.app.session)
	r.app._on_commit()
	if r.app.reveal_view.active: r.app.reveal_view.finish()
	await r.frames()

static func back(r: SceneTree) -> void:
	r.app.book.request_return()
	await r.frames()

## The count belongs to the catalog. No layout call here: the ways themselves
## must leave the map header free.
static func counted(r: SceneTree, shown: bool, label: String) -> void:
	r.check(r.app.album.map_shown() != shown and r.app.album.summary.is_visible_in_tree() == shown, "KAMP-D the match count is %s: %s" % ["shown" if shown else "hidden", label])

static func uncounted_ways(r: SceneTree, label: String) -> void:
	var map: Control = r.app.album.map
	r.click(map.next_button)
	await r.frames()
	counted(r, false, label + ", turned forward")
	r.click(map.previous_button)
	await r.frames()
	counted(r, false, label + ", turned back")
	r.app.show_information("settings")
	await r.frames()
	r.app.return_to_work()
	await r.frames()
	counted(r, false, label + ", back from settings")

## One arm of the first chapter to its goal, over every way into a puzzle.
static func play(r: SceneTree, value: Array) -> void:
	await start(r, value)
	await fit(r, Vector2i(1920, 1080), 1.0)
	var app: Control = r.app
	var map: Control = app.album.map
	var node := func(index: int) -> String: return value[0].nodes[index].puzzle
	var first: String = node.call(0)
	var junction: String = node.call(3)
	var rare: String = node.call(6)
	r.check(app.account_profile._guest and app.account_profile._timed and app.account_profile._root.begins_with("user://campaign-test-%s/" % NAME) and app.accounts.access.server.is_empty()
		and not app.accounts.can_authenticate("login") and not app.accounts.can_authenticate("register") and app.accounts.access.accounts().is_empty(), "KAMP-D the test profile is an isolated guest without sign-in")
	r.check(app.album.map_shown() and map.visible and not app.album.spread.visible and map.nodes.size() == 13 and app.choices.is_empty() and app.campaign.chapter_id == "example-coast", "KAMP-D the map is the first view and opens the first chapter")
	r.check(app.album.items.keys() == [first, node.call(1), node.call(2)], "KAMP-D the catalog holds only the open starts")
	counted(r, false, "start")
	await uncounted_ways(r, "catalog not opened yet")
	# D-06: each route meets the same check, and nothing gets activated.
	var bound: RefCounted = app.session
	var locked := Vector2(map.node_of(junction).get_global_rect().get_center())
	r.click_at(locked)
	r.check(app.book.state == app.book.State.CATALOG, "KAMP-D a click on a locked node opens nothing")
	r.check(map.node_of(junction).has_focus(), "KAMP-D a locked node takes focus")
	app.select_by_id(junction)
	r.check(not app.book.request_open(junction) and not app.activate(junction), "KAMP-D catalog and direct opening reject a locked puzzle")
	app.recent.edited(app.sessions[app.session_indices[junction]])
	r.check(app.recent_id().is_empty(), "KAMP-D resume does not offer a locked puzzle")
	app.resume_recent()
	app._ask_reset_id(junction)
	r.check(app.reset_id.is_empty() and not app.reset_dialog.visible, "KAMP-D no new attempt of a locked puzzle")
	app.reset_id = junction
	var version: int = int(app.account_profile.status().local)
	app._reset_selected()
	app._cancel_reset()
	r.check(app.session == bound and app.work.visible == false and int(app.account_profile.status().local) == version, "KAMP-D no route activated or changed the locked puzzle")
	await tips(r, value)
	# D-08: open with the pointer, begin, return to the same chapter and focus.
	r.click_at(map.node_of(first).get_global_rect().get_center())
	await r.frames()
	r.check(app.book.state == app.book.State.WORK and str(app.session.definition.id) == first and map.nodes.is_empty(), "KAMP-D an open node opens its puzzle and releases the map")
	app._time_action(app.TimeAction.CELL)
	app.session.player.commit([{"index":0, "before":-1, "after":0}])
	app._on_commit()
	await back(r)
	r.check(app.album.map_shown() and map.node_of(first).state == "started" and map.node_of(first).pencil != null and map.focus_id() == first and map.tip == null, "KAMP-D returning keeps view and focus and shows the begun state")
	counted(r, false, "catalog not opened yet, back from a puzzle")
	map.show_tip(map.node_of(first))
	r.check(map.tip.picture is Miniature and map.tip.lines[0].text == "In progress", "KAMP-D a begun puzzle previews the own marks")
	r.click_at(map.node_of(first).get_global_rect().get_center())
	await r.frames()
	await solve(r)
	await back(r)
	r.check(map.node_of(first).state == "solved" and map.node_of(first).picture != null and map.node_of(junction).state == "new" and map.node_of(junction).emphasized and app.campaign.row().miles == 1, "KAMP-D a completion earns miles, shows the picture and emphasizes the opened node")
	map.show_tip(map.node_of(first))
	r.check(map.tip.picture is Reveal and map.tip.lines[0].text.begins_with("TEST ONLY Motiv") and map.tip.lines[1].text == "Solved", "KAMP-D a solved puzzle shows name and picture")
	var again: String = map.tip.lines[0].text
	# D-07 and return to the catalog: emphasis ends when the map is left.
	r.click(app.album.catalog_button)
	await r.frames()
	r.check(not app.album.map_shown() and not map.visible and app.album.spread.visible and map.nodes.is_empty() and app.choices.size() == 4 and app.album.summary.text == "4 matches · 1 of 4 solved" and app.album.category_choice.get_item_text(0).contains("4"), "KAMP-D the catalog lists and counts only accessible puzzles")
	counted(r, true, "catalog")
	r.check(app.album.matching_states(app.album.Filter.DEFAULTS).size() == 4, "KAMP-D the filter preview counts only accessible puzzles")
	r.click(app.choices[app.album.visible_ids.find(junction)])
	await r.frames()
	await back(r)
	r.check(not app.album.map_shown() and app.album.visible_ids.size() == 4, "KAMP-D a puzzle opened from the catalog returns there")
	counted(r, true, "catalog, back from a puzzle")
	# A repeated attempt keeps name and picture.
	app._ask_reset_id(first)
	r.check(app.reset_dialog.visible, "KAMP-D an accessible puzzle offers a new attempt")
	app._reset_selected()
	app._cancel_reset()
	app.reset_dialog.hide()
	r.click(app.album.map_button)
	await r.frames()
	map.show_tip(map.node_of(first))
	r.check(map.node_of(first).state == "solved" and not map.node_of(junction).emphasized and map.tip.lines[0].text == again and map.tip.picture is Reveal, "KAMP-D a new attempt keeps the earned node, the emphasis is gone")
	counted(r, false, "back from the catalog")
	# KATALOG-DIAGNOSE on the map: the jump needs a card, so it opens the catalog.
	app.album.show_error(junction, "synthetic")
	app._layout_book()
	await r.frames()
	r.check(app.album.problem_button.is_visible_in_tree() and not app.album.return_button.visible, "KAMP-D the map offers the jump to a save problem")
	r.click(app.album.problem_button)
	await r.frames()
	await r.frames()
	r.check(not app.album.map_shown() and junction in app.album.visible_ids and app.album.selected_id == junction and app.album.return_button.is_visible_in_tree(), "KAMP-D the jump from the map shows the affected card in the catalog")
	app.album.visit_return_requested.emit()
	await r.frames()
	r.check(app.album.map_shown() and map.nodes.size() == 13 and app.album.visit.is_empty() and not app.album.return_button.visible, "KAMP-D the return leads back to the map")
	app.album.show_error(junction, "")
	app.album.present(app.sessions, app.slot_status, app.slot_errors, app.catalog_error, app.album.selected_id)
	await r.frames()
	r.check(not app.album.problem_button.is_visible_in_tree(), "KAMP-D the solved problem leaves the map")
	# D-08: only the next locked chapter is reachable by turning.
	r.check(app.campaign.pages() == ["example-coast", "example-hills"] and map.previous_button.disabled and not map.next_button.disabled, "KAMP-D the next locked chapter is reachable")
	r.click(map.next_button)
	await r.frames()
	r.check(app.campaign.chapter_id == "example-hills" and map.nodes.is_empty() and map.next_button.disabled and map.travel_label.text == "Locked: first solve a goal in “%s” (0 of 1)." % named("example-coast", "Example: Coastal Path"), "KAMP-D a locked chapter shows its condition instead of nodes")
	counted(r, false, "catalog opened before, turned forward")
	r.check(app.book.context().chapter == "example-hills" and app.book.context().page == 1, "KAMP-D the visit keeps the chapter")
	r.click(map.previous_button)
	await r.frames()
	counted(r, false, "catalog opened before, turned back")
	# D-09: the first arm is recorded in play and read by the next start.
	for index: int in [3, 6, 7]:
		r.check(app.book.request_open(node.call(index)), "KAMP-D open on the route: %d" % index)
		await r.frames()
		await solve(r)
		await back(r)
	r.check(app.account_profile._choices.record.junctions == {"coast-fork":"rare"}, "KAMP-D the first arm is recorded")
	var master: String = node.call(12)
	map.show_tip(map.node_of(master))
	r.check(map.node_of(master).state == "locked" and map.tip.lines[-1].text == "Locked: first solve a puzzle on the way here (0 of 1).", "KAMP-F a master waits for its goal: " + map.tip.lines[-1].text)
	map.dismiss_tip()
	r.check(map.node_of(node.call(9)).state == "locked" and map.node_of(node.call(10)).state == "new" and map.paths.any(func(path: Dictionary) -> bool: return path.firm and path.to == rare), "KAMP-D miles and path open the goal of the taken arm only")
	app.show_information("settings")
	await r.frames()
	app.return_to_work()
	await r.frames()
	counted(r, false, "catalog opened before, back from settings")
	r.check(app.album.map_shown() and map.nodes.size() == 13 and map.node_of(node.call(10)).emphasized, "KAMP-D settings return to the map and keep the emphasis")
	r.check(app.book.request_open(node.call(10)), "KAMP-D the goal opens")
	await r.frames()
	await solve(r)
	await back(r)
	r.check(app.campaign.pages().size() == 2 and app.campaign.access.chapters[1].open and map.travel_label.text == "Goal reached. The way onwards is open.", "KAMP-D the first goal opens the next chapter")
	map.show_tip(map.node_of(master))
	r.check(map.node_of(master).state == "locked" and map.tip.lines[-1].text.contains("7") and map.tip.lines[-1].text.contains("9") and map.paths.any(func(path: Dictionary) -> bool: return path.firm and path.from == node.call(10) and path.to == master), "KAMP-F behind the solved goal its master names the missing miles: " + map.tip.lines[-1].text)
	map.dismiss_tip()
	# Completion clears the recent marker. Start another puzzle to leave a real one.
	r.check(app.book.request_open(node.call(1)), "KAMP-D open another start")
	await r.frames()
	app._time_action(app.TimeAction.CELL)
	app.session.player.commit([{"index":0, "before":-1, "after":0}])
	app._on_commit()
	await back(r)
	counted(r, false, "catalog opened before, back from a puzzle")
	var root: String = app.account_profile._root
	await start(r, value)
	app = r.app
	r.check(app.account_profile._root == root and app.account_profile._choices.record.junctions == {"coast-fork":"rare"} and app.campaign.access.chapters[0].solved == 5 and app.campaign.opened.is_empty(), "KAMP-D a restart reads progress and choice")
	r.check(app.album.map_shown() and app.campaign.chapter_id == "example-coast", "KAMP-D a restart opens the chapter of the recent puzzle")
	# D-10: the same map in German.
	app.language.choose("de")
	await r.frames()
	r.check(app.album.map.chapter_title.text == CatalogText.DE.get("chapter.example-coast", "example-coast") and app.album.map.miles_label.text == CatalogText.DE["campaign.miles"].format({"earned":7, "available":20}) and app.album.map_button.tooltip_text == CatalogText.DE["nav.map"] and app.album.map.nodes.size() == 13, "KAMP-D the open map changes to German: " + app.album.map.miles_label.text)
	app.language.choose("en-GB")
	await r.frames()

## D-05: exact lines, pointer and keyboard, never a hint to an unsolved motif.
static func tips(r: SceneTree, value: Array) -> void:
	var map: Control = r.app.album.map
	var first: Control = map.nodes[0]
	first.grab_focus()
	r.check(map.tip_id == first.action_id and map.tip.picture is Ink and map.tip.picture.kind == "unknown", "KAMP-D keyboard focus opens the tooltip")
	await key(r, KEY_TAB)
	r.check(map.tip_id == map.nodes[1].action_id, "KAMP-D tabbing moves the tooltip: " + map.tip_id)
	await motion(r, map.nodes[4].get_global_rect().get_center())
	r.check(map.tip == null, "KAMP-D the pointer takes over the tooltip")
	await r.create_timer(map._delay.wait_time + 0.1).timeout
	r.check(map.tip_id == map.nodes[4].action_id, "KAMP-D hovering opens the tooltip")
	await motion(r, Vector2(4, 4))
	r.check(map.tip_id == map.nodes[1].action_id, "KAMP-D leaving returns to the focused node")
	map.nodes[1].release_focus()
	r.check(map.tip == null, "KAMP-D the tooltip closes with the focus")
	for node: Dictionary in value[0].nodes:
		map.show_tip(map.node_of(node.puzzle))
		var texts: Array = map.tip.lines.map(func(label: Label) -> String: return label.text)
		var item: RefCounted = r.app.sessions[r.app.session_indices[node.puzzle]]
		var miles := int(node.miles)
		var expected := ["New", "%d × %d" % [item.player.width, item.player.height], "Unrated · %d mile%s" % [miles, "" if miles == 1 else "s"]]
		if node.role != "start": expected.append("Locked: first solve a puzzle on the way here (0 of 1).")
		r.check(texts == expected, "KAMP-D exact tooltip lines: %s %s" % [node.puzzle, texts])
		var shown: String = " ".join(texts) + map.node_of(node.puzzle).accessibility_name + map.node_of(node.puzzle).tooltip_text
		for secret: String in [str(item.definition.reveal.name), node.puzzle, "sheet", "Aves", "Gebäude"]: r.check(not shown.contains(secret), "KAMP-D no hint to an unsolved motif: " + secret)
		r.check(map.tip.picture is Ink, "KAMP-D an unsolved puzzle loads no picture")
	map.dismiss_tip()

static func picture(r: SceneTree, path: String) -> void:
	r.surface.render_target_update_mode = SubViewport.UPDATE_ONCE
	await r.frames()
	(await r.picture()).save_png(path)
	r.surface.render_target_update_mode = SubViewport.UPDATE_DISABLED

## D-03 and D-04: both chapters at the three supported sizes, all states at once.
static func layouts(r: SceneTree) -> void:
	# Temporary review images, outside the closed file set of the catalog evidence.
	var review := OS.get_environment("KAT2_REVIEW")
	r.check(DirAccess.dir_exists_absolute(review), "KAMP-D review image folder exists")
	var value := chapters()
	for row: Array in SIZES:
		await fit(r, row[0], row[1])
		await headings(r, "%dx%d" % [row[0].x, row[0].y])
		for index: int in value.size():
			var app: Control = r.app
			var map: Control = app.album.map
			var solved := {}
			for node: Dictionary in value[0].nodes: solved[node.puzzle] = 3
			if index == 1:
				for node: Dictionary in value[1].nodes.slice(0, 8): solved[node.puzzle] = 2
			app.campaign.dirty = false
			app.campaign.access = Access.evaluate(value, solved)
			app.campaign.chapter_id = value[index].id
			for id: String in solved:
				var item: RefCounted = app.sessions[app.session_indices[id]]
				item.best_stars = solved[id]
			map.render()
			app._layout_book()
			await r.frames()
			var label := "%s %dx%d" % [value[index].id, row[0].x, row[0].y]
			_geometry(r, map, value[index], label)
			if index != 1: continue
			await picture(r, review.path_join("campaign-2-%d.png" % row[0].x))
			map.show_tip(map.nodes[7])
			await picture(r, review.path_join("campaign-tip-%d.png" % row[0].x))
			map.dismiss_tip()

## Every condition fits the heading in both released campaign languages. Over
## open nodes it takes one line.
static func headings(r: SceneTree, label: String) -> void:
	var app: Control = r.app
	var map: Control = app.album.map
	for locale: String in ["de", "en-GB"]:
		app.language.choose(locale)
		await r.frames()
		var texts := {"travel":map.labels.resolve("campaign.travel", {"required":90}), "travelled":map.labels.resolve("campaign.travelled"),
			"prompt":map.labels.resolve("campaign.bonus.prompt", {"current":419, "required":420}), "error":map.labels.resolve("campaign.error"),
			"goal":map.lock_text({"condition":"goal", "current":0, "required":1, "chapter":"example-coast"}),
			"tour":map.lock_text({"condition":"tour", "current":10, "required":11, "chapter":""}), "stars":map.lock_text({"condition":"stars", "current":329, "required":330, "chapter":""})}
		for id: String in texts:
			map.travel_label.text = texts[id]
			var room: float = (24 if id.begins_with("travel") else 46) * map.ui_scale
			r.check(map.travel_label.get_minimum_size().y <= room + 1, "KAMP-D %s %s: condition fits the heading: %s %s of %s" % [label, locale, id, map.travel_label.get_minimum_size().y, room])
	map.render()

static func _geometry(r: SceneTree, map: Control, chapter: Dictionary, label: String) -> void:
	var u: float = map.ui_scale
	var window := Rect2(Vector2.ZERO, r.surface.size)
	var book: Node3D = r.app.book
	var curve: float = book.projected_paper(false, 1).size.x * 0.075
	var pages := {"left":book.projected_paper(false, -1), "right":book.projected_paper(false, 1)}
	pages.left.size.x -= curve
	pages.right = Rect2(pages.right.position + Vector2(curve, 0), pages.right.size - Vector2(curve, 0))
	var obstacles: Array[Rect2] = []
	for item: Control in [map.chapter_title, map.miles_label, map.travel_label, map.previous_button, map.next_button, r.app.album.navigation, r.app.account_status]:
		r.check(window.encloses(item.get_global_rect()) and item.get_minimum_size().y <= item.size.y + 1, "KAMP-D %s: heading and pager fit: %s %s" % [label, item.name, item.size])
		obstacles.append(item.get_global_rect())
	for index: int in obstacles.size():
		for other: int in index: r.check(not obstacles[index].intersects(obstacles[other]), "KAMP-D %s: heading parts stay apart: %d %d" % [label, index, other])
	var rects: Array[Rect2] = []
	for node: Dictionary in chapter.nodes:
		var box: Rect2 = map.node_of(node.puzzle).get_global_rect()
		r.check(box.size.x >= 44 * u and box.size.y >= 44 * u and pages[node.at.side].encloses(box) and map.page_rect(node.at.side).grow(0.5).encloses(box), "KAMP-D %s: node inside its page and off the fold: %s" % [label, node.puzzle])
		r.check(not obstacles.any(func(other: Rect2) -> bool: return other.intersects(box)), "KAMP-D %s: node clear of heading and pager" % label)
		r.check(not rects.any(func(other: Rect2) -> bool: return other.grow(8 * u - 0.5).intersects(box)), "KAMP-D %s: nodes keep their distance: %s" % [label, node.puzzle])
		rects.append(box)
	r.check(map.page_rect("left").size.x - map.node_side() >= Data.TRAVEL.x - 1 and map.page_rect("left").size.y - map.node_side() >= Data.TRAVEL.y - 1, "KAMP-D %s: measured page covers the checked distance: %s" % [label, map.page_rect("left").size])
	for sign: Dictionary in map.signs:
		r.check(map._overlap(sign.rect) <= sign.rect.get_area() + 40 * u * u and not rects.any(func(box: Rect2) -> bool: return box.intersects(sign.rect)) and window.encloses(sign.rect), "KAMP-D %s: sign clear of nodes: %s" % [label, sign.text])
	for path: Dictionary in map.paths:
		for index: int in chapter.nodes.size():
			if chapter.nodes[index].puzzle in [path.from, path.to]: continue
			r.check(not Array(path.points).any(func(point: Vector2) -> bool: return rects[index].grow(-3 * u).has_point(point)), "KAMP-D %s: path clear of other nodes: %s %s" % [label, path.from, path.to])
	# Free share: cells of the node frame without node, sign or path.
	for side: String in ["left", "right"]:
		var area: Rect2 = map.page_rect(side)
		var free := 0
		for x: int in 40:
			for y: int in 40:
				var cell := Rect2(area.position + area.size * Vector2(x, y) / 40, area.size / 40)
				if rects.any(func(box: Rect2) -> bool: return box.intersects(cell)) or map.signs.any(func(sign: Dictionary) -> bool: return sign.rect.intersects(cell)): continue
				if map.paths.any(func(path: Dictionary) -> bool: return Array(path.points).any(func(point: Vector2) -> bool: return cell.has_point(point))): continue
				free += 1
		r.check(free * 3 >= 1600, "KAMP-D %s: a third of the %s page stays free: %d of 1600" % [label, side, free])
	for item: Control in map.nodes:
		map.show_tip(item)
		r.check(window.encloses(map.tip.get_global_rect()) and not map.tip.get_global_rect().intersects(item.get_global_rect()), "KAMP-D %s: tooltip inside the window beside its node" % label)
	map.dismiss_tip()

## The offer itself is synthetic: 330 stars need 110 puzzles.
static func bonus(r: SceneTree) -> void:
	var value := chapters()
	var second: Dictionary = value[1].duplicate(true)
	await start(r, [second])
	await fit(r, Vector2i(1280, 720), 1.25)
	var app: Control = r.app
	var map: Control = app.album.map
	var access: Dictionary = app.campaign.access.duplicate(true)
	access.tour.stars = 341
	access.tour.bonus = {"state":"choice", "chosen":null, "first":330, "every":420}
	for id: String in ["fantasy", "science-fiction-alienwelten"]:
		access.chapters.append({"id":id, "kind":"bonus", "open":false, "lock":{"condition":"choice", "current":0, "required":1, "chapter":""}, "miles":0, "miles_available":50, "solved":0, "puzzles":28, "stars":0, "goal":false})
	for id: String in ["fantasy", "science-fiction-alienwelten"]: app.campaign.chapters.append({"id":id, "kind":"bonus", "map":null, "nodes":[], "junctions":[]})
	app.campaign.access = access
	app.campaign.turn(1)
	map.render()
	app._layout_book()
	await r.frames()
	r.check(app.campaign.pages() == [second.id, "fantasy"] and map.offers.map(func(item: Button) -> String: return item.text) == [named("fantasy", "Fantasy"), named("science-fiction-alienwelten", "Science Fiction & Alien Worlds")] and map.chapter_title.text == "Choose a bonus chapter" and map.miles_label.text.is_empty() and map.travel_label.text.contains("341") and map.travel_label.text.contains("420"), "KAMP-D the bonus page offers both chapters and names the second threshold")
	for item: Control in map.offers: r.check(map.visible_area.encloses(item.get_global_rect()) and item.size.y >= 44 * app.ui_scale, "KAMP-D the offer fits its page")
	r.check(map.travel_label.get_minimum_size().y <= map.travel_label.size.y + 1, "KAMP-D the bonus condition fits: %s %s" % [map.travel_label.get_minimum_size(), map.travel_label.size])
	r.click(map.offers[1])
	await r.frames()
	r.check(app.bonus_dialog.visible and app.bonus_dialog.dialog_text.contains("420") and app.account_profile._choices.record.bonus == null, "KAMP-D the choice needs one confirmation")
	app.bonus_dialog.hide()
	app.bonus_dialog.canceled.emit()
	r.check(app.bonus_id.is_empty() and app.account_profile._choices.record.bonus == null, "KAMP-D a cancelled choice records nothing")
	r.click(map.offers[1])
	await r.frames()
	app.bonus_dialog.get_ok_button().pressed.emit()
	await r.frames()
	r.check(app.account_profile._choices.record.bonus == "science-fiction-alienwelten", "KAMP-D the confirmed bonus chapter is recorded")
	await start(r, [second])
	r.check(r.app.account_profile._choices.record.bonus == "science-fiction-alienwelten", "KAMP-D a restart reads the bonus choice")
	# A broken file is named on the map and opens nothing.
	write([{"id":"broken"}])
	await r.new_app(r.CampaignContent)
	await r.frames()
	r.check(r.app.album.map.travel_label.text == "Could not load the campaign data. Please check the game files." and r.app.album.items.is_empty() and r.app.album.map.next_button.disabled, "KAMP-D invalid campaign data is a visible error")
