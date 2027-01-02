extends SceneTree
## Headless verification for the enemy / boss GLB character models.
##
##   godot --headless --path . --script res://tools/verify_character_models.gd
##
## 1) Scans res://assets/models/characters/*.glb, instantiates each imported scene and prints:
##    root class, AnimationPlayer path, imported clip names + lengths, mesh count, surface /
##    material counts, model-space AABB, raw height, target display height and computed scale.
##    Asserts the required clips exist (Idle/Move/Attack/Hit; +Intro/Windup/Charge/Summon
##    for boss_* models). janitor.glb is the 3D player model and is only reported.
## 2) Functionally exercises ArenaEnemy with the committed skeleton.glb through a stub arena:
##    model holder, scale fit (feet at y=0, XZ centred, fitted height == display_height),
##    spawn pop, Idle -> Move while chasing, yaw facing, Attack on melee contact, Hit on
##    take_damage (overrides Attack, additive overlay flash, clears and returns to Move).
## 3) Exercises the sprite fallback path (when any enemy id has no GLB), the sauce_slinger ->
##    boil_goblin.glb lookup (when boil_goblin.glb is present in assets) and ArenaBoss with the
##    first boss_*.glb present (when a boss GLB is temporarily copied into assets for testing).
## Exits 0 on success, 1 on any failure.

const MODELS_DIR := "res://assets/models/characters"
const ENEMY_LOGICAL_CLIPS := ["Idle", "Move", "Attack", "Hit"]
const BOSS_LOGICAL_CLIPS := ["Idle", "Move", "Attack", "Hit", "Intro", "Windup", "Charge", "Summon"]
const DT := 1.0 / 60.0
const PLAYER_SCRIPT_PATH := "res://scripts/entities/player.gd"
const ENEMY_SCRIPT_PATH := "res://scripts/entities/enemy.gd"
const BOSS_SCRIPT_PATH := "res://scripts/entities/boss.gd"

var _checks: int = 0
var _failed: int = 0
var _enemy_script: GDScript = null
var _boss_script: GDScript = null
var _stub_player_script: GDScript = null


# ---------------------------------------------------------------------------
# Minimal stubs: enough of ArenaController / RoomConfig / Janitor for enemies, bosses
# and their projectiles / telegraphs to run without a full room.
# ---------------------------------------------------------------------------

class StubConfig:
	var hazard_type: String = "mud"


class StubArena:
	var rng := RandomNumberGenerator.new()
	var player = null
	var enemies: Array = []
	var config := StubConfig.new()
	var combat_active: bool = true
	var Z_MIN := -3.55
	var Z_MAX := 4.7
	var X_MIN := -10.2
	var X_MAX := 4.1
	var projectiles: int = 0
	var telegraphs: int = 0
	var adds: int = 0
	var shakes: int = 0

	func clamp_enemy(pos: Vector3, extra: float = 0.0) -> Vector3:
		return Vector3(clampf(pos.x, X_MIN + extra, X_MAX - extra), 0.0, clampf(pos.z, Z_MIN + extra, Z_MAX - extra))

	func clamp_to_arena(pos: Vector3, margin: float = 0.0) -> Vector3:
		return Vector3(clampf(pos.x, X_MIN + margin, X_MAX - margin), 0.0, clampf(pos.z, Z_MIN + margin, Z_MAX - margin))

	func is_combat_active() -> bool:
		return combat_active

	func hazard_slow_at(_pos: Vector3) -> float:
		return 1.0

	func spawn_enemy_projectile(_origin: Vector3, _dir: Vector3, _spd: float, _dmg: float, _color: Color, _radius: float = 0.55) -> void:
		projectiles += 1

	func spawn_damage_number(_world_pos: Vector3, _amount: float, _color: Color = Color.WHITE, _crit: bool = false, _scale: float = 1.0) -> void:
		pass

	func on_enemy_killed(_e) -> void:
		pass

	func on_boss_defeated(_b) -> void:
		pass

	func on_boss_phase_changed(_p: int) -> void:
		pass

	func spawn_telegraph(_pos: Vector3, _radius: float, _delay: float, _effect: String, _data: Dictionary = {}, _color_override = null) -> void:
		telegraphs += 1

	func spawn_warning_line(_start_pos: Vector3, _dir: Vector3, _length: float, _width: float, _delay: float, _color: Color) -> void:
		pass

	func add_shake(_amount: float) -> void:
		shakes += 1

	func spawn_ring_fx(_pos: Vector3, _radius: float, _color: Color, _duration: float = 0.32) -> void:
		pass

	func spawn_boss_add(_enemy_id: String, _pos: Vector3):
		adds += 1
		return null

	func spawn_beam(_orientation: String, _coord: float, _width: float, _telegraph: float, _active: float, _dmg: float, _color: Color, _owner_name: String = "boss") -> void:
		pass


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

func _init() -> void:
	_run()


