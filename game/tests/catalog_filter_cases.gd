extends RefCounted
## K-A regression in the existing pages process, using only synthetic sessions.
const LanguageChoice = preload("res://ui/language_choice.gd")
const Registry = preload("res://model/content_registry.gd")
const Filter = preload("res://model/catalog_filter.gd")
const Session = preload("res://model/session.gd")

static func apply(album, status: String = "all", mode: String = "all", lower: int = 0, upper: int = 0, width: String = "", height: String = "") -> void:
	album.apply_filters(status,mode,lower,upper,width,height)

const EN := {
	"status.new":"Fresh", "status.started":"Started", "status.solved":"Solved", "status.invalid":"Invalid",
	"filter.all":"Any", "filter.open":"Unsolved", "filter.improve":"Improve stars", "action.play":"Play", "action.resume":"Continue",
	"action.view":"View", "action.blocked":"Locked", "sheet":"{number} sheet",
}

static func resource(words: Dictionary, locale: String = "en") -> PackedByteArray:
	return JSON.stringify({"format":"picross-catalog-preview/v1", "locale":locale, "overrides":words}).to_utf8_buffer()

static func switch(probe, words: Dictionary) -> void:
	var app = probe.app
	app.language.choose("de")
	if not words.is_empty():
		app.catalog_sources.en = resource(words)
		app.language.choose("en-GB")

static func bundled(probe) -> void:
	var app = probe.app
	var choice = app.language_choice
	var album = app.album
	probe.check(app.language.active == "en-GB" and choice.caption.text == "Language", "I18N automatic bundled English")
	var before: Dictionary = probe.save_bytes()
	for locale: String in ["en-GB", "de", "en-GB", "de"]:
		if locale != app.language.active: app.language.choose(locale)
		var en := locale == "en-GB"
		var card = album.choices[0]
		var number := Registry.ordinal(card.action_id)
		var sheet := ("Puzzle %02d" if en else "Blatt %02d") % number
		var birds: bool = album.metadata[card.action_id].category_id == "voegel"
		var category := ("Birds" if en else "Vögel") if birds else ("Buildings & Structures" if en else "Gebäude & Bauwerke")
		probe.check(choice.caption.text == ("Language" if en else "Sprache")
			and choice.accessibility_name == ("Language: English (UK)" if en else "Sprache: Deutsch")
			and choice.icon != null and choice.get_item_metadata(choice.selected) == locale,
			"I18N bundled selector from first configuration through "+locale)
		probe.check(card.sheet_number == sheet and card.detail.text == category
			and card.accessibility_name.contains(sheet) and card.accessibility_name.contains(category)
			and album.filter_panel.status.get_item_text(1) == ("Never solved" if en else "Noch offen")
			and album.filter_panel.status.get_item_text(3) == ("In progress" if en else "Begonnen")
			and album.filter_panel.status.get_item_text(5) == ("Improve rating" if en else "Sterne verbessern")
			and album.next_button.tooltip_text == ("Next page" if en else "Nächste Seite")
			and album.category_choice.text == ("All puzzles (54)" if en else "Alle Rätsel (54)")
			and app.help_panel.buttons[0].text == ("How to play" if en else "Spielprinzip"),
			"I18N bundled visible and accessible text in "+locale)
		if en:
			for count: int in [0,1,3]:
				var values := {"count":count, "solved":0, "total":count}
				var matches := "%d match" % count if count == 1 else "%d matches" % count
				probe.check(album.labels.resolve("summary", values) == matches+" · 0 of %d solved" % count
					and album.labels.resolve("filter.matches", values) == matches
					and album.labels.resolve("best", values) == ("Best: %d star out of 3" if count == 1 else "Best: %d stars out of 3") % count
					and album.labels.resolve("save.more", values) == ("%d more save error" if count == 1 else "%d more save errors") % count,
					"I18N bundled plurals for %d" % count)
	probe.check(probe.save_bytes() == before, "I18N bundled round trip preserves slots")
	var wire := '{"format":"picross-language-preview/v1","locale":"en","overrides":{"language.label":"Test"}}'
	for data: PackedByteArray in [PackedByteArray(), PackedByteArray([255]), resource(EN),
			wire.replace('"en"', '"fr"').to_utf8_buffer(), wire.replace('"Test"', '"Test","language.label":"Other"').to_utf8_buffer()]:
		probe.check(LanguageChoice.resolve("en", data) == LanguageChoice.DE, "I18N invalid selector source")
	app.language_sources.en = PackedByteArray()
	app.language.choose("en-GB")
	probe.check(choice.caption.text == "Sprache" and choice.accessibility_name == "Sprache: English (UK)"
		and album.labels.sheet(1) == "Puzzle 01", "I18N explicit empty selector source")
	app.language.choose("de")
	app.category_sources.en = PackedByteArray()
	app.catalog_sources.en = PackedByteArray([255])
	for bad: String in ["{name} {extra}", "{name}{name}", "{x}", "{}", "  "]:
		var data := selector_preview(bad)
		var messages: Dictionary = LanguageChoice.resolve("en", data)
		probe.check(messages["language.label"] == "Test" and messages["language.accessible"] == "Sprache: {name}"
			and messages["language.retry"] == "Sprachwahl erneut speichern" and not messages.has("unknown"),
			"I18N per-entry selector fallback")
	app.language_sources.en = selector_preview("{name} selected")
	app.language.choose("en-GB")
	probe.check(choice.accessibility_name == "English (UK) selected" and album.labels.sheet(1) == "Blatt 01"
		and album.labels.category_name({"id":"voegel","name":"Vögel"}) == "Vögel"
		and app.help_panel.buttons[0].text == "How to play", "I18N explicit inputs stay independent")
	app.language.choose("de")

