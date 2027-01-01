class_name ArenaController
extends Node3D
## Reusable 2.5D arena engine. Reads a RoomConfig and runs shift, boss, chat and upgrades.

const X_MIN := -10.2
const X_MAX := 4.1
const Z_MIN := -3.55
const Z_MAX := 4.7
const CAMERA_CENTER := Vector3(-2.75, 0.15, -0.7)
const CAMERA_OFFSET := Vector3(0.0, 10.7, 9.1)
const CAMERA_SIZE := 13.8
const PLAYER_START := Vector3(-2.75, 0.0, 1.15)
const BOSS_SPAWN_A := Vector3(-2.75, 0.0, -2.15)
const BOSS_SPAWN_B := Vector3(-2.75, 0.0, 2.0)
const ARENA_CENTER := Vector3(-2.75, 0.0, 0.45)
const MAX_ACTIVE_ENEMIES := 85
const MAX_MESSES_ACTIVE := 8
const MAX_PICKUPS := 220
const MAX_TELEGRAPHS := 40
const MAX_HAZARDS := 28
const ENEMY_SCENE := preload("res://scenes/enemies/enemy_base.tscn")
const BOSS_SCENE := preload("res://scenes/enemies/boss_base.tscn")
const HUD_SCENE := preload("res://scenes/ui/live_chat_hud.tscn")

# --- run identity ---
var mode: String = "campaign"
var room_id: String = "room_01_courtyard"
var config: RoomConfig
var is_infinite: bool = false
var short_shift: bool = false
var bot_enabled: bool = false

# --- state machine ---
var state: String = "shift" # shift, boss, victory_pending, victory, defeat, defeat_pending
var elapsed_shift: float = 0.0
var elapsed_boss: float = 0.0
var total_time: float = 0.0
var intro_timer: float = 1.8
var victory_timer: float = 0.0
var defeat_timer: float = 0.0
var ending_shown: bool = false
var upgrade_open: bool = false
var _last_result: Dictionary = {}

# --- stats ---
var stats: Dictionary = {
	"messes_cleaned": 0, "enemies_killed": 0, "gold": 0, "damage_dealt": 0.0, "damage_taken": 0.0,
	"bosses_defeated": 0, "perfect_clean": false, "clear_time": 0.0, "peak_viewers": 0, "chaos_stacks": 0,
	"elites_killed": 0,
}
var clean_count: int = 0
var spotless_advantage: bool = false
var _clean_bonus_done: bool = false

# --- systems ---
var rng := RandomNumberGenerator.new()
var player: Janitor
var boss: ArenaBoss = null
var enemies: Array = []
var modifier_manager: ModifierManager
var chat_director: ChatDirector
var hud: CanvasLayer
var camera: Camera3D
var env_node: WorldEnvironment
var sun: DirectionalLight3D

# --- world nodes ---
var ground_root: Node3D
var decor_root: Node3D
var entities_root: Node3D
var fx_root: Node3D
var pickup_root: Node3D
var floor_mat: StandardMaterial3D
var wall_mat: StandardMaterial3D
var floor_mesh: MeshInstance3D
var back_wall: MeshInstance3D
var side_wall_l: MeshInstance3D
var side_wall_r: MeshInstance3D
var trim_mat: StandardMaterial3D
var rug_mesh: MeshInstance3D

# --- gameplay collections ---
var messes: Array = []
var pickups: Array = []
var projectiles: Array = []
var telegraphs: Array = []
var hazards: Array = []
var beams: Array = []
var warning_lines: Array = []
var transients: Array = []
var _wave_timer: float = 1.6
var _mess_timer: float = 0.4
var _ambient_hazard_timer: float = 4.0
var _infinite_rotate_timer: float = 60.0
var _theme_cycle: Array = []
var _theme_index: int = 0
var _clean_bubble_timer: float = 0.0
var _death_sfx_timer: float = 0.0
var _boss_hit_sfx_timer: float = 0.0
var _hurt_sfx_timer: float = 0.0
var _dot_sfx_timer: float = 0.0

# --- camera shake ---
var _shake_time: float = 0.0
var _shake_total: float = 0.0
var _shake_strength: float = 0.0
var _cam_base_pos: Vector3

# --- FX pools ---
var _dmg_pool: Array = []
var _dmg_active: Array = []
var _label_font: Font
var _debug_seconds: float = 0.0
var _trace_bucket: int = -1
var _dbg_upgrade_done: bool = false
var _dbg_win_done: bool = false
var _dbg_ko_done: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	room_id = GameManager.current_room_id
	mode = GameManager.current_mode
	is_infinite = (mode == "infinite") or room_id == GameManager.INFINITE_ID
	short_shift = (mode == "short")
	bot_enabled = GameManager.cli.has("bot")
	rng.seed = 0xA11CE + (hash(room_id) & 0xFFFF)
	if bot_enabled:
		rng.seed = 0xB077 + (hash(room_id) & 0xFFFF) + int(GameManager.cli.get("seed", "0"))
	_label_font = load("res://assets/fonts/LilitaOne-Regular.ttf") if ResourceLoader.exists("res://assets/fonts/LilitaOne-Regular.ttf") else ThemeDB.fallback_font
	_setup_config()
	_build_world_base()
	_build_decor()
	_build_systems()
	_start_music()
	_initial_spawns()
	if GameManager.cli.has("dev-keys"):
		pass


func _setup_config() -> void:
	var raw: RoomConfig = GameManager.get_room_config(GameManager.INFINITE_ID if is_infinite else room_id)
	if raw == null:
		raw = GameManager.get_room_config("room_01_courtyard")
	if is_infinite:
		config = raw.duplicate(true)
		_theme_cycle = [raw.duplicate(true)]
		for rid in GameManager.ROOM_ORDER:
			var c: RoomConfig = GameManager.get_room_config(rid)
			if c:
				_theme_cycle.append(c)
		_theme_index = 0
		_merge_theme_fields(_theme_cycle[0])
	else:
		config = raw.duplicate(true)
		if short_shift:
			config.shift_duration = 120.0
			config.boss_duration = 60.0
			config.poll_interval = 30.0
			config.poll_duration = 6.0
	# runtime markers (not saved)
	config.boss_hp = config.boss_hp if config.boss_hp > 0.0 else 1000.0
	# optional debug phase skip for screenshots/tests
	if GameManager.cli.has("start-phase"):
		var ph: String = str(GameManager.cli["start-phase"])
		if ph == "boss" and not is_infinite:
			elapsed_shift = config.shift_duration - 0.2
		elif ph == "late" and not is_infinite:
			elapsed_shift = config.shift_duration * 0.72
		elif ph == "poll":
			elapsed_shift = maxf(elapsed_shift, config.poll_interval - 1.2)


func _merge_theme_fields(src: RoomConfig) -> void:
	config.arena_theme = src.arena_theme
	config.floor_texture = src.floor_texture
	config.wall_texture = src.wall_texture
	config.rug_texture = src.rug_texture
	config.background_color = src.background_color
	config.floor_tint = src.floor_tint
	config.wall_tint = src.wall_tint
	config.light_color = src.light_color
	config.accent_color = src.accent_color
	config.theme_color = src.theme_color
	config.particle_color = src.particle_color
	config.props = src.props
	config.banner_texture = src.banner_texture
	config.hazard_texture = src.hazard_texture
	config.mess_texture = src.mess_texture
	config.hazard_type = src.hazard_type
	config.hazard_interval = src.hazard_interval
	config.enemy_pool = src.enemy_pool.duplicate(true)
	config.ambient_particle = src.ambient_particle


# ===========================================================================
# WORLD
# ===========================================================================

func _build_world_base() -> void:
	camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = CAMERA_SIZE
	camera.near = 0.1
	camera.far = 60.0
	camera.current = true
	add_child(camera)
	_cam_base_pos = CAMERA_CENTER + CAMERA_OFFSET
	camera.position = _cam_base_pos
	camera.look_at(CAMERA_CENTER, Vector3.UP)

	env_node = WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = config.background_color
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = config.light_color.lerp(Color(0.4, 0.36, 0.62), 0.5)
	env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env_node.environment = env
	add_child(env_node)

	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52.0, -28.0, 0.0)
	sun.light_color = config.light_color
	sun.light_energy = 0.96
	sun.shadow_enabled = false
	add_child(sun)

	ground_root = Node3D.new()
	ground_root.name = "Ground"
	add_child(ground_root)
	fx_root = Node3D.new()
	fx_root.name = "FX"
	add_child(fx_root)
	entities_root = Node3D.new()
	entities_root.name = "Entities"
	add_child(entities_root)
	pickup_root = Node3D.new()
	pickup_root.name = "Pickups"
	add_child(pickup_root)
	decor_root = Node3D.new()
	decor_root.name = "Decor"
	add_child(decor_root)

	# --- materials ---
	floor_mat = StandardMaterial3D.new()
	floor_mat.albedo_texture = load("res://assets/textures/%s.png" % config.floor_texture)
	floor_mat.albedo_color = config.floor_tint
	floor_mat.uv1_scale = Vector3(10.5, 6.4, 1.0)
	# (Y scale is tuned to the visible floor depth below)
	floor_mat.roughness = 1.0
	floor_mat.metallic_specular = 0.05
	floor_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC

	wall_mat = StandardMaterial3D.new()
	wall_mat.albedo_texture = load("res://assets/textures/%s.png" % config.wall_texture)
	wall_mat.albedo_color = config.wall_tint
	wall_mat.uv1_scale = Vector3(7.8, 2.2, 1.0)
	wall_mat.roughness = 1.0
	wall_mat.metallic_specular = 0.05

	trim_mat = StandardMaterial3D.new()
	trim_mat.albedo_color = config.light_color.darkened(0.5).lerp(config.theme_color, 0.3)
	trim_mat.roughness = 0.85

	# floor: starts just behind the wall face and extends past the front of the camera view
	floor_mesh = MeshInstance3D.new()
	var fpm := PlaneMesh.new()
	fpm.size = Vector2(26.2, 14.9)
	floor_mesh.mesh = fpm
	floor_mesh.material_override = floor_mat
	floor_mesh.position = Vector3(-2.7, 0.0, 2.25)
	ground_root.add_child(floor_mesh)

	# back wall (front face at z = -4.95)
	back_wall = MeshInstance3D.new()
	var bw := BoxMesh.new()
	bw.size = Vector3(26.2, 4.6, 0.8)
	back_wall.mesh = bw
	back_wall.material_override = wall_mat
	back_wall.position = Vector3(-2.7, 2.3, -5.35)
	ground_root.add_child(back_wall)

	# wall cap + skirting
	_add_box(ground_root, Vector3(26.5, 0.32, 1.05), Vector3(-2.7, 4.74, -5.3), trim_mat)
	_add_box(ground_root, Vector3(26.2, 0.36, 0.16), Vector3(-2.7, 0.18, -4.98), trim_mat)
	# decorative pilasters along the back wall
	for cx in [-12.4, -8.0, -4.6, -0.8, 2.4, 5.6, 9.0]:
		_add_box(ground_root, Vector3(0.52, 4.6, 0.38), Vector3(cx, 2.3, -4.78), trim_mat)
		_add_box(ground_root, Vector3(0.74, 0.26, 0.5), Vector3(cx, 4.3, -4.74), trim_mat)
		_add_box(ground_root, Vector3(0.74, 0.26, 0.5), Vector3(cx, 0.16, -4.74), trim_mat)

	# side walls
	side_wall_l = MeshInstance3D.new()
	var swl := BoxMesh.new()
	swl.size = Vector3(0.8, 2.3, 15.4)
	side_wall_l.mesh = swl
	side_wall_l.material_override = wall_mat
	side_wall_l.position = Vector3(-15.6, 1.15, -0.2)
	ground_root.add_child(side_wall_l)
	side_wall_r = MeshInstance3D.new()
	side_wall_r.mesh = swl
	side_wall_r.material_override = wall_mat
	side_wall_r.position = Vector3(10.2, 1.15, -0.2)
	ground_root.add_child(side_wall_r)
	_add_box(ground_root, Vector3(0.95, 0.24, 15.6), Vector3(-15.55, 2.4, -0.2), trim_mat)
	_add_box(ground_root, Vector3(0.95, 0.24, 15.6), Vector3(10.15, 2.4, -0.2), trim_mat)

	# rug
	rug_mesh = MeshInstance3D.new()
	var rpm := PlaneMesh.new()
	rpm.size = Vector2(12.6, 2.5)
	rug_mesh.mesh = rpm
	rug_mesh.position = Vector3(-2.7, 0.025, 0.55)
	ground_root.add_child(rug_mesh)
	_update_rug()


func _add_box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	m.mesh = bm
	m.material_override = mat
	m.position = pos
	parent.add_child(m)
	return m


func _update_rug() -> void:
	if rug_mesh == null:
		return
	if config.rug_texture.is_empty() or not ResourceLoader.exists("res://assets/textures/%s.png" % config.rug_texture):
		rug_mesh.visible = false
		return
	rug_mesh.visible = true
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = load("res://assets/textures/%s.png" % config.rug_texture)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1, 1, 1, 0.96)
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	rug_mesh.material_override = mat


