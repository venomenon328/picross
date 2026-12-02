extends RefCounted

const Typography = preload("res://ui/clue_typography.gd")
const Board = preload("res://ui/full_view_board.gd")
const Session = preload("res://model/session.gd")
const Definition = preload("res://model/definition.gd")
const MATTE := Color("d62294")
const ALTERNATE := Color("105f8e")
const TOKENS: Array[String] = ["8", "68", "9", "40", "8", "8", "40"]
const COLORS: Array[Color] = [
	Color("fff285"), Color.WHITE, Color("19294e"), Color("17191b"),
	Color("737373"), Color("747474"), Color("fff285"),
]
const GRADES: Array[int] = [9, 20]
const LAYERS: Array[String] = ["fill", "underlay", "alternate", "protect-open", "protect-filled", "open", "filled"]
const DRAW_SIZE := Vector2i(900, 480)
const CELL := Vector2i(96, 32)
const REVIEW_FILE: String = "hz-kontur-b-comparison.png"
const REVIEW_SIZE := Vector2i(2560, 1440)
const STARTS: Array[int] = [1, 13, 22, 26]
const LENGTHS: Array[int] = [12, 8, 4, 2]
const ZOOMS: Array[int] = [20, 28]
const TILE := Vector2i(264, 144)
const CROP := Vector2i(62, 64)

class Layers extends Node2D:
	var layer: String

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, DRAW_SIZE), ALTERNATE if layer == "alternate" else MATTE)
		for font: int in range(3):
			Typography.active_face = font
			var face: Font = Typography.selected()
			for contour: int in range(3):
				Typography.active_contour = contour
				for size_index: int in range(GRADES.size()):
					var grade: int = GRADES[size_index]
					for sample: int in range(TOKENS.size()):
						var origin: Vector2 = layer_origin(font, contour, size_index, sample)
						var token: String = TOKENS[sample]
						var color: Color = COLORS[sample]
						match layer:
							"fill":
								Typography.paint_number(self, origin, token, grade, color, 0, false, face)
							"underlay", "alternate":
								if contour == 0:
									Typography.paint_underlay(self, face, origin, token, grade)
								else:
									Typography.paint_round_underlay(self, face, origin, token, grade)
							"protect-open", "protect-filled":
								var faded: bool = layer == "protect-filled"
								Typography.paint_protection(self, face, origin, token, grade,
									Color(color, Typography.FILLED_ALPHA if faded else 1.0), faded)
							_:
								Typography.paint_number(self, origin, token, grade, color,
									int(layer == "filled"), true, face)
		Typography.active_face = 0
		Typography.active_contour = 0

	static func layer_origin(font: int, contour: int, size_index: int, sample: int) -> Vector2:
		# Two horizontal raster phases exercise fractional placement of the native outline.
		return Vector2((font * 3 + contour) * CELL.x + 22.25 + 0.5 * (sample % 2),
			(size_index * TOKENS.size() + sample) * CELL.y + 23.5)

class Background extends Node2D:
	const PAPER = preload("res://art/book/bp2-a-inventarband.png")
	const GRAPHITE = preload("res://art/drawing/margins/nature_right.png")

	var graph: Rect2

	func _draw() -> void:
		draw_texture_rect_region(PAPER, Rect2(Vector2.ZERO, REVIEW_SIZE), Rect2(700, 400, 128, 128))
		draw_texture_rect(GRAPHITE, graph, false)

static func frame(tree: SceneTree, canvas: SubViewport) -> Image:
	await tree.process_frame
	await RenderingServer.frame_post_draw
	return canvas.get_texture().get_image()

static func run(tree: SceneTree, canvas: SubViewport, output: String) -> bool:
	var layers := Layers.new()
	canvas.add_child(layers)
	var success: bool = true
	for layer: String in LAYERS:
		layers.layer = layer
		layers.queue_redraw()
		var image: Image = await frame(tree, canvas)
		success = image.get_size() == DRAW_SIZE and image.save_png(output.path_join("hkb-" + layer + ".png")) == OK and success
	layers.free()
	if REVIEW_FILE in OS.get_environment("P1_HS_REVIEW_ORIGINALS"):
		success = await comparison(tree, canvas, output) and success
	return success

