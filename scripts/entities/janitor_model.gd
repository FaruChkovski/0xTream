class_name JanitorModel
extends Node3D
## Direct 3D player model wrapper around the Blender-generated GLB.
##
## The imported GLB (res://assets/models/characters/janitor.glb) already contains:
##   Model (imported scene)
##     JanitorRig
##       Skeleton3D (22 bones) -> Janitor_Body / Janitor_Mop / Janitor_BucketShield
##     AnimationPlayer (14 clips: idle, run, attack, hurt, mop_combo_1..3,
##                      bucket_combo_1..2, mop_spin, bucket_slam, soap_dash, victory, defeat)
##
## This wrapper scales the model to the game's character height and exposes:
##   - locomotion / one-shot playback with real crossfades,
##   - smooth yaw facing (toward movement, or held toward the aim direction during actions),
##   - a damage hit flash + invulnerability blink over every material of the 3 skinned meshes.
##
## The model faces +Z (toward the arena camera) at yaw 0.

const TARGET_HEIGHT := 2.92
const LOOP_CLIPS: Array[String] = ["idle", "run", "victory"]
const LOOP_SPEEDS := {"idle": 0.72, "run": 1.0, "victory": 1.0}
## Crossfade time for idle <-> run / victory switches.
const LOOP_BLEND := 0.10
## Crossfade time for combat one-shots (attack, abilities, hurt).
const ACTION_BLEND := 0.04

## Facing: how fast the model turns (rad/s, exponential ease).
const TURN_SPEED_MOVE := 12.0
const TURN_SPEED_ACTION := 24.0

## Hit flash: the GLB materials are pure-emission (black albedo), so the flash blends their
## emission toward a hot red-white and boosts emission energy.
const HIT_FLASH_EMISSION := Color(1.0, 0.28, 0.20)
const HIT_FLASH_BLEND := 0.85
const HIT_FLASH_ENERGY := 2.2

var skeleton: Skeleton3D
var animation_player: AnimationPlayer
var model_root: Node3D

var _mesh_instances: Array[MeshInstance3D] = []
var _materials: Array[BaseMaterial3D] = []
var _mat_is_emissive: Array[bool] = []
var _mat_orig_albedo: Array[Color] = []
var _mat_orig_emission: Array[Color] = []
var _mat_orig_energy: Array[float] = []
var _setup_done := false
var _current_clip := ""
var _model_scale := 1.0

var _yaw := 0.0
var _target_yaw := 0.0
var _aim_lock := 0.0

var _flash := 0.0
var _tint_color := Color.WHITE
var _tint_alpha := 1.0


func _ready() -> void:
	setup()


func setup() -> void:
	if _setup_done:
		return
	model_root = get_node_or_null("Model") as Node3D
	if model_root == null:
		push_warning("JanitorModel: missing 'Model' child")
		return
	skeleton = _find_first(model_root, "Skeleton3D") as Skeleton3D
	animation_player = _find_first(model_root, "AnimationPlayer") as AnimationPlayer
	if skeleton == null or animation_player == null:
		push_warning("JanitorModel: imported GLB is missing Skeleton3D or AnimationPlayer")
		return
	for clip in animation_player.get_animation_list():
		var anim: Animation = animation_player.get_animation(clip)
		if anim != null:
			anim.loop_mode = Animation.LOOP_LINEAR if LOOP_CLIPS.has(str(clip)) else Animation.LOOP_NONE
	_collect_meshes()
	_model_scale = _compute_model_scale()
	model_root.scale = Vector3.ONE * _model_scale
	_apply_yaw()
	_apply_material_state()
	_setup_done = true
	play_loop("idle", 0.0)


func is_model_ready() -> bool:
	return _setup_done and skeleton != null and animation_player != null


func get_model_scale() -> float:
	return _model_scale


func get_clip_names() -> Array[String]:
	var out: Array[String] = []
	if animation_player != null:
		for clip in animation_player.get_animation_list():
			out.append(str(clip))
	return out


func get_mesh_names() -> Array[String]:
	var out: Array[String] = []
	for mi in _mesh_instances:
		out.append(str(mi.name))
	return out


func has_clip(clip_name: String) -> bool:
	return animation_player != null and animation_player.has_animation(clip_name)


