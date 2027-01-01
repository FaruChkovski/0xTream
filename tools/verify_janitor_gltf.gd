extends SceneTree
## Headless validation that Godot 4.8 can load the proposed Janitor GLB.
##
##     godot --headless --path . --script res://tools/verify_janitor_gltf.gd
##
## The GLB stays under art_src/work/janitor_3d/ (a proposal) until approved; this
## script only parses it with GLTFDocument and instantiates an in-memory scene.

const GLB_PATH := "res://art_src/work/janitor_3d/janitor_3d.glb"

var _mesh_names: Array[String] = []
var _skeletons: Array[Skeleton3D] = []
var _players: Array[AnimationPlayer] = []


func _init() -> void:
	var abs_path := ProjectSettings.globalize_path(GLB_PATH)
	if not FileAccess.file_exists(abs_path):
		push_error("GLB not found: " + abs_path)
		quit(1)
		return
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(abs_path, state)
	if err != OK:
		push_error("GLTFDocument.append_from_file failed: %s" % error_string(err))
		quit(1)
		return
	var scene := doc.generate_scene(state)
	if scene == null:
		push_error("GLTFDocument.generate_scene returned null")
		quit(1)
		return
	_walk(scene)
	var anims: Array[String] = []
	for ap in _players:
		for name in ap.get_animation_list():
			anims.append(str(name))
	var joint_count := 0
	for sk in _skeletons:
		joint_count += sk.get_bone_count()
	print("JANITOR_GLTF meshes=%d materials=%d skins=%d animations=%d" % [state.get_meshes().size(), state.get_materials().size(), state.get_skins().size(), state.get_animations().size()])
	print("JANITOR_GLTF mesh_instances=%s" % ", ".join(_mesh_names))
	print("JANITOR_GLTF skeletons=%d bones=%d" % [_skeletons.size(), joint_count])
	print("JANITOR_GLTF animation_player_clips=%s" % ", ".join(anims))
	var ok := true
	for expected in ["Janitor_Body", "Janitor_Mop", "Janitor_Bucket"]:
		if not _mesh_names.has(expected):
			push_error("missing mesh instance: " + expected)
			ok = false
	for expected_anim in ["Idle", "Walk", "MopSwing"]:
		if not anims.has(expected_anim):
			push_error("missing animation clip: " + expected_anim)
			ok = false
	if state.get_skins().size() != 1 or joint_count < 18:
		push_error("unexpected skin/bone count")
		ok = false
	print("JANITOR_GLTF_RESULT " + ("OK" if ok else "FAILED"))
	scene.free()
	quit(0 if ok else 1)


func _walk(node: Node) -> void:
	if node is MeshInstance3D:
		_mesh_names.append(str(node.name))
	elif node is Skeleton3D:
		_skeletons.append(node)
	elif node is AnimationPlayer:
		_players.append(node)
	for child in node.get_children():
		_walk(child)
