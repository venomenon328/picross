extends RefCounted
## Closed v1 mutation vocabulary. Identity/generation are local bindings, never body fields.
const FORMAT = "picross-sync/v1"
const MAX_INTEGER = 9007199254740991
const SEQUENCE_ERRORS = ["sequence_reused", "sequence_stale", "sequence_gap"]

const PROGRESS_FORMAT = "picross-progress/v1"
const PROGRESS_FIELDS = ["definition_id","definition_revision","width","height","cells","undo_used","completed"]

const PRECAMPAIGN = "precampaign-v1"
const HELP_TYPES = ["check", "reveal"]
const HELP_LIMIT = 3

static func scoped_format(name: String, space: String, timed: bool = false) -> String:
	return "picross-%s/v%d" % [name, 4 if timed and space == PRECAMPAIGN else 3 if space == PRECAMPAIGN else 2]

## The closed v4 attempt time: an absolute, confirmed duration, never a delta.
static func valid_time(value: Variant, attempt_id: Variant = null) -> bool:
	if not value is Dictionary or value.size() != 7 or not value.has_all(["attempt_id","status","started","incomplete","start_unix","active_ms","end_unix"]): return false
	if not uuid(value.attempt_id) or (attempt_id != null and value.attempt_id != attempt_id): return false
	if not value.started is bool or not value.incomplete is bool: return false
	for key: String in ["start_unix","active_ms","end_unix"]:
		if value[key] != null and not count(value[key]): return false
	if value.status == "unknown":
		return not value.started and not value.incomplete and value.start_unix == null and value.active_ms == null and value.end_unix == null
	if value.active_ms == null or (value.start_unix == null) != (not value.started or value.incomplete): return false
	if value.status == "open":
		return value.end_unix == null and (value.started or (value.active_ms == 0 and not value.incomplete))
	return value.status == "measured" and value.started and value.end_unix != null

## A completion booked by the service, which assigns first solution, counts and stars.
static func valid_completion(value: Variant) -> bool:
	if not value is Dictionary or value.size() != 10 or not value.has_all(["attempt_id","definition_revision","first_solution","incomplete","start_unix","active_ms","end_unix","checks","reveals","stars"]): return false
	if not uuid(value.attempt_id) or not count(value.definition_revision,1) or not value.first_solution is bool or not value.incomplete is bool: return false
	if (value.start_unix == null) != value.incomplete or (value.start_unix != null and not count(value.start_unix)): return false
	for key: String in ["active_ms","end_unix","checks","reveals"]:
		if not count(value[key]): return false
	return count(value.checks + value.reveals) and count(value.stars,1) and value.stars == stars_for(int(value.checks + value.reveals))

## Godot reads JSON integers as floats. Wire integers are compared after this.
static func integral(value: Variant) -> Variant:
	if value is Dictionary:
		var result := {}
		for key: Variant in value: result[key] = integral(value[key])
		return result
	if value is Array:
		return value.map(func(item: Variant) -> Variant: return integral(item))
	if value is float and count(value, -1): return int(value)
	return value

static func uses_valid(uses: Variant) -> bool:
	if not uses is Dictionary: return false
	for operation: Variant in uses:
		if not uuid(operation) or uses[operation] not in HELP_TYPES: return false
	return true

static func includes_uses(all_uses: Dictionary, subset: Dictionary) -> bool:
	for operation: String in subset:
		if all_uses.get(operation) != subset[operation]: return false
	return true

static func typed_attempt(value: Variant) -> bool:
	if not value is Dictionary or value.size() != 4 or not uuid(value.get("id")): return false
	if not uses_valid(value.get("uses")) or not count(value.get("help_count")) or value.help_count != value.uses.size(): return false
	if not value.has("completion_uses"): return false
	return value.completion_uses == null or (uses_valid(value.completion_uses) and includes_uses(value.uses,value.completion_uses))

static func space_id(value: Variant) -> bool:
	return matches(value, "\\A[a-z][a-z0-9-]{0,47}\\z")

static func performance(value: Variant) -> bool:
	return value is Dictionary and value.size() == 2 and count(value.get("best_stars")) and value.best_stars <= 3 and value.get("ever_solved") is bool and value.ever_solved == (value.best_stars > 0)

static func attempt(value: Variant) -> bool:
	if not value is Dictionary or not uuid(value.get("id")) or not count(value.get("help_count")): return false
	if value.size() == 2: return true
	return value.size() == 3 and count(value.get("completion_help_count")) and value.completion_help_count <= value.help_count

static func completion_help(snapshot: Dictionary) -> int:
	if snapshot.attempt.has("completion_uses"):
		return snapshot.attempt.completion_uses.size() if snapshot.attempt.completion_uses is Dictionary else -1
	return int(snapshot.attempt.get("completion_help_count", snapshot.attempt.help_count if snapshot.get("completed") == true else -1))

