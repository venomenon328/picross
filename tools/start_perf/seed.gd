extends SceneTree
# Offline preparation only. Batch a quiescent ledger, then reopen through
# AccountProfile. Every snapshot uses real Player, Session and Store validators.
const P = preload("res://model/account_profile.gd")
const A = preload("res://model/sync_access.gd")
const S = P.Protocol.PRECAMPAIGN
const ID = "11750000-0000-4000-8000-000000000001"
const DEVICE = "11750000-0000-4000-8000-000000000002"
const GENERATION = "11750000-0000-4000-8000-000000000003"

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var access := A.new()
	assert(access.server == "http://127.0.0.1:1/start-perf")
	assert(not DirAccess.dir_exists_absolute("user://p1"))
	var ids := P.Definition.catalog_ids()
	assert(ids.size() == int(OS.get_environment("SP_COUNT")), P.Definition.Registry.load_error)
	var played := OS.get_environment("SP_STATE") == "played"
	for guest: bool in [true,false]:
		var profile := P.new()
		assert(open_profile(profile,access,guest,true))
		if played: populate(profile,ids)
		var fresh := P.new()
		assert(open_profile(fresh,access,guest,false))
		assert(fresh._state.slots.size() == (ids.size()*4/5 if played else 0))
		if played:
			var first := P.Definition.load_fixture(ids[0])
			var session := fresh.new_session(first)
			assert(session.player.cursor == 3 and fresh.update_recent(session))
			session.redo()
			assert(session.player.cursor == 4 and session.player.cells[3] == 1)
			session.undo()
			assert(session.player.cursor == 3 and session.player.cells[3] == -1)
			var replay := fresh.new_session(P.Definition.load_fixture(ids[2]))
			assert(replay.best_stars == 3 and not replay.completed and replay.player.cursor == 7)
	var data := {"server":access.server,"account_id":ID,"device_id":DEVICE,"generation":GENERATION,
		"username":"study","token":"","expires_at":"2000-01-01T00:00:00Z"}
	assert(await access.publish(access.session_path(ID),data))
	assert(await access.choose(""))
	print("SP_VALID ",ids.size()," ",played)
	quit()

func open_profile(p: P, a: A, guest: bool, create: bool) -> bool:
	return p.open_guest(S,create) if guest else p.open_space(S,a.server,ID,DEVICE,GENERATION,create)

func populate(p: P, ids: Array[String]) -> void:
	var saves := p._store.root
	assert(DirAccess.make_dir_recursive_absolute(saves) == OK)
	for i: int in range(ids.size()):
		var key := ids[i]
		var d := P.Definition.load_fixture(key)
		assert(key == "pz-sp-%03d" % i and P.Definition.validate(d).is_empty())
		var role := i % 5
		if role == 4: continue
		var session := P.Session.new(d)
		session.start_attempt(S)
		session.attempt_id = "11750001-0000-4000-8000-%012d" % (i*2+int(p._guest))
		var path := saves.path_join(key)
		if role in [1,2]:
			for y: int in range(session.player.height):
				var row := []
				for x: int in range(session.player.width):
					var value := int(d.solution[y][x])
					if value > 0: row.append({"index":y*session.player.width+x,"before":-1,"after":value})
				assert(session.player.commit(row))
			session.evaluate()
			assert(session.completed and session.best_stars == 3)
			if role == 2:
				snapshot(p,session,path+".bak")
				session.start_attempt(S)
				session.attempt_id = "11750002-0000-4000-8000-%012d" % (i*2+int(p._guest))
		if role != 1:
			var count := int([4,0,8,24][role])
			for j: int in range(count):
				assert(session.player.commit([{"index":j,"before":-1,"after":1}]))
			session.evaluate()
			session.undo()
			assert(not session.completed and session.player.cursor == count-1)
		var data := snapshot(p,session,path+".json")
		var progress := P.Protocol.progress(data,S)
		assert(P.Protocol.valid_progress(progress,key,S))
		p._state.local += 1
		p._state.slots[key] = {"local":p._state.local,"digest":JSON.stringify(progress,"",true,true).sha256_text()}
		if not p._guest: p._state.revisions[key] = {"server":1,"confirmed_local":p._state.local}
	assert(p._begin())
	assert(p._publish(p._state))
	p._journal.release()

func snapshot(p: P, session: P.Session, path: String) -> Dictionary:
	var data := p._store.slot_snapshot(session,session.view_state)
	assert(p._store.validate_slot(data,session.definition).is_empty())
	P.Store.remember(p._state.highs,data,p._guest,session.best_stars)
	var f := FileAccess.open(path,FileAccess.WRITE)
	assert(f != null and f.store_line(JSON.stringify(data,"",true,true)))
	f.close()
	assert(p._store._parse(path,session.definition).status == "valid")
	return data
