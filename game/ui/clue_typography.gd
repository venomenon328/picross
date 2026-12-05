extends RefCounted
## HC: original typefaces and native measures in logical pixels.
const SOURCE = preload("res://art/drawing/DelightCoffee-Regular.ttf")
const SOURCES: Array[FontFile] = [SOURCE,
	preload("res://art/drawing/balsamiq-sans/BalsamiqSans-Regular.ttf"),
	preload("res://art/drawing/patrick-hand/PatrickHand-Regular.ttf")]
const LABELS: Array[String] = ["Delight Coffee", "Balsamiq Sans Regular", "Patrick Hand Regular"]
enum Contour { LEGACY, ROUND_FINE, ROUND_BOLD }
const CONTOUR_LABELS: Array[String] = ["Klassische Kontur", "Rundum (fein)", "Rundum (kräftig)"]
# The Godot grayscale outline rasterizer takes quarter-pixel stroke radii.
const OUTLINE_STEPS_PER_PIXEL: int = 4
const MAX_OUTLINE_STEPS: int = 5
const REFERENCE = preload("res://ui/clue_font.tres")
const SHA256: String = "4031afdb556558ffdecd48488fd1ae7eee857e804f4622ac5154cc7bb0c4cb23"
# Filled silhouettes from the same glyph as the untouched color fill.
const UNDERLAY_RADIUS: float = 1.05
const CONTOUR_RADIUS: float = 0.70
const UNDERLAY: Color = Color("fff9eb")
const CONTOUR: Color = Color("202f2e")
const FILLED_CONTOUR_ALPHA: float = 0.82
const FILLED_ALPHA: float = 0.60
const CROSS_ALPHA: float = 0.76
const CROSS_SKIRT: float = 0.35
const FULL_PROTECTION_GRADE: float = 6.0
const MIN_PROTECTION_SCALE: float = 0.35
const SMALL_COUNTER_GRADE: int = 8
const MAX_REINFORCED_GRADE: int = 2
const GLYPH_AA: float = 0.5
const CROSS_AA: float = 1.0
static var active_face: int = 0
static var active_contour: int = Contour.LEGACY
static var faces: Dictionary[int, FontFile] = {}
static var vertical_cache: Dictionary = {}
static var web_sizes: Dictionary = {}
static var protection_faces: Dictionary = {}
# Only the ten original digit outlines at the small grades enter this cache.
static var counter_cache: Dictionary[Array, PackedVector3Array] = {}
static var round_counter_cache: Dictionary[Array, PackedVector3Array] = {}
static var round_glyph_cache: Dictionary[Array, Array] = {}

static func retain_web_size(f: Font, fs: int) -> void:
	if not OS.has_feature("web"):
		return
	# Exact measurements survive in the numeric caches. Retain only a small
	# working set of rasterized sizes while the exhaustive fit search runs;
	# otherwise a tiny grid can exhaust the WebAssembly heap with glyph atlases.
	var ts: TextServer = TextServerManager.get_primary_interface()
	for rid: RID in f.get_rids():
		var sizes: Array = web_sizes.get(rid, [])
		sizes.erase(fs)
		sizes.append(fs)
		while sizes.size() > 8:
			var expired: int = int(sizes.pop_front())
			for outline: int in range(MAX_OUTLINE_STEPS + 1):
				ts.font_remove_size_cache(rid, Vector2i(expired, outline))
		web_sizes[rid] = sizes

static func selected() -> Font:
	if not faces.has(active_face):
		var face: FontFile = SOURCES[active_face].duplicate()
		face.allow_system_fallback = false
		face.fallbacks = []
		faces[active_face] = face
	return faces[active_face]

static func text_font(text: String) -> Font:
	return selected() if text.is_valid_int() else REFERENCE

static func cross_width(fs: int, stroke: int = 0) -> float:
	return maxf(1.0, fs / 18.0) * (1.08 if stroke == 0 else 0.96)

static func geometry_key(ui: float, colored: bool) -> String:
	return str([active_face, ui, colored, active_contour if colored else Contour.LEGACY, UNDERLAY_RADIUS, CONTOUR_RADIUS, CROSS_SKIRT, GLYPH_AA, CROSS_AA,
		FULL_PROTECTION_GRADE, MIN_PROTECTION_SCALE])