func _build_decor() -> void:
	for c in decor_root.get_children():
		c.queue_free()
	# colors
	env_node.environment.background_color = config.background_color
	env_node.environment.ambient_light_color = config.light_color.lerp(Color(0.4, 0.36, 0.62), 0.5)
	env_node.environment.ambient_light_color.a = 1.0
	sun.light_color = config.light_color
	floor_mat.albedo_texture = load("res://assets/textures/%s.png" % config.floor_texture)
	floor_mat.albedo_color = config.floor_tint
	wall_mat.albedo_texture = load("res://assets/textures/%s.png" % config.wall_texture)
	wall_mat.albedo_color = config.wall_tint
	trim_mat.albedo_color = config.light_color.darkened(0.55).lerp(config.theme_color, 0.25)
	_update_rug()

	# Stone pillars at the visible corners of the diorama
	_add_decor_sprite("prop_pillar", Vector3(-13.15, 0.0, -4.0), 5.5, Color(1, 1, 1, 1), 0.0)
	_add_decor_sprite("prop_pillar", Vector3(7.9, 0.0, -4.0), 5.5, Color(1, 1, 1, 1), 0.0)
	# Wall banners hanging in the gaps between pilasters
	var banner_ref: String = config.banner_texture if not config.banner_texture.is_empty() else "prop_banner"
	_add_banner(Vector3(-2.7, 2.25, -4.88), 2.75)
	_add_banner(Vector3(-6.3, 2.15, -4.88), 2.35)
	_add_banner(Vector3(0.8, 2.15, -4.88), 2.35)

	# Standing torches along the back wall with warm glow
	var torch_xs: Array = [-10.2, -4.6, 2.4, 5.6]
	for tx in torch_xs:
		_add_decor_sprite("prop_torch", Vector3(tx, 0.0, -4.32), 3.1, Color.WHITE, 0.0)
		var glow := SpriteFactory.billboard("fx_glow", Vector2(3.8, 3.8), Color(1.0, 0.62, 0.28, 0.4), true)
		glow.position = Vector3(tx, 3.55, -4.15)
		decor_root.add_child(glow)
		var light := OmniLight3D.new()
		light.position = Vector3(tx, 3.4, -3.5)
		light.light_color = config.light_color.lerp(Color(1.0, 0.62, 0.3), 0.65)
		light.light_energy = 2.4
		light.omni_range = 8.5
		light.omni_attenuation = 1.25
		light.shadow_enabled = false
		decor_root.add_child(light)

	# Theme props along the left margin and the back corners of the play field
	var prop_heights := {
		"prop_barrel": 1.65, "prop_crate": 1.5, "prop_gargoyle": 2.3, "prop_pillar": 4.2,
		"prop_banner": 2.4, "prop_bookshelf": 3.1, "prop_cauldron": 1.55, "prop_throne": 3.0,
		"prop_table": 1.45, "prop_weapons_rack": 1.85, "prop_bones": 0.95, "prop_gold_pile": 1.15,
		"prop_alembic": 1.9, "prop_torch": 2.2,
	}
	var slots: Array = [
		{"pos": Vector3(-11.3, 0.0, -1.85), "max_h": 2.45, "flip": false},
		{"pos": Vector3(-11.25, 0.0, 1.0), "max_h": 2.2, "flip": false},
		{"pos": Vector3(-11.3, 0.0, 3.65), "max_h": 2.2, "flip": false},
		{"pos": Vector3(-6.3, 0.0, -4.12), "max_h": 1.72, "flip": false},
		{"pos": Vector3(0.8, 0.0, -4.12), "max_h": 1.72, "flip": false},
		{"pos": Vector3(4.0, 0.0, -4.12), "max_h": 1.9, "flip": true},
	]
	var usable_props: Array = []
	for p in config.props:
		if str(p) != "prop_banner" and str(p) != "prop_pillar" and str(p) != "prop_torch":
			usable_props.append(str(p))
	for i in range(mini(slots.size(), usable_props.size())):
		var ref: String = str(usable_props[i])
		if not prop_heights.has(ref):
			continue
		var slot: Dictionary = slots[i]
		var h: float = minf(float(prop_heights[ref]), float(slot["max_h"]))
		var node := _add_decor_sprite(ref, slot["pos"], h, Color.WHITE, 0.0, bool(slot["flip"]))
		# soft contact shadow so props sit in the room
		var sh := SpriteFactory.make_shadow(h * 0.66, h * 0.26, 0.55)
		sh.position = slot["pos"] + Vector3(0, 0.03, 0)
		decor_root.add_child(sh)

	_build_ambient_particles()


func _add_decor_sprite(tex_ref: String, pos: Vector3, height: float, tint: Color = Color.WHITE, y_off: float = 0.0, flip_h: bool = false) -> Sprite3D:
	var root := Node3D.new()
	root.position = pos + Vector3(0, y_off, 0)
	decor_root.add_child(root)
	var sp := SpriteFactory.make_sprite3d(tex_ref, height, tint, flip_h)
	sp.flip_h = flip_h
	root.add_child(sp)
	return sp


func _add_banner(pos: Vector3, height: float) -> void:
	var ref: String = config.banner_texture if not config.banner_texture.is_empty() else "prop_banner"
	var sp := SpriteFactory.make_sprite3d(ref, height)
	sp.position = pos + Vector3(0, height * 0.5, 0)
	sp.modulate = Color(1.0, 0.92, 0.86) if config.arena_theme in ["throne_room", "great_hall"] else Color(1, 1, 1)
	decor_root.add_child(sp)


func _build_ambient_particles() -> void:
	var kind: String = config.ambient_particle
	var p := CPUParticles3D.new()
	p.name = "AmbientParticles"
	p.amount = 48
	p.lifetime = 5.0
	p.preprocess = 3.0
	p.position = Vector3(-2.7, 3.0, 0.1)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(8.6, 0.5, 4.4)
	p.local_coords = true
	p.one_shot = false
	p.explosiveness = 0.0
	p.randomness = 0.6
	p.initial_velocity_min = 0.25
	p.initial_velocity_max = 0.8
	p.gravity = Vector3(0, 0.12, 0)
	p.scale_amount_min = 0.25
	p.scale_amount_max = 0.65
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.disable_receive_shadows = true
	var quad := QuadMesh.new()
	var col: Color = config.particle_color
	match kind:
		"rain":
			p.amount = 120
			p.lifetime = 1.3
			p.position = Vector3(-2.7, 5.9, 0.2)
			p.emission_box_extents = Vector3(9.5, 0.3, 5.2)
			p.direction = Vector3(0.12, -1, 0)
			p.spread = 3.0
			p.initial_velocity_min = 7.5
			p.initial_velocity_max = 10.5
			p.gravity = Vector3(0, -3.0, 0)
			p.scale_amount_min = 0.45
			p.scale_amount_max = 0.9
			quad.size = Vector2(0.035, 0.42)
			mat.albedo_texture = null
			mat.albedo_color = col
			mat.albedo_color.a = 0.42
			mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		"bubbles":
			p.direction = Vector3(0, 1, 0)
			p.spread = 25.0
			p.initial_velocity_min = 0.35
			p.initial_velocity_max = 0.95
			p.gravity = Vector3(0, 0.25, 0)
			p.scale_amount_min = 0.4
			p.scale_amount_max = 1.25
			quad.size = Vector2(0.34, 0.34)
			mat.albedo_texture = SpriteFactory.resolve_texture("fx_bubble")
			mat.albedo_color = Color(col.r, col.g, col.b, 0.88)
			mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		"drips":
			p.amount = 64
			p.lifetime = 2.4
			p.position = Vector3(-2.7, 4.4, 0.2)
			p.emission_box_extents = Vector3(9.0, 0.2, 4.6)
			p.direction = Vector3(0, -1, 0)
			p.spread = 5.0
			p.initial_velocity_min = 1.2
			p.initial_velocity_max = 2.4
			p.gravity = Vector3(0, -1.5, 0)
			p.scale_amount_min = 0.3
			p.scale_amount_max = 0.65
			quad.size = Vector2(0.08, 0.3)
			mat.albedo_texture = null
			mat.albedo_color = Color(0.68, 0.86, 0.95, 0.5)
			mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		"motes":
			p.amount = 42
			p.lifetime = 6.0
			p.position = Vector3(-2.7, 1.9, 0.1)
			p.emission_box_extents = Vector3(9.0, 1.7, 4.6)
			p.direction = Vector3(0, 1, 0)
			p.spread = 40.0
			p.initial_velocity_min = 0.15
			p.initial_velocity_max = 0.5
			p.gravity = Vector3(0, 0.08, 0)
			p.scale_amount_min = 0.25
			p.scale_amount_max = 0.7
			quad.size = Vector2(0.28, 0.28)
			mat.albedo_texture = SpriteFactory.resolve_texture("fx_glow")
			mat.albedo_color = Color(col.r, col.g, col.b, 0.58)
			mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
			mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		_:
			# embers / sparks
			p.amount = 36
			p.lifetime = 4.5
			p.position = Vector3(-2.7, 1.4, 0.1)
			p.emission_box_extents = Vector3(9.0, 1.0, 4.5)
			p.direction = Vector3(0, 1, 0)
			p.spread = 35.0
			p.initial_velocity_min = 0.2
			p.initial_velocity_max = 0.75
			p.gravity = Vector3(0, 0.28, 0)
			p.scale_amount_min = 0.2
			p.scale_amount_max = 0.62
			quad.size = Vector2(0.22, 0.22)
			mat.albedo_texture = SpriteFactory.resolve_texture("fx_glow")
			mat.albedo_color = Color(col.r, col.g, col.b, 0.75)
			mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
			mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	quad.material = mat
	p.mesh = quad
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	decor_root.add_child(p)


func _start_music() -> void:
	if AudioManager == null:
		return
	if is_infinite:
		AudioManager.play_music("infinite")
	else:
		AudioManager.play_music(str(config.music_shift) if not config.music_shift.is_empty() else "shift")


# ===========================================================================
# SYSTEMS / STARTUP
# ===========================================================================

func _build_systems() -> void:
	player = Janitor.new()
	player.name = "Janitor"
	player.setup(self)
	player.position = PLAYER_START
	entities_root.add_child(player)

	modifier_manager = ModifierManager.new()
	modifier_manager.name = "ModifierManager"
	add_child(modifier_manager)
	modifier_manager.setup(self)

	chat_director = ChatDirector.new()
	chat_director.name = "ChatDirector"
	add_child(chat_director)
	chat_director.setup(self, config.poll_interval, config.poll_duration, config.viewer_base)

	hud = HUD_SCENE.instantiate()
	hud.name = "HUD"
	hud.setup(self)
	add_child(hud)

	player.recompute_stats()
	# only poll during the shift
	var first_delay: float = float(GameManager.cli.get("first-poll", config.poll_interval))
	if not GameManager.cli.has("first-poll") and str(GameManager.cli.get("start-phase", "")) == "poll":
		first_delay = 0.8
	chat_director.set_polling_enabled(true, first_delay)
	_wave_timer = 1.75
	_mess_timer = 0.35
	_ambient_hazard_timer = maxf(2.4, config.hazard_interval * 0.65)
	_infinite_rotate_timer = 60.0

	if is_infinite:
		hud.show_banner("0xTREAM INFINITE", "No closing time. Chat votes every 45s.", config.accent_color, 2.6)
	else:
		var room_title := "ROOM %d/7  ·  %s" % [config.index, str(config.display_name).to_upper()]
		if short_shift:
			room_title = "SHORT SHIFT  ·  %s" % str(config.display_name).to_upper()
		hud.show_banner(room_title, str(config.subtitle), config.accent_color, 2.4)
	if is_infinite:
		chat_director.emit_chat_line("chat, let's find out how long he lasts")
	# prime first ambient line
	chat_director.emit_chat_line("shift's starting, chat behave")


func _initial_spawns() -> void:
	# A few welcome messes so cleaning is immediately legible.
	for i in 3:
		_spawn_mess(true)
	# light opening enemies once intro ends through the normal spawner


# ===========================================================================
# MAIN LOOP
# ===========================================================================

func _process(delta: float) -> void:
	_debug_seconds += delta
	# debug-only hooks used for automated screenshots/tests
	if GameManager.cli.has("debug-levelup-at") and not _dbg_upgrade_done and player != null and player.alive and total_time >= float(GameManager.cli["debug-levelup-at"]):
		_dbg_upgrade_done = true
		player.add_xp(player.xp_to_next - player.xp + 1.0)
	if GameManager.cli.has("debug-win-at") and not _dbg_win_done and state == "boss" and boss != null and is_instance_valid(boss) and boss.alive and total_time >= float(GameManager.cli["debug-win-at"]):
		_dbg_win_done = true
		boss.take_damage(boss.max_hp * 20.0, player.position, {})
	if GameManager.cli.has("debug-kill-player-at") and not _dbg_ko_done and player != null and player.alive and total_time >= float(GameManager.cli["debug-kill-player-at"]):
		_dbg_ko_done = true
		player.take_damage(99999.0, {"ignore_invuln": true})
	if GameManager.cli.has("debug-end-at") and not _dbg_ko_done and (state == "shift" or state == "boss") and total_time >= float(GameManager.cli["debug-end-at"]):
		_dbg_ko_done = true
		on_defeat("Test run complete.")
	_update_ending_timers(delta)
	if state == "shift" or state == "boss":
		total_time += delta
	# camera shake / positioning
	_update_camera(delta)
	# transient FX and visuals update in all active states
	_update_transients(delta)
	_update_damage_numbers(delta)
	if state == "shift":
		_process_shift(delta)
	elif state == "boss":
		_process_boss_phase(delta)
	elif state == "victory_pending":
		victory_timer -= delta
		_update_pickups(delta)
		if victory_timer <= 0.0:
			_finish_victory()
	# fx systems always run so lingering visuals fade even after ending
	if state != "victory" and state != "defeat":
		_update_world_effects(delta)
	_prune_enemies()
	# roll peak viewers into stats
	if chat_director != null:
		stats["peak_viewers"] = chat_director.peak_viewers
	if GameManager.cli.has("trace"):
		var tb := int(total_time / 5.0)
		if tb != _trace_bucket:
			_trace_bucket = tb
			if state in ["shift", "boss", "victory_pending"]:
				var bhp := -1.0
				if boss != null and is_instance_valid(boss):
					bhp = boss.hp
				print("[TRACE] t=%.1f state=%s hp=%.1f sh=%.1f lvl=%d enemies=%d boss_hp=%.0f clean=%d/%d xp=%.0f/%.0f gold=%d mods=%d" % [total_time, state, player.hp if player != null else 0.0, player.shield if player != null else 0.0, player.level if player != null else 0, _alive_enemy_count(), bhp, clean_count, config.mess_quota, player.xp if player != null else 0.0, player.xp_to_next if player != null else 0.0, player.gold if player != null else 0, modifier_manager.active.size()])


func _process_shift(delta: float) -> void:
	elapsed_shift += delta
	if intro_timer > 0.0:
		intro_timer -= delta
		_update_messes(delta, false)
		_update_pickups(delta)
		_update_damage_numbers_tick_only(delta)
		return
	# regular wave spawning
	_update_wave_spawner(delta)
	_update_messes(delta, true)
	_update_pickups(delta)
	_update_ambient_hazards(delta)
	if is_infinite:
		elapsed_shift = 999999.0
		_infinite_rotate_timer -= delta
		if _infinite_rotate_timer <= 0.0:
			_rotate_infinite_theme()
		return
	if elapsed_shift >= config.shift_duration:
		enter_boss_phase()


func _process_boss_phase(delta: float) -> void:
	elapsed_boss += delta
	_update_pickups(delta)
	if elapsed_boss >= config.boss_duration:
		on_defeat("The boss kept you past closing time.")


func _update_camera(delta: float) -> void:
	if camera == null:
		return
	if _shake_time > 0.0 and GameManager.screen_shake_enabled():
		_shake_time -= delta
		var k := clampf(_shake_time / maxf(0.001, _shake_total), 0.0, 1.0)
		var s := _shake_strength * k * 0.42
		var off := Vector3(rng.randf_range(-s, s), rng.randf_range(-s * 0.45, s * 0.45), rng.randf_range(-s * 0.55, s * 0.55))
		camera.position = _cam_base_pos + off
		if _shake_time <= 0.0:
			camera.position = _cam_base_pos
	else:
		camera.position = _cam_base_pos


func add_shake(amount: float) -> void:
	if not GameManager.screen_shake_enabled():
		return
	_shake_strength = maxf(_shake_strength, amount)
	_shake_total = maxf(0.14, 0.12 + amount * 0.2)
	_shake_time = maxf(_shake_time, _shake_total)


func is_combat_active() -> bool:
	return state == "shift" or state == "boss"


func is_player_control_active() -> bool:
	return is_combat_active() and player != null and player.alive


func is_player_vulnerable() -> bool:
	return is_combat_active() and player != null and player.alive


# ===========================================================================
# PHASE TRANSITIONS
# ===========================================================================