static func selector_preview(accessible: String) -> PackedByteArray:
	var words := {"language.accessible":accessible, "language.label":"Test", "language.retry":"Bad {x}", "unknown":"?"}
	return JSON.stringify({"format":"picross-language-preview/v1","locale":"en","overrides":words}).to_utf8_buffer()

static func fallbacks(probe) -> void:
	var app = probe.app
	var labels = app.album.labels
	for bytes: PackedByteArray in [PackedByteArray(), PackedByteArray([255]), "{".to_utf8_buffer(),
			resource({}), resource(EN, "fr"),
			'{"format":0,"locale":"en","overrides":{"filter.all":"Any"}}'.to_utf8_buffer(),
			'{"format":"picross-catalog-preview/v1","locale":[],"overrides":{"filter.all":"Any"}}'.to_utf8_buffer(),
			'{"format":"picross-catalog-preview/v1","locale":"en","overrides":{"filter.all":"Any"},}'.to_utf8_buffer(),
			'{"format":"bad","locale":"en","overrides":{"filter.all":"Any"}}'.to_utf8_buffer(),
			'{"format":"picross-catalog-preview/v1","locale":"en","overrides":[]}'.to_utf8_buffer()]:
		app.language.choose("de")
		app.catalog_sources.en = bytes
		app.language.choose("en-GB")
		probe.check(app.album.filter_panel.status.text == "Alle" and labels.sheet(3) == "Blatt 03",
			"I18N absent, empty, foreign or broken resource falls back")
	for sheet: String in ["Sheet", "{n}", "{number} {number}", "{number}}"]:
		switch(probe, {"sheet":sheet, "status.new":5, "status.started":"  ", "filter.all":"Any",
			"status.solved":"Solved {x}", "ui.catalog.action.play":"Wrong"})
		probe.check(labels.filters() == ["Any","Noch offen","Neu","Begonnen","Gelöst","Sterne verbessern"]
			and labels.sheet(103) == "Blatt 103" and labels.resolve("action.play") == "Spielen",
			"I18N independent fallback with intact neighbor")
	var names := category_preview({"voegel":"Birds", "gebaeude-bauwerke":false})
	var birds := {"id":"voegel", "name":"Vögel"}
	labels.replace("en", PackedByteArray([255]), names)
	probe.check(labels.category_name(birds) == "Birds" and labels.sheet(4) == "Blatt 04"
		and labels.category_name({"id":"gebaeude-bauwerke","name":"Bau"}) == "Bau", "I18N independent sources")
	for broken: PackedByteArray in [PackedByteArray([255]), resource(EN),
			names.get_string_from_utf8().replace("en", "fr").to_utf8_buffer(),
			names.get_string_from_utf8().replace('"Birds"', '"Birds","voegel":"X"').to_utf8_buffer()]:
		labels.replace("en", resource(EN), broken)
		probe.check(labels.sheet(4) == "04 sheet" and labels.category_name(birds) == "Vögel", "I18N bad category source")
	for bad: Variant in ["Stars", {"other":"{count}"}, {"one":"{n}", "other":"{count} stars"}]:
		labels.replace("en", resource({"best":bad, "page":"{page}{page}"}))
		probe.check(labels.resolve("best", {"count":2}) == "Bestleistung: 2 Sterne von 3"
			and labels.resolve("page", {"page":1,"pages":3}) == "Seite 1 von 3", "I18N malformed message fallback")
	app.catalog_sources.en = resource(EN)
	app.language.choose("de")

static func category_preview(names: Dictionary) -> PackedByteArray:
	return JSON.stringify({"format":"picross-categories-preview/v1","locale":"en","overrides":names}).to_utf8_buffer()

