extends SceneTree
## Verifies optional 3D VFX GLB models installed at res://assets/models/fx/<name>.glb
## and the SpriteFactory FX hook. Dormant (exit 0) when no models are installed.
##
##     godot --headless --path . --script res://tools/verify_fx_models.gd

const FX_DIR := "res://assets/models/fx/"
const NAMES := [
	"fx_spark", "fx_slash", "fx_ring", "fx_bubble", "fx_telegraph", "fx_flame", "fx_dust",
	"hazard_lava", "hazard_dust",
	"mess_mud", "mess_grease", "mess_acid", "mess_oil", "mess_gold", "mess_slime", "mess_ink",
]
const MIN_EXTENT := 0.2
const MAX_EXTENT := 4.0
const MIN_CLIP_LENGTH := 0.05
const HOOK_TEST_SCALE := 1.25


func _tex_ok(tex: Texture2D) -> bool:
	if tex == null:
		return true
	return tex.get_width() > 0 and tex.get_height() > 0


func _check_materials(meshes: Array) -> Dictionary:
	var mat_count := 0
	var missing_tex := 0
	for node in meshes:
		var mi := node as MeshInstance3D
		for s in mi.mesh.get_surface_count():
			var mat := mi.get_active_material(s)
			if mat == null:
				continue
			mat_count += 1
			var bm := mat as BaseMaterial3D
			if bm != null:
				# null albedo_texture is fine for emissive/flat materials; a non-null one must resolve.
				if not _tex_ok(bm.albedo_texture):
					missing_tex += 1
				if not _tex_ok(bm.emission_texture):
					missing_tex += 1
				if not _tex_ok(bm.normal_texture):
					missing_tex += 1
	return {"materials": mat_count, "missing_textures": missing_tex}


## Local-to-scene-root transform chain (works before the node is inside the SceneTree).
func _chain_xf(node: Node, root: Node) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur is Node3D:
		xf = (cur as Node3D).transform * xf
		if cur == root:
			break
		cur = cur.get_parent()
	return xf


func _check_model(name: String) -> Dictionary:
	var rec := {
		"name": name, "installed": false, "passed": false,
		"root_is_node3d": false, "meshes": 0, "meshes_with_mesh": 0, "surfaces": 0,
		"has_anim_player": false, "clips": 0, "first_clip": "", "clip_length": 0.0,
		"aabb_extent": [0.0, 0.0, 0.0], "max_extent": 0.0, "materials": 0, "missing_textures": 0,
		"hook_ok": false, "hook_scale_ok": false, "hook_anim_ok": false, "hook_shadow_off": false,
		"hook_transparency_ok": false, "errors": [],
	}
	var path := FX_DIR + name + ".glb"
	if not FileAccess.file_exists(path) and not ResourceLoader.exists(path):
		return rec
	rec["installed"] = true
	var errs: Array = rec["errors"]
	var packed := load(path) as PackedScene
	if packed == null:
		errs.append("not a PackedScene / failed to load")
		return rec
	var inst := packed.instantiate()
	if inst == null:
		errs.append("instantiate returned null")
		return rec
	if not (inst is Node3D):
		errs.append("root is not Node3D (%s)" % inst.get_class())
		inst.free()
		return rec
	rec["root_is_node3d"] = true
	var root := inst as Node3D
	if root.name != name:
		# Godot 4.8's glTF importer may wrap the glTF root in an extra Node3D root
		# (root becomes "<name>2" with a child Node3D named "<name>"). Accept that.
		var named_ok := false
		if root.name == name + "2":
			for c in root.get_children():
				if c is Node3D and c.name == name:
					named_ok = true
					break
		if not named_ok:
			errs.append("root name mismatch: %s" % root.name)

	var mesh_nodes := root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		mesh_nodes.append(root)
	var meshes: Array = []
	var surface_total := 0
	for n in mesh_nodes:
		var mi := n as MeshInstance3D
		if mi.mesh == null:
			continue
		if mi.mesh.get_surface_count() < 1:
			continue
		meshes.append(mi)
		surface_total += mi.mesh.get_surface_count()
	rec["meshes"] = mesh_nodes.size()
	rec["meshes_with_mesh"] = meshes.size()
	rec["surfaces"] = surface_total
	if meshes.is_empty():
		errs.append("no MeshInstance3D with a mesh and >=1 surface")

	# Animation
	var players := root.find_children("*", "AnimationPlayer", true, false)
	rec["has_anim_player"] = players.size() > 0
	if players.is_empty():
		errs.append("no AnimationPlayer")
	else:
		var player := players[0] as AnimationPlayer
		var clips := player.get_animation_list()
		rec["clips"] = clips.size()
		if clips.is_empty():
			errs.append("AnimationPlayer has no clips")
		else:
			var clip_name := str(clips[0])
			var anim := player.get_animation(clip_name)
			var clip_len := anim.length if anim != null else 0.0
			rec["first_clip"] = clip_name
			rec["clip_length"] = snappedf(clip_len, 0.0001)
			if clip_len <= MIN_CLIP_LENGTH:
				errs.append("first clip '%s' length %.4f <= %.2f s" % [clip_name, clip_len, MIN_CLIP_LENGTH])

	# AABB from global transforms + mesh.get_aabb()
	if not meshes.is_empty():
		var total := AABB()
		var first := true
		for n in meshes:
			var mi := n as MeshInstance3D
			var box: AABB = _chain_xf(mi, root) * mi.mesh.get_aabb()
			if first:
				total = box
				first = false
			else:
				total = total.merge(box)
		if not (is_finite(total.position.x) and is_finite(total.position.y) and is_finite(total.position.z) and is_finite(total.size.x) and is_finite(total.size.y) and is_finite(total.size.z)):
			errs.append("AABB not finite")
		else:
			rec["aabb_extent"] = [snappedf(total.size.x, 0.0001), snappedf(total.size.y, 0.0001), snappedf(total.size.z, 0.0001)]
			var max_extent := maxf(total.size.x, maxf(total.size.y, total.size.z))
			rec["max_extent"] = snappedf(max_extent, 0.0001)
			if max_extent < MIN_EXTENT or max_extent > MAX_EXTENT:
				errs.append("AABB largest extent %.3f m outside [%.2f, %.2f]" % [max_extent, MIN_EXTENT, MAX_EXTENT])

	# Materials
	var mat_info := _check_materials(meshes)
	rec["materials"] = mat_info["materials"]
	rec["missing_textures"] = mat_info["missing_textures"]
	if int(mat_info["missing_textures"]) > 0:
		errs.append("missing texture on %d material slot(s)" % int(mat_info["missing_textures"]))

	inst.free()

	# SpriteFactory hook checks
	var hook := SpriteFactory.fx_model(name, HOOK_TEST_SCALE)
	if hook == null:
		errs.append("SpriteFactory.fx_model returned null")
	else:
		rec["hook_ok"] = true
		var want := Vector3.ONE * HOOK_TEST_SCALE
		rec["hook_scale_ok"] = hook.scale.is_equal_approx(want)
		if not rec["hook_scale_ok"]:
			errs.append("fx_model scale %s != requested %s" % [str(hook.scale), str(want)])
		var hook_players := hook.find_children("*", "AnimationPlayer", true, false)
		if hook_players.size() > 0:
			var hp := hook_players[0] as AnimationPlayer
			var playing_name := hp.current_animation
			var ha := hp.get_animation(playing_name) if not playing_name.is_empty() else null
			rec["hook_anim_ok"] = hp.is_playing() and ha != null and ha.loop_mode == Animation.LOOP_LINEAR
			if not rec["hook_anim_ok"]:
				errs.append("fx_model did not autoplay+loop first clip (playing=%s clip=%s)" % [str(hp.is_playing()), playing_name])
		else:
			errs.append("fx_model instance lost its AnimationPlayer")
		var shadows_off := true
		var hook_meshes := hook.find_children("*", "MeshInstance3D", true, false)
		if hook is MeshInstance3D:
			hook_meshes.append(hook)
		for n in hook_meshes:
			if (n as MeshInstance3D).cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				shadows_off = false
		rec["hook_shadow_off"] = shadows_off
		if not shadows_off:
			errs.append("fx_model left shadows enabled")
		# transparency helper must not error and must reach every GeometryInstance3D
		SpriteFactory.set_fx_transparency(hook, 0.5)
		var trans_ok := true
		for n in hook_meshes:
			if absf((n as MeshInstance3D).transparency - 0.5) > 0.0001:
				trans_ok = false
		SpriteFactory.set_fx_transparency(hook, 0.0)
		rec["hook_transparency_ok"] = trans_ok
		if not trans_ok:
			errs.append("set_fx_transparency(0.5) did not reach all mesh instances")
		hook.free()

	rec["passed"] = errs.is_empty()
	return rec


