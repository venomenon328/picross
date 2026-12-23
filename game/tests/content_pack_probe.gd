extends SceneTree
## External probe runs against the actual separate Windows PCK, never source fallbacks.
const Registry = preload("res://model/content_registry.gd")
const Definition = preload("res://model/definition.gd")
var failures: int = 0

func digest(bytes: PackedByteArray) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(bytes)
	return context.finish().hex_encode()

func catalog_reveals() -> void:
	var wanted: Array[String] = []
	for entry: Dictionary in Registry.entries():
		if not entry.has("catalog_reveal"): continue
		var original := ResourceLoader.load("res://" + str(entry.reveal), "Texture2D", ResourceLoader.CACHE_MODE_IGNORE) as Texture2D
		check(original != null and not original.get_image().is_empty(), "PCK original " + str(entry.id))
		for profile: Dictionary in entry.catalog_reveal.profiles:
			var path: String = "res://" + str(profile.asset.file)
			wanted.append(path.get_file() + ".import")
			var texture := ResourceLoader.load(path, "Texture2D", ResourceLoader.CACHE_MODE_IGNORE) as Texture2D
			check(texture != null and texture.get_image().get_size() == Vector2i(profile.width, profile.height),
				"PCK catalog profile dimensions " + path)
	var directory := DirAccess.open("res://art/catalog")
	var actual: Array[String] = []
	if directory != null:
		check(directory.get_directories().is_empty(), "PCK catalog namespace")
		for name: String in directory.get_files(): actual.append(name)
	wanted.sort()
	actual.sort()
	check(actual == wanted, "PCK exact catalog profile inventory")