static func protection_scale(fs: int) -> float:
	# Leave space for the underlying glyph and the reserve on the smallest
	# board; the measured swatch size and larger use the full stroke.
	return clampf(fs / FULL_PROTECTION_GRADE, MIN_PROTECTION_SCALE, 1.0)

static func cross_radius(fs: int, stroke: int, ui: float, colored: bool) -> float:
	# Keep the existing monochrome centerlines and their fit reserve.
	return cross_width(fs, stroke) / 2.0 + (CROSS_SKIRT * protection_scale(fs) if colored else ui / 4.0)

static func cross_inset(box: Rect2, fs: int, ui: float, colored: bool = false) -> float:
	var narrow_side: float = minf(box.size.x, box.size.y)
	if colored:
		# Keep the diagonals spread on narrow digits such as 1.
		return minf(cross_radius(fs, 0, ui, true) + CROSS_AA, 0.22 * narrow_side)
	return minf(cross_radius(fs, 0, ui, false) + GLYPH_AA, maxf(0, narrow_side / 2.0 - 0.05))

static func cross_strokes(text: String, fs: int, identity: String, face: Font = null, ui: float = 1.0, colored: bool = false) -> Array[PackedVector2Array]:
	var strokes: Array[PackedVector2Array] = []
	if not text.is_valid_int(): return strokes
	var box: Rect2 = ink(text, fs, face, colored)
	# The centerlines span the token and the measured envelope reserves
	# their full pencil and AA extents.
	box = box.grow(-cross_inset(box, fs, ui, colored))
	# FNV-1a over the original puzzle/axis/line/token identity. No screen, status,
	# clock or font-size input: zoom, tooltip wrapping and restore retain the form.
	var seed: int = 2166136261
	for byte: int in identity.to_utf8_buffer():
		seed = ((seed ^ byte) * 16777619) & 0xffffffff
	var bend: float = [-0.035, 0.025, -0.02, 0.04][seed % 4]
	var end: float = [0.0, 0.025, 0.04, 0.015][(seed >> 2) % 4]
	# All vertices lie within the native whole-token ink rectangle. Both strokes
	# span its full width/height; bounded kinks suggest a single pencil movement.
	for points: Array in [
		[Vector2(0, end), Vector2(0.32, 0.32 + bend), Vector2(0.68, 0.68 - bend), Vector2(1, 1 - end)],
		[Vector2(1 - end, 0), Vector2(0.67 + bend, 0.34), Vector2(0.31 - bend, 0.70), Vector2(end, 1)]]:
		var path: PackedVector2Array = []
		for point: Vector2 in points: path.append(box.position + point * box.size)
		strokes.append(path)
	return strokes

static func number_envelope(text: String, fs: int, ui: float, colored: bool = false) -> Rect2:
	var numeric: bool = text.is_valid_int()
	var box: Rect2 = ink(text, fs, null, colored and numeric)
	var margin: float = maxf(GLYPH_AA, ui / 4.0)
	if numeric:
		margin = maxf(margin, cross_radius(fs, 0, ui, colored) + CROSS_AA - cross_inset(box, fs, ui, colored))
	var envelope: Rect2 = box.grow(margin)
	if colored and numeric:
		var face: Font = text_font(text)
		if active_contour != Contour.LEGACY:
			var widths: Vector2i = round_outline_steps(fs)
			return envelope.merge(round_outline_ink(text, fs, face, widths.x))
		for nominal_radius: float in [CONTOUR_RADIUS, UNDERLAY_RADIUS]:
			var radius: float = nominal_radius * protection_scale(fs)
			var silhouette: Rect2 = ink(text, fs, protection_face(face, fs, radius), true, face)
			silhouette.position += protection_offset(radius)
			envelope = envelope.merge(silhouette.grow(GLYPH_AA))
	return envelope

static func round_outline_steps(fs: int) -> Vector2i:
	# Leave more of the counters and inter-digit gaps open at small grades.
	# The outer light stroke is always one quarter-pixel wider.
	var bold: bool = active_contour == Contour.ROUND_BOLD
	var dark: int = clampi(roundi(fs * (4.0 / 14.0 if bold else 3.0 / 12.0)), 1, 4 if bold else 3)
	return Vector2i(dark + 1, dark)

