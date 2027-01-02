class_name Janitor
extends Node3D
## The player: mop janitor with manual mouse-button combos and three active abilities.

const BASE_STATS := {
	"max_hp": 18.0, "move_speed": 5.1, "attack_interval": 0.72, "mop_damage": 1.0, "mop_range": 3.2,
	"spin_dmg": 2.0, "spin_radius": 3.0, "spin_cd": 4.2,
	"slam_dmg": 3.0, "slam_radius": 2.9, "slam_cd": 7.0, "slam_shield": 0.0,
	"dash_dmg": 1.0, "dash_cd": 3.6, "dash_charges": 1,
	"clean_speed": 1.0, "clean_radius": 1.5, "pickup_radius": 2.3,
	"xp_mult": 1.0, "gold_mult": 1.0, "damage_taken_mult": 1.0, "regen": 0.0, "traction": 1.0,
	"ability_dmg_mult": 1.0,
}

var arena = null
var stats: Dictionary = {}
var hp: float = 18.0
var shield: float = 0.0
var shield_timer: float = 0.0
var alive: bool = true
var xp: float = 0.0
var xp_to_next: float = 16.0
var level: int = 1
var gold: int = 0
var pending_levelups: int = 0
var upgrade_ui_open: bool = false
var upgrades: Dictionary = {}
var input_enabled: bool = true

var spin_cd_left: float = 0.0
var slam_cd_left: float = 0.0
var dash_charges: int = 1
var dash_recharge_left: float = 0.0
var dash_time: float = 0.0
var dash_dir: Vector3 = Vector3.RIGHT
var invuln: float = 0.0
var hit_flash: float = 0.0
var _attack_cd: float = 0.0
var _attack_anim: float = 0.0
var _attack_sign: float = 1.0
var _last_dir: Vector3 = Vector3.RIGHT
var _move_input: Vector2 = Vector2.ZERO
var _move_smoothed: Vector3 = Vector3.ZERO
var _anim_time: float = 0.0
var _dash_fx_timer: float = 0.0
var _bot_ability_timer: float = 0.0
var _regen_tick: float = 0.0
var combo_count: int = 0
var combo_peak: int = 0
var combo_timer: float = 0.0
var ability_chain: int = 0
var ability_chain_timer: float = 0.0
var last_ability: String = ""
var _dash_elapsed: float = 0.0

# --- manual attack combos ---
var mop_combo: int = 0            # 0 = idle, 1..3 = last landed hit of the LMB chain
var mop_combo_timer: float = 0.0
var bucket_cd: float = 0.0        # cooldown between RMB combo presses
var bucket_combo: int = 0         # 0 = idle, 1 = Bash landed, 2 ready as shockwave
var bucket_combo_timer: float = 0.0
var _use_pointer_aim: bool = false

var sprite: Sprite3D
var visual: Node3D
var shadow: MeshInstance3D
var shield_ring: MeshInstance3D
var aim_marker: MeshInstance3D
# Direct Blender GLB model (Skeleton3D + AnimationPlayer). Falls back to Sprite3D if unavailable.
var model: JanitorModel
var _model_ok: bool = false
var _model_busy: bool = false
var _model_busy_left: float = 0.0
var _model_busy_priority: int = 0
var _model_locked_loop: String = ""
var _walk_idle_ok: bool = false       # false -> keep the old static janitor.png + sine bob
var _walk_idle_moving: bool = false   # which clip is playing (walk vs idle)
var _walk_idle_clock: float = 0.0     # seconds since the current clip started
# Walk + Idle frame atlas (assets/sprites/janitor_anim.png): 8x2 cells of 492x640, row-major.
# Row 0 (frames 0-7) = Walk @ 12 fps, row 1 (frames 8-15) = Idle @ 6 fps.
const WALK_IDLE_SHEET := "janitor_anim"
const WALK_IDLE_COLS := 8
const WALK_IDLE_ROWS := 2
const WALK_FIRST_FRAME := 0
const WALK_FRAME_COUNT := 8
const WALK_FPS := 12.0
const IDLE_FIRST_FRAME := 8
const IDLE_FRAME_COUNT := 8
const IDLE_FPS := 6.0
# Every atlas cell shares one crop window that fits the whole walk/idle motion range, so the
# character sits ~6.65% smaller inside its 492x640 cell than in the old static sprite
# (1021/1327 design crop vs 1088/1432). Render the animated sheet proportionally taller so the
# on-screen height stays the same as the static janitor.png (base height 2.92 m).
const WALK_IDLE_HEIGHT := 2.92 * 1.0665
const DASH_SPEED := 25.0
const DASH_DURATION := 0.17
const COMBO_WINDOW := 3.2
const MAX_COMBO := 20
const ABILITY_CHAIN_WINDOW := 2.5
const MAX_ABILITY_CHAIN := 3
const MOP_COMBO_MAX := 3
const MOP_COMBO_WINDOW := 1.1
const BUCKET_COMBO_WINDOW := 1.2
const BUCKET_COMBO_CD := 1.9
const AIM_PLANE_Y := 0.65
## Duration of the bright damage flash (seconds); decays linearly back to normal materials.
const HIT_FLASH_TIME := 0.16
## Hurt flinch is a 2-frame clip (0.083 s); play it slightly slowed so the recoil reads.
const HURT_CLIP_SPEED := 0.6


