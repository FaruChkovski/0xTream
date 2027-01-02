class_name ArenaEnemy
extends Node3D
## One data-driven enemy. Five archetypes cover every room's roster.

var arena = null
var enemy_id: String = "mudling"
var def: Dictionary = {}
var archetype: String = "chaser"
var alive: bool = true
var elite: bool = false
var is_boss: bool = false
var radius: float = 0.6
var max_hp: float = 30.0
var hp: float = 30.0
var damage: float = 5.0
var speed: float = 2.0
var xp_value: float = 2.0
var gold_value: float = 1.0
var knock_resist: float = 0.0
var display_height: float = 1.4
var summoned_by_boss: bool = false

# 3D model support (optional GLB fallback to Sprite3D)
var model_3d: Node3D = null
var _model_ok: bool = false
var _model_busy: bool = false
var _model_busy_left: float = 0.0
var _model_busy_priority: int = 0
var _model_locked_loop: String = ""
var _model_yaw: float = 0.0
var _model_target_yaw: float = 0.0
var _model_face_lock: float = 0.0
var _model_move_speed: float = 0.0
var _model_prev_pos: Vector3 = Vector3.ZERO
var _model_anim: AnimationPlayer = null
var _model_clips: Dictionary = {}
var _model_current_clip: String = ""
var _model_meshes: Array[MeshInstance3D] = []
var _model_flash_material: StandardMaterial3D = null
var _model_flash_on: bool = false
var _model_scale: float = 1.0
var _model_raw_height: float = 0.0
var sprite: Sprite3D
var visual: Node3D
var shadow: MeshInstance3D
var elite_glow: MeshInstance3D

var _time: float = 0.0
var _spawn_anim: float = 0.28
var _hit_flash: float = 0.0
var _knock_vel: Vector3 = Vector3.ZERO
var _hit_cd: float = 0.0
var _orbit_angle: float = 0.0
var _move_dir: Vector3 = Vector3.ZERO
var _slow_factor: float = 1.0
var _catchup: float = 1.0
# shooter
var _shoot_timer: float = 1.2
var _shoot_windup: float = 0.0
var _strafe_sign: float = 1.0
var _proj_color: Color = Color(0.78, 0.55, 1.0)
var _proj_speed: float = 5.2
# charger
var _charge_state: String = "chase"
var _charge_timer: float = 0.0
var _charge_dir: Vector3 = Vector3.RIGHT
var _charge_cd: float = 0.8
var _charge_hit: bool = false
var _warn_mark: MeshInstance3D = null


