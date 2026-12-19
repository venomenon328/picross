extends RefCounted
## Cheap PE-A1/A2 boundary/save cases within the existing native.core process.
const Registry = preload("res://model/content_registry.gd")
const Definition = preload("res://model/definition.gd")
const Session = preload("res://model/session.gd")
const Store = preload("res://model/save_store.gd")
const BackgroundCases = preload("res://tests/background_tests.gd")

static func registry(status: String = "legacy", version: int = 7) -> Dictionary:
	var entry: Dictionary = BackgroundCases.entry("pz-metadata-native", status)
	entry["name"] = "Current name"
	return BackgroundCases.registry(entry, version)

static func capability(enabled: bool) -> Dictionary:
	return {"format":"picross-runtime-background-capability-v1", "runtime_format":"picross-runtime-registry-v6", "profile_id":"picross-background-png2304-v1", "enabled":enabled}

static func reader_cases(runner: SceneTree) -> void:
	var valid: Dictionary = registry()
	runner.check(Registry.validate(valid).is_empty(), "PE-A1 exact v7 shape")
	for field: String in valid:
		var bad: Dictionary = valid.duplicate(true)
		bad.erase(field)
		runner.check(not Registry.validate(bad).is_empty(), "PE-A1 rejects missing v7 root field " + field)
	var future_registry: Dictionary = valid.duplicate(true)
	future_registry.format = "picross-runtime-registry-v9"
	runner.check(not Registry.validate(future_registry).is_empty(), "PE-A1 rejects unknown future registry")
	var extra_root: Dictionary = valid.duplicate(true)
	extra_root["metadata"] = []
	runner.check(not Registry.validate(extra_root).is_empty(), "PE-A1 rejects alternate metadata root")
	for value: Variant in [null, 7, true, [], {}, "", " \t\n", "\u00a0\u2003", "x".repeat(129)]:
		var bad: Dictionary = valid.duplicate(true)
		bad.entries[0].name = value
		runner.check(not Registry.validate(bad).is_empty(), "PE-A1 rejects invalid current name " + str(value))
	for value: String in ["x", "x".repeat(128), " Current name ", "\u00a0x\u00a0"]:
		var good: Dictionary = valid.duplicate(true)
		good.entries[0].name = value
		runner.check(Registry.validate(good).is_empty(), "PE-A1 keeps existing name boundary " + value)
	for field: String in valid.entries[0]:
		var bad: Dictionary = valid.duplicate(true)
		bad.entries[0].erase(field)
		runner.check(not Registry.validate(bad).is_empty(), "PE-A1 rejects missing v7 field " + field)
	var extra: Dictionary = valid.duplicate(true)
	extra.entries[0]["label"] = "alias"
	runner.check(not Registry.validate(extra).is_empty(), "PE-A1 rejects extra v7 field")
	for version: int in range(2, 7):
		var old: Dictionary = BackgroundCases.registry(BackgroundCases.entry(), version)
		if version < 6: old.entries[0].erase("background")
		if version < 4: old.entries[0].erase("added_at")
		if version < 3: old.entries[0].erase("difficulty")
		runner.check(Registry.validate(old).is_empty(), "PE-A1 retains exact old reader v%d" % version)
		old.entries[0]["name"] = "not in old version"
		runner.check(not Registry.validate(old).is_empty(), "PE-A1 old reader rejects added name v%d" % version)
	for status: String in ["legacy", "none", "selected"]:
		var data: Dictionary = registry(status)
		runner.check(Registry.validate(data).is_empty(), "PE-A1 v7 retains background shape " + status)
		runner.check(Registry.validate_capability(data, capability(true), true).is_empty(), "PE-A1 unchanged v6 capability enables " + status)
		runner.check(Registry.validate_capability(data, null, false).is_empty() == (status == "legacy"), "PE-A1 missing capability boundary " + status)
		runner.check(Registry.validate_capability(data, capability(false), true).is_empty() == (status == "legacy"), "PE-A1 disabled capability boundary " + status)
	for value: Variant in [null, {}, [], {"format":"picross-runtime-background-capability-v1"}]:
		runner.check(not Registry.validate_capability(valid, value, true).is_empty(), "PE-A1 malformed existing capability never ignored")
	for field: String in capability(true):
		var bad: Dictionary = capability(true)
		bad[field] = "wrong"
		runner.check(not Registry.validate_capability(valid, bad, true).is_empty(), "PE-A1 rejects capability mismatch " + field)
	var future: Dictionary = capability(true)
	future.runtime_format = "picross-runtime-registry-v7"
	runner.check(not Registry.validate_capability(valid, future, true).is_empty(), "PE-A1 does not invent a new capability generation")
	for status: String in ["legacy", "standard", "none", "selected"]:
		var data: Dictionary = registry(status, 8)
		runner.check(Registry.validate(data).is_empty(), "PE-A2 exact v8 background " + status)
		var requires_capability: bool = status in ["none", "selected"]
		runner.check(Registry.validate_capability(data, null, false).is_empty() != requires_capability, "PE-A2 optional capability boundary " + status)
		runner.check(Registry.validate_capability(data, capability(false), true).is_empty() != requires_capability, "PE-A2 disabled capability boundary " + status)
		runner.check(Registry.validate_capability(data, capability(true), true).is_empty(), "PE-A2 unchanged capability v1/v6 enables " + status)
		runner.check(not Registry.validate_capability(data, {}, true).is_empty(), "PE-A2 invalid existing capability fails " + status)
	for version: int in [6, 7]:
		var old: Dictionary = registry("standard", version)
		if version == 6: old.entries[0].erase("name")
		runner.check(not Registry.validate(old).is_empty(), "PE-A2 does not extend old background reader v%d" % version)
	var image_catalog: Dictionary = registry("standard", 8)
	for field: String in image_catalog.entries[0]:
		var bad: Dictionary = image_catalog.duplicate(true)
		bad.entries[0].erase(field)
		runner.check(not Registry.validate(bad).is_empty(), "PE-A2 rejects missing v8 entry field " + field)
	var extra_image: Dictionary = image_catalog.duplicate(true)
	extra_image.entries[0]["image_revision"] = 1
	runner.check(not Registry.validate(extra_image).is_empty(), "PE-A2 v8 has no extra image entry field")
	for revision: Variant in [null, 0, -1, true, "1", 1.5, 1000001, INF, NAN]:
		var bad: Dictionary = image_catalog.duplicate(true)
		bad.entries[0].background.image_revision = revision
		runner.check(not Registry.validate(bad).is_empty(), "PE-A2 standard needs a bounded preference revision " + str(revision))
	var bad_standard: Dictionary = image_catalog.duplicate(true)
	bad_standard.entries[0].background.asset = registry("selected", 8).entries[0].background.asset
	runner.check(not Registry.validate(bad_standard).is_empty(), "PE-A2 standard cannot own an image")
	for suffix: String in [".png", ".svg", ".webp", ".PNG", ".png.bak"]:
		var candidate: Dictionary = image_catalog.duplicate(true)
		candidate.entries[0].reveal = "art/content/background_a" + suffix
		runner.check(Registry.validate(candidate).is_empty() == (suffix in [".png", ".svg"]), "PE-A2 current reveal type " + suffix)

