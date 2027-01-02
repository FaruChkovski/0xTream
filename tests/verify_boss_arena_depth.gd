extends SceneTree
## Verifies the v1.0 boss & arena depth slice:
##   - every boss has an arena mechanic and at least one arena-scale ability
##   - phase 2 swaps to its phase2_abilities cycle
##   - cross_charge crosses the expanded arena, hits the player and paints its trail
##   - quad_rain spreads flasks across all four arena quadrants
##   - edge_summon spawns adds from arena-edge telegraphs away from the player
##   - magnet_burst yanks the player across the arena and ends in a shrapnel ring
##   - laser_grid spans arena-wide horizontal + vertical lanes (extra lane in phase 2)
##
##     godot --headless --path . --script res://tests/verify_boss_arena_depth.gd

const DT := 1.0 / 60.0
const BOSS_SCRIPT_PATH := "res://scripts/entities/boss.gd"
const ARENA_ABILITIES: Array[String] = ["cross_charge", "quad_rain", "edge_summon", "magnet_burst", "laser_grid"]
const ALL_ABILITIES: Array[String] = ["slam", "charge", "radial", "summon", "rain", "laser", "pull", "cross_charge", "quad_rain", "edge_summon", "magnet_burst", "laser_grid"]

var _boss_script: GDScript = null
var _errors: int = 0
var _checks: int = 0


class StubConfig:
	var hazard_type: String = "mud"


var _player_script: GDScript = null


func _make_player():
	## Real Janitor subclass so boss.gd typed `player: Janitor` params accept it.
	if _player_script == null:
		var s := GDScript.new()
		s.source_code = "extends \"res://scripts/entities/player.gd\"\nvar damage_taken: float = 0.0\n\nfunc take_damage(amount: float, _opts: Dictionary = {}) -> bool:\n\tdamage_taken += amount\n\treturn false\n"
		var err := s.reload()
		_check(err == OK, "could not compile dynamic StubPlayer (error %d)" % err)
		_player_script = s
	return _player_script.new()


class StubArena:
	var rng := RandomNumberGenerator.new()
	var player = null
	var config := StubConfig.new()
	var is_infinite: bool = false
	var X_MIN: float = -20.02
	var X_MAX: float = 20.02
	var Z_MIN: float = -11.55
	var Z_MAX: float = 11.55
	var telegraphs: Array = []
	var hazards: Array = []
	var warning_lines: Array = []
	var beams: Array = []
	var projectiles: Array = []
	var adds: Array = []
	var rings: int = 0
	var shakes: int = 0

	func clamp_enemy(pos: Vector3, extra: float = 0.0) -> Vector3:
		return Vector3(clampf(pos.x, X_MIN + extra, X_MAX - extra), 0.0, clampf(pos.z, Z_MIN + extra, Z_MAX - extra))

	func clamp_to_arena(pos: Vector3, margin: float = 0.0) -> Vector3:
		return Vector3(clampf(pos.x, X_MIN + margin, X_MAX - margin), 0.0, clampf(pos.z, Z_MIN + margin, Z_MAX - margin))

	func clamp_beam_coord(axis: String, value: float, margin: float = 0.8) -> float:
		if axis == "h":
			return clampf(value, Z_MIN + margin, Z_MAX - margin)
		return clampf(value, X_MIN + margin, X_MAX - margin)

	func is_combat_active() -> bool:
		return true

	func hazard_slow_at(_pos: Vector3) -> float:
		return 1.0

	func spawn_damage_number(_world_pos: Vector3, _amount: float, _color: Color = Color.WHITE, _crit: bool = false, _scale: float = 1.0) -> void:
		pass

	func on_boss_phase_changed(_phase: int) -> void:
		pass

	func spawn_telegraph(pos: Vector3, radius: float, delay: float, effect: String, data: Dictionary = {}, color_override = null) -> void:
		telegraphs.append({"pos": pos, "radius": radius, "delay": delay, "effect": effect, "data": data.duplicate(true)})

	func spawn_warning_line(start_pos: Vector3, dir: Vector3, length: float, width: float, delay: float, _color: Color) -> void:
		warning_lines.append({"start": Vector3(start_pos.x, 0.0, start_pos.z), "dir": dir, "length": length, "width": width, "delay": delay})

	func spawn_beam(orientation: String, coord: float, width: float, telegraph: float, active: float, dmg: float, _color: Color, _owner_name: String = "boss") -> void:
		beams.append({"orientation": orientation, "coord": coord, "width": width, "telegraph": telegraph, "active": active, "dmg": dmg})

	func spawn_hazard(pos: Vector3, radius: float, duration: float, kind: String, texture: String, _color: Color = Color.WHITE, opts: Dictionary = {}) -> void:
		hazards.append({"pos": pos, "radius": radius, "duration": duration, "kind": kind, "texture": texture, "slow": float(opts.get("slow", 1.0))})

	func spawn_enemy_projectile(origin: Vector3, dir: Vector3, spd: float, dmg: float, _color: Color, _radius: float = 0.55) -> void:
		projectiles.append({"origin": origin, "dir": dir, "speed": spd, "damage": dmg})

	func spawn_boss_add(enemy_id: String, pos: Vector3):
		adds.append({"id": enemy_id, "pos": pos})
		return null

	func spawn_ring_fx(_pos: Vector3, _radius: float, _color: Color, _duration: float = 0.32) -> void:
		rings += 1

	func spawn_burst_fx(_pos: Vector3, _color: Color, _size: float = 1.0) -> void:
		pass

	func add_shake(_amount: float) -> void:
		shakes += 1