static func stars_for(help_count: int) -> int:
	return maxi(1, 3 - help_count) if help_count >= 0 else 0

static func matches(value: Variant, pattern: String) -> bool:
	if not value is String:
		return false
	var regex := RegEx.new()
	regex.compile(pattern)
	return regex.search(value) != null

static func uuid(value: Variant) -> bool:
	return matches(value, "\\A[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\z")

static func count(value: Variant, minimum: int = 0) -> bool:
	return (value is int or value is float) and value >= minimum and value <= MAX_INTEGER and floor(value) == value

## Called only after SaveStore has validated the full local snapshot.
static func progress(snapshot: Dictionary, space: String = "") -> Dictionary:
	if snapshot.get("progress_space","") != space: return {}
	var result := {"format":PROGRESS_FORMAT}
	for key: String in PROGRESS_FIELDS:
		result[key] = snapshot[key]
	# Godot parses JSON numbers as floats. Canonicalize integral wire fields before hashing.
	for key: String in ["definition_revision","width","height"]:
		result[key] = int(result[key])
	var cells: Array[int] = []
	for cell: Variant in snapshot.cells:
		cells.append(int(cell))
	result.cells = cells
	if not space.is_empty():
		result.format = scoped_format("progress",space)
		result.progress_space = space
		result.attempt = {"id":snapshot.attempt.id, "help_count":int(snapshot.attempt.help_count)}
		if space == PRECAMPAIGN:
			result.attempt = snapshot.attempt.duplicate(true)
			result.attempt.help_count = int(snapshot.attempt.help_count)
		elif snapshot.attempt.has("completion_help_count"):
			result.attempt.completion_help_count = int(snapshot.attempt.completion_help_count)
		result.performance = {"ever_solved":snapshot.performance.ever_solved, "best_stars":int(snapshot.performance.best_stars)}
	return result

static func valid_progress(value: Variant, id: String, space: String = "") -> bool:
	if not value is Dictionary or not value.has_all(PROGRESS_FIELDS):
		return false
	if space.is_empty():
		if value.size() != 8 or value.get("format") != PROGRESS_FORMAT: return false
	else:
		if value.size() != 11 or value.get("format") != scoped_format("progress",space) or value.get("progress_space") != space: return false
		if not performance(value.get("performance")): return false
		if space == PRECAMPAIGN:
			if not typed_attempt(value.get("attempt")) or (value.completed == true and value.attempt.completion_uses == null): return false
		elif not attempt(value.get("attempt")): return false
		if value.performance.best_stars < stars_for(completion_help(value)): return false
	if value.definition_id != id or not count(value.definition_revision,1):
		return false
	if not count(value.width,1) or value.width > 50 or not count(value.height,1) or value.height > 50:
		return false
	if not value.undo_used is bool or not value.completed is bool or not value.cells is Array or value.cells.size() != value.width * value.height:
		return false
	var colors := {}
	for cell: Variant in value.cells:
		if not count(cell,-1): return false
		if cell > 0: colors[int(cell)] = true
	return colors.size() <= 8

## v4 (timed) carries a snapshot's absolute attempt time. Its decisions are
## v4 too; the service takes the chosen version's own stored time.
static func mutation(entry: Dictionary, sequence: int, base: int, space: String = "", v4: bool = false) -> Dictionary:
	if not count(sequence, 1) or not count(base):
		return {}
	var body := {"format":FORMAT, "request_seq":sequence, "base_server_revision":base, "operation":entry.operation}
	var timed: bool = entry.has("attempt_time") or (v4 and entry.operation in ["discard","resolve","restore"])
	if timed and (space != PRECAMPAIGN or (entry.operation == "snapshot") != entry.has("attempt_time")): return {}
	if not space.is_empty():
		body.format = scoped_format("sync",space,timed)
		body.progress_space = space
	match entry.operation:
		"snapshot":
			if not valid_progress(entry.value,entry.id,space): return {}
			body.save = entry.value
			if timed:
				if not valid_time(entry.attempt_time,entry.value.attempt.id) or (entry.attempt_time.status == "open") != (entry.value.attempt.completion_uses == null): return {}
				body.time = entry.attempt_time
		"reset":
			if not count(entry.value, 1): return {}
			body.definition_revision = entry.value
		"resolve", "discard":
			if not uuid(entry.value): return {}
			body.candidate_id = entry.value
		"restore":
			if not count(entry.value, 1): return {}
			body.history_revision = entry.value
		_:
			return {}
	return body

static func request_hash(request: Dictionary) -> String:
	return ("%s\n%s\n%s" % [request.method,request.path,request.body]).sha256_text()

static func valid_record(row: Dictionary, id: String) -> bool:
	if row.size() != 9 or not row.has_all(["puzzle_id","definition_revision","kind","device_id","device_name","server_revision","updated_at","save","validation"]): return false
	return count(row.server_revision,1) and row.updated_at is String and not row.updated_at.is_empty() and valid_saved_state(row,id)


