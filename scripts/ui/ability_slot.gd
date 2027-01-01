class_name AbilitySlot
extends Control
## Square ability button with cooldown overlay, keycap, charges and glossy border.

var icon_tex: Texture2D
var key_text: String = "Q"
var accent: Color = Color("#a78bfa")
var cooldown_left: float = 0.0
var cooldown_total: float = 1.0
var charges: int = 1
var max_charges: int = 1
var show_charges: bool = false
var ready_glow: float = 0.0
var heading_font: Font
var body_font: Font
var _last_frac: float = -1.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func set_state(cd_left: float, cd_total: float, cur_charges: int = 1, max_ch: int = 1, is_charge_ability: bool = false) -> void:
	cooldown_left = maxf(0.0, cd_left)
	cooldown_total = maxf(0.01, cd_total)
	charges = cur_charges
	max_charges = max_ch
	show_charges = is_charge_ability
	var frac := clampf(cooldown_left / cooldown_total, 0.0, 1.0) if not is_charge_ability or cur_charges <= 0 else clampf(cd_left / cd_total, 0.0, 1.0) if cd_left > 0.0 else 0.0
	# For charge abilities the overlay only appears while recharging with zero charges.
	queue_redraw()


func _draw() -> void:
	var w := size.x
	var h := size.y
	var r := 20
	var available := true
	var frac := clampf(cooldown_left / cooldown_total, 0.0, 1.0)
	if show_charges:
		if charges > 0:
			frac = 0.0
		else:
			frac = clampf(cooldown_left / cooldown_total, 0.0, 1.0)
			available = false
	else:
		available = cooldown_left <= 0.001
	# drop shadow
	var shadow := StyleBoxFlat.new()
	shadow.bg_color = Color(0.02, 0.01, 0.05, 0.55)
	shadow.set_corner_radius_all(r + 2)
	draw_style_box(shadow, Rect2(-2, 3, w + 4, h + 4))
	# body
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color("#161127") if available else Color("#100c1c")
	bg.border_color = accent if available else accent.darkened(0.35)
	bg.set_border_width_all(3)
	bg.set_corner_radius_all(r)
	draw_style_box(bg, Rect2(0, 0, w, h))
	# inner glow line
	if available:
		var inner := StyleBoxFlat.new()
		inner.bg_color = Color(accent.r, accent.g, accent.b, 0.16)
		inner.set_corner_radius_all(r - 5)
		draw_style_box(inner, Rect2(6, 6, w - 12, h - 12))
	# icon
	if icon_tex:
		var isz := 70.0
		var ix := (w - isz) * 0.5
		var iy := (h - isz) * 0.5 - 3.0
		var mod := Color(1, 1, 1, 1.0 if available else 0.46)
		draw_texture_rect(icon_tex, Rect2(ix, iy, isz, isz), false, mod)
	# cooldown overlay fill from bottom (remaining)
	if frac > 0.002:
		var overlay := StyleBoxFlat.new()
		overlay.bg_color = Color(0.03, 0.02, 0.07, 0.72)
		overlay.set_corner_radius_all(r - 3)
		var oh := (h - 6.0) * frac
		draw_style_box(overlay, Rect2(3, h - 3 - oh, w - 6, oh))
		if cooldown_left > 0.05:
			var txt := ("%.1f" % cooldown_left) if cooldown_left < 3.0 else str(int(ceil(cooldown_left)))
			if heading_font:
				var fs := 30
				var ts := heading_font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs)
				draw_string_outline(heading_font, Vector2((w - ts.x) * 0.5, (h + ts.y * 0.62) * 0.5), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 8, Color(0.04, 0.02, 0.09, 0.95))
				draw_string(heading_font, Vector2((w - ts.x) * 0.5, (h + ts.y * 0.62) * 0.5), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(1, 1, 1, 0.96))
	# keycap
	if body_font:
		var kfs := 17
		var ksz := body_font.get_string_size(key_text, HORIZONTAL_ALIGNMENT_LEFT, -1, kfs)
		var kw := maxf(30.0, ksz.x + 16.0)
		var kh := 25.0
		var kp := StyleBoxFlat.new()
		kp.bg_color = Color("#f7f0e2")
		kp.border_color = Color("#20172f")
		kp.set_border_width_all(2)
		kp.border_width_bottom = 4
		kp.set_corner_radius_all(7)
		draw_style_box(kp, Rect2(w - kw - 5.0, h - kh - 5.0, kw, kh))
		draw_string(body_font, Vector2(w - kw - 5.0 + (kw - ksz.x) * 0.5, h - kh - 5.0 + 17.5), key_text, HORIZONTAL_ALIGNMENT_LEFT, -1, kfs, Color("#1b1428"))
	# charge pips
	if show_charges and max_charges > 0:
		var pip_size := 12.0
		for i in max_charges:
			var filled: bool = i < charges
			var cx := 15.0 + i * (pip_size + 4.0)
			var cy := 17.0
			var pc := accent if filled else Color(0.25, 0.2, 0.36, 0.95)
			draw_circle(Vector2(cx, cy), pip_size * 0.45, pc)
			draw_arc(Vector2(cx, cy), pip_size * 0.45, 0, TAU, 16, Color("#120d20"), 2.5, true)
