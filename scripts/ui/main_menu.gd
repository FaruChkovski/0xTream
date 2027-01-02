extends Control
## Main menu / room select for Chat vs. Streamer: Dungeon Corp.

const C_BG := Color(0.06, 0.045, 0.1, 0.94)
const C_BORDER := Color("#4a3a73")
const C_GOLD := Color("#f5b53b")
const C_GOLD_LIGHT := Color("#ffe08a")
const C_PURPLE := Color("#a78bfa")
const C_PURPLE_LIGHT := Color("#c4b5fd")
const C_TEXT := Color("#f4efe4")
const C_MUTED := Color("#b9afd0")
const C_GREEN := Color("#86efac")
const C_RED := Color("#ff6b6b")
const C_CYAN := Color("#67e8f9")
const C_ORANGE := Color("#fb923c")
const HAZARD_NAMES := {
	"mud": "MUD PUDDLES", "grease": "GREASE SLICKS", "oil": "OIL SLICKS", "acid": "ACID POOLS",
	"dust": "DUST CLOUDS", "rat_swarm": "RAT SWARMS", "lasers": "GOLD LASERS",
}

var f_head: Font
var f_body: Font
var selected_index: int = 0
var room_configs: Array[RoomConfig] = []
var room_rows_box: Control
var spotlight_refs: Dictionary = {}
var primary_btn: Button
var preview_btn: Button
var board_progress_label: Label
var tier_selector: Control
var tier_label: Label
var tier_prev_btn: Button
var tier_next_btn: Button
var board_rows: Array = []
var modal_root: Control
var modals: Dictionary = {}
var current_modal: String = ""
var settings_toggles: Dictionary = {}
var volume_sliders: Dictionary = {}
var volume_labels: Dictionary = {}
var reset_confirm: bool = false
var reset_btn: Button
var glow_a: TextureRect
var glow_b: TextureRect
var _time: float = 0.0


func _ready() -> void:
	load_fonts()
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	room_configs = GameManager.get_room_configs()
	selected_index = clampi(GameManager.get_unlocked_room() - 1, 0, 6)
	if GameManager.cli.has("selected-room"):
		var want: String = str(GameManager.cli["selected-room"])
		for i in room_configs.size():
			if room_configs[i].id == want:
				selected_index = i
	Input.set_mouse_mode(Input.MOUSE_MODE_VISIBLE)
	_build_background()
	_build_left_column()
	_build_room_board()
	_build_modals()
	_refresh_board()
	if GameManager.cli.has("menu-modal"):
		var which := str(GameManager.cli["menu-modal"])
		if modals.has(which):
			_open_modal(which)
	AudioManager.play_music("menu")


func load_fonts() -> void:
	f_head = load("res://assets/fonts/LilitaOne-Regular.ttf")
	f_body = load("res://assets/fonts/Nunito-Variable.ttf")
	set_process(true)


# ===========================================================================
# HELPERS
# ===========================================================================

func _style(bg: Color, border: Color = Color.TRANSPARENT, bw: int = 0, r: int = 18, shadow: bool = false) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(r)
	if shadow:
		sb.shadow_color = Color(0, 0, 0, 0.38)
		sb.shadow_size = 10
		sb.shadow_offset = Vector2(0, 5)
	return sb


func _panel(parent: Node, pos: Vector2, sz: Vector2, bg: Color = C_BG, border: Color = C_BORDER, r: int = 22, bw: int = 2, shadow: bool = true) -> Panel:
	var p := Panel.new()
	p.position = pos
	p.size = sz
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_theme_stylebox_override("panel", _style(bg, border, bw, r, shadow))
	parent.add_child(p)
	return p


func _lbl(parent: Node, text: String, pos: Vector2, sz: Vector2, heading: bool, fs: int, color: Color, align: int = HORIZONTAL_ALIGNMENT_LEFT, outline: int = 0, valign: int = VERTICAL_ALIGNMENT_CENTER, wrap: bool = false) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = align
	l.vertical_alignment = valign
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_font_override("font", f_head if heading else f_body)
	l.add_theme_font_size_override("font_size", fs)
	l.add_theme_color_override("font_color", color)
	if outline > 0:
		l.add_theme_constant_override("outline_size", outline)
		l.add_theme_color_override("font_outline_color", Color(0.055, 0.03, 0.085, 1.0))
	parent.add_child(l)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.position = pos
	l.size = sz
	if wrap:
		l.set_deferred("size", sz)
	return l


func _tex(parent: Node, ref: String, pos: Vector2, sz: Vector2, color: Color = Color.WHITE) -> TextureRect:
	var tr := TextureRect.new()
	tr.position = pos
	tr.size = sz
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr.modulate = color
	if ResourceLoader.exists(ref):
		tr.texture = load(ref)
	parent.add_child(tr)
	return tr