func setup(arena_node, type_id: String, is_elite: bool, pos: Vector3, mods: Dictionary = {}) -> void:
	arena = arena_node
	enemy_id = type_id
	def = GameData.ENEMIES.get(type_id, GameData.ENEMIES["mudling"])
	elite = is_elite
	archetype = str(def.get("archetype", "chaser"))
	radius = float(def.get("radius", 0.6))
	display_height = float(def.get("height", 1.4))
	var hp_mult := float(mods.get("hp", 1.0))
	var dmg_mult := float(mods.get("dmg", 1.0))
	speed = float(def.get("speed", 2.0)) * float(mods.get("speed", 1.0))
	damage = float(def.get("damage", 5.0)) * dmg_mult
	xp_value = float(def.get("xp", 2.0)) * float(mods.get("xp", 1.0))
	gold_value = float(def.get("gold", 1.0)) * float(mods.get("gold", 1.0))
	knock_resist = clampf(float(def.get("knock_resist", 0.0)), 0.0, 0.9)
	if elite:
		max_hp = float(def.get("hp", 30.0)) * hp_mult * 2.25
		damage *= 1.35
		xp_value *= 3.0
		gold_value *= 3.0
		radius *= 1.18
		display_height *= 1.18
		speed *= 0.95
	else:
		max_hp = float(def.get("hp", 30.0)) * hp_mult
	if GameManager.ng_plus_level > 0:
		damage = round(damage)
	hp = max_hp

	position = pos
	_orbit_angle = arena.rng.randf_range(0.0, TAU)
	_strafe_sign = 1.0 if arena.rng.randf() < 0.5 else -1.0
	_charge_cd = arena.rng.randf_range(0.9, 1.8)
	_shoot_timer = arena.rng.randf_range(0.8, 1.7)
	_proj_color = def.get("proj_color", Color(0.8, 0.6, 1.0))
	_proj_speed = float(def.get("proj_speed", 5.2))

	var tint: Color = def.get("tint", Color.WHITE)
	if elite:
		tint = tint * Color(1.0, 0.86, 0.55)
	# Stylized diorama scale: characters are larger than their ground footprint.
	display_height *= 1.48
	# --- 3D model support (optional GLB, Sprite3D fallback) ---
	# A GLB in assets/models/characters/ takes over the same `visual` holder that the sprite
	# path uses (spawn pop / bob / tilt), with a blob shadow underneath. Without a GLB the
	# original Sprite3D pipeline runs unchanged.
	_model_ok = _setup_character_model(display_height)
	if not _model_ok:
		# Standard Sprite3D pipeline (unchanged behavior)
		var info := SpriteFactory.add_character(self, str(def.get("sprite", "mudling")), display_height, tint, 1.0)
		sprite = info["sprite"]
		visual = info["visual"]
		shadow = info["shadow"]

	if elite:
		elite_glow = SpriteFactory.billboard("fx_glow", Vector2(display_height * 1.8, display_height * 1.8), Color(1.0, 0.72, 0.25, 0.55), true)
		elite_glow.position.y = display_height * 0.5
		add_child(elite_glow)
		move_child(elite_glow, 0)
		# sparkle crown-ish halo
		var ring := SpriteFactory.billboard("fx_ring", Vector2(display_height * 0.9, display_height * 0.24), Color(1.0, 0.82, 0.35, 0.65), true)
		ring.position.y = 0.06
		add_child(ring)
	visual.scale = Vector3(0.55, 0.55, 0.55)
	if archetype == "shooter" or elite:
		# Slight scale variance for a more organic crowd.
		pass
	else:
		var s: float = arena.rng.randf_range(0.94, 1.06)
		visual.scale = Vector3(0.55 * s, 0.55 * s, 0.55 * s)
	# remember spawn scale factor
	_apply_spawn_scale(0.55)
	_model_prev_pos = position


func _apply_spawn_scale(scale_f: float) -> void:
	if visual == null:
		return
	visual.scale = Vector3.ONE * scale_f