static func round_outline_ink(text: String, fs: int, face: Font, steps: int) -> Rect2:
	retain_web_size(face, fs)
	var ts: TextServer = TextServerManager.get_primary_interface()
	var box: Rect2
	var advance: float = 0.0
	for glyph: Dictionary in round_glyphs(face, fs, text):
		var key := Vector2i(fs, steps)
		var rid: RID = glyph.font_rid
		var offset: Vector2 = ts.font_get_glyph_offset(rid, key, glyph.index)
		var extent: Vector2 = ts.font_get_glyph_size(rid, key, glyph.index)
		var part := Rect2(Vector2(advance, 0) + Vector2(glyph.offset) + offset, extent)
		var uv: Rect2 = ts.font_get_glyph_uv_rect(rid, key, glyph.index)
		# As for the fill and legacy silhouettes, discard the transparent atlas
		# texel before reserving logical draw AA. It is not part of the glyph.
		if uv.has_area():
			part = part.grow(-extent.x / uv.size.x)
		box = part if not box.has_area() else box.merge(part)
		advance += float(glyph.advance) * int(glyph.repeat)
	return box.grow(GLYPH_AA)

static func round_glyphs(face: Font, fs: int, text: String) -> Array:
	var key: Array = [face.get_instance_id(), fs, text]
	if not round_glyph_cache.has(key):
		if round_glyph_cache.size() >= 512:
			round_glyph_cache.clear()
		var line := TextLine.new()
		line.add_string(text, face, fs)
		round_glyph_cache[key] = TextServerManager.get_primary_interface().shaped_text_get_glyphs(line.get_rid())
	return round_glyph_cache[key]

