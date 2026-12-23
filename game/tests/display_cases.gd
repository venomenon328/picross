extends RefCounted
## Cheap display regression in the existing catalog/information process.
const Preference = preload("res://model/display_preference.gd")
const Policy = preload("res://model/display_policy.gd")
const Controller = preload("res://ui/display_controller.gd")
const Settings = preload("res://ui/display_settings.gd")

class Server extends RefCounted:
	var geometry: Dictionary = {"screen":0,"desktop":Vector2i(2560,1440),"usable":Rect2i(0,0,2560,1400),"decorations":Vector2i(16,39),"offset":Vector2i(8,31),"dpi":96}
	var state: Dictionary = {"mode":"window","client":Vector2i(1920,1080),"outer":Rect2i(8,31,1936,1119),"minimized":false}
	var reject: String = ""
	func context() -> Dictionary: return geometry.duplicate()
	func observed() -> Dictionary: return state.duplicate()
	func apply(selection: Dictionary) -> Dictionary:
		var target: Dictionary = Policy.resolve(selection,geometry)
		if target.mode == reject: return target
		state.mode = target.mode
		state.client = Preference.pixels(target.preset) if target.mode == "window" else geometry.desktop
		state.outer = Rect2i(geometry.usable.position,state.client+geometry.decorations)
		return target
	func keep_visible(_selection: Dictionary) -> void: pass
	func settle(_selection: Dictionary) -> void: pass

static func settle(control: Controller) -> void:
	for i: int in range(3): control.advance(Time.get_ticks_msec())

static func motion(r: SceneTree) -> void:
	var app: Control = r.app
	var choice: OptionButton = app.motion_choice
	var book = app.book
	var path := "user://invalid-motion.txt"
	for data: String in ["picross-book-motion-v2\nshort\n", "picross-book-motion-v1\nshort\nextra", ""]:
		var file := FileAccess.open(path, FileAccess.WRITE)
		file.store_string(data)
		file.close()
		r.check(app.BookMotion.new(path).selection == 0, "Invalid book motion defaults to Normal")
	r.check(choice.selected == 0 and choice.text == "Normal" and choice.item_count == 2
		and book._duration("open") == 3.0 and book._duration("return") == 1.8
		and book._duration("page") == 0.85, "Default book timings")
	choice.select(1)
	choice.item_selected.emit(1)
	app.language.choose("de")
	r.check(choice.text == "Kurz" and choice.accessibility_name == "Buchbewegung"
		and choice.tooltip_text.contains("Bildenthüllung"), "German scope and selection")
	app.language.choose("en-GB")
	r.check(choice.text == "Fast" and choice.accessibility_name == "Book transitions"
		and choice.accessibility_description.contains("picture reveal")
		and app.BookMotion.new().selection == 1, "Live relabel and fresh preference load")
	r.check(book._duration("open") == 1.2 and book._duration("return") == 0.75
		and book._duration("page") == 0.4, "Short book timings")
	app.show_information("help")
	r.check(book.duration == 0.65, "Pan duration unchanged")
	app.show_information("settings")
	app.return_to_work()
	r.check(book.duration == 0.85, "Information leaf unchanged")
	app.show_information()
	choice.select(0)
	choice.item_selected.emit(0)
	r.check(app.BookMotion.new().selection == 0, "Persist Normal again")

