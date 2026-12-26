extends SceneTree
const Definition = preload("res://model/definition.gd")
const Player = preload("res://model/player.gd")
const Gesture = preload("res://model/gesture.gd")
const Session = preload("res://model/session.gd")
const GridView = preload("res://ui/grid_view.gd")
const Main = preload("res://ui/main.gd")
const SaveStore = preload("res://model/save_store.gd")
var checked: int = 0
var failures: int = 0
var fixture: Dictionary

func _initialize() -> void:
	call_deferred("run")

func check(condition: bool, description: String) -> void:
	checked += 1
	if not condition:
		failures += 1
		print("FAIL: ", description)

func run() -> void:
	# Exercise the real assertion/report/exit path without rerunning the suite.
	if OS.get_cmdline_user_args().has("--force-failure"):
		check(false, "P1_EXPECTED_FAILURE")
		finish()
		return
	var temporary: String = OS.get_environment("P1_TEST_SAVE_ROOT")
	if temporary.is_empty():
		temporary = OS.get_environment("TEMP") if OS.has_feature("windows") else OS.get_environment("TMPDIR")
	if temporary.is_empty():
		temporary = "/tmp"
	SaveStore.test_root_override = temporary.path_join("picross-p1-tests-%d" % Time.get_ticks_usec())
	root.size = Vector2i(1280, 720)
	fixture = Definition.load_fixture("t01")
	if OS.get_cmdline_user_args().has("--seed-exchange"):
		preload("res://tests/time_hardening_cases.gd").seed_exchange(self)
		finish()
		return
	# Two processes of native.core cover all cases (ZH-O3): this one and the
	# attempt time cases with "-- --suite=time".
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--suite="):
			check(argument == "--suite=time", "known suite")
			await time_suite()
			finish()
			return
	preload("res://tests/sync_cases.gd").run(self)
	print("PHASE solution_replay")
	preload("res://tests/solution_replay_cases.gd").run(self)
	preload("res://tests/native_png_cases.gd").run(self)
	print("PHASE campaign")
	preload("res://tests/campaign_cases.gd").run(self)
	print("PHASE kat1")
	preload("res://tests/kat1_cases.gd").run(self)
	preload("res://tests/kat2_cases.gd").run(self)
	preload("res://tests/ke_cases.gd").run(self)
	preload("res://tests/ku_b_cases.gd").run(self)
	preload("res://tests/sd2_c_cases.gd").run(self)
	preload("res://tests/pe_a1_cases.gd").run(self)
	preload("res://tests/slot_index_cases.gd").run(self)
	preload("res://tests/hz_cases.gd").run(self)
	preload("res://tests/hz_b_cases.gd").run(self)
	preload("res://tests/hz_c_cases.gd").run(self)
	preload("res://tests/help_cases.gd").run(self)
	test_clue_font_preference()
	test_language_preference()
	print("PHASE test_definition()")
	test_definition()
	print("PHASE test_gesture()")
	test_gesture()
	print("PHASE test_history()")
	test_history()
	print("PHASE test_completion()")
	test_completion()
	print("PHASE test_geometry()")
	test_geometry()
	print("PHASE test_scene()")
	await test_scene()
	print("PHASE test_event_routing()")
	await test_event_routing()
	print("PHASE g1")
	await preload("res://tests/g1_cases.gd").run(self)
	print("PHASE zr")
	await preload("res://tests/zr_cases.gd").run(self)
	print("PHASE lineal")
	await preload("res://tests/shortcut_cases.gd").run(self)
	await preload("res://tests/clue_pick_cases.gd").run(self)
	await preload("res://tests/ruler_cases.gd").run(self)
	print("PHASE p12")
	await preload("res://tests/p12_cases.gd").run(self)
	print("PHASE p13")
	await preload("res://tests/p13_cases.gd").run(self)
	print("PHASE p14")
	await preload("res://tests/p14_cases.gd").run(self)
	print("PHASE multicolor")
	await preload("res://tests/multicolor_cases.gd").run(self)
	print("PHASE h1")
	await preload("res://tests/h1_cases.gd").run(self)
	print("PHASE gp48")
	await preload("res://tests/gp48_cases.gd").run(self)
	print("PHASE hs186")
	await preload("res://tests/hs186_cases.gd").run(self)
	print("PHASE z2")
	await preload("res://tests/z2_cases.gd").run(self)
	print("PHASE zv50")
	await preload("res://tests/zv50_cases.gd").run(self)
	print("PHASE perf_b")
	preload("res://tests/perf_b_cases.gd").run(self)
	finish()

