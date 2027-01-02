extends CanvasLayer
## Live Chat HUD + all arena overlays (upgrade picker, pause, results, ending host).

const C_BG := Color(0.071, 0.055, 0.118, 0.94)
const C_BG_SOFT := Color(0.11, 0.086, 0.18, 0.92)
const C_BG_CARD := Color(0.14, 0.105, 0.235, 0.94)
const C_BORDER := Color("#4a3a73")
const C_GOLD := Color("#f5b53b")
const C_GOLD_LIGHT := Color("#ffe08a")
const C_PURPLE := Color("#a78bfa")
const C_PURPLE_LIGHT := Color("#c4b5fd")
const C_TEXT := Color("#f4efe4")
const C_MUTED := Color("#b9afd0")
const C_RED := Color("#ff6b6b")
const C_GREEN := Color("#86efac")
const C_CYAN := Color("#7dd3fc")
const C_ORANGE := Color("#fb923c")

const UI_TEX := {
	"heart": "res://assets/ui/icon_heart.png",
	"xp": "res://assets/ui/icon_xp.png",
	"coin": "res://assets/ui/icon_coin.png",
	"dirt": "res://assets/ui/icon_dirt.png",
	"viewers": "res://assets/ui/icon_viewers.png",
	"chat": "res://assets/ui/icon_chat.png",
	"clock": "res://assets/ui/icon_clock.png",
	"skull": "res://assets/ui/icon_skull.png",
	"mop": "res://assets/ui/icon_mop.png",
	"spin": "res://assets/ui/icon_spin.png",
	"bucket": "res://assets/ui/icon_bucket.png",
	"soap": "res://assets/ui/icon_soap.png",
	"portrait": "res://assets/ui/portrait_janitor.png",
	"star": "res://assets/ui/icon_star.png",
}

var arena
var player
var chat
var mods
var config
var font_heading: Font
var font_body: Font

var root: Control
var overlay_root: Control

# top bars
var hp_bar: GradientBar
var hp_label: Label
var shield_bar: GradientBar
var xp_bar: GradientBar
var level_label: Label
var xp_label: Label
var timer_label: Label
var phase_label: Label
var room_label: Label
var dirt_title: Label
var dirt_pct: Label
var dirt_bar: GradientBar
var gold_label: Label
var viewers_label: Label
var chips_box: HBoxContainer
var chips_sig: String = ""
var _chips_refresh: float = 0.0

# abilities
var primary_slot: AbilitySlot
var secondary_slot: AbilitySlot
var primary_label: Label
var secondary_label: Label
var spin_slot: AbilitySlot
var slam_slot: AbilitySlot
var dash_slot: AbilitySlot
var combo_label: Label
var weave_label: Label

# boss bar
var boss_root: Control
var boss_name_label: Label
var boss_phase_label: Label
var boss_bar: GradientBar

# chat panel
var chat_header_status: Label
var chat_feed: RichTextLabel
var poll_rows_box: Control
var idle_box: Control
var idle_title: Label
var idle_countdown: Label
var idle_sub: Label
var poll_header: Label
var poll_rows: Array = []
var _chat_lines: Array[String] = []
var _poll_mode_cache: String = ""

# banner / toast / fx
var banner_root: Panel
var banner_title: Label
var banner_sub: Label
var _banner_time: float = 0.0
var _banner_total: float = 1.0
var toast_root: Panel
var toast_label: Label
var _toast_time: float = 0.0
var hurt_flash: ColorRect
var _hurt_alpha: float = 0.0
var _last_hp: float = -1.0
var confetti: Array = []
var confetti_layer: Control

# off-screen edge markers (boss / remaining dirt)
const EDGE_MARKER_RECT := Rect2(32, 196, 1446, 724)
class EdgeMarkerLayer extends Control:
	var hud = null
	func _draw() -> void:
		if hud != null:
			hud._draw_edge_markers(self)
var _edge_layer: EdgeMarkerLayer = null
var _edge_icon_tex: Dictionary = {}

# overlays
var upgrade_overlay: Control
var upgrade_title: Label
var upgrade_cards: Array = []
var _current_cards: Array = []
var pause_overlay: Control
var result_overlay: Control
var result_title: Label
var result_subtitle: Label
var result_ribbon: ColorRect
var result_stat_values: Array = []
var result_info_label: Label
var perk_panel: Panel
var perk_icon: TextureRect
var perk_header: Label
var perk_title: Label
var perk_desc: Label
var result_primary_btn: Button
var result_secondary_btn: Button
var _result_primary_action: String = "menu"
var _result_secondary_action: String = "menu"
var _result_next_room: String = ""
var _result_mode: String = ""
var victory_instance: Control = null
var _upgrade_open: bool = false
var _pause_open: bool = false
var _result_shown: bool = false
var _dbg_pause_done: bool = false


func setup(arena_node) -> void:
	arena = arena_node
	player = arena.player
	chat = arena.chat_director
	mods = arena.modifier_manager
	config = arena.config
	font_heading = load("res://assets/fonts/LilitaOne-Regular.ttf")
	font_body = load("res://assets/fonts/Nunito-Variable.ttf")
	process_mode = Node.PROCESS_MODE_ALWAYS
	layer = 10


func _ready() -> void:
	_build_ui()
	if chat != null:
		chat.chat_message.connect(_on_chat_message)
	if GameManager.cli.has("hide-hud") and root != null:
		root.visible = false
	set_process(true)
	set_process_unhandled_input(true)


# ===========================================================================
# BUILD HELPERS
# ===========================================================================

func _style(bg: Color, border: Color = Color.TRANSPARENT, bw: int = 0, radius: int = 16, shadow: bool = false) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(radius)
	if shadow:
		sb.shadow_color = Color(0, 0, 0, 0.35)
		sb.shadow_size = 8
		sb.shadow_offset = Vector2(0, 4)
	return sb


func _panel(parent: Node, pos: Vector2, size: Vector2, bg: Color = C_BG, border: Color = C_BORDER, radius: int = 18, bw: int = 2, shadow: bool = true) -> Panel:
	var p := Panel.new()
	p.position = pos
	p.size = size
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_theme_stylebox_override("panel", _style(bg, border, bw, radius, shadow))
	parent.add_child(p)
	return p


func _lbl(parent: Node, text: String, pos: Vector2, size: Vector2, font_kind: String, fsize: int, color: Color, align: int = HORIZONTAL_ALIGNMENT_LEFT, valign: int = VERTICAL_ALIGNMENT_CENTER, outline: int = 0, outline_color: Color = Color(0.05, 0.03, 0.09, 1.0), wrap: bool = false) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = align
	l.vertical_alignment = valign
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_font_override("font", font_heading if font_kind == "heading" else font_body)
	l.add_theme_font_size_override("font_size", fsize)
	l.add_theme_color_override("font_color", color)
	if outline > 0:
		l.add_theme_constant_override("outline_size", outline)
		l.add_theme_color_override("font_outline_color", outline_color)
	parent.add_child(l)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.position = pos
	l.size = size
	if wrap:
		l.set_deferred("size", size)
	return l


func _tex(parent: Node, tex_ref: String, pos: Vector2, size: Vector2, color: Color = Color.WHITE) -> TextureRect:
	var tr := TextureRect.new()
	tr.position = pos
	tr.size = size
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr.modulate = color
	if tex_ref.begins_with("res://"):
		tr.texture = load(tex_ref)
	elif UI_TEX.has(tex_ref):
		tr.texture = load(UI_TEX[tex_ref])
	parent.add_child(tr)
	return tr


func _make_button(parent: Node, text: String, pos: Vector2, size: Vector2, accent: Color, primary: bool = true, fsize: int = 28) -> Button:
	var b := Button.new()
	b.text = text
	b.position = pos
	b.size = size
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", font_heading)
	b.add_theme_font_size_override("font_size", fsize)
	var base_bg := accent.darkened(0.35) if primary else Color("#201835")
	var normal := _style(base_bg, accent, 2, 16, true)
	normal.content_margin_left = 20
	normal.content_margin_right = 20
	var hover := _style(base_bg.lightened(0.12), accent.lightened(0.35), 3, 16, true)
	var pressed := _style(base_bg.darkened(0.18), accent, 2, 16, false)
	pressed.content_margin_top = 4
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", pressed)
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.add_theme_color_override("font_color", Color.WHITE if primary else C_TEXT)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", C_GOLD_LIGHT)
	parent.add_child(b)
	return b


func _txt_shadow(l: Label) -> void:
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.45))
	l.add_theme_constant_override("shadow_offset_x", 0)
	l.add_theme_constant_override("shadow_offset_y", 3)


# ===========================================================================
# BUILD UI
# ===========================================================================

func _build_ui() -> void:
	root = Control.new()
	root.position = Vector2.ZERO
	root.size = Vector2(1920, 1080)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	confetti_layer = Control.new()
	confetti_layer.position = Vector2.ZERO
	confetti_layer.size = Vector2(1920, 1080)
	confetti_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(confetti_layer)

	hurt_flash = ColorRect.new()
	hurt_flash.position = Vector2.ZERO
	hurt_flash.size = Vector2(1920, 1080)
	hurt_flash.color = Color(0.95, 0.12, 0.18, 0.0)
	hurt_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(hurt_flash)

	_build_top_left()
	_build_top_center()
	_build_top_right()
	_build_chat_panel()
	_build_abilities()
	_build_boss_bar()
	_build_hint()
	_build_banner_and_toast()
	_build_edge_markers()

	overlay_root = Control.new()
	overlay_root.position = Vector2.ZERO
	overlay_root.size = Vector2(1920, 1080)
	overlay_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(overlay_root)

	_build_upgrade_overlay()
	_build_pause_overlay()
	_build_result_overlay()

	# initial chat system message
	_chat_lines.append("[color=#f5b53b]LIVE CHAT[/color] [color=#b9afd0]connected — 0xTREAM presents Chat vs. Streamer[/color]")
	_refresh_chat_feed()


