extends RefCounted
## ZEIT-UEBERGANG-B: an attempt whose own time did not start from the service's
## state sends no time before it has read that state, and then counts it exactly
## once. Isolated roots, an injected clock and a small model of the service: the
## rules of protocol v4 that matter here, no network.
const Hard = preload("res://tests/time_hardening_cases.gd")
const J = Hard.J
const Profile = Hard.Profile
const Session = Hard.Session
const Protocol = Hard.Protocol
const Timing = Hard.Timing
const Sync = Hard.Sync
const Clock = Hard.Clock
const TimeSync = Hard.TimeSync
const MINUTE := Hard.MINUTE
const SPACE := Hard.SPACE

## One sheet of the service. A v3 write keeps the time, an applied v4 snapshot
## replaces the open time, a completion is booked once and is final.
class Service extends RefCounted:
	var revision := 0
	var save: Variant = null
	var times := {}
	var booked := {}
	var receipts := {}
	var applied := 0

	func effective(attempt: String) -> Variant:
		if not booked.has(attempt): return times.get(attempt)
		var item: Dictionary = booked[attempt]
		return {"attempt_id": attempt, "status": "measured", "started": true, "incomplete": item.incomplete,
			"start_unix": item.start_unix, "active_ms": item.active_ms, "end_unix": item.end_unix}

	## The same request again returns its stored receipt.
	func post(request: Dictionary) -> Dictionary:
		var hash := Protocol.request_hash(request)
		if not receipts.has(hash): receipts[hash] = _apply(request)
		return receipts[hash].duplicate(true)

	func _apply(request: Dictionary) -> Dictionary:
		var body: Dictionary = JSON.parse_string(request.body)
		var time: Variant = body.get("time")
		var v4 := time != null
		var code := "ok" if body.base_server_revision == revision else "conflict_saved"
		if v4 and time.status == "measured":
			var uses: Array = body.save.attempt.completion_uses.values()
			var offer := {"attempt_id": time.attempt_id, "definition_revision": body.save.definition_revision, "first_solution": booked.is_empty(),
				"incomplete": time.incomplete, "start_unix": time.start_unix, "active_ms": time.active_ms, "end_unix": time.end_unix,
				"checks": uses.count("check"), "reveals": uses.count("reveal"), "stars": Protocol.stars_for(uses.size())}
			if not booked.has(time.attempt_id): booked[time.attempt_id] = offer
			elif ["incomplete", "start_unix", "active_ms", "end_unix"].any(func(key: String) -> bool: return offer[key] != booked[time.attempt_id][key]):
				code = "completion_conflict"
		if code == "ok":
			revision += 1
			save = body.save
			applied += 1
			if v4 and not booked.has(time.attempt_id): times[time.attempt_id] = time
		var candidate: Variant = Session.new_uuid() if code == "conflict_saved" else null
		var reply := Hard.v3_reply(request, code, revision, candidate)
		if v4:
			reply = TimeSync.timed_reply(request, code, revision, booked.get(time.attempt_id))
			reply.candidate_id = candidate
			if reply.has("achievement"): reply.achievement.time = effective(time.attempt_id)
		return {"status": 200 if code == "ok" else 409, "body": reply}

	## The GET answer as parsed JSON, or null for 404.
	func record(v4: bool = true) -> Variant:
		if revision == 0: return null
		var result := {"save": save, "validation": "progress_structure_checked", "progress_space": SPACE, "performance": save.performance,
			"puzzle_id": save.definition_id, "definition_revision": save.definition_revision, "server_revision": revision, "kind": "snapshot",
			"device_id": Sync.DEVICE, "device_name": "other", "updated_at": "2026-12-18T00:00:00Z"}
		if v4: result.merge({"time": effective(save.attempt.id), "completions": booked.values()})
		return JSON.parse_string(JSON.stringify(result))

static func run(t: SceneTree) -> void:
	var started := Time.get_ticks_msec()
	for waiting: bool in [true, false]:
		for solved: bool in [true, false]: migrated(t, waiting, solved)
	open_sheet(t)
	for reopen: bool in [true, false]: interrupted(t, reopen)
	lost_reply(t)
	equal_numbers(t)
	for solved: bool in [true, false]: newer_state(t, solved)
	already_booked(t)
	nothing_known(t)
	for more: bool in [true, false]:
		repaired(t, more)
		recovered(t, more)
	repaired_completion(t)
	for end: String in ["open", "solved-before", "solved-after"]:
		adopted_backup(t, 5, 0, end)
		adopted_backup(t, 12, 4, end)
	adopted_backup(t, 10, 0, "open")
	adopted_backup(t, 0, 0, "open")
	no_marks(t)
	load_states(t)
	print("TIME_TRANSITION_MS ", Time.get_ticks_msec() - started)

static func cell(s: Session, index: int) -> void:
	Hard.play(s, index, 0)

static func measure(s: Session, clock: Clock, minutes: int) -> void:
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += minutes * MINUTE
	s.timing.set_playable(false)

static func own(s: Session) -> Dictionary:
	return s.timing.checkpoint()