static func ink(text: String, fs: int, face: Font = null, trim_atlas: bool = false, advance_face: Font = null) -> Rect2:
	var f: Font = text_font(text) if face == null else face
	if advance_face == null: advance_face = f
	retain_web_size(f, fs)
	var ts: TextServer = TextServerManager.get_primary_interface()
	var rid: RID = f.get_rids()[0]
	var result: Rect2
	var advance: float = 0.0
	for i: int in range(text.length()):
		var glyph: int = ts.font_get_glyph_index(rid, fs, text.unicode_at(i), 0)
		var size_key := Vector2i(fs, 0)
		var extent: Vector2 = ts.font_get_glyph_size(rid, size_key, glyph)
		var box := Rect2(Vector2(advance, 0) + ts.font_get_glyph_offset(rid, size_key, glyph), extent)
		if trim_atlas:
			# Native grayscale glyph bitmaps carry a transparent one-texel
			# atlas border. Retain the real ink and add the draw AA separately.
			var uv: Rect2 = ts.font_get_glyph_uv_rect(rid, size_key, glyph)
			if uv.has_area(): box = box.grow(-extent.x / uv.size.x)
		result = box if i == 0 else result.merge(box)
		advance += advance_face.get_string_size(text[i], HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	return result

static func vertical(fs: int) -> Vector2:
	var key := Vector2i(active_face, fs)
	if not vertical_cache.has(key):
		if vertical_cache.size() >= 512: vertical_cache.clear()
		var bounds: Vector2 = Vector2(INF, -INF)
		for symbol: String in "0123456789…–":
			var box: Rect2 = ink(symbol, fs)
			bounds.x = minf(bounds.x, box.position.y)
			bounds.y = maxf(bounds.y, box.end.y)
		vertical_cache[key] = bounds
	return vertical_cache[key]

static func baseline(fs: int) -> float:
	var bounds: Vector2 = vertical(fs)
	return -(bounds.x + bounds.y) / 2.0

static func centered_origin(text: String, fs: int) -> Vector2:
	var f: Font = text_font(text)
	retain_web_size(f, fs)
	var width: float = f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	return Vector2(-width / 2.0, baseline(fs))

static func envelope(text: String, fs: int, ui: float, colored: bool = false) -> Rect2:
	var box: Rect2 = number_envelope(text, fs, ui, colored)
	box.position += centered_origin(text, fs)
	return box

# Shared ink for the board, full hint and passive teaching diagrams.
static func paint(canvas: CanvasItem, origin: Vector2, text: String, fs: int, color: Color, status: int, identity: String, colored: bool, ui: float) -> void:
	var face: Font = text_font(text)
	paint_number(canvas, origin, text, fs, color, status, colored, face)
	if status == 2 and text.is_valid_int():
		paint_cross(canvas, origin, text, fs, color, identity, colored, ui, face)

static func protection_offset(radius: float) -> Vector2:
	# FreeType expands the contour to the right and upwards.
	return Vector2(-radius, radius)

static func protection_face(face: Font, fs: int, radius: float) -> FontVariation:
	var key: Array = [face.get_instance_id(), fs, radius]
	if not protection_faces.has(key):
		if protection_faces.size() >= 48:
			var oldest: Array = protection_faces.keys()[0]
			var expired: FontVariation = protection_faces[oldest]
			var ts: TextServer = TextServerManager.get_primary_interface()
			for rid: RID in expired.get_rids():
				ts.font_remove_size_cache(rid, Vector2i(int(oldest[1]), 0))
				web_sizes.erase(rid)
			protection_faces.erase(oldest)
		var silhouette := FontVariation.new()
		silhouette.base_font = face
		# Godot converts embolden to an outline strength of size * value / 16.
		silhouette.variation_embolden = 32 * radius / fs
		protection_faces[key] = silhouette
	return protection_faces[key]

static func paint_underlay(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int) -> void:
	# At grades 1/2 the whole silhouette can be antialiased. Reinforce
	# coverage at the same native positions to keep its opaque light core.
	var passes: int = 8 if fs <= MAX_REINFORCED_GRADE else 1
	paint_silhouette(canvas, face, origin, text, fs, UNDERLAY_RADIUS * protection_scale(fs), UNDERLAY, passes)

static func paint_contour(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int, faded: bool) -> void:
	var radius: float = CONTOUR_RADIUS * protection_scale(fs)
	if fs <= MAX_REINFORCED_GRADE:
		# Repeat the effective tint over the light core. Compositing the 82%
		# tint repeatedly would darken the full positive-state contour.
		var tint: Color = UNDERLAY.lerp(CONTOUR, FILLED_CONTOUR_ALPHA) if faded else CONTOUR
		paint_silhouette(canvas, face, origin, text, fs, radius, tint, 6)
	else:
		paint_silhouette(canvas, face, origin, text, fs, radius,
			Color(CONTOUR, FILLED_CONTOUR_ALPHA if faded else 1.0))

static func paint_counters(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int) -> void:
	var position: Vector2 = origin
	for digit: String in text:
		for counter: Vector3 in small_counters(digit, fs, face):
			canvas.draw_circle(position + Vector2(counter.x, counter.y), counter.z, UNDERLAY, true, -1.0, true)
		position.x += face.get_string_size(digit, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x

static func small_counters(digit: String, fs: int, face: Font) -> PackedVector3Array:
	var codepoint: int = digit.unicode_at(0)
	var key: Array = [face.get_instance_id(), fs, codepoint]
	if not counter_cache.has(key):
		counter_cache[key] = measure_counters(digit, fs, codepoint, face)
	return counter_cache[key]

static func measure_counters(digit: String, fs: int, codepoint: int, face: Font) -> PackedVector3Array:
	var ts: TextServer = TextServerManager.get_primary_interface()
	var rid: RID = face.get_rids()[0]
	var glyph: int = ts.font_get_glyph_index(rid, fs, codepoint, 0)
	var outline: Dictionary = ts.font_get_glyph_contours(rid, fs, glyph)
	var ends: PackedInt32Array = outline.get("contours", PackedInt32Array())
	var result := PackedVector3Array()
	if ends.size() < 2:
		return result
	var points: PackedVector3Array = outline.points
	var underlay_radius: float = UNDERLAY_RADIUS * protection_scale(fs)
	var light_ink: Rect2 = ink(digit, fs, protection_face(face, fs, underlay_radius), true)
	light_ink.position += protection_offset(underlay_radius)
	var first: int = 0
	var exterior_is_clockwise: bool = false
	for last: int in ends:
		var polygon := PackedVector2Array()
		var bounds := Rect2(Vector2(points[first].x, points[first].y), Vector2.ZERO)
		for index: int in range(first, last + 1):
			var point := Vector2(points[index].x, points[index].y)
			polygon.append(point)
			bounds = bounds.expand(point)
		var clockwise: bool = Geometry2D.is_polygon_clockwise(polygon)
		if first == 0:
			exterior_is_clockwise = clockwise
		elif clockwise != exterior_is_clockwise:
			# At small sizes a fractional inner contour can disappear in the
			# dark emboldening. Bring the paper tone back at its optical center
			# before drawing the unchanged original fill over it.
			var scale: float = minf(fs / FULL_PROTECTION_GRADE, 1.0)
			var center: Vector2 = bounds.get_center() - Vector2(0.0, 0.3 * scale)
			var radius: float = clampf(bounds.size.y * 0.70, scale, 1.25)
			# Stay within the existing light silhouette bounds and their AA
			# reserve, including when the outline touches a baseline pixel.
			var space: Vector2 = (center - light_ink.position).min(light_ink.end - center)
			radius = minf(radius, minf(space.x, space.y))
			if radius > 0.0:
				result.append(Vector3(center.x, center.y, radius))
		first = last + 1
	return result

static func paint_silhouette(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int, radius: float, tint: Color, passes: int = 1) -> void:
	var silhouette: Font = protection_face(face, fs, radius)
	var position: Vector2 = origin + protection_offset(radius)
	for digit: String in text:
		for pass_index: int in range(passes):
			canvas.draw_char(silhouette, position, digit, fs, tint)
		position.x += face.get_string_size(digit, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x

static func channel_luminance(value: float) -> float:
	return value / 12.92 if value <= 0.04045 else pow((value + 0.055) / 1.055, 2.4)

static func luminance(color: Color) -> float:
	return 0.2126 * channel_luminance(color.r) + 0.7152 * channel_luminance(color.g) + 0.0722 * channel_luminance(color.b)

static func needs_contour(fill: Color, modulation: Color = Color.WHITE) -> bool:
	var paper: Color = UNDERLAY * modulation
	var ink_color: Color = fill * modulation
	var effective: Color = paper.lerp(ink_color, ink_color.a)
	var paper_light: float = luminance(paper)
	var fill_light: float = luminance(effective)
	return (maxf(paper_light, fill_light) + 0.05) / (minf(paper_light, fill_light) + 0.05) < 4.5

static func modulation_of(canvas: CanvasItem) -> Color:
	var modulation: Color = canvas.self_modulate
	var item: CanvasItem = canvas
	while item != null:
		modulation *= item.modulate
		if item.top_level:
			break
		item = item.get_parent() as CanvasItem
	return modulation

static func paint_protection(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int, fill: Color, faded: bool) -> void:
	var dark: bool = needs_contour(fill, modulation_of(canvas))
	if active_contour != Contour.LEGACY:
		paint_round_protection(canvas, face, origin, text, fs, dark, faded)
		return
	paint_underlay(canvas, face, origin, text, fs)
	if dark:
		paint_contour(canvas, face, origin, text, fs, faded)
	if fs > MAX_REINFORCED_GRADE and fs <= SMALL_COUNTER_GRADE:
		paint_counters(canvas, face, origin, text, fs)

static func paint_round_protection(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int, dark: bool, faded: bool) -> void:
	paint_round_underlay(canvas, face, origin, text, fs)
	if not dark:
		return
	var tint := Color(CONTOUR, FILLED_CONTOUR_ALPHA if faded else 1.0)
	if fs <= MAX_REINFORCED_GRADE:
		tint = UNDERLAY.lerp(CONTOUR, tint.a)
	for pass_index: int in range(6 if fs <= MAX_REINFORCED_GRADE else 1):
		canvas.draw_string_outline(face, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, round_outline_steps(fs).y, tint)
	if fs > MAX_REINFORCED_GRADE:
		paint_round_counters(canvas, face, origin, text, fs)

static func paint_round_counters(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int) -> void:
	var ts: TextServer = TextServerManager.get_primary_interface()
	var advance: float = 0.0
	var steps: int = round_outline_steps(fs).y
	for glyph: Dictionary in round_glyphs(face, fs, text):
		var key: Array = [glyph.font_rid, fs, glyph.index, steps]
		if not round_counter_cache.has(key):
			if round_counter_cache.size() >= 256:
				round_counter_cache.clear()
			var outline: Dictionary = ts.font_get_glyph_contours(glyph.font_rid, fs, glyph.index)
			round_counter_cache[key] = round_counter_marks(outline, steps)
		for mark: Vector3 in round_counter_cache[key]:
			canvas.draw_circle(origin + Vector2(advance, 0) + Vector2(glyph.offset) + Vector2(mark.x, mark.y),
				mark.z, UNDERLAY, true, -1.0, true)
		advance += float(glyph.advance) * int(glyph.repeat)

static func round_counter_marks(outline: Dictionary, steps: int) -> PackedVector3Array:
	var ends: PackedInt32Array = outline.get("contours", PackedInt32Array())
	var marks := PackedVector3Array()
	if ends.size() < 2:
		return marks
	var points: PackedVector3Array = outline.points
	# TrueType outer contours and holes have opposite winding. Determine
	# the exterior from the largest outline independently of contour order.
	var contours: Array[Dictionary] = []
	var largest_area: float = 0.0
	var exterior_clockwise: bool = false
	var first: int = 0
	for last: int in ends:
		var polygon := PackedVector2Array()
		var bounds := Rect2(Vector2(points[first].x, points[first].y), Vector2.ZERO)
		for i: int in range(first, last + 1):
			var point := Vector2(points[i].x, points[i].y)
			polygon.append(point)
			bounds = bounds.expand(point)
		var clockwise: bool = Geometry2D.is_polygon_clockwise(polygon)
		if bounds.get_area() > largest_area:
			largest_area = bounds.get_area()
			exterior_clockwise = clockwise
		contours.append({"bounds": bounds, "clockwise": clockwise})
		first = last + 1
	var radius: float = float(steps) / OUTLINE_STEPS_PER_PIXEL
	for contour: Dictionary in contours:
		var box: Rect2 = contour.bounds
		var span: float = minf(box.size.x, box.size.y)
		# The control-point box overestimates clearance in tapered holes.
		# Keep room for the inner stroke and the raster transition. The original fill still goes on top.
		if contour.clockwise != exterior_clockwise and span > 0.0 and span < 2 * radius + 2.6:
			var center: Vector2 = box.get_center()
			marks.append(Vector3(center.x, center.y, minf(span * 0.48, 1.25)))
	return marks

static func paint_round_underlay(canvas: CanvasItem, face: Font, origin: Vector2, text: String, fs: int) -> void:
	var steps: int = round_outline_steps(fs).x
	var passes: int = 8 if fs <= MAX_REINFORCED_GRADE else 1
	for pass_index: int in range(passes):
		canvas.draw_string_outline(face, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, steps, UNDERLAY)
		canvas.draw_string(face, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, UNDERLAY)

static func paint_number(canvas: CanvasItem, origin: Vector2, text: String, fs: int, color: Color, status: int, colored: bool, face: Font) -> void:
	var numeric: bool = text.is_valid_int()
	var faded: bool = numeric and status != 0
	var fill := Color(color, color.a * (FILLED_ALPHA if faded else 1.0))
	retain_web_size(face, fs)
	if numeric and colored:
		paint_protection(canvas, face, origin, text, fs, fill, faded)
	canvas.draw_string(face, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, fill)

static func paint_cross(canvas: CanvasItem, origin: Vector2, text: String, fs: int, color: Color, identity: String, colored: bool, ui: float, face: Font) -> void:
	var strokes: Array[PackedVector2Array] = cross_strokes(text, fs, identity, face, ui, colored)
	for i: int in range(strokes.size()):
		var points: PackedVector2Array = strokes[i]
		for p: int in range(points.size()): points[p] += origin
		strokes[i] = points
	if colored:
		for i: int in range(strokes.size()):
			canvas.draw_polyline(strokes[i], UNDERLAY, 2 * cross_radius(fs, i, ui, true), true)
	for i: int in range(strokes.size()):
		canvas.draw_polyline(strokes[i], Color(CONTOUR if colored else color, CROSS_ALPHA), cross_width(fs, i), true)