func _build_top_left() -> void:
	# portrait
	var port := _tex(root, "portrait", Vector2(20, 16), Vector2(136, 136))
	# info panel
	_panel(root, Vector2(146, 22), Vector2(456, 124), C_BG, C_BORDER, 20, 2)
	_tex(root, "heart", Vector2(164, 32), Vector2(34, 34))
	hp_bar = GradientBar.new()
	hp_bar.position = Vector2(206, 34)
	hp_bar.size = Vector2(374, 30)
	hp_bar.radius = 10
	hp_bar.set_colors(Color("#ef4444"), Color("#fb923c"))
	root.add_child(hp_bar)
	hp_label = _lbl(root, "100 / 100", Vector2(206, 34), Vector2(374, 30), "heading", 20, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.08, 0.03, 0.08, 0.9))
	_txt_shadow(hp_label)
	shield_bar = GradientBar.new()
	shield_bar.position = Vector2(206, 68)
	shield_bar.size = Vector2(374, 8)
	shield_bar.radius = 4
	shield_bar.border_width = 1
	shield_bar.gloss = false
	shield_bar.set_colors(Color("#38bdf8"), Color("#a5f3fc"))
	shield_bar.visible = false
	root.add_child(shield_bar)
	_tex(root, "xp", Vector2(166, 80), Vector2(28, 28))
	xp_bar = GradientBar.new()
	xp_bar.position = Vector2(206, 86)
	xp_bar.size = Vector2(374, 14)
	xp_bar.radius = 6
	xp_bar.border_width = 2
	xp_bar.set_colors(Color("#7c3aed"), Color("#c084fc"))
	root.add_child(xp_bar)
	level_label = _lbl(root, "LV 1", Vector2(208, 102), Vector2(120, 32), "heading", 22, C_PURPLE_LIGHT)
	xp_label = _lbl(root, "0 / 16 XP", Vector2(380, 102), Vector2(198, 32), "body", 16, C_MUTED, HORIZONTAL_ALIGNMENT_RIGHT)


func _build_top_center() -> void:
	_panel(root, Vector2(686, 14), Vector2(548, 114), C_BG, Color("#6b5630"), 22, 2)
	_tex(root, "clock", Vector2(706, 30), Vector2(56, 56))
	timer_label = _lbl(root, "10:00", Vector2(772, 18), Vector2(240, 60), "heading", 52, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT)
	_txt_shadow(timer_label)
	room_label = _lbl(root, "ROOM 1/7", Vector2(996, 26), Vector2(212, 38), "heading", 23, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)
	phase_label = _lbl(root, "SHIFT · SURVIVE & CLEAN", Vector2(774, 73), Vector2(436, 36), "heading", 22, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_LEFT)
	# chips row below the banner plaque
	chips_box = HBoxContainer.new()
	chips_box.position = Vector2(600, 136)
	chips_box.size = Vector2(720, 40)
	chips_box.alignment = BoxContainer.ALIGNMENT_CENTER
	chips_box.add_theme_constant_override("separation", 8)
	chips_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(chips_box)


func _build_top_right() -> void:
	_panel(root, Vector2(1466, 16), Vector2(438, 122), C_BG, C_BORDER, 20, 2)
	_tex(root, "dirt", Vector2(1482, 26), Vector2(40, 40))
	dirt_title = _lbl(root, "DIRT CLEANED", Vector2(1530, 22), Vector2(240, 32), "heading", 22, C_MUTED)
	dirt_pct = _lbl(root, "0%", Vector2(1740, 18), Vector2(148, 38), "heading", 30, C_TEXT, HORIZONTAL_ALIGNMENT_RIGHT)
	dirt_bar = GradientBar.new()
	dirt_bar.position = Vector2(1530, 58)
	dirt_bar.size = Vector2(356, 16)
	dirt_bar.radius = 7
	dirt_bar.set_colors(Color("#65a30d"), Color("#fbbf24"))
	root.add_child(dirt_bar)
	_tex(root, "coin", Vector2(1485, 82), Vector2(34, 34))
	gold_label = _lbl(root, "0", Vector2(1526, 78), Vector2(150, 40), "heading", 27, C_GOLD_LIGHT)
	_tex(root, "viewers", Vector2(1682, 82), Vector2(36, 36))
	viewers_label = _lbl(root, "0", Vector2(1724, 78), Vector2(162, 40), "heading", 25, C_TEXT)


func _build_chat_panel() -> void:
	_panel(root, Vector2(1520, 150), Vector2(384, 764), Color(0.055, 0.043, 0.095, 0.95), Color("#58418a"), 20, 2)
	_tex(root, "chat", Vector2(1538, 164), Vector2(36, 36))
	_lbl(root, "LIVE CHAT VOTE", Vector2(1580, 158), Vector2(230, 42), "heading", 27, C_TEXT)
	# live pill
	var live_bg := _panel(root, Vector2(1826, 172), Vector2(58, 26), Color(0.86, 0.2, 0.24, 0.92), Color(0, 0, 0, 0), 10, 0, false)
	_lbl(live_bg, "LIVE", Vector2(0, 0), Vector2(58, 26), "heading", 15, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER)
	chat_header_status = _lbl(root, "waiting for chat...", Vector2(1540, 202), Vector2(346, 26), "body", 16, C_MUTED)

	# Poll rows
	poll_rows_box = Control.new()
	poll_rows_box.position = Vector2(1536, 236)
	poll_rows_box.size = Vector2(352, 232)
	poll_rows_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(poll_rows_box)
	for i in 3:
		var row := Panel.new()
		row.position = Vector2(0, i * 78)
		row.size = Vector2(352, 72)
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_theme_stylebox_override("panel", _style(C_BG_CARD, Color("#57437f"), 2, 14, false))
		poll_rows_box.add_child(row)
		var idx_panel := Panel.new()
		idx_panel.position = Vector2(10, 10)
		idx_panel.size = Vector2(30, 30)
		idx_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
		idx_panel.add_theme_stylebox_override("panel", _style(Color("#2a1e46"), Color("#7c5fc0"), 2, 9, false))
		row.add_child(idx_panel)
		var idx_lbl := _lbl(idx_panel, str(i + 1), Vector2(0, -1), Vector2(30, 30), "heading", 19, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
		var title := _lbl(row, "OPTION", Vector2(48, 5), Vector2(224, 30), "heading", 20, C_TEXT)
		title.clip_text = true
		var pct := _lbl(row, "33%", Vector2(266, 3), Vector2(76, 34), "heading", 24, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)
		var desc := _lbl(row, "", Vector2(12, 32), Vector2(332, 20), "body", 13, Color(0.8, 0.76, 0.9))
		desc.clip_text = true
		var bar := GradientBar.new()
		bar.position = Vector2(12, 55)
		bar.size = Vector2(332, 10)
		bar.radius = 5
		bar.border_width = 1
		bar.gloss = false
		row.add_child(bar)
		poll_rows.append({"root": row, "index_panel": idx_panel, "index": idx_lbl, "title": title, "pct": pct, "desc": desc, "bar": bar})

	# idle box
	idle_box = Control.new()
	idle_box.position = Vector2(1536, 236)
	idle_box.size = Vector2(352, 228)
	idle_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(idle_box)
	var idle_panel := _panel(idle_box, Vector2(0, 0), Vector2(352, 224), C_BG_CARD, Color("#4d3c76"), 16, 2, false)
	idle_title = _lbl(idle_box, "NEXT CHAT VOTE", Vector2(0, 18), Vector2(352, 30), "heading", 21, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	idle_countdown = _lbl(idle_box, "0:42", Vector2(0, 50), Vector2(352, 84), "heading", 68, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
	_txt_shadow(idle_countdown)
	idle_sub = _lbl(idle_box, "Chat is brewing something unwise...", Vector2(24, 140), Vector2(304, 28), "body", 16, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	idle_sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	idle_box.visible = false

	# divider
	var sep := ColorRect.new()
	sep.position = Vector2(1540, 474)
	sep.size = Vector2(344, 2)
	sep.color = Color(0.35, 0.27, 0.52, 0.6)
	sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(sep)
	# chat feed
	chat_feed = RichTextLabel.new()
	chat_feed.position = Vector2(1540, 484)
	chat_feed.size = Vector2(346, 414)
	chat_feed.bbcode_enabled = true
	chat_feed.scroll_active = false
	chat_feed.scroll_following = true
	chat_feed.mouse_filter = Control.MOUSE_FILTER_IGNORE
	chat_feed.add_theme_font_override("normal_font", font_body)
	chat_feed.add_theme_font_size_override("normal_font_size", 16)
	chat_feed.add_theme_color_override("default_color", C_TEXT)
	chat_feed.add_theme_constant_override("line_separation", 3)
	root.add_child(chat_feed)


func _build_abilities() -> void:
	var slot_pos: Array[float] = [20.0, 120.0, 220.0, 320.0, 420.0]
	primary_slot = AbilitySlot.new()
	primary_slot.position = Vector2(slot_pos[0], 948)
	primary_slot.size = Vector2(88, 88)
	primary_slot.icon_tex = load(UI_TEX["mop"])
	primary_slot.key_text = "LMB"
	primary_slot.accent = Color("#e9d5ff")
	primary_slot.heading_font = font_heading
	primary_slot.body_font = font_body
	root.add_child(primary_slot)
	primary_label = _lbl(root, "Mop Combo", Vector2(slot_pos[0] - 6, 1040), Vector2(100, 28), "heading", 15, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.05, 0.03, 0.09, 1))

	secondary_slot = AbilitySlot.new()
	secondary_slot.position = Vector2(slot_pos[1], 948)
	secondary_slot.size = Vector2(88, 88)
	secondary_slot.icon_tex = load(UI_TEX["bucket"])
	secondary_slot.key_text = "RMB"
	secondary_slot.accent = Color("#f5b53b")
	secondary_slot.heading_font = font_heading
	secondary_slot.body_font = font_body
	root.add_child(secondary_slot)
	secondary_label = _lbl(root, "Bucket Combo", Vector2(slot_pos[1] - 6, 1040), Vector2(100, 28), "heading", 15, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.05, 0.03, 0.09, 1))

	spin_slot = AbilitySlot.new()
	spin_slot.position = Vector2(slot_pos[2], 948)
	spin_slot.size = Vector2(88, 88)
	spin_slot.icon_tex = load(UI_TEX["spin"])
	spin_slot.key_text = "Q"
	spin_slot.accent = Color("#a78bfa")
	spin_slot.heading_font = font_heading
	spin_slot.body_font = font_body
	root.add_child(spin_slot)
	_lbl(root, "Mop Spin", Vector2(slot_pos[2] - 6, 1040), Vector2(100, 28), "heading", 15, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.05, 0.03, 0.09, 1))

	slam_slot = AbilitySlot.new()
	slam_slot.position = Vector2(slot_pos[3], 948)
	slam_slot.size = Vector2(88, 88)
	slam_slot.icon_tex = load(UI_TEX["bucket"])
	slam_slot.key_text = "E"
	slam_slot.accent = Color("#f5b53b")
	slam_slot.heading_font = font_heading
	slam_slot.body_font = font_body
	root.add_child(slam_slot)
	_lbl(root, "Bucket Slam", Vector2(slot_pos[3] - 6, 1040), Vector2(100, 28), "heading", 15, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.05, 0.03, 0.09, 1))

	dash_slot = AbilitySlot.new()
	dash_slot.position = Vector2(slot_pos[4], 948)
	dash_slot.size = Vector2(88, 88)
	dash_slot.icon_tex = load(UI_TEX["soap"])
	dash_slot.key_text = "SPACE"
	dash_slot.accent = Color("#67e8f9")
	dash_slot.heading_font = font_heading
	dash_slot.body_font = font_body
	root.add_child(dash_slot)
	_lbl(root, "Soap Dash", Vector2(slot_pos[4] - 6, 1040), Vector2(100, 28), "heading", 15, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.05, 0.03, 0.09, 1))

	combo_label = _lbl(root, "", Vector2(536, 950), Vector2(160, 44), "heading", 28, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_LEFT, VERTICAL_ALIGNMENT_CENTER, 8, Color(0.05, 0.03, 0.09, 1))
	combo_label.visible = false
	weave_label = _lbl(root, "", Vector2(536, 990), Vector2(170, 30), "heading", 20, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.05, 0.03, 0.09, 1))
	weave_label.visible = false


