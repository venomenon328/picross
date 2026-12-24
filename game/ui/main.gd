extends Control
const Registry = preload("res://model/content_registry.gd")
const CatalogView = preload("res://ui/catalog.gd")
const Definition = preload("res://model/definition.gd")
const Session = preload("res://model/session.gd")
const Board = preload("res://ui/board.gd")
const ChalkboardBoard = preload("res://ui/chalkboard_board.gd")
const FullViewBoard = preload("res://ui/full_view_board.gd")
const Miniature = preload("res://ui/miniature.gd")
const Reveal = preload("res://ui/reveal.gd")
const Completion = preload("res://ui/completion.gd")
const PerformanceStars = preload("res://ui/performance_stars.gd")
const SaveStore = preload("res://model/save_store.gd")
const WebStorage = preload("res://model/web_storage.gd")
const RecentPuzzle = preload("res://model/recent_puzzle.gd")
var application_focused := true
var recent: RecentPuzzle
var pending_edits: Dictionary = {}
var web_lifecycle_callback: JavaScriptObject
var web_leaving: bool = false
const AttemptTimeEvents = preload("res://ui/attempt_time_events.gd")
const TimeBlock = AttemptTimeEvents.Block
const TimeAction = AttemptTimeEvents.AttemptTime.Action
var time_events := AttemptTimeEvents.new()
# Page facts for the attempt clock that no visible control records.
var window_minimized := false
var _observed_minimized := false
var web_hidden := false
var time_closing := false
# Book save coordination for an isolated v6 profile (P1 "Book save
# coordination"). One live writer per active profile, none for v5.
const TimeSaving = preload("res://model/time_saving.gd")
const TimeStatus = TimeSaving.Status
var time_clock: AttemptTimeEvents.AttemptTime.Clock = AttemptTimeEvents.AttemptTime.Clock.new()
var time_writer: TimeSaving
# Writers of a replaced profile that still own an outstanding publication.
# BS-O3 (ZEIT-HÄRTUNG-B): each entry holds the writer, its profile and root,
# its session and Recent, and whether its confirmed edit still moves the marker.
var time_retiring: Array[Dictionary] = []
# TRANSITION while a navigation flushes, before the page shows its target.
var time_handover := false
# A navigation refused while its own publication waits for its confirmation
# (on the web the IDBFS callback) keeps that TRANSITION until the next sheet
# input or a failure, so the repeated navigation finds no change.
var time_hold := false
# Writer state of the last navigation boundary, -1 when none was reached, and
# whether that boundary published the time itself.
var time_boundary := -1
var time_boundary_wrote := false
# Sheet history mark taken when the hold began; any edit since releases it.
var time_hold_mark: Array = []
const BookButton = preload("res://ui/book_button.gd")
const BookChoice = preload("res://ui/book_choice.gd")
const BookControls = preload("res://ui/book_controls.gd")
const BookSurface = preload("res://ui/book_surface.gd")
const BODY_FONT = preload("res://art/book/PlexSans.ttf")
const TITLE_FONT = preload("res://art/book/Fraunces.ttf")
const WORK_TITLE_FONT = preload("res://art/drawing/BaksoDaging-Regular.ttf")
const UiText = preload("res://ui/ui_text.gd")
const HelpPanel = preload("res://ui/help_panel.gd")
const ClueTypography = preload("res://ui/clue_typography.gd")
const LanguagePreference = preload("res://model/language_preference.gd")
var language: LanguagePreference
const BookMotion = preload("res://model/book_motion.gd")
var book_motion: BookMotion
var motion_choice: BookChoice
var motion_feedback: Label
var motion_retry: BookButton
const LanguageChoice = preload("res://ui/language_choice.gd")
var language_choice: LanguageChoice
var language_sources: Dictionary[String, PackedByteArray] = {}
var language_text: Dictionary
const LocalText = preload("res://ui/local_text.gd")
var help_text := HelpPanel.HelpText.new()
var help_sources: Dictionary[String, PackedByteArray] = {}
var category_sources: Dictionary[String, PackedByteArray] = {}
var catalog_sources: Dictionary[String, PackedByteArray] = {}
const PlayText = preload("res://ui/play_text.gd")
var play_text := PlayText.new()
var info_sources: Dictionary[String, PackedByteArray] = {}
var _motif_texts: Dictionary[String, String] = {}
var name_sources: Dictionary[String, PackedByteArray] = {}
var play_sources: Dictionary[String, PackedByteArray] = {}
var revision_notice: AcceptDialog
var repair_state := ""
var catalog_text := CatalogView.CatalogText.new()
const ClueFontPreference = preload("res://model/clue_font_preference.gd")
const ClueFontPreview = preload("res://ui/clue_font_preview.gd")
var clue_font_preference: ClueFontPreference = ClueFontPreference.new()
var clue_font_preview: ClueFontPreview
var clue_font_feedback: Label
var clue_font_retry: Button
const SettingsText = preload("res://ui/settings_text.gd")
var settings_text := SettingsText.new()
var settings_sources: Dictionary[String, PackedByteArray] = {}
var clue_font_choice: BookChoice
var clue_contour_choice: BookChoice
const CONTOURS := ["contour.legacy","contour.fine","contour.bold"]
const SettingsGroup = preload("res://ui/settings_group.gd")
const SettingsField = preload("res://ui/settings_field.gd")
const DisplaySettings = preload("res://ui/display_settings.gd")
var display_settings: DisplaySettings
var display_controller: Node
const TOOL_IDS: Array[String] = ["fill","erase","undo","redo","minus","plus"]
var tools_scroll: ScrollContainer
var tools_column: GridContainer
var surface: BookSurface
var information: Control
var information_section: String = "settings"
var settings_panel: VBoxContainer
var display_group: VBoxContainer
var settings_title: Label
var settings_fields: Array[SettingsField] = []
var help_panel: HelpPanel
var info_scroll: ScrollContainer
var information_origin: String = "album"
var view_choice: OptionButton
var ui_scale_choice: OptionButton
var actions: Dictionary = {}
var laying_out: bool = false
var sessions: Array[Session] = []
const AccountProfile = preload("res://model/account_profile.gd")
var account_profile: AccountProfile
var waiting_profile: AccountProfile
var store: SaveStore
var slot_status: Array[String] = []
var slot_errors: Array[String] = []
var revision_reset_ids: Array[String] = []
var save_error: String = ""
var save_timer: Timer
var status_label: Label
var reset_dialog: ConfirmationDialog
var repair_dialog: ConfirmationDialog
var work_repair_button: Button
var session: Session
var board: Board
var mini: Miniature
var reveal_view: Completion
var album: CatalogView
var catalog_error: String = ""
var session_indices: Dictionary = {}
var reset_id: String = ""
var reset_origin: String = "album"
var repair_id: String = ""
var work: Control
var ending: Control
var completion_reset: BookButton
var completion_switch: Button
const ReplayBar = preload("res://ui/replay_bar.gd")
var replay_bar: ReplayBar
var title: Label
var album_button: Button
var undo_button: Button
var redo_button: Button
var coordinate: Label
var check_note: Label
var help_request := 0
var completion_ratings: Control
var attempt_rating_label: Label
var best_rating_label: Label
var attempt_stars: PerformanceStars
var best_stars: PerformanceStars
var completion_title: Label
var layout_warning: Label
var stress_label: Label
var palette_row: Control
var sidebar: Control
var page: Control
var minimum_message: Label
var animation_toggle: CheckBox
var clue_completion_toggle: CheckBox
var mark_completed_clues: bool = true
var ui_scale: float = 1.0
var choices: Array[Button]:
	get: return album.choices
var album_previews: Array[Miniature]:
	get: return album.previews
var album_reveals: Array[Reveal]:
	get: return album.reveals
var album_slot_status: Array[Label]:
	get: return album.notes

static func bounded_start(usable: Rect2i, decorations: Vector2i) -> Vector2i:
	return Vector2i(1920, 1080).min((usable.size - decorations).max(Vector2i.ONE))

static func bounded_position(usable: Rect2i, client: Vector2i, decorations: Vector2i, client_offset: Vector2i) -> Vector2i:
	# Window.position is the client origin. Center the entire decorated window.
	return usable.position + (usable.size - client - decorations) / 2 + client_offset

func create_store() -> SaveStore:
	return SaveStore.new(SaveStore.test_root_override if not SaveStore.test_root_override.is_empty() else "user://p1/saves")

func puzzle_definitions() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for id: String in Definition.catalog_ids():
		result.append(Definition.load_fixture(id))
	return result

func validate_definition(data: Dictionary) -> String:
	return Definition.validate(data)

# PE and PW keep the original British source and its review bindings under en.
func _select_language(id: String) -> void:
	_apply_language("en" if id == "en-GB" else id)

func _apply_language(locale: String) -> void:
	_motif_texts = LocalText.motif_texts(locale, info_sources)
	catalog_text.replace(locale, LocalText.source("catalog", locale, catalog_sources),
		LocalText.source("categories", locale, category_sources), LocalText.source("names", locale, name_sources))
	play_text.replace(locale, LocalText.source("play", locale, play_sources))
	help_text.replace(locale, LocalText.source("help", locale, help_sources))
	language_text = LanguageChoice.resolve(locale, LocalText.source("language", locale, language_sources))
	settings_text.replace(locale, LocalText.source("settings", locale, settings_sources))
	if OS.has_feature("web"):
		var storage: JavaScriptObject = JavaScriptBridge.get_interface("window").picrossStorage
		storage.setLabels(settings_text.resolve("web.pending"), settings_text.resolve("web.saved"),
			catalog_text.resolve("save.retry"), settings_text.resolve("clues.failed"),
			settings_text.resolve("clues.browser"), language_text["language.error"],
			play_text.resolve("save.failed"), play_text.resolve("save.browser"),
			play_text.resolve("recent.browser"), play_text.resolve("save.exit"), language.active,
			settings_text.resolve("motion.failed"), settings_text.resolve("motion.browser"))
	if help_panel != null: help_panel.refresh_text()
	if album != null: album.refresh_text()
	if language_choice != null:
		language_choice.messages = language_text
		BookButton.dismiss_all(get_tree())
		BookChoice.dismiss_all(get_tree())
		language_choice.sync()
		_refresh_play_text()
		_refresh_settings_text()
		_layout_settings(info_scroll.size.x)

func _ready() -> void:
	get_tree().node_added.connect(_scrollbar_added)
	if OS.has_feature("web"):
		if not JavaScriptBridge.eval("window.picrossStorage.attach(FS, GodotFS, IDBFS)"):
			return
		web_lifecycle_callback = JavaScriptBridge.create_callback(_web_lifecycle)
		JavaScriptBridge.get_interface("window").picrossLifecycle = web_lifecycle_callback
	if language == null: language = LanguagePreference.new()
	book_motion = BookMotion.new()
	_select_language(language.active)
	language.language_changed.connect(_select_language)
	clue_font_preference.load_selection()
	ClueTypography.active_face = clue_font_preference.selection
	ClueTypography.active_contour = clue_font_preference.contour
	var work_font: FontFile = WORK_TITLE_FONT
	work_font.allow_system_fallback = false
	# Bakso lacks only the middle dot in real Latin work titles; all other
	# title glyphs are verified on its own RID. The offline Plex dot covers it.
	# Neither Bakso nor Fraunces has Cyrillic: the bundled display fallbacks
	# keep Ukrainian titles handwritten, also on the web without system fonts.
	work_font.fallbacks = UiText.display_fallbacks()
	var heading_font: FontFile = TITLE_FONT
	heading_font.fallbacks = UiText.display_fallbacks()
	get_tree().auto_accept_quit = false
	store = create_store()
	if not DisplaySettings.supported(self) and not OS.has_feature("web") and DisplayServer.get_name() != "headless" and not OS.get_cmdline_user_args().has("--p1-capture"):
		var usable: Rect2i = DisplayServer.screen_get_usable_rect()
		var decorations: Vector2i = (DisplayServer.window_get_size_with_decorations() - DisplayServer.window_get_size()).max(Vector2i(16, 48))
		var client_offset: Vector2i = DisplayServer.window_get_position() - DisplayServer.window_get_position_with_decorations()
		get_window().size = bounded_start(usable, decorations)
		get_window().position = bounded_position(usable, get_window().size, decorations, client_offset)
	_load_profile_slots()
	_build()
	if board is FullViewBoard:
		board.zoom_allowed = work_input_available
		# Focus, modal windows and release barriers can change without a
		# board edit or pointer motion, even while the book suspends input.
		get_tree().process_frame.connect(_update_zoom)
	# Events below update the clock at once. The frame hook catches a clock the
	# model replaced and states that change without an event (minimizing).
	get_tree().process_frame.connect(sync_attempt_time)
	if DisplaySettings.supported(self):
		display_controller = DisplaySettings.Controller.new()
		add_child(display_controller)
		display_settings = DisplaySettings.new()
		display_group.add_child(display_settings)
		display_group.move_child(display_settings,0)
		display_settings.configure(self,display_controller)
		display_controller.start(DisplaySettings.Backend.new(get_window()),DisplaySettings.Preference.new())
	save_timer = Timer.new()
	save_timer.one_shot = true
	save_timer.wait_time = 0.35
	save_timer.timeout.connect(_save_current)
	add_child(save_timer)
	resized.connect(_check_minimum)
	_check_minimum()
	if session != null:
		board.restore_view(session.view_state)
		session.view_state = board.capture_view()
	show_album()
	if not revision_reset_ids.is_empty(): call_deferred("_show_revision_notice")
	if OS.get_cmdline_user_args().has("--p1-smoke"):
		call_deferred("_smoke")