func enter_boss_phase() -> void:
	if state != "shift":
		return
	state = "boss"
	elapsed_boss = 0.0
	elapsed_shift = config.shift_duration
	# Chat is muted during boss overtime; prank hazards are swept away.
	chat_director.set_polling_enabled(false)
	modifier_manager.clear_for_boss()
	_clear_transient_hazards(["ambient", "chat"])
	_clear_all_enemies()
	_clear_messes()
	_clear_projectiles()
	_clear_telegraphs(false)
	_clear_warning_lines()
	_clear_beams()
	# spawn boss
	var spawn_pos := BOSS_SPAWN_A if player.position.z > -0.2 else BOSS_SPAWN_B
	spawn_pos.x = clampf(player.position.x * 0.35 + (-2.5) * 0.65, X_MIN + 2.2, X_MAX - 2.2)
	spawn_pos = clamp_enemy(spawn_pos, 1.2)
	boss = BOSS_SCENE.instantiate() as ArenaBoss
	var hp_override: float = config.boss_hp
	var hp_mult := (0.65 if short_shift else 1.0) * (0.85 if spotless_advantage else 1.0)
	boss.setup(self, config.boss_id, spawn_pos, hp_override, config.enemy_damage_scale * (0.88 if short_shift else 1.0), hp_mult)
	entities_root.add_child(boss)
	stats["peak_viewers"] = maxi(int(stats["peak_viewers"]), chat_director.peak_viewers)
	AudioManager.play_music("boss")
	AudioManager.play_sfx("boss_roar", 0.9, -2.0, 0.4)
	add_shake(0.45)
	var sub := "%s  ·  Defeat the boss before closing time!" % str(config.boss_title)
	if spotless_advantage:
		sub = "SPOTLESS ADVANTAGE! Boss starts at 85% HP."
	hud.show_banner("BOSS OVERTIME: %s" % str(config.boss_name).to_upper(), sub, Color(1.0, 0.55, 0.3), 2.6)
	chat_director.push_event_message("boss")
	spawn_ring_fx(spawn_pos, 3.6, Color(1.0, 0.5, 0.25), 0.45)


func _finish_victory() -> void:
	if ending_shown:
		return
	ending_shown = true
	state = "victory"
	stats["clear_time"] = total_time
	stats["gold"] = player.gold
	stats["peak_viewers"] = maxi(int(stats["peak_viewers"]), chat_director.peak_viewers)
	stats["chaos_stacks"] = modifier_manager.get_chaos_stacks()
	player.input_enabled = false
	AudioManager.play_sfx("victory", 1.0, 0.0, 0.3)
	chat_director.push_event_message("victory")
	var result: Dictionary
	if is_infinite:
		result = {}
	elif short_shift:
		result = {"new_unlock": false, "perk": {}, "next_room_id": GameManager.get_next_room_id(room_id), "campaign_finished": false, "new_best_time": false, "short_shift": true}
	else:
		result = GameManager.record_room_clear(room_id, mode, stats)
	_last_result = result
	if not is_infinite and not short_shift and bool(result.get("campaign_finished", false)):
		hud.show_victory_ending(result, stats)
	else:
		hud.show_room_clear(result, stats)
	print("[RESULT] VICTORY room=%s mode=%s time=%.1f messes=%d kills=%d gold=%d hp=%.1f/%.1f level=%d peak=%d spotless=%s" % [room_id, mode, float(stats.get("clear_time", 0.0)), int(stats.get("messes_cleaned", 0)), int(stats.get("enemies_killed", 0)), int(stats.get("gold", 0)), player.hp, float(player.stats.get("max_hp", 100.0)), player.level, int(stats.get("peak_viewers", 0)), str(spotless_advantage)])
	if GameManager.cli.has("exit-on-end"):
		await get_tree().create_timer(0.15).timeout
		get_tree().quit(0)


func on_boss_defeated(boss_node) -> void:
	if state != "boss":
		return
	state = "victory_pending"
	victory_timer = 1.35
	stats["bosses_defeated"] = int(stats.get("bosses_defeated", 0)) + 1
	var bpos: Vector3 = boss_node.position if boss_node != null else Vector3(-2.5, 0, 0)
	boss = null
	_clear_all_enemies()
	_clear_projectiles()
	_clear_telegraphs(false)
	_clear_warning_lines()
	_clear_beams()
	_clear_transient_hazards(["boss", "ambient", "chat"])
	if player != null:
		player.input_enabled = false
		player.invuln = 99.0
	spawn_burst_fx(bpos + Vector3(0, 1.6, 0), Color(1.0, 0.8, 0.35), 4.8)
	spawn_ring_fx(bpos, 6.0, Color(1.0, 0.82, 0.4), 0.65)
	spawn_ring_fx(bpos, 4.2, config.accent_color, 0.5)
	add_shake(0.8)
	AudioManager.stop_music()
	AudioManager.play_sfx("boss_die", 1.0, 0.0, 0.2)
	AudioManager.play_sfx("victory", 1.0, -3.0, 0.2)
	chat_director.push_event_message("victory")
	hud.show_banner("ROOM CLEARED!", "%s has been mopped." % str(config.boss_name), Color(1.0, 0.82, 0.4), 1.8)


func on_boss_phase_changed(phase: int) -> void:
	add_shake(0.45)
	chat_director.push_event_message("boss_phase2")
	hud.show_toast("%s IS ENRAGED!" % str(config.boss_name).to_upper(), Color(1.0, 0.45, 0.35))


func on_player_hurt(amount: float, silent: bool = false) -> void:
	stats["damage_taken"] = float(stats.get("damage_taken", 0.0)) + amount
	if silent:
		_dot_sfx_timer -= get_process_delta_time()
		if _dot_sfx_timer <= 0.0:
			_dot_sfx_timer = 0.55
			AudioManager.play_sfx("sizzle", 1.0, -10.0, 0.3)
	else:
		add_shake(0.28 + minf(0.22, amount * 0.012))
		_hurt_sfx_timer = 0.0
		AudioManager.play_sfx("hurt", rng.randf_range(0.94, 1.06), -1.0, 0.12)
		if amount >= 5.0:
			chat_director.push_event_message("hurt")
	if player != null and player.alive and player.hp <= player.stats["max_hp"] * 0.3:
		chat_director.push_event_message("low_hp")


func on_player_died() -> void:
	if state != "shift" and state != "boss":
		return
	state = "defeat_pending"
	defeat_timer = 1.25
	stats["clear_time"] = total_time
	stats["gold"] = player.gold if player != null else 0
	stats["peak_viewers"] = maxi(int(stats["peak_viewers"]), chat_director.peak_viewers)
	stats["chaos_stacks"] = modifier_manager.get_chaos_stacks()
	modifier_manager.set_process(false)
	chat_director.set_process(false)
	AudioManager.stop_music()
	AudioManager.play_sfx("defeat", 1.0, 0.0, 0.2)
	chat_director.push_event_message("defeat")
	spawn_burst_fx(player.position + Vector3(0, 0.9, 0), Color(0.85, 0.55, 1.0), 2.2)
	add_shake(0.6)
	hud.show_banner("SHIFT FAILED", "Chat is already voting on your replacement.", Color(1.0, 0.38, 0.38), 1.6)


func on_defeat(reason: String) -> void:
	if state != "shift" and state != "boss":
		return
	state = "defeat_pending"
	defeat_timer = 1.0
	stats["clear_time"] = total_time
	stats["gold"] = player.gold if player != null else 0
	stats["peak_viewers"] = maxi(int(stats["peak_viewers"]), chat_director.peak_viewers)
	stats["chaos_stacks"] = modifier_manager.get_chaos_stacks()
	if player != null:
		player.input_enabled = false
	AudioManager.stop_music()
	AudioManager.play_sfx("defeat", 1.0, 0.0, 0.2)
	chat_director.push_event_message("defeat")
	hud.show_banner("TIME'S UP!", reason, Color(1.0, 0.38, 0.38), 1.4)
	_last_result = {"reason": reason}


func _finish_defeat() -> void:
	if ending_shown:
		return
	ending_shown = true
	state = "defeat"
	if is_infinite:
		_last_result = GameManager.record_infinite(stats)
	hud.show_defeat(stats, _last_result)
	print("[RESULT] DEFEAT room=%s mode=%s time=%.1f messes=%d kills=%d gold=%d hp=%.1f/%.1f level=%d peak=%d reason=%s" % [room_id, mode, float(stats.get("clear_time", 0.0)), int(stats.get("messes_cleaned", 0)), int(stats.get("enemies_killed", 0)), int(stats.get("gold", 0)), (player.hp if player != null else 0.0), (float(player.stats.get("max_hp", 100.0)) if player != null else 0.0), (player.level if player != null else 0), int(stats.get("peak_viewers", 0)), str(_last_result.get("reason", ""))])
	if GameManager.cli.has("exit-on-end"):
		await get_tree().create_timer(0.15).timeout
		get_tree().quit(0)


func _update_ending_timers(_delta: float) -> void:
	# defeat countdown is handled in _process for defeat_pending state
	if state == "defeat_pending":
		defeat_timer -= _delta
		if defeat_timer <= 0.0:
			_finish_defeat()


# ===========================================================================
# TARGETING & COMBAT
# ===========================================================================

func clamp_to_arena(pos: Vector3, margin: float = 0.0) -> Vector3:
	return Vector3(clampf(pos.x, X_MIN + margin, X_MAX - margin), 0.0, clampf(pos.z, Z_MIN + margin, Z_MAX - margin))


func clamp_enemy(pos: Vector3, extra: float = 0.0) -> Vector3:
	return Vector3(clampf(pos.x, X_MIN + extra, X_MAX - extra), 0.0, clampf(pos.z, Z_MIN + extra, Z_MAX - extra))


func _alive_enemy_count() -> int:
	var n := 0
	for e in enemies:
		if is_instance_valid(e) and e.alive:
			n += 1
	return n


func _prune_enemies() -> void:
	var i := enemies.size() - 1
	while i >= 0:
		var e = enemies[i]
		if not is_instance_valid(e) or not e.alive:
			enemies.remove_at(i)
		i -= 1


func find_nearest_target(pos: Vector3, reach: float):
	var best = null
	var best_d := INF
	for e in enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var d: float = _planar_dist(pos, e.position) - e.radius * 0.65
		if d <= reach and d < best_d:
			best_d = d
			best = e
	if boss != null and is_instance_valid(boss) and boss.alive:
		var bd: float = _planar_dist(pos, boss.position) - boss.radius * 0.55
		if bd <= reach and bd < best_d:
			best_d = bd
			best = boss
	return best


func count_enemies_near(pos: Vector3, radius: float) -> int:
	var n := 0
	for e in enemies:
		if is_instance_valid(e) and e.alive and _planar_dist(pos, e.position) <= radius + e.radius * 0.4:
			n += 1
	if boss != null and is_instance_valid(boss) and boss.alive and _planar_dist(pos, boss.position) <= radius + boss.radius * 0.5:
		n += 1
	return n


func player_melee_attack(origin: Vector3, dir: Vector3, reach: float, arc_deg: float, dmg: float, knockback: float, source: String) -> int:
	var color := Color(1.0, 0.97, 0.9)
	if source == "spin":
		color = Color(0.82, 0.72, 1.0)
	elif source == "slam" or source.begins_with("bucket"):
		color = Color(1.0, 0.82, 0.45)
	var hits := 0
	var cos_half := cos(deg_to_rad(arc_deg * 0.5))
	# enemies
	for e in enemies.duplicate():
		if not is_instance_valid(e) or not e.alive:
			continue
		var v: Vector3 = e.position - origin
		v.y = 0.0
		var d := v.length()
		if d > reach + e.radius * 0.95 + 0.15:
			continue
		if d > 1.0 and v.normalized().dot(dir) < cos_half:
			continue
		var final_d := dmg * rng.randf_range(0.92, 1.08)
		var crit := rng.randf() < 0.1
		if crit:
			final_d *= 1.6
		e.take_damage(final_d, origin, {"knockback": knockback, "number_color": Color(1.0, 0.88, 0.35) if crit else color, "crit": crit})
		hits += 1
	if boss != null and is_instance_valid(boss) and boss.alive:
		var bv: Vector3 = boss.position - origin
		bv.y = 0.0
		var bd := bv.length()
		if bd <= reach + boss.radius * 0.55 + 0.35 and (bd < 1.4 or bv.normalized().dot(dir) >= cos_half - 0.18):
			var bfinal := dmg * rng.randf_range(0.93, 1.07)
			var bcrit := rng.randf() < 0.1
			if bcrit:
				bfinal *= 1.6
			boss.take_damage(bfinal, origin, {"number_color": Color(1.0, 0.88, 0.35) if bcrit else color, "crit": bcrit})
			_hit_boss_feedback(bfinal)
			hits += 1
	# --- FIXME duplicate loop accidentally removed? kept single pass for enemies
	_update_stats_damage(dmg, hits, source)
	if hits > 0:
		AudioManager.play_sfx_var("hit", 1.0, 0.1, -5.0, 0.045)
	if source == "mop" or source.begins_with("bucket"):
		var slash_tint := Color(1.0, 0.82, 0.45, 0.95) if source.begins_with("bucket") else Color(0.86, 0.74, 1.0, 0.95)
		spawn_slash_fx(origin, dir, reach, slash_tint)
	return hits


func player_aoe_attack(origin: Vector3, radius: float, dmg: float, knockback: float, source: String) -> int:
	var color := Color(0.82, 0.72, 1.0) if source == "spin" else Color(1.0, 0.82, 0.45)
	var hits := 0
	for e in enemies.duplicate():
		if not is_instance_valid(e) or not e.alive:
			continue
		if _planar_dist(origin, e.position) <= radius + e.radius * 0.6:
			var final_d := dmg * rng.randf_range(0.94, 1.06) * 1.0
			var crit := rng.randf() < 0.06
			if crit:
				final_d *= 1.5
			e.take_damage(final_d, origin, {"knockback": knockback, "aoe": true, "number_color": Color(1.0, 0.88, 0.35) if crit else color, "crit": crit})
			hits += 1
	if boss != null and is_instance_valid(boss) and boss.alive:
		if _planar_dist(origin, boss.position) <= radius + boss.radius * 0.65:
			var bfinal := dmg * rng.randf_range(0.94, 1.06)
			var bcrit := rng.randf() < 0.06
			if bcrit:
				bfinal *= 1.5
			boss.take_damage(bfinal, origin, {"number_color": color, "crit": bcrit})
			_hit_boss_feedback(bfinal)
			hits += 1
	_update_stats_damage(dmg, hits, source)
	if hits > 0:
		AudioManager.play_sfx_var("hit", 0.9, 0.12, -5.0, 0.05)
	return hits


