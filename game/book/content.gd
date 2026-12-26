extends "res://ui/main.gd"
## Regular product lifecycle with the shared book presentation.
const Surface = preload("res://book/surface.gd")
const CatalogSpread = preload("res://book/catalog.gd")
const Information = preload("res://book/information.gd")
const ViewTitle = preload("res://ui/view_title.gd")
const Marginalia = preload("res://book/marginalia.gd")
const PuzzleBackground = preload("res://book/puzzle_background.gd")
signal opening_requested(id: String)
signal return_requested
signal catalog_shown
signal exit_requested
signal scale_changing
const AccountClient = preload("res://book/account_client.gd")
var guest_profile: AccountProfile
const TimeMigration = preload("res://model/time_migration.gd")
## ZEIT-HÄRTUNG-B: the status of the guest migration at start.
var time_migration := ""
const AccountMessages = preload("res://model/account_messages.gd")
var title_sources: Dictionary[String, PackedByteArray] = {}
var title_words := {}
var account_sources: Dictionary[String, PackedByteArray] = {}
var account_overrides := {}
var account_revision := 0
var accounts: AccountClient
var account_status: Label
var account_retry: BookButton
var resetting_ending: bool = false
var book: Node3D
var info: RefCounted
var presentation_locked: bool = false
var save_retry: BookButton
var catalog_title: ViewTitle
var recent_panel: BookButton
var recent_retry: BookButton
var recent_signature: String = ""
var confirmation_failed := false
var marginalia: Marginalia
var puzzle_background: PuzzleBackground
var background_visit: int = 0
var background_binding: Dictionary = {}
const CampaignTest = AccountProfile.CampaignTest
const Campaign = preload("res://book/campaign.gd")
## Null in the regular player. Only the campaign test mode creates it (KAMP-D).
var campaign: Campaign
var bonus_dialog: ConfirmationDialog
var bonus_id := ""

func _ready() -> void:
	if CampaignTest.problem().is_empty(): super._ready()
	else: _refuse_start(CampaignTest.problem())

## A refused test start opens no profile, no save and no page.
func _refuse_start(reason: String) -> void:
	# The web shell keeps its storage overlay until attachment. Let it show
	# the refusal label without opening a guest or an account.
	if OS.has_feature("web") and not JavaScriptBridge.eval("window.picrossStorage.attach(FS, GodotFS, IDBFS)"): return
	if language == null: language = LanguagePreference.new()
	var locale: String = "en" if language.active == "en-GB" else language.active
	catalog_text.replace(locale, LocalText.source("catalog", locale, catalog_sources))
	var paper := ColorRect.new()
	paper.color = Color("fffaf0")
	paper.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(paper)
	var message := Label.new()
	message.name = "start-refused"
	message.text = catalog_text.resolve("campaign.refused." + reason)
	message.add_theme_font_override("font", UiText.font())
	message.add_theme_font_size_override("font_size", 24)
	message.add_theme_color_override("font_color", Color("682e24"))
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	message.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 80)
	add_child(message)

func puzzle_accessible(id: String) -> bool:
	return campaign == null or campaign.accessible(id)

func create_store() -> SaveStore:
	if not SaveStore.test_root_override.is_empty(): return super.create_store()
	guest_profile = AccountProfile.new()
	var space := AccountProfile.Protocol.PRECAMPAIGN
	# Migrate only the selected guest root before opening its timed journal.
	var timed := AccountProfile.TimeTest.timed()
	var root := guest_profile._profile_base().path_join("guest-spaces/v3").path_join(space)
	account_profile = guest_profile
	# BS-O3: an outgoing guest writer with an open ticket refuses the reopen.
	if time_reopen_blocked(root):
		return null
	time_migration = TimeMigration.upgrade(AccountProfile.new(), root,
		func(old: AccountProfile, adapter: RefCounted) -> bool: return old.open_guest(space,false,adapter,false))
	if time_migration not in ["", "migrated"]:
		# The blocked inventory still needs its guest identity and marker handle.
		guest_profile._guest = true
		guest_profile._space = space
		guest_profile._root = root
		guest_profile._recent = AccountProfile.Recent.new(root.path_join("recent-puzzle.json"))
		guest_profile._blocked = "blocked.journal"
		return null
	var opened := guest_profile.open_guest(space,not DirAccess.dir_exists_absolute(root),null,timed)
	if guest_profile._migration_result != "": time_migration = guest_profile._migration_result
	if not opened:
		return null
	return guest_profile._store

