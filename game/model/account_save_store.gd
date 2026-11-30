extends "res://model/save_store.gd"
## Account saves replay local history from the last accepted remote progress.
const ACCOUNT_FORMAT = "picross-account-save/v1"
const Protocol = preload("res://model/sync_protocol.gd")

var space := ""
var guest := false
var highs := {}

static func valid_highs(ledger: Variant) -> bool:
	if not ledger is Dictionary: return false
	for id: Variant in ledger:
		var known: Variant = ledger[id]
		if not Protocol.matches(id,"\\A[A-Za-z0-9_-]{1,128}\\z") or not known is Dictionary or known.size() != 2: return false
		if not known.get("attempts") is Dictionary or not Protocol.count(known.get("best_stars")) or known.best_stars > 3: return false
		for attempt_id: Variant in known.attempts:
			if not Protocol.uuid(attempt_id) or not Protocol.count(known.attempts[attempt_id]): return false
	return true

static func remember(ledger: Dictionary, data: Dictionary) -> void:
	var known: Dictionary = ledger.get(data.definition_id,{"best_stars":0,"attempts":{}})
	known.best_stars = maxi(int(known.best_stars),int(data.performance.best_stars))
	var attempt: Dictionary = data.attempt
	known.attempts[attempt.id] = maxi(int(known.attempts.get(attempt.id,0)),int(attempt.help_count))
	ledger[data.definition_id] = known

func with_highs(data: Dictionary) -> Dictionary:
	if space.is_empty(): return data
	var known: Dictionary = highs.get(data.definition_id,{})
	var stars := maxi(int(data.performance.best_stars),int(known.get("best_stars",0)))
	data.performance = {"ever_solved":stars > 0,"best_stars":stars}
	data.attempt.help_count = maxi(int(data.attempt.help_count),int(known.get("attempts",{}).get(data.attempt.id,0)))
	return data

func space_fields(data: Variant) -> bool:
	return data is Dictionary and data.get("format") == ("picross-save/v2" if guest else "picross-account-save/v2") and data.get("progress_space") == space and Protocol.attempt(data.get("attempt")) and Protocol.performance(data.get("performance"))

func legacy_shape(data: Dictionary) -> Dictionary:
	var state := data.duplicate()
	for key: String in ["attempt","performance","progress_space"]: state.erase(key)
	state.format = ACCOUNT_FORMAT
	return state

static func validate_account(data: Variant, definition: Dictionary) -> String:
	if not data is Dictionary or not keys(data, ["format", "definition_id", "definition_revision", "width", "height", "baseline", "cells", "history", "cursor", "undo_used", "completed", "view"]):
		return "Ungültiges Kontospeicherformat."
	if data.format != ACCOUNT_FORMAT or not data.baseline is Dictionary or data.baseline.is_empty():
		return "Unbekannte Kontospeicherversion oder fehlende Empfangsbasis."
	return validate_state(data, definition, data.baseline)

func validate_slot(data: Variant, definition: Dictionary) -> String:
	if not space.is_empty():
		if not space_fields(data): return "Ungültiger Fortschrittsraum oder Versuch."
		if data.get("completed") == true and data.performance.best_stars < maxi(1,3-int(data.attempt.help_count)): return "Fehlende Abschlusswertung."
		return validate_account(legacy_shape(data),definition)
	if data is Dictionary and data.has("schema"):
		return validate(data, definition)
	return validate_account(data, definition)

func older_slot(data: Variant, definition: Dictionary) -> bool:
	if not space.is_empty():
		if not space_fields(data): return false
		data = legacy_shape(data)
	if not data is Dictionary or not data.has("format"): return super.older_slot(data,definition)
	if not keys(data,["format","definition_id","definition_revision","width","height","baseline","cells","history","cursor","undo_used","completed","view"]): return false
	if data.format != ACCOUNT_FORMAT or data.definition_id != definition.id or not data.baseline is Dictionary or data.baseline.is_empty(): return false
	return SaveRevision.older_state(data,definition,self,data.baseline)

func slot_snapshot(session: Session, view: Dictionary) -> Dictionary:
	var data := snapshot(session, view)
	data.erase("schema")
	data.format = ACCOUNT_FORMAT
	data.baseline = session.account_baseline.duplicate(true)
	if data.baseline.is_empty():
		var empty: Array[int] = []
		empty.resize(session.player.width * session.player.height)
		empty.fill(-1)
		data.baseline = {"cells": empty, "undo_used": false, "completed": solved(empty, session.definition)}
	if not space.is_empty():
		data.format = "picross-save/v2" if guest else "picross-account-save/v2"
		data.progress_space = session.progress_space
		data.attempt = {"id":session.attempt_id,"help_count":session.help_count}
		data.performance = {"ever_solved":session.best_stars > 0,"best_stars":session.best_stars}
		return with_highs(data)
	return data

func received(progress: Variant, session: Session) -> Dictionary:
	if not Protocol.valid_progress(progress, session.definition.id, space): return {}
	var data := slot_snapshot(session, session.view_state)
	if Protocol.progress(data, space) == progress:
		return data if validate_slot(data, session.definition).is_empty() else {}
	for key: String in Protocol.PROGRESS_FIELDS:
		data[key] = progress[key]
	data.baseline = {"cells": progress.cells.duplicate(), "undo_used": progress.undo_used, "completed": progress.completed}
	if not space.is_empty():
		data.attempt = progress.attempt.duplicate()
		data.performance = progress.performance.duplicate()
		with_highs(data)
	data.history = []
	data.cursor = 0
	return data if validate_slot(data, session.definition).is_empty() else {}