func setup(arena_node) -> void:
	arena = arena_node
	var info := SpriteFactory.add_character(self, "janitor", 2.92, Color.WHITE, 1.0)
	sprite = info["sprite"]
	visual = info["visual"]
	shadow = info["shadow"]
	_setup_walk_idle()
	_setup_character_model()
	shield_ring = SpriteFactory.billboard("fx_ring", Vector2(3.1, 3.1), Color(1.0, 0.85, 0.35, 0.78), true, false)
	shield_ring.position = Vector3(0, 1.35, 0)
	shield_ring.visible = false
	add_child(shield_ring)
	# ground ring that follows the cursor while aiming with the mouse
	aim_marker = SpriteFactory.ground_quad("fx_ring", Vector2(0.92, 0.92), Color(1.0, 0.88, 0.55, 0.52), true, 0.07)
	aim_marker.visible = false
	arena.fx_root.add_child(aim_marker)
	recompute_stats()
	hp = stats["max_hp"]
	xp_to_next = 16.0
	spin_cd_left = 0.0
	slam_cd_left = 0.0
	dash_charges = int(stats["dash_charges"])
	mop_combo = 0
	mop_combo_timer = 0.0
	bucket_cd = 0.0
	bucket_combo = 0
	bucket_combo_timer = 0.0
	_use_pointer_aim = false


## Switches the player Sprite3D to the Walk + Idle atlas. If the sheet is missing the
## player simply keeps the static janitor.png + procedural bob.
func _setup_walk_idle() -> void:
	var tex: Texture2D = SpriteFactory.resolve_texture(WALK_IDLE_SHEET)
	if tex == null:
		return
	var cell_h := float(tex.get_height()) / float(WALK_IDLE_ROWS)
	sprite.texture = tex
	sprite.hframes = WALK_IDLE_COLS
	sprite.vframes = WALK_IDLE_ROWS
	sprite.pixel_size = WALK_IDLE_HEIGHT / cell_h
	sprite.position.y = WALK_IDLE_HEIGHT * 0.5
	sprite.frame = IDLE_FIRST_FRAME
	_walk_idle_ok = true
	_walk_idle_moving = false
	_walk_idle_clock = 0.0


## Moves the Blender GLB instance (contains Skeleton3D + AnimationPlayer) under `visual`.
## If anything is missing, the Sprite3D fallback stays visible.
func _setup_character_model() -> void:
	var m: JanitorModel = get_node_or_null("CharacterModel") as JanitorModel
	if m == null:
		# Robust path for callers that do Janitor.new(): attach the model scene directly.
		var model_scene := load("res://scenes/player/janitor_model.tscn") as PackedScene
		if model_scene != null:
			m = model_scene.instantiate() as JanitorModel
			if m != null:
				m.name = "CharacterModel"
				add_child(m)
	if m == null:
		return
	if m.get_parent() != visual:
		var old_parent := m.get_parent()
		if old_parent != null:
			old_parent.remove_child(m)
		m.owner = null
		visual.add_child(m)
	m.position = Vector3.ZERO
	m.rotation = Vector3.ZERO
	m.scale = Vector3.ONE
	m.setup()
	if not m.is_model_ready():
		push_warning("Janitor: direct GLB model unavailable, using Sprite3D fallback")
		m.queue_free()
		return
	model = m
	_model_ok = true
	_model_busy = false
	_model_busy_left = 0.0
	_model_busy_priority = 0
	_model_locked_loop = ""
	sprite.visible = false
	_upgrade_model_shadow()
	model.snap_facing(0.0)
	model.play_loop("idle", 0.0)
	print("[JANITOR_MODEL] direct GLB active: Skeleton3D bones=%d AnimationPlayer clips=%d scale=%.3f" % [
		m.skeleton.get_bone_count(), m.get_clip_names().size(), m.get_model_scale()])


## Dedicated blob shadow for the 3D model. It sits above the rug (y = 0.025) and the ground
## hazard decals mud / grease / acid (y = 0.05) but below telegraphs (y = 0.062), so depth
## stays readable over floor hazards. It is parented to the player root, so it never rotates
## or bobs with the model. Sized wider than the bulky 3D body and nudged slightly toward the
## camera (+Z) so a soft band stays visible around the boots under the 50-degree camera.
func _upgrade_model_shadow() -> void:
	if shadow == null:
		return
	var q := shadow.mesh as QuadMesh
	if q != null:
		var nq := q.duplicate() as QuadMesh
		nq.size = Vector2(2.7, 1.55)
		shadow.mesh = nq
	shadow.position = Vector3(0.0, 0.053, 0.10)
	var mat := shadow.material_override as StandardMaterial3D
	if mat != null:
		var nm := mat.duplicate() as StandardMaterial3D
		nm.albedo_color = Color(1.0, 1.0, 1.0, 0.95)
		shadow.material_override = nm


