extends SceneTree
## ZEIT-SYNC-B: one synthetic v6 client instance against the real sync service.
## server/save_sync/test_integration.py starts three of them with separate
## profile roots and device IDs. The clock is injected: no real waiting.
const Profile = preload("res://model/account_profile.gd")
const Protocol = Profile.Protocol
const Timing = Profile.Timing
const Session = Profile.Session
const Definition = Profile.Definition
const Archive = preload("res://tests/time_archive_store_cases.gd")
const TimeTest = Profile.TimeTest
const Migration = preload("res://model/time_migration.gd")
const MINUTE := 60000
const NIGHT := 8 * 60 * MINUTE

class Clock extends Timing.Clock:
	var ticks := 0
	var calendar := 1700000000
	func ticks_ms() -> int:
		return ticks
	func unix_seconds() -> int:
		return calendar + ticks / 1000

## The web storage path confirms a write only in a later callback.
class WebAdapter extends RefCounted:
	var deliveries: Array = []
	func confirm_local(ticket: Dictionary, callback: Callable) -> void:
		deliveries.append([ticket, callback])

var options := {}
var failures: Array[String] = []
var report := {}
var clock := Clock.new()
var profile: Profile
var adapter: WebAdapter
var played: Session

func _initialize() -> void:
	call_deferred("run")

func check(condition: bool, label: String) -> void:
	if not condition: failures.append(label)

func run() -> void:
	for value: String in OS.get_cmdline_user_args():
		var pair := value.trim_prefix("--").split("=", true, 1)
		if pair.size() == 2: options[pair[0]] = pair[1]
	clock.ticks = int(options.get("start_ms", "0"))
	report = {"role": options.get("role", ""), "receipts": []}
	play()
	report.failures = failures
	var file := FileAccess.open(options.out, FileAccess.WRITE)
	file.store_string(JSON.stringify(report))
	file.close()
	print("TIME_SYNC_CLIENT ", "OK" if failures.is_empty() else "FAILED " + ", ".join(failures))
	quit(0 if failures.is_empty() else 1)

func play() -> void:
	# ZEIT-HÄRTUNG-B: --test names the isolated time test profile; with
	# --journal=v5 it opens on v5 over v3, otherwise it migrates to v6 first.
	if options.has("test"): check(TimeTest.configure(options.test, options.get("journal", "") == "v5"), "test mode")
	if TimeTest.legacy():
		play_v5()
		return
	var definition := Definition.load_fixture("t01")
	profile = Profile.new()
	if options.get("web", "") == "1": adapter = WebAdapter.new()
	var root := (TimeTest.base() if TimeTest.active() else "user://p1").path_join("accounts")
	if TimeTest.timed(): migrate()
	if not profile.open_space(Protocol.PRECAMPAIGN, options.server, options.account, options.device, options.generation,
			not DirAccess.dir_exists_absolute(root), adapter, true):
		check(false, "open timed profile")
		return
	var session := profile.new_session(definition, {}, clock)
	if session.timing == null: check(session.bind_time(session._time_profile, Timing.Origin.FRESH, clock), "fresh timer")
	played = session
	# --adopt=0: an offline device that has not seen the other devices' state.
	# --offline=1: no contact with the service at all, only local play.
	if options.get("offline", "") != "1": reconcile(session, options.get("adopt", "1") != "0")
	var resumed := profile.resume_request()
	report.resumed = {} if resumed.is_empty() else {"path": resumed.path, "body": resumed.body}
	report.migrated_time = session.timing.checkpoint() if session.timing != null else {}
	report.adopted_ms = session.timing.checkpoint().get("active_ms", -1) if session.timing != null else -1
	check(session.timing != null and not session.timing.running(), "adopted time stays paused (Z2)")
	if int(options.minutes) > 0: play_minutes(session)
	report.local_ms = session.timing.checkpoint().get("active_ms", -1) if session.timing != null else -1
	report.records = session.time_records()
	report.record = http(HTTPClient.METHOD_GET, profile.api_path("/puzzles/" + definition.id)).get("body")

func play_minutes(session: Session) -> void:
	if options.get("night", "") == "1":
		# A night between devices: the paused clock counts nothing.
		clock.ticks += NIGHT
	session.timing.set_playable(true)
	var index := first_open_cell(session)
	session.player.commit([{"index": index, "before": -1, "after": int(session.definition.solution[index / 20][index % 20])}])
	session.timing.activity(Timing.Action.CELL)
	clock.ticks += int(options.minutes) * MINUTE
	if options.get("solve", "") == "1":
		Archive.solve(session)
	else:
		session.timing.set_playable(false)
	check(profile.save(session, session.view_state) > 0, "save")
	deliver()
	if options.get("offline", "") != "1": upload()

