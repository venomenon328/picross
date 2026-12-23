extends RefCounted
## One v6 reservation. No profile lock is held across an adapter callback.
const Profile = preload("res://model/account_profile.gd")
const Store = preload("res://model/account_save_store.gd")
const Session = preload("res://model/session.gd")
const Timing = preload("res://model/attempt_time.gd")

# Both ends of an immediate solution must use the same calendar observation.
# The candidate stays paused, even if the sheet regains focus meanwhile.
class ConfirmationClock extends Timing.Clock:
	var instant: int

	func unix_seconds() -> int:
		return instant

var version: int
var published := false
var confirmed: Callable
var _key: String
var _live: Session
var _candidate: Session
var _timer: Timing
var _baseline: Dictionary
var _before: Dictionary
var _checkpoint: Dictionary
var _records: Dictionary
var _data: Dictionary

func reserve(profile: Profile, live: Session, kind: String, changes: Array, callback: Callable) -> bool:
	_key = profile._store.key_for_definition(live.definition.id)
	if _key.is_empty() or live.definition != Profile.Definition.load_fixture(_key) \
			or live.timing == null or live._time_profile != profile.time_profile() \
			or not live.timing.matches_binding(live._time_binding(profile.time_profile())) \
			or profile._state.local >= Profile.Protocol.MAX_INTEGER:
		return false
	var slot: Dictionary = profile._state.slots.get(live.definition.id, {})
	if not slot.is_empty() and (slot.primary == null or slot.primary.binding.attempt != live.attempt_id \
			or not profile.locally_confirmed(live.slot_generation)):
		return false
	_before = profile._store.slot_snapshot(live, live.view_state).duplicate(true)
	if not profile._store.validate_slot(_before, live.definition).is_empty() \
			or not _same_attempt(live) or live.remaining_help(kind) == 0:
		return false
	_live = live
	_baseline = live.account_baseline.duplicate(true)
	_timer = live.timing
	_timer.set_blocked(Timing.Block.HELP_PENDING, true)
	_checkpoint = _timer.checkpoint()
	_records = live._records.duplicate(true)
	_candidate = Session.new(live.definition)
	Store.apply(_before.duplicate(true), _candidate)
	_candidate._profile_binding = live._profile_binding
	_candidate.slot_generation = live.slot_generation
	_candidate._time_profile = live._time_profile
	_candidate._records = live._records.duplicate(true)
	if not changes.is_empty() and not _candidate.player.commit(changes):
		cancel()
		return false
	_candidate.help_uses[Session.new_uuid()] = kind
	_candidate.help_count = _candidate.help_uses.size()
	version = int(profile._state.local) + 1
	confirmed = callback
	return true

func _same_attempt(s: Session) -> bool:
	return s.attempt_id == _before.attempt.id and s.help_uses == _before.attempt.uses \
		and s.help_count == _before.attempt.help_count and s.completion_uses == _before.attempt.completion_uses \
		and s.completion_help_count == Profile.Protocol.completion_help(_before) \
		and s.best_stars == _before.performance.best_stars

func _unchanged(profile: Profile) -> bool:
	if not profile._owns_session(_live) or _live.slot_generation != _candidate.slot_generation \
			or _live.definition != _candidate.definition or _live.gesture.active or not _same_attempt(_live) \
			or _live.timing != _timer or _live._time_profile != profile.time_profile() \
			or not _timer.matches_binding(_live._time_binding(profile.time_profile())) \
			or _timer.checkpoint() != _checkpoint or _live._records != _records or _live.account_baseline != _baseline:
		return false
	# The ledger already includes this use at release. Compare the original
	# game directly, without projecting the new highs onto it.
	var game := Store.snapshot(_live, _live.view_state)
	for field: String in game:
		if field != "schema" and game[field] != _before[field]: return false
	return true

func cancel() -> void:
	_timer.set_blocked(Timing.Block.HELP_PENDING, false)

func confirmation_time() -> int:
	return _timer._clock.unix_seconds()

func publish(profile: Profile, instant: int) -> bool:
	var clock := ConfirmationClock.new()
	clock.instant = instant
	if not _unchanged(profile) or not profile._current_session(_live) or version != profile._state.local + 1:
		return false
	var timing := Timing.new(_live._time_binding(profile.time_profile()), clock)
	if _checkpoint.is_empty():
		if not _live._time_solved(): return false
		timing.close()
	elif _live._time_solved() or not timing.restore(_checkpoint):
		return false
	_candidate.timing = timing
	timing.confirmed_help()
	_candidate.evaluate()
	_data = profile._store.slot_snapshot(_candidate, _candidate.view_state)
	if not profile._store.validate_slot(_data, _candidate.definition).is_empty(): return false
	Profile.Timed.normalize_snapshot(_data, _candidate.definition)
	var verified := {}
	var entry := {"id": _candidate.definition.id, "operation": "snapshot", "value": _data}
	var write := func() -> String: return profile._store._write_snapshot(_data, _candidate.definition, verified)
	published = profile._change_slot(_key, entry, write, verified, _candidate) == version
	return published

func release(profile: Profile) -> bool:
	if not published or not _unchanged(profile) or profile._slot_generation(_live) != version:
		return false
	Store.apply(_data, _live)
	_live.slot_generation = version
	_live._records = _candidate._records.duplicate(true)
	_timer.release_help(_candidate.timing.checkpoint())
	return true