func _run() -> void:
	# With `--script` a custom SceneTree starts before the project autoloads are registered.
	# Waiting one frame lets AudioManager / GameManager exist so enemy.gd, boss.gd and
	# player.gd compile (they reference autoload singletons). Nothing below statically
	# references those scripts, so this file itself parses without autoloads.
	await process_frame
	print("[verify-models] scanning %s" % MODELS_DIR)
	var files := _list_glbs()
	print("[verify-models] found %d GLB file(s): %s" % [files.size(), ", ".join(files)])
	if not files.has("skeleton.glb"):
		_check(false, "committed skeleton.glb is missing from %s" % MODELS_DIR)
	for file_name in files:
		_inspect_glb(file_name)

	_enemy_script = load(ENEMY_SCRIPT_PATH) as GDScript
	_boss_script = load(BOSS_SCRIPT_PATH) as GDScript
	_check(_enemy_script != null and _enemy_script.can_instantiate(), "could not load/compile %s" % ENEMY_SCRIPT_PATH)
	_check(_boss_script != null and _boss_script.can_instantiate(), "could not load/compile %s" % BOSS_SCRIPT_PATH)
	if _enemy_script != null and _boss_script != null:
		if ResourceLoader.exists(MODELS_DIR + "/skeleton.glb"):
			_test_skeleton_enemy()
		_test_sauce_slinger_lookup()
		_test_sprite_fallback()
		var boss_file := _pick_boss_glb(files)
		if boss_file == "":
			print("[verify-models] skip ArenaBoss functional test (no boss_*.glb in %s; copy a candidate temporarily to test)" % MODELS_DIR)
		else:
			_test_boss(boss_file)

	# Boss ability hooks call AudioManager.play_sfx; stop pooled SFX players so quitting
	# does not warn about a still-playing AudioStreamPlayback at exit.
	var audio := get_root().get_node_or_null("AudioManager")
	if audio != null:
		if audio.has_method("stop_all_sfx"):
			audio.stop_all_sfx()
		# Release the pooled players' streams so headless shutdown reports no leak.
		var sfx_players = audio.get("_sfx_players")
		if sfx_players != null:
			for p in sfx_players:
				if p != null:
					p.stop()
					p.stream = null
		# Let the audio server finish the warning stingers before the tree shuts down
		# (quitting mid-playback otherwise reports an AudioStreamPlayback leak in headless).
		await create_timer(0.9).timeout
		await process_frame
	print("[verify-models] %s (%d checks, %d failed)" % ["OK" if _failed == 0 else "FAIL", _checks, _failed])
	quit(0 if _failed == 0 else 1)


func _make_stub_player():
	## A real Janitor subclass (the typed `player: Janitor` parameters in enemy.gd / boss.gd
	## need one) created at runtime so this script does not have to compile player.gd before
	## autoloads exist. It is never added to the tree, so only take_damage() is ever called.
	if _stub_player_script == null:
		var s := GDScript.new()
		s.source_code = "extends \"%s\"\nvar hits: int = 0\n\nfunc take_damage(_amount: float, _opts: Dictionary = {}) -> bool:\n\thits += 1\n\treturn false\n" % PLAYER_SCRIPT_PATH
		var err := s.reload()
		if err != OK:
			_check(false, "could not compile dynamic StubPlayer (error %d)" % err)
			return null
		_stub_player_script = s
	var player = _stub_player_script.new()
	_check(player != null and player.alive, "StubPlayer could not be instantiated")
	return player


func _check(cond: bool, msg: String) -> bool:
	_checks += 1
	if cond:
		return true
	_failed += 1
	print("[verify-models] FAIL: " + msg)
	return false


func _list_glbs() -> Array[String]:
	var out: Array[String] = []
	var dir := DirAccess.open(MODELS_DIR)
	if dir == null:
		return out
	dir.list_dir_begin()
	var fn := dir.get_next()
	while fn != "":
		if not dir.current_is_dir() and fn.ends_with(".glb"):
			out.append(fn)
		fn = dir.get_next()
	dir.list_dir_end()
	out.sort()
	return out


func _pick_boss_glb(files: Array[String]) -> String:
	if files.has("boss_mud.glb"):
		return "boss_mud.glb"
	for f in files:
		if f.begins_with("boss_") and f.ends_with(".glb"):
			return f
	return ""


func _target_for_stem(stem: String) -> Dictionary:
	## Enemy display height = def.height * 1.48 (x1.18 elite), boss = def.height * 1.45.
	if GameData.ENEMIES.has(stem):
		return {"height": float(GameData.ENEMIES[stem].get("height", 1.4)) * 1.48, "kind": "enemy", "id": stem}
	for id in GameData.ENEMIES:
		if str(GameData.ENEMIES[id].get("sprite", "")) == stem:
			return {"height": float(GameData.ENEMIES[id].get("height", 1.4)) * 1.48, "kind": "enemy", "id": str(id)}
	if GameData.BOSSES.has(stem):
		return {"height": float(GameData.BOSSES[stem].get("height", 3.7)) * 1.45, "kind": "boss", "id": stem}
	for id in GameData.BOSSES:
		if str(GameData.BOSSES[id].get("sprite", "")) == stem:
			return {"height": float(GameData.BOSSES[id].get("height", 3.7)) * 1.45, "kind": "boss", "id": str(id)}
	if stem == "janitor":
		return {"height": 0.0, "kind": "player", "id": stem}
	return {"height": 0.0, "kind": "unknown", "id": stem}