static func whole(state: Variant, minutes: int) -> bool:
	return state is Dictionary and state.get("active_ms") == minutes * MINUTE and state.incomplete and state.start_unix == null

## The book probe has no `fixture` of its own.
static func sheet() -> Dictionary:
	return Profile.Definition.load_fixture("t01")

## Device A: twenty measured minutes at the service.
static func first_device(t: SceneTree, area: String, service: Service, clock: Clock) -> Dictionary:
	var a := TimeSync.device("transition-" + area, TimeSync.SECOND_DEVICE)
	var s := a.new_session(sheet(), {}, clock)
	s.bind_time(s._time_profile, Timing.Origin.FRESH, clock)
	cell(s, 0)
	measure(s, clock, 20)
	t.check(a.save(s, s.view_state) == 1 and a.bind_checkpoint(TimeSync.checkpoint(TimeSync.SECOND_DEVICE), Sync.EPOCH), area + ": A saves")
	send(t, a, service, area)
	t.check(service.revision == 1 and service.times[s.attempt_id].active_ms == 20 * MINUTE, area + ": A uploads 20 minutes")
	return {"profile": a, "session": s}

## Device B holds A's state on v5, optionally with an unsent v5 edit, and migrates.
static func second_device(t: SceneTree, area: String, service: Service, waiting: bool) -> Profile:
	var old := Hard.profile("transition-" + area)
	t.check(J.open(old, false, true, null, false) and old.bind_checkpoint(Hard.v3_checkpoint(), Sync.EPOCH), area + ": v5 B")
	var s := old.new_session(sheet())
	t.check(old.accept_record(s, service.record(false)), area + ": B holds A's progress")
	if waiting:
		cell(s, 1)
		t.check(old.save(s, s.view_state) == 2 and old.status().entries.size() == 1, area + ": unsent v5 entry")
	var result := Hard.Migration.new().migrate(old)
	t.check(result == "migrated", area + ": " + result)
	return opened(t, area)

static func opened(t: SceneTree, area: String, service: Service = null) -> Profile:
	var p := Hard.profile("transition-" + area)
	t.check(J.open(p, false, false), area + ": v6 opens")
	if service == null: p.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH)
	else: p._checkpoint_seen = true
	return p

## Sends like the account client: first what may go, then one settled sheet.
## Returns the number of state reads that settled a time.
static func send(t: SceneTree, p: Profile, service: Service, label: String, live: Session = null, once: bool = false) -> int:
	var reads := 0
	for _round: int in 12:
		var request := p.resume_request()
		var held := p.held_times()
		if request.is_empty():
			for entry: Dictionary in p.status().entries.values():
				if entry.status == "pending" and held.all(func(row: Dictionary) -> bool: return row.id != entry.id):
					request = p.prepare(int(entry.local), int(entry.base_server_revision))
					if not request.is_empty(): break
		if not request.is_empty():
			var answer := service.post(request)
			t.check(p.receive(request, Sync.EPOCH, answer.status, answer.body), label + ": receipt")
			if once: return reads
		elif not held.is_empty():
			t.check(p.prepare(held[0].local, int(p.status().entries[str(held[0].local)].base_server_revision)).is_empty(), label + ": no time before the read")
			if not p.settle_time(held[0].id, service.record(), live): return -1
			reads += 1
		else: return reads
	return -1

static func adopts(t: SceneTree, device: Dictionary, service: Service, clock: Clock, label: String) -> Session:
	var a: Profile = device.profile
	t.check(a.accept_record(device.session, service.record(), clock), label + ": A adopts")
	return device.session

## A 20 minutes, B migrates and plays 10 offline: 30 on both devices and at the
## service, incomplete, with one booking if B solved before the read.
static func migrated(t: SceneTree, waiting: bool, solved: bool) -> void:
	var area := "migrated-%s-%s" % [waiting, solved]
	var service := Service.new()
	var clock := Clock.new()
	var a := first_device(t, area, service, clock)
	var b := second_device(t, area, service, waiting)
	var id: String = t.fixture.id
	var attempt: String = a.session.attempt_id
	t.check(b.status().time_basis == {attempt: {"id": id, "rule": "add", "free": 0}}, area + ": migrated attempt marked")
	var s := b.new_session(t.fixture, {}, clock)
	cell(s, 2)
	measure(s, clock, 4)
	t.check(b.save(s, s.view_state) > 0 and own(s).active_ms == 4 * MINUTE, area + ": offline play stays possible")
	# A restart before the first contact.
	b = opened(t, area)
	s = b.new_session(t.fixture, {}, clock)
	measure(s, clock, 6)
	if solved: J.Archive.solve(s)
	t.check(b.save(s, s.view_state) > 0, area + ": saved again")
	t.check(not b.confirm_equal(s, service.record()) and not b.held_times().is_empty(), area + ": entry waits")
	t.check(send(t, b, service, area, s) == 1 and b.status().entries.is_empty() and b.status().time_basis.is_empty(), area + ": settled once")
	t.check(whole(service.effective(attempt), 30), area + ": service 30 minutes")
	t.check(service.booked.size() == int(solved), area + ": bookings")
	for session: Session in [s, opened(t, area, service).new_session(t.fixture, {}, clock), adopts(t, a, service, clock, area)]:
		if solved: t.check(session._records.size() == 1 and whole(session._records[attempt], 30) and own(session).is_empty(), area + ": booked time on every device")
		else: t.check(whole(own(session), 30), area + ": 30 minutes on every device")
	t.check(opened(t, area, service).time_sweep_report().kept.is_empty(), area + ": replaced archives go")
	if solved:
		t.check(s._records[attempt].end_unix == service.booked[attempt].end_unix, area + ": local and booked completion agree")
		t.check(b.new_attempt(s) > 0 and b.status().time_basis.is_empty(), area + ": next attempt needs no read")
	else:
		cell(s, 3)
		measure(s, clock, 5)
		t.check(b.save(s, s.view_state) > 0 and send(t, b, service, area) == 0 and whole(service.effective(attempt), 35), area + ": then the ordinary way")

