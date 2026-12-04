extends SceneTree
## REFACTOR-0 RF0-D (#1018): timing baseline of the regular book scene.
## Run through tools/refactor_bench.py. That driver isolates user data
## (APPDATA/XDG) and repeats the runs. Measures time only; no assertions.
const SaveStore = preload("res://model/save_store.gd")
const Fixture = preload("res://tests/book_fixture.gd")
const Registry = preload("res://model/content_registry.gd")
const Definition = preload("res://model/definition.gd")
const HOVER_FRAMES: int = 240
const IDLE_FRAMES: int = 120

var output: String = ""
var result: Dictionary = {}

func _initialize() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var at: int = args.find("--bench-out")
	if at >= 0 and at + 1 < args.size(): output = args[at + 1]
	SaveStore.test_root_override = OS.get_environment("REFACTOR_BENCH_SAVES")
	call_deferred("run")

func now() -> int:
	return Time.get_ticks_usec()

func ms(start: int) -> float:
	return (now() - start) / 1000.0

func drawn() -> void:
	await process_frame
	# The headless dummy renderer never emits frame_post_draw.
	if DisplayServer.get_name() == "headless":
		await process_frame
	else:
		await RenderingServer.frame_post_draw

func frame_stats(samples: Array[int]) -> Dictionary:
	samples.sort()
	var total: int = 0
	for s: int in samples: total += s
	return {"n": samples.size(), "mean_ms": total / 1000.0 / samples.size(),
		"p50_ms": samples[samples.size() / 2] / 1000.0,
		"p95_ms": samples[int(samples.size() * 0.95)] / 1000.0,
		"max_ms": samples[-1] / 1000.0}

func timed_frames(count: int, step: Callable) -> Dictionary:
	# Wall time per frame; headless it only shows the fixed tick, so the
	# engine's own process time (CPU work per frame) is reported as well.
	var samples: Array[int] = []
	var process: Array[int] = []
	for i: int in range(count):
		var t: int = now()
		step.call(i)
		await drawn()
		samples.append(now() - t)
		process.append(int(Performance.get_monitor(Performance.TIME_PROCESS) * 1000000.0))
	var stats: Dictionary = frame_stats(samples)
	var cpu: Dictionary = frame_stats(process)
	stats["process_p50_ms"] = cpu.p50_ms
	stats["process_p95_ms"] = cpu.p95_ms
	return stats

func run() -> void:
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	result["engine_to_script_ms"] = Time.get_ticks_msec()
	result["display"] = DisplayServer.get_name()
	result["renderer"] = RenderingServer.get_video_adapter_name()

	var t: int = now()
	var ids: Array[String] = Definition.catalog_ids()
	for id: String in ids: Definition.load_fixture(id)
	result["catalog_definitions_ms"] = ms(t)
	result["catalog_size"] = ids.size()

	t = now()
	var app = Fixture.attach(root)
	result["scene_ready_ms"] = ms(t)
	await drawn()
	result["first_frame_ms"] = ms(t)
	result["startup_total_ms"] = Time.get_ticks_msec()
	result["album_idle"] = await timed_frames(IDLE_FRAMES, func(_i: int) -> void: pass)

	var largest: int = 0
	for i: int in range(app.sessions.size()):
		var d: Dictionary = app.sessions[i].definition
		var best: Dictionary = app.sessions[largest].definition
		if int(d.width) * int(d.height) > int(best.width) * int(best.height): largest = i
	var chosen: Dictionary = app.sessions[largest].definition
	result["largest_puzzle"] = "%s %dx%d" % [chosen.id, int(chosen.width), int(chosen.height)]

	t = now()
	app.select_puzzle(largest)
	await drawn()
	result["open_largest_ms"] = ms(t)
	await drawn()

	var box: Rect2 = app.board.get_global_rect()
	var w: int = int(chosen.width)
	var h: int = int(chosen.height)
	result["board_hover"] = await timed_frames(HOVER_FRAMES, func(i: int) -> void:
		var cell: Vector2 = Vector2((i * 7) % w + 0.5, (i * 3) % h + 0.5) / Vector2(w, h)
		var motion := InputEventMouseMotion.new()
		motion.position = box.position + box.size * Vector2(0.15, 0.15) + box.size * 0.7 * cell
		motion.global_position = motion.position
		Input.parse_input_event(motion))
	result["board_idle"] = await timed_frames(IDLE_FRAMES, func(_i: int) -> void: pass)

	t = now()
	app.show_album()
	await drawn()
	result["return_album_ms"] = ms(t)

	result["memory_static_mib"] = Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0
	result["objects"] = Performance.get_monitor(Performance.OBJECT_COUNT)
	result["nodes"] = Performance.get_monitor(Performance.OBJECT_NODE_COUNT)
	result["video_mem_mib"] = Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0
	var text: String = JSON.stringify(result)
	if output.is_empty():
		print("REFACTOR_BENCH ", text)
	else:
		var file: FileAccess = FileAccess.open(output, FileAccess.WRITE)
		file.store_string(text + "\n")
		file.close()
	quit(0)
