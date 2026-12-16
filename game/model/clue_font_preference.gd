extends RefCounted
## Player-wide clue appearance, independent of puzzle slots and account profiles.
const PATH: String = "user://p1/clue-font-preference.txt"
const FORMAT_V1: String = "picross-clue-font-v1"
const FORMAT: String = "picross-clue-font-v2"
const IDS: Array[String] = ["delight-coffee", "balsamiq-sans", "patrick-hand"]
const CONTOUR_IDS: Array[String] = ["legacy", "round-fine", "round-bold"]
const INVALID := Vector2i(-1, -1)

var path: String
var selection: int = 0
var contour: int = 0
var saved: Vector2i = INVALID
var error: String = ""
var fail_replace: bool = false

func _init(location: String = PATH) -> void:
	path = location

static func encode(choices: Vector2i) -> String:
	return "%s\n%s\n%s\n" % [FORMAT, IDS[choices.x], CONTOUR_IDS[choices.y]]

static func read_record(location: String) -> String:
	var file: FileAccess = FileAccess.open(location, FileAccess.READ)
	if file == null or file.get_length() > 128:
		return ""
	return file.get_as_text()

static func read(location: String) -> Vector2i:
	var lines: PackedStringArray = read_record(location).split("\n")
	if lines.size() < 2:
		return INVALID
	var typeface: int = IDS.find(lines[1])
	if lines[0] == FORMAT_V1 and lines.size() == 3 and lines[2].is_empty() and typeface >= 0:
		return Vector2i(typeface, 0)
	if lines[0] == FORMAT:
		var has_contour: bool = lines.size() == 3 or (lines.size() == 4 and lines[3].is_empty())
		var outline: int = CONTOUR_IDS.find(lines[2]) if has_contour else -1
		return Vector2i(maxi(typeface, 0), maxi(outline, 0))
	return INVALID

func load_selection() -> void:
	error = ""
	saved = read(path)
	# If the previous write stopped in the rename gap, recover its last
	# committed value. A present but invalid preference uses the defaults.
	if saved == INVALID and not FileAccess.file_exists(path):
		saved = read(path + ".bak")
	selection = maxi(saved.x, 0)
	contour = maxi(saved.y, 0)

func save_selection() -> bool:
	if selection < 0 or selection >= IDS.size() or contour < 0 or contour >= CONTOUR_IDS.size():
		return false
	var choices := Vector2i(selection, contour)
	if choices == saved and error.is_empty():
		if OS.has_feature("web"):
			JavaScriptBridge.eval("window.picrossStorage.clueFontRetry()", true)
		return true
	if DirAccess.make_dir_recursive_absolute(path.get_base_dir()) != OK:
		return write_failed()
	var temporary: String = path + ".tmp"
	var file: FileAccess = FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return write_failed()
	var data: String = encode(choices)
	file.store_string(data)
	file.flush()
	var result: Error = file.get_error()
	file.close()
	var success: bool = result == OK and read_record(temporary) == data and publish(temporary)
	if not success:
		DirAccess.remove_absolute(temporary)
		return write_failed()
	saved = choices
	error = ""
	if OS.has_feature("web"):
		JavaScriptBridge.eval("window.picrossStorage.clueFontChanged()", true)
	return true

func write_failed() -> bool:
	error = "clues.failed"
	if OS.has_feature("web"):
		JavaScriptBridge.eval("window.picrossStorage.clueFontWriteFailed()", true)
	return false

func publish(temporary: String) -> bool:
	var backup: String = path + ".bak"
	var rotated: bool = false
	if read(path) != INVALID:
		# Godot's Windows rename removes the destination first.
		if FileAccess.file_exists(backup) and DirAccess.remove_absolute(backup) != OK:
			return false
		if DirAccess.rename_absolute(path, backup) != OK:
			return false
		rotated = true
	elif FileAccess.file_exists(path) and DirAccess.remove_absolute(path) != OK:
		return false
	if not fail_replace and DirAccess.rename_absolute(temporary, path) == OK:
		return true
	if rotated:
		DirAccess.rename_absolute(backup, path)
	return false

func message() -> String:
	if not error.is_empty():
		return error
	if OS.has_feature("web"):
		var storage: JavaScriptObject = JavaScriptBridge.get_interface("window").picrossStorage
		if not str(storage.clueFontWriteError).is_empty(): return "clues.failed"
		if not str(storage.clueFontFlushError).is_empty(): return "clues.browser"
		if storage.clueFontPending: return "clues.pending"
	return ""
