extends "res://model/time_repair.gd"
## ZEIT-UEBERGANG-B: settles a marked attempt (time_basis.gd) with the service's
## v4 record. One journal image replaces the archives of the sheet, the queued
## times and the mark together, so the service time counts exactly once. New
## archives are published before it; an interruption leaves them unreferenced
## and the next run reaches the same result. Loaded late, like time_settle.gd.
const TimeBasis = Profile.TimeBasis

var _attempt: String
var _rule: String
## The service's effective time of the attempt, empty if it knows none.
var _service := {}
## The service's booked completion of the attempt on this raster, or empty.
var _booked := {}
## "max" only: the largest known time of the attempt.
var _largest := 0

func _init(profile: Profile) -> void:
	super._init(profile)
	_tag = "rebase"

## Settles entry, the first pending one of its sheet, against record (null: the
## service has no state of the sheet). live is the page's session of the sheet.
## False changes nothing and is repeated later.
func settle(entry: Dictionary, record: Variant, live: Session) -> bool:
	var id: String = entry.id
	_attempt = entry.value.attempt.id
	_rule = _p._state.time_basis[_attempt].rule
	var next: Dictionary = _p._state.duplicate(true)
	var same: bool = entry.base_server_revision == (0 if record == null else record.server_revision)
	if record != null:
		same = same and record.definition_revision == entry.value.definition_revision
		for item: Dictionary in record.completions:
			if item.attempt_id == _attempt and item.definition_revision == entry.value.definition_revision: _booked = Protocol.integral(item)
		if record.time != null and record.time.attempt_id == _attempt and record.time.status == "open": _service = Protocol.integral(record.time)
	var queued := []
	for key: String in next.entries:
		var other: Dictionary = next.entries[key]
		if other.id == id and other.status == "pending" and other.has("attempt_time") and other.value.attempt.id == _attempt: queued.append(other)
	var measured := queued.any(func(row: Dictionary) -> bool: return row.attempt_time.status == "measured")
	if _booked.is_empty() and same: _largest = _known_time(queued)
	elif _booked.is_empty() or not measured:
		# Another device stored a newer version (the existing conflict path), or
		# closed the attempt while this board is still open. Own values stay.
		# The mark stays too: later time waits for the then current record.
		for row: Dictionary in queued:
			next.time_basis[_attempt].free = maxi(int(next.time_basis[_attempt].free), int(row.local))
			# A completion without a known time never contradicts a booked one.
			if not _booked.is_empty() and row.attempt_time.status == "unknown": row.erase("attempt_time")
		next.time_basis[_attempt].rule = TimeBasis.MAX
		return _valid(next) and _step() and _p._publish(next)
	for row: Dictionary in queued: _wire_time(row.attempt_time)
	var slot: Dictionary = next.slots.get(id, {})
	for role: String in ["primary", "backup"]:
		if slot.get(role) != null and not _archive(slot[role]): return false
	next.time_basis.erase(_attempt)
	if not _valid(next) or not _step() or not _p._publish(next): return false
	_follow(id, live)
	return true

## Largest known time for "max": a repair can leave a queued value above the
## repaired one.
func _known_time(queued: Array) -> int:
	var largest := int(_service.get("active_ms", 0))
	for row: Dictionary in queued:
		if row.attempt_time.active_ms != null: largest = maxi(largest, int(row.attempt_time.active_ms))
	return largest

## The settled form of one own time of the attempt, empty if it stays as it is.
## Next to a started time of the service no own time is complete, whatever its
## size: "max" lost a part of it, "add" never had it.
func _settled(active: int) -> Dictionary:
	var started: bool = _service.get("started", false)
	var total := maxi(active, _largest)
	if _rule == TimeBasis.ADD:
		if not started: return {}
		total = mini(active + int(_service.active_ms), Protocol.MAX_INTEGER)
	elif not started and total == active: return {}
	return {"started": true, "incomplete": true, "start_unix": null, "active_ms": total}

func _open_time(point: Dictionary) -> void:
	if _booked.is_empty(): point.merge(_settled(int(point.active_ms)), true)

## Counts and stars keep the frozen basis of the archive's own bytes.
func _record_time(record: Dictionary) -> void:
	var source := _booked if not _booked.is_empty() else _settled(int(record.active_ms))
	for field: String in ["incomplete", "start_unix", "active_ms", "end_unix", "first_solution"]:
		if source.has(field): record[field] = source[field]

func _wire_time(time: Dictionary) -> void:
	if time.status == "open": _open_time(time)
	elif time.status == "measured":
		_record_time(time)
		time.erase("first_solution")

## Every time of the attempt in the archive that ref names, under a new name.
## The generation and the slot bytes stay. A damaged archive has nothing to
## settle: its later repair marks the attempt again. False: unproven or not written.
func _archive(ref: Dictionary) -> bool:
	var file := Timed._read(_files._path(ref))
	if file.error != OK: return file.error in DAMAGE
	if _files.stored_time(ref).is_empty(): return true
	var archive := TimeArchive.decode(file.bytes)
	for record: Dictionary in archive.records:
		if record.binding.attempt == _attempt: _record_time(record)
	if archive.checkpoint != null and archive.binding.attempt == _attempt: _open_time(archive.checkpoint)
	var bytes := TimeArchive.encode(archive)
	if bytes == file.bytes: return true
	ref.archive_sha256 = Timed._digest(bytes)
	return _step() and _files._publish(_files._path(ref), bytes) == OK and not _files.stored_time(ref).is_empty()

## The page's session and the writer's baseline move with the archives. The
## clock object stays, also while it runs.
func _follow(id: String, live: Session) -> void:
	var base: Dictionary = _p._time_bases.get(id, {})
	if not base.is_empty() and base.binding.attempt == _attempt: _open_time(base)
	if live == null or live.definition.id != id or not _p._owns_session(live): return
	if live._records.has(_attempt): _record_time(live._records[_attempt])
	if live.attempt_id != _attempt or live.timing == null: return
	var point := live.timing.checkpoint()
	if point.is_empty(): return
	var before: Dictionary = point.duplicate()
	_open_time(point)
	if point != before: live.timing.rebase(int(point.active_ms))
