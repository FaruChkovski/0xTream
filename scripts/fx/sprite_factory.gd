class_name SpriteFactory
extends RefCounted
## Helpers for building the 2.5D look: upright billboards, blob shadows, ground quads.

static var _tex_cache: Dictionary = {}
static var _mat_cache: Dictionary = {}
static var _white_tex: ImageTexture
static var _fx_model_exists_cache: Dictionary = {}
static var _fx_model_scene_cache: Dictionary = {}
const FX_MODEL_DIR := "res://assets/models/fx/"
const FX_MODEL_NAMES: Array[String] = [
	"fx_spark", "fx_slash", "fx_ring", "fx_bubble", "fx_telegraph", "fx_flame", "fx_dust",
	"hazard_lava", "hazard_dust",
	"mess_mud", "mess_grease", "mess_acid", "mess_oil", "mess_gold", "mess_slime", "mess_ink",
]


static func resolve_texture(ref: String) -> Texture2D:
	var path := ref
	if not ref.begins_with("res://"):
		var a := "res://assets/sprites/%s.png" % ref
		var b := "res://assets/textures/%s.png" % ref
		if ResourceLoader.exists(a):
			path = a
		elif ResourceLoader.exists(b):
			path = b
		elif ResourceLoader.exists(ref):
			path = ref
		else:
			push_warning("SpriteFactory: texture not found: " + ref)
			return null
	if not _tex_cache.has(path):
		_tex_cache[path] = load(path) if ResourceLoader.exists(path) else null
	return _tex_cache[path]


static func white_texture() -> ImageTexture:
	if _white_tex == null:
		var img := Image.create(4, 4, false, Image.FORMAT_RGBA8)
		img.fill(Color.WHITE)
		_white_tex = ImageTexture.create_from_image(img)
	return _white_tex


static func _unshaded_material(tex: Texture2D, color: Color, additive: bool, billboard: bool, no_depth: bool = false) -> StandardMaterial3D:
	var key := "%s|%s|%s|%s|%s" % [tex.get_rid() if tex else "none", color.to_html(), additive, billboard, no_depth]
	if _mat_cache.has(key):
		return _mat_cache[key]
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	if tex:
		mat.albedo_texture = tex
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	if additive:
		mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	if billboard:
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
		mat.billboard_keep_scale = true
	mat.disable_receive_shadows = true
	mat.no_depth_test = no_depth
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_mat_cache[key] = mat
	return mat


static func make_sprite3d(tex_ref: String, height: float, color: Color = Color.WHITE, flip_h: bool = false) -> Sprite3D:
	var tex := resolve_texture(tex_ref)
	var s := Sprite3D.new()
	if tex == null:
		return s
	s.texture = tex
	s.pixel_size = height / float(tex.get_height())
	s.position.y = height * 0.5
	s.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	s.shaded = false
	s.double_sided = true
	s.modulate = color
	s.flip_h = flip_h
	s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISABLED
	s.render_priority = 0
	return s


static func make_shadow(width: float, depth: float, alpha: float = 0.8) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(width, depth)
	m.mesh = q
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_texture = resolve_texture("fx_shadow")
	mat.albedo_color = Color(1, 1, 1, alpha)
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.disable_receive_shadows = true
	m.material_override = mat
	m.rotation.x = -PI * 0.5
	m.position.y = 0.025
	return m


## Adds a fixed-Y billboard character + blob shadow under `root`.
## Returns {"sprite": Sprite3D, "visual": Node3D, "shadow": MeshInstance3D}.
static func add_character(root: Node3D, tex_ref: String, height: float, tint: Color = Color.WHITE, shadow_scale: float = 1.0) -> Dictionary:
	var shadow := make_shadow(height * 0.56 * shadow_scale, height * 0.32 * shadow_scale)
	root.add_child(shadow)
	var visual := Node3D.new()
	visual.name = "Visual"
	root.add_child(visual)
	var sprite := make_sprite3d(tex_ref, height, tint)
	visual.add_child(sprite)
	return {"sprite": sprite, "visual": visual, "shadow": shadow}


