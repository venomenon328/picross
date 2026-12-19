extends RefCounted
## Small KL regression in the existing synthetic pages process; no captures.
const Card = preload("res://ui/catalog_card.gd")
const Session = preload("res://model/session.gd")
const OlderStore = preload("res://model/account_save_store.gd")

static func rows(probe, count: int, expected_columns: int = 0) -> void:
	var album = probe.app.album
	probe.check(album.choices.size() == count, "KL only actual matching cards exist")
	probe.check(album.grid.get_child_count() == mini(12,count) and album.right_grid.get_child_count() == maxi(0,count-12), "KL canonical 12/12 ownership without placeholders")
	probe.check(album.grid.columns == album.right_grid.columns and album.grid.columns >= 1 and album.grid.columns <= 3, "KL common safe capacity on both halves")
	if expected_columns > 0: probe.check(album.grid.columns == expected_columns, "KL native reference capacity")
	var first: Card = album.choices[0]
	for half: Container in [album.grid, album.right_grid]:
		var scroller: ScrollContainer = half.get_parent()
		probe.check(half.size.x <= scroller.size.x and scroller.scroll_horizontal == 0, "KL no horizontal overflow")
		var line: Array[Rect2] = []
		var previous_y: float = -1
		var row_count: int = 0
		for column: Control in half.get_children():
			var card: Card = column.get_child(0)
			probe.check(card.size == first.size and card.size.x >= card.minimum_card_width(album.ui_scale), "KL equal complete card budgets on both halves")
			probe.check(card.side_by_side == first.side_by_side and card.image_area.size.y == roundf(112*album.ui_scale), "KL-CARD common orientation and full image-height budget")
			probe.check(not card.detail.text.is_empty() and card.detail.get_line_count() <= 2, "KL-CARD complete category also under filtering")
			var item: Session = album.items[card.action_id]
			var earned: bool = not card.disabled and (item.completed or item.best_stars > 0)
			probe.check(card.original_title == (item.album_title() if earned else card.sheet_number),
				"KL-CARD the sheet number is the neutral heading until the motif is earned")
			probe.check(card.get_global_rect() == column.get_global_rect(), "KL exact card and wrapper hit rectangles")
			if not line.is_empty() and column.position.y != previous_y:
				centred(probe, half, line)
				line.clear()
				row_count += 1
			line.append(column.get_rect())
			previous_y = column.position.y
		if not line.is_empty():
			centred(probe, half, line)
			row_count += 1
		probe.check(row_count == ceili(half.get_child_count()/float(half.columns)), "KL expected logical row count")

static func centred(probe, half: Container, line: Array[Rect2]) -> void:
	probe.check(absf((line[0].position.x+line[-1].end.x)-half.content_width) <= 2, "KL each occupied row has symmetric horizontal margins")
	for index: int in range(1,line.size()):
		probe.check(line[index].position.x >= line[index-1].end.x+roundi(12*probe.app.ui_scale)-1, "KL distinct nonoverlapping card targets")

