extends Control
## Dedicated ending screen shown after defeating The Demon CEO in Room 7.

signal play_again
signal go_menu

const C_BG := Color("#100b1f")
const C_PANEL := Color(0.075, 0.058, 0.13, 0.96)
const C_GOLD := Color("#f5b53b")
const C_GOLD_LIGHT := Color("#ffe08a")
const C_PURPLE := Color("#a78bfa")
const C_TEXT := Color("#f4efe4")
const C_MUTED := Color("#b9afd0")
const C_GREEN := Color("#86efac")
const C_CYAN := Color("#7dd3fc")

var stats_data: Dictionary = {}
var result_data: Dictionary = {}
var arena_ref = null
var f_head: Font
var f_body: Font
var _t: float = 0.0
var _confetti: Array = []


func setup(stats: Dictionary, result: Dictionary, arena_node = null) -> void:
	stats_data = stats.duplicate(true)
	result_data = result.duplicate(true)
	arena_ref = arena_node
	position = Vector2.ZERO
	size = Vector2(1920, 1080)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	f_head = load("res://assets/fonts/LilitaOne-Regular.ttf")
	f_body = load("res://assets/fonts/Nunito-Variable.ttf")
	set_process(true)
	_build()


func _style(bg: Color, border: Color = Color.TRANSPARENT, bw: int = 0, r: int = 20, shadow: bool = false) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(r)
	if shadow:
		sb.shadow_color = Color(0, 0, 0, 0.4)
		sb.shadow_size = 12
		sb.shadow_offset = Vector2(0, 6)
	return sb


func _panel(parent: Node, pos: Vector2, sz: Vector2, bg: Color = C_PANEL, border: Color = Color("#6d54a8"), r: int = 24, bw: int = 2) -> Panel:
	var p := Panel.new()
	p.position = pos
	p.size = sz
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_theme_stylebox_override("panel", _style(bg, border, bw, r, true))
	parent.add_child(p)
	return p


func _lbl(parent: Node, text: String, pos: Vector2, sz: Vector2, heading: bool, fs: int, color: Color, align: int = HORIZONTAL_ALIGNMENT_LEFT, outline: int = 0, wrap: bool = false) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = align
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_font_override("font", f_head if heading else f_body)
	l.add_theme_font_size_override("font_size", fs)
	l.add_theme_color_override("font_color", color)
	if outline > 0:
		l.add_theme_constant_override("outline_size", outline)
		l.add_theme_color_override("font_outline_color", Color(0.05, 0.03, 0.09, 1.0))
	parent.add_child(l)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	l.position = pos
	l.size = sz
	if wrap:
		# Work around Godot 4.8's first-layout Label growth: re-apply the intended width after layout settles.
		l.set_deferred("size", sz)
	return l


func _texture(parent: Node, ref: String, pos: Vector2, sz: Vector2, color: Color = Color.WHITE) -> TextureRect:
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


func _button(parent: Node, text: String, pos: Vector2, sz: Vector2, accent: Color, primary: bool, fsize: int) -> Button:
	var b := Button.new()
	b.text = text
	b.position = pos
	b.size = sz
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", f_head)
	b.add_theme_font_size_override("font_size", fsize)
	var base_bg := accent.darkened(0.42) if primary else Color("#201835")
	b.add_theme_stylebox_override("normal", _style(base_bg, accent, 2, 18, true))
	b.add_theme_stylebox_override("hover", _style(base_bg.lightened(0.14), accent.lightened(0.35), 3, 18, true))
	b.add_theme_stylebox_override("pressed", _style(base_bg.darkened(0.18), accent, 2, 18, false))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.add_theme_color_override("font_color", Color.WHITE if primary else C_TEXT)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", C_GOLD_LIGHT)
	parent.add_child(b)
	return b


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
	if n >= 1000:
		return "%.1fK" % (float(n) / 1000.0)
	return str(n)