## The sheet is open and its clock runs while the time is settled.
static func open_sheet(t: SceneTree) -> void:
	var service := Service.new()
	var clock := Clock.new()
	first_device(t, "live", service, clock)
	var b := second_device(t, "live", service, false)
	var s := b.new_session(t.fixture, {}, clock)
	var writer: RefCounted = load("res://model/time_saving.gd").new()
	t.check(writer.bind(b, s), "live: writer")
	cell(s, 2)
	s.timing.set_playable(true)
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += 10 * MINUTE
	var timer := s.timing
	t.check(writer.save() == Hard.Status.CONFIRMED, "live: saved")
	clock.ticks += 10000
	t.check(send(t, b, service, "live", s) == 1, "live: settled")
	t.check(s.timing == timer and timer.running() and own(s).active_ms == 30 * MINUTE + 10000 and own(s).incomplete, "live: clock keeps running")
	t.check(writer.status() == Hard.Status.CONFIRMED and not writer.due(false), "live: nothing due from the settled time alone")
	clock.ticks += 20000
	t.check(writer.poll() == Hard.Status.CONFIRMED and b.status().entries.values().back().attempt_time.active_ms == 30 * MINUTE + 30000, "live: next interval saves the whole time")
	t.check(send(t, b, service, "live") == 0 and whole(service.effective(s.attempt_id).merged({"active_ms": 30 * MINUTE}, true), 30)
		and service.effective(s.attempt_id).active_ms == 30 * MINUTE + 30000, "live: uploaded")
	s.timing.set_playable(false)
	t.check(b.new_attempt(s) == 0 or writer.detach(), "live: writer ends")

## Stop before each write of the settlement: nothing half counted, the retry
## reaches the same result, in the process and after a restart.
static func interrupted(t: SceneTree, reopen: bool) -> void:
	var step := 0
	var done := false
	while not done and step < 8:
		step += 1
		var area := "stop-%s-%d" % [reopen, step]
		var service := Service.new()
		var clock := Clock.new()
		first_device(t, area, service, clock)
		var b := second_device(t, area, service, true)
		var s := b.new_session(t.fixture, {}, clock)
		cell(s, 2)
		measure(s, clock, 10)
		t.check(b.save(s, s.view_state) > 0, area + ": saved")
		var before := b.status()
		b._store.fail_step = "rebase+%d" % step
		done = send(t, b, service, area, s) == 1
		if not done: t.check(b.status() == before and own(s).active_ms == 10 * MINUTE and service.applied == 1, area + ": nothing changed")
		b._store.fail_step = ""
		if reopen:
			b = opened(t, area, service)
			s = b.new_session(t.fixture, {}, clock)
		t.check(send(t, b, service, area, s) == int(not done) and whole(own(s), 30) and whole(service.effective(s.attempt_id), 30), area + ": counted once")
		var last := opened(t, area, service)
		t.check(whole(own(last.new_session(t.fixture, {}, clock)), 30), area + ": counted once after a restart")
		var kept := 0
		for reason: String in last.time_sweep_report().kept.values(): kept += int(reason != "")
		t.check(kept == 0, area + ": replaced archives go")
	t.check(done and step == 4, "stop: all %d steps covered" % (step - 1))

## The upload was applied but its answer was lost: same bytes, same receipt.
static func lost_reply(t: SceneTree) -> void:
	var service := Service.new()
	var clock := Clock.new()
	first_device(t, "lost", service, clock)
	var b := second_device(t, "lost", service, false)
	var s := b.new_session(t.fixture, {}, clock)
	cell(s, 2)
	measure(s, clock, 10)
	t.check(b.save(s, s.view_state) > 0 and b.settle_time(t.fixture.id, service.record(), s), "lost: settled")
	t.check(not b.settle_time(t.fixture.id, service.record(), s) and whole(own(s), 30), "lost: no second settlement")
	var entry: Dictionary = b.status().entries.values()[0]
	var request := b.prepare(int(entry.local), int(entry.base_server_revision))
	service.post(request)
	b = opened(t, "lost", service)
	t.check(b.resume_request() == request and b.held_times().is_empty(), "lost: the same bytes wait")
	send(t, b, service, "lost")
	t.check(service.applied == 2 and whole(service.effective(s.attempt_id), 30) and b.status().entries.is_empty(), "lost: applied once")

