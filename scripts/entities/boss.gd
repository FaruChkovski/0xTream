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
	damage_scale = dmg_mult
	max_hp = (hp_override if hp_override > 0.0 else float(def.get("hp", 1400.0))) * hp_mult
	hp = max_hp
	position = pos
	ability_cd_left = 1.2
	_intro_scale = 0.55

	var info := SpriteFactory.add_character(self, str(def.get("sprite", "boss_mud")), display_height, Color.WHITE, 1.5)
	sprite = info["sprite"]
	visual = info["visual"]
	shadow = info["shadow"]
	visual.scale = Vector3.ONE * _intro_scale
	shadow.scale = Vector3(0.6, 1.0, 0.6)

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


func _scaled(base: float) -> float:
	return base * damage_scale * (1.15 if phase == 2 else 1.0)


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

	# tint & bob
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
			arena.spawn_warning_line(position + _charge_dir * 0.4, _charge_dir, 14.0, radius * 1.7, 0.82, Color(accent.r, accent.g, accent.b, 0.62))
			if sprite:
				sprite.flip_h = _charge_dir.x < 0.0
			AudioManager.play_sfx("warn", 1.0, -3.0, 0.2)
		"radial":
			action_timer = 0.72
			var pdata := {"color": Color(accent.r, accent.g, accent.b, 0.8)}
			arena.spawn_telegraph(position, radius + 1.6, 0.72, "visual", pdata, accent)
			AudioManager.play_sfx("warn", 1.15, -4.0, 0.2)
		"summon":
			action_timer = 0.68
			arena.spawn_telegraph(position, 2.6, 0.68, "visual", {"color": Color(1.0, 0.85, 0.4, 0.6)}, Color(1.0, 0.8, 0.35))
			AudioManager.play_sfx("warn", 0.9, -5.0, 0.2)
		"rain":
			action_timer = 0.42
		"laser":
			action_timer = 0.9
			_spawn_laser_beams()
			AudioManager.play_sfx("warn", 0.75, -2.0, 0.2)
		"pull":
			action_timer = 0.62
			arena.spawn_warning_line(position, dir_to_player, maxf(2.0, (player.position - position).length()), 1.1, 0.62, Color(accent.r, accent.g, accent.b, 0.5))
			AudioManager.play_sfx("warn", 1.2, -4.0, 0.2)


func _execute_ability(player: Janitor, dir_to_player: Vector3, dist: float) -> void:
	match current_ability:
		"slam":
			action = "recover"
			action_timer = 0.5
			arena.add_shake(0.35)
		"charge":
			action = "charge"
			action_timer = 0.5
			_charge_hit = false
			_charge_dir = dir_to_player if dist > 0.1 else _charge_dir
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
		"rain":
			action = "rain"
			_rain_count = 8 + (3 if phase == 2 else 0)
			_rain_left = _rain_count
			_rain_timer = 0.05
			action_timer = float(_rain_count) * 0.23 + 0.5
		"laser":
			action = "recover"
			action_timer = 0.58
		"pull":
			action = "pull"
			action_timer = 0.8
			_pull_hit = false


func _process_charge(delta: float, player: Janitor, dist: float) -> void:
	action_timer -= delta
	var before := position
	position += _charge_dir * 14.5 * delta
	position = arena.clamp_enemy(position, radius * 0.4)
	if not _charge_hit and (player.position - position).length() <= radius + 1.05:
		_charge_hit = true
		player.take_damage(_scaled(22.0))
		arena.add_shake(0.22)
	if action_timer <= 0.0 or (position - before).length() < 0.01:
		action = "recover"
		action_timer = 0.6
		arena.add_shake(0.16)
		arena.spawn_ring_fx(position, radius + 0.8, accent, 0.22)


func _process_rain(delta: float, player: Janitor) -> void:
	action_timer -= delta
	_rain_timer -= delta
	if _rain_left > 0 and _rain_timer <= 0.0:
		_rain_timer = 0.23
		_rain_left -= 1
		# Mostly target the player, sometimes scatter to cut off escape routes.
		var target := player.position
		if arena.rng.randf() < 0.38:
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
		player.position += to_boss.normalized() * 3.5 * delta
		player.position = arena.clamp_to_arena(player.position)
	if not _pull_hit and (player.position - position).length() <= radius + 1.15:
		_pull_hit = true
		player.take_damage(_scaled(15.0))
	if action_timer <= 0.0:
		action = "recover"
		action_timer = 0.48
		arena.add_shake(0.12)


func _spawn_laser_beams() -> void:
	var w := 1.25
	var dmg := _scaled(20.0)
	# Horizontal lines around the player at cast time.
	var pz: float = arena.player.position.z
	var h_offsets: Array = [-1.85, 1.85]
	if phase == 2:
		h_offsets = [-2.35, 0.0, 2.35]
	for off in h_offsets:
		var z: float = clampf(pz + float(off), arena.Z_MIN + 0.8, arena.Z_MAX - 0.8)
		arena.spawn_beam("h", z, w, 0.9, 0.55, dmg, accent)
	if phase == 2:
		var px: float = arena.player.position.x
		for off in [-2.25, 2.25]:
			var x: float = clampf(px + float(off), arena.X_MIN + 0.8, arena.X_MAX - 0.8)
			arena.spawn_beam("v", x, w, 0.9, 0.55, dmg, accent)


func take_damage(amount: float, source_pos: Vector3 = Vector3.ZERO, opts: Dictionary = {}) -> float:
	if not alive or amount <= 0.0:
		return 0.0
	hp -= amount
	_hit_flash = 0.14
	if amount >= max_hp * 0.012:
		_stagger_left = maxf(_stagger_left, 0.16)
	arena.spawn_damage_number(position + Vector3(0, display_height + 0.25, 0), amount, Color(1.0, 0.92, 0.65), false, 1.15)
	if hp <= 0.0:
		hp = 0.0
		_die()
	elif phase == 1 and hp <= max_hp * 0.5:
		_enter_phase2()
	return amount


func _enter_phase2() -> void:
	if phase >= 2 or not alive:
		return
	phase = 2
	_hit_flash = 0.2
	ability_cd_left = minf(ability_cd_left, 0.35)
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
