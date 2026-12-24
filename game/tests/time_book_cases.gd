extends RefCounted
## ZEIT-BUCHSICHERUNG-A: the real book saves an isolated v6 attempt through
## one page writer. Injected clock, real files, no real waiting.
const E = preload("res://tests/time_event_cases.gd")
const Help = preload("res://tests/timed_help_cases.gd")
const Sync = preload("res://tests/sync_cases.gd")
const Archive = preload("res://tests/time_archive_store_cases.gd")
const Profile = preload("res://model/account_profile.gd")
const Session = preload("res://model/session.gd")
const Saving = preload("res://model/time_saving.gd")
const Status = Saving.Status
const Clock = E.Clock
const SPACE := "precampaign-v1"
const HOST := Sync.HOST + "/book"

class Local extends Profile:
	var area := "time-book/guest"

	func _profile_base() -> String:
		return "user://" + area

static func open(p: Profile, guest: bool, create: bool, adapter: RefCounted = null) -> bool:
	if guest: return p.open_guest(SPACE, create, adapter, true)
	return p.open_space(SPACE, HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, create, adapter, true)

static func local(area: String) -> Local:
	var p := Local.new()
	p.area = area
	return p

static func bind_app(r: SceneTree, p: Profile, clock: Clock) -> void:
	r.app.time_clock = clock
	r.app.rebind_profile(p)
	await E.frames(r)

static func ruler(r: SceneTree) -> void:
	var point := E.cell_point(r.app, Vector2i(1, 1))
	E.button(r, point, MOUSE_BUTTON_MIDDLE, true)
	E.button(r, point, MOUSE_BUTTON_MIDDLE, false)
	await E.frames(r)

static func cell(r: SceneTree, at: Vector2i) -> void:
	var point := E.cell_point(r.app, at)
	E.button(r, point, MOUSE_BUTTON_LEFT, true)
	E.button(r, point, MOUSE_BUTTON_LEFT, false)
	await E.frames(r)

static func open_sheet(r: SceneTree, s: Session) -> bool:
	var ok: bool = r.app.book.request_open(str(s.definition.id))
	await E.settle(r)
	return ok and r.app.session == s and (r.app.work.visible or r.app.ending.visible)

static func leave_sheet(r: SceneTree) -> bool:
	# The completion animation would refuse the return; end it like a click.
	if r.app.reveal_view.active: r.app.reveal_view.finish()
	var ok: bool = r.app.book.request_return()
	await E.settle(r)
	return ok and r.app.album.visible

static func archives(p: Profile) -> PackedStringArray:
	var directory := p._root.path_join("time-archives")
	return DirAccess.get_files_at(directory) if DirAccess.dir_exists_absolute(directory) else PackedStringArray()

static func local_generation(p: Profile) -> int:
	return int(p.status().get("local", -1))

## Commit the remaining solution through the page's commit path.
static func solve(r: SceneTree) -> void:
	Archive.solve(r.app.session)
	r.app._on_commit()
	await E.frames(r)

static func smallest(sessions: Array, except: Session) -> Session:
	var best: Session
	for s: Session in sessions:
		if s != except and (best == null or s.player.cells.size() < best.player.cells.size()): best = s
	return best

static func run(r: SceneTree) -> void:
	await periodic(r)
	await quit_retry(r)
	await profile_switch(r)
	await leave_hold(r)
	await hide_return(r)
	await account(r)
	await r.new_app(E.StepContent)
	await preload("res://tests/time_transition_cases.gd").book(r, r.app)