func _init() -> void:
	call_deferred("_run")


func _check(ok: bool, msg: String) -> void:
	_checks += 1
	if not ok:
		_errors += 1
		push_error("[BOSS_DEPTH_VERIFY] " + msg)


func _run() -> void:
	await process_frame
	var gm: Node = root.get_node("GameManager")
	gm.cli["no-save"] = true
	gm.ng_plus_level = 0
	gm.save_data = gm.DEFAULT_SAVE.duplicate(true)
	_boss_script = load(BOSS_SCRIPT_PATH)
	_check(_boss_script != null, "could not load boss.gd")

	_test_catalog()
	_test_cross_charge()
	_test_phase2_cycle()
	_test_quad_rain()
	_test_edge_summon()
	_test_magnet_burst()
	_test_laser_grid()

	print("[BOSS_DEPTH_VERIFY] %s (checks=%d, errors=%d)" % ["OK" if _errors == 0 else "FAILED", _checks, _errors])
	quit(0 if _errors == 0 else 1)


func _test_catalog() -> void:
	for bid in GameData.BOSSES.keys():
		var b: Dictionary = GameData.BOSSES[bid]
		_check(not str(b.get("arena_mechanic", "")).is_empty(), "%s missing arena_mechanic" % bid)
		var p2: Array = b.get("phase2_abilities", [])
		_check(not p2.is_empty(), "%s missing phase2_abilities" % bid)
		var has_arena := false
		for ab in b.abilities:
			_check(str(ab) in ALL_ABILITIES, "%s unknown base ability %s" % [bid, ab])
			if str(ab) in ARENA_ABILITIES:
				has_arena = true
		for ab in p2:
			_check(str(ab) in ALL_ABILITIES, "%s unknown phase2 ability %s" % [bid, ab])
			if str(ab) in ARENA_ABILITIES:
				has_arena = true
		_check(has_arena, "%s has no arena-scale ability" % bid)
		var trail := str(b.get("charge_trail", ""))
		if not trail.is_empty():
			_check(trail in ["mud", "grease", "oil"], "%s unknown charge_trail %s" % [bid, trail])
	print("[BOSS_DEPTH_VERIFY] catalog: %d bosses covered" % GameData.BOSSES.size())


