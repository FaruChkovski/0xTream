extends SceneTree
## Expanded-arena verification: shared layout bounds, follow camera, HUD edge markers and
## the optional texture preview helper. Run:
##   godot --headless --path . --script res://tests/verify_arena_map.gd

const EXPECT_W := 40.04
const EXPECT_D := 23.1
const EXPECT_CX := -3.05
const EXPECT_CZ := 0.575
const EXPECT_CAM_SIZE := 13.8
const EDGE_RECT := Rect2(32, 196, 1446, 724)

var _errors := 0
var _checks := 0
var _gm: Node


func _init() -> void:
	call_deferred("_run")


func _expect(condition: bool, message: String) -> void:
	_checks += 1
	if not condition:
		_errors += 1
		push_error("[ARENA_MAP_VERIFY] " + message)


func _approx(a: float, b: float, tol: float = 0.02) -> bool:
	return absf(a - b) <= tol


func _open_room(room_id: String, mode: String) -> Node:
	_gm.start_room(room_id, mode)
	await process_frame
	await process_frame
	await process_frame
	return current_scene


func _settle_camera(arena: Node, seconds: float = 1.2) -> void:
	var steps := int(seconds * 60.0)
	for i in steps:
		arena._update_camera(1.0 / 60.0)


func _run() -> void:
	_gm = root.get_node("GameManager")
	_gm.cli["no-save"] = true
	_gm.cli["no-fullscreen"] = true
	_gm.cli.erase("screenshot")
	_gm.cli.erase("room")
	_gm.cli.erase("art-dir")

	# ---- 1) Layout is identical for every theme and Mode 08 --------------------------------
	for room_mode in [["room_01_courtyard", "short"], ["room_07_throne_room", "short"], ["mode_08_infinite", "infinite"]]:
		var arena: Node = await _open_room(str(room_mode[0]), str(room_mode[1]))
		_expect(arena != null, "arena scene loads for %s" % str(room_mode[0]))
		if arena == null:
			continue
		var info: Dictionary = arena.get_layout_info()
		var tag := str(room_mode[0])
		_expect(_approx(float(info["width"]), EXPECT_W, 0.05), "%s arena width %.3f == %.2f" % [tag, float(info["width"]), EXPECT_W])
		_expect(_approx(float(info["depth"]), EXPECT_D, 0.05), "%s arena depth %.3f == %.2f" % [tag, float(info["depth"]), EXPECT_D])
		_expect(_approx((float(info["x_min"]) + float(info["x_max"])) * 0.5, EXPECT_CX, 0.05), "%s arena center x" % tag)
		_expect(_approx((float(info["z_min"]) + float(info["z_max"])) * 0.5, EXPECT_CZ, 0.05), "%s arena center z" % tag)
		_expect(int(info["back_bays"]) >= 8 and int(info["side_bays"]) >= 6, "%s wall bay grid is modular (%d back, %d side)" % [tag, int(info["back_bays"]), int(info["side_bays"])])
		var cmin: Vector2 = info["camera_target_min"]
		var cmax: Vector2 = info["camera_target_max"]
		_expect(cmin.x <= cmax.x and cmin.y <= cmax.y, "%s camera clamp range is valid" % tag)
		_expect(arena.camera != null and _approx(float(arena.camera.size), EXPECT_CAM_SIZE, 0.01), "%s camera keeps the 13.8 orthographic size" % tag)
		_expect(arena.player != null, "%s player exists" % tag)
		if arena.player != null:
			var pp: Vector3 = arena.player.position
			_expect(pp.x > float(info["x_min"]) and pp.x < float(info["x_max"]) and pp.z > float(info["z_min"]) and pp.z < float(info["z_max"]), "%s player starts inside the playable rectangle" % tag)

		# ---- 2) Follow camera stays inside its clamps and keeps the player on screen ------
		var x0: float = float(info["x_min"]) + 0.8
		var x1: float = float(info["x_max"]) - 0.8
		var z0: float = float(info["z_min"]) + 0.8
		var z1: float = float(info["z_max"]) - 0.8
		for corner in [Vector3(x0, 0.0, z0), Vector3(x1, 0.0, z0), Vector3(x0, 0.0, z1), Vector3(x1, 0.0, z1), Vector3(EXPECT_CX, 0.0, EXPECT_CZ)]:
			arena.player.position = corner
			_settle_camera(arena)
			var focus: Vector3 = arena._cam_focus
			_expect(focus.x >= cmin.x - 0.15 and focus.x <= cmax.x + 0.15, "%s camera follow x clamped at (%.1f, %.1f): %.2f" % [tag, corner.x, corner.z, focus.x])
			_expect(focus.z >= cmin.y - 0.15 and focus.z <= cmax.y + 0.15, "%s camera follow z clamped at (%.1f, %.1f): %.2f" % [tag, corner.x, corner.z, focus.z])
			var view: Rect2 = arena.get_view_rect()
			_expect(view.has_point(Vector2(corner.x, corner.z)), "%s player stays inside the camera view at (%.1f, %.1f)" % [tag, corner.x, corner.z])

		if tag == "room_01_courtyard":
			_verify_markers(arena)
			_verify_optional_textures(arena)

	# ---- 3) Edge layer is hidden while an overlay is open (checked on the HUD only) --------
	print("[ARENA_MAP_VERIFY] %s (checks=%d, errors=%d)" % ["OK" if _errors == 0 else "FAILED", _checks, _errors])
	quit(0 if _errors == 0 else 1)