static func catalog_profiles(probe) -> void:
	var view = preload("res://ui/reveal.gd").new()
	var small_path := "res://art/book/reset.svg"
	var large_path := "res://book/paper.png"
	# Two available fixture textures stand in for profile selection; export
	# coverage independently verifies actual catalog PNG files and dimensions.
	view.fit_available = true
	view.catalog_profile = {"source_width":1024, "source_height":64, "profiles":[
		{"width":26,"height":26,"asset":{"file":small_path.trim_prefix("res://")}},
		{"width":load(large_path).get_width(),"height":load(large_path).get_height(),"asset":{"file":large_path.trim_prefix("res://")}}]}
	view.payload = {"image":"res://missing-original.png"}
	probe.check(view.artwork == null, "catalog profile loading waits for render geometry")
	for width: int in [26, 27, 500, 16]:
		view.size = Vector2(width, 140)
		var rect: Rect2 = view.artwork_rect()
		probe.check(is_equal_approx(rect.size.x / rect.size.y, 16.0), "original aspect survives rounding")
		view.display_texture(rect)
		probe.check(view.artwork.resource_path == (small_path if width <= 26 else large_path), "smallest sufficient profile")
	view.payload = {}
	probe.check(view.artwork == null and view.filtered_artwork == null, "hidden profile references released")
	view.payload = {"image":small_path}
	probe.check(view.artwork != null and view.artwork.resource_path == small_path, "legacy reveal loads its original")
	view.free()
	var registry = preload("res://model/content_registry.gd")
	var row := {"id":"pz-compat","key":"pz-compat","save_slot":"pz-compat","definition":"data/compat.json",
		"reveal":"art/book/reset.svg","visible":true,"name":"Kompatibilität","category_id":"test",
		"difficulty":null,"added_at":null,"background":{"status":"standard","asset":null,"image_revision":1}}
	var data := {"format":"picross-runtime-registry-v8","categories":[{"id":"test","name":"Test","order":1}],"entries":[row]}
	probe.check(registry.validate(data).is_empty(), "v8 accepts its original-only row")
	data.format = registry.CATALOG_FORMAT
	probe.check(not registry.validate(data).is_empty(), "v9 rejects the same row without profiles")
	row.catalog_reveal = {}
	probe.check(not registry.validate(data).is_empty(), "v9 rejects an incomplete profile binding")

static func title_cases(probe) -> void:
	var card: Card = Card.new()
	probe.surface.add_child(card)
	card.configure("Brandenburger Tor", "Testkategorie", "Blatt 01")
	card.size = Vector2(182, 400)
	card.layout_content()
	probe.check(card.caption.text == "Branden-\nburger Tor" and card.caption.get_visible_line_count() == 2,
		"KL-TRENN narrow initial Bakso card fully shows both parts with a hyphen")
	probe.check(card.original_title == "Brandenburger Tor" and card.caption.accessibility_name == card.original_title,
		"KL-TRENN display lines do not alter the accessible title")
	var geometry := card.get_rect()
	var title_rect := card.caption.get_rect()
	var recovery_rect := card.image_area
	var font: Font = card.caption.get_theme_font("font")
	for sample: Array in [
		["Brandenburger Tor", "Brandenburger\nTor", 1.0],
		["Gänseblümchen", "Gänse-\nblümchen", 1.0],
		["Wörterbuch", "Wörter-\nbuch", 1.25],
		["Für Öl", "Für Öl", 1.25],
		["Rote Äpfel", "Rote\nÄpfel", 1.0],
	]:
		card.ui_scale = sample[2]
		card.original_title = sample[0]
		var scale: float = card.ui_scale
		var pixels := roundi(20.0 * scale)
		var expected: PackedStringArray = sample[1].split("\n")
		var width := 0.0
		for line: String in expected:
			width = maxf(width, Card.UiText.width(font, line, pixels))
			for codepoint: int in range(line.length()):
				probe.check(font.has_char(line.unicode_at(codepoint)), "KL-TRENN complete Bakso glyph")
		card.size.x = width + 2 * roundf(10 * scale) + roundf(44 * scale) + roundf(8 * scale)
		card.layout_content()
		probe.check(card.caption.text == sample[1] and card.caption.get_visible_line_count() == expected.size(),
			"KL-TRENN word boundaries, genuine breaks and native glyphs: " + sample[0])
	card.ui_scale = 1.0
	card.original_title = "Ein QzxvQzxvQzxvQzxvQzxvQzxv"
	card.size = geometry.size
	card.layout_content()
	probe.check(card.caption.text.begins_with("Ein\n") and card.caption.text.ends_with("...")
		and not card.caption.text.contains("-") and card.caption.get_visible_line_count() == 2,
		"KL-TRENN two-line Bakso ellipsis when the word has no verified break")
	probe.check(card.get_rect() == geometry and card.caption.get_rect() == title_rect and card.image_area == recovery_rect,
		"KL-TRENN return to the same scale and width preserves title and image geometry")
	card.free()