static func localized_pages(probe) -> void:
	var app = probe.app
	var album = app.album
	var original: Dictionary = album.filters.duplicate()
	var all_ids: Array = album.items.keys()
	var translated := EN.duplicate()
	translated.merge({"category_all":"All ({count})", "category_count":"{count} • {name}",
		"invalid.width":"Invalid width", "page":"{page}/{pages}", "level.unrated":"Unrated",
		"best":{"one":"{count} star", "other":"{count} stars"}, "tip.mono":"Single colour"})
	app.catalog_sources.en = resource(translated)
	app.category_sources.en = category_preview({"voegel":"Birds", "gebaeude-bauwerke":"Towers {count}",
		"saeuger":" ", "wasserwelt":42, "category.obst-nuesse.name":"Wrong"})
	album.choose_sort("category")
	album.commit_page(0)
	await probe.frames()
	album.selected_id = all_ids[0]
	album.choices[23].grab_focus()
	app.language.choose("en-GB")
	await probe.frames()
	var expected := all_ids.slice(48) + all_ids.slice(0,48)
	var card = album.choices[5]
	probe.check(album.filtered_ids == expected and album.visible_ids == expected.slice(24,48)
		and album.page_index == 1 and album.page_label.text == "2/3" and card.has_focus()
		and card.action_id == all_ids[23] and album.selected_id == all_ids[0],
		"I18N focus wins over selection across page boundary")
	probe.check(card.detail.text == "Towers {count}" and card.accessibility_name.contains("Towers {count}")
		and card.accessibility_name.contains("Single colour") and card.accessibility_name.contains("Unrated")
		and album.filters == original, "I18N card details before accessible name")
	var ratings := ["0 stars","1 star","2 stars","3 stars"]
	for n: int in ratings.size():
		probe.check(album.labels.resolve("best", {"count":n}) == ratings[n],
			"I18N count selects whole rating")
	album.reverse_sort()
	probe.check(album.filtered_ids == all_ids, "I18N descending full result")
	album.choose_category("gebaeude-bauwerke")
	var menu: OptionButton = album.category_choice
	probe.check(menu.text == "48 • Towers {count}" and menu.tooltip_text == menu.text, "I18N literal menu tooltip")
	album.open_filters()
	var panel = album.filter_panel
	panel.width_input.text = "0"
	panel.width_input.grab_focus()
	panel.submit()
	await probe.frames()
	probe.check(panel.error.text == "Invalid width", "I18N translated draft error")
	app.language.choose("de")
	await probe.frames()
	probe.check(panel.visible and panel.width_input.has_focus() and panel.width_input.text == "0"
		and panel.error.visible and panel.error.text.begins_with("Maximale Breite")
		and menu.text == "Gebäude & Bauwerke (48)" and menu.tooltip_text == menu.text
		and album.category_id == "gebaeude-bauwerke", "I18N live draft and same-size popup refresh")
	panel.hide()
	album.reset_filters()
	album.reverse_sort()
	album.selected_id = all_ids[23]
	album.filter_button.grab_focus()
	app.show_information()
	app.language.choose("en-GB")
	app.return_to_work()
	await probe.frames()
	probe.check(album.page_index == 1 and album.visible_ids[5] == all_ids[23],
		"I18N settings return follows selected sheet before capture")
	app.language.choose("de")
	album.selected_id = ""
	album.choose_sort("size")
	app.category_sources.en = PackedByteArray()
	app.catalog_sources.en = resource(EN)
	await probe.frames()

static func matrix(probe, ids: Array) -> void:
	var album = probe.app.album
	var all_items: Dictionary = album.items
	album.items = {}
	for id: String in ids: album.items[id] = all_items[id]
	var names := {}
	for id: String in ids:
		var source: String = album.items[id].definition.reveal.name
		names[id] = {"source":("puzzle." + id + ".name\n" + source).sha256_text(), "text":"Wētā {x}"}
	var preview := {"format":"picross-names-preview/v1", "locale":"en", "overrides":names}
	probe.app.name_sources.en = JSON.stringify(preview).to_utf8_buffer()
	var icons := ["solved","new","started","new","solved","invalid","started","started","started"]
	var cases := {
		"all":[0,1,2,3,4,5,6,7,8], "open":[3,6,7,8], "new":[3],
		"started":[2,6,7,8], "solved":[0,1,2,4], "improve":[0,1],
	}
	var collision := EN.duplicate()
	collision["status.started"] = "Fresh"
	collision.erase("action.view")
	album._render(0)
	for words: Dictionary in [{}, EN, collision]:
		var german := words.is_empty()
		var started := "Begonnen" if german else str(words["status.started"])
		var menu := ["Alle","Noch offen","Neu","Begonnen","Gelöst","Sterne verbessern"] if german else ["Any","Unsolved","Fresh",started,"Solved","Improve stars"]
		var actions := ["Ansehen","Spielen","Fortsetzen","Öffnen gesperrt"] if german else [words.get("action.view","Ansehen"),"Play","Continue","Locked"]
		var first = album.choices[0]
		switch(probe, words)
		probe.check(first == album.choices[0] and first.caption.accessibility_name == first.original_title
			and (german or first.original_title == "Wētā {x}"), "I18N existing earned card relabelled")
		var captions := {"new":menu[2], "started":started, "solved":menu[4], "invalid":"Ungültig" if german else "Invalid"}
		var expected_actions := [0,1,2,1,0,3,2,2,2]
		for key: String in Filter.STATUSES:
			var option := Filter.STATUSES.find(key)
			probe.check(album.filter_panel.status.get_item_text(option) == menu[option], "I18N filter caption " + key)
			album.open_filters()
			choose(album.filter_panel.status, option)
			probe.check(album.filter_panel.preview.text == "%d Treffer" % cases[key].size(), "Draft status " + key)
			album.filter_panel.submit()
			var expected: Array[String] = []
			var solved := 0
			for i: int in cases[key]:
				expected.append(ids[i])
				if i in [0,1,2,4]: solved += 1
			probe.check(album.filtered_ids == expected and album.visible_ids == expected
				and album.summary.text == "%d Treffer · %d von %d gelöst" % [expected.size(),solved,expected.size()],
				"I18N exact hits and count " + key)
			for card in album.choices:
				var i := ids.find(card.action_id)
				var earned := i in [0,1,2,4]
				var item: Session = album.items[card.action_id]
				var leaf := ("Blatt %02d" if german else "%02d sheet") % Session.DefinitionRegistry.ordinal(card.action_id)
				var caption: String = captions[icons[i]]
				var action: String = actions[expected_actions[i]]
				probe.check(card.sheet_number == leaf and card.status_icon.kind == icons[i] and card.note.text == caption
					and card.accessibility_name.contains(" · " + action) and card.accessibility_name.contains(leaf)
					and card.disabled == (i == 5) and card.reset.visible == (i not in [1,3]),
					"I18N action and status " + card.action_id)
				var permitted: String = item.definition.reveal.name if german else "Wētā {x}"
				probe.check(card.original_title == (permitted if earned else leaf)
					and card.caption.accessibility_name == card.original_title and card.caption.get_tooltip().is_empty()
					and card.accessibility_name.contains(item.definition.reveal.name) == (earned and german)
					and card.accessibility_name.contains("Wētā {x}") == (earned and not german)
					and (earned or card.caption.text.replace("\n"," ") == leaf)
					and card.stars.earned == [1,2,3,0,0,0,0,0,0][i] and card.picture.visible == earned
					and card.unknown.visible == (i == 3) and card.preview.visible == (i >= 6)
					and card.recovery.visible == (i == 5), "I18N content gates " + card.action_id)
		album.reset_filters()
	var labels = album.labels
	var source: String = album.items[ids[0]].definition.reveal.name
	probe.check(labels.earned_name(ids[0], "Renamed") == "Renamed", "I18N old file after German rename")
	for bad: Variant in [null, 1, "", " ", "line\nbreak", "a".repeat(129)]:
		names[ids[0]].text = bad
		labels.replace("en", resource(EN), PackedByteArray(), JSON.stringify(preview).to_utf8_buffer())
		probe.check(labels.earned_name(ids[0], source) == source
			and labels.earned_name(ids[1], album.items[ids[1]].definition.reveal.name) == "Wētā {x}",
			"I18N invalid name isolated")
	preview.locale = "fr"
	for data: PackedByteArray in [JSON.stringify(preview).to_utf8_buffer(), PackedByteArray([255])]:
		labels.replace("en", resource(EN), PackedByteArray(), data)
		probe.check(labels.earned_name(ids[1], source) == source and labels.resolve("action.play") == "Play",
			"I18N bad file isolated")
	probe.app.name_sources.erase("en")
	album.items = all_items
	switch(probe, EN)
	album.commit_page(1)
	var target: String = album.visible_ids[0]
	var before: String = album.choices[0].accessibility_name
	album.choose_sort("added")
	album.commit_page(floori(album.filtered_ids.find(target) / float(album.PAGE_SIZE)))
	var same = album.choices[album.visible_ids.find(target)]
	probe.check(same.sheet_number == ("%02d sheet" % Session.DefinitionRegistry.ordinal(target))
		and same.accessibility_name == before, "I18N sheet and action survive paging and sorting")
	album.choose_sort("size")
	probe.app.language.choose("de")