func account_text(key: String, values: Dictionary = {}) -> String:
	if key.is_empty(): return ""
	if not AccountMessages.DE.has(key): key = "sync.error"
	return LocalText.render(account_overrides.get(key, AccountMessages.DE[key]), values)

func _apply_language(locale: String) -> void:
	var data := LocalText.source("account", locale, account_sources)
	var words := {} if locale == "de" else LocalText.read_preview(data, "picross-account-preview/v1", locale)
	account_overrides = LocalText.overrides(words, AccountMessages.DE)
	account_revision += 1
	var titles := LocalText.source("titles", locale, title_sources)
	title_words = LocalText.read_preview(titles, "picross-titles-preview/v1", locale)
	if catalog_title != null: catalog_title.refresh(locale, title_words)
	if info != null:
		info.help_heading.refresh(locale, title_words)
		info.settings_heading.refresh(locale, title_words)
	recent_signature = ""
	super._apply_language(locale)
	if recent_retry != null: _refresh_marker()
	if info != null: info.refresh_text()
	if accounts != null:
		accounts.dialog.refresh_text()
		accounts.refresh_status()
		_layout_book()
		return
	if save_retry != null:
		_layout_book()

func create_catalog() -> CatalogView:
	return CatalogSpread.new()

func _build() -> void:
	# Build outside the tree: every _ready() then sees the finished book page,
	# and the replaced base surface never enters the tree.
	var parent: Node = get_parent()
	parent.remove_child(self)
	laying_out = true
	super._build()
	laying_out = false
	catalog_title = ViewTitle.new()
	page.add_child(catalog_title)
	var catalog_fallback: Label = label("Rätselkatalog",28)
	catalog_fallback.add_theme_font_override("font",WORK_TITLE_FONT)
	catalog_title.configure("catalog", catalog_fallback, language.active, title_words)
	# Reuse the three existing right slots and their sidebar axis.
	album_button.free()
	actions.erase("nav-album")
	album_button = actions["nav-information"]
	album_button.pressed.disconnect(show_information.bind("settings"))
	album_button.pressed.connect(func() -> void: return_requested.emit())
	album_button.action_id = "nav-work"
	album_button.name = "catalog-return"
	album_button.image = load("res://art/book/nav-work.svg")
	_navigation_text(album_button,settings_text.resolve("nav.catalog"))
	for id: String in ["help","menu","nav-information"]:
		var button: BookButton = actions[id]
		button.top_navigation = true
		button.reparent(page)
	# The spread draws and takes focus after the title and the work actions.
	page.move_child(album,-1)
	album.help_requested.connect(show_information.bind("help"))
	var previous: Control = surface
	remove_child(previous)
	previous.free()
	surface = Surface.new()
	surface.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(surface)
	move_child(surface, 0)
	parent.add_child(self)
	for item: Node in find_children("*","Button",true,false):
		if item is BookButton: item.paper_transparent = true
		if item is BookChoice: item.paper_transparent = true
	save_retry = _text_button(catalog_text.resolve("save.retry"),func() -> void:
		if account_profile != null and account_profile.local_failed(): account_profile.retry_local()
		else: _save_current())
	save_retry.action_id = "save-retry"
	save_retry.paper_transparent = true
	page.add_child(save_retry)
	save_retry.hide()
	recent_panel = preload("res://ui/recent_panel.gd").new()
	page.add_child(recent_panel)
	recent_panel.pressed.connect(resume_recent)
	recent_panel.hide()
	recent_retry = _text_button(play_text.resolve("recent.retry"),func() -> void: recent.retry())
	recent_retry.action_id = "recent-retry"
	recent_retry.paper_transparent = true
	album.notices.add_child(recent_retry)
	recent_retry.hide()
	marginalia = Marginalia.new()
	page.add_child(marginalia)
	page.move_child(marginalia,0)
	puzzle_background = PuzzleBackground.new()
	page.add_child(puzzle_background)
	page.move_child(puzzle_background,1)
	puzzle_background.hide()
	account_status = label(account_text("catalog.guest"),18)
	account_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(account_status)
	album.place_header(page)
	if CampaignTest.active():
		campaign = Campaign.new(self)
		album.bind_campaign(campaign,page)
		album.view_changed.connect(func() -> void: _layout_book())
		album.map.bonus_requested.connect(_ask_bonus)
	account_status.add_theme_font_override("font",album.summary.get_theme_font("font"))
	accounts = AccountClient.new()
	add_child(accounts)
	account_retry = _text_button("catalog.retry",func() -> void:
		if accounts.profile: accounts.profile.retry_local())
	account_retry.paper_transparent = true
	album.notices.add_child(account_retry)
	account_retry.hide()
	accounts.configure(self)
	# Wrapped messages know their height only after the first container pass.
	# Without this second layout an empty stock pushes the footer off the paper.
	_layout_book.call_deferred()