func _load_profile_slots() -> void:
	sessions.clear()
	session_indices.clear()
	slot_status.clear()
	slot_errors.clear()
	revision_reset_ids.clear()
	pending_edits.clear()
	waiting_profile = null
	# Opening a progress space can enqueue real IDBFS writes. A pending
	# inventory has no slot diagnosis yet, including for absent slots.
	if account_profile != null and not account_profile._space.is_empty() and not account_profile.flush_confirmed():
		session = null
		recent = account_profile._recent
		catalog_error = "profile"
		if account_profile._blocked.is_empty(): waiting_profile = account_profile
		return
	var definitions: Array[Dictionary] = puzzle_definitions()
	catalog_error = Registry.load_error
	for data: Dictionary in definitions:
		var error: String = validate_definition(data)
		if not error.is_empty():
			catalog_error = "Rätseldaten ungültig: " + error
			sessions.clear()
			slot_status.clear()
			slot_errors.clear()
			session_indices.clear()
			break
		var item: Session = Session.new(data)
		var result: Dictionary = account_profile.load_slot(data) if account_profile else store.load_slot(data)
		if result.get("revision_reset",false): revision_reset_ids.append(str(data.id))
		if account_profile != null and not account_profile._space.is_empty():
			var bound := account_profile.bound_session(data,result,time_clock) if account_profile._timed else account_profile.new_session(data,result,time_clock)
			if bound == null: result.status = "error"
			else:
				item = bound
				# A fresh v6 sheet gets its clock once. Loaded clocks come with the slot.
				if account_profile._timed and result.status == "fresh" and bound.timing == null:
					bound.bind_time(account_profile.time_profile(), AttemptTimeEvents.AttemptTime.Origin.FRESH, time_clock)
		elif result.status in ["loaded", "recovered", "backup_invalid"]:
			SaveStore.apply(result.data, item)
		session_indices[str(data.id)] = sessions.size()
		sessions.append(item)
		slot_status.append(str(result.status))
		slot_errors.append("")
	session = sessions[0] if not sessions.is_empty() else null
	recent = RecentPuzzle.new(RecentPuzzle.PATH if SaveStore.test_root_override.is_empty() else store.root.path_join("recent-metadata/recent-puzzle.json"))
	if account_profile: recent = account_profile._recent
	recent.load_record()

func rebind_profile(profile: AccountProfile, profile_changed: bool = true) -> void:
	var prior_id := str(session.definition.id) if session != null and not profile_changed else ""
	# Old sessions keep their PROFILE pause; the new ones get only page reasons.
	time_events.leave(TimeBlock.PROFILE)
	_cancel_interaction()
	_time_retire_writer()
	save_timer.stop()
	reset_dialog.hide()
	repair_dialog.hide()
	_cancel_reset()
	repair_id = ""
	save_error = ""
	account_profile = profile
	if profile_changed: album.end_visit()
	board.help_locked = false
	_clear_check_feedback()
	store = profile._store if profile else create_store()
	_load_profile_slots()
	_refresh_play_text()
	if session != null: _bind_session(int(session_indices.get(prior_id,0)))
	else: board.session = null
	if not information.visible: present_album()
	sync_attempt_time()

func _write_profile_slot(item: Session, view: Dictionary) -> String:
	if not account_profile: return store.write_slot(item,view)
	var writer := _time_bind(item) if item == session else null
	if writer != null:
		# The same writer serves edits, views, undo and completion. A rejected
		# write is retried only on such an explicit request, never per frame.
		var result := writer.retry() if writer.status() == TimeStatus.FAILED else writer.save()
		if result in [TimeStatus.CONFIRMED, TimeStatus.IDLE, TimeStatus.PENDING]: return ""
		if result == TimeStatus.FAILED and account_profile.local_failed(): return ""
		return _profile_error()
	if account_profile.save(item,view) > 0: return ""
	return _profile_error()

func _profile_error() -> String:
	var detail := account_profile.last_error()
	return detail if not detail.is_empty() else "Kontostand konnte nicht gespeichert werden."

func _show_revision_notice() -> void:
	revision_notice = AcceptDialog.new()
	revision_notice.dialog_autowrap = true
	revision_notice.confirmed.connect(revision_notice.queue_free)
	revision_notice.canceled.connect(revision_notice.queue_free)
	add_child(revision_notice)
	_refresh_dialogs()
	_popup_dialog(revision_notice)

func _dialog_text(dialog: AcceptDialog, heading: String, body: String, action: String) -> void:
	dialog.title = heading
	dialog.dialog_text = body
	dialog.get_ok_button().text = action
	dialog.get_ok_button().accessibility_name = action
	if dialog is ConfirmationDialog:
		var cancel := settings_text.resolve("display.cancel")
		dialog.get_cancel_button().text = cancel
		dialog.get_cancel_button().accessibility_name = cancel
	if dialog.visible:
		dialog.size.y = 0
		dialog.move_to_center()

func _earned(id: String) -> bool:
	if not session_indices.has(id): return false
	var index: int = session_indices[id]
	var item := sessions[index]
	return (item.definition.id == id and slot_status[index] != "error"
		and (item.completed or item.best_stars > 0))

func earned_info(id: String) -> String:
	return _motif_texts.get(id, "") if _earned(id) else ""

func _dialog_name(id: String) -> String:
	var item := sessions[session_indices[id]]
	if _earned(id):
		return catalog_text.earned_name(id, item.album_title())
	return play_text.sheet(item)

func _restart_keeps_best() -> bool:
	return account_profile != null and not account_profile._space.is_empty()

func _refresh_dialogs() -> void:
	if is_instance_valid(revision_notice):
		_dialog_text(revision_notice, play_text.resolve("revision.title"),
			play_text.resolve("revision.body"), play_text.resolve("revision.ok"))
	if session_indices.has(reset_id):
		var action := "restart" if _restart_keeps_best() else "reset"
		_dialog_text(reset_dialog, play_text.resolve(action+".title"),
			play_text.resolve(action+".body", {"name":_dialog_name(reset_id)}),
			catalog_text.resolve("action."+action))
	if session_indices.has(repair_id):
		var action := "renew" if repair_state == "backup_invalid" else "adopt"
		_dialog_text(repair_dialog, play_text.resolve(action+".title"),
			play_text.resolve(action+".body", {"name":_dialog_name(repair_id)}),
			catalog_text.resolve("action."+action))

## The one catalog variant of this scene. Subclasses choose theirs here.
func create_catalog() -> CatalogView:
	return CatalogView.new()

func _build() -> void:
	theme = Theme.new()
	theme.default_font = UiText.font()
	theme.default_font_size = 14
	theme.set_font("title_font", "Window", BODY_FONT)
	theme.set_stylebox("normal", "Label", UiText.label_style())
	theme.set_constant("line_spacing", "Label", 3)
	theme.set_color("font_color", "Label", Board.INK)
	for type_name: String in ["Button", "CheckBox"]:
		for color_name: String in ["font_color", "font_focus_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color"]:
			theme.set_color(color_name, type_name, BookButton.INK)
	for state: String in ["normal", "hover", "pressed", "disabled"]:
		var style: StyleBoxFlat = StyleBoxFlat.new()
		style.bg_color = Color("e3e7d6") if state == "normal" else Color("d1d9be")
		style.content_margin_left = 10
		style.content_margin_right = 10
		style.content_margin_top = 5
		style.content_margin_bottom = 5
		style.corner_radius_top_left = 0
		style.corner_radius_bottom_right = 0
		theme.set_stylebox(state, "Button", style)
		theme.set_color("font_color" if state == "normal" else "font_" + state + "_color", "Button", Board.INK)
	var dialog_paper: StyleBoxFlat = StyleBoxFlat.new()
	dialog_paper.bg_color = Color("fffaf0")
	dialog_paper.set_content_margin_all(16)
	theme.set_stylebox("panel","AcceptDialog",dialog_paper)
	var tooltip_paper: StyleBoxFlat = dialog_paper.duplicate()
	tooltip_paper.set_content_margin_all(4)
	theme.set_stylebox("panel","TooltipPanel",tooltip_paper)
	theme.set_color("font_color","TooltipLabel",Board.INK)
	BookControls.styles(theme,"Button","dialog-button",1.0)
	BookControls.checks(theme,1.0)
	BookControls.scrollbars(theme,1.0)
	surface = BookSurface.new()
	surface.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(surface)
	page = Control.new()
	page.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(page)
	title = label("Sammlung", 28)
	var heading: FontVariation = FontVariation.new()
	heading.base_font = TITLE_FONT
	heading.variation_opentype = {"wght": 600.0}
	title.add_theme_font_override("font", heading)
	page.add_child(title)
	status_label = label("", 14)
	status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(status_label)
	stress_label = label(play_text.resolve("layout.stress"), 14)
	page.add_child(stress_label)
	album = create_catalog()
	album.labels = catalog_text
	page.add_child(album)
	album.opened.connect(select_by_id)
	album.reset_requested.connect(_ask_reset_id)
	album.repair_requested.connect(_ask_repair_id)
	album.information_requested.connect(show_information.bind("settings"))
	album.quit_requested.connect(leave_app)
	album.problems_requested.connect(_show_problems)
	album.problem_chosen.connect(_visit_problem)
	album.visit_return_requested.connect(_leave_problem)
	reset_dialog = ConfirmationDialog.new()
	reset_dialog.dialog_autowrap = true
	reset_dialog.confirmed.connect(func() -> void:
		if not reset_id.is_empty():
			_reset_selected()
			_cancel_reset())
	reset_dialog.canceled.connect(_cancel_reset)
	add_child(reset_dialog)
	repair_dialog = ConfirmationDialog.new()
	repair_dialog.dialog_autowrap = true
	repair_dialog.confirmed.connect(_repair_selected)
	repair_dialog.canceled.connect(func() -> void: repair_id = "")
	add_child(repair_dialog)
	_build_work()
	_build_information()
	ending = Control.new()
	ending.mouse_filter = Control.MOUSE_FILTER_IGNORE
	page.add_child(ending)
	reveal_view = Completion.new()
	ending.add_child(reveal_view)
	reveal_view.progressed.connect(_completion_progress)
	reveal_view.finished.connect(_completion_finished)
	completion_title = label("", 50)
	var caption_font := FontVariation.new()
	var dancing: FontFile = preload("res://art/drawing/dancing-script/DancingScript.ttf")
	dancing.allow_system_fallback = false
	caption_font.base_font = dancing
	caption_font.variation_opentype = {"wght":600.0}
	caption_font.fallbacks = UiText.display_fallbacks()
	completion_title.add_theme_font_override("font",caption_font)
	completion_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	completion_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ending.add_child(completion_title)
	completion_ratings = Control.new()
	completion_ratings.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ending.add_child(completion_ratings)
	attempt_rating_label = label("", 17)
	best_rating_label = label("", 15)
	for role: Label in [attempt_rating_label, best_rating_label]:
		role.mouse_filter = Control.MOUSE_FILTER_IGNORE
		role.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		completion_ratings.add_child(role)
	attempt_stars = PerformanceStars.new()
	best_stars = PerformanceStars.new()
	completion_ratings.add_child(attempt_stars)
	completion_ratings.add_child(best_stars)
	completion_reset = _icon_button("reset", func() -> void: _ask_reset_id(str(session.definition.id), "ending"), ending)
	completion_switch = preload("res://ui/completion_switch.gd").new()
	ending.add_child(completion_switch)
	completion_switch.toggled.connect(_select_completion)
	replay_bar = ReplayBar.new()
	ending.add_child(replay_bar)
	replay_bar.setup(self)

	minimum_message = label(_minimum_text(), 20)
	minimum_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	minimum_message.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	minimum_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	minimum_message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(minimum_message)
	# Recovery must remain above either page, including a failed N1 return flush.
	page.move_child(status_label,page.get_child_count()-1)
	page.move_child(work_repair_button,page.get_child_count()-1)
	_refresh_play_text()
	_update_palette()
	resized.connect(_layout_book)
	_layout_book()

