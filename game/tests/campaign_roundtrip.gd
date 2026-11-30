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
	var mode: String = OS.get_cmdline_user_args()[0]
	var space := OS.get_environment("KAMP_TEST_SPACE")
	if space.is_empty(): space = "test-trip"
	var initialize := mode not in ["--stale-help","--stale-send","--stale-resume"]
	if not profile.open_space(space,server,credentials.account_id,credentials.device_id,credentials.generation,initialize):
		quit(3)
		return
	var collector := Collector.new()
	collector.schedule.connected()
	if mode in ["--conflict-reader","--revision-reader"]:
		await conflict_reader(profile,collector,transport,credentials,mode)
		return
	if mode.begins_with("--stale-"):
		await stale_roundtrip(profile,collector,transport,credentials,mode)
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
		if not solve(session):
			quit(8)
			return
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


func conflict_reader(profile: Profile, collector: Collector, transport: Transport, credentials: Dictionary, mode: String) -> void:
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
	var protected_after := profile.new_session(Profile.Definition.load_fixture("t01"))
	if protected_after == null or protected_after.slot_generation != 0:
		quit(22)
		return
	print("KAMP_A_R01_B04_OK" if mode == "--revision-reader" else "KAMP_A_R01_B03_OK")
	quit(0)



func solve(session: Profile.Session) -> bool:
	var cells := []
	for y: int in session.player.height:
		for x: int in session.player.width:
			var value := int(session.definition.solution[y][x])
			if value > 0: cells.append({"index":y*session.player.width+x,"before":-1,"after":value})
	if not session.player.commit(cells): return false
	session.evaluate()
	return session.completed


func require_step(condition: bool, message: String) -> bool:
	if not condition:
		push_error(message)
		quit(23)
	return condition


func stale_roundtrip(profile: Profile, collector: Collector, transport: Transport, credentials: Dictionary, mode: String) -> void:
	if mode not in ["--stale-send","--stale-resume"]:
		if not require_step(await collector.poll(profile,transport,credentials) == "ok","Initial collection"): return
	var first := profile.new_session(Profile.Definition.load_fixture("t01"))
	var second := profile.new_session(Profile.Definition.load_fixture("t02"))
	if not require_step(first != null and second != null,"Load both puzzles"): return
	match mode:
		"--stale-seed":
			if not require_step(profile.locally_confirmed(profile.save(first,first.view_state)),"Save shared attempt"): return
			if not require_step(solve(second),"Earn second puzzle's prior best"): return
			second.undo()
			if not require_step(not second.completed and profile.locally_confirmed(profile.save(second,second.view_state)),"Preserve completion evidence after undo"): return
			if not require_step(profile.locally_confirmed(profile.new_attempt(second)),"Start another attempt after prior best"): return
			if not require_step(await collector.collect(profile,transport,credentials) == "ok","Upload both attempts"): return
		"--stale-local":
			for session: Profile.Session in [first,second]:
				if not require_step(solve(session) and profile.locally_confirmed(profile.save(session,session.view_state)) and session.best_stars == 3,"Complete offline with old help counts"): return
		"--stale-help":
			for session: Profile.Session in [first,second]:
				if not require_step(profile.locally_confirmed(profile.consume_help(session)) and session.help_count == 1,"Publish each help on the other device"): return
			if not require_step(await collector.collect(profile,transport,credentials) == "ok","Upload both helps"): return
		"--stale-send":
			if not require_step(await collector.poll(profile,transport,credentials) == "conflict","Both stale snapshots are protected"): return
			var entries: Dictionary = profile.status().entries
			if not require_step(entries.size() == 2,"Keep both conflict entries"): return
			var last: Dictionary = profile.status().receipt.request
			var replay := await transport.send(profile._context.server,last.path,HTTPClient.METHOD_POST,last.body,credentials)
			if not require_step(replay.status == 409 and replay.body == profile.status().receipt.reply,"Immutable request replay"): return
			for entry: Dictionary in entries.values():
				var session := profile.new_session(Profile.Definition.load_fixture("t01" if entry.id == first.definition.id else "t02"))
				var stars := 2 if entry.id == first.definition.id else 3
				if not require_step(entry.status == "conflict_saved" and entry.value.performance.best_stars == 3 and entry.value.attempt.help_count == 0,"Keep original conflict bytes"): return
				if not require_step(session != null and session.help_count == 1 and session.best_stars == stars,"Apply correction before any record fetch"): return
				var basis := int(entry.response.server_revision)
				var choice := profile.decision(entry.id,"resolve",entry.response.candidate_id,basis)
				var request := profile.prepare(choice,basis)
				if not require_step(not request.is_empty(),"Prepare explicit conflict choice"): return
				var receipt := await transport.send(profile._context.server,request.path,HTTPClient.METHOD_POST,request.body,credentials)
				if not require_step(receipt.status == 200 and profile.receive(request,receipt.generation,receipt.status,receipt.body),"Resolve protected candidate"): return
				var remote := await transport.send(profile._context.server,profile.api_path("/puzzles/"+entry.id),HTTPClient.METHOD_GET,"",credentials)
				if not require_step(remote.status == 200 and remote.body.save.completed and profile.accept_record(session,remote.body),"Validate and accept resolved record"): return
				if not require_step(session.help_count == 1 and session.best_stars == stars,"Keep the corrected score and any genuine prior best"): return
		"--stale-resume":
			if not require_step(first.completed and first.best_stars == 2 and first.help_count == 1 and second.best_stars == 3,"Restore corrected score after process restart"): return
			var backup := profile._store._parse(profile._store.path_for("t01",".bak"),first.definition)
			if not require_step(backup.status == "valid" and backup.data.performance.best_stars == 3,"Original backup still contains the provisional score"): return
			if not require_step(DirAccess.remove_absolute(ProjectSettings.globalize_path(profile._store.path_for("t01"))) == OK,"Simulate a missing primary in the synthetic profile"): return
			var restored := profile.load_slot(first.definition)
			if not require_step(restored.status == "recovered" and restored.data.performance.best_stars == 2 and restored.data.attempt.help_count == 1,"Stale backup cannot raise the corrected score"): return
			if not require_step(profile.locally_confirmed(profile.repair_from_backup(first.definition)),"Restore backup through the real journal"): return
			first = profile.new_session(first.definition)
			var original_attempt: String = first.attempt_id
			if not require_step(profile.locally_confirmed(profile.new_attempt(first)) and first.attempt_id != original_attempt and not first.completed and first.help_count == 0 and first.best_stars == 2,"Unsolved new attempt inherits only earned score"): return
			if not require_step(await collector.poll(profile,transport,credentials) == "ok","Sync repair and fresh attempt"): return
	print("KAMP_A_R01_B01_OK ",mode)
	quit(0)