func _background_binding() -> Dictionary:
	if session == null: return {}
	var entry: Dictionary = Registry.by_id(str(session.definition.id))
	return {"id":str(session.definition.id),"background":entry.get("background",{"status":"legacy","image_revision":null,"asset":null})}

func _on_commit() -> void:
	super._on_commit()
	if campaign != null and session.completed: campaign.dirty = true
	if accounts and session.completed: accounts.schedule.collect()

func _help_completed() -> void:
	if campaign != null: campaign.dirty = true
	if accounts: accounts.schedule.collect()

func begin_background_visit() -> void:
	if puzzle_background == null or session == null: return
	background_visit += 1
	background_binding = _background_binding()
	puzzle_background.begin_visit(Registry.by_id(str(session.definition.id)),background_visit)

func publish_background_visit(forced: bool = false) -> void:
	if puzzle_background == null or session == null: return
	# Preparation and settlement publish the SAME visit. A restored source or
	# changed image binding instead begins a fresh bounded attempt.
	if background_binding.is_empty() or background_binding != _background_binding():
		begin_background_visit()
	puzzle_background.publish(background_visit, forced)

func leave_background_visit() -> void:
	background_binding.clear()
	if puzzle_background != null:
		puzzle_background.leave()
		puzzle_background.hide()

func open_puzzle() -> void:
	# Freeze before super exposes the destination or lays it out in a capture.
	if session == null: return
	publish_background_visit(book.settling)
	var visit := background_visit
	var generation_token: int = book.generation
	while not puzzle_background.frozen:
		await get_tree().process_frame
		if visit != background_visit or background_binding.is_empty() or generation_token != book.generation: return
		puzzle_background.publish(visit)
	super.open_puzzle()
	# The settled opening leaves the map. An interrupted one returns to it.
	if campaign != null and book.settling: campaign.leave()
	if accounts: accounts.schedule.enter()

func guest_problem() -> String:
	if account_profile == null or not account_profile._guest: return ""
	if not account_profile._blocked.is_empty(): return account_profile._blocked
	if account_profile.local_failed(): return "sync.failed"
	return "sync.saving" if waiting_profile != null else ""