func _check_minimum() -> void:
	var small: bool = size.x < 1280 or size.y < 720
	minimum_message.visible = small
	page.visible = not small
	surface.work_visible = work.visible and not small
	surface.queue_redraw()
	if small:
		_cancel_interaction(true)

func set_clue_completion(enabled: bool) -> void:
	mark_completed_clues = enabled
	clue_completion_toggle.set_pressed_no_signal(enabled)
	board.mark_completed_clues = enabled
	board.queue_redraw()

func set_ui_scale(value: float) -> void:
	_cancel_interaction(true)
	ui_scale = value
	theme.default_font_size = roundi(14 * value)
	BookControls.styles(theme,"Button","dialog-button",value)
	BookControls.checks(theme,value)
	BookControls.scrollbars(theme,value)
	BookControls.scroll_steps(self,value)
	theme.set_stylebox("normal", "Label", UiText.label_style(value))
	theme.set_constant("line_spacing", "Label", roundi(3 * value))
	_scale_labels(self)
	help_panel.set_ui_scale(value)
	if display_settings != null: display_settings.layout_card()
	board.ui_scale = value
	_refresh_clue_preview()
	ui_scale_choice.select(1 if ui_scale == 1.25 else 0)
	_layout_book()
	board.queue_redraw()

func _scrollbar_added(node: Node) -> void:
	# Covers internal native bars in later cards, filter windows and popups.
	if node is ScrollBar and is_ancestor_of(node):
		node.custom_step = roundi(32*ui_scale)

func _scale_labels(node: Node) -> void:
	if node is Label:
		if not node.has_meta("base_font"):
			node.set_meta("base_font", node.get_theme_font_size("font_size") if node.has_theme_font_size_override("font_size") else 14)
		node.add_theme_font_size_override("font_size", roundi(float(node.get_meta("base_font")) * ui_scale))
	for child: Node in node.get_children():
		_scale_labels(child)

func set_tool(tool: String) -> void:
	board.eraser = tool == "erase"
	board.hand = false
	_update_actions()
	if save_timer != null:
		_save_current()

func select_color(id: int) -> void:
	if actions.has("color-%d" % id):
		_time_action(TimeAction.COLOR)
		board.active_color = id
		set_tool("fill")

func work_input_available() -> bool:
	if not application_focused or session == null or session.completed or board == null:
		return false
	if not work.is_visible_in_tree() or not board.is_visible_in_tree() or board.session != session or help_pending():
		return false
	var focus := get_viewport().gui_get_focus_owner()
	var modal := get_viewport().get_last_exclusive_window()
	if focus is LineEdit or focus is TextEdit or (modal != null and modal != get_window()):
		return false
	for choice: OptionButton in get_tree().get_nodes_in_group("book-choices"):
		if choice.get_popup().visible:
			return false
	return true

func _shortcut_input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if not work_input_available() or board.input_route_owned():
		return
	var modifiers: int = event.get_modifiers_mask()
	var action := ""
	match modifiers:
		0:
			if event.keycode >= KEY_1 and event.keycode <= KEY_8:
				action = "color-%d" % (event.keycode - KEY_1 + 1)
			elif event.keycode == KEY_F: action = "fill"
			elif event.keycode == KEY_R: action = "erase"
		KEY_MASK_CTRL:
			if event.keycode == KEY_Z: action = "undo"
			elif event.keycode == KEY_Y: action = "redo"
		KEY_MASK_CTRL | KEY_MASK_SHIFT:
			if event.keycode == KEY_Z: action = "redo"
	var button: Button = actions.get(action)
	if button != null and not button.disabled:
		button.pressed.emit()
		get_viewport().set_input_as_handled()

func _update_palette() -> void:
	for key: String in actions.keys():
		if key.begins_with("color-"):
			actions.erase(key)
	for child: Node in palette_row.get_children():
		palette_row.remove_child(child)
		child.queue_free()
	for entry: Dictionary in session.definition.palette if session != null else []:
		var item: BookButton = _icon_button("color-%d" % int(entry.id), select_color.bind(int(entry.id)), palette_row)
		item.swatch = Color(entry.color)
		_colour_text(item, int(entry.id))
	_update_actions()
	_layout_book()

func _colour_text(item: BookButton, number: int) -> void:
	_navigation_text(item, play_text.colour(item.swatch, number))

func _refresh_play_text() -> void:
	_refresh_completion_title()
	stress_label.text = play_text.resolve("layout.stress")
	board.clue_title = play_text.resolve("clue.title")
	if session != null and _puzzle_view_active(): title.text = play_text.sheet(session)
	coordinate.text = play_text.coordinates(board.hover)
	if check_note.visible: check_note.text = play_text.result(board.error_cells.size())
	if board is FullViewBoard:
		board.space_warning = play_text.resolve("layout.board")
		board.queue_redraw()
	if actions.has("nav-album"):
		_navigation_text(actions["nav-information"], catalog_text.resolve("nav.info"))
	_navigation_text(actions["nav-work"], settings_text.resolve("nav.catalog" if information_origin == "album" else "nav.puzzle"))
	for id: String in TOOL_IDS:
		_navigation_text(actions[id], play_text.resolve("tool."+id))
	for id: String in actions:
		if id.begins_with("color-"): _colour_text(actions[id], int(id.trim_prefix("color-")))
	attempt_rating_label.text = play_text.resolve("rating.attempt")
	best_rating_label.text = play_text.resolve("rating.best")
	_navigation_text(completion_reset, catalog_text.resolve("action.restart" if _restart_keeps_best() else "action.reset"))
	_update_completion_switch()
	_refresh_dialogs()
	_update_actions()

func select_by_id(id: String) -> void:
	if session_indices.has(id): select_puzzle(int(session_indices[id]))

## The one access check before a session is activated or gets a new attempt.
## It serves map, catalog, resume and repeat alike. Free play opens everything.
func puzzle_accessible(_id: String) -> bool:
	return true

func _activate_session(index: int) -> bool:
	if index < 0 or index >= sessions.size(): return false
	if not puzzle_accessible(str(sessions[index].definition.id)): return false
	if slot_status[index] == "error" or help_pending(): return false
	_cancel_interaction()
	if not _flush_current(): return false
	if session != null and _puzzle_view_active(): session.view_state = board.capture_view()
	_bind_session(index)
	return true

func _bind_session(index: int) -> void:
	replay_bar.discard()
	# Presentation can restore a previously validated binding without a second
	# flush. The caller owns the fallible transition before entering this method.
	reveal_view.clear()
	session = sessions[index]
	board.session = session
	# Restoring slot-bound clue positions still needs the current work geometry.
	_layout_book(true)
	board.hover = Vector2i(-1, -1)
	_clear_check_feedback()
	board.restore_view(session.view_state)
	# A restored default view is not an edit merely because this slot was selected.
	session.view_state = board.capture_view()
	_update_palette()
	_update_status()

func select_puzzle(index: int) -> void:
	if _activate_session(index): open_puzzle()

## KATALOG-DIAGNOSE: the notice actions only read. They wait for nothing and
## stay without effect while another surface owns the input.
func catalog_input_available() -> bool:
	return album.visible and not help_pending() and not find_children("*", "AcceptDialog", true, false).any(
		func(dialog: AcceptDialog) -> bool: return dialog.visible)

func _show_problems() -> void:
	if not catalog_input_available(): return
	album.sync_slots(slot_status, slot_errors)
	album.choose_problem()

func _visit_problem(id: String) -> void:
	if not catalog_input_available(): return
	album.sync_slots(slot_status, slot_errors)
	album.visit_problem(id)

func _leave_problem() -> void:
	if catalog_input_available(): album.leave_visit()

func show_album() -> void:
	_cancel_interaction()
	if not _flush_current(): return
	present_album()

func present_album() -> void:
	replay_bar.discard()
	# Redisplay is deliberately separate from the fallible navigation boundary.
	board.clear_clue_hover()
	information.hide()
	album.show()
	work.hide()
	ending.hide()
	album_button.hide()
	stress_label.hide()
	title.text = "Rätselkatalog"
	# Hidden completion views must release their textures as well as old cards.
	reveal_view.clear()
	album.present(sessions, slot_status, slot_errors, catalog_error, str(session.definition.id) if session != null else "")
	_scale_labels(album)
	_update_status()
	_layout_book()

func open_puzzle() -> void:
	if session == null or slot_status[sessions.find(session)] == "error": return
	reveal_view.select_grid(false)
	information.hide()
	album.hide()
	album.suspend()
	album_button.show()
	work.modulate.a = 1
	board.set_completion_fade(false)
	surface.work_alpha = 1
	work.visible = not session.completed
	ending.visible = session.completed
	stress_label.visible = session.definition.get("stress", false)
	title.text = play_text.sheet(session)
	_refresh_completion_title()
	_layout_book()
	refresh()

func refresh() -> void:
	if mini == null or undo_button == null or session == null:
		return
	_update_actions()
	mini.cells = session.visible_cells()
	mini.width = session.player.width
	mini.height = session.player.height
	mini.palette = session.definition.palette
	mini.style_identity = str(session.definition.id) + "/miniature"
	mini.view_rect = board.view.normalized_view()
	mini.queue_redraw()
	board.queue_redraw()
	undo_button.disabled = help_pending() or session.completed or session.gesture.active or session.player.cursor == 0
	redo_button.disabled = help_pending() or session.completed or session.gesture.active or session.player.cursor == session.player.history.size()
	if session.completed and (work.visible or ending.visible) and not reveal_view.active:
		work.hide()
		ending.show()
		_layout_completion()
		reveal_view.finish()
		surface.work_visible = false
		surface.queue_redraw()
	elif not session.completed:
		reveal_view.clear()

func _refresh_completion_title() -> void:
	var name_text := ""
	if session != null and session.completed:
		var id := str(session.definition.id)
		if session_indices.has(id) and slot_status[session_indices[id]] != "error":
			name_text = catalog_text.earned_name(id, session.album_title())
	completion_title.text = name_text
	completion_title.accessibility_name = name_text

