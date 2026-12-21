extends RefCounted
## ZEIT-SYNC-B: explicit v6 test mode for synthetic accounts and guests.
## Off unless a launch argument (native) or a URL parameter (web) names an
## isolated profile. It never touches the regular profile root, and it only
## opens accounts whose username starts with SYNTHETIC. Players stay on v5.
const ARGUMENT := "--picross-time-test="
const PARAMETER := "picross-time-test"
const SYNTHETIC := "timetest"
const NAME := "\\A[a-z0-9][a-z0-9-]{0,31}\\z"
static var _name := ""
static var _read := false

static func _valid(value: String) -> bool:
	var pattern := RegEx.create_from_string(NAME)
	return pattern.search(value) != null

## Tests set the name directly. An empty name switches the mode off.
static func configure(value: String) -> bool:
	_read = true
	_name = value if _valid(value) else ""
	return _name == value

static func _launch_name() -> String:
	if OS.has_feature("web"):
		var query: Variant = JavaScriptBridge.eval("new URLSearchParams(window.location.search).get('%s') || ''" % PARAMETER, true)
		return str(query) if query != null else ""
	for value: String in OS.get_cmdline_user_args():
		if value.begins_with(ARGUMENT): return value.trim_prefix(ARGUMENT)
	return ""

static func active() -> bool:
	if not _read:
		_read = true
		var value := _launch_name()
		_name = value if _valid(value) else ""
	return not _name.is_empty()

static func name() -> String:
	return _name if active() else ""

## The isolated profile root, beside and never below the regular user://p1.
static func base() -> String:
	return "user://time-test-" + _name if active() else ""

static func synthetic(username: String) -> bool:
	return username.to_lower().begins_with(SYNTHETIC)
