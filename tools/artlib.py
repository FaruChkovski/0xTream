"""Shared drawing helpers for 0xtream's generated concept sprites and UI art."""
from __future__ import annotations

import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SPRITES = ROOT / "assets" / "sprites"
TEXTURES = ROOT / "assets" / "textures"
UI = ROOT / "assets" / "ui"

W = 1024
H = 1024
INK = (27, 18, 38, 255)
INK_SOFT = (42, 30, 58, 255)
WHITE = (255, 255, 255, 255)
GOLD = (245, 158, 11, 255)
GOLD_LIGHT = (253, 224, 71, 255)
GOLD_DARK = (180, 100, 10, 255)
PURPLE = (139, 92, 246, 255)
PURPLE_LIGHT = (196, 181, 253, 255)
PURPLE_DARK = (91, 46, 168, 255)
PINK = (244, 114, 182, 255)
RED = (239, 68, 68, 255)
RED_DARK = (153, 27, 27, 255)
ORANGE = (249, 115, 22, 255)
GREEN = (74, 222, 128, 255)
LIME = (163, 230, 53, 255)
TEAL = (45, 212, 191, 255)
CYAN = (103, 232, 249, 255)
BLUE = (96, 165, 250, 255)
BROWN = (146, 94, 56, 255)
BROWN_DARK = (92, 58, 38, 255)
WOOD = (120, 76, 48, 255)
WOOD_DARK = (72, 44, 30, 255)
SKIN = (242, 180, 138, 255)
SKIN_DARK = (205, 138, 104, 255)
BONE = (235, 222, 190, 255)
BONE_DARK = (178, 160, 124, 255)
STEEL = (165, 176, 196, 255)
STEEL_LIGHT = (219, 228, 240, 255)
STEEL_DARK = (96, 108, 134, 255)


def rgba(c, a=255):
    if len(c) == 4:
        return c
    return (int(c[0]), int(c[1]), int(c[2]), int(a))


def lighten(c, amount=0.25):
    c = rgba(c)
    return (min(255, int(c[0] + (255 - c[0]) * amount)), min(255, int(c[1] + (255 - c[1]) * amount)), min(255, int(c[2] + (255 - c[2]) * amount)), c[3])


def darken(c, amount=0.25):
    c = rgba(c)
    return (max(0, int(c[0] * (1 - amount))), max(0, int(c[1] * (1 - amount))), max(0, int(c[2] * (1 - amount))), c[3])


def mix(c1, c2, t=0.5):
    c1, c2 = rgba(c1), rgba(c2)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)) + (255,)


def new(w=W, h=H, color=(0, 0, 0, 0)):
    return Image.new("RGBA", (w, h), color)


def dctx(img):
    return ImageDraw.Draw(img, "RGBA")


def smooth_closed(points, samples=12):
    pts = [(float(x), float(y)) for x, y in points]
    n = len(pts)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def ell(d, box, fill, outline=INK, w=14):
    d.ellipse([int(v) for v in box], fill=rgba(fill), outline=rgba(outline) if outline else None, width=w)


def rr(d, box, radius, fill, outline=INK, w=14):
    d.rounded_rectangle([int(v) for v in box], radius=int(radius), fill=rgba(fill), outline=rgba(outline) if outline else None, width=w)


def rect(d, box, fill, outline=INK, w=14):
    d.rectangle([int(v) for v in box], fill=rgba(fill), outline=rgba(outline) if outline else None, width=w)


def poly(d, pts, fill, outline=INK, w=14):
    pts = [(int(x), int(y)) for x, y in pts]
    d.polygon(pts, fill=rgba(fill))
    if outline:
        d.line(pts + [pts[0]], fill=rgba(outline), width=w, joint="curve")


def blob(d, pts, fill, outline=INK, w=14, samples=12, close=True):
    sp = smooth_closed(pts, samples)
    ipts = [(int(x), int(y)) for x, y in sp]
    d.polygon(ipts, fill=rgba(fill))
    if outline:
        d.line(ipts + ([ipts[0]] if close else []), fill=rgba(outline), width=w, joint="curve")


def arc(d, box, start, end, fill, width=12):
    d.arc([int(v) for v in box], start=start, end=end, fill=rgba(fill), width=width)


def ln(d, pts, fill, width=14, caps=True):
    pts = [(int(x), int(y)) for x, y in pts]
    d.line(pts, fill=rgba(fill), width=width, joint="curve")
    if caps:
        for x, y in (pts[0], pts[-1]):
            r = width / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(fill))


def outlined_ln(d, pts, fill, width=14, outline=INK, ow=12):
    ln(d, pts, outline, width + ow * 2)
    ln(d, pts, fill, width)