## Plays a one-shot clip on the 3D model. `face_dir` (Vector3, optional) turns the model
## toward that planar direction and holds it there for the clip's duration.
func _play_model_action(clip_name: String, priority: int = 2, speed: float = 1.0, face_dir: Variant = null) -> void:
	if not _model_ok or model == null:
		return
	if _model_locked_loop != "":
		return
	if _model_busy and priority < _model_busy_priority:
		return
	var duration: float = model.play_action(clip_name, speed)
	if duration <= 0.0:
		return
	_model_busy = true
	_model_busy_left = duration
	_model_busy_priority = priority
	if face_dir != null:
		model.face_direction(face_dir, duration)


func _update_model_locomotion(moving: bool) -> void:
	if not _model_ok or model == null:
		return
	if _model_locked_loop != "" or _model_busy:
		return
	var want := "run" if moving else "idle"
	if model.get_current_clip() != want:
		model.play_loop(want)


## Loops the celebratory clip when the room/boss is cleared, turning to face the camera.
func play_victory() -> void:
	if not _model_ok or model == null or not alive:
		return
	_model_locked_loop = "victory"
	_model_busy = false
	_model_busy_left = 0.0
	model.face_direction(Vector3(0.0, 0.0, 1.0), 9999.0)
	model.play_loop("victory", 0.1)


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

func recompute_stats() -> void:
	var s: Dictionary = BASE_STATS.duplicate()
	var lv := upgrades
	# --- upgrade cards: flat +1 per level, soft caps so full build reaches ~3-5 dmg ---
	var n: int = int(lv.get("mop_damage", 0))
	s["mop_damage"] = 1.0 + float(n)  # 1 base + 1 per level, max +6
	n = int(lv.get("mop_speed", 0))
	var attack_speed_mult := 1.0 + 0.12 * n
	n = int(lv.get("mop_reach", 0))
	if n > 0: s["mop_range"] *= 1.0 + 0.15 * n
	n = int(lv.get("spin_size", 0))
	if n > 0:
		s["spin_radius"] *= 1.0 + 0.16 * n
		s["spin_dmg"] = 2.0 + float(n)  # 2 base + 1 per level, max +4 total dmg bonus
	n = int(lv.get("spin_cd", 0))
	if n > 0: s["spin_cd"] *= pow(0.88, n)
	n = int(lv.get("slam_power", 0))
	if n > 0:
		s["slam_dmg"] = 3.0 + float(n)  # 3 base + 1 per level, max +4 total dmg bonus
		s["slam_shield"] += 2.0 * n
	n = int(lv.get("slam_cd", 0))
	if n > 0: s["slam_cd"] *= pow(0.88, n)
	n = int(lv.get("dash_charge", 0))
	if n > 0: s["dash_charges"] += n
	n = int(lv.get("dash_cd", 0))
	if n > 0: s["dash_cd"] *= pow(0.86, n)
	n = int(lv.get("move_speed", 0))
	if n > 0: s["move_speed"] *= 1.0 + 0.08 * n
	n = int(lv.get("max_hp", 0))
	if n > 0: s["max_hp"] += 3.0 * n  # +3 HP per level, max +15 HP
	n = int(lv.get("clean_speed", 0))
	if n > 0:
		s["clean_speed"] *= 1.0 + 0.20 * n
		s["clean_radius"] *= 1.0 + 0.10 * n
	n = int(lv.get("pickup", 0))
	if n > 0: s["pickup_radius"] *= 1.0 + 0.25 * n
	n = int(lv.get("armor", 0))
	if n > 0: s["damage_taken_mult"] *= pow(0.92, n)
	n = int(lv.get("luck", 0))
	if n > 0:
		s["xp_mult"] *= 1.0 + 0.12 * n
		s["gold_mult"] *= 1.0 + 0.10 * n

	# --- permanent perks ---
	var perks: Dictionary = GameManager.get_perk_stats()
	s["move_speed"] *= float(perks.get("move_speed_mult", 1.0))
	s["gold_mult"] *= float(perks.get("gold_mult", 1.0))
	s["max_hp"] *= float(perks.get("max_hp_mult", 1.0))
	s["ability_dmg_mult"] *= float(perks.get("ability_damage_mult", 1.0))
	s["xp_mult"] *= float(perks.get("xp_mult", 1.0))
	s["pickup_radius"] *= float(perks.get("pickup_radius_mult", 1.0))
	s["clean_speed"] *= float(perks.get("clean_speed_mult", 1.0))
	s["mop_damage"] *= float(perks.get("mop_damage_mult", 1.0))

	# --- live chat modifiers ---
	if arena != null and arena.modifier_manager != null:
		var ms: Dictionary = arena.modifier_manager.stats
		attack_speed_mult *= float(ms.get("attack_speed_mult", 1.0))
		s["mop_damage"] *= float(ms.get("mop_damage_mult", 1.0))
		s["spin_radius"] *= float(ms.get("spin_radius_mult", 1.0))
		s["spin_cd"] *= float(ms.get("spin_cd_mult", 1.0))
		s["dash_cd"] *= float(ms.get("dash_cd_mult", 1.0))
		s["clean_speed"] *= float(ms.get("clean_speed_mult", 1.0))
		s["clean_radius"] *= float(ms.get("clean_radius_mult", 1.0))
		s["slam_shield"] *= float(ms.get("slam_shield_mult", 1.0))
		s["damage_taken_mult"] *= float(ms.get("damage_taken_mult", 1.0))
		s["gold_mult"] *= float(ms.get("gold_mult", 1.0))
		s["regen"] += float(ms.get("regen", 0.0))
		s["traction"] = float(ms.get("traction", 1.0))
		s["xp_mult"] *= float(ms.get("xp_mult", 1.0))

	s["attack_interval"] = maxf(0.16, float(BASE_STATS["attack_interval"]) / maxf(0.1, attack_speed_mult))
	stats = s
	if alive and hp > float(s["max_hp"]):
		hp = float(s["max_hp"])