static func run(probe) -> void:
	catalog_profiles(probe)
	title_cases(probe)
	var app = probe.app
	var album = app.album
	var original: Dictionary = album.items.duplicate()
	var ids: Array = original.keys()
	var saved: Dictionary = probe.save_bytes()
	album.choose_sort("size")
	# Full and partial rows in both reference capacities, including right-only
	# tails of one, eleven and twelve. Membership is independent of the reflow.
	for spec: Array in [[2560,1440,1.0,3],[1920,1080,1.0,2]]:
		probe.surface.size = Vector2i(spec[0],spec[1])
		app.set_ui_scale(spec[2])
		for count: int in [1,2,5,11,12,13,23,24]:
			album.items.clear()
			for id: String in ids.slice(0,count): album.items[id] = original[id]
			album._render(0)
			await probe.frames()
			rows(probe,count,spec[3])
			probe.check(Array(album.visible_ids) == ids.slice(0,count), "KL reflow preserves canonical IDs")
	# Height, UI and aspect fallbacks use real projected paper, never a width
	# switch. Existing KE cases separately bind the measured column boundary.
	for spec: Array in [[2560,1440,1.25],[1920,1200,1.0],[1920,1200,1.25],[1280,720,1.0],[1280,720,1.25]]:
		probe.surface.size = Vector2i(spec[0],spec[1])
		app.set_ui_scale(spec[2])
		await probe.frames()
		rows(probe,24)
	# Positive, different offsets survive same-capacity resize and a scale
	# roundtrip when still inside the new ranges. Reflow keeps the controls.
	probe.surface.size = Vector2i(1920,1080)
	app.set_ui_scale(1.0)
	await probe.frames()
	album.selected_id = ids[13]
	album.scroll.scroll_vertical = 70
	album.right_scroll.scroll_vertical = 140
	var controls: Array = album.choices.duplicate()
	for spec: Array in [[1920,1200,1.0],[1920,1080,1.25],[1920,1080,1.0]]:
		probe.surface.size = Vector2i(spec[0],spec[1])
		app.set_ui_scale(spec[2])
		await probe.frames()
		probe.check(album.positions() == Vector2i(70,140) and album.selected_id == ids[13], "KL resize and UI roundtrip retain selection and both independent offsets")
		probe.check(album.choices == controls, "KL reflow retains live controls and ID callbacks")
	probe.check(probe.save_bytes() == saved, "KL layout never writes puzzle saves")
	# Actual pointer opening from the right half and return use the same ID
	# callbacks after reflow. Reset cancellation must keep the bound target.
	album.ensure_control_visible(album.choices[13])
	await probe.frames()
	var pair: Vector2i = album.positions()
	probe.click(album.choices[13])
	await probe.frames()
	probe.check(app.work.visible and app.session.definition.id == ids[13], "KL right-half pointer opens its stable ID")
	app.show_album()
	await probe.frames()
	probe.check(album.positions() == pair and album.selected_id == ids[13], "KL right-half return restores selection and both offsets")
	album.ensure_control_visible(album.reset_buttons[ids[12]])
	await probe.frames()
	probe.click(album.reset_buttons[ids[12]])
	await probe.frames()
	probe.check(app.reset_dialog.visible and app.reset_id == ids[12], "KL right-half reset has its own precise bound hitbox")
	probe.click(app.reset_dialog.get_cancel_button())
	await probe.frames()
	album.selected_id = ""
	album.items = original
	album._render(0)
	await probe.frames()
	await compact(probe)
	await card_ink(probe)
	await performance_cases(probe)

static func check_image(probe, card: Card, expected: Control) -> void:
	for layer: Control in [card.recovery, card.picture, card.preview, card.unknown]:
		probe.check(layer.visible == (layer == expected),
			"KAT-REPLAY-A only the expected image layer is visible for " + card.action_id + " / " + card.note.text)

