class_name ArenaBoss
extends Node3D
## Room boss driven by GameData.BOSSES: two phases, telegraphed abilities, add summons.

var arena = null
var boss_id: String = "boss_mud"
var def: Dictionary = {}
var alive: bool = true
var is_boss: bool = true
var phase: int = 1
var max_hp: float = 1000.0
var hp: float = 1000.0
var radius: float = 1.35
var display_height: float = 3.7
var speed: float = 1.3
# Far-approach catch-up so the bigger arena does not add ~15 s of dead walking to every boss fight.
const BOSS_APPROACH_DIST := 7.5
const BOSS_APPROACH_MULT := 2.3
var contact_damage: float = 14.0
var contact_cd: float = 0.9
var damage_scale: float = 1.0
var accent: Color = Color(0.7, 0.5, 0.98)
var hazard_color: Color = Color(0.4, 0.8, 0.3)
var hazard_texture: String = "mess_mud"
var phase2_cd_mult: float = 0.72
var abilities: Array = []
var summon_pool: Array = []
var rain_effect: String = "grease"
var rain_damage: float = 12.0
var rain_hazard: String = "slow"

# 3D model support (optional GLB, Sprite3D fallback)
var model_3d: Node3D = null
var _model_ok: bool = false
var _model_busy: bool = false
var _model_busy_left: float = 0.0
var _model_busy_priority: int = 0
var _model_locked_loop: String = ""
var _model_yaw: float = 0.0
var _model_target_yaw: float = 0.0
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
var phase_glow: MeshInstance3D

var action: String = "intro"
var action_timer: float = 1.1
var ability_cd_left: float = 1.2
var ability_index: int = -1
var current_ability: String = ""
var _time: float = 0.0
var _hit_flash: float = 0.0
var _contact_timer: float = 0.0
var _charge_dir: Vector3 = Vector3.RIGHT
var _charge_hit: bool = false
var _rain_left: int = 0
var _rain_timer: float = 0.0
var _rain_count: int = 8
var _pull_hit: bool = false
var _intro_scale: float = 0.55
var _recover_time: float = 0.5
var _dead_handled: bool = false
var _stagger_left: float = 0.0
# --- arena-scale mechanics (v1.0: cross_charge / quad_rain / edge_summon / magnet_burst / laser_grid)
var charge_trail: String = ""
var arena_mechanic: String = ""
var _charge_speed: float = 14.5
var _charge_trail_timer: float = 0.0
var _charge_leg_length: float = 0.0
var _charge_from_cross: bool = false
var _rain_mode: String = "player"
var _rain_interval: float = 0.23
var _quad_offset: int = 0
var _edge_points: Array = []
var _pull_burst_count: int = 0
var _pull_speed: float = 3.5


func setup(arena_node, id: String, pos: Vector3, hp_override: float, dmg_mult: float, hp_mult: float) -> void:
	arena = arena_node
	boss_id = id
	def = GameData.BOSSES.get(id, GameData.BOSSES["boss_mud"])
	radius = float(def.get("radius", 1.35))
	display_height = float(def.get("height", 3.7)) * 1.45
	speed = float(def.get("speed", 1.3))
	contact_damage = float(def.get("contact_damage", 14.0))
	contact_cd = float(def.get("contact_cd", 0.9))
	phase2_cd_mult = float(def.get("phase2_cd_mult", 0.72))
	abilities = def.get("abilities", ["slam"]).duplicate()
	summon_pool = def.get("summon_pool", ["mudling"]).duplicate()
	rain_effect = str(def.get("rain_effect", "grease"))
	rain_damage = float(def.get("rain_damage", 12.0))
	rain_hazard = str(def.get("rain_hazard", "slow"))
	accent = def.get("accent", Color(0.7, 0.5, 0.98))
	hazard_color = def.get("hazard_color", Color(0.4, 0.8, 0.3))
	charge_trail = str(def.get("charge_trail", ""))
	arena_mechanic = str(def.get("arena_mechanic", ""))
	_charge_speed = 14.5
	_charge_trail_timer = 0.0
	_charge_leg_length = 0.0
	_charge_from_cross = false
	_rain_mode = "player"
	_rain_interval = 0.23
	_quad_offset = 0
	_edge_points.clear()
	_pull_burst_count = 0
	_pull_speed = 3.5
	damage_scale = dmg_mult
	max_hp = (hp_override if hp_override > 0.0 else float(def.get("hp", 1400.0))) * hp_mult
	hp = max_hp
	position = pos
	ability_cd_left = 1.2
	_intro_scale = 0.55

	# --- 3D model support (optional GLB, Sprite3D fallback) ---
	# A GLB in assets/models/characters/ takes over the same `visual` holder the sprite path
	# uses (intro pop / hover / stagger tilt), with a blob shadow underneath. Without a GLB
	# the original Sprite3D pipeline runs unchanged.
	_model_ok = _setup_character_model(display_height)
	if not _model_ok:
		# Standard Sprite3D pipeline (unchanged behavior)
		var info := SpriteFactory.add_character(self, str(def.get("sprite", "boss_mud")), display_height, Color.WHITE, 1.5)
		sprite = info["sprite"]
		visual = info["visual"]
		shadow = info["shadow"]
	visual.scale = Vector3.ONE * _intro_scale
	shadow.scale = Vector3(0.6, 1.0, 0.6)
	_model_prev_pos = position

	phase_glow = SpriteFactory.billboard("fx_glow", Vector2(display_height * 2.1, display_height * 2.1), Color(accent.r, accent.g, accent.b, 0.22), true)
	phase_glow.position.y = display_height * 0.45
	phase_glow.visible = false
	add_child(phase_glow)
	move_child(phase_glow, 0)

	# hazard texture & kind for slam pools
	hazard_texture = _pool_texture()