func _make_boss(arena: StubArena, player, boss_id: String, pos: Vector3):
	arena.player = player
	arena.rng.seed = 12345
	var b = _boss_script.new()
	root.add_child(b)
	b.setup(arena, boss_id, pos, 0.0, 1.0, 1.0)
	b.ability_cd_left = 9999.0
	# finish the 1.1 s intro pop, then park the boss at `pos`
	for i in 80:
		b.ability_cd_left = 9999.0
		b._process(DT)
	b.position = pos
	b.action = "idle"
	b.ability_cd_left = 9999.0
	b.visual.scale = Vector3.ONE
	b.shadow.scale = Vector3.ONE
	return b


func _free_boss(b) -> void:
	root.remove_child(b)
	b.free()


func _test_cross_charge() -> void:
	var arena := StubArena.new()
	var player = _make_player()
	player.position = Vector3(10.0, 0.0, 0.0)
	var b = _make_boss(arena, player, "boss_mud", Vector3.ZERO)
	_check(b.charge_trail == "mud", "boss_mud charge_trail should be mud")
	var dir := Vector3(1.0, 0.0, 0.0)
	b._begin_ability("cross_charge", player, dir)
	_check(b.action == "windup", "cross_charge did not enter windup")
	_check(arena.warning_lines.size() == 1, "cross_charge should telegraph one lane (got %d)" % arena.warning_lines.size())
	var lane_len := float(arena.warning_lines[0]["length"]) if arena.warning_lines.size() > 0 else 0.0
	_check(lane_len > 15.0, "cross_charge lane should span the arena (got %.1f)" % lane_len)
	var guard := 0
	while b.action == "windup" and guard < 180:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(b.action == "charge", "cross_charge windup did not execute into charge (action=%s)" % b.action)
	var start_x: float = b.position.x
	guard = 0
	while b.action == "charge" and guard < 240:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	var travel: float = b.position.x - start_x
	_check(travel > 12.0, "cross_charge should cross most of the arena (travel=%.1f)" % travel)
	_check(b.position.x > arena.X_MAX - 2.0, "cross_charge should end at the far wall (x=%.1f)" % b.position.x)
	_check(player.damage_taken > 0.0, "cross_charge should hit the player standing in the lane")
	_check(arena.hazards.size() >= 3, "boss_mud cross_charge should leave a mud trail (hazards=%d)" % arena.hazards.size())
	var all_mud := true
	for h in arena.hazards:
		if str(h["kind"]) != "mud" or str(h["texture"]) != "mess_mud" or float(h["slow"]) >= 1.0:
			all_mud = false
	_check(all_mud, "boss_mud trail hazards should be slowing mud pools")
	_check(b.action == "recover", "cross_charge should end in recover (action=%s)" % b.action)
	print("[BOSS_DEPTH_VERIFY] cross_charge: lane=%.1f travel=%.1f trail=%d player_dmg=%.1f" % [lane_len, travel, arena.hazards.size(), player.damage_taken])
	_free_boss(b)


func _test_phase2_cycle() -> void:
	for bid in GameData.BOSSES.keys():
		var arena := StubArena.new()
		var player = _make_player()
		player.position = Vector3(4.0, 0.0, 2.0)
		var b = _make_boss(arena, player, bid, Vector3.ZERO)
		var p2: Array = GameData.BOSSES[bid].get("phase2_abilities", [])
		b.hp = b.max_hp * 0.45
		b.take_damage(1.0)
		_check(b.phase == 2, "%s did not enter phase 2" % bid)
		_check(b.abilities == p2, "%s phase 2 abilities did not swap to phase2_abilities" % bid)
		_free_boss(b)
	print("[BOSS_DEPTH_VERIFY] phase2 cycle: all bosses swap phase2_abilities")