const FilterCases = preload("res://tests/catalog_filter_cases.gd")

static func performance_cases(probe) -> void:
	var app = probe.app
	var album = app.album
	var original: Dictionary = album.items.duplicate()
	var statuses: Dictionary = album.statuses.duplicate()
	var bytes: Dictionary = probe.save_bytes()
	var ids: Array = Array(album.visible_ids).slice(0,9)
	var category: Dictionary
	for entry: Dictionary in album.categories:
		if entry.id == album.metadata[ids[0]].category_id: category = entry
	var old_name: String = category.name
	category.name = "Gebäude und historische Bauwerke"
	var expected := [1, 2, 3, 0, 0, 0, 0, 0, 0]
	var status := ["Gelöst", "Neu", "Begonnen", "Neu", "Gelöst", "Ungültig", "Begonnen", "Begonnen", "Begonnen"]
	for index: int in range(ids.size()):
		var id: String = ids[index]
		var item := Session.new(original[id].definition)
		album.items[id] = item
		item.best_stars = expected[index]
		album.statuses[id] = "loaded"
		if index in [0,4]:
			var changes: Array[Dictionary] = []
			for y: int in range(item.player.height):
				for x: int in range(item.player.width):
					var value: int = item.definition.solution[y][x]
					if value > 0: changes.append({"index":y*item.player.width+x,"before":-1,"after":value})
			if index == 0: item.start_attempt("legacy-stern-fixture")
			item.player.commit(changes)
			item.help_count = 2 if index == 0 else 0
			item.evaluate()
			if index == 0:
				var older := OlderStore.new()
				older.space = item.progress_space
				older.guest = true
				var data := older.slot_snapshot(item, item.view_state)
				probe.check(data.format == "picross-save/v2" and older.validate_slot(data, item.definition).is_empty(),
					"STERN-A legacy performance fixture validates through its existing reader")
				item = Session.new(item.definition)
				older.apply(data, item)
				album.items[id] = item
		elif index in [2,7,8]:
			item.gesture.begin(item.player, Vector2i.ZERO, 0)
			item.finish()
			if index == 8: item.undo() # Only redo history remains.
		elif index == 6:
			# Deliberately wrong fill on a blank in this private session.
			item.definition.solution[0][0] = 0
			item.player.commit([{"index":0,"before":-1,"after":1}])
		elif index == 5:
			item.best_stars = 3
			album.statuses[id] = "error"
	album._render(0)
	await probe.frames()
	for u: float in [1.0,1.25]:
		app.set_ui_scale(u)
		probe.surface.size = Vector2i(1920,1080)
		await probe.frames()
		var available: float = album._shared_card_width()
		probe.surface.size = Vector2i(2560,1440)
		await probe.frames()
		var slope: float = (album._shared_card_width()-available)/640.0
		var crossing: float = 1920 + (2*album.choices[0].side_width_budget+roundi(12*u)-available)/slope
		for side: bool in [false,true]:
			var width: int = ceili(crossing)+8 if side else floori(crossing)-8
			probe.surface.size = Vector2i(width,roundi(width*9.0/16.0))
			await probe.frames()
			probe.check(album.choices[0].side_by_side == side and album.grid.columns == 2,
				"STERN-A measured boundary preserves the two-column stacked and side layouts")
			for index: int in range(ids.size()):
				var card: Card = album.choices[index]
				probe.check(card.action_id == ids[index] and card.note.text == status[index]
					and card.stars.visible == (expected[index] > 0) and card.stars.earned == expected[index],
					"STERN-A validated best value is independent of the current attempt status")
				probe.check(card.detail.text == category.name and card.accessibility_name.contains("Bestleistung:") == (expected[index] > 0),
					"STERN-A visible category and accessible rating remain separate")
				if index == 5:
					check_image(probe, card, card.recovery)
					probe.check(card.disabled and card.reset.visible, "KAT-REPLAY-A invalid save stays locked and resettable")
				elif index == 3:
					check_image(probe, card, card.unknown)
				elif index >= 6:
					check_image(probe, card, card.preview)
					probe.check(card.preview.cells == album.items[ids[index]].player.cells
						and card.preview.cells[0] == [1,0,-1][index-6], "KAT-REPLAY-A wrong fill, X and redo retain own cells")
				else:
					check_image(probe, card, card.picture)
				if index in [3,5,6,7,8]:
					probe.check(card.picture.payload.is_empty() and card.picture.artwork == null and card.original_title == card.sheet_number,
						"KAT-REPLAY-A no unearned or invalid reveal")
				if not card.stars.visible: continue
				probe.check(card.accessibility_name.contains(["","1 Stern von 3","2 Sterne von 3","3 Sterne von 3"][expected[index]]) and not card.picture.payload.is_empty(),
					"STERN-A earned reveal and accessible best survive replay")
				var geometry := [card.get_rect(),card.get_parent().get_rect(),card.image_area,card.reset.get_rect(),card.label_area]
				var bounds: Rect2 = card.stars.get_rect()
				var status_end := card.note.position.x + Card.UiText.label_width(card.note,card.note.text,card.note.get_theme_font_size("font_size"))
				probe.check(is_equal_approx(bounds.position.x, status_end+4*u)
					and bounds.position.y >= card.note.position.y and bounds.end.y <= card.note.get_rect().end.y
					and bounds.end.x <= card.detail.get_rect().end.x,
					"STERN-A stars directly follow the status and fit at the existing boundary")
				probe.check(not card.original_title.begins_with("Blatt ") and card.accessibility_name.contains(card.sheet_number),
					"STERN-A earned motif replaces the neutral title with sheet identity preserved for accessibility")
				card.stars.hide()
				card.layout_content()
				probe.check(geometry == [card.get_rect(),card.get_parent().get_rect(),card.image_area,card.reset.get_rect(),card.label_area],
					"STERN-A rating leaves outer geometry and hit targets equal")
				card.stars.show()
				card.layout_content()
			var replay: Card = album.choices[2]
			probe.check(not side or replay.detail.get_line_count() == 2,
				"STERN-A a two-line category stays independent of the narrow status fit")
			probe.check(album.choices[3].original_title == album.choices[3].sheet_number,
				"STERN-A a never-solved sheet uses just its neutral title")
	FilterCases.matrix(probe, ids)
	FilterCases.switch(probe, FilterCases.EN)
	for index: int in [1,3,6]:
		var card: Card = album.choices[index]
		var id: String = ids[index]
		var previous: String = album.errors[id]
		var content: Control = {1:card.picture, 3:card.unknown, 6:card.preview}[index]
		album.show_error(id, "Test")
		check_image(probe, card, card.recovery)
		album.show_error(id, previous)
		check_image(probe, card, content)
	album.statuses[ids[1]] = "recovered"
	album._render(0)
	var backup: Card = album.choices[1]
	check_image(probe, backup, backup.recovery)
	probe.check(backup.repair != null and backup.repair_label.accessibility_name == "Backup übernehmen" and not backup.picture.payload.is_empty(),
		"KAT-REPLAY-A backup action takes priority over an earned reveal")
	app.language.choose("de")
	probe.check(backup.repair.accessibility_name.ends_with("Blatt 02 · Neu"), "I18N repair name returns to German")
	app.language.choose("en-GB")
	probe.check(backup.repair.accessibility_name.ends_with("02 sheet · Fresh")
		and backup.reset.accessibility_name.ends_with("02 sheet · Fresh"), "I18N repair and reset follow current language")
	album.statuses[ids[1]] = "backup_invalid"
	album._render(0)
	backup = album.choices[1]
	probe.check(backup.repair_label.accessibility_name == "Backup erneuern" and backup.reset.visible and not backup.disabled
		and backup.note.text == "Fresh" and backup.recovery.visible, "I18N backup renewal retains valid replay")
	album.statuses[ids[1]] = "loaded"
	for i: int in [1,2]:
		app.sessions[app.session_indices[ids[i]]] = album.items[ids[i]]
	album._render(0)
	await probe.frames()
	var fresh: Card = album.choices[1]
	album.ensure_control_visible(fresh)
	await probe.frames()
	probe.click(fresh)
	await probe.frames()
	probe.check(app.work.visible and app.board.session == app.sessions[app.session_indices[ids[1]]]
		and app.session.player.cells.count(-1) == app.session.player.cells.size(), "I18N fresh replay opens empty grid")
	app.show_album()
	await probe.frames()
	probe.check(album.visible and album.selected_id == ids[1] and album.choices[1].note.text == "Fresh", "I18N fresh return")
	var replay: Card = album.choices[2]
	album.ensure_control_visible(replay)
	await probe.frames()
	probe.click_at(replay.stars.get_global_rect().get_center())
	await probe.frames()
	probe.check(not album.visible and app.session.definition.id == ids[2],"STERN-A actual pointer over the stars opens the original card target")
	probe.check(app.work.visible and app.board.session == app.sessions[app.session_indices[ids[2]]]
		and app.session.player.cells[0] == 0, "I18N started replay opens current X")
	app.show_album()
	await probe.frames()
	probe.check(album.visible and album.selected_id == ids[2] and album.choices[2].note.text == "Started", "I18N started return")
	for i: int in [1,2]:
		app.sessions[app.session_indices[ids[i]]] = original[ids[i]]
	app._bind_session(app.session_indices[ids[2]])
	app.language.choose("de")
	category.name = old_name
	album.items = original
	album.statuses = statuses
	app.show_album()
	probe.surface.size = Vector2i(1920,1080)
	app.set_ui_scale(1.0)
	await probe.frames()
	probe.check(probe.save_bytes() == bytes,"STERN-A catalog refresh and resize preserve save bytes")