func player_dash_hit(pos: Vector3, radius: float, dmg: float, hit_set: Dictionary) -> int:
	var hits := 0
	for e in enemies.duplicate():
		if not is_instance_valid(e) or not e.alive:
			continue
		var id: int = e.get_instance_id()
		if hit_set.has(id):
			continue
		if _planar_dist(pos, e.position) <= radius + e.radius * 0.5:
			hit_set[id] = true
			e.take_damage(dmg * rng.randf_range(0.95, 1.05), pos, {"knockback": 0.8, "aoe": true, "number_color": Color(0.62, 0.92, 1.0)})
			hits += 1
	if boss != null and is_instance_valid(boss) and boss.alive:
		var bid := boss.get_instance_id()
		if not hit_set.has(bid) and _planar_dist(pos, boss.position) <= radius + boss.radius * 0.6:
			hit_set[bid] = true
			var d := dmg * rng.randf_range(0.95, 1.05)
			boss.take_damage(d, pos, {"number_color": Color(0.62, 0.92, 1.0)})
			_hit_boss_feedback(d)
			hits += 1
	if hits > 0:
		AudioManager.play_sfx_var("hit", 1.15, 0.1, -6.0, 0.05)
	return hits


func _hit_boss_feedback(amount: float) -> void:
	stats["damage_dealt"] = float(stats.get("damage_dealt", 0.0)) + amount
	_boss_hit_sfx_timer -= 0.016
	if _boss_hit_sfx_timer <= 0.0:
		_boss_hit_sfx_timer = 0.08
		AudioManager.play_sfx("boss_hit", rng.randf_range(0.94, 1.06), -5.0, 0.05)


func _update_stats_damage(base: float, hits: int, _source: String) -> void:
	if hits > 0:
		stats["damage_dealt"] = float(stats.get("damage_dealt", 0.0)) + base * hits


func on_enemy_killed(e) -> void:
	stats["enemies_killed"] = int(stats.get("enemies_killed", 0)) + 1
	if e.elite:
		stats["elites_killed"] = int(stats.get("elites_killed", 0)) + 1
	# drops
	if e.elite:
		spawn_xp_drop(e.position, e.xp_value, 3)
		spawn_gold_drop(e.position, e.gold_value, 2)
		spawn_heal_drop(e.position, 18.0)
	else:
		spawn_xp_drop(e.position, e.xp_value, 1 if e.xp_value <= 5.0 else 2)
		spawn_gold_drop(e.position, e.gold_value, 1)
		if player != null:
			var max_hp: float = float(player.stats.get("max_hp", 100.0))
			var missing_ratio: float = clampf(1.0 - player.hp / maxf(1.0, max_hp), 0.0, 1.0)
			var heal_chance: float = 0.025 + missing_ratio * 0.10
			if rng.randf() < heal_chance:
				spawn_heal_drop(e.position, 8.0 + missing_ratio * 6.0)
	# death fx
	var col: Color = Color(0.86, 0.7, 1.0)
	if e.def.has("proj_color"):
		col = e.def["proj_color"]
	spawn_burst_fx(e.position + Vector3(0, e.display_height * 0.45, 0), col, 0.75 if not e.elite else 1.3)
	AudioManager.play_sfx_var("death", rng.randf_range(0.95, 1.1), 0.1, -10.0, 0.06)


func _clear_all_enemies() -> void:
	for e in enemies:
		if is_instance_valid(e):
			e.alive = false
			e.queue_free()
	enemies.clear()


# ===========================================================================
# WAVES & ENEMY SPAWNING
# ===========================================================================

func _update_wave_spawner(delta: float) -> void:
	if _alive_enemy_count() >= MAX_ACTIVE_ENEMIES:
		_wave_timer = maxf(_wave_timer, 0.3)
		return
	_wave_timer -= delta
	if _wave_timer > 0.0:
		return
	var prog := 0.0
	var room_factor: float = config.spawn_rate_scale
	if is_infinite:
		prog = clampf(total_time / 600.0, 0.0, 1.0)
		room_factor = 1.0 + minf(1.15, total_time / 110.0 * 0.2)
	else:
		prog = clampf(elapsed_shift / maxf(1.0, config.shift_duration), 0.0, 1.0)
	var spawn_mult: float = modifier_manager.get_stat("spawn_rate_mult", 1.0)
	var pace: float = (0.76 + 0.46 * prog) * minf(1.42, room_factor) * spawn_mult
	if (is_infinite and total_time < 45.0) or (not is_infinite and elapsed_shift < 45.0):
		pace = minf(pace, 0.72)
	_wave_timer = clampf(1.65 / maxf(0.2, pace), 0.33, 2.2)
	var budget: float = (1.55 + 3.75 * prog) * room_factor * 1.0
	if (is_infinite and total_time < 45.0) or (not is_infinite and elapsed_shift < 45.0):
		budget = minf(budget, 2.1)
	# group spawn
	var spent := 0.0
	var spawned := 0
	var elite_chance := 0.0
	var pressure_role_added := false
	if prog > 0.32:
		elite_chance = 0.035 + 0.065 * prog
	var guard := 0
	while spent < budget and guard < 12:
		guard += 1
		if _alive_enemy_count() >= MAX_ACTIVE_ENEMIES:
			break
		var eid := _pick_from_pool(config.enemy_pool)
		if eid.is_empty():
			break
		var cost := GameData.enemy_cost(eid)
		if spent + cost > budget + 0.9 and spawned > 0:
			break
		var is_elite := false
		if rng.randf() < elite_chance and _elite_count() < 6:
			is_elite = true
			elite_chance = 0.0
		var pos := _pick_edge_spawn_pos(5.2)
		spawn_enemy(eid, pos, is_elite)
		spent += cost
		spawned += 1
		if prog > 0.45:
			var archetype: String = str(GameData.ENEMIES.get(eid, {}).get("archetype", ""))
			if archetype in ["shooter", "charger"]:
				pressure_role_added = true
	if prog > 0.45 and spawned > 1 and not pressure_role_added:
		var pressure_id := _pick_pressure_role_enemy()
		if not pressure_id.is_empty():
			var cost := GameData.enemy_cost(pressure_id)
			if spent + cost <= budget + 1.25 and _alive_enemy_count() < MAX_ACTIVE_ENEMIES:
				spawn_enemy(pressure_id, _pick_edge_spawn_pos(5.8), false)
				spawned += 1
	if spawned == 0:
		_wave_timer = 0.4


func _pick_pressure_role_enemy() -> String:
	for entry in config.enemy_pool:
		var eid: String = str(entry.get("id", ""))
		if eid.is_empty():
			continue
		var archetype: String = str(GameData.ENEMIES.get(eid, {}).get("archetype", ""))
		if archetype in ["shooter", "charger"]:
			return eid
	return ""


func _elite_count() -> int:
	var n := 0
	for e in enemies:
		if is_instance_valid(e) and e.alive and e.elite:
			n += 1
	return n


func _pick_from_pool(pool: Array) -> String:
	if pool.is_empty():
		return ""
	var total := 0.0
	for p in pool:
		total += float(p.get("weight", 1.0))
	var roll := rng.randf() * total
	for p in pool:
		roll -= float(p.get("weight", 1.0))
		if roll <= 0.0:
			return str(p.get("id", ""))
	return str(pool[pool.size() - 1].get("id", ""))


func _pick_edge_spawn_pos(min_dist_from_player: float = 4.8) -> Vector3:
	var best := Vector3(-2.5, 0.0, -4.5)
	var best_d := -1.0
	for i in 16:
		# Spawn along one of the four borders of the play rectangle.
		var side := rng.randi_range(0, 3)
		var p: Vector3
		match side:
			0: p = Vector3(rng.randf_range(X_MIN + 0.8, X_MAX - 0.8), 0.0, Z_MIN + rng.randf_range(0.35, 1.3))
			1: p = Vector3(rng.randf_range(X_MIN + 0.8, X_MAX - 0.8), 0.0, Z_MAX - rng.randf_range(0.35, 1.3))
			2: p = Vector3(X_MIN + rng.randf_range(0.35, 1.3), 0.0, rng.randf_range(Z_MIN + 0.8, Z_MAX - 0.8))
			_: p = Vector3(X_MAX - rng.randf_range(0.35, 1.3), 0.0, rng.randf_range(Z_MIN + 0.8, Z_MAX - 0.8))
		var d := _planar_dist(p, player.position) if player != null else 99.0
		if d >= min_dist_from_player:
			return clamp_enemy(p)
		if d > best_d:
			best_d = d
			best = p
	return clamp_enemy(best)


func _enemy_scaling_mods(extra: Dictionary = {}) -> Dictionary:
	var mods := {"hp": 1.0, "dmg": 1.0, "speed": 1.0, "xp": 1.0, "gold": 1.0}
	if is_infinite:
		mods["hp"] = 1.0 + total_time / 75.0 * 0.24
		mods["dmg"] = 1.0 + total_time / 120.0 * 0.11
		mods["speed"] = 1.0 + minf(0.24, total_time / 600.0 * 0.2)
		mods["xp"] = 1.0 + minf(1.0, total_time / 360.0 * 0.45)
		mods["gold"] = 1.0 + minf(0.8, total_time / 360.0 * 0.3)
	else:
		mods["hp"] = config.enemy_hp_scale
		mods["dmg"] = config.enemy_damage_scale
		mods["speed"] = config.enemy_speed_scale
		if short_shift:
			# Short Shift is a 3-minute showcase with no perks: slightly gentler combat.
			mods["hp"] *= 0.92
			mods["dmg"] *= 0.86
		# Later rooms have tankier foes, so they also grant more XP/gold to keep pacing.
		mods["xp"] = 1.0 + (config.enemy_hp_scale - 1.0) * 0.8
		mods["gold"] = 1.0 + (config.enemy_hp_scale - 1.0) * 0.35
	for k in extra.keys():
		mods[k] = float(extra[k])
	return mods


func spawn_enemy(enemy_id: String, pos: Vector3, elite: bool = false, mods: Dictionary = {}, summoned_by_boss: bool = false) -> ArenaEnemy:
	if _alive_enemy_count() >= MAX_ACTIVE_ENEMIES + (14 if summoned_by_boss else 0):
		return null
	if not GameData.ENEMIES.has(enemy_id):
		return null
	var final_mods := _enemy_scaling_mods(mods)
	var e := ENEMY_SCENE.instantiate() as ArenaEnemy
	e.setup(self, enemy_id, elite, clamp_enemy(pos, 0.5), final_mods)
	e.summoned_by_boss = summoned_by_boss
	entities_root.add_child(e)
	enemies.append(e)
	return e


func spawn_boss_add(enemy_id: String, pos: Vector3) -> ArenaEnemy:
	var adds := 0
	for e in enemies:
		if is_instance_valid(e) and e.alive and e.summoned_by_boss:
			adds += 1
	if adds >= 9:
		return null
	var e := spawn_enemy(enemy_id, pos, false, {}, true)
	if e:
		spawn_ring_fx(pos, 1.1, config.accent_color, 0.25)
	return e


# ===========================================================================
# MESSES / CLEANING
# ===========================================================================

func _spawn_mess(initial: bool = false) -> void:
	if not is_infinite and clean_count + messes.size() >= config.mess_quota:
		return
	if messes.size() >= MAX_MESSES_ACTIVE:
		return
	var pos := Vector3.ZERO
	var found := false
	for attempt in 18:
		if initial and player != null:
			var angle: float = rng.randf_range(0.0, TAU)
			var distance: float = rng.randf_range(3.0, 4.8)
			pos = clamp_to_arena(player.position + Vector3(cos(angle) * distance, 0.0, sin(angle) * distance))
		else:
			pos = Vector3(rng.randf_range(X_MIN + 1.1, X_MAX - 1.1), 0.0, rng.randf_range(Z_MIN + 1.1, Z_MAX - 1.1))
		if player != null and _planar_dist(pos, player.position) < (2.0 if initial else 2.6):
			continue
		var ok := true
		for m in messes:
			if _planar_dist(m["pos"], pos) < 2.6:
				ok = false
				break
		if ok:
			found = true
			break
	if not found and not initial:
		return
	var radius := rng.randf_range(0.9, 1.2)
	var holder := Node3D.new()
	holder.position = pos + Vector3(0, 0.045, 0)
	holder.rotation.y = rng.randf_range(0.0, TAU)
	fx_root.add_child(holder)
	var quad := SpriteFactory.ground_quad(config.mess_texture, Vector2(radius * 2.55, radius * 2.2), Color(1, 1, 1, 0.97), false, 0.0)
	quad.position = Vector3.ZERO
	holder.add_child(quad)
	var need := rng.randf_range(1.55, 1.95)
	messes.append({
		"pos": pos, "radius": radius, "progress": 0.0, "need": need, "node": holder, "quad": quad,
		"phase": rng.randf() * TAU, "sparkle_timer": 0.0,
	})


func _update_messes(delta: float, allow_cleaning: bool) -> void:
	# spawn new messes during the shift
	if state == "shift" and intro_timer <= 0.0:
		_mess_timer -= delta
		if _mess_timer <= 0.0:
			_mess_timer = config.mess_interval * rng.randf_range(0.82, 1.15)
			_spawn_mess(false)
	if player == null:
		return
	var i := 0
	while i < messes.size():
		var m: Dictionary = messes[i]
		if not is_instance_valid(m["node"]):
			messes.remove_at(i)
			continue
		var node: Node3D = m["node"]
		var pos: Vector3 = m["pos"]
		var d := _planar_dist(pos, player.position)
		var can_clean := allow_cleaning and state == "shift" and player.alive
		if can_clean and d <= float(player.stats["clean_radius"]) + float(m["radius"]) * 0.35:
			m["progress"] = float(m["progress"]) + delta * float(player.stats["clean_speed"])
			_clean_bubble_timer -= delta
			if _clean_bubble_timer <= 0.0:
				_clean_bubble_timer = 0.09
				spawn_soap_fx(pos + Vector3(rng.randf_range(-0.6, 0.6), 0, rng.randf_range(-0.45, 0.45)), 0.62)
			if float(m["progress"]) >= float(m["need"]):
				_complete_mess(m)
				messes.remove_at(i)
				continue
		var f: float = clampf(float(m["progress"]) / float(m["need"]), 0.0, 1.0)
		var pulse := 1.0 + 0.025 * sin(Time.get_ticks_msec() * 0.004 + float(m["phase"]))
		node.scale = Vector3.ONE * lerpf(1.0, 0.56, f) * pulse
		node.rotation.y += delta * (0.25 + 0.5 * f)
		var q: MeshInstance3D = m["quad"]
		if q:
			q.transparency = clampf(f * 0.38, 0.0, 0.38)
		i += 1


func _complete_mess(m: Dictionary) -> void:
	var node = m.get("node")
	var pos: Vector3 = m["pos"]
	if is_instance_valid(node):
		node.queue_free()
	clean_count += 1
	stats["messes_cleaned"] = clean_count
	spawn_xp_drop(pos, 4.0, 2)
	spawn_gold_drop(pos, rng.randi_range(2, 4), 2)
	spawn_ring_fx(pos, 1.5, Color(0.72, 0.92, 1.0), 0.32)
	spawn_burst_fx(pos + Vector3(0, 0.35, 0), Color(0.72, 0.92, 1.0), 0.55)
	AudioManager.play_sfx_var("clean", rng.randf_range(0.96, 1.08), 0.08, -4.0, 0.06)
	chat_director.push_event_message("clean")
	if not is_infinite and not _clean_bonus_done and state == "shift" and clean_count >= config.mess_quota:
		_clean_bonus_done = true
		spotless_advantage = true
		stats["perfect_clean"] = true
		hud.show_toast("SPOTLESS! Boss starts at 85% HP", Color(0.72, 0.95, 0.68))
		hud.show_burst_noise(pos)
		chat_director.emit_chat_line("SPOTLESS?? chat we failed to stop him")
		chat_director.emit_chat_line("boss is gonna be FURIOUS")
		AudioManager.play_sfx("levelup", 1.15, -3.0, 0.2)
		add_shake(0.18)


