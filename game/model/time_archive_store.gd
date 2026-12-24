extends RefCounted
## Prepare immutable candidates only. The profile owner chooses the committed reference.
const Profile = preload("res://model/account_profile.gd")
const Session = preload("res://model/session.gd")
const Timing = preload("res://model/attempt_time.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const Recent = preload("res://model/recent_puzzle.gd")
const FORMAT := "picross-time-ref/v1"
## ZEIT-HÄRTUNG-B: contract limit for the archive bytes of one sheet, Primary
## and Backup archive together. The records list grows by one record per
## completed attempt of the sheet, over all raster revisions; the measured
## growth is in docs/game/SAVE_SYNC.md and guarded by time_hardening_cases.gd.
const SHEET_LIMIT := 65536

var _root: String
var _profile: Profile

func _init(root: String, profile: Profile) -> void:
	_root = root
	_profile = profile

func prepare(session: Session, generation: Variant, primary: PackedByteArray, view: Dictionary = {}) -> Dictionary:
	var reference := _expected(session, generation, primary, false, view)
	return _prepare_reference(session, reference)

func _prepare_reference(session: Session, reference: Dictionary) -> Dictionary:
	if reference.is_empty():
		return {"error": ERR_INVALID_DATA}
	var bytes := session.export_time()
	if bytes.is_empty():
		return {"error": ERR_INVALID_DATA}
	reference.archive_sha256 = _digest(bytes)
	var error := _publish(_path(reference), bytes)
	if error != OK:
		return {"error": error}
	return {"error": OK, "reference": reference}

func restore(session: Session, generation: Variant, primary: PackedByteArray,
		reference: Variant, clock: Timing.Clock = Timing.Clock.new(), parsed: Dictionary = {}) -> Error:
	if reference == null:
		return ERR_DOES_NOT_EXIST
	var expected := _expected(session, generation, primary, true, {}, parsed)
	if expected.is_empty() or not reference is Dictionary or not reference.get("binding") is Dictionary:
		return ERR_INVALID_DATA
	if not Protocol.matches(reference.get("archive_sha256"), "\\A[0-9a-f]{64}\\z") \
			or not Protocol.count(reference.get("generation"), 1) \
			or not Protocol.count(reference.binding.get("revision"), 1):
		return ERR_INVALID_DATA
	# Normalize only validated JSON numbers. Derive the path from the independent context.
	expected.archive_sha256 = reference.archive_sha256
	var supplied: Dictionary = reference.duplicate(true)
	supplied.generation = int(supplied.generation)
	supplied.binding.revision = int(supplied.binding.revision)
	if supplied != expected:
		return ERR_INVALID_DATA
	var file := _read(_path(expected))
	if file.error != OK:
		return file.error
	if _digest(file.bytes) != expected.archive_sha256:
		return ERR_FILE_CORRUPT
	return session.import_time(expected.binding.profile, file.bytes, clock)

## parsed is the store's own validation result of exactly these primary bytes,
## if the caller already has it.
func _expected(session: Session, generation: Variant, primary: PackedByteArray, restoring: bool, view: Dictionary = {}, parsed: Dictionary = {}) -> Dictionary:
	if _profile == null or _profile._blocked != "" or _root != _profile._root \
			or _profile._space != Protocol.PRECAMPAIGN or not _profile._owns_session(session) \
			or not Protocol.count(generation, 1) or primary.is_empty() or primary[-1] != 10:
		return {}
	var identity := _profile.time_profile()
	if session._time_profile != identity:
		return {}
	var store := _profile._store
	if parsed.is_empty(): parsed = store._parse_bytes(primary, session.definition)
	if parsed.status != "valid":
		return {}
	# slot_snapshot can fold in retained help. Require the actual timer's frozen
	# basis too, even if a different help set would yield the same star count.
	var snapshot := store.slot_snapshot(session, session.view_state if view.is_empty() else view)
	if restoring and _profile._timed and parsed.data.attempt.id == session.attempt_id:
		# Compare the actual session's frozen basis below. Later ledger entries
		# cannot change the attempt stored in an older backup.
		snapshot.attempt = parsed.data.attempt
	# Another attempt can raise the profile best after this Primary was written,
	# and the service can lower a provisional one. The bytes keep their score.
	# A loaded session may carry the original score or the reconciled one.
	if restoring and int(snapshot.performance.best_stars) != int(parsed.data.performance.best_stars):
		if session.best_stars not in [int(parsed.data.performance.best_stars), int(snapshot.performance.best_stars)]:
			return {}
		snapshot.performance = parsed.data.performance
	if parsed.data.attempt.uses != session.help_uses or parsed.data.attempt.help_count != session.help_count \
			or Protocol.completion_help(parsed.data) != session.completion_help_count \
			or parsed.data.attempt.completion_uses != session.completion_uses \
			or parsed.data != JSON.parse_string(JSON.stringify(snapshot, "", true, true)):
		return {}
	var binding := session._time_binding(identity)
	if binding.is_empty():
		return {}
	return {"format": FORMAT, "generation": int(generation), "binding": binding,
		"primary_sha256": _digest(primary)}

static func _digest(bytes: PackedByteArray) -> String:
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	return hash.finish().hex_encode()

func _path(reference: Dictionary) -> String:
	# Include both hashes and the generation so relabelling a file cannot select it.
	return _root.path_join("time-archives").path_join(JSON.stringify(reference).sha256_text() + ".json")

static func _read(path: String) -> Dictionary:
	if not Recent.safe_file(path):
		return {"error": ERR_FILE_BAD_PATH}
	if not FileAccess.file_exists(path):
		return {"error": ERR_FILE_NOT_FOUND}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {"error": FileAccess.get_open_error()}
	var length := file.get_length()
	if length == 0:
		file.close()
		return {"error": ERR_FILE_CORRUPT}
	var bytes := file.get_buffer(length)
	var error := file.get_error()
	file.close()
	if error != OK or bytes.size() != length:
		return {"error": ERR_FILE_CANT_READ}
	return {"error": OK, "bytes": bytes}

static func _verify(path: String, bytes: PackedByteArray) -> Error:
	var actual := _read(path)
	if actual.error != OK:
		return actual.error
	return OK if actual.bytes == bytes else ERR_FILE_CORRUPT

func _publish(path: String, bytes: PackedByteArray) -> Error:
	if not Recent.safe_file(path):
		return ERR_FILE_BAD_PATH
	var directory := path.get_base_dir()
	if not DirAccess.dir_exists_absolute(directory) and DirAccess.make_dir_absolute(directory) != OK:
		return ERR_CANT_CREATE
	if FileAccess.file_exists(path):
		return _verify(path, bytes)
	var temporary := directory.path_join(Session.new_uuid() + ".tmp")
	if not Recent.safe_file(temporary) or FileAccess.file_exists(temporary):
		return ERR_FILE_BAD_PATH
	# Test hook: a full disk or storage quota refuses the first new byte.
	if _profile != null and _profile._store != null and _profile._store.fail_step == "time_quota":
		return ERR_FILE_CANT_WRITE
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return FileAccess.get_open_error()
	var written := file.store_buffer(bytes)
	file.flush()
	var error := file.get_error()
	file.close()
	if not written or error != OK:
		error = ERR_FILE_CANT_WRITE
	else:
		error = _verify(temporary, bytes)
	if error == OK:
		error = _publish_verified(temporary, path, bytes)
	if Recent.safe_file(temporary) and FileAccess.file_exists(temporary):
		if DirAccess.remove_absolute(temporary) != OK:
			return ERR_FILE_CANT_WRITE
	return error

func _publish_verified(temporary: String, path: String, bytes: PackedByteArray) -> Error:
	if not Recent.safe_file(path) or not Recent.safe_file(temporary):
		return ERR_FILE_BAD_PATH
	if not Recent.new(path)._replace(temporary, false):
		return ERR_FILE_CANT_WRITE
	return _verify(path, bytes)
