extends SceneTree
# Unmeasured, destructive cases only in a disposable copy of the played profile.
const P = preload("res://model/account_profile.gd")
const Filter = preload("res://ui/catalog.gd")

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var p := P.new()
	assert(ProjectSettings.get_setting("picross/sync/api_base") == "http://127.0.0.1:1/start-perf")
	assert(OS.get_environment("SP_CONTROL") == OS.get_user_data_dir().replace("\\","/"))
	assert(p.open_guest(P.Protocol.PRECAMPAIGN))
	var first := P.Definition.load_fixture("pz-sp-000")
	var replay := P.Definition.load_fixture("pz-sp-002")
	var item := p.new_session(first)
	assert(item.player.cursor == 3 and item.player.history.size() == 4)
	assert(p.recent_record().id == first.id)
	item.redo()
	assert(item.player.cursor == 4 and item.player.cells[3] == 1)
	var other := p.new_session(replay)
	assert(other.best_stars == 3 and not other.completed and not other.reveal().is_empty())
	var catalog := Filter.new()
	catalog.items[replay.id] = other
	catalog.statuses[replay.id] = "loaded"
	for status: String in ["started","solved"]:
		catalog.filters.status = status
		assert(catalog._matches(replay.id))
	catalog.free()
	var path := p._store.path_for(first.id)
	var bytes := FileAccess.get_file_as_bytes(path)
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_string("{")
	file.close()
	var broken := p.load_slot(first)
	assert(broken.status == "error" and p.new_session(first,broken) == null)
	file = FileAccess.open(p._store.path_for(first.id,".bak"),FileAccess.WRITE)
	file.store_buffer(bytes)
	file.close()
	var recovered := p.load_slot(first)
	assert(recovered.status == "recovered")
	var restored := p.new_session(first,recovered)
	assert(restored.player.cursor == 3 and p.repair_from_backup(first,restored) > 0)
	assert(p.load_slot(first).status == "loaded")
	print("SP_CONTROL_OK redo recent replay filters invalid recovered repaired")
	quit()