func _layout_completion() -> void:
	if reveal_view == null or session == null: return
	if replay_bar.snapshot != null and not replay_bar.snapshot.matches_context(session, account_profile):
		replay_bar.discard()
	_refresh_completion_title()
	var paper: Rect2 = surface.material_rect()
	var u := ui_scale
	var left := paper.position.x + 100*u
	var width := paper.size.x - 200*u
	var top := paper.position.y + maxf(paper.size.y*0.039+57*u, 94*u)
	if status_label.visible:
		top = maxf(top, paper.position.y+85+78*u+(56*u if _save_action_visible() else 0.0))
	_place(ending, Rect2(Vector2.ZERO, size))
	_place(reveal_view, Rect2(Vector2.ZERO, size))
	# Include ink above/below native line metrics and cursive side bearings
	# before Label shapes and wraps the name into its actual available width.
	var typeface := completion_title.get_theme_font("font")
	var fs := completion_title.get_theme_font_size("font_size")
	var name_ink := UiText.ink(typeface,completion_title.text,fs)
	var padding := StyleBoxEmpty.new()
	padding.content_margin_top = ceilf(maxf(0,-name_ink.position.y-typeface.get_ascent(fs)))+1
	padding.content_margin_bottom = ceilf(maxf(0,name_ink.end.y-typeface.get_descent(fs)))+1
	padding.content_margin_left = ceilf(maxf(0,-name_ink.position.x))+u
	padding.content_margin_right = ceilf(maxf(0,name_ink.end.x-typeface.get_string_size(completion_title.text,HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x))+u
	completion_title.add_theme_stylebox_override("normal",padding)
	completion_title.size = Vector2(width, 0)
	var caption_height := completion_title.get_minimum_size().y
	var bottom := paper.end.y - 68*u
	_place(completion_reset, Rect2(Vector2(paper.get_center().x-22*u,bottom-44*u),Vector2.ONE*44*u))
	_place(completion_title, Rect2(Vector2(left,bottom-56*u-caption_height),Vector2(width,caption_height)))
	var switch_top := _layout_completion_ratings(paper.get_center().x) - 56*u
	# A wrapped name can otherwise leave less than two pixels per cell.
	# Keep the entire lower caption area for the grid and transport while playing.
	if replay_bar.playing:
		completion_ratings.hide()
		switch_top = bottom - 100*u
	if not reveal_view.active: completion_title.visible = not replay_bar.playing
	_place(completion_switch, Rect2(Vector2(paper.get_center().x-112*u,switch_top),Vector2(224,44)*u))
	completion_switch.ui_scale = u
	var bounds := Rect2(Vector2(left,top),Vector2(width,maxf(1,switch_top-16*u-top)))
	var matrix: Array = []
	if session.completed:
		for y: int in range(session.player.height):
			matrix.append(session.player.cells.slice(y*session.player.width,(y+1)*session.player.width))
	reveal_view.configure(session.reveal(),matrix,session.definition.palette,bounds,str(session.definition.id),int(session.definition.revision))
	replay_bar.arrange(paper.get_center().x, switch_top, width, u)
	_update_completion_switch()

func _layout_completion_ratings(center_x: float) -> float:
	var title_top: float = completion_title.position.y
	completion_ratings.visible = session.completed and session.completion_help_count >= 0
	if not completion_ratings.visible: return title_top
	var u := ui_scale
	attempt_stars.earned = AccountProfile.Protocol.stars_for(session.completion_help_count)
	best_stars.earned = session.best_stars
	attempt_rating_label.accessibility_name = play_text.resolve("rating.value",
		{"role":attempt_rating_label.text, "count":attempt_stars.earned})
	best_rating_label.accessibility_name = play_text.resolve("rating.value",
		{"role":best_rating_label.text, "count":best_stars.earned})
	var attempt_size := PerformanceStars.row_size(25*u)
	var best_size := PerformanceStars.row_size(18*u)
	var attempt_height := maxf(attempt_rating_label.get_minimum_size().y, attempt_size.y)
	var best_height := maxf(best_rating_label.get_minimum_size().y, best_size.y)
	var label_width := maxf(attempt_rating_label.get_minimum_size().x, best_rating_label.get_minimum_size().x)
	var stars_x := label_width + 8*u
	var width := stars_x + attempt_size.x
	var best_y := attempt_height + 2*u
	var height := best_y + best_height
	var top := title_top - height - 4*u
	_place(completion_ratings, Rect2(center_x - width/2, top, width, height))
	_place(attempt_rating_label, Rect2(0, 0, label_width, attempt_height))
	_place(best_rating_label, Rect2(0, best_y, label_width, best_height))
	_place(attempt_stars, Rect2(Vector2(stars_x, (attempt_height-attempt_size.y)/2), attempt_size))
	_place(best_stars, Rect2(Vector2(stars_x, best_y+(best_height-best_size.y)/2), best_size))
	return top

func _select_completion(grid: bool) -> void:
	if replay_bar.playing: return
	reveal_view.select_grid(grid)
	_update_completion_switch()

func _update_completion_switch() -> void:
	completion_switch.visible = not replay_bar.playing and not reveal_view.active and session != null and session.completed
	completion_switch.disabled = reveal_view.active
	completion_switch.set_pressed_no_signal(reveal_view.grid_selected)
	completion_switch.refresh_text(play_text)

func _completion_progress(work_alpha: float, caption_alpha: float) -> void:
	# Protected clues leave with the active work view before its group fade
	# could render the opaque light silhouette translucent.
	board.set_completion_fade(work_alpha < 1.0)
	work.modulate.a = work_alpha
	if work_alpha <= 0: work.hide()
	surface.work_alpha = work_alpha
	surface.queue_redraw()
	completion_title.visible = caption_alpha > 0 and not replay_bar.playing
	completion_reset.visible = caption_alpha > 0 and not replay_bar.playing
	completion_title.modulate.a = caption_alpha
	completion_ratings.modulate.a = caption_alpha
	completion_reset.modulate.a = caption_alpha
	completion_reset.disabled = reveal_view.active
	_update_completion_switch()

func _completion_finished() -> void:
	work.hide()
	work.modulate.a = 1
	board.set_completion_fade(false)
	surface.work_alpha = 1
	surface.work_visible = false
	surface.queue_redraw()
	board.marks.hide_fills = false

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT: application_focused = false
	if what == NOTIFICATION_APPLICATION_FOCUS_IN: application_focused = true
	if what in [NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_APPLICATION_FOCUS_IN]: sync_attempt_time()
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and board != null:
		board.invalidate_reveal_context()
		_cancel_interaction(true)
		# The clock already stopped; publish the paused state at once.
		_time_service()
	if what == NOTIFICATION_WM_CLOSE_REQUEST and board != null:
		leave_app()

func _clear_check_feedback() -> void:
	board.error_cells.clear()
	check_note.hide()
	check_note.text = ""
	coordinate.text = play_text.coordinates(board.hover)

func _on_commit() -> void:
	_clear_check_feedback()
	pending_edits[str(session.definition.id)] = true
	_present_commit(true)

func _present_commit(save_edit: bool) -> void:
	# Capture before saving: a new error card may change the board layout.
	var animate: bool = session.completed and work.visible and not reveal_view.active
	var origin: Rect2
	var commands: Array = []
	if animate:
		BookButton.dismiss_all(get_tree())
		board.clear_reveal_feedback()
		board.clear_effects()
		board.preview.clear()
		board.marks.sync()
		origin = Rect2(board.position+board.view.origin,Vector2(session.player.width,session.player.height)*board.view.cell_size)
		for i: int in range(session.player.cells.size()):
			if session.player.cells[i] <= 0: continue
			var command: Array = board.marks.paint_command(i,session.player.cells[i],23,1.0)
			if not command.is_empty():
				command[1].position -= board.view.origin
				commands.append(command)
	if save_edit: _save_current()
	if animate:
		ending.show()
		_layout_completion()
		board.marks.hide_fills = true
		reveal_view.begin(origin,commands,board.marks.ink_material)

func _puzzle_view_active() -> bool:
	# An internal session on the catalog is not an opened puzzle. Information
	# inherits its origin even though opening it hides both catalog and work.
	return work.visible or ending.visible or (information.visible and information_origin != "album")

func _schedule_view_save() -> void:
	if save_timer != null and session != null and _puzzle_view_active():
		WebStorage.view_changed()
		save_timer.start()

func _undo() -> void:
	if help_pending() or session.completed: return
	board.clear_effects()
	var old: int = session.player.cursor
	session.undo()
	if session.player.cursor != old:
		_clear_check_feedback()
		pending_edits[str(session.definition.id)] = true
		_save_current()
	refresh()

func _redo() -> void:
	if help_pending() or session.completed: return
	board.clear_effects()
	var old: int = session.player.cursor
	session.redo()
	if session.player.cursor != old:
		_on_commit()
	refresh()

func _save_current() -> bool:
	if store == null or board == null or session == null:
		return true
	if save_timer != null:
		save_timer.stop()
	session.view_state = board.capture_view()
	save_error = "Backup vor weiterem Speichern bewusst übernehmen." if slot_status[sessions.find(session)] == "recovered" else _write_profile_slot(session, session.view_state)
	if slot_status[sessions.find(session)] == "recovered": WebStorage.finished(str(session.definition.id), save_error)
	slot_errors[sessions.find(session)] = save_error
	if save_error.is_empty():
		slot_status[sessions.find(session)] = "loaded"
		var id: String = str(session.definition.id)
		if pending_edits.has(id) and _time_marker_ready():
			pending_edits.erase(id)
			recent.edited(session)
	else:
		var disk_state: String = str(store.load_slot(session.definition).status)
		if disk_state in ["recovered", "backup_invalid"]:
			slot_status[sessions.find(session)] = disk_state
	_update_status()
	return save_error.is_empty()

## Secure the active sheet before a navigation. With leaving, a bound v6
## clock first stops (TRANSITION) and must reach CONFIRMED or an untouched
## IDLE; a refusal lets it count again once the sheet is usable. Only a
## navigation (hold) keeps the stop past its own PENDING publication; a page
## lifecycle flush never does, since no input follows the tab's return.
func _flush_current(leaving: bool = true, hold: bool = true) -> bool:
	if help_pending(): return false
	var handover := leaving and _time_eligible(session)
	var held := time_hold
	time_boundary = -1
	time_boundary_wrote = false
	if handover:
		time_hold = false
		time_handover = true
		_apply_time_events()
	var ok := true
	if (save_timer != null and not save_timer.is_stopped()) or (board != null and session != null and ((_puzzle_view_active() and board.capture_view() != session.view_state) or not slot_errors[sessions.find(session)].is_empty())):
		ok = _save_current()
	if ok and handover: ok = _time_settled()
	if handover:
		if ok: _end_time_handover.call_deferred()
		# Releasing the stop here would let the clock run on, so every repeated
		# attempt would publish again and wait again. Nothing is queued: the
		# player repeats the navigation, which then finds no change.
		elif hold and time_boundary == TimeStatus.PENDING and (time_boundary_wrote or held):
			time_hold = true
			time_hold_mark = [session.player.history.size(), session.player.cursor]
		else: _end_time_handover()
	return ok

func _update_status() -> void:
	if status_label == null or session == null:
		return
	# Slot changes and new saves reach the help buttons at once.
	_update_help_actions()
	var previous_visibility: bool = status_label.visible
	var previous_repair: bool = work_repair_button.visible if work_repair_button != null else false
	var state: String = slot_status[sessions.find(session)]
	var error: String = slot_errors[sessions.find(session)]
	if help_pending() and (not error.is_empty() or _confirmation_failed()):
		status_label.text = play_text.resolve("save.help")
	elif state in ["recovered","backup_invalid"]:
		status_label.text = play_text.resolve("save.adopt" if state == "recovered" else "save.renew")
	elif not error.is_empty() or _confirmation_failed():
		status_label.text = play_text.resolve("save.failed")
	else:
		status_label.text = catalog_text.resolve("save.locked") if state == "error" else ""
	status_label.visible = not status_label.text.is_empty() and not album.visible
	if album.visible and not error.is_empty(): album.show_error(str(session.definition.id), error)
	status_label.add_theme_color_override("font_color", Color("682e24"))
	if work_repair_button != null:
		work_repair_button.visible = state in ["recovered", "backup_invalid"] and not album.visible
		work_repair_button.text = catalog_text.resolve("action.renew" if state == "backup_invalid" else "action.adopt")
		work_repair_button.accessibility_name = work_repair_button.text
	if work != null and (work.visible or ending.visible) and (previous_visibility != status_label.visible or previous_repair != work_repair_button.visible):
		_layout_book()

func _confirmation_failed() -> bool:
	return account_profile != null and account_profile.local_failed()

func _save_action_visible() -> bool:
	return work_repair_button != null and work_repair_button.visible

func _ask_reset() -> void:
	if session != null: _ask_reset_id(str(session.definition.id))

func _cancel_reset() -> void:
	reset_id = ""
	reset_origin = "album"

func _ask_reset_id(id: String, origin: String = "album") -> void:
	if help_pending() or not session_indices.has(id) or not puzzle_accessible(id): return
	_cancel_interaction()
	reset_id = id
	reset_origin = origin
	_refresh_dialogs()
	_popup_dialog(reset_dialog)

func _reset_selected() -> void:
	# The dialog owns the stable ID; a filter/page/selection change cannot retarget it.
	var id: String = reset_id if not reset_id.is_empty() else (str(session.definition.id) if session != null else "")
	if not session_indices.has(id) or not puzzle_accessible(id): return
	var index: int = int(session_indices[id])
	var target: Session = sessions[index]
	if target != session and not _flush_current(): return
	# A v6 switch needs the current attempt confirmed first (P1).
	if target == session and _time_eligible(session) and not _flush_current(): return
	if target == session and save_timer != null: save_timer.stop()
	var error := ""
	if account_profile != null and account_profile._space == AccountProfile.Protocol.PRECAMPAIGN and slot_status[index] == "error":
		if reset_id != id: return
		var fresh := account_profile.restart_error_slot(id)
		if fresh == null: error = _profile_error()
		else: sessions[index] = fresh
	elif account_profile:
		# Another card's attempt change needs the one writer on that sheet.
		if _time_eligible(target): _time_bind(target)
		var version := account_profile.new_attempt(target) if not account_profile._space.is_empty() else account_profile.reset(id)
		if version <= 0: error = _profile_error()
	else: error = store.reset_slot(store.key_for_definition(id))
	if not error.is_empty():
		slot_errors[index] = error
		if target == session: save_error = error
		_update_status()
		if album.visible: album.present(sessions, slot_status, slot_errors, catalog_error, id)
		return
	if account_profile == null or account_profile._space.is_empty(): sessions[index] = Session.new(target.definition)
	pending_edits.erase(id)
	recent.clear_matching(id)
	slot_status[index] = "fresh"
	slot_errors[index] = ""
	# ZEIT-HÄRTUNG-B: a v6 card repair may keep the progress (time fallback or
	# Backup). Its fixed time fallback names itself in the slot message.
	if account_profile != null and account_profile._timed and sessions[index]._has_work():
		slot_status[index] = "loaded"
	if account_profile != null and account_profile._timed:
		slot_errors[index] = account_profile.time_notice(id)
		# A Backup file the repair could not remove still needs its own action.
		if account_profile.load_slot(target.definition, time_clock).status == "backup_invalid": slot_status[index] = "backup_invalid"
	if target == session:
		board.hover = Vector2i(-1, -1)
		_clear_check_feedback()
		session = sessions[index]
		_refresh_completion_title()
		board.session = session
		board.restore_view(session.view_state)
		session.view_state = board.capture_view()
		save_error = ""
	var reopen := reset_origin == "ending"
	_cancel_reset()
	if reopen:
		select_puzzle(index)
	else:
		show_album()
		# The active sheet's flush above clears its slot message after a good save.
		if account_profile != null and account_profile._timed and not account_profile.time_notice(id).is_empty():
			album.show_error(id, account_profile.time_notice(id))

func _ask_repair() -> void:
	if session != null: _ask_repair_id(str(session.definition.id))

func _ask_repair_id(id: String) -> void:
	if help_pending() or not session_indices.has(id): return
	var state := slot_status[int(session_indices[id])]
	if state not in ["recovered", "backup_invalid"]: return
	_cancel_interaction()
	repair_id = id
	repair_state = state
	_refresh_dialogs()
	_popup_dialog(repair_dialog)

func _popup_dialog(dialog: AcceptDialog) -> void:
	# Long valid motif names and recovery messages wrap inside the supported
	# client. Native buttons, modal input and the bound target ID stay intact.
	dialog.size = Vector2i(mini(roundi(640 * ui_scale), roundi(size.x - 80 * ui_scale)), 0)
	dialog.popup_centered()

func _repair_selected() -> void:
	var id := repair_id
	repair_id = ""
	if not session_indices.has(id): return
	var index: int = int(session_indices[id])
	if slot_status[index] != repair_state: return
	var target: Session = sessions[index]
	if target != session and not _flush_current(): return
	var renew: bool = slot_status[index] == "backup_invalid"
	var error := ""
	if account_profile:
		var bound := target if not account_profile._space.is_empty() else null
		var ok := account_profile.discard_invalid_backup(target.definition) if renew else account_profile.repair_from_backup(target.definition,bound,bound != null and pending_edits.has(id)) > 0
		if not ok: error = _profile_error()
	else:
		error = store.discard_invalid_backup(target.definition) if renew else store.repair_from_backup(target.definition)
	# Renewal previously used _save_current() because only the active slot had
	# a repair action. A card can target another slot: rotate that valid primary
	# into a new backup without switching the board or writing the active slot.
	if error.is_empty() and renew and target != session:
		error = _write_profile_slot(target, target.view_state)
		var disk_state: String = str(store.load_slot(target.definition).status)
		slot_status[index] = disk_state
	if error.is_empty():
		slot_status[index] = "loaded"
		slot_errors[index] = ""
		if target == session:
			save_error = ""
			if renew or account_profile == null or account_profile._space.is_empty() or pending_edits.has(id): _save_current()
			else: _bind_session(index)
	else:
		slot_errors[index] = error
		if target == session: save_error = error
	show_album()

func guest_flush_pending() -> bool:
	return account_profile != null and account_profile._guest and account_profile._blocked.is_empty() and not account_profile.flush_confirmed()

func leave_app() -> void:
	if web_leaving: return
	if not OS.has_feature("web"):
		language.retry()
		if book_motion.failed:
			_retry_motion()
			if book_motion.failed:
				# A window close can come from any page, with the settings row offscreen.
				var notice := AcceptDialog.new()
				notice.title = settings_text.resolve("motion.title")
				notice.dialog_text = motion_feedback.text
				notice.ok_button_text = motion_retry.text
				notice.confirmed.connect(_retry_motion)
				notice.visibility_changed.connect(func() -> void:
					if not notice.visible: notice.queue_free())
				add_child(notice)
				notice.popup_centered()
				set_time_closing(false)
				return
		if not language.pending.is_empty():
			set_time_closing(false)
			return
	set_time_closing(true)
	_cancel_interaction()
	if _flush_current():
		if recent != null: recent.retry()
		if OS.has_feature("web"):
			web_leaving = true
			get_tree().paused = true
			WebStorage.changed()
			var storage: JavaScriptObject = JavaScriptBridge.get_interface("window").picrossStorage
			storage.preferenceRetry()
			storage.clueFontRetry()
			_retry_motion()
			var guest: AccountProfile
			if guest_flush_pending():
				guest = account_profile
				storage.watchGuestExit(true)
			var deadline: int = Time.get_ticks_msec() + 15000
			var status := "waiting"
			while status == "waiting":
				# SyncJournal polls process_frame even while gameplay is paused.
				# Only the same profile can attest to its own matching tickets.
				var confirmation := ""
				if guest != null:
					if guest != account_profile or not guest._blocked.is_empty() or guest.local_failed():
						confirmation = "failed"
					else:
						confirmation = "confirmed" if guest.flush_confirmed() else "pending"
				status = storage.exitStatus(Time.get_ticks_msec() >= deadline, confirmation)
				if status == "waiting": await get_tree().create_timer(0.05).timeout
			if guest != null: storage.watchGuestExit(false)
			if status != "ready":
				get_tree().paused = false
				web_leaving = false
				set_time_closing(false)
				return
		get_tree().quit()
	else:
		set_time_closing(false)

func _web_lifecycle(_arguments: Array) -> void:
	# The shell reports hiding but not the return; the frame hook clears it.
	web_hidden = _document_hidden()
	sync_attempt_time()
	if web_leaving: return
	board.invalidate_reveal_context()
	_cancel_interaction(true)
	# Not a navigation: the stop ends at once, HIDDEN alone pauses the clock.
	_flush_current(true, false)
	if recent != null: recent.retry()
	language.retry()
	_retry_motion()
	if not clue_font_preference.error.is_empty():
		_save_clue_typeface()
	JavaScriptBridge.eval("window.picrossStorage.clueFontRetry()", true)

func recent_id() -> String:
	if recent == null or not catalog_error.is_empty(): return ""
	var items: Dictionary = {}
	var statuses: Dictionary = {}
	for id: String in session_indices:
		var index: int = int(session_indices[id])
		items[id] = sessions[index]
		statuses[id] = slot_status[index]
	var id: String = recent.resolve(items,statuses)
	return id if puzzle_accessible(id) else ""

func resume_recent() -> void:
	var id: String = recent_id()
	if not id.is_empty(): select_by_id(id)

static func label(text: String, font_size: int) -> Label:
	var item: Label = Label.new()
	item.text = text
	item.set_meta("base_font", font_size)
	item.add_theme_font_size_override("font_size", font_size)
	if font_size >= 26:
		var heading: FontVariation = FontVariation.new()
		heading.base_font = TITLE_FONT
		heading.variation_opentype = {"wght":600.0}
		item.add_theme_font_override("font",heading)
		# FONT02 preserves heading layout too. Normal-text padding/line spacing
		# must not change a wrapped completion caption and its reserved image area.
		item.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
		item.add_theme_constant_override("line_spacing",3)
	return item

static func button(text: String, action: Callable) -> Button:
	var item: Button = Button.new()
	item.text = text
	item.focus_mode = Control.FOCUS_NONE
	item.pressed.connect(action)
	return item

func _smoke() -> void:
	if board is ChalkboardBoard:
		var digest: HashingContext = HashingContext.new()
		digest.start(HashingContext.HASH_SHA256)
		digest.update(board.clue_font().data)
		if digest.finish().hex_encode() != FullViewBoard.Typography.SHA256:
			push_error("ZS2 selected embedded font bytes differ")
			get_tree().quit(10)
			return
		if not OS.has_feature("editor") and (ResourceLoader.exists("res://study/main.tscn") or ResourceLoader.exists("res://study/fonts/BaksoDaging-Regular.ttf")):
			push_error("ZS2 regular export contains the isolated study")
			get_tree().quit(11)
			return
		print("ZS2_REGULAR_RESOURCES_OK DelightCoffee=", FullViewBoard.Typography.SHA256)
	if BODY_FONT.get_font_name() != "IBM Plex Sans" or TITLE_FONT.get_font_name() != "Fraunces" or surface.ART.get_width() != 2560:
		push_error("Z2 bundled offline resource mismatch")
		get_tree().quit(8)
		return
	if not album.visible or work.visible or ending.visible:
		get_tree().quit(12)
		return
	print("KAT2_CATALOG_START_OK")
	print("Z2_OFFLINE_RESOURCES body=",BODY_FONT.get_font_name()," title=",TITLE_FONT.get_font_name()," A_dimensions=",surface.ART.get_size())
	if DisplayServer.get_name() == "headless":
		get_window().size = Vector2i(1920, 1080)
	else:
		var outer: Rect2i = Rect2i(DisplayServer.window_get_position_with_decorations(), DisplayServer.window_get_size_with_decorations())
		var usable: Rect2i = DisplayServer.screen_get_usable_rect()
		print("P1_WINDOW_INFO client=", get_window().size, " outer=", outer, " usable=", usable, " screen=", DisplayServer.screen_get_size())
		if not usable.encloses(outer):
			push_error("Decorated start window exceeds usable monitor area")
			get_tree().quit(7)
			return
	# This path also runs in the real catalog export. Input/history/navigation
	# belong to the isolated native and browser fixtures, never a catalog replay.
	print("P1_START_OK: regular catalog initialized; no puzzle replay")
	get_tree().quit(0)

func _icon_button(id: String, action: Callable, parent: Control) -> BookButton:
	var item: BookButton = BookButton.new()
	item.action_id = id
	item.name = id
	if not id.begins_with("color-"):
		item.image = load("res://art/book/" + id + ".svg")
	item.pressed.connect(action)
	parent.add_child(item)
	actions[id] = item
	return item

func create_board() -> Board:
	return FullViewBoard.new()

func _build_work() -> void:
	work = Control.new()
	work.mouse_filter = Control.MOUSE_FILTER_IGNORE
	page.add_child(work)
	board = create_board()
	board.book_layout = true
	board.session = session
	board.edited.connect(refresh)
	board.committed.connect(_on_commit)
	board.pick_allowed = work_input_available
	board.color_picked.connect(select_color)
	board.time_action.connect(_time_action)
	board.view_changed.connect(_schedule_view_save)
	board.viewport_layout_requested.connect(_layout_book)
	board.pointed.connect(func(cell: Vector2i) -> void: coordinate.text = play_text.coordinates(cell))
	work.add_child(board)
	sidebar = Control.new()
	sidebar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	work.add_child(sidebar)
	mini = Miniature.new()
	mini.interactive = false
	mini.draw_frame = false
	sidebar.add_child(mini)
	coordinate = label(play_text.coordinates(Vector2i(-1,-1)),13)
	coordinate.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sidebar.add_child(coordinate)
	check_note = label("",15)
	check_note.mouse_filter = Control.MOUSE_FILTER_IGNORE
	check_note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	check_note.hide()
	work.add_child(check_note)
	# Both book and plain navigation hide work only after a successful flush.
	work.hidden.connect(_clear_check_feedback)
	layout_warning = label("",12)
	work.add_child(layout_warning)
	palette_row = Control.new()
	palette_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	sidebar.add_child(palette_row)
	tools_scroll = ScrollContainer.new()
	tools_scroll.name = "tools-scroll"
	tools_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	tools_scroll.mouse_filter = Control.MOUSE_FILTER_STOP
	tools_scroll.mouse_force_pass_scroll_events = false
	work.add_child(tools_scroll)
	tools_column = GridContainer.new()
	tools_column.columns = 2
	tools_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tools_scroll.add_child(tools_column)
	for id: String in ["fill","erase"]:
		_icon_button(id,set_tool.bind(id),tools_column)
	undo_button = _icon_button("undo",_undo,tools_column)
	redo_button = _icon_button("redo",_redo,tools_column)
	_icon_button("minus",func() -> void: board.zoom(-1,board.view.viewport.get_center()),tools_column)
	_icon_button("plus",func() -> void: board.zoom(1,board.view.viewport.get_center()),tools_column)
	_icon_button("help-check", _request_help.bind("check"), tools_column).visible = has_campaign_help()
	_icon_button("help-reveal", _request_help.bind("reveal"), tools_column).visible = has_campaign_help()
	_icon_button("help",show_information.bind("help"),work)
	_icon_button("menu",show_information.bind("settings"),work)
	_icon_button("nav-information",show_information.bind("settings"),work)
	album_button = _icon_button("nav-album",show_album,page)
	# Kept on the visible page even when a failed flush blocks access to N1.
	work_repair_button = button(catalog_text.resolve("action.adopt"),_ask_repair)
	page.add_child(work_repair_button)
	work_repair_button.hide()

func has_campaign_help() -> bool:
	return account_profile != null and account_profile._space == AccountProfile.Protocol.PRECAMPAIGN

func help_pending() -> bool:
	return board != null and board.help_locked

## Shared part of the help decision. Reads memory only, so the page can compare
## it on every frame. Empty means neither help is blocked by the sheet's state.
func _help_state() -> String:
	if not has_campaign_help(): return "help.inactive"
	# A queued writer job is a pending save too: no help overtakes it.
	if help_pending() or not account_profile.flush_confirmed() or (time_writer != null
			and _time_eligible(session) and not time_writer.allows_action(session)): return "help.pending"
	# While a profile is rebound, the page may already hold a sheet the board lacks.
	if board.session != session or not account_profile._current_session(session) or session.completed: return "help.inactive"
	if board.input_route_owned(): return "help.stroke"
	var index := sessions.find(session)
	return "" if index >= 0 and slot_status[index] in ["fresh","loaded"] else "help.save"

## The one decision for display and click: the reason blocking this help, or
## empty. Without side effects: no save, no poll, no cancelled gesture.
func _help_reason(kind: String) -> String:
	var state := _help_state()
	if state in ["help.pending","help.inactive"]: return state
	if session.remaining_help(kind) == 0: return "help.empty"
	if not state.is_empty(): return state
	if kind == "check": return "help.blank" if session.player.cells.count(-1) == session.player.cells.size() else ""
	return "" if board.layout_valid and session.has_reveal_candidate() else "help.none"

## Page changes, dialogs, open menus and lost focus block only the click.
func _help_allowed(kind: String) -> bool:
	return work_input_available() and _help_reason(kind).is_empty()

func _request_help(kind: String) -> void:
	if not _help_allowed(kind): return
	var owner := session
	var attempt := session.attempt_id
	var profile := account_profile
	if not _flush_current(false): return
	# A save that still waits, or any change of the sheet, ends this click.
	# Nothing is queued: the player clicks again after the release.
	if session != owner or session.attempt_id != attempt or account_profile != profile or not _help_allowed(kind): return
	var index := session.random_reveal_index() if kind == "reveal" else -1
	var errors: Array[int] = []
	if kind == "check": errors = session.checked_errors()
	board.help_locked = true
	help_request += 1
	var confirmed := _help_confirmed.bind(session, kind, errors, index, board.reveal_context,
		session.attempt_id, help_request)
	var ticket := account_profile.request_help(session, kind, index, confirmed)
	if ticket <= 0:
		board.help_locked = false
		save_error = _profile_error()
		slot_errors[sessions.find(session)] = save_error
		_update_status()
	refresh()

func _help_confirmed(ticket: int, owner: Session, kind: String, errors: Array[int], index: int,
		context: int, attempt: String, request: int) -> void:
	if session != owner or not help_pending(): return
	# The callback may run synchronously. A previous check on this same
	# attempt must never unlock or replace a newer pending result.
	if kind == "check" and (attempt != owner.attempt_id or request != help_request
			or ticket != owner.slot_generation or not account_profile._current_session(owner)): return
	board.help_locked = false
	slot_status[sessions.find(session)] = "loaded"
	save_error = ""
	slot_errors[sessions.find(session)] = ""
	_update_status()
	if kind == "check":
		if work.visible and not owner.completed:
			board.error_cells = errors
			check_note.text = play_text.result(errors.size())
			check_note.show()
	else:
		_clear_check_feedback()
		if application_focused:
			board.show_reveal_feedback(index, context)
	recent.edited(session)
	if session.completed:
		_present_commit(false)
		_help_completed()
	refresh()

func _help_completed() -> void:
	pass

func _build_information() -> void:
	information = Control.new()
	information.mouse_filter = Control.MOUSE_FILTER_STOP
	page.add_child(information)
	_icon_button("nav-work",return_to_work,information)
	var settings_access: Button = _text_button("settings",_information_section.bind("settings"))
	settings_access.name = "settings-access"
	information.add_child(settings_access)
	var help_access: Button = _text_button("help",_information_section.bind("help"))
	help_access.name = "help-access"
	information.add_child(help_access)
	info_scroll = ScrollContainer.new()
	info_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	information.add_child(info_scroll)
	var content: VBoxContainer = VBoxContainer.new()
	content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	info_scroll.add_child(content)
	settings_panel = VBoxContainer.new()
	settings_panel.add_theme_constant_override("separation",16)
	content.add_child(settings_panel)
	settings_title = label("Einstellungen",28)
	settings_title.add_theme_font_override("font",WORK_TITLE_FONT)
	settings_panel.add_child(settings_title)
	info_scroll.get_v_scroll_bar().value_changed.connect(func(_value: float) -> void: BookButton.dismiss_all(get_tree()))
	display_group = _settings_group("", "display-options")
	language_choice = LanguageChoice.new()
	language_choice.name = "language"
	var field := _settings_field("",language_choice)
	var feedback := label("",16)
	feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var retry := BookButton.new()
	retry.action_id = "language-retry"
	language_choice.configure(language, language_text, field.caption, feedback, retry)
	display_group.add_child(field)
	display_group.add_child(feedback)
	display_group.add_child(retry)
	ui_scale_choice = BookChoice.new()
	ui_scale_choice.name = "ui-scale"
	ui_scale_choice.add_item("100 %")
	ui_scale_choice.add_item("125 %")
	ui_scale_choice.item_selected.connect(func(index: int) -> void: set_ui_scale(1.25 if index == 1 else 1.0))
	display_group.add_child(_settings_field("",ui_scale_choice))
	motion_choice = BookChoice.new()
	motion_choice.name = "book-motion"
	motion_choice.add_item("")
	motion_choice.add_item("")
	motion_choice.select(book_motion.selection)
	motion_choice.item_selected.connect(_choose_motion)
	display_group.add_child(_settings_field("", motion_choice))
	motion_feedback = label("", 16)
	motion_feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	display_group.add_child(motion_feedback)
	motion_retry = _text_button("motion-retry", _retry_motion)
	display_group.add_child(motion_retry)
	var puzzle_group: VBoxContainer = _settings_group("", "puzzle-options")
	view_choice = BookChoice.new()
	view_choice.name = "puzzle-view"
	view_choice.add_item("")
	view_choice.add_item("")
	view_choice.item_selected.connect(set_puzzle_view)
	puzzle_group.add_child(_settings_field("",view_choice,settings_text.resolve("view.help")))
	clue_font_choice = BookChoice.new()
	clue_font_choice.name = "clue-font"
	for caption: String in ClueTypography.LABELS:
		clue_font_choice.add_item(caption)
	clue_font_choice.select(clue_font_preference.selection)
	clue_font_choice.item_selected.connect(set_clue_typeface)
	puzzle_group.add_child(_settings_field("", clue_font_choice))
	clue_contour_choice = BookChoice.new()
	clue_contour_choice.name = "clue-contour"
	for key: String in CONTOURS:
		clue_contour_choice.add_item(key)
	clue_contour_choice.select(clue_font_preference.contour)
	clue_contour_choice.item_selected.connect(set_clue_contour)
	puzzle_group.add_child(_settings_field("", clue_contour_choice))
	clue_font_preview = ClueFontPreview.new()
	puzzle_group.add_child(clue_font_preview)
	clue_font_feedback = label("", 16)
	clue_font_feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	puzzle_group.add_child(clue_font_feedback)
	clue_font_retry = _text_button("clue-retry", _save_clue_typeface)
	puzzle_group.add_child(clue_font_retry)
	if OS.has_feature("web"):
		var preference_timer := Timer.new()
		preference_timer.wait_time = 0.2
		preference_timer.autostart = true
		preference_timer.timeout.connect(_update_clue_typeface_feedback)
		preference_timer.timeout.connect(language_choice.update_feedback)
		preference_timer.timeout.connect(_motion_feedback)
		add_child(preference_timer)
	clue_completion_toggle = CheckBox.new()
	clue_completion_toggle.button_pressed = mark_completed_clues
	clue_completion_toggle.add_theme_color_override("font_color",BookButton.INK)
	clue_completion_toggle.toggled.connect(set_clue_completion)
	puzzle_group.add_child(clue_completion_toggle)
	animation_toggle = CheckBox.new()
	animation_toggle.button_pressed = true
	animation_toggle.add_theme_color_override("font_color", BookButton.INK)
	animation_toggle.toggled.connect(func(enabled: bool) -> void: board.set_animations(enabled))
	puzzle_group.add_child(animation_toggle)
	help_panel = HelpPanel.new()
	content.add_child(help_panel)
	help_panel.configure(self)
	information.hide()
	_refresh_settings_text()
	_information_section("settings")

func _choose_motion(index: int) -> void:
	book_motion.choose(index)
	_motion_feedback()

func _retry_motion() -> void:
	book_motion.retry()
	_motion_feedback()

func _motion_feedback() -> void:
	var key := book_motion.message()
	var message := settings_text.resolve(key) if not key.is_empty() else ""
	if motion_feedback.text != message:
		motion_feedback.text = message
		motion_feedback.accessibility_name = message
	motion_feedback.visible = not message.is_empty()
	var failed := key in ["motion.failed", "motion.browser"]
	if not failed and motion_retry.has_focus(): motion_choice.grab_focus()
	motion_retry.visible = failed

func _minimum_text() -> String:
	return settings_text.resolve("minimum", {"width":1280, "height":720})

func _choice_labels(choice: OptionButton, keys: Array) -> void:
	for index: int in range(keys.size()):
		choice.set_item_text(index, settings_text.resolve(keys[index]))
	if choice.selected >= 0: choice.text = choice.get_item_text(choice.selected)

func _refresh_settings_text() -> void:
	if minimum_message != null: minimum_message.text = _minimum_text()
	for id: String in ["display","puzzle"]:
		var group: SettingsGroup = settings_panel.get_node(id+"-options")
		group.heading.text = settings_text.resolve("display.title" if id == "display" else "view.title")
		group.accessibility_name = group.heading.text
		group.queue_redraw()
	motion_choice.get_parent().refresh_text(settings_text.resolve("motion.title"))
	_choice_labels(motion_choice, ["motion.normal", "motion.short"])
	motion_choice.tooltip_text = settings_text.resolve("motion.help")
	motion_choice.accessibility_description = motion_choice.tooltip_text
	motion_retry.text = catalog_text.resolve("retry")
	motion_retry.accessibility_name = motion_retry.text
	_motion_feedback()
	ui_scale_choice.get_parent().refresh_text(settings_text.resolve("scale"))
	view_choice.get_parent().refresh_text(settings_text.resolve("view.title"),
		settings_text.resolve("view.help"), settings_text.resolve("view.explain"))
	_choice_labels(view_choice, ["view.grid","view.full"])
	clue_font_choice.get_parent().refresh_text(settings_text.resolve("font"))
	clue_contour_choice.get_parent().refresh_text(settings_text.resolve("contour.title"))
	_choice_labels(clue_contour_choice, CONTOURS)
	clue_font_preview.accessibility_name = settings_text.resolve("clues.preview")
	clue_completion_toggle.text = settings_text.resolve("clues.mark")
	animation_toggle.text = settings_text.resolve("animate")
	clue_font_retry.text = catalog_text.resolve("retry")
	for button: Button in [clue_completion_toggle,animation_toggle,clue_font_retry]:
		button.accessibility_name = button.text
	_update_clue_typeface_feedback()
	if display_settings != null: display_settings.refresh_text()
	_navigation_text(actions.menu, catalog_text.resolve("nav.settings"))
	_navigation_text(actions.help, catalog_text.resolve("nav.help"))
	_navigation_text(album_button, settings_text.resolve("nav.catalog"))
	for id: String in ["settings","help"]:
		var access: Button = information.get_node(id+"-access")
		if access.image == null: access.text = catalog_text.resolve("nav."+id)

func _navigation_text(button: Button, caption: String) -> void:
	button.tooltip_text = caption
	button.accessibility_name = caption

func _settings_group(caption: String, id: String) -> VBoxContainer:
	var group := SettingsGroup.new()
	group.configure(self,caption,id)
	settings_panel.add_child(group)
	return group.content

func _settings_field(caption: String, choice: OptionButton, explanation: String = "") -> SettingsField:
	var field := SettingsField.new()
	field.configure(self,caption,choice,explanation)
	settings_fields.append(field)
	return field

func _layout_information_scroll(bounds: Rect2) -> void:
	_place(info_scroll, bounds)
	_layout_settings(info_scroll.size.x)

func _layout_settings(width: float) -> void:
	# Centre only in the left paper's safe scroll area; rows remain left aligned.
	settings_panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	settings_panel.custom_minimum_size.x = minf(640*ui_scale,maxf(1,width-20*ui_scale))
	settings_panel.add_theme_constant_override("separation",roundi(20*ui_scale))
	var label_width: float = 0
	for field: SettingsField in settings_fields:
		if not is_instance_valid(field): continue
		label_width = maxf(label_width,UiText.label_width(field.caption,field.caption.text,roundi(16*ui_scale)))
	for field: SettingsField in settings_fields:
		if is_instance_valid(field): field.set_columns(ceilf(label_width),ui_scale)
	for child: Node in settings_panel.get_children():
		if child is SettingsGroup: child.set_scale_value(ui_scale)
	_refresh_clue_preview()

## The settings entry decides whether an active puzzle supplies the second size.
func _refresh_clue_preview() -> void:
	var grade: int = 0
	if information_origin != "album" and session != null and board is FullViewBoard and board.session == session:
		grade = board.current_cell_grade()
	clue_font_preview.configure(ui_scale, grade)

func _text_button(caption: String, action: Callable) -> BookButton:
	var item: BookButton = BookButton.new()
	item.action_id = caption
	item.text = caption
	item.pressed.connect(action)
	return item

func replay_available() -> bool:
	if session == null or not session.completed or board.session != session or not ending.is_visible_in_tree():
		return false
	if account_profile == null or not account_profile.flush_confirmed(): return false
	var modal := get_viewport().get_last_exclusive_window()
	return not (reveal_view.active or work.visible or help_pending() or session.gesture.active
		or board.input_route_owned() or _time_transition() or time_closing
		or reset_dialog.visible or repair_dialog.visible or (is_instance_valid(revision_notice) and revision_notice.visible)
		or (modal != null and modal != get_window()))

func _cancel_interaction(keep_replay: bool = false) -> void:
	if replay_bar != null:
		if keep_replay: replay_bar.pause()
		else: replay_bar.discard()
	BookButton.dismiss_all(get_tree())
	BookChoice.dismiss_all(get_tree())
	if board == null: return
	if reveal_view != null and reveal_view.active: reveal_view.finish()
	board.cancel_gesture()
	board.clear_pointer_hover()
	if mini != null:
		mini.dragging = false

func show_information(section: String = "settings") -> void:
	_cancel_interaction()
	if not _flush_current():
		return
	information_origin = "album" if album.visible else ("ending" if ending.visible else "work")
	work.hide()
	album.hide()
	ending.hide()
	reveal_view.clear()
	information.show()
	album_button.hide()
	_information_section(section)
	title.text = catalog_text.resolve("nav.info")
	_layout_book()

func _information_section(section: String) -> void:
	information_section = section
	settings_panel.visible = section == "settings"
	help_panel.visible = section == "help"
	info_scroll.scroll_vertical = 0
	# One shared settings instance; shortcuts change only the visible section.
	if information.visible:
		var target: Control = ui_scale_choice if section == "settings" else information.get_node("help-access")
		target.focus_mode = Control.FOCUS_ALL
		target.grab_focus()

func return_to_work() -> void:
	_cancel_interaction()
	if not _flush_current():
		return
	if information_origin == "album":
		show_album()
	else:
		open_puzzle()

func set_clue_typeface(index: int) -> void:
	if index < 0 or index >= ClueTypography.LABELS.size():
		return
	clue_font_preference.selection = index
	_apply_clue_appearance()

func set_clue_contour(index: int) -> void:
	if index < 0 or index >= ClueFontPreference.CONTOUR_IDS.size():
		return
	clue_font_preference.contour = index
	_apply_clue_appearance()

func _apply_clue_appearance() -> void:
	if ClueTypography.active_face != clue_font_preference.selection or ClueTypography.active_contour != clue_font_preference.contour:
		_cancel_interaction()
		ClueTypography.active_face = clue_font_preference.selection
		ClueTypography.active_contour = clue_font_preference.contour
		help_panel.remember_reading()
		help_panel.set_ui_scale(ui_scale)
		board.refresh_clue_appearance()
		_refresh_clue_preview()
	_save_clue_typeface()

func _save_clue_typeface() -> void:
	clue_font_preference.save_selection()
	_update_clue_typeface_feedback()

func _update_clue_typeface_feedback() -> void:
	var key: String = clue_font_preference.message()
	var message: String = "" if key.is_empty() else settings_text.resolve(key)
	if clue_font_feedback.text != message:
		clue_font_feedback.text = message
	clue_font_feedback.visible = not message.is_empty()
	clue_font_retry.visible = key in ["clues.failed","clues.browser"]

func set_puzzle_view(index: int) -> void:
	_cancel_interaction()
	board.set_mode("V" if index == 1 else "G")
	view_choice.select(1 if board.mode == "V" else 0)
	refresh()

var shown_help_state := ""

const ZoomLimit = FullViewBoard.ZoomLimit
const ZOOM_REASONS := {
	ZoomLimit.NONE: "",
	ZoomLimit.MINIMUM: "zoom.minimum",
	ZoomLimit.MAXIMUM: "zoom.maximum",
	ZoomLimit.SPACE: "zoom.space",
	ZoomLimit.LOCKED: "zoom.locked",
}

func _zoom_button(item: BookButton, limit: int) -> void:
	var reason := "" if limit == ZoomLimit.NONE else play_text.resolve(ZOOM_REASONS[limit])
	var tip: String = item.accessibility_name if reason.is_empty() else item.accessibility_name + "\n" + reason
	if item.tooltip_text == tip and item.accessibility_description == reason and item.disabled == (limit != ZoomLimit.NONE): return
	item.dismiss_tooltip()
	item.disabled = limit != ZoomLimit.NONE
	item.accessibility_description = reason
	item.tooltip_text = tip

func _update_zoom() -> void:
	if not board is FullViewBoard or not actions.has("plus") or not is_inside_tree(): return
	var locked: bool = board.zoom_locked()
	var upper: int = board.zoom_decision(1).limit
	_zoom_button(actions.plus, ZoomLimit.LOCKED if locked else upper)
	_zoom_button(actions.minus, ZoomLimit.LOCKED if locked else board.zoom_decision(-1).limit)
	var warning := ""
	if not board.layout_valid or board.size.x <= 1 or board.size.y <= 1:
		warning = play_text.resolve("layout.space")
	elif board.glyph_risk or board.view.cell_size < 16:
		warning = play_text.resolve("layout.clues")
	elif upper == ZoomLimit.SPACE:
		warning = play_text.resolve("zoom.space")
	if layout_warning.text != warning:
		layout_warning.text = warning
	layout_warning.visible = not warning.is_empty()

func _update_actions() -> void:
	if board == null:
		return
	_update_zoom()
	_update_help_actions()
	var selected_tool: String = "erase" if board.eraser else "fill"
	for key: String in actions:
		if not is_instance_valid(actions[key]):
			continue
		var item: BookButton = actions[key]
		item.selected = key == selected_tool or key == "color-%d" % board.active_color
		item.ui_scale = ui_scale
		item.queue_redraw()

func _update_help_actions() -> void:
	if board == null: return
	var campaign := has_campaign_help()
	shown_help_state = _help_state()
	for kind: String in ["check","reveal"]:
		if not actions.has("help-"+kind): continue
		var item: BookButton = actions["help-"+kind]
		item.visible = campaign
		if campaign:
			item.remaining = session.remaining_help(kind) if account_profile._owns_session(session) else 0
			var reason := _help_reason(kind)
			item.disabled = not reason.is_empty()
			item.accessibility_description = "" if reason.is_empty() else play_text.resolve(reason)
			item.accessibility_name = play_text.resolve("help."+kind+"_left", {"count":item.remaining})
		item.tooltip_text = play_text.resolve("help."+kind)
		if not campaign: item.accessibility_name = item.tooltip_text
		item.queue_redraw()

func _place(item: Control, box: Rect2) -> void:
	item.position = box.position
	item.size = box.size

func _layout_book(prepare_board: bool = false) -> void:
	if laying_out or board == null or information == null or ui_scale_choice == null:
		return
	if size.x < 1280 or size.y < 720:
		return
	laying_out = true
	if reveal_view != null and reveal_view.active: reveal_view.finish()
	BookButton.dismiss_all(get_tree())
	var u: float = ui_scale
	var material: Rect2 = surface.material_rect()
	var o: Vector2 = material.position
	var w: float = material.size.x
	var h: float = material.size.y
	var compact: bool = w < 1700
	var hit: float = 44*u
	work.position = Vector2.ZERO
	work.size = Vector2(size.x,size.y-28)
	sidebar.position = Vector2.ZERO
	sidebar.size = work.size
	var left: float = 68*u
	var rail: float = w-260*u
	var top: float = maxf(h*0.039+45*u+6*u,82*u)
	var bottom: float = h-68*u
	var rail_top: float = top
	if work.visible and status_label.visible:
		top += 106*u
		if _save_action_visible():
			top += 50*u
	# Album, information and earned artwork need no hidden grid/font fit.
	# Opening work or restoring a selected slot prepares the current geometry.
	var layout_work: bool = work.visible or prepare_board
	if layout_work:
		_place(board,Rect2(o+Vector2(left,top),Vector2(rail-left-24*u,bottom-top-10*u)))
		board._layout()
	var mini_extent: float = (86.0 if compact or (bottom-rail_top)/u < 600 else 132.0)*u
	var nav_x: float = w-(187.5 if compact else 150)
	for i: int in range(3):
		_place(actions[["help","menu","nav-information"][i]],Rect2(o+Vector2(nav_x-(2-i)*58*u-20*u,h/30+12*u),Vector2.ONE*hit))
	# SL-R01/B-01: follow the unchanged navigation at every breakpoint/UI scale.
	# Cropped alpha envelopes and symmetric safe interiors share this content axis.
	var axis: float = actions["menu"].get_rect().get_center().x
	if layout_work and session != null and board is FullViewBoard and board.layout_valid and mini_extent > 86*u:
		var ink: Rect2 = board.composition_envelope()
		ink.position += board.position
		var left_room: float = maxf(0,ink.position.x-(o.x+w*0.03125))
		var preview: Rect2 = surface.frame_rect(Rect2(Vector2(axis-mini_extent/2,o.y+rail_top+26*u),Vector2.ONE*mini_extent),"preview")
		if preview.intersects(ink) and ink.end.x-preview.position.x+0.1 > left_room:
			mini_extent = 86*u
	var mini_position: Vector2 = Vector2(axis-mini_extent/2, o.y+rail_top+26*u)
	_place(mini,Rect2(mini_position,Vector2.ONE*mini_extent))
	_place(coordinate,Rect2(Vector2(axis-95*u,mini_position.y+mini_extent+20*u),Vector2(190,26)*u))
	coordinate.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var palette_count: int = session.definition.palette.size() if session != null else 1
	# Extra colors use a wider two-row group, retaining the existing vertical
	# budget and 44px targets at the smallest supported window/UI scale.
	var palette_columns: int = 4 if palette_count > 4 else 2
	var palette_extent: Vector2 = Vector2.ONE*44*u if palette_count == 1 else Vector2((palette_columns-1)*54+44,98)*u
	var palette_pos: Vector2 = Vector2(axis-palette_extent.x/2,coordinate.position.y+coordinate.size.y+18*u)
	_place(palette_row,Rect2(palette_pos,palette_extent))
	for i: int in range(palette_row.get_child_count()):
		_place(palette_row.get_child(i),Rect2(Vector2(i%palette_columns,i/palette_columns)*54*u,Vector2.ONE*hit))
	# Reserve the result independently of visibility, outside the board and its hit areas.
	var notice_left: float = maxf(left,w*0.12)
	var notice_width: float = rail-notice_left-24*u
	var warning_width: float = 176*u
	var note_width: float = 164*u
	var footer := o+Vector2(notice_left,bottom-6*u)
	_place(layout_warning,Rect2(footer,Vector2(warning_width,24*u)))
	_place(check_note,Rect2(footer+Vector2(warning_width+8*u,0),Vector2(note_width,24*u)))
	var stress_offset := warning_width+note_width+16*u
	_place(stress_label,Rect2(footer+Vector2(stress_offset,0),Vector2(notice_width-stress_offset,24*u)))
	layout_warning.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var tools_top: float = palette_pos.y+palette_extent.y+40*u
	var tools_extent: Vector2 = Vector2(92,188 if has_campaign_help() else 140)*u
	if has_campaign_help() and tools_top+tools_extent.y > o.y+h-14*u:
		var lift := minf(16*u,tools_top-(palette_row.position.y+palette_row.size.y+24*u))
		tools_top -= lift
		var shift := maxf(0,tools_top+tools_extent.y-(o.y+h-14*u))
		mini.position.y -= minf(10*u,shift)
		coordinate.position.y -= minf(20*u,shift)
		palette_row.position.y -= shift
		tools_top -= shift
	# Whole pixels downwards: a fractional top costs the container a rounding error,
	# which shows a scroll bar over tools that fit exactly. The axis stays exact.
	_place(tools_scroll,Rect2(Vector2(axis-tools_extent.x/2,roundf(tools_top)),tools_extent))
	tools_column.add_theme_constant_override("h_separation",roundi(4*u))
	tools_column.add_theme_constant_override("v_separation",roundi(4*u))
	for control: Node in tools_column.get_children():
		var id: String = control.action_id
		actions[id].custom_minimum_size = Vector2.ONE*hit
		actions[id].size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	surface.wells.assign([surface.frame_rect(tools_scroll.get_rect())])
	_place(album_button,Rect2(o+Vector2(w/320,h*7/72),Vector2.ONE*hit))
	# The shared heading changes font with page context, never globally.
	if work.visible or album.visible or ending.visible:
		title.add_theme_font_override("font",WORK_TITLE_FONT)
	else:
		var heading: FontVariation = FontVariation.new()
		heading.base_font = TITLE_FONT
		heading.variation_opentype = {"wght":600.0}
		title.add_theme_font_override("font",heading)
	_place(title,Rect2(o+Vector2(w*0.043,h*0.039),Vector2(w*0.6,45*u)))
	stress_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	album.ui_scale = u
	view_choice.ui_scale = u
	# The narrow UI125 toolbar needs the measured 15/19 text and native arrows.
	# Use more of the existing safe paper width; preserve the vertical budget.
	var catalog_inset: float = 64 if w/u < 1100 else 90
	_place(album,Rect2(o+Vector2(catalog_inset,100)*u,Vector2(w-2*catalog_inset*u,h-155*u)))
	album._layout_cards()
	if ending != null and ending.visible: _layout_completion()
	_place(information,Rect2(Vector2.ZERO,size))
	_place(actions["nav-work"],Rect2(o+Vector2(100,110),Vector2.ONE*hit))
	_place(information.get_node("settings-access"),Rect2(o+Vector2(180,110),Vector2(210*u,hit)))
	_place(information.get_node("help-access"),Rect2(o+Vector2(410*u,110),Vector2(140*u,hit)))
	_layout_information_scroll(Rect2(o+Vector2(180,190),Vector2(w-360,h-300)))
	for item: Control in [ui_scale_choice,clue_completion_toggle]:
		item.custom_minimum_size.y = hit
	for item: Node in information.find_children("*","Button",true,false):
		item.custom_minimum_size.y = hit
		if item is BookButton:
			item.ui_scale = u
			if not item.text.is_empty():
				item.add_theme_font_override("font", UiText.small_font(UiText.small_size(u)))
				item.add_theme_font_size_override("font_size", UiText.small_size(u))
			item.queue_redraw()
	# Local error card stays reachable on a blocked work->information transition.
	_place(status_label,Rect2(o+Vector2(180,h-104 if information.visible else 85),Vector2(w-660 if information.visible else w-550,70*u)))
	var repair_position: Vector2 = o+Vector2(w-430,h-80*u) if information.visible else o+Vector2(180,85+78*u)
	_place(work_repair_button,Rect2(repair_position,Vector2(340*u,hit)))
	surface.card = surface.frame_rect(mini.get_rect(),"preview")
	surface.miniature = mini.get_rect()
	surface.palette = surface.frame_rect(palette_row.get_rect(),"palette")
	# Preserve the complete fit/hint budget. Only unused left paper absorbs the
	# clearance required by the aligned sidebar; no cell, font or slot reduction.
	if layout_work and session != null and board is FullViewBoard and board.layout_valid:
		var occupied: Rect2 = board.composition_envelope()
		occupied.position += board.position
		var coordinate_text := play_text.coordinates(Vector2i(session.player.width-1,session.player.height-1))
		var coordinate_width: float = coordinate.get_theme_font("font").get_string_size(coordinate_text,HORIZONTAL_ALIGNMENT_LEFT,-1,coordinate.get_theme_font_size("font_size")).x+2
		var coordinate_ink: Rect2 = Rect2(Vector2(axis-coordinate_width/2,coordinate.position.y),Vector2(coordinate_width,coordinate.size.y))
		var clearance: float = 0
		for box: Rect2 in [surface.card,surface.palette,surface.wells[0],coordinate_ink]:
			if box.intersects(occupied): clearance = maxf(clearance,occupied.end.x-box.position.x+0.1)
		board.position.x -= clearance
	board.refresh_clue_hover()
	surface.information = information.visible
	surface.work_visible = work.visible and page.visible
	surface.queue_redraw()
	_update_status()
	_update_actions()
	laying_out = false

func _document_hidden() -> bool:
	# The bridge returns a JavaScript boolean as int or bool depending on the
	# engine path; a string compares the same way on every path.
	return OS.has_feature("web") and str(JavaScriptBridge.eval("document.hidden ? 'hidden' : 'visible'", true)) == "hidden"

## A quit attempt pauses the clock; a refused or failed quit releases it again.
func set_time_closing(value: bool) -> void:
	time_closing = value
	sync_attempt_time()

## Fully usable worksheet (Z2). The book adds its transition state.
func _time_playable() -> bool:
	return session != null and not session.completed and board.session == session \
		and work.is_visible_in_tree() and board.is_visible_in_tree()

func _time_transition() -> bool:
	return time_handover

func _time_reasons() -> Dictionary:
	var info := information.visible
	return {TimeBlock.CATALOG: album.visible,
		TimeBlock.PLAYER_HELP: info and information_section == "help",
		TimeBlock.SETTINGS: info and information_section != "help",
		TimeBlock.TRANSITION: _time_transition(),
		TimeBlock.FOCUS: not application_focused,
		TimeBlock.MINIMIZED: window_minimized,
		TimeBlock.HIDDEN: web_hidden,
		TimeBlock.CLOSED: time_closing}

## Map the current page onto the active session's bound clock (P1 "Attempt
## time events"). A no-op for sessions without a clock.
func sync_attempt_time() -> void:
	if album == null or board == null or information == null or work == null:
		return
	if not OS.has_feature("web") and DisplayServer.get_name() != "headless":
		# Follow changes of the window mode; the platform sends no event for it.
		# The headless server reports no real window and stays unpaused.
		var minimized := get_window().mode == Window.MODE_MINIMIZED
		if minimized != _observed_minimized:
			_observed_minimized = minimized
			window_minimized = minimized
	if web_hidden and OS.has_feature("web"): web_hidden = _document_hidden()
	_apply_time_events()
	_time_service()

func _apply_time_events() -> void:
	if album == null or board == null or information == null or work == null:
		return
	time_events.apply(session, _time_playable(), _time_reasons())

func _time_action(action: int) -> void:
	# A player action on the sheet ends a held navigation stop.
	_release_time_hold()
	sync_attempt_time()
	time_events.activity(session, action)

## A v6 session that may own the profile's writer: a fresh or loaded slot with
## a bound clock. Recovery, errors, foreign sessions and v5 get none.
func _time_eligible(item: Session) -> bool:
	if account_profile == null or not account_profile._timed or item == null or item.timing == null:
		return false
	var index := sessions.find(item)
	return index >= 0 and slot_status[index] in ["fresh", "loaded"] and account_profile._owns_session(item)

## The profile's one writer, bound to item. The previous binding is given up
## only once its own publication is confirmed (detach() refuses otherwise).
func _time_bind(item: Session) -> TimeSaving:
	if not _time_eligible(item):
		return null
	if time_writer != null and time_writer._session == item and time_writer._bound():
		return time_writer
	if time_writer != null:
		if not time_writer.detach():
			return null
		time_writer = null
	var writer := TimeSaving.new()
	if not writer.bind(account_profile, item):
		return null
	time_writer = writer
	return writer

## Poll on every frame and page event, also without input. Without due work
## this stays in memory: no file, archive or catalog work per frame.
func _time_service() -> void:
	# A replaced profile's writer keeps serving its outstanding ticket.
	_time_service_retiring()
	if time_hold and (time_writer == null or time_writer._session != session or session.gesture.active
			or time_hold_mark != [session.player.history.size(), session.player.cursor]
			or time_writer.status() in [TimeStatus.FAILED, TimeStatus.BLOCKED, TimeStatus.STALE]):
		_release_time_hold()
		return
	var writer := _time_bind(session)
	if writer == null:
		if time_writer != null:
			# Another card's attempt change or an old binding still waits.
			if _time_eligible(time_writer._session): time_writer.poll()
			elif time_writer.detach(): time_writer = null
		return
	var paused := not session.timing.running()
	if writer.due(paused): _time_capture_view()
	_time_feedback(writer.flush() if paused else writer.poll())

## The final view goes into the publication; a deferred view save it covers
## is dropped. Previews never reach the slot: the writer waits for gestures.
func _time_capture_view() -> void:
	if board != null and board.session == session and _puzzle_view_active():
		session.view_state = board.capture_view()
		if save_timer != null: save_timer.stop()

## Navigation boundary: the clock is already blocked. CONFIRMED or an
## untouched IDLE completes it; PENDING and FAILED refuse without waiting.
## BLOCKED and STALE publish nothing and confirm nothing.
func _time_settled() -> bool:
	var writer := _time_bind(session)
	if writer == null:
		return not account_profile._blocked.is_empty() or account_profile.flush_confirmed()
	if session.gesture.active: board.cancel_gesture()
	time_boundary_wrote = writer.due(true)
	if time_boundary_wrote: _time_capture_view()
	var state: int = writer.flush()
	time_boundary = state
	_time_feedback(state)
	return state in [TimeStatus.CONFIRMED, TimeStatus.IDLE, TimeStatus.BLOCKED, TimeStatus.STALE]

## Only a real edit moves the resume marker, once, after its confirmed save.
## A rejected write uses the existing error and retry path.
func _time_feedback(state: int) -> void:
	var index := sessions.find(session)
	var id := str(session.definition.id)
	if state == TimeStatus.CONFIRMED and pending_edits.has(id) and slot_errors[index].is_empty():
		pending_edits.erase(id)
		recent.edited(session)
	elif state == TimeStatus.FAILED and not account_profile.local_failed() and slot_errors[index].is_empty():
		save_error = _profile_error()
		slot_errors[index] = save_error
		_update_status()

func _time_marker_ready() -> bool:
	return time_writer == null or time_writer._session != session or time_writer.status() == TimeStatus.CONFIRMED

func _release_time_hold() -> void:
	if time_hold:
		time_hold = false
		_end_time_handover()

func _end_time_handover() -> void:
	if time_handover:
		time_handover = false
		sync_attempt_time()

## A profile change pauses with PROFILE first. A writer that cannot detach yet
## keeps serving its outstanding publication until confirmed. BS-O3: the
## pending marker update of its edit moves with it, also when the switch was
## forced past safe_switch, and follows only its confirmation.
func _time_retire_writer() -> void:
	if time_writer == null:
		return
	var own: bool = time_writer._session == session
	if own: _time_capture_view()
	var id := str(time_writer._session.definition.id)
	var entry := {"writer": time_writer, "profile": account_profile, "root": account_profile._root,
		"recent": account_profile._recent, "session": time_writer._session, "marker": own and pending_edits.has(id)}
	if entry.marker: pending_edits.erase(id)
	time_writer.flush()
	if not _time_retired(entry): time_retiring.append(entry)
	time_writer = null

## True once an outgoing writer is done. PENDING keeps serving. FAILED and
## BLOCKED keep their ticket: never retried per frame, only on an attempt to
## reopen the same root (time_reopen_blocked).
func _time_retired(entry: Dictionary) -> bool:
	var old: TimeSaving = entry.writer
	var state := old.flush()
	if state in [TimeStatus.PENDING, TimeStatus.FAILED, TimeStatus.BLOCKED]: return false
	if state == TimeStatus.CONFIRMED and entry.marker:
		var marker: RecentPuzzle = entry.recent
		marker.edited(entry.session)
	old.detach()
	return true

func _time_service_retiring() -> void:
	for entry: Dictionary in time_retiring.duplicate():
		if _time_retired(entry): time_retiring.erase(entry)

## BS-O3: reopening a root whose outgoing writer still holds an open ticket
## retries that ticket once. True while it stays open: the caller refuses the
## reopen visibly. A BLOCKED profile has no retry; a new instance's recovery
## decides, so its entry ends here.
func time_reopen_blocked(root: String) -> bool:
	_time_service_retiring()
	for entry: Dictionary in time_retiring.duplicate():
		if entry.root != root: continue
		var old: TimeSaving = entry.writer
		if old.status() == TimeStatus.BLOCKED:
			time_retiring.erase(entry)
			continue
		old.retry()
		if _time_retired(entry): time_retiring.erase(entry)
		else: return true
	return false
