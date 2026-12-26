extends RefCounted
## One explicit writer for an isolated v6 profile. No timer or callback loop.
const Profile = preload("res://model/account_profile.gd")
const Session = preload("res://model/session.gd")
const Timing = preload("res://model/attempt_time.gd")
const INTERVAL_MS := 30000

enum Status { IDLE, CONFIRMED, PENDING, FAILED, BLOCKED, STALE }

var _profile: Profile
var _session: Session
var _timer: Timing
var _binding: Dictionary
var _requested := false
var _rejected := false
var _flush_pending := false
var _writing := false

func bind(profile: Profile, session: Session) -> bool:
	if _profile != null or profile == null or not profile._timed or not profile.flush_confirmed() \
			or profile._time_writer() != null or not profile._current_session(session) or session.timing == null:
		return false
	var identity := session._time_binding(profile.time_profile())
	if identity.is_empty() or not session.timing.matches_binding(identity): return false
	if session.slot_generation > 0:
		if not profile.locally_confirmed(session.slot_generation) \
				or profile._state.slots[identity.puzzle].primary == null \
				or profile._state.slots[identity.puzzle].primary.binding != identity \
				or not profile._time_bases.has(identity.puzzle):
			return false
	_profile = profile
	_session = session
	_timer = session.timing
	_binding = identity
	profile._writer_ref = weakref(self)
	return true

func _bound() -> bool:
	return _profile != null and _profile._time_writer() == self and _session.timing == _timer \
		and _session.attempt_id == _binding.attempt and _session.progress_space == _binding.space \
		and _session.definition.get("id") == _binding.puzzle and _session.definition.get("revision") == _binding.revision \
		and _profile._owns_session(_session)

# Help and attempt changes own their own tickets. They can take over only
# between writes, on this session, without overtaking queued work.
func allows_action(session: Session) -> bool:
	return _bound() and session == _session and _idle()

## A confirmed remote replacement can invalidate the last page binding.
## A subsequent inventory read may proceed while this writer has no work.
func allows_sync() -> bool:
	return _session != null and _idle() and not _session.gesture.active and (not _bound() or not _needed(true))

func _idle() -> bool:
	return not _writing and not _requested and not _rejected and not _flush_pending

func _gate() -> Status:
	if not _bound(): return Status.STALE
	if not _profile._blocked.is_empty(): return Status.BLOCKED
	if _writing: return Status.PENDING
	if _rejected or _profile.local_failed(): return Status.FAILED
	if not _profile.flush_confirmed(): return Status.PENDING
	if not _profile._current_session(_session): return Status.STALE
	return Status.IDLE

func _needed(force: bool) -> bool:
	if _requested: return true
	var current := _timer.checkpoint()
	var saved: Dictionary = _profile._time_bases.get(_binding.puzzle, {"started": false, "active_ms": 0})
	if current.is_empty(): return not saved.is_empty()
	if saved.is_empty() or not current.started: return false
	if force: return not saved.started or current.active_ms != saved.active_ms
	return current.active_ms - saved.active_ms >= INTERVAL_MS

## In memory only: whether poll(), or flush() with force, would publish now.
func due(force: bool = false) -> bool:
	return _gate() == Status.IDLE and _needed(force)

func status() -> Status:
	var gate := _gate()
	if gate != Status.IDLE: return gate
	if _flush_pending or _session.gesture.active or _needed(false): return Status.PENDING
	return Status.CONFIRMED if _session.slot_generation > 0 else Status.IDLE

func save() -> Status:
	if not _bound(): return Status.STALE
	_requested = true
	return poll()

func interrupt(reason: Timing.Block) -> Status:
	if not _bound(): return Status.STALE
	_timer.set_blocked(reason, true)
	return flush()

func flush() -> Status:
	if not _bound(): return Status.STALE
	# Defer the comparison until any help reservation has resolved.
	if _profile._timed_help != null:
		_flush_pending = true
	elif _needed(true):
		_requested = true
	return poll()

func retry() -> Status:
	if _gate() != Status.FAILED: return status()
	if _profile.local_failed():
		_profile.retry_local()
		return status()
	_rejected = false
	return poll()

func poll() -> Status:
	var gate := _gate()
	if gate != Status.IDLE: return gate
	if _flush_pending:
		_flush_pending = false
		_requested = _needed(true)
	if _session.gesture.active: return Status.PENDING
	if not _needed(false):
		return Status.CONFIRMED if _session.slot_generation > 0 else Status.IDLE
	_requested = false
	_writing = true
	var version := _profile._save(_session, _session.view_state)
	_writing = false
	if version == 0:
		_requested = true
		_rejected = true
	return status()

func detach() -> bool:
	if _profile == null or _profile._time_writer() != self or _writing or not _profile.flush_confirmed(): return false
	if _bound() and (_needed(true) or _session.gesture.active): return false
	_profile._writer_ref = null
	_profile = null
	_session = null
	_timer = null
	_requested = false
	_rejected = false
	_flush_pending = false
	return true