func time_suite() -> void:
	# Before any model fixture can create the ordinary guest directory.
	await preload("res://tests/time_hardening_cases.gd").player_start(self)
	preload("res://tests/attempt_time_cases.gd").run(self)
	preload("res://tests/time_archive_store_cases.gd").run(self)
	preload("res://tests/time_journal_cases.gd").run(self)
	preload("res://tests/timed_help_cases.gd").run(self)
	preload("res://tests/legacy_time_cases.gd").run(self)
	preload("res://tests/guest_time_cases.gd").run(self)
	preload("res://tests/time_saving_cases.gd").run(self)
	preload("res://tests/time_event_cases.gd").run(self)
	preload("res://tests/time_sync_cases.gd").run(self)
	preload("res://tests/time_hardening_cases.gd").run(self)
	preload("res://tests/time_stock_cases.gd").run(self)
	preload("res://tests/time_transition_cases.gd").run(self)
	await preload("res://tests/time_hardening_cases.gd").book(self)
	print("TIME_TESTS_OK")

func finish() -> void:
	print("P1_TEST_RESULT checks=%d failures=%d" % [checked, failures])
	if failures == 0:
		print("P1_TESTS_OK")
	quit(0 if failures == 0 else 23)

func test_clue_font_preference() -> void:
	var Preference = preload("res://model/clue_font_preference.gd")
	var path: String = SaveStore.test_root_override.path_join("clue-font-test.txt")
	var pref = Preference.new(path)
	pref.load_selection()
	check(pref.selection == 0 and pref.contour == 0, "missing clue preference uses Delight Coffee and legacy")
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string("picross-clue-font-v1\nbalsamiq-sans\n")
	file.close()
	pref.load_selection()
	check(pref.selection == 1 and pref.contour == 0, "v1 font selection survives migration")
	pref.contour = 1
	check(pref.save_selection() and pref.selection == 1, "contour switch saves without changing font")
	var previous := FileAccess.get_file_as_string(path)
	pref.selection = 2
	pref.contour = 2
	pref.fail_replace = true
	check(not pref.save_selection() and not pref.message().is_empty(), "failed replacement is visible")
	check(FileAccess.get_file_as_string(path) == previous, "failed replacement keeps the previous bytes")
	pref.fail_replace = false
	check(pref.save_selection(), "clue font can be retried")
	pref.selection = 1
	check(pref.save_selection() and pref.contour == 2, "rapid font switch preserves bold contour")
	pref.contour = 1
	check(pref.save_selection() and pref.selection == 1, "last independent contour choice is accepted")
	var restarted = Preference.new(path)
	restarted.load_selection()
	check(restarted.selection == 1 and restarted.contour == 1, "last choice per setting survives reload")
	for contour_value: String in ["", "unknown\n", "round-"]:
		file = FileAccess.open(path, FileAccess.WRITE)
		file.store_string("picross-clue-font-v2\npatrick-hand\n" + contour_value)
		file.close()
		restarted.load_selection()
		check(restarted.selection == 2 and restarted.contour == 0, "missing or unknown contour preserves the valid font")
	file = FileAccess.open(path, FileAccess.WRITE)
	file.store_string("picross-clue-font-v1\nunknown\n")
	file.close()
	restarted.load_selection()
	check(restarted.selection == 0 and restarted.contour == 0 and restarted.saved == Preference.INVALID, "unknown choice uses Delight Coffee")
	DirAccess.remove_absolute(path)
	restarted.load_selection()
	check(restarted.selection == 1 and restarted.contour == 2, "valid backup recovers both choices after interrupted publication")
	DirAccess.remove_absolute(path + ".bak")