func _test_quad_rain() -> void:
	var arena := StubArena.new()
	var player = _make_player()
	player.position = Vector3(3.0, 0.0, 1.0)
	var b = _make_boss(arena, player, "boss_boils", Vector3.ZERO)
	var dir := Vector3(1.0, 0.0, 0.0)
	b._begin_ability("quad_rain", player, dir)
	_check(b._rain_mode == "quad", "quad_rain windup should set rain mode quad")
	var guard := 0
	while b.action == "windup" and guard < 120:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(b.action == "rain", "quad_rain windup did not execute into rain (action=%s)" % b.action)
	guard = 0
	while b.action == "rain" and guard < 600:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	var rains: Array = []
	var quadrants := {}
	var cx: float = (arena.X_MIN + arena.X_MAX) * 0.5
	var cz: float = (arena.Z_MIN + arena.Z_MAX) * 0.5
	var in_bounds := true
	for t in arena.telegraphs:
		if str(t["effect"]) == "rain_acid":
			rains.append(t)
			var p: Vector3 = t["pos"]
			if p.x < arena.X_MIN - 0.01 or p.x > arena.X_MAX + 0.01 or p.z < arena.Z_MIN - 0.01 or p.z > arena.Z_MAX + 0.01:
				in_bounds = false
			var q: int = (1 if p.x >= cx else 0) + (2 if p.z >= cz else 0)
			quadrants[q] = true
	_check(rains.size() == 8, "quad_rain phase 1 should drop 8 acid flasks (got %d)" % rains.size())
	_check(quadrants.size() == 4, "quad_rain should cover all 4 arena quadrants (got %d)" % quadrants.size())
	_check(in_bounds, "quad_rain targets must stay inside the arena bounds")
	_check(b.action == "recover", "quad_rain should end in recover (action=%s)" % b.action)
	print("[BOSS_DEPTH_VERIFY] quad_rain: flasks=%d quadrants=%d" % [rains.size(), quadrants.size()])
	_free_boss(b)


func _test_edge_summon() -> void:
	var arena := StubArena.new()
	var player = _make_player()
	player.position = Vector3(arena.X_MIN + 1.2, 0.0, arena.Z_MIN + 1.2)
	var b = _make_boss(arena, player, "boss_lich", Vector3.ZERO)
	var dir := Vector3(1.0, 0.0, 0.0)
	b._begin_ability("edge_summon", player, dir)
	var tele_count := 0
	var edge_ok := true
	var away_ok := true
	for t in arena.telegraphs:
		if str(t["effect"]) == "visual":
			tele_count += 1
			var p: Vector3 = t["pos"]
			var edge_dist: float = minf(minf(absf(p.x - arena.X_MIN), absf(arena.X_MAX - p.x)), minf(absf(p.z - arena.Z_MIN), absf(arena.Z_MAX - p.z)))
			if edge_dist > 2.6:
				edge_ok = false
			if Vector2(p.x - player.position.x, p.z - player.position.z).length() < 3.2:
				away_ok = false
	_check(tele_count >= 3 and tele_count <= 4, "edge_summon phase 1 should telegraph 3-4 edge points (got %d)" % tele_count)
	_check(edge_ok, "edge_summon telegraphs should sit on the arena edges")
	_check(away_ok, "edge_summon telegraphs should not spawn on top of the player")
	var guard := 0
	while b.action == "windup" and guard < 120:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(arena.adds.size() >= 3, "edge_summon should spawn adds at execute (got %d)" % arena.adds.size())
	for a in arena.adds:
		var ap: Vector3 = a["pos"]
		_check(ap.x >= arena.X_MIN - 0.01 and ap.x <= arena.X_MAX + 0.01 and ap.z >= arena.Z_MIN - 0.01 and ap.z <= arena.Z_MAX + 0.01, "edge_summon add spawned out of bounds")
		_check(str(a["id"]) in GameData.BOSSES["boss_lich"]["summon_pool"], "edge_summon spawned an add outside the summon pool")
	# phase 2 adds two mid-edge points
	var arena2 := StubArena.new()
	var player2 = _make_player()
	player2.position = Vector3(0.0, 0.0, 0.0)
	var b2 = _make_boss(arena2, player2, "boss_lich", Vector3.ZERO)
	b2.phase = 2
	b2._begin_ability("edge_summon", player2, dir)
	var tele2 := 0
	for t in arena2.telegraphs:
		if str(t["effect"]) == "visual":
			tele2 += 1
	_check(tele2 >= 4 and tele2 <= 6, "edge_summon phase 2 should telegraph 4-6 edge points (got %d)" % tele2)
	print("[BOSS_DEPTH_VERIFY] edge_summon: phase1_points=%d adds=%d phase2_points=%d" % [tele_count, arena.adds.size(), tele2])
	_free_boss(b)
	_free_boss(b2)