func _verify_markers(arena: Node) -> void:
	var hud = arena.hud
	_expect(hud != null, "arena has a HUD")
	if hud == null:
		return
	_expect(hud._edge_layer != null, "HUD builds the edge marker layer")
	var info: Dictionary = arena.get_layout_info()
	var x_min: float = float(info["x_min"])
	var x_max: float = float(info["x_max"])
	var z_min: float = float(info["z_min"])
	var z_max: float = float(info["z_max"])

	# Park the player in the back-left corner so the opposite side of the arena is off-screen.
	arena.player.position = Vector3(x_min + 1.5, 0.0, z_min + 1.5)
	_settle_camera(arena, 1.5)

	# --- Boss marker: boss far in the opposite corner, off-screen -> "BOSS" skull entry ---
	# Lazy load: the boss script references autoloads, so resolve it at runtime instead of
	# through the global class name (which is compiled before autoloads exist under --script).
	var boss_script: GDScript = load("res://scripts/entities/boss.gd")
	var stub_boss = boss_script.new()
	stub_boss.alive = true
	stub_boss.position = Vector3(x_max - 1.5, 0.0, z_max - 1.5)
	arena.boss = stub_boss
	arena.messes.clear()
	var prev_state: String = arena.state
	arena.state = "boss"
	var entries: Array = hud._edge_marker_entries()
	_expect(entries.size() == 1, "off-screen boss yields one edge marker (got %d)" % entries.size())
	if entries.size() == 1:
		var e: Dictionary = entries[0]
		_expect(str(e["icon"]) == "skull" and str(e["label"]) == "BOSS", "boss marker uses the skull icon and BOSS label")
		_expect(not EDGE_RECT.has_point(e["screen"]), "boss marker target lies outside the HUD safe rect")
		var dir: Vector2 = (e["screen"] as Vector2) - EDGE_RECT.get_center()
		_expect(dir.x > 0.0 and dir.y > 0.0, "boss marker direction matches the off-screen boss (down-right)")
	# Boss standing right next to the player -> on-screen -> no marker.
	stub_boss.position = arena._cam_focus + Vector3(1.0, 0.0, -0.5)
	entries = hud._edge_marker_entries()
	_expect(entries.is_empty(), "on-screen boss yields no edge marker (got %d)" % entries.size())
	arena.boss = null
	stub_boss.free()

	# --- Dirt markers: off-screen messes are summarised with a count ---
	arena.state = "shift"
	var n1 := Node3D.new()
	var n2 := Node3D.new()
	arena.add_child(n1)
	arena.add_child(n2)
	arena.messes.append({"pos": Vector3(x_max - 2.0, 0.0, z_max - 2.0), "node": n1, "radius": 1.2})
	entries = hud._edge_marker_entries()
	_expect(entries.size() == 1 and str(entries[0]["icon"]) == "dirt", "off-screen dirt yields one dirt marker")
	if entries.size() == 1:
		_expect(str(entries[0]["label"]) == "DIRT", "single off-screen mess label is DIRT (got %s)" % str(entries[0]["label"]))
		_expect(entries[0]["screen"].x > EDGE_RECT.end.x - 400.0, "dirt marker points toward the right side of the arena")
	arena.messes.append({"pos": Vector3(x_max - 4.0, 0.0, z_min + 6.0), "node": n2, "radius": 1.2})
	entries = hud._edge_marker_entries()
	_expect(entries.size() == 1 and str(entries[0]["label"]) == "DIRT x2", "two off-screen messes label as DIRT x2 (got %s)" % (str(entries[0]["label"]) if entries.size() == 1 else "none"))
	# A mess right on screen must not be flagged.
	arena.messes.append({"pos": Vector3(arena._cam_focus.x, 0.0, arena._cam_focus.z), "node": n2, "radius": 1.2})
	entries = hud._edge_marker_entries()
	_expect(entries.size() == 1 and str(entries[0]["label"]) == "DIRT x2", "on-screen mess is not counted as off-screen")
	arena.messes.clear()
	for c in [n1, n2]:
		arena.remove_child(c)
		c.free()

	# --- Visibility rules: active in shift/boss, hidden during overlays and other states ---
	arena.state = "shift"
	hud._upgrade_open = false
	hud._pause_open = false
	hud._result_shown = false
	hud.victory_instance = null
	hud._update_edge_markers()
	_expect(hud._edge_layer.visible, "edge layer visible during the shift")
	hud._upgrade_open = true
	hud._update_edge_markers()
	_expect(not hud._edge_layer.visible, "edge layer hidden while the upgrade overlay is open")
	hud._upgrade_open = false
	arena.state = "boss"
	hud._update_edge_markers()
	_expect(hud._edge_layer.visible, "edge layer visible during the boss phase")
	arena.state = "victory"
	hud._update_edge_markers()
	_expect(not hud._edge_layer.visible, "edge layer hidden after victory")
	arena.state = "shift"
	hud._update_edge_markers()

	# --- World-to-design mapping is centred and symmetric ---
	var c: Vector2 = hud._world_to_design(arena.camera.global_position)
	_expect(_approx(c.x, 960.0, 0.5) and _approx(c.y, 540.0, 0.5), "camera position maps to the HUD design centre")
	arena.state = prev_state


