extends RefCounted
## Fixed synthetic geometry and imported-resource regressions; no live corpus.
const Paper = preload("res://ui/book_style.gd")
const Controls = preload("res://ui/book_controls.gd")

static func run(runner: Object) -> void:
	for size: Vector2 in [Vector2(44,44),Vector2(160,44),Vector2(330,310),Vector2(700,32)]:
		for u: float in [1.0,1.25]:
			var rect := Rect2(Vector2.ZERO,size*u)
			var style = Paper.make("card/pz-test-stable",u)
			var initial: Array = style.contours(rect)
			style.selected = true
			style.paper = Color.RED
			runner.check(style.contours(rect) == initial,"HZ-B selection/colour never reseed contour")
			style.ui_scale = 1.25 if u == 1.0 else 1.0
			style.contours(rect)
			style.ui_scale = u
			runner.check(style.contours(rect) == initial,"HZ-B scale roundtrip is byte-stable")
			var rebuilt = Paper.make("card/pz-test-stable",u)
			runner.check(rebuilt.contours(rect) == initial,"HZ-B fresh resource/rebuild retains ID contour")
			runner.check(Paper.make("card/pz-test-other",u).contours(rect) != initial,"HZ-B different stable IDs vary")
			for line: PackedVector2Array in initial:
				for point: Vector2 in line:
					runner.check(rect.grow(-2*u).has_point(point),"HZ-B stroke plus AA envelope within hit rectangle")
			var polygon := PackedVector2Array()
			for line: PackedVector2Array in style.contours(rect,false): polygon.append_array(line.slice(0,24))
			runner.check(not Geometry2D.triangulate_polygon(polygon).is_empty(),"HZ-B fill has no self-intersecting pen overruns")
			runner.check(style.test_mask(Vector2(0.1,0.1),rect) and not style.test_mask(Vector2(-0.1,0),rect),"HZ-B rectangular boundary unchanged")
	var icons: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://art/book/icons.json"))
	runner.check(icons.size() == 42 and icons.has_all(["flag-de","flag-gb","flag-us","flag-es","flag-se","flag-ph","flag-dk","flag-it","flag-br","flag-ua","flag-pt","flag-fr"]) and icons.has_all(["quit","help-check","help-reveal"]),"HZ-B/SBR complete active icon family")
	for id: String in icons:
		var texture: Texture2D = load("res://art/book/"+id+".svg")
		runner.check(texture != null and texture.get_size() == {"flag-de":Vector2(108,66),"flag-gb":Vector2(108,56),"flag-us":Vector2(108,58),"flag-es":Vector2(108,74),"flag-se":Vector2(108,68),"flag-ph":Vector2(108,56),"flag-dk":Vector2(108,82),"flag-it":Vector2(108,74),"flag-br":Vector2(108,78),"flag-ua":Vector2(108,74),"flag-pt":Vector2(108,74),"flag-fr":Vector2(108,74)}.get(id,Vector2(26,26)),"HZ-B imported texture "+id)
		var image: Image = texture.get_image()
		if id == "flag-gb" and image.get_size() == Vector2i(108,56): check_union_flag(runner, image)
		if id == "flag-se" and image.get_size() == Vector2i(108,68): check_sweden_flag(runner, image)
		if id == "flag-ph" and image.get_size() == Vector2i(108,56): check_philippines_flag(runner, image)
		if id == "flag-dk" and image.get_size() == Vector2i(108,82): check_denmark_flag(runner, image)
		if id == "flag-ua" and image.get_size() == Vector2i(108,74): check_ukraine_flag(runner, image)
		if id == "flag-pt" and image.get_size() == Vector2i(108,74): check_portugal_flag(runner, image)
		if id == "flag-fr" and image.get_size() == Vector2i(108,74): check_france_flag(runner, image)
		runner.check(image.is_invisible() == (id == "check-empty"),"HZ-B only native unselected placeholder has no ink "+id)
	runner.check(load("res://art/book/reset.svg").get_image().get_data() != load("res://art/book/undo.svg").get_image().get_data(),"HZ-B reset visually differs from undo")
	runner.check(Controls.icon("checkbox-checked",1.0).get_image().get_data() != Controls.icon("checkbox-empty",1.0).get_image().get_data(),"HZ-B checkbox state has shape difference")
	for u: float in [1.0,1.25]:
		var popup: Theme = Controls.popup_theme("test",u,preload("res://ui/ui_text.gd").font())
		for arrow: String in ["increment","decrement"]:
			var normal: PackedByteArray = popup.get_icon(arrow,"VScrollBar").get_image().get_data()
			var hover: PackedByteArray = popup.get_icon(arrow+"_highlight","VScrollBar").get_image().get_data()
			var pressed: PackedByteArray = popup.get_icon(arrow+"_pressed","VScrollBar").get_image().get_data()
			runner.check(normal != hover and hover != pressed and normal != pressed,"HZ-B scrollbar arrow states retain distinct actual pixels")

static func check_union_flag(runner: Object, image: Image) -> void:
	# Slice each arm clear of the frame and central cross. With the hoist
	# on the left, the broader white band is above red only on that side.
	for x: int in [18, 90]:
		for top: int in [3, 38]:
			var above := 0
			var below := 0
			var red := 0
			for y: int in range(top, top + 15):
				var pixel := image.get_pixel(x, y)
				if pixel.r > 0.6 and pixel.g < 0.5:
					red += 1
				elif pixel.g > 0.75:
					if red == 0: above += 1
					else: below += 1
			var correct := above > below if x == 18 else below > above
			runner.check(red > 0 and mini(above, below) > 0 and correct,
				"HZ-B Union Flag white margins at x=%d y=%d (above=%d below=%d)" % [x, top, above, below])