func _test_magnet_burst() -> void:
	var arena := StubArena.new()
	var player = _make_player()
	player.position = Vector3(12.0, 0.0, 0.0)
	var b = _make_boss(arena, player, "boss_clank", Vector3.ZERO)
	b.phase = 2
	var dir := Vector3(1.0, 0.0, 0.0)
	b._begin_ability("magnet_burst", player, dir)
	_check(arena.warning_lines.size() == 1, "magnet_burst should telegraph the pull lane")
	var guard := 0
	while b.action == "windup" and guard < 120:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(b.action == "pull", "magnet_burst windup did not execute into pull (action=%s)" % b.action)
	var start_x: float = player.position.x
	guard = 0
	while b.action == "pull" and guard < 160:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(start_x - player.position.x > 2.0, "magnet_burst should yank the player toward the boss (moved=%.2f)" % (start_x - player.position.x))
	_check(arena.projectiles.size() == 16, "magnet_burst phase 2 should fire 16 shrapnel projectiles (got %d)" % arena.projectiles.size())
	_check(b.action == "recover", "magnet_burst should recover after the burst (action=%s)" % b.action)
	print("[BOSS_DEPTH_VERIFY] magnet_burst: yank=%.2f shrapnel=%d" % [start_x - player.position.x, arena.projectiles.size()])
	_free_boss(b)


func _test_laser_grid() -> void:
	for phase in [1, 2]:
		var arena := StubArena.new()
		var player = _make_player()
		player.position = Vector3(0.0, 0.0, 0.0)
		var b = _make_boss(arena, player, "boss_lich", Vector3.ZERO)
		b.phase = phase
		var dir := Vector3(1.0, 0.0, 0.0)
		b._begin_ability("laser_grid", player, dir)
		var guard := 0
		while b.action == "windup" and guard < 120:
			b.ability_cd_left = 9999.0
			b._process(DT)
			guard += 1
		var h_count := 0
		var v_count := 0
		var bounds_ok := true
		var tele_ok := true
		for beam in arena.beams:
			if str(beam["orientation"]) == "h":
				h_count += 1
				if float(beam["coord"]) < arena.Z_MIN + 0.5 or float(beam["coord"]) > arena.Z_MAX - 0.5:
					bounds_ok = false
			else:
				v_count += 1
				if float(beam["coord"]) < arena.X_MIN + 0.5 or float(beam["coord"]) > arena.X_MAX - 0.5:
					bounds_ok = false
			if not is_equal_approx(float(beam["telegraph"]), 0.95):
				tele_ok = false
		var want_h: int = 2 if phase == 1 else 3
		_check(h_count == want_h, "laser_grid phase %d should spawn %d horizontal lanes (got %d)" % [phase, want_h, h_count])
		_check(v_count == 4, "laser_grid phase %d should spawn 4 vertical lanes (got %d)" % [phase, v_count])
		_check(bounds_ok, "laser_grid lanes must stay inside the arena")
		_check(tele_ok, "laser_grid beams should telegraph for 0.95 s")
		_check(b.action == "recover", "laser_grid should recover after windup (action=%s)" % b.action)
		print("[BOSS_DEPTH_VERIFY] laser_grid phase%d: h=%d v=%d" % [phase, h_count, v_count])
		_free_boss(b)