func _process(delta: float) -> void:
	if not alive:
		return
	_time += delta
	# spawn pop-in
	if _spawn_anim > 0.0:
		_spawn_anim -= delta
		var t := clampf(1.0 - _spawn_anim / 0.28, 0.0, 1.0)
		var ease_t := 1.0 - pow(1.0 - t, 3.0)
		_apply_spawn_scale(lerpf(0.55, 1.0, ease_t) + sin(t * PI) * 0.08)
		if _spawn_anim <= 0.0:
			_apply_spawn_scale(1.0)
	if _hit_flash > 0.0:
		_hit_flash -= delta
	# knockback
	if _knock_vel.length_squared() > 0.01:
		position += _knock_vel * delta
		_knock_vel = _knock_vel.move_toward(Vector3.ZERO, 22.0 * delta)
		if _knock_vel.length_squared() <= 0.01:
			_knock_vel = Vector3.ZERO
	position = arena.clamp_enemy(position)

	# visuals
	if _model_ok and model_3d != null:
		# 3D model path: `visual` stays the shared holder (spawn pop / bob / tilt), the model
		# inside it yaws toward movement or its attack target and plays AnimationPlayer clips.
		var step := position - _model_prev_pos
		_model_move_speed = Vector2(step.x, step.z).length() / maxf(delta, 0.0001)
		_model_prev_pos = position
		var moving := Vector3(_move_dir.x, 0.0, _move_dir.z).length_squared() > 0.01
		if _model_face_lock > 0.0:
			_model_face_lock = maxf(0.0, _model_face_lock - delta)
		elif moving:
			_model_target_yaw = atan2(_move_dir.x, _move_dir.z)
		# Smooth yaw (model faces +Z at yaw 0)
		_model_yaw = wrapf(lerp_angle(_model_yaw, _model_target_yaw, clampf(delta * 10.0, 0.0, 1.0)), -PI, PI)
		model_3d.rotation.y = _model_yaw
		# Position y bob / charger windup shake (same formulas as the sprite path)
		var bob_speed := 12.0 if archetype == "swarm" else (8.5 if moving else 3.5)
		var bob_amp := 0.06 if archetype == "swarm" else 0.04
		visual.position.y = sin(_time * bob_speed + _orbit_angle * 3.0) * bob_amp
		if _charge_state == "windup" and archetype == "charger":
			visual.rotation.z = sin(_time * 55.0) * 0.05
		else:
			visual.rotation.z = lerp(visual.rotation.z, 0.0, clampf(delta * 16.0, 0.0, 1.0))
		# Hit flash through a per-instance additive overlay; source materials are never mutated.
		_model_set_flash(_hit_flash > 0.0)
		# Animation state machine: one-shots (Attack / Hit) hold `visual` busy, then locomotion.
		if _model_busy:
			_model_busy_left -= delta
			if _model_busy_left <= 0.0:
				_model_busy = false
				_model_busy_left = 0.0
				_model_busy_priority = 0
		if not _model_busy:
			if _model_locked_loop != "":
				_model_play_loop(_model_locked_loop)
				if _model_anim != null:
					_model_anim.speed_scale = 1.0
			elif moving:
				_model_play_loop("Move")
				if _model_anim != null:
					if _model_clips.has("Move") and _model_move_speed > 0.2:
						_model_anim.speed_scale = clampf(_model_move_speed / 2.2, 0.75, 2.0)
					else:
						_model_anim.speed_scale = 1.0
			else:
				_model_play_loop("Idle")
				if _model_anim != null:
					_model_anim.speed_scale = 1.0
	else:
		if sprite:
			if _hit_flash > 0.0:
				sprite.modulate = Color(1.7, 1.35, 1.35, 1.0)
			else:
				var base_tint: Color = def.get("tint", Color.WHITE)
				sprite.modulate = base_tint * (Color(1.0, 0.86, 0.55) if elite else Color.WHITE)
		var moving := _move_dir.length_squared() > 0.04
		var bob_speed := 12.0 if archetype == "swarm" else (8.5 if moving else 3.5)
		var bob_amp := 0.06 if archetype == "swarm" else 0.04
		visual.position.y = sin(_time * bob_speed + _orbit_angle * 3.0) * bob_amp
		if _charge_state == "windup" and archetype == "charger":
			var shake := sin(_time * 55.0) * 0.05
			visual.rotation.z = shake
		else:
			visual.rotation.z = lerp(visual.rotation.z, 0.0, clampf(delta * 16.0, 0.0, 1.0))

	if not arena.is_combat_active():
		return
	var player: Janitor = arena.player
	if player == null or not player.alive:
		return

	_hit_cd = maxf(0.0, _hit_cd - delta)
	_slow_factor = arena.hazard_slow_at(position)
	var to_player := player.position - position
	to_player.y = 0.0
	var dist := to_player.length()
	if dist < 0.001:
		to_player = Vector3(1, 0, 0)
		dist = 1.0
	var dir_to_player := to_player / dist
	# Enemies stranded off-screen sprint back into the follow view.
	_catchup = arena.enemy_catchup_mult(position, dist) if arena.has_method("enemy_catchup_mult") else 1.0

	match archetype:
		"charger":
			_process_charger(delta, player, dir_to_player, dist)
		"shooter":
			_process_shooter(delta, player, dir_to_player, dist)
		_:
			_process_melee(delta, player, dir_to_player, dist)
	_apply_enemy_separation(delta)