static func edit(field: LineEdit, value: String) -> void:
	field.text = value
	field.text_changed.emit(value)

static func choose(control: OptionButton, value: int) -> void:
	control.select(value)
	control.item_selected.emit(value)

static func suggestions(probe) -> void:
	var album = probe.app.album
	var panel = album.filter_panel
	var items: Dictionary = album.items
	var ids: Array = items.keys()
	var metadata: Dictionary = album.metadata
	var statuses: Dictionary = album.statuses
	album.items = {}
	album.metadata = metadata.duplicate(true)
	album.statuses = statuses.duplicate()
	# Each sheet misses exactly one criterion. ID 7 has matching metadata
	# but is outside the accessible sessions supplied to the catalog.
	for i: int in range(8):
		var id: String = ids[i]
		var item := Session.new(items[id].definition)
		item.best_stars = 2
		if i == 2: item.definition.palette.append({"id":2,"color":"#b55848","symbol":"B"})
		if i == 4: item.player.width = 21
		if i == 5: item.player.height = 21
		album.statuses[id] = "error" if i == 1 else "recovered" if i == 0 else "loaded"
		album.metadata[id].category_id = "voegel" if i == 0 else "gebaeude-bauwerke"
		album.metadata[id].difficulty = {"level":"L2" if i in [3,6] else "L5"}
		if i != 7: album.items[id] = item
	album.choose_category("gebaeude-bauwerke")
	apply(album,"improve","mono",5,5,"20","20")
	var initial: Dictionary = album.filters.duplicate()
	var generation: int = album.generation
	var expected := {"category":[ids[0]], "status":[ids[1]], "mode":[ids[2]],
		"difficulty":[ids[3],ids[6]], "width":[ids[4]], "height":[ids[5]]}
	for axis: String in expected:
		album.open_filters()
		probe.check(panel.preview.text == "0 Treffer" and panel.offers.size() == 6, "Valid zero " + axis)
		var button: Button = panel.offers[axis]
		var count: String = "%d Treffer" % expected[axis].size()
		probe.check(button.visible and button.text.ends_with(count) and button.accessibility_name == button.text,
			"Only useful single relaxation " + axis)
		button.pressed.emit()
		var changed := initial.duplicate()
		if axis == "difficulty":
			changed.lower = 0
			changed.upper = 0
		else:
			changed[axis] = Filter.DEFAULTS[axis]
		probe.check(panel._validate().selection == changed and panel.preview.text == count
			and album.matching_states(changed).keys() == expected[axis]
			and not panel.offers.values().any(func(b): return b.visible)
			and album.filters == initial and album.generation == generation and album.filtered_ids.is_empty(),
			"Exact draft difference and IDs " + axis)
		if axis == "category":
			probe.check(panel.all_categories.visible and panel.all_categories.text == "Alle Kategorien"
				and album.category_choice.selected > 0, "Category only relaxed in draft")
		panel.actions.get_child(2).pressed.emit()
	album.open_filters()
	probe.check(not panel.all_categories.visible and panel._validate().selection == initial, "Discard every relaxation")
	edit(panel.width_input,"0")
	probe.check(panel.error.visible and panel.preview.text.is_empty() and panel.actions.get_child(0).disabled
		and not panel.offers.values().any(func(b): return b.visible), "Invalid width clears all suggestions")
	edit(panel.width_input,"19")
	edit(panel.height_input,"19")
	probe.check(not panel.error.visible and panel.preview.text == "0 Treffer"
		and not panel.offers.values().any(func(b): return b.visible), "No helpful single relaxation")
	panel.submit()
	probe.check(album.filters.width == 19 and album.filters.height == 19 and album.filtered_ids.is_empty(),
		"Valid zero can be applied")
	album.open_filters()
	edit(panel.width_input,"20")
	edit(panel.height_input,"20")
	panel.offers.category.pressed.emit()
	panel.actions.get_child(0).pressed.emit()
	probe.check(album.category_id.is_empty() and album.category_choice.selected == 0
		and album.filtered_ids == [ids[0]] and album.repair_buttons.has(ids[0]), "Apply category and preserve recovery")
	album.items = items
	album.statuses = statuses
	album.metadata = metadata
	album.reset_filters()