## Guest with deferred confirmations: viewing, the first threshold, a pause
## during an open ticket, a second blocker and exactly one follow-up. A new
## instance reads the paused value; the loaded clock completes at 40 000 ms.
static func periodic(r: SceneTree) -> void:
	await r.new_app(E.StepContent)
	var app: Control = r.app
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var p := local("time-book/periodic")
	r.check(open(p, true, true, adapter), "TB isolated v6 guest")
	await bind_app(r, p, clock)
	var a: Session = app.sessions[0]
	r.check(a.timing != null and not E.started(a) and app.time_writer != null and app.time_writer._session == a,
		"TB fresh sheet gets a fresh clock and the one writer")
	r.check(await open_sheet(r, a), "TB open fresh sheet")
	clock.ticks += 120_000
	await E.frames(r)
	r.check(not E.started(a) and p.status().slots.is_empty() and archives(p).is_empty()
		and adapter.deliveries.is_empty(), "TB viewing alone creates no file")
	await ruler(r)
	r.check(E.started(a) and E.active(a) == 0 and a.player.history.is_empty(), "TB ruler starts without a move")
	clock.ticks += 29_999
	await E.frames(r)
	r.check(a.slot_generation == 0 and adapter.deliveries.is_empty(), "TB nothing at 29 999 ms")
	clock.ticks += 1
	await E.frames(r)
	r.check(a.slot_generation == 1 and adapter.deliveries.size() == 1 and app.time_writer.status() == Status.PENDING
		and p._time_bases[a.definition.id].active_ms == 30_000, "TB one publication at 30 000 ms")
	clock.ticks += 2_345
	await E.frames(r)
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	clock.ticks += 5_000
	await E.frames(r)
	r.check(E.active(a) == 32_345 and adapter.deliveries.size() == 1, "TB pause at 32 345 ms waits for the open ticket")
	app.window_minimized = true
	app.sync_attempt_time()
	await E.frames(r)
	r.check(adapter.deliveries.size() == 1 and a.slot_generation == 1, "TB second blocker adds no generation")
	r.check(not app._flush_current() and app.album.visible == false, "TB navigation refused while pending")
	Help.reply(adapter.deliveries[0], true)
	await E.frames(r)
	r.check(a.slot_generation == 2 and adapter.deliveries.size() == 2, "TB exactly one follow-up after confirmation")
	Help.reply(adapter.deliveries[1], true)
	clock.ticks += 50_000
	await E.frames(r, 5)
	r.check(adapter.deliveries.size() == 2 and local_generation(p) == 2 and app.time_writer.status() == Status.CONFIRMED
		and E.active(a) == 32_345, "TB no further generation while paused")
	var reader := local(p.area)
	r.check(open(reader, true, false), "TB second profile instance")
	var restored := reader.new_session(a.definition, {}, clock)
	r.check(restored != null and restored.timing.checkpoint().active_ms == 32_345 and restored.slot_generation == 2
		and restored.view_state.center == a.view_state.center and int(restored.view_state.zoom) == int(a.view_state.zoom)
		and restored.player.history.is_empty(),
		"TB new instance reads 32 345 ms with the final view")
	r.check(reader.recent_record().is_empty() and reader.status().entries.is_empty(), "TB time alone sets no marker and no queue")
	# Continue on a fresh instance: the loaded clock resumes after the opening.
	app.window_minimized = false
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	var q := local(p.area)
	r.check(open(q, true, false), "TB reopen guest")
	await bind_app(r, q, clock)
	r.check(app.time_retiring.is_empty(), "TB confirmed writer detaches on the profile switch")
	var la: Session = app.sessions[0]
	r.check(E.started(la) and E.active(la) == 32_345 and la.slot_generation == 2, "TB loaded clock taken over")
	r.check(await open_sheet(r, la), "TB open loaded sheet")
	clock.ticks += 7_655
	await E.frames(r)
	r.check(E.active(la) == 40_000, "TB resumed after the transition")
	await solve(r)
	r.check(la.completed and la.slot_generation == 3 and local_generation(q) == 3, "TB completion saved at once")
	clock.ticks += 10_000
	await E.frames(r, 5)
	r.check(local_generation(q) == 3, "TB frozen completion needs no further save")
	r.check(await leave_sheet(r) and local_generation(q) == 3, "TB leaving a solved sheet writes nothing")
	var final := local(p.area)
	r.check(open(final, true, false), "TB restart after completion")
	var done := final.new_session(a.definition, {}, clock)
	var records := done.time_records() if done != null else []
	r.check(done != null and done.completed and records.size() == 1 and records[0].active_ms == 40_000
		and records[0].stars == 3 and final.recent_record().is_empty(), "TB one completion with exactly 40 000 ms")