func on_stats_changed() -> void:
	var old_max_charges: int = int(stats.get("dash_charges", 1)) if not stats.is_empty() else 1
	recompute_stats()
	var new_max: int = int(stats.get("dash_charges", 1))
	if new_max > old_max_charges and alive:
		dash_charges = mini(new_max, dash_charges + (new_max - old_max_charges))


# ---------------------------------------------------------------------------
# Per-frame update
# ---------------------------------------------------------------------------

func _process(delta: float) -> void:
	if not alive:
		return
	_anim_time += delta
	combo_timer = maxf(0.0, combo_timer - delta)
	if combo_timer <= 0.0:
		combo_count = 0
	ability_chain_timer = maxf(0.0, ability_chain_timer - delta)
	if ability_chain_timer <= 0.0:
		ability_chain = 0
		last_ability = ""
	hit_flash = maxf(0.0, hit_flash - delta)
	invuln = maxf(0.0, invuln - delta)
	_attack_cd = maxf(0.0, _attack_cd - delta)
	_attack_anim = maxf(0.0, _attack_anim - delta)
	bucket_cd = maxf(0.0, bucket_cd - delta)
	if mop_combo_timer > 0.0:
		mop_combo_timer -= delta
		if mop_combo_timer <= 0.0:
			mop_combo_timer = 0.0
			mop_combo = 0
	if bucket_combo_timer > 0.0:
		bucket_combo_timer -= delta
		if bucket_combo_timer <= 0.0:
			bucket_combo_timer = 0.0
			bucket_combo = 0
	spin_cd_left = maxf(0.0, spin_cd_left - delta)
	slam_cd_left = maxf(0.0, slam_cd_left - delta)
	if shield > 0.0:
		shield_timer -= delta
		if shield_timer <= 0.0:
			shield = 0.0
			shield_timer = 0.0
	# dash recharge
	var max_charges := int(stats.get("dash_charges", 1))
	if dash_charges < max_charges:
		if dash_recharge_left <= 0.0:
			dash_recharge_left = float(stats.get("dash_cd", 3.6))
		dash_recharge_left -= delta
		if dash_recharge_left <= 0.0:
			dash_charges = mini(max_charges, dash_charges + 1)
			dash_recharge_left = float(stats.get("dash_cd", 3.6)) if dash_charges < max_charges else 0.0
	else:
		dash_recharge_left = 0.0

	# regen
	if float(stats.get("regen", 0.0)) > 0.0 and hp < float(stats.get("max_hp", 100.0)):
		hp = minf(float(stats.get("max_hp", 100.0)), hp + float(stats.get("regen", 0.0)) * delta)

	_update_aim_marker()
	if not input_enabled or not arena.is_player_control_active():
		_move_input = Vector2.ZERO
		_update_visuals(delta)
		return

	_move_input = Vector2.ZERO
	if arena.bot_enabled:
		_move_input = arena.get_bot_move()
		_bot_ability_timer -= delta
		if _bot_ability_timer <= 0.0:
			_bot_ability_timer = 0.12
			_bot_think()
	else:
		_move_input = Input.get_vector("move_left", "move_right", "move_up", "move_down")
		if Input.is_action_just_pressed("attack_primary"):
			try_mop_attack()
		if Input.is_action_just_pressed("attack_secondary"):
			try_bucket_attack()
		if Input.is_action_just_pressed("ability_spin"):
			try_spin()
		if Input.is_action_just_pressed("ability_slam"):
			try_slam()
		if Input.is_action_just_pressed("ability_dash"):
			try_dash()

	# movement
	var dir := Vector3(_move_input.x, 0.0, _move_input.y)
	if dir.length() > 1.0:
		dir = dir.normalized()
	var responsiveness := 14.0 if dir.length_squared() > 0.01 else 9.0
	_move_smoothed = _move_smoothed.move_toward(dir, responsiveness * delta)
	if _move_smoothed.length() > 0.05:
		_last_dir = _move_smoothed.normalized()
		if absf(_move_smoothed.x) > 0.12:
			sprite.flip_h = _move_smoothed.x < 0.0
	# dash overrides normal motion
	if dash_time > 0.0:
		_dash_elapsed += delta
		dash_time -= delta
		var dash_ramp: float = clampf(_dash_elapsed / 0.055, 0.0, 1.0)
		var dash_speed: float = lerpf(16.0, DASH_SPEED, dash_ramp)
		position += dash_dir * dash_speed * delta
		_dash_fx_timer -= delta
		if _dash_fx_timer <= 0.0:
			_dash_fx_timer = 0.035
			arena.spawn_soap_fx(position, 1.0)
		arena.player_clean_area(position, 1.35, delta * 3.2)
		var dash_hits: int = arena.player_dash_hit(position, 1.2, float(stats.get("dash_dmg", 26.0)) * float(stats.get("ability_dmg_mult", 1.0)) * get_combo_damage_mult() * get_ability_chain_mult(), _dash_hit_store)
		if dash_hits > 0:
			register_combo_hit()
		position = arena.clamp_to_arena(position)
	else:
		var speed := float(stats.get("move_speed", 5.0)) * float(stats.get("traction", 1.0))
		position += _move_smoothed * speed * delta
		position = arena.clamp_to_arena(position)
	_update_visuals(delta)


