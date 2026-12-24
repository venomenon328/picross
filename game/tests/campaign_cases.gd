extends RefCounted
## Campaign data, access and recorded choices. Everything here is synthetic.
const Data = preload("res://model/campaign_data.gd")
const Access = preload("res://model/campaign_access.gd")
const Choices = preload("res://model/campaign_choices.gd")
const State = preload("res://model/catalog_state.gd")
const Profile = preload("res://model/account_profile.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Session = preload("res://model/session.gd")
const Definition = preload("res://model/definition.gd")
const Cases = preload("res://tests/sync_cases.gd")
const Timing = preload("res://model/attempt_time.gd")
const Clock = preload("res://tests/attempt_time_cases.gd").Clock
const FIXTURES := "res://tests/fixtures/campaign/"

static func run(t: SceneTree) -> void:
	forms(t)
	order(t)
	example(t)
	tour(t)
	choices(t)
	interrupted(t)
	profile(t)

static func fixture(name: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(FIXTURES + name))

static func pz(names: String) -> Array:
	return Array(names.split(" ", false)).map(func(name: String) -> String: return "pz-test-" + name)

static func best(ids: Array, value: int = 3) -> Dictionary:
	var result := {}
	for id: String in ids: result[id] = value
	return result

## The same table as tools/test_campaign_data.py.
static func forms(t: SceneTree) -> void:
	var original: Dictionary = fixture("example.json")
	var puzzles := {"pz-test-hidden":false}
	for node: Dictionary in original.chapters[0].nodes: puzzles[node.puzzle] = true
	var table: Dictionary = fixture("forms.json")
	var decoded := Data.decode(FileAccess.get_file_as_bytes(FIXTURES + "example.json"), puzzles)
	t.check(decoded.error.is_empty() and decoded.chapters == original.chapters, "KAMP-C example loads")
	for row: Dictionary in table.raw:
		var result := Data.decode(row.text.to_utf8_buffer(), puzzles)
		t.check(result.rule == row.rule and not result.error.is_empty() and result.chapters.is_empty(), "KAMP-C raw form rejected: %s (%s)" % [row.name, result.rule])
	for row: Dictionary in table.edits + table.valid:
		var value: Dictionary = original.duplicate(true)
		for change: Array in row.set:
			var target: Variant = value
			for key: Variant in change[0].slice(0, -1): target = target[key]
			target[change[0][-1]] = change[1]
		var result := Data.decode(JSON.stringify(value).to_utf8_buffer(), puzzles)
		t.check(result.rule == row.get("rule", "") and result.chapters.is_empty() == row.has("rule"), "KAMP-C form: %s (%s)" % [row.name, result.error])
	for raw: PackedByteArray in [PackedByteArray([255]), PackedByteArray([34, 237, 160, 128, 34])]:
		t.check(Data.decode(raw, puzzles).rule == "json", "KAMP-C invalid UTF-8 rejected")
	t.check(Data.released(original.chapters).is_empty(), "KAMP-C a draft stays out of the regular campaign")
	var actual := Data.load_file()
	t.check(actual.error.is_empty() and Data.load_file("res://data/missing.json").rule == "json", "KAMP-C bundled file is valid, a missing one is an error: " + actual.error)

static func order(t: SceneTree) -> void:
	var puzzles := {}
	var chapter := func(id: String, kind: String, status: String) -> Dictionary:
		var text := FileAccess.get_file_as_string(FIXTURES + "example.json")
		for part: String in ["pz-test-", "\"test-"]: text = text.replace(part, part + id + "-")
		var value: Dictionary = JSON.parse_string(text).chapters[0]
		value.merge({"id":id, "kind":kind, "status":status, "map":id}, true)
		for node: Dictionary in value.nodes: puzzles[node.puzzle] = true
		return value
	var first: Dictionary = chapter.call("one", "geographic", "released")
	var second: Dictionary = chapter.call("two", "geographic", "draft")
	var bonus: Dictionary = chapter.call("dream", "bonus", "released")
	for row: Array in [[[first, second, bonus], ""], [[second, first], "release"], [[bonus, first], "order"], [[first, first], "ids"]]:
		t.check(Data.validate({"format":Data.FORMAT, "chapters":row[0]}, puzzles).get("rule", "") == row[1], "KAMP-C chapter order: " + row[1])
	t.check(Data.released([first, second, bonus]) == [first, bonus], "KAMP-C only released chapters are regular")

static func walk(t: SceneTree, chapters: Array, names: String) -> Dictionary:
	var solved := {}
	for id: String in pz(names):
		t.check(Access.evaluate(chapters, solved).nodes[id].state == "open", "KAMP-C open on the route: " + id)
		solved[id] = 1
	return solved

static func example(t: SceneTree) -> void:
	var chapters: Array = fixture("example.json").chapters
	var fresh := Access.evaluate(chapters, {})
	var regular := {}
	var masters := []
	for node: Dictionary in chapters[0].nodes:
		t.check((fresh.nodes[node.puzzle].state == "open") == (node.role == "start"), "KAMP-C a fresh chapter opens exactly its starts")
		if node.role == "master": masters.append(node.puzzle)
		else: regular[node.puzzle] = 1
	t.check(fresh.chapters[0].open and fresh.chapters[0].miles_available == 50 and fresh.chapters[0].miles == 0 and fresh.nodes["pz-test-a1"].lock == {"condition":"path", "current":0, "required":1, "chapter":"ostasien"}, "KAMP-C fresh totals and path lock")
	for row: Array in [["s1 j1 b1 b2 b3 j2 e1 e2", "z3", 9], ["s1 j1 b1 b2 b3 j2 d1 d2 d3", "z2", 10], ["s1 j1 b1 b2 b3 j2 c1 c2 c3 c4", "z1", 11], ["s1 s2 s3 j1 a1 a2 a3 a4 j2 c1 c2 c3 c4", "z1", 14]]:
		var solved := walk(t, chapters, row[0])
		var at_gate := Access.evaluate(chapters, solved)
		t.check(at_gate.nodes["pz-test-" + row[1]].state == "open" and at_gate.chapters[0].miles >= 16 and solved.size() + 1 == row[2], "KAMP-C route reaches the goal after %d puzzles" % row[2])
	var short := walk(t, chapters, "s1 j1 a1 a2 a3 a4 j2 c1 c2 c3 c4")
	var before := Access.evaluate(chapters, short)
	t.check(before.nodes["pz-test-z1"].lock == {"condition":"miles", "current":14, "required":16, "chapter":"ostasien"}, "KAMP-C miles lock names current and required value")
	t.check(before.nodes["pz-test-m1"].lock == {"condition":"path", "current":0, "required":1, "chapter":"ostasien"}, "KAMP-F a master names its unsolved goal first")
	var ended := walk(t, chapters, "s1 j1 b1 b2 b3 j2 e1 e2 z3")
	t.check(Access.evaluate(chapters, ended).nodes["pz-test-m3"].lock == {"condition":"miles", "current":18, "required":22, "chapter":"ostasien"}, "KAMP-F behind its goal a master names the missing miles")
	for id: String in ["pz-test-d1", "pz-test-d2"]: ended[id] = 1
	t.check(Access.evaluate(chapters, ended).nodes["pz-test-m3"].state == "open", "KAMP-F goal and miles open the master")
	var all := Access.evaluate(chapters, regular)
	t.check(all.chapters[0].miles == 41 and masters.size() == 3 and masters.all(func(id: String) -> bool: return all.nodes[id].state == "open"), "KAMP-C all regular puzzles open every master")
	t.check(all.chapters[0].goal and all.chapters[0].stars == 25 and all.tour.completed and not all.tour.all_solved, "KAMP-C one star per puzzle is enough")
	t.check(Access.evaluate(chapters, null).is_empty() and Access.progress({}, false) == null, "KAMP-C unconfirmed slots yield no result")
	# A blocked slot is unsolved, everything else keeps its state.
	var states := {}
	for id: String in ["pz-test-s1", "pz-test-s2", "pz-test-a1"]:
		var item := Session.new(t.fixture)
		item.completed = id != "pz-test-a1"
		item.best_stars = 2 if item.completed else 0
		states[id] = State.new(item, "error" if id == "pz-test-s2" else "loaded", "")
	var known: Dictionary = Access.progress(states, true)
	t.check(known == {"pz-test-s1":2}, "KAMP-C catalog projection counts only earned slots")
	var blocked := Access.evaluate(chapters, known)
	t.check(blocked.nodes["pz-test-s2"].state == "open" and blocked.nodes["pz-test-j1"].state == "open", "KAMP-C a blocked slot locks nothing")

static func plain(id: String, kind: String, count: int) -> Dictionary:
	var nodes := []
	for index: int in count:
		nodes.append({"puzzle":"%s-%d" % [id, index], "role":"goal" if index == 0 else "start", "miles":1, "gate":0, "after":[]})
	return {"id":id, "kind":kind, "nodes":nodes, "junctions":[]}

static func tour(t: SceneTree) -> void:
	var chapters := [plain("one", "geographic", 70), plain("two", "geographic", 70), plain("dream", "bonus", 5), plain("space", "bonus", 5)]
	var none := Access.evaluate(chapters, {})
	t.check(none.chapters.map(func(row: Dictionary) -> bool: return row.open) == [true, false, false, false], "KAMP-C only the first chapter is open")
	t.check(none.chapters[1].lock == {"condition":"goal", "current":0, "required":1, "chapter":"one"} and none.nodes["two-1"].lock.condition == "chapter" and none.chapters[2].lock.condition == "tour", "KAMP-C chapter locks name their condition")
	var side := best(["one-1", "one-2"])
	t.check(not Access.evaluate(chapters, side).chapters[1].open, "KAMP-C other puzzles do not open the next chapter")
	side["one-0"] = 1
	var next := Access.evaluate(chapters, side)
	t.check(next.chapters[1].open and not next.tour.completed, "KAMP-C the first goal opens the next chapter")
	t.check(Access.evaluate(chapters, {"two-3":1}).chapters[1].open, "KAMP-C a visited chapter stays open")
	var solved := {}
	for index: int in 110: solved["%s-%d" % ["one" if index < 70 else "two", index % 70]] = 3
	t.check(Access.evaluate(chapters, solved).tour.bonus.state == "choice", "KAMP-C 330 stars offer one bonus chapter")
	solved["one-1"] = 2
	var below := Access.evaluate(chapters, solved, {"bonus":null})
	t.check(below.tour.completed and below.tour.stars == 329 and below.tour.bonus.state == "locked" and below.chapters[2].lock == {"condition":"stars", "current":329, "required":330, "chapter":""}, "KAMP-C 329 stars stay below the first threshold")
	solved["one-1"] = 3
	solved.erase("two-0")
	solved["two-41"] = 3
	var untoured := Access.evaluate(chapters, solved)
	t.check(untoured.tour.stars == 330 and not untoured.tour.completed and untoured.tour.bonus.state == "locked", "KAMP-C stars alone do not complete the tour")
	solved.erase("two-41")
	solved["two-0"] = 3
	var chosen := Access.evaluate(chapters, solved, {"bonus":"space"})
	t.check(chosen.chapters[3].open and not chosen.chapters[2].open and chosen.chapters[2].lock.required == 420 and chosen.tour.bonus.state == "chosen", "KAMP-C the chosen bonus chapter opens, the other names 420")
	solved["dream-0"] = 3
	var second := Access.evaluate(chapters, solved)
	t.check(second.chapters[2].open and not second.chapters[3].open and second.tour.bonus.state == "chosen", "KAMP-C a solved bonus puzzle keeps its chapter without a record")
	t.check(Access.evaluate(chapters, solved, {"bonus":"space"}).chapters.all(func(row: Dictionary) -> bool: return row.open), "KAMP-C two devices lose no bonus chapter")
	solved.erase("dream-0")
	for index: int in range(40, 70): solved["two-%d" % index] = 3
	t.check(Access.evaluate(chapters, solved).tour.bonus.state == "all" and Access.evaluate(chapters, solved).chapters[2].open, "KAMP-C 420 stars open both")
	solved["one-1"] = 2
	var almost := Access.evaluate(chapters, solved)
	t.check(almost.tour.stars == 419 and almost.tour.bonus.state == "choice" and not almost.chapters[2].open, "KAMP-C 419 stars still ask for one choice")
	solved["one-1"] = 3
	for id: String in ["dream", "space"]:
		for index: int in 5: solved["%s-%d" % [id, index]] = 3
	var done := Access.evaluate(chapters, solved)
	t.check(done.tour.completed and done.tour.all_solved and done.tour.all_stars and done.tour.stars == 450, "KAMP-C tour, all solved and all stars are separate results")
	solved["one-1"] = 1
	done = Access.evaluate(chapters, solved)
	t.check(done.tour.all_solved and not done.tour.all_stars, "KAMP-C missing stars do not touch the solved result")
	t.check(Access.evaluate([], {}).tour == {"completed":false, "all_solved":false, "all_stars":false, "solved":0, "puzzles":0, "stars":0, "bonus":{"state":"none", "chosen":null, "first":330, "every":420}}, "KAMP-C the empty campaign completes nothing")

static func folder(name: String) -> String:
	var path: String = Cases.Store.test_root_override.path_join("campaign").path_join(name)
	DirAccess.make_dir_recursive_absolute(path)
	return path

static func opened(root: String, solved: Array, adapter: RefCounted) -> Choices:
	var result := Choices.new(root, "core-test", fixture("example.json").chapters, adapter)
	result.load_record()
	result.stage(0, best(pz(" ".join(solved))))
	result.confirm(0)
	result.store()
	return result

static func answer(adapter: Cases.Deferred, success: bool) -> void:
	var delivery: Array = adapter.deliveries.pop_back()
	delivery[1].call(delivery[0], success)

static func choices(t: SceneTree) -> void:
	var adapter := Cases.Deferred.new()
	var root := folder("choices")
	var store := opened(root, ["s1", "j1"], adapter)
	t.check(not store.pending() and not FileAccess.file_exists(store.path) and adapter.deliveries.is_empty(), "KAMP-C nothing to record writes nothing")
	# Published but unconfirmed completions change nothing yet, the order counts.
	store.stage(5, best(pz("s1 j1 b1")))
	store.stage(6, best(pz("s1 j1 b1 a1")))
	store.confirm(4)
	t.check(store.record.junctions.is_empty() and not store.pending(), "KAMP-C no choice before the matching confirmation")
	store.confirm(6)
	t.check(store.record.junctions == {"test-first":"quiet"} and store.store(), "KAMP-C the first completed entry is the choice")
	t.check(store.pending(), "KAMP-C the write waits for its own ticket")
	answer(adapter, true)
	t.check(not store.pending() and Choices.read(store.path, "core-test").value == store.record, "KAMP-C confirmed choice is on disk")
	store.stage(7, best(pz("s1 j1 a1")))
	store.confirm(7)
	t.check(store.record.junctions == {"test-first":"quiet"} and not store.pending(), "KAMP-C a recorded choice never changes")
	# A new device or lost file: one solved entry is clear, several are not.
	var clear := opened(folder("derived"), ["a1", "a2", "e1"], adapter)
	t.check(clear.record.junctions == {"test-first":"wide", "test-second":"quiet"}, "KAMP-C a single solved entry is derived")
	var unknown := opened(folder("unknown"), ["a1", "b1"], adapter)
	t.check(unknown.record.junctions.is_empty() and not FileAccess.file_exists(unknown.path), "KAMP-C several solved entries stay unknown")
	# The explicit bonus choice needs the offer of the access model.
	var offer := {"chapters":[{"id":"dream", "kind":"bonus"}, {"id":"space", "kind":"bonus"}, {"id":"one", "kind":"geographic"}], "tour":{"bonus":{"state":"choice"}}}
	var refused := offer.duplicate(true)
	refused.tour.bonus.state = "locked"
	t.check(not store.choose_bonus("dream", refused) and not store.choose_bonus("one", offer) and not store.choose_bonus("dream", {}), "KAMP-C no bonus choice without an offer")
	t.check(store.choose_bonus("dream", offer) and not store.choose_bonus("space", offer) and store.store(), "KAMP-C the first bonus choice is final")
	answer(adapter, true)
	# Unknown rows survive, another process's earlier record wins.
	Cases.write(store.path, '{"format":"picross-campaign-choices/v1","progress_space":"core-test","junctions":{"later-junction":"arm","test-second":"quiet"},"bonus":null}')
	var merged := opened(root, ["c1", "a1"], adapter)
	t.check(merged.record.junctions == {"later-junction":"arm", "test-second":"quiet", "test-first":"wide"}, "KAMP-C unknown junctions are kept")
	var other := opened(root, [], adapter)
	Cases.write(store.path, FileAccess.get_file_as_string(store.path).replace("null", '"space"'))
	other.stage(1, best(pz("a1")))
	other.confirm(1)
	t.check(other.choose_bonus("dream", offer) and other.store() and other.record.bonus == "space" and other.record.junctions["test-first"] == "wide", "KAMP-C a value on disk never changes")
	var valid := FileAccess.get_file_as_string(store.path)
	for invalid: String in ["", "null", valid + "x", valid.replace("choices/v1", "choices/v2"), valid.replace("core-test", "other"), valid.replace('"space"', "1"), valid.replace('"space"', '""'), valid.replace('"wide"', "null"), valid.replace('"bonus"', '"note"'), valid.replace("}\n", ',"note":1}\n'), valid.replace('"wide"', '"wide","test-first":"quiet"'), valid.replace("later-junction", "Later"), " ".repeat(16384) + valid]:
		t.check(Choices.decode(invalid.to_utf8_buffer(), "core-test").is_empty(), "KAMP-C closed choice form")
	t.check(not Choices.decode(valid.to_utf8_buffer(), "core-test").is_empty(), "KAMP-C exact choice form accepted")

static func interrupted(t: SceneTree) -> void:
	var adapter := Cases.Deferred.new()
	var root := folder("interrupted")
	var store := opened(root, ["a1"], adapter)
	answer(adapter, true)
	var original := FileAccess.get_file_as_bytes(store.path)
	store.stage(1, best(pz("a1 c1")))
	store.confirm(1)
	for step: String in ["open", "after_temp", "replace"]:
		store.fail_step = step
		t.check(not store.store() and store.pending() and not store.error.is_empty() and FileAccess.get_file_as_bytes(store.path) == original, "KAMP-C interrupted write keeps the file: " + step)
		t.check(Choices.read(store.path, "core-test").value.junctions == {"test-first":"wide"}, "KAMP-C a fresh start reads the old record: " + step)
	store.fail_step = ""
	t.check(store.store() and store.error.is_empty() and store.record.junctions == {"test-first":"wide", "test-second":"wide"}, "KAMP-C the next attempt publishes both choices")
	# A failed browser ticket is retried with a new one, a foreign reply is ignored.
	var stale: Array = adapter.deliveries.back()
	answer(adapter, false)
	t.check(store.pending() and not store.error.is_empty() and store.store() and adapter.deliveries.size() == 1, "KAMP-C a failed ticket is asked again")
	stale[1].call(stale[0], true)
	t.check(store.pending(), "KAMP-C an old reply confirms nothing")
	answer(adapter, true)
	t.check(not store.pending() and store.error.is_empty(), "KAMP-C the matching ticket confirms")
	# An unreadable original stays in place until its copy exists, and only once.
	var kept := root.path_join("campaign-choices.invalid")
	Cases.write(store.path, "damaged one")
	var damaged := Choices.new(root, "core-test", fixture("example.json").chapters, adapter)
	damaged.load_record()
	t.check(damaged.record == {"junctions":{}, "bonus":null} and not FileAccess.file_exists(kept), "KAMP-C reading a damaged file writes nothing")
	damaged.stage(0, best(pz("b1")))
	damaged.confirm(0)
	damaged.fail_step = "invalid"
	t.check(not damaged.store() and FileAccess.get_file_as_string(store.path) == "damaged one", "KAMP-C no write without the safety copy")
	damaged.fail_step = "replace"
	t.check(not damaged.store() and FileAccess.get_file_as_string(kept) == "damaged one" and FileAccess.get_file_as_string(store.path) == "damaged one", "KAMP-C the copy exists before the exchange")
	damaged.fail_step = ""
	t.check(damaged.store() and Choices.read(store.path, "core-test").value.junctions == {"test-first":"quiet"}, "KAMP-C a damaged file is replaced after the copy")
	Cases.write(store.path, "damaged two")
	opened(root, ["b1"], adapter)
	t.check(FileAccess.get_file_as_string(kept) == "damaged one" and Choices.read(store.path, "core-test").status == "valid", "KAMP-C the first copy is kept once")
	# A path that cannot be inspected is never replaced.
	var closed := folder("closed")
	DirAccess.make_dir_absolute(closed.path_join("campaign-choices.json"))
	var unavailable := opened(closed, ["b1"], adapter)
	t.check(unavailable.pending() and not unavailable.error.is_empty() and unavailable.record.junctions == {"test-first":"quiet"} and DirAccess.dir_exists_absolute(unavailable.path), "KAMP-C an unavailable file keeps the choice in memory")

static func fill(session: Session, open_cells: int = 0) -> Array:
	var cells := []
	for index: int in session.player.cells.size():
		if session.reveal_value(index) > 0: cells.append({"index":index, "before":-1, "after":session.reveal_value(index)})
	var left := cells.slice(cells.size() - open_cells)
	session.player.commit(cells.slice(0, cells.size() - open_cells))
	session.evaluate()
	return left

static func solve(p: Profile, session: Session) -> int:
	fill(session)
	return p.save(session, session.view_state)

static func begin(p: Profile, definition: Dictionary) -> Session:
	var session := p.new_session(definition)
	if session != null and session.progress_space == Protocol.PRECAMPAIGN: session.bind_time(p.time_profile(), Timing.Origin.FRESH, Clock.new())
	return session

static func bytes(root: String) -> Dictionary:
	var result := {}
	for name: String in DirAccess.get_files_at(root):
		if not name.begins_with("campaign-choices"): result[name] = FileAccess.get_sha256(root.path_join(name))
	for name: String in DirAccess.get_directories_at(root):
		for file: String in DirAccess.get_files_at(root.path_join(name)): result[name + "/" + file] = FileAccess.get_sha256(root.path_join(name).path_join(file))
	return result

static func written(root: String) -> bool:
	return Array(DirAccess.get_files_at(root)).any(func(name: String) -> bool: return name.begins_with("campaign-choices"))

static func profile(t: SceneTree) -> void:
	# A junction whose arms are the two small registered fixtures.
	var first: Dictionary = t.fixture
	var second: Dictionary = Definition.load_fixture("t04")
	var chapters := [{"id":"one", "kind":"geographic", "nodes":[], "junctions":[{"id":"fork", "puzzle":"gate", "arms":[
		{"id":"north", "entry":first.id, "sign":null}, {"id":"south", "entry":second.id, "sign":null}]}]}]
	for space: String in ["core-campaign", Protocol.PRECAMPAIGN]:
		var timed := space == Protocol.PRECAMPAIGN
		var label := "%s: " % space
		var adapter := Cases.Deferred.new()
		var p := Profile.new()
		var host := Cases.HOST + "/campaign"
		if not p.open_space(space, host, Cases.ACCOUNT, Cases.DEVICE, Cases.EPOCH, true, adapter, timed):
			t.check(false, label + "KAMP-C isolated profile opens")
			continue
		# Dormant: the whole regular path leaves no trace of the campaign.
		var plain_session := begin(p, first)
		var version := solve(p, plain_session)
		answer(adapter, true)
		p.update_recent(plain_session)
		t.check(version > 0 and p.locally_confirmed(version) and plain_session.completed and not written(p._root), label + "KAMP-C a regular completion records nothing")
		var reopened := Profile.new()
		t.check(reopened.open_space(space, host, Cases.ACCOUNT, Cases.DEVICE, Cases.EPOCH, false, null, timed) and not written(p._root), label + "KAMP-C a regular start touches no choices")
		# Explicitly bound, the solved entry is derived without foreign bytes changing.
		var before := bytes(p._root)
		var store := p.open_campaign_choices(chapters)
		t.check(store != null and store.record.junctions == {"fork":"north"} and written(p._root) and bytes(p._root) == before, label + "KAMP-C choices leave slot, journal and marker bytes alone")
		answer(adapter, true)
		t.check(not store.pending() and p.flush_confirmed(), label + "KAMP-C the choice has its own ticket")
	# The confirmation of the completion decides, and a failed choice blocks nothing.
	var adapter := Cases.Deferred.new()
	var q := Profile.new()
	if not q.open_guest("core-choice", true, adapter):
		t.check(false, "KAMP-C guest profile opens")
		return
	var store := q.open_campaign_choices(chapters)
	var session := q.new_session(second)
	var version := solve(q, session)
	t.check(q.open_campaign_choices(chapters) == null and store.record.junctions.is_empty() and not written(q._root), "KAMP-C an unconfirmed completion is no choice")
	answer(adapter, false)
	t.check(store.record.junctions.is_empty() and not q.locally_confirmed(version), "KAMP-C a failed slot ticket is no choice")
	q.retry_local()
	store.fail_step = "replace"
	answer(adapter, true)
	t.check(q.locally_confirmed(version) and store.record.junctions == {"fork":"south"} and store.pending(), "KAMP-C a confirmed completion chooses its arm")
	t.check(Choices.read(store.path, "core-choice").status == "absent" and q.flush_confirmed() and not q.local_failed(), "KAMP-C a failed choice write leaves the profile playable")
	store.fail_step = ""
	version = solve(q, q.new_session(first))
	answer(adapter, true)
	t.check(q.locally_confirmed(version) and Choices.read(store.path, "core-choice").value.junctions == {"fork":"south"}, "KAMP-C the next completion publishes the earlier choice")
	answer(adapter, true)
	t.check(not store.pending() and not q.choose_campaign_bonus("dream", {}), "KAMP-C the bonus choice needs its offer")
	t.check(Profile.new().open_campaign_choices(chapters) == null, "KAMP-C a closed profile has no choices")
	# A timed reveal completes the puzzle only with its second ticket.
	var h := Profile.new()
	if not h.open_space(Protocol.PRECAMPAIGN, Cases.HOST + "/campaign-help", Cases.ACCOUNT, Cases.DEVICE, Cases.EPOCH, true, adapter, true):
		t.check(false, "KAMP-C timed help profile opens")
		return
	store = h.open_campaign_choices(chapters)
	session = begin(h, first)
	var last: Dictionary = fill(session, 1)[0]
	t.check(h.request_help(session, "reveal", last.index, Callable()) > 0, "KAMP-C last cell is reserved")
	answer(adapter, true)
	t.check(store.record.junctions.is_empty() and not session.completed, "KAMP-C a reserved help is no choice")
	answer(adapter, true)
	t.check(session.completed and store.record.junctions == {"fork":"north"}, "KAMP-C a completing help chooses its arm")
	answer(adapter, true)
	t.check(not store.pending() and h.flush_confirmed() and adapter.deliveries.is_empty(), "KAMP-C no ticket stays open")
