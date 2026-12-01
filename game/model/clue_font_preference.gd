extends RefCounted
## Player-wide clue typeface, independent of puzzle slots and account profiles.
const PATH: String = "user://p1/clue-font-preference.txt"
const FORMAT: String = "picross-clue-font-v1"
const IDS: Array[String] = ["delight-coffee", "balsamiq-sans", "patrick-hand"]

var path: String
var selection: int = 0
var saved: int = -1
var error: String = ""
var fail_replace: bool = false

func _init(location: String = PATH) -> void:
	path = location

static func encode(index: int) -> String:
	return FORMAT + "\n" + IDS[index] + "\n"

static func read(location: String) -> int:
	var file: FileAccess = FileAccess.open(location, FileAccess.READ)
	if file == null or file.get_length() > 128:
		return -1
	return IDS.map(func(id: String) -> String: return FORMAT + "\n" + id + "\n").find(file.get_as_text())

func load_selection() -> void:
	error = ""
	saved = read(path)
	# If the previous write stopped in the rename gap, recover its last
	# committed value. A present but invalid preference uses the default.
	if saved < 0 and not FileAccess.file_exists(path):
		saved = read(path + ".bak")
	selection = maxi(saved, 0)

func save_selection() -> bool:
	if selection < 0 or selection >= IDS.size():
		return false
	if selection == saved and error.is_empty():
		if OS.has_feature("web"):
			JavaScriptBridge.eval("window.picrossStorage.clueFontRetry()", true)
		return true
	error = "Hinweisschrift konnte nicht gespeichert werden."
	if DirAccess.make_dir_recursive_absolute(path.get_base_dir()) != OK:
		return false
	var temporary: String = path + ".tmp"
	var file: FileAccess = FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(encode(selection))
	file.flush()
	var result: Error = file.get_error()
	file.close()
	var success: bool = result == OK and read(temporary) == selection and publish(temporary)
	if not success:
		DirAccess.remove_absolute(temporary)
		return false
	saved = selection
	error = ""
	if OS.has_feature("web"):
		JavaScriptBridge.eval("window.picrossStorage.clueFontChanged()", true)
	return true

func publish(temporary: String) -> bool:
	var backup: String = path + ".bak"
	var rotated: bool = false
	if read(path) >= 0:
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
		return str(JavaScriptBridge.eval("window.picrossStorage.clueFontError || (window.picrossStorage.clueFontPending ? 'Hinweisschrift wird gespeichert …' : '')", true))
	return ""