var _dash_hit_store: Dictionary = {}


func _update_walk_idle(delta: float, moving: bool) -> void:
	if moving != _walk_idle_moving:
		_walk_idle_moving = moving
		_walk_idle_clock = 0.0
	_walk_idle_clock += delta
	if _walk_idle_moving:
		var walk_step := int(_walk_idle_clock * WALK_FPS)
		sprite.frame = WALK_FIRST_FRAME + (walk_step % WALK_FRAME_COUNT)
	else:
		var idle_step := int(_walk_idle_clock * IDLE_FPS)
		sprite.frame = IDLE_FIRST_FRAME + (idle_step % IDLE_FRAME_COUNT)


func _update_visuals(delta: float) -> void:
	var moving := _move_input.length() > 0.1
	var bob := 0.0
	if _model_ok:
		# Skeleton3D + AnimationPlayer from the imported GLB carry all motion.
		if _model_busy:
			_model_busy_left -= delta
			if _model_busy_left <= 0.0:
				_model_busy = false
				_model_busy_left = 0.0
				_model_busy_priority = 0
				_update_model_locomotion(moving)
		else:
			_update_model_locomotion(moving)
		# Yaw-only facing: aim / dash direction while an action lock is active, otherwise the
		# movement direction; keeps the last facing when standing still.
		var facing_move := _move_smoothed if _move_smoothed.length() > 0.05 else Vector3.ZERO
		model.update_facing(delta, facing_move)
	elif _walk_idle_ok:
		# frames carry their own bounce / breathing, so no procedural bob on top
		_update_walk_idle(delta, moving)
	else:
		bob = sin(_anim_time * (11.0 if moving else 3.2)) * (0.055 if moving else 0.022)
	visual.position.y = bob
	var tilt := 0.0
	if not _model_ok:
		if _attack_anim > 0.0:
			tilt = sin((_attack_anim / 0.22) * PI) * -0.22 * _attack_sign
		elif dash_time > 0.0:
			tilt = (-0.26 if dash_dir.x >= 0.0 else 0.26)
	visual.rotation.z = lerp(visual.rotation.z, tilt, clampf(delta * 22.0, 0.0, 1.0))
	if dash_time > 0.0:
		visual.scale = Vector3(1.12, 0.9, 1.0)
	else:
		visual.scale = visual.scale.lerp(Vector3.ONE, clampf(delta * 16.0, 0.0, 1.0))
	# hit flash / invulnerability blink
	if _model_ok and model != null:
		if hit_flash > 0.0:
			model.set_hit_flash(clampf(hit_flash / HIT_FLASH_TIME, 0.0, 1.0))
			model.set_tint(Color.WHITE, 1.0)
		elif invuln > 0.05 and dash_time <= 0.0:
			model.set_hit_flash(0.0)
			var blink_model := 0.72 + 0.22 * sin(_anim_time * 38.0)
			model.set_tint(Color.WHITE, blink_model)
		else:
			model.set_hit_flash(0.0)
			model.set_tint(Color.WHITE, 1.0)
	elif hit_flash > 0.0:
		sprite.modulate = Color(1.0, 0.52, 0.52, 1.0)
	elif invuln > 0.05 and dash_time <= 0.0:
		var a := 0.72 + 0.22 * sin(_anim_time * 38.0)
		sprite.modulate = Color(1.0, 1.0, 1.0, a)
	else:
		sprite.modulate = Color.WHITE
	# shield ring
	shield_ring.visible = shield > 0.0
	if shield > 0.0:
		var pulse := 1.0 + 0.04 * sin(_anim_time * 6.0)
		shield_ring.scale = Vector3(1.0, pulse, 1.0)
		shield_ring.position.y = 1.38 + bob


# ---------------------------------------------------------------------------
# Aiming + manual attack combos
# ---------------------------------------------------------------------------

func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion or event is InputEventMouseButton:
		_use_pointer_aim = true
	elif event is InputEventJoypadButton or event is InputEventJoypadMotion:
		_use_pointer_aim = false


func _mouse_aim_point() -> Variant:
	if arena == null or arena.camera == null:
		return null
	var cam: Camera3D = arena.camera
	var mp := get_viewport().get_mouse_position()
	var origin: Vector3 = cam.project_ray_origin(mp)
	var normal: Vector3 = cam.project_ray_normal(mp)
	if absf(normal.y) < 0.0001:
		return null
	var t: float = (AIM_PLANE_Y - origin.y) / normal.y
	if t <= 0.0:
		return null
	var hit: Vector3 = origin + normal * t
	hit.y = 0.0
	return hit


