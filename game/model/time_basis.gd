extends RefCounted
## ZEIT-UEBERGANG-B: the journal v6 field `time_basis`. It marks an account's
## attempts whose own time did not start from the service's state:
##   {attempt: {"id": sheet, "rule": "add" | "max", "free": local number}}
## - "add" (migration): the device counted from zero. Service time plus own time.
## - "max" (repair, device recovery): the own time can already contain the
##   service's. The larger value, never a sum.
## A marked attempt sends no time above `free` until time_rebase.gd has settled it
## with the service's v4 record.
const Protocol = preload("res://model/sync_protocol.gd")
const ADD := "add"
const MAX := "max"

## Marks attempt. A repaired time stays "max": it is never added again.
static func mark(state: Dictionary, id: String, attempt: String, rule: String) -> void:
	var known: Dictionary = state.time_basis.get(attempt, {})
	if known.get("rule") == MAX: rule = MAX
	state.time_basis[attempt] = {"id": id, "rule": rule, "free": int(known.get("free", 0))}

## Marks of attempts that neither a slot nor the queue names any longer go.
static func prune(state: Dictionary, id: String) -> void:
	for attempt: String in state.time_basis.keys():
		if state.time_basis[attempt].id != id: continue
		var used := false
		var slot: Dictionary = state.slots.get(id, {})
		for role: String in ["primary", "backup"]:
			if slot.get(role) != null and slot[role].binding.attempt == attempt: used = true
		for entry: Dictionary in state.entries.values():
			if entry.id == id and entry.operation == "snapshot" and entry.value.attempt.id == attempt: used = true
		if not used: state.time_basis.erase(attempt)

## The sheet's state was adopted from the service: its time is the basis.
static func forget(state: Dictionary, id: String) -> void:
	for attempt: String in state.time_basis.keys():
		if state.time_basis[attempt].id == id: state.time_basis.erase(attempt)

## The service kept an own version beside its current one. Nothing is added.
static func conflicted(state: Dictionary, id: String) -> void:
	for known: Dictionary in state.time_basis.values():
		if known.id == id: known.rule = MAX

static func valid(state: Dictionary, guest: bool) -> bool:
	if not state.get("time_basis") is Dictionary or (guest and not state.time_basis.is_empty()): return false
	for attempt: Variant in state.time_basis:
		var known: Variant = state.time_basis[attempt]
		if not known is Dictionary or known.size() != 3 or not known.get("id") is String or known.get("rule") not in [ADD, MAX] \
				or not Protocol.count(known.get("free")) or known.free > state.local \
				or not state.highs.get(known.id, {}).get("typed", {}).has(attempt):
			return false
	return true

static func holds(state: Dictionary, entry: Dictionary) -> bool:
	if not entry.has("attempt_time") or entry.status != "pending": return false
	var known: Dictionary = state.time_basis.get(entry.value.attempt.id, {})
	return not known.is_empty() and entry.local > known.free
