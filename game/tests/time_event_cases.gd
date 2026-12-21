extends RefCounted
## ZEIT-EREIGNIS-A: page events and player actions on the bound attempt clock.
## Every duration comes from an injected clock; no case waits in real time.
const Events = preload("res://ui/attempt_time_events.gd")
const Timing = preload("res://model/attempt_time.gd")
const Session = preload("res://model/session.gd")
const Profile = preload("res://model/account_profile.gd")
const Cases = preload("res://tests/attempt_time_cases.gd")
const Archive = preload("res://tests/time_archive_store_cases.gd")
const Clock = Cases.Clock
const Block = Timing.Block
const Action = Timing.Action
const SPACE := "precampaign-v1"

class StepContent extends "res://book/content.gd":
	# Book motions stay pending until the case settles them explicitly.
	func _init() -> void:
		language = LanguagePreference.new(LanguagePreference.RELEASED, "user://time-events/language.txt")
		language.choose("de")

	func finish_navigation() -> void:
		pass

class Guest extends Profile:
	var area := "time-events/v6"
	var clock: Timing.Clock = Timing.Clock.new()

	func _profile_base() -> String:
		return "user://" + area

	func new_session(definition: Dictionary, loaded: Dictionary = {}, _clock: Timing.Clock = Timing.Clock.new()) -> Session:
		return super.new_session(definition, loaded, clock)

static func active(s: Session) -> int:
	return int(s.timing.checkpoint().get("active_ms", -1)) if s.timing != null else -1

static func started(s: Session) -> bool:
	return s.timing != null and bool(s.timing.checkpoint().get("started", false))

static func bound(clock: Clock, id: String = "test-sheet") -> Session:
	var s := Cases.fresh()
	s.definition.id = id
	s.bind_time("guest", Timing.Origin.FRESH, clock)
	return s

## native.core: the mapping alone, without a page.
static func run(t: SceneTree) -> void:
	var clock := Clock.new()
	var events := Events.new()
	var a := bound(clock, "sheet-a")
	t.check(a.timing != null, "ZE bound clock")
	events.apply(a, false, {})
	events.activity(a, Action.RULER)
	t.check(not started(a), "ZE no start before playability")
	events.apply(a, true, {Block.CATALOG: true})
	events.activity(a, Action.ZOOM)
	t.check(not started(a), "ZE no start under a pause reason")
	events.apply(a, true, {})
	events.activity(a, Action.VIEW)
	events.activity(a, Action.POINTER)
	clock.ticks += 500
	t.check(not started(a) and active(a) == 0, "ZE viewing and pointer motion do not start")
	events.activity(a, Action.RULER)
	clock.ticks += 600_000
	t.check(started(a) and active(a) == 600_000, "ZE ruler starts and long thinking counts")
	# Overlapping reasons release only together, in either order.
	events.apply(a, true, {Block.PLAYER_HELP: true})
	clock.ticks += 100
	events.apply(a, true, {Block.PLAYER_HELP: true, Block.FOCUS: true})
	clock.ticks += 100
	events.apply(a, true, {Block.FOCUS: true})
	clock.ticks += 100
	t.check(active(a) == 600_000, "ZE help and focus overlap without early resume")
	events.apply(a, true, {})
	clock.ticks += 40
	t.check(active(a) == 600_040, "ZE resume after both reasons")
	# A model pause survives a page update that does not concern it.
	a.timing.set_blocked(Block.HELP_PENDING, true)
	events.apply(a, true, {Block.SETTINGS: true})
	events.apply(a, true, {})
	clock.ticks += 10
	t.check(active(a) == 600_040, "ZE foreign model reason untouched")
	a.timing.set_blocked(Block.HELP_PENDING, false)
	# Switching the sheet pauses the old one; its reasons stay with it.
	var b := bound(clock, "sheet-b")
	events.apply(b, true, {Block.FOCUS: false})
	clock.ticks += 1000
	t.check(active(a) == 600_040 and not started(b) and active(b) == 0, "ZE sheet switch pauses old and leaves new unstarted")
	events.activity(a, Action.ZOOM)
	events.activity(b, Action.ZOOM)
	clock.ticks += 5
	t.check(active(a) == 600_040 and started(b) and active(b) == 5, "ZE only the active sheet takes actions")
	events.apply(a, true, {})
	clock.ticks += 7
	t.check(active(a) == 600_047 and active(b) == 5, "ZE returning sheet continues, other pauses")
	# A replaced clock (new attempt) receives the complete current state.
	events.apply(a, true, {Block.CATALOG: true})
	a.start_attempt(SPACE)
	t.check(a.timing == null and a.bind_time("guest", Timing.Origin.FRESH, clock), "ZE new attempt clock")
	events.apply(a, true, {Block.CATALOG: true})
	events.activity(a, Action.COLOR)
	t.check(not started(a), "ZE replaced clock inherits the current pause")
	events.apply(a, true, {})
	events.activity(a, Action.COLOR)
	clock.ticks += 3
	t.check(active(a) == 3, "ZE colour starts the new attempt without old time")
	# Profile change pauses the tracked session with PROFILE.
	events.leave(Block.PROFILE)
	clock.ticks += 50
	events.activity(a, Action.CELL)
	t.check(active(a) == 3, "ZE profile change pauses")
	events.apply(a, true, {})
	clock.ticks += 2
	t.check(active(a) == 5, "ZE rebinding clears the profile pause")
	# v5 sessions have no clock: all calls are inert.
	var legacy := Cases.fresh()
	events.apply(legacy, true, {})
	events.activity(legacy, Action.ZOOM)
	t.check(legacy.timing == null, "ZE v5 session stays without clock")
	clock.ticks += 9
	t.check(active(a) == 5, "ZE detached by a v5 sheet")
	events.apply(null, false, {})

