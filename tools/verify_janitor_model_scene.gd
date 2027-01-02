extends SceneTree
## Verifies the direct 3D player model wiring, presentation and combat-feel helpers:
##   - scenes/player/janitor.tscn instances scenes/player/janitor_model.tscn as CharacterModel
##   - scenes/player/janitor_model.tscn instances the imported GLB and exposes real
##     Skeleton3D + AnimationPlayer nodes
##   - 3 skinned meshes (Janitor_Body, Janitor_Mop, Janitor_BucketShield) with 22 bones, 14 clips
##   - loop clips loop, one-shots hold, scale matches the 2.92 m character height
##   - idle -> run crossfades (not a hard snap) and re-triggering a one-shot restarts it
##   - yaw facing eases toward movement / action direction and respects the action lock
##   - hit flash brightens every material of all 3 meshes and resets exactly; tint fades alpha
##
##     godot --headless --path . --script res://tools/verify_janitor_model_scene.gd

const EXPECTED_CLIPS := [
	"idle", "run", "attack", "hurt",
	"mop_combo_1", "mop_combo_2", "mop_combo_3",
	"bucket_combo_1", "bucket_combo_2",
	"mop_spin", "bucket_slam", "soap_dash", "victory", "defeat",
]
const EXPECTED_MESHES := ["Janitor_Body", "Janitor_Mop", "Janitor_BucketShield"]
const LOOP_CLIPS := ["idle", "run", "victory"]


func _fail(ok: bool, msg: String) -> bool:
	push_error(msg)
	return false


func _quat_dist(a: Quaternion, b: Quaternion) -> float:
	return 1.0 - clampf(absf(a.dot(b)), 0.0, 1.0)


func _quat_angle(a: Quaternion, b: Quaternion) -> float:
	return 2.0 * acos(clampf(absf(a.dot(b)), 0.0, 1.0))


## Steps an AnimationPlayer in small frames (like a real 60 fps game) so blends resolve per frame.
func _advance(anim: AnimationPlayer, seconds: float, step: float = 0.01) -> void:
	var left := seconds
	while left > 0.00001:
		var dt := minf(step, left)
		anim.advance(dt)
		left -= dt


