extends VBoxContainer
const Help = preload("res://ui/settings_help.gd")
const Paper = preload("res://ui/book_style.gd")
const Controls = preload("res://ui/book_controls.gd")

const MODES := {
	"login": ["login", "password", ""],
	"register": ["register", "password", "invitation"],
	"recover": ["recover", "password.new", "code"],
	"recovery-code": ["recovery-code", "password.current", ""],
}

var client: Node
var profile_status := Label.new()
var sync_status := Label.new()
var cases := VBoxContainer.new()
var case_lines := VBoxContainer.new()
var case_rows: Array[String] = []
var ids_button: Button
var ids_visible := false
var auth_form := VBoxContainer.new()
var actions := VBoxContainer.new()
var action_buttons: Dictionary[String, Button] = {}
var logout_button: Button
var action := ""
var username := LineEdit.new()
var password := LineEdit.new()
var password_row := HBoxContainer.new()
var password_help := Help.new()
var code := LineEdit.new()
var username_caption: Label
var password_caption := Label.new()
var code_caption := Label.new()
var submit_button: Button
var message := Label.new()
var choices := VBoxContainer.new()
var choice_key := []
var notice := VBoxContainer.new()
var recovery_code := LineEdit.new()
var copy_status := Label.new()
var caption: Label
var copy_key := ""
var question: ConfirmationDialog
var question_key := ""
var effect_key := ""
var layout_scale := 0.0
var copy_stamp := 0
var copy_callbacks: Array[JavaScriptObject] = []

func configure(owner: Node) -> void:
	client = owner
	client.app.info_scroll.follow_focus = true
	for control: Control in [profile_status,sync_status,cases,message,actions,auth_form]:
		add_child(control)
	for label: Label in [profile_status,sync_status,message,copy_status]:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	cases.add_child(case_lines)
	ids_button = settings_button(cases,"sync.ids.show",toggle_ids)
	ids_button.name = "sync-ids"
	cases.hide()
	for id: String in MODES:
		var button := settings_button(actions,MODES[id][0],set_mode.bind(id))
		button.name = "account-"+id
		action_buttons[id] = button
	logout_button = settings_button(actions,"logout",client.logout)
	logout_button.name = "account-logout"
	username_caption = client.app.label("",14)
	for control: Control in [username_caption,username,password_caption,password_row,code_caption,code]:
		auth_form.add_child(control)
	password.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	password_row.add_child(password)
	password_row.add_child(password_help)
	username.name = "account-username"
	username.max_length = 32
	password.name = "account-password"
	password.secret = true
	code.name = "account-code"
	code.secret = true
	submit_button = settings_button(auth_form,"login",submit)
	add_child(notice)
	add_child(choices)
	submit_button.name = "submit-account-action"
	caption = client.app.label("",16)
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	notice.add_child(caption)
	recovery_code.name = "issued-recovery-code"
	recovery_code.editable = false
	recovery_code.drag_and_drop_selection_enabled = false
	notice.add_child(recovery_code)
	notice.add_child(copy_status)
	settings_button(notice,"copy",copy_code)
	settings_button(notice,"code.close",clear_notice)
	notice.hide()
	auth_form.hide()
	refresh_text()

func layout(value: float) -> void:
	if is_equal_approx(layout_scale,value): return
	layout_scale = value
	for container: VBoxContainer in [self,cases,case_lines,actions,auth_form,choices,notice]:
		container.add_theme_constant_override("separation",roundi(8*value))
	password_row.add_theme_constant_override("separation",roundi(10*value))
	password_help.layout(value)
	for field: LineEdit in [username,password,code,recovery_code]:
		field.custom_minimum_size.y = 44*value
		var outline = Paper.make("settings/"+str(field.name),value,Color.TRANSPARENT)
		outline.content_margin_left = 12*value
		outline.content_margin_right = 12*value
		field.add_theme_stylebox_override("normal",outline)
		field.add_theme_stylebox_override("read_only",outline)
		var focus = Paper.make("settings/"+str(field.name)+"/focus",value,Color.TRANSPARENT)
		focus.focus = true
		field.add_theme_stylebox_override("focus",focus)
		for role: String in ["font_color","font_uneditable_color","font_selected_color","caret_color"]:
			field.add_theme_color_override(role,Controls.INK)
		field.add_theme_color_override("selection_color",Color("c5d6cd"))