func _resolve_clip(anim: AnimationPlayer, logical: String) -> String:
	## Mirrors the runtime resolver in enemy.gd / boss.gd: exact case-insensitive name first,
	## then suffix match ("Rig|Idle", "Armature/Idle", "Idle_01").
	if anim == null:
		return ""
	var want := logical.to_lower()
	var fallback := ""
	for raw in anim.get_animation_list():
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


func _inspect_glb(file_name: String) -> void:
	var path := "%s/%s" % [MODELS_DIR, file_name]
	var stem := file_name.get_basename()
	var info := _target_for_stem(stem)
	var kind := str(info["kind"])
	var scene := load(path) as PackedScene
	if not _check(scene != null, "%s: failed to load PackedScene" % file_name):
		return
	var inst := scene.instantiate()
	var root3d := inst as Node3D
	if not _check(root3d != null, "%s: root is not a Node3D (%s)" % [file_name, inst.get_class()]):
		inst.free()
		return
	get_root().add_child(inst)

	var anim: AnimationPlayer = null
	var players := root3d.find_children("*", "AnimationPlayer", true, false)
	if players.size() > 0:
		anim = players[0] as AnimationPlayer
	var anim_path := str(root3d.get_path_to(anim)) if anim != null else "(none)"

	var clips: Array[String] = []
	var clip_desc: Array[String] = []
	if anim != null:
		for raw in anim.get_animation_list():
			var clip_name := str(raw)
			var a := anim.get_animation(raw)
			var length := a.length if a != null else 0.0
			clips.append(clip_name)
			clip_desc.append("%s(%.2fs)" % [clip_name, length])

	var meshes: Array[MeshInstance3D] = []
	var surfaces := 0
	var mat_ids: Dictionary = {}
	var bounds := AABB()
	var has_bounds := false
	for node in root3d.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		meshes.append(mi)
		var surf_count := mi.mesh.get_surface_count()
		surfaces += surf_count
		for s in surf_count:
			var mat := mi.get_active_material(s)
			if mat != null:
				mat_ids[mat.get_instance_id()] = true
		var xf := Transform3D.IDENTITY
		var n: Node = mi
		while n != null and n != root3d:
			if n is Node3D:
				xf = (n as Node3D).transform * xf
			n = n.get_parent()
		var box: AABB = xf * mi.get_aabb()
		if not has_bounds:
			bounds = box
			has_bounds = true
		else:
			bounds = bounds.merge(box)

	var raw_height := bounds.size.y
	var target := float(info["height"])
	var model_scale := target / raw_height if (raw_height > 0.05 and target > 0.0) else 0.0
	print("[verify-models] file=%s root=%s anim_path=%s kind=%s(display_id=%s)" % [file_name, root3d.get_class(), anim_path, kind, str(info["id"])])
	print("[verify-models]   clips[%d]: %s" % [clips.size(), ", ".join(clip_desc) if clips.size() > 0 else "(none)"])
	print("[verify-models]   meshes=%d surfaces=%d unique_materials=%d aabb_size=(%.3f, %.3f, %.3f) aabb_min_y=%.3f raw_height=%.3f target_height=%.3f model_scale=%.4f" % [
		meshes.size(), surfaces, mat_ids.size(), bounds.size.x, bounds.size.y, bounds.size.z, bounds.position.y, raw_height, target, model_scale])

	_check(anim != null, "%s: no AnimationPlayer found" % file_name)
	_check(meshes.size() > 0, "%s: no MeshInstance3D with a mesh" % file_name)
	if kind == "enemy" or kind == "boss":
		var required: Array = BOSS_LOGICAL_CLIPS if kind == "boss" else ENEMY_LOGICAL_CLIPS
		for logical in required:
			var resolved := _resolve_clip(anim, str(logical))
			_check(resolved != "", "%s: missing required clip %s (have: %s)" % [file_name, str(logical), ", ".join(clips)])
			if resolved != "" and resolved != str(logical):
				print("[verify-models]   note: %s mapped to imported clip '%s'" % [str(logical), resolved])
		_check(raw_height > 0.1, "%s: raw AABB height %.3f is not plausible" % [file_name, raw_height])
		_check(model_scale > 0.05 and model_scale < 20.0, "%s: computed model scale %.3f is out of range" % [file_name, model_scale])
	elif kind == "player":
		print("[verify-models]   (player model janitor.glb: reported only, enemy/boss clip assertions skipped)")

	get_root().remove_child(inst)
	inst.free()


# ---------------------------------------------------------------------------
# Functional: ArenaEnemy + skeleton.glb (chaser)
# ---------------------------------------------------------------------------

