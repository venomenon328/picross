extends Control
## Three local illustrated headings; semantic text survives a missing resource.
const TITLES = {"catalog":"Rätselkatalog", "help":"Hilfe", "settings":"Einstellungen"}
const LocalText = preload("res://ui/local_text.gd")
const DIRECTORY := "res://art/drawing/view_titles/"
# The same immutable inventories as i18n_sources. No paths from translation data.
const MANIFESTS := {
	"en-US": ["manifest-en-US.json", "64ee8dfc688a6a5e21de992041405b83a37403a9adcea4ec556483b370d3f3a0"],
	"de": ["manifest.json", "a7bdb114ae3cd37b77b962385aab924fe00dcac7af966f3e720189895c878c93"],
	"en": ["manifest-en.json", "09eca602729ebf65f0e78ce23f13a3fec71261d6d3b4f773bcb27c4747013ebf"],
}
# Lossless Godot imports fix RGB at transparent edges. Check the decoded
# base level separately from the original PNG digest, including same-size swaps.
const RGBA := {
	"catalog-en-US.png": "8d0c501c66b07d8d6c1d81fff2dacf7e76cf6a250826e53c5132a714089198ec",
	"catalog.png": "f3cc847cb42e4c96a6a381ee633e682d6dab4db4dccfd8083a5fc280d2638f02",
	"help.png": "4e4eac8bceb8d80b6297ede54b66693a68de2c1e7edcf0dc84a3dbd7bd4f3711",
	"settings.png": "9673b2dd41ef4e715b589cc5c22c9cebfa580f8a3fa7921262b6d28a1de142d3",
	"catalog-en.png": "e7e1245c49a5ebaef1fddc0cb04bfc742eba87bb3f751b35363cb866fbcfa47c",
	"help-en.png": "adcf7c62a4fd98b9df7be614ed133100ab146844fee396abb2efe059603726ed",
	"settings-en.png": "2cccecbf1f12a28df112c564234861718151238314643e58c6c8d3a6cc607edf",
}
var role: String
var texture: Texture2D
var ink: Rect2
var fallback: Label

func configure(value: String, label: Label, locale: String, words: Dictionary) -> void:
	role = value
	name = "title-"+role
	mouse_filter = MOUSE_FILTER_IGNORE
	clip_contents = true
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	fallback = label
	if fallback.get_parent() != null: fallback.reparent(self)
	else: add_child(fallback)
	fallback.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	fallback.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	fallback.mouse_filter = MOUSE_FILTER_IGNORE
	fallback.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	refresh(locale, words)
	resized.connect(queue_redraw)

static func inventory(locale: String) -> Dictionary:
	if locale == "en-GB": locale = "en"
	if not MANIFESTS.has(locale): return {}
	var path: String = DIRECTORY + MANIFESTS[locale][0]
	if not FileAccess.file_exists(path): return {}
	var raw := FileAccess.get_file_as_string(path)
	if raw.sha256_text() != MANIFESTS[locale][1]: return {}
	var result := {}
	for entry: Dictionary in JSON.parse_string(raw).assets:
		result[entry.get("role", entry.file.get_basename())] = entry
	return result

func refresh(locale: String, words: Dictionary, directory := DIRECTORY) -> void:
	var candidate: Variant = words.get(role)
	var text: String = TITLES[role]
	var entry: Dictionary
	if locale != "de" and candidate is Dictionary and LocalText.valid_message(candidate.get("text"), text):
		text = candidate.text
		entry = inventory(locale).get(role, {})
		var binding: Variant = candidate.get("sha256")
		if not binding is String or binding != entry.get("sha256"): entry = {}
	else:
		entry = inventory("de").get(role, {})
	accessibility_name = text
	fallback.text = text
	texture = null
	ink = Rect2()
	if entry.get("title") == text:
		_load_art(directory + entry.file, entry)
	fallback.visible = texture == null
	queue_redraw()

func _load_art(path: String, entry: Dictionary) -> void:
	if not ResourceLoader.exists(path, "Texture2D"): return
	var drawing := load(path) as Texture2D
	if drawing == null or drawing.get_size() != Vector2(entry.width, entry.height): return
	var source := drawing.get_image()
	if source == null or source.is_empty() or not source.has_mipmaps(): return
	source.convert(Image.FORMAT_RGBA8)
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(source.get_data().slice(0, source.get_width()*source.get_height()*4))
	if hash.finish().hex_encode() != RGBA.get(entry.file): return
	var bounds: Array = entry.optical_bounds
	ink = Rect2(bounds[0], bounds[1], bounds[2]-bounds[0], bounds[3]-bounds[1])
	texture = drawing

func image_rect() -> Rect2:
	if texture == null: return Rect2()
	# Centre meaningful ink, but fit the WHOLE source about that optical centre.
	# Thus weak alpha, umlaut dots and f/g tails survive without cropping/stretching.
	var available := (size-Vector2(8,8)).max(Vector2.ONE)
	var centre: Vector2 = ink.get_center()
	var source_size: Vector2 = texture.get_size()
	var radius: Vector2 = centre.max(source_size-centre)
	var factor: float = minf(available.x/(2*radius.x),available.y/(2*radius.y))
	return Rect2(size/2-centre*factor,source_size*factor)

func ink_rect() -> Rect2:
	var image: Rect2 = image_rect()
	if not image.has_area(): return Rect2()
	var factor: float = image.size.x/texture.get_width()
	return Rect2(image.position+ink.position*factor,ink.size*factor)

func _draw() -> void:
	if texture != null: draw_texture_rect(texture,image_rect(),false)