static func compact(probe) -> void:
	var app = probe.app
	var album = app.album
	app.set_ui_scale(1.25)
	var samples: Array = []
	for extent: Vector2i in [Vector2i(1920,1080),Vector2i(2560,1440)]:
		probe.surface.size = extent
		await probe.frames()
		samples.append({"width":extent.x,"available":album._shared_card_width()})
	var first: Card = album.choices[0]
	var slope: float = (samples[1].available-samples[0].available)/(samples[1].width-samples[0].width)
	probe.check(slope > 0,"KL-CARD measured safe paper grows with book projection")
	if slope > 0:
		var crossing: float = samples[0].width+(2*first.side_width_budget+roundi(12*app.ui_scale)-samples[0].available)/slope
		var observations: Array[bool] = []
		for width: int in [floori(crossing)-8,ceili(crossing)+8]:
			probe.surface.size = Vector2i(width,roundi(width*9.0/16.0))
			await probe.frames()
			rows(probe,24,2)
			observations.append(album.choices[0].side_by_side)
		probe.check(observations == [false,true],"KL-CARD derived fit pair crosses shared stacked/side threshold")
	# One long two-line category plus the longest metadata, visible reset and a
	# flat earned image. This is a presentation-only synthetic sample.
	probe.surface.size = Vector2i(2560,1440)
	var category: Dictionary
	for value: Dictionary in album.categories:
		if value.id == album.metadata[album.visible_ids[0]].category_id: category = value
	var old_name: String = category.name
	category.name = "Eine lange technische Kategorie mit Äpfeln und Kräutern"
	album._render(0)
	await probe.frames()
	first = album.choices[0]
	probe.check(first.reset.visible and first.difficulty.text == "Nicht eingestuft" and first.detail.get_line_count() == 2,"KL-CARD UI125 complete long category, missing rating and separate reset")
	var image := Image.create(480,48,false,Image.FORMAT_RGBA8)
	image.fill(Color("376a60"))
	first.picture.artwork = ImageTexture.create_from_image(image)
	var stable: Vector2 = first.size
	await probe.frames()
	var fitted: Rect2 = first.picture.artwork_rect()
	probe.check(is_equal_approx(fitted.size.x/fitted.size.y,10) and Rect2(Vector2.ZERO,first.picture.size).encloses(fitted) and first.size == stable,"KL-CARD flat reveal fits whole without row changes")
	probe.check(first.caption.get_global_rect().end.x <= first.reset.get_global_rect().position.x-roundf(8*app.ui_scale),"KL-CARD title clears full UI125 reset target")
	category.name = old_name
	album._render(0)
	probe.surface.size = Vector2i(1920,1080)
	app.set_ui_scale(1.0)
	await probe.frames()
	first = album.choices[0]
	album.ensure_control_visible(first)
	await probe.frames()
	first.grab_focus()
	for down: bool in [true,false]:
		var event := InputEventAction.new()
		event.action = &"ui_accept"
		event.pressed = down
		probe.surface.push_input(event,true)
	await probe.frames()
	probe.check(app.ending.visible and str(app.session.definition.id) == first.action_id,"KL-CARD real focus accept opens earned stable ID")
	app.show_album()
	await probe.frames()