func _aim_direction() -> Vector3:
	if arena.bot_enabled:
		# Boss Overtime: keep the combo pointed at the boss when it is in reach range so
		# summoned adds cannot steal the whole damage window.
		if arena.boss != null and is_instance_valid(arena.boss) and arena.boss.alive:
			var bd: Vector3 = arena.boss.position - position
			bd.y = 0.0
			if bd.length() > 0.05 and bd.length() <= 6.2:
				return bd.normalized()
		var target = arena.find_nearest_target(position, 9.0)
		if target != null:
			var td: Vector3 = target.position - position
			td.y = 0.0
			if td.length() > 0.05:
				return td.normalized()
		return _last_dir
	if _use_pointer_aim:
		var hit = _mouse_aim_point()
		if hit != null:
			var d := Vector3(hit.x - position.x, 0.0, hit.z - position.z)
			if d.length() > 0.25:
				return d.normalized()
	if _move_input.length() > 0.15:
		return Vector3(_move_input.x, 0.0, _move_input.y).normalized()
	return _last_dir


func _update_aim_marker() -> void:
	if aim_marker == null:
		return
	var show_marker: bool = _use_pointer_aim and not arena.bot_enabled and input_enabled and alive and arena.is_player_control_active()
	if show_marker:
		var hit = _mouse_aim_point()
		if hit != null:
			aim_marker.visible = true
			aim_marker.position = Vector3(hit.x, 0.07, hit.z)
			var pulse := 0.9 + 0.12 * sin(_anim_time * 6.0)
			aim_marker.scale = Vector3(pulse, pulse, 1.0)
			return
	aim_marker.visible = false


func _face_attack_dir(dir: Vector3, anim_time: float = 0.22) -> void:
	_last_dir = dir
	_attack_sign = -1.0 if dir.x < 0.0 else 1.0
	_attack_anim = anim_time
	if absf(dir.x) > 0.08:
		sprite.flip_h = dir.x < 0.0
	if _model_ok and model != null:
		model.face_direction(dir, maxf(anim_time, 0.26))


## LMB — 3-hit Mop Combo: left swing, backhand, wide heavy finisher.
func try_mop_attack() -> bool:
	if not alive or _attack_cd > 0.0 or dash_time > 0.0:
		return false
	var dir := _aim_direction()
	var step: int = (mop_combo + 1) if mop_combo_timer > 0.0 else 1
	if step > MOP_COMBO_MAX:
		step = 1
	var dmg_mults := [0.85, 0.95, 1.45]
	var arcs := [86.0, 100.0, 132.0]
	var reaches := [1.0, 1.0, 1.12]
	var knocks := [0.5, 0.6, 1.15]
	var interval := float(stats["attack_interval"])
	_attack_cd = interval * (0.84 if step == MOP_COMBO_MAX else 0.60)
	mop_combo = step
	mop_combo_timer = MOP_COMBO_WINDOW
	_face_attack_dir(dir)
	var reach: float = float(stats["mop_range"]) * float(reaches[step - 1])
	var hits: int = arena.player_melee_attack(position, dir, reach, float(arcs[step - 1]), float(stats["mop_damage"]) * float(dmg_mults[step - 1]) * get_combo_damage_mult(), float(knocks[step - 1]), "mop")
	if hits > 0:
		register_combo_hit()
	if step == MOP_COMBO_MAX:
		arena.add_shake(0.12)
	_play_model_action("mop_combo_%d" % step, 2, 1.0, dir)
	AudioManager.play_sfx_var("swing", 1.0 + 0.05 * float(step - 1), 0.1, -6.0, 0.04)
	return true


## RMB — 2-hit Bucket Combo: wide Bucket Bash, then a chained Bucket Shockwave.
func try_bucket_attack() -> bool:
	if not alive or bucket_cd > 0.0 or dash_time > 0.0:
		return false
	var dir := _aim_direction()
	_face_attack_dir(dir, 0.24)
	var ability_mult := float(stats.get("ability_dmg_mult", 1.0))
	var interval := float(stats["attack_interval"])
	if bucket_combo == 1 and bucket_combo_timer > 0.0:
		# second press — shockwave finisher
		bucket_combo = 0
		bucket_combo_timer = 0.0
		var speed_ratio: float = clampf(interval / float(BASE_STATS["attack_interval"]), 0.55, 1.0)
		bucket_cd = BUCKET_COMBO_CD * speed_ratio
		var radius: float = float(stats["slam_radius"]) * 0.82
		var slam_dmg: float = float(stats["slam_dmg"]) * 0.9 * ability_mult
		var hits: int = arena.player_aoe_attack(position, radius, slam_dmg * get_combo_damage_mult(), 1.7, "bucket")
		if hits > 0:
			register_combo_hit()
		arena.player_clean_area(position, radius, 0.9)
		shield = minf(120.0, shield + float(stats["slam_shield"]) * 0.4)
		shield_timer = maxf(shield_timer, 5.0)
		arena.spawn_slam_fx(position, radius)
		arena.add_shake(0.32)
		_play_model_action("bucket_combo_2", 2, 1.0, dir)
		AudioManager.play_sfx_var("slam", 0.86, 0.06, -2.0, 0.08)
		return true
	# first press — bucket bash
	bucket_combo = 1
	bucket_combo_timer = BUCKET_COMBO_WINDOW
	bucket_cd = interval * 0.58
	var reach: float = float(stats["mop_range"]) * 1.04
	var hits2: int = arena.player_melee_attack(position, dir, reach, 128.0, float(stats["mop_damage"]) * 1.15 * get_combo_damage_mult(), 1.0, "bucket")
	if hits2 > 0:
		register_combo_hit()
	arena.player_clean_area(position, reach * 0.75, 0.55)
	_play_model_action("bucket_combo_1", 2, 1.0, dir)
	AudioManager.play_sfx_var("swing", 0.78, 0.14, -3.0, 0.06)
	return true


