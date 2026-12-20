extends Control
## A visit owns one availability check. Start always captures a fresh copy.
const Replay = preload("res://model/solution_replay.gd")
const PaperButton = preload("res://ui/book_button.gd")
const PaperStyle = preload("res://ui/book_style.gd")
const LEAD := 0.30
const TAIL := 0.65

var app: Control
var snapshot: Replay.Snapshot
var checked := false
var playing := false
var paused := false
var elapsed := 0.0
var duration := 0.0
var count := 0
var start := PaperButton.new()
var toggle := PaperButton.new()
var stop := PaperButton.new()
var previous := PaperButton.new()
var following := PaperButton.new()
var slider := Timeline.new()
var counter := Label.new()
var partial := Label.new()
var controls: Array[Control]
var center: float
var scale_ui: float
var available_width: float

class Timeline extends HSlider:
	var ui_scale := 1.0

	func _ready() -> void:
		for key: String in ["slider", "grabber_area", "grabber_area_highlight", "focus"]:
			add_theme_stylebox_override(key, StyleBoxEmpty.new())
		focus_entered.connect(queue_redraw)
		focus_exited.connect(queue_redraw)

	func _draw() -> void:
		var u := ui_scale
		var rail := Rect2(0, size.y/2-9*u, size.x, 18*u)
		draw_style_box(PaperStyle.make("replay/rail", u, Color("fffaf0")), rail)
		var inset := get_theme_icon("grabber","HSlider").get_width()/2.0
		var point := Vector2(lerpf(inset,size.x-inset,ratio),size.y/2)
		draw_line(Vector2(inset,point.y),point,PaperButton.INK,3*u,true)
		draw_circle(point,9*u,PaperButton.INK,true,-1,true)
		draw_circle(point,5*u,PaperButton.PAPER,true,-1,true)
		if has_focus():
			var outline = PaperStyle.make("replay/focus", u, Color.TRANSPARENT)
			outline.focus = true
			draw_style_box(outline, Rect2(Vector2.ZERO,size))

func setup(host: Control) -> void:
	app = host
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	controls = [toggle, previous, slider, following, counter, stop]
	add_child(start)
	for item: Control in controls: add_child(item)
	add_child(partial)
	for item: Control in [counter, partial]:
		item.mouse_filter = Control.MOUSE_FILTER_IGNORE
		item.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		item.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	for item: Control in [start, toggle, previous, following, slider, stop]:
		item.focus_mode = Control.FOCUS_ALL
	start.pressed.connect(begin)
	toggle.pressed.connect(_toggle)
	stop.pressed.connect(finish)
	previous.pressed.connect(func() -> void: jump(int(slider.value)-1))
	following.pressed.connect(func() -> void: jump(int(slider.value)+1))
	slider.step = 1
	slider.scrollable = false
	slider.drag_started.connect(pause)
	slider.value_changed.connect(func(value: float) -> void: jump(roundi(value)))
	hide()

func arrange(x: float, top: float, width: float, u: float) -> void:
	center = x
	scale_ui = u
	available_width = width
	position = Vector2(0, top)
	_layout()

func _caption(item: Button, key: String, symbol: String = "") -> void:
	item.accessibility_name = app.play_text.resolve("replay." + key)
	item.text = symbol if symbol else item.accessibility_name

func _layout() -> void:
	var u := scale_ui
	_caption(start, "start")
	_caption(toggle, "resume" if paused else "pause")
	_caption(stop, "stop")
	_caption(previous, "previous", "−")
	_caption(following, "next", "+")
	slider.accessibility_name = app.play_text.resolve("replay.seek")
	slider.ui_scale = u
	slider.queue_redraw()
	partial.text = app.play_text.resolve("replay.partial")
	partial.accessibility_name = partial.text
	for button: Button in [start, toggle, stop, previous, following]:
		button.ui_scale = u
	var note: bool = snapshot != null and snapshot.metadata(app.session, app.account_profile).get("partial", false)
	partial.visible = note
	start.visible = not playing
	for item: Control in controls: item.visible = playing
	var w := minf(available_width/u, 760)
	var row := 224.0
	if snapshot != null and not playing:
		row += 164 + (210 if note else 0)
	app.completion_switch.position.x = center - row*u/2
	start.position = Vector2(center + (236-row/2)*u, 0)
	start.size = Vector2(152,44)*u
	partial.position = Vector2(center - 120*u, app.completion_reset.position.y-position.y) if playing else Vector2(start.position.x+162*u,0)
	partial.size = Vector2(240 if playing else 200,44)*u
	var left := center - w*u/2
	var widths := [112,44,w-460,44,108,112]
	for i: int in range(controls.size()):
		controls[i].position = Vector2(left,0)
		controls[i].size = Vector2(widths[i],44)*u
		left += (widths[i]+8)*u
	if playing: _position_text()

