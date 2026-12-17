extends RefCounted
## Local to the player. A write failure never rolls back the live choice.
const PATH := "user://p1/book-motion.txt"
const FORMAT := "picross-book-motion-v1"
const MODES := ["normal", "short"]
var path: String
var selection := 0
var failed := false
var _web: JavaScriptObject

func _init(location: String = PATH) -> void:
	path = location
	if OS.has_feature("web"):
		_web = JavaScriptBridge.get_interface("window").picrossStorage
	var source := path if FileAccess.file_exists(path) else path + ".bak"
	selection = maxi(0, _read(source))

static func _bytes(index: int) -> PackedByteArray:
	return (FORMAT + "\n" + MODES[index] + "\n").to_ascii_buffer()

static func _read(source: String) -> int:
	var file := FileAccess.open(source, FileAccess.READ)
	if file == null or file.get_length() > 64: return -1
	var data := file.get_buffer(file.get_length())
	for index: int in MODES.size():
		if data == _bytes(index): return index
	return -1

func choose(index: int) -> void:
	if index < 0 or index >= MODES.size(): return
	selection = index
	failed = not _write()
	if _web != null: _web.motionChanged(not failed)

func retry() -> void:
	if failed: choose(selection)
	elif _web != null: _web.motionRetry()

func message() -> String:
	if failed: return "motion.failed"
	if _web != null:
		if _web.motionFlushError: return "motion.browser"
		if _web.motionPending: return "motion.pending"
	return ""

func _write() -> bool:
	if DirAccess.make_dir_recursive_absolute(path.get_base_dir()) != OK: return false
	var temp := path + ".tmp"
	var file := FileAccess.open(temp, FileAccess.WRITE)
	if file == null: return false
	var stored := file.store_buffer(_bytes(selection))
	file.flush()
	var result := file.get_error()
	file.close()
	if stored and result == OK and _read(temp) == selection and _publish(temp):
		return true
	DirAccess.remove_absolute(temp)
	return false

func _publish(temp: String) -> bool:
	# Windows rename can remove its target first. Keep a recoverable record
	# throughout replacement, including a retry after an interrupted rotation.
	var backup := path + ".bak"
	var rotate := FileAccess.file_exists(path)
	if rotate:
		if DirAccess.rename_absolute(path, backup) != OK: return false
	if DirAccess.rename_absolute(temp, path) == OK: return true
	if rotate: DirAccess.rename_absolute(backup, path)
	return false