func _pool_kind() -> String:
	match str(arena.config.hazard_type):
		"mud": return "mud"
		"grease": return "grease"
		"oil": return "oil"
		"acid": return "acid"
		"dust": return "dust"
		"rat_swarm": return "fog"
		"lasers": return "lava"
	return "mud"


func _pool_texture() -> String:
	match _pool_kind():
		"mud": return "mess_mud"
		"grease": return "mess_grease"
		"oil": return "mess_oil"
		"acid": return "mess_acid"
		"dust": return "hazard_dust"
		"fog": return "mess_oil"
		"lava": return "hazard_lava"
	return "mess_mud"


func _model_path_for_boss(id: String) -> String:
	# Lookup order: assets/models/characters/<boss_id>.glb, then <def.sprite>.glb,
	# then the shared optional boss.glb.
	var candidates: Array[String] = [id]
	var sprite_ref := str(def.get("sprite", ""))
	if sprite_ref != "" and sprite_ref != id:
		candidates.append(sprite_ref)
	candidates.append("boss")
	for c in candidates:
		var path := "res://assets/models/characters/%s.glb" % c
		if ResourceLoader.exists(path):
			return path
	return ""


## Builds the model path under the same `visual` holder + blob shadow the sprite path uses.
## Scale math: authored boss GLBs are in metres at the boss's real height (up to 4.05 m);
## the game draws bosses at `display_height` = def.height * 1.45 world units (the Sprite3D
## billboard height at visual.scale == 1.0). model_scale = display_height / raw AABB height.
## The model is centred on XZ with feet at y = 0; the intro pop scales `visual` from 0.55.
func _setup_character_model(target_height: float) -> bool:
	var model_path := _model_path_for_boss(boss_id)
	if model_path == "":
		return false
	var model_scene := load(model_path) as PackedScene
	if model_scene == null:
		push_warning("ArenaBoss(%s): could not load %s, using Sprite3D" % [boss_id, model_path])
		return false
	var source := model_scene.instantiate()
	if not (source is Node3D):
		if source != null:
			source.free()
		push_warning("ArenaBoss(%s): %s root is not a Node3D, using Sprite3D" % [boss_id, model_path])
		return false
	var source_3d := source as Node3D

	shadow = SpriteFactory.make_shadow(target_height * 0.56 * 1.5, target_height * 0.32 * 1.5)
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

	var bounds := _model_bounds(model_3d)
	_model_raw_height = bounds.size.y
	_model_scale = target_height / _model_raw_height if _model_raw_height > 0.05 else 1.0
	var center := bounds.position + bounds.size * 0.5
	var fit := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * _model_scale), Vector3(-center.x * _model_scale, -bounds.position.y * _model_scale, -center.z * _model_scale))
	source_3d.transform = fit * source_3d.transform

	_model_anim = null
	var players := source_3d.find_children("*", "AnimationPlayer", true, false)
	if players.size() > 0:
		_model_anim = players[0] as AnimationPlayer
	_model_clips.clear()
	if _model_anim != null:
		for logical in ["Idle", "Move", "Attack", "Hit", "Intro", "Windup", "Charge", "Summon"]:
			var clip := _resolve_model_clip(logical)
			if clip != "":
				_model_clips[logical] = clip
				var anim := _model_anim.get_animation(clip)
				if anim != null:
					var loops: bool = logical == "Idle" or logical == "Move" or logical == "Charge"
					anim.loop_mode = Animation.LOOP_LINEAR if loops else Animation.LOOP_NONE
	_model_current_clip = ""
	_model_busy = false
	_model_busy_left = 0.0
	_model_busy_priority = 0
	_model_locked_loop = ""
	_model_yaw = 0.0
	_model_target_yaw = 0.0
	_model_play_state("Intro")

	_model_flash_material = _make_model_flash_material()
	_model_flash_on = false
	return true


