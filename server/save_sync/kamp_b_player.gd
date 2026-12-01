extends SceneTree
## Temporary KAMP-B-T02 driver, removed after R01. The game owns sessions, files and HTTP.
var book
var app
var client

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error("KAMP-B-T02: " + reason)
	quit(4)

func run() -> void:
	ProjectSettings.set_setting("picross/sync/api_base",OS.get_environment("KAMP_HOST"))
	ProjectSettings.set_setting("picross/sync/loopback_test",true)
	book = load("res://main.tscn").instantiate()
	root.add_child(book)
	app = book.app
	client = app.accounts
	# Collection events are advanced explicitly so two devices can edit offline.
	client.set_process(false)
	await process_frame
	while client.changing: await process_frame
	if not client.signed_in():
		await client.authenticate("login",OS.get_environment("KAMP_USER"),OS.get_environment("KAMP_PASSWORD"),"")
	if not client.signed_in():
		fail("normal account activation failed: " + client.dialog.message.text)
		return
	var stage := OS.get_environment("KAMP_STAGE")
	await client.send_batch()
	if stage == "reconnect" and not client.inventory_ready: await client.send_batch()
	if not client.inventory_ready:
		fail("inventory: " + client.problem)
		return
	if not app.activate("T-01"):
		fail("slot open")
		return
	var item = app.session
	match stage:
		"finish":
			var last := -1
			for i: int in range(item.player.cells.size()):
				if item.definition.solution[i / item.player.width][i % item.player.width] > 0: last = i
			var edits := []
			for i: int in range(item.player.cells.size()):
				var value := int(item.definition.solution[i / item.player.width][i % item.player.width])
				if i != last and value > 0: edits.append({"index":i,"before":-1,"after":value})
			if not item.player.commit(edits):
				fail("synthetic confirmed input")
				return
			item.evaluate()
			app._on_commit()
			app.actions["help-check"].pressed.emit()
			app.actions["help-reveal"].pressed.emit()
			app.board.reveal_chosen.emit(last)
			if not item.completed or item.best_stars != 1 or item.help_count != 2:
				fail("assist and final reveal")
				return
		"resume":
			if not item.completed or item.remaining_help("reveal") != 2 or item.remaining_help("check") != 2:
				fail("resume without refund")
				return
			app._ask_reset_id("T-01")
			app.reset_dialog.confirmed.emit()
			if app.session.help_count != 0 or app.session.best_stars != 1:
				fail("new attempt")
				return
		"offline-a","offline-b":
			var target := 0 if stage == "offline-a" else 1
			if item.help_count != 0:
				fail("offline starting stock")
				return
			app.actions["help-reveal"].pressed.emit()
			app.board.reveal_chosen.emit(target)
			if item.help_count != 1:
				fail("offline reveal")
				return
		"reconnect":
			pass
		_:
			fail("unknown stage")
			return
	if stage != "offline-a":
		for _batch: int in range(5): await client.send_batch()
	var pending: Dictionary = client.profile.status().entries
	if stage == "reconnect" and not pending.values().any(func(row: Dictionary) -> bool: return row.status == "conflict_saved"):
		fail("concurrent raster not retained")
		return
	print("KAMP_B_T02_OK ",stage)
	quit(0)