static func draft_navigation(probe) -> void:
	var album = probe.app.album
	var panel = album.filter_panel
	album.choose_category("gebaeude-bauwerke")
	album.commit_page(1,70,140)
	await probe.frames()
	var id: String = album.visible_ids[0]
	album.selected_id = id
	var before: Array = album.filtered_ids.duplicate()
	var generation: int = album.generation
	for discard: bool in [true,false]:
		album.open_filters()
		probe.check(panel.preview.text == "48 Treffer" and panel.mode_choice.selected == 0, "Draft starts at applied selection")
		if discard:
			choose(panel.mode_choice,2)
			probe.check(panel.preview.text == "0 Treffer" and panel.offers.mode.visible, "Mode updates immediately")
		panel.actions.get_child(2 if discard else 0).pressed.emit()
		await probe.frames()
		probe.check(album.generation == generation and album.filtered_ids == before and album.selected_id == id
			and album.page_index == 1 and album.positions() == Vector2i(70,140)
			and album.preference.criterion == "size" and album.preference.direction == "asc",
			"Cancel or identical apply preserves both offsets and selection")
	album.open_filters()
	panel.actions.get_child(1).pressed.emit()
	await probe.frames()
	probe.check(album.filters == Filter.DEFAULTS and album.page_index == 0 and album.positions() == Vector2i.ZERO
		and album.selected_id == id and album.preference.criterion == "size" and album.preference.direction == "asc",
		"Explicit reset from later spread preserves matching ID and sort")

