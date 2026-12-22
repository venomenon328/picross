extends RefCounted
## One preference per running player. Availability is a release input.
signal language_changed(locale: String)

const PATH := "user://p1/language-preference.txt"
const FORMAT := "picross-language-v1"
const RELEASED: Array[String] = ["de", "en-GB", "en-US", "es-ES"]
const WRITE_ERROR := "Sprache konnte nicht gespeichert werden."

var _available: Array[String] = ["de"]
var _path: String
var _active: String
var _confirmed: String = ""
var _pending: String = ""
var _write_error: String = ""
var _web: JavaScriptObject
var _generation: int = 0

var active: String:
	get: return _active
var confirmed: String:
	get:
		_check_confirmation()
		return _confirmed
var pending: String:
	get:
		_check_confirmation()
		return _pending
var error: String:
	get: return _write_error if _web == null else str(_web.languageError)

static func additional() -> Array[String]:
	var ids: Array[String] = []
	const FILE := "res://data/extra-languages.json"
	if not FileAccess.file_exists(FILE): return ids
	var file := FileAccess.open(FILE, FileAccess.READ)
	if file == null or file.get_length() > 16384: return ids
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Array:
		for code: Variant in parsed:
			if code is String and _valid(code) and code != "en" and code not in RELEASED and code not in ids:
				ids.append(code)
	return ids

func _init(released: Array[String] = RELEASED, location: String = PATH) -> void:
	_path = location
	if OS.has_feature("web"):
		_web = JavaScriptBridge.get_interface("window").picrossStorage
	if "de" in released:
		for locale: String in released:
			if _valid(locale) and locale not in _available:
				_available.append(locale)
		if released == RELEASED:
			_available.append_array(additional())
	_confirmed = _read(_path if FileAccess.file_exists(_path) else _path + ".bak")
	if _confirmed == "en" and "en-GB" in _available:
		_confirmed = "en-GB"
	if _confirmed not in _available:
		_confirmed = ""
	_active = _confirmed if not _confirmed.is_empty() else _start_locale()

func available() -> Array[String]:
	return _available.duplicate()

func _start_locale() -> String:
	return "en-GB" if "en-GB" in _available else "de"

static func _valid(locale: String) -> bool:
	if locale == "de": return true
	if locale.begins_with("de-"): return false
	return RegEx.create_from_string(r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2}|-[0-9]{3})?\z").search(locale) != null

static func _encode(locale: String) -> PackedByteArray:
	return (FORMAT + "\n" + locale + "\n").to_ascii_buffer()

static func _read(location: String) -> String:
	var file := FileAccess.open(location, FileAccess.READ)
	if file == null or file.get_length() > 64: return ""
	var data := file.get_buffer(file.get_length())
	var locale := data.get_string_from_ascii().get_slice("\n", 1)
	return locale if _valid(locale) and data == _encode(locale) else ""

func choose(locale: String) -> bool:
	if locale not in _available: return false
	_check_confirmation()
	var changed := locale != _active
	# Explicitly choosing the implicit default must persist it too.
	if not changed and _pending.is_empty() and _confirmed == locale: return true
	_active = locale
	if _pending != locale:
		_pending = locale
		_save()
	else:
		retry()
	if changed: language_changed.emit(locale)
	return true

func retry() -> void:
	if pending.is_empty(): return
	if not _write_error.is_empty():
		_save()
	elif _web != null:
		_web.languageRetry()

func _check_confirmation() -> void:
	if _web != null and not _pending.is_empty() and _write_error.is_empty() and int(_web.languageSaved) == _generation:
		_confirmed = _pending
		_pending = ""

func _save() -> void:
	if not _write():
		_write_error = WRITE_ERROR
		if _web != null: _web.languageWriteFailed(WRITE_ERROR)
		return
	_write_error = ""
	if _web != null:
		_generation = int(_web.languageChanged())
	else:
		_confirmed = _pending
		_pending = ""

func _write() -> bool:
	if DirAccess.make_dir_recursive_absolute(_path.get_base_dir()) != OK: return false
	var temporary := _path + ".tmp"
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null: return false
	var stored := file.store_buffer(_encode(_pending))
	file.flush()
	var result := file.get_error()
	file.close()
	if stored and result == OK and _read(temporary) == _pending and _publish(temporary):
		return true
	DirAccess.remove_absolute(temporary)
	return false

func _publish(temporary: String) -> bool:
	var backup := _path + ".bak"
	# Windows rename can remove the destination first. Preserve even a
	# currently unavailable locale and never rotate over a lone backup.
	var rotate := FileAccess.file_exists(_path) and not _read(_path).is_empty()
	if rotate:
		if FileAccess.file_exists(backup) and DirAccess.remove_absolute(backup) != OK: return false
		if DirAccess.rename_absolute(_path, backup) != OK: return false
	if DirAccess.rename_absolute(temporary, _path) == OK: return true
	if rotate: DirAccess.rename_absolute(backup, _path)
	return false
