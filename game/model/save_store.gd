extends RefCounted
## P1-only JSON boundary. A slot is identified by a bundled fixture, never a path.
const Definition = preload("res://model/definition.gd")
const Session = preload("res://model/session.gd")
const ClueLayout = preload("res://ui/clue_layout.gd")
const Registry = preload("res://model/content_registry.gd")
const WebStorage = preload("res://model/web_storage.gd")
const SaveRevision = preload("res://model/save_revision.gd")
const ZOOMS: Array[int] = [12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 40, 44, 48, 54, 60, 66, 72]
static var test_root_override: String = ""
var profile_recent_path: String = ""
var root: String
var fail_step: String = "" # Deterministic filesystem interruption hook for isolated tests.

func _init(path: String = "user://p1/saves") -> void:
	root = path.trim_suffix("/")

## Membership of a registered key: an index lookup, no list or row copy.
func registered(id: String) -> bool:
	return not id.is_empty() and Registry.has_key(id)

## For callers that need every key in catalog order; a fresh list each call.
func registered_ids() -> Array[String]:
	return Registry.keys()

func key_for_definition(id: String) -> String:
	return Registry.key_for_id(id)

func slot_for_key(id: String) -> String:
	return Registry.slot_of(id)

func path_for(id: String, suffix: String = ".json") -> String:
	if not suffix in [".json", ".bak", ".tmp"] or not registered(id):
		return ""
	return root.path_join(slot_for_key(id) + suffix)

static func number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))

static func integer(value: Variant) -> bool:
	return number(value) and float(value) == floor(float(value))

static func keys(value: Dictionary, expected: Array[String]) -> bool:
	if value.size() != expected.size():
		return false
	for key: String in expected:
		if not value.has(key):
			return false
	return true

static func valid_cell(value: Variant, colors: Array[int]) -> bool:
	return integer(value) and (int(value) == -1 or int(value) == 0 or int(value) in colors)

static func solved(cells: Array, definition: Dictionary) -> bool:
	var width: int = int(definition.width)
	for y: int in range(int(definition.height)):
		for x: int in range(width):
			var expected: int = int(definition.solution[y][x])
			var actual: int = int(cells[y * width + x])
			if (expected > 0 and actual != expected) or (expected == 0 and actual > 0):
				return false
	return true

static func valid_reads(reads: Variant, lines: Array) -> bool:
	if not reads is Array or reads.size() != lines.size():
		return false
	for i: int in range(lines.size()):
		var read: Variant = reads[i]
		if not read is Dictionary or not read.get("anchor") is String:
			return false
		if read.anchor in [ClueLayout.GRID_END, ClueLayout.OUTER_START]:
			if not keys(read, ["anchor"]):
				return false
		elif read.anchor == ClueLayout.MIDDLE:
			var count: int = maxi(1, lines[i].size())
			if not keys(read, ["anchor", "start", "end"]) or not integer(read.start) or not integer(read.end):
				return false
			if int(read.start) <= 0 or int(read.end) >= count or int(read.start) >= int(read.end):
				return false
		else:
			return false
	return true

static func validate(data: Variant, definition: Dictionary) -> String:
	if not data is Dictionary or not keys(data, ["schema", "definition_id", "definition_revision", "width", "height", "cells", "history", "cursor", "undo_used", "completed", "view"]):
		return "Ungültiges Speicherschema."
	if not integer(data.schema) or int(data.schema) != 1:
		return "Unbekannte Speicherversion."
	return validate_state(data, definition, {})