func try_spin() -> bool:
	if not alive or spin_cd_left > 0.0:
		return false
	spin_cd_left = float(stats["spin_cd"])
	var dmg := float(stats["spin_dmg"]) * float(stats["ability_dmg_mult"])
	register_ability_chain("spin")
	var hits: int = arena.player_aoe_attack(position, float(stats["spin_radius"]), dmg * get_combo_damage_mult() * get_ability_chain_mult(), 1.7, "spin")
	if hits > 0:
		register_combo_hit()
	arena.player_clean_area(position, float(stats["spin_radius"]) + 0.55, 1.1)
	arena.spawn_spin_fx(position, float(stats["spin_radius"]))
	arena.add_shake(0.18)
	_play_model_action("mop_spin", 2, 1.0, _aim_direction())
	AudioManager.play_sfx_var("spin", 1.0, 0.06, -2.0, 0.08)
	return true


func try_slam() -> bool:
	if not alive or slam_cd_left > 0.0:
		return false
	slam_cd_left = float(stats["slam_cd"])
	var dmg := float(stats["slam_dmg"]) * float(stats["ability_dmg_mult"])
	register_ability_chain("slam")
	var hits: int = arena.player_aoe_attack(position, float(stats["slam_radius"]), dmg * get_combo_damage_mult() * get_ability_chain_mult(), 3.1, "slam")
	if hits > 0:
		register_combo_hit()
	arena.player_clean_area(position, float(stats["slam_radius"]), 0.7)
	shield = minf(120.0, shield + float(stats["slam_shield"]))
	shield_timer = 8.0
	arena.spawn_slam_fx(position, float(stats["slam_radius"]))
	arena.add_shake(0.4)
	_play_model_action("bucket_slam", 2, 1.0, _aim_direction())
	AudioManager.play_sfx_var("slam", 1.0, 0.05, 0.0, 0.08)
	return true


func try_dash() -> bool:
	if not alive or dash_charges <= 0 or dash_time > 0.0:
		return false
	var dir := Vector3.ZERO
	if arena.bot_enabled:
		dir = arena.get_bot_dash_dir()
	else:
		var mv := Vector2.ZERO
		if input_enabled and arena.is_player_control_active():
			mv = Input.get_vector("move_left", "move_right", "move_up", "move_down")
		dir = Vector3(mv.x, 0.0, mv.y)
	if dir.length() < 0.15:
		dir = _last_dir
	dir = dir.normalized()
	dash_dir = dir
	dash_time = DASH_DURATION
	_dash_elapsed = 0.0
	register_ability_chain("dash")
	_dash_fx_timer = 0.0
	invuln = maxf(invuln, 0.34)
	_dash_hit_store = {}
	dash_charges -= 1
	if dash_charges == int(stats.get("dash_charges", 1)) - 1:
		# just spent the last available charge
		dash_recharge_left = float(stats.get("dash_cd", 3.6))
	if absf(dir.x) > 0.1:
		sprite.flip_h = dir.x < 0.0
	arena.spawn_soap_fx(position, 1.4)
	_play_model_action("soap_dash", 2, 1.0, dir)
	AudioManager.play_sfx_var("dash", 1.0, 0.08, -2.0, 0.06)
	return true


# ---------------------------------------------------------------------------
# Damage, health, rewards
# ---------------------------------------------------------------------------

func take_damage(amount: float, opts: Dictionary = {}) -> bool:
	if not alive or not arena.is_player_vulnerable():
		return false
	if not bool(opts.get("ignore_invuln", false)):
		if invuln > 0.0 or dash_time > 0.0:
			return false
	var dmg := maxf(0.0, amount) * float(stats.get("damage_taken_mult", 1.0))
	if dmg <= 0.0:
		return false
	if shield > 0.0:
		var absorbed := minf(shield, dmg)
		shield -= absorbed
		dmg -= absorbed
		if absorbed > 0.0:
			invuln = maxf(invuln, 0.16)
		if shield <= 0.0:
			shield = 0.0
			shield_timer = 0.0
	if dmg > 0.0:
		hp -= dmg
		hit_flash = maxf(hit_flash, HIT_FLASH_TIME)
		combo_count = 0
		combo_timer = 0.0
		if not bool(opts.get("ignore_invuln", false)):
			invuln = 0.34
		arena.on_player_hurt(dmg, bool(opts.get("silent", false)))
		if hp <= 0.0:
			hp = 0.0
			_die()
			return true
		_play_model_action("hurt", 3, HURT_CLIP_SPEED)
	return dmg > 0.0


func get_combo_damage_mult() -> float:
	return 1.0 + 0.025 * float(mini(combo_count, MAX_COMBO))


func get_ability_chain_mult() -> float:
	return 1.0 + 0.08 * float(mini(ability_chain, MAX_ABILITY_CHAIN))