static func fixture() -> Session:
	const WIDTH: int = 29
	var solution: Array = []
	var lines: Array = []
	var palette: Array = []
	var proof: Array[int] = []
	proof.resize(WIDTH * WIDTH)
	proof.fill(-1)
	for y: int in range(WIDTH):
		var row: Array = []
		row.resize(WIDTH)
		row.fill(0)
		for block: int in range(STARTS.size()):
			var start: int = STARTS[block]
			var end: int = start + LENGTHS[block]
			if y >= start and y < end:
				for x: int in range(start, end):
					row[x] = block + 1
					if x == start + 1 or y == start + 1:
						proof[y * WIDTH + x] = block + 1
		solution.append(row)
		lines.append(Definition.hints(row))
	for rgb: Color in [COLORS[1], COLORS[0], COLORS[2], COLORS[3]]:
		palette.append({"id": palette.size() + 1, "color": rgb.to_html(false)})
	var session := Session.new({"id": "hkb-comparison", "revision": 1, "width": WIDTH, "height": WIDTH,
		"rows": lines, "columns": lines, "solution": solution, "palette": palette})
	session.player.cells = proof
	return session

static func comparison(tree: SceneTree, canvas: SubViewport, output: String) -> bool:
	canvas.size = REVIEW_SIZE
	var background := Background.new()
	canvas.add_child(background)
	var board := Board.new()
	board.position = Vector2(110, 75)
	board.size = Vector2(1660, 1210)
	board.book_layout = true
	board.session = fixture()
	board.ui_scale = 1.0
	canvas.add_child(board)
	var result := Image.create_empty(TILE.x * 3, TILE.y * 6, false, Image.FORMAT_RGBA8)
	result.fill(Color("e6dac5"))
	var records: Array[Dictionary] = []
	var success: bool = true
	for size_index: int in range(ZOOMS.size()):
		var zoom: int = ZOOMS[size_index]
		for font: int in range(3):
			for contour: int in range(3):
				Typography.active_face = font
				Typography.active_contour = contour
				board.requested_cell = zoom
				board.refresh_clue_appearance()
				var grid: Vector2 = board.position + board.view.viewport.position
				background.graph = Rect2(grid - Vector2(205, 190), Vector2(490, 405))
				background.queue_redraw()
				var image: Image = await frame(tree, canvas)
				image.convert(Image.FORMAT_RGBA8)
				success = success and image.get_size() == REVIEW_SIZE and board.layout_valid and is_equal_approx(board.view.cell_size, zoom)
				var tile_offset: Vector2i = Vector2i(contour, size_index * 3 + font) * TILE
				var grade: int = board.clue_font_size()
				var steps: Vector2i = Typography.round_outline_steps(grade)
				var radii: Array[float] = [float(steps.x) / Typography.OUTLINE_STEPS_PER_PIXEL,
					float(steps.y) / Typography.OUTLINE_STEPS_PER_PIXEL]
				if contour == 0:
					radii = [Typography.UNDERLAY_RADIUS * Typography.protection_scale(grade),
						Typography.CONTOUR_RADIUS * Typography.protection_scale(grade)]
				var crops: Array = []
				for index: int in range(STARTS.size()):
					var first: int = STARTS[index]
					var at: int = roundi(first * board.view.cell_size)
					# Each original crop has two neighbouring lines of the same colour:
					# OPEN first and FILLED second. The grid edge makes both axes evident.
					success = success and [board.clue_status("row", first, 0), board.clue_status("row", first + 1, 0),
						board.clue_status("column", first, 0), board.clue_status("column", first + 1, 0)] == [0, 1, 0, 1]
					var row_crop := Rect2i(Vector2i(grid) + Vector2i(-CROP.x + 14, at), Vector2i(CROP.x, 2 * zoom))
					var col_crop := Rect2i(Vector2i(grid) + Vector2i(at, -CROP.y + 14), Vector2i(2 * zoom, CROP.y))
					var destination: Vector2i = tile_offset + Vector2i(4 + index * 64, 4)
					result.blit_rect(image, row_crop, destination)
					result.blit_rect(image, col_crop, destination + Vector2i(0, CROP.y + 5))
					crops.append([row_crop.position.x,row_crop.position.y,row_crop.size.x,row_crop.size.y,
						col_crop.position.x,col_crop.position.y,col_crop.size.x,col_crop.size.y])
				records.append({"font": Typography.LABELS[font], "contour": Typography.CONTOUR_LABELS[contour],
					"grade": grade, "ui": board.ui_scale, "zoom": zoom, "cell": board.view.cell_size,
					"client": [canvas.size.x, canvas.size.y], "light_dark_px": radii, "crops": crops})
	Typography.active_face = 0
	Typography.active_contour = 0
	background.free()
	board.free()
	var path: String = output.path_join(REVIEW_FILE)
	success = result.save_png(path) == OK and success
	print("HKB_R01_NATIVE ", JSON.stringify(records))
	return success