func test_language_preference() -> void:
	const Language = preload("res://model/language_preference.gd")
	var path := SaveStore.test_root_override.path_join("language-preference.txt")
	var initial := Language.new(Language.RELEASED, path)
	# The copied project lists one example language. Real language lists are stock.
	var extra := Language.additional()
	check(initial.available() == Language.RELEASED + extra and extra == ["fr-FR"] and initial.active == "en-GB" and initial.confirmed.is_empty(),
		"British English is implicit")
	check(not FileAccess.file_exists(path) and initial.choose("en-GB") and initial.confirmed == "en-GB",
		"only explicit reselection saves the default")
	check(Language.new(Language.RELEASED, path).confirmed == "en-GB", "explicit English survives restart")
	DirAccess.remove_absolute(path)
	var old := FileAccess.open(path, FileAccess.WRITE)
	old.store_string("picross-language-v1\nen\n")
	old.close()
	var restored := Language.new(Language.RELEASED, path)
	check(restored.confirmed == "en-GB" and FileAccess.get_file_as_string(path) == "picross-language-v1\nen\n", "old English restored without rewriting")
	check(restored.choose("fr-FR") and Language.new(Language.RELEASED, path).active == "fr-FR", "additional locale persists")
	var fixed: Array[String] = ["de", "en-GB", "nl-NL"]
	var other_release := Language.new(fixed, path)
	check(other_release.available() == fixed and other_release.choose("nl-NL")
		and Language.new(fixed, path).active == "nl-NL", "another released locale persists")
	DirAccess.remove_absolute(path)
	DirAccess.remove_absolute(path + ".bak")
	var legacy := Language.new(["de"], path)
	check(legacy.available() == ["de"] and legacy.active == "de" and not legacy.choose("en-GB")
		and not FileAccess.file_exists(path), "German-only release rejects English without writing")
	check(Language.new(["en-GB", "de"], path).active == "en-GB", "release order does not set the default")
	check(Language.new(["en-GB"], path).active == "de", "missing base language fails safely")
	var invalid := Language.new(["de", "de-AT", "EN", "en_US", "en\n", "../en"], path)
	check(invalid.available() == ["de"], "only exact model IDs, no German variants")
	check(legacy.choose("de") and legacy.confirmed == "de", "explicit German persists even as default")
	var previous := FileAccess.get_file_as_bytes(path)
	var pref := Language.new(Language.RELEASED, path)
	var changes: Array[String] = []
	pref.language_changed.connect(func(locale: String) -> void: changes.append(locale))
	check(pref.active == "de" and pref.confirmed == "de", "explicit German wins after English release")
	check(not pref.choose("fr") and changes.is_empty() and pref.pending.is_empty(), "rejected choice has no effect")
	# A directory in the backup position prevents replacement on Windows and POSIX.
	DirAccess.make_dir_absolute(path + ".bak")
	check(pref.choose("en-GB") and pref.active == "en-GB" and pref.pending == "en-GB", "failed write keeps session choice")
	check(pref.confirmed == "de" and not pref.error.is_empty() and changes == ["en-GB"], "only prior choice confirmed")
	check(FileAccess.get_file_as_bytes(path) == previous, "failed replacement preserves last bytes")
	DirAccess.remove_absolute(path + ".bak")
	pref.retry()
	check(pref.error.is_empty() and pref.pending.is_empty() and pref.confirmed == "en-GB", "retry confirms latest choice")
	check(pref.choose("en-GB") and changes == ["en-GB"], "retry and reselection emit no duplicate")
	check(Language.new(Language.RELEASED, path).active == "en-GB" and Language.new(["de"], path).active == "de", "release withdrawal")
	DirAccess.remove_absolute(path)
	check(Language.new(Language.RELEASED, path).confirmed == "de" and not FileAccess.file_exists(path), "rename gap reads backup without repair")
	for bad: String in ["", "picross-language-v2\nde\n", "picross-language-v1\nde", "picross-language-v1\nfr\n",
			"picross-language-v1\nde\nextra\n", "picross-language-v1\nde\n".repeat(4)]:
		var file := FileAccess.open(path, FileAccess.WRITE)
		file.store_string(bad)
		file.close()
		var loaded := Language.new(Language.RELEASED, path)
		check(loaded.active == "en-GB" and loaded.confirmed.is_empty(), "unusable primary uses release default")
		check(FileAccess.get_file_as_bytes(path) == bad.to_ascii_buffer(), "no repairs on load")
	var other := path.get_base_dir().path_join("unrelated.txt")
	var foreign := FileAccess.open(other, FileAccess.WRITE)
	foreign.store_string("unchanged")
	foreign.close()
	check(pref.choose("de") and changes == ["en-GB", "de"] and Language.new(Language.RELEASED, path).confirmed == "de", "return to German")
	check(FileAccess.get_file_as_string(other) == "unchanged", "other data untouched")
	for location: String in [path, path + ".bak", other]:
		DirAccess.remove_absolute(location)

