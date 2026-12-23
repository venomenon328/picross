extends RefCounted
## KAMP-D: explicit campaign test mode in its own guest profile. Every build
## reads the switch, so the owner can try the campaign on the regular Windows
## artifact and in the browser. It never opens the regular profile root or an
## account. Without the switch nothing here has any effect.
const TimeTest = preload("res://model/time_test_mode.gd")
const ARGUMENT := "--picross-campaign-test="
const PARAMETER := "picross-campaign-test"
static var _name := ""
static var _problem := ""
static var _read := false

## Tests set the name directly. An empty name switches the mode off.
static func configure(value: String, with_time_test: bool = false) -> void:
	_read = true
	_name = ""
	_problem = ""
	if value.is_empty(): return
	if with_time_test: _problem = "time"
	elif not TimeTest._valid(value): _problem = "name"
	else: _name = value

static func _load() -> void:
	if not _read: configure(TimeTest.launch_value(ARGUMENT, PARAMETER), TimeTest.requested())

## Why the start is refused: "time" beside the time test mode, "name" for an
## invalid name, otherwise empty. A refused start opens no profile at all.
static func problem() -> String:
	_load()
	return _problem

static func active() -> bool:
	_load()
	return not _name.is_empty()

## The isolated profile root, beside and never below the regular user://p1.
static func base() -> String:
	return "user://campaign-test-" + _name if active() else ""
