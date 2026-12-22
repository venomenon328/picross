extends Control
## Three local illustrated headings; semantic text survives a missing resource.
const TITLES = {"catalog":"Rätselkatalog", "help":"Hilfe", "settings":"Einstellungen"}
const LocalText = preload("res://ui/local_text.gd")
const DIRECTORY := "res://art/drawing/view_titles/"
# The same immutable inventories as i18n_sources. No paths from translation data.
const MANIFESTS := {
	"pt-BR": ["manifest-pt-BR.json", "703a89a9aa10bfa49cb02b49ce1785521324545edfa79bdc834ca909962302c5"],
	"it-IT": ["manifest-it-IT.json", "36619e574917ec9454227d4bc605cb92253f0e545e98416d6a4382372bb323a9"],
	"es-ES": ["manifest-es-ES.json", "ffe33faeaa8dfa4c1ab6278bdd7100dd8fce5a555d01d70083e0e1f2ff502b1d"],
	"fil-PH": ["manifest-fil-PH.json", "07119a82375282ad5a313ae0613f299e7f4e46aaca72f79ca68a85f0b0d9be0d"],
	"fr-FR": ["manifest-fr-FR.json", "563c2aba3c15dca420ee14371904550ff832b630d94050a08f777ac99ef52036"],
	"sv-SE": ["manifest-sv-SE.json", "d38b4a939cb2254dd12493f33c1d44f24423ac0b10ae1346985f731b95765a01"],
	"en-US": ["manifest-en-US.json", "64ee8dfc688a6a5e21de992041405b83a37403a9adcea4ec556483b370d3f3a0"],
	"de": ["manifest.json", "a7bdb114ae3cd37b77b962385aab924fe00dcac7af966f3e720189895c878c93"],
	"en": ["manifest-en.json", "09eca602729ebf65f0e78ce23f13a3fec71261d6d3b4f773bcb27c4747013ebf"],
}
# Lossless Godot imports fix RGB at transparent edges. Check the decoded
# base level separately from the original PNG digest, including same-size swaps.
const RGBA := {
	"help-pt-BR.png": "8b7e3558310576eda15faf55a3ff5a738b9168576be497b5bccdbf7727dc20af",
	"settings-pt-BR.png": "295bdc07a0589f852b031e7f8a87c7d455834b3ea2157d0dc540225ff37284f5",
	"catalog-pt-BR.png": "23e832d48eac1995829dc944ff2c3d00391a13a465e3d34844db9386eb0a579c",
	"help-it-IT.png": "cc1a233a697b862ba1bb0b4df98b295018d5daa855ffc3b29e3e671520a3c6bb",
	"settings-it-IT.png": "3951703ae4ba8889596652bbe486469b1a9d1fe247cc36f8adc1d81dbda37988",
	"catalog-it-IT.png": "4dce35c721e2f347792516bdfa5b01ef969826e444b347860eac36cba292b111",
	"catalog-es-ES.png": "372510e4101c54f051bdd3f8f937e42288eba02f1a0b2d9717f5e5ab38d8a91b",
	"help-es-ES.png": "7e549c4cc3a58c6185ff64884bc224b8d25eae1b85bd501087cb1c9f742affeb",
	"settings-es-ES.png": "ba5c7658fdbf062cec8a92d40e9a03769a0f69672025550677d3c661794eb717",
	"catalog-fil-PH.png": "e006ccb5167db783de0e1bc254ccd7113a73a0032632eabc1e48408dd15bb000",
	"help-fil-PH.png": "b22338905a8eb504f0b7a301506ec6d69da0bde17c94c4de10c924d76423862b",
	"settings-fil-PH.png": "b0ce78cd2002edc83ce39351a90b29cc05094fac53152f4294e793d19451ea34",
	"catalog-fr-FR.png": "fb2e94709cf87679e00c1100291866ee3499a395a0d161d0cd1585f8210b3124",
	"help-fr-FR.png": "f18f87fec3e2b1a6e8ccf1218a35006be4001aa82f4a93a7669e85900f11677e",
	"settings-fr-FR.png": "d1323c4cde5353b6e78b2049d7405c412592de229f69623be10fc6a91c8ee5b6",
	"catalog-sv-SE.png": "6a294da6057fc1b5d15b163850405fc523e03012a527e7421c6302c3a365f034",
	"help-sv-SE.png": "7e2e76d49ecd1c563373399f53e63df4427eaf31ced3182ac9a9ea6ebbe2a93d",
	"settings-sv-SE.png": "71af6afaf494354ce94c74b16ef8775f607403d6e972daa1f671e069b5c581de",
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