func get_clip_length(clip_name: String) -> float:
	if animation_player == null or not animation_player.has_animation(clip_name):
		return 0.0
	var anim: Animation = animation_player.get_animation(clip_name)
	return anim.length if anim != null else 0.0


func get_current_clip() -> String:
	return _current_clip


# ---------------------------------------------------------------------------
# Animation playback
# ---------------------------------------------------------------------------

func play_loop(clip_name: String, blend: float = LOOP_BLEND) -> void:
	## Crossfades into a looping clip (idle / run / victory). Calling it for the clip that is
	## already looping is a no-op so the loop never restarts mid-cycle.
	if animation_player == null or not animation_player.has_animation(clip_name):
		return
	if _current_clip == clip_name and animation_player.current_animation == clip_name and animation_player.is_playing():
		return
	_current_clip = clip_name
	var speed: float = float(LOOP_SPEEDS.get(clip_name, 1.0))
	animation_player.play(clip_name, blend, speed)


func play_action(clip_name: String, speed: float = 1.0, blend: float = ACTION_BLEND) -> float:
	## Crossfades into a one-shot clip and returns its duration in seconds (scaled by speed).
	## Re-triggering the clip that is currently playing restarts it from frame 0 while blending
	## out of the held pose, so rapid combo spam stays snappy.
	if animation_player == null or not animation_player.has_animation(clip_name):
		return 0.0
	if animation_player.current_animation == clip_name:
		animation_player.stop(true)
	_current_clip = clip_name
	animation_player.play(clip_name, blend, speed)
	return get_clip_length(clip_name) / maxf(speed, 0.01)


# ---------------------------------------------------------------------------
# Facing
# ---------------------------------------------------------------------------

func get_facing_yaw() -> float:
	return _yaw


func get_facing_target_yaw() -> float:
	return _target_yaw


func is_facing_locked() -> bool:
	return _aim_lock > 0.0


func face_direction(direction: Vector3, hold_time: float = 0.0) -> void:
	## Turns toward a planar direction (atan2(x, z), model faces +Z at yaw 0).
	## hold_time > 0 locks facing to this direction for that many seconds (action lock).
	var flat := Vector3(direction.x, 0.0, direction.z)
	if flat.length_squared() < 0.0001:
		return
	_target_yaw = wrapf(atan2(flat.x, flat.z), -PI, PI)
	if hold_time > 0.0:
		_aim_lock = maxf(_aim_lock, hold_time)


func face_yaw(yaw: float, hold_time: float = 0.0) -> void:
	_target_yaw = wrapf(yaw, -PI, PI)
	if hold_time > 0.0:
		_aim_lock = maxf(_aim_lock, hold_time)


func snap_facing(yaw: float) -> void:
	_yaw = wrapf(yaw, -PI, PI)
	_target_yaw = _yaw
	_aim_lock = 0.0
	_apply_yaw()


func update_facing(delta: float, move_dir: Vector3, turn_speed: float = TURN_SPEED_MOVE) -> void:
	## Per-frame facing update. While an action lock is active the target is the aim / dash
	## direction; otherwise the model turns toward `move_dir` (when moving) and keeps its last
	## facing when standing still. Rotation eases exponentially so it never snaps.
	var locked := _aim_lock > 0.0
	if locked:
		_aim_lock = maxf(0.0, _aim_lock - delta)
	else:
		var flat := Vector3(move_dir.x, 0.0, move_dir.z)
		if flat.length_squared() > 0.0025:
			_target_yaw = wrapf(atan2(flat.x, flat.z), -PI, PI)
	var speed := TURN_SPEED_ACTION if locked else turn_speed
	if delta > 0.0:
		_yaw = wrapf(lerp_angle(_yaw, _target_yaw, 1.0 - exp(-speed * delta)), -PI, PI)
		if absf(angle_difference(_yaw, _target_yaw)) < 0.002:
			_yaw = _target_yaw
	_apply_yaw()


func _apply_yaw() -> void:
	if model_root != null:
		model_root.rotation.y = _yaw


# ---------------------------------------------------------------------------
# Hit flash / tint
# ---------------------------------------------------------------------------

