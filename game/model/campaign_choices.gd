extends RefCounted
## First arm at each junction and first bonus chapter of one local profile.
## Beside the recent marker, never part of a slot, the journal or the sync.
## A failure keeps the choice in memory for the next start or completion.
const Recent = preload("res://model/recent_puzzle.gd")
const Data = preload("res://model/campaign_data.gd")
const FILE := "campaign-choices.json"
const FORMAT := "picross-campaign-choices/v1"
const MAX_BYTES := 16384
var path: String
var space: String
var record := _empty()
var error := ""
var fail_step := "" # Synthetic interruption probes only.
var _chapters: Array
var _adapter: RefCounted
var _candidates := {}
var _unsaved := false
var _ticket := {}

func _init(root: String, progress_space: String, chapters: Array, adapter: RefCounted) -> void:
	path = root.path_join(FILE)
	space = progress_space
	_chapters = chapters
	_adapter = adapter

static func _empty() -> Dictionary:
	return {"junctions":{}, "bonus":null}

static func decode(raw: PackedByteArray, expected_space: String) -> Dictionary:
	var parsed := Data.parse(raw, MAX_BYTES)
	var value: Variant = parsed.value
	if not parsed.valid or not value is Dictionary or value.size() != 4 or not value.has("bonus"): return {}
	if not value.get("format") is String or value.format != FORMAT or not value.get("progress_space") is String or value.progress_space != expected_space: return {}
	if not value.get("junctions") is Dictionary or not (value.bonus == null or Data.valid_id(value.bonus, 64)): return {}
	for id: String in value.junctions:
		if not Data.valid_id(id) or not Data.valid_id(value.junctions[id]): return {}
	return {"junctions":value.junctions, "bonus":value.bonus}

## `unavailable` protects a file that exists but cannot be inspected right now.
static func read(location: String, expected_space: String) -> Dictionary:
	if not Recent.safe_file(location): return {"status":"unavailable"}
	if not FileAccess.file_exists(location): return {"status":"absent"}
	var file := FileAccess.open(location, FileAccess.READ)
	if file == null: return {"status":"unavailable"}
	var length := file.get_length()
	if length > MAX_BYTES: return {"status":"invalid"}
	var raw := file.get_buffer(length)
	if raw.size() != length: return {"status":"unavailable"}
	var value := decode(raw, expected_space)
	return {"status":"invalid"} if value.is_empty() else {"status":"valid", "value":value}

func load_record() -> void:
	var found := read(path, space)
	record = found.get("value", _empty())
	_candidates = {}
	_unsaved = false
	_ticket = {}
	error = ""

## Call with the ever solved puzzles of a published but still unconfirmed local
## version. One solved entry is a clear first choice, several stay unknown.
func stage(version: int, solved: Dictionary) -> void:
	for chapter: Dictionary in _chapters:
		for junction: Dictionary in chapter.junctions:
			if record.junctions.has(junction.id) or _candidates.has(junction.id): continue
			var taken: Array = junction.arms.filter(func(arm: Dictionary) -> bool: return solved.has(arm.entry))
			if taken.size() == 1: _candidates[junction.id] = {"arm":taken[0].id, "version":version}

## Only the confirmed version turns its candidates into choices.
func confirm(version: int) -> void:
	for id: String in _candidates.keys():
		if _candidates[id].version > version: continue
		record.junctions[id] = _candidates[id].arm
		_candidates.erase(id)
		_unsaved = true

## The player's explicit choice, only while the access model offers it.
func choose_bonus(id: String, access: Dictionary) -> bool:
	if record.bonus != null or access.get("tour", {}).get("bonus", {}).get("state") != "choice": return false
	if not access.chapters.any(func(row: Dictionary) -> bool: return row.kind == "bonus" and row.id == id): return false
	record.bonus = id
	_unsaved = true
	return true

func pending() -> bool:
	return _unsaved or not _ticket.is_empty()

## Publish like the recent marker. The caller holds the profile's writer lock.
func store() -> bool:
	if not _unsaved: return true
	var found := read(path, space)
	if found.status == "unavailable": return _failed()
	if found.status == "valid":
		# A recorded value never changes, also when another process wrote it.
		for id: String in found.value.junctions: record.junctions[id] = found.value.junctions[id]
		if found.value.bonus != null: record.bonus = found.value.bonus
	if found.status != "valid" or found.value != record:
		if found.status == "invalid" and not _keep_invalid(): return _failed()
		if not _write(): return _failed()
	_unsaved = false
	error = ""
	_ticket = {"choices":FileAccess.get_sha256(path), "ticket":ResourceUID.id_to_text(ResourceUID.create_id())}
	_adapter.confirm_local(_ticket.duplicate(), _confirmed.bind(_ticket.duplicate()))
	return true

func _write() -> bool:
	var raw := (JSON.stringify({"format":FORMAT, "progress_space":space, "junctions":record.junctions, "bonus":record.bonus}) + "\n").to_utf8_buffer()
	var temporary := path + ".tmp"
	if decode(raw, space) != record or not Recent.safe_file(temporary) or fail_step == "open": return false
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null: return false
	file.store_buffer(raw)
	file.flush()
	var result := file.get_error()
	file.close()
	if result != OK or fail_step == "after_temp" or FileAccess.get_file_as_bytes(temporary) != raw: return false
	return fail_step != "replace" and Recent.new(path)._replace(temporary)

## Keep the first unreadable original once. It stays in place until replaced.
func _keep_invalid() -> bool:
	var kept := path.get_basename() + ".invalid"
	if fail_step == "invalid" or not Recent.safe_file(kept) or not Recent.safe_file(kept + ".tmp"): return false
	if FileAccess.file_exists(kept): return true
	if DirAccess.copy_absolute(path, kept + ".tmp") != OK or FileAccess.get_sha256(kept + ".tmp") != FileAccess.get_sha256(path): return false
	return Recent.new(kept)._replace(kept + ".tmp", false)

func _failed() -> bool:
	error = "campaign.choices.unsaved"
	return false

func _confirmed(actual: Dictionary, success: bool, expected: Dictionary) -> void:
	if actual != expected or _ticket != expected: return
	_ticket = {}
	if not success:
		_unsaved = true
		_failed()