static func translated(r: SceneTree) -> void:
	var app: Control = r.app
	r.check(app.language.active == "en-GB" and app.settings_text.overrides.size() == app.settings_text.DE.size()
		and app.actions.menu.tooltip_text == "Open settings" and app.actions.help.accessibility_name == "Open help"
		and app.album_button.tooltip_text == "Back to the catalogue","Settings and work navigation use bundled English at startup")
	app.show_information()
	await r.frames()
	r.information_back_labels("Back to the catalogue")
	motion(r)
	await r.frames()
	var choice: OptionButton = app.view_choice
	var initial := choice.selected
	app.language.choose("de")
	app.ui_scale_choice.grab_focus()
	app.language.choose("en-GB")
	for scale: float in [1.25,1.0]:
		app.set_ui_scale(scale)
		app.info.layout()
		await r.frames()
		var current: Button = app.information.get_node("settings-access")
		r.check(current.selected and current.tooltip_text == "Settings (current view)" and current.accessibility_name == current.tooltip_text
			and choice.selected == initial and choice.text == "Fit grid" and app.ui_scale_choice.has_focus()
			and app.clue_contour_choice.get_item_text(2) == "All around (thick)", "Settings survive repeated layout")
	app.show_information("help")
	app.language.choose("de")
	r.information_back_labels("Zurück zum Katalog")
	app.settings_sources.en = PackedByteArray()
	app.language.choose("en-GB")
	r.check(app.settings_text.overrides.is_empty() and app.info.section == "help"
		and app.information.get_node("help-access").tooltip_text == "Hilfe (aktuelle Ansicht)"
		and app.actions.help.tooltip_text == "Open help","Explicit empty settings isolate fallback")
	app.settings_sources.en = JSON.stringify({"format":"picross-settings-preview/v1","locale":"en","overrides":{
		"scale":"Scale","size.desktop":"{width} x {wrong}","display.countdown":{"one":"Only {count}"}}}).to_utf8_buffer()
	app._apply_language("en")
	r.check(app.settings_text.overrides == {"scale":"Scale"} and app.settings_text.resolve("display.countdown",{"count":1}).contains("1 Sekunde "), "Reject bad variables and entire partial plural")
	app.settings_sources.clear()
	app._apply_language("en")
	app.return_to_work()
	app.select_puzzle(0)
	app.show_information()
	r.information_back_labels("Back to the puzzle")
	var storage := Preference.new("user://bundled/display.json")
	var control := Controller.new()
	var panel := Settings.new()
	app.display_group.add_child(panel)
	app.display_settings = panel
	panel.configure(app,control)
	control.start(Server.new(),storage)
	settle(control)
	control.request("exclusive","1920x1080")
	r.check(panel.shield.visible and panel.accept.disabled and panel.prompt.text == "Checking display settings …","Checking blocks acceptance")
	settle(control)
	var deadline := control.deadline
	app.language.choose("de")
	r.check(control.preview and panel.shield.visible and panel.mode_choice.disabled and panel.accept.text == "Beibehalten","Preview stays locked on switch")
	app.language.choose("en-GB")
	r.check(control.deadline == deadline and control.active.mode == "exclusive" and panel.size_choice.text == "2560 × 1440 (desktop)","Language leaves deadline and desktop unchanged")
	for seconds: int in [15,1,0]:
		panel.refresh(deadline-seconds*1000)
		r.check(panel.prompt.text.contains(str(seconds)+(" second or" if seconds == 1 else " seconds or")),"English countdown "+str(seconds))
	control.advance(deadline)
	settle(control)
	r.check(control.active.mode == "window" and panel.feedback.text == "Previous display settings restored.","Timeout feedback")
	control.request("borderless","1920x1080")
	settle(control)
	panel.reject.pressed.emit()
	settle(control)
	r.check(not panel.shield.visible and control.active.mode == "window" and not FileAccess.file_exists(storage.path),"Cancel without writing")
	control.request("borderless","1920x1080")
	settle(control)
	panel.accept.pressed.emit()
	r.check(not panel.feedback.visible and storage.load_selection().mode == "borderless","No success message")
	storage.fail_write = true
	control.request("window","1600x900")
	settle(control)
	control.confirm()
	settle(control)
	r.check(panel.feedback.text.begins_with("Could not save") and control.active.mode == "borderless","Localized write failure and rollback")
	app.language.choose("de")
	r.check(panel.feedback.text.contains("nicht gespeichert") and not control.preview and storage.load_selection().mode == "borderless","Existing failure relocalizes without writing")
	var original_size: Vector2i = r.surface.size
	r.surface.size = Vector2i(1280,720)
	app.set_ui_scale(1.25)
	await r.frames()
	app.info_scroll.scroll_vertical = 500
	await r.frames()
	var reading: int = app.info_scroll.scroll_vertical
	app.language.choose("en-GB")
	await r.frames()
	r.check(reading > 0 and app.info_scroll.scroll_vertical == reading, "Relabeling preserves settings scroll")
	app.show_information("help")
	await r.frames()
	app.show_information()
	await r.frames()
	r.check(app.info_scroll.scroll_vertical == reading and app.information.get_node("settings-access").has_focus(),
		"Returning from help keeps the reading position and a visible focus target")
	r.surface.size = original_size
	control.free()