static func rules(probe) -> void:
	var album = probe.app.album
	var originals: Dictionary = album.items.duplicate()
	var metadata: Dictionary = album.metadata.duplicate(true)
	var statuses: Dictionary = album.statuses.duplicate()
	var ids: Array = originals.keys()
	album.choose_sort("size")
	var saved: Dictionary = probe.save_bytes()
	var preference: PackedByteArray = FileAccess.get_file_as_bytes(album.preference.path)
	suggestions(probe)
	# Even IDs are solved. Odd IDs start fresh, then exercise cells, Redo and
	# recovered progress separately; invalid slots cannot acquire either status.
	for index: int in range(ids.size()):
		var item := Session.new(originals[ids[index]].definition)
		item.completed = index % 2 == 0
		if index % 3 == 0: item.definition.palette.append({"id":2,"color":"#b55848","symbol":"B"})
		album.items[ids[index]] = item
		album.statuses[ids[index]] = "loaded"
		var level: String = "L%d" % (index % 6)
		album.metadata[ids[index]].difficulty = null if index % 6 == 0 else {"method":"picross-difficulty-0.4","level":level,"assessment_type":"instrumented","confidence":"medium","plausible_range":[level,level],"r4_required":false}
	for index: int in [1,3,7]: album.items[ids[index]].player.commit([{"index":0,"before":-1,"after":1}])
	album.items[ids[3]].player.undo()
	album.statuses[ids[7]] = "recovered"
	for index: int in [5,8]: album.statuses[ids[index]] = "error"
	album.reset_filters()
	for spec: Array in [["all",54],["open",26],["new",23],["started",3],["solved",26]]:
		apply(album,spec[0])
		probe.check(album.filtered_ids.size() == spec[1],"K-A valid status " + spec[0])
	apply(album,"started")
	probe.check(Array(album.filtered_ids) == [ids[1],ids[3],ids[7]],"K-A cells, redo-only and recovered progress; invalid completed excluded")
	probe.check(album.notes[2].text == "Begonnen" and album.repair_buttons.has(ids[7]),"K-A recovered hit retains actual status and repair action")
	var repair_id: Array[String] = []
	var repair_callback := func(id: String) -> void: repair_id.append(id)
	album.repair_requested.connect(repair_callback)
	album.repair_buttons[ids[7]].pressed.emit()
	probe.check(repair_id == [ids[7]],"K-A recovery action retains canonical ID")
	album.repair_requested.disconnect(repair_callback)
	await probe.frames()
	probe.click(probe.app.repair_dialog.get_cancel_button())
	await probe.frames()
	for spec: Array in [["all",54],["mono",36],["color",18]]:
		apply(album,"all",spec[0])
		probe.check(album.filtered_ids.size() == spec[1],"K-A puzzle mode " + spec[0])
	for level: int in range(1,6):
		apply(album,"all","all",level,level)
		var expected: Array = []
		for index: int in range(level,54,6): expected.append(ids[index])
		probe.check(Array(album.filtered_ids) == expected,"K-A inclusive single difficulty L%d" % level)
	apply(album,"all","all",2,4)
	probe.check(album.filtered_ids.size() == 27,"K-A inclusive difficulty span")
	for span: Vector2i in [Vector2i(1,0),Vector2i(0,5)]:
		apply(album,"all","all",span.x,span.y)
		album.open_filters()
		probe.check(album.filter_panel.preview.text == "45 Treffer"
			and album.filtered_ids == ids.filter(func(id): return ids.find(id) % 6 != 0), "Draft excludes only missing ratings")
		album.filter_panel.hide()
		probe.check(album.filtered_ids.size() == 45,"K-A either difficulty boundary excludes only unrated")
	apply(album)
	probe.check(album.filtered_ids.size() == 54,"K-A no bounds includes unrated")
	apply(album,"all","all",0,0,"20","20")
	probe.check(album.filtered_ids.size() == 54,"K-A inclusive width and height")
	for limits: Array in [["19",""],["","19"],["19","20"]]:
		apply(album,"all","all",0,0,limits[0],limits[1])
		probe.check(album.filtered_ids.is_empty() and album.empty_message.text.contains("Filtern") and not album.filter_button.disabled,"K-A independent/combined dimension boundaries and no hits with reachable filter panel")
	album.choose_category("voegel")
	apply(album,"new","mono",1,5,"20","20")
	probe.check(Array(album.filtered_ids) == [ids[49],ids[53]],"K-A all axes form one AND pipeline")
	var valid: Dictionary = album.filters.duplicate()
	var generation: int = album.generation
	for spec: Array in [["0",""],["100",""],["-1",""],["1.5",""],["20×30",""],["abc",""],["","0"],["","100"],["","1.5"]]:
		apply(album,"all","color",0,0,spec[0],spec[1])
		probe.check(album.filters == valid and album.generation == generation and album.filter_panel.error.visible,"K-A invalid bounds/input visibly rejected, last valid selection retained")
	# Mutual menu limits prevent contradictory UI choices. Programmatic or
	# stale selections additionally follow the endpoint changed most recently.
	album.open_filters()
	var panel = album.filter_panel
	panel.upper.select(4)
	panel.upper.item_selected.emit(4)
	for level: int in range(1,6):
		probe.check(panel.lower.is_item_disabled(level) == (level>4),"K-A maximum L4 offers minima L1-L4 only")
	panel.lower.select(5)
	panel.lower.item_selected.emit(5)
	probe.check(panel.upper.selected == 5 and not panel.error.visible,"K-A raised minimum adjusts maximum without error")
	panel.upper.select(2)
	panel.upper.item_selected.emit(2)
	probe.check(panel.lower.selected == 2 and panel.upper.selected == 2 and panel.preview.text == "0 Treffer","K-A lowered maximum adjusts minimum to equality")
	for level: int in range(1,6):
		probe.check(panel.upper.is_item_disabled(level) == (level<2),"K-A minimum L2 offers maxima L2-L5 only")
	panel.upper.select(0)
	panel.upper.item_selected.emit(0)
	probe.check(not panel.lower.is_item_disabled(5) and not panel.upper.is_item_disabled(0),"K-A independent unbounded endpoint stays selectable")
	panel.lower.select(0)
	panel.lower.item_selected.emit(0)
	probe.check(not panel.upper.is_item_disabled(1),"K-A removing both bounds restores full menus")
	panel.hide()
	for dimension: String in ["1","99",""]:
		probe.check(Filter.validate("","all","all",0,0,dimension,dimension).has("selection"),"K-A supported dimension boundary " + dimension)
	var fresh := Filter.State.new(Session.new(originals[ids[0]].definition), "fresh", "")
	var size_limit: Dictionary = Filter.validate("","all","all",0,0,"20","30").selection
	probe.check(Filter.matches(size_limit,"",fresh,false,20,30,null) and not Filter.matches(size_limit,"",fresh,false,30,20,null),"K-A inclusive rectangle dimensions preserve orientation")
	var width_only: Dictionary = Filter.validate("","all","all",0,0,"20","").selection
	var height_only: Dictionary = Filter.validate("","all","all",0,0,"","20").selection
	probe.check(Filter.matches(width_only,"",fresh,false,20,50,null) and Filter.matches(height_only,"",fresh,false,50,20,null),"K-A either dimension independently unbounded")
	probe.check(probe.save_bytes() == saved and FileAccess.get_file_as_bytes(album.preference.path) == preference,"K-A all filter/draft/reset operations never write saves or preferences")
	album.reset_filters()
	album.items[ids[1]].best_stars = 2
	apply(album,"solved")
	probe.check(ids[1] in album.filtered_ids and not album.items[ids[1]].completed,"KAMP-B repeat keeps the solved filter and earned image")
	apply(album,"started")
	probe.check(ids[1] in album.filtered_ids and not album.items[ids[1]].reveal().is_empty(),"KAMP-B same active repeat also matches started")
	# Replays with a mark, only Redo or recovered history keep their best.
	for i: int in [1,3,5,7,8,48,49,50,51,52,53]: album.items[ids[i]].best_stars = 2
	album.items[ids[1]].player.commit([{"index":0,"before":1,"after":0}])
	album.statuses[ids[3]] = "backup_invalid"
	apply(album,"improve")
	probe.check(Array(album.filtered_ids) == [ids[1],ids[3],ids[7]] + ids.slice(48)
		and album.repair_buttons.has(ids[3]) and album.repair_buttons.has(ids[7])
		and album.feedback.visible, "Improve includes X, Redo and both repairs but excludes invalid slots")
	album.choose_category("voegel")
	apply(album,"improve","mono",1,4,"20","20")
	probe.check(Array(album.filtered_ids) == [ids[49],ids[50],ids[52]], "Improve intersects category, mode and inclusive range")
	apply(album,"improve","color",0,3,"20","20")
	probe.check(Array(album.filtered_ids) == [ids[51]], "Improve excludes missing level with upper bound alone")
	for limits: Array in [["19","20"],["20","19"]]:
		apply(album,"improve","color",0,3,limits[0],limits[1])
		probe.check(album.filtered_ids.is_empty(), "Improve respects each maximum")
	album.reset_filters()
	probe.check(album.filters == Filter.DEFAULTS and album.choices[5].disabled and album.reset_buttons[ids[5]].visible,
		"Reset exposes invalid slot diagnosis and reset")
	album.items = originals
	album.metadata = metadata
	album.statuses = statuses
	album.reset_filters()
	album._render(0)
	await probe.frames()
	probe.catalog_case("k-a-filter-rules")

