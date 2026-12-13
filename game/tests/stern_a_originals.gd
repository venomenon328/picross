extends RefCounted
## STERN-A-A1 original delivery. Remove this hook and the review file selection after review.
const Png = preload("res://tests/native_png.gd")

static func catalog_geometry(probe: SceneTree, filename: String, cards: Array) -> void:
	if not OS.has_environment("STERN_A_REVIEW"): return
	var boxes: Array = []
	for card: Control in cards:
		boxes.append([card.action_id,str(card.get_rect()),str(card.get_parent().get_rect()),
			str(card.image_area),str(card.reset.get_rect()),str(card.label_area)])
	print("STERN_A_GEOMETRY ", JSON.stringify([filename,str(probe.surface.size),probe.app.album.grid.columns,boxes]))

static func capture(probe: SceneTree, filename: String) -> void:
	if OS.get_environment("GITHUB_ACTIONS") != "true" and not OS.has_environment("STERN_A_REVIEW"):
		return
	# Deliver the one-off images beside the probe's closed result inventory.
	var directory: String = probe.output.get_base_dir().path_join("stern-a-review")
	var error := DirAccess.make_dir_recursive_absolute(directory)
	probe.check(error == OK, "STERN-A review directory")
	if error != OK: return
	await RenderingServer.frame_post_draw
	var frame: Image = probe.surface.get_texture().get_image()
	probe.check(Png.write(frame, directory.path_join("stern-a-" + filename + ".png")) == OK, "STERN-A review original " + filename)
