extends RefCounted
## SLOT-INDEX-A (#1192): registered-key membership through the sealed registry
## index. Synthetic rows only; the original catalog is restored at the end.
const Registry = preload("res://model/content_registry.gd")
const Store = preload("res://model/save_store.gd")
const AccountProfile = preload("res://model/account_profile.gd")

static func row(base: Dictionary, id: String, key: String, slot: String, visible: bool) -> Dictionary:
	var item: Dictionary = base.duplicate(true)
	item.id = id
	item.key = key
	item.save_slot = slot
	item.visible = visible
	return item

static func write(path: String, text: String) -> void:
	var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
	file.store_string(text)
	file.close()

static func listing(root: String) -> Array:
	var names: Array = Array(DirAccess.get_files_at(root))
	names.sort()
	return names

static func run(r: SceneTree) -> void:
	r.check(Registry.has_key("t01"), "SI registry loaded with fixture t01")
	var original: Dictionary = Registry.cached
	var template: Dictionary = Registry.by_key("t01")
	var synthetic: Dictionary = original.duplicate(true)
	synthetic.entries.append(row(template, "pz-slot-index-shown", "si-shown", "si-slot-shown", true))
	synthetic.entries.append(row(template, "pz-slot-index-hidden", "si-hidden", "si-slot-hidden", false))
	Registry.cached = synthetic
	var root: String = Store.test_root_override + "-slot-index"
	DirAccess.make_dir_recursive_absolute(root)
	var store: Store = Store.new(root)

	# Key, ID and slot differ; only the registered key is a member.
	r.check(store.registered("si-shown") and store.key_for_definition("pz-slot-index-shown") == "si-shown", "SI key is the member, ID maps to it")
	r.check(not store.registered("pz-slot-index-shown") and not store.registered("si-slot-shown"), "SI neither definition ID nor save slot replaces the key")
	r.check(store.path_for("si-shown") == root.path_join("si-slot-shown.json") and store.path_for("si-shown", ".bak") == root.path_join("si-slot-shown.bak"), "SI path uses the registered slot")
	r.check(store.registered("si-hidden") and not "si-hidden" in Registry.catalog_ids() and store.path_for("si-hidden", ".tmp") == root.path_join("si-slot-hidden.tmp"), "SI invisible registered entry keeps its slot")

	# Foreign, empty and path-like keys and bad suffixes never reach the disk.
	write(root.path_join("si-slot-shown.json"), "foreign bytes")
	var before: Array = listing(root)
	for key: String in ["", "zz-foreign", "../si-shown", "si-shown/../si-shown", "si-shown.json", "SI-SHOWN", "si-slot-shown"]:
		r.check(not store.registered(key) and store.path_for(key).is_empty(), "SI rejects key '%s'" % key)
		r.check(store.reset_slot(key) == "Unbekanntes Fixture.", "SI reset refuses key '%s'" % key)
	for suffix: String in ["", ".old", "/../x.json", ".json/"]:
		r.check(store.path_for("si-shown", suffix).is_empty(), "SI rejects suffix '%s'" % suffix)
	var foreign: Dictionary = {"id": "pz-unregistered"}
	r.check(store.repair_from_backup(foreign) == "Unbekanntes Fixture." and store.discard_invalid_backup(foreign) == "Unbekanntes Fixture.", "SI repair and discard refuse unknown definitions")
	r.check(store.load_slot(foreign).status == "error", "SI load refuses unknown definitions")
	r.check(listing(root) == before and FileAccess.get_file_as_string(root.path_join("si-slot-shown.json")) == "foreign bytes", "SI refused calls leave files unchanged")
	var profile: AccountProfile = AccountProfile.new()
	profile._store = preload("res://model/account_save_store.gd").new(root)
	r.check(profile._safe_slot("si-shown") and profile._safe_slot("si-hidden"), "SI account slot check accepts registered keys")
	r.check(not profile._safe_slot("") and not profile._safe_slot("../si-shown") and not profile._safe_slot("pz-slot-index-shown"), "SI account slot check rejects foreign and path-like keys")

	# Returned lists are independent; mutating them changes no membership.
	var ids: Array[String] = store.registered_ids()
	var count: int = ids.size()
	r.check(ids.size() == synthetic.entries.size() and ids[-2] == "si-shown" and ids[-1] == "si-hidden", "SI key list keeps catalog order")
	ids.append("zz-injected")
	ids[0] = "zz-replaced"
	r.check(not store.registered("zz-injected") and not store.registered("zz-replaced") and store.registered(original.entries[0].key), "SI list mutation changes no membership")
	r.check(store.registered_ids().size() == count and store.registered_ids()[0] == original.entries[0].key, "SI each list is a fresh copy")
	r.check(Registry.cached.is_read_only() and Registry.cached.entries.is_read_only() and Registry.cached.entries[-1].is_read_only(), "SI catalog, rows and list are sealed")
	r.check(Registry.key_positions.is_read_only() and Registry.id_positions.is_read_only(), "SI index tables are read-only")

	# Stable stock: hits and misses reuse one index without rebuilding it.
	var generation: int = Registry.generation
	var table: Dictionary = Registry.key_positions
	var hits: int = 0
	for i: int in range(500):
		if store.registered("si-shown") and not store.registered("zz-%d" % i) and not store.path_for("si-hidden").is_empty():
			hits += 1
	r.check(hits == 500 and Registry.generation == generation and Registry.indexed_generation == generation and is_same(Registry.key_positions, table), "SI repeated hits and misses reuse the index")

	# Same size, swapped key and changed slot: a replaced catalog rebinds at once.
	var swapped: Dictionary = synthetic.duplicate(true)
	swapped.entries[-2].key = "si-moved"
	swapped.entries[-2].save_slot = "si-slot-moved"
	r.check(swapped.entries.size() == synthetic.entries.size(), "SI swap keeps the catalog size")
	Registry.cached = swapped
	r.check(not store.registered("si-shown") and store.path_for("si-shown").is_empty() and store.reset_slot("si-shown") == "Unbekanntes Fixture.", "SI old key loses membership after swap")
	r.check(store.registered("si-moved") and store.path_for("si-moved") == root.path_join("si-slot-moved.json") and store.key_for_definition("pz-slot-index-shown") == "si-moved", "SI new key, ID and slot agree after swap")
	write(root.path_join("si-slot-moved.json"), "own")
	r.check(store.reset_slot("si-moved").is_empty() and not FileAccess.file_exists(root.path_join("si-slot-moved.json")), "SI reset removes the new slot")
	r.check(FileAccess.get_file_as_string(root.path_join("si-slot-shown.json")) == "foreign bytes", "SI reset leaves the old slot file untouched")
	r.check(not is_same(Registry.key_positions, table), "SI swap rebuilt the index")

	# Empty catalog, failed load and successful reload hold only current rows.
	var empty: Dictionary = synthetic.duplicate(true)
	empty.entries = []
	Registry.cached = empty
	r.check(not store.registered("t01") and not store.registered("si-moved") and store.registered_ids().is_empty(), "SI empty catalog has no members")
	var registry_file: String = ProjectSettings.globalize_path(Registry.PATH)
	var aside: String = registry_file + ".slot-index"
	if DirAccess.rename_absolute(registry_file, aside) == OK:
		Registry.cached = {}
		r.check(not store.registered("t01") and not store.registered("si-moved") and not Registry.load_error.is_empty(), "SI failed load keeps no earlier members")
		r.check(DirAccess.rename_absolute(aside, registry_file) == OK, "SI registry file restored")
	else:
		r.check(false, "SI registry file can be moved aside for the failed-load case")
	Registry.cached = {}
	Registry.load_error = ""
	r.check(store.registered("t01") and not store.registered("si-moved") and not store.registered("si-hidden"), "SI reload holds only the reloaded rows")
	r.check(Registry.load_error.is_empty(), "SI reload succeeded")

	Registry.cached = original
	for name: String in listing(root):
		DirAccess.remove_absolute(root.path_join(name))
	DirAccess.remove_absolute(root)
	r.check(not DirAccess.dir_exists_absolute(root), "SI temporary save root removed")