static func definition(identifier: String, name: String) -> Dictionary:
	return {"schema":2, "id":identifier, "revision":1, "width":2, "height":2,
		"palette":[{"id":1,"color":"224466","symbol":"A"}], "solution":[[1,0],[0,1]],
		"rows":[[{"length":1,"color":1}],[{"length":1,"color":1}]],
		"columns":[[{"length":1,"color":1}],[{"length":1,"color":1}]],
		"reveal":{"version":1,"definition_id":identifier,"name":name,"image":"res://art/fixtures/t01.svg"}}

## The registry is sealed; change a row through a replaced catalog copy.
static func replace_row(id: String, changes: Dictionary) -> void:
	var next: Dictionary = Registry.cached.duplicate(true)
	for row: Dictionary in next.entries:
		if row.id == id: row.merge(changes, true)
	Registry.cached = next

static func save_cases(runner: SceneTree, version: int = 7) -> void:
	var original: Dictionary = Registry.cached
	var data: Dictionary = registry("legacy", version)
	data.categories.append({"id":"renamed-category","name":"Renamed category","order":2})
	data.entries.clear()
	var files: Array[String] = []
	for state: String in ["begun", "solved"]:
		var identifier: String = "pz-metadata-" + state
		var entry: Dictionary = BackgroundCases.entry(identifier, "standard" if version == 8 else "legacy")
		entry.key = "metadata_" + state
		entry.save_slot = entry.key
		entry.definition = "data/fixtures/" + entry.key + ".json"
		entry.reveal = "art/fixtures/t01.svg" if state == "begun" else "art/fixtures/t02.svg"
		entry["name"] = "Before " + state
		data.entries.append(entry)
		var value: Dictionary = definition(identifier, entry.name)
		value.reveal.image = "res://" + entry.reveal
		var path: String = "res://" + entry.definition
		var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
		runner.check(file != null, "PE-A1 isolated definition can be written " + state)
		if file == null:
			for previous: String in files: DirAccess.remove_absolute(previous)
			return
		file.store_string(JSON.stringify(value) + "\n")
		file.close()
		files.append(path)
	runner.check(Registry.validate(data).is_empty(), "PE-A1 synthetic save catalog validates")
	Registry.cached = data
	var store: Store = Store.new(Store.test_root_override + "-pe-a1")
	for state: String in ["begun", "solved"]:
		var key: String = "metadata_" + state
		var entry: Dictionary = Registry.by_key(key)
		var path: String = "res://" + entry.definition
		var definition_bytes: PackedByteArray = FileAccess.get_file_as_bytes(path)
		var old_definition: Dictionary = Definition.load_fixture(key)
		runner.check(Definition.validate(old_definition).is_empty(), "PE-A1 synthetic definition validates " + state)
		var session: Session = Session.new(old_definition)
		runner.check(session.reveal().is_empty() and not old_definition.reveal.name in session.album_title(), "PE-A1/A2 new session remains spoiler-free v%d/%s" % [version, state])
		if state == "begun":
			session.player.commit([{"index":0,"before":-1,"after":1}])
			session.player.commit([{"index":1,"before":-1,"after":0}])
			session.undo()
		else:
			session.player.commit([{"index":0,"before":-1,"after":1},{"index":3,"before":-1,"after":1}])
			session.completed = session.is_solution()
		session.view_state.zoom = 36
		session.view_state.tool = "erase"
		# Compare through the actual JSON boundary: restored numeric view values
		# are floats, while unchanged in-memory player values remain integers.
		var before: Dictionary = JSON.parse_string(JSON.stringify(Store.snapshot(session, session.view_state)))
		runner.check(store.write_slot(session, session.view_state).is_empty(), "PE-A1 actual initial save " + state)
		var save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(store.path_for(key))
		var renamed: Dictionary = {"name": "After " + state, "category_id": "renamed-category"}
		if version == 8: renamed.reveal = str(Registry.by_id(entry.id).reveal).get_basename() + ".png"
		replace_row(entry.id, renamed)
		var current_definition: Dictionary = Definition.load_fixture(key)
		var expected: Dictionary = old_definition.duplicate(true)
		expected.reveal.name = "After " + state
		if version == 8: expected.reveal.image = expected.reveal.image.get_basename() + ".png"
		runner.check(current_definition == expected, "PE-A1/A2 shared loader only overlays current presentation v%d/%s" % [version, state])
		runner.check(Definition.validate(current_definition).is_empty(), "PE-A1/A2 current actual reveal validates v%d/%s" % [version, state])
		if version == 7:
			replace_row(entry.id, {"reveal": str(Registry.by_id(entry.id).reveal).get_basename() + ".png"})
			var unmigrated: Dictionary = Definition.load_fixture(key)
			runner.check(unmigrated.reveal.image == old_definition.reveal.image and not Definition.validate(unmigrated).is_empty(), "PE-A2 v7 cannot acquire current-image overlay without migration " + state)
			replace_row(entry.id, {"reveal": entry.reveal})
		runner.check(Registry.by_id(entry.id).category_id == "renamed-category", "PE-A1 indexed lookup uses current category " + state)
		var loaded: Dictionary = store.load_slot(current_definition)
		runner.check(loaded.status == "loaded", "PE-A1 old save remains compatible " + state)
		if loaded.status == "loaded":
			var restored: Session = Session.new(current_definition)
			Store.apply(loaded.data, restored)
			var restored_data: Dictionary = JSON.parse_string(JSON.stringify(Store.snapshot(restored, restored.view_state)))
			runner.check(restored_data == before, "PE-A1 preserves cells, history, redo, view and completion " + state)
			runner.check(restored.completed == (state == "solved"), "PE-A1 preserves earned completion " + state)
			if state == "begun":
				runner.check(restored.reveal().is_empty() and not "After" in restored.album_title(), "PE-A1 begun title and reveal stay spoiler-free")
				runner.check(restored.player.cursor == 1 and restored.player.history.size() == 2 and restored.player.undo_used, "PE-A1 redo branch and undo flag survive")
				restored.redo()
				runner.check(restored.player.cells[1] == 0, "PE-A1 retained redo still works")
			else:
				runner.check(restored.album_title() == "After solved" and restored.reveal().name == "After solved", "PE-A1 solved title and reveal use current name")
				if version == 8:
					runner.check(restored.reveal().image == expected.reveal.image, "PE-A2 solved reveal uses current PNG resource")
		if version == 8:
			replace_row(entry.id, {"reveal": str(Registry.by_id(entry.id).reveal).get_basename() + ".svg"})
			var returned: Dictionary = Definition.load_fixture(key)
			expected.reveal.image = old_definition.reveal.image
			runner.check(returned == expected and Definition.validate(returned).is_empty(), "PE-A2 PNG to SVG retains current name and definition identity " + state)
			replace_row(entry.id, {"reveal": "art/fixtures/foreign.svg"})
			runner.check(Definition.load_fixture(key).is_empty(), "PE-A2 rejects a foreign live reveal stem " + state)
		runner.check(FileAccess.get_file_as_bytes(path) == definition_bytes, "PE-A1 overlay leaves definition bytes unchanged " + state)
		runner.check(FileAccess.get_file_as_bytes(store.path_for(key)) == save_bytes, "PE-A1 load leaves save bytes unchanged " + state)
		store.reset_slot(key)
	Registry.cached = original
	for path: String in files: DirAccess.remove_absolute(path)
	runner.check(Registry.by_id("T-01").key == "t01", "PE-A1 cached lookup follows replaced catalogs")