func _verify_optional_textures(arena: Node) -> void:
	arena._art_preview_dir = ""
	arena._art_preview_cache.clear()
	_expect(arena._optional_tex("__definitely_missing_texture__") == null, "missing optional texture resolves to null")
	var live_var: Texture2D = arena._optional_tex("floor_variation")
	_expect(live_var == null or live_var.get_width() == 1024, "optional texture helper returns a texture or null")
	# Candidate preview folder (`art_src/work/arena_art_v1`): when present, the helper must load
	# candidates straight from disk without Godot import and cache them.
	var cand := ProjectSettings.globalize_path("res://art_src/work/arena_art_v1").replace("\\", "/")
	if DirAccess.dir_exists_absolute(cand):
		arena._art_preview_dir = cand
		arena._art_preview_cache.clear()
		var overlay: Texture2D = arena._optional_tex("floor_variation")
		_expect(overlay != null and overlay.get_width() == 1024 and overlay.get_height() == 768, "preview helper loads floor_variation.png from --art-dir")
		var atlas: Texture2D = arena._optional_tex("wall_atlas_courtyard")
		_expect(atlas != null and atlas.get_width() == 1024 and atlas.get_height() == 1024, "preview helper loads wall_atlas_courtyard.png from --art-dir")
		var strip: Texture2D = arena._optional_tex("floor_border_strip")
		_expect(strip != null and strip.get_width() == 512, "preview helper loads floor_border_strip.png from --art-dir")
		var rug: Texture2D = arena._optional_tex("rug_great_hall")
		_expect(rug != null and rug.get_width() == 1848, "preview helper loads rug_great_hall.png from --art-dir")
		_expect(arena._optional_tex("floor_variation") == overlay, "preview helper caches resolved textures")
		_expect(arena._optional_tex("__still_missing__") == null, "preview helper still returns null for missing names")
		# Applying the preview to the live meshes must not error.
		arena._apply_floor_overlay()
		_expect(arena._floor_overlay_mesh.visible, "floor overlay mesh turns on when the overlay texture resolves")
		arena._art_preview_dir = ""
		arena._art_preview_cache.clear()
	else:
		print("[ARENA_MAP_VERIFY] candidate folder not found, preview load checks skipped: ", cand)