func _process(delta: float) -> void:
	if not app.ending.visible or not app.replay_available():
		if playing and not app.page.visible and app.ending.visible:
			pause()
			if snapshot.matches_context(app.session, app.account_profile): return
		if checked: discard()
		return
	if snapshot != null and not snapshot.matches_context(app.session, app.account_profile):
		discard()
		return
	if not checked:
		checked = true
		snapshot = Replay.capture(app.session, app.account_profile, true)
		if snapshot != null:
			_layout()
			show()
	if not playing: return
	if not app.application_focused or app.web_hidden or app.window_minimized:
		pause()
	elif not paused:
		advance(delta)

func begin() -> void:
	if playing or not app.replay_available() or snapshot == null: return
	if not snapshot.matches_context(app.session, app.account_profile):
		discard()
		return
	snapshot = Replay.capture(app.session, app.account_profile, true)
	if snapshot == null:
		discard()
		return
	playing = true
	paused = false
	count = snapshot.metadata(app.session, app.account_profile).move_count
	duration = clampf(count*0.15, 2.0, 15.0) - LEAD - TAIL
	elapsed = -LEAD
	slider.set_value_no_signal(0)
	slider.max_value = count
	app.completion_reset.hide()
	app._layout_completion()
	_display(0)
	toggle.grab_focus()

func _position_text() -> void:
	counter.text = app.play_text.resolve("replay.position", {"current":int(slider.value), "total":count})
	counter.accessibility_name = counter.text
	slider.accessibility_description = counter.text

func _display(k: int) -> void:
	if not app.replay_available() or not snapshot.seek(app.session, app.account_profile, k):
		discard()
		return
	app.reveal_view.show_replay(snapshot.cells(app.session, app.account_profile))
	slider.set_value_no_signal(k)
	_position_text()

func jump(k: int) -> void:
	if not playing: return
	pause()
	k = clampi(k, 0, count)
	elapsed = duration*k/count
	_display(k)

func advance(delta: float) -> void:
	elapsed += delta
	var k := clampi(floori(count * elapsed / duration), 0, count)
	if k != int(slider.value):
		_display(k)
		# Even a stalled frame must present the exact end before returning.
		if k == count: elapsed = duration
	elif elapsed >= duration + TAIL:
		finish()

func pause() -> void:
	if playing and not paused:
		paused = true
		_caption(toggle, "resume")

func _toggle() -> void:
	if not playing: return
	paused = not paused
	_caption(toggle, "resume" if paused else "pause")

func _input(event: InputEvent) -> void:
	if playing and event is InputEventKey and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		if event.pressed and not event.echo: finish()

func finish() -> void:
	if not playing: return
	playing = false
	var empty: Array[int] = []
	app.reveal_view.show_replay(empty)
	app.completion_reset.visible = app.session != null and app.session.completed and not app.reveal_view.active
	if app.completion_reset.visible: app._layout_completion()
	if snapshot != null and is_visible_in_tree(): start.grab_focus()

func discard() -> void:
	snapshot = null
	checked = false
	hide()
	finish()
	count = 0
	paused = false
	elapsed = 0
	duration = 0
	counter.text = ""
	counter.accessibility_name = ""
	slider.accessibility_description = ""
	slider.set_value_no_signal(0)
	slider.max_value = 0
	if scale_ui > 0: app.completion_switch.position.x = center - 112*scale_ui