func test_definition() -> void:
	check(Definition.validate(fixture).is_empty(), "T-01 validates")
	check(Definition.catalog_ids().slice(0,6)==["t01","t02","t04","t06","t08","t09"],"fixed synthetic catalog order")
	var largest: Dictionary = Definition.load_fixture("t06")
	check(largest.width==50 and largest.height==50 and Definition.validate(largest).is_empty(),"50x50 boundary remains playable")
	for axis: String in ["width","height"]:
		var oversized: Dictionary = largest.duplicate(true)
		oversized[axis]=51
		check(Definition.validate(oversized)=="Ungültige Dimension.","51 on either axis fails at dimension boundary")
	check(Definition.hints([0, 0, 0]).is_empty(), "empty line")
	check(Definition.hints([1, 1, 1]) == [{"length": 3, "color": 1}], "full line")
	check(Definition.hints([1, 0, 1]) == [{"length": 1, "color": 1}, {"length": 1, "color": 1}], "same colors separated")
	check(Definition.hints([1, 2, 2, 1]) == [{"length": 1, "color": 1}, {"length": 2, "color": 2}, {"length": 1, "color": 1}], "different colors directly adjacent")
	var long_line: Array = []
	for i: int in range(50):
		long_line.append(1 if i % 2 == 0 else 2)
	check(Definition.hints(long_line).size() == 50, "long clues not truncated")
	for key: String in ["schema", "id", "revision", "width", "height", "palette", "solution", "rows", "columns", "reveal"]:
		var bad: Dictionary = fixture.duplicate(true)
		bad.erase(key)
		check(not Definition.validate(bad).is_empty(), "missing " + key)
	for bad_value: Variant in [-1, 2, 0.5, "1", null, true]:
		var bad: Dictionary = fixture.duplicate(true)
		bad.solution[0][0] = bad_value
		check(not Definition.validate(bad).is_empty(), "invalid solution value " + str(bad_value))
	for bad_value: Variant in [0, 51, 101, 20.5, "20"]:
		var bad: Dictionary = fixture.duplicate(true)
		bad.width = bad_value
		check(not Definition.validate(bad).is_empty(), "invalid width " + str(bad_value))
	var broken: Dictionary = fixture.duplicate(true)
	broken.rows[1][0].length += 1
	check(not Definition.validate(broken).is_empty(), "stored clue mismatch")
	broken = fixture.duplicate(true)
	broken.solution[0].pop_back()
	check(not Definition.validate(broken).is_empty(), "ragged matrix")
	broken = fixture.duplicate(true)
	broken.reveal.image = "res://art/missing.svg"
	check(not Definition.validate(broken).is_empty(), "missing reveal resource")
	broken = fixture.duplicate(true)
	broken.palette.append(broken.palette[0].duplicate())
	check(not Definition.validate(broken).is_empty(), "duplicate color IDs")
	# A fully valid tiny colored definition exercises the validator, not T-02 UX.
	var colored: Dictionary = {"schema": 2, "id": "test", "revision": 1, "width": 4, "height": 1,
		"palette": [{"id": 1, "color": "#123456", "symbol": "A"}, {"id": 2, "color": "#abcdef", "symbol": "B"}],
		"solution": [[1, 2, 0, 2]], "rows": [[{"length": 1, "color": 1}, {"length": 1, "color": 2}, {"length": 1, "color": 2}]],
		"columns": [[{"length": 1, "color": 1}], [{"length": 1, "color": 2}], [], [{"length": 1, "color": 2}]],
		"reveal": {"version": 1, "definition_id": "test", "name": "test", "image": "res://art/fixtures/t01.svg"}}
	check(Definition.validate(colored,{"test":"res://art/fixtures/t01.svg"}).is_empty(), "valid color boundary definition")
	colored.rows[0] = [{"length": 1, "color": 1}, {"length": 2, "color": 2}]
	check(not Definition.validate(colored).is_empty(), "same-color separated clues cannot merge")