func _apply_enemy_separation(delta: float) -> void:
	if arena == null:
		return
	for other in arena.enemies:
		if other == self or not is_instance_valid(other) or not other.alive:
			continue
		var offset: Vector3 = position - other.position
		offset.y = 0.0
		var distance: float = offset.length()
		var desired: float = (radius + float(other.radius)) * 0.58
		if distance > 0.001 and distance < desired:
			var force: float = (desired - distance) / desired
			position += offset.normalized() * force * 0.72 * delta


func _model_path_for_enemy(id: String) -> String:
	# Lookup order: assets/models/characters/<enemy_id>.glb, then <def.sprite>.glb
	# (e.g. sauce_slinger -> boil_goblin.glb), then the shared optional enemy.glb.
	var candidates: Array[String] = [id]
	var sprite_ref := str(def.get("sprite", ""))
	if sprite_ref != "" and sprite_ref != id:
		candidates.append(sprite_ref)
	candidates.append("enemy")
	for c in candidates:
		var path := "res://assets/models/characters/%s.glb" % c
		if ResourceLoader.exists(path):
			return path
	return ""


## Builds the model path under the same `visual` holder + blob shadow the sprite path uses.
## The model root is scaled so its model-space AABB height equals `target_height` (the
## on-screen height the Sprite3D billboard would reach at visual.scale == 1.0), centred on XZ
## with its feet at y = 0. Returns false (leaving `add_child` state untouched) if no usable GLB.
func _setup_character_model(target_height: float) -> bool:
	var model_path := _model_path_for_enemy(enemy_id)
	if model_path == "":
		return false
	var model_scene := load(model_path) as PackedScene
	if model_scene == null:
		push_warning("ArenaEnemy(%s): could not load %s, using Sprite3D" % [enemy_id, model_path])
		return false
	var source := model_scene.instantiate()
	if not (source is Node3D):
		if source != null:
			source.free()
		push_warning("ArenaEnemy(%s): %s root is not a Node3D, using Sprite3D" % [enemy_id, model_path])
		return false
	var source_3d := source as Node3D

	shadow = SpriteFactory.make_shadow(target_height * 0.56, target_height * 0.32)
	add_child(shadow)
	visual = Node3D.new()
	visual.name = "Visual"
	add_child(visual)
	model_3d = Node3D.new()
	model_3d.name = "CharacterModel"
	visual.add_child(model_3d)
	model_3d.add_child(source_3d)

	_model_meshes.clear()
	for node in model_3d.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi != null and mi.mesh != null:
			_model_meshes.append(mi)
	for mi in _model_meshes:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	# Scale math: authored GLBs are in metres at the character's real height (rat 0.85 m,
	# skeleton 1.55 m, ...). The game draws characters at `display_height` world units
	# (def.height * 1.48, *1.18 for elites; the Sprite3D billboard maps its texture to that
	# height). So model_scale = display_height / raw AABB height. Feet land at y = 0 and the
	# AABB is centred on XZ so yaw rotation spins in place.
	var bounds := _model_bounds(model_3d)
	_model_raw_height = bounds.size.y
	_model_scale = target_height / _model_raw_height if _model_raw_height > 0.05 else 1.0
	var center := bounds.position + bounds.size * 0.5
	var fit := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * _model_scale), Vector3(-center.x * _model_scale, -bounds.position.y * _model_scale, -center.z * _model_scale))
	source_3d.transform = fit * source_3d.transform

	# AnimationPlayer (robust recursive lookup) + clip map with exact / suffix matching.
	_model_anim = null
	var players := source_3d.find_children("*", "AnimationPlayer", true, false)
	if players.size() > 0:
		_model_anim = players[0] as AnimationPlayer
	_model_clips.clear()
	if _model_anim != null:
		for logical in ["Idle", "Move", "Attack", "Hit"]:
			var clip := _resolve_model_clip(logical)
			if clip != "":
				_model_clips[logical] = clip
				var anim := _model_anim.get_animation(clip)
				if anim != null:
					anim.loop_mode = Animation.LOOP_LINEAR if (logical == "Idle" or logical == "Move") else Animation.LOOP_NONE
	_model_current_clip = ""
	_model_busy = false
	_model_busy_left = 0.0
	_model_busy_priority = 0
	_model_locked_loop = ""
	_model_face_lock = 0.0
	_model_yaw = 0.0
	_model_target_yaw = 0.0
	_model_play_loop("Idle", 0.0)

	_model_flash_material = _make_model_flash_material()
	_model_flash_on = false
	return true