def glow_layer(size, draw_fn, blur=34):
    """Create additive-looking glow: draw opaque shape on black, blur, return RGB to screen-blend."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer, "RGBA")
    draw_fn(ld)
    return layer.filter(ImageFilter.GaussianBlur(blur))


def screen_add(base, glow, alpha=1.0):
    """Add a glow layer over base (premultiplied style additive on RGBA)."""
    g = glow.copy()
    if alpha != 1.0:
        r, gg, b, a = g.split()
        a = a.point(lambda v: int(v * alpha))
        g.putalpha(a)
    return Image.alpha_composite(base, g)


def sparkle(d, cx, cy, r, fill=GOLD_LIGHT, outline=None, rot=0.0, points=4, inner=0.36):
    pts = []
    for i in range(points * 2):
        ang = rot + math.pi * i / points - math.pi / 2
        rad = r if i % 2 == 0 else r * inner
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    poly(d, pts, fill, outline=outline, w=max(4, int(r * 0.12)))


def star5(cx, cy, r_out, r_in, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        ang = rot + i * math.pi / 5
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def heart_shape(cx, cy, s):
    pts = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s / 16, cy + y * s / 16))
    return pts


def eyes(d, x1, x2, y, r=34, ry=None, pupil=(35, 22, 48, 255), mood="angry", look=(0, 0), white=WHITE, outline=INK, w=10, lid=None):
    ry = ry or r
    for i, x in enumerate((x1, x2)):
        ell(d, (x - r, y - ry, x + r, y + ry), white, outline, w)
        pr = r * 0.52
        px = x + look[0] * r * 0.25
        py = y + look[1] * ry * 0.25
        ell(d, (px - pr, py - pr * 1.05, px + pr, py + pr * 1.05), pupil, None)
        ell(d, (px - pr * 0.45, py - pr * 0.7, px - pr * 0.05, py - pr * 0.25), WHITE, None)
        if mood == "angry":
            sign = 1 if i == 0 else -1
            ln(d, [(x - sign * r * 1.15, y - ry * 1.35), (x + sign * r * 0.95, y - ry * 0.65)], outline, 13)
        elif mood == "tired":
            sign = 1 if i == 0 else -1
            # heavy upper eyelid
            lid_col = lid or SKIN_DARK
            d.chord((x - r, y - ry, x + r, y + ry), 180, 360, fill=rgba(lid_col), outline=rgba(outline), width=w)
            ln(d, [(x - r, y - ry * 0.1), (x + r, y - ry * 0.1)], outline, 10)
            sign = 1 if i == 0 else -1
            ln(d, [(x - sign * r, y - ry * 1.2), (x + sign * r * 0.9, y - ry * 1.45)], outline, 9)


def mouth(d, cx, cy, w=90, style="grin", fill=(60, 20, 40, 255), teeth=True, outline=INK, lw=10):
    if style == "grin":
        arc(d, (cx - w, cy - w * 0.5, cx + w, cy + w * 0.85), 15, 165, outline, lw + 8)
        arc(d, (cx - w, cy - w * 0.5, cx + w, cy + w * 0.85), 15, 165, fill, lw)
        if teeth:
            for tx in (-w * 0.4, 0, w * 0.4):
                poly(d, [(cx + tx - w * 0.12, cy + w * 0.2), (cx + tx + w * 0.12, cy + w * 0.2), (cx + tx, cy + w * 0.48)], WHITE, None)
    elif style == "fang":
        pts = [(cx - w, cy - w * 0.25), (cx + w, cy - w * 0.25), (cx + w * 0.55, cy + w * 0.5), (cx, cy + w * 0.3), (cx - w * 0.55, cy + w * 0.5)]
        blob(d, pts, fill, outline, lw, samples=6)
        for tx, s in ((-w * 0.55, 0.28), (w * 0.55, 0.28), (0, 0.18)):
            poly(d, [(cx + tx - w * 0.13, cy - w * 0.22), (cx + tx + w * 0.13, cy - w * 0.22), (cx + tx, cy - w * 0.22 + w * s * 1.6)], WHITE, None)
    elif style == "o":
        ell(d, (cx - w * 0.45, cy - w * 0.45, cx + w * 0.45, cy + w * 0.55), fill, outline, lw)
    elif style == "frown":
        arc(d, (cx - w, cy - w * 0.2, cx + w, cy + w * 1.1), 200, 340, outline, lw)


def teeth(d, box, n=6, fill=WHITE, outline=INK, w=8):
    x0, y0, x1, y1 = box
    step = (x1 - x0) / n
    for i in range(n):
        xa = x0 + i * step
        xb = xa + step
        poly(d, [(xa, y0), (xb, y0), ((xa + xb) / 2, y1)], fill, outline, w)


def save_sprite(img, name, max_side=512, pad=14):
    bbox = img.getbbox()
    if not bbox:
        raise ValueError("empty sprite " + name)
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(img.width, x1 + pad)
    y1 = min(img.height, y1 + pad)
    crop = img.crop((x0, y0, x1, y1))
    scale = max_side / max(crop.width, crop.height)
    if scale < 1:
        crop = crop.resize((max(1, int(crop.width * scale)), max(1, int(crop.height * scale))), Image.LANCZOS)
    SPRITES.mkdir(parents=True, exist_ok=True)
    crop.save(SPRITES / f"{name}.png")
    return crop.size


def add_grain(img, strength=7, seed=3):
    rnd = random.Random(seed)
    px = img.load()
    w, h = img.size
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b, a = px[x, y]
            if a > 40:
                n = rnd.randint(-strength, strength)
                px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)), a)
    return img


def contact_sheet(paths, out_path, cols=6, cell=256, bg=(34, 26, 48, 255), labels=True):
    from PIL import ImageFont
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell, rows * cell), bg)
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(str(ROOT / "assets/fonts/LilitaOne-Regular.ttf"), 20)
    except Exception:
        font = ImageFont.load_default()
    for i, p in enumerate(paths):
        p = Path(p)
        im = Image.open(p).convert("RGBA")
        s = (cell - 24) / max(im.width, im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        x = (i % cols) * cell + (cell - im.width) // 2
        y = (i // cols) * cell + (cell - 30 - im.height) // 2 + 4
        # checker floor hint
        d.rectangle([(i % cols) * cell + 3, (i // cols) * cell + 3, (i % cols + 1) * cell - 4, (i // cols + 1) * cell - 4], outline=(70, 56, 96, 255), width=2)
        sheet.alpha_composite(im, (max(0, x), max(0, y)))
        if labels:
            d.text(((i % cols) * cell + 10, (i // cols + 1) * cell - 30), p.stem, fill=(240, 225, 190, 255), font=font)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path)