func _test_skeleton_enemy() -> void:
	print("[verify-models] --- functional: ArenaEnemy skeleton (chaser, skeleton.glb) ---")
	var arena := StubArena.new()
	arena.rng.seed = 20260102
	var player = _make_stub_player()
	player.position = Vector3(4.0, 0.0, 0.0)
	arena.player = player
	var e = _enemy_script.new()
	get_root().add_child(e)
	e.setup(arena, "skeleton", false, Vector3.ZERO)

	_check(e._model_ok, "skeleton: _model_ok is false")
	_check(e.model_3d != null and e.model_3d.name == "CharacterModel", "skeleton: CharacterModel holder missing")
	_check(e.visual != null and e.visual.name == "Visual" and e.visual.visible, "skeleton: Visual holder missing/hidden")
	_check(e.sprite == null, "skeleton: Sprite3D should not be created in model mode")
	_check(e.shadow != null and e.shadow.get_parent() == e, "skeleton: blob shadow missing")
	_check(e._model_path_for_enemy("skeleton").ends_with("/skeleton.glb"), "skeleton: unexpected model path %s" % e._model_path_for_enemy("skeleton"))
	_check(e._model_anim != null, "skeleton: AnimationPlayer not cached")
	if not e._model_ok or e._model_anim == null:
		get_root().remove_child(e)
		e.free()
		return

	var idle_clip := str(e._model_clips.get("Idle", ""))
	var move_clip := str(e._model_clips.get("Move", ""))
	var attack_clip := str(e._model_clips.get("Attack", ""))
	var hit_clip := str(e._model_clips.get("Hit", ""))
	print("[verify-models] skeleton clip map: Idle=%s Move=%s Attack=%s Hit=%s" % [idle_clip, move_clip, attack_clip, hit_clip])
	_check(idle_clip != "" and move_clip != "" and attack_clip != "" and hit_clip != "", "skeleton: clip map incomplete")

	# Scale fit: AABB height == display_height, feet at y = 0, centred on XZ.
	var fitted: float = float(e._model_raw_height) * float(e._model_scale)
	_check(absf(fitted - e.display_height) < 0.002, "skeleton: raw*scale %.4f != display_height %.4f" % [fitted, e.display_height])
	var fitted_bounds: AABB = e._model_bounds(e.model_3d)
	_check(absf(fitted_bounds.size.y - e.display_height) < 0.002, "skeleton: fitted AABB height %.4f != display_height %.4f" % [fitted_bounds.size.y, e.display_height])
	_check(absf(fitted_bounds.position.y) < 0.002, "skeleton: feet not at y=0 after fit (min_y=%.4f)" % fitted_bounds.position.y)
	_check(absf(fitted_bounds.position.x + fitted_bounds.size.x * 0.5) < 0.002 and absf(fitted_bounds.position.z + fitted_bounds.size.z * 0.5) < 0.002, "skeleton: model not centred on XZ after fit")
	print("[verify-models] skeleton fit: raw_h=%.4f scale=%.4f display_height=%.4f fitted_h=%.4f bounds_min=(%.3f, %.3f, %.3f)" % [
		e._model_raw_height, e._model_scale, e.display_height, fitted_bounds.size.y, fitted_bounds.position.x, fitted_bounds.position.y, fitted_bounds.position.z])

	# Spawn: Idle loop, spawn pop starts at 0.55.
	_check(e._model_anim.current_animation == idle_clip, "skeleton: expected Idle at spawn, got %s" % e._model_anim.current_animation)
	_check(absf(e.visual.scale.x - 0.55) < 0.001, "skeleton: spawn pop should start at 0.55 (got %.3f)" % e.visual.scale.x)

	# Step 0.4 s: pop completes, chaser moves toward player (+X), Move clip plays, yaw turns to +X.
	for i in 24:
		e._process(DT)
	_check(absf(e.visual.scale.x - 1.0) < 0.001, "skeleton: spawn pop did not finish at 1.0 (scale=%.3f)" % e.visual.scale.x)
	_check(e._move_dir.length() > 0.2, "skeleton: chaser did not move toward player")
	_check(e.position.x > 0.1, "skeleton: chaser position did not advance (x=%.3f)" % e.position.x)
	_check(e._model_anim.current_animation == move_clip, "skeleton: expected Move while chasing, got %s" % e._model_anim.current_animation)
	_check(absf(angle_difference(e.model_3d.rotation.y, PI * 0.5)) < 0.25, "skeleton: yaw not turning toward +X (yaw=%.3f)" % e.model_3d.rotation.y)
	print("[verify-models] skeleton move: pos=(%.2f, %.2f) clip=%s speed_scale=%.2f yaw=%.2f move_speed=%.2f" % [
		e.position.x, e.position.z, e._model_anim.current_animation, e._model_anim.speed_scale, e.model_3d.rotation.y, e._model_move_speed])

	# Attack on melee contact.
	player.position = e.position + Vector3(e.radius + 0.5, 0.0, 0.0)
	var hits_before: int = int(player.hits)
	e._process(DT)
	_check(player.hits == hits_before + 1, "skeleton: melee contact did not damage the player")
	_check(e._model_busy and e._model_current_clip == attack_clip and e._model_anim.current_animation == attack_clip, "skeleton: Attack not triggered on contact (busy=%s current=%s)" % [str(e._model_busy), e._model_anim.current_animation])
	_check(e._model_busy_priority == 2, "skeleton: Attack priority should be 2 (got %d)" % e._model_busy_priority)
	print("[verify-models] skeleton attack: clip=%s busy_left=%.2f prio=%d player_hits=%d" % [
		e._model_anim.current_animation, e._model_busy_left, e._model_busy_priority, player.hits])

	# Hit on damage: higher priority interrupts Attack, overlay flash applied to every mesh.
	e.take_damage(1.0, Vector3.ZERO, {})
	_check(e._model_anim.current_animation == hit_clip and e._model_current_clip == hit_clip, "skeleton: Hit clip not triggered on take_damage (got %s)" % e._model_anim.current_animation)
	_check(e._model_busy and e._model_busy_priority == 3, "skeleton: Hit should set busy priority 3")
	e._process(DT)
	var overlay_on: bool = e._model_meshes.size() > 0
	for mi in e._model_meshes:
		if mi.material_overlay == null:
			overlay_on = false
	_check(overlay_on and e._model_flash_on, "skeleton: hit flash overlay not applied to all %d meshes" % e._model_meshes.size())
	var overrides_untouched := true
	for mi in e._model_meshes:
		if mi.material_override != null:
			overrides_untouched = false
	_check(overrides_untouched, "skeleton: material_override should stay null (source materials untouched)")

	# Move away, let Hit finish: overlay clears and locomotion resumes with Move.
	player.position = e.position + Vector3(0.0, 0.0, 6.0)
	var hit_len: float = e._model_anim.get_animation(hit_clip).length
	var steps := int(ceil((maxf(hit_len, 0.13) + 0.3) / DT))
	for i in steps:
		e._process(DT)
	var overlay_off := true
	for mi in e._model_meshes:
		if mi.material_overlay != null:
			overlay_off = false
	_check(overlay_off and not e._model_flash_on, "skeleton: hit flash overlay not cleared after flash")
	_check(not e._model_busy, "skeleton: busy did not clear after Hit (left=%.3f)" % e._model_busy_left)
	_check(e._model_anim.current_animation == move_clip, "skeleton: did not return to Move after Hit (got %s)" % e._model_anim.current_animation)
	print("[verify-models] skeleton hit: clip=%s len=%.2fs flash_on=%s -> cleared=%s returned=%s" % [
		hit_clip, hit_len, str(overlay_on), str(overlay_off), e._model_anim.current_animation])

	# Elite variant: display_height x1.18, still fits, elite glow stays.
	var e2 = _enemy_script.new()
	get_root().add_child(e2)
	e2.setup(arena, "skeleton", true, Vector3.ZERO)
	var expected_elite := 1.55 * 1.18 * 1.48
	_check(e2._model_ok and e2.elite_glow != null, "elite skeleton: model or elite glow missing")
	_check(absf(e2.display_height - expected_elite) < 0.001, "elite skeleton: display_height %.4f != %.4f" % [e2.display_height, expected_elite])
	_check(absf(e2._model_raw_height * e2._model_scale - e2.display_height) < 0.002, "elite skeleton: scale fit mismatch")
	print("[verify-models] elite skeleton: display_height=%.4f scale=%.4f fitted=%.4f glow=%s" % [
		e2.display_height, e2._model_scale, e2._model_raw_height * e2._model_scale, str(e2.elite_glow != null)])
	get_root().remove_child(e2)
	e2.free()

	# Graceful degradation: a model whose GLB lacks Move / Attack / Hit must not error.
	e._model_busy = false
	e._model_busy_left = 0.0
	e._model_busy_priority = 0
	e._model_clips.erase("Move")
	e._model_clips.erase("Attack")
	e._model_clips.erase("Hit")
	e._move_dir = Vector3(1.0, 0.0, 0.0)
	e._process(DT)
	_check(e._model_anim.current_animation == idle_clip, "skeleton: missing Move clip should fall back to Idle, got %s" % e._model_anim.current_animation)
	_check(e._model_play_action("Attack", 2) == 0.0 and e._model_play_action("Hit", 3) == 0.0 and not e._model_busy, "skeleton: missing Attack/Hit clips should be silent no-ops")
	print("[verify-models] missing-clip fallback: Move->%s Attack/Hit->no-op busy=%s" % [e._model_anim.current_animation, str(e._model_busy)])

	get_root().remove_child(e)
	e.free()
	player.free()