static func run(r: SceneTree) -> void:
	var context: Dictionary = Server.new().context()
	r.check(Policy.available(context) == ["1280x720","1366x768","1600x900","1920x1080","1920x1200"],"ANZ: actual decorations and taskbar filter presets")
	context.usable = Rect2i(0,0,3840,2120)
	r.check("3840x2160" not in Policy.available(context),"ANZ: 4K decorated client does not fit a 4K desktop")
	context.usable = Rect2i(0,0,2560,1560)
	r.check("1920x1200" in Policy.available(context) and "2560x1600" not in Policy.available(context),"ANZ: 16:10 presets use usable height")
	context.usable = Rect2i(-1920,40,1920,1040)
	r.check(Policy.resolve(Preference.defaults(),context) == {"mode":"window","preset":"1600x900"},"ANZ: largest fitting default below 1080p")
	r.check(Policy.position(context,Vector2i(1600,900),Vector2i(8000,-9000)) == Vector2i(-1608,71),"ANZ: nonzero/negative monitor coordinates clamp whole decoration")
	context.usable = Rect2i(0,0,1280,680)
	r.check(Policy.resolve(Preference.defaults(),context).mode == "borderless","ANZ: 720p desktop needs real borderless fallback")
	context.usable = Rect2i(0,0,1920,1040)
	context.decorations = Vector2i(24,60)
	r.check(Policy.resolve(Preference.defaults(),context).preset == "1600x900","ANZ: DPI-scaled measured frame is counted")
	var path: String = r.app.store.root.path_join("display-test.json")
	var storage = Preference.new(path)
	r.check(storage.load_selection() == Preference.defaults(),"ANZ: missing preference uses safe default")
	var valid: Dictionary = {"mode":"exclusive","preset":"2560x1600"}
	r.check(storage.save_selection(valid) and storage.load_selection() == valid,"ANZ: closed, validated preference roundtrip")
	var original: PackedByteArray = FileAccess.get_file_as_bytes(path)
	storage.fail_write = true
	r.check(not storage.save_selection(Preference.defaults()) and FileAccess.get_file_as_bytes(path) == original and not storage.error_key.is_empty(),"ANZ: failed write preserves previous valid bytes")
	storage.fail_write = false
	storage.fail_replace = true
	r.check(not storage.save_selection(Preference.defaults()) and FileAccess.get_file_as_bytes(path) == original,"ANZ: publication failure after rotation restores previous valid primary")
	storage.fail_replace = false
	r.check(DirAccess.rename_absolute(path,path+".bak") == OK and storage.load_selection() == valid,"ANZ: interrupted replacement gap recovers confirmed backup")
	DirAccess.rename_absolute(path+".bak",path)
	# Real rename failure, after writing a valid temporary file.
	var blocked: String = path+"-directory"
	DirAccess.make_dir_recursive_absolute(blocked)
	var blocked_storage = Preference.new(blocked)
	r.check(not blocked_storage.save_selection(valid) and DirAccess.dir_exists_absolute(blocked) and not FileAccess.file_exists(blocked+".tmp"),"ANZ: real replacement error leaves target and removes candidate")
	var raw: String = JSON.stringify({"format":Preference.FORMAT,"mode":"window","preset":"1920x1080"})
	for corrupt: String in ["{", "[]", raw.replace("v1","v2"), raw.replace("1920x1080","1921x1080"), raw.replace("window","maximized"), raw.replace("\"window\"","true"), raw.insert(1,'"mode":"window",'),raw.insert(1,'"mo\\u0064e":"window",'),raw.insert(1,'"other":0,'),raw.replace("}",",}")]:
		r.check(Preference.decode(corrupt).is_empty(),"ANZ: reject corrupt/foreign/duplicate preference: "+corrupt)
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_string("bad preference")
	file.close()
	r.check(storage.load_selection() == Preference.defaults() and not storage.error_key.is_empty(),"ANZ: invalid file gives visible safe default")
	var backend := Server.new()
	var control := Controller.new()
	r.root.add_child(control)
	control.set_process(false)
	control.start(backend,storage)
	settle(control)
	r.check(control.active == Preference.defaults() and not control.applying,"ANZ: initial mode is verified")
	r.check(storage.save_selection(control.active),"ANZ: seed confirmed on disk")
	original = FileAccess.get_file_as_bytes(path)
	control.request("exclusive","1920x1080")
	settle(control)
	r.check(control.preview and backend.state.mode == "exclusive" and control.seconds_left(control.deadline-15000) == 15,"ANZ: exclusive preview with exactly 15 seconds")
	control.request("window","1280x720")
	r.check(control.active.mode == "exclusive" and FileAccess.get_file_as_bytes(path) == original,"ANZ: chained preview refused and crash-before-confirm leaves disk unchanged")
	backend.state.minimized = true
	control.advance(control.deadline-1000)
	r.check(control.preview and FileAccess.get_file_as_bytes(path) == original,"ANZ: Alt-Tab/minimize neither confirms nor cancels preview")
	backend.state.minimized = false
	control.advance(control.deadline)
	settle(control)
	r.check(not control.preview and control.active.mode == "window" and control.active.preset == "1920x1080","ANZ: timeout returns previous mode and preset")
	control.request("borderless","1920x1080")
	settle(control)
	control.confirm()
	r.check(storage.load_selection().mode == "borderless" and not control.preview,"ANZ: explicit accepted fullscreen persisted")
	control.request("window","1280x720")
	settle(control)
	control.cancel()
	settle(control)
	r.check(control.active.mode == "borderless" and control.active.preset == "1920x1080","ANZ: cancel restores last confirmed fullscreen and window preset")
	storage.fail_write = true
	control.request("window","1600x900")
	settle(control)
	control.confirm()
	settle(control)
	r.check(control.active.mode == "borderless" and control.message_key == "display.write_error" and storage.load_selection().mode == "borderless","ANZ: failed acceptance rolls back with honest error")
	storage.fail_write = false
	backend.reject = "exclusive"
	control.request("exclusive","1920x1080")
	control.advance(control.settle_deadline+1)
	control.advance(control.settle_deadline+1)
	control.advance(control.settle_deadline+1)
	settle(control)
	r.check(control.active.mode == "borderless" and not control.preview and control.message_key == "display.unavailable","ANZ: unsupported exclusive falls back honestly without saving")
	backend.reject = ""
	control.request("window","1920x1080")
	settle(control)
	control.confirm()
	var saved_bytes: PackedByteArray = FileAccess.get_file_as_bytes(path)
	backend.geometry.usable = Rect2i(0,0,1280,680)
	backend.geometry.desktop = Vector2i(1280,720)
	control.poll_at = 0
	control.advance(Time.get_ticks_msec())
	settle(control)
	r.check(control.active.mode == "borderless" and FileAccess.get_file_as_bytes(path) == saved_bytes,"ANZ: monitor fallback remains transient and visible")
	r.check(r.app.display_settings == null and r.app.ui_scale_choice.item_count == 2 and r.app.view_choice.item_count == 2,"N02: common non-native settings work without physical display controls")
	r.check(r.app.ui_scale_choice.get_parent().help == null and r.app.view_choice.get_parent().help != null,"N03: common non-native UI has only the view help")
	var panel := Settings.new()
	r.app.display_group.add_child(panel)
	r.app.display_group.move_child(panel,0)
	r.app.display_settings = panel
	panel.configure(r.app,control)
	r.check(panel.size_choice.disabled and panel.size_choice.text == "1280 × 720 (Desktop)" and control.active.preset == "1920x1080","ANZ N01: desktop in disabled size field without changing remembered preset")
	r.check(panel.feedback.visible and panel.save_current.visible,"ANZ N01: temporary fallback keeps its explanation and explicit acceptance")
	control.request("borderless",control.active.preset)
	settle(control)
	control.confirm()
	r.check(not panel.feedback.visible and not panel.save_current.visible,"ANZ N01: successful acceptance leaves no permanent success text")
	control.request("window","1280x720")
	settle(control)
	control.cancel()
	settle(control)
	r.check(panel.feedback.visible,"ANZ N01: rollback feedback is not suppressed")
	backend.geometry = Server.new().geometry
	control.request("window","1920x1080")
	settle(control)
	control.confirm()
	r.check(panel.size_choice.text == "1920 × 1080" and not panel.size_choice.disabled,"ANZ N01: window field restores preset after fullscreen label")
	storage.fail_write = true
	control.request("borderless",control.active.preset)
	settle(control)
	control.confirm()
	settle(control)
	r.check(panel.feedback.visible and panel.feedback.text.contains("nicht gespeichert"),"ANZ N01: storage error remains visible after failed acceptance")
	storage.fail_write = false
	r.app.show_information("settings")
	for size: Vector2i in [Vector2i(1920,1080),Vector2i(1280,720)]:
		r.surface.size = size
		r.app.size = Vector2(size)
		for scale: float in [1.0,1.25]:
			r.app.return_to_work()
			r.app.set_ui_scale(scale)
			await r.frames()
			var catalog_font: Font = r.app.title.get_theme_font("font")
			var catalog_size: int = r.app.title.get_theme_font_size("font_size")
			r.check(r.app.album.visible and r.app.catalog_title.is_visible_in_tree() and not r.app.title.visible and catalog_font.resource_path == "res://art/drawing/BaksoDaging-Regular.ttf","BTI: illustrated catalog replaces the hidden legacy title")
			r.app.show_information("settings")
			await r.frames()
			var groups: Array = [r.app.settings_panel.get_node("display-options"),r.app.settings_panel.get_node("puzzle-options")]
			r.check(groups[0].heading.text == "Anzeige" and groups[1].heading.text == "Rätselansicht" and r.app.settings_panel.get_node("account-settings").heading.text == "Spielerkonto" and r.app.settings_panel.get_child_count() == 3,"B2: account access alongside display and puzzle settings")
			r.check(r.app.settings_title.get_theme_font("font") == catalog_font and catalog_size == roundi(28*scale) and r.app.settings_title.get_theme_font_size("font_size") == catalog_size,"BTI: settings text fallback retains Bakso resource and size")
			for group: Control in groups:
				r.check(group.heading.get_theme_font("font") == catalog_font and group.heading.get_theme_font_size("font_size") == roundi(20*scale) and group.heading.get_theme_font_size("font_size") < catalog_size,"N03-E01: smaller Bakso 20 group titles retain original resource")
			var column: Rect2 = r.app.settings_panel.get_global_rect()
			var scroll: Rect2 = r.app.info_scroll.get_global_rect()
			# ScrollContainer centres its child in the usable region beside the
			# actual visible bar. SBR's wider track must not become a tolerance
			# failure or move the settings onto the bar to satisfy the old oracle.
			var bar: VScrollBar = r.app.info_scroll.get_v_scroll_bar()
			var gutter: float = bar.get_combined_minimum_size().x if bar.visible else 0.0
			var usable: Rect2 = Rect2(scroll.position,Vector2(scroll.size.x-gutter,scroll.size.y))
			r.check(column.size.x <= 640*scale+1 and column.size.x <= usable.size.x and absf(column.get_center().x-usable.get_center().x) <= 1 and r.app.info_scroll.get_h_scroll_bar().max_value <= scroll.size.x,"N02: compact groups centred in usable safe left paper without horizontal scrolling "+str(column)+" / "+str(usable)+" / max="+str(r.app.info_scroll.get_h_scroll_bar().max_value))
			var last_x: float = -1
			var help_count: int = 0
			for field: Control in r.app.settings_fields:
				var choice: OptionButton = field.choice
				var help: Button = field.help
				r.check(field.caption.global_position.x < choice.global_position.x and absf(field.caption.get_global_rect().get_center().y-choice.get_global_rect().get_center().y) < 1 and choice.size.y >= 44*scale,"N03: inline label and HZ choice "+str(field.name))
				if field.caption.text in ["Fenstergröße","Rätselansicht"]:
					help_count += 1
					r.check(help != null and help.global_position.x >= choice.get_global_rect().end.x and absf(help.get_global_rect().end.x-field.get_global_rect().end.x) < 1 and help.size.x >= 44*scale and help.size.y >= 44*scale and help.focus_mode == Control.FOCUS_ALL and help.text.is_empty() and help.get_theme_stylebox("normal") is StyleBoxEmpty and not help.tooltip_text.is_empty(),"N03: independent icon-only help at safe row edge "+str(field.name))
				else:
					r.check(help == null and field.get_child_count() == 2 and absf(choice.get_global_rect().end.x-field.get_global_rect().end.x) < 1,"N03: no help/focus placeholder; dropdown fills released width and gap "+str(field.name))
				r.check(last_x < 0 or absf(choice.global_position.x-last_x)<1,"N02: common measured columns")
				last_x = choice.global_position.x
				r.check(column.grow(1).encloses(field.get_global_rect()),"N02: complete row inside frame")
			r.check(help_count == 2,"N03: exactly two field help buttons")
			r.check(r.app.ui_scale_choice.item_count == 2 and r.app.ui_scale_choice.get_item_text(0) == "100 %" and r.app.ui_scale_choice.get_item_text(1) == "125 %" and r.app.ui_scale_choice.selected == (1 if scale == 1.25 else 0),"N02: UI dropdown matches session scale")
			r.check(not r.app.board.has_method("reset_clue_pan") and r.app.settings_panel.find_children("exit-options","",true,false).is_empty(),"N02: manual reset command and settings exit removed")
			var tip_help: Button = panel.size_choice.get_parent().help
			r.check(tip_help.tooltip_text.contains("Desktopauflösung") and not tip_help.disabled and r.app.view_choice.get_parent().help.tooltip_text.contains("kleinere Zellen"),"N02: complete explanations on separate question marks")
			r.app.info_scroll.ensure_control_visible(r.app.animation_toggle)
			await r.frames()
			r.check(scroll.grow(1).encloses(r.app.animation_toggle.get_global_rect()),"N02: bottom setting reachable by vertical scroll")
			r.app.info_scroll.ensure_control_visible(tip_help)
			tip_help.grab_focus()
			await r.frames()
			r.check(is_instance_valid(tip_help.focus_tip) and Rect2(Vector2.ZERO,Vector2(size)).encloses(tip_help.focus_tip.get_global_rect()),"N02: focus opens styled help inside viewport")
			tip_help.layout(1.25 if scale == 1.0 else 1.0)
			r.check(not is_instance_valid(tip_help.focus_tip),"N02: scale change dismisses help")
			tip_help.layout(scale)
			r.app.ui_scale_choice.grab_focus()
			tip_help.grab_focus()
			await r.frames()
			r.check(is_instance_valid(tip_help.focus_tip),"N02: help reopens on new focus")
			r.app.ui_scale_choice.grab_focus()
			await r.frames()
			r.check(not is_instance_valid(tip_help.focus_tip),"N02: focus exit dismisses help")
			r.app.info_scroll.scroll_vertical = 0
			await r.frames()
			r.click(panel.mode_choice)
			await r.frames()
			var popup: PopupMenu = panel.mode_choice.get_popup()
			r.check(popup.visible and Rect2i(Vector2i.ZERO,size).encloses(Rect2i(popup.position,popup.size)),"ANZ N01: opened mode popup fits viewport")
			r.app.show_information("help")
			await r.frames()
			r.check(not popup.visible,"ANZ N01: help transition dismisses popup")
			r.app.show_information("settings")
	control.request("borderless",control.active.preset)
	settle(control)
	for size: Vector2i in [Vector2i(1280,720),Vector2i(3840,2160),Vector2i(1920,1200)]:
		r.surface.size = size
		r.app.size = Vector2(size)
		for scale: float in [1.0,1.25]:
			r.app.set_ui_scale(scale)
			await r.frames()
			panel.layout_card()
			var safe: Rect2 = Rect2(Vector2.ZERO,Vector2(size))
			r.check(safe.encloses(panel.card.get_global_rect()) and panel.accept.custom_minimum_size.y == 44*scale,"ANZ: safe confirmation and HZ targets "+str(size)+" UI "+str(scale))
	control.cancel()
	settle(control)
	r.app.display_settings = null
	panel.free()
	control.free()
	DirAccess.remove_absolute(path)
	DirAccess.remove_absolute(path+".bak")
	DirAccess.remove_absolute(blocked)
	r.surface.size = Vector2i(1920,1080)
	r.app.size = Vector2(1920,1080)
	r.app.set_ui_scale(1.0)
	r.app.return_to_work()