func player_clean_area(origin: Vector3, radius: float, progress_seconds: float) -> void:
	var i := 0
	while i < messes.size():
		var m: Dictionary = messes[i]
		if _planar_dist(m["pos"], origin) <= radius + float(m["radius"]) * 0.35:
			m["progress"] = float(m["progress"]) + progress_seconds
			if float(m["progress"]) >= float(m["need"]):
				_complete_mess(m)
				messes.remove_at(i)
				continue
		i += 1


func _clear_messes() -> void:
	for m in messes:
		if is_instance_valid(m.get("node")):
			m["node"].queue_free()
	messes.clear()


# ===========================================================================
# PICKUPS
# ===========================================================================

func _pickup_icon(kind: String) -> String:
	match kind:
		"gold": return "res://assets/ui/icon_coin.png"
		"heal": return "res://assets/ui/icon_heart.png"
	return "res://assets/ui/icon_xp.png"


func _spawn_pickup(kind: String, pos: Vector3, value: float, vel: Vector3) -> void:
	if pickups.size() >= MAX_PICKUPS:
		# Auto-collect the oldest pickup instead of dropping it forever.
		_collect_pickup(pickups[0])
		var n0 = pickups[0].get("node")
		if is_instance_valid(n0):
			n0.queue_free()
		pickups.remove_at(0)
	var holder := Node3D.new()
	holder.position = pos + Vector3(0, 0.3, 0)
	pickup_root.add_child(holder)
	var h := 0.44 if kind == "xp" else (0.38 if kind == "gold" else 0.42)
	var sp := SpriteFactory.make_sprite3d(_pickup_icon(kind), h)
	sp.position.y = 0.0
	holder.add_child(sp)
	if kind == "xp":
		sp.modulate = Color(0.92, 0.86, 1.0)
	pickups.append({
		"node": holder, "pos": Vector3(pos.x, 0.0, pos.z), "kind": kind, "value": value,
		"vel": vel, "age": 0.0, "magnet": false, "phase": rng.randf() * TAU, "speed": 0.0,
	})


func spawn_xp_drop(pos: Vector3, total_value: float, count: int = 1) -> void:
	if count <= 1:
		_spawn_pickup("xp", pos, total_value, _rand_drop_vel())
		return
	for i in count:
		var part := total_value / float(count)
		var ang := TAU * float(i) / float(count) + rng.randf_range(-0.4, 0.4)
		_spawn_pickup("xp", pos, part, Vector3(cos(ang), 0, sin(ang)) * rng.randf_range(1.8, 3.4))


func spawn_gold_drop(pos: Vector3, total_value: float, count: int = 1) -> void:
	if count <= 1:
		_spawn_pickup("gold", pos, total_value, _rand_drop_vel())
		return
	for i in count:
		_spawn_pickup("gold", pos, total_value / float(count), _rand_drop_vel())


func spawn_heal_drop(pos: Vector3, value: float) -> void:
	_spawn_pickup("heal", pos, value, _rand_drop_vel())


func _rand_drop_vel() -> Vector3:
	var ang := rng.randf_range(0.0, TAU)
	return Vector3(cos(ang), 0.0, sin(ang)) * rng.randf_range(1.4, 3.2)


func _update_pickups(delta: float) -> void:
	if player == null:
		return
	var i := 0
	while i < pickups.size():
		var p: Dictionary = pickups[i]
		var node: Node3D = p["node"]
		if not is_instance_valid(node):
			pickups.remove_at(i)
			continue
		p["age"] = float(p["age"]) + delta
		var age: float = p["age"]
		var pos: Vector3 = p["pos"]
		if age < 0.28:
			var v: Vector3 = p["vel"]
			pos += v * delta
			p["vel"] = v.move_toward(Vector3.ZERO, 9.0 * delta)
			pos = Vector3(clampf(pos.x, X_MIN + 0.3, X_MAX - 0.3), 0.0, clampf(pos.z, Z_MIN + 0.3, Z_MAX - 0.3))
			p["pos"] = pos
		var to_player := player.position - pos
		to_player.y = 0.0
		var d := to_player.length()
		var pr: float = float(player.stats["pickup_radius"])
		var pickup_kind: String = str(p["kind"])
		if pickup_kind == "heal" and player.hp < float(player.stats["max_hp"]) * 0.75:
			pr *= 1.25
		if not bool(p["magnet"]) and (d <= pr or age > 14.0):
			p["magnet"] = true
		if bool(p["magnet"]):
			p["speed"] = minf(26.0, float(p["speed"]) + delta * (18.0 + age * 12.0))
			pos += to_player.normalized() * maxf(4.0, float(p["speed"])) * delta
			p["pos"] = pos
			d = to_player.length()
		if d <= 0.52 and age > 0.05:
			_collect_pickup(p)
			node.queue_free()
			pickups.remove_at(i)
			continue
		node.position = Vector3(pos.x, 0.28 + sin(age * 4.6 + float(p["phase"])) * 0.1, pos.z)
		i += 1


func _collect_pickup(p: Dictionary) -> void:
	if player == null:
		return
	match str(p["kind"]):
		"xp":
			player.add_xp(float(p["value"]))
			AudioManager.play_sfx_var("xp", rng.randf_range(0.96, 1.08), 0.08, -9.0, 0.05)
		"gold":
			var g := player.add_gold(float(p["value"]))
			stats["gold"] = player.gold
			AudioManager.play_sfx_var("coin", rng.randf_range(0.95, 1.1), 0.08, -6.0, 0.05)
		"heal":
			player.heal(float(p["value"]))
			AudioManager.play_sfx_var("heal", 1.0, 0.06, -4.0, 0.08)
			spawn_burst_fx(player.position + Vector3(0, 0.9, 0), Color(1.0, 0.55, 0.6), 0.65)


# ===========================================================================
# HOSTILE PROJECTILES
# ===========================================================================

func spawn_enemy_projectile(origin: Vector3, dir: Vector3, spd: float, dmg: float, color: Color, _radius: float = 0.55) -> void:
	if projectiles.size() >= 110:
		return
	dir.y = 0.0
	if dir.length() < 0.01:
		return
	dir = dir.normalized()
	var holder := Node3D.new()
	holder.position = Vector3(origin.x, 0.88, origin.z)
	fx_root.add_child(holder)
	var glow := SpriteFactory.billboard("fx_glow", Vector2(1.25, 1.25), Color(color.r, color.g, color.b, 0.75), true)
	holder.add_child(glow)
	var core := SpriteFactory.billboard("fx_spark", Vector2(0.68, 0.68), color.lightened(0.25), false)
	core.position = Vector3(0, 0, 0.01)
	holder.add_child(core)
	projectiles.append({
		"node": holder, "pos": Vector3(origin.x, 0.0, origin.z), "vel": dir * spd, "damage": dmg,
		"color": color, "life": 4.2, "phase": rng.randf() * TAU, "last_trail": 0.0,
	})


func _update_projectiles(delta: float) -> void:
	if player == null:
		return
	var i := projectiles.size() - 1
	while i >= 0:
		var pr: Dictionary = projectiles[i]
		var node: Node3D = pr["node"]
		if not is_instance_valid(node):
			projectiles.remove_at(i)
			i -= 1
			continue
		pr["life"] = float(pr["life"]) - delta
		var vel: Vector3 = pr["vel"]
		var pos: Vector3 = pr["pos"] + vel * delta
		pr["pos"] = pos
		node.position = Vector3(pos.x, 0.88 + sin(float(pr["life"]) * 9.0 + float(pr["phase"])) * 0.06, pos.z)
		node.rotation.y += delta * 3.0
		var dead := float(pr["life"]) <= 0.0 or pos.x < X_MIN - 1.8 or pos.x > X_MAX + 1.8 or pos.z < Z_MIN - 1.8 or pos.z > Z_MAX + 1.8
		if not dead and is_combat_active() and player.alive:
			if _planar_dist(pos, player.position) <= 0.62:
				player.take_damage(float(pr["damage"]))
				spawn_burst_fx(Vector3(pos.x, 0.8, pos.z), pr["color"], 0.55)
				dead = true
		if dead:
			node.queue_free()
			projectiles.remove_at(i)
		i -= 1


func _clear_projectiles() -> void:
	for pr in projectiles:
		if is_instance_valid(pr.get("node")):
			pr["node"].queue_free()
	projectiles.clear()


# ===========================================================================
# TELEGRAPHS / HAZARDS / BEAMS / WARNING LINES
# ===========================================================================

func spawn_telegraph(pos: Vector3, radius: float, delay: float, effect: String, data: Dictionary = {}, color_override = null) -> void:
	if telegraphs.size() >= MAX_TELEGRAPHS:
		# drop oldest visual-only telegraph first, else oldest
		var drop_at := 0
		for i in telegraphs.size():
			if str(telegraphs[i].get("effect", "")) == "visual":
				drop_at = i
				break
		var dropped = telegraphs[drop_at].get("node")
		if is_instance_valid(dropped):
			dropped.queue_free()
		telegraphs.remove_at(drop_at)
	var col: Color = color_override if color_override != null else Color(1.0, 0.4, 0.3, 0.82)
	if data.has("color"):
		col = data["color"]
	var node := SpriteFactory.ground_quad("fx_telegraph", Vector2(radius * 2.2, radius * 2.2), Color(col.r, col.g, col.b, 0.86), true, 0.062)
	node.position = Vector3(pos.x, 0.062, pos.z)
	fx_root.add_child(node)
	telegraphs.append({
		"node": node, "pos": Vector3(pos.x, 0.0, pos.z), "radius": radius, "remaining": delay, "total": delay,
		"effect": effect, "data": data.duplicate(true), "color": col, "owner": str(data.get("owner", "boss")),
		"phase": rng.randf() * TAU,
	})


func _update_telegraphs(delta: float) -> void:
	var i := 0
	while i < telegraphs.size():
		var t: Dictionary = telegraphs[i]
		t["remaining"] = float(t["remaining"]) - delta
		var node: MeshInstance3D = t["node"]
		if is_instance_valid(node):
			var frac: float = clampf(1.0 - float(t["remaining"]) / maxf(0.01, float(t["total"])), 0.0, 1.0)
			var pulse := 1.0 + 0.05 * sin(Time.get_ticks_msec() * 0.008 + float(t["phase"]))
			node.scale = Vector3.ONE * (0.72 + 0.28 * frac) * pulse
			node.transparency = clampf((1.0 - frac) * 0.25, 0.0, 0.25)
		if float(t["remaining"]) <= 0.0:
			if is_instance_valid(node):
				node.queue_free()
			telegraphs.remove_at(i)
			_resolve_telegraph(t)
			continue
		i += 1


func _resolve_telegraph(t: Dictionary) -> void:
	var pos: Vector3 = t["pos"]
	var radius: float = float(t["radius"])
	var effect: String = str(t["effect"])
	var data: Dictionary = t["data"]
	match effect:
		"visual":
			pass
		"boss_slam":
			if player and player.alive and _planar_dist(pos, player.position) <= radius + 0.15:
				player.take_damage(float(data.get("damage", 20.0)))
			spawn_ring_fx(pos, radius + 1.2, Color(1.0, 0.55, 0.3), 0.36)
			spawn_burst_fx(pos + Vector3(0, 0.4, 0), Color(1.0, 0.6, 0.32), 1.6)
			add_shake(0.36)
			AudioManager.play_sfx("slam", 0.85, -2.0, 0.1)
			if str(data.get("hazard_kind", "")) != "none":
				spawn_hazard(pos, float(data.get("hazard_radius", 1.7)), float(data.get("hazard_duration", 6.0)), str(data.get("hazard_kind", "mud")), str(data.get("hazard_texture", "mess_mud")), data.get("hazard_color", Color.WHITE), {"dps": float(data.get("hazard_dps", 0.0)), "slow": float(data.get("slow", 0.6)), "owner": "boss"})
		"lava_vent":
			if player and player.alive and _planar_dist(pos, player.position) <= radius + 0.1:
				player.take_damage(float(data.get("damage", 8.0)))
			spawn_burst_fx(pos + Vector3(0, 0.4, 0), Color(1.0, 0.55, 0.2), 1.2)
			add_shake(0.18)
			AudioManager.play_sfx("explosion", 1.25, -8.0, 0.1)
			spawn_hazard(pos, float(data.get("hazard_radius", 1.35)), float(data.get("hazard_duration", 3.6)), "lava", "hazard_lava", Color(1.0, 1.0, 1.0, 1.0), {"dps": float(data.get("hazard_dps", 6.0)), "slow": 1.0, "owner": str(data.get("owner", "chat"))})
		"anvil":
			if player and player.alive and _planar_dist(pos, player.position) <= radius + 0.1:
				player.take_damage(float(data.get("damage", 16.0)))
			spawn_ring_fx(pos, radius + 0.8, Color(1.0, 0.8, 0.35), 0.3)
			spawn_burst_fx(pos + Vector3(0, 0.4, 0), Color(1.0, 0.82, 0.4), 1.0)
			add_shake(0.2)
			AudioManager.play_sfx("slam", 1.25, -5.0, 0.1)
		"rain_grease":
			if player and player.alive and _planar_dist(pos, player.position) <= radius * 0.72:
				player.take_damage(float(data.get("damage", 10.0)))
			spawn_burst_fx(pos + Vector3(0, 0.35, 0), Color(1.0, 0.7, 0.28), 0.9)
			if str(data.get("hazard_kind", "grease")) != "none":
				spawn_hazard(pos, float(data.get("hazard_radius", 1.45)), float(data.get("hazard_duration", 5.0)), "grease", str(data.get("hazard_texture", "mess_grease")), data.get("hazard_color", Color.WHITE), {"slow": float(data.get("slow", 0.58)), "dps": 0.0, "owner": "boss"})
		"rain_acid":
			if player and player.alive and _planar_dist(pos, player.position) <= radius * 0.8:
				player.take_damage(float(data.get("damage", 10.0)))
			spawn_burst_fx(pos + Vector3(0, 0.35, 0), Color(0.65, 0.95, 0.35), 0.9)
			spawn_hazard(pos, float(data.get("hazard_radius", 1.45)), float(data.get("hazard_duration", 6.0)), "acid", str(data.get("hazard_texture", "mess_acid")), data.get("hazard_color", Color.WHITE), {"dps": float(data.get("hazard_dps", 5.0)), "slow": 0.9, "owner": "boss"})
		"rain_anvil":
			if player and player.alive and _planar_dist(pos, player.position) <= radius * 0.92:
				player.take_damage(float(data.get("damage", 16.0)))
			spawn_ring_fx(pos, radius + 0.8, Color(1.0, 0.8, 0.35), 0.3)
			spawn_burst_fx(pos + Vector3(0, 0.45, 0), Color(1.0, 0.82, 0.4), 1.1)
			add_shake(0.22)
			AudioManager.play_sfx("slam", 1.2, -5.0, 0.1)
		"litter":
			# generic delayed damage hazard zone from room hazards
			if player and player.alive and _planar_dist(pos, player.position) <= radius:
				player.take_damage(float(data.get("damage", 12.0)))