func _resolve_model_clip(logical: String) -> String:
	## Maps a logical clip name (Idle / Move / Attack / Hit / Intro / Windup / Charge /
	## Summon) to the imported clip name: exact case-insensitive first, then suffix match.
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
	## Union of every mesh AABB transformed into `holder` space (includes nested rig nodes).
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
	mat.albedo_color = Color(1.0, 0.76, 0.68, 0.85)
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


func _model_play_state(logical: String, blend: float = 0.12) -> bool:
	## Plays a state clip once per state change (non-looping clips hold their last frame).
	if _model_anim == null:
		return false
	var clip := str(_model_clips.get(logical, ""))
	if clip == "":
		return false
	if _model_current_clip == clip and _model_anim.current_animation == clip:
		return true
	_model_current_clip = clip
	_model_anim.play(clip, blend)
	return true


func _model_play_action(logical: String, priority: int = 2, speed: float = 1.0, hold: float = 0.0) -> float:
	## One-shot (Attack / Hit / Summon). Higher priority interrupts lower; once the clip (or
	## `hold`, whichever is longer) finishes the state machine resumes Idle/Move/ability clips.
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
	_model_anim.play(clip, 0.06, maxf(speed, 0.01))
	_model_busy = true
	_model_busy_priority = priority
	_model_busy_left = maxf(length / maxf(speed, 0.01), maxf(hold, 0.05))
	return _model_busy_left


## State-driven boss animation: Intro on spawn, Idle/Move while idle, Windup/Summon during
## ability windups, Charge while charging, Attack during rain, Windup during pull and Idle on
## recover. One-shots triggered from combat code (Hit, executed slam/radial/laser Attack,
## Summon) take priority while `_model_busy` is set.
func _model_update_anim(delta: float) -> void:
	if _model_anim == null:
		return
	if _model_busy:
		_model_busy_left -= delta
		if _model_busy_left > 0.0:
			return
		_model_busy = false
		_model_busy_left = 0.0
		_model_busy_priority = 0
	var desired := ""
	if _model_locked_loop != "":
		desired = _model_locked_loop
	else:
		match action:
			"intro": desired = "Intro"
			"idle": desired = "Move" if _model_move_speed > 0.12 else "Idle"
			"windup": desired = "Summon" if current_ability == "summon" else "Windup"
			"charge": desired = "Charge"
			"rain": desired = "Attack"
			"pull": desired = "Windup"
			"recover": desired = "Idle"
	if desired == "":
		return
	var playing := desired
	if not _model_play_state(desired):
		# Graceful degradation when a clip is missing: fall back to Idle (or stay put).
		if desired != "Idle" and _model_play_state("Idle"):
			playing = "Idle"
		else:
			return
	if playing == "Move":
		_model_anim.speed_scale = clampf(_model_move_speed / 1.6, 0.75, 2.0)
	else:
		_model_anim.speed_scale = 1.0


func _scaled(base: float) -> float:
	var damage_amount := base * damage_scale * (1.15 if phase == 2 else 1.0)
	return round(damage_amount) if GameManager.ng_plus_level > 0 else damage_amount