## The own remainder looks exactly like the service's time. It is still added.
static func equal_numbers(t: SceneTree) -> void:
	var service := Service.new()
	var clock := Clock.new()
	var a := first_device(t, "equal", service, clock)
	var attempt: String = a.session.attempt_id
	service.times[attempt] = service.times[attempt].merged({"incomplete": true, "start_unix": null}, true)
	var b := second_device(t, "equal", service, false)
	var s := b.new_session(t.fixture, {}, clock)
	measure(s, clock, 20)
	t.check(b.save(s, s.view_state) > 0 and Protocol.integral(b.status().entries.values()[0].attempt_time) == Protocol.integral(service.times[attempt]), "equal: same numbers")
	t.check(not b.confirm_equal(s, service.record()) and b.held_times().size() == 1, "equal: proves nothing yet")
	t.check(send(t, b, service, "equal", s) == 1 and whole(own(s), 40) and whole(service.effective(attempt), 40), "equal: both parts count")

## Another device stored a newer version: the existing conflict path, no sum.
static func newer_state(t: SceneTree, solved: bool) -> void:
	var area := "newer-%s" % solved
	var service := Service.new()
	var clock := Clock.new()
	var a := first_device(t, area, service, clock)
	var b := second_device(t, area, service, false)
	var s := b.new_session(t.fixture, {}, clock)
	cell(s, 2)
	measure(s, clock, 10)
	if solved: J.Archive.solve(s)
	b.save(s, s.view_state)
	cell(a.session, 5)
	measure(a.session, clock, 5)
	t.check(a.profile.save(a.session, a.session.view_state) > 0 and send(t, a.profile, service, area) == 0 and service.revision == 2, area + ": A stores 25 minutes")
	t.check(send(t, b, service, area, s) == 1, area + ": sent after the read")
	var entry: Dictionary = b.status().entries.values()[0]
	t.check(entry.status == "conflict_saved" and entry.attempt_time.active_ms == 10 * MINUTE and service.times[s.attempt_id].active_ms == 25 * MINUTE, area + ": both versions, no sum")
	t.check(b.status().time_basis.values().all(func(row: Dictionary) -> bool: return row.rule == "max"), area + ": never added later")
	if solved: t.check(service.booked[s.attempt_id].active_ms == 10 * MINUTE and s._records[s.attempt_id].active_ms == 10 * MINUTE, area + ": one booking, same time")
	else: t.check(own(s).active_ms == 10 * MINUTE, area + ": own time unchanged")

## The attempt is booked already. The booking is final: the own completion takes
## it, and an attempt still open here keeps waiting for its end.
static func already_booked(t: SceneTree) -> void:
	var service := Service.new()
	var clock := Clock.new()
	var a := first_device(t, "booked", service, clock)
	var b := second_device(t, "booked", service, false)
	var attempt: String = a.session.attempt_id
	# A booking through a saved conflict leaves the revision as it is.
	service.booked[attempt] = {"attempt_id": attempt, "definition_revision": t.fixture.revision, "first_solution": true, "incomplete": false,
		"start_unix": 1700000000, "active_ms": 22 * MINUTE, "end_unix": 1700009999, "checks": 0, "reveals": 0, "stars": 3}
	var s := b.new_session(t.fixture, {}, clock)
	cell(s, 2)
	measure(s, clock, 10)
	t.check(b.save(s, s.view_state) > 0 and send(t, b, service, "booked", s) == 1 and own(s).active_ms == 10 * MINUTE, "booked: open board stays open")
	J.Archive.solve(s)
	t.check(b.save(s, s.view_state) > 0 and send(t, b, service, "booked", s) == 1 and b.status().entries.is_empty(), "booked: completion accepted")
	t.check(service.booked[attempt].active_ms == 22 * MINUTE and s._records[attempt].active_ms == 22 * MINUTE and s._records[attempt].end_unix == 1700009999
		and not s._records[attempt].incomplete, "booked: the booking is final on both sides")
	var again := opened(t, "booked", service).new_session(t.fixture, {}, clock)
	t.check(again._records == s._records, "booked: after a restart")

## No time, another attempt or no state at all: the own remainder is unchanged.
static func nothing_known(t: SceneTree) -> void:
	for kind: String in ["no-time", "other", "missing"]:
		var service := Service.new()
		var clock := Clock.new()
		first_device(t, kind, service, clock)
		var b := second_device(t, kind, service, false)
		var s := b.new_session(t.fixture, {}, clock)
		if kind == "other": t.check(b.new_attempt(s) > 0, kind + ": new attempt")
		if kind != "other": service.times.clear()
		cell(s, 2)
		measure(s, clock, 10)
		b.save(s, s.view_state)
		var record: Variant = service.record() if kind != "missing" else null
		if kind == "other": t.check(b.held_times().is_empty(), "other: a new attempt waits for nothing")
		else: t.check(b.settle_time(t.fixture.id, record, s), kind + ": settled")
		send(t, b, service, kind, s)
		t.check(own(s).active_ms == 10 * MINUTE and service.effective(s.attempt_id).active_ms == 10 * MINUTE, kind + ": own remainder")