func _process(_delta: float) -> void:
	if recent_retry == null: return
	if (waiting_profile != null and waiting_profile == account_profile
			and not presentation_locked and not accounts.changing and waiting_profile.flush_confirmed()):
		# Rebinding consumes the wait. Later saves never reload a live session.
		rebind_profile(account_profile,false)
		accounts.refresh_status()
		if not revision_reset_ids.is_empty(): _show_revision_notice()
	if shown_help_state != _help_state(): _update_help_actions()
	if confirmation_failed != _confirmation_failed():
		confirmation_failed = _confirmation_failed()
		accounts.refresh_status()
		_update_status()
		_update_actions()
	# Access grows only once the completion is a confirmed local version.
	if campaign != null and campaign.dirty and campaign.update() and album.visible:
		album.present(sessions, slot_status, slot_errors, catalog_error, album.selected_id)
		_layout_book()
	_refresh_marker()
	# Both marker errors and retry are separate from save-slot diagnostics.
	# They remain reachable on returning to the catalog, without blocking work.
	if _refresh_recent_panel(): _layout_book()

func _refresh_marker() -> void:
	recent_retry.visible = not recent.message().is_empty()
	recent_retry.text = play_text.resolve("recent.retry")
	recent_retry.accessibility_name = recent_retry.text
	var key := "recent.browser" if recent.error.is_empty() else "recent.error"
	recent_retry.tooltip_text = play_text.resolve(key) if recent_retry.visible else ""
	recent_retry.accessibility_description = recent_retry.tooltip_text

func _refresh_recent_panel() -> bool:
	if recent_panel == null: return false
	var id: String = recent_id()
	recent_panel.visible = album.visible and not album.map_shown() and not id.is_empty()
	recent_panel.disabled = presentation_locked or album.locked
	if not recent_panel.visible:
		recent_signature = ""
		return false
	var item: Session = sessions[int(session_indices[id])]
	var signature: String = id+"/"+str(item.definition.revision)+"/"+str(ui_scale)
	# Compare the owned cell snapshot, not just a hash or a mutable array alias.
	if recent_signature == signature and recent_panel.preview.cells == item.player.cells: return false
	recent_signature = signature
	recent_panel.present(item, play_text)
	return true

func catalog_input_available() -> bool:
	return not presentation_locked and not album.locked and book.state == book.State.CATALOG \
		and not accounts.navigation_locked() and super.catalog_input_available()

func resume_recent() -> void:
	if presentation_locked or album.locked or not album.visible: return
	super.resume_recent()

func rebind_profile(profile: AccountProfile, profile_changed: bool = true) -> void:
	super.rebind_profile(profile,profile_changed)
	if profile_changed:
		leave_background_visit()
		book.return_context.clear()
		if information.visible: book.information_routes.profile_changed()
	_layout_book()

func _layout_information_scroll(bounds: Rect2) -> void:
	# Once the book pages exist, info.layout() owns the clip. Applying the
	# larger fallback rect first would clamp the hidden settings offset to zero.
	if info == null:
		super._layout_information_scroll(bounds)