static func improve_pages(probe) -> void:
	var album = probe.app.album
	var panel = album.filter_panel
	var ids: Array = album.items.keys().slice(0,25)
	var previous := {}
	for id: String in ids:
		previous[id] = album.items[id].best_stars
		album.items[id].best_stars = 1
	var saved: Dictionary = probe.save_bytes()
	var preference := FileAccess.get_file_as_bytes(album.preference.path)
	var generation: int = album.generation
	var first = album.choices[0]
	var before: Array = album.filtered_ids.duplicate()
	album.open_filters()
	choose(panel.status,5)
	var draft: Dictionary = Filter.validate("", "improve", "all", 0, 0, "", "").selection
	var matches: Array = album.matching_states(draft).keys()
	probe.check(matches == ids and panel.preview.text == "25 Treffer" and album.filters == Filter.DEFAULTS and album.filtered_ids == before
		and album.generation == generation and album.choices[0] == first, "Improve draft reads all IDs without rebuilding")
	panel.actions.get_child(2).pressed.emit()
	album.open_filters()
	probe.check(panel.status.selected == 0 and album.generation == generation, "Close discards improve draft")
	panel.status.select(5)
	panel.width_input.text = "0"
	panel.submit()
	probe.check(panel.visible and panel.error.visible and album.filtered_ids == before and album.generation == generation,
		"Invalid improve draft preserves list")
	panel.width_input.text = ""
	panel.submit()
	await probe.frames()
	probe.check(album.filtered_ids == matches and album.visible_ids == ids.slice(0,24)
		and album.filter_button.text == "Filter (1)" and album.positions() == Vector2i.ZERO, "Apply matches draft across pages")
	album.commit_page(1)
	await probe.frames()
	var last: String = ids.back()
	album.selected_id = last
	album.items[last].best_stars = 2
	album._render(0)
	probe.check(album.page_index == 1 and album.visible_ids == [last] and album.selected_id == last
		and album.choices[0].stars.earned == 2 and album.summary.text == "25 Treffer · 25 von 25 gelöst",
		"One to two keeps selected hit and updates best")
	album.items[last].best_stars = 3
	album.commit_page(1,70,140)
	await probe.frames()
	probe.check(album.page_index == 0 and album.positions() == Vector2i.ZERO and album.selected_id.is_empty()
		and album.visible_ids == ids.slice(0,24) and album.summary.text == "24 Treffer · 24 von 24 gelöst",
		"Two to three drops last page and clears selection and both offsets")
	for id: String in ids: album.items[id].best_stars = 3
	album._render(0)
	await probe.frames()
	probe.check(album.empty_message.visible and album.filtered_ids.is_empty() and album.choices.is_empty()
		and album.summary.text == "0 Treffer · 0 von 0 gelöst", "No improvable results")
	for id: String in ids: album.items[id].best_stars = previous[id]
	album.open_filters()
	panel.actions.get_child(1).pressed.emit()
	await probe.frames()
	probe.check(album.filters == Filter.DEFAULTS and album.filtered_ids == before and probe.save_bytes() == saved
		and FileAccess.get_file_as_bytes(album.preference.path) == preference, "Improve reset preserves saves and sort preference")