static func preview_grades(preview: Control) -> Array:
	return [preview.samples[0].grade, preview.samples[-1].grade]

static func preview_boxes(preview: Control) -> Array[Rect2]:
	var boxes: Array[Rect2] = []
	for sample: Dictionary in preview.samples:
		var box: Rect2 = preview.Typography.number_envelope(preview.GROUPS[sample.group].token, sample.grade, preview.ui_scale, true)
		box.position += sample.origin
		boxes.append(box)
	return boxes

static func preview_fits(r: SceneTree, preview: Control, context: String) -> void:
	var boxes := preview_boxes(preview)
	var clear := true
	for i: int in range(boxes.size()):
		clear = clear and Rect2(Vector2.ZERO, preview.size).grow(0.01).encloses(boxes[i])
		for j: int in range(i):
			clear = clear and not boxes[i].intersects(boxes[j])
	r.check(clear, "Clue preview: complete separate envelopes " + context)

## Rendered pixels of each sample, in the order of the preview.
static func preview_pixels(r: SceneTree, preview: Control) -> Array[Image]:
	r.app.info_scroll.ensure_control_visible(preview)
	await r.frames()
	await RenderingServer.frame_post_draw
	var image: Image = r.surface.get_texture().get_image()
	var result: Array[Image] = []
	for box: Rect2 in preview_boxes(preview):
		result.append(image.get_region(Rect2i(Vector2i((preview.global_position + box.position).floor()), Vector2i(box.size.ceil()))))
	return result

