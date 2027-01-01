class_name GradientBar
extends Control
## Rounded, glossy progress bar used across the HUD.

var value: float = 1.0
var max_value: float = 1.0
var fill_color: Color = Color("#ef4444")
var fill_color_b: Color = Color("#f59e0b")
var bg_color: Color = Color("#120e20")
var border_color: Color = Color("#4b3a6e")
var gloss: bool = true
var radius: int = 8
var border_width: int = 2
var _shown: float = 1.0
var smooth: bool = false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_process(smooth)


func set_colors(a: Color, b: Color = Color(0, 0, 0, 0)) -> void:
	fill_color = a
	fill_color_b = b if b.a > 0.0 else a
	queue_redraw()


func set_values(v: float, m: float) -> void:
	value = v
	max_value = maxf(0.0001, m)
	if not smooth:
		_shown = clampf(value / max_value, 0.0, 1.0)
	queue_redraw()


func _process(delta: float) -> void:
	var target := clampf(value / max_value, 0.0, 1.0)
	_shown = lerpf(_shown, target, clampf(delta * 14.0, 0.0, 1.0))
	queue_redraw()


func _draw() -> void:
	var w := size.x
	var h := size.y
	if w <= 0.0 or h <= 0.0:
		return
	var bg := StyleBoxFlat.new()
	bg.bg_color = bg_color
	bg.border_color = border_color
	bg.set_border_width_all(border_width)
	bg.set_corner_radius_all(radius)
	bg.shadow_color = Color(0, 0, 0, 0.28)
	bg.shadow_size = 3
	bg.shadow_offset = Vector2(0, 2)
	draw_style_box(bg, Rect2(0, 0, w, h))
	var frac := clampf(_shown, 0.0, 1.0)
	if frac > 0.002:
		var inset := float(border_width) + 1.0
		var fw := maxf(float(radius) * 1.2, (w - inset * 2.0) * frac)
		var fh := h - inset * 2.0
		var fill := StyleBoxFlat.new()
		fill.bg_color = fill_color.lerp(fill_color_b, 0.25 if fill_color_b == fill_color else 0.55)
		fill.set_corner_radius_all(maxi(1, radius - border_width))
		draw_style_box(fill, Rect2(inset, inset, fw, fh))
		# bottom shade for depth
		var shade := StyleBoxFlat.new()
		shade.bg_color = Color(0, 0, 0, 0.18)
		shade.set_corner_radius_all(maxi(1, radius - border_width))
		draw_style_box(shade, Rect2(inset, inset + fh * 0.55, fw, fh * 0.45))
		# re-draw fill's bottom left rounded ideally; shade is clipped roughly by same width
		if gloss and fh >= 10.0:
			var gl := StyleBoxFlat.new()
			gl.bg_color = Color(255, 255, 255, 0.24)
			gl.set_corner_radius_all(maxi(1, radius - 3))
			draw_style_box(gl, Rect2(inset + 3.0, inset + 2.0, maxf(2.0, fw - 6.0), maxf(2.0, fh * 0.32)))
		# end cap accent
		if frac < 0.995 and fw > 10.0:
			var cap := StyleBoxFlat.new()
			cap.bg_color = Color(1, 1, 1, 0.18)
			cap.set_corner_radius_all(3)
			draw_style_box(cap, Rect2(inset + fw - 5.0, inset + 2.0, 3.0, fh - 4.0))
