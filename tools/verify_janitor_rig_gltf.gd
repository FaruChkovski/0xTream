extends SceneTree
## Headless validation that Godot 4.8 can load the low-poly Blender-generated Janitor GLB
## directly (skinned meshes + skeleton + all 14 animation clips) and that animation moves bones.
##
##     godot --headless --path . --script res://tools/verify_janitor_rig_gltf.gd
##
## The GLB stays under art_src/blender_renders/night_shift_janitor/ until reviewed; this script
## only parses it with GLTFDocument and instantiates an in-memory scene.

const GLB_PATH := "res://art_src/blender_renders/night_shift_janitor/night_shift_janitor.glb"
const EXPECTED_ACTIONS := [
	"idle", "run", "attack", "hurt",
	"mop_combo_1", "mop_combo_2", "mop_combo_3",
	"bucket_combo_1", "bucket_combo_2",
	"mop_spin", "bucket_slam", "soap_dash", "victory", "defeat",
]

var _mesh_names: Array[String] = []
var _mesh_skinned: Array[bool] = []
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
	get_root().add_child(scene)
	_walk(scene)

	var anims: Array[String] = []
	var clip_info: Array[String] = []
	var ap: AnimationPlayer = _players[0] if _players.size() > 0 else null
	if ap != null:
		for name in ap.get_animation_list():
			anims.append(str(name))
			var anim := ap.get_animation(name)
			clip_info.append("%s=%.3fs/%dtr" % [str(name), anim.length, anim.get_track_count()])

	var joint_count := 0
	var bone_names: Array[String] = []
	for sk in _skeletons:
		joint_count += sk.get_bone_count()
		for i in sk.get_bone_count():
			bone_names.append(str(sk.get_bone_name(i)))

	var ok := true
	if _mesh_names.size() != 3:
		push_error("expected 3 skinned meshes, found %d" % _mesh_names.size())
		ok = false
	for i in _mesh_names.size():
		if not _mesh_skinned[i]:
			push_error("mesh is not skinned: " + _mesh_names[i])
			ok = false
	if _skeletons.size() != 1 or joint_count != 22:
		push_error("expected 1 skeleton with 22 bones, found %d / %d" % [_skeletons.size(), joint_count])
		ok = false
	for bone in ["root", "pelvis", "spine", "chest", "head", "upper_arm.R", "weapon_mop", "shield_bucket", "foot.L"]:
		if not bone_names.has(bone):
			push_error("missing bone: " + bone)
			ok = false
	for expected in EXPECTED_ACTIONS:
		if not anims.has(expected):
			push_error("missing animation clip: " + expected)
			ok = false
	if anims.size() != EXPECTED_ACTIONS.size():
		push_error("expected %d clips, found %d" % [EXPECTED_ACTIONS.size(), anims.size()])
		ok = false
	for name in anims:
		if ap != null:
			var a := ap.get_animation(name)
			if a.length <= 0.0 or a.get_track_count() <= 0:
				push_error("empty animation clip: " + name)
				ok = false

	# Puppet test: play clips and confirm the skeleton pose actually changes.
	var moved_clips: Array[String] = []
	var sk: Skeleton3D = _skeletons[0] if _skeletons.size() > 0 else null
	if ap != null and sk != null:
		var bone_idx := sk.find_bone("upper_arm.R")
		for clip in ["run", "mop_combo_3", "mop_spin", "bucket_slam", "soap_dash", "defeat"]:
			if not anims.has(clip):
				continue
			sk.reset_bone_poses()
			var before := sk.get_bone_pose_rotation(bone_idx)
			ap.play(clip)
			ap.advance(minf(0.12, ap.get_animation(clip).length * 0.5))
			var after := sk.get_bone_pose_rotation(bone_idx)
			var pose_dot := clampf(absf(before.dot(after)), 0.0, 1.0)
			if pose_dot < 0.9999:
				moved_clips.append(clip)
			else:
				push_error("animation did not move upper_arm.R: " + clip)
				ok = false
		if moved_clips.size() < 6:
			ok = false

	print("JANITOR_RIG_GLB file=%s size=%d" % [GLB_PATH, FileAccess.get_file_as_bytes(abs_path).size()])
	print("JANITOR_RIG_GLB meshes=%d materials=%d skins=%d animations=%d" % [state.get_meshes().size(), state.get_materials().size(), state.get_skins().size(), state.get_animations().size()])
	print("JANITOR_RIG_GLB mesh_instances=%s skinned=%s" % [", ".join(_mesh_names), str(_mesh_skinned)])
	print("JANITOR_RIG_GLB skeletons=%d bones=%d" % [_skeletons.size(), joint_count])
	print("JANITOR_RIG_GLB clips=%s" % ", ".join(clip_info))
	print("JANITOR_RIG_GLB pose_moved_clips=%s" % ", ".join(moved_clips))
	print("JANITOR_RIG_GLB_RESULT " + ("OK" if ok else "FAILED"))
	scene.queue_free()
	quit(0 if ok else 1)


func _walk(node: Node) -> void:
	if node is MeshInstance3D:
		_mesh_names.append(str(node.name))
		_mesh_skinned.append(node.skin != null)
	elif node is Skeleton3D:
		_skeletons.append(node)
	elif node is AnimationPlayer:
		_players.append(node)
	for child in node.get_children():
		_walk(child)
