extends SceneTree
const Session = preload("res://model/session.gd")
const Help = preload("res://ui/help_example.gd")
const COLORS: Array[Color] = [
	Color.WHITE, Color("737373"), Color("fff285"), Color("747474"),
	Color("b26249"), Color("19294e"), Color("619b72"), Color("17191b"),
]
const TOKENS: Array[String] = ["1", "8", "11", "17", "23", "40", "50", "8", "…", "–"]
const LAYERS: Array[String] = [
	"background", "underlay", "underlay-alternate", "protection-open", "protection-filled", "fill",
	"open", "filled", "closed-number", "closed", "cross",
]
var records: Array = []
var failures: int = 0

class Swatch extends "res://ui/full_view_board.gd":
	var layer: String = "open"
	var samples: Array[Dictionary] = []
	var palettes: Array = []
	var mono
	var help: Help

	func _layout() -> void: pass

	func set_palettes() -> void:
		palettes.clear()
		for rotation: int in range(COLORS.size()):
			var palette: Array = []
			for slot: int in range(COLORS.size()):
				palette.append({"id":slot+1, "color":COLORS[posmod(slot-rotation,COLORS.size())].to_html(false)})
			palettes.append(make_session(palette))
		session = palettes[0]
		mono = make_session([{"id":1, "color":"#293e3d"}])

	func make_session(palette: Array):
		return Session.new({"id":"hk-a-swatch","width":1,"height":1,"rows":[[]],"columns":[[]],"solution":[[0]],"palette":palette})

	func prepare(cell: float, ui: float) -> void:
		ui_scale = ui
		view.cell_size = cell
		session = palettes[0]
		type_tokens = {"row":{}, "column":{}}
		for text: String in TOKENS:
			type_tokens.row[text] = true
			type_tokens.column[text] = true
		configure_typography(cell)
		samples.clear()
		for i: int in range(TOKENS.size()):
			var color_id: int = i + 1 if i < COLORS.size() else 0
			add_sample("row", TOKENS[i], color_id, Vector2(40+i*slot_pitch.x,76))
			add_sample("column", TOKENS[i], color_id, Vector2(626,34+i*slot_pitch.y))
		for rotation: int in range(COLORS.size()):
			add_sample("row", "8", rotation+1, Vector2(500+rotation*slot_pitch.x,328), rotation, "permutation")
		add_sample("row", "8", 4, Vector2(190,255), 3, "mixed")
		add_sample("column", "8", 8, Vector2(410,278), 7, "mixed")
		add_sample("row", "8", 0, Vector2(40,185), -1)
		add_sample("column", "–", 0, Vector2(40,185+slot_pitch.y), -1)

	func add_sample(axis: String, text: String, color_id: int, center: Vector2, rotation: int = 0, group: String = "dense") -> void:
		session = mono if rotation == -1 else palettes[rotation]
		var face: Font = clue_text_font(clue_font(), text)
		var fs: int = clue_font_size()
		var width: float = face.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x
		var baseline: Vector2 = center + Vector2(-width/2, clue_baseline_offset(fs))
		var box: Rect2 = glyph_box(text, baseline, fs)
		var color: Color = clue_color({"color":color_id}) if text.is_valid_int() else ACCENT
		samples.append({"axis":axis,"text":text,"color_id":color_id,"rotation":rotation,
			"group":group,"identity":clue_identity(axis,color_id,samples.size()),"baseline":baseline,"box":box,"color":color})
		session = palettes[0]

	func draw_clue_cross(font: Font, baseline: Vector2, text: String, fs: int, color: Color, colored: bool, identity: String) -> void:
		if layer != "closed-number": super.draw_clue_cross(font, baseline, text, fs, color, colored, identity)

	func _draw() -> void:
		if layer in ["background", "open", "filled", "closed-number", "closed", "help"]:
			draw_rect(Rect2(Vector2.ZERO,size), Color("faf7ee"))
			draw_rect(Rect2(450,0,size.x-450,size.y), Color("182027"))
			# A hard local transition, crossing the two lower samples.
			draw_colored_polygon(PackedVector2Array([Vector2(0,236),Vector2(450,283),Vector2(450,310),Vector2(0,310)]), Color("182027"))
		else:
			draw_rect(Rect2(Vector2.ZERO,size), Color("105f8e") if layer == "underlay-alternate" else Color("d62294"))
		if layer == "background": return
		if layer == "help":
			var center: Vector2 = Vector2(130,120)
			var fs: int = help.font_size
			var face: Font = Typography.text_font("8")
			var origin: Vector2 = center+Vector2(-face.get_string_size("8",HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x/2,Typography.baseline(fs))
			draw_clue_number(face, origin, "8", fs, Color.WHITE, 0, "")
			return
		for sample: Dictionary in samples:
			var text: String = sample.text
			var origin: Vector2 = sample.baseline
			var color: Color = sample.color
			var face: Font = clue_text_font(clue_font(), text)
			var fs: int = clue_font_size()
			session = mono if sample.rotation == -1 else palettes[sample.rotation]
			var colored: bool = uses_colored_clues()
			match layer:
				"underlay", "underlay-alternate", "protection-open", "protection-filled":
					if colored and text.is_valid_int():
						if layer in ["protection-open", "protection-filled"]:
							var faded: bool = layer == "protection-filled"
							Typography.paint_protection(self, face, origin, text, fs,
								Color(color, Typography.FILLED_ALPHA if faded else 1.0), faded)
						else:
							Typography.paint_underlay(self, face, origin, text, fs)
							if fs > Typography.MAX_REINFORCED_GRADE and fs <= Typography.SMALL_COUNTER_GRADE:
								Typography.paint_counters(self, face, origin, text, fs)
				"fill":
					Typography.paint_number(self, origin, text, fs, color, 0, false, face)
				"cross":
					if text.is_valid_int():
						draw_clue_cross(face, origin, text, fs, color, colored, sample.identity)
				_:
					var status: int = 0 if layer == "open" else (1 if layer == "filled" else 2)
					draw_clue_number(clue_font(), origin, text, fs, color, status, sample.identity)
		session = palettes[0]

func _initialize() -> void: call_deferred("run")

func capture(board: Swatch, canvas: SubViewport, layer: String) -> Image:
	board.layer = layer
	board.help.visible = layer == "help"
	board.queue_redraw()
	await process_frame
	await RenderingServer.frame_post_draw
	return canvas.get_texture().get_image()

func write_image(output: String, name: String, image: Image) -> Dictionary:
	var path: String = output.path_join(name)
	if image.save_png(path) != OK or image.get_size() != Vector2i(900,480): failures += 1
	return {"file":name,"sha256":FileAccess.get_sha256(path),"image_size":[image.get_width(),image.get_height()]}

func run() -> void:
	var output: String = OS.get_environment("HS186_OUTPUT")
	if output.is_empty() or DisplayServer.get_name() == "headless": quit(2); return
	RenderingServer.set_default_clear_color(Color.TRANSPARENT)
	var canvas: SubViewport = SubViewport.new()
	canvas.size = Vector2i(900,480)
	canvas.transparent_bg = true
	canvas.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(canvas)
	root.size = canvas.size
	var board: Swatch = Swatch.new()
	board.size = Vector2(canvas.size)
	board.set_palettes()
	canvas.add_child(board)
	board.help = Help.new()
	# The real passive teaching control and the board draw the same white 8.
	var colors: Array[Color] = [COLORS[2], COLORS[3], COLORS[4], COLORS[5], COLORS[6], COLORS[7], COLORS[0], COLORS[1]]
	board.help.configure("hk-a", {"colors":colors, "tokens":[{"length":8,"color":7}], "states":[0]})
	board.help.position = Vector2(230,120)-board.help.custom_minimum_size/2
	board.add_child(board.help)
	board.help.hide()
	# The 1280x720/UI125 VS2 matrix reaches grades 1 (V) and 2 (G).
	# Use the same grades in the swatch with its wider set of two-digit clues.
	for sample_size: Dictionary in [
		{"name":"minimum","ui":1.25,"cell":9.04},
		{"name":"narrow","ui":1.25,"cell":10.20},
		{"name":"small","ui":1.25,"cell":16.0},
		{"name":"usual","ui":1.0,"cell":24.0},
	]:
		var ui: float = sample_size.ui
		var cell: float = sample_size.cell
		board.prepare(cell,ui)
		var files: Dictionary = {}
		var closed: Image
		for layer: String in LAYERS:
			var image: Image = await capture(board,canvas,layer)
			files[layer] = write_image(output,"hk-%s-%s.png" % [sample_size.name,layer],image)
			if layer == "closed": closed = image
		var redraw: Image = await capture(board,canvas,"closed")
		board.prepare(20,ui)
		await capture(board,canvas,"closed")
		board.prepare(cell,ui)
		var zoom_back: Image = await capture(board,canvas,"closed")
		board.set_palettes()
		var restored: Image = await capture(board,canvas,"closed")
		var stable: bool = closed.get_data() == redraw.get_data() and closed.get_data() == zoom_back.get_data() and closed.get_data() == restored.get_data()
		if not stable: failures += 1
		var samples: Array = []
		for sample: Dictionary in board.samples:
			var box: Rect2 = sample.box
			var points: Array = []
			for stroke: PackedVector2Array in board.Typography.cross_strokes(sample.text,board.clue_font_size(),sample.identity,null,ui,sample.rotation != -1):
				var vertices: Array = []
				for p: Vector2 in stroke: vertices.append([p.x,p.y])
				points.append(vertices)
			samples.append({"axis":sample.axis,"text":sample.text,"color_id":sample.color_id,
				"group":sample.group,"baseline":[sample.baseline.x,sample.baseline.y],
				"rotation":sample.rotation,"box":[box.position.x,box.position.y,box.size.x,box.size.y],
				"strokes":points,"rgb":sample.color.to_html(false)})
		records.append({"kind":"fixed-swatch","name":sample_size.name,
			"client":[DisplayServer.window_get_size().x,DisplayServer.window_get_size().y],
			"root_viewport":[root.size.x,root.size.y],"render_size":[canvas.size.x,canvas.size.y],
			"board_size":[board.size.x,board.size.y],"ui":ui,"cell":cell,"fs":board.clue_font_size(),
			"pitch":[board.slot_pitch.x,board.slot_pitch.y],"stable":stable,"files":files,"samples":samples})
	var help_image: Image = await capture(board,canvas,"help")
	var help_file: Dictionary = write_image(output,"hk-help.png",help_image)
	var hash: HashingContext = HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(board.clue_font().data)
	board.free()
	if not await preload("res://tests/hkb_capture.gd").run(self, canvas, output): failures += 1
	var report: Dictionary = {"failures":failures,"display":DisplayServer.get_name(),"renderer":RenderingServer.get_video_adapter_name(),
		"records":records,"help":help_file,"font_sha256":hash.finish().hex_encode()}
	FileAccess.open(output.path_join("hs-native.json"),FileAccess.WRITE).store_string(JSON.stringify(report)+"\n")
	print("HS186_NATIVE_", "OK" if failures == 0 else "FAILED", " records=",records.size())
	quit(0 if failures == 0 else 1)