func spawn_hazard(pos: Vector3, radius: float, duration: float, kind: String, texture: String, color: Color = Color.WHITE, opts: Dictionary = {}) -> void:
	if hazards.size() >= MAX_HAZARDS:
		var old: Dictionary = hazards[0]
		if is_instance_valid(old.get("node")):
			old["node"].queue_free()
		hazards.remove_at(0)
	var dps: float = float(opts.get("dps", 0.0))
	var slow: float = float(opts.get("slow", 1.0))
	var owner: String = str(opts.get("owner", "ambient"))
	var additive := kind in ["lava", "acid"]
	var tex := texture if not texture.is_empty() else "mess_acid"
	var node := SpriteFactory.ground_quad(tex, Vector2(radius * 2.35, radius * 2.35), Color(color.r, color.g, color.b, 0.9), additive, 0.05)
	node.position = Vector3(pos.x, 0.05, pos.z)
	node.rotation.z = rng.randf_range(0.0, TAU)
	fx_root.add_child(node)
	hazards.append({
		"node": node, "pos": Vector3(pos.x, 0.0, pos.z), "radius": radius, "kind": kind, "dps": dps, "slow": slow,
		"duration": duration, "remaining": duration, "total": duration, "owner": owner, "phase": rng.randf() * TAU,
		"color": color, "pop": 0.0,
	})


func _update_hazards(delta: float) -> void:
	var i := 0
	while i < hazards.size():
		var h: Dictionary = hazards[i]
		h["remaining"] = float(h["remaining"]) - delta
		var node: MeshInstance3D = h["node"]
		if float(h["remaining"]) <= 0.0:
			if is_instance_valid(node):
				node.queue_free()
			hazards.remove_at(i)
			continue
		if is_instance_valid(node):
			var frac: float = clampf(float(h["remaining"]) / maxf(0.01, float(h["total"])), 0.0, 1.0)
			var fade := clampf(frac * 6.0, 0.0, 1.0) * (0.86 + 0.08 * sin(Time.get_ticks_msec() * 0.005 + float(h["phase"])))
			node.transparency = 1.0 - fade
			var pulse := 1.0 + 0.025 * sin(Time.get_ticks_msec() * 0.004 + float(h["phase"]))
			node.scale = Vector3.ONE * pulse
		if player and player.alive and is_combat_active():
			var d := _planar_dist(h["pos"], player.position)
			if d <= float(h["radius"]) * 0.9:
				if float(h["dps"]) > 0.0 and float(h["slow"]) >= 0.85:
					player.take_damage(float(h["dps"]) * delta, {"ignore_invuln": true, "silent": true})
		i += 1


func hazard_slow_at(pos: Vector3) -> float:
	var best := 1.0
	for h in hazards:
		if float(h["slow"]) >= 1.0:
			continue
		if _planar_dist(h["pos"], pos) <= float(h["radius"]) * 0.88:
			best = minf(best, float(h["slow"]))
	return best


func _clear_transient_hazards(owners: Array) -> void:
	var i := hazards.size() - 1
	while i >= 0:
		if str(hazards[i]["owner"]) in owners:
			var n = hazards[i].get("node")
			if is_instance_valid(n):
				n.queue_free()
			hazards.remove_at(i)
		i -= 1


func clear_all_hazards() -> void:
	for h in hazards:
		if is_instance_valid(h.get("node")):
			h["node"].queue_free()
	hazards.clear()


func _clear_telegraphs(include_boss: bool) -> void:
	var i := telegraphs.size() - 1
	while i >= 0:
		var t: Dictionary = telegraphs[i]
		if include_boss or str(t.get("owner", "boss")) in ["ambient", "chat"]:
			if is_instance_valid(t.get("node")):
				t["node"].queue_free()
			telegraphs.remove_at(i)
		i -= 1


func spawn_warning_line(start_pos: Vector3, dir: Vector3, length: float, width: float, delay: float, color: Color) -> void:
	dir.y = 0.0
	if dir.length() < 0.01:
		return
	dir = dir.normalized()
	var ang := atan2(-dir.z, dir.x)
	var pivot := Node3D.new()
	pivot.position = Vector3(start_pos.x + dir.x * length * 0.5, 0.0, start_pos.z + dir.z * length * 0.5)
	pivot.rotation.y = ang
	fx_root.add_child(pivot)
	var strip := SpriteFactory.ground_strip(Vector2(length, width), color, true, 0.066)
	strip.position = Vector3(0, 0.066, 0)
	pivot.add_child(strip)
	warning_lines.append({"node": pivot, "strip": strip, "remaining": delay, "total": delay})


func _update_warning_lines(delta: float) -> void:
	var i := warning_lines.size() - 1
	while i >= 0:
		var w: Dictionary = warning_lines[i]
		w["remaining"] = float(w["remaining"]) - delta
		var node = w.get("node")
		var strip = w.get("strip")
		if is_instance_valid(strip):
			var k: float = clampf(float(w["remaining"]) / maxf(0.01, float(w["total"])), 0.0, 1.0)
			strip.transparency = 1.0 - k * 0.8
			if strip is Node3D:
				strip.scale.z = 0.55 + 0.45 * k
		if float(w["remaining"]) <= 0.0:
			if is_instance_valid(node):
				node.queue_free()
			warning_lines.remove_at(i)
		i -= 1


func _clear_warning_lines() -> void:
	for w in warning_lines:
		if is_instance_valid(w.get("node")):
			w["node"].queue_free()
	warning_lines.clear()


func spawn_beam(orientation: String, coord: float, width: float, telegraph: float, active: float, dmg: float, color: Color, owner_name: String = "boss") -> void:
	var root := Node3D.new()
	fx_root.add_child(root)
	var length: float
	var center: Vector3
	if orientation == "h":
		length = (X_MAX - X_MIN) + 3.2
		center = Vector3((X_MIN + X_MAX) * 0.5, 0.0, coord)
	else:
		length = (Z_MAX - Z_MIN) + 3.2
		center = Vector3(coord, 0.0, (Z_MIN + Z_MAX) * 0.5)
	# wide glow strip + narrow hot core, perpendicular axes for vertical lines
	var wide_size := Vector2(length, width) if orientation == "h" else Vector2(width, length)
	var core_size := Vector2(length, 0.18) if orientation == "h" else Vector2(0.18, length)
	var wide := SpriteFactory.ground_strip(wide_size, Color(color.r, color.g, color.b, 0.22), true, 0.068)
	var core := SpriteFactory.ground_strip(core_size, Color(1.0, 0.94, 0.84, 0.9), true, 0.072)
	# duplicate materials so alpha can be animated per beam
	wide.material_override = wide.material_override.duplicate()
	core.material_override = core.material_override.duplicate()
	root.position = Vector3(center.x, 0.0, center.z)
	root.add_child(wide)
	root.add_child(core)
	beams.append({
		"root": root, "wide": wide, "core": core, "orientation": orientation, "coord": coord, "width": width,
		"telegraph": telegraph, "active": active, "t": 0.0, "damage": dmg, "hit": false, "color": color, "owner": owner_name,
	})


func _update_beams(delta: float) -> void:
	var i := beams.size() - 1
	while i >= 0:
		var b: Dictionary = beams[i]
		b["t"] = float(b["t"]) + delta
		var t: float = b["t"]
		var tele: float = b["telegraph"]
		var act: float = b["active"]
		var root: Node3D = b["root"]
		if t >= tele + act:
			if is_instance_valid(root):
				root.queue_free()
			beams.remove_at(i)
			i -= 1
			continue
		var wide: MeshInstance3D = b["wide"]
		var core: MeshInstance3D = b["core"]
		var col: Color = b["color"]
		if t < tele:
			var pulse := 0.45 + 0.4 * absf(sin(t * 16.0))
			if is_instance_valid(wide):
				wide.transparency = 1.0 - 0.45 * pulse
				var m := wide.material_override as StandardMaterial3D
				m.albedo_color = Color(col.r, col.g, col.b, 0.26 * pulse + 0.05)
				wide.scale = Vector3(1.0, 1.0, 0.45)
			if is_instance_valid(core):
				core.transparency = 1.0 - 0.5 * pulse
				var mc := core.material_override as StandardMaterial3D
				mc.albedo_color = Color(1.0, 0.72, 0.55, 0.55 + 0.35 * pulse)
		elif t < tele + act:
			if not bool(b["hit"]):
				var p := player.position
				var hit := false
				if str(b["orientation"]) == "h":
					hit = absf(p.z - float(b["coord"])) <= float(b["width"]) * 0.5 + 0.18 and p.x >= X_MIN - 0.4 and p.x <= X_MAX + 0.4
				else:
					hit = absf(p.x - float(b["coord"])) <= float(b["width"]) * 0.5 + 0.18 and p.z >= Z_MIN - 0.4 and p.z <= Z_MAX + 0.4
				if hit and player.alive:
					b["hit"] = true
					player.take_damage(float(b["damage"]))
					add_shake(0.2)
			if is_instance_valid(wide):
				wide.transparency = 0.0
				wide.scale = Vector3(1.0, 1.0, 1.0 + 0.08 * sin(t * 42.0))
				var m2 := wide.material_override as StandardMaterial3D
				m2.albedo_color = Color(col.r, col.g, col.b, 0.74)
			if is_instance_valid(core):
				core.transparency = 0.0
				var mc2 := core.material_override as StandardMaterial3D
				mc2.albedo_color = Color(1.0, 0.97, 0.9, 1.0)
		else:
			if is_instance_valid(wide):
				wide.transparency = clampf((t - tele - act) / 0.25, 0.0, 1.0)
			if is_instance_valid(core):
				core.transparency = clampf((t - tele - act) / 0.12, 0.0, 1.0)
		i -= 1


func _clear_beams() -> void:
	for b in beams:
		if is_instance_valid(b.get("root")):
			b["root"].queue_free()
	beams.clear()


func _update_world_effects(delta: float) -> void:
	_update_telegraphs(delta)
	_update_hazards(delta)
	_update_beams(delta)
	_update_warning_lines(delta)
	_update_projectiles(delta)


func _clear_misc_fx_arrays() -> void:
	_clear_projectiles()
	_clear_telegraphs(true)
	clear_all_hazards()
	_clear_beams()
	_clear_warning_lines()


# ===========================================================================
# ROOM HAZARDS & MODE 8 ROTATION
# ===========================================================================

func _update_ambient_hazards(delta: float) -> void:
	if state != "shift" or intro_timer > 0.0:
		return
	_ambient_hazard_timer -= delta
	if _ambient_hazard_timer > 0.0:
		return
	_ambient_hazard_timer = config.hazard_interval * rng.randf_range(0.86, 1.14)
	var prog := clampf((total_time if is_infinite else elapsed_shift) / maxf(1.0, 360.0), 0.0, 1.0)
	match str(config.hazard_type):
		"mud", "grease", "oil":
			var n := 1 if prog < 0.55 else 2
			for k in n:
				var p := _near_player_pos(2.6, 5.4)
				spawn_hazard(p, rng.randf_range(1.55, 1.9), 9.5, str(config.hazard_type), config.hazard_texture, Color(1, 1, 1, 1), {"slow": 0.58, "owner": "ambient"})
			AudioManager.play_sfx("hazard", 1.0, -9.0, 0.5)
		"acid":
			var n2 := 1 if prog < 0.4 else 2
			for k in n2:
				var p2 := _near_player_pos(2.2, 5.2)
				spawn_hazard(p2, rng.randf_range(1.25, 1.5), 6.5, "acid", "mess_acid", Color(1, 1, 1, 1), {"dps": 4.2 + 1.5 * prog, "slow": 0.9, "owner": "ambient"})
				spawn_ring_fx(p2, 1.5, Color(0.6, 0.95, 0.35), 0.25)
		"dust":
			for k in 2:
				var p3 := _near_player_pos(1.8, 4.6)
				spawn_hazard(p3, rng.randf_range(1.8, 2.2), 8.0, "dust", "hazard_dust", Color(0.78, 0.8, 1.0, 0.85), {"slow": 0.64, "owner": "ambient"})
		"rat_swarm":
			var rat_count := 2 if prog < 0.55 else 3
			for k in rat_count:
				var p4 := _pick_edge_spawn_pos(4.6)
				spawn_enemy("rat", p4, false, {"hp": 0.9, "dmg": 0.95})
			AudioManager.play_sfx("spawn", 0.9, -8.0, 0.3)
		"lasers":
			var dmg := 11.0 + 0.9 * float(config.index) + prog * 3.0
			var pz: float = clampf(player.position.z + rng.randf_range(-2.4, 2.4), Z_MIN + 0.9, Z_MAX - 0.9)
			spawn_beam("h", pz, 1.05, 1.25, 0.42, dmg, Color(1.0, 0.48, 0.25, 1.0), "ambient")
			if prog > 0.35:
				var px: float = clampf(player.position.x + rng.randf_range(-2.6, 2.6), X_MIN + 0.9, X_MAX - 0.9)
				spawn_beam("v", px, 1.05, 1.45, 0.42, dmg, Color(1.0, 0.48, 0.25, 1.0), "ambient")
			AudioManager.play_sfx("warn", 0.8, -6.0, 0.4)


func _near_player_pos(min_d: float, max_d: float) -> Vector3:
	var p := player.position
	for attempt in 8:
		var ang := rng.randf_range(0.0, TAU)
		var dist := rng.randf_range(min_d, max_d)
		var c := clamp_to_arena(Vector3(p.x + cos(ang) * dist, 0.0, p.z + sin(ang) * dist * 0.72), 1.0)
		if _planar_dist(c, p) >= min_d * 0.65:
			return c
	return clamp_to_arena(Vector3(p.x + 3.0, 0.0, p.z), 1.0)


func _rotate_infinite_theme() -> void:
	_infinite_rotate_timer = 60.0
	if _theme_cycle.is_empty():
		return
	_theme_index = (_theme_index + 1) % _theme_cycle.size()
	_merge_theme_fields(_theme_cycle[_theme_index])
	# infinite keeps its own timings and viewer base
	config.poll_interval = 45.0
	config.poll_duration = 7.0
	config.max_stacked_modifiers = 12
	config.mess_interval = 1.35
	_build_decor()
	_ambient_hazard_timer = maxf(2.0, config.hazard_interval * 0.6)
	var title: String = str(_theme_cycle[_theme_index].display_name).to_upper()
	if _theme_cycle[_theme_index].is_infinite:
		title = "0xTREAM INFINITE"
	hud.show_toast("ARENA SHUFFLE: " + title, config.accent_color)
	hud.on_theme_changed()
	chat_director.emit_chat_line("ARENA SHUFFLE: %s! chat we're so back" % title.to_lower())
	spawn_ring_fx(player.position, 5.0, config.accent_color, 0.45)


# ===========================================================================
# MODIFIERS
# ===========================================================================