func _build_boss_bar() -> void:
	boss_root = Control.new()
	boss_root.position = Vector2(500, 944)
	boss_root.size = Vector2(860, 92)
	boss_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	boss_root.visible = false
	root.add_child(boss_root)
	boss_name_label = _lbl(boss_root, "BOSS", Vector2(0, 0), Vector2(720, 34), "heading", 28, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 8, Color(0.06, 0.03, 0.08, 1))
	boss_phase_label = _lbl(boss_root, "PHASE 1", Vector2(660, 2), Vector2(200, 32), "heading", 22, C_ORANGE, HORIZONTAL_ALIGNMENT_RIGHT, VERTICAL_ALIGNMENT_CENTER, 7, Color(0.06, 0.03, 0.08, 1))
	boss_bar = GradientBar.new()
	boss_bar.position = Vector2(70, 42)
	boss_bar.size = Vector2(720, 28)
	boss_bar.radius = 10
	boss_bar.border_width = 3
	boss_bar.border_color = Color("#2a1b24")
	boss_bar.set_colors(Color("#ef4444"), Color("#fb923c"))
	boss_root.add_child(boss_bar)


func _build_hint() -> void:
	_lbl(root, "WASD Move    ·    LMB Mop Combo    ·    RMB Bucket Combo    ·    Q Spin    E Slam    SPACE Dash    ESC Pause", Vector2(548, 1038), Vector2(952, 28), "body", 15, Color(0.92, 0.88, 0.98, 0.92), HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 6, Color(0.04, 0.03, 0.08, 0.95))


func _build_banner_and_toast() -> void:
	# Toast under the chips
	toast_root = Panel.new()
	toast_root.position = Vector2(700, 184)
	toast_root.size = Vector2(520, 44)
	toast_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	toast_root.add_theme_stylebox_override("panel", _style(Color(0.07, 0.05, 0.13, 0.94), C_PURPLE, 2, 14, true))
	toast_root.visible = false
	root.add_child(toast_root)
	toast_label = _lbl(toast_root, "", Vector2(12, 0), Vector2(496, 44), "heading", 23, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER)

	# Big center banner
	banner_root = Panel.new()
	banner_root.position = Vector2(440, 296)
	banner_root.size = Vector2(1040, 156)
	banner_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner_root.add_theme_stylebox_override("panel", _style(Color(0.055, 0.04, 0.095, 0.9), C_PURPLE, 3, 22, true))
	banner_root.visible = false
	root.add_child(banner_root)
	banner_title = _lbl(banner_root, "ROOM 1/7", Vector2(20, 16), Vector2(1000, 74), "heading", 56, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 12, Color(0.06, 0.03, 0.09, 1))
	banner_sub = _lbl(banner_root, "", Vector2(30, 94), Vector2(980, 40), "body", 23, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER)


# ===========================================================================
# OVERLAYS BUILD
# ===========================================================================