func _process(delta: float) -> void:
	if not alive:
		return
	_time += delta
	_hit_flash = maxf(0.0, _hit_flash - delta)
	_stagger_left = maxf(0.0, _stagger_left - delta)
	_contact_timer = maxf(0.0, _contact_timer - delta)
	if phase_glow:
		phase_glow.visible = phase == 2
		if phase == 2:
			var p := 1.0 + 0.06 * sin(_time * 5.0)
			phase_glow.scale = Vector3(p, p, 1)
	# spawn pop-in / intro
	if action == "intro":
		action_timer -= delta
		var t := clampf(1.0 - action_timer / 1.1, 0.0, 1.0)
		var e := 1.0 - pow(1.0 - t, 3.0)
		var sc := lerpf(_intro_scale, 1.0, e) + sin(t * PI) * 0.06
		visual.scale = Vector3.ONE * sc
		shadow.scale = Vector3.ONE * lerpf(0.6, 1.0, e)
		if action_timer <= 0.0:
			action = "idle"
			ability_cd_left = 0.5
			visual.scale = Vector3.ONE
			shadow.scale = Vector3.ONE
	elif action != "charge" and action != "pull":
		visual.scale = visual.scale.lerp(Vector3.ONE, clampf(delta * 12.0, 0.0, 1.0))

	# tint & bob - model or sprite
	if _model_ok and model_3d != null:
		# 3D model path: `visual` stays the shared holder (intro pop / hover / stagger tilt);
		# the model inside it yaws toward the player (or its charge lane) and plays clips.
		var step := position - _model_prev_pos
		_model_move_speed = Vector2(step.x, step.z).length() / maxf(delta, 0.0001)
		_model_prev_pos = position
		var face_dir := Vector3.ZERO
		if action == "charge" or (action == "windup" and current_ability == "charge"):
			face_dir = _charge_dir
		elif is_instance_valid(arena.player):
			face_dir = arena.player.position - position
		if face_dir.x * face_dir.x + face_dir.z * face_dir.z > 0.0001:
			_model_target_yaw = atan2(face_dir.x, face_dir.z)
		_model_yaw = wrapf(lerp_angle(_model_yaw, _model_target_yaw, clampf(delta * 8.0, 0.0, 1.0)), -PI, PI)
		model_3d.rotation.y = _model_yaw
		# same hover offsets as the sprite path
		var hover := 0.0
		if action == "idle":
			hover = sin(_time * 3.2) * 0.06
		elif action == "windup":
			hover = absf(sin(_time * 18.0)) * 0.05
		visual.position.y = hover
		# Hit flash through a per-instance additive overlay; source materials are never mutated.
		_model_set_flash(_hit_flash > 0.0)
		_model_update_anim(delta)
	else:
		if sprite:
			if _hit_flash > 0.0:
				sprite.modulate = Color(1.8, 1.4, 1.4, 1.0)
			elif phase == 2:
				var pulse := 0.5 + 0.5 * sin(_time * 7.0)
				sprite.modulate = Color(1.12, 0.82 + 0.08 * pulse, 0.82 + 0.08 * pulse, 1.0)
			else:
				sprite.modulate = Color.WHITE
		if visual:
			var hover := 0.0
			if action == "idle":
				hover = sin(_time * 3.2) * 0.06
			elif action == "windup":
				hover = absf(sin(_time * 18.0)) * 0.05
			visual.position.y = hover

	if not arena.is_combat_active():
		return
	if _stagger_left > 0.0:
		visual.rotation.z = lerp(visual.rotation.z, 0.12 if sin(_time * 45.0) >= 0.0 else -0.12, clampf(delta * 18.0, 0.0, 1.0))
		return
	var player: Janitor = arena.player
	if player == null or not player.alive:
		return
	var to_player := player.position - position
	to_player.y = 0.0
	var dist := to_player.length()
	if dist < 0.001:
		to_player = Vector3(1, 0, 0)
		dist = 1.0
	var dir_to_player := to_player / dist

	match action:
		"intro":
			pass
		"idle":
			_update_idle(delta, player, dir_to_player, dist)
		"windup":
			action_timer -= delta
			if action_timer <= 0.0:
				_execute_ability(player, dir_to_player, dist)
		"charge":
			_process_charge(delta, player, dist)
		"rain":
			_process_rain(delta, player)
		"pull":
			_process_pull(delta, player, dist)
		"recover":
			action_timer -= delta
			if action_timer <= 0.0:
				action = "idle"
				ability_cd_left = contact_cd * 0.0 + _base_ability_cd() * (phase2_cd_mult if phase == 2 else 1.0) * arena.rng.randf_range(0.9, 1.12)


func _base_ability_cd() -> float:
	return float(def.get("ability_cd", 1.8))


func _update_idle(delta: float, player: Janitor, dir_to_player: Vector3, dist: float) -> void:
	var spd := speed * (1.22 if phase == 2 else 1.0)
	if dist > radius + 2.3:
		# Expanded arena: close the dead travel time faster when the boss is still far away.
		var far: float = clampf((dist - BOSS_APPROACH_DIST) / 5.0, 0.0, 1.0)
		spd *= 1.0 + (BOSS_APPROACH_MULT - 1.0) * far
		position += dir_to_player * spd * delta
		position = arena.clamp_enemy(position, radius * 0.5)
	if dist < radius + 1.05 and _contact_timer <= 0.0:
		_contact_timer = contact_cd
		player.take_damage(_scaled(contact_damage))
	ability_cd_left -= delta
	if ability_cd_left <= 0.0:
		ability_index = (ability_index + 1) % abilities.size()
		_begin_ability(str(abilities[ability_index]), player, dir_to_player)