static func check_sweden_flag(runner: Object, image: Image) -> void:
	# Verify both arms and blue quadrants clear of the irregular pen contour.
	for point: Vector2i in [Vector2i(41,12), Vector2i(41,55), Vector2i(14,34), Vector2i(92,34)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.8 and pixel.g > 0.6 and pixel.b < 0.4, "HZ-B Swedish yellow Nordic cross "+str(point))
	for point: Vector2i in [Vector2i(14,12), Vector2i(14,55), Vector2i(92,12), Vector2i(92,55)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.b > 0.5 and pixel.b > pixel.r and pixel.r < 0.4, "HZ-B Swedish blue field "+str(point))

static func check_philippines_flag(runner: Object, image: Image) -> void:
	# Peace-time orientation, the white triangle, sun and three stars.
	var top := image.get_pixel(80, 12)
	var bottom := image.get_pixel(80, 44)
	var hoist := image.get_pixel(6, 20)
	runner.check(top.b > 0.5 and top.b > top.r and top.r < 0.4, "HZ-B Philippine blue upper field")
	runner.check(bottom.r > 0.6 and bottom.g < 0.4 and bottom.b < 0.5, "HZ-B Philippine red lower field")
	runner.check(hoist.r > 0.8 and hoist.g > 0.8 and hoist.b > 0.7, "HZ-B Philippine white hoist triangle")
	for point: Vector2i in [Vector2i(17,28), Vector2i(9,11), Vector2i(9,45), Vector2i(37,28)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.8 and pixel.g > 0.6 and pixel.b < 0.4, "HZ-B Philippine yellow sun/star "+str(point))
	for point: Vector2i in [Vector2i(24,28), Vector2i(22,33), Vector2i(17,35), Vector2i(11,33),
		Vector2i(9,28), Vector2i(11,22), Vector2i(17,20), Vector2i(22,22)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.8 and pixel.g > 0.6 and pixel.b < 0.4, "HZ-B Philippine eight sun rays "+str(point))

static func check_denmark_flag(runner: Object, image: Image) -> void:
	# Off-centre white Nordic cross on red, clear of the irregular pen contour.
	for point: Vector2i in [Vector2i(41,15), Vector2i(41,66), Vector2i(15,42), Vector2i(85,42)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.9 and pixel.g > 0.9 and pixel.b > 0.85, "HZ-B Danish white Nordic cross "+str(point))
	for point: Vector2i in [Vector2i(15,15), Vector2i(15,66), Vector2i(85,15), Vector2i(85,66)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.6 and pixel.g < 0.35 and pixel.b < 0.35, "HZ-B Danish red field "+str(point))

static func check_ukraine_flag(runner: Object, image: Image) -> void:
	# Blue upper half over yellow lower half, clear of the irregular pen contour.
	for point: Vector2i in [Vector2i(15,15), Vector2i(54,20), Vector2i(93,15)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.b > 0.5 and pixel.r < 0.3 and pixel.g < 0.5, "HZ-B Ukrainian blue upper half "+str(point))
	for point: Vector2i in [Vector2i(15,58), Vector2i(54,54), Vector2i(93,58)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.85 and pixel.g > 0.65 and pixel.b < 0.35, "HZ-B Ukrainian yellow lower half "+str(point))

static func check_portugal_flag(runner: Object, image: Image) -> void:
	# Green hoist (two fifths), red fly, yellow sphere ring and white shield centre at the boundary.
	for point: Vector2i in [Vector2i(12,12), Vector2i(12,60), Vector2i(24,37)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.g > 0.35 and pixel.r < 0.25 and pixel.b < 0.35, "HZ-B Portuguese green hoist "+str(point))
	for point: Vector2i in [Vector2i(80,12), Vector2i(95,60), Vector2i(75,37)]:
		var pixel := image.get_pixelv(point)
		runner.check(pixel.r > 0.6 and pixel.g < 0.35 and pixel.b < 0.35, "HZ-B Portuguese red fly "+str(point))
	var ring := image.get_pixelv(Vector2i(44,22))
	runner.check(ring.r > 0.8 and ring.g > 0.6 and ring.b < 0.35, "HZ-B Portuguese yellow armillary sphere")
	var shield := image.get_pixelv(Vector2i(41,34))
	runner.check(shield.r > 0.9 and shield.g > 0.9 and shield.b > 0.85, "HZ-B Portuguese white shield")

static func check_france_flag(runner: Object, image: Image) -> void:
	# Equal blue, white and red vertical bands, clear of the irregular pen contour.
	for y: int in [12, 37, 62]:
		var blue := image.get_pixelv(Vector2i(18, y))
		runner.check(blue.b > 0.5 and blue.r < 0.3 and blue.g < 0.4, "HZ-B French blue band y=%d" % y)
		var white := image.get_pixelv(Vector2i(54, y))
		runner.check(white.r > 0.9 and white.g > 0.9 and white.b > 0.85, "HZ-B French white band y=%d" % y)
		var red := image.get_pixelv(Vector2i(90, y))
		runner.check(red.r > 0.6 and red.g < 0.35 and red.b < 0.35, "HZ-B French red band y=%d" % y)