static func own_pixels(image: Image, color: Color) -> int:
	var count := 0
	for y: int in range(image.get_height()):
		for x: int in range(image.get_width()):
			var pixel := image.get_pixel(x, y)
			count += int(Vector3(pixel.r - color.r, pixel.g - color.g, pixel.b - color.b).length() < 0.02)
	return count

static func changed_pixels(left: Image, right: Image) -> float:
	var count := 0
	for y: int in range(left.get_height()):
		for x: int in range(left.get_width()):
			var a := left.get_pixel(x, y)
			var b := right.get_pixel(x, y)
			count += int(Vector3(a.r - b.r, a.g - b.g, a.b - b.b).length() > 0.15)
	return float(count) / (left.get_width() * left.get_height())

static func clue_preview(r: SceneTree) -> void:
	var app: Control = r.app
	var preview: Control = app.clue_font_preview
	var board: Control = app.board
	app.show_information("settings")
	await r.frames()
	var states: Array = preview.samples.map(func(sample: Dictionary) -> Array: return [sample.group, sample.state])
	r.check(states == [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2],[0,0],[0,1],[0,2],[1,0],[1,1],[1,2]]
		and preview.GROUPS[0].token.length() == 1 and preview.GROUPS[1].token.length() == 2
		and not preview.Typography.needs_contour(preview.GROUPS[0].color) and preview.Typography.needs_contour(preview.GROUPS[1].color),
		"Clue preview: open, satisfied and crossed for a dark and a light number on both lines")
	r.check(preview_grades(preview) == [12, 22], "Clue preview: catalog entry keeps the example sizes")
	preview_fits(r, preview, "catalog")
	var drawn := await preview_pixels(r, preview)
	for at: int in range(0, drawn.size(), 3):
		var color: Color = preview.GROUPS[preview.samples[at].group].color
		r.check(own_pixels(drawn[at], color) > 0 and own_pixels(drawn[at+1], color) == 0 and own_pixels(drawn[at+2], color) == 0,
			"Clue preview: only the open number keeps its full color at sample %d" % at)
		r.check(changed_pixels(drawn[at], drawn[at+1]) > 0.1 and changed_pixels(drawn[at+1], drawn[at+2]) > 0.1,
			"Clue preview: rendered fading and cross differ at sample %d" % at)
	var marking: bool = app.mark_completed_clues
	app.set_clue_completion(false)
	await r.frames()
	var unmarked := await preview_pixels(r, preview)
	r.check(range(drawn.size()).all(func(at: int) -> bool: return unmarked[at].get_data() == drawn[at].get_data()), "Clue preview: states stay visible with marking switched off")
	app.set_clue_completion(marking)
	var height: float = preview.size.y
	app.return_to_work()
	app.select_puzzle(0)
	await r.frames()
	var cells: Array = app.session.player.cells.duplicate()
	var history: int = app.session.player.history.size()
	var wanted: float = board.requested_cell
	for cell: float in [20.0, 24.0]:
		board.requested_cell = cell
		board._layout()
		var before: Dictionary = board.capture_view()
		app.show_information("settings")
		await r.frames()
		r.check(preview_grades(preview) == [12, board.clue_font_size()] and board.clue_font_size() < 22 and preview.size.y == height,
			"Clue preview: reopened with the actual grade of cell %s" % cell)
		preview_fits(r, preview, "cell %s" % cell)
		for face: int in [1, 0]:
			app.set_clue_typeface(face)
			await r.frames()
			r.check(preview_grades(preview)[1] == board.clue_font_size(), "Clue preview: font change measures the board grade again")
		var prior: Array = preview_boxes(preview)
		app.set_clue_contour(2)
		r.check(preview_boxes(preview) != prior and preview_grades(preview)[1] == board.clue_font_size(), "Clue preview: contour applies at once")
		app.set_clue_contour(0)
		var typography: Array = [board.type_size, board.type_minimum, board.slot_pitch]
		app.set_ui_scale(1.25)
		await r.frames()
		var scaled: int = preview_grades(preview)[1]
		r.check(preview_grades(preview)[0] == 15 and typography == [board.type_size, board.type_minimum, board.slot_pitch], "Clue preview: UI scale applies without fitting the hidden board")
		preview_fits(r, preview, "UI 125 cell %s" % cell)
		app.return_to_work()
		await r.frames()
		r.check(not is_equal_approx(board.view.cell_size, cell) or board.clue_font_size() == scaled, "Clue preview: scaled grade matches the board after return")
		app.set_ui_scale(1.0)
		await r.frames()
		r.check(board.capture_view() == before and app.session.player.cells == cells and app.session.player.history.size() == history,
			"Clue preview: return leaves view and progress unchanged")
	# A larger line than the reserved one falls back instead of moving the page.
	board.requested_cell = 40.0
	board._layout()
	app.show_information("settings")
	await r.frames()
	r.check(board.clue_font_size() > 22 and preview_grades(preview) == [12, 22] and preview.size.y == height, "Clue preview: oversized board grade uses the example size")
	app.return_to_work()
	board.requested_cell = wanted
	board._layout()
	app.show_album()
	app.show_information("settings")
	await r.frames()
	r.check(app.session != null and preview_grades(preview) == [12, 22], "Clue preview: later catalog entry ignores the previous puzzle")
	app.return_to_work()