# ---------------------------------------------------------------------------
# Functional: sauce_slinger -> boil_goblin.glb lookup (only when boil_goblin.glb is present)
# ---------------------------------------------------------------------------

func _test_sauce_slinger_lookup() -> void:
	if not ResourceLoader.exists(MODELS_DIR + "/boil_goblin.glb"):
		print("[verify-models] skip sauce_slinger -> boil_goblin lookup (boil_goblin.glb not in %s)" % MODELS_DIR)
		return
	print("[verify-models] --- functional: ArenaEnemy sauce_slinger (shooter -> boil_goblin.glb) ---")
	var arena := StubArena.new()
	arena.rng.seed = 99
	var player = _make_stub_player()
	player.position = Vector3(4.0, 0.0, 0.0)
	arena.player = player
	var e = _enemy_script.new()
	get_root().add_child(e)
	e.setup(arena, "sauce_slinger", false, Vector3.ZERO)
	var resolved_path: String = str(e._model_path_for_enemy("sauce_slinger"))
	_check(e._model_ok and e.model_3d != null, "sauce_slinger: model not loaded")
	_check(resolved_path.ends_with("/boil_goblin.glb"), "sauce_slinger: expected boil_goblin.glb fallback, got %s" % resolved_path)
	if not e._model_ok:
		get_root().remove_child(e)
		e.free()
		return
	_check(absf(e._model_raw_height * e._model_scale - e.display_height) < 0.002, "sauce_slinger: fit mismatch (display_height=%.4f)" % e.display_height)
	var attack_clip := str(e._model_clips.get("Attack", ""))
	# Force the shot windup: Attack clip should telegraph it and face the player.
	e._shoot_timer = 0.0
	e._process(DT)
	_check(e._shoot_windup > 0.0, "sauce_slinger: shot windup did not start")
	_check(e._model_current_clip == attack_clip and e._model_busy and e._model_anim.current_animation == attack_clip, "sauce_slinger: Attack not triggered on shot windup (got %s)" % e._model_anim.current_animation)
	for i in 30:
		e._process(DT)
	_check(arena.projectiles >= 1, "sauce_slinger: projectile not fired after windup")
	print("[verify-models] sauce_slinger: path=%s clip=%s windup=%.2fs projectiles=%d display_height=%.4f scale=%.4f" % [
		resolved_path, attack_clip, e._shoot_windup, arena.projectiles, e.display_height, e._model_scale])
	get_root().remove_child(e)
	e.free()
	player.free()


