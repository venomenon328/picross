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
		if not Protocol.matches(id,"\\A[A-Za-z0-9_-]{1,128}\\z") or not known is Dictionary: return false
		if not known.get("attempts") is Dictionary or not Protocol.count(known.get("best_stars")) or known.best_stars > 3: return false
		var fields := ["attempts"]
		if known.size() != 2:
			if known.size() != 4 or not known.get("completions") is Dictionary or not known.get("corrections") is Dictionary: return false
			fields.append_array(["completions","corrections"])
		for field: String in fields:
			for attempt_id: Variant in known[field]:
				var value: Variant = known[field][attempt_id]
				if not Protocol.uuid(attempt_id) or not Protocol.count(value) or (field == "completions" and value > 3): return false
	return true

static func _known(ledger: Dictionary, id: String, local_guest: bool) -> Dictionary:
	var known: Dictionary = ledger.get(id,{"best_stars":0,"attempts":{}})
	if not local_guest and not known.has("completions"):
		# Older account ledgers stored an aggregate without its source. Use
		# retained completions and server observations to recover its provenance.
		known.best_stars = 0
		known.completions = {}
		known.corrections = {}
	ledger[id] = known
	return known

static func best(known: Dictionary, local_guest: bool) -> int:
	if local_guest: return int(known.get("best_stars",0))
	if not known.has("completions"): return 0
	var stars := int(known.best_stars)
	for score: Variant in known.completions.values():
		stars = maxi(stars,int(score))
	return stars

static func _correct(known: Dictionary, attempt_id: String, help_count: int) -> void:
	known.corrections[attempt_id] = maxi(int(known.corrections.get(attempt_id,0)),help_count)
	if known.completions.has(attempt_id):
		known.completions[attempt_id] = mini(int(known.completions[attempt_id]),Protocol.stars_for(help_count))

static func remember(ledger: Dictionary, data: Dictionary, local_guest: bool, verified_stars: int = -1) -> void:
	var known := _known(ledger,data.definition_id,local_guest)
	var attempt: Dictionary = data.attempt
	var previous := int(known.attempts.get(attempt.id,0))
	known.attempts[attempt.id] = maxi(previous,int(attempt.help_count))
	if local_guest or verified_stars >= 0:
		known.best_stars = maxi(int(known.best_stars),int(data.performance.best_stars) if local_guest else verified_stars)
		if not local_guest and attempt.help_count > previous:
			_correct(known,attempt.id,int(attempt.help_count))
		return
	var completion := Protocol.completion_help(data)
	if completion >= 0:
		var score := Protocol.stars_for(maxi(completion,int(known.corrections.get(attempt.id,0))))
		known.completions[attempt.id] = maxi(int(known.completions.get(attempt.id,0)),score)

static func reconcile(ledger: Dictionary, submitted: Dictionary, achievement: Dictionary) -> void:
	var known := _known(ledger,submitted.definition_id,false)
	var attempt_id: String = submitted.attempt.id
	var previous := int(known.attempts.get(attempt_id,0))
	known.attempts[attempt_id] = maxi(previous,int(achievement.help_count))
	known.best_stars = maxi(int(known.best_stars),int(achievement.performance.best_stars))
	var completion := Protocol.completion_help(submitted)
	if achievement.help_count > submitted.attempt.help_count:
		_correct(known,attempt_id,int(achievement.help_count))
	if completion >= 0 and achievement.completion_help_count > completion:
		_correct(known,attempt_id,int(achievement.completion_help_count))

func with_highs(data: Dictionary, verified_stars: int = 0) -> Dictionary:
	if space.is_empty(): return data
	var known: Dictionary = highs.get(data.definition_id,{})
	var stars := maxi(best(known,guest),verified_stars)
	var completion := Protocol.completion_help(data)
	data.attempt.help_count = maxi(int(data.attempt.help_count),int(known.get("attempts",{}).get(data.attempt.id,0)))
	if guest:
		stars = maxi(stars,int(data.performance.best_stars))
	elif completion >= 0:
		completion = maxi(completion,int(known.get("corrections",{}).get(data.attempt.id,0)))
		if data.attempt.has("completion_help_count"): data.attempt.completion_help_count = completion
		stars = maxi(stars,Protocol.stars_for(completion))
	data.performance = {"ever_solved":stars > 0,"best_stars":stars}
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
		if data.performance.best_stars < Protocol.stars_for(Protocol.completion_help(data)): return "Fehlende Abschlusswertung."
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
		if session.completion_help_count >= 0:
			data.attempt.completion_help_count = session.completion_help_count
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
		with_highs(data,int(progress.performance.best_stars))
	data.history = []
	data.cursor = 0
	return data if validate_slot(data, session.definition).is_empty() else {}