## One device: twelve minutes saved, the service then has 20 or 9 of them.
static func known(service: Service, attempt: String, minutes: int) -> void:
	service.times[attempt] = service.times[attempt].merged({"active_ms": minutes * MINUTE}, true)

static func single(t: SceneTree, area: String, service: Service, clock: Clock) -> Dictionary:
	var made := Hard.solved_attempt(t, "transition-" + area, clock, false)
	var p: Profile = made.profile
	var s: Session = made.session
	cell(s, 1)
	measure(s, clock, 11)
	t.check(p.save(s, s.view_state) == 2 and send(t, p, service, area) == 0, area + ": 12 minutes uploaded")
	return made

## A rebuilt or adopted time never adds: the larger value counts.
static func repaired(t: SceneTree, more: bool) -> void:
	for kind: String in ["archive", "backup"]:
		var area := "repaired-%s-%s" % [kind, more]
		var service := Service.new()
		var clock := Clock.new()
		var made := single(t, area, service, clock)
		var p: Profile = made.profile
		var attempt: String = made.session.attempt_id
		known(service, attempt, 20 if more else 9)
		if kind == "archive": Hard.break_archive(p, t, "primary", "missing")
		else: Hard.write(p._store.path_for("t01"), "broken".to_utf8_buffer())
		p = opened(t, area, service)
		if kind == "backup": t.check(p.repair_from_backup(t.fixture) > 0, area + ": Backup adopted")
		else: t.check(p.restart_error_slot(t.fixture.id) != null, area + ": time rebuilt")
		var s := p.new_session(t.fixture, {}, clock)
		t.check(s != null and p.status().time_basis.get(attempt, {}).get("rule") == "max", area + ": repaired and marked")
		var kept := int(own(s).active_ms) / MINUTE
		cell(s, 2)
		measure(s, clock, 10)
		p.save(s, s.view_state)
		t.check(send(t, p, service, area, s) == 1, area + ": settled")
		var expected := maxi(kept + 10, 20 if more else 9)
		t.check(own(s).active_ms == expected * MINUTE and service.effective(attempt).active_ms == expected * MINUTE and p.status().time_basis.is_empty(), area + ": larger value")

static func recovered(t: SceneTree, more: bool) -> void:
	var area := "recovered-%s" % more
	Profile.TimeTest.configure("transition-" + area)
	var service := Service.new()
	var clock := Clock.new()
	var p := Profile.new()
	t.check(p.open_space(SPACE, TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, true, null, true) and p.bind_checkpoint(TimeSync.checkpoint(Sync.DEVICE), Sync.EPOCH), area + ": v6 account")
	var s := p.new_session(t.fixture, {}, clock)
	s.bind_time(s._time_profile, Timing.Origin.FRESH, clock)
	cell(s, 0)
	measure(s, clock, 12)
	p.save(s, s.view_state)
	send(t, p, service, area)
	known(service, s.attempt_id, 20 if more else 9)
	Hard.write(p._journal.path, "{\"damaged\":true}".to_utf8_buffer())
	var recovery = load("res://model/account_recovery.gd").new(TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, SPACE, true)
	var cp := TimeSync.checkpoint(Sync.DEVICE)
	var listing := {"progress_space": SPACE, "generation": Sync.EPOCH, "items": {t.fixture.id: {"puzzle_id": t.fixture.id, "server_revision": 1, "conflict_count": 0}}}
	t.check(recovery.inspect(cp, false) and recovery.finish(cp, listing), area + ": journal rebuilt")
	p = Profile.new()
	t.check(p.open_space(SPACE, TimeSync.HOST, Sync.ACCOUNT, Sync.DEVICE, Sync.EPOCH, false, null, true) and p.bind_checkpoint(cp, Sync.EPOCH), area + ": reopens")
	t.check(p.status().time_basis == {s.attempt_id: {"id": t.fixture.id, "rule": "max", "free": 0}}, area + ": marked")
	s = p.new_session(t.fixture, {}, clock)
	measure(s, clock, 3)
	cell(s, 2)
	t.check(p.save(s, s.view_state) > 0 and p.held_times().is_empty(), area + ": the open choice stops the sheet as before")
	# The player's choice ends the offered version; then the entry goes out.
	var next: Dictionary = p.status()
	for key: String in next.entries.keys():
		if next.entries[key].status == "recovery_choice": next.entries.erase(key)
	next.entries.values()[0].base_server_revision = 1
	t.check(p._begin() and p._publish(next), area + ": choice settled")
	p._journal.release()
	t.check(send(t, p, service, area, s) == 1, area + ": settled")
	t.check(whole(own(s), 20 if more else 15) and whole(service.effective(s.attempt_id), 20 if more else 15), area + ": larger value, never a sum")
	Profile.TimeTest.configure("")