func _begin_ability(name: String, player: Janitor, dir_to_player: Vector3) -> void:
	current_ability = name
	action = "windup"
	match name:
		"slam":
			action_timer = 0.92
			var target: Vector3 = arena.clamp_to_arena(player.position)
			var data := {
				"damage": _scaled(22.0), "hazard_kind": _pool_kind(), "hazard_texture": hazard_texture,
				"hazard_color": hazard_color, "hazard_radius": 1.75, "hazard_duration": 6.5,
				"hazard_dps": 4.5, "slow": 0.55, "radius": 2.15,
			}
			arena.spawn_telegraph(target, 2.15, 0.9, "boss_slam", data, Color(1.0, 0.45, 0.3, 0.82))
			AudioManager.play_sfx("warn", 0.85, -3.0, 0.2)
		"charge":
			action_timer = 0.82
			_charge_dir = dir_to_player
			_charge_hit = false
			_charge_speed = 14.5
			_charge_from_cross = false
			_charge_leg_length = 14.0
			arena.spawn_warning_line(position + _charge_dir * 0.4, _charge_dir, 14.0, radius * 1.7, 0.82, Color(accent.r, accent.g, accent.b, 0.62))
			if sprite:
				sprite.flip_h = _charge_dir.x < 0.0
			AudioManager.play_sfx("warn", 1.0, -3.0, 0.2)
		"cross_charge":
			action_timer = 0.86
			_charge_dir = dir_to_player
			_charge_hit = false
			_charge_from_cross = true
			_charge_speed = 22.0
			_charge_leg_length = _distance_to_wall(position, _charge_dir)
			arena.spawn_warning_line(position + _charge_dir * 0.4, _charge_dir, maxf(3.0, _charge_leg_length), radius * 1.85, 0.86, Color(accent.r, accent.g, accent.b, 0.76))
			if sprite:
				sprite.flip_h = _charge_dir.x < 0.0
			AudioManager.play_sfx("warn", 0.9, -2.0, 0.2)
		"radial":
			action_timer = 0.72
			var pdata := {"color": Color(accent.r, accent.g, accent.b, 0.8)}
			arena.spawn_telegraph(position, radius + 1.6, 0.72, "visual", pdata, accent)
			AudioManager.play_sfx("warn", 1.15, -4.0, 0.2)
		"summon":
			action_timer = 0.68
			# model: Summon clip spans windup (0.68 s) + recover (0.5 s) so it is not cut at execute
			_model_play_action("Summon", 2, 1.0, 1.18)
			arena.spawn_telegraph(position, 2.6, 0.68, "visual", {"color": Color(1.0, 0.85, 0.4, 0.6)}, Color(1.0, 0.8, 0.35))
			AudioManager.play_sfx("warn", 0.9, -5.0, 0.2)
		"rain":
			action_timer = 0.42
		"quad_rain":
			action_timer = 0.48
			_rain_mode = "quad"
			arena.spawn_telegraph(position, radius + 1.8, 0.48, "visual", {"color": Color(accent.r, accent.g, accent.b, 0.45)}, accent)
			AudioManager.play_sfx("warn", 0.95, -4.0, 0.2)
		"edge_summon":
			action_timer = 0.78
			_build_edge_points(player)
			_model_play_action("Summon", 2, 1.0, 1.3)
			for ep in _edge_points:
				arena.spawn_telegraph(ep, 1.75, 0.78, "visual", {"color": Color(accent.r, accent.g, accent.b, 0.8), "owner": "boss"}, accent)
			AudioManager.play_sfx("warn", 0.95, -4.0, 0.2)
		"laser":
			action_timer = 0.9
			_spawn_laser_beams()
			AudioManager.play_sfx("warn", 0.75, -2.0, 0.2)
		"laser_grid":
			action_timer = 0.95
			_spawn_laser_grid()
			AudioManager.play_sfx("warn", 0.72, -2.0, 0.2)
		"pull":
			action_timer = 0.62
			_pull_speed = 3.5
			_pull_burst_count = 0
			arena.spawn_warning_line(position, dir_to_player, maxf(2.0, (player.position - position).length()), 1.1, 0.62, Color(accent.r, accent.g, accent.b, 0.5))
			AudioManager.play_sfx("warn", 1.2, -4.0, 0.2)
		"magnet_burst":
			action_timer = 0.7
			_pull_speed = 4.2
			_pull_burst_count = 12 + (4 if phase == 2 else 0)
			_model_play_action("Summon", 2, 1.0, 0.7)
			arena.spawn_warning_line(position, dir_to_player, maxf(2.0, (player.position - position).length()), radius * 1.5, 0.7, Color(accent.r, accent.g, accent.b, 0.58))
			AudioManager.play_sfx("warn", 1.15, -3.0, 0.2)