func apply_chat_modifier(id: String) -> Dictionary:
	var result: Dictionary = modifier_manager.apply_modifier(id)
	if result.is_empty():
		return result
	var def: Dictionary = GameData.MODIFIERS.get(id, {})
	var cat: String = str(def.get("category", "buff"))
	hud.show_toast("CHAT CHOSE: %s" % str(def.get("title", id)), GameData.category_color(cat))
	if hud.has_method("on_modifier_applied"):
		hud.on_modifier_applied(id, result)
	return result


func apply_modifier_burst(id: String, stacks: int, power: float) -> void:
	if player == null:
		return
	var cat := "buff"
	if GameData.MODIFIERS.has(id):
		cat = str(GameData.MODIFIERS[id].get("category", "buff"))
	match id:
		"mop_frenzy", "big_bonk", "wide_spin", "gold_rush", "double_trouble", "clean_freak":
			# Pure stat buffs / rate modifiers: feedback burst around player.
			spawn_ring_fx(player.position, 1.7, Color(0.72, 0.62, 1.0), 0.24)
		"turbo_soap":
			player.dash_charges = int(player.stats.get("dash_charges", 1))
			player.dash_recharge_left = 0.0
			spawn_soap_fx(player.position, 1.5)
		"thick_bucket":
			player.shield = minf(120.0, player.shield + 25.0 * power)
			player.shield_timer = maxf(player.shield_timer, 10.0)
			spawn_ring_fx(player.position, 1.6, Color(1.0, 0.86, 0.4), 0.28)
			AudioManager.play_sfx("shield", 1.0, -4.0, 0.1)
		"healing_suds":
			player.heal(float(player.stats.get("max_hp", 100.0)) * 0.2)
			spawn_burst_fx(player.position + Vector3(0, 0.9, 0), Color(0.6, 1.0, 0.72), 0.95)
			AudioManager.play_sfx("heal", 1.0, -3.0, 0.1)
		"tax_audit":
			var lost := int(floor(float(player.gold) * 0.10))
			if lost > 0:
				player.gold = maxi(0, player.gold - lost)
				stats["gold"] = player.gold
			hud.show_toast("TAX AUDIT: -%dg · 2x XP!" % lost, Color(1.0, 0.55, 0.55))
		"greased_floor":
			var n := maxi(1, int(round((3.0 + 1.6 * float(stacks)) * power)))
			for k in n:
				var p := _near_player_pos(1.4, 5.8)
				spawn_hazard(p, rng.randf_range(1.65, 2.0), 11.0, "grease", "mess_grease", Color(1, 1, 1, 1), {"slow": 0.58, "owner": "chat"})
			spawn_soap_fx(player.position, 0.8)
		"dust_storm":
			var n2 := maxi(1, int(round((2.5 + 1.2 * float(stacks)) * power)))
			for k in n2:
				var p2 := _near_player_pos(1.0, 4.8)
				spawn_hazard(p2, rng.randf_range(1.9, 2.4), 10.0, "dust", "hazard_dust", Color(0.8, 0.82, 1.0, 0.86), {"slow": 0.64, "owner": "chat"})
		"floor_lava":
			var n3 := maxi(2, int(round((4.5 + 2.2 * float(stacks)) * power)))
			_spawn_random_telegraphs("lava_vent", n3, 1.35, 1.05, {"damage": 8.0, "hazard_radius": 1.3, "hazard_duration": 3.4, "hazard_dps": 5.5, "owner": "chat"}, Color(1.0, 0.45, 0.25, 0.84))
			AudioManager.play_sfx("warn", 0.7, -6.0, 0.2)
		"falling_anvils":
			var n4 := maxi(2, int(round((4.0 + 2.2 * float(stacks)) * power)))
			_spawn_random_telegraphs("anvil", n4, 1.35, 0.9, {"damage": 15.0 + 1.4 * config.index, "owner": "chat"}, Color(1.0, 0.62, 0.22, 0.85), 0.15)
			AudioManager.play_sfx("warn", 0.95, -7.0, 0.2)
		"rat_swarm":
			var n5 := mini(28, maxi(3, int(round((7.0 + 4.5 * float(stacks)) * power))))
			for k in n5:
				var ang := rng.randf_range(0.0, TAU)
				var dist := rng.randf_range(3.8, 6.2)
				var p3 := clamp_enemy(player.position + Vector3(cos(ang) * dist, 0.0, sin(ang) * dist * 0.8))
				spawn_enemy("rat", p3, false, {})
			AudioManager.play_sfx("spawn", 0.85, -5.0, 0.2)
			chat_director.emit_chat_line("RAT TRAIN INCOMING")
		"elite_rush":
			var n6 := mini(4, maxi(1, int(round((1.0 + 0.65 * float(stacks)) * power))))
			for k in n6:
				var eid := _pick_non_swarm_enemy()
				var ang2 := rng.randf_range(0.0, TAU)
				var dist2 := rng.randf_range(4.4, 6.0)
				var p4 := clamp_enemy(player.position + Vector3(cos(ang2) * dist2, 0.0, sin(ang2) * dist2 * 0.8))
				spawn_enemy(eid, p4, true, {})
			AudioManager.play_sfx("warn", 0.8, -5.0, 0.2)
		"cursed_books":
			var n7 := mini(9, maxi(2, int(round((2.0 + 1.6 * float(stacks)) * power))))
			for k in n7:
				var ang3 := rng.randf_range(0.0, TAU)
				var dist3 := rng.randf_range(4.0, 6.0)
				var p5 := clamp_enemy(player.position + Vector3(cos(ang3) * dist3, 0.0, sin(ang3) * dist3 * 0.8))
				spawn_enemy("cursed_book", p5, false, {"xp": 2.2, "gold": 2.0, "hp": 0.85})


func _spawn_random_telegraphs(effect: String, count: int, radius: float, delay: float, data: Dictionary, color: Color, stagger: float = 0.0) -> void:
	for k in count:
		var p: Vector3
		if k < 1 or rng.randf() < 0.32:
			var ang := rng.randf_range(0.0, TAU)
			var dist := rng.randf_range(0.6, 3.8) if k < 2 else rng.randf_range(2.0, 6.5)
			p = clamp_to_arena(player.position + Vector3(cos(ang) * dist, 0.0, sin(ang) * dist * 0.78), 0.6)
		else:
			p = Vector3(rng.randf_range(X_MIN + 1.2, X_MAX - 1.2), 0.0, rng.randf_range(Z_MIN + 1.0, Z_MAX - 1.0))
		var d := data.duplicate(true)
		spawn_telegraph(p, radius, delay + stagger * float(k % 4), effect, d, color)


func _pick_non_swarm_enemy() -> String:
	var pool: Array = config.enemy_pool
	var candidates: Array = []
	for p in pool:
		var eid: String = str(p.get("id", ""))
		var def: Dictionary = GameData.ENEMIES.get(eid, {})
		if str(def.get("archetype", "chaser")) != "swarm":
			candidates.append(eid)
	if candidates.is_empty():
		return "skeleton"
	return str(candidates[rng.randi_range(0, candidates.size() - 1)])


# ===========================================================================
# UPGRADES
# ===========================================================================

func _roll_upgrades() -> Array[Dictionary]:
	var eligible: Array = []
	for id in GameData.UPGRADES.keys():
		var def: Dictionary = GameData.UPGRADES[id]
		if player.get_upgrade_level(id) < int(def.get("max_level", 1)):
			eligible.append(id)
	var cards: Array[Dictionary] = []
	while cards.size() < 3 and not eligible.is_empty():
		var total := 0.0
		for id in eligible:
			total += float(GameData.UPGRADES[id].get("weight", 1.0))
		var roll := rng.randf() * total
		var chosen: String = str(eligible[eligible.size() - 1])
		for id in eligible:
			roll -= float(GameData.UPGRADES[id].get("weight", 1.0))
			if roll <= 0.0:
				chosen = str(id)
				break
		eligible.erase(chosen)
		var def: Dictionary = GameData.UPGRADES[chosen]
		cards.append({
			"id": chosen, "title": def.get("title", chosen), "desc": def.get("desc", ""),
			"icon": def.get("icon", ""), "rarity": def.get("rarity", "common"),
			"level": player.get_upgrade_level(chosen), "max_level": int(def.get("max_level", 1)),
			"rarity_color": GameData.upgrade_rarity_color(str(def.get("rarity", "common"))),
		})
	return cards


func on_player_level_up(_level: int, _pending: int) -> void:
	AudioManager.play_sfx("levelup", 1.0, -2.0, 0.1)
	chat_director.push_event_message("levelup")
	if bot_enabled:
		_bot_pick_upgrades()
		return
	if upgrade_open:
		return
	upgrade_open = true
	get_tree().paused = true
	hud.show_upgrade_picker(_roll_upgrades())


func resolve_upgrade(id: String) -> void:
	if not upgrade_open:
		return
	player.apply_upgrade(id)
	AudioManager.play_sfx("upgrade", 1.0, -3.0, 0.05)
	if player.pending_levelups > 0 and not bot_enabled:
		hud.show_upgrade_picker(_roll_upgrades())
	else:
		upgrade_open = false
		hud.hide_upgrade_picker()
		get_tree().paused = false


func _bot_pick_upgrades() -> void:
	var guard := 0
	while player.pending_levelups > 0 and guard < 16:
		guard += 1
		var cards := _roll_upgrades()
		if cards.is_empty():
			player.pending_levelups = 0
			break
		# Prefer damage/survival picks; enough variety to exercise every card.
		var pick_id: String = str(cards[rng.randi_range(0, cards.size() - 1)]["id"])
		for c in cards:
			if str(c["id"]) in ["mop_damage", "mop_speed", "spin_size", "slam_power", "clean_speed", "max_hp"]:
				pick_id = str(c["id"])
				break
		player.apply_upgrade(pick_id)
	upgrade_open = false


# ===========================================================================
# FX HELPERS
# ===========================================================================