## The completion that only a Backup repair kept waits for the read as well.
static func repaired_completion(t: SceneTree) -> void:
	for booked: bool in [true, false]:
		var area := "repaired-solved-%s" % booked
		var service := Service.new()
		var clock := Clock.new()
		var made := single(t, area, service, clock)
		var p: Profile = made.profile
		var s: Session = made.session
		J.Archive.solve(s)
		t.check(p.save(s, s.view_state) == 3, area + ": solved")
		if booked: send(t, p, service, area)
		else: known(service, s.attempt_id, 20)
		Hard.write(p._store.path_for("t01"), "broken".to_utf8_buffer())
		p = opened(t, area, service)
		t.check(p.repair_from_backup(t.fixture) > 0, area + ": repaired")
		var r := p.new_session(t.fixture, {}, clock)
		t.check(send(t, p, service, area, r) == 1 and service.booked.size() == 1, area + ": one booking")
		t.check(r._records[r.attempt_id].active_ms == (12 if booked else 20) * MINUTE and service.booked[r.attempt_id].active_ms == r._records[r.attempt_id].active_ms,
			area + ": both sides agree")

## B-1454-01: a valid Backup of one minute with a known start is adopted, then
## ten minutes are saved and `later` more run on the open sheet. The service
## knows `minutes`: the lost part makes every result incomplete, also where the
## own time is larger or equal. Without a time at the service (0) it stays whole.
static func adopted_backup(t: SceneTree, minutes: int, later: int, end: String) -> void:
	var area := "adopted-%d-%d-%s" % [minutes, later, end]
	var service := Service.new()
	var clock := Clock.new()
	var made := single(t, area, service, clock)
	var p: Profile = made.profile
	var attempt: String = made.session.attempt_id
	if minutes > 0: known(service, attempt, minutes)
	else: service.times.clear()
	Hard.write(p._store.path_for("t01"), "broken".to_utf8_buffer())
	p = opened(t, area, service)
	t.check(p.repair_from_backup(t.fixture) > 0, area + ": Backup adopted")
	var s := p.new_session(t.fixture, {}, clock)
	var start: Variant = own(s).start_unix
	t.check(own(s).active_ms == MINUTE and not own(s).incomplete and start != null, area + ": older time with its start")
	cell(s, 2)
	measure(s, clock, 9)
	if end == "solved-before": J.Archive.solve(s)
	t.check(p.save(s, s.view_state) > 0, area + ": 10 minutes saved")
	if end != "solved-before": measure(s, clock, later)
	t.check(send(t, p, service, area, s) == 1 and p.status().time_basis.is_empty(), area + ": settled")
	var saved := maxi(10, minutes)
	var shown := saved if end == "solved-before" else maxi(10 + later, minutes)
	var fits := func(state: Variant, expected: int) -> bool:
		if minutes > 0: return whole(state, expected)
		return state is Dictionary and state.active_ms == expected * MINUTE and not state.incomplete and state.start_unix == start
	t.check(fits.call(service.effective(attempt), saved), area + ": service")
	# Both archive roles, read without the live session.
	var slot: Dictionary = p.status().slots[t.fixture.id]
	var again := opened(t, area, service).new_session(t.fixture, {}, clock)
	if end == "solved-before":
		t.check(service.booked.size() == 1 and fits.call(s._records[attempt], saved) and again._records == s._records, area + ": booked and local completion agree")
	else:
		t.check(fits.call(own(s), shown) and fits.call(own(again), saved), area + ": open sheet and saved time")
	var backup := Profile.Timed.TimeArchive.decode(FileAccess.get_file_as_bytes(Profile.Timed.new(p._root, p)._path(slot.backup)))
	t.check(whole(backup.checkpoint, saved), area + ": raised Backup archive")
	if end == "solved-before": return
	# The next save, upload and booking keep the mark of the settlement.
	if end == "solved-after": J.Archive.solve(s)
	else: cell(s, 3)
	t.check(p.save(s, s.view_state) > 0 and send(t, p, service, area, s) == 0 and p.status().entries.is_empty(), area + ": then the ordinary way")
	t.check(fits.call(service.effective(attempt), shown) and service.booked.size() == int(end == "solved-after"), area + ": next upload")
	again = opened(t, area, service).new_session(t.fixture, {}, clock)
	t.check(fits.call(again._records[attempt] if end == "solved-after" else own(again), shown), area + ": after a restart")
	if end == "solved-after": t.check(fits.call(s._records[attempt], shown) and s._records[attempt].end_unix == service.booked[attempt].end_unix, area + ": one final booking")

## A device that never migrated or repaired reads nothing first, and the
## journal refuses marks that prove nothing.
static func no_marks(t: SceneTree) -> void:
	var service := Service.new()
	var clock := Clock.new()
	var a := first_device(t, "plain", service, clock)
	t.check(a.profile.status().time_basis.is_empty(), "plain: no mark")
	var p: Profile = a.profile
	var attempt: String = a.session.attempt_id
	var state: Dictionary = p.status()
	var good := {"id": t.fixture.id, "rule": "add", "free": 0}
	for bad: Variant in [null, {attempt: good.merged({"rule": "sum"}, true)}, {attempt: good.merged({"free": 99}, true)}, {attempt: good.merged({"more": 1})},
			{Session.new_uuid(): good}, {attempt: good.merged({"id": "T-02"}, true)}]:
		t.check(not Profile.TimeBasis.valid(state.merged({"time_basis": bad}, true), false), "plain: refuses " + JSON.stringify(bad))
	t.check(Profile.TimeBasis.valid(state.merged({"time_basis": {attempt: good}}, true), false)
		and not Profile.TimeBasis.valid(state.merged({"time_basis": {attempt: good}}, true), true), "plain: accounts only")