func register_ability_chain(source: String) -> void:
	if source == last_ability:
		ability_chain = maxi(1, mini(MAX_ABILITY_CHAIN, ability_chain))
		ability_chain_timer = ABILITY_CHAIN_WINDOW
		return
	if ability_chain_timer > 0.0:
		ability_chain = mini(MAX_ABILITY_CHAIN, ability_chain + 1)
	else:
		ability_chain = 1
	last_ability = source
	ability_chain_timer = ABILITY_CHAIN_WINDOW


func register_combo_hit() -> void:
	if combo_timer <= 0.0:
		combo_count = 1
	else:
		combo_count = mini(MAX_COMBO, combo_count + 1)
	combo_timer = COMBO_WINDOW
	combo_peak = maxi(combo_peak, combo_count)


func _die() -> void:
	if not alive:
		return
	alive = false
	input_enabled = false
	if _model_ok and model != null:
		_model_locked_loop = "defeat"
		_model_busy = false
		_model_busy_left = 0.0
		model.set_hit_flash(0.0)
		model.play_action("defeat", 1.0)
		model.set_tint(Color(0.62, 0.55, 0.7), 0.9)
		visual.rotation.z = 0.0
		visual.position.y = 0.0
		visual.scale = Vector3.ONE
	else:
		visual.rotation.z = 1.25
		visual.position.y = 0.1
		sprite.modulate = Color(0.62, 0.55, 0.7, 0.9)
	shield_ring.visible = false
	if aim_marker != null:
		aim_marker.visible = false
	arena.on_player_died()


func heal(amount: float) -> void:
	if not alive:
		return
	hp = minf(float(stats.get("max_hp", 100.0)), hp + maxf(0.0, amount))


func add_xp(amount: float) -> void:
	if amount <= 0.0:
		return
	xp += amount * float(stats.get("xp_mult", 1.0))
	var leveled := false
	while xp >= xp_to_next:
		xp -= xp_to_next
		level += 1
		# Pace: ~5-7 level-ups per 600s shift
		# sqrt curve: ~12s * sqrt(level) + 4s base per level
		xp_to_next = float(int(round(12.0 * pow(float(level), 0.5) + 4.0)))
		pending_levelups += 1
		leveled = true
	if leveled:
		arena.on_player_level_up(level, pending_levelups)


func add_gold(amount: float) -> int:
	var g := int(round(amount * float(stats.get("gold_mult", 1.0))))
	gold += g
	return g


func apply_upgrade(id: String) -> void:
	if not GameData.UPGRADES.has(id):
		return
	var def: Dictionary = GameData.UPGRADES[id]
	if int(upgrades.get(id, 0)) >= int(def.get("max_level", 1)):
		return
	upgrades[id] = int(upgrades.get(id, 0)) + 1
	pending_levelups = maxi(0, pending_levelups - 1)
	recompute_stats()
	if id == "max_hp":
		heal(20.0)
	if id == "dash_charge":
		dash_charges = mini(int(stats.get("dash_charges", 1)), dash_charges + 1)
	if xp >= xp_to_next:
		# banked XP may trigger another level immediately
		var extra_levels := 0
		while xp >= xp_to_next:
			xp -= xp_to_next
			level += 1
			xp_to_next = float(int(round(16.0 * pow(1.27, float(level - 1)))))
			pending_levelups += 1
			extra_levels += 1
		if extra_levels > 0:
			arena.on_player_level_up(level, pending_levelups)


func get_upgrade_level(id: String) -> int:
	return int(upgrades.get(id, 0))


# ---------------------------------------------------------------------------
# Autoplay bot
# ---------------------------------------------------------------------------

func _bot_think() -> void:
	if not alive:
		return
	# The bot "clicks" the same mouse combos a player would.
	var mop_r := float(stats["mop_range"])
	if _attack_cd <= 0.0 and dash_time <= 0.0 and arena.count_enemies_near(position, mop_r * 0.92) >= 1:
		try_mop_attack()
	if bucket_cd <= 0.0 and dash_time <= 0.0:
		var bucket_r: float = maxf(mop_r * 1.05, float(stats["slam_radius"]) * 0.78)
		var near_bucket: int = arena.count_enemies_near(position, bucket_r * 0.85)
		if bucket_combo == 1 and bucket_combo_timer > 0.0 and near_bucket >= 1:
			try_bucket_attack()
		elif bucket_combo == 0 and (near_bucket >= 2 or (near_bucket >= 1 and hp < float(stats["max_hp"]) * 0.72)):
			try_bucket_attack()
	var spin_r := float(stats["spin_radius"])
	if spin_cd_left <= 0.0 and arena.count_enemies_near(position, spin_r * 0.82) >= 1:
		try_spin()
	var slam_r := float(stats["slam_radius"])
	var near_slam: int = arena.count_enemies_near(position, slam_r * 0.86)
	if slam_cd_left <= 0.0 and (near_slam >= 2 or (near_slam >= 1 and hp < float(stats["max_hp"]) * 0.62)):
		try_slam()
	if dash_charges > 0 and dash_time <= 0.0:
		var close: int = arena.count_enemies_near(position, 2.0)
		if close >= 2 or (close >= 1 and hp < float(stats["max_hp"]) * 0.5):
			try_dash()