func _init() -> void:
	var installed_count := 0
	var passed_count := 0
	var failed: Array[String] = []
	for name in NAMES:
		var rec := _check_model(name)
		# One JSON line per model (kept compact and on a single line).
		var line := {
			"name": rec["name"], "installed": rec["installed"], "passed": rec["passed"],
			"root_is_node3d": rec["root_is_node3d"], "meshes": rec["meshes"], "surfaces": rec["surfaces"],
			"clips": rec["clips"], "first_clip": rec["first_clip"], "clip_length": rec["clip_length"],
			"aabb_extent": rec["aabb_extent"], "max_extent": rec["max_extent"],
			"materials": rec["materials"], "missing_textures": rec["missing_textures"],
			"hook_ok": rec["hook_ok"], "hook_scale_ok": rec["hook_scale_ok"],
			"hook_anim_ok": rec["hook_anim_ok"], "hook_shadow_off": rec["hook_shadow_off"],
			"hook_transparency_ok": rec["hook_transparency_ok"], "errors": rec["errors"],
		}
		print(JSON.stringify(line))
		if bool(rec["installed"]):
			installed_count += 1
			if bool(rec["passed"]):
				passed_count += 1
			else:
				failed.append(str(rec["name"]))

	var listed := SpriteFactory.fx_models_installed()
	var all_ok := failed.is_empty()
	var summary := {
		"summary": true, "expected": NAMES.size(), "installed": installed_count,
		"passed": passed_count, "failed": failed, "factory_listed": listed.size(),
		"factory_matches": listed.size() == installed_count, "dormant": installed_count == 0,
		"ok": all_ok,
	}
	print(JSON.stringify(summary))
	if installed_count == 0:
		print("no FX models installed; hook dormant")
	elif all_ok:
		print("FX_MODELS_RESULT OK (%d/%d installed passed)" % [passed_count, installed_count])
	else:
		print("FX_MODELS_RESULT FAILED (%d/%d passed, failed: %s)" % [passed_count, installed_count, ", ".join(failed)])
	quit(0 if all_ok else 1)