class Counting extends Profile.Store:
	var parsed := 0
	func _parse_bytes(bytes: PackedByteArray, definition: Dictionary, report_revision: bool = false) -> Dictionary:
		parsed += 1
		return super._parse_bytes(bytes, definition, report_revision)

## Every finding of a v6 load, with each slot file validated once.
static func load_states(t: SceneTree) -> void:
	var renewal := "Primärstand geladen; Backup unbrauchbar und Speichern bis zur bewussten Erneuerung gesperrt."
	var broken := "Primärstand geladen; Backup beschädigt und Speichern bis zur bewussten Erneuerung gesperrt."
	var offered := "Primärstand fehlt oder ist ungültig; gültiges Backup geladen."
	var archive := "Zeitarchiv fehlt oder passt nicht zum Spielstand."
	var unreadable := "Gespeicherte Daten unlesbar oder inkompatibel; kein gültiges Backup. Arbeitsstand bewusst zurücksetzen."
	var expected := {"intact": ["loaded", ""], "primary-broken": ["recovered", offered], "primary-empty": ["recovered", offered], "primary-gone": ["recovered", offered],
		"primary-time": ["time_error", archive], "backup-broken": ["backup_invalid", broken], "backup-gone": ["backup_invalid", renewal],
		"backup-time": ["backup_invalid", renewal], "backup-other": ["backup_invalid", renewal], "both-broken": ["error", unreadable],
		"both-gone": ["error", "Spielstand nicht lesbar."], "digest": ["error", "Fortschritt und Journal widersprechen sich."],
		"backup-time-primary-broken": ["time_error", archive], "swapped": ["time_error", archive]}
	for guest: bool in [true, false]:
		for kind: String in expected:
			var area := "transition-load-%s-%s" % [kind, guest]
			var clock := Clock.new()
			var p: Profile = Hard.history(t, area, clock, guest)
			var primary := p._store.path_for("t01")
			var backup := p._store.path_for("t01", ".bak")
			var junk := "broken".to_utf8_buffer()
			if kind in ["primary-broken", "both-broken", "backup-time-primary-broken"]: Hard.write(primary, junk)
			if kind in ["backup-broken", "both-broken"]: Hard.write(backup, junk)
			if kind == "primary-empty": Hard.write(primary, PackedByteArray())
			if kind in ["primary-gone", "both-gone"]: DirAccess.remove_absolute(primary)
			if kind in ["backup-gone", "both-gone"]: DirAccess.remove_absolute(backup)
			if kind == "primary-time": Hard.break_archive(p, t, "primary", "missing")
			if kind.begins_with("backup-time"): Hard.break_archive(p, t, "backup", "damaged")
			if kind == "backup-other": Hard.write(backup, FileAccess.get_file_as_bytes(primary))
			if kind == "swapped": Hard.write(primary, FileAccess.get_file_as_bytes(backup))
			if kind == "digest": p._state.slots[t.fixture.id].digest = "0".repeat(64)
			var counting := Counting.new(p._store.root)
			for field: String in ["space", "guest", "highs", "profile_recent_path"]: counting.set(field, p._store.get(field))
			p._store = counting
			var result := p.load_slot(t.fixture, clock)
			t.check([result.status, result.get("error", "")] == expected[kind], area + ": %s" % [[result.status, result.get("error", "")]])
			t.check(result.has("session") == (kind in ["intact", "primary-broken", "primary-empty", "primary-gone", "backup-broken", "backup-gone", "backup-time", "backup-other"]), area + ": session")
			t.check(counting.parsed == 2 - int(kind in ["primary-empty", "primary-gone", "backup-gone"]) - 2 * int(kind == "both-gone"), area + ": %d validations" % counting.parsed)
			if result.has("session"):
				var bound := p.bound_session(t.fixture, result, clock)
				t.check(bound == result.session and bound.timing._clock == clock and p._owns_session(bound), area + ": page session")