static func frames(r: SceneTree, count: int = 3) -> void:
	for _i: int in range(count):
		await r.process_frame

## Settle a pending book motion as an immediate target and wait for the
## release barrier and the destination page.
static func settle(r: SceneTree) -> void:
	var app: Control = r.app
	var book: Node3D = app.book
	if book.state in [book.State.PREPARING, book.State.OPENING]: book.interrupt("focus")
	for _i: int in range(240):
		var moving: bool = book.state in [book.State.PREPARING, book.State.OPENING]
		var shown: bool = book.state != book.State.WORK or app.work.visible or app.ending.visible
		if not moving and not book.release_barrier and not app.presentation_locked and shown: break
		await r.process_frame
	await frames(r)

static func moving(r: SceneTree) -> bool:
	var book: Node3D = r.app.book
	return book.state in [book.State.PREPARING, book.State.OPENING]

static func pointer(r: SceneTree, point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	r.surface.push_input(motion, true)

static func button(r: SceneTree, point: Vector2, index: MouseButton, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = index
	event.pressed = down
	event.button_mask = (1 << (index - 1)) if down else 0
	r.surface.push_input(event, true)

static func cell_point(app: Control, cell: Vector2i) -> Vector2:
	var board: Control = app.board
	return board.global_position + board.view.origin + (Vector2(cell) + Vector2(0.5, 0.5)) * board.view.cell_size

static func inventory(root: String) -> Dictionary:
	var files := {}
	for name: String in DirAccess.get_files_at(root):
		files[name] = FileAccess.get_sha256(root.path_join(name))
	for name: String in DirAccess.get_directories_at(root):
		files[name] = inventory(root.path_join(name))
	return files

## native.catalog.information: the real book with an isolated v6 guest.
static func book(r: SceneTree) -> void:
	await r.new_app(StepContent)
	var app: Control = r.app
	var book: Node3D = app.book
	var clock := Clock.new()
	var guest := Guest.new()
	guest.clock = clock
	r.check(guest.open_guest(SPACE, true, null, true), "ZE isolated v6 guest opens")
	# The page binds fresh v6 sheets once with its clock source.
	app.time_clock = clock
	app.rebind_profile(guest)
	await frames(r)
	var a: Session = app.sessions[0]
	# The smallest other sheet keeps a zoom step free at any earlier UI scale.
	var b: Session = app.sessions[1]
	for s: Session in app.sessions.slice(1):
		if s.player.width * s.player.height < b.player.width * b.player.height: b = s
	r.check(a.timing != null and b.timing != null and not started(a) and not started(b), "ZE book sessions carry fresh v6 clocks")
	# Opening, the book animation, viewing and pointer motion start nothing.
	r.check(book.request_open(str(a.definition.id)) and moving(r), "ZE book opening animates")
	for x: int in range(5):
		pointer(r, Vector2(400 + x * 120, 500))
		clock.ticks += 300
		await r.process_frame
	app.board.time_action.emit(Action.ZOOM)
	r.check(not started(a), "ZE no start during the book animation, also for an action")
	await settle(r)
	r.check(book.state == book.State.WORK and app.work.visible and app.session == a, "ZE sheet open after the animation")
	for y: int in range(4):
		pointer(r, cell_point(app, Vector2i(y, y)))
		clock.ticks += 15_000
		await r.process_frame
	r.check(not started(a) and active(a) == 0, "ZE viewing with pointer motion does not start")
	# The ruler alone starts; long thinking keeps counting.
	var point := cell_point(app, Vector2i(1, 1))
	button(r, point, MOUSE_BUTTON_MIDDLE, true)
	button(r, point, MOUSE_BUTTON_MIDDLE, false)
	await frames(r)
	r.check(started(a) and active(a) == 0, "ZE ruler alone starts at zero")
	clock.ticks += 1_200_000
	await frames(r)
	r.check(active(a) == 1_200_000, "ZE twenty minutes of thinking count")
	# The page coordinator publishes the thinking time, never as a move.
	r.check(a.player.history.is_empty() and a.slot_generation > 0, "ZE a started clock writes no move")
	# Player help, then settings, both pause. Focus is lost on the
	# information page and the page closes first: resume only after both.
	app.show_information("help")
	r.check(moving(r), "ZE information entry animates")
	clock.ticks += 2_000
	await settle(r)
	r.check(app.information.visible and app.information_section == "help", "ZE player help visible")
	clock.ticks += 3_000
	await frames(r)
	r.check(active(a) == 1_200_000, "ZE transition and player help pause")
	app.show_information("settings")
	await settle(r)
	clock.ticks += 4_000
	await frames(r)
	r.check(app.information_section == "settings" and active(a) == 1_200_000, "ZE settings pause separately")
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	app.return_to_work()
	await settle(r)
	r.check(app.work.visible and not app.information.visible, "ZE return to the sheet")
	clock.ticks += 5_000
	await frames(r)
	r.check(active(a) == 1_200_000, "ZE focus loss still pauses after the page closed")
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	clock.ticks += 7
	await frames(r)
	r.check(active(a) == 1_200_007, "ZE resume after both reasons, exact milliseconds")
	app.window_minimized = true
	app.sync_attempt_time()
	clock.ticks += 1_000
	app.window_minimized = false
	app.web_hidden = true
	app.sync_attempt_time()
	clock.ticks += 1_000
	app.web_hidden = false
	app.sync_attempt_time()
	r.check(active(a) == 1_200_007, "ZE minimizing and a hidden tab pause")
	# Return to the catalog, then open another sheet.
	r.check(book.request_return() and moving(r), "ZE return animates")
	clock.ticks += 2_000
	await settle(r)
	r.check(app.album.visible, "ZE catalog visible")
	clock.ticks += 3_000
	await frames(r)
	r.check(active(a) == 1_200_007, "ZE catalog pauses")
	r.check(book.request_open(str(b.definition.id)), "ZE open second sheet")
	await settle(r)
	clock.ticks += 9_000
	await frames(r)
	r.check(app.session == b and active(a) == 1_200_007 and not started(b) and active(b) == 0,
		"ZE sheet switch pauses the old sheet and leaves the new one unstarted")
	# Zoom alone starts.
	var zoom: Button = app.actions["minus"] if not app.actions["minus"].disabled else app.actions["plus"]
	r.check(not zoom.disabled, "ZE a zoom step is available")
	var zoom_before: int = app.board.capture_view().zoom
	r.click(zoom)
	await frames(r)
	r.check(app.board.capture_view().zoom != zoom_before and started(b), "ZE zoom alone starts")
	clock.ticks += 2_500
	await frames(r)
	r.check(active(b) == 2_500 and active(a) == 1_200_007, "ZE only the open sheet counts")
	# Undo and redo do not change elapsed time.
	var cell := cell_point(app, Vector2i(0, 0))
	button(r, cell, MOUSE_BUTTON_LEFT, true)
	button(r, cell, MOUSE_BUTTON_LEFT, false)
	await frames(r)
	var edited := active(b)
	app._undo()
	app._redo()
	r.check(b.player.history.size() == 1 and active(b) == edited, "ZE undo and redo keep elapsed time")
	# A started sheet resumes only after the transition.
	r.check(book.request_return(), "ZE leave second sheet")
	await settle(r)
	r.check(book.request_open(str(a.definition.id)) and moving(r), "ZE reopen started sheet")
	clock.ticks += 4_000
	await r.process_frame
	r.check(active(a) == 1_200_007, "ZE no time during the reopening animation")
	await settle(r)
	clock.ticks += 1_000
	await frames(r)
	r.check(active(a) == 1_201_007 and active(b) == edited, "ZE started sheet resumes after the transition")
	# A solved sheet stops at the solution and never counts again.
	Archive.solve(a)
	r.check(a.completed and a.time_records().size() == 1, "ZE completion record")
	var record: Dictionary = a.time_records()[0]
	clock.ticks += 6_000
	await frames(r)
	r.check(book.request_return(), "ZE leave solved sheet")
	await settle(r)
	r.check(book.request_open(str(a.definition.id)), "ZE reopen solved sheet")
	await settle(r)
	clock.ticks += 8_000
	await frames(r)
	r.check(app.ending.visible and a.timing.checkpoint().is_empty() and a.time_records() == [record]
		and record.active_ms == 1_201_007, "ZE reopened solved sheet does not count")
	r.check(book.request_return(), "ZE leave reopened solved sheet")
	await settle(r)
	await v5_unchanged(r)

## The v5 player: same page events, no clock and no changed profile bytes.
static func v5_unchanged(r: SceneTree) -> void:
	var app: Control = r.app
	var book: Node3D = app.book
	var guest := Guest.new()
	guest.area = "time-events/v5"
	r.check(guest.open_guest(SPACE, true, null, false), "ZE v5 guest opens")
	app.rebind_profile(guest)
	await frames(r)
	var a: Session = app.sessions[0]
	r.check(a.timing == null, "ZE v5 session has no clock")
	# Write one regular slot first, so the comparison covers slot, journal and marker.
	r.check(book.request_open(str(a.definition.id)), "ZE v5 open")
	await settle(r)
	var cell := cell_point(app, Vector2i(0, 0))
	button(r, cell, MOUSE_BUTTON_LEFT, true)
	button(r, cell, MOUSE_BUTTON_LEFT, false)
	await frames(r)
	r.check(book.request_return(), "ZE v5 return")
	await settle(r)
	var before := inventory(guest._root)
	r.check(not before.is_empty() and FileAccess.file_exists(guest._recent.path), "ZE v5 slot, journal and marker exist")
	r.check(book.request_open(str(a.definition.id)), "ZE v5 reopen")
	for x: int in range(3): pointer(r, Vector2(500 + x * 90, 420))
	await settle(r)
	pointer(r, cell_point(app, Vector2i(2, 2)))
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	app.show_information("help")
	await settle(r)
	app.show_information("settings")
	await settle(r)
	app.return_to_work()
	await settle(r)
	app.window_minimized = true
	app.sync_attempt_time()
	app.window_minimized = false
	app.sync_attempt_time()
	r.check(book.request_return(), "ZE v5 final return")
	await settle(r)
	r.check(a.timing == null and inventory(guest._root) == before, "ZE v5 slot, journal and marker bytes unchanged")