func test_gesture() -> void:
	var p: Player = Player.new(20, 20)
	var g: Gesture = Gesture.new()
	check(g.begin(p, Vector2i(4, 3), 1), "start column 5")
	g.move(Vector2i(11, 3))
	check(g.changes().size() == 8, "jump has all intermediate cells")
	g.move(Vector2i(8, 7))
	check(g.endpoint == Vector2i(8, 3), "axis remains horizontal")
	check(g.changes().size() == 5, "5 to 12 to 9 elastic preview")
	check(p.cells.count(1) == 0 and p.history.is_empty(), "preview never writes state/history")
	check(g.finish(p) and p.cells.count(1) == 5, "elastic atomic commit")
	check(p.cells[3 * 20 + 9] == -1 and p.history.size() == 1, "no trailing cells")
	g.begin(p, Vector2i(2, 2), 0)
	g.move(Vector2i(5, 5))
	check(g.axis == Gesture.Axis.UNLOCKED and g.changes().size() == 1, "diagonal tie stays start only")
	g.move(Vector2i(4, 7))
	check(g.axis == Gesture.Axis.VERTICAL and g.endpoint == Vector2i(2, 7), "vertical dominant move locks")
	g.move(Vector2i(19, 0))
	check(g.endpoint == Vector2i(2, 0) and g.changes().size() == 3, "cross start stays same axis")
	g.move(Vector2i(20, 0))
	check(g.endpoint == Vector2i(2, 0), "ZR outside projection preserves locked vertical axis")
	g.cancel()
	check(g.changes().is_empty() and p.cells.count(0) == 0, "cancel removes preview")
	check(not g.begin(p, Vector2i(-1, 0), 1), "cannot start outside")
	p.cells[0] = 0
	p.cells[1] = 1
	p.cells[2] = 2
	g.begin(p, Vector2i(0, 0), 1)
	g.move(Vector2i(4, 0))
	g.finish(p)
	check(p.cells.slice(0, 5) == [1, 1, 2, 1, 1], "left set converts X and protects existing fills")
	g.begin(p, Vector2i(1, 0), 0)
	g.move(Vector2i(5, 0))
	g.finish(p)
	check(p.cells.slice(0, 6) == [1, 0, 0, 0, 0, 0], "right set converts fills directly to X")
	g.begin(p, Vector2i(0, 0), -1)
	g.move(Vector2i(5, 0))
	check(g.changes().size() == 6, "eraser targets all existing types")
	g.finish(p)
	check(p.cells.slice(0, 6) == [-1, -1, -1, -1, -1, -1], "eraser resets to unknown")
	p.undo()
	check(p.cells.slice(0, 6) == [1, 0, 0, 0, 0, 0], "eraser undo restores mixed exact values")
	var before: Array[int] = p.cells.duplicate()
	g.begin(p, Vector2i(19, 19), 1)
	g.move(Vector2i(0, 19))
	check(g.changes().size() == 20, "both edges included")
	g.cancel()
	check(p.cells == before, "focus/escape cancellation data invariant")

func test_history() -> void:
	var p: Player = Player.new(20, 20)
	var g: Gesture = Gesture.new()
	check(not p.undo() and not p.undo_used, "empty undo is not used")
	g.begin(p, Vector2i(0, 0), 1)
	g.move(Vector2i(19, 0))
	g.finish(p)
	var filled: Array[int] = p.cells.duplicate()
	check(p.history.size() == 1, "whole stroke one history step")
	check(p.undo() and p.cells.count(-1) == 400 and p.undo_used, "undo entire stroke")
	check(p.redo() and p.cells == filled and p.undo_used, "redo exact state; metadata sticky")
	g.begin(p, Vector2i(0, 1), -1)
	g.move(Vector2i(19, 1))
	check(not g.finish(p) and p.history.size() == 1, "protected no-op no history")
	p.undo()
	g.begin(p, Vector2i(0, 1), -1)
	check(not g.finish(p) and p.history.size() == 1 and p.cursor == 0, "no-op preserves redo branch")
	g.begin(p, Vector2i(2, 1), 0)
	g.finish(p)
	check(p.history.size() == 1 and not p.redo() and p.undo_used, "effective branch drops redo")
	var before: Array[int] = p.cells.duplicate()
	check(not p.commit([{"index": 0, "before": -1, "after": 1}, {"index": 22, "before": -1, "after": 1}]) and p.cells == before, "stale action cannot partly commit")