static func validate_state(data: Dictionary, definition: Dictionary, baseline: Dictionary) -> String:
	if data.definition_id != definition.id or not integer(data.definition_revision) or int(data.definition_revision) != int(definition.revision):
		return "Definition oder Revision passt nicht."
	if not integer(data.width) or not integer(data.height) or int(data.width) != int(definition.width) or int(data.height) != int(definition.height):
		return "Matrixgröße passt nicht."
	var count: int = int(definition.width) * int(definition.height)
	var colors: Array[int] = []
	for entry: Dictionary in definition.palette:
		colors.append(int(entry.id))
	if not data.cells is Array or data.cells.size() != count:
		return "Matrixlänge passt nicht."
	for value: Variant in data.cells:
		if not valid_cell(value, colors):
			return "Ungültiger Zellwert."
	if not data.history is Array or not integer(data.cursor) or int(data.cursor) < 0 or int(data.cursor) > data.history.size():
		return "Ungültiger History-Cursor."
	if not data.undo_used is bool or (int(data.cursor) < data.history.size() and not data.undo_used):
		return "Ungültiges Undo-Merkmal."
	var replay: Array[int] = []
	replay.resize(count)
	replay.fill(-1)
	if not baseline.is_empty():
		if not keys(baseline, ["cells", "undo_used", "completed"]) or not baseline.cells is Array or baseline.cells.size() != count:
			return "Ungültige Empfangsbasis."
		if not baseline.undo_used is bool or (baseline.undo_used and not data.undo_used) or not baseline.completed is bool:
			return "Ungültige Merkmale der Empfangsbasis."
		for i: int in range(count):
			if not valid_cell(baseline.cells[i], colors): return "Ungültige Zelle der Empfangsbasis."
			replay[i] = int(baseline.cells[i])
		if baseline.completed != solved(replay, definition): return "Abschluss der Empfangsbasis widerspricht der Matrix."
	var at_cursor: Array[int] = replay.duplicate()
	for action_index: int in range(data.history.size()):
		var action: Variant = data.history[action_index]
		if not action is Array or action.is_empty():
			return "Leere History-Aktion."
		var seen: Dictionary = {}
		for change: Variant in action:
			if not change is Dictionary or not keys(change, ["index", "before", "after"]):
				return "Ungültiger History-Eintrag."
			if not integer(change.index) or int(change.index) < 0 or int(change.index) >= count or seen.has(int(change.index)):
				return "Ungültiger oder doppelter Zellenindex."
			if not valid_cell(change.before, colors) or not valid_cell(change.after, colors) or int(change.before) == int(change.after):
				return "Ungültige History-Werte."
			if replay[int(change.index)] != int(change.before):
				return "History-Replay widerspricht dem Vorzustand."
			seen[int(change.index)] = true
		for change: Dictionary in action:
			replay[int(change.index)] = int(change.after)
		if action_index + 1 == int(data.cursor):
			at_cursor = replay.duplicate()
	for i: int in range(count):
		if at_cursor[i] != int(data.cells[i]):
			return "Matrix und History-Cursor widersprechen sich."
	if not data.completed is bool or data.completed != solved(data.cells, definition):
		return "Abschlussstatus widerspricht der Matrix."
	var view: Variant = data.view
	if not view is Dictionary or not keys(view, ["center", "zoom", "overview", "active_color", "tool", "row_clue_reads", "column_clue_reads"]):
		return "Ungültige Ansicht."
	if not view.center is Array or view.center.size() != 2 or not number(view.center[0]) or not number(view.center[1]):
		return "Ungültiger Rasterfokus."
	if float(view.center[0]) < 0.0 or float(view.center[0]) > float(definition.width) or float(view.center[1]) < 0.0 or float(view.center[1]) > float(definition.height):
		return "Rasterfokus außerhalb des Rätsels."
	if not view.overview is bool or not integer(view.zoom) or not int(view.zoom) in ZOOMS:
		return "Ungültiger Arbeitszoom."
	if not integer(view.active_color) or not int(view.active_color) in colors or not view.tool is String or not view.tool in ["fill", "erase", "hand"]:
		return "Ungültiges Werkzeug oder Farbe."
	if not valid_reads(view.row_clue_reads, definition.rows) or not valid_reads(view.column_clue_reads, definition.columns):
		return "Ungültige Hinweis-Leseposition."
	return ""

static func snapshot(session: Session, view: Dictionary) -> Dictionary:
	return {"schema": 1, "definition_id": session.definition.id, "definition_revision": session.definition.revision,
		"width": session.player.width, "height": session.player.height, "cells": session.player.cells.duplicate(),
		"history": session.player.history.duplicate(true), "cursor": session.player.cursor,
		"undo_used": session.player.undo_used, "completed": session.completed, "view": view.duplicate(true)}

static func apply(data: Dictionary, session: Session) -> void:
	session.gesture.cancel()
	if data.has("progress_space"):
		session.progress_space = data.progress_space
		session.attempt_id = data.attempt.id
		session.help_count = int(data.attempt.help_count)
		session.completion_help_count = int(data.attempt.get("completion_help_count", session.help_count if data.completed else -1))
		session.help_uses = data.attempt.get("uses",{}).duplicate()
		session.completion_uses = data.attempt.get("completion_uses")
		if data.attempt.has("uses"):
			session.completion_help_count = session.completion_uses.size() if session.completion_uses != null else -1
		session.best_stars = int(data.performance.best_stars)
	session.account_baseline = data.get("baseline", {}).duplicate(true)
	session.player.cells.clear()
	for value: Variant in data.cells:
		session.player.cells.append(int(value))
	session.player.history.clear()
	for action: Array in data.history:
		var restored: Array[Dictionary] = []
		for change: Dictionary in action:
			restored.append({"index": int(change.index), "before": int(change.before), "after": int(change.after)})
		session.player.history.append(restored)
	session.player.cursor = int(data.cursor)
	session.player.undo_used = data.undo_used
	session.completed = data.completed
	session.view_state = data.view.duplicate(true)