func _layout_book(prepare_board: bool = false) -> void:
	super._layout_book(prepare_board)
	if album == null or surface == null or laying_out: return
	if info == null: return
	var material: Rect2 = surface.material_rect()
	var title_origin: Vector2 = material.position+Vector2(material.size.x*0.12,38*ui_scale)
	for id: String in ["help","menu","nav-information"]:
		actions[id].visible = work.visible or ending.visible
	if work.visible or ending.visible:
		var paper_top: float = book.projected_paper(true).position.y if book != null else 0.0
		title_origin.y = maxf(title_origin.y,paper_top+12*ui_scale)
		title.position = title_origin
		if work.visible and status_label.visible:
			var message_top := title_origin.y + 45*ui_scale
			status_label.position.y = message_top
			status_label.size.y = work_repair_button.position.y - message_top
		var axis: float = actions["menu"].position.x
		album_button.position.x = axis-58*ui_scale
		actions["help"].position.x = axis+58*ui_scale
		for id: String in ["help","menu","nav-information"]:
			# Five pixels clear the paper rim while preserving the independent
			# preview frame's alpha envelope below the 44-pixel hit targets.
			actions[id].position.y = maxf(actions["menu"].position.y,paper_top+5*ui_scale)
	layout_warning.position.x = maxf(layout_warning.position.x, title_origin.x)
	title.visible = work.visible or ending.visible
	if catalog_title != null: catalog_title.visible = album.visible and not album.map_shown()
	if information.visible: info.layout()
	if accounts != null and accounts.dialog != null: accounts.dialog.layout(ui_scale)
	if save_retry != null:
		save_retry.text = catalog_text.resolve("save.retry")
		save_retry.accessibility_name = save_retry.text
		save_retry.visible = _show_save_retry()
		if album.visible:
			# Also reachable when a blocked slot is outside the current filter.
			if save_retry.get_parent() != album.notices: save_retry.reparent(album.notices)
			save_retry.custom_minimum_size.y = 44*ui_scale
		else:
			if save_retry.get_parent() != page: save_retry.reparent(page)
			_place(save_retry,Rect2(work_repair_button.position,Vector2(340,44)*ui_scale))
	if account_status != null: account_status.visible = album.visible
	if album.summary != null: album.summary.visible = album.visible and catalog_error.is_empty() and not album.map_shown()
	if album.notice_area != null: album.notice_area.visible = album.visible
	# Layout also runs while processing is disabled for the book capture. Bind
	# the destination now, before its first rendered frame, rather than waiting
	# for _process (or any input) after the transition has settled.
	_refresh_recent_panel()
	if album.visible:
		# Projected paper is already in viewport pixels, including letterboxing.
		# Use that one coordinate system for heading, clip areas and both footers.
		var left_paper: Rect2 = book.projected_paper(false,-1)
		var right_paper: Rect2 = book.projected_paper(false,1)
		var inset: float = 18*ui_scale
		var margin: float = left_paper.position.x+inset
		var edge: float = right_paper.end.x-inset
		var curve: float = left_paper.size.x*0.075
		album.fold_gap = 2*(curve+12*ui_scale)
		var right_heading: float = right_paper.position.x+curve+inset
		var heading_top: float = maxf(left_paper.position.y+12*ui_scale,material.size.y*0.035+12*ui_scale)
		# A larger drawing follows available paper height, with a compact fallback.
		var title_height: float = maxf(128*ui_scale,clampf(left_paper.size.y*0.14,64*ui_scale,110*ui_scale))
		# Reserve a full retry target plus breathing room above the recent panel,
		# even with no error. Showing/scrolling notices must not move the catalog.
		# The account status sits above the count; both rows use measured text heights.
		album._style_controls(album.navigation)
		var nav_width: float = album.navigation.get_combined_minimum_size().x
		if album.map_shown():
			_layout_map(left_paper,right_paper,curve,inset,heading_top,nav_width)
			_layout_marginalia()
			return
		var summary_width: float = maxf(1,edge-nav_width-14*ui_scale-right_heading)
		var summary_font: int = roundi(18*ui_scale)
		album.summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		album.summary.add_theme_font_size_override("font_size",summary_font)
		var summary_top := heading_top
		if account_status != null:
			account_status.add_theme_font_size_override("font_size",summary_font)
			_place(account_status,Rect2(Vector2(right_heading,heading_top),Vector2(summary_width,0)))
			account_status.size.y = account_status.get_minimum_size().y
			summary_top += account_status.size.y + 2*ui_scale
		_place(album.summary,Rect2(Vector2(right_heading,summary_top),Vector2(summary_width,26*ui_scale)))
		var summary_height: float = maxf(26*ui_scale,album.summary.get_minimum_size().y)
		var notice_top: float = summary_top+(summary_height if catalog_error.is_empty() else 0.0)+2*ui_scale
		var panel_top: float = notice_top+52*ui_scale
		var catalog_top: float = maxf(heading_top+title_height+28*ui_scale,panel_top+76*ui_scale)
		album.right_pager.vertical = false
		_place(album, Rect2(Vector2(margin,catalog_top),Vector2(edge-margin,left_paper.end.y-inset-catalog_top)))
		_place(catalog_title, Rect2(Vector2(margin,heading_top),Vector2(left_paper.end.x-curve-inset-margin,title_height)))
		catalog_title.fallback.add_theme_font_size_override("font_size",roundi(28*ui_scale))
		if album.summary != null:
			_place(album.summary,Rect2(Vector2(right_heading,summary_top),Vector2(summary_width,summary_height)))
		if album.navigation != null:
			_place(album.navigation,Rect2(Vector2(edge-nav_width,heading_top),Vector2(nav_width,44*ui_scale)))
		# Messages use the existing free heading area. Its fixed, scrollable
		# bounds never enter either page's card/control layout, even on failure.
		if recent_panel != null:
			recent_panel.ui_scale = ui_scale
			var available: float = edge-right_heading
			var panel_height: float = 68*ui_scale
			var panel_width: float = available/2 if recent_panel.fits(available/2,panel_height) else available
			_place(recent_panel,Rect2(Vector2(right_heading,panel_top),Vector2(panel_width,panel_height)))
			recent_panel.layout()
		# This scroller is detached from album, so its controls need the same
		# scaling pass explicitly (including both retry targets and long labels).
		album._style_controls(album.notice_area)
		var notice_width: float = summary_width if notice_top < heading_top+44*ui_scale else edge-right_heading
		_place(album.notice_area,Rect2(Vector2(right_heading,notice_top),Vector2(notice_width,48*ui_scale)))
		album._layout_cards()
	_layout_marginalia()