func _button(parent: Node, text: String, pos: Vector2, sz: Vector2, accent: Color, primary: bool = true, fsize: int = 28, r: int = 16) -> Button:
	var b := Button.new()
	b.text = text
	b.position = pos
	b.size = sz
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", f_head)
	b.add_theme_font_size_override("font_size", fsize)
	var base_bg := accent.darkened(0.42) if primary else Color("#201835")
	b.add_theme_stylebox_override("normal", _style(base_bg, accent, 2, r, true))
	b.add_theme_stylebox_override("hover", _style(base_bg.lightened(0.13), accent.lightened(0.35), 3, r, true))
	b.add_theme_stylebox_override("pressed", _style(base_bg.darkened(0.2), accent, 2, r, false))
	var dis := _style(Color("#1a1428"), Color("#3a2e55"), 2, r, false)
	b.add_theme_stylebox_override("disabled", dis)
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.add_theme_color_override("font_color", Color.WHITE if primary else C_TEXT)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", C_GOLD_LIGHT)
	b.add_theme_color_override("font_disabled_color", Color(0.55, 0.5, 0.66, 0.8))
	parent.add_child(b)
	return b


func _click() -> void:
	AudioManager.play_sfx("click", 1.0, -5.0, 0.03)


# ===========================================================================
# BACKGROUND
# ===========================================================================

func _build_background() -> void:
	var bg := TextureRect.new()
	bg.position = Vector2.ZERO
	bg.size = Vector2(1920, 1080)
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists("res://assets/ui/menu_bg.png"):
		bg.texture = load("res://assets/ui/menu_bg.png")
	add_child(bg)
	# dark vignette overlays: left is darker for legibility, bottom fade
	var left_fade := ColorRect.new()
	left_fade.position = Vector2.ZERO
	left_fade.size = Vector2(870, 1080)
	left_fade.color = Color(0.035, 0.024, 0.07, 0.86)
	left_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(left_fade)
	# gradient-ish steps for the fade edge
	for i in 6:
		var strip := ColorRect.new()
		strip.position = Vector2(870 + i * 24, 0)
		strip.size = Vector2(24, 1080)
		strip.color = Color(0.035, 0.024, 0.07, 0.86 * (1.0 - float(i + 1) / 6.0))
		strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(strip)
	var top_fade := ColorRect.new()
	top_fade.position = Vector2(0, 0)
	top_fade.size = Vector2(1920, 110)
	top_fade.color = Color(0.035, 0.024, 0.07, 0.6)
	top_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(top_fade)
	glow_a = _tex(self, "res://assets/textures/fx_glow.png", Vector2(560, 300), Vector2(720, 720), Color(0.55, 0.36, 0.95, 0.18))
	glow_a.z_index = -1
	glow_b = _tex(self, "res://assets/textures/fx_glow.png", Vector2(1100, 700), Vector2(520, 520), Color(0.96, 0.62, 0.24, 0.1))
	glow_b.z_index = -1


# ===========================================================================
# LEFT COLUMN
# ===========================================================================

