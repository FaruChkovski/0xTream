extends Node
## Functional check of the Janitor's Walk + Idle sprite wiring (scripts/entities/player.gd).
## Run (as a scene, so the game autoloads exist):
##   godot --headless --path . res://tools/verify_janitor_anim_player.tscn
##
## Drives the real Janitor script's _setup_walk_idle() / _update_walk_idle() on a real
## SpriteFactory character (no arena needed) and checks: atlas grid, pixel size / height
## compensation, frame ranges, clip order, frame timing at 60 fps and flip_h preservation.

var errors: Array[String] = []


func check(ok: bool, msg: String) -> void:
	if ok:
		print("PASS " + msg)
	else:
		errors.append(msg)
		print("FAIL " + msg)


func _ready() -> void:
	var holder := Node3D.new()
	add_child(holder)
	var info: Dictionary = SpriteFactory.add_character(holder, "janitor", 2.92, Color.WHITE, 1.0)
	var player: Janitor = load("res://scripts/entities/player.gd").new()
	player.sprite = info["sprite"]
	player.visual = info["visual"]
	player.shadow = info["shadow"]
	add_child(player)
	player.set_process(false)  # no arena in this harness; drive the animation helpers directly
	var s: Sprite3D = player.sprite
	var tex: Texture2D = SpriteFactory.resolve_texture("janitor_anim")
	check(tex != null, "atlas texture res://assets/sprites/janitor_anim.png loads")
	if tex == null:
		_finish()
		return

	# --- setup -------------------------------------------------------------
	player._setup_walk_idle()
	check(player._walk_idle_ok, "player switches to the walk/idle atlas")
	check(s.texture == tex, "Sprite3D now uses the atlas texture")
	check(s.hframes == 8 and s.vframes == 2, "hframes=8, vframes=2 (got %d x %d)" % [s.hframes, s.vframes])
	check(tex.get_width() / 8 == 492 and tex.get_height() / 2 == 640,
		"atlas cells are 492x640 (got %dx%d)" % [tex.get_width() / 8, tex.get_height() / 2])
	check(s.frame == 8, "starts on idle frame 8 (atlas index 8), got %d" % s.frame)

	# --- on-screen size compensation ----------------------------------------
	var cell_h: float = float(tex.get_height()) / 2.0
	var want_pixel: float = (2.92 * 1.0665) / cell_h
	check(absf(s.pixel_size - want_pixel) < 1e-6, "pixel_size compensated: %.6f m/px (cell %.0f px -> %.4f m)" % [s.pixel_size, cell_h, s.pixel_size * cell_h])
	check(absf(s.position.y - 2.92 * 1.0665 * 0.5) < 1e-4, "sprite centre raised so feet stay on the ground (y=%.4f)" % s.position.y)
	# effective character height: static 1309 design px in a 1327-px crop at 2.92 m
	# vs animated 1309 design px in a 1415.3-px window at 2.92*1.0665 m
	var static_h: float = 2.92 * (1309.0 / 1327.0)
	var anim_h: float = (2.92 * 1.0665) * (1309.0 / 1415.3)
	check(absf(static_h - anim_h) < 0.002, "character on-screen height matches static sprite: %.4f m vs %.4f m" % [anim_h, static_h])

	# --- idle clip: frames 8..15 @ 6 fps ------------------------------------
	var dt: float = 1.0 / 60.0
	var idle_seq: Array[int] = []
	for i in range(180):  # 3 s
		player._update_walk_idle(dt, false)
		idle_seq.append(s.frame)
	var idle_seen: Array[int] = []
	var idle_trans: int = 0
	for i in range(idle_seq.size()):
		if not idle_seen.has(idle_seq[i]):
			idle_seen.append(idle_seq[i])
		if i > 0 and idle_seq[i] != idle_seq[i - 1]:
			idle_trans += 1
	idle_seen.sort()
	check(idle_seen == [8, 9, 10, 11, 12, 13, 14, 15], "idle plays only frames 8..15 (saw %s)" % str(idle_seen))
	check(idle_trans >= 17 and idle_trans <= 18, "idle advances ~6 fps over 3 s (transitions %d, expected 18)" % idle_trans)
	var idle_order: Array[int] = []
	for f in idle_seq:
		if idle_order.is_empty() or idle_order[-1] != f:
			idle_order.append(f)
	check(idle_order[0] == 8 and idle_order[1] == 9 and idle_order[7] == 15 and idle_order[8] == 8,
		"idle frame order 8,9,...,15,8 loops in row 1")

	# --- walk clip: frames 0..7 @ 12 fps ------------------------------------
	s.flip_h = true
	player._update_walk_idle(dt, true)  # idle -> walk resets to frame 0
	check(s.frame == 0, "idle -> walk starts on walk frame 0 (got %d)" % s.frame)
	var walk_seq: Array[int] = []
	for i in range(180):
		player._update_walk_idle(dt, true)
		walk_seq.append(s.frame)
	var walk_seen: Array[int] = []
	var walk_trans: int = 0
	for i in range(walk_seq.size()):
		if not walk_seen.has(walk_seq[i]):
			walk_seen.append(walk_seq[i])
		if i > 0 and walk_seq[i] != walk_seq[i - 1]:
			walk_trans += 1
	walk_seen.sort()
	check(walk_seen == [0, 1, 2, 3, 4, 5, 6, 7], "walk plays only frames 0..7 (saw %s)" % str(walk_seen))
	check(walk_trans >= 35 and walk_trans <= 36, "walk advances ~12 fps over 3 s (transitions %d, expected 36)" % walk_trans)
	var walk_order: Array[int] = []
	for f in walk_seq:
		if walk_order.is_empty() or walk_order[-1] != f:
			walk_order.append(f)
	check(walk_order[0] == 0 and walk_order[1] == 1 and walk_order[7] == 7 and walk_order[8] == 0,
		"walk frame order 0,1,...,7,0 loops in row 0")
	check(s.flip_h == true, "flip_h preserved by the animation updates")

	# --- state switches ------------------------------------------------------
	player._update_walk_idle(dt, false)
	check(s.frame == 8, "walk -> idle restarts on idle frame 8 (got %d)" % s.frame)
	player._update_walk_idle(0.5, false)
	check(s.frame == 11, "idle holds a steady 6 fps clock (frame 11 after 0.5 s, got %d)" % s.frame)
	player._update_walk_idle(dt, true)
	check(s.frame == 0, "walk restarts at frame 0 after stopping (got %d)" % s.frame)

	_finish()


func _finish() -> void:
	print("RESULT %s (%d failed)" % ["OK" if errors.is_empty() else "FAILED", errors.size()])
	get_tree().quit(0 if errors.is_empty() else 1)