## Second header row of the map: condition on the left page, messages or the
## account status on the right one. The node area below never moves with them.
func _layout_map(left_paper: Rect2, right_paper: Rect2, curve: float, inset: float, top: float, nav_width: float) -> void:
	var left := Rect2(left_paper.position.x+inset,left_paper.position.y,left_paper.size.x-curve-2*inset,left_paper.size.y-inset)
	var right := Rect2(right_paper.position.x+curve+inset,right_paper.position.y,left.size.x,left.size.y)
	_place(album.navigation,Rect2(Vector2(right.end.x-nav_width,top),Vector2(nav_width,44*ui_scale)))
	album.map.place(left,right,top,ui_scale)
	album._style_controls(album.notice_area)
	var notice := false
	for item: Node in album.notices.get_children(): notice = notice or item.visible
	album.notice_area.visible = notice
	account_status.visible = not notice
	account_status.add_theme_font_size_override("font_size",roundi(18*ui_scale))
	var row := Rect2(Vector2(right.position.x,top+50*ui_scale),Vector2(right.size.x,48*ui_scale))
	_place(account_status,row)
	_place(album.notice_area,row)

func _ask_bonus(id: String) -> void:
	if presentation_locked or not id in campaign.offers(): return
	bonus_id = id
	if bonus_dialog == null:
		bonus_dialog = ConfirmationDialog.new()
		bonus_dialog.dialog_autowrap = true
		bonus_dialog.confirmed.connect(_choose_bonus)
		bonus_dialog.canceled.connect(func() -> void: bonus_id = "")
		add_child(bonus_dialog)
	_dialog_text(bonus_dialog,catalog_text.resolve("campaign.bonus.title"),catalog_text.resolve("campaign.bonus.body",
		{"chapter":album.map.chapter_name(id),"required":campaign.access.tour.bonus.every}),catalog_text.resolve("campaign.bonus.confirm"))
	_popup_dialog(bonus_dialog)

func _choose_bonus() -> void:
	var id := bonus_id
	bonus_id = ""
	if campaign.choose_bonus(id): present_album()

