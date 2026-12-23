extends RefCounted
## ZEIT-SYNC-B: explicit v6 test mode for synthetic accounts and guests.
## Off unless a launch argument (native) or a URL parameter (web) names an
## isolated profile. It never touches the regular profile root, and it only
## opens accounts whose username starts with SYNTHETIC. Players stay on v5.
## ZS-O2 (ZEIT-HÄRTUNG-B): only the editor binary (CI and local test runs) and
## test exports with the custom feature FEATURE read the switches. Release
## exports for Windows and the web ignore them.
const ARGUMENT := "--picross-time-test="
const PARAMETER := "picross-time-test"
## Opens the isolated test profile on journal v5 over v3, so that a later
## regular test-mode open migrates it to v6. Only together with the test mode.
const LEGACY_ARGUMENT := "--picross-time-test-journal="
const LEGACY_PARAMETER := "picross-time-test-journal"
const LEGACY_VALUE := "v5"
const FEATURE := "picross_time_test"
const SYNTHETIC := "timetest"
const NAME := "\\A[a-z0-9][a-z0-9-]{0,31}\\z"
static var _name := ""
static var _legacy := false
static var _read := false

static func _valid(value: String) -> bool:
	var pattern := RegEx.create_from_string(NAME)
	return pattern.search(value) != null

## Tests set the name directly. An empty name switches the mode off.
static func configure(value: String, legacy_journal: bool = false) -> bool:
	_read = true
	_name = value if _valid(value) else ""
	_legacy = legacy_journal and not _name.is_empty()
	return _name == value

## Whether this binary may read the switches at all. A release export has
## neither the editor feature nor the test export feature.
static func readable(features: PackedStringArray = PackedStringArray()) -> bool:
	if not features.is_empty(): return features.has("editor") or features.has(FEATURE)
	return OS.has_feature("editor") or OS.has_feature(FEATURE)

static func _launch_value(argument: String, parameter: String) -> String:
	return launch_value(argument, parameter) if readable() else ""

## The bare switch, also in a build that ignores it.
static func requested() -> bool:
	return not launch_value(ARGUMENT, PARAMETER).is_empty()

static func launch_value(argument: String, parameter: String) -> String:
	if OS.has_feature("web"):
		var query: Variant = JavaScriptBridge.eval("new URLSearchParams(window.location.search).get('%s') || ''" % parameter, true)
		return str(query) if query != null else ""
	# A switch before the "--" separator stays in the engine's own list.
	for value: String in OS.get_cmdline_user_args() + OS.get_cmdline_args():
		if value.begins_with(argument): return value.trim_prefix(argument)
	return ""

static func active() -> bool:
	if not _read:
		_read = true
		var value := _launch_value(ARGUMENT, PARAMETER)
		_name = value if _valid(value) else ""
		_legacy = not _name.is_empty() and _launch_value(LEGACY_ARGUMENT, LEGACY_PARAMETER) == LEGACY_VALUE
	return not _name.is_empty()

static func name() -> String:
	return _name if active() else ""

## The isolated profile root, beside and never below the regular user://p1.
static func base() -> String:
	return "user://time-test-" + _name if active() else ""

## The isolated test profile opens on journal v5 over v3 (fixture setup).
static func legacy() -> bool:
	return active() and _legacy

## The isolated test profile opens on journal v6 over v4.
static func timed() -> bool:
	return active() and not _legacy

static func synthetic(username: String) -> bool:
	return username.to_lower().begins_with(SYNTHETIC)