func _resolve_model_clip(logical: String) -> String:
	## Maps a logical clip name (Idle / Move / Attack / Hit) to the imported clip name.
	## Exact case-insensitive name first, then suffix match ("Rig|Idle", "Armature/Idle", "Idle_01").
	if _model_anim == null:
		return ""
	var want := logical.to_lower()
	var fallback := ""
	for raw in _model_anim.get_animation_list():
		var clip_name := str(raw)
		var tail := clip_name.get_file().to_lower()
		var bar := tail.rfind("|")
		if bar >= 0:
			tail = tail.substr(bar + 1)
		var colon := tail.rfind(":")
		if colon >= 0:
			tail = tail.substr(colon + 1)
		if tail == want:
			return clip_name
		if fallback == "" and (tail.ends_with(want) or tail.begins_with(want)):
			fallback = clip_name
	return fallback


func _model_bounds(holder: Node3D) -> AABB:
	## Union of every mesh AABB transformed into `holder` space.
	var result := AABB()
	var has_bounds := false
	for node in holder.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		var xf := Transform3D.IDENTITY
		var n: Node = mi
		while n != null and n != holder:
			if n is Node3D:
				xf = (n as Node3D).transform * xf
			n = n.get_parent()
		var box: AABB = xf * mi.get_aabb()
		if not has_bounds:
			result = box
			has_bounds = true
		else:
			result = result.merge(box)
	return result


func _make_model_flash_material() -> StandardMaterial3D:
	## Additive overlay used via GeometryInstance3D.material_overlay during hit flash.
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1.0, 0.74, 0.64, 0.85)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.disable_receive_shadows = true
	return mat


func _model_set_flash(on: bool) -> void:
	if _model_flash_on == on:
		return
	_model_flash_on = on
	var overlay: Material = _model_flash_material if on else null
	for mi in _model_meshes:
		mi.material_overlay = overlay


func _model_face_dir(dir: Vector3, lock_time: float = 0.0) -> void:
	if dir.x * dir.x + dir.z * dir.z < 0.0001:
		return
	_model_target_yaw = atan2(dir.x, dir.z)
	if lock_time > 0.0:
		_model_face_lock = maxf(_model_face_lock, lock_time)


func _model_play_loop(logical: String, blend: float = 0.15) -> void:
	if _model_anim == null:
		return
	var clip := str(_model_clips.get(logical, ""))
	if clip == "" and logical == "Move":
		clip = str(_model_clips.get("Idle", ""))
	if clip == "":
		return
	if _model_current_clip == clip and _model_anim.current_animation == clip and _model_anim.is_playing():
		return
	_model_current_clip = clip
	_model_anim.play(clip, blend)


func _model_play_action(logical: String, priority: int = 2, speed: float = 1.0, hold: float = 0.0) -> float:
	## One-shot (Attack / Hit). Higher priority interrupts lower; the state machine returns to
	## Idle/Move once the clip (or `hold`, whichever is longer) finishes. Missing clips are a
	## silent no-op so enemies without that clip degrade gracefully.
	if _model_anim == null:
		return 0.0
	var clip := str(_model_clips.get(logical, ""))
	if clip == "":
		return 0.0
	if _model_busy and priority < _model_busy_priority:
		return 0.0
	var anim := _model_anim.get_animation(clip)
	var length: float = anim.length if anim != null else 0.0
	if _model_anim.current_animation == clip:
		_model_anim.stop(true)
	_model_current_clip = clip
	_model_anim.speed_scale = 1.0
	_model_anim.play(clip, 0.05, maxf(speed, 0.01))
	_model_busy = true
	_model_busy_priority = priority
	_model_busy_left = maxf(length / maxf(speed, 0.01), maxf(hold, 0.05))
	return _model_busy_left