# ---------------------------------------------------------------------------
# Functional: sprite fallback (only when some enemy id has no GLB candidates)
# ---------------------------------------------------------------------------

func _test_sprite_fallback() -> void:
	var fallback_id := ""
	for id in GameData.ENEMIES:
		var spr := str(GameData.ENEMIES[id].get("sprite", str(id)))
		var blocked := ResourceLoader.exists("%s/%s.glb" % [MODELS_DIR, str(id)]) or ResourceLoader.exists("%s/%s.glb" % [MODELS_DIR, spr]) or ResourceLoader.exists(MODELS_DIR + "/enemy.glb")
		if not blocked:
			fallback_id = str(id)
			break
	if fallback_id == "":
		print("[verify-models] skip sprite fallback test (every enemy id currently has a GLB candidate)")
		return
	print("[verify-models] --- functional: sprite fallback (enemy id=%s) ---" % fallback_id)
	var arena := StubArena.new()
	arena.rng.seed = 5
	var player = _make_stub_player()
	player.position = Vector3(4.0, 0.0, 0.0)
	arena.player = player
	var e = _enemy_script.new()
	get_root().add_child(e)
	e.setup(arena, fallback_id, false, Vector3.ZERO)
	_check(not e._model_ok and e.model_3d == null and e._model_anim == null, "%s: expected sprite path (no model)" % fallback_id)
	_check(e.sprite != null and e.visual != null and e.shadow != null, "%s: sprite path nodes missing" % fallback_id)
	if e.sprite == null or e.visual == null:
		get_root().remove_child(e)
		e.free()
		return
	_check(e.sprite.get_parent() == e.visual, "%s: sprite should be parented to visual" % fallback_id)
	var tex_h := float(e.sprite.texture.get_height()) if e.sprite.texture != null else 0.0
	_check(tex_h > 0.0 and absf(e.sprite.pixel_size * tex_h - e.display_height) < 0.01, "%s: sprite billboard height %.3f != display_height %.3f" % [fallback_id, e.sprite.pixel_size * tex_h, e.display_height])
	for i in 24:
		e._process(DT)
	_check(absf(e.visual.scale.x - 1.0) < 0.001, "%s: sprite spawn pop did not finish at 1.0 (scale=%.3f)" % [fallback_id, e.visual.scale.x])
	_check(e._move_dir.x > 0.2 and e.position.x > 0.05, "%s: sprite chaser did not advance toward +X" % fallback_id)
	# Swap the player to the left so flip_h flips.
	player.position = e.position + Vector3(-3.0, 0.0, 0.0)
	for i in 6:
		e._process(DT)
	_check(e.sprite.flip_h, "%s: sprite flip_h did not mirror when moving left" % fallback_id)
	# Hit flash on the sprite path stays a modulate tint; no model hooks fire.
	e.take_damage(1.0, Vector3.ZERO, {})
	e._process(DT)
	_check(e._hit_flash > 0.0 and e.sprite.modulate.r > 1.2 and not e._model_busy, "%s: sprite hit flash modulate not applied (modulate=%s)" % [fallback_id, str(e.sprite.modulate)])
	print("[verify-models] sprite fallback: id=%s sprite_height=%.3f scale=%.2f flip_h=%s modulate=%s" % [
		fallback_id, e.sprite.pixel_size * tex_h, e.visual.scale.x, str(e.sprite.flip_h), str(e.sprite.modulate)])
	get_root().remove_child(e)
	e.free()
	player.free()


# ---------------------------------------------------------------------------
# Functional: ArenaBoss + first boss_*.glb present (temporarily copied into assets)
# ---------------------------------------------------------------------------