func _execute_ability(player: Janitor, dir_to_player: Vector3, dist: float) -> void:
	match current_ability:
		"slam":
			action = "recover"
			action_timer = 0.5
			_model_play_action("Attack", 2, 1.0, 0.5)
			arena.add_shake(0.35)
		"charge":
			action = "charge"
			action_timer = 0.5
			_charge_hit = false
			_charge_speed = 14.5
			_charge_from_cross = false
			_charge_dir = dir_to_player if dist > 0.1 else _charge_dir
		"cross_charge":
			action = "charge"
			action_timer = clampf(_charge_leg_length / 22.0, 0.18, 1.08)
			_charge_hit = false
			_charge_trail_timer = 0.0
		"radial":
			var count := 10 + (4 if phase == 2 else 0)
			var offset: float = arena.rng.randf_range(0.0, TAU)
			for i in count:
				var ang: float = offset + TAU * float(i) / float(count)
				var d := Vector3(cos(ang), 0.0, sin(ang))
				arena.spawn_enemy_projectile(position + d * (radius * 0.7) + Vector3(0, 0.75, 0), d, 5.4, _scaled(9.0), accent)
			arena.spawn_ring_fx(position, radius + 1.4, accent, 0.32)
			arena.add_shake(0.2)
			AudioManager.play_sfx("explosion", 1.25, -8.0, 0.1)
			action = "recover"
			action_timer = 0.45
			_model_play_action("Attack", 2, 1.0, 0.45)
		"summon":
			var count := 4 + (2 if phase == 2 else 0)
			for i in count:
				var ang: float = TAU * float(i) / float(count) + arena.rng.randf_range(-0.2, 0.2)
				var p: Vector3 = arena.clamp_enemy(position + Vector3(cos(ang), 0.0, sin(ang)) * (radius + 1.7))
				var eid: String = str(summon_pool[arena.rng.randi_range(0, summon_pool.size() - 1)])
				arena.spawn_boss_add(eid, p)
			arena.spawn_ring_fx(position, radius + 2.1, Color(1.0, 0.8, 0.35), 0.3)
			arena.add_shake(0.15)
			action = "recover"
			action_timer = 0.5
		"edge_summon":
			for ep in _edge_points:
				var eid2: String = str(summon_pool[arena.rng.randi_range(0, summon_pool.size() - 1)])
				arena.spawn_boss_add(eid2, ep)
				arena.spawn_burst_fx(ep + Vector3(0, 0.45, 0), accent, 1.0)
			arena.add_shake(0.22)
			action = "recover"
			action_timer = 0.55
		"rain":
			action = "rain"
			_rain_mode = "player"
			_rain_interval = 0.23
			_quad_offset = 0
			_rain_count = 8 + (3 if phase == 2 else 0)
			_rain_left = _rain_count
			_rain_timer = 0.05
			action_timer = float(_rain_count) * _rain_interval + 0.5
		"quad_rain":
			action = "rain"
			_rain_mode = "quad"
			_rain_interval = 0.15
			_quad_offset = arena.rng.randi_range(0, 3)
			_rain_count = 8 + (4 if phase == 2 else 0)
			_rain_left = _rain_count
			_rain_timer = 0.05
			action_timer = float(_rain_count) * _rain_interval + 0.55
		"laser":
			action = "recover"
			action_timer = 0.58
			_model_play_action("Attack", 2, 1.0, 0.58)
		"laser_grid":
			action = "recover"
			action_timer = 0.62
			_model_play_action("Attack", 2, 1.0, 0.62)
		"pull":
			action = "pull"
			action_timer = 0.8
			_pull_hit = false
			_pull_speed = 3.5
			_pull_burst_count = 0
		"magnet_burst":
			action = "pull"
			action_timer = 0.95
			_pull_hit = false


func _process_charge(delta: float, player: Janitor, dist: float) -> void:
	action_timer -= delta
	var before := position
	position += _charge_dir * _charge_speed * delta
	position = arena.clamp_enemy(position, radius * 0.4)
	if not _charge_hit and (player.position - position).length() <= radius + 1.05:
		_charge_hit = true
		player.take_damage(_scaled(22.0 if not _charge_from_cross else 16.0))
		arena.add_shake(0.22)
	# Arena-scale cross charge: the long dash paints a slow trail behind the boss.
	if _charge_from_cross and charge_trail != "":
		_charge_trail_timer -= delta
		if _charge_trail_timer <= 0.0:
			_charge_trail_timer = 0.17
			var trail_slow := 0.58 if charge_trail != "oil" else 0.62
			arena.spawn_hazard(position, 1.55, 4.2, charge_trail, "mess_%s" % charge_trail, Color.WHITE, {"dps": 0.0, "slow": trail_slow, "owner": "boss"})
	if action_timer <= 0.0 or (position - before).length() < 0.01:
		var was_cross := _charge_from_cross
		action = "recover"
		action_timer = 0.6
		arena.add_shake(0.16)
		arena.spawn_ring_fx(position, radius + 0.8, accent, 0.22)
		if was_cross:
			arena.add_shake(0.24)
			arena.spawn_ring_fx(position, radius + 1.7, accent, 0.3)
		_charge_from_cross = false
		_charge_speed = 14.5


func _process_rain(delta: float, player: Janitor) -> void:
	action_timer -= delta
	_rain_timer -= delta
	if _rain_left > 0 and _rain_timer <= 0.0:
		_rain_timer = _rain_interval
		_rain_left -= 1
		# Mostly target the player, sometimes scatter to cut off escape routes.
		var target := player.position
		if _rain_mode == "quad":
			target = _next_quad_target(player)
		elif arena.rng.randf() < 0.38:
			var ang: float = arena.rng.randf_range(0.0, TAU)
			var r: float = arena.rng.randf_range(1.8, 4.2)
			target += Vector3(cos(ang) * r, 0.0, sin(ang) * r)
		target = arena.clamp_to_arena(target)
		var rad := 1.55
		var data := {"radius": rad, "damage": _scaled(rain_damage)}
		match rain_effect:
			"acid_pool":
				data.merge({"hazard_kind": "acid", "hazard_texture": "mess_acid", "hazard_color": hazard_color, "hazard_radius": 1.45, "hazard_duration": 6.0, "hazard_dps": 5.0, "slow": 0.9}, true)
				arena.spawn_telegraph(target, rad, 0.82, "rain_acid", data, Color(0.62, 0.95, 0.32, 0.85))
			"anvil":
				data.merge({"hazard_kind": "none"}, true)
				arena.spawn_telegraph(target, rad, 0.86, "rain_anvil", data, Color(1.0, 0.8, 0.25, 0.88))
			_:
				data.merge({"hazard_kind": "grease", "hazard_texture": "mess_grease", "hazard_color": Color(0.86, 0.62, 0.22), "hazard_radius": 1.45, "hazard_duration": 5.0, "hazard_dps": 0.0, "slow": 0.58}, true)
				arena.spawn_telegraph(target, rad, 0.82, "rain_grease", data, Color(1.0, 0.66, 0.25, 0.85))
	if action_timer <= 0.0:
		action = "recover"
		action_timer = 0.55


