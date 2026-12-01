extends Node
## Temporary read-only observer for A01 on the bound exported player.
var elapsed := 0.0

func _ready() -> void:
	print("KAMP-B observer ready, player PID ",OS.get_process_id())
	var file := FileAccess.open(OS.get_environment("KAMP_OBSERVATION"),FileAccess.WRITE)
	if file != null: file.store_string(JSON.stringify({"starting":true}))

func rect(control: Control) -> Array:
	var r := control.get_global_rect()
	return [r.position.x,r.position.y,r.size.x,r.size.y]

func _process(delta: float) -> void:
	elapsed += delta
	if elapsed < 0.12: return
	elapsed = 0.0
	var book = get_tree().current_scene
	if book == null or book.get("app") == null: return
	var app = book.app
	if not is_instance_valid(app.board) or app.session == null or app.presentation_locked: return
	var item = app.session
	var controls := {}
	for key: String in app.actions:
		var action = app.actions[key]
		if is_instance_valid(action) and action.is_visible_in_tree():
			controls[key] = {"rect":rect(action),"disabled":action.disabled,"name":action.accessibility_name,"tooltip":action.tooltip_text}
	var cards := []
	for i: int in app.album.choices.size():
		var entry = app.sessions[app.session_indices[app.album.visible_ids[i]]]
		if entry.definition.palette.size() < 2: continue
		var card: Control = app.album.choices[i]
		var clip: Control = app.album.scroll if i < 12 else app.album.right_scroll
		cards.append({"id":entry.definition.id,"rect":rect(card),"clip":rect(clip),"area":entry.player.cells.size()})
	var grid: Rect2 = app.board.view.bounds()
	var win := get_tree().root
	var scale_popup: PopupMenu = app.ui_scale_choice.get_popup()
	var row := {"catalog":app.album.is_visible_in_tree(),"work":app.work.is_visible_in_tree(),"ending":app.ending.is_visible_in_tree(),
		"information":app.information.is_visible_in_tree(),"ui":app.ui_scale,"client":[win.size.x,win.size.y],
		"screen_scale":DisplayServer.screen_get_scale(),"dpi":DisplayServer.screen_get_dpi(),"cards":cards,
		"id":item.definition.id,"controls":controls,"solution":item.definition.solution,"cells":item.player.cells,
		"cell_size":app.board.view.cell_size,"origin":[grid.position.x+app.board.global_position.x,grid.position.y+app.board.global_position.y],
		"uses":item.help_uses,"best":item.best_stars,"attempt":item.attempt_id,"score":app.score_label.text,
		"completed":item.completed,"selecting":app.board.selecting_reveal,"errors":app.board.error_cells,
		"reset":rect(app.completion_reset),"dialog":app.reset_dialog.visible,"settled":not app.reveal_view.active,
		"scale_control":rect(app.ui_scale_choice),"popup":scale_popup.visible,"popup_rect":[scale_popup.position.x,scale_popup.position.y,scale_popup.size.x,scale_popup.size.y],
		"next":rect(app.album.next_button),"next_enabled":not app.album.next_button.disabled}
	if app.reset_dialog.visible:
		var ok: Rect2 = app.reset_dialog.get_ok_button().get_global_rect()
		row["confirm"] = [app.reset_dialog.position.x+ok.get_center().x,app.reset_dialog.position.y+ok.get_center().y]
	var file := FileAccess.open(OS.get_environment("KAMP_OBSERVATION"),FileAccess.WRITE)
	if file != null: file.store_string(JSON.stringify(row))