func settings_button(parent: Control, key: String, callback: Callable, values: Dictionary = {}) -> Button:
	var item: Button = client.app._text_button(key,callback)
	item.set_meta("values",values)
	set_caption(item,client.words(key,values))
	parent.add_child(item)
	return item

func set_caption(button: Button, value: String) -> void:
	button.text = value
	button.accessibility_name = value

func hide_ids() -> void:
	ids_visible = false

func toggle_ids() -> void:
	ids_visible = not ids_visible
	client.refresh_status()

func show_cases(rows: Array[String]) -> void:
	set_caption(ids_button,client.words("sync.ids.hide" if ids_visible else "sync.ids.show"))
	if rows == case_rows: return
	case_rows = rows
	while case_lines.get_child_count() > rows.size():
		var line := case_lines.get_child(-1)
		case_lines.remove_child(line)
		line.queue_free()
	while case_lines.get_child_count() < rows.size():
		var line := Label.new()
		line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		case_lines.add_child(line)
	for index: int in rows.size():
		var line: Label = case_lines.get_child(index)
		line.text = rows[index]
	var focused := ids_button.has_focus()
	cases.visible = not rows.is_empty()
	if focused and rows.is_empty(): focus_actions()
	client.app._layout_book()

func refresh_text() -> void:
	var group = client.app.settings_panel.get_node("account-settings")
	group.heading.text = client.words("title")
	group.accessibility_name = group.heading.text
	group.queue_redraw()
	set_caption(client.app.account_retry,client.words("catalog.retry"))
	for button: Button in actions.get_children():
		set_caption(button,client.words(button.action_id))
	for item: Node in notice.get_children():
		if item is Button: set_caption(item,client.words(item.action_id))
	username_caption.text = client.words("username")
	username.accessibility_name = username_caption.text
	password_help.tooltip_text = client.words("password.help")
	password_help.accessibility_name = client.words("password.explain")
	if password_help.has_focus(): password_help.show_focus_tooltip.call_deferred()
	caption.text = client.words("code.notice")
	recovery_code.accessibility_name = client.words("code")
	copy_status.text = client.words(copy_key)
	refresh_form()
	refresh_question()

func refresh_form() -> void:
	if action.is_empty(): return
	var labels: Array = MODES[action]
	set_caption(submit_button,client.words(labels[0]))
	password_caption.text = client.words(labels[1])
	password.accessibility_name = password_caption.text
	code_caption.text = client.words(labels[2])
	code.accessibility_name = code_caption.text
	code_caption.visible = not labels[2].is_empty()
	code.visible = code_caption.visible
	username.visible = action != "recovery-code"
	username_caption.visible = username.visible

func set_mode(next_action: String) -> void:
	if client.changing or has_code() or not client.can_authenticate(next_action): return
	reset_form()
	action = next_action
	refresh_form()
	client.show_feedback("")
	update_interaction()
	client.app._layout_book()
	var first: Control = username if username.visible else password
	first.grab_focus()

func reset_form() -> void:
	action = ""
	clear_secrets()
	password_help.dismiss_tooltip()

func clear_secrets() -> void:
	password.clear()
	code.clear()

func submit() -> void:
	if not action.is_empty():
		await client.authenticate(action,username.text,password.text,code.text)

func has_code() -> bool:
	return notice.visible

func show_code(value: String) -> void:
	recovery_code.text = value
	set_copy_status("")
	reset_form()
	notice.show()
	update_interaction()
	focus_code.call_deferred()

func focus_code() -> void:
	if has_code() and recovery_code.is_visible_in_tree():
		recovery_code.grab_focus()
		client.app.info_scroll.ensure_control_visible(recovery_code)

func clear_notice() -> void:
	copy_stamp += 1
	copy_callbacks.clear()
	recovery_code.clear()
	clear_secrets()
	set_copy_status("")
	notice.hide()
	update_interaction()
	focus_actions()

func copy_code() -> void:
	copy_stamp += 1
	var stamp := copy_stamp
	var value := recovery_code.text
	if not OS.has_feature("web"):
		DisplayServer.clipboard_set(value)
		copy_result(DisplayServer.clipboard_get() == value,stamp)
		return
	var clipboard: JavaScriptObject = JavaScriptBridge.get_interface("navigator").clipboard
	if clipboard == null:
		copy_result(false,stamp)
		return
	set_copy_status("copy.pending")
	var success := JavaScriptBridge.create_callback(func(_args: Array) -> void: copy_result(true,stamp))
	var failure := JavaScriptBridge.create_callback(func(_args: Array) -> void: copy_result(false,stamp))
	copy_callbacks.assign([success,failure])
	clipboard.writeText(value).then(success,failure)
	await get_tree().create_timer(3.0).timeout
	if stamp == copy_stamp and not copy_callbacks.is_empty(): copy_result(false,stamp)