func test_completion() -> void:
	var s: Session = Session.new(fixture)
	check(not s.is_solution() and s.reveal().is_empty(), "empty state no completion or reveal")
	check(s.album_title() == "Blatt 01 · 20 × 20", "neutral album name")
	for y: int in range(20):
		for x: int in range(20):
			if fixture.solution[y][x] > 0:
				s.player.cells[y * 20 + x] = 1
	check(s.is_solution(), "solution with unknown background completes")
	s.player.cells[0] = 0
	check(s.is_solution(), "marked background also accepted")
	s.player.cells[0] = 1
	check(not s.is_solution(), "extra fill prevents completion")
	check(s.visible_cells()[0] == 1, "wrong extra fill stays in miniature")
	s.player.cells[0] = -1
	var motif: int = 30
	for value: int in [-1, 0, 2]:
		s.player.cells[motif] = value
		check(not s.is_solution(), "missing/empty/wrong color prevents completion: " + str(value))
		check(s.visible_cells()[motif] == value, "wrong miniature value is uncorrected")
	s.player.cells[motif] = -1
	s.gesture.begin(s.player, Vector2i(10, 1), 1)
	check(s.visible_cells()[motif] == 1 and not s.completed and s.reveal().is_empty(), "last-cell preview cannot reveal")
	s.finish()
	check(s.completed and s.album_title() == fixture.reveal.name, "committed last cell reveals name")
	check(s.reveal() == fixture.reveal, "reveal uses completion gated independent resource")
	s.undo()
	check(not s.completed and s.reveal().is_empty(), "undo recomputes completion")
	s.redo()
	check(s.completed, "redo recomputes completion")

func test_geometry() -> void:
	var v: GridView = GridView.new()
	for step: float in [16.0, 22.0, 40.0]:
		v.cell_size = step
		for cell: Vector2i in [Vector2i(0, 0), Vector2i(19, 19), Vector2i(7, 12)]:
			check(v.hit(v.cell_rect(cell).get_center()) == cell, "cell center hit at " + str(step))
		check(v.hit(v.origin - Vector2(0.01, 0)).x == -1, "left edge outside")
		check(v.hit(v.bounds().end).x == -1, "bottom right exclusive")
		check(v.hit(v.origin) == Vector2i.ZERO, "top left inclusive")

