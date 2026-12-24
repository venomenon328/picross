extends RefCounted
## ZEIT-SYNC-B: v6 accounts over v4. Absolute time per attempt, adoption into
## a paused new generation, and service-booked completions. Two isolated
## device roots, an injected clock and no network.
const Profile = preload("res://model/account_profile.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Timing = preload("res://model/attempt_time.gd")
const Session = preload("res://model/session.gd")
const Clock = preload("res://tests/attempt_time_cases.gd").Clock
const Sync = preload("res://tests/sync_cases.gd")
const Archive = preload("res://tests/time_archive_store_cases.gd")
const SPACE := "precampaign-v1"
const HOST := Sync.HOST + "/time-sync"
const SECOND_DEVICE := "10000000-0000-4000-8000-000000000005"
const MINUTE := 60000

class Device extends Profile:
	var area := ""
	func _profile_base() -> String:
		return "user://time-sync-test/" + area

static func device(area: String, id: String, create: bool = true) -> Device:
	var p := Device.new()
	p.area = area
	return p if p.open_space(SPACE, HOST, Sync.ACCOUNT, id, Sync.EPOCH, create, null, true) else null

static func checkpoint(id: String, last: int = 0) -> Dictionary:
	return {"format": "picross-device-checkpoint/v4", "progress_space": SPACE, "account_id": Sync.ACCOUNT,
		"device_id": id, "last_request_seq": last, "last_request_hash": null, "response_status": null, "response_body": null}

## The service's v4 receipt: the effective time and the booked completion.
static func timed_reply(request: Dictionary, code: String, revision: int, completion: Variant = null) -> Dictionary:
	var body: Dictionary = JSON.parse_string(request.body)
	var result := Sync.reply(request, code, revision)
	result.format = "picross-sync/v4"
	result.progress_space = SPACE
	if body.operation == "snapshot" and code in ["ok", "conflict_saved"]:
		var score: Dictionary = body.save.attempt.duplicate(true)
		score.performance = body.save.performance.duplicate()
		score.time = body.time
		score.completion = completion
		result.achievement = score
	return result

static func record(request: Dictionary, revision: int, completions: Array = []) -> Dictionary:
	var body: Dictionary = JSON.parse_string(request.body)
	return {"save": body.save, "validation": "progress_structure_checked", "progress_space": SPACE,
		"performance": body.save.performance, "puzzle_id": body.save.definition_id,
		"definition_revision": body.save.definition_revision, "server_revision": revision, "kind": "snapshot",
		"device_id": Sync.DEVICE, "device_name": "other", "updated_at": "2026-12-18T00:00:00Z",
		"time": body.get("time"), "completions": completions}

static func run(t: SceneTree) -> void:
	shapes(t)
	devices(t)

static func shapes(t: SceneTree) -> void:
	var id := Session.new_uuid()
	var open := {"attempt_id": id, "status": "open", "started": true, "incomplete": false,
		"start_unix": 1700000000, "active_ms": 5, "end_unix": null}
	t.check(Protocol.valid_time(open, id) and not Protocol.valid_time(open, Session.new_uuid()), "v4 open time")
	var unknown := {"attempt_id": id, "status": "unknown", "started": false, "incomplete": false,
		"start_unix": null, "active_ms": null, "end_unix": null}
	t.check(Protocol.valid_time(unknown, id), "v4 unknown legacy time")
	for change: Dictionary in [{"end_unix": 9}, {"active_ms": -1}, {"active_ms": null}, {"status": "measured"},
			{"start_unix": null}, {"incomplete": true}, {"process_ms": 1}]:
		var bad := open.duplicate()
		bad.merge(change, true)
		t.check(not Protocol.valid_time(bad, id), "reject v4 time " + JSON.stringify(change))
	var completion := {"attempt_id": id, "definition_revision": 1, "first_solution": true, "incomplete": false,
		"start_unix": 1700000000, "active_ms": 5, "end_unix": 1700000009, "checks": 1, "reveals": 1, "stars": 1}
	t.check(Protocol.valid_completion(completion), "booked completion")
	completion.stars = 3
	t.check(not Protocol.valid_completion(completion), "stars follow the frozen help counts")

static func devices(t: SceneTree) -> void:
	var id: String = t.fixture.id
	var color := int(t.fixture.solution[1][2])
	var clock := Clock.new()
	var a := device("a", Sync.DEVICE)
	var s := a.new_session(t.fixture, {}, clock) if a != null else null
	if s == null or not s.bind_time(s._time_profile, Timing.Origin.FRESH, clock):
		t.check(false, "first device opens")
		return
	s.timing.set_playable(true)
	s.player.commit([{"index": 22, "before": -1, "after": color}])
	s.timing.activity(Timing.Action.CELL)
	clock.ticks = 20 * MINUTE
	s.timing.set_playable(false)
	t.check(a.save(s, s.view_state) == 1 and a.bind_checkpoint(checkpoint(Sync.DEVICE), Sync.EPOCH), "A saves 20 min")
	var request := a.prepare(1, 0)
	var sent: Variant = JSON.parse_string(request.get("body", "null"))
	t.check(sent is Dictionary and request.path == "/v4/spaces/%s/puzzles/%s/mutations" % [SPACE, id]
		and sent.format == "picross-sync/v4" and int(sent.time.active_ms) == 20 * MINUTE and sent.time.status == "open",
		"absolute v4 time, never a delta")
	var bad := timed_reply(request, "ok", 1)
	bad.achievement.erase("time")
	t.check(not Protocol.valid_reply(request, 200, bad, SPACE), "v4 receipt names the effective time")
	t.check(a.receive(request, Sync.EPOCH, 200, timed_reply(request, "ok", 1)) and a.status().entries.is_empty()
		and a.status().sequence == 1 and a.status().revisions[id].server == 1, "A receipt")
	s.view_state.zoom = 40
	t.check(a.save(s, s.view_state) == 2 and a.status().entries.is_empty(), "no upload without new progress or time")
	# Another device adopts 20 min, paused, and adds only what it measured.
	var other := Clock.new()
	other.ticks = 999
	var b := device("b", SECOND_DEVICE)
	var r := b.new_session(t.fixture, {}, other) if b != null else null
	t.check(r != null and b.accept_record(r, record(request, 1), other), "B adopts A")
	t.check(r != null and r.timing != null and not r.timing.running() and r.timing.checkpoint().active_ms == 20 * MINUTE
		and r.player.cells[22] == color and r.slot_generation == 1 and b.status().entries.is_empty()
		and b.status().revisions[id].server == 1, "adopted time stays paused in a new generation")
	if r == null: return
	other.ticks += 8 * 60 * MINUTE
	r.timing.set_playable(true)
	r.timing.activity(Timing.Action.ZOOM)
	other.ticks += 15 * MINUTE
	r.timing.set_playable(false)
	t.check(b.save(r, r.view_state) == 2, "B saves time only")
	var entry: Dictionary = b.status().entries.get("2", {})
	t.check(int(entry.get("attempt_time", {}).get("active_ms", -1)) == 35 * MINUTE and entry.base_server_revision == 1,
		"20 + 15 minutes, the night adds nothing")
	t.check(not b.confirm_equal(r, record(request, 1)) and b.status().entries.has("2"),
		"equal raster with other time keeps the upload")
	var same := record(request, 2)
	same.time = entry.attempt_time
	t.check(b.confirm_equal(r, same) and b.status().entries.is_empty(), "equal raster and time confirmed")
	# B completes. The service books the completion; A comes back later and adopts it.
	r.timing.set_playable(true)
	other.ticks += 10 * MINUTE
	Archive.solve(r)
	t.check(b.save(r, r.view_state) == 3 and b.bind_checkpoint(checkpoint(SECOND_DEVICE), Sync.EPOCH), "B completes")
	var final := b.prepare(3, 2)
	var solved: Variant = JSON.parse_string(final.get("body", "null"))
	if not solved is Dictionary:
		t.check(false, "B prepares its completion")
		return
	t.check(solved.time.status == "measured" and int(solved.time.active_ms) == 45 * MINUTE, "measured 45 minutes")
	var booked := {"attempt_id": solved.time.attempt_id, "definition_revision": t.fixture.revision, "first_solution": true,
		"incomplete": false, "start_unix": solved.time.start_unix, "active_ms": 2700000, "end_unix": solved.time.end_unix,
		"checks": 0, "reveals": 0, "stars": 3}
	t.check(b.receive(final, Sync.EPOCH, 200, timed_reply(final, "ok", 3, booked)), "B completion receipt")
	t.check(a.accept_record(s, record(final, 3, [booked]), clock) and s.completed and s.best_stars == 3
		and s.time_records().size() == 1 and s.time_records()[0].active_ms == 2700000
		and s.timing.checkpoint().is_empty() and a.status().entries.is_empty(), "A adopts the booked completion")
	var reopened := device("a", Sync.DEVICE, false)
	t.check(reopened != null and reopened.status().revisions[id].server == 3 and reopened.status().sequence == 1,
		"synced v6 image reopens")
	# The service sends its stored receipt as JSON text: numbers parse as floats.
	var stored := checkpoint(Sync.DEVICE, 1)
	stored.last_request_hash = Protocol.request_hash(request)
	stored.response_status = 200
	stored.response_body = JSON.stringify(timed_reply(request, "ok", 1))
	t.check(reopened != null and reopened.bind_checkpoint(JSON.parse_string(JSON.stringify(stored)), Sync.EPOCH),
		"restarted device binds its stored v4 receipt")
	var conflict := timed_reply(final, "completion_conflict", 3)
	t.check(Protocol.valid_reply(final, 409, conflict, SPACE), "v4 names a differing completion")
