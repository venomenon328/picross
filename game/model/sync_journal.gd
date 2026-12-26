extends RefCounted
## Compare and publish one complete, checksummed journal image under a native writer lock.
const Recent = preload("res://model/recent_puzzle.gd")
const Registry = preload("res://model/content_registry.gd")
const FORMAT = "picross-local-sync/v3"
const Protocol = preload("res://model/sync_protocol.gd")
const TIMED_FORMAT := "picross-local-sync/v6"
var timed := false
var space := ""
var previous_format := false
var legacy := false
var path: String
var digest := ""
var locked := false

func _init(root: String) -> void:
	path = root.path_join("journal.json")

func _lock_path() -> String:
	# The shell holds the origin's Web Lock across hydration and play.
	# Keep the per-journal directory in MEMFS: syncfs snapshots all of /userfs
	# even while recovery is awaiting the server or a storage ticket.
	if OS.has_feature("web"):
		return "/tmp/picross-journal-" + ProjectSettings.globalize_path(path).sha256_text()
	return path + ".lock"

func acquire() -> bool:
	if locked or not Recent.safe_file(path) or not Recent.safe_file(path + ".tmp"):
		return false
	locked = DirAccess.make_dir_absolute(_lock_path()) == OK
	if locked and OS.get_name() == "Windows":
		# Start profile I/O only after any previously admitted Windows exchange
		# has finished. A closed client pipe precludes any later admission.
		var publisher := Recent.windows_publisher()
		if publisher == null or not publisher.fence(): release()
	return locked

func release() -> void:
	if locked:
		DirAccess.remove_absolute(_lock_path())
		locked = false

func _format() -> String:
	if space.is_empty(): return FORMAT
	if space != Protocol.PRECAMPAIGN: return "picross-local-sync/v4"
	return TIMED_FORMAT if timed else "picross-local-sync/v5"

# Godot decodes even integer tokens as doubles. Require the exact spelling
# after normalization so rounded fractions cannot alias a generation.
static func normalize_integers(value: Variant) -> Variant:
	if value is Dictionary:
		for key: String in value:
			value[key] = normalize_integers(value[key])
	elif value is Array:
		for index: int in value.size():
			value[index] = normalize_integers(value[index])
	elif value is float and Protocol.count(value, -1):
		return int(value)
	return value

func _payload(state: Dictionary, as_timed: bool = timed) -> String:
	if not as_timed: return JSON.stringify(state, "", true, true)
	return JSON.stringify(normalize_integers(state.duplicate(true)), "", true, true)

func read_image() -> Dictionary:
	if not Recent.safe_file(path) or not FileAccess.file_exists(path):
		return {}
	var bytes := FileAccess.get_file_as_bytes(path)
	if not Recent.valid_utf8(bytes):
		return {}
	var raw := bytes.get_string_from_utf8()
	if not Registry.unique_keys(raw):
		return {}
	var record: Variant = JSON.parse_string(raw)
	if not record is Dictionary or record.size() != 3 or not record.get("payload") is String:
		return {}
	legacy = record.get("format") == "picross-local-sync/v1"
	previous_format = record.get("format") == "picross-local-sync/v2"
	if not space.is_empty():
		if record.get("format") != _format(): return {}
	elif not legacy and not previous_format and record.get("format") != FORMAT: return {}
	var payload: String = record.payload
	if payload.sha256_text() != record.get("sha256") or not Registry.unique_keys(payload):
		return {}
	var state: Variant = JSON.parse_string(payload)
	if not state is Dictionary:
		return {}
	if timed and JSON.stringify(normalize_integers(state), "", true, true) != payload:
		return {}
	digest = raw.sha256_text()
	return state

func publish(state: Dictionary) -> bool:
	return _publish_image(state, _format(), timed)

# Keep the writer lock and the v5 digest as the exchange precondition.
func _publish_migration(state: Dictionary, expected: String) -> bool:
	if timed or space != Protocol.PRECAMPAIGN or expected == "" or digest != expected: return false
	if FileAccess.file_exists(path + ".tmp"): return false
	return _publish_image(state, TIMED_FORMAT, true)

func encoded_image(state: Dictionary, format: String, as_timed: bool) -> String:
	var payload := _payload(state, as_timed)
	return JSON.stringify({"format":format, "payload":payload, "sha256":payload.sha256_text()}) + "\n"

func _publish_image(state: Dictionary, format: String, as_timed: bool) -> bool:
	if not locked or not Recent.safe_file(path) or not Recent.safe_file(path + ".tmp"):
		return false
	var exists := FileAccess.file_exists(path)
	if exists != (digest != "") or (exists and FileAccess.get_sha256(path) != digest):
		return false
	var raw := encoded_image(state, format, as_timed)
	var temporary := path + ".tmp"
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	var bytes := raw.to_utf8_buffer()
	var publisher := Recent.windows_publisher() if OS.get_name() == "Windows" else null
	if OS.get_name() == "Windows" and (publisher == null or not publisher.hold(temporary)):
		file.close()
		return false
	var written := file.store_buffer(bytes)
	file.flush()
	var error := file.get_error()
	file.close()
	if publisher != null:
		var expected := raw.sha256_text()
		if not written or error != OK or not publisher.replace(temporary, path, exists, expected):
			publisher.drop()
			return false
		digest = expected
		return true
	if not written or error != OK or FileAccess.get_file_as_bytes(temporary) != bytes:
		return false
	if not Recent.new(path)._replace(temporary, exists) or FileAccess.get_file_as_bytes(path) != bytes:
		return false
	digest = raw.sha256_text()
	return true

## Native completion is issued only after the caller published and verified both files.
func confirm_local(ticket: Dictionary, callback: Callable) -> void:
	if not OS.has_feature("web"):
		callback.call(ticket, true)
		return
	var storage := JavaScriptBridge.get_interface("window").get("picrossStorage") as JavaScriptObject
	var key := JSON.stringify([path,ticket,ResourceUID.id_to_text(ResourceUID.create_id())])
	if storage == null or not storage.accountSync(key):
		callback.call(ticket, false)
		return
	var tree := Engine.get_main_loop() as SceneTree
	while true:
		await tree.process_frame
		var result: String = str(storage.accountResult(key))
		if result != "pending":
			callback.call(ticket, result == "saved")
			return
