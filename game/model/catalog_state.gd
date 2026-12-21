extends RefCounted
## Projection of a validated slot. No filter selection or display text is input.
const Session = preload("res://model/session.gd")

var attempt: String
var status: String
var stars: int
var earned: bool
var locked: bool
var action: String
var repair: String
var reset_allowed: bool
var save_error: String

func _init(item: Session, slot: String, error: String) -> void:
	var moved := not item.player.history.is_empty() or item.player.cells.count(-1) != item.player.cells.size()
	attempt = "solved" if item.completed else "started" if moved else "new"
	locked = slot == "error"
	status = "invalid" if locked else attempt
	stars = 0 if locked else item.best_stars
	earned = not locked and (item.completed or stars > 0)
	action = "blocked" if locked else "view" if item.completed else "resume" if moved else "play"
	match slot:
		"recovered": repair = "adopt"
		"backup_invalid": repair = "renew"
	save_error = error
	reset_allowed = locked or attempt != "new" or not repair.is_empty() or not error.is_empty()

func matches_status(selection: String) -> bool:
	match selection:
		"all": return true
		"open": return not locked and not earned
		"new": return status == "new" and not earned
		"started": return status == "started"
		"solved": return earned
		"improve": return not locked and stars in [1, 2]
	return false