static func valid_saved_state(row: Dictionary, id: String) -> bool:
	if row.puzzle_id != id or not count(row.definition_revision,1) or not uuid(row.device_id): return false
	if not row.device_name is String or row.device_name.is_empty() or row.device_name.length() > 64: return false
	if row.kind == "reset": return row.save == null and row.validation == null
	return row.kind == "snapshot" and row.validation == "progress_structure_checked" and valid_progress(row.save,id) and row.save.definition_revision == row.definition_revision

static func valid_checkpoint(value: Dictionary, account: String, device: String, space: String = "", timed: bool = false) -> bool:
	if value.size() != (7 if space.is_empty() else 8) or not value.has_all(["format","account_id","device_id","last_request_seq","last_request_hash","response_status","response_body"]): return false
	if value.get("progress_space","") != space or value.format != ("picross-device-checkpoint/v1" if space.is_empty() else scoped_format("device-checkpoint",space,timed)) or value.account_id != account or value.device_id != device or not count(value.last_request_seq): return false
	if value.last_request_seq == 0: return value.last_request_hash == null and value.response_status == null and value.response_body == null
	return matches(value.last_request_hash,"\\A[0-9a-f]{64}\\z") and count(value.response_status) and int(value.response_status) in [200,409] and value.response_body is String

static func valid_reply(request: Dictionary, status: int, reply: Dictionary, space: String = "") -> bool:
	var body: Dictionary = JSON.parse_string(request.body)
	var has_achievement := not space.is_empty() and reply.has("achievement")
	var timed: bool = space == PRECAMPAIGN and body.get("format") == scoped_format("sync",space,true)
	if reply.size() != (7 if space.is_empty() else 8) + int(has_achievement) or not reply.has_all(["format","request_seq","outcome","server_revision","candidate_id","code","sequence_consumed"]):
		return false
	if reply.get("progress_space","") != space or reply.format != (FORMAT if space.is_empty() else scoped_format("sync",space,timed)) or not count(reply.request_seq, 1) or reply.request_seq != body.request_seq or not count(reply.server_revision) or not reply.sequence_consumed is bool:
		return false
	if reply.code == "completion_conflict" and not timed: return false
	if (status != 200 if reply.code == "ok" else status != 409):
		return false
	if reply.sequence_consumed == (reply.code in SEQUENCE_ERRORS):
		return false
	if space == PRECAMPAIGN and body.operation == "snapshot" and reply.code in ["ok","conflict_saved"] and not has_achievement: return false
	if has_achievement and (body.operation != "snapshot" or reply.code not in ["ok","conflict_saved"]): return false
	if has_achievement and space == PRECAMPAIGN:
		var score: Variant = reply.achievement
		if not score is Dictionary or not performance(score.get("performance")): return false
		var effective: Dictionary = score.duplicate()
		effective.erase("performance")
		if timed:
			# The service returns the attempt's effective time and its booked completion.
			if not effective.has("time") or not effective.has("completion"): return false
			if effective.time != null and not valid_time(effective.time,body.save.attempt.id): return false
			if effective.completion != null and (not valid_completion(effective.completion) or effective.completion.attempt_id != body.save.attempt.id): return false
			if body.time.status == "measured" and effective.completion == null: return false
			effective.erase("time")
			effective.erase("completion")
		if not typed_attempt(effective) or effective.id != body.save.attempt.id or not includes_uses(effective.uses,body.save.attempt.uses): return false
		if body.save.attempt.completion_uses != null and effective.completion_uses == null: return false
		if effective.completion_uses != null and score.performance.best_stars < stars_for(effective.completion_uses.size()): return false
	elif has_achievement:
		var score: Variant = reply.achievement
		if not score is Dictionary or score.size() != 3: return false
		if not performance(score.get("performance")) or not count(score.get("help_count"),int(body.save.attempt.help_count)): return false
		var completion := completion_help(body.save)
		if completion < 0:
			if not score.has("completion_help_count") or score.completion_help_count != null: return false
		elif not count(score.get("completion_help_count"),completion) or score.completion_help_count > score.help_count or score.performance.best_stars < stars_for(int(score.completion_help_count)): return false
	match reply.code:
		"ok":
			var candidate: Variant = body.get("candidate_id")
			var discard: bool = body.operation == "discard"
			return (reply.candidate_id == candidate and reply.outcome == ("discarded" if discard else "applied")
				and reply.server_revision == body.base_server_revision + (0 if discard else 1))
		"conflict_saved":
			return body.operation in ["snapshot","reset"] and reply.outcome == "conflict" and uuid(reply.candidate_id)
		"request_abandoned", "candidate_missing", "history_missing", "revision_conflict", "storage_limit", "conflict_limit", "completion_conflict", "sequence_reused", "sequence_stale", "sequence_gap":
			return reply.outcome == "rejected" and reply.candidate_id == null
	return false