func _build_upgrade_overlay() -> void:
	upgrade_overlay = Control.new()
	upgrade_overlay.position = Vector2.ZERO
	upgrade_overlay.size = Vector2(1920, 1080)
	upgrade_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	upgrade_overlay.visible = false
	overlay_root.add_child(upgrade_overlay)
	var dim := ColorRect.new()
	dim.position = Vector2.ZERO
	dim.size = Vector2(1920, 1080)
	dim.color = Color(0.025, 0.018, 0.055, 0.82)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	upgrade_overlay.add_child(dim)
	var panel := _panel(upgrade_overlay, Vector2(252, 160), Vector2(1416, 760), Color(0.075, 0.058, 0.13, 0.98), Color("#6d54a8"), 26, 3, true)
	upgrade_title = _lbl(panel, "LEVEL UP!", Vector2(0, 24), Vector2(1416, 76), "heading", 64, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 10, Color(0.07, 0.04, 0.1, 1))
	_txt_shadow(upgrade_title)
	_lbl(panel, "CHOOSE ONE JANITOR UPGRADE  ·  press 1, 2 or 3", Vector2(0, 100), Vector2(1416, 32), "heading", 22, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
	# cards: 3 * 410 + 2 * 30 = 1290; panel width 1416 => x=63
	for i in 3:
		var b := Button.new()
		b.position = Vector2(63 + i * 438, 152)
		b.size = Vector2(414, 566)
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_stylebox_override("normal", _style(Color("#1b1530"), Color("#5d478f"), 2, 22, true))
		b.add_theme_stylebox_override("hover", _style(Color("#241b40"), Color("#d8c8ff"), 3, 22, true))
		b.add_theme_stylebox_override("pressed", _style(Color("#151022"), Color("#f5b53b"), 3, 22, false))
		b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
		b.pressed.connect(_on_upgrade_card_pressed.bind(i))
		panel.add_child(b)
		var key_bg := Panel.new()
		key_bg.position = Vector2(14, 14)
		key_bg.size = Vector2(46, 40)
		key_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		key_bg.add_theme_stylebox_override("panel", _style(C_GOLD_LIGHT, Color("#1b1428"), 2, 10, false))
		b.add_child(key_bg)
		_lbl(key_bg, str(i + 1), Vector2(0, -1), Vector2(46, 40), "heading", 26, Color("#1b1428"), HORIZONTAL_ALIGNMENT_CENTER)
		var rarity_lbl := _lbl(b, "COMMON", Vector2(180, 16), Vector2(216, 34), "heading", 20, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_RIGHT)
		var icon_bg := Panel.new()
		icon_bg.position = Vector2(122, 72)
		icon_bg.size = Vector2(170, 170)
		icon_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		icon_bg.add_theme_stylebox_override("panel", _style(Color("#120e20"), Color("#4a3972"), 2, 42, false))
		b.add_child(icon_bg)
		var icon := TextureRect.new()
		icon.position = Vector2(20, 20)
		icon.size = Vector2(130, 130)
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		icon_bg.add_child(icon)
		var title := _lbl(b, "Upgrade", Vector2(20, 262), Vector2(374, 52), "heading", 36, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 0, Color.BLACK, true)
		var desc := _lbl(b, "Description", Vector2(34, 328), Vector2(346, 110), "body", 22, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_TOP, 0, Color.BLACK, true)
		var level_lbl := _lbl(b, "LEVEL 0 / 4", Vector2(20, 454), Vector2(374, 34), "heading", 22, C_PURPLE_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
		var hint := _lbl(b, "CLICK TO PICK", Vector2(20, 512), Vector2(374, 32), "heading", 18, Color(0.8, 0.75, 0.92, 0.55), HORIZONTAL_ALIGNMENT_CENTER)
		upgrade_cards.append({"button": b, "rarity": rarity_lbl, "icon": icon, "icon_bg": icon_bg, "title": title, "desc": desc, "level": level_lbl, "hint": hint, "key_bg": key_bg})


func _build_pause_overlay() -> void:
	pause_overlay = Control.new()
	pause_overlay.position = Vector2.ZERO
	pause_overlay.size = Vector2(1920, 1080)
	pause_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	pause_overlay.visible = false
	overlay_root.add_child(pause_overlay)
	var dim := ColorRect.new()
	dim.position = Vector2.ZERO
	dim.size = Vector2(1920, 1080)
	dim.color = Color(0.025, 0.018, 0.055, 0.8)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	pause_overlay.add_child(dim)
	var panel := _panel(pause_overlay, Vector2(650, 170), Vector2(620, 740), Color(0.075, 0.058, 0.13, 0.98), Color("#6d54a8"), 26, 3, true)
	_lbl(panel, "SHIFT PAUSED", Vector2(0, 30), Vector2(620, 70), "heading", 58, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 10, Color(0.07, 0.04, 0.1, 1))
	_lbl(panel, "Take a breath. The mess will wait.", Vector2(0, 102), Vector2(620, 32), "body", 20, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	var b_resume := _make_button(panel, "RESUME SHIFT", Vector2(130, 168), Vector2(360, 74), Color("#8b5cf6"), true, 30)
	b_resume.pressed.connect(_close_pause)
	var b_restart := _make_button(panel, "RESTART ROOM", Vector2(130, 258), Vector2(360, 68), Color("#f59e0b"), false, 26)
	b_restart.pressed.connect(_on_pause_restart)
	var b_menu := _make_button(panel, "QUIT TO MENU", Vector2(130, 342), Vector2(360, 68), Color("#ef4444"), false, 26)
	b_menu.pressed.connect(_on_pause_menu)
	# controls card
	var cp := _panel(panel, Vector2(44, 432), Vector2(532, 252), Color(0.11, 0.085, 0.18, 0.92), Color("#443567"), 16, 2, false)
	_lbl(cp, "HOW TO WORK THIS SHIFT", Vector2(0, 8), Vector2(532, 28), "heading", 21, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER)
	var lines := [
		"WASD / Left Stick — move. Aim with the mouse / left stick.",
		"LMB = 3-hit Mop Combo  ·  RMB = 2-hit Bucket Combo.",
		"Scrub cursed messes by standing near them. Fill the dirt bar.",
		"100% before 8:00 = SPOTLESS: boss starts at 85% HP.",
		"Q Mop Spin  ·  E Bucket Slam  ·  SPACE Soap Dash (i-frames).",
		"Chat votes each minute. Prank hazards are swept at boss time.",
		"XP level-ups pause for 1 of 3 upgrades. Gold = score.",
	]
	for i in lines.size():
		_lbl(cp, lines[i], Vector2(14, 36 + i * 29), Vector2(504, 26), "body", 15, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 0, Color.BLACK, false)
	_lbl(panel, "ESC — Resume", Vector2(0, 702), Vector2(620, 24), "body", 15, Color(0.75, 0.7, 0.88, 0.6), HORIZONTAL_ALIGNMENT_CENTER)


func _build_result_overlay() -> void:
	result_overlay = Control.new()
	result_overlay.position = Vector2.ZERO
	result_overlay.size = Vector2(1920, 1080)
	result_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	result_overlay.visible = false
	overlay_root.add_child(result_overlay)
	var dim := ColorRect.new()
	dim.position = Vector2.ZERO
	dim.size = Vector2(1920, 1080)
	dim.color = Color(0.025, 0.018, 0.055, 0.84)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	result_overlay.add_child(dim)
	var panel := _panel(result_overlay, Vector2(320, 120), Vector2(1280, 840), Color(0.07, 0.054, 0.125, 0.985), Color("#6d54a8"), 28, 3, true)
	result_ribbon = ColorRect.new()
	result_ribbon.position = Vector2(3, 3)
	result_ribbon.size = Vector2(1274, 10)
	result_ribbon.color = C_GOLD
	result_ribbon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(result_ribbon)
	result_title = _lbl(panel, "ROOM CLEARED!", Vector2(20, 28), Vector2(1240, 82), "heading", 68, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 12, Color(0.06, 0.03, 0.09, 1))
	_txt_shadow(result_title)
	result_subtitle = _lbl(panel, "", Vector2(60, 110), Vector2(1160, 36), "body", 23, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	# stat cards
	var stats_defs := [["TIME", C_TEXT], ["MESSES", C_GREEN], ["ENEMIES", C_PURPLE_LIGHT], ["GOLD", C_GOLD_LIGHT]]
	for i in 4:
		var card := _panel(panel, Vector2(64 + i * 293, 164), Vector2(270, 112), Color(0.115, 0.088, 0.195, 0.95), Color("#463568"), 16, 2, false)
		var val := _lbl(card, "0", Vector2(0, 12), Vector2(270, 52), "heading", 44, stats_defs[i][1], HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 0)
		_lbl(card, stats_defs[i][0], Vector2(0, 68), Vector2(270, 28), "heading", 19, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
		result_stat_values.append(val)
	result_info_label = _lbl(panel, "", Vector2(74, 292), Vector2(1132, 44), "body", 19, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER, VERTICAL_ALIGNMENT_CENTER, 0, Color.BLACK, true)
	# perk card
	perk_panel = Panel.new()
	perk_panel.position = Vector2(94, 350)
	perk_panel.size = Vector2(1092, 150)
	perk_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	perk_panel.add_theme_stylebox_override("panel", _style(Color(0.13, 0.1, 0.22, 0.96), C_GOLD, 2, 18, false))
	panel.add_child(perk_panel)
	perk_icon = TextureRect.new()
	perk_icon.position = Vector2(24, 27)
	perk_icon.size = Vector2(96, 96)
	perk_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	perk_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	perk_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	perk_panel.add_child(perk_icon)
	perk_header = _lbl(perk_panel, "PERMANENT PERK UNLOCKED", Vector2(144, 20), Vector2(920, 28), "heading", 19, C_GOLD, HORIZONTAL_ALIGNMENT_LEFT)
	perk_title = _lbl(perk_panel, "Rubber Boots", Vector2(144, 46), Vector2(920, 42), "heading", 34, C_TEXT)
	perk_desc = _lbl(perk_panel, "", Vector2(144, 92), Vector2(920, 32), "body", 20, C_MUTED)
	# big flavor label for defeat / preview info if no perk
	result_primary_btn = _make_button(panel, "NEXT ROOM", Vector2(270, 692), Vector2(340, 78), Color("#8b5cf6"), true, 28)
	result_primary_btn.pressed.connect(_on_result_primary)
	result_secondary_btn = _make_button(panel, "MAIN MENU", Vector2(670, 692), Vector2(340, 78), Color("#8b5cf6"), false, 28)
	result_secondary_btn.pressed.connect(_on_result_secondary)
	_lbl(panel, "0xTREAM  ·  CHAT VS. STREAMER: DUNGEON CORP", Vector2(0, 794), Vector2(1280, 28), "heading", 17, Color(0.72, 0.66, 0.86, 0.45), HORIZONTAL_ALIGNMENT_CENTER)


# ===========================================================================
# PER-FRAME UPDATE
# ===========================================================================

func _process(delta: float) -> void:
	if root == null or arena == null or player == null:
		return
	_update_top_bars()
	_update_timer()
	_update_abilities()
	_update_boss_bar()
	_update_chat_panel()
	_update_chips(delta)
	_update_banner_toast(delta)
	_update_hurt_flash(delta)
	_update_confetti(delta)
	_refresh_overlay_visibility()
	_update_edge_markers()
	if GameManager.cli.has("debug-pause-at") and not _dbg_pause_done and arena.total_time >= float(GameManager.cli["debug-pause-at"]) and (arena.state == "shift" or arena.state == "boss"):
		_dbg_pause_done = true
		_open_pause()


func _update_top_bars() -> void:
	var mx: float = float(player.stats.get("max_hp", 100.0))
	var hp: float = player.hp
	var frac: float = clampf(hp / maxf(1.0, mx), 0.0, 1.0)
	hp_bar.set_values(hp, mx)
	var col := Color("#4ade80") if frac > 0.55 else (Color("#f59e0b") if frac > 0.3 else Color("#ef4444"))
	hp_bar.set_colors(col, col.lightened(0.16))
	hp_label.text = "%d / %d" % [int(ceil(maxf(0.0, hp))), int(round(mx))]
	if player.shield > 0.05:
		shield_bar.visible = true
		shield_bar.set_values(minf(player.shield, 60.0), 60.0)
		shield_bar.tooltip_text = str(int(round(player.shield)))
	else:
		shield_bar.visible = false
	xp_bar.set_values(player.xp, player.xp_to_next)
	level_label.text = "LV %d" % player.level
	xp_label.text = "%d / %d XP" % [int(floor(player.xp)), int(round(player.xp_to_next))]

	# top right
	gold_label.text = _fmt_num(player.gold)
	viewers_label.text = _fmt_viewers(chat.viewer_count)
	if arena.is_infinite:
		dirt_title.text = "MESSES CLEANED"
		dirt_pct.text = str(arena.clean_count)
		dirt_bar.set_values(fmod(float(arena.clean_count), 10.0) / 10.0, 1.0)
		dirt_bar.set_colors(Color("#0ea5e9"), Color("#67e8f9"))
	else:
		var quota: int = maxi(1, int(config.mess_quota))
		var pct: int = mini(100, int(floor(100.0 * float(arena.clean_count) / float(quota))))
		dirt_bar.set_values(float(arena.clean_count), float(quota))
		if arena.spotless_advantage or pct >= 100:
			dirt_title.text = "SPOTLESS!"
			dirt_pct.text = "100%"
			dirt_bar.set_colors(Color("#22c55e"), Color("#bef264"))
		else:
			dirt_title.text = "DIRT CLEANED"
			dirt_pct.text = "%d%%" % pct
			dirt_bar.set_colors(Color("#65a30d"), Color("#fbbf24"))


func _update_timer() -> void:
	var st: String = arena.state
	if arena.is_infinite:
		if st == "defeat" or st == "defeat_pending":
			timer_label.text = _fmt_time(arena.total_time)
			phase_label.text = "STREAM ENDED"
			phase_label.add_theme_color_override("font_color", C_RED)
		else:
			timer_label.text = _fmt_time(arena.total_time)
			phase_label.text = "INFINITE OVERTIME · NO CLOSING TIME"
			phase_label.add_theme_color_override("font_color", C_CYAN)
		timer_label.add_theme_color_override("font_color", C_TEXT)
		room_label.text = "MODE 08"
		return
	if st == "shift":
		var rem: float = maxf(0.0, config.shift_duration - arena.elapsed_shift)
		timer_label.text = _fmt_time(rem)
		var urgent := rem <= 30.0
		timer_label.add_theme_color_override("font_color", C_ORANGE if urgent else C_TEXT)
		phase_label.text = "SHIFT · SURVIVE & CLEAN"
		phase_label.add_theme_color_override("font_color", config.accent_color)
	elif st == "boss":
		var brem: float = maxf(0.0, config.boss_duration - arena.elapsed_boss)
		timer_label.text = _fmt_time(brem)
		var urgent2 := brem <= 30.0
		var pulse := 0.75 + 0.25 * sin(Time.get_ticks_msec() * 0.012) if urgent2 else 1.0
		timer_label.add_theme_color_override("font_color", Color(1.0, 0.42 * pulse + 0.12, 0.36 * pulse + 0.08))
		phase_label.text = "BOSS OVERTIME · " + str(config.boss_name).to_upper()
		phase_label.add_theme_color_override("font_color", C_RED)
	else:
		timer_label.add_theme_color_override("font_color", C_GOLD_LIGHT)
		phase_label.text = "BOSS OVERTIME · CLOSING TIME"
		phase_label.add_theme_color_override("font_color", C_GOLD)
	room_label.text = ("SHORT SHIFT" if arena.short_shift else "ROOM %d/7" % config.index)


func _update_abilities() -> void:
	var atk_interval: float = maxf(0.12, float(player.stats.get("attack_interval", 0.72)))
	primary_slot.set_state(player._attack_cd, atk_interval * 0.60, 1, 1, false)
	secondary_slot.set_state(player.bucket_cd, player.BUCKET_COMBO_CD, 1, 1, false)
	if player.mop_combo > 0 and player.mop_combo_timer > 0.0:
		primary_label.text = "Mop %d/3" % player.mop_combo
	else:
		primary_label.text = "Mop Combo"
	if player.bucket_combo > 0 and player.bucket_combo_timer > 0.0:
		secondary_label.text = "Bucket %d/2" % player.bucket_combo
	else:
		secondary_label.text = "Bucket Combo"
	spin_slot.set_state(player.spin_cd_left, float(player.stats.get("spin_cd", 4.2)), 1, 1, false)
	slam_slot.set_state(player.slam_cd_left, float(player.stats.get("slam_cd", 7.0)), 1, 1, false)
	var max_ch := int(player.stats.get("dash_charges", 1))
	dash_slot.set_state(player.dash_recharge_left, float(player.stats.get("dash_cd", 3.6)), player.dash_charges, max_ch, true)
	if player.combo_count >= 2:
		combo_label.visible = true
		var bonus := int(round((player.get_combo_damage_mult() - 1.0) * 100.0))
		combo_label.text = "%d COMBO  +%d%%" % [player.combo_count, bonus]
		combo_label.modulate = Color(1.0, 0.95, 0.72).lerp(C_PURPLE_LIGHT, clampf(float(player.combo_count) / 20.0, 0.0, 1.0))
	else:
		combo_label.visible = false
	if player.ability_chain >= 2:
		weave_label.visible = true
		var bonus := int(round((player.get_ability_chain_mult() - 1.0) * 100.0))
		weave_label.text = "WEAVE %d  +%d%%" % [player.ability_chain, bonus]
	else:
		weave_label.visible = false


func _update_boss_bar() -> void:
	var b = arena.boss
	if b == null or not is_instance_valid(b) or not b.alive or (arena.state != "boss" and arena.state != "victory_pending"):
		boss_root.visible = false
		return
	boss_root.visible = true
	boss_name_label.text = str(config.boss_name).to_upper()
	boss_phase_label.text = "PHASE 2 · ENRAGED" if b.phase >= 2 else "PHASE 1"
	boss_phase_label.add_theme_color_override("font_color", C_RED if b.phase >= 2 else C_ORANGE)
	boss_bar.set_values(maxf(0.0, b.hp), maxf(1.0, b.max_hp))
	if b.phase >= 2:
		boss_bar.set_colors(Color("#dc2626"), Color("#f97316"))
	else:
		boss_bar.set_colors(Color("#f97316"), Color("#fbbf24"))


func _update_chips(delta: float) -> void:
	_chips_refresh -= delta
	if _chips_refresh > 0.0:
		return
	_chips_refresh = 0.18
	var list: Array = mods.get_active_list()
	var sig := ""
	for e in list:
		sig += "%s:%d:%d|" % [e["id"], e["stacks"], int(e["time_left"])]
	if sig == chips_sig:
		return
	chips_sig = sig
	for c in chips_box.get_children():
		c.queue_free()
	var shown := 0
	for e in list:
		if shown >= 6:
			break
		shown += 1
		var col: Color = GameData.category_color(str(e["category"]))
		var pc := PanelContainer.new()
		var sb := _style(Color(0.08, 0.06, 0.14, 0.92), col, 2, 13, false)
		sb.content_margin_left = 10
		sb.content_margin_right = 10
		sb.content_margin_top = 3
		sb.content_margin_bottom = 3
		pc.add_theme_stylebox_override("panel", sb)
		pc.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var hb := HBoxContainer.new()
		hb.add_theme_constant_override("separation", 6)
		hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		pc.add_child(hb)
		var icon := TextureRect.new()
		icon.texture = load(str(e["icon"])) if ResourceLoader.exists(str(e["icon"])) else null
		icon.custom_minimum_size = Vector2(22, 22)
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hb.add_child(icon)
		var txt: String = str(e["title"])
		if int(e["stacks"]) > 1:
			txt += " x%d" % int(e["stacks"])
		if not bool(e["permanent"]) and float(e["time_left"]) >= 0.0:
			txt += "  %ds" % int(ceil(float(e["time_left"])))
		var l := Label.new()
		l.text = txt
		l.add_theme_font_override("font", font_heading)
		l.add_theme_font_size_override("font_size", 16)
		l.add_theme_color_override("font_color", col.lightened(0.35))
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hb.add_child(l)
		chips_box.add_child(pc)
	if list.size() > 6:
		var more := Label.new()
		more.text = "+%d" % (list.size() - 6)
		more.add_theme_font_override("font", font_heading)
		more.add_theme_font_size_override("font_size", 18)
		more.add_theme_color_override("font_color", C_GOLD_LIGHT)
		more.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		chips_box.add_child(more)


func _update_chat_panel() -> void:
	if chat == null:
		return
	var snap: Dictionary = chat.get_snapshot()
	var mode: String = str(snap.get("mode", "idle"))
	viewers_label.text = _fmt_viewers(chat.viewer_count)
	match mode:
		"poll":
			var percents: Array = snap.get("percents", [])
			var cands: Array = snap.get("candidates", [])
			poll_rows_box.visible = true
			idle_box.visible = false
			chat_header_status.text = "%s watching  ·  vote closes in %.1fs" % [_fmt_viewers(chat.viewer_count), float(snap.get("time_left", 0.0))]
			for i in 3:
				var row: Dictionary = poll_rows[i]
				if i < cands.size():
					row["root"].visible = true
					var cid: String = str(cands[i])
					var def: Dictionary = GameData.MODIFIERS.get(cid, {})
					var cat: String = str(def.get("category", "buff"))
					var cat_col := GameData.category_color(cat)
					row["title"].text = str(def.get("title", cid))
					row["desc"].text = str(def.get("desc", ""))
					var p: float = float(percents[i]) if i < percents.size() else 0.0
					row["pct"].text = "%d%%" % int(round(p))
					row["pct"].add_theme_color_override("font_color", C_GOLD_LIGHT if p >= 33.0 else C_TEXT)
					var bar: GradientBar = row["bar"]
					bar.set_values(p, 100.0)
					bar.set_colors(cat_col.darkened(0.15), cat_col.lightened(0.25))
					row["root"].add_theme_stylebox_override("panel", _style(C_BG_CARD, cat_col.darkened(0.2), 2, 14, false))
					row["title"].add_theme_color_override("font_color", C_TEXT)
				else:
					row["root"].visible = false
			_poll_mode_cache = "poll"
		"result":
			var res: Dictionary = snap.get("result", {})
			var cands2: Array = res.get("candidates", [])
			var percents2: Array = res.get("percents", [])
			var winner: String = str(res.get("winner", ""))
			poll_rows_box.visible = true
			idle_box.visible = false
			chat_header_status.text = "%s watching  ·  vote result" % _fmt_viewers(chat.viewer_count)
			for i in 3:
				var row2: Dictionary = poll_rows[i]
				if i < cands2.size():
					row2["root"].visible = true
					var cid2: String = str(cands2[i])
					var def2: Dictionary = GameData.MODIFIERS.get(cid2, {})
					var cat2: String = str(def2.get("category", "buff"))
					var cat_col2 := GameData.category_color(cat2)
					var is_win := cid2 == winner
					row2["title"].text = ("WINNER: " if is_win else "") + str(def2.get("title", cid2))
					row2["desc"].text = str(def2.get("desc", ""))
					var p2: float = float(percents2[i]) if i < percents2.size() else 0.0
					row2["pct"].text = "%d%%" % int(round(p2))
					var bar2: GradientBar = row2["bar"]
					bar2.set_values(p2, 100.0)
					if is_win:
						bar2.set_colors(C_GOLD, C_GOLD_LIGHT)
						row2["root"].add_theme_stylebox_override("panel", _style(Color(0.19, 0.145, 0.11, 0.96), C_GOLD, 3, 14, false))
						row2["title"].add_theme_color_override("font_color", C_GOLD_LIGHT)
						row2["pct"].add_theme_color_override("font_color", C_GOLD_LIGHT)
					else:
						bar2.set_colors(cat_col2.darkened(0.35), cat_col2.darkened(0.1))
						row2["root"].add_theme_stylebox_override("panel", _style(C_BG_CARD, Color("#3d305e"), 2, 14, false))
						row2["title"].add_theme_color_override("font_color", C_MUTED)
						row2["pct"].add_theme_color_override("font_color", C_MUTED)
				else:
					row2["root"].visible = false
			_poll_mode_cache = "result"
		"muted":
			poll_rows_box.visible = false
			idle_box.visible = true
			chat_header_status.text = "%s watching  ·  chat is muted (for now)" % _fmt_viewers(chat.viewer_count)
			idle_title.text = "CHAT MUTED"
			idle_countdown.text = "BOSS TIME"
			idle_countdown.add_theme_font_size_override("font_size", 46)
			idle_sub.text = "Boss overtime! Prank hazards are swept away. Chat will remember this."
			_poll_mode_cache = "muted"
		_:
			poll_rows_box.visible = false
			idle_box.visible = true
			chat_header_status.text = "%s watching  ·  next vote soon" % _fmt_viewers(chat.viewer_count)
			idle_title.text = "NEXT CHAT VOTE"
			idle_countdown.add_theme_font_size_override("font_size", 68)
			idle_countdown.text = _fmt_time(maxf(0.0, float(snap.get("time_left", 0.0))))
			idle_sub.text = "Chat is brewing something unwise..."
			var last_res: Dictionary = snap.get("last_result", {})
			if not last_res.is_empty() and not last_res.get("title", "") == "":
				idle_sub.text = "Last vote: %s won. Chat is plotting again." % str(last_res.get("title", ""))
			_poll_mode_cache = "idle"


# ===========================================================================
# CHAT FEED
# ===========================================================================

func _on_chat_message(username: String, color_hex: String, text: String) -> void:
	var safe_user := username.replace("[", "[lb]")
	var safe_text := text.replace("[", "[lb]")
	_chat_lines.append("[color=%s]%s[/color]: %s" % [color_hex, safe_user, safe_text])
	if _chat_lines.size() > 70:
		_chat_lines = _chat_lines.slice(_chat_lines.size() - 70)
	_refresh_chat_feed()


func _refresh_chat_feed() -> void:
	if chat_feed == null:
		return
	chat_feed.text = "\n".join(_chat_lines)


# ===========================================================================
# BANNERS, TOASTS, FX
# ===========================================================================

func show_banner(title: String, subtitle: String, color: Color = C_PURPLE, duration: float = 2.4) -> void:
	if banner_root == null:
		return
	banner_title.text = title
	banner_sub.text = subtitle
	var tlen := title.length()
	banner_title.add_theme_font_size_override("font_size", 56 if tlen <= 28 else (46 if tlen <= 36 else 40))
	banner_root.add_theme_stylebox_override("panel", _style(Color(0.055, 0.04, 0.095, 0.92), color, 3, 22, true))
	banner_title.add_theme_color_override("font_color", color.lightened(0.35))
	_banner_time = duration
	_banner_total = maxf(0.1, duration)
	banner_root.visible = true
	banner_root.modulate.a = 0.0
	# don't cover the boss bar at the bottom; pop in place


func show_toast(text: String, color: Color = C_PURPLE) -> void:
	if toast_root == null:
		return
	toast_label.text = text
	toast_root.add_theme_stylebox_override("panel", _style(Color(0.07, 0.05, 0.13, 0.95), color, 2, 14, true))
	toast_label.add_theme_color_override("font_color", color.lightened(0.4))
	_toast_time = 2.3
	toast_root.visible = true
	toast_root.modulate.a = 0.0


func _update_banner_toast(delta: float) -> void:
	if _banner_time > 0.0:
		_banner_time -= delta
		var elapsed := _banner_total - _banner_time
		var a_in := clampf(elapsed / 0.18, 0.0, 1.0)
		var a_out := clampf(_banner_time / 0.3, 0.0, 1.0)
		banner_root.modulate.a = minf(a_in, a_out)
		var sc := 0.94 + 0.06 * clampf(elapsed / 0.18, 0.0, 1.0) + 0.012 * sin(elapsed * 5.0)
		banner_root.pivot_offset = banner_root.size * 0.5
		banner_root.scale = Vector2(sc, sc)
		if _banner_time <= 0.0:
			banner_root.visible = false
	if _toast_time > 0.0:
		_toast_time -= delta
		var a := clampf((2.3 - _toast_time) / 0.15, 0.0, 1.0)
		var out := clampf(_toast_time / 0.25, 0.0, 1.0)
		toast_root.modulate.a = minf(a, out)
		toast_root.position.y = 184.0 - (1.0 - clampf((2.3 - _toast_time) / 0.18, 0.0, 1.0)) * 10.0
		if _toast_time <= 0.0:
			toast_root.visible = false


func _update_hurt_flash(delta: float) -> void:
	if player != null:
		if _last_hp < 0.0:
			_last_hp = player.hp
		if player.hp < _last_hp - 0.5:
			var amt := clampf((_last_hp - player.hp) / maxf(1.0, float(player.stats.get("max_hp", 100.0))), 0.0, 1.0)
			_hurt_alpha = maxf(_hurt_alpha, 0.22 + amt * 1.8)
		_last_hp = player.hp
	if _hurt_alpha > 0.0:
		_hurt_alpha = maxf(0.0, _hurt_alpha - delta * 1.7)
		hurt_flash.color = Color(0.95, 0.12, 0.18, clampf(_hurt_alpha, 0.0, 0.42))
	else:
		hurt_flash.color.a = 0.0


func show_burst_noise(_world_pos: Vector3 = Vector3.ZERO) -> void:
	# Confetti burst from the middle of the screen.
	for i in 34:
		var r := ColorRect.new()
		var s := randf_range(7.0, 13.0)
		r.size = Vector2(s, s * randf_range(0.7, 1.8))
		r.position = Vector2(930.0 + randf_range(-90, 90), 420.0 + randf_range(-40, 40))
		r.color = [C_GOLD_LIGHT, C_PURPLE, C_CYAN, C_GREEN, C_RED, Color("#fb923c")][i % 6]
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		confetti_layer.add_child(r)
		var ang := randf_range(-PI, 0.0)
		var spd := randf_range(360.0, 840.0)
		confetti.append({"node": r, "vel": Vector2(cos(ang) * spd, sin(ang) * spd), "t": 0.0, "life": randf_range(0.9, 1.5), "spin": randf_range(-9.0, 9.0)})


func _update_confetti(delta: float) -> void:
	var i := confetti.size() - 1
	while i >= 0:
		var c: Dictionary = confetti[i]
		c["t"] = float(c["t"]) + delta
		var node: ColorRect = c["node"]
		var vel: Vector2 = c["vel"]
		vel.y += 980.0 * delta
		c["vel"] = vel
		if is_instance_valid(node):
			node.position += vel * delta
			node.rotation += float(c["spin"]) * delta
			node.modulate.a = clampf(1.0 - float(c["t"]) / float(c["life"]), 0.0, 1.0)
		if float(c["t"]) >= float(c["life"]):
			if is_instance_valid(node):
				node.queue_free()
			confetti.remove_at(i)
		i -= 1


func on_modifier_applied(_id: String, _result: Dictionary) -> void:
	chips_sig = ""


func on_theme_changed() -> void:
	# Palette-agnostic HUD; just refresh chips and show a small shine.
	chips_sig = ""


# ===========================================================================
# UPGRADE PICKER
# ===========================================================================

func show_upgrade_picker(cards: Array) -> void:
	_current_cards = cards.duplicate(true)
	_upgrade_open = true
	for i in 3:
		var c: Dictionary = upgrade_cards[i]
		var btn: Button = c["button"]
		if i >= _current_cards.size():
			btn.visible = false
			continue
		btn.visible = true
		var card: Dictionary = _current_cards[i]
		var rc: Color = card.get("rarity_color", C_PURPLE)
		btn.add_theme_stylebox_override("normal", _style(Color("#1b1530"), rc.darkened(0.15), 2, 22, true))
		btn.add_theme_stylebox_override("hover", _style(Color("#261d42"), rc.lightened(0.35), 3, 22, true))
		btn.add_theme_stylebox_override("pressed", _style(Color("#151022"), C_GOLD, 3, 22, false))
		c["rarity"].text = str(card.get("rarity", "common")).to_upper()
		c["rarity"].add_theme_color_override("font_color", rc)
		c["icon_bg"].add_theme_stylebox_override("panel", _style(Color("#120e20"), rc.darkened(0.1), 2, 42, false))
		var icon_path: String = str(card.get("icon", ""))
		c["icon"].texture = load(icon_path) if ResourceLoader.exists(icon_path) else null
		c["title"].text = str(card.get("title", "Upgrade"))
		c["title"].add_theme_color_override("font_color", rc.lightened(0.45))
		c["desc"].text = str(card.get("desc", ""))
		c["level"].text = "LEVEL %d  →  %d  /  %d" % [int(card.get("level", 0)), int(card.get("level", 0)) + 1, int(card.get("max_level", 1))]
	upgrade_overlay.visible = true
	overlay_root.visible = true
	overlay_root.mouse_filter = Control.MOUSE_FILTER_STOP
	AudioManager.play_sfx("ui_open", 1.0, -6.0, 0.05)
	if GameManager.cli.has("debug-autopick-upgrade"):
		get_tree().create_timer(0.25, true).timeout.connect(_debug_autopick_upgrade)


func _debug_autopick_upgrade() -> void:
	if _upgrade_open and not _current_cards.is_empty():
		arena.resolve_upgrade(str(_current_cards[0]["id"]))


func hide_upgrade_picker() -> void:
	_upgrade_open = false
	upgrade_overlay.visible = false
	_current_cards = []
	_refresh_overlay_visibility()


func _on_upgrade_card_pressed(index: int) -> void:
	if not _upgrade_open or index < 0 or index >= _current_cards.size():
		return
	var id: String = str(_current_cards[index]["id"])
	AudioManager.play_sfx("click", 1.0, -6.0, 0.03)
	arena.resolve_upgrade(id)


func _pick_upgrade_by_key(index: int) -> void:
	_on_upgrade_card_pressed(index)


# ===========================================================================
# PAUSE
# ===========================================================================

func _open_pause() -> void:
	if _upgrade_open or _result_shown or _pause_open:
		return
	_pause_open = true
	pause_overlay.visible = true
	overlay_root.visible = true
	overlay_root.mouse_filter = Control.MOUSE_FILTER_STOP
	get_tree().paused = true
	AudioManager.play_sfx("ui_open", 0.9, -6.0, 0.05)


func _close_pause() -> void:
	if not _pause_open:
		return
	_pause_open = false
	pause_overlay.visible = false
	get_tree().paused = false
	_refresh_overlay_visibility()


func _on_pause_restart() -> void:
	AudioManager.play_sfx("click", 1.0, -6.0, 0.03)
	GameManager.retry_current_room()


func _on_pause_menu() -> void:
	AudioManager.play_sfx("click", 1.0, -6.0, 0.03)
	GameManager.go_to_menu()


func _refresh_overlay_visibility() -> void:
	if overlay_root == null:
		return
	var any := _upgrade_open or _pause_open or _result_shown or victory_instance != null
	overlay_root.visible = any
	overlay_root.mouse_filter = Control.MOUSE_FILTER_STOP if any else Control.MOUSE_FILTER_IGNORE


# ===========================================================================
# OFF-SCREEN EDGE MARKERS (big arena)
# ===========================================================================

func _build_edge_markers() -> void:
	_edge_icon_tex = {
		"skull": load(UI_TEX["skull"]),
		"dirt": load(UI_TEX["dirt"]),
	}
	_edge_layer = EdgeMarkerLayer.new()
	_edge_layer.position = Vector2.ZERO
	_edge_layer.size = Vector2(1920, 1080)
	_edge_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_edge_layer.hud = self
	_edge_layer.visible = false
	root.add_child(_edge_layer)


func _update_edge_markers() -> void:
	if _edge_layer == null:
		return
	var any_overlay: bool = _upgrade_open or _pause_open or _result_shown or victory_instance != null
	var active: bool = arena != null and (arena.state == "shift" or arena.state == "boss" or arena.state == "victory_pending")
	_edge_layer.visible = active and not any_overlay
	if _edge_layer.visible:
		_edge_layer.queue_redraw()


## Maps a ground position to the 1920 x 1080 HUD design space using the orthographic follow camera.
func _world_to_design(world_pos: Vector3) -> Vector2:
	var cam: Camera3D = arena.camera if arena != null else null
	if cam == null:
		return Vector2(960.0, 540.0)
	var rel: Vector3 = world_pos - cam.global_position
	var half_h: float = cam.size * 0.5
	var half_w: float = half_h * (1920.0 / 1080.0)
	return Vector2(
		960.0 + rel.dot(cam.global_transform.basis.x) / half_w * 960.0,
		540.0 - rel.dot(cam.global_transform.basis.y) / half_h * 540.0
	)


func _edge_marker_entries() -> Array:
	var out: Array = []
	if arena == null:
		return out
	var r: Rect2 = EDGE_MARKER_RECT
	if arena.state == "boss" or arena.state == "victory_pending":
		var b = arena.boss
		if b != null and is_instance_valid(b) and b.alive:
			var bscreen: Vector2 = _world_to_design(b.position)
			if not r.has_point(bscreen):
				out.append({"screen": bscreen, "color": Color("#ff7a59"), "icon": "skull", "label": "BOSS"})
	if arena.state == "shift":
		var pp: Vector3 = player.position if player != null else Vector3.ZERO
		var best_screen = null
		var best_d := INF
		var offscreen := 0
		for m in arena.messes:
			if not is_instance_valid(m.get("node")):
				continue
			var mscreen: Vector2 = _world_to_design(m["pos"])
			if r.has_point(mscreen):
				continue
			offscreen += 1
			var mp: Vector3 = m["pos"]
			var d: float = Vector2(mp.x - pp.x, mp.z - pp.z).length()
			if d < best_d:
				best_d = d
				best_screen = mscreen
		if best_screen != null:
			out.append({
				"screen": best_screen,
				"color": Color("#f5b53b"),
				"icon": "dirt",
				"label": "DIRT" if offscreen <= 1 else "DIRT x%d" % offscreen,
			})
	return out


func _draw_edge_markers(canvas: Control) -> void:
	if canvas == null:
		return
	var r: Rect2 = EDGE_MARKER_RECT
	var center: Vector2 = r.get_center()
	var radius := 24.0
	for e in _edge_marker_entries():
		var dir: Vector2 = e["screen"] - center
		if dir.length() < 1.0:
			continue
		dir = dir.normalized()
		# Intersect the ray with the safe-rectangle border, then pull the badge inward so
		# the arrow tip points right at the target direction without crossing the edge.
		var t_x: float = (r.size.x * 0.5) / maxf(absf(dir.x), 0.0001)
		var t_y: float = (r.size.y * 0.5) / maxf(absf(dir.y), 0.0001)
		var edge_point: Vector2 = center + dir * minf(t_x, t_y)
		var pos: Vector2 = edge_point - dir * (radius + 12.0)
		var col: Color = e["color"]
		var perp := Vector2(-dir.y, dir.x)
		var tip: Vector2 = pos + dir * (radius + 16.0)
		var left: Vector2 = pos + dir * (radius + 1.0) + perp * 11.0
		var right: Vector2 = pos + dir * (radius + 1.0) - perp * 11.0
		canvas.draw_colored_polygon(PackedVector2Array([tip, left, right]), col)
		canvas.draw_circle(pos, radius + 3.5, Color(0.05, 0.035, 0.09, 0.92))
		canvas.draw_circle(pos, radius, Color(col.r, col.g, col.b, 0.24))
		canvas.draw_arc(pos, radius, 0.0, TAU, 32, col, 3.0, true)
		var tex: Texture2D = _edge_icon_tex.get(str(e["icon"]), null)
		if tex != null:
			canvas.draw_texture_rect(tex, Rect2(pos - Vector2(15.0, 15.0), Vector2(30.0, 30.0)), false)
		# Label pill pulled inward from the badge toward the playfield center.
		var text: String = str(e["label"])
		var fsize := 22
		var tw: float = font_heading.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize).x
		var label_pos: Vector2 = pos - dir * (radius + 26.0 + tw * 0.5)
		label_pos.x = clampf(label_pos.x, r.position.x + tw * 0.5 + 12.0, r.end.x - tw * 0.5 - 12.0)
		label_pos.y = clampf(label_pos.y, r.position.y + 18.0, r.end.y - 18.0)
		var pill := Rect2(label_pos - Vector2(tw * 0.5 + 12.0, 17.0), Vector2(tw + 24.0, 34.0))
		canvas.draw_rect(pill, Color(0.05, 0.035, 0.09, 0.9), true)
		canvas.draw_rect(pill, Color(col.r, col.g, col.b, 0.8), false, 2.0)
		canvas.draw_string(font_heading, Vector2(label_pos.x - tw * 0.5, label_pos.y + 8.0), text, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, Color.WHITE)


# ===========================================================================
# RESULTS / ENDING
# ===========================================================================

func _fmt_time(sec: float) -> String:
	var s := int(maxf(0.0, floor(sec)))
	return "%d:%02d" % [s / 60, s % 60]


func _fmt_num(n: int) -> String:
	var raw := str(absi(n))
	var out := ""
	while raw.length() > 3:
		out = "," + raw.substr(raw.length() - 3) + out
		raw = raw.substr(0, raw.length() - 3)
	out = raw + out
	return ("-" if n < 0 else "") + out


func _fmt_viewers(n: int) -> String:
	if n >= 1000000:
		return "%.1fM" % (float(n) / 1000000.0)
	if n >= 10000:
		return "%.1fK" % (float(n) / 1000.0)
	if n >= 1000:
		return "%.1fK" % (float(n) / 1000.0)
	return str(n)


func _fill_stat_cards(stats: Dictionary, time_override: float = -1.0, time_label: String = "") -> void:
	var t: float = time_override if time_override >= 0.0 else float(stats.get("clear_time", 0.0))
	result_stat_values[0].text = _fmt_time(t)
	result_stat_values[1].text = str(int(stats.get("messes_cleaned", 0)))
	result_stat_values[2].text = str(int(stats.get("enemies_killed", 0)))
	result_stat_values[3].text = _fmt_num(int(stats.get("gold", 0)))


func _reset_result_overlay() -> void:
	# remove any previous victory ending instance
	if victory_instance != null and is_instance_valid(victory_instance):
		victory_instance.queue_free()
	victory_instance = null
	perk_panel.visible = false
	result_primary_btn.visible = true
	result_secondary_btn.visible = true
	result_info_label.visible = true
	pause_overlay.visible = false
	upgrade_overlay.visible = false
	_upgrade_open = false
	_pause_open = false
	_result_shown = true
	result_overlay.visible = true
	overlay_root.visible = true
	overlay_root.mouse_filter = Control.MOUSE_FILTER_STOP
	get_tree().paused = false


func show_room_clear(result: Dictionary, stats: Dictionary) -> void:
	_reset_result_overlay()
	_fill_stat_cards(stats)
	var is_short: bool = bool(result.get("short_shift", false))
	result_ribbon.color = C_GREEN
	result_title.text = "PREVIEW COMPLETE!" if is_short else "ROOM CLEARED!"
	result_title.add_theme_color_override("font_color", C_GOLD_LIGHT)
	result_subtitle.text = "%s has been mopped. The floor sparkles. Chat is furious." % str(config.boss_name)
	var peak: int = int(stats.get("peak_viewers", 0))
	var extra := "Peak viewers %s  ·  Elites %d  ·  %s" % [_fmt_viewers(peak), int(stats.get("elites_killed", 0)), "Spotless bonus earned!" if bool(stats.get("perfect_clean", false)) else "Boss defeated in overtime."]
	var rank_gain: int = int(result.get("overclock_rank", 0))
	var rid: String = str(result.get("room_id", ""))
	var room_perk: Dictionary = result.get("room_perk", {})
	if rank_gain > 0:
		extra += "  ·  NG+%d Overclock Rank %d/%d" % [GameManager.ng_plus_level, rank_gain, GameManager.MAX_OVERCLOCK_RANK]
	elif not is_short and GameManager.ng_plus_level > 0 and rid != "":
		var cur_rank := GameManager.get_overclock_rank(rid)
		if cur_rank > 0:
			extra += "  ·  Overclock Rank %d/%d" % [cur_rank, GameManager.MAX_OVERCLOCK_RANK]
		extra += "  ·  NG+%d" % GameManager.ng_plus_level
	result_info_label.text = extra
	result_info_label.position.y = 440 if is_short else 514
	result_info_label.size.y = 70
	var perk: Dictionary = result.get("perk", {})
	if not perk.is_empty():
		perk_panel.visible = true
		perk_icon.texture = load(str(perk.get("icon", UI_TEX["star"]))) if ResourceLoader.exists(str(perk.get("icon", ""))) else load(UI_TEX["star"])
		perk_header.text = "PERMANENT PERK UNLOCKED"
		perk_title.text = str(perk.get("title", "Perk"))
		perk_desc.text = str(perk.get("desc", ""))
		result_info_label.position.y = 514
	elif rank_gain > 0 and not room_perk.is_empty():
		# NG+ overclock rank up: reuse the perk card as an overclock card.
		perk_panel.visible = true
		var icon_ref := str(room_perk.get("icon", UI_TEX["star"]))
		perk_icon.texture = load(icon_ref) if ResourceLoader.exists(icon_ref) else load(UI_TEX["star"])
		perk_header.text = "OVERCLOCK RANK UP  ·  NG+%d" % GameManager.ng_plus_level
		perk_title.text = "%s  ·  Rank %d/%d" % [str(room_perk.get("title", "Perk")), rank_gain, GameManager.MAX_OVERCLOCK_RANK]
		var now_txt := GameManager.get_overclock_bonus_text(rid, rank_gain)
		perk_desc.text = "%s  ·  Overclock ×%.1f (was ×%.1f)" % [now_txt, GameManager.overclock_mult_for_rank(rank_gain), GameManager.overclock_mult_for_rank(maxi(0, rank_gain - 1))]
		result_info_label.position.y = 514
	else:
		perk_panel.visible = false
		result_info_label.position.y = 360
		result_info_label.size.y = 120
		if is_short:
			result_info_label.text = "Short Shift preview complete — no unlocks or perks awarded.\n" + extra
		else:
			result_info_label.text = extra
	_result_mode = "short" if is_short else "campaign"
	_result_next_room = str(result.get("next_room_id", ""))
	# buttons
	if is_short:
		if _result_next_room != "" and _result_next_room != GameManager.INFINITE_ID:
			_result_primary_action = "preview_next"
			result_primary_btn.text = "NEXT PREVIEW"
			result_primary_btn.visible = true
			_result_secondary_action = "menu"
			result_secondary_btn.text = "MAIN MENU"
			result_secondary_btn.visible = true
			_layout_result_buttons(true)
		else:
			_result_primary_action = "menu"
			result_primary_btn.text = "MAIN MENU"
			_layout_result_buttons(false)
	else:
		_result_primary_action = "next_room" if _result_next_room != "" else "menu"
		result_primary_btn.text = "NEXT ROOM" if _result_next_room != "" else "MAIN MENU"
		_result_secondary_action = "menu"
		result_secondary_btn.text = "MAIN MENU"
		_layout_result_buttons(_result_next_room != "")
	AudioManager.play_sfx("ui_open", 0.9, -6.0, 0.05)


func show_defeat(stats: Dictionary, result: Dictionary) -> void:
	_reset_result_overlay()
	_fill_stat_cards(stats)
	result_ribbon.color = C_RED
	perk_panel.visible = false
	if arena.is_infinite:
		result_title.text = "STREAM ENDED"
		result_title.add_theme_color_override("font_color", Color(1.0, 0.56, 0.48))
		result_subtitle.text = "Chat finally got you. How long can you last next shift?"
		var best: Dictionary = GameManager.save_data.get("best_infinite", {})
		var rec_text := ""
		if bool(result.get("new_time", false)):
			rec_text += "  NEW BEST TIME!"
		if bool(result.get("new_cleaned", false)):
			rec_text += "  NEW BEST MESSES!"
		if bool(result.get("new_viewers", false)):
			rec_text += "  NEW PEAK VIEWERS!"
		result_info_label.text = "Chaos Stacks %d  ·  Boss Kills %d  ·  Peak Viewers %s  ·  Died at %s\nBest Time %s  ·  Best Messes %d  ·  Best Peak Viewers %s%s" % [
			int(stats.get("chaos_stacks", 0)), int(stats.get("bosses_defeated", 0)), _fmt_viewers(int(stats.get("peak_viewers", 0))),
			_fmt_time(float(stats.get("clear_time", 0.0))), _fmt_time(float(best.get("time", 0.0))), int(best.get("cleaned", 0)),
			_fmt_viewers(int(best.get("viewers", 0))), rec_text,
		]
		_result_primary_action = "retry"
		result_primary_btn.text = "RUN IT BACK"
		_result_secondary_action = "menu"
		result_secondary_btn.text = "MAIN MENU"
		_layout_result_buttons(true)
	else:
		result_title.text = "SHIFT FAILED"
		result_title.add_theme_color_override("font_color", Color(1.0, 0.5, 0.45))
		result_subtitle.text = "You've been FIRED. Chat sends its condolences (not really)."
		var reason: String = str(result.get("reason", "The janitor ran out of HP."))
		var extra2 := "Died at %s  ·  Peak Viewers %s  ·  %s" % [_fmt_time(float(stats.get("clear_time", 0.0))), _fmt_viewers(int(stats.get("peak_viewers", 0))), ("Reason: " + reason if str(result.get("reason", "")) != "" else "Cause of termination: boss-related injuries.")]
		result_info_label.text = extra2
		result_info_label.position.y = 350
		result_info_label.size.y = 110
		result_primary_btn.text = "RETRY ROOM"
		_result_primary_action = "retry"
		result_secondary_btn.text = "MAIN MENU"
		_result_secondary_action = "menu"
		_layout_result_buttons(true)
	# defeat card buttons are wider for infinite/defeat? use same layout
	AudioManager.play_sfx("ui_open", 0.8, -8.0, 0.05)


func _layout_result_buttons(two: bool) -> void:
	if two:
		result_primary_btn.position = Vector2(270, 692)
		result_primary_btn.size = Vector2(340, 78)
		result_secondary_btn.visible = true
		result_secondary_btn.position = Vector2(670, 692)
		result_secondary_btn.size = Vector2(340, 78)
	else:
		result_primary_btn.position = Vector2(470, 692)
		result_primary_btn.size = Vector2(340, 78)
		result_secondary_btn.visible = false


func _on_result_primary() -> void:
	AudioManager.play_sfx("click", 1.0, -5.0, 0.03)
	match _result_primary_action:
		"next_room":
			GameManager.start_room(_result_next_room, "campaign")
		"preview_next":
			GameManager.start_room(_result_next_room, "short")
		"retry":
			GameManager.retry_current_room()
		_:
			GameManager.go_to_menu()


func _on_result_secondary() -> void:
	AudioManager.play_sfx("click", 1.0, -5.0, 0.03)
	match _result_secondary_action:
		"menu":
			GameManager.go_to_menu()
		_:
			GameManager.go_to_menu()


func show_victory_ending(result: Dictionary, stats: Dictionary) -> void:
	_reset_result_overlay()
	# Hide the plain result overlay; use the dedicated victory scene.
	result_overlay.visible = false
	_result_shown = false
	var scene := load("res://scenes/ui/victory_screen.tscn")
	if scene == null:
		return
	victory_instance = scene.instantiate()
	victory_instance.setup(stats, result, arena)
	overlay_root.add_child(victory_instance)
	overlay_root.visible = true
	overlay_root.mouse_filter = Control.MOUSE_FILTER_STOP
	if victory_instance.has_signal("play_again"):
		victory_instance.play_again.connect(_on_victory_play_infinite)
	if victory_instance.has_signal("go_menu"):
		victory_instance.go_menu.connect(_on_victory_menu)
	show_burst_noise()
	AudioManager.play_sfx("victory", 1.0, -2.0, 0.4)


func _on_victory_play_infinite() -> void:
	GameManager.start_room(GameManager.INFINITE_ID, "infinite")


func _on_victory_menu() -> void:
	GameManager.go_to_menu()


# ===========================================================================
# KEYBOARD HANDLING
# ===========================================================================

func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey):
		return
	var ke := event as InputEventKey
	if not ke.pressed or ke.echo:
		return
	if _upgrade_open:
		if ke.keycode == KEY_1 or ke.physical_keycode == KEY_1:
			_pick_upgrade_by_key(0)
			get_viewport().set_input_as_handled()
		elif ke.keycode == KEY_2 or ke.physical_keycode == KEY_2:
			_pick_upgrade_by_key(1)
			get_viewport().set_input_as_handled()
		elif ke.keycode == KEY_3 or ke.physical_keycode == KEY_3:
			_pick_upgrade_by_key(2)
			get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed("pause"):
		if _result_shown or victory_instance != null:
			return
		if _pause_open:
			_close_pause()
		elif arena.state == "shift" or arena.state == "boss":
			_open_pause()
		get_viewport().set_input_as_handled()