func test_scene() -> void:
	var app: Main = preload("res://tests/book_fixture.gd").attach(root)
	app.album.choose_sort("added") # Unknown-date ties: canonical slots for these assertions.
	await process_frame
	await process_frame
	check(app.album.visible and not app.work.visible and app.reveal_view.payload.is_empty(), "scene starts in neutral album")
	var expected_catalog: Array[String] = ["T-01", "T-02", "T-04", "T-06", "T-08", "T-09"]
	check(app.sessions.size() == expected_catalog.size() and app.choices.size() == expected_catalog.size(), "album offers exactly six technical sheets")
	var catalog_heading: Label = app.album.summary
	check(app.language.active == "en-GB" and app.language.confirmed.is_empty() and catalog_heading != null
		and catalog_heading.text == "6 matches · 0 of 6 solved", "album heading reflects the current catalog")
	for i: int in range(mini(app.sessions.size(), expected_catalog.size())):
		var definition: Dictionary = app.sessions[i].definition
		check(str(definition.id) == expected_catalog[i], "album includes correct sheet in position " + str(i))
		check(app.choices[i].caption.text == ("Puzzle %02d" % app.sessions[i].sheet_ordinal()) and app.choices[i].accessibility_name.contains("Puzzle"), "KL-CARD unfinished neutral caption and accessible sheet for " + str(definition.id))
	if app.sessions.size() >= 3:
		check(app.sessions[2].definition.id == "T-04" and app.choices[2].caption.text == "Puzzle 03", "synthetic third sheet has a neutral title")
	app.show_information("settings")
	var choice: OptionButton = app.find_child("clue-font", true, false)
	check(choice != null and choice.item_count == 3 and app.clue_font_preview.samples.size() == 12, "all three fonts and both samples are reachable from catalog settings")
	var contours: OptionButton = app.find_child("clue-contour", true, false)
	check(contours != null and contours.item_count == 3, "all three contours are reachable from catalog settings")
	var preview_before: Array = app.clue_font_preview.samples.duplicate(true)
	contours.select(2)
	contours.item_selected.emit(2)
	check(app.ClueTypography.active_contour == 2 and choice.selected == 0 and
		app.clue_font_preview.samples != preview_before, "contour updates the real preview independently")
	choice.select(2)
	choice.item_selected.emit(2)
	check(contours.selected == 2 and app.ClueTypography.active_contour == 2, "font choice keeps the contour")
	check(app.board.clue_font().get_font_name() == "Patrick Hand", "settings change the board font immediately")
	choice.select(0)
	choice.item_selected.emit(0)
	contours.select(0)
	contours.item_selected.emit(0)
	app.return_to_work()
	app.open_puzzle()
	await process_frame
	var board: Control = app.board
	check(app.work.get_global_rect().end.y <= 697, "1280x720 work area leaves footer visible")
	check(app.board.view.visible_bounds().end.y <= app.board.size.y, "visible grid fits drawing area")
	var start: Vector2 = app.board.view.cell_rect(Vector2i(4, 3)).get_center()
	var far: Vector2 = app.board.view.cell_rect(Vector2i(11, 3)).get_center()
	var back: Vector2 = app.board.view.cell_rect(Vector2i(8, 3)).get_center()
	app.board.pointer_press(start, MOUSE_BUTTON_LEFT)
	app.board.eraser = true
	app.board.active_color = 2
	app.board.pointer_move(far, true)
	app.board.pointer_move(back, true)
	check(app.mini.cells.count(1) == 5 and app.session.player.cells.count(1) == 0, "real scene elastic miniature preview")
	app.board.pointer_move(far, false)
	app.board.pointer_release(Vector2(-10, -10), false)
	check(app.session.player.cells.count(1) == 5 and app.session.player.cells[3*20]==1, "ZR tool/color frozen; outside release extends to left edge")
	app.board.active_color = 1
	app.board.pointer_press(start, MOUSE_BUTTON_RIGHT)
	check(app.session.gesture.target == 0, "right button empty even with eraser")
	var escape: InputEventKey = InputEventKey.new()
	escape.keycode = KEY_ESCAPE
	escape.pressed = true
	board._input(escape)
	check(not app.session.gesture.active, "Escape routed through scene")
	app.board.pointer_press(start, MOUSE_BUTTON_LEFT)
	app.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(not app.session.gesture.active, "actual focus-loss notification cancels")
	app.board.pointer_press(start, MOUSE_BUTTON_LEFT)
	app.show_album()
	check(not app.session.gesture.active and app.session.player.cells.count(1) == 5, "album cancels preview, keeps confirmed state")
	app.open_puzzle()
	app.session.undo()
	app.refresh()
	check(app.mini.cells.count(-1) == 400, "UI undo updates miniature")
	# Complete by normal atomic gestures; no direct completed flag or view bypass.
	for y: int in range(20):
		for x: int in range(20):
			if fixture.solution[y][x] > 0:
				app.session.gesture.begin(app.session.player, Vector2i(x, y), 1)
				app.session.finish()
	app.refresh()
	await process_frame
	await process_frame
	check(app.ending.visible and not app.work.visible and app.completion_title.text == fixture.reveal.name, "real completion scene and name")
	check(app.title.get_theme_font("font") == app.WORK_TITLE_FONT and app.title.text == "Puzzle 01 · 20 × 20", "EA earned page keeps neutral Bakso heading")
	check(app.completion_reset.get_global_rect().end.y <= 697, "1280x720 completion leaves footer visible")
	check(not app.reveal_view.payload.is_empty(), "real completion artwork")
	app.show_album()
	check(app.title.get_theme_font("font") == app.WORK_TITLE_FONT, "KB completed catalog explicitly uses original Bakso")
	var earned_card = app.choices[0]
	check(earned_card.original_title == fixture.reveal.name and earned_card.caption.text.replace("\n", " ") == fixture.reveal.name,
		"completed album entry retains the full motif name across display lines")
	check(app.album_reveals[0].visible and not app.album_previews[0].visible and app.album_reveals[0].payload == fixture.reveal, "completed album has colored earned image")
	if app.sessions.size() >= 3:
		check(app.choices[2].caption.text == "Puzzle 03", "album refresh preserves the neutral session title")
	preload("res://tests/book_fixture.gd").dispose(app,true)
	await process_frame