## Centered billboard quad for glows, projectiles and FX.
static func billboard(tex_ref: String, size: Vector2, color: Color = Color.WHITE, additive: bool = false, no_depth: bool = false) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = size
	m.mesh = q
	var tex: Texture2D = white_texture() if tex_ref == "" else resolve_texture(tex_ref)
	m.material_override = _unshaded_material(tex, color, additive, true, no_depth)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return m


## Flat quad on the ground (XZ plane). Pass tex_ref="" for a solid colored shape.
static func ground_quad(tex_ref: String, size: Vector2, color: Color = Color.WHITE, additive: bool = false, y: float = 0.04, no_depth: bool = false) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = size
	m.mesh = q
	var tex: Texture2D = white_texture() if tex_ref == "" else resolve_texture(tex_ref)
	var mat := _unshaded_material(tex, color, additive, false, no_depth).duplicate() as StandardMaterial3D
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_DISABLED
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	m.rotation.x = -PI * 0.5
	m.position.y = y
	return m


## Horizontal beam strip for lasers/charge warnings, centered at `center` on XZ.
static func ground_strip(size: Vector2, color: Color, additive: bool = false, y: float = 0.055) -> MeshInstance3D:
	return ground_quad("", size, color, additive, y)


# ===========================================================================
# 3D VFX GLB models (optional, approval-gated: res://assets/models/fx/<name>.glb)
# ===========================================================================

## True when an approved 3D VFX model exists at res://assets/models/fx/<name>.glb.
static func has_fx_model(name: String) -> bool:
	if name.is_empty():
		return false
	if _fx_model_exists_cache.has(name):
		return bool(_fx_model_exists_cache[name])
	var ok := ResourceLoader.exists(FX_MODEL_DIR + name + ".glb")
	_fx_model_exists_cache[name] = ok
	return ok


## Instantiates the 3D VFX model for `name`, or returns null when no GLB is installed.
## Shadows are disabled on every MeshInstance3D, the first animation clip is set to
## loop and auto-played, and the root is scaled by `scale_f`. Never crashes.
static func fx_model(name: String, scale_f: float = 1.0, autoplay: bool = true) -> Node3D:
	if not has_fx_model(name):
		return null
	var path := FX_MODEL_DIR + name + ".glb"
	var scene: PackedScene = null
	if _fx_model_scene_cache.has(path):
		scene = _fx_model_scene_cache[path] as PackedScene
	else:
		var res := load(path)
		if res is PackedScene:
			scene = res as PackedScene
			_fx_model_scene_cache[path] = scene
		else:
			push_warning("SpriteFactory.fx_model: not a PackedScene: " + path)
			return null
	if scene == null:
		push_warning("SpriteFactory.fx_model: failed to load: " + path)
		return null
	var inst := scene.instantiate()
	if not (inst is Node3D):
		push_warning("SpriteFactory.fx_model: root is not Node3D: " + path)
		if inst != null:
			inst.free()
		return null
	var root := inst as Node3D
	_disable_shadows_recursive(root)
	if autoplay:
		var players := root.find_children("*", "AnimationPlayer", true, false)
		if players.size() > 0:
			var player := players[0] as AnimationPlayer
			if player != null:
				var clips := player.get_animation_list()
				if clips.size() > 0:
					var clip_name := str(clips[0])
					var anim := player.get_animation(clip_name)
					if anim != null:
						anim.loop_mode = Animation.LOOP_LINEAR
					player.play(clip_name)
	root.scale = Vector3.ONE * scale_f
	return root


static func _disable_shadows_recursive(node: Node) -> void:
	if node is MeshInstance3D:
		(node as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for child in node.get_children():
		_disable_shadows_recursive(child)


## Sets GeometryInstance3D.transparency on `node` (if applicable) and all such descendants.
## Works for both single billboard meshes and Node3D GLB roots.
static func set_fx_transparency(node: Node, alpha: float) -> void:
	if node == null or not is_instance_valid(node):
		return
	if node is GeometryInstance3D:
		(node as GeometryInstance3D).transparency = alpha
	for child in node.get_children():
		set_fx_transparency(child, alpha)


## Names of FX models currently present in res://assets/models/fx/ (for logging/verification).
static func fx_models_installed() -> Array[String]:
	var found: Array[String] = []
	for n in FX_MODEL_NAMES:
		if has_fx_model(n):
			found.append(n)
	return found