static func move_pointer(probe, point: Vector2, held: bool = false) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	if held: motion.button_mask = MOUSE_BUTTON_MASK_LEFT
	probe.surface.push_input(motion, true)

static func press_pointer(probe, point: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = down
	probe.surface.push_input(event, true)

static func card_pixels(probe, bounds: Rect2i) -> Image:
	await probe.frames()
	await RenderingServer.frame_post_draw
	return probe.surface.get_texture().get_image().get_region(bounds)

static func ink_strength(image: Image, region: Rect2i) -> float:
	var strength: float = 0.0
	for y: int in range(region.position.y, region.end.y):
		for x: int in range(region.position.x, region.end.x):
			strength += 1.0 - image.get_pixel(x, y).get_luminance()
	return strength

static func card_ink(probe) -> void:
	var app = probe.app
	var album = app.album
	var outside := Vector2(2, 2)
	var original_size: Vector2i = probe.surface.size
	var original_scale: float = app.ui_scale
	var selected_before: String = album.selected_id
	var saved: Dictionary = probe.save_bytes()
	for scale: float in [1.0, 1.25]:
		move_pointer(probe, outside)
		probe.surface.size = Vector2i(2560, 1440) if scale == 1.0 else Vector2i(1920, 1200)
		app.set_ui_scale(scale)
		album.selected_id = ""
		album._render(0)
		await probe.frames()
		var card: Card
		for candidate: Card in album.choices:
			if candidate.unknown.visible:
				card = candidate
				break
		probe.check(card != null, "KAT-HOVER-C synthetic new card exists")
		if card == null: return
		album.ensure_control_visible(card)
		await probe.frames()
		var bounds := Rect2i(card.get_global_rect())
		var point: Vector2 = card.get_global_rect().position + Vector2(6, 24) * scale
		var normal: Image = await card_pixels(probe, bounds)
		var free_pixel := Vector2i(card.unknown.global_position + Vector2(5, 5) * scale) - bounds.position
		var mark_center := Vector2i(card.unknown.get_global_rect().get_center()) - bounds.position
		var paper := Color("fff8e8")
		probe.check(normal.get_pixelv(free_pixel).is_equal_approx(paper)
			and normal.get_pixelv(free_pixel + Vector2i(roundi(7 * scale), 0)).is_equal_approx(paper)
			and ink_strength(normal, Rect2i(mark_center - Vector2i(10, 16), Vector2i(20, 32))) > 30,
			"KAT-HOVER-C intact question mark on adjacent warm paper")

		move_pointer(probe, point)
		var hover: Image = await card_pixels(probe, bounds)
		probe.check(card.is_hovered(), "KAT-HOVER-C actual card hover")
		press_pointer(probe, point, true)
		var pressed: Image = await card_pixels(probe, bounds)
		probe.check(card.has_focus() and card.get_draw_mode() == BaseButton.DRAW_PRESSED,
			"KAT-HOVER-C actual focused pointer press")
		var band: int = roundi(14 * scale)
		var extent: Vector2i = bounds.size
		var sides: Array[Rect2i] = [
			Rect2i(band, 0, extent.x - 2 * band, band),
			Rect2i(band, extent.y - band, extent.x - 2 * band, band),
			Rect2i(0, band, band, extent.y - 2 * band),
			Rect2i(extent.x - band, band, band, extent.y - 2 * band)]
		for side: Rect2i in sides:
			probe.check(ink_strength(normal, side) + 2 < ink_strength(hover, side)
				and ink_strength(hover, side) + 2 < ink_strength(pressed, side),
				"KAT-HOVER-C each side gains ink from normal to hover to press")
		var interior := Rect2i(Vector2i.ONE * band, extent - Vector2i.ONE * 2 * band)
		probe.check(normal.get_region(interior).get_data() == hover.get_region(interior).get_data()
			and normal.get_region(interior).get_data() == pressed.get_region(interior).get_data()
			and Rect2i(card.get_global_rect()) == bounds, "KAT-HOVER-C stable paper, content and hit rect")
		move_pointer(probe, outside, true)
		press_pointer(probe, outside, false)
		probe.check((await card_pixels(probe, bounds)).get_data() == normal.get_data(),
			"KAT-HOVER-C focus alone leaves normal drawing intact")
		card.disabled = true
		var disabled: Image = await card_pixels(probe, bounds)

		var id: String = card.action_id
		var position: int = album.scroll_vertical
		album.selected_id = id
		album._render(position)
		await probe.frames()
		card = album.choices[album.visible_ids.find(id)]
		probe.check(album.selected_id == id and Rect2i(card.get_global_rect()) == bounds
			and (await card_pixels(probe, bounds)).get_data() == normal.get_data(),
			"KAT-HOVER-C selection alone keeps ID and normal drawing after rebuild")
		card.grab_focus()
		move_pointer(probe, point)
		probe.check((await card_pixels(probe, bounds)).get_data() == hover.get_data(),
			"KAT-HOVER-C selected and focused hover has no extra decoration")
		press_pointer(probe, point, true)
		probe.check((await card_pixels(probe, bounds)).get_data() == pressed.get_data(),
			"KAT-HOVER-C selected and focused press has no extra decoration")
		move_pointer(probe, outside, true)
		press_pointer(probe, outside, false)
		card.disabled = true
		move_pointer(probe, point)
		press_pointer(probe, point, true)
		probe.check((await card_pixels(probe, bounds)).get_data() == disabled.get_data()
			and disabled.get_pixelv(free_pixel).is_equal_approx(paper),
			"KAT-HOVER-C disabled drawing ignores selection and attempted press")
		press_pointer(probe, point, false)
		card.disabled = false
		card.release_focus()
		move_pointer(probe, outside)
		if scale == 1.25:
			app.set_ui_scale(1.0)
			app.set_ui_scale(1.25)
			await probe.frames()
			probe.check(Rect2i(card.get_global_rect()) == bounds
				and (await card_pixels(probe, bounds)).get_data() == normal.get_data(),
				"KAT-HOVER-C UI roundtrip restores identical selected card drawing")
	probe.surface.size = original_size
	app.set_ui_scale(original_scale)
	album.selected_id = selected_before
	album._render(0)
	await probe.frames()
	probe.check(probe.save_bytes() == saved, "KAT-HOVER-C passive pointer and focus preserve saves")