func _process_pull(delta: float, player: Janitor, dist: float) -> void:
	action_timer -= delta
	var to_boss := position - player.position
	to_boss.y = 0.0
	if to_boss.length() > 0.5:
		player.position += to_boss.normalized() * _pull_speed * delta
		player.position = arena.clamp_to_arena(player.position)
	if not _pull_hit and (player.position - position).length() <= radius + 1.15:
		_pull_hit = true
		player.take_damage(_scaled(15.0))
	if action_timer <= 0.0:
		if _pull_burst_count > 0:
			# Scrap Magnet Burst: the yank ends in a shrapnel ring.
			var count := _pull_burst_count
			_pull_burst_count = 0
			var offset: float = arena.rng.randf_range(0.0, TAU)
			for i in count:
				var ang: float = offset + TAU * float(i) / float(count)
				var d := Vector3(cos(ang), 0.0, sin(ang))
				arena.spawn_enemy_projectile(position + d * (radius * 0.7) + Vector3(0, 0.75, 0), d, 5.6, _scaled(8.0), accent)
			arena.spawn_ring_fx(position, radius + 1.4, accent, 0.3)
			arena.add_shake(0.24)
			AudioManager.play_sfx("explosion", 1.25, -8.0, 0.1)
			_model_play_action("Attack", 2, 1.0, 0.45)
			action = "recover"
			action_timer = 0.55
		else:
			action = "recover"
			action_timer = 0.48
			arena.add_shake(0.12)
		_pull_speed = 3.5


func _distance_to_wall(from: Vector3, dir: Vector3) -> float:
	var margin: float = radius * 0.5 + 0.2
	var best := 30.0
	if dir.x > 0.001:
		best = minf(best, (arena.X_MAX - margin - from.x) / dir.x)
	elif dir.x < -0.001:
		best = minf(best, (arena.X_MIN + margin - from.x) / dir.x)
	if dir.z > 0.001:
		best = minf(best, (arena.Z_MAX - margin - from.z) / dir.z)
	elif dir.z < -0.001:
		best = minf(best, (arena.Z_MIN + margin - from.z) / dir.z)
	return maxf(best, 1.5)