## A refused quit keeps every other blocker. A failed ticket is retried on
## its own generation; a late duplicate callback changes nothing.
static func quit_retry(r: SceneTree) -> void:
	await r.new_app(E.StepContent)
	var app: Control = r.app
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var p := local("time-book/quit")
	r.check(open(p, true, true, adapter), "TB quit guest")
	await bind_app(r, p, clock)
	var a: Session = app.sessions[0]
	r.check(await open_sheet(r, a), "TB quit sheet open")
	await ruler(r)
	clock.ticks += 31_000
	await E.frames(r)
	r.check(a.slot_generation == 1 and adapter.deliveries.size() == 1, "TB ticket outstanding")
	clock.ticks += 2_000
	await E.frames(r)
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	app.quit_after_flush()
	clock.ticks += 4_000
	await E.frames(r)
	r.check(not app.time_closing and E.active(a) == 33_000 and adapter.deliveries.size() == 1,
		"TB pending quit refused, FOCUS kept")
	Help.reply(adapter.deliveries[0], false)
	await E.frames(r, 5)
	r.check(app.time_writer.status() == Status.FAILED and adapter.deliveries.size() == 1, "TB failed ticket, no write loop")
	app.window_minimized = true
	app.quit_after_flush()
	await E.frames(r)
	r.check(not app.time_closing and adapter.deliveries.size() == 1, "TB failed quit refused with a further blocker")
	app.account_profile.retry_local()
	await E.frames(r)
	r.check(adapter.deliveries.size() == 2 and adapter.deliveries[1][0].local == 1, "TB retry on the same generation")
	Help.reply(adapter.deliveries[0], true)
	await E.frames(r)
	r.check(app.time_writer.status() == Status.PENDING and adapter.deliveries.size() == 2 and a.slot_generation == 1,
		"TB late callback ignored")
	Help.reply(adapter.deliveries[1], true)
	await E.frames(r)
	r.check(a.slot_generation == 2 and adapter.deliveries.size() == 3, "TB one follow-up after the retry")
	Help.reply(adapter.deliveries[2], true)
	await E.frames(r)
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	clock.ticks += 1_000
	await E.frames(r)
	r.check(E.active(a) == 33_000, "TB minimized still pauses")
	app.window_minimized = false
	app.sync_attempt_time()
	clock.ticks += 500
	await E.frames(r)
	r.check(E.active(a) == 33_500 and local_generation(p) == 2 and app.time_writer.status() == Status.CONFIRMED,
		"TB counts again only on a usable sheet")
	p._adapter = p._journal
	r.check(await leave_sheet(r) and local_generation(p) == 3, "TB leaving saves the remainder once")

## A profile switch waits for its open confirmation. A switch forced past
## the page keeps the old writer serving its own ticket.
static func profile_switch(r: SceneTree) -> void:
	await r.new_app(E.StepContent)
	var app: Control = r.app
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var p := local("time-book/switch-old")
	r.check(open(p, true, true, adapter), "TB switch guest")
	await bind_app(r, p, clock)
	var a: Session = app.sessions[0]
	r.check(await open_sheet(r, a), "TB switch sheet open")
	await ruler(r)
	clock.ticks += 30_000
	await E.frames(r)
	r.check(adapter.deliveries.size() == 1 and not app._flush_current(), "TB switch refused while confirmation open")
	clock.ticks += 1_000
	await E.frames(r)
	r.check(E.active(a) == 31_000, "TB refused switch counts on")
	var other := local("time-book/switch-new")
	r.check(open(other, true, true), "TB second guest")
	await bind_app(r, other, clock)
	var fresh: Session = app.sessions[0]
	r.check(app.time_retiring.size() == 1 and app.time_writer != null and app.time_writer._session == fresh
		and not E.started(fresh), "TB old writer retires, new profile binds its own")
	Help.reply(adapter.deliveries[0], true)
	await E.frames(r)
	r.check(adapter.deliveries.size() == 2 and local_generation(p) == 2, "TB old writer publishes its paused state")
	Help.reply(adapter.deliveries[1], true)
	Help.reply(adapter.deliveries[0], true)
	await E.frames(r)
	var reader := local(p.area)
	r.check(app.time_retiring.is_empty() and open(reader, true, false)
		and reader.new_session(a.definition, {}, clock).timing.checkpoint().active_ms == 31_000,
		"TB old profile holds 31 000 ms")
	r.check(other.status().slots.is_empty() and archives(other).is_empty() and not E.started(fresh),
		"TB new profile untouched by the old tickets")