func validate_slot(data: Variant, definition: Dictionary) -> String:
	return validate(data, definition)

func slot_snapshot(session: Session, view: Dictionary) -> Dictionary:
	return snapshot(session, view)

func older_slot(data: Variant, definition: Dictionary) -> bool:
	return SaveRevision.old_envelope(data,definition,self)

func _parse(path: String, definition: Dictionary) -> Dictionary:
	if not SaveRevision.Recent.safe_file(path):
		return {"status":"invalid","error":"Unsicherer Speicherpfad."}
	if not FileAccess.file_exists(path):
		return {"status": "missing"}
	var file: FileAccess = FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {"status": "invalid", "error": "Datei nicht lesbar."}
	var bytes: PackedByteArray = file.get_buffer(file.get_length())
	file.close()
	return _parse_bytes(bytes, definition)

func _parse_bytes(bytes: PackedByteArray, definition: Dictionary, report_revision: bool = false) -> Dictionary:
	if not SaveRevision.Recent.valid_utf8(bytes): return {"status":"invalid","error":"Ungültiges UTF-8."}
	var raw: String = bytes.get_string_from_utf8()
	var parser: JSON = JSON.new()
	if parser.parse(raw) != OK or not Registry.unique_keys(raw):
		return {"status": "invalid", "error": "JSON beschädigt."}
	if report_revision and parser.data is Dictionary and parser.data.get("definition_id") == definition.id \
			and integer(parser.data.get("definition_revision")) and parser.data.definition_revision != definition.revision:
		return {"status":"revision"}
	var error: String = validate_slot(parser.data, definition)
	if not error.is_empty() and older_slot(parser.data,definition):
		return {"status":"older","data":parser.data}
	return {"status": "valid", "data": parser.data} if error.is_empty() else {"status": "invalid", "error": error}

## files holds both sides of the slot if the caller has read and validated them
## in the same locked step (v6): each file is then read only once per load.
func load_slot(definition: Dictionary, allow_reset: bool = true, files: Dictionary = {}) -> Dictionary:
	var id: String = key_for_definition(str(definition.id))
	if not registered(id):
		return {"status": "error", "error": "Unbekanntes Fixture."}
	if SaveRevision.pending(self,id):
		if not allow_reset: return {"status":"error","error":"Offener Revisionsreset."}
		return _revision_reset(definition)
	var primary: Dictionary = files.primary if files.has("primary") else _parse(path_for(id), definition)
	var backup: Dictionary = files.backup if files.has("backup") else _parse(path_for(id, ".bak"), definition)
	if primary.status == "valid":
		if backup.status == "invalid":
			return {"status": "backup_invalid", "data": primary.data, "error": "Primärstand geladen; Backup beschädigt und Speichern bis zur bewussten Erneuerung gesperrt."}
		return {"status": "loaded", "data": primary.data}
	if backup.status == "valid":
		return {"status": "recovered", "data": backup.data, "error": "Primärstand fehlt oder ist ungültig; gültiges Backup geladen."}
	if primary.status in ["older","missing"] and backup.status in ["older","missing"] and (primary.status == "older" or backup.status == "older"):
		if not allow_reset: return {"status":"error","error":"Ältere Rasterfassung."}
		return _revision_reset(definition)
	if primary.status == "missing" and backup.status == "missing":
		return {"status": "fresh"}
	return {"status": "error", "error": "Gespeicherte Daten unlesbar oder inkompatibel; kein gültiges Backup. Arbeitsstand bewusst zurücksetzen."}

func _revision_reset(definition: Dictionary) -> Dictionary:
	var error: String = SaveRevision.reset(self,definition)
	WebStorage.finished(str(definition.id),error)
	if not error.is_empty(): return {"status":"error","error":error}
	return {"status":"fresh","revision_reset":true}

func _absolute(path: String) -> String:
	return ProjectSettings.globalize_path(path) if path.begins_with("user://") else path

