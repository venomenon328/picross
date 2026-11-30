extends SceneTree
## Temporary KAMP-A-T02 driver, retired after R01. Runs only with synthetic credentials.
const Profile = preload("res://model/account_profile.gd")
const Transport = preload("res://model/sync_transport.gd")
const Collector = preload("res://model/space_sync.gd")

class OfflineProbe extends Transport:
	var calls := 0
	func send(_server: String, _path: String, _method: int, _raw: String, _session: Dictionary) -> Dictionary:
		calls += 1
		return {"status":0,"generation":"","retry_after":0,"body":{}}

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	var credentials: Variant = JSON.parse_string(OS.get_environment("KAMP_TEST_SESSION"))
	if not credentials is Dictionary:
		quit(2)
		return
	var transport := Transport.new()
	root.add_child(transport)
	var profile := Profile.new()
	var server := OS.get_environment("KAMP_TEST_HOST")
	if not server.begins_with("http://127.0.0.1:"):
		quit(2)
		return
	if not profile.open_space("test-trip",server,credentials.account_id,credentials.device_id,credentials.generation,true):
		quit(3)
		return
	var collector := Collector.new()
	collector.schedule.connected()
	if OS.get_cmdline_user_args().has("--conflict-reader"):
		await conflict_reader(profile,collector,transport,credentials)
		return
	if await collector.poll(profile,transport,credentials) != "ok":
		quit(4)
		return
	var session := profile.new_session(Profile.Definition.load_fixture("t01"))
	if session == null:
		quit(5)
		return
	var writer := OS.get_cmdline_user_args().has("--writer")
	if writer:
		var help := profile.consume_help(session)
		if not profile.locally_confirmed(help) or session.help_count != 1:
			quit(6)
			return
		var request := profile.prepare(help,0)
		if request.is_empty():
			quit(7)
			return
		var receipt := await transport.send(server,request.path,HTTPClient.METHOD_POST,request.body,credentials)
		var cells := []
		for y: int in session.player.height:
			for x: int in session.player.width:
				var value := int(session.definition.solution[y][x])
				if value > 0: cells.append({"index":y*session.player.width+x,"before":-1,"after":value})
		if not session.player.commit(cells):
			quit(8)
			return
		session.evaluate()
		var solved := profile.save(session,session.view_state)
		if session.best_stars != 2 or not profile.locally_confirmed(solved):
			quit(9)
			return
		var replay := await transport.send(server,request.path,HTTPClient.METHOD_POST,request.body,credentials)
		if replay != receipt or not profile.receive(request,receipt.generation,receipt.status,receipt.body):
			quit(10)
			return
		if profile.receive(request,receipt.generation,receipt.status,receipt.body) or not profile.status().entries.has(str(solved)):
			quit(11)
			return
		var second := profile.new_session(Profile.Definition.load_fixture("t02"))
		if second == null or not profile.locally_confirmed(profile.consume_help(second)):
			quit(16)
			return
	else:
		if not session.completed or session.best_stars != 2 or session.help_count != 1:
			quit(12)
			return
		var old_id := session.attempt_id
		var retry := profile.new_attempt(session)
		if not profile.locally_confirmed(retry) or session.attempt_id == old_id or session.help_count != 0 or session.completed or session.reveal().is_empty():
			quit(13)
			return
	if await collector.collect(profile,transport,credentials) != "ok":
		quit(14)
		return
	# An unchanged collection event after startup needs no HTTP connection.
	var offline_probe := OfflineProbe.new()
	if await collector.collect(profile,offline_probe,credentials) != "ok" or offline_probe.calls != 0:
		offline_probe.free()
		quit(15)
		return
	offline_probe.free()
	print("KAMP_A_T02_", "WRITER" if writer else "READER", "_OK")
	quit(0)


func conflict_reader(profile: Profile, collector: Collector, transport: Transport, credentials: Dictionary) -> void:
	if await collector.poll(profile,transport,credentials) != "conflict":
		quit(17)
		return
	var protected := profile.new_session(Profile.Definition.load_fixture("t01"))
	var independent := profile.new_session(Profile.Definition.load_fixture("t02"))
	if protected == null or protected.slot_generation != 0 or independent == null or independent.help_count != 1:
		quit(18)
		return
	if not profile.locally_confirmed(profile.consume_help(independent)):
		quit(19)
		return
	collector.schedule.leave()
	var due_ms := ceili(collector.schedule.due * 1000) + 1
	collector.schedule.clock = func() -> int: return due_ms
	if await collector.poll(profile,transport,credentials) != "conflict" or not profile.status().entries.is_empty():
		quit(20)
		return
	var offline_probe := OfflineProbe.new()
	var status := await collector.collect(profile,offline_probe,credentials)
	var calls := offline_probe.calls
	offline_probe.free()
	if status != "conflict" or calls != 0:
		quit(21)
		return
	print("KAMP_A_R01_B03_OK")
	quit(0)
