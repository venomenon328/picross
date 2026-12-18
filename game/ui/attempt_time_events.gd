extends RefCounted
## Maps the page state and deliberate player actions onto the bound attempt
## clock of the active session. It owns no time and no counter. Without a
## bound clock (the v5 player) every call is a no-op. It alone sets and clears
## the page reasons, including CLOSED, SHEET and PROFILE; the page never raises
## them through TimeSaving.interrupt(). HELP_PENDING stays with the model.
const AttemptTime = preload("res://model/attempt_time.gd")
const Block = AttemptTime.Block

## Global page reasons. SHEET and PROFILE only mark a detached session.
const PAGE_REASONS: Array[Block] = [Block.CATALOG, Block.PLAYER_HELP, Block.SETTINGS,
	Block.TRANSITION, Block.FOCUS, Block.MINIMIZED, Block.HIDDEN, Block.CLOSED]

var _session: RefCounted
var _timer: AttemptTime
# Last value this mapping set on _timer, per reason and for playability.
# Only changes are sent, so reasons set by other model paths stay untouched.
var _applied := {}

## The current state of the active session. A different session first
## detaches the previous one with SHEET. A replaced clock gets the full state.
func apply(session: RefCounted, playable: bool, reasons: Dictionary) -> void:
	if session != _session:
		leave(Block.SHEET)
		_session = session
	var timer: AttemptTime = session.timing if session != null else null
	if timer != _timer:
		_timer = timer
		_applied = {}
	if _timer == null:
		return
	var wanted := {Block.SHEET: false, Block.PROFILE: false}
	for reason: Block in PAGE_REASONS:
		wanted[reason] = bool(reasons.get(reason, false))
	# Raise before releasing, so no intermediate state lets the clock run.
	for reason: Block in wanted:
		if wanted[reason]: _set_block(reason, true)
	if not playable: _set_playable(false)
	for reason: Block in wanted:
		if not wanted[reason]: _set_block(reason, false)
	if playable: _set_playable(true)

## Pause the tracked session with its own reason and forget it. Its other
## reasons stay set; a later apply() on it replaces all of them.
func leave(reason: Block) -> void:
	if _timer != null and _session != null and _session.timing == _timer:
		_set_block(reason, true)
		_set_playable(false)
	_session = null
	_timer = null
	_applied = {}

## A deliberate action on the active sheet. The clock itself refuses it
## unless the sheet is playable and unblocked.
func activity(session: RefCounted, action: AttemptTime.Action) -> void:
	if _timer != null and session == _session and session.timing == _timer:
		_timer.activity(action)

func _set_block(reason: Block, value: bool) -> void:
	if _applied.get(reason) != value:
		_applied[reason] = value
		_timer.set_blocked(reason, value)

func _set_playable(value: bool) -> void:
	if _applied.get("playable") != value:
		_applied["playable"] = value
		_timer.set_playable(value)