func backgrounds() -> void:
	# Inspect actual remaps and decoded mipmaps, not source-PNG hashes against
	# unrelated compressed bytes. Expected source bindings arrive outside the PCK.
	var expected: Dictionary = {}
	var expected_path: String = OS.get_environment("HP_BACKGROUND_EXPECTED")
	if not expected_path.is_empty():
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(expected_path))
		check(parsed is Dictionary, "PCK external background inventory is readable")
		if parsed is Dictionary: expected = parsed
		check(expected.get("registry_sha256", "") == digest(FileAccess.get_file_as_bytes(Registry.PATH)), "PCK background inventory binds actual runtime bytes")
	var expected_rows: Dictionary = {}
	for row: Dictionary in expected.get("assets", []): expected_rows[row.id] = row
	var wanted: Array[String] = []
	var wanted_imports: Array[String] = []
	var reports: Array[Dictionary] = []
	for entry: Dictionary in Registry.entries():
		var background: Dictionary = Registry.background(entry)
		if background.status != "selected": continue
		var path: String = "res://" + str(background.asset.file)
		var notice: String = path.get_basename() + ".txt"
		wanted.append(path.get_file())
		var has_notice := FileAccess.file_exists(notice)
		# Current registries omit notice metadata. Bind optional notices to the external source inventory.
		if has_notice: wanted.append(notice.get_file())
		elif expected_path.is_empty(): check(false, "PCK background notice absence requires bound inventory " + entry.id)
		check(FileAccess.file_exists(path + ".import"), "PCK background import remap " + entry.id)
		check(not FileAccess.file_exists(path), "PCK does not duplicate raw background PNG " + entry.id)
		var config := ConfigFile.new()
		if config.load(path + ".import") != OK:
			check(false, "PCK readable background remap " + entry.id)
			continue
		var imported: String = str(config.get_value("remap", "path", ""))
		var canonical: String = "res://.godot/imported/" + path.get_file() + "-" + path.md5_text() + ".ctex"
		wanted_imports.append(canonical.get_file())
		check(config.get_value("remap", "importer", "") == "texture" and config.get_value("remap", "type", "") == "CompressedTexture2D" and imported == canonical, "PCK background texture import " + entry.id)
		check(FileAccess.file_exists(imported), "PCK background imported bytes " + entry.id)
		var resource: Resource = ResourceLoader.load(path, "Texture2D", ResourceLoader.CACHE_MODE_IGNORE)
		if not resource is Texture2D:
			check(false, "PCK background texture load " + entry.id)
			continue
		var texture: Texture2D = resource as Texture2D
		var decoded: Image = texture.get_image()
		if decoded == null:
			check(false, "PCK background decoded pixels " + entry.id)
			continue
		var size: Vector2i = decoded.get_size()
		check(size in [Vector2i(2304,576), Vector2i(2304,768)] and texture.get_size() == Vector2(size) and Registry.texture_profile(size) in Registry.background_profiles, "PCK background supported dimensions/capability " + entry.id)
		var imported_bytes: PackedByteArray = FileAccess.get_file_as_bytes(imported)
		check(imported_bytes.size() >= 52 and decoded.get_format() == imported_bytes.decode_u32(48) and decoded.get_format() in [Image.FORMAT_LA8, Image.FORMAT_RGBA8], "PCK background format matches actual imported LA8/RGBA8 " + entry.id)
		check(decoded.has_mipmaps() and decoded.get_mipmap_count() == 11, "PCK background full mipmaps " + entry.id)
		# Canonical RGBA is solely the measured decoder view. The source PNG and
		# compressed texture are unchanged, including native grayscale-alpha.
		decoded.convert(Image.FORMAT_RGBA8)
		var total_bytes: int = decoded.get_data().size()
		var expected_bytes: int = 0
		var mip_size: Vector2i = size
		for level: int in range(12):
			check(decoded.get_mipmap_offset(level) == expected_bytes, "PCK background mip offset " + entry.id + "/" + str(level))
			expected_bytes += mip_size.x * mip_size.y * 4
			mip_size = Vector2i(maxi(1, mip_size.x >> 1), maxi(1, mip_size.y >> 1))
		check(total_bytes == expected_bytes, "PCK background complete mip buffer " + entry.id)
		var mipmaps: int = decoded.get_mipmap_count()
		decoded.clear_mipmaps()
		var base: PackedByteArray = decoded.get_data()
		var row: Dictionary = {"id":entry.id, "image_revision":background.image_revision, "asset":background.asset,
			"remap":imported, "imported_bytes":imported_bytes.size(),
			"base_rgba_sha256":digest(base), "decoded_base_bytes":base.size(),
			"decoded_with_mips_bytes":total_bytes, "mipmap_count":mipmaps,
			"notice_sha256":FileAccess.get_sha256(notice) if has_notice else null}
		if not expected_path.is_empty():
			check(expected_rows.has(entry.id), "PCK selected background matches external inventory " + entry.id)
			if expected_rows.has(entry.id):
				var source: Dictionary = expected_rows[entry.id]
				check(source.asset == background.asset and source.image_revision == background.image_revision, "PCK background source binding " + entry.id)
				check(has_notice == (source.notice != null), "PCK background notice presence " + entry.id)
				if source.notice != null and has_notice:
					check(source.notice.sha256 == row.notice_sha256 and int(source.notice.bytes) == FileAccess.get_file_as_bytes(notice).size(), "PCK background notice bytes " + entry.id)
				if source.has("rgba_sha256"):
					check(source.rgba_sha256 == row.base_rgba_sha256, "PCK background lossless base RGBA " + entry.id)
		reports.append(row)
	var actual: Array[String] = []
	var directory := DirAccess.open("res://art/backgrounds")
	if directory != null:
		check(directory.get_directories().is_empty(), "PCK background namespace has no authoring subdirectories")
		for name: String in directory.get_files():
			actual.append(name.trim_suffix(".import") if name.ends_with(".png.import") else name)
	wanted.sort()
	actual.sort()
	check(actual == wanted, "PCK exact selected background/notice inventory")
	var actual_imports: Array[String] = []
	var imported_directory := DirAccess.open("res://.godot/imported")
	if imported_directory != null:
		for name: String in imported_directory.get_files():
			if not name.ends_with(".ctex") or not ".png-" in name: continue
			var source_name: String = name.get_slice(".png-",0) + ".png"
			var source_path: String = "res://art/backgrounds/" + source_name
			if name == source_name + "-" + source_path.md5_text() + ".ctex": actual_imports.append(name)
	wanted_imports.sort()
	actual_imports.sort()
	check(actual_imports == wanted_imports, "PCK exact selected background import inventory")
	if not expected_path.is_empty(): check(reports.size() == expected_rows.size(), "PCK exact background source selection")
	var web: bool = OS.get_environment("HP_BACKGROUND_PACK_TARGET") == "web"
	check(FileAccess.file_exists("res://web/background_loader.js") == web, "PCK platform-specific background decoder")
	check(not FileAccess.file_exists("res://web/shell.html") and not FileAccess.file_exists("res://web/storage.js"), "PCK excludes external Web delivery files")
	var output: String = OS.get_environment("HP_BACKGROUND_REPORT")
	if not output.is_empty():
		var file := FileAccess.open(output, FileAccess.WRITE)
		check(file != null, "PCK background report destination")
		if file != null: file.store_string(JSON.stringify({"format":"picross-background-pack-v1", "target":"web" if web else "windows", "images":reports, "inventory":actual, "imported_inventory":actual_imports}, "\t") + "\n")

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func walk(path: String) -> void:
	var directory: DirAccess = DirAccess.open(path)
	check(directory != null,"PCK directory available")
	if directory == null: return
	for name: String in directory.get_directories():
		if name == ".godot": continue
		check(not name in ["tests","production","input","packages","full_view_study","study","perf_a"],"technical directory in PCK: "+path+name)
		walk(path.path_join(name))
	for name: String in directory.get_files():
		check(not "proof" in name and not name.ends_with(".zip") and not name in ["handoff.json","inventory.json","approval.json","derivation.json","inspection.json","categories.json"],"technical file in PCK: "+name)

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	walk("res://")
	check(ProjectSettings.get_setting("application/config/name") == "picross · P1", "PCK unchanged application identity")
	check(ProjectSettings.get_setting("application/run/main_scene") == "res://main.tscn", "PCK regular startup scene")
	var scene: PackedScene = load("res://main.tscn")
	var root_entry: Node = scene.instantiate()
	check(root_entry is Node3D and root_entry.get_script().resource_path == "res://book/main.gd", "PCK regular book root, no hidden old entry")
	root_entry.free()
	for name: String in ["main.gd","content.gd","binding.gd","catalog.gd","information.gd","information_routes.gd","surface.gd","page.gdshader","material.gdshader","fold.gdshaderinc"]:
		check(ResourceLoader.exists("res://book/"+name), "PCK shared book dependency "+name)
	for name: String in ["web_probe.gd","web_root.gd","windows_observer.gd","fixtures.json","inputs.gd","verify.gd"]:
		check(not ResourceLoader.exists("res://book/"+name) and not FileAccess.file_exists("res://book/"+name), "PCK excludes technical book input "+name)
	for name: String in ["paper","leather","table"]:
		var material: Texture2D = load("res://book/"+name+".png")
		var provenance: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://book/"+name+".json"))
		check(material != null and material.get_width() == provenance.size[0] and material.get_height() == provenance.size[1], "PCK imported material and rights "+name)
	for name: String in ["help_panel","help_example","help_examples"]:
		check(ResourceLoader.exists("res://ui/"+name+".gd"),"PCK passive help dependency "+name)
	var local = load("res://ui/local_text.gd")
	var titles = load("res://ui/view_title.gd")
	var translations: Dictionary = local.read_preview(local.bundled("titles","en"),"picross-titles-preview/v1","en")
	check(translations.size() == 3, "PCK reviewed title mapping")
	for name: String in ["NOTICE.txt", "provenance.json"]:
		check(FileAccess.file_exists(titles.DIRECTORY + name), "PCK title provenance " + name)
	for locale: String in ["de", "en", "en-US", "it-IT", "pt-BR"]:
		if locale != "de":
			translations = local.read_preview(local.bundled("titles",locale),"picross-titles-preview/v1",locale)
		if locale == "en-US":
			check(translations.get("catalog", {}).get("text") == "Puzzle Catalog", "US title in PCK")
		var art: Dictionary = titles.inventory(locale)
		check(art.size() == 3, "PCK bound title manifest " + locale)
		for role: String in titles.TITLES:
			var heading = titles.new()
			heading.configure(role, Label.new(), locale, translations)
			check(heading.texture != null and not heading.fallback.visible
				and heading.accessibility_name == art.get(role, {}).get("title")
				and (locale == "de" or heading.accessibility_name != titles.TITLES[role]),
				"PCK imported title and correct language " + locale + "/" + role)
			heading.free()
	var catalog = load("res://ui/catalog_text.gd").new()
	catalog.replace("en", local.bundled("catalog", "en"), local.bundled("categories", "en"))
	check(catalog._overrides.size() == catalog.DE.size() and catalog.sheet(3) == "Puzzle 03"
		and catalog.resolve("best", {"count":2}) == "Best: 2 stars out of 3", "PCK English catalog")
	var names: Dictionary = local.read_preview(local.bundled("categories", "en"), "picross-categories-preview/v1", "en")
	check(names.get("voegel") == "Birds", "PCK English category resource")
	var motifs: Dictionary = local.read_preview(local.bundled("names", "en"), "picross-names-preview/v1", "en")
	check(not motifs.is_empty(), "PCK English motif resource")
	var selector = load("res://ui/language_choice.gd")
	var words: Dictionary = selector.resolve("en", local.bundled("language", "en"))
	for key: String in selector.DE:
		check(words[key] != selector.DE[key], "PCK English "+key)
	var help_text = load("res://ui/help_text.gd").new()
	help_text.replace("en", local.bundled("help", "en"))
	check(not help_text.overrides.is_empty() and help_text.overrides.size() == help_text.DE.size()
		and help_text.resolve("basics.tab") == "How to play", "PCK complete English player help")
	var settings = load("res://ui/settings_text.gd").new()
	settings.replace("en", local.bundled("settings", "en"))
	check(settings.resolve("web.progress", {"percent":37}) == "Loading game: 37%" and settings.overrides.size() == settings.DE.size()
		and settings.resolve("display.countdown", {"count":1}).contains("1 second or"), "PCK complete English settings")
	var play = load("res://ui/play_text.gd").new()
	play.replace("en", local.bundled("play", "en"))
	check(play.overrides.size() == play.DE.size() and play.result(2) == "2 mistakes marked"
		and play.resolve("view.grid") == "Grid", "PCK complete English play messages")
	var account = load("res://model/account_messages.gd")
	var messages: Dictionary = local.read_preview(local.bundled("account","en"),"picross-account-preview/v1","en")
	check(local.overrides(messages,account.DE).size() == account.DE.size()
		and messages.get("login") == "Sign in", "PCK complete English account and sync")
	var preferences = load("res://model/language_preference.gd")
	check("fr-FR" in preferences.additional() and selector.LANGUAGES.get("fr-FR", {}).get("name") == "Français"
		and selector.LANGUAGES.get("fr-FR", {}).get("flag") == "flag-fr", "PCK selectable French endonym and flag")
	check("sv-SE" in preferences.additional() and selector.LANGUAGES.get("sv-SE", {}).get("name") == "Svenska"
		and selector.LANGUAGES.get("sv-SE", {}).get("flag") == "flag-se", "PCK selectable Swedish endonym and flag")
	catalog.replace("sv-SE", local.bundled("catalog", "sv-SE"), local.bundled("categories", "sv-SE"))
	check(catalog.sheet(3) == "Blad 03" and catalog.resolve("best", {"count":2}) == "Bästa resultat: 2 stjärnor av 3", "PCK reviewed Swedish catalog and plural")
	words = selector.resolve("sv-SE", local.bundled("language", "sv-SE"))
	check(words["language.label"] == "Språk", "PCK Swedish language label")
	help_text.replace("sv-SE", local.bundled("help", "sv-SE"))
	check(help_text.resolve("basics.tab") == help_text.DE["basics.tab"], "PCK missing Swedish help falls back to German")
	check("fil-PH" in preferences.additional() and selector.LANGUAGES.get("fil-PH", {}).get("name") == "Filipino"
		and selector.LANGUAGES.get("fil-PH", {}).get("flag") == "flag-ph", "PCK selectable Filipino endonym and flag")
	catalog.replace("fil-PH", local.bundled("catalog", "fil-PH"), local.bundled("categories", "fil-PH"),
		local.bundled("names", "fil-PH"))
	check(catalog.sheet(3) == "Puzzle 03" and catalog.resolve("best", {"count":2}) == "Pinakamataas na marka: 2 sa 3 bituin", "PCK reviewed Filipino catalog and plural")
	# The revised Filipino copy must resolve through the exported runtime, including
	# both plural forms, source-bound earned names and the other updated scopes.
	check(catalog.resolve("filter.open") == "Hindi pa nalulutas"
		and catalog.resolve("mode.mono") == "Isang kulay"
		and catalog.resolve("mode.color") == "Maraming kulay", "PCK Filipino catalog terminology")
	check(catalog.resolve("filter.matches", {"count":1}) == "Tugma: 1"
		and catalog.resolve("filter.matches", {"count":2}) == "Mga tugma: 2", "PCK Filipino revised plural forms")
	check(catalog.category_name({"id":"voegel", "name":"Vögel"}) == "Mga ibon", "PCK Filipino category")
	check(catalog.earned_name("pz-heiltrank", "Heiltrank") == "Healing potion"
		and catalog.earned_name("pz-gottesanbeterin", "Gottesanbeterin") == "Sambasamba"
		and catalog.earned_name("pz-schnecke", "Schnecke") == "Susô"
		and catalog.earned_name("pz-schnecke", "Andere Schnecke") == "Andere Schnecke",
		"PCK Filipino edited names and stale binding fallback")
	play.replace("fil-PH", local.bundled("play", "fil-PH"))
	check(play.resolve("replay.start") == "Replay"
		and play.resolve("help.reveal_left", {"count":2}) == "Punan ang isang cell · Natitira: 2"
		and play.colour(Color.RED, 1) == "Pula (1)",
		"PCK Filipino play and hint substitution")
	settings.replace("fil-PH", local.bundled("settings", "fil-PH"))
	check(settings.resolve("mode.borderless") == "Borderless window"
		and settings.resolve("clues.preview") == "Preview ng mga clue", "PCK Filipino settings")
	messages = local.read_preview(local.bundled("account","fil-PH"),"picross-account-preview/v1","fil-PH")
	check(local.overrides(messages, account.DE).get("reconcile") == "Suriin ang protektadong data",
		"PCK Filipino account terminology")
	words = selector.resolve("fil-PH", local.bundled("language", "fil-PH"))
	check(words["language.label"] == "Wika", "PCK Filipino language label")
	help_text.replace("fil-PH", local.bundled("help", "fil-PH"))
	check(help_text.resolve("basics.tab") == help_text.DE["basics.tab"], "PCK missing Filipino help falls back to German")
	check("da-DK" in preferences.additional() and selector.LANGUAGES.get("da-DK", {}).get("name") == "Dansk"
		and selector.LANGUAGES.get("da-DK", {}).get("flag") == "flag-dk", "PCK selectable Danish endonym and flag")
	catalog.replace("da-DK", local.bundled("catalog", "da-DK"), local.bundled("categories", "da-DK"))
	check(catalog.sheet(3) == "Ark 03" and catalog.resolve("best", {"count":1}) == "Bedste resultat: 1 stjerne af 3"
		and catalog.resolve("best", {"count":2}) == "Bedste resultat: 2 stjerner af 3", "PCK reviewed Danish catalog and plural")
	words = selector.resolve("da-DK", local.bundled("language", "da-DK"))
	check(words["language.label"] == "Sprog", "PCK Danish language label")
	help_text.replace("da-DK", local.bundled("help", "da-DK"))
	check(help_text.resolve("basics.tab") == "Sådan spiller du", "PCK complete Danish help")
	for locale: String in ["it-IT", "pt-BR"]:
		var italian := locale == "it-IT"
		var choice: Dictionary = selector.LANGUAGES.get(locale, {})
		check(locale in preferences.additional() and choice.get("name") == ("Italiano" if italian else "Português (Brasil)")
			and choice.get("flag") == ("flag-it" if italian else "flag-br"), "PCK language choice " + locale)
		catalog.replace(locale, local.bundled("catalog", locale), local.bundled("categories", locale), local.bundled("names", locale))
		check(catalog.resolve("filter.matches", {"count":0}) == ("0 risultati" if italian else "0 resultado")
			and catalog.resolve("filter.matches", {"count":1}) == ("1 risultato" if italian else "1 resultado")
			and catalog.resolve("filter.matches", {"count":2}) == ("2 risultati" if italian else "2 resultados"), "PCK plurals " + locale)
		help_text.replace(locale, local.bundled("help", locale))
		check(help_text.resolve("basics.tab") == ("Come si gioca" if italian else "Como jogar"), "PCK help " + locale)
		play.replace(locale, local.bundled("play", locale))
		check(play.colour(Color.RED, 1) == ("Rosso (1)" if italian else "Vermelho (1)"), "PCK colour " + locale)
	check("uk-UA" in preferences.additional() and selector.LANGUAGES.get("uk-UA", {}).get("name") == "Українська"
		and selector.LANGUAGES.get("uk-UA", {}).get("flag") == "flag-ua", "PCK selectable Ukrainian endonym and flag")
	catalog.replace("uk-UA", local.bundled("catalog", "uk-UA"), local.bundled("categories", "uk-UA"), local.bundled("names", "uk-UA"))
	# Ukrainian wording is count-neutral because the player offers only one and other.
	check(catalog.sheet(3) == "Аркуш 03" and catalog.resolve("filter.matches", {"count":1}) == "Знайдено: 1"
		and catalog.resolve("filter.matches", {"count":3}) == "Знайдено: 3"
		and catalog.resolve("filter.matches", {"count":25}) == "Знайдено: 25", "PCK reviewed Ukrainian catalog and counts")
	words = selector.resolve("uk-UA", local.bundled("language", "uk-UA"))
	check(words["language.label"] == "Мова", "PCK Ukrainian language label")
	help_text.replace("uk-UA", local.bundled("help", "uk-UA"))
	check(help_text.resolve("basics.tab") == "Як грати", "PCK complete Ukrainian help")
	play.replace("uk-UA", local.bundled("play", "uk-UA"))
	check(play.colour(Color.RED, 1) == "Червоний (1)", "PCK Ukrainian colour name")
	check("pt-PT" in preferences.additional() and selector.LANGUAGES.get("pt-PT", {}).get("name") == "Português (Portugal)"
		and selector.LANGUAGES.get("pt-PT", {}).get("flag") == "flag-pt", "PCK selectable European Portuguese endonym and flag")
	catalog.replace("pt-PT", local.bundled("catalog", "pt-PT"), local.bundled("categories", "pt-PT"), local.bundled("names", "pt-PT"))
	# European Portuguese uses one only for exactly 1, unlike the Brazilian edition.
	check(catalog.sheet(3) == "Folha 03" and catalog.resolve("filter.matches", {"count":0}) == "0 resultados"
		and catalog.resolve("filter.matches", {"count":1}) == "1 resultado"
		and catalog.resolve("filter.matches", {"count":3}) == "3 resultados"
		and catalog.resolve("nav.settings") == "Abrir as definições", "PCK reviewed European Portuguese catalog and counts")
	words = selector.resolve("pt-PT", local.bundled("language", "pt-PT"))
	check(words["language.label"] == "Idioma", "PCK European Portuguese language label")
	help_text.replace("pt-PT", local.bundled("help", "pt-PT"))
	check(help_text.resolve("basics.tab") == "Como jogar", "PCK complete European Portuguese help")
	play.replace("pt-PT", local.bundled("play", "pt-PT"))
	check(play.colour(Color.RED, 1) == "Vermelho (1)" and play.resolve("view.grid") == "Grelha", "PCK European Portuguese play words")
	var examples = load("res://ui/help_examples.gd")
	check(examples.all().size() == 16,"PCK complete passive teaching diagrams")
	var ids: Array[String] = Registry.catalog_ids()
	# Fixed shared KB resources, independent of the growing puzzle catalog.
	var book_manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://art/book/manifest.json"))
	var icons: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://art/book/icons.json"))
	check(icons.size() == 42 and icons.has_all(["flag-de","flag-gb","flag-us","flag-es","flag-se","flag-ph","flag-dk","flag-it","flag-br","flag-ua","flag-pt","flag-fr"]) and icons.has("quit") and icons.has("checkbox-checked") and icons.has("reset")
		and icons.has("help-check") and icons.has("help-reveal"), "PCK active HZ-B/SBR and campaign help icon inventory")
	check(book_manifest.has("hz_icon_source") and FileAccess.file_exists("res://art/book/HZ-B-284-NOTICE.txt"), "PCK HZ-B provenance")
	for name: String in icons:
		var texture: Texture2D = load("res://art/book/"+name+".svg")
		check(texture != null and texture.get_size() == {"flag-de":Vector2(108,66),"flag-gb":Vector2(108,56),"flag-us":Vector2(108,58),"flag-es":Vector2(108,74),"flag-se":Vector2(108,68),"flag-ph":Vector2(108,56),"flag-dk":Vector2(108,82),"flag-it":Vector2(108,74),"flag-br":Vector2(108,78),"flag-ua":Vector2(108,74),"flag-pt":Vector2(108,74),"flag-fr":Vector2(108,74)}.get(name,Vector2(26,26)), "PCK imported KB icon available "+name)
		var bound: bool = false
		for entry: Dictionary in book_manifest.files:
			if entry.file == name+".svg": bound = true
		check(bound, "PCK icon bound to resource manifest "+name)
	# SBR resources must resolve from the actual Windows/Web pack as well as
	# the source theme. The external probe itself is never shipped.
	var controls = load("res://ui/book_controls.gd")
	var scrollbar_theme := Theme.new()
	controls.scrollbars(scrollbar_theme,1.25)
	for type: String in ["VScrollBar","HScrollBar"]:
		var style: StyleBox = scrollbar_theme.get_stylebox("grabber",type)
		check(style.get_script().resource_path == "res://ui/scrollbar_style.gd" and style.ui_scale == 1.25,"PCK shared SBR StyleBox "+type)
		for direction: String in ["increment","decrement"]:
			check(scrollbar_theme.get_icon(direction,type).get_size() == Vector2(28,28),"PCK imported SBR triangle "+type+direction)
	check(FileAccess.file_exists("res://art/book/KB-168-NOTICE.txt"), "PCK KB icon provenance notice")
	var dancing: FontFile = load("res://art/drawing/dancing-script/DancingScript.ttf")
	var dancing_hash := HashingContext.new()
	dancing_hash.start(HashingContext.HASH_SHA256)
	dancing_hash.update(dancing.data)
	check(dancing_hash.finish().hex_encode() == "21808625578fe8d8cd10cb684be546dca077b27cd03a53a2f1ec11dc743c924c","PCK original Dancing Script")
	check(FileAccess.get_sha256("res://art/drawing/dancing-script/OFL.txt") == "6f090277c00af96651ce6dbcc38ff1591047a3bffef486e80b6a32e8276a8201","PCK Dancing Script OFL")
	# Actual exported font bytes/role, with controlled local fallbacks.
	var ui_text = load("res://ui/ui_text.gd")
	var normal: FontFile = ui_text.font()
	check(normal.data == ui_text.SOURCE.data and not normal.allow_system_fallback, "PCK HZ original Pangolin/local role")
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(normal.data)
	check(hash.finish().hex_encode() == "a48db64eadc589c2e9f14a4ba79eed82a438c7f620f929dd19e352c20b2a922e", "PCK HZ Pangolin bytes")
	check(normal.fallbacks.size() == 1 and normal.fallbacks[0].get_font_name() == "IBM Plex Sans" and not normal.fallbacks[0].allow_system_fallback, "PCK HZ bundled fallback")
	check(FileAccess.file_exists("res://art/drawing/pangolin/NOTICE.txt"), "PCK PANG provenance")
	hash.start(HashingContext.HASH_SHA256)
	hash.update(FileAccess.get_file_as_bytes("res://art/drawing/pangolin/OFL.txt"))
	check(hash.finish().hex_encode() == "414e35e9875605ea0dfe549a6bdad6d1f1f3d5427c97af2060213adb6709484c", "PCK PANG original OFL bytes")
	check(not ResourceLoader.exists("res://art/drawing/TidyHand.ttf") and not FileAccess.file_exists("res://art/drawing/tidy-hand/NOTICE.txt"), "PCK excludes inactive historical Tidy Hand")
	check(Registry.load_error.is_empty(), "PCK registry/category format invalid")
	catalog_reveals()
	backgrounds()
	var categories: Array[Dictionary] = Registry.categories()
	check(not categories.is_empty(), "PCK categories projection missing")
	var category_ids: Array[String] = []
	for category: Dictionary in categories:
		category_ids.append(category.id)
	# Fixed runtime-contract samples; never extend this set when adding content.
	for key: String in ["t01", "t02", "t04", "t06", "t08", "t09", "pz-test-direct-mono", "pz-test-direct-color", "pz-test-repair-mono", "pz-test-repair-color"]:
		if not key in ids: continue
		var entry: Dictionary = Registry.by_key(key)
		check(entry.category_id in category_ids, "PCK category assignment missing " + key)
		check(not Definition.load_fixture(key).is_empty(),"PCK definition missing "+key)
		check(Definition.validate(Definition.load_fixture(key)).is_empty(),"PCK content invalid "+key)
		if key.begins_with("pz-"):
			check(FileAccess.file_exists("res://"+str(entry.reveal).get_basename()+".txt"),"PCK usage notice missing")
	check(ids.size() == int(OS.get_environment("ZA1_PACK_COUNT")),"PCK selection count")
	# The dormant campaign file ships and matches the packed registry.
	var campaign: Dictionary = load("res://model/campaign_data.gd").load_file()
	check(campaign.error.is_empty(), "PCK campaign data " + campaign.error)
	if failures == 0: print("CONTENT_PACK_OK count=",ids.size())
	quit(0 if failures == 0 else 4)