## The account's services by sheet, behind the real client.
class Transport extends "res://model/sync_transport.gd":
	const V4 := "/v4/spaces/precampaign-v1"
	var services := {}
	var order: Array[String] = []
	## Refuses the next reads of one sheet, like a lost connection.
	var offline := ""

	func send(_server: String, path: String, method: int, raw: String, session: Dictionary) -> Dictionary:
		var id := path.get_base_dir().get_file() if method == HTTPClient.METHOD_POST else path.get_file()
		if path == "/v1/account": return answer(200, {"account_id": session.account_id, "device_id": session.device_id, "username": session.username})
		if path == V4 + "/device/checkpoint": return answer(200, TimeSync.checkpoint(Sync.DEVICE))
		if path == V4 + "/puzzles":
			var items := []
			for known: String in services:
				if services[known].revision > 0: items.append({"puzzle_id": known, "server_revision": services[known].revision, "conflict_count": 0})
			return answer(200, {"progress_space": SPACE, "items": items, "next_cursor": null})
		order.append(("POST " + path.substr(0, 3) if method == HTTPClient.METHOD_POST else "GET") + " " + id)
		if method == HTTPClient.METHOD_POST:
			if not services.has(id): services[id] = Service.new()
			# The client sends the prepared bytes. Path and body identify them.
			var result: Dictionary = services[id].post({"path": path, "body": raw, "seq": JSON.parse_string(raw).request_seq, "method": "POST"})
			return answer(result.status, result.body)
		if id == offline: return {"status": 0, "retry_after": 0}
		var record: Variant = services[id].record() if services.has(id) else null
		return answer(200, record) if record != null else answer(404, {})

	func answer(status: int, body: Dictionary) -> Dictionary:
		return {"status": status, "generation": Sync.EPOCH, "retry_after": 0, "body": body}

## The real account client on the open sheet: other sheets first, a failed read
## keeps the entry pending with the ordinary backoff, then one read settles it.
static func book(t: SceneTree, app: Control) -> void:
	var service := Service.new()
	var clock := Clock.new()
	first_device(t, "book", service, clock)
	var p := second_device(t, "book", service, true)
	var id: String = sheet().id
	# Another sheet with a fresh attempt waits as well. It needs no read.
	var other := p.new_session(Profile.Definition.load_fixture("t02"), {}, clock)
	other.bind_time(other._time_profile, Timing.Origin.FRESH, clock)
	Hard.play(other, 0, 0)
	measure(other, clock, 1)
	t.check(p.save(other, other.view_state) > 0, "book: other sheet saved")
	var client: Node = app.accounts
	var kept := {"transport": client.transport, "timed": client.timed, "server": client.access.server}
	var transport := Transport.new()
	transport.services[id] = service
	client.add_child(transport)
	client.transport = transport
	client.timed = true
	client.set_process(false)
	client.access.server = J.HOST
	app.time_clock = clock
	client.bind(p, {"server": J.HOST, "account_id": Sync.ACCOUNT, "device_id": Sync.DEVICE, "username": "timetest-book",
		"token": "a".repeat(43), "expires_at": "2099-01-01T00:00:00Z", "generation": Sync.EPOCH})
	client.schedule.clock = func() -> int: return clock.ticks
	await Hard.frames(t)
	var index: int = app.session_indices[id]
	app.select_puzzle(index)
	await Hard.frames(t)
	var s: Session = app.session
	t.check(s.definition.id == id and s.timing.checkpoint().active_ms == 0, "book: migrated sheet open")
	# The page motion and an unfocused probe window rightly pause the clock.
	await load("res://tests/time_event_cases.gd").settle(t)
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	await Hard.frames(t)
	t.check(app._time_playable(), "book: sheet playable")
	s.timing.activity(Timing.Action.CELL)
	clock.ticks += 10 * MINUTE
	Hard.play(s, 2, 0)
	app._on_commit()
	await Hard.frames(t)
	t.check(p.held_times().size() == 1 and p.status().entries.size() == 2, "book: both sheets wait")
	client.inventory_ready = false
	await client.send_batch()
	t.check(client.inventory_ready and p.held_times().size() == 1 and transport.order == ["GET " + id, "POST /v4 " + other.definition.id],
		"book: the inventory settles nothing, other sheets go first %s" % [transport.order])
	transport.order.clear()
	transport.offline = id
	await client.send_batch()
	await Hard.frames(t)
	t.check(transport.order == ["GET " + id], "book: no upload without the read %s" % [transport.order])
	t.check(client.problem == "sync.offline" and client.schedule.failures == 1 and client.schedule.retry_at > client.schedule.now()
		and p.held_times().size() == 1 and p.status().entries.size() == 1 and p.flush_confirmed(), "book: pending with the ordinary backoff")
	transport.offline = ""
	transport.order.clear()
	clock.ticks += 60000
	for _round: int in 3: await client.send_batch()
	await Hard.frames(t)
	t.check(transport.order == ["GET " + id, "POST /v4 " + id] and client.problem == "", "book: read, then one upload %s" % [transport.order])
	var at_service: Dictionary = service.effective(s.attempt_id)
	t.check(at_service.active_ms == 30 * MINUTE and at_service.incomplete and app.session == s and s.timing.running()
		and s.timing.checkpoint().active_ms == 31 * MINUTE and app.slot_errors[index].is_empty(), "book: 30 minutes at the service, the open clock goes on")
	J.Archive.solve(s)
	app._on_commit()
	await Hard.frames(t)
	for _round: int in 2: await client.send_batch()
	t.check(service.booked.size() == 1 and whole(service.booked[s.attempt_id], 31) and whole(s._records[s.attempt_id], 31) and p.status().entries.is_empty(), "book: one booking, same time")
	client.transport = kept.transport
	client.timed = kept.timed
	client.access.server = kept.server
	client.bind(null, {})
	transport.queue_free()