func _layout_warn_mark() -> void:
	if _warn_mark == null:
		return
	_warn_mark.position = Vector3(_charge_dir.x * 2.25, 0.07, _charge_dir.z * 2.25)
	_warn_mark.rotation = Vector3(-PI * 0.5, atan2(-_charge_dir.z, _charge_dir.x), 0.0)


func _process_melee(delta: float, player: Janitor, dir_to_player: Vector3, dist: float) -> void:
	# Spread into a loose ring around the player instead of stacking on one pixel.
	var slot := player.position + Vector3(cos(_orbit_angle), 0.0, sin(_orbit_angle)) * (radius + 0.55)
	var to_slot := slot - position
	to_slot.y = 0.0
	var move := dir_to_player
	if dist < 3.4 and dist > 0.4:
		var d_slot := to_slot.length()
		if d_slot > 0.25:
			move = (to_slot / d_slot).lerp(dir_to_player, 0.35).normalized()
	var spd := speed * _slow_factor * _catchup
	if dist > radius + 0.35:
		_move_dir = move
		position += move * spd * delta
	else:
		_move_dir = Vector3.ZERO
	# Gentle local separation keeps melee packs readable and prevents exact stacking.
	for other in arena.enemies:
		if other == self or not is_instance_valid(other) or not other.alive:
			continue
		var offset: Vector3 = position - other.position
		offset.y = 0.0
		var sep: float = radius + other.radius
		if offset.length_squared() > 0.001 and offset.length() < sep * 0.72:
			position += offset.normalized() * spd * delta * 0.34
	# contact
	if dist <= radius + 0.78 and _hit_cd <= 0.0:
		_hit_cd = 0.86
		player.take_damage(damage)
		# tiny lunge feedback
		_knock_vel -= dir_to_player * 0.6
		# model: face the target and swing on the contact hit
		_model_face_dir(dir_to_player, 0.22)
		_model_play_action("Attack", 2, 1.0, 0.22)
	elif dist <= radius + 0.78:
		_model_face_dir(dir_to_player)
	if sprite and absf(move.x) > 0.08:
		sprite.flip_h = move.x < 0.0


func _process_shooter(delta: float, player: Janitor, dir_to_player: Vector3, dist: float) -> void:
	var desired := 4.9
	var tangent := Vector3(-dir_to_player.z, 0.0, dir_to_player.x) * _strafe_sign
	var radial := Vector3.ZERO
	if dist > desired + 1.1:
		radial = dir_to_player
	elif dist < desired - 1.3:
		radial = -dir_to_player
	var move := (radial * 1.0 + tangent * 0.45)
	if move.length() > 1.0:
		move = move.normalized()
	_move_dir = move
	position += move * speed * _slow_factor * _catchup * 0.82 * delta
	if sprite:
		sprite.flip_h = dir_to_player.x < 0.0
	_shoot_timer -= delta
	if _shoot_windup > 0.0:
		_shoot_windup -= delta
		_model_face_dir(dir_to_player)
		if _shoot_windup <= 0.0:
			var origin: Vector3 = position + dir_to_player * 0.55 + Vector3(0, 0.55, 0)
			arena.spawn_enemy_projectile(origin, dir_to_player, _proj_speed, damage, _proj_color)
			_hit_flash = 0.12
		return
	if _shoot_timer <= 0.0 and dist < 9.5:
		_shoot_timer = arena.rng.randf_range(2.1, 2.9)
		_shoot_windup = 0.38
		visual.rotation.z = 0.12 if _strafe_sign > 0.0 else -0.12
		# model: Attack clip telegraphs the shot during the 0.38 s windup, facing the player
		_model_face_dir(dir_to_player, 0.45)
		_model_play_action("Attack", 2, 1.0, 0.38)