func _init() -> void:
	var ok := true

	# --- static scene wiring ---
	var player_tscn := FileAccess.get_file_as_string("res://scenes/player/janitor.tscn")
	var attached := player_tscn.contains("res://scenes/player/janitor_model.tscn") and player_tscn.contains("name=\"CharacterModel\"")
	if not attached:
		ok = _fail(ok, "janitor.tscn is missing CharacterModel instance of janitor_model.tscn")
	var model_tscn := FileAccess.get_file_as_string("res://scenes/player/janitor_model.tscn")
	if not model_tscn.contains("res://assets/models/characters/janitor.glb"):
		ok = _fail(ok, "janitor_model.tscn does not instance res://assets/models/characters/janitor.glb")
	if not ResourceLoader.exists("res://assets/models/characters/janitor.glb"):
		ok = _fail(ok, "imported GLB missing: res://assets/models/characters/janitor.glb")
	var player_src := FileAccess.get_file_as_string("res://scripts/entities/player.gd")
	var shadow_y_ok := player_src.contains("shadow.position = Vector3(0.0, 0.053, 0.10)")
	if not shadow_y_ok:
		ok = _fail(ok, "player.gd: 3D model blob shadow placement not found")

	# --- model wrapper runtime tree ---
	var model_scene: PackedScene = load("res://scenes/player/janitor_model.tscn") as PackedScene
	if model_scene == null:
		push_error("could not load scenes/player/janitor_model.tscn")
		quit(1)
		return
	var wrapper := model_scene.instantiate() as JanitorModel
	if wrapper == null:
		push_error("janitor_model.tscn root is not JanitorModel")
		quit(1)
		return
	get_root().add_child(wrapper)
	wrapper.setup()
	var skeleton: Skeleton3D = wrapper.skeleton
	var anim: AnimationPlayer = wrapper.animation_player
	if skeleton == null:
		ok = _fail(ok, "JanitorModel has no Skeleton3D")
	if anim == null:
		ok = _fail(ok, "JanitorModel has no AnimationPlayer")
	var bone_count := skeleton.get_bone_count() if skeleton != null else 0
	if bone_count != 22:
		ok = _fail(ok, "expected 22 bones, got %d" % bone_count)
	var mesh_instances := wrapper.find_children("*", "MeshInstance3D", true, false)
	var skinned_count := 0
	for node in mesh_instances:
		var mi := node as MeshInstance3D
		if mi != null and mi.skin != null:
			skinned_count += 1
	var mesh_names := wrapper.get_mesh_names()
	for mn in EXPECTED_MESHES:
		if not mesh_names.has(mn):
			ok = _fail(ok, "missing skinned mesh: " + mn)
	if mesh_instances.size() != 3 or skinned_count != 3:
		ok = _fail(ok, "expected 3 skinned meshes, got %d/%d" % [skinned_count, mesh_instances.size()])
	var clips: Array[String] = wrapper.get_clip_names()
	for c in EXPECTED_CLIPS:
		if not clips.has(c):
			ok = _fail(ok, "missing animation clip: " + c)
	if clips.size() != EXPECTED_CLIPS.size():
		ok = _fail(ok, "expected %d clips, got %d" % [EXPECTED_CLIPS.size(), clips.size()])
	var model_scale := wrapper.get_model_scale()
	if absf(model_scale - 1.39) > 0.15:
		ok = _fail(ok, "unexpected model scale: %.3f" % model_scale)
	if anim != null:
		for loop_clip in LOOP_CLIPS:
			var a: Animation = anim.get_animation(loop_clip)
			if a == null or a.loop_mode != Animation.LOOP_LINEAR:
				ok = _fail(ok, "expected looping clip: " + loop_clip)
		for one_shot in ["mop_combo_1", "mop_combo_2", "mop_combo_3", "bucket_combo_1", "bucket_combo_2", "mop_spin", "bucket_slam", "soap_dash", "hurt", "defeat"]:
			var a2: Animation = anim.get_animation(one_shot)
			if a2 == null or a2.loop_mode != Animation.LOOP_NONE:
				ok = _fail(ok, "expected one-shot clip: " + one_shot)

	# --- one-shot moves the skeleton, then returns cleanly to locomotion ---
	var bone_idx := skeleton.find_bone("upper_arm.R") if skeleton != null else -1
	var pose_moved := false
	var one_shot_returned := false
	var restart_ok := false
	var blend_ok := false
	if skeleton != null and anim != null:
		wrapper.snap_facing(0.0)
		wrapper.play_loop("idle", 0.0)
		_advance(anim, 0.20)
		var idle_thigh := skeleton.get_bone_pose_rotation(skeleton.find_bone("thigh.R"))
		# idle -> run should crossfade, not jump to the pure run pose in one frame
		wrapper.play_loop("run")
		_advance(anim, 0.05)
		var mid_thigh := skeleton.get_bone_pose_rotation(skeleton.find_bone("thigh.R"))
		var cur_after_switch := anim.current_animation
		# reference: pure run pose 0.05s in, starting with no previous animation
		anim.stop()
		anim.play("run", 0.0, 1.0)
		_advance(anim, 0.05)
		var pure_run_thigh := skeleton.get_bone_pose_rotation(skeleton.find_bone("thigh.R"))
		var a_idle_mid := _quat_angle(idle_thigh, mid_thigh)
		var a_mid_pure := _quat_angle(pure_run_thigh, mid_thigh)
		var a_idle_pure := _quat_angle(idle_thigh, pure_run_thigh)
		blend_ok = cur_after_switch == "run" and a_idle_mid > 0.02 and a_mid_pure > 0.02 and a_idle_mid < a_idle_pure and a_mid_pure < a_idle_pure
		print("  blend idle->run @0.05s: angle(mid,idle)=%.4f rad angle(mid,pure_run)=%.4f rad angle(idle,pure_run)=%.4f rad" % [a_idle_mid, a_mid_pure, a_idle_pure])
		if not blend_ok:
			ok = _fail(ok, "idle -> run did not crossfade")

		# one-shot pose change + natural end + clean return to idle loop
		anim.stop()
		wrapper.play_loop("idle", 0.0)
		_advance(anim, 0.20)
		var before := skeleton.get_bone_pose_rotation(bone_idx)
		var dur := wrapper.play_action("mop_combo_3", 1.0)
		_advance(anim, minf(0.12, dur * 0.5))
		var after := skeleton.get_bone_pose_rotation(bone_idx)
		pose_moved = _quat_angle(before, after) > 0.15
		if not pose_moved:
			ok = _fail(ok, "mop_combo_3 did not move upper_arm.R (angle=%.4f rad)" % _quat_angle(before, after))
		_advance(anim, dur + 0.05)
		var ended := not anim.is_playing()
		wrapper.play_loop("idle")
		_advance(anim, 0.05)
		one_shot_returned = ended and anim.current_animation == "idle" and anim.is_playing() and wrapper.get_current_clip() == "idle"
		if not one_shot_returned:
			ok = _fail(ok, "one-shot did not end cleanly and return to idle (playing=%s clip=%s)" % [str(anim.is_playing()), anim.current_animation])

		# rapid re-trigger of the same one-shot restarts from frame 0
		wrapper.play_action("mop_combo_1")
		_advance(anim, 0.12)
		var pos_before := anim.current_animation_position
		wrapper.play_action("mop_combo_1")
		var pos_after := anim.current_animation_position
		_advance(anim, 0.02)
		restart_ok = pos_before > 0.08 and pos_after < 0.01 and anim.is_playing() and anim.current_animation == "mop_combo_1"
		print("  restart mop_combo_1: pos_before=%.3f pos_after=%.3f" % [pos_before, pos_after])
		if not restart_ok:
			ok = _fail(ok, "re-triggering mop_combo_1 did not restart the clip")

	# --- smooth facing + action lock ---
	var facing_eased := false
	var facing_locked := false
	var facing_converged := false
	wrapper.snap_facing(0.0)
	wrapper.face_direction(Vector3(1, 0, 0))
	wrapper.update_facing(0.05, Vector3.ZERO)
	var yaw_mid := wrapper.get_facing_yaw()
	facing_eased = yaw_mid > 0.05 and yaw_mid < PI * 0.5 - 0.05
	for i in 40:
		wrapper.update_facing(0.02, Vector3.ZERO)
	facing_converged = absf(angle_difference(wrapper.get_facing_yaw(), PI * 0.5)) < 0.01 and absf(wrapper.model_root.rotation.y - wrapper.get_facing_yaw()) < 0.0001
	wrapper.snap_facing(0.0)
	wrapper.face_direction(Vector3(0, 0, -1), 0.30)
	if not wrapper.is_facing_locked():
		facing_locked = false
	else:
		var locked_target := wrapper.get_facing_target_yaw()
		# movement during the lock must not steal the facing
		for i in 5:
			wrapper.update_facing(0.02, Vector3(1, 0, 0))
		facing_locked = absf(angle_difference(wrapper.get_facing_target_yaw(), locked_target)) < 0.0001 and absf(angle_difference(locked_target, PI)) < 0.0001
		# after the lock expires (0.30 s total), movement redirects the facing
		for i in 12:
			wrapper.update_facing(0.02, Vector3(1, 0, 0))
		facing_locked = facing_locked and not wrapper.is_facing_locked() and absf(angle_difference(wrapper.get_facing_target_yaw(), PI * 0.5)) < 0.0001
	if not (facing_eased and facing_locked and facing_converged):
		ok = _fail(ok, "facing check failed (eased=%s locked=%s converged=%s)" % [str(facing_eased), str(facing_locked), str(facing_converged)])
	wrapper.snap_facing(0.0)

	# --- hit flash + tint across all 3 meshes, and exact reset ---
	var orig_emission: Array[Color] = []
	var orig_energy: Array[float] = []
	var mats: Array[BaseMaterial3D] = []
	var mats_per_mesh: Array[int] = []
	for node in mesh_instances:
		var mi := node as MeshInstance3D
		var count := 0
		for s in mi.mesh.get_surface_count():
			var m := mi.get_surface_override_material(s) as BaseMaterial3D
			if m == null:
				m = mi.get_active_material(s) as BaseMaterial3D
			if m != null:
				mats.append(m)
				orig_emission.append(m.emission)
				orig_energy.append(m.emission_energy_multiplier)
				count += 1
		mats_per_mesh.append(count)
	var flash_full := true
	var flash_half := true
	var flash_reset := true
	var tint_alpha_ok := true
	var tint_color_ok := true
	var tint_reset := true
	wrapper.reset_tint()
	wrapper.set_hit_flash(1.0)
	var idx := 0
	for node in mesh_instances:
		var mi := node as MeshInstance3D
		for s in mi.mesh.get_surface_count():
			var m := (mi.get_surface_override_material(s) as BaseMaterial3D)
			if m == null:
				continue
			if not (m.emission_energy_multiplier > orig_energy[idx] + 1.0 and not m.emission.is_equal_approx(orig_emission[idx])):
				flash_full = false
			idx += 1
	wrapper.set_hit_flash(0.5)
	idx = 0
	for m in mats:
		var e := m.emission_energy_multiplier
		if not (e > orig_energy[idx] + 0.5 and e < orig_energy[idx] + 2.0):
			flash_half = false
		idx += 1
	wrapper.set_hit_flash(0.0)
	idx = 0
	for m in mats:
		if not m.emission.is_equal_approx(orig_emission[idx]) or absf(m.emission_energy_multiplier - orig_energy[idx]) > 0.0001:
			flash_reset = false
		idx += 1
	wrapper.set_tint(Color.WHITE, 0.5)
	for node in mesh_instances:
		var mi := node as MeshInstance3D
		if absf(mi.transparency - 0.5) > 0.001:
			tint_alpha_ok = false
	wrapper.set_tint(Color(0.5, 0.5, 0.5), 1.0)
	idx = 0
	for m in mats:
		if absf(m.emission.r - 0.5 * orig_emission[idx].r) > 0.01 or absf(m.emission.b - 0.5 * orig_emission[idx].b) > 0.01:
			tint_color_ok = false
		idx += 1
	wrapper.reset_tint()
	idx = 0
	for m in mats:
		if not m.emission.is_equal_approx(orig_emission[idx]) or absf(m.emission_energy_multiplier - orig_energy[idx]) > 0.0001:
			tint_reset = false
		idx += 1
	for node in mesh_instances:
		if absf((node as MeshInstance3D).transparency) > 0.0001:
			tint_reset = false
	if not (flash_full and flash_half and flash_reset):
		ok = _fail(ok, "hit flash check failed (full=%s half=%s reset=%s)" % [str(flash_full), str(flash_half), str(flash_reset)])
	if not (tint_alpha_ok and tint_color_ok and tint_reset):
		ok = _fail(ok, "tint check failed (alpha=%s color=%s reset=%s)" % [str(tint_alpha_ok), str(tint_color_ok), str(tint_reset)])

	print("JANITOR_MODEL_SCENE attached=%s meshes=%d skinned=%d skeleton_bones=%d clips=%d scale=%.3f pose_moved=%s" % [
		str(attached), mesh_instances.size(), skinned_count, bone_count, clips.size(), model_scale, str(pose_moved)])
	print("JANITOR_MODEL_SCENE_MESHES " + ", ".join(mesh_names) + " (surfaces per mesh: %s)" % str(mats_per_mesh))
	print("JANITOR_MODEL_SCENE_MOTION blend=%s oneshot_return=%s restart=%s facing=%s/%s/%s" % [
		str(blend_ok), str(one_shot_returned), str(restart_ok), str(facing_eased), str(facing_locked), str(facing_converged)])
	print("JANITOR_MODEL_SCENE_TINT flash=%s/%s/%s tint=%s/%s/%s shadow_rule=%s" % [
		str(flash_full), str(flash_half), str(flash_reset), str(tint_alpha_ok), str(tint_color_ok), str(tint_reset), str(shadow_y_ok)])
	print("JANITOR_MODEL_SCENE_CLIPS " + ", ".join(clips))
	print("JANITOR_MODEL_SCENE_RESULT " + ("OK" if ok else "FAILED"))
	wrapper.queue_free()
	quit(0 if ok else 1)