func _test_boss(boss_file: String) -> void:
	var boss_id := boss_file.get_basename()
	print("[verify-models] --- functional: ArenaBoss %s (%s) ---" % [boss_id, boss_file])
	var arena := StubArena.new()
	arena.rng.seed = 4242
	arena.config.hazard_type = "mud"
	var player = _make_stub_player()
	player.position = Vector3(5.0, 0.0, 4.0)
	arena.player = player
	var b = _boss_script.new()
	get_root().add_child(b)
	b.setup(arena, boss_id, Vector3.ZERO, 0.0, 1.0, 1.0)

	_check(b._model_ok, "%s: boss model not loaded" % boss_id)
	_check(b.model_3d != null and b.visual != null and b.shadow != null, "%s: model/visual/shadow nodes missing" % boss_id)
	_check(b.sprite == null, "%s: Sprite3D should not be created in model mode" % boss_id)
	_check(b._model_anim != null, "%s: AnimationPlayer not found" % boss_id)
	if not b._model_ok or b._model_anim == null:
		get_root().remove_child(b)
		b.free()
		return
	var resolved_path: String = str(b._model_path_for_boss(boss_id))
	_check(resolved_path.ends_with("/" + boss_file), "%s: unexpected boss model path %s" % [boss_id, resolved_path])
	var clips := {}
	for logical in BOSS_LOGICAL_CLIPS:
		clips[logical] = str(b._model_clips.get(logical, ""))
		_check(str(clips[logical]) != "", "%s: clip map missing %s" % [boss_id, logical])
	print("[verify-models] %s clip map: %s" % [boss_id, str(clips)])

	# Scale fit + intro pop start.
	var fitted: float = float(b._model_raw_height) * float(b._model_scale)
	_check(absf(fitted - b.display_height) < 0.002, "%s: raw*scale %.4f != display_height %.4f" % [boss_id, fitted, b.display_height])
	var bounds: AABB = b._model_bounds(b.model_3d)
	_check(absf(bounds.size.y - b.display_height) < 0.002 and absf(bounds.position.y) < 0.002, "%s: fitted bounds wrong (h=%.4f min_y=%.4f)" % [boss_id, bounds.size.y, bounds.position.y])
	_check(absf(b.visual.scale.x - 0.55) < 0.001 and absf(b.shadow.scale.x - 0.6) < 0.001, "%s: intro pop start scales wrong (visual=%.3f shadow=%.3f)" % [boss_id, b.visual.scale.x, b.shadow.scale.x])
	_check(b.action == "intro" and b._model_anim.current_animation == clips["Intro"], "%s: expected Intro clip at spawn, got %s (action=%s)" % [boss_id, b._model_anim.current_animation, b.action])
	print("[verify-models] %s fit: raw_h=%.4f scale=%.4f display_height=%.4f intro_clip=%s" % [boss_id, b._model_raw_height, b._model_scale, b.display_height, clips["Intro"]])

	# Intro pop over 1.1 s.
	for i in 36:
		b._process(DT)
	_check(b.action == "intro" and b.visual.scale.x > 0.6 and b.visual.scale.x < 1.05, "%s: intro pop not in progress (action=%s scale=%.3f)" % [boss_id, b.action, b.visual.scale.x])
	_check(b._model_anim.current_animation == clips["Intro"], "%s: Intro clip interrupted early (%s)" % [boss_id, b._model_anim.current_animation])
	for i in 36:
		b._process(DT)
	_check(b.action == "idle", "%s: intro did not finish into idle (action=%s timer=%.3f)" % [boss_id, b.action, b.action_timer])
	_check(absf(b.visual.scale.x - 1.0) < 0.001 and absf(b.shadow.scale.x - 1.0) < 0.001, "%s: scales not reset to 1.0 after intro (visual=%.3f shadow=%.3f)" % [boss_id, b.visual.scale.x, b.shadow.scale.x])
	# Freeze natural ability scheduling so the test drives states explicitly.
	b.ability_cd_left = 9999.0
	var target_yaw := atan2(player.position.x, player.position.z)
	for i in 18:
		b._process(DT)
	_check(b._model_anim.current_animation == clips["Move"], "%s: expected Move while approaching, got %s" % [boss_id, b._model_anim.current_animation])
	_check(b._model_move_speed > 0.3, "%s: boss did not move during idle approach (speed=%.3f)" % [boss_id, b._model_move_speed])
	_check(absf(angle_difference(b.model_3d.rotation.y, target_yaw)) < 0.35, "%s: boss yaw not turning toward player (yaw=%.3f target=%.3f)" % [boss_id, b.model_3d.rotation.y, target_yaw])
	print("[verify-models] %s move: clip=%s speed=%.2f yaw=%.2f target_yaw=%.2f" % [boss_id, b._model_anim.current_animation, b._model_move_speed, b.model_3d.rotation.y, target_yaw])

	# Windup -> attack (slam).
	var to_player: Vector3 = player.position - b.position
	to_player.y = 0.0
	var dir_to_player: Vector3 = to_player.normalized()
	b._begin_ability("slam", player, dir_to_player)
	_check(b.action == "windup", "%s: _begin_ability(slam) did not enter windup" % boss_id)
	b._process(DT)
	_check(b._model_anim.current_animation == clips["Windup"], "%s: expected Windup during slam windup, got %s" % [boss_id, b._model_anim.current_animation])
	var guard := 0
	while b.action == "windup" and guard < 300:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(b.action == "recover", "%s: slam windup did not execute into recover (action=%s)" % [boss_id, b.action])
	_check(b._model_busy and b._model_current_clip == clips["Attack"], "%s: Attack one-shot not triggered on slam execute (busy=%s clip=%s)" % [boss_id, str(b._model_busy), b._model_current_clip])
	guard = 0
	while b._model_busy and guard < 400:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(not b._model_busy, "%s: Attack busy did not clear after slam recover" % boss_id)
	_check(b._model_anim.current_animation == clips["Move"] or b._model_anim.current_animation == clips["Idle"], "%s: did not return to locomotion after slam (got %s)" % [boss_id, b._model_anim.current_animation])
	print("[verify-models] %s slam: windup=%s -> recover=%s -> back to %s" % [boss_id, clips["Windup"], clips["Attack"], b._model_anim.current_animation])

	# Summon: Summon one-shot spans windup (0.68 s) + recover (0.5 s).
	b._begin_ability("summon", player, dir_to_player)
	_check(b._model_busy and b._model_current_clip == clips["Summon"] and b._model_anim.current_animation == clips["Summon"], "%s: Summon clip not triggered by _begin_ability(summon) (got %s)" % [boss_id, b._model_anim.current_animation])
	var adds_before := arena.adds
	guard = 0
	while b.action == "windup" and guard < 200:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(arena.adds >= adds_before + 4, "%s: summon execute did not spawn adds (adds=%d)" % [boss_id, arena.adds])
	_check(b._model_current_clip == clips["Summon"] and b._model_busy, "%s: Summon clip was cut at execute (busy=%s clip=%s)" % [boss_id, str(b._model_busy), b._model_current_clip])
	guard = 0
	while b._model_busy and guard < 400:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(not b._model_busy, "%s: Summon busy did not clear after recover" % boss_id)
	print("[verify-models] %s summon: clip=%s adds=%d returned=%s" % [boss_id, clips["Summon"], arena.adds, b._model_anim.current_animation])

	# Charge: Windup during windup, Charge loop during charge, then recover -> Idle.
	b._begin_ability("charge", player, dir_to_player)
	b._charge_dir = Vector3(-1.0, 0.0, 0.0)
	b._process(DT)
	_check(b._model_anim.current_animation == clips["Windup"], "%s: expected Windup during charge windup, got %s" % [boss_id, b._model_anim.current_animation])
	guard = 0
	while b.action == "windup" and guard < 200:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(b.action == "charge", "%s: charge windup did not execute into action=charge (action=%s)" % [boss_id, b.action])
	b._process(DT)
	_check(b._model_anim.current_animation == clips["Charge"], "%s: expected Charge loop during charge, got %s" % [boss_id, b._model_anim.current_animation])
	guard = 0
	while b.action == "charge" and guard < 200:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	_check(b.action == "recover", "%s: charge did not finish into recover (action=%s)" % [boss_id, b.action])
	b._process(DT)
	_check(b._model_anim.current_animation == clips["Idle"], "%s: expected Idle during recover, got %s" % [boss_id, b._model_anim.current_animation])
	print("[verify-models] %s charge: windup=%s -> charge=%s -> recover=%s" % [boss_id, clips["Windup"], clips["Charge"], b._model_anim.current_animation])

	# Hit: overrides state clip, overlay flash applied then cleared, state resumes.
	b.take_damage(10.0, Vector3.ZERO, {})
	_check(b._model_busy and b._model_busy_priority == 3 and b._model_anim.current_animation == clips["Hit"], "%s: Hit not triggered by take_damage (clip=%s)" % [boss_id, b._model_anim.current_animation])
	b._process(DT)
	var overlay_on: bool = b._model_meshes.size() > 0
	for mi in b._model_meshes:
		if mi.material_overlay == null:
			overlay_on = false
	_check(overlay_on and b._model_flash_on, "%s: hit flash overlay not applied to all %d meshes" % [boss_id, b._model_meshes.size()])
	var hit_len: float = b._model_anim.get_animation(clips["Hit"]).length
	guard = 0
	while (b._model_busy or b._hit_flash > 0.0) and guard < 400:
		b.ability_cd_left = 9999.0
		b._process(DT)
		guard += 1
	var overlay_off := true
	for mi in b._model_meshes:
		if mi.material_overlay != null:
			overlay_off = false
	_check(overlay_off and not b._model_flash_on, "%s: hit flash overlay not cleared after flash" % boss_id)
	_check(not b._model_busy, "%s: Hit busy did not clear" % boss_id)
	print("[verify-models] %s hit: clip=%s len=%.2fs flash_on=%s cleared=%s resumed=%s" % [boss_id, clips["Hit"], hit_len, str(overlay_on), str(overlay_off), b._model_anim.current_animation])

	# State mapping for abilities this boss may not own (rain -> Attack, pull -> Windup).
	b._model_busy = false
	b.action = "rain"
	b.current_ability = "rain"
	b._model_update_anim(DT)
	_check(b._model_anim.current_animation == clips["Attack"], "%s: action=rain should map to Attack, got %s" % [boss_id, b._model_anim.current_animation])
	b.action = "pull"
	b.current_ability = "pull"
	b._model_update_anim(DT)
	_check(b._model_anim.current_animation == clips["Windup"], "%s: action=pull should map to Windup, got %s" % [boss_id, b._model_anim.current_animation])
	b.action = "recover"
	b.action_timer = 0.1
	b.current_ability = ""
	b._model_update_anim(DT)
	_check(b._model_anim.current_animation == clips["Idle"], "%s: action=recover should map to Idle, got %s" % [boss_id, b._model_anim.current_animation])
	print("[verify-models] %s state map: rain->%s pull->%s recover->Idle" % [boss_id, clips["Attack"], clips["Windup"]])

	get_root().remove_child(b)
	b.free()
	player.free()