func first_open_cell(session: Session) -> int:
	for i: int in session.player.cells.size():
		if session.player.cells[i] == -1 and int(session.definition.solution[i / 20][i % 20]) > 0: return i
	return 0

func deliver() -> void:
	# Web callbacks arrive after the write. Deliver each exactly once.
	while adapter != null and not adapter.deliveries.is_empty():
		var item: Array = adapter.deliveries.pop_front()
		item[1].call(item[0], true)
	check(profile.flush_confirmed(), "local confirmation")

func reconcile(session: Session, adopt: bool = true) -> void:
	var checkpoint := http(HTTPClient.METHOD_GET, profile.api_path("/device/checkpoint"))
	var bound: bool = checkpoint.status == 200 and profile.bind_checkpoint(checkpoint.body, options.generation)
	check(bound, "bind v4 checkpoint")
	if not bound: bind_diagnosis(checkpoint)
	if not adopt: return
	var listing := http(HTTPClient.METHOD_GET, profile.api_path("/puzzles"))
	check(listing.status == 200, "v4 inventory")
	for row: Dictionary in listing.body.get("items", []):
		if row.puzzle_id != session.definition.id: continue
		var record := http(HTTPClient.METHOD_GET, profile.api_path("/puzzles/" + session.definition.id))
		check(record.status == 200 and profile.accept_record(session, record.body, clock), "adopt the server state")
		deliver()

## Names the failed condition of bind_checkpoint for the service log.
func bind_diagnosis(checkpoint: Dictionary) -> void:
	var body: Dictionary = checkpoint.body if checkpoint.body is Dictionary else {}
	var state: Dictionary = profile._state
	var last: Dictionary = state.get("receipt", {})
	var reply: Variant = JSON.parse_string(str(body.get("response_body", "null")))
	print("TIME_SYNC_BIND ", JSON.stringify({"http": checkpoint.status, "format": body.get("format"),
		"valid": Protocol.valid_checkpoint(body, profile._context.account, profile._context.device, profile._space, true),
		"generation": str(options.generation) == str(state.get("generation")), "confirmed": profile.flush_confirmed(),
		"server_seq": body.get("last_request_seq"), "local_seq": state.get("sequence"),
		"request": not state.get("request", {}).is_empty(), "receipt": not last.is_empty(),
		"hash": not last.is_empty() and Protocol.request_hash(last.request) == body.get("last_request_hash"),
		"status": last.get("status") == body.get("response_status"), "reply": reply == last.get("reply"),
		"reply_integral": Protocol.integral(reply) == Protocol.integral(last.get("reply"))}))

func next_request() -> Dictionary:
	var request := profile.resume_request()
	if not request.is_empty(): return request
	if not profile.compact_confirmed(): return {}
	# ZEIT-UEBERGANG-B: a marked attempt reads the service's record first, once.
	for row: Dictionary in profile.held_times():
		var entry: Dictionary = profile.status().entries[str(row.local)]
		check(profile.prepare(row.local, int(entry.base_server_revision)).is_empty(), "no time before the service's record")
		var record := http(HTTPClient.METHOD_GET, profile.api_path("/puzzles/" + row.id))
		check(record.status in [200, 404] and profile.settle_time(row.id, record.body if record.status == 200 else null, played), "time settled")
		deliver()
		report.settled = int(report.get("settled", 0)) + 1
	var chosen := {}
	for entry: Dictionary in profile.status().entries.values():
		if entry.status != "pending" or not profile.locally_confirmed(int(entry.local)): continue
		if chosen.is_empty() or entry.local < chosen.local: chosen = entry
	if chosen.is_empty(): return {}
	return profile.prepare(int(chosen.local), int(chosen.base_server_revision))

func upload() -> void:
	for _round: int in 8:
		var request := next_request()
		if request.is_empty(): return
		var response := http(HTTPClient.METHOD_POST, request.path, request.body)
		# A lost response is retried with the same bytes and gets the same receipt.
		var repeated := http(HTTPClient.METHOD_POST, request.path, request.body)
		check(repeated.raw == response.raw, "repeated transmission returns the stored receipt")
		check(profile.receive(request, response.generation, response.status, response.body), "receipt applied")
		report.receipts.append(response.body)
	check(false, "queue drains")