func _layout_marginalia() -> void:
	if marginalia == null or book == null: return
	if puzzle_background != null:
		puzzle_background.visible = (work.visible or ending.visible) and puzzle_background.frozen
		puzzle_background.arrange(book.projected_paper(true),size,ui_scale)
	var key: String = ""
	var paper: Rect2
	var hard: Array[Rect2] = []
	var soft: Array[Rect2] = []
	var controls: Array[Control] = [status_label,layout_warning,work_repair_button,save_retry]
	if (work.visible or ending.visible) and session != null:
		var entry: Dictionary = Registry.by_id(str(session.definition.id))
		# selected (including omitted/failed loads) and explicit none never
		# borrow a category drawing. Standard follows the current category,
		# including its deliberate absence. Help retains its existing pilot.
		if not str(entry.get("background",{}).get("status","legacy")) in ["legacy", "standard"]:
			marginalia.arrange("",Rect2(),size,ui_scale,hard,soft)
			return
		key = str(entry.get("category_id",""))
		# Unselected categories need no extra clue/font scan for absent artwork.
		if not Marginalia.ORIGINALS.has(key):
			marginalia.arrange(key,Rect2(),size,ui_scale,hard,soft)
			return
		paper = book.projected_paper(true)
		controls.append_array([title,coordinate,check_note,tools_scroll])
		for id: String in ["help","menu","nav-information"]: controls.append(actions[id])
		hard.append_array([surface.card,surface.palette])
		hard.append_array(surface.wells)
		if board.layout_valid:
			var ink: Rect2 = board.composition_envelope()
			ink.position += board.position
			soft.append(ink)
		else: key = ""
	elif information.visible and info.section == "help":
		key = "help"
		paper = book.projected_information(1)
		controls.append_array([info.help_heading,help_panel.navigation,info.right_return,information.get_node("settings-access"),information.get_node("help-access")])
		# ScrollContainer sorts its child scrollbar later. Its old rectangle can
		# still have the UI125 width after a UI100 reflow. Reserve the current
		# measured width on the already placed article, across every chapter.
		var scroll: Rect2 = help_panel.scroll.get_global_rect()
		var bar_width: float = help_panel.scroll.get_v_scroll_bar().get_combined_minimum_size().x
		hard.append(Rect2(Vector2(scroll.end.x-bar_width,scroll.position.y),Vector2(bar_width,scroll.size.y)))
		# Reserve a state-independent reading envelope: all chapters, diagrams
		# and tool-icon rows. Article scrolling never changes drawing placement.
		var width: float = help_panel.paragraph_width+56*ui_scale
		for figure: Control in help_panel.figures: width = maxf(width,figure.get_combined_minimum_size().x)
		var article: Rect2 = help_panel.scroll.get_global_rect()
		article.size.x = minf(article.size.x,width)
		soft.append(article)
	for control: Control in controls:
		if control != null and control.is_visible_in_tree(): hard.append(control.get_global_rect())
	marginalia.arrange(key,paper,size,ui_scale,hard,soft)

func select_puzzle(index: int) -> void:
	if resetting_ending:
		super.select_puzzle(index)
		return
	if index >= 0 and index < sessions.size(): opening_requested.emit(str(sessions[index].definition.id))

func _reset_selected() -> void:
	resetting_ending = reset_origin == "ending"
	super._reset_selected()
	resetting_ending = false

func activate(id: String) -> bool:
	return session_indices.has(id) and _activate_session(int(session_indices[id]))

func set_ui_scale(value: float) -> void:
	scale_changing.emit()
	super.set_ui_scale(value)
	# A hidden information page must not reposition the shared save error over the grid.
	if info != null and information.visible: info.layout()

func _build_information() -> void:
	super._build_information()
	info = Information.new(self)

func show_information(section: String = "settings") -> void:
	if book != null: book.information_routes.request(section)

func _information_section(section: String) -> void:
	if info == null: information_section = section
	else: show_information(section)