func _process_charger(delta: float, player: Janitor, dir_to_player: Vector3, dist: float) -> void:
	match _charge_state:
		"chase":
			_charge_cd -= delta
			_move_dir = dir_to_player
			position += dir_to_player * speed * _slow_factor * _catchup * 0.8 * delta
			if sprite:
				sprite.flip_h = dir_to_player.x < 0.0
			if _charge_cd <= 0.0 and dist < 5.2 and dist > 1.2:
				_charge_state = "windup"
				_charge_timer = 0.72
				_charge_dir = dir_to_player
				_charge_hit = false
				_move_dir = Vector3.ZERO
				if sprite:
					sprite.flip_h = _charge_dir.x < 0.0
				if _warn_mark == null:
					_warn_mark = SpriteFactory.ground_strip(Vector2(4.6, 0.62), Color(1.0, 0.25, 0.25, 0.85), true, 0.07)
					add_child(_warn_mark)
				_layout_warn_mark()
				_warn_mark.visible = true
				# model: Attack clip covers the 0.72 s windup, locked toward the charge lane
				_model_face_dir(_charge_dir, 0.72)
				_model_play_action("Attack", 2, 0.85, 0.72)
		"windup":
			_charge_timer -= delta
			# keep aiming during the first half of the windup, then commit
			if _charge_timer > 0.36:
				_charge_dir = dir_to_player
				_model_face_dir(_charge_dir, 0.02)
				if _warn_mark:
					_layout_warn_mark()
			if _warn_mark:
				_warn_mark.transparency = 0.2 + 0.3 * absf(sin(_time * 18.0))
			if _charge_timer <= 0.0:
				_charge_state = "charge"
				_charge_timer = 0.44
				_model_face_dir(_charge_dir, 0.44)
				if _warn_mark:
					_warn_mark.visible = false
		"charge":
			_charge_timer -= delta
			_move_dir = _charge_dir
			position += _charge_dir * 12.5 * maxf(0.55, _slow_factor) * delta
			position = arena.clamp_enemy(position)
			if not _charge_hit and dist <= radius + 1.0:
				_charge_hit = true
				player.take_damage(damage * 1.25)
			if _charge_timer <= 0.0:
				_charge_state = "rest"
				_charge_timer = 0.5
		"rest":
			_charge_timer -= delta
			_move_dir = Vector3.ZERO
			if _charge_timer <= 0.0:
				_charge_state = "chase"
				_charge_cd = arena.rng.randf_range(1.7, 2.6)


func take_damage(amount: float, source_pos: Vector3 = Vector3.ZERO, opts: Dictionary = {}) -> float:
	if not alive or amount <= 0.0:
		return 0.0
	if bool(opts.get("invulnerable", false)):
		return 0.0
	var dmg := amount
	if elite and bool(opts.get("aoe", false)):
		dmg *= 0.92
	hp -= dmg
	_hit_flash = 0.13
	_model_play_action("Hit", 3, 1.0, 0.13)
	var color: Color = opts.get("number_color", Color(1, 1, 1))
	var crit := bool(opts.get("crit", false))
	arena.spawn_damage_number(position + Vector3(0, display_height + 0.15, 0), dmg, color, crit)
	var kb := float(opts.get("knockback", 0.0))
	if kb > 0.0 and source_pos != Vector3.ZERO:
		var d := position - source_pos
		d.y = 0.0
		if d.length() > 0.01:
			_knock_vel += d.normalized() * kb * (1.0 - knock_resist) * (0.75 if elite else 1.0)
	if hp <= 0.0:
		_die()
	return dmg


func _die() -> void:
	if not alive:
		return
	alive = false
	arena.on_enemy_killed(self)
	queue_free()


func heal_full() -> void:
	hp = max_hp