func set_copy_status(key: String) -> void:
	copy_key = key
	copy_status.text = client.words(key)

func copy_result(ok: bool, stamp: int) -> void:
	if stamp != copy_stamp or not has_code(): return
	set_copy_status("copy.success" if ok else "copy.manual")
	copy_callbacks.clear()

func focus_actions() -> void:
	var target: Button = logout_button if client.signed_in() else action_buttons["login"]
	if target.is_visible_in_tree():
		target.grab_focus()
		client.app.info_scroll.ensure_control_visible(target)

func update_interaction() -> void:
	var configured: bool = not client.access.server.is_empty()
	var signed_in: bool = client.signed_in()
	var focused := get_viewport().gui_get_focus_owner()
	var restore_focus := focused != null and auth_form.is_visible_in_tree() and auth_form.is_ancestor_of(focused)
	if not action.is_empty() and not client.can_authenticate(action): reset_form()
	actions.visible = configured and not has_code()
	for id: String in action_buttons:
		var button := action_buttons[id]
		button.visible = signed_in == (id == "recovery-code")
		button.disabled = client.changing
	logout_button.visible = signed_in
	logout_button.disabled = client.changing
	auth_form.visible = actions.visible and not action.is_empty()
	submit_button.disabled = client.changing
	for field: LineEdit in [username,password,code]:
		field.editable = not client.changing
	choices.visible = actions.visible
	for button: Button in choices.get_children():
		button.disabled = client.changing
	if restore_focus and not auth_form.is_visible_in_tree() and not has_code() and not client.changing:
		focus_actions()

func refresh_choices() -> void:
	var active: bool = client.profile != null
	var signed_in: bool = client.signed_in()
	var accounts: Dictionary = client.access.accounts() if not signed_in else {}
	var recovery: bool = not client.recovery_session.is_empty()
	var has_request: bool = signed_in and not client.profile.resume_request().is_empty()
	var facts := [client.epoch,accounts,recovery,has_request,signed_in]
	var key := [facts,client.app.account_revision]
	if key == choice_key: return
	var same_choices: bool = not choice_key.is_empty() and choice_key[0] == facts
	choice_key = key
	if same_choices:
		# Keep the focused control and the account ID bound to its callback.
		for button: Button in choices.get_children():
			set_caption(button,client.words(button.action_id,button.get_meta("values")))
		return
	for child: Node in choices.get_children():
		choices.remove_child(child)
		child.queue_free()
	if recovery: settings_button(choices,"reconcile",client.inspect_recovery)
	for account: String in accounts:
		if active and accounts[account] == client.identity.account_id: continue
		settings_button(choices,"local.open",client.resume_local.bind(accounts[account]),{"name":account})
	if active:
		if not signed_in: settings_button(choices,"local.guest",client.logout)
		settings_button(choices,"local.retry",client.profile.retry_local)
		if has_request: settings_button(choices,"abandon",abandon)
	update_interaction()
	client.app._layout_book()

func refresh_question() -> void:
	if not is_instance_valid(question) or question.is_queued_for_deletion(): return
	question.title = client.words("confirm.title")
	question.dialog_text = client.words(question_key, {"effect":client.words(effect_key)})
	set_caption(question.get_ok_button(),client.words("confirm.ok"))
	set_caption(question.get_cancel_button(),client.words("confirm.cancel"))
	question.reset_size()

func confirm_choice(key: String, callback: Callable, effect: String = "") -> void:
	if is_instance_valid(question) and not question.is_queued_for_deletion(): return
	var stamp: int = client.epoch
	question = ConfirmationDialog.new()
	question_key = key
	effect_key = effect
	client.add_child(question)
	question.theme = client.app.theme
	question.dialog_autowrap = true
	question.min_size = Vector2i(500,180)
	refresh_question()
	question.confirmed.connect(func() -> void:
		question.queue_free()
		if client.epoch == stamp: callback.call())
	question.canceled.connect(question.queue_free)
	question.popup_centered()

func abandon() -> void:
	var original: Dictionary = client.profile.resume_request()
	if not original.is_empty(): confirm_choice("confirm.abandon",client.abandon.bind(original))