func return_to_work() -> void:
	if book != null: book.information_routes.request_return()

func present_album() -> void:
	if accounts and not background_binding.is_empty(): accounts.schedule.leave()
	leave_background_visit()
	if campaign != null: campaign.update()
	super.present_album()
	catalog_shown.emit()

func _schedule_view_save() -> void:
	if not presentation_locked: super._schedule_view_save()

func _show_save_retry() -> bool:
	if waiting_profile != null: return waiting_profile._guest and waiting_profile.local_failed()
	if session == null or work_repair_button.visible: return false
	# A pending profile confirmation is independent of a failed slot write.
	# In the catalogue the account already has its own local retry.
	return not slot_errors[sessions.find(session)].is_empty() or (
		_confirmation_failed() and (not album.visible or account_profile == guest_profile))

func _save_action_visible() -> bool:
	return super._save_action_visible() or (save_retry != null and save_retry.visible)

func _update_status() -> void:
	var prior_status: bool = status_label != null and status_label.visible
	var prior_repair: bool = work_repair_button != null and work_repair_button.visible
	var prior_retry: bool = save_retry != null and save_retry.visible
	super._update_status()
	if session == null and status_label != null:
		status_label.hide()
		if work_repair_button != null: work_repair_button.hide()
	if save_retry != null:
		var visible_retry: bool = _show_save_retry()
		if prior_retry and not visible_retry and album.visible and session != null:
			# A successful catalog retry must clear both the summary feedback and
			# the card diagnosis without changing filter, page or either offset.
			album.present(sessions,slot_status,slot_errors,catalog_error,album.selected_id)
		var information_changed: bool = information.visible and (prior_status != status_label.visible or prior_repair != work_repair_button.visible)
		if save_retry.visible != visible_retry or information_changed:
			save_retry.visible = visible_retry
			_layout_book()

func leave_app() -> void: exit_requested.emit()

func quit_after_flush() -> void:
	if accounts != null and accounts.navigation_locked(): return
	# Block the clock first, then end gestures, then flush (P1).
	set_time_closing(true)
	_cancel_interaction()
	if not _flush_current():
		set_time_closing(false)
		return
	# Web waits for the guest in the same bounded phase as other local writes.
	if not OS.has_feature("web") and guest_flush_pending():
		set_time_closing(false)
		return
	if accounts and accounts.profile:
		if OS.has_feature("web"):
			var deadline := Time.get_ticks_msec()+15000
			while not accounts.profile.flush_confirmed():
				if Time.get_ticks_msec() >= deadline:
					accounts.problem = "sync.exit"
					accounts.refresh_status()
					set_time_closing(false)
					return
				await get_tree().process_frame
		accounts.exiting()
	super.leave_app()

func _web_lifecycle(arguments: Array) -> void:
	book.interrupt("leave")
	if arguments == ["retry"] and _confirmation_failed() and account_profile._guest:
		account_profile.retry_local()
	super._web_lifecycle(arguments)

## Playable only after the book opening or transition and its input barrier.
func _time_playable() -> bool:
	return book != null and book.state == book.State.WORK and not book.release_barrier \
		and not presentation_locked and super._time_playable()

## Includes the navigation stop of the base page while a flush is decided.
func _time_transition() -> bool:
	return super._time_transition() or presentation_locked or (book != null and book.state in [book.State.PREPARING, book.State.OPENING])

func work_input_available() -> bool:
	return not presentation_locked and book != null and book.state == book.State.WORK and not book.release_barrier and super.work_input_available()

func replay_available() -> bool:
	return book != null and book.state == book.State.WORK and not book.release_barrier \
		and (accounts == null or (not accounts.changing and (accounts.dialog == null or not accounts.dialog.has_code()))) \
		and super.replay_available()

func _notification(what: int) -> void:
	# The root owns the one close request, including asynchronous preparation.
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and board != null: _cancel_interaction(true)