func _build_left_column() -> void:
	# Brand
	var brand_bg := _panel(self, Vector2(76, 38), Vector2(250, 42), Color(0.09, 0.065, 0.16, 0.9), C_GOLD, 14, 2, false)
	_lbl(brand_bg, "0xTREAM", Vector2(16, -2), Vector2(130, 42), true, 24, C_GOLD_LIGHT)
	_lbl(brand_bg, "PRESENTS", Vector2(132, 2), Vector2(108, 36), true, 16, C_MUTED, HORIZONTAL_ALIGNMENT_RIGHT)

	# Logo
	_lbl(self, "CHAT", Vector2(82, 90), Vector2(272, 102), true, 90, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT, 16)
	_lbl(self, "vs.", Vector2(336, 122), Vector2(102, 64), true, 52, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, 12)
	_lbl(self, "STREAMER", Vector2(426, 90), Vector2(460, 102), true, 90, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_LEFT, 16)
	_lbl(self, "DUNGEON CORP", Vector2(86, 180), Vector2(760, 96), true, 84, C_GOLD, HORIZONTAL_ALIGNMENT_LEFT, 16)
	_lbl(self, "Clean the castle. Survive the chat.", Vector2(90, 278), Vector2(720, 36), false, 25, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT, 6)
	_lbl(self, "7 cursed rooms  ·  70 minutes  ·  1 very tired janitor", Vector2(92, 312), Vector2(720, 28), false, 18, C_MUTED, HORIZONTAL_ALIGNMENT_LEFT, 4)

	# Selected shift spotlight
	var spot := _panel(self, Vector2(90, 354), Vector2(760, 272), Color(0.06, 0.045, 0.11, 0.93), Color("#6d54a8"), 24, 2, true)
	_lbl(spot, "SELECTED SHIFT", Vector2(28, 16), Vector2(220, 26), true, 18, C_MUTED)
	var sel_pill := _panel(spot, Vector2(590, 14), Vector2(142, 32), Color(0.16, 0.12, 0.28, 0.95), C_PURPLE, 12, 2, false)
	spotlight_refs["pill"] = _lbl(sel_pill, "ROOM 01 / 07", Vector2(0, -1), Vector2(142, 32), true, 17, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
	spotlight_refs["name"] = _lbl(spot, "The Courtyard", Vector2(28, 44), Vector2(520, 50), true, 44, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT, 0)
	spotlight_refs["subtitle"] = _lbl(spot, "Rain, mud and a knight with something to prove.", Vector2(28, 94), Vector2(520, 38), false, 17, C_MUTED, HORIZONTAL_ALIGNMENT_LEFT, 0, VERTICAL_ALIGNMENT_TOP, true)
	spotlight_refs["boss"] = _lbl(spot, "BOSS: Sir Mud-a-Lot", Vector2(28, 136), Vector2(520, 34), true, 24, C_GOLD_LIGHT)
	spotlight_refs["boss_title"] = _lbl(spot, "The Drenched Defender", Vector2(28, 164), Vector2(520, 24), false, 16, C_MUTED, HORIZONTAL_ALIGNMENT_LEFT, 0, VERTICAL_ALIGNMENT_TOP)
	var chip1 := _panel(spot, Vector2(24, 192), Vector2(154, 34), Color(0.12, 0.095, 0.21, 0.95), Color("#4c3a78"), 12, 2, false)
	_lbl(chip1, "10:00 SHIFT", Vector2(0, -1), Vector2(154, 34), true, 17, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	var chip2 := _panel(spot, Vector2(186, 192), Vector2(124, 34), Color(0.12, 0.095, 0.21, 0.95), Color("#4c3a78"), 12, 2, false)
	_lbl(chip2, "7 VOTES", Vector2(0, -1), Vector2(124, 34), true, 17, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	var chip3 := _panel(spot, Vector2(318, 192), Vector2(184, 34), Color(0.12, 0.095, 0.21, 0.95), Color("#4c3a78"), 12, 2, false)
	spotlight_refs["hazard"] = _lbl(chip3, "MUD PUDDLES", Vector2(0, -1), Vector2(184, 34), true, 17, C_ORANGE, HORIZONTAL_ALIGNMENT_CENTER)
	spotlight_refs["boss_art"] = _tex(spot, "res://assets/sprites/boss_mud.png", Vector2(552, 42), Vector2(190, 190))
	spotlight_refs["status"] = _lbl(spot, "", Vector2(28, 230), Vector2(516, 30), true, 17, C_GREEN)
	# action buttons
	primary_btn = _button(self, "CLOCK IN · 10:00 SHIFT", Vector2(90, 642), Vector2(478, 72), Color("#8b5cf6"), true, 28)
	primary_btn.pressed.connect(_on_primary_pressed)
	preview_btn = _button(self, "PREVIEW · 3:00", Vector2(582, 642), Vector2(268, 72), Color("#f5b53b"), false, 25)
	preview_btn.pressed.connect(_on_preview_pressed)

	# Mode 8 big banner button
	var mode_btn := Button.new()
	mode_btn.position = Vector2(90, 730)
	mode_btn.size = Vector2(760, 112)
	mode_btn.focus_mode = Control.FOCUS_NONE
	var mnormal := _style(Color(0.16, 0.095, 0.25, 0.96), C_GOLD, 2, 22, true)
	var mhover := _style(Color(0.24, 0.14, 0.36, 0.98), C_GOLD_LIGHT, 3, 22, true)
	mode_btn.add_theme_stylebox_override("normal", mnormal)
	mode_btn.add_theme_stylebox_override("hover", mhover)
	mode_btn.add_theme_stylebox_override("pressed", _style(Color(0.12, 0.07, 0.2, 0.98), C_GOLD, 2, 22, false))
	mode_btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	mode_btn.pressed.connect(_on_infinite_pressed)
	add_child(mode_btn)
	_tex(mode_btn, "res://assets/ui/icon_star.png", Vector2(24, 24), Vector2(64, 64))
	_lbl(mode_btn, "MODE 08", Vector2(104, 12), Vector2(110, 26), true, 18, C_GOLD, HORIZONTAL_ALIGNMENT_LEFT)
	_lbl(mode_btn, "0xTREAM INFINITE", Vector2(198, 8), Vector2(430, 46), true, 36, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_LEFT, 8)
	_lbl(mode_btn, "45-second votes. Stacking chaos. No closing time.", Vector2(104, 62), Vector2(520, 30), false, 19, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT)
	_lbl(mode_btn, "ENTER  >", Vector2(620, 38), Vector2(122, 36), true, 22, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)

	# bottom small buttons
	var how_btn := _button(self, "HOW TO PLAY", Vector2(90, 862), Vector2(238, 54), Color("#8b5cf6"), false, 21, 14)
	how_btn.pressed.connect(_open_modal.bind("help"))
	var set_btn := _button(self, "SETTINGS", Vector2(340, 862), Vector2(238, 54), Color("#8b5cf6"), false, 21, 14)
	set_btn.pressed.connect(_open_modal.bind("settings"))
	var cred_btn := _button(self, "CREDITS & AI", Vector2(590, 862), Vector2(260, 54), Color("#8b5cf6"), false, 21, 14)
	cred_btn.pressed.connect(_open_modal.bind("credits"))
	_lbl(self, "0xTREAM  ·  build 0.1.0  ·  Asmongold's AI Game Jam 2027", Vector2(90, 934), Vector2(760, 26), false, 15, Color(0.75, 0.7, 0.88, 0.55))


# ===========================================================================
# ROOM BOARD (RIGHT)
# ===========================================================================

func _build_room_board() -> void:
	var board := _panel(self, Vector2(886, 70), Vector2(948, 900), Color(0.052, 0.039, 0.095, 0.94), Color("#5c468f"), 26, 2, true)
	_lbl(board, "THE CASTLE", Vector2(32, 20), Vector2(400, 46), true, 36, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_LEFT, 6)
	_lbl(board, "Seven cursed rooms. Pick a shift, then clock in.", Vector2(34, 66), Vector2(520, 28), false, 19, C_MUTED)
	tier_selector = Control.new()
	tier_selector.position = Vector2(560, 18)
	tier_selector.size = Vector2(340, 40)
	tier_selector.mouse_filter = Control.MOUSE_FILTER_IGNORE
	board.add_child(tier_selector)
	tier_prev_btn = _button(tier_selector, "<", Vector2(0, 0), Vector2(44, 38), C_PURPLE, false, 25, 12)
	tier_prev_btn.pressed.connect(_on_tier_prev_pressed)
	tier_label = _lbl(tier_selector, "NG+0", Vector2(50, 0), Vector2(132, 38), true, 24, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
	tier_next_btn = _button(tier_selector, ">", Vector2(188, 0), Vector2(44, 38), C_PURPLE, false, 25, 12)
	tier_next_btn.pressed.connect(_on_tier_next_pressed)
	board_progress_label = _lbl(board, "NG+0 · 0 / 7 ROOMS CLEARED", Vector2(560, 62), Vector2(340, 30), true, 18, C_GREEN, HORIZONTAL_ALIGNMENT_RIGHT)
	var sep := ColorRect.new()
	sep.position = Vector2(30, 102)
	sep.size = Vector2(888, 2)
	sep.color = Color(0.36, 0.28, 0.54, 0.6)
	sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	board.add_child(sep)
	room_rows_box = Control.new()
	room_rows_box.position = Vector2(24, 114)
	room_rows_box.size = Vector2(900, 744)
	room_rows_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	board.add_child(room_rows_box)
	_lbl(board, "BEST TIME IS YOUR FASTEST FULL SHIFT  ·  LOCKED ROOMS CAN STILL BE PREVIEWED FOR 3:00", Vector2(24, 860), Vector2(900, 26), true, 15, Color(0.7, 0.64, 0.84, 0.55), HORIZONTAL_ALIGNMENT_CENTER)


func _refresh_board() -> void:
	# statuses and buttons
	var unlocked: int = GameManager.get_unlocked_room()
	var cleared: Dictionary = GameManager.get_room_clears()
	var cleared_count := 0
	for cfg in room_configs:
		if cleared.has(cfg.id):
			cleared_count += 1
	board_progress_label.text = "NG+%d · %d / 7 ROOMS CLEARED" % [GameManager.ng_plus_level, cleared_count]
	tier_selector.visible = int(GameManager.save_data.get("highest_ng_plus_unlocked", 0)) > 0
	tier_label.text = "NG+%d" % GameManager.ng_plus_level
	tier_prev_btn.disabled = GameManager.ng_plus_level <= 0
	tier_next_btn.disabled = GameManager.ng_plus_level >= int(GameManager.save_data.get("highest_ng_plus_unlocked", 0))
	_refresh_spotlight()
	_rebuild_room_rows()


func _refresh_spotlight() -> void:
	var cfg: RoomConfig = room_configs[clampi(selected_index, 0, room_configs.size() - 1)]
	var unlocked: int = GameManager.get_unlocked_room()
	var is_unlocked: bool = selected_index < unlocked
	var cleared: Dictionary = GameManager.get_room_clears()
	var bests: Dictionary = GameManager.get_room_bests()
	spotlight_refs["pill"].text = "ROOM %02d / 07" % cfg.index
	spotlight_refs["name"].text = cfg.display_name
	spotlight_refs["subtitle"].text = cfg.subtitle
	spotlight_refs["boss"].text = "BOSS: %s" % cfg.boss_name
	spotlight_refs["boss_title"].text = cfg.boss_title
	spotlight_refs["hazard"].text = HAZARD_NAMES.get(cfg.hazard_type, str(cfg.hazard_type).to_upper())
	spotlight_refs["hazard"].add_theme_color_override("font_color", cfg.accent_color.lightened(0.15))
	var art_path := "res://assets/sprites/%s.png" % cfg.boss_id
	spotlight_refs["boss_art"].texture = load(art_path) if ResourceLoader.exists(art_path) else null
	var status := ""
	if cleared.has(cfg.id):
		var bt := float(bests.get(cfg.id, 0.0))
		status = "CLEARED  ·  BEST %s" % _fmt_time(bt) if bt > 0.0 else "CLEARED"
		spotlight_refs["status"].add_theme_color_override("font_color", C_GREEN)
	elif is_unlocked:
		status = "UNLOCKED  ·  SHIFT STARTS AT 0:00"
		spotlight_refs["status"].add_theme_color_override("font_color", C_GOLD_LIGHT)
	else:
		var prev_cfg: RoomConfig = room_configs[maxi(0, cfg.index - 2)]
		status = "LOCKED FOR NG+%d  ·  Clear %s (or preview below)" % [GameManager.ng_plus_level, prev_cfg.display_name]
		spotlight_refs["status"].add_theme_color_override("font_color", C_RED)
	var oc_rank: int = GameManager.get_overclock_rank(cfg.id)
	if oc_rank > 0 and (cleared.has(cfg.id) or is_unlocked):
		status += "  ·  OC RANK %d/%d" % [oc_rank, GameManager.MAX_OVERCLOCK_RANK]
	spotlight_refs["status"].text = status
	if is_unlocked:
		primary_btn.disabled = false
		primary_btn.text = "CLOCK IN · 10:00 SHIFT" if cfg.index > 1 or cleared.is_empty() else "REPLAY · 10:00 SHIFT"
		primary_btn.add_theme_color_override("font_color", Color.WHITE)
		preview_btn.text = "PREVIEW · 3:00"
		preview_btn.disabled = false
	else:
		primary_btn.disabled = true
		primary_btn.text = "LOCKED · CLEAR ROOM %d" % (cfg.index - 1)
		preview_btn.text = "PREVIEW · 3:00"
		preview_btn.disabled = false


func _rebuild_room_rows() -> void:
	for c in room_rows_box.get_children():
		c.queue_free()
	board_rows.clear()
	var unlocked: int = GameManager.get_unlocked_room()
	var cleared: Dictionary = GameManager.get_room_clears()
	var bests: Dictionary = GameManager.get_room_bests()
	for i in room_configs.size():
		var cfg: RoomConfig = room_configs[i]
		var is_selected := i == selected_index
		var is_unlocked: bool = i < unlocked
		var is_cleared: bool = cleared.has(cfg.id)
		var b := Button.new()
		b.position = Vector2(0, i * 104)
		b.size = Vector2(896, 94)
		b.focus_mode = Control.FOCUS_NONE
		b.text = ""
		var border: Color = cfg.accent_color if is_selected else Color("#3d2f61")
		var bg: Color = Color(0.14, 0.105, 0.24, 0.97) if is_selected else Color(0.095, 0.073, 0.165, 0.92)
		var normal := _style(bg, border, 3 if is_selected else 2, 18, is_selected)
		var hover := _style(Color(0.17, 0.13, 0.29, 0.98), cfg.accent_color.lightened(0.2), 3, 18, true)
		b.add_theme_stylebox_override("normal", normal)
		b.add_theme_stylebox_override("hover", hover)
		b.add_theme_stylebox_override("pressed", _style(Color(0.12, 0.09, 0.21, 0.98), cfg.accent_color, 3, 18, false))
		b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
		b.pressed.connect(_on_room_row_pressed.bind(i))
		room_rows_box.add_child(b)
		# number badge
		var badge := Panel.new()
		badge.position = Vector2(16, 15)
		badge.size = Vector2(64, 64)
		badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
		badge.add_theme_stylebox_override("panel", _style(cfg.theme_color.darkened(0.38), cfg.accent_color, 2, 16, false))
		b.add_child(badge)
		_lbl(badge, "%02d" % cfg.index, Vector2(0, -2), Vector2(64, 64), true, 32, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
		# names
		var name_lbl := _lbl(b, cfg.display_name, Vector2(98, 10), Vector2(520, 38), true, 29, C_TEXT if (is_unlocked or is_selected) else C_MUTED)
		var sub := "Boss: %s" % cfg.boss_name
		if is_cleared:
			sub += "  ·  cleared"
		var sub_lbl := _lbl(b, sub, Vector2(98, 48), Vector2(560, 28), false, 17, C_MUTED)
		sub_lbl.clip_text = true
		# overclock rank badge + hover tooltip with the scaled perk bonus
		var oc_rank: int = GameManager.get_overclock_rank(cfg.id)
		if oc_rank > 0:
			sub_lbl.size = Vector2(326, 28)
			_lbl(b, "OVERCLOCK %d/%d" % [oc_rank, GameManager.MAX_OVERCLOCK_RANK], Vector2(430, 50), Vector2(222, 26), true, 15, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)
			b.tooltip_text = "Overclock rank %d/%d — %s" % [oc_rank, GameManager.MAX_OVERCLOCK_RANK, GameManager.get_overclock_bonus_text(cfg.id)]
		# right status
		var stat_text := ""
		var stat_col := C_MUTED
		if is_cleared:
			stat_text = "CLEARED"
			stat_col = C_GREEN
			var bt := float(bests.get(cfg.id, 0.0))
			if bt > 0.0:
				_lbl(b, "BEST " + _fmt_time(bt), Vector2(676, 50), Vector2(190, 26), true, 16, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)
		elif is_unlocked:
			stat_text = "NEXT UP" if i == unlocked - 1 else "UNLOCKED"
			stat_col = C_GOLD_LIGHT if i == unlocked - 1 else C_CYAN
		else:
			stat_text = "LOCKED"
			stat_col = Color(0.65, 0.59, 0.78, 0.7)
		var status_lbl := _lbl(b, stat_text, Vector2(660, 12), Vector2(206, 34), true, 20, stat_col, HORIZONTAL_ALIGNMENT_RIGHT)
		# arrow / lock
		var icon_ref := "res://assets/ui/icon_arrow.png" if is_unlocked else "res://assets/ui/icon_lock.png"
		var icon := _tex(b, icon_ref, Vector2(846, 32), Vector2(30, 30), Color(1, 1, 1, 0.9) if is_unlocked else Color(1, 1, 1, 0.45))
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		board_rows.append({"button": b, "badge": badge, "name": name_lbl, "status": status_lbl})


func _fmt_time(sec: float) -> String:
	var s := int(maxf(0.0, floor(sec)))
	return "%d:%02d" % [s / 60, s % 60]


# ===========================================================================
# MENU ACTIONS
# ===========================================================================

func _on_room_row_pressed(index: int) -> void:
	_click()
	selected_index = index
	_refresh_board()


func _on_tier_prev_pressed() -> void:
	_change_ng_plus_tier(-1)


func _on_tier_next_pressed() -> void:
	_change_ng_plus_tier(1)


func _change_ng_plus_tier(delta: int) -> void:
	var target := GameManager.ng_plus_level + delta
	if not GameManager.set_ng_plus_level(target):
		return
	_click()
	selected_index = clampi(GameManager.get_unlocked_room() - 1, 0, room_configs.size() - 1)
	_refresh_board()


func _on_primary_pressed() -> void:
	_click()
	var cfg: RoomConfig = room_configs[selected_index]
	if selected_index >= GameManager.get_unlocked_room():
		return
	GameManager.start_room(cfg.id, "campaign")


func _on_preview_pressed() -> void:
	_click()
	var cfg: RoomConfig = room_configs[selected_index]
	GameManager.start_room(cfg.id, "short")


func _on_infinite_pressed() -> void:
	_click()
	GameManager.start_room(GameManager.INFINITE_ID, "infinite")


# ===========================================================================
# MODALS: HELP / SETTINGS / CREDITS
# ===========================================================================

func _build_modals() -> void:
	modal_root = Control.new()
	modal_root.position = Vector2.ZERO
	modal_root.size = Vector2(1920, 1080)
	modal_root.visible = false
	modal_root.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(modal_root)

	# --- HELP ---
	var help := Control.new()
	help.position = Vector2.ZERO
	help.size = Vector2(1920, 1080)
	help.mouse_filter = Control.MOUSE_FILTER_STOP
	help.visible = false
	modal_root.add_child(help)
	var hdim := ColorRect.new()
	hdim.position = Vector2.ZERO
	hdim.size = Vector2(1920, 1080)
	hdim.color = Color(0.02, 0.015, 0.045, 0.84)
	hdim.mouse_filter = Control.MOUSE_FILTER_STOP
	help.add_child(hdim)
	var hp := _panel(help, Vector2(360, 96), Vector2(1200, 888), Color(0.07, 0.053, 0.125, 0.99), Color("#6d54a8"), 26, 3, true)
	_lbl(hp, "HOW TO WORK THE SHIFT", Vector2(0, 24), Vector2(1200, 64), true, 54, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, 8)
	_lbl(hp, "A stressed janitor. A cursed castle. A Live Chat with too much power.", Vector2(0, 88), Vector2(1200, 30), false, 21, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	var sections := [
		["01", "SHIFT · 0:00 – 8:00", "Stand near cursed messes to scrub them. Every room hides a dirt quota: hit 100% before 8:00 to earn SPOTLESS ADVANTAGE and start the boss at 85% HP. Survive escalating waves, grab XP, and pick one of three upgrades every level. Gold is score.", C_GREEN],
		["02", "LIVE CHAT · EVERY 60 SECONDS", "Your viewers are simulated, relentless, and not on your side. Chat votes on three modifiers: buffs, monster swarms, or pranks like Floor is Lava. Polls last 8 seconds and gameplay never pauses. Active modifiers are shown under the timer.", C_PURPLE_LIGHT],
		["03", "BOSS OVERTIME · 8:00 – 10:00", "Regular waves stop, temporary chat hazards are swept away and chat is muted. The Room Boss spawns with a 2:00 closing time. Dodge telegraphed attacks, survive phase two at half health (60% in NG+), and mop the boss before time runs out to unlock the next room and a permanent perk.", C_ORANGE],
		["04", "MOVE, AIM & ATTACK", "WASD / arrows / left stick moves; aim with the mouse. Left-click = 3-hit Mop Combo. Right-click = 2-hit Bucket Combo (bash, then shockwave + shield). Q = Mop Spin, E = Bucket Slam, SPACE = Soap Dash. ESC pauses.", C_CYAN],
		["05", "MODE 08 · 0xTREAM INFINITE & SHORT SHIFT", "Mode 8 has no closing time: chat votes every 45 seconds, chaos modifiers stack (up to 12 chaos stacks), and the arena shuffles theme every 60 seconds. Short Shift is a 3:00 preview of any room with no unlocks. Defeat The Demon CEO to unlock NG+, with fresh room progress, scaling, starting chaos chips, and perk overclocks (ranks 1-5, shown on the room board and clear screen). Bosses use the whole arena: cross-arena charges, edge summons, laser grids and quadrant rain — read the telegraphed lanes.", C_GOLD_LIGHT],
	]
	var y := 138
	for i in sections.size():
		var num_bg := _panel(hp, Vector2(48, y + 4), Vector2(54, 54), Color(0.15, 0.115, 0.27, 0.98), sections[i][3], 14, 2, false)
		_lbl(num_bg, sections[i][0], Vector2(0, -2), Vector2(54, 54), true, 24, sections[i][3], HORIZONTAL_ALIGNMENT_CENTER)
		_lbl(hp, sections[i][1], Vector2(122, y), Vector2(1010, 34), true, 26, sections[i][3])
		_lbl(hp, sections[i][2], Vector2(122, y + 38), Vector2(1020, 84), false, 19, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT, 0, VERTICAL_ALIGNMENT_TOP, true)
		y += 132
	var hclose := _button(hp, "GOT IT", Vector2(420, 806), Vector2(360, 62), Color("#8b5cf6"), true, 28)
	hclose.pressed.connect(_close_modal)
	modals["help"] = help

	# --- SETTINGS ---
	var settings := Control.new()
	settings.position = Vector2.ZERO
	settings.size = Vector2(1920, 1080)
	settings.mouse_filter = Control.MOUSE_FILTER_STOP
	settings.visible = false
	modal_root.add_child(settings)
	var sdim := ColorRect.new()
	sdim.position = Vector2.ZERO
	sdim.size = Vector2(1920, 1080)
	sdim.color = Color(0.02, 0.015, 0.045, 0.84)
	sdim.mouse_filter = Control.MOUSE_FILTER_STOP
	settings.add_child(sdim)
	var sp := _panel(settings, Vector2(460, 110), Vector2(1000, 860), Color(0.07, 0.053, 0.125, 0.99), Color("#6d54a8"), 26, 3, true)
	_lbl(sp, "SETTINGS", Vector2(0, 24), Vector2(1000, 62), true, 54, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, 8)
	_lbl(sp, "AUDIO", Vector2(70, 104), Vector2(300, 30), true, 23, C_PURPLE_LIGHT)
	var st: Dictionary = GameManager.save_data.get("settings", {})
	var vols := [["master_volume", "Master Volume"], ["music_volume", "Music Volume"], ["sfx_volume", "Sound Effects"]]
	var vy := 148
	for v in vols:
		_lbl(sp, v[1], Vector2(72, vy), Vector2(220, 40), false, 21, C_TEXT)
		var slider := HSlider.new()
		slider.position = Vector2(290, vy + 4)
		slider.size = Vector2(512, 32)
		slider.min_value = 0.0
		slider.max_value = 1.0
		slider.step = 0.01
		slider.value = float(st.get(v[0], 0.85))
		slider.focus_mode = Control.FOCUS_NONE
		slider.add_theme_stylebox_override("slider", _style(Color("#1b1530"), Color("#4c3a78"), 2, 10))
		slider.add_theme_stylebox_override("grabber_area", _style(Color("#8b5cf6"), Color("#8b5cf6"), 0, 10))
		slider.add_theme_stylebox_override("grabber_area_highlight", _style(Color("#a78bfa"), Color("#a78bfa"), 0, 10))
		sp.add_child(slider)
		var val_lbl := _lbl(sp, "%d%%" % int(round(float(st.get(v[0], 0.85)) * 100.0)), Vector2(816, vy), Vector2(110, 40), true, 24, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)
		slider.value_changed.connect(_on_volume_changed.bind(str(v[0]), val_lbl))
		volume_sliders[v[0]] = slider
		volume_labels[v[0]] = val_lbl
		vy += 62
	var sep2 := ColorRect.new()
	sep2.position = Vector2(70, 356)
	sep2.size = Vector2(860, 2)
	sep2.color = Color(0.35, 0.27, 0.52, 0.6)
	sep2.mouse_filter = Control.MOUSE_FILTER_IGNORE
	sp.add_child(sep2)
	_lbl(sp, "GAME FEEL", Vector2(72, 376), Vector2(300, 30), true, 23, C_PURPLE_LIGHT)
	_build_setting_toggle(sp, "fullscreen", "FULLSCREEN", Vector2(72, 420))
	_build_setting_toggle(sp, "screen_shake", "SCREEN SHAKE", Vector2(512, 420))
	_build_setting_toggle(sp, "damage_numbers", "DAMAGE NUMBERS", Vector2(72, 488))
	var reset_hint := _lbl(sp, "Progress is saved locally to your profile.", Vector2(512, 496), Vector2(420, 48), false, 16, C_MUTED, HORIZONTAL_ALIGNMENT_LEFT, 0, VERTICAL_ALIGNMENT_CENTER, true)
	reset_btn = _button(sp, "ERASE ALL PROGRESS", Vector2(72, 576), Vector2(400, 54), Color("#ef4444"), false, 21, 14)
	reset_btn.pressed.connect(_on_reset_pressed)
	var sclose := _button(sp, "DONE", Vector2(320, 716), Vector2(360, 66), Color("#8b5cf6"), true, 28)
	sclose.pressed.connect(_close_modal)
	modals["settings"] = settings

	# --- CREDITS ---
	var credits := Control.new()
	credits.position = Vector2.ZERO
	credits.size = Vector2(1920, 1080)
	credits.mouse_filter = Control.MOUSE_FILTER_STOP
	credits.visible = false
	modal_root.add_child(credits)
	var cdim := ColorRect.new()
	cdim.position = Vector2.ZERO
	cdim.size = Vector2(1920, 1080)
	cdim.color = Color(0.02, 0.015, 0.045, 0.84)
	cdim.mouse_filter = Control.MOUSE_FILTER_STOP
	credits.add_child(cdim)
	var cp := _panel(credits, Vector2(430, 120), Vector2(1060, 840), Color(0.07, 0.053, 0.125, 0.99), Color("#6d54a8"), 26, 3, true)
	_lbl(cp, "CREDITS & AI DISCLOSURE", Vector2(0, 24), Vector2(1060, 62), true, 50, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, 8)
	_lbl(cp, "A 0xTREAM PRODUCTION  ·  ASMONGOLD'S AI GAME JAM 2027", Vector2(0, 90), Vector2(1060, 30), true, 20, C_PURPLE, HORIZONTAL_ALIGNMENT_CENTER)
	var cblocks := [
		["Farouk \"0xChikovski\" Shehab", "Gameplay, architecture, engineering, pipelines & build.", C_TEXT],
		["Walid \"Diesel\" Shehab", "Art direction, visual content, level theming & trailer.", C_TEXT],
		["THE TOOLS", "Godot 4.8 (GL Compatibility renderer)  ·  GDScript  ·  Python + Pillow + NumPy procedural art & audio generation  ·  Gemini / generative image pipeline support via tools/process_sprites.py.", C_MUTED],
		["AI DISCLOSURE", "Every sprite, portrait, boss, texture and UI icon in this build is generated by 0xtream's original procedural Python art pipeline. Generative AI tools (including coding assistants) were used across code, design, writing and content production. All content was created during the jam window.", C_MUTED],
		["THIRD-PARTY ASSETS", "Fonts: Lilita One (SIL Open Font License) and Nunito (SIL Open Font License). See assets/fonts/OFL-*.txt. No external sprites, music or sound effects are included; all audio is procedurally synthesized.", C_MUTED],
		["SPECIAL THANKS", "To every janitor working the night shift, and to everyone in chat who voted for Floor is Lava. We forgive you. Mostly.", C_MUTED],
	]
	var cy := 142
	for b in cblocks:
		_lbl(cp, b[0], Vector2(64, cy), Vector2(932, 32), true, 26, b[2] if b[2] != C_MUTED else C_GOLD_LIGHT)
		_lbl(cp, b[1], Vector2(64, cy + 34), Vector2(932, 62), false, 18, b[2], HORIZONTAL_ALIGNMENT_LEFT, 0, VERTICAL_ALIGNMENT_TOP, true)
		cy += 102
	var cclose := _button(cp, "BACK", Vector2(350, 752), Vector2(360, 62), Color("#8b5cf6"), true, 28)
	cclose.pressed.connect(_close_modal)
	modals["credits"] = credits


func _build_setting_toggle(parent: Node, key: String, label: String, pos: Vector2) -> void:
	var b := Button.new()
	b.position = pos
	b.size = Vector2(414, 56)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", f_head)
	b.add_theme_font_size_override("font_size", 22)
	b.pressed.connect(_on_toggle_pressed.bind(key, b))
	parent.add_child(b)
	settings_toggles[key] = b
	_style_toggle(b, key)


func _style_toggle(b: Button, key: String) -> void:
	var on: bool = bool(GameManager.save_data.get("settings", {}).get(key, false))
	var label_map := {"fullscreen": "FULLSCREEN", "screen_shake": "SCREEN SHAKE", "damage_numbers": "DAMAGE NUMBERS"}
	var accent := C_GREEN if on else Color("#6f6488")
	b.text = "%s    %s" % [label_map.get(key, key), "ON" if on else "OFF"]
	b.add_theme_stylebox_override("normal", _style(Color(0.10, 0.08, 0.18, 0.96) if on else Color(0.08, 0.065, 0.14, 0.92), accent, 2, 14, false))
	b.add_theme_stylebox_override("hover", _style(Color(0.14, 0.11, 0.24, 0.98), accent.lightened(0.25), 3, 14, false))
	b.add_theme_stylebox_override("pressed", _style(Color(0.07, 0.055, 0.12, 0.98), accent, 2, 14, false))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.add_theme_color_override("font_color", C_TEXT if on else C_MUTED)
	b.add_theme_color_override("font_hover_color", Color.WHITE)


func _open_modal(which: String) -> void:
	_click()
	for k in modals.keys():
		modals[k].visible = (k == which)
	current_modal = which
	modal_root.visible = true
	if which == "settings":
		reset_confirm = false
		reset_btn.text = "ERASE ALL PROGRESS"
		for key in settings_toggles.keys():
			_style_toggle(settings_toggles[key], key)


func _close_modal() -> void:
	_click()
	modal_root.visible = false
	current_modal = ""
	GameManager.save_profile()


func _on_volume_changed(value: float, key: String, val_lbl: Label) -> void:
	GameManager.save_data["settings"][key] = clampf(value, 0.0, 1.0)
	val_lbl.text = "%d%%" % int(round(value * 100.0))
	GameManager.apply_settings()


func _on_toggle_pressed(key: String, b: Button) -> void:
	_click()
	var st: Dictionary = GameManager.save_data["settings"]
	st[key] = not bool(st.get(key, false))
	GameManager.apply_settings()
	GameManager.save_profile()
	_style_toggle(b, key)


func _on_reset_pressed() -> void:
	_click()
	if not reset_confirm:
		reset_confirm = true
		reset_btn.text = "CLICK AGAIN TO ERASE EVERYTHING"
		return
	reset_confirm = false
	var keep_settings: Dictionary = GameManager.save_data.get("settings", {}).duplicate(true)
	GameManager.save_data = GameManager.DEFAULT_SAVE.duplicate(true)
	GameManager.save_data["settings"] = keep_settings
	GameManager.save_profile()
	reset_btn.text = "PROGRESS ERASED"
	selected_index = 0
	_refresh_board()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_ESCAPE or event.physical_keycode == KEY_ESCAPE:
			if modal_root.visible:
				_close_modal()
				get_viewport().set_input_as_handled()
	if modal_root.visible and current_modal == "settings":
		# persist slider drags when the modal closes; handled by _close_modal
		pass


func _process(delta: float) -> void:
	_time += delta
	if glow_a:
		glow_a.modulate.a = 0.72 + 0.22 * sin(_time * 0.7)
	if glow_b:
		glow_b.modulate.a = 0.6 + 0.25 * sin(_time * 0.9 + 1.4)