func write_slot(session: Session, view: Dictionary) -> String:
	var error: String = _write_slot(session, view)
	WebStorage.finished(str(session.definition.id), error)
	return error

func _write_slot(session: Session, view: Dictionary, verified: Dictionary = {}) -> String:
	var candidate := slot_snapshot(session, view)
	if session.progress_space != candidate.get("progress_space",""): return "Fortschrittsraum passt nicht zum Slot."
	return _write_snapshot(candidate, session.definition, verified)

func _write_snapshot(candidate: Dictionary, definition: Dictionary, verified: Dictionary = {}) -> String:
	var id: String = key_for_definition(str(definition.id))
	if not registered(id):
		return "Unbekanntes Fixture."
	if SaveRevision.pending(self,id): return "Offener Revisionsreset; zuerst erneut laden."
	var error: String = validate_slot(candidate, definition)
	if not error.is_empty():
		return error
	var primary_path: String = path_for(id)
	var backup_path: String = path_for(id, ".bak")
	var temp_path: String = path_for(id, ".tmp")
	var previous: Dictionary = _parse(primary_path, definition)
	var backup: Dictionary = _parse(backup_path, definition)
	if previous.status in ["missing","older"] and backup.status == "valid":
		return "Gültiges Backup muss vor weiterem Speichern bewusst übernommen werden."
	if previous.status == "invalid" or backup.status == "invalid":
		return "Vorhandene ungültige Daten werden nicht überschrieben."
	if previous.status == "older" or backup.status == "older" and previous.status != "valid":
		return "Älteren Spielstand zuerst über den Revisionsreset laden."
	if DirAccess.make_dir_recursive_absolute(_absolute(root)) != OK:
		return "Speicherverzeichnis nicht erstellbar."
	if OS.get_name() == "Windows":
		return _write_windows_slot(candidate, definition, temp_path, primary_path, backup_path,
			previous.status == "valid", verified)
	var file: FileAccess = FileAccess.open(temp_path, FileAccess.WRITE)
	if file == null:
		return "Temporäre Datei nicht schreibbar."
	file.store_string(JSON.stringify(candidate, "", true, not profile_recent_path.is_empty()) + "\n")
	file.flush()
	var write_error: Error = file.get_error()
	file.close()
	if write_error != OK:
		return "Temporäre Datei nicht vollständig geschrieben."
	if _parse(temp_path, definition).status != "valid":
		return "Temporäre Datei besteht Validierung nicht."
	return _rotate_slot(temp_path, primary_path, backup_path, previous.status == "valid")

func _write_windows_slot(candidate: Dictionary, definition: Dictionary, temporary: String, primary: String,
		backup: String, rotate: bool, verified: Dictionary) -> String:
	var publisher := SaveRevision.Recent.windows_publisher()
	var guest := profile_recent_path.is_empty()
	if not SaveRevision.Recent.safe_file(temporary):
		return "Temporäre Datei nicht schreibbar."
	var raw := JSON.stringify(candidate, "", true, not profile_recent_path.is_empty()) + "\n"
	var bytes := raw.to_utf8_buffer()
	if _parse_bytes(bytes, definition).status != "valid": return "Temporäre Datei besteht Validierung nicht."
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null: return "Temporäre Datei nicht schreibbar."
	# Take the independent read handle before writing. It follows the exact
	# staged file across rename. Closing the writer still precedes both reads.
	var held: bool = publisher != null and publisher.available and publisher.hold(temporary)
	if not held and not guest:
		file.close()
		return "Temporäre Datei nicht lesbar."
	var written := file.store_buffer(bytes)
	file.flush()
	var error := file.get_error()
	file.close()
	var expected := raw.sha256_text()
	if not written or error != OK:
		if held: publisher.drop()
		return "Temporäre Datei besteht Validierung nicht."
	var staged: String = publisher.digest(temporary) if held else ""
	if guest and staged.is_empty():
		# The helper only read the candidate. The Godot path can validate the
		# staged bytes and perform the single rotation with the writer closed.
		if _parse(temporary, definition).status != "valid":
			return "Temporäre Datei besteht Validierung nicht."
		return _rotate_slot(temporary, primary, backup, rotate)
	if staged != expected:
		if held: publisher.drop()
		return "Temporäre Datei besteht Validierung nicht."
	var failure := _rotate_slot(temporary, primary, backup, rotate)
	if not failure.is_empty():
		publisher.drop()
		return failure
	var published: String = publisher.digest(primary, true)
	if guest and published.is_empty() and SaveRevision.Recent.safe_file(primary):
		# Rotation already happened. Confirm the exact, fully validated
		# bytes at Primary without touching any of the three slot paths.
		published = FileAccess.get_sha256(primary)
	if published != expected:
		return "Temporäre Datei nicht als Primärstand bestätigt."
	verified.merge({"path":primary, "sha256":expected})
	return ""