static func run(runner: SceneTree) -> void:
	reader_cases(runner)
	save_cases(runner)
	save_cases(runner, 8)
	revision_cases(runner)

static func put(path: String, raw: String) -> void:
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_string(raw)
	file.close()

static func revision_cases(runner: SceneTree) -> void:
	var definition_value: Dictionary = Definition.load_fixture("t01")
	var session := Session.new(definition_value)
	session.player.commit([{"index":0,"before":-1,"after":1}])
	session.player.commit([{"index":1,"before":-1,"after":0}])
	session.undo()
	var current: Dictionary = Store.snapshot(session,session.view_state)
	var older: Dictionary = current.duplicate(true)
	older.definition_revision = int(definition_value.revision)-1
	var current_raw: String = JSON.stringify(current)+"\n"
	var old_raw: String = JSON.stringify(older)+"\n"
	var store := Store.new(Store.test_root_override+"-pe-a3")
	var revision = Store.SaveRevision
	for step: String in ["revision_before_marker","revision_after_marker","revision_after.json","revision_after.bak","revision_after.tmp","revision_before_finish"]:
		put(store.path_for("t01"),old_raw)
		put(store.path_for("t01",".bak"),old_raw)
		put(store.path_for("t01",".tmp"),old_raw)
		var recent: String = revision.recent_path(store)
		put(recent,JSON.stringify({"format":"picross-recent-puzzle-v1","id":definition_value.id,"revision":older.definition_revision})+"\n")
		store.fail_step = step
		runner.check(store.load_slot(definition_value).status == "error","PE-A3 interrupted reset stays blocked "+step)
		runner.check(not store.write_slot(session,session.view_state).is_empty(),"PE-A3 marker prevents save across interrupted reset "+step)
		store.fail_step = ""
		var loaded: Dictionary = store.load_slot(definition_value)
		runner.check(loaded.status == "fresh" and loaded.get("revision_reset",false),"PE-A3 repeated reset completes "+step)
		runner.check(not revision.pending(store,"t01") and not FileAccess.file_exists(recent),"PE-A3 completed reset removes own marker and recent "+step)
		for suffix: String in [".json",".bak",".tmp"]:
			runner.check(not FileAccess.file_exists(store.path_for("t01",suffix)),"PE-A3 old slot side removed "+step+suffix)
		runner.check(store.load_slot(definition_value).status == "fresh","PE-A3 subsequent load has no repeated hint "+step)
	put(store.path_for("t01"),current_raw)
	put(store.path_for("t01",".bak"),old_raw)
	runner.check(store.load_slot(definition_value).status == "loaded","PE-A3 current primary wins over older backup")
	runner.check(FileAccess.get_file_as_string(store.path_for("t01")) == current_raw,"PE-A3 current primary bytes unchanged")
	runner.check(store.write_slot(session,session.view_state).is_empty(),"PE-A3 older backup does not block current save")
	put(store.path_for("t01"),old_raw)
	put(store.path_for("t01",".bak"),current_raw)
	runner.check(store.load_slot(definition_value).status == "recovered","PE-A3 current backup wins over older primary")
	runner.check(not store.write_slot(session,session.view_state).is_empty(),"PE-A3 current backup requires conscious restore")
	runner.check(store.repair_from_backup(definition_value).is_empty(),"PE-A3 conscious current backup restore")
	store.reset_slot("t01")
	for kind: String in ["future","foreign","schema","unreadable","inconsistent","view"]:
		var bad: Dictionary = older.duplicate(true)
		if kind == "future": bad.definition_revision = int(definition_value.revision)+1
		if kind == "foreign": bad.definition_id = "foreign"
		if kind == "schema": bad.schema = 2
		if kind == "inconsistent": bad.cursor = 999
		if kind == "view": bad.view.row_clue_reads[0] = {"anchor":"middle","start":int(older.width),"end":int(older.width)+1}
		var raw: String = "{" if kind == "unreadable" else JSON.stringify(bad)+"\n"
		put(store.path_for("t01"),raw)
		runner.check(store.load_slot(definition_value).status == "error" and FileAccess.get_file_as_string(store.path_for("t01")) == raw,"PE-A3 no auto-deletion of "+kind)
		store.reset_slot("t01")
	put(store.path_for("t01"),old_raw)
	store.fail_step = "revision_after_marker"
	runner.check(store.load_slot(definition_value).status == "error","PE-A3 leaves a bound marker before foreign progress")
	store.fail_step = ""
	put(store.path_for("t01"),current_raw)
	runner.check(store.load_slot(definition_value).status == "error" and FileAccess.get_file_as_string(store.path_for("t01")) == current_raw,"PE-A3 interrupted reset preserves later current primary")
	var marker: String = revision.marker_path(store,"t01")
	var forged: Dictionary = revision.read_marker(marker,definition_value,store)
	forged.files[".json"] = revision.hash_file(store.path_for("t01"))
	put(marker,JSON.stringify(forged)+"\n")
	runner.check(store.load_slot(definition_value).status == "error" and FileAccess.get_file_as_string(store.path_for("t01")) == current_raw,"PE-A3 rehashed marker cannot delete a current save")
	DirAccess.remove_absolute(marker)
	store.reset_slot("t01")
	put(store.path_for("t01"),current_raw)
	DirAccess.make_dir_absolute(marker)
	runner.check(store.load_slot(definition_value).status == "error","PE-A3 foreign marker directory blocks loading")
	runner.check(not store.write_slot(session,session.view_state).is_empty() and FileAccess.get_file_as_string(store.path_for("t01")) == current_raw,"PE-A3 foreign marker directory preserves current save")
	DirAccess.remove_absolute(marker)
	store.reset_slot("t01")