func _planar_dist(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


func _add_transient(node: Node3D, life: float, scale0: float, scale1: float, fade_in: bool = false, spin_z: float = 0.0, y_start: float = 0.0, vel: Vector3 = Vector3.ZERO) -> void:
	node.visible = true
	node.transparency = 0.0 if fade_in else 0.0
	fx_root.add_child(node)
	transients.append({
		"node": node, "t": 0.0, "life": life, "s0": scale0, "s1": scale1, "fade_in": fade_in,
		"spin": spin_z, "base_y": node.position.y, "vel": vel, "base_rot_z": node.rotation.z,
	})
	if transients.size() > 90:
		var old: Dictionary = transients[0]
		if is_instance_valid(old["node"]):
			old["node"].queue_free()
		transients.remove_at(0)


func _update_transients(delta: float) -> void:
	var i := transients.size() - 1
	while i >= 0:
		var tr: Dictionary = transients[i]
		tr["t"] = float(tr["t"]) + delta
		var p: float = clampf(float(tr["t"]) / maxf(0.01, float(tr["life"])), 0.0, 1.0)
		var node: MeshInstance3D = tr["node"]
		if not is_instance_valid(node):
			transients.remove_at(i)
			i -= 1
			continue
		var ease_p := 1.0 - pow(1.0 - p, 2.0)
		node.scale = Vector3.ONE * lerpf(float(tr["s0"]), float(tr["s1"]), ease_p)
		node.transparency = p if not bool(tr["fade_in"]) else maxf(0.0, 1.0 - p * 1.15)
		if float(tr["spin"]) != 0.0:
			node.rotation.z = float(tr["base_rot_z"]) + float(tr["spin"]) * p
		var vel: Vector3 = tr["vel"]
		if vel.length_squared() > 0.01:
			node.position += vel * delta
			tr["vel"] = vel.move_toward(Vector3.ZERO, 6.0 * delta)
		if p >= 1.0:
			node.queue_free()
			transients.remove_at(i)
		i -= 1


func spawn_slash_fx(origin: Vector3, dir: Vector3, reach: float, tint: Color = Color(0.86, 0.74, 1.0, 0.95)) -> void:
	var node := SpriteFactory.billboard("fx_slash", Vector2(1.0, 1.0), tint, true)
	var ang := atan2(-dir.z, dir.x)
	var pos := origin + dir * (reach * 0.2) + Vector3(0, 1.05, 0)
	node.position = pos
	node.rotation = Vector3(0, 0, ang)
	# scale is set by transient relative to base; bake size via scale0/1
	var size := 2.1 + reach * 0.18
	node.scale = Vector3.ONE * size * 0.72
	node.rotation = Vector3(0, 0, ang)
	_add_transient(node, 0.2, size * 0.72, size * 1.04, false, 0.9, 0.0, Vector3(dir.x * 1.4, 0, dir.z * 1.4))


func spawn_spin_fx(pos: Vector3, radius: float) -> void:
	var c := pos + Vector3(0, 0.12, 0)
	var ring := SpriteFactory.billboard("fx_ring", Vector2(1, 1), Color(0.72, 0.6, 1.0, 0.85), true)
	ring.position = c + Vector3(0, 0.05, 0)
	ring.scale = Vector3(radius * 1.5, radius * 1.5, 1.0)
	_add_transient(ring, 0.32, radius * 1.5, radius * 2.35, false, 2.8)
	for i in 2:
		var slash := SpriteFactory.billboard("fx_slash", Vector2(1, 1), Color(0.82, 0.7, 1.0, 0.95), true)
		slash.position = pos + Vector3(0, 1.05, 0)
		slash.rotation = Vector3(0, 0, i * PI)
		_add_transient(slash, 0.32, radius * 0.95, radius * 1.32, false, 3.6 if i == 0 else -3.6)
	var glow := SpriteFactory.billboard("fx_glow", Vector2(1, 1), Color(0.62, 0.45, 1.0, 0.55), true)
	glow.position = pos + Vector3(0, 0.9, 0)
	_add_transient(glow, 0.3, radius * 1.2, radius * 2.1)


func spawn_slam_fx(pos: Vector3, radius: float) -> void:
	var ring := SpriteFactory.billboard("fx_ring", Vector2(1, 1), Color(1.0, 0.82, 0.42, 0.92), true)
	ring.position = pos + Vector3(0, 0.1, 0)
	_add_transient(ring, 0.36, radius * 0.8, radius * 2.35, false, 0.6)
	var glow := SpriteFactory.billboard("fx_glow", Vector2(1, 1), Color(1.0, 0.76, 0.36, 0.62), true)
	glow.position = pos + Vector3(0, 0.9, 0)
	_add_transient(glow, 0.3, radius * 0.9, radius * 2.0)
	for i in 6:
		var ang := TAU * float(i) / 6.0 + rng.randf_range(-0.2, 0.2)
		var d := Vector3(cos(ang), 0, sin(ang) * 0.65)
		var star := SpriteFactory.billboard("fx_spark", Vector2(1, 1), Color(1.0, 0.86, 0.5, 0.95), true)
		star.position = pos + d * radius * 0.45 + Vector3(0, 0.55, 0)
		_add_transient(star, 0.34, 0.42, 0.62, false, 2.0, 0.0, d * 4.6)


func spawn_soap_fx(pos: Vector3, scale: float = 1.0) -> void:
	var off := Vector3(rng.randf_range(-0.35, 0.35), rng.randf_range(0.15, 0.9), rng.randf_range(-0.25, 0.25))
	var b := SpriteFactory.billboard("fx_bubble", Vector2(1, 1), Color(0.86, 0.95, 1.0, 0.88), false)
	b.position = pos + off
	var sz := 0.62 * scale * rng.randf_range(0.7, 1.25)
	_add_transient(b, rng.randf_range(0.32, 0.52), sz * 0.5, sz * 1.2, false, 0.0, 0.0, Vector3(rng.randf_range(-0.5, 0.5), 1.1, rng.randf_range(-0.25, 0.25)))


func spawn_ring_fx(pos: Vector3, radius: float, color: Color, duration: float = 0.32) -> void:
	var ring := SpriteFactory.billboard("fx_ring", Vector2(1, 1), Color(color.r, color.g, color.b, 0.9), true)
	ring.position = pos + Vector3(0, 0.16, 0)
	_add_transient(ring, duration, radius * 0.3, radius * 2.0, false, 0.0)


func show_ground_ring(pos: Vector3, radius: float, color: Color, duration: float = 0.3) -> void:
	spawn_ring_fx(pos, radius, color, duration)


func spawn_burst_fx(pos: Vector3, color: Color, size: float = 1.0) -> void:
	var glow := SpriteFactory.billboard("fx_glow", Vector2(1, 1), Color(color.r, color.g, color.b, 0.78), true)
	glow.position = pos
	_add_transient(glow, 0.28, size * 0.55, size * 1.5, false, 0.0)
	for i in 4:
		var ang := rng.randf_range(0.0, TAU)
		var dir := Vector3(cos(ang), 0.35, sin(ang) * 0.6)
		var spark := SpriteFactory.billboard("fx_spark", Vector2(1, 1), Color(color.r, color.g, color.b, 0.95), true)
		spark.position = pos + dir * 0.25 * size
		_add_transient(spark, rng.randf_range(0.25, 0.42), 0.26 * size, 0.46 * size, false, rng.randf_range(-3.0, 3.0), 0.0, dir * rng.randf_range(2.2, 4.4) * size)


func spawn_damage_number(world_pos: Vector3, amount: float, color: Color = Color.WHITE, crit: bool = false, scale: float = 1.0) -> void:
	if not GameManager.damage_numbers_enabled():
		return
	if amount < 0.5:
		return
	var label: Label3D = null
	# reuse a free pooled label if possible
	for l in _dmg_pool:
		if is_instance_valid(l) and not l.visible:
			label = l
			break
	if label == null:
		if _dmg_pool.size() >= 46:
			label = _dmg_pool.pop_front()
			_dmg_active.erase(label)
		else:
			label = Label3D.new()
			label.font = _label_font
			label.font_size = 64
			label.pixel_size = 0.0072
			label.outline_size = 20
			label.outline_modulate = Color(0.06, 0.04, 0.1, 1.0)
			label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
			label.no_depth_test = true
			label.shaded = false
			label.render_priority = 5
			label.double_sided = true
			fx_root.add_child(label)
		_dmg_pool.append(label)
	label.visible = true
	label.text = str(int(round(amount))) + ("!" if crit else "")
	label.modulate = Color(color.r, color.g, color.b, 1.0)
	label.pixel_size = (0.0082 if crit else 0.0068) * scale
	label.position = world_pos + Vector3(rng.randf_range(-0.22, 0.22), 0.0, rng.randf_range(-0.1, 0.1))
	_dmg_active.append({"label": label, "t": 0.0, "life": 0.75 if crit else 0.6, "x": rng.randf_range(-0.35, 0.35), "scale": 1.25 if crit else 1.0})


func _update_damage_numbers(delta: float) -> void:
	var i = _dmg_active.size() - 1
	while i >= 0:
		var d: Dictionary = _dmg_active[i]
		d["t"] = float(d["t"]) + delta
		var label: Label3D = d["label"]
		var p: float = clampf(float(d["t"]) / maxf(0.01, float(d["life"])), 0.0, 1.0)
		if not is_instance_valid(label):
			_dmg_active.remove_at(i)
			i -= 1
			continue
		label.position.y += delta * (1.5 - p * 0.7)
		label.position.x += float(d["x"]) * delta
		var s: float = float(d["scale"])
		label.pixel_size = lerpf(label.pixel_size, (0.0082 if s > 1.1 else 0.0068) * s, 0.15)
		label.modulate.a = 1.0 if p < 0.6 else clampf(1.0 - (p - 0.6) / 0.4, 0.0, 1.0)
		if p >= 1.0:
			label.visible = false
			_dmg_active.remove_at(i)
		i -= 1


func _update_damage_numbers_tick_only(_delta: float) -> void:
	pass


func _clear_fx_all() -> void:
	for tr in transients:
		if is_instance_valid(tr.get("node")):
			tr["node"].queue_free()
	transients.clear()
	for l in _dmg_pool:
		if is_instance_valid(l):
			l.queue_free()
	_dmg_pool.clear()
	_dmg_active.clear()
	_clear_misc_fx_arrays()


# ===========================================================================
# BOT MOVEMENT HELPERS
# ===========================================================================

func get_bot_move() -> Vector2:
	if player == null or not player.alive:
		return Vector2.ZERO
	var pos: Vector3 = player.position
	var desired := Vector3.ZERO
	# 1) go clean reachable messes if safe enough
	var best_mess = null
	var best_score := INF
	for m in messes:
		var md := _planar_dist(pos, m["pos"])
		if md < 9.0:
			# prefer nearby messes, avoid ones sitting inside hazards
			var sc := md + (3.0 if hazard_slow_at(m["pos"]) < 0.95 else 0.0)
			if sc < best_score:
				best_score = sc
				best_mess = m
	if best_mess != null:
		var mt: Vector3 = best_mess["pos"]
		var dir_m := Vector3(mt.x - pos.x, 0.0, mt.z - pos.z)
		if dir_m.length() > float(best_mess["radius"]) * 0.3 and dir_m.length() > 0.05:
			desired += dir_m.normalized() * 1.25
	# 2) collect nearby pickups if no urgent danger
	for p in pickups:
		if bool(p.get("magnet", false)):
			continue
		var pd := _planar_dist(pos, p["pos"])
		if pd < 4.5 and best_mess == null:
			var dirp: Vector3 = p["pos"] - pos
			if dirp.length() > 0.05:
				desired += dirp.normalized() * 0.7
				break
	# 3) kite: repel from nearby enemies (stronger when many / low hp)
	var hp_frac: float = player.hp / maxf(1.0, float(player.stats["max_hp"]))
	var repel := Vector3.ZERO
	var close_count := 0
	for e in enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var v: Vector3 = pos - e.position
		v.y = 0.0
		var d := v.length()
		var danger_r: float = 2.9 + e.radius
		if d < danger_r and d > 0.01:
			var w := (danger_r - d) / danger_r
			repel += v.normalized() * w
			close_count += 1
	var boss_targeting := false
	if boss != null and is_instance_valid(boss) and boss.alive:
		var vb: Vector3 = pos - boss.position
		vb.y = 0.0
		var db := vb.length()
		var safe_min: float = boss.radius + 1.55
		var target_dist: float = boss.radius + 2.25
		if db < 0.01:
			desired += Vector3(1, 0, 0)
		elif db < safe_min:
			repel += vb.normalized() * ((safe_min - db) / safe_min) * 2.2
			close_count += 1
		else:
			# hover inside mop range and strafe around the boss
			boss_targeting = true
			var radial_dir: Vector3 = -vb.normalized()
			var tangent := Vector3(-vb.z, 0.0, vb.x).normalized()
			if db > target_dist + 0.55:
				desired += radial_dir * 0.95 + tangent * 0.28
			elif db < target_dist - 0.45:
				desired += -radial_dir * 0.85 + tangent * 0.35
			else:
				desired += tangent * 0.6
				if boss.action == "recover" or boss.action == "idle":
					desired += radial_dir * 0.12
	if close_count > 0:
		# move into safer, more open space instead of just backing into a wall
		var need := 1.35 + (0.6 if hp_frac < 0.5 else 0.0) + minf(0.5, 0.08 * float(close_count))
		desired += repel.normalized() * need if repel.length() > 0.05 else Vector3.ZERO
		# while kiting, bias toward arena center to avoid corners
		var center := Vector3(-2.5, 0.0, 0.3)
		var to_center := center - pos
		if to_center.length() > 4.5:
			desired += to_center.normalized() * 0.55
		# don't dive into a hazard
		for h in hazards:
			if float(h["slow"]) < 0.95 or float(h["dps"]) > 0.0:
				var hv: Vector3 = pos - h["pos"]
				hv.y = 0.0
				if hv.length() < float(h["radius"]) + 1.0 and hv.length() > 0.01:
					desired += hv.normalized() * 0.9
				# if standing in hazard, add stronger push even at center
				if hv.length() < 0.25:
					desired += Vector3(rng.randf_range(-1, 1), 0, rng.randf_range(-1, 1))
	# dodge telegraphed area attacks (boss slams, rain, lava vents, anvils)
	for tg in telegraphs:
		if str(tg.get("effect", "")) == "visual":
			continue
		var tr: float = float(tg["radius"]) + 0.72
		var tv: Vector3 = pos - tg["pos"]
		tv.y = 0.0
		var td := tv.length()
		if td < tr:
			var push := tv.normalized() if td > 0.05 else Vector3(rng.randf_range(-1, 1), 0, rng.randf_range(-1, 1)).normalized()
			var strength := (1.0 - td / tr)
			desired += push * (1.9 + 1.6 * strength)
			# slide slightly sideways so the bot escapes the circle instead of fighting its center
			desired += Vector3(-push.z, 0.0, push.x) * (0.6 * (1.0 if int(float(tg.get("remaining", 0.0)) * 10.0) % 2 == 0 else -1.0))
	# dodge incoming hostile projectiles via simple closest-approach prediction
	for pr in projectiles:
		var pvel: Vector3 = pr["vel"]
		pvel.y = 0.0
		var pspd: float = pvel.length()
		if pspd < 0.01:
			continue
		var pdir: Vector3 = pvel / pspd
		var ppos: Vector3 = pr["pos"]
		var rel0: Vector3 = pos - ppos
		rel0.y = 0.0
		var along: float = rel0.dot(pdir)
		var t_eta: float = along / pspd
		if t_eta < -0.15 or t_eta > 0.85:
			continue
		var closest: Vector3 = ppos + pdir * pspd * maxf(t_eta, 0.0)
		var lateral: Vector3 = pos - closest
		lateral.y = 0.0
		var ld: float = lateral.length()
		var safe_r: float = 1.55
		if ld < safe_r:
			var side_dir: Vector3
			if ld > 0.08:
				side_dir = lateral / ld
			else:
				side_dir = Vector3(-pdir.z, 0.0, pdir.x)
				if rng.randf() < 0.5:
					side_dir = -side_dir
			var urgency := (1.0 - ld / safe_r) * clampf(1.0 - t_eta / 0.85, 0.25, 1.0)
			desired += side_dir * (2.4 * urgency + 0.9)
	# avoid beams' telegraph lines (boss and room lasers)
	for b in beams:
		if str(b["orientation"]) == "h":
			var dz: float = pos.z - float(b["coord"])
			if absf(dz) < 2.8:
				var fz := 1.0 - absf(dz) / 2.8
				desired.z += (2.6 if dz >= 0.0 else -2.6) * fz * (1.0 + 0.5 * fz)
		else:
			var dx: float = pos.x - float(b["coord"])
			if absf(dx) < 2.8:
				var fx := 1.0 - absf(dx) / 2.8
				desired.x += (2.6 if dx >= 0.0 else -2.6) * fx * (1.0 + 0.5 * fx)
	# wall avoidance
	var margin_x := 1.0
	if pos.x < X_MIN + margin_x:
		desired.x += 1.0
	elif pos.x > X_MAX - margin_x:
		desired.x -= 1.0
	if pos.z < Z_MIN + 0.9:
		desired.z += 1.0
	elif pos.z > Z_MAX - 0.9:
		desired.z -= 1.0
	if desired.length() < 0.05:
		# drift gently toward the arena center if idle
		var c := Vector3(-2.7, 0.0, 0.45) - pos
		if c.length() > 1.0 and not boss_targeting:
			desired = c.normalized() * 0.35
	if desired.length() > 1.0:
		desired = desired.normalized()
	return Vector2(desired.x, desired.z)


func get_bot_dash_dir() -> Vector3:
	if player == null:
		return Vector3.RIGHT
	var pos: Vector3 = player.position
	var danger := Vector3.ZERO
	for e in enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var v: Vector3 = pos - e.position
		v.y = 0.0
		var d := v.length()
		if d < 3.0 and d > 0.01:
			danger += v.normalized() * (3.0 - d)
	if boss != null and is_instance_valid(boss) and boss.alive:
		var vb: Vector3 = pos - boss.position
		vb.y = 0.0
		if vb.length() < 4.5 and vb.length() > 0.01:
			danger += vb.normalized() * 3.0
	if danger.length() < 0.05:
		# dash toward the nearest mess or center
		if not messes.is_empty():
			var m = messes[0]
			var dm: Vector3 = m["pos"] - pos
			dm.y = 0.0
			if dm.length() > 0.1:
				return dm.normalized()
		return Vector3(-2.5 - pos.x, 0.0, 0.5 - pos.z).normalized()
	danger.y = 0.0
	# steer dash away from enemies but not into walls
	var dir := danger.normalized()
	var test := clamp_to_arena(pos + dir * 3.5, 0.8)
	if _planar_dist(test, pos) < 1.6:
		# try sliding along the wall
		for ang in [PI * 0.5, -PI * 0.5]:
			var alt := dir.rotated(Vector3.UP, ang)
			if _planar_dist(clamp_to_arena(pos + alt * 3.5, 0.8), pos) > 2.4:
				return alt
	return dir


# ===========================================================================
# INPUT (dev/debug helpers)
# ===========================================================================

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("debug_boss_damage"):
		if boss != null and is_instance_valid(boss) and boss.alive:
			boss.take_damage(boss.max_hp * 0.2, player.position, {})
	elif event.is_action_pressed("debug_levelup"):
		if player != null and player.alive and not bot_enabled:
			player.add_xp(player.xp_to_next - player.xp + 1.0)
	elif event.is_action_pressed("debug_skip"):
		if state == "shift" and not is_infinite:
			elapsed_shift = maxf(elapsed_shift, config.shift_duration - 0.15)
		elif state == "boss" and boss != null and is_instance_valid(boss):
			boss.take_damage(boss.max_hp, player.position, {})
	elif event.is_action_pressed("debug_win"):
		if boss != null and is_instance_valid(boss) and boss.alive:
			boss.take_damage(boss.max_hp * 10.0, player.position, {})
		elif state == "shift" and not is_infinite:
			elapsed_shift = maxf(elapsed_shift, config.shift_duration - 0.1)
	elif event.is_action_pressed("debug_unlock"):
		GameManager.unlock_all_debug()


# ===========================================================================
# DEBUG SCREENSHOT / TEST HOOKS
# ===========================================================================

func _additive_dummy_never_called() -> void:
	pass