func _rotate_slot(temporary: String, primary: String, backup: String, rotate: bool) -> String:
	if fail_step == "after_temp": return "Testabbruch nach Tempvalidierung."
	if rotate:
		if FileAccess.file_exists(backup) and DirAccess.remove_absolute(_absolute(backup)) != OK:
			return "Altes Backup nicht entfernbar."
		if DirAccess.rename_absolute(_absolute(primary), _absolute(backup)) != OK:
			return "Primärstand nicht als Backup rotierbar."
	if fail_step == "after_rotation": return "Testabbruch nach Backuprotation."
	if DirAccess.rename_absolute(_absolute(temporary), _absolute(primary)) != OK:
		return "Temporäre Datei nicht als Primärstand einsetzbar."
	return ""

func reset_slot(id: String) -> String:
	var error: String = _reset_slot(id)
	WebStorage.finished(str(Registry.by_key(id).get("id", id)), error)
	return error

func _reset_slot(id: String) -> String:
	if not registered(id):
		return "Unbekanntes Fixture."
	if SaveRevision.pending(self,id): return "Offener Revisionsreset; zuerst erneut laden."
	if fail_step == "reset":
		return "Testabbruch vor Reset."
	for suffix: String in [".json", ".bak", ".tmp"]:
		var path: String = path_for(id, suffix)
		if FileAccess.file_exists(path) and DirAccess.remove_absolute(_absolute(path)) != OK:
			return "Arbeitsstand konnte nicht vollständig entfernt werden."
	return ""

func repair_from_backup(definition: Dictionary) -> String:
	var error: String = _repair_from_backup(definition)
	WebStorage.finished(str(definition.id), error)
	return error

func _repair_from_backup(definition: Dictionary) -> String:
	var id: String = key_for_definition(str(definition.id))
	if not registered(id):
		return "Unbekanntes Fixture."
	if SaveRevision.pending(self,id): return "Offener Revisionsreset; zuerst erneut laden."
	var backup: Dictionary = _parse(path_for(id, ".bak"), definition)
	if backup.status != "valid":
		return "Kein gültiges Backup vorhanden."
	var primary: Dictionary = _parse(path_for(id), definition)
	if primary.status == "valid":
		return ""
	var temp_path: String = path_for(id, ".tmp")
	var file: FileAccess = FileAccess.open(temp_path, FileAccess.WRITE)
	if file == null:
		return "Wiederherstellungsdatei nicht schreibbar."
	file.store_string(JSON.stringify(backup.data, "", true, not profile_recent_path.is_empty()) + "\n")
	file.flush()
	var write_error: Error = file.get_error()
	file.close()
	if write_error != OK or _parse(temp_path, definition).status != "valid":
		return "Wiederherstellungsdatei ungültig."
	var primary_path: String = path_for(id)
	if FileAccess.file_exists(primary_path) and DirAccess.remove_absolute(_absolute(primary_path)) != OK:
		return "Beschädigter Primärstand nicht entfernbar."
	if DirAccess.rename_absolute(_absolute(temp_path), _absolute(primary_path)) != OK:
		return "Backup konnte nicht als Primärstand eingesetzt werden."
	return ""

func discard_invalid_backup(definition: Dictionary) -> String:
	var error: String = _discard_invalid_backup(definition)
	WebStorage.finished(str(definition.id), error)
	return error

func _discard_invalid_backup(definition: Dictionary) -> String:
	var id: String = key_for_definition(str(definition.id))
	if not registered(id):
		return "Unbekanntes Fixture."
	if SaveRevision.pending(self,id): return "Offener Revisionsreset; zuerst erneut laden."
	if _parse(path_for(id), definition).status != "valid":
		return "Kein gültiger Primärstand vorhanden."
	var backup_path: String = path_for(id, ".bak")
	if _parse(backup_path, definition).status != "invalid":
		return "Backup ist nicht beschädigt."
	if DirAccess.remove_absolute(_absolute(backup_path)) != OK:
		return "Beschädigtes Backup nicht entfernbar."
	return ""
