extends RefCounted
## A disposable candidate. No reference to the live Session or its timer.
const Timing = preload("res://model/attempt_time.gd")
const Protocol = preload("res://model/sync_protocol.gd")
const FORMAT := "picross-time-archive/v1"
const OPEN := "open"
const MEASURED := "measured"
const UNKNOWN := "unknown"

var records: Dictionary[String, Dictionary] = {}
var checkpoint: Dictionary = {}

static func document(binding: Dictionary, state: Dictionary, history: Dictionary) -> Dictionary:
	var status := OPEN
	if state.is_empty():
		status = MEASURED if history.has(binding.attempt) else UNKNOWN
	return {"format": FORMAT, "binding": binding, "status": status,
		"checkpoint": null if state.is_empty() else state, "records": history.values()}

static func encode(data: Dictionary) -> PackedByteArray:
	return JSON.stringify(data).to_utf8_buffer()

static func decode(raw: PackedByteArray) -> Dictionary:
	# All v1 keys and string alphabets are ASCII. Avoid decoder errors on bad UTF-8.
	for byte: int in raw:
		if byte < 32 or byte > 126:
			return {}
	var parser := JSON.new()
	if parser.parse(raw.get_string_from_utf8()) != OK or not parser.data is Dictionary:
		return {}
	var data: Dictionary = parser.data
	if not data.get("records") is Array:
		return {}
	_normalize(data.get("binding"))
	_normalize(data.get("checkpoint"))
	for item: Variant in data.records:
		_normalize(item)
	# Exact v1 spelling also rejects duplicate keys, trailing commas and fractions
	# that the JSON parser would have rounded to an integral double.
	return data if encode(data) == raw else {}

static func _normalize(value: Variant) -> void:
	if not value is Dictionary:
		return
	for key: String in value:
		if Protocol.count(value[key]):
			value[key] = int(value[key])
	var binding: Variant = value.get("binding")
	if binding is Dictionary and Protocol.count(binding.get("revision")):
		binding.revision = int(binding.revision)

func validate(data: Dictionary, expected: Dictionary, solved: bool, frozen: Variant) -> bool:
	if data.size() != 5 or not data.has_all(["format", "binding", "status", "checkpoint", "records"]):
		return false
	if not data.format is String or data.format != FORMAT or not data.status is String:
		return false
	if not data.binding is Dictionary or data.binding != expected or not data.records is Array:
		return false
	for item: Variant in data.records:
		if not _valid_record(item, expected):
			return false
		var id: String = item.binding.attempt
		if records.has(id):
			return false
		records[id] = item
	var current: String = expected.attempt
	if data.status == OPEN:
		if solved or records.has(current) or not Timing.valid_checkpoint(data.checkpoint, expected):
			return false
		checkpoint = data.checkpoint
		return true
	if not solved or data.checkpoint != null:
		return false
	if data.status == UNKNOWN:
		return not records.has(current)
	if data.status != MEASURED or not records.has(current) or not frozen is Dictionary:
		return false
	var uses: Array = frozen.values()
	var result: Dictionary = records[current]
	return result.checks == uses.count("check") and result.reveals == uses.count("reveal") \
		and result.stars == Protocol.stars_for(uses.size())

static func _valid_record(item: Variant, expected: Dictionary) -> bool:
	if not item is Dictionary or item.size() != 9 or not item.get("binding") is Dictionary:
		return false
	var binding := expected.duplicate()
	binding.attempt = item.binding.get("attempt")
	# ZEIT-BESTAND-B: results of earlier raster revisions stay in the sheet's
	# archive under their own revision, never the archive's own attempt.
	var revision: Variant = item.binding.get("revision")
	if revision is int and revision >= 1 and revision < int(expected.revision) and binding.attempt != expected.attempt:
		binding.revision = revision
	if not Protocol.uuid(binding.attempt) or item.binding != binding:
		return false
	if not item.get("first_solution") is bool or not item.get("incomplete") is bool or not item.has("start_unix"):
		return false
	if item.incomplete:
		if item.start_unix != null:
			return false
	elif not item.start_unix is int or not Protocol.count(item.start_unix):
		return false
	for key: String in ["active_ms", "end_unix", "checks", "reveals", "stars"]:
		if not item.get(key) is int or not Protocol.count(item[key]):
			return false
	var total: int = item.checks + item.reveals
	return Protocol.count(total) and item.stars == Protocol.stars_for(total)