## Web-like deferred confirmation of the boundary's own publication. The
## refused return keeps its stop past the confirmation, so the repetition
## finds no change and passes without another write. A sheet edit ends the
## hold and the clock counts again.
static func leave_hold(r: SceneTree) -> void:
	await r.new_app(E.StepContent)
	var app: Control = r.app
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var p := local("time-book/leave-hold")
	r.check(open(p, true, true, adapter), "TB hold guest")
	await bind_app(r, p, clock)
	var a: Session = app.sessions[0]
	r.check(await open_sheet(r, a), "TB hold sheet open")
	await ruler(r)
	clock.ticks += 5_000
	await E.frames(r)
	r.check(adapter.deliveries.is_empty() and not await leave_sheet(r) and app.time_hold
		and adapter.deliveries.size() == 1 and E.active(a) == 5_000, "TB return publishes and is refused while pending")
	clock.ticks += 10_000
	await E.frames(r)
	Help.reply(adapter.deliveries[0], true)
	clock.ticks += 10_000
	await E.frames(r)
	r.check(app.time_hold and E.active(a) == 5_000 and adapter.deliveries.size() == 1
		and app.time_writer.status() == Status.CONFIRMED, "TB refused return keeps its stop past the confirmation")
	r.check(await leave_sheet(r) and adapter.deliveries.size() == 1 and not app.time_hold and E.active(a) == 5_000,
		"TB repeated return passes without another write")
	r.check(await open_sheet(r, a), "TB hold sheet reopened")
	clock.ticks += 3_000
	await E.frames(r)
	r.check(not await leave_sheet(r) and app.time_hold and adapter.deliveries.size() == 2 and E.active(a) == 8_000,
		"TB second return refused while its publication is pending")
	await cell(r, Vector2i(0, 0))
	clock.ticks += 2_000
	await E.frames(r)
	r.check(not app.time_hold and E.active(a) == 10_000, "TB sheet edit ends the hold and the clock counts again")
	var replied := await drain(r, adapter, 1)
	var left := await leave_sheet(r)
	if not left:
		replied = await drain(r, adapter, replied)
		left = await leave_sheet(r)
	await drain(r, adapter, replied)
	r.check(left and app.album.visible, "TB hold sheet leaves after the edit is saved")

## ZS-B2: a hidden tab's lifecycle flush ends PENDING like a refused return,
## but holds no stop. After the confirmation and the tab's return the clock
## counts without any input; the frame hook's visibility reset is simulated.
static func hide_return(r: SceneTree) -> void:
	await r.new_app(E.StepContent)
	var app: Control = r.app
	var clock := Clock.new()
	var adapter := Sync.Deferred.new()
	var p := local("time-book/hide-return")
	r.check(open(p, true, true, adapter), "TB hide guest")
	await bind_app(r, p, clock)
	var a: Session = app.sessions[0]
	r.check(await open_sheet(r, a), "TB hide sheet open")
	await ruler(r)
	clock.ticks += 5_000
	await E.frames(r)
	app._web_lifecycle([])
	app.web_hidden = true
	app.sync_attempt_time()
	r.check(adapter.deliveries.size() == 1 and app.time_writer.status() == Status.PENDING and not app.time_hold
		and not app.time_handover and E.active(a) == 5_000, "TB hide flush publishes PENDING without a hold")
	clock.ticks += 10_000
	await E.frames(r)
	Help.reply(adapter.deliveries[0], true)
	await E.frames(r)
	r.check(E.active(a) == 5_000 and app.time_writer.status() == Status.CONFIRMED, "TB hidden tab counts nothing")
	app.web_hidden = false
	app.sync_attempt_time()
	clock.ticks += 7_000
	await E.frames(r)
	r.check(not app.time_hold and E.active(a) == 12_000 and app.work.visible,
		"TB visible tab counts again without input")
	var replied := await drain(r, adapter, 1)
	var left := await leave_sheet(r)
	if not left:
		replied = await drain(r, adapter, replied)
		left = await leave_sheet(r)
	await drain(r, adapter, replied)
	r.check(left and app.album.visible, "TB hide sheet leaves after its time is saved")

## Confirm every delivery from index on, including follow-ups they cause.
static func drain(r: SceneTree, adapter: RefCounted, index: int) -> int:
	while index < adapter.deliveries.size():
		Help.reply(adapter.deliveries[index], true)
		index += 1
		await E.frames(r)
	return index