func _build() -> void:
	var backdrop := Control.new()
	backdrop.position = Vector2.ZERO
	backdrop.size = Vector2(1920, 1080)
	backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(backdrop)
	var bg := ColorRect.new()
	bg.position = Vector2.ZERO
	bg.size = Vector2(1920, 1080)
	bg.color = C_BG
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	backdrop.add_child(bg)
	# layered glow blobs for a celebratory sunrise
	_texture(backdrop, "res://assets/textures/fx_glow.png", Vector2(980, 120), Vector2(1500, 900), Color(0.56, 0.36, 0.96, 0.42))
	_texture(backdrop, "res://assets/textures/fx_glow.png", Vector2(-180, 520), Vector2(1100, 900), Color(0.96, 0.62, 0.24, 0.22))
	_texture(backdrop, "res://assets/textures/fx_glow.png", Vector2(1120, 620), Vector2(1000, 800), Color(0.96, 0.42, 0.3, 0.2))
	# decorative frame lines
	for i in 3:
		var strip := ColorRect.new()
		strip.position = Vector2(0, 0 + i * 8)
		strip.size = Vector2(1920, 8 - i * 2)
		strip.color = [Color(0.42, 0.28, 0.72, 0.9), Color(0.58, 0.38, 0.9, 0.8), Color(0.96, 0.7, 0.28, 0.9)][i]
		strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(strip)

	# header
	var tier := GameManager.ng_plus_level
	_lbl(self, "0xTREAM  ·  NG+%d CAMPAIGN COMPLETE" % tier, Vector2(0, 34), Vector2(1920, 34), true, 26, C_GOLD, HORIZONTAL_ALIGNMENT_CENTER, 4)
	_lbl(self, "THE CASTLE IS SPOTLESS", Vector2(0, 68), Vector2(1920, 104), true, 88, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, 14)
	var ending_line := "The Demon CEO has been terminated. The janitor got the credit. Chat got the clip."
	if bool(result_data.get("new_ng_plus_unlock", false)):
		ending_line = "NG+%d UNLOCKED! The Demon CEO is back on the schedule." % int(result_data.get("ng_plus_unlocked", tier + 1))
	_lbl(self, ending_line, Vector2(0, 174), Vector2(1920, 40), false, 25, C_TEXT, HORIZONTAL_ALIGNMENT_CENTER)

	# left: final performance review
	var left := _panel(self, Vector2(120, 232), Vector2(850, 620), C_PANEL, Color("#6d54a8"), 26, 3)
	_lbl(left, "FINAL PERFORMANCE REVIEW", Vector2(34, 22), Vector2(600, 40), true, 32, C_GOLD_LIGHT)
	_lbl(left, "Employee of the month (posthumously)", Vector2(400, 28), Vector2(416, 30), false, 17, C_MUTED, HORIZONTAL_ALIGNMENT_RIGHT)
	var stats_list := [
		["TOTAL SHIFT TIME", _fmt_time(float(stats_data.get("clear_time", 0.0))), C_TEXT],
		["MESSES CLEANED", _fmt_num(int(stats_data.get("messes_cleaned", 0))), C_GREEN],
		["ENEMIES MOPPED", _fmt_num(int(stats_data.get("enemies_killed", 0))), C_PURPLE],
		["ELITES SURVIVED", str(int(stats_data.get("elites_killed", 0))), C_GOLD_LIGHT],
		["GOLD EARNED", _fmt_num(int(stats_data.get("gold", 0))), C_GOLD_LIGHT],
		["PEAK VIEWERS", _fmt_viewers(int(stats_data.get("peak_viewers", 0))), C_CYAN],
		["ROOMS CLEARED", "7 / 7", C_GREEN],
		["DAMAGE TAKEN", _fmt_num(int(round(float(stats_data.get("damage_taken", 0.0))))), Color("#fca5a5")],
	]
	for i in stats_list.size():
		var col := i % 2
		var row := i / 2
		var tile := _panel(left, Vector2(30 + col * 402, 82 + row * 112), Vector2(386, 98), Color(0.115, 0.09, 0.195, 0.95), Color("#463568"), 16, 2)
		tile.add_theme_stylebox_override("panel", _style(Color(0.115, 0.09, 0.195, 0.95), Color("#463568"), 2, 16, false))
		_lbl(tile, stats_list[i][0], Vector2(20, 12), Vector2(346, 26), true, 17, C_MUTED)
		_lbl(tile, str(stats_list[i][1]), Vector2(20, 36), Vector2(346, 52), true, 38, stats_list[i][2])
	# footer line inside left panel
	var perfect_txt := "Spotless bonus earned on at least one room. The mop remembers."
	if int(stats_data.get("bosses_defeated", 0)) >= 7:
		perfect_txt = "All seven bosses mopped. Chat has filed a formal complaint."
	var oc_total: int = GameManager.get_total_overclock_ranks()
	if oc_total > 0:
		perfect_txt += "  ·  Overclock ranks %d/%d" % [oc_total, GameData.PERKS.size() * GameManager.MAX_OVERCLOCK_RANK]
	_lbl(left, perfect_txt, Vector2(34, 548), Vector2(782, 34), false, 20, C_GOLD_LIGHT, HORIZONTAL_ALIGNMENT_CENTER, 0, true)

	# right: credits + stamp
	var right := _panel(self, Vector2(1000, 232), Vector2(800, 620), C_PANEL, Color("#6d54a8"), 26, 3)
	_lbl(right, "CLOSING CREDITS", Vector2(34, 22), Vector2(500, 40), true, 32, C_GOLD_LIGHT)
	_lbl(right, "A 0xTREAM PRODUCTION", Vector2(440, 28), Vector2(326, 30), true, 18, C_PURPLE, HORIZONTAL_ALIGNMENT_RIGHT)
	# portrait badge + boss stamp
	_texture(right, "res://assets/ui/portrait_janitor.png", Vector2(34, 82), Vector2(150, 150))
	_texture(right, "res://assets/sprites/boss_ceo.png", Vector2(596, 68), Vector2(170, 170), Color(1, 1, 1, 0.95))
	# red stamp box
	var stamp := _panel(right, Vector2(572, 200), Vector2(196, 44), Color(0.55, 0.1, 0.14, 0.9), Color("#ff8a8a"), 8, 2)
	stamp.rotation_degrees = -7
	_lbl(stamp, "TERMINATED", Vector2(0, -2), Vector2(196, 44), true, 24, Color("#ffe1dd"), HORIZONTAL_ALIGNMENT_CENTER)
	_lbl(right, "Farouk \"0xChikovski\" Shehab", Vector2(204, 80), Vector2(380, 38), true, 29, C_TEXT)
	_lbl(right, "Gameplay, architecture & engineering", Vector2(204, 116), Vector2(380, 28), false, 19, C_MUTED)
	_lbl(right, "Walid \"Diesel\" Shehab", Vector2(204, 156), Vector2(380, 38), true, 29, C_TEXT)
	_lbl(right, "Art, content & the war on green screens", Vector2(204, 192), Vector2(380, 28), false, 19, C_MUTED)
	var sep := ColorRect.new()
	sep.position = Vector2(34, 264)
	sep.size = Vector2(732, 2)
	sep.color = Color(0.36, 0.28, 0.54, 0.7)
	sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	right.add_child(sep)
	var credits := [
		["THE JANITOR", "You. Underpaid, over-caffeinated, armed with a glowing mop."],
		["THE CHAT", "Simulated, chaotic, and absolutely not sorry. No real Twitch accounts were harmed."],
		["THE TOOLS", "Built with Godot 4.8, procedural Python/Pillow art pipelines, and AI coding assistance."],
		["AI DISCLOSURE", "Art, code, writing and audio were created with generative / AI-assisted tools for Asmongold's AI Game Jam 2027."],
		["DEDICATION", "To everyone who has ever been told 'the floor is lava' by a live audience."],
	]
	var y := 282
	for i in credits.size():
		_lbl(right, credits[i][0], Vector2(34, y), Vector2(170, 28), true, 19, C_GOLD_LIGHT)
		var body := _lbl(right, credits[i][1], Vector2(210, y), Vector2(556, 56), false, 18, C_TEXT, HORIZONTAL_ALIGNMENT_LEFT, 0, true)
		y += 62 if i < 4 else 56
	# buttons
	var b_again := _button(self, "ENTER 0xTREAM INFINITE", Vector2(360, 906), Vector2(560, 92), Color("#f5b53b"), true, 36)
	b_again.pressed.connect(func(): AudioManager.play_sfx("click", 1.0, -5.0, 0.03); play_again.emit())
	var b_menu := _button(self, "MAIN MENU", Vector2(960, 906), Vector2(400, 92), Color("#8b5cf6"), false, 32)
	b_menu.pressed.connect(func(): AudioManager.play_sfx("click", 1.0, -5.0, 0.03); go_menu.emit())
	_lbl(self, "Seven rooms. One mop. Zero dignity.  ·  Mode 8 awaits.", Vector2(0, 1014), Vector2(1920, 30), false, 19, C_MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	_lbl(self, "Built for Asmongold's AI Game Jam 2027", Vector2(0, 1042), Vector2(1920, 24), false, 15, Color(0.7, 0.64, 0.84, 0.55), HORIZONTAL_ALIGNMENT_CENTER)

	# celebratory confetti / embers
	var rng := RandomNumberGenerator.new()
	rng.seed = 2027
	var colors := [C_GOLD_LIGHT, C_GOLD, C_PURPLE, C_CYAN, Color("#f472b6"), C_GREEN]
	for i in 56:
		var c := ColorRect.new()
		var s := rng.randf_range(6.0, 13.0)
		c.size = Vector2(s, s * rng.randf_range(0.8, 2.0))
		c.position = Vector2(rng.randf_range(0, 1920), rng.randf_range(-300, 1080))
		c.color = colors[i % colors.size()]
		c.color.a = 0.65
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
		backdrop.add_child(c)
		_confetti.append({"node": c, "speed": rng.randf_range(40.0, 130.0), "drift": rng.randf_range(-30.0, 30.0), "phase": rng.randf_range(0.0, TAU), "base_x": c.position.x})
	# ensure confetti is behind panels? put at back: move to index 0? Confetti is currently on top; lower alpha keeps it festive.
	modulate.a = 0.0


func _process(delta: float) -> void:
	_t += delta
	modulate.a = clampf(_t / 0.35, 0.0, 1.0)
	for c in _confetti:
		var n: ColorRect = c["node"]
		n.position.y += float(c["speed"]) * delta
		n.position.x = float(c["base_x"]) + sin(_t * 1.2 + float(c["phase"])) * 26.0
		if n.position.y > 1100.0:
			n.position.y = -30.0