func _flat_dist(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


func _build_edge_points(player: Janitor) -> void:
	## Edge summon rings spawn at the arena corners (plus mid-edges in phase 2),
	## mirrored across the arena when the player is standing on one.
	_edge_points.clear()
	var inset := 1.9
	var cx: float = (arena.X_MIN + arena.X_MAX) * 0.5
	var cz: float = (arena.Z_MIN + arena.Z_MAX) * 0.5
	var xs: Array = [arena.X_MIN + inset, arena.X_MAX - inset]
	var zs: Array = [arena.Z_MIN + inset, arena.Z_MAX - inset]
	var candidates: Array = []
	for z in zs:
		for x in xs:
			candidates.append(Vector3(x, 0.0, z))
	if phase == 2:
		candidates.append(Vector3(cx, 0.0, arena.Z_MIN + 1.4))
		candidates.append(Vector3(cx, 0.0, arena.Z_MAX - 1.4))
	var ppos: Vector3 = player.position
	for c in candidates:
		var p: Vector3 = arena.clamp_to_arena(c, 0.9)
		if _flat_dist(p, ppos) < 4.0:
			p = arena.clamp_to_arena(Vector3(2.0 * cx - p.x, 0.0, 2.0 * cz - p.z), 0.9)
		if _flat_dist(p, ppos) < 3.4:
			continue
		var duplicate := false
		for existing in _edge_points:
			if _flat_dist(existing, p) < 2.2:
				duplicate = true
				break
		if not duplicate:
			_edge_points.append(p)
	if _edge_points.is_empty():
		# Fallback: farthest edge point from the player.
		var farthest: Vector3 = candidates[0]
		for c in candidates:
			if _flat_dist(c, ppos) > _flat_dist(farthest, ppos):
				farthest = c
		_edge_points.append(arena.clamp_to_arena(farthest, 0.9))


func _next_quad_target(player: Janitor) -> Vector3:
	## Quadrant rain covers the whole arena in rotation while every third drop hunts the player.
	_quad_offset += 1
	if _quad_offset % 3 == 0:
		var ang: float = arena.rng.randf_range(0.0, TAU)
		var r: float = arena.rng.randf_range(1.6, 3.6)
		return arena.clamp_to_arena(player.position + Vector3(cos(ang) * r, 0.0, sin(ang) * r))
	var q: int = _quad_offset % 4
	var cx: float = (arena.X_MIN + arena.X_MAX) * 0.5
	var cz: float = (arena.Z_MIN + arena.Z_MAX) * 0.5
	var qx: float = cx + (0.5 if (q == 0 or q == 3) else -0.5) * (arena.X_MAX - arena.X_MIN) * 0.5
	var qz: float = cz + (0.5 if q < 2 else -0.5) * (arena.Z_MAX - arena.Z_MIN) * 0.5
	var tx: float = qx + arena.rng.randf_range(-3.4, 3.4)
	var tz: float = qz + arena.rng.randf_range(-2.2, 2.2)
	return arena.clamp_to_arena(Vector3(tx, 0.0, tz), 1.0)


func _spawn_laser_beams() -> void:
	var w := 1.25
	var dmg := _scaled(20.0)
	# Horizontal lines around the player at cast time.
	var pz: float = arena.player.position.z
	var h_offsets: Array = [-1.85, 1.85]
	if phase == 2:
		h_offsets = [-2.35, 0.0, 2.35]
	for off in h_offsets:
		var z: float = arena.clamp_beam_coord("h", pz + float(off))
		arena.spawn_beam("h", z, w, 0.9, 0.55, dmg, accent)
	if phase == 2:
		var px: float = arena.player.position.x
		for off in [-2.25, 2.25]:
			var x: float = arena.clamp_beam_coord("v", px + float(off))
			arena.spawn_beam("v", x, w, 0.9, 0.55, dmg, accent)


func _spawn_laser_grid() -> void:
	## Arena-wide lane grid: 2 (3 in phase 2) horizontal lanes and 4 vertical lanes,
	## leaving wide safe corridors across the 40 x 23 playfield.
	var w := 1.3
	var dmg := _scaled(18.0)
	var zr: float = arena.Z_MAX - arena.Z_MIN
	var xr: float = arena.X_MAX - arena.X_MIN
	var z_lanes: Array = [1.0 / 3.0, 2.0 / 3.0]
	if phase == 2:
		z_lanes = [0.25, 0.5, 0.75]
	var x_lanes: Array = [0.2, 0.4, 0.6, 0.8]
	var jitter_z: float = arena.rng.randf_range(-0.35, 0.35)
	for f in z_lanes:
		var z: float = clampf(arena.Z_MIN + zr * float(f) + jitter_z, arena.Z_MIN + 1.0, arena.Z_MAX - 1.0)
		arena.spawn_beam("h", z, w, 0.95, 0.55, dmg, accent)
	var jitter_x: float = arena.rng.randf_range(-0.5, 0.5)
	for f in x_lanes:
		var x: float = clampf(arena.X_MIN + xr * float(f) + jitter_x, arena.X_MIN + 1.0, arena.X_MAX - 1.0)
		arena.spawn_beam("v", x, w, 0.95, 0.55, dmg, accent)


func take_damage(amount: float, source_pos: Vector3 = Vector3.ZERO, opts: Dictionary = {}) -> float:
	if not alive or amount <= 0.0:
		return 0.0
	hp -= amount
	_hit_flash = 0.14
	_model_play_action("Hit", 3, 1.0, 0.14)
	if amount >= max_hp * 0.012:
		_stagger_left = maxf(_stagger_left, 0.16)
	arena.spawn_damage_number(position + Vector3(0, display_height + 0.25, 0), amount, Color(1.0, 0.92, 0.65), false, 1.15)
	if hp <= 0.0:
		hp = 0.0
		_die()
	elif phase == 1 and hp <= max_hp * (0.6 if GameManager.ng_plus_level > 0 else 0.5):
		_enter_phase2()
	return amount


func _enter_phase2() -> void:
	if phase >= 2 or not alive:
		return
	phase = 2
	_hit_flash = 0.2
	ability_cd_left = minf(ability_cd_left, 0.35)
	var p2: Array = def.get("phase2_abilities", [])
	if not p2.is_empty():
		abilities = p2.duplicate()
		ability_index = -1
	arena.add_shake(0.5)
	arena.spawn_ring_fx(position, radius + 2.6, accent, 0.45)
	arena.on_boss_phase_changed(phase)
	AudioManager.play_sfx("boss_roar", 1.05, 0.0, 0.3)


func _die() -> void:
	if _dead_handled:
		return
	_dead_handled = true
	alive = false
	arena.on_boss_defeated(self)
	queue_free()