## Synthetic account with immediate confirmation: edits, marker and queue,
## time alone, undo and redo, help, a card attempt change, completion after
## undo and a read-only recovered Backup.
static func account(r: SceneTree) -> void:
	await r.new_app(E.StepContent)
	var app: Control = r.app
	var clock := Clock.new()
	var p := local("time-book/account")
	r.check(open(p, false, true), "TB synthetic v6 account")
	await bind_app(r, p, clock)
	var a: Session = app.sessions[0]
	var b := smallest(app.sessions, a)
	var bid := str(b.definition.id)
	r.check(await open_sheet(r, b), "TB account sheet open")
	await cell(r, Vector2i(0, 0))
	r.check(b.slot_generation == 1 and b.player.history.size() == 1 and p.recent_record().get("id") == bid
		and p.status().entries.size() == 1, "TB edit saves once with marker and queue")
	var queue: Dictionary = p.status().entries.duplicate(true)
	var marker := FileAccess.get_file_as_bytes(p._recent.path)
	clock.ticks += 30_000
	await E.frames(r)
	# ZEIT-SYNC-B: time alone queues the newer time in place of the older upload.
	var entries: Dictionary = p.status().entries
	r.check(b.slot_generation == 2 and entries.keys() == ["2"] and entries["2"].value == queue.values()[0].value
		and int(entries["2"].attempt_time.active_ms) > int(queue.values()[0].attempt_time.active_ms)
		and FileAccess.get_file_as_bytes(p._recent.path) == marker, "TB time alone keeps marker and queues only the new time")
	app._undo()
	await E.frames(r)
	r.check(b.slot_generation == 3 and b.player.cursor == 0, "TB undo saves through the writer")
	app._redo()
	await E.frames(r)
	r.check(b.slot_generation == 4 and b.player.cursor == 1 and local_generation(p) == 4, "TB redo saves through the writer")
	clock.ticks += 12_000
	app._request_help("check")
	await E.frames(r)
	r.check(not app.help_pending() and b.slot_generation == 5 and b.help_count == 1
		and p._time_bases[bid].active_ms == E.active(b), "TB help ticket covers the elapsed time")
	clock.ticks += 29_999
	await E.frames(r)
	r.check(local_generation(p) == 5, "TB help is the new basis")
	r.check(await leave_sheet(r) and local_generation(p) == 6, "TB leaving publishes once")
	r.check(await open_sheet(r, a), "TB second sheet open")
	await cell(r, Vector2i(0, 0))
	r.check(await leave_sheet(r) and app.session == a and local_generation(p) == 7, "TB second sheet saved once")
	# Album card of the other sheet: the one writer moves there and back.
	var old_attempt := b.attempt_id
	app.reset_id = bid
	app._reset_selected()
	await E.frames(r)
	r.check(b.attempt_id != old_attempt and not E.started(b) and b.player.history.is_empty()
		and local_generation(p) == 8 and app.time_writer._session == a, "TB card attempt change, writer back on the active sheet")
	clock.ticks += 60_000
	await E.frames(r)
	r.check(local_generation(p) == 8, "TB no old due time carried over")
	# Completion after an undo, frozen and saved at once.
	r.check(await open_sheet(r, b), "TB reopen new attempt")
	var empty := -1
	for i: int in b.player.cells.size():
		if b.player.cells[i] == -1 and b.reveal_value(i) == 0 and int(b.definition.solution[i / b.player.width][i % b.player.width]) == 0:
			empty = i
			break
	r.check(empty >= 0, "TB fixture has an empty cell")
	await cell(r, Vector2i(empty % b.player.width, empty / b.player.width))
	r.check(E.started(b) and b.player.history.size() == 1 and local_generation(p) == 9, "TB wrong cell saved")
	app._undo()
	await E.frames(r)
	r.check(local_generation(p) == 10 and not b.completed, "TB undo saved")
	clock.ticks += 4_000
	var at := E.active(b)
	await solve(r)
	var records := b.time_records()
	r.check(b.completed and local_generation(p) == 11 and records.size() == 1 and at == 4_000
		and records[0].active_ms == at, "TB completion after undo frozen and saved once")
	r.check(await leave_sheet(r) and local_generation(p) == 11, "TB solved sheet leaves without a save")
	# Read-only Backup: no writer and no write after the Primary vanished.
	var key: String = p._store.key_for_definition(bid)
	r.check(DirAccess.remove_absolute(p._store.path_for(key)) == OK, "TB simulate lost Primary")
	var recovered := local(p.area)
	r.check(open(recovered, false, false), "TB reopen account")
	await bind_app(r, recovered, clock)
	var rb: Session = app.sessions[app.session_indices[bid]]
	r.check(app.slot_status[app.session_indices[bid]] == "recovered" and not app._time_eligible(rb), "TB recovered Backup is read-only")
	var files := E.inventory(recovered._root)
	r.check(await open_sheet(r, rb), "TB open recovered sheet")
	clock.ticks += 90_000
	await E.frames(r)
	r.check(await leave_sheet(r) and E.inventory(recovered._root) == files, "TB recovered sheet writes nothing")
	# The loaded account sheet keeps its clock and its own periodic save.
	var ra: Session = app.sessions[app.session_indices[str(a.definition.id)]]
	var generation := local_generation(recovered)
	r.check(app._time_eligible(ra) and E.started(ra) and await open_sheet(r, ra), "TB loaded account sheet")
	var loaded_ms := E.active(ra)
	clock.ticks += 30_000
	await E.frames(r)
	r.check(local_generation(recovered) == generation + 1 and recovered._time_bases[str(a.definition.id)].active_ms == loaded_ms + 30_000,
		"TB loaded account clock publishes at its threshold")
	r.check(await leave_sheet(r) and local_generation(recovered) == generation + 1, "TB unchanged pause adds nothing")
