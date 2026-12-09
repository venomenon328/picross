extends RefCounted
const Profile = preload("res://model/account_profile.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Store = preload("res://model/save_store.gd")
const Session = preload("res://model/session.gd")
const Publisher = preload("res://model/windows_publisher.gd")
const HOST = "https://sync.example.invalid"
const ACCOUNT = "10000000-0000-4000-8000-000000000001"
const OTHER = "10000000-0000-4000-8000-000000000002"
const DEVICE = "10000000-0000-4000-8000-000000000003"
const EPOCH = "10000000-0000-4000-8000-000000000004"

class Deferred extends RefCounted:
	var deliveries: Array = []
	func confirm_local(ticket: Dictionary, callback: Callable) -> void:
		deliveries.append([ticket,callback])

class InterruptJournal extends "res://model/sync_journal.gd":
	var interrupt := true
	func publish(state: Dictionary) -> bool:
		if interrupt and state.intent.is_empty():
			return false
		return super.publish(state)

static func reply(request: Dictionary, code: String, revision: int, candidate: Variant = null) -> Dictionary:
	var body: Dictionary = JSON.parse_string(request.body)
	var outcome := "rejected"
	if code == "ok": outcome = "discarded" if body.operation == "discard" else "applied"
	if code == "conflict_saved": outcome = "conflict"
	return {"format":Protocol.FORMAT,"request_seq":request.seq,"outcome":outcome,"server_revision":revision,
		"candidate_id":candidate,"code":code,"sequence_consumed":not code in Protocol.SEQUENCE_ERRORS}

static func write(path: String, raw: String) -> void:
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_string(raw)
	file.close()

static func run(t: SceneTree) -> void:
	var start: int = t.failures
	campaign(t)
	typed_help(t)
	for receipt_first: bool in [true,false]:
		typed_receipt_order(t,receipt_first)
	var checkpoint := {"format":"picross-device-checkpoint/v1","account_id":ACCOUNT,"device_id":DEVICE,
		"last_request_seq":1,"last_request_hash":"0".repeat(64),"response_status":200,"response_body":"{}"}
	t.check(Protocol.valid_checkpoint(JSON.parse_string(JSON.stringify(checkpoint)),ACCOUNT,DEVICE),"B2 accepts the actual JSON-number receipt after browser restart")
	checkpoint.response_status = 200.5
	t.check(not Protocol.valid_checkpoint(checkpoint,ACCOUNT,DEVICE),"B2 rejects fractional receipt status")
	var snapshot := {"format":Protocol.PROGRESS_FORMAT,"definition_id":"p","definition_revision":1,"width":1,"height":1,"cells":[0],"completed":false,"undo_used":false}
	t.check(Protocol.progress(snapshot) == Protocol.progress(JSON.parse_string(JSON.stringify(snapshot))),"B2 identical HTTP progress keeps the local undo history")
	var linked := Profile.ROOT.path_join((HOST+"/linked").sha256_text()).path_join(ACCOUNT)
	t.check(DirAccess.dir_exists_absolute(linked) and not Profile.new().open(HOST+"/linked",ACCOUNT,DEVICE,EPOCH,true) and not Store.SaveRevision.Recent.safe_file(linked.path_join("journal.json")),"B1 real linked ancestor rejected")
	if t.failures != start: return
	var adapter := Deferred.new()
	var p := Profile.new()
	var b := Profile.new()
	var c := Profile.new()
	var host := HOST + "/core"
	t.check(p.open(host,ACCOUNT,DEVICE,EPOCH,true,adapter),"B1 native initialization")
	t.check(b.open(host,OTHER,DEVICE,EPOCH,true) and c.open(HOST+"/other",ACCOUNT,DEVICE,EPOCH,true),"B1 independent accounts and servers")
	if OS.get_name() == "Windows": publisher_timeout(t, Session.new(t.fixture))
	t.check(not Profile.new().open(host,"../x",DEVICE,EPOCH,true),"B1 unsafe identity")
	var b_hash := FileAccess.get_sha256(b._journal.path)
	var c_hash := FileAccess.get_sha256(c._journal.path)
	var session := Session.new(t.fixture)
	t.check(p.load_slot(t.fixture).status == "fresh" and p.status().entries.is_empty(),"B1 empty profile has no reset")
	var n := p.save(session,session.view_state)
	session.gesture.begin(session.player,Vector2i(1,1),1)
	session.finish()
	session.undo()
	var n2 := p.save(session,session.view_state)
	t.check(n == 1 and n2 == 2 and not p.locally_confirmed(n2),"B1 generations await own adapter")
	if n2 != 2: return
	var first: Array = adapter.deliveries[0]
	var second: Array = adapter.deliveries[1]
	second[1].call(first[0],true)
	first[1].call(first[0],true)
	t.check(p.locally_confirmed(n) and not p.locally_confirmed(n2) and p.prepare(n2,0).is_empty(),"B1 swapped acknowledgements rejected")
	second[1].call(second[0],false)
	second[1].call(second[0],true)
	t.check(not p.locally_confirmed(n2),"B1 failed callback is terminal for this ticket")
	var request := p.prepare(n,0)
	t.check(not request.is_empty() and p.resume_request() == request and p.prepare(n,0).is_empty(),"B1 durable single request")
	if request.is_empty(): return
	var foreign := request.duplicate(true)
	foreign.device = OTHER
	t.check(not p.receive(foreign,EPOCH,200,reply(request,"ok",1)) and not b.receive(request,EPOCH,200,reply(request,"ok",1)),"B1 foreign confirmations")
	t.check(p.receive(request,EPOCH,200,reply(request,"ok",1)) and not p.receive(request,EPOCH,200,reply(request,"ok",1)),"B1 consumed receipt applied once")
	t.check(p.status().entries.has("2") and p.status().revisions[session.definition.id].confirmed_local == n,"B1 old server success preserves newer generation")
	var reopened := Profile.new()
	t.check(reopened.open(host,ACCOUNT,DEVICE,EPOCH),"B1 native journal opens")
	request = reopened.prepare(n2,1)
	if request.is_empty(): return
	t.check(reopened.receive(request,EPOCH,409,reply(request,"conflict_saved",2,OTHER)) and reopened.status().entries["2"].value == JSON.parse_string(JSON.stringify(Protocol.progress(Store.snapshot(session,session.view_state)))),"B1 candidate receipt preserves progress")
	for operation: String in ["resolve","discard","restore"]:
		var value: Variant = 1 if operation == "restore" else OTHER
		var version := reopened.decision(session.definition.id,operation,value,2)
		request = reopened.prepare(version,2)
		if request.is_empty(): return
		var candidate: Variant = null if operation == "restore" else OTHER
		t.check(reopened.receive(request,EPOCH,200,reply(request,"ok",2 if operation == "discard" else 3,candidate)),"B1 "+operation)
	var reset := reopened.reset(session.definition.id)
	request = reopened.prepare(reset,3)
	if request.is_empty(): return
	t.check(JSON.parse_string(request.body).definition_revision == t.fixture.revision and reopened.receive(request,EPOCH,409,reply(request,"storage_limit",3)),"B1 versioned reset and quota refusal")
	t.check(reopened.status().entries[str(reset)].status == "storage_limit","B1 rejected reset retained")
	var snap := reopened.save(session,session.view_state)
	request = reopened.prepare(snap,3)
	if request.is_empty(): return
	t.check(reopened.receive(request,EPOCH,409,reply(request,"sequence_gap",3)) and reopened.resume_request().is_empty(),"B1 unconsumed sequence blocks replay")
	t.check(reopened.reconciliation().state.request == request and not Profile.new().open(host,ACCOUNT,DEVICE,EPOCH),"B1 reconciliation survives restart")
	t.check(FileAccess.get_sha256(b._journal.path) == b_hash and FileAccess.get_sha256(c._journal.path) == c_hash,"B1 foreign profile bytes unchanged")
	t.check(c.observe_generation(OTHER) == false and not Profile.new().open(HOST+"/other",ACCOUNT,DEVICE,EPOCH),"B1 restore generation persists reconciliation")
	basis_and_schedule(t,b,session)
	if not filesystem_cases(t,b,session): return
	if not interruption(t,session) or not progress_cases(t,session): return
	for code: String in ["sequence_reused","sequence_stale","sequence_gap","storage_limit","history_missing","candidate_missing","revision_conflict","conflict_limit"]:
		var rejected := reply(request,code,3)
		t.check(Protocol.valid_reply(request,409,rejected),"B1 closed reply " + code)
		rejected.sequence_consumed = not rejected.sequence_consumed
		t.check(not Protocol.valid_reply(request,409,rejected),"B1 inconsistent consumption " + code)
	if t.failures == start: print("SYNC_PROGRESS_CORE_OK")

static func publisher_timeout(t: SceneTree, session: Session) -> void:
	var host := HOST + "/publisher-timeout"
	var old := Profile.new()
	if not old.open(host,ACCOUNT,DEVICE,EPOCH,true):
		t.check(false,"SYNC-PERF timeout profile opens")
		return
	var journal: String = old._journal.path
	var before := FileAccess.get_file_as_bytes(journal)
	var delayed := Publisher.new()
	var source: String = Publisher.COMMAND.replace("    $ok = $false", """
    if ($flags -eq '9') {
        [IO.File]::WriteAllText($target + '.tmp', 'occupied')
        [IO.File]::WriteAllText($target + '.entered-test', $source)
        while (![IO.File]::Exists($target + '.release-test') -and !$owner.HasExited) {
            [Threading.Thread]::Sleep(10)
        }
    }
    $ok = $false""")
	delayed._start(source)
	var publisher := Store.SaveRevision.Recent.windows_publisher()
	var live: Dictionary = publisher.child
	publisher.child = delayed.child
	publisher.available = delayed.available
	session.player.commit([{"index":0,"before":-1,"after":0}])
	var failed := old.save(session,session.view_state)
	publisher.child = live
	publisher.available = true
	publisher.set_process(false)
	var stranded := FileAccess.get_file_as_string(journal + ".entered-test").replace("\\","/")
	t.check(failed == 0 and FileAccess.file_exists(stranded) and FileAccess.get_file_as_string(journal+".tmp") == "occupied"
		and FileAccess.get_file_as_bytes(journal) == before and old.load_slot(session.definition).status == "error",
		"SYNC-PERF expired request reports failure with the old candidate still present and no local generation")
	var newer := Profile.new()
	t.check(newer.open(host,ACCOUNT,DEVICE,EPOCH),"SYNC-PERF competing writer acquires the released profile")
	session.player.commit([{"index":1,"before":-1,"after":1}])
	var version := newer.save(session,session.view_state)
	var confirmed := FileAccess.get_sha256(journal)
	write(journal+".release-test","released")
	await_worker_exit(delayed)
	var reader := Profile.new()
	var readable := reader.open(host,ACCOUNT,DEVICE,EPOCH)
	var restored := reader.load_slot(session.definition) if readable else {}
	t.check(not OS.is_process_running(delayed.child.pid) and FileAccess.file_exists(stranded)
		and FileAccess.get_sha256(journal) == confirmed and version == 1 and readable
		and reader.locally_confirmed(1) and reader.status().intent.is_empty()
		and restored_slot(restored, session, 2),
		"SYNC-PERF late publisher cannot overwrite the independently reopened newer journal and Primary")
	delayed._exit_tree()
	delayed.free()

	# Lose the second acknowledgement only: its Primary and confirmed journal
	# are already durable, but the initiating caller still must report failure.
	var lost := Publisher.new()
	var after_move: String = Publisher.COMMAND.replace("$held = $null\nwhile", "$held = $null\n$moves = 0\nwhile")
	after_move = after_move.replace("    [Console]::WriteLine($id + ' ' + [int]$ok)", """
    if ($flags -eq '9' -and $ok) {
        $moves += 1
        if ($moves -eq 2) {
            [IO.File]::WriteAllText($target + '.moved-test', 'moved')
            [Threading.Thread]::Sleep(2600)
        }
    }
    [Console]::WriteLine($id + ' ' + [int]$ok)""")
	lost._start(after_move)
	publisher.child = lost.child
	publisher.available = lost.available
	session.player.commit([{"index":2,"before":-1,"after":0}])
	failed = newer.save(session,session.view_state)
	publisher.child = live
	publisher.available = true
	publisher.set_process(false)
	var reopened := Profile.new()
	readable = reopened.open(host,ACCOUNT,DEVICE,EPOCH)
	restored = reopened.load_slot(session.definition) if readable else {}
	t.check(failed == 0 and FileAccess.file_exists(journal+".moved-test") and readable
		and reopened.locally_confirmed(2) and reopened.status().intent.is_empty()
		and restored_slot(restored, session, 3),
		"SYNC-PERF lost acknowledgement never confirms to the caller and reopening reads the completed generation")
	await_worker_exit(lost)
	lost._exit_tree()
	lost.free()

	var target := old._root.path_join("recent-puzzle.json")
	var previous := JSON.stringify({"format":Store.SaveRevision.Recent.FORMAT,"id":"T-01","revision":1})
	var latest := JSON.stringify({"format":Store.SaveRevision.Recent.FORMAT,"id":"T-04","revision":1})
	write(target,previous)
	write(target+".tmp",previous)
	var marker := Publisher.new()
	marker._start(source)
	t.check(not marker.replace(target+".tmp",target,true),"SYNC-PERF marker reports the same lost publication")
	write(target+".tmp",latest)
	t.check(not publisher.replace(target+".tmp",target,false) and publisher.replace(target+".tmp",target,true),
		"SYNC-PERF create-only preserves the existing marker and replacement publishes newer bytes")
	t.check(not publisher.clear(target,previous.sha256_text()) and publisher.clear(target,latest.sha256_text()),
		"SYNC-PERF marker removal compares the current bytes inside the publication gate")
	write(target+".release-test","released")
	await_worker_exit(marker)
	t.check(not FileAccess.file_exists(target),"SYNC-PERF late marker publication cannot undo a newer deletion")
	marker._exit_tree()
	marker.free()

static func restored_slot(restored: Dictionary, session: Session, cursor: int) -> bool:
	if restored.get("status") != "loaded": return false
	var independent := Session.new(session.definition)
	Store.apply(restored.data, independent)
	return independent.player.cursor == cursor and independent.player.cells == session.player.cells

static func await_worker_exit(publisher: Publisher) -> void:
	if publisher.child.is_empty(): return
	var deadline := Time.get_ticks_msec()+5000
	while OS.is_process_running(publisher.child.pid) and Time.get_ticks_msec()<deadline:
		OS.delay_msec(5)

static func basis_and_schedule(t: SceneTree, p: Profile, source: Session) -> void:
	var slot := Session.new(source.definition)
	var progress := Protocol.progress(Store.snapshot(slot,slot.view_state))
	progress.cells[0] = 0
	var data := p._store.received(progress,slot)
	t.check(not data.is_empty() and data.baseline.cells == progress.cells and data.history.is_empty(),"account receives actual progress as basis")
	if data.is_empty(): return
	t.check(not Store.validate(data,source.definition).is_empty(),"guest rejects account envelope")
	Store.apply(data,slot)
	t.check(not slot.player.undo() and slot.player.commit([{"index":0,"before":0,"after":-1}]) and slot.player.undo() and slot.player.cells[0] == 0,"undo stops at nonempty received basis")
	var identical := p._store.received(Protocol.progress(p._store.slot_snapshot(slot,slot.view_state)),slot)
	t.check(identical.history == slot.player.history and identical.cursor == 0,"identical progress preserves redo")
	var invalid := identical.duplicate(true)
	invalid.baseline.cells[0] = -1
	t.check(not p._store.validate_account(invalid,slot.definition).is_empty(),"reject corrupted replay basis")
	var timer := preload("res://model/sync_schedule.gd").new()
	var clock := [1000]
	timer.clock = func() -> int: return clock[0]
	timer.enter()
	t.check(not timer.ready(),"cell edit does not schedule request")
	timer.collect()
	clock[0] += 1999
	t.check(not timer.ready(),"two second coalescing")
	clock[0] += 1
	t.check(timer.ready(),"coalesced batch ready")
	for delay: int in [30,60,120,240,300,300]:
		timer.transient(0)
		t.check(timer.retry_at == timer.now()+delay,"bounded device backoff")
	timer.transient(400)
	timer.connected()
	t.check(timer.retry_at == timer.now()+400 and not timer.ready(),"reconnect respects Retry-After")
	timer.success()
	timer.due = INF
	clock[0] = 601000
	t.check(timer.ready(),"600 seconds since entry")

static func progress_cases(t: SceneTree, session: Session) -> bool:
	var p := Profile.new()
	var host := HOST + "/progress"
	if not p.open(host,ACCOUNT,DEVICE,EPOCH,true): return false
	var view := session.view_state.duplicate(true)
	var first := p.save(session,view)
	var req := p.prepare(first,0)
	if req.is_empty(): return false
	var progress: Dictionary = JSON.parse_string(req.body).save
	t.check(Protocol.valid_progress(progress,session.definition.id), "progress-only request")
	view.overview = not view.overview
	var second := p.save(session,view)
	t.check(second == first+1 and p.locally_confirmed(second) and p.status().entries.size() == 1 and p.resume_request() == req,"view saved with pending request untouched")
	if not p.receive(req,EPOCH,200,reply(req,"ok",1)): return false
	view.overview = not view.overview
	var third := p.save(session,view)
	var restarted := Profile.new()
	if not restarted.open(host,ACCOUNT,DEVICE,EPOCH): return false
	t.check(restarted.locally_confirmed(third) and restarted.status().entries.is_empty() and restarted.prepare(third,1).is_empty(),"confirmed progress needs no second upload")
	# Construct an original v1 request in its checksummed journal envelope.
	var image := restarted.status()
	image.erase("slots")
	image.request = req.duplicate(true)
	var body: Dictionary = JSON.parse_string(req.body)
	body.save = Store.snapshot(session,view)
	image.request.body = JSON.stringify(body," ",false,true)
	image.local = first
	image.entries[str(first)] = {"id":session.definition.id,"local":first,"operation":"snapshot","value":body.save,"status":"pending"}
	image.receipt = {}
	image.sequence = 0
	image.revisions = {}
	var payload := JSON.stringify(image,"",true,true)
	var raw := JSON.stringify({"format":"picross-local-sync/v1","payload":payload,"sha256":payload.sha256_text()})+"\n"
	write(p._journal.path,raw)
	var legacy := Profile.new()
	t.check(not legacy.open(host,ACCOUNT,DEVICE,EPOCH) and legacy.resume_request().is_empty() and legacy.reconciliation().state.request.body == image.request.body and FileAccess.get_file_as_string(p._journal.path) == raw,"v1 original bytes and sequence retained for reconciliation")
	print("SYNC_PROGRESS_WINDOWS_CASES local=%d sync_entries=0 legacy_sha256=%s" % [third,raw.sha256_text()])
	return true

static func filesystem_cases(t: SceneTree, p: Profile, session: Session) -> bool:
	var key := p._store.key_for_definition(session.definition.id)
	var path := p._store.path_for(key)
	var first := p.save(session,session.view_state)
	t.check(first > 0 and p.update_recent(session),"B1 profile recent and slot")
	var request := p.prepare(first,0)
	if request.is_empty(): return false
	var old := Store.snapshot(session,session.view_state)
	old.definition_revision = int(old.definition_revision)-1
	write(path,JSON.stringify(old))
	var old_hash := FileAccess.get_sha256(path)
	# A directory at the journal temporary path prevents publication before PE touches the slot.
	DirAccess.make_dir_absolute(p._journal.path+".tmp")
	t.check(p.load_slot(session.definition).status == "error" and FileAccess.get_sha256(path) == old_hash,"B1 preservation failure leaves old bytes")
	DirAccess.remove_absolute(p._journal.path+".tmp")
	var loaded := p.load_slot(session.definition)
	t.check(loaded.get("revision_reset",false) and p.resume_request() == request and p.status().archive.has(old_hash),"B1 archived old raster and original request")
	t.check(p.status().entries.size() == 1 and p.status().entries.values()[0].operation == "snapshot","B1 PE reset produces no server reset")
	var a := p.save(session,session.view_state)
	var b := p.save(session,session.view_state)
	t.check(a > 0 and b > a,"B1 save and backup rotate")
	DirAccess.remove_absolute(path)
	t.check(p.load_slot(session.definition).status == "recovered" and p.save(session,session.view_state) == 0,"B1 recovered backup write protection")
	t.check(p.repair_from_backup(session.definition) > b,"B1 explicit backup recovery")
	var journal := p._journal.path
	var bytes := FileAccess.get_file_as_string(journal)
	write(journal,"{}")
	t.check(not Profile.new().open(HOST+"/core",OTHER,DEVICE,EPOCH),"B1 damaged journal blocks")
	DirAccess.remove_absolute(journal)
	t.check(not Profile.new().open(HOST+"/core",OTHER,DEVICE,EPOCH,true),"B1 missing journal cannot reinitialize")
	write(journal,bytes)
	t.check(not Profile.new().open(HOST+"/core",OTHER,OTHER,EPOCH),"B1 foreign device blocks")
	return true

static func interruption(t: SceneTree, session: Session) -> bool:
	var profile := Profile.new()
	var host := HOST + "/interrupt"
	if not profile.open(host,ACCOUNT,DEVICE,EPOCH,true): return false
	var fault := InterruptJournal.new(profile._root)
	fault.digest = profile._journal.digest
	profile._journal = fault
	t.check(profile.save(session,session.view_state) == 0 and not profile.locally_confirmed(1),"B1 interruption after slot, before journal commit reports no success")
	var key := profile._store.key_for_definition(session.definition.id)
	var primary := profile._store.path_for(key)
	var original := FileAccess.get_file_as_string(primary)
	var different: Dictionary = JSON.parse_string(original)
	different.view.overview = not different.view.overview
	write(primary,JSON.stringify(different))
	t.check(not Profile.new().open(host,ACCOUNT,DEVICE,EPOCH),"recovery rejects another local view with identical progress")
	write(primary,original)
	var recovered := Profile.new()
	if not recovered.open(host,ACCOUNT,DEVICE,EPOCH): return false
	t.check(recovered.locally_confirmed(1) and recovered.load_slot(session.definition).status == "loaded" and not recovered.prepare(1,0).is_empty(),"B1 rebuild pending generation from actual primary and intent")
	# Simulate an interruption after rotation and before the new primary. The
	# last good bytes remain in backup; pending request and intent remain inspectable.
	recovered._store.fail_step = "after_rotation"
	t.check(recovered.save(session,session.view_state) == 0,"B1 interrupted rotation is a save error")
	var blocked := Profile.new()
	t.check(not blocked.open(host,ACCOUNT,DEVICE,EPOCH) and not blocked.reconciliation().state.intent.is_empty() and not blocked.reconciliation().state.request.is_empty(),"B1 interrupted rotation retains intent and previous request")
	return true

static func profile_binding(t: SceneTree) -> void:
	var guest := Profile.new()
	var account := Profile.new()
	var other_account := Profile.new()
	var other_server := Profile.new()
	var adapter := Deferred.new()
	var other_adapter := Deferred.new()
	const SPACE = "profile-binding"
	const SERVER = HOST + "/binding-test"
	if not (guest.open_guest(SPACE,true,adapter) and account.open_space(SPACE,SERVER,ACCOUNT,DEVICE,EPOCH,true,other_adapter)
			and other_account.open_space(SPACE,SERVER,OTHER,DEVICE,EPOCH,true)
			and other_server.open_space(SPACE,SERVER+"/other",ACCOUNT,DEVICE,EPOCH,true)):
		t.check(false,"profile binding setup")
		return
	var profiles: Array[Profile] = [guest,account,other_account,other_server]
	var sessions: Array[Session] = []
	for profile: Profile in profiles:
		sessions.append(profile.new_session(t.fixture))
	for i: int in profiles.size():
		var target := profiles[i]
		var foreign := sessions[(i+1)%sessions.size()]
		var slot := target._store.key_for_definition(t.fixture.id)
		var state := target.status()
		var journal_hash := FileAccess.get_sha256(target._journal.path)
		var slot_hashes := target._slot_hashes(slot)
		var attempt := foreign.attempt_id
		var record := {"puzzle_id":t.fixture.id,"definition_revision":t.fixture.revision,"server_revision":1,
			"kind":"reset","save":null,"validation":null,"progress_space":SPACE,"device_id":DEVICE,
			"device_name":"test","updated_at":"test","performance":{"ever_solved":false,"best_stars":0}}
		t.check(target.save(foreign,foreign.view_state) == 0 and target.new_attempt(foreign) == 0
			and target.consume_help(foreign) == 0 and not target.update_recent(foreign)
			and not target.accept_record(foreign,record),"reject another profile's session and record delivery")
		t.check(target.status() == state and FileAccess.get_sha256(target._journal.path) == journal_hash
			and target._slot_hashes(slot) == slot_hashes and target.recent_record().is_empty()
			and foreign.attempt_id == attempt and foreign.help_count == 0 and foreign.slot_generation == 0,
			"foreign operations preserve both profile bytes and session")
	var reopened := Profile.new()
	t.check(reopened.open_space(SPACE,SERVER,ACCOUNT,DEVICE,EPOCH) and reopened.save(sessions[1],sessions[1].view_state) == 0,
		"matching account and slot do not authorize a different open profile")
	var left := guest.consume_help(sessions[0])
	var right := account.consume_help(sessions[1])
	if left <= 0 or right <= 0:
		t.check(false,"own help operations reach confirmation")
		return
	var first: Array = adapter.deliveries[0]
	var second: Array = other_adapter.deliveries[0]
	first[1].call(second[0],true)
	second[1].call(first[0],true)
	t.check(left == right and not guest.locally_confirmed(left) and not account.locally_confirmed(right)
		and sessions[0].help_count == 0 and sessions[1].help_count == 0,"cross-profile callbacks cannot release matching slot versions")
	first[1].call(first[0],true)
	second[1].call(second[0],true)
	t.check(guest.locally_confirmed(left) and account.locally_confirmed(right)
		and sessions[0].help_count == 1 and sessions[1].help_count == 1,"own callbacks release their help")


static func campaign(t: SceneTree) -> void:
	profile_binding(t)
	var p := Profile.new()
	t.check(p.open_guest("core-test",true),"isolated progress space")
	var session := p.new_session(t.fixture)
	if session == null:
		t.check(false,"fresh attempt")
		return
	var adapter := Deferred.new()
	var waiting := Profile.new()
	t.check(waiting.open_guest("delayed-help",true,adapter),"isolated deferred profile")
	var staged := waiting.new_session(t.fixture)
	var charge := waiting.consume_help(staged,[{"index":0,"before":-1,"after":0}])
	t.check(charge > 0 and staged.help_count == 0 and staged.player.cells[0] == -1,"hidden until matching durable publication")
	var delivery: Array = adapter.deliveries[0]
	var other: Dictionary = delivery[0].duplicate(true)
	other.local += 1
	delivery[1].call(other,true)
	delivery[1].call(delivery[0],false)
	t.check(staged.help_count == 0 and not waiting.locally_confirmed(charge),"foreign or failed callback cannot release help")
	waiting.retry_local()
	var retry_delivery: Array = adapter.deliveries.back()
	retry_delivery[1].call(retry_delivery[0],true)
	t.check(waiting.locally_confirmed(charge) and staged.help_count == 1 and staged.player.cells[0] == 0,"retry releases one transaction")
	var offline := Profile.new()
	t.check(offline.open_space("offline-highs",HOST,ACCOUNT,DEVICE,EPOCH,true),"isolated offline account")
	var prior := offline.new_session(t.fixture)
	var charge1 := offline.consume_help(prior)
	var next_attempt := offline.new_attempt(prior)
	t.check(offline.locally_confirmed(charge1) and offline.locally_confirmed(next_attempt) and offline.compact_confirmed(),"offline attempt boundary")
	t.check(offline.status().entries.size() == 2 and offline.status().entries[str(charge1)].value.attempt.help_count == 1,"unsent prior attempt high remains queued")
	var isolated := Profile.new()
	t.check(isolated.open_guest("another-space",true),"second namespace for the same guest")
	var isolated_session := isolated.new_session(t.fixture)
	var initial := session.attempt_id
	for helps: int in [4,0,1,2]:
		for i: int in helps:
			var version := p.consume_help(session)
			t.check(p.locally_confirmed(version) and session.help_count == i+1,"full local help count")
		var cells := []
		for y: int in session.player.height:
			for x: int in session.player.width:
				var value := int(session.definition.solution[y][x])
				if value > 0: cells.append({"index":y*session.player.width+x, "before":-1, "after":value})
		t.check(session.player.commit(cells),"synthetic solution")
		session.evaluate()
		t.check(session.completed and session.best_stars == (1 if helps == 4 else 3),"best stars")
		session.undo()
		t.check(not session.completed and session.help_count == helps and not session.reveal().is_empty(),"undo preserves help and reveal")
		session.redo()
		var saved := p.save(session,session.view_state)
		t.check(p.locally_confirmed(saved),"scoped save")
		var data: Dictionary = p.load_slot(t.fixture).data
		var progress := Protocol.progress(data,"core-test")
		t.check(Protocol.valid_progress(progress,t.fixture.id,"core-test") and not Protocol.valid_progress(progress,t.fixture.id) and not Protocol.valid_progress(progress,t.fixture.id,"foreign"),"closed progress and space")
		var retry := p.new_attempt(session)
		t.check(p.locally_confirmed(retry) and session.attempt_id != initial and not session.completed and session.help_count == 0 and session.player.history.is_empty(),"fresh attempt with durable achievement")
		initial = session.attempt_id
	t.check(isolated_session != null and isolated_session.best_stars == 0 and isolated.recent_record().is_empty(),"other namespace remains fresh")
	var reopened := Profile.new()
	t.check(reopened.open_guest("core-test"),"open confirmed attempt after restart")
	var identical := reopened.new_session(t.fixture)
	t.check(identical != null and identical.attempt_id == initial and identical.best_stars == 3,"stable attempt and achievement on restart")
	for i: int in 2:
		var version := reopened.consume_help(identical)
		t.check(reopened.locally_confirmed(version),"backup setup")
	var primary := reopened._store.path_for(reopened._store.key_for_definition(t.fixture.id))
	write(primary,"broken primary")
	var recovered := reopened.load_slot(t.fixture)
	t.check(recovered.status == "recovered" and recovered.data.attempt.help_count == 2,"validated backup retains known assistance")
	var repaired := reopened.repair_from_backup(t.fixture)
	var repaired_session := reopened.new_session(t.fixture)
	t.check(reopened.locally_confirmed(repaired) and repaired_session != null and repaired_session.help_count == 2 and repaired_session.best_stars == 3,"repair preserves confirmed attempt and performance highs")
	for suffix: String in [".json",".bak"]:
		var path := reopened._store.path_for(reopened._store.key_for_definition(t.fixture.id),suffix)
		var old: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
		old.definition_revision = int(t.fixture.revision)-1
		write(path,JSON.stringify(old,"",true,true)+"\n")
	var revised := reopened.new_session(t.fixture)
	t.check(revised != null and revised.attempt_id != initial and revised.help_count == 0 and revised.best_stars == 3 and not reopened.status().archive.is_empty(),"revision restart archives original and retains earned access")

static func typed_receipt_order(t: SceneTree, receipt_first: bool) -> void:
	var profile := Profile.new()
	var adapter := Deferred.new()
	var space := Protocol.PRECAMPAIGN
	var server := HOST+"/help-order-"+str(receipt_first)
	t.check(profile.open_space(space,server,ACCOUNT,DEVICE,EPOCH,true,adapter),"v3 receipt-order profile")
	var checkpoint := {"format":"picross-device-checkpoint/v3","progress_space":space,"account_id":ACCOUNT,
		"device_id":DEVICE,"last_request_seq":0,"last_request_hash":null,"response_status":null,"response_body":null}
	t.check(profile.bind_checkpoint(checkpoint,EPOCH),"v3 receipt-order checkpoint")
	var live := profile.new_session(t.fixture)
	var version := profile.save(live,live.view_state)
	var saved: Array = adapter.deliveries.back()
	saved[1].call(saved[0],true)
	var req := profile.prepare(version,0)
	if req.is_empty():
		t.check(false,"earlier immutable request is in flight")
		return
	var remote_ops := {Session.new_uuid():"reveal",Session.new_uuid():"reveal"}
	var receipt := reply(req,"conflict_saved",1,Session.new_uuid())
	receipt.merge({"progress_space":space,"format":"picross-sync/v3","achievement":{
		"id":live.attempt_id,"uses":remote_ops,"completion_uses":remote_ops.duplicate(),"help_count":2,
		"performance":{"ever_solved":true,"best_stars":1}}},true)
	var calls := []
	var target := live.random_reveal_index(func(_first: int, _last: int) -> int: return 0)
	var color := live.reveal_value(target)
	var local := profile.request_help(live,"reveal",target,func(ticket: int) -> void: calls.append(ticket))
	var delivery: Array = adapter.deliveries.back()
	t.check(local > version and live.help_count == 0,"staged reveal is hidden")
	if not receipt_first: delivery[1].call(delivery[0],true)
	t.check(profile.receive(req,EPOCH,409,receipt),"accept bound response to earlier request")
	profile.refresh_achievement(live)
	if receipt_first:
		t.check(live.player.cells[target] == -1 and live.help_uses.is_empty() and calls.is_empty(),"server receipt cannot release local help")
	delivery[1].call(delivery[0],true)
	delivery[1].call(delivery[0],true)
	var resumed := Profile.new()
	t.check(resumed.open_space(space,server,ACCOUNT,DEVICE,EPOCH),"reopen v3 journal with conflict")
	var disk := resumed.new_session(t.fixture)
	t.check(calls == [local] and live.help_count == 3 and live.completion_uses == remote_ops and live.best_stars == 1,"one local release retains remote uses and frozen score")
	t.check(disk != null and disk.help_uses == live.help_uses and disk.completion_uses == live.completion_uses and disk.best_stars == live.best_stars,"reopened metadata equals live state")
	t.check(live.player.history.size() == 1 and live.player.cells[target] == color and disk.player.cells == live.player.cells and profile.status().entries[str(version)].status == "conflict_saved","only local cell applied and remote conflict retained")
	t.check(profile.request_help(live,"reveal",live.random_reveal_index(),Callable()) == 0,"known typed stock rejects next click")

static func reveal_candidates(t: SceneTree) -> void:
	var mixed := Session.new({"width":6, "height":1, "solution":[[0,2,1,1,1,0]]})
	mixed.player.cells.assign([-1,-1,2,-1,0,1])
	t.check(mixed.has_reveal_candidate(), "KR-C01 mixed grid offers reveal")
	for ordinal: int in range(2):
		var target := mixed.random_reveal_index(func(first: int, last: int) -> int:
			t.check(first == 0 and last == 1, "KR-C01 index range covers each eligible cell exactly once")
			return ordinal)
		t.check(target == [1,3][ordinal] and mixed.reveal_value(target) == [2,1][ordinal],
			"KR-C01 exclude unknown background, existing fills and X")
	mixed.player.cells[1] = 2
	t.check(mixed.random_reveal_index() == 3, "KR-C02 only candidate selected")
	mixed.player.cells[3] = 0
	t.check(not mixed.has_reveal_candidate() and mixed.random_reveal_index() == -1 and not mixed.is_solution(),
		"KR-C02 wrong confirmed cells do not make a target")

static func typed_help(t: SceneTree) -> void:
	reveal_candidates(t)
	var profile := Profile.new()
	t.check(profile.open_guest(Protocol.PRECAMPAIGN,true),"typed guest")
	var session := profile.new_session(t.fixture)
	if session == null:
		t.check(false,"typed attempt")
		return
	t.check(profile.request_help(session,"check",-1,Callable()) == 0,"empty check is free")
	var origin := session.attempt_id
	t.check(profile.request_help(session,"reveal",0,Callable()) == 0 and session.help_count == 0, "KR-C02 unknown background rejected at model boundary")
	for i: int in range(3):
		var target := session.random_reveal_index()
		var color := session.reveal_value(target)
		t.check(profile.request_help(session,"reveal",target,Callable()) > 0,"reveal an eligible unknown cell")
		t.check(color > 0 and session.player.cells[target] == color and session.checked_errors().is_empty(),"revealed exact positive color")
		t.check(profile.request_help(session,"reveal",target,Callable()) == 0,"confirmed target is free")
		t.check(profile.request_help(session,"check",-1,Callable()) > 0,"a correct check costs one")
		t.check(session.remaining_help("reveal") == 2-i and session.remaining_help("check") == 2-i,"separate stocks")
	t.check(profile.request_help(session,"check",-1,Callable()) == 0 and profile.request_help(session,"reveal",session.random_reveal_index(),Callable()) == 0,"no fourth use")
	session.undo()
	t.check(profile.save(session,session.view_state) > 0,"persist undo")
	var resumed := profile.new_session(t.fixture)
	t.check(resumed.help_count == 6 and resumed.attempt_id == origin and resumed.help_uses == session.help_uses,"resume without refund")
	t.check(profile.new_attempt(resumed) > 0 and resumed.help_count == 0 and resumed.attempt_id != origin,"fresh typed stocks")

	var pending := []
	for index: int in resumed.player.cells.size():
		var color := int(resumed.definition.solution[index / resumed.player.width][index % resumed.player.width])
		if color > 0: pending.append({"index":index,"before":-1,"after":color})
	var final: Dictionary = pending.pop_back()
	t.check(resumed.player.commit(pending) and profile.save(resumed,resumed.view_state) > 0,"store almost finished attempt")
	t.check(profile.request_help(resumed,"reveal",final.index,Callable()) > 0 and resumed.completed and resumed.completion_help_count == 1 and resumed.best_stars == 2,"finishing reveal is included in the score")
	t.check(profile.new_attempt(resumed) > 0 and resumed.best_stars == 2 and resumed.remaining_help("reveal") == 3 and not resumed.reveal().is_empty(),"fresh attempt keeps earned picture and stars")
	var delayed := Profile.new()
	var adapter := Deferred.new()
	t.check(delayed.open_space(Protocol.PRECAMPAIGN,HOST+"/b-delayed",ACCOUNT,DEVICE,EPOCH,true,adapter),"isolated deferred B profile")
	var hidden := delayed.new_session(t.fixture)
	var calls: Array[int] = []
	var ticket := delayed.request_help(hidden,"reveal",final.index,func(local: int) -> void: calls.append(local))
	var other := hidden.random_reveal_index(func(_first: int, _last: int) -> int: return 0)
	t.check(other != final.index and delayed.request_help(hidden,"reveal",other,Callable()) == 0,
		"KR-C03 pending publication blocks a second target")
	t.check(ticket > 0 and hidden.player.cells[final.index] == -1 and hidden.help_uses.is_empty(),"typed reveal hidden before receipt")
	var delivery: Array = adapter.deliveries.back()
	var foreign: Dictionary = delivery[0].duplicate(true)
	foreign.local += 1
	delivery[1].call(foreign,true)
	delivery[1].call(delivery[0],false)
	t.check(hidden.player.cells[final.index] == -1 and hidden.remaining_help("reveal") == 3,"failed and foreign receipts publish nothing")
	delayed.retry_local()
	delivery = adapter.deliveries.back()
	delivery[1].call(delivery[0],true)
	delivery[1].call(delivery[0],true)
	t.check(hidden.player.cells[final.index] == final.after and hidden.remaining_help("reveal") == 2 and hidden.help_count == 1
		and hidden.player.cells[other] == -1 and calls == [ticket],"matching repeated receipt publishes the original target once")

	# A bound server receipt can correct this attempt's provisional completion.
	var reader = preload("res://model/account_save_store.gd").new()
	reader.space = Protocol.PRECAMPAIGN
	var provisional := {"id":origin,"help_count":0,"uses":{},"completion_uses":{}}
	reader.remember_typed(reader.highs,t.fixture.id,provisional,-1)
	var confirmed := provisional.duplicate(true)
	var operation := Session.new_uuid()
	confirmed.uses[operation] = "reveal"
	confirmed.completion_uses[operation] = "reveal"
	confirmed.help_count = 1
	var data := {"definition_id":t.fixture.id,"attempt":confirmed,"performance":{"ever_solved":true,"best_stars":2}}
	reader.with_highs(data,2)
	t.check(data.attempt.completion_uses.size() == 1 and data.performance.best_stars == 2,"bound receipt corrects provisional three stars")
	reader.remember_typed(reader.highs,t.fixture.id,data.attempt,2)
	t.check(reader.valid_typed_highs(reader.highs),"accepted journal score matches frozen basis")
	reader.highs[t.fixture.id].completions[origin] = 3
	t.check(not reader.valid_typed_highs(reader.highs),"journal rejects inconsistent derived stars")