func set_tint(color: Color, alpha: float = 1.0) -> void:
	## Multiplies every material's colour by `color` and fades the meshes via `alpha`
	## (1 = opaque, 0 = invisible). Used for the invulnerability blink and the defeat fade.
	var a := clampf(alpha, 0.0, 1.0)
	if _tint_color.is_equal_approx(color) and is_equal_approx(_tint_alpha, a):
		return
	_tint_color = color
	_tint_alpha = a
	_apply_material_state()


func set_hit_flash(strength: float) -> void:
	## 0..1 damage flash: pushes every material of Janitor_Body, Janitor_Mop and
	## Janitor_BucketShield toward a hot red-white glow and boosts emission energy.
	## Passing 0 restores the exact authored material values.
	var s := clampf(strength, 0.0, 1.0)
	if is_equal_approx(s, _flash):
		return
	_flash = s
	_apply_material_state()


func reset_tint() -> void:
	_tint_color = Color.WHITE
	_tint_alpha = 1.0
	_flash = 0.0
	_apply_material_state()


func get_tint_color() -> Color:
	return _tint_color


func get_tint_alpha() -> float:
	return _tint_alpha


func get_hit_flash() -> float:
	return _flash


func _apply_material_state() -> void:
	var f := _flash
	for i in _materials.size():
		var mat: BaseMaterial3D = _materials[i]
		var orig_e: Color = _mat_orig_emission[i]
		var orig_energy: float = _mat_orig_energy[i]
		if _mat_is_emissive[i]:
			var tinted := Color(orig_e.r * _tint_color.r, orig_e.g * _tint_color.g, orig_e.b * _tint_color.b, orig_e.a)
			if f > 0.001:
				mat.emission = tinted.lerp(HIT_FLASH_EMISSION, f * HIT_FLASH_BLEND)
				mat.emission_energy_multiplier = orig_energy + f * HIT_FLASH_ENERGY
			else:
				mat.emission = tinted
				mat.emission_energy_multiplier = orig_energy
		else:
			var orig_a: Color = _mat_orig_albedo[i]
			var tinted_a := Color(orig_a.r * _tint_color.r, orig_a.g * _tint_color.g, orig_a.b * _tint_color.b, orig_a.a)
			if f > 0.001:
				mat.albedo_color = tinted_a.lerp(Color(HIT_FLASH_EMISSION.r, HIT_FLASH_EMISSION.g, HIT_FLASH_EMISSION.b, orig_a.a), f * HIT_FLASH_BLEND)
				mat.emission_enabled = true
				mat.emission = HIT_FLASH_EMISSION
				mat.emission_energy_multiplier = f * HIT_FLASH_ENERGY
			else:
				mat.albedo_color = tinted_a
				mat.emission_enabled = false
				mat.emission = orig_e
				mat.emission_energy_multiplier = orig_energy
	for mi in _mesh_instances:
		mi.transparency = clampf(1.0 - _tint_alpha, 0.0, 1.0)


func _collect_meshes() -> void:
	_mesh_instances.clear()
	_materials.clear()
	_mat_is_emissive.clear()
	_mat_orig_albedo.clear()
	_mat_orig_emission.clear()
	_mat_orig_energy.clear()
	var found: Array[Node] = model_root.find_children("*", "MeshInstance3D", true, false)
	for node in found:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_mesh_instances.append(mi)
		for surf in mi.mesh.get_surface_count():
			var mat := mi.get_active_material(surf)
			if mat is BaseMaterial3D:
				var dup: BaseMaterial3D = (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
				mi.set_surface_override_material(surf, dup)
				_materials.append(dup)
				_mat_is_emissive.append(dup.emission_enabled)
				_mat_orig_albedo.append(dup.albedo_color)
				_mat_orig_emission.append(dup.emission)
				_mat_orig_energy.append(dup.emission_energy_multiplier)


func _compute_model_scale() -> float:
	var max_y := 0.0
	for mi in _mesh_instances:
		var aabb: AABB = mi.get_aabb()
		var local_end := (mi.transform * aabb.end).y
		if local_end > max_y:
			max_y = local_end
	if max_y < 0.2:
		return 1.0
	return TARGET_HEIGHT / max_y


func _find_first(root: Node, type_name: String) -> Node:
	var found: Array[Node] = root.find_children("*", type_name, true, false)
	return found[0] if found.size() > 0 else null