func http(method: int, path: String, body: String = "") -> Dictionary:
	var result := {"status": 0, "generation": "", "raw": "", "body": {}}
	var address: PackedStringArray = str(options.server).trim_prefix("http://").split(":")
	var client := HTTPClient.new()
	if client.connect_to_host(address[0], int(address[1])) != OK: return result
	var deadline := Time.get_ticks_msec() + 30000
	while client.get_status() in [HTTPClient.STATUS_RESOLVING, HTTPClient.STATUS_CONNECTING] and Time.get_ticks_msec() < deadline:
		client.poll()
		OS.delay_msec(5)
	var headers := ["Content-Type: application/json", "Authorization: Bearer " + str(options.token),
		"X-Picross-Generation: " + str(options.generation)]
	if client.request(method, path, headers, body) != OK: return result
	while client.get_status() == HTTPClient.STATUS_REQUESTING and Time.get_ticks_msec() < deadline:
		client.poll()
		OS.delay_msec(5)
	var bytes := PackedByteArray()
	while client.get_status() == HTTPClient.STATUS_BODY and Time.get_ticks_msec() < deadline:
		client.poll()
		var chunk := client.read_response_body_chunk()
		if chunk.is_empty(): OS.delay_msec(5)
		else: bytes.append_array(chunk)
	result.status = client.get_response_code()
	for line: String in client.get_response_headers():
		if line.to_lower().begins_with("x-picross-generation:"): result.generation = line.split(":", true, 1)[1].strip_edges()
	result.raw = bytes.get_string_from_utf8()
	var parsed: Variant = JSON.parse_string(result.raw) if not result.raw.is_empty() else null
	if parsed is Dictionary: result.body = parsed
	client.close()
	return result

## A v5 device over v3 in the time test profile (fixture for the migration).
## --wait=1 leaves a second edit in the queue.
## --hold=1 prepares the request of a second edit and stops before sending it.
func play_v5() -> void:
	var definition := Definition.load_fixture("t01")
	profile = Profile.new()
	var root := TimeTest.base().path_join("accounts")
	if not profile.open_space(Protocol.PRECAMPAIGN, options.server, options.account, options.device, options.generation,
			not DirAccess.dir_exists_absolute(root), null, false):
		check(false, "open v5 profile")
		return
	var checkpoint := http(HTTPClient.METHOD_GET, profile.api_path("/device/checkpoint"))
	check(checkpoint.status == 200 and profile.bind_checkpoint(checkpoint.body, options.generation), "bind v3 checkpoint")
	var session := profile.new_session(definition)
	var listing := http(HTTPClient.METHOD_GET, profile.api_path("/puzzles"))
	for row: Dictionary in listing.body.get("items", []):
		if row.puzzle_id != definition.id: continue
		var record := http(HTTPClient.METHOD_GET, profile.api_path("/puzzles/" + definition.id))
		check(record.status == 200 and profile.accept_record(session, record.body), "v5 adopts the server state")
	edit(session)
	check(profile.save(session, session.view_state) > 0 and profile.update_recent(session), "v5 save")
	deliver()
	upload()
	if options.get("wait", "") == "1":
		edit(session)
		check(profile.save(session, session.view_state) > 0 and profile.status().entries.size() == 1, "v5 entry waits unsent")
		deliver()
	if options.get("hold", "") == "1":
		edit(session)
		check(profile.save(session, session.view_state) > 0, "v5 held save")
		deliver()
		var held := next_request()
		check(not held.is_empty() and str(held.path).begins_with("/v3/"), "v5 request prepared, not sent")
		report.held = {"path": held.get("path", ""), "body": held.get("body", "")}
	report.record = http(HTTPClient.METHOD_GET, profile.api_path("/puzzles/" + definition.id)).get("body")

func edit(session: Session) -> void:
	var index := first_open_cell(session)
	session.player.commit([{"index": index, "before": -1, "after": int(session.definition.solution[index / 20][index % 20])}])

## The upgrade of the isolated v5 account profile before the v6 open.
func migrate() -> void:
	var root := TimeTest.base().path_join("accounts").path_join(str(options.server).sha256_text()) \
		.path_join(str(options.account)).path_join("spaces/v3").path_join(Protocol.PRECAMPAIGN)
	report.migration = Migration.upgrade(Profile.new(), root, func(old: Profile, _adapter: RefCounted) -> bool:
		return old.open_space(Protocol.PRECAMPAIGN, options.server, options.account, options.device, options.generation,
			false, null, false))
	check(report.migration in ["", "migrated"], "migration " + str(report.migration))