func mouse_motion(point: Vector2, held: bool, button: MouseButton = MOUSE_BUTTON_LEFT) -> void:
	var event: InputEventMouseMotion = InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	if held:
		event.button_mask = MOUSE_BUTTON_MASK_MIDDLE if button == MOUSE_BUTTON_MIDDLE else (MOUSE_BUTTON_MASK_RIGHT if button == MOUSE_BUTTON_RIGHT else MOUSE_BUTTON_MASK_LEFT)
	else:
		event.button_mask = 0
	root.push_input(event, true)

func mouse_button(point: Vector2, pressed: bool, button: MouseButton = MOUSE_BUTTON_LEFT) -> void:
	var event: InputEventMouseButton = InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = button
	event.pressed = pressed
	if pressed:
		event.button_mask = MOUSE_BUTTON_MASK_MIDDLE if button == MOUSE_BUTTON_MIDDLE else (MOUSE_BUTTON_MASK_RIGHT if button == MOUSE_BUTTON_RIGHT else MOUSE_BUTTON_MASK_LEFT)
	else:
		event.button_mask = 0
	root.push_input(event, true)

func test_event_routing() -> void:
	SaveStore.test_root_override += "-event-routes"
	var app: Main = preload("res://tests/book_fixture.gd").attach(root)
	app.open_puzzle()
	await process_frame
	await process_frame
	var start: Vector2 = app.board.get_global_transform() * app.board.view.cell_rect(Vector2i(4, 3)).get_center()
	var far: Vector2 = app.board.get_global_transform() * app.board.view.cell_rect(Vector2i(11, 3)).get_center()
	var back: Vector2 = app.board.get_global_transform() * app.board.view.cell_rect(Vector2i(8, 3)).get_center()
	mouse_motion(start, false)
	mouse_button(start, true)
	check(app.session.gesture.active, "viewport dispatch starts gesture via GUI hit test")
	mouse_motion(far, true)
	mouse_motion(back, true)
	check(app.session.gesture.changes().size() == 5, "viewport dispatch elastic motion")
	mouse_button(back, false)
	check(app.session.player.cells.count(1) == 5 and not app.session.gesture.active, "viewport dispatch releases atomically")
	# A wrong-button release must not complete an existing left gesture.
	mouse_motion(start, false)
	mouse_button(start, true)
	mouse_button(start, false, MOUSE_BUTTON_RIGHT)
	check(app.session.gesture.active, "unrelated mouse-button release ignored")
	var key: InputEventKey = InputEventKey.new()
	key.keycode = KEY_ESCAPE
	key.pressed = true
	root.push_input(key, true)
	check(not app.session.gesture.active and app.session.player.history.size() == 1, "viewport Escape cancels without history")
	# A toolbar button click changes history only through the button, never grid hit tests.
	var undo_point: Vector2 = app.undo_button.get_global_rect().get_center()
	mouse_motion(undo_point, false)
	mouse_button(undo_point, true)
	mouse_button(undo_point, false)
	check(app.session.player.cells.count(-1) == 400 and not app.session.gesture.active, "real undo button dispatch without painting beneath UI")
	preload("res://tests/book_fixture.gd").dispose(app,true)
	await process_frame
