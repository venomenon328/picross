extends RefCounted
const State = preload("res://model/catalog_state.gd")
const Session = preload("res://model/session.gd")
const Definition = preload("res://model/definition.gd")

static func run(runner: SceneTree) -> void:
	var item: Session = Session.new(Definition.load_fixture("t01"))
	runner.check(State.new(item,"fresh","").attempt == "new", "KAT2 empty validated state is new")
	for state: String in ["fresh", "loaded"]:
		runner.check(not State.new(item,state,"").reset_allowed, "KK valid empty slot has no reset: " + state)
	for state: String in ["error", "recovered", "backup_invalid"]:
		runner.check(State.new(item,state,"").reset_allowed, "KK empty replacement/recovery retains reset: " + state)
	runner.check(State.new(item,"fresh","write failed").reset_allowed, "KK empty slot with write error retains reset")
	item.player.commit([{"index": 0, "before": -1, "after": 0}])
	runner.check(State.new(item,"loaded","").attempt == "started", "KAT2 X-only progress is begun")
	item.undo()
	runner.check(item.player.cursor == 0 and State.new(item,"loaded","").attempt == "started", "KAT2 redo-only history remains begun")
	runner.check(State.new(item,"loaded","").reset_allowed, "KK redo-only history retains reset")
	runner.check(item.reveal().is_empty() and item.album_title() == item.neutral_title(), "KAT2 unfinished labels reveal no motif")
	item = Session.new(Definition.load_fixture("t01"))
	runner.check(State.new(item,"fresh","").attempt == "new", "KAT2 reset state returns to new")