static func navigation(probe) -> void:
	var app = probe.app
	var album = app.album
	probe.surface.size = Vector2i(1920,1080)
	app.set_ui_scale(1.0)
	album.choose_sort("size")
	await draft_navigation(probe)
	await improve_pages(probe)
	apply(album,"open")
	await probe.frames()
	var ids: Array[String] = album.filtered_ids.duplicate()
	probe.check(ids.size()>24,"K-A full open result exceeds one page")
	album.commit_page(0)
	await probe.frames()
	album.scroll.scroll_vertical = 70
	album.right_scroll.scroll_vertical = 140
	var pair: Vector2i = album.positions()
	var generation: int = album.generation
	apply(album,"open")
	await probe.frames()
	probe.check(album.positions() == pair and album.generation == generation,"K-A same filter is a true no-op for both scrolls and live cards")
	app.show_information()
	app.language.choose("en-GB")
	app.return_to_work()
	await probe.frames()
	probe.check(album.choices[0].sheet_number.ends_with(" sheet") and album.filtered_ids == ids,
		"I18N hidden switch updates first returned spread without changing applied hits")
	app.language.choose("de")
	probe.check(album.filters.status == "open" and album.positions() == pair,"K-A information return preserves both offsets and filters")
	album.ensure_control_visible(album.choices[13])
	await probe.frames()
	pair = album.positions()
	var id: String = album.visible_ids[13]
	probe.click(album.choices[13])
	await probe.frames()
	probe.check(app.session.definition.id == id and app.work.visible,"K-A filtered right-half card opens exact ID")
	app.show_album()
	await probe.frames()
	probe.check(album.filters.status == "open" and album.positions() == pair and album.selected_id == id,"K-A work return preserves applied filter, ID and both scrolls")
	apply(album,"new")
	await probe.frames()
	probe.check(album.page_index == 0 and album.positions() == Vector2i.ZERO,"K-A changed filter resets page and both scrolls")
	# A live completion and confirmed reset change membership before clamping.
	album.reset_filters()
	apply(album,"solved")
	await probe.frames()
	var solved_ids: Array[String] = album.filtered_ids.duplicate()
	album.commit_page(1)
	await probe.frames()
	var target: String = album.visible_ids[0]
	var foreign: Dictionary = probe.save_bytes(app.store.key_for_definition(target))
	probe.click(album.reset_buttons[target])
	await probe.frames()
	probe.check(app.reset_id == target,"K-A filtered reset dialog binds exact ID")
	apply(album,"new")
	probe.click(app.reset_dialog.get_ok_button())
	await probe.frames()
	probe.check(target in album.filtered_ids and probe.save_bytes(app.store.key_for_definition(target)) == foreign,"K-A confirmed reset refreshes current filter and preserves foreign slot bytes")
	apply(album,"solved")
	# Remove the remaining last-page membership through the live session source.
	for solved: String in solved_ids.slice(24): album.items[solved].completed = false
	album.page_index = 1
	album._render(99999)
	await probe.frames()
	probe.check(album.page_index == 0 and album.positions() == Vector2i.ZERO,"K-A removed last page clamps page and both offsets to top")
	for solved: String in solved_ids: album.items[solved].completed = solved != target
	album.reset_filters()
	apply(album,"new")
	await probe.frames()
	var opened: String = album.visible_ids[0]
	album.ensure_control_visible(album.choices[0])
	probe.click(album.choices[0])
	await probe.frames()
	# Use the existing completion helper/real Session gesture path and SaveStore.
	for row: int in range(app.session.player.height):
		for column: int in range(app.session.player.width):
			if app.session.definition.solution[row][column] > 0:
				app.session.gesture.begin(app.session.player,Vector2i(column,row),1)
				app.session.finish()
	probe.check(app.session.completed and app._save_current(),"K-A newly completed session and save succeed")
	app.show_album()
	await probe.frames()
	probe.check(not opened in album.filtered_ids,"K-A completion refreshes new filter on return")
	album.show_error(opened,"TEST ONLY write failed")
	apply(album,"all","all",0,0,"1","1")
	await probe.frames()
	probe.check(album.feedback.visible and album.feedback.text.contains("nicht gespeichert") and not album.feedback.text.contains("write failed") and album.filtered_ids.is_empty(),"K-A filtered-out save failure remains visible separately from no hits")
	var sort_pair: Array = [album.preference.criterion,album.preference.direction]
	album.reset_filters()
	await probe.frames()
	probe.check(album.filters == Filter.DEFAULTS and [album.preference.criterion,album.preference.direction] == sort_pair,"K-A reset neutralizes category and all axes, retains sort pair")
	album.errors[opened] = ""
	album._render(0)
	await probe.frames()
	# A message outside the visible cards must not move either page. Even a
	# long save/sort error remains inside the existing free heading area.
	var hidden: String = album.filtered_ids[-1]
	for spec: Vector3i in [Vector3i(1280,720,125),Vector3i(1920,1080,100),Vector3i(2560,1440,100)]:
		probe.surface.size = Vector2i(spec.x,spec.y)
		app.set_ui_scale(spec.z/100.0)
		await probe.frames()
		var controls: Array = [album.scroll,album.right_scroll,album.category_choice,album.sort_choice,album.filter_button,album.previous_button,album.next_button]
		controls.append_array(album.choices)
		var before: Array = controls.map(func(control: Control) -> Vector2: return control.get_global_rect().position)
		album.show_error(hidden,"TEST ONLY very long failed save message outside the visible page, with enough text to exercise wrapping in the bounded heading area.")
		album.preference.error = "TEST ONLY sorting preference write failed"
		album._preference_status()
		await probe.frames()
		probe.check(before == controls.map(func(control: Control) -> Vector2: return control.get_global_rect().position),"K-A save/sort messages never move cards, scroll areas or controls")
		probe.check(album.notice_area.get_global_rect().end.y <= album.sort_choice.get_global_rect().position.y and album.notice_area.get_global_rect().position.x > spec.x/2.0,"K-A messages occupy fixed right heading above sorting/filter row")
		album.errors[hidden] = ""
		album._update_feedback()
		album.preference.error = ""
		album._preference_status()
		await probe.frames()
		probe.check(before == controls.map(func(control: Control) -> Vector2: return control.get_global_rect().position),"K-A clearing messages never moves catalog controls or cards")
	probe.catalog_case("k-a-filter-navigation")
