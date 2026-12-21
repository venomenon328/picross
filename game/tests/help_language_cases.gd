extends RefCounted
## One distinct marker per teaching slot, exercised in catalog/information.
const Help = preload("res://ui/help_text.gd")

static func english() -> PackedByteArray:
	var words := {}
	for key: String in Help.DE:
		words[key] = "EN "+key
	words["controls.tab"] = "Mouse and keyboard controls"
	words["controls.protection"] = "A longer paragraph … ".repeat(80)
	return JSON.stringify({"format":"picross-help-preview/v1", "locale":"en", "overrides":words}).to_utf8_buffer()

static func check_hints(r: SceneTree, panel: Control, words: Dictionary) -> void:
	var chapter: Control = panel.chapters[2]
	var keys := ["tools.body", "hints.heading", "hints.body", "check", "check_result", "reveal",
		"uses", "stars", "undo_hint", "new_attempt", "stars_example", "fill.heading"]
	var previous := -INF
	for suffix: String in keys:
		var key := "controls." + suffix
		var label: Label = panel.labels[key]
		var rect := label.get_global_rect()
		r.check(chapter.is_ancestor_of(label) and label.is_visible_in_tree() and label.text == words[key]
			and rect.position.y >= previous and rect.size.y > 0, "HIL: ordered Controls label " + key)
		previous = rect.end.y

static func run(r: SceneTree) -> void:
	var app: Control = r.app
	var panel: Control = app.help_panel
	var scroll: ScrollContainer = panel.scroll
	var words: Dictionary = JSON.parse_string(english().get_string_from_utf8()).overrides
	r.check(panel.labels.size() == 91 and panel.buttons.size() == 4, "HIL: all 95 uses built")
	for key: String in panel.labels:
		r.check(panel.labels[key].text == words[key], "HIL: startup including hidden "+key)
	var diagrams := ["unknown","filled","empty","e1","e2-cross","e2-empty","e2-finish",
		"e4-same","e4-touch","e4-gap","empty","clue-open","clue-filled","clue-closed",
		"e1","e3-first","e3-last","e3-overlap"]
	var captions := ["basics.unknown","basics.filled","basics.empty","basics.exact_line",
		"basics.cross","basics.outer","basics.complete","colours.same_colour","colours.adjacent",
		"colours.gap","controls.right_click","controls.open","controls.filled","controls.closed",
		"","tips.leftmost","tips.rightmost","tips.certain"]
	r.check(panel.figures.size() == diagrams.size(), "HIL: complete diagram set")
	for i: int in range(diagrams.size()):
		var figure: Control = panel.figures[i]
		var group := figure.get_parent()
		if group.get_parent() is HBoxContainer: group = group.get_parent()
		var labels := group.find_children("*","Label",true,false)
		r.check(figure.identity == "help/"+diagrams[i] and (labels.is_empty() if captions[i] == ""
			else labels.size() == 1 and labels[0].text == words[captions[i]]), "HIL: diagram "+str(i))
	app.language.choose("de")
	r.click(app.album.help_button)
	await r.frames()
	r.click(panel.buttons[2])
	await r.frames()
	panel.choose(3)
	await r.frames()
	scroll.scroll_vertical = 100
	panel.choose(2)
	await r.frames()
	r.check(scroll.scroll_vertical == 0 and scroll.get_v_scroll_bar().max_value >= panel.chapters[2].size.y-1,
		"HIL: returning to a longer chapter updates the range before the first scroll")
	check_hints(r, panel, Help.DE)
	var tab: Button = panel.buttons[2]
	var width := tab.size.x
	var line: Dictionary = tab.underline()
	var advance: float = panel.advances[20]
	var item: Control = panel.labels["controls.protection"].get_parent()
	var height := item.size.y
	scroll.scroll_vertical = roundi(item.position.y + height * 0.4)
	await r.frames()
	var offset := scroll.scroll_vertical
	var fraction := (offset-item.position.y)/height
	panel.buttons[1].grab_focus()
	r.click(app.information.get_node("settings-access"))
	await r.frames()
	app.language_choice.grab_focus()
	app.language.choose("en-GB")
	await r.frames()
	await r.frames()
	r.check(app.language_choice.has_focus() and not panel.is_visible_in_tree(), "HIL: settings keeps focus")
	r.click(app.information.get_node("help-access"))
	await r.frames()
	await r.frames()
	check_hints(r, panel, words)
	r.check(panel.chapter == 2 and tab.selected and panel.buttons[1].has_focus(), "HIL: independent focus and chapter")
	r.check(tab.text == words["controls.tab"] and tab.accessibility_name == tab.text and tab.tooltip_text == tab.text
		and tab.size.x > width and tab.underline() != line and panel.advances[20] != advance,
		"HIL: live register, underline and copy measurements")
	r.check(item.size.y > height and absf(scroll.scroll_vertical-item.position.y-fraction*item.size.y) <= 1,
		"HIL: same relative place in the longer paragraph")
	app.language.choose("de")
	await r.frames()
	await r.frames()
	r.check(absi(scroll.scroll_vertical-offset) <= 2 and tab.size.x == width, "HIL: German reading round trip")
	for key: String in panel.labels:
		r.check(panel.labels[key].text == Help.DE[key], "HIL: no English left in "+key)
	app.language.choose("en-GB")
	panel.choose(3)
	app.help_sources.en = PackedByteArray()
	app.language.choose("de")
	app.language.choose("en-GB")
	await r.frames()
	await r.frames()
	r.check(panel.chapter == 3 and scroll.scroll_vertical == 0 and tab.text == "Bedienung"
		and app.language_choice.text == "English (UK)", "HIL: new choice cancels old anchor and missing help stays local")
	app.help_sources.clear()
	app.language.choose("de")
	app.language.choose("en-GB")
	r.check(tab.text == "Controls" and panel.labels["tips.crossings"].text.contains("How to play"),
		"HIL: normal English source after removing the isolated override")
	app.return_to_work()
	await r.frames()
	app.show_information("help")
	await r.frames()
	r.check(panel.chapter == 0 and scroll.scroll_vertical == 0 and panel.focused_tab == null, "HIL: fresh visit")
	app.return_to_work()
