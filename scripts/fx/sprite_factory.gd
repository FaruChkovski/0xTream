class_name SpriteFactory
extends RefCounted
## Helpers for building the 2.5D look: upright billboards, blob shadows, ground quads.

static var _tex_cache: Dictionary = {}
static var _mat_cache: Dictionary = {}
static var _white_tex: ImageTexture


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
