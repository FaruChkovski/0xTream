"""Generates floor/wall textures, arena props, mess puddles and FX sprites."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artlib import *  # noqa
from generate_sprites import shine, soft_glow

TEX = TEXTURES
TEX.mkdir(parents=True, exist_ok=True)


def save_tex(img, name):
    img.convert("RGBA").save(TEX / f"{name}.png")


def shade(c, d):
    return (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d)), 255)


# ----------------------------------------------------------------------------
# Floors and walls
# ----------------------------------------------------------------------------

def stone_tile(name, base, mortar, rows=4, cols=4, seed=1, accent=None, accent_amt=0.22, moss=False, crack=True, rough=14, offset=True, gap=7, special=None):
    rnd = random.Random(seed)
    size = 512
    img = Image.new("RGBA", (size, size), rgba(mortar))
    d = dctx(img)
    bh = size // rows
    bw = size // cols
    for r in range(rows):
        y0 = r * bh
        off = (bw // 2) if (offset and r % 2) else 0
        for c in range(-1, cols + 1):
            x0 = c * bw + off
            w, h = bw - gap, bh - gap
            x, y = x0 + gap // 2, y0 + gap // 2
            j = rnd.randint(-rough, rough)
            col = shade(base, j)
            if rnd.random() < 0.14:
                col = shade(base, j - 14)
            if special:
                col = special(col, r, c, rnd)
            box = (x, y, x + w, y + h)
            rr(d, box, 10, col, INK, 6)
            # top-left highlight & bottom shade
            d.line((x + 10, y + 8, x + w - 10, y + 8), fill=lighten(col, 0.18), width=4)
            d.line((x + 8, y + h - 8, x + w - 8, y + h - 8), fill=darken(col, 0.25), width=6)
            # speckles
            for _ in range(6):
                px = rnd.randint(x + 12, x + w - 12)
                py = rnd.randint(y + 14, y + h - 14)
                r = rnd.randint(1, 4)
                d.ellipse((px - r, py - r, px + r, py + r), fill=lighten(col, 0.14))
            # cracks
            if crack and rnd.random() < 0.22:
                px, py = rnd.randint(x + 20, x + w - 30), rnd.randint(y + 16, y + h - 20)
                pts = [(px, py)]
                for _ in range(rnd.randint(2, 4)):
                    px += rnd.randint(-24, 26)
                    py += rnd.randint(10, 26)
                    pts.append((px, py))
                ln(d, pts, darken(col, 0.5), 5)
            # moss / accent in cracks of brick
            if accent is not None and rnd.random() < accent_amt:
                pts = []
                for _ in range(5):
                    a = rnd.uniform(0, math.tau)
                    rad = rnd.uniform(4, 15)
                    cx0 = rnd.choice((x + 16, x + w - 16))
                    cy0 = rnd.choice((y + 14, y + h - 14))
                    pts.append((cx0 + math.cos(a) * rad, cy0 + math.sin(a) * rad))
                blob(d, pts, accent, None, 0, 6)
    # per-pixel grain for painterly stones
    px = img.load()
    for _ in range(5200):
        x, y = rnd.randrange(size), rnd.randrange(size)
        r, g, b, a = px[x, y]
        n = rnd.randint(-14, 14)
        px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)), a)
    save_tex(img, name)


def wood_tile(name, base, dark, rows=8, seed=1, vertical=True, gold_nail=False):
    rnd = random.Random(seed)
    size = 512
    img = Image.new("RGBA", (size, size), rgba(dark))
    d = dctx(img)
    n = rows
    span = size // n
    for i in range(n):
        jitter = rnd.randint(-10, 10)
        col = shade(base, jitter)
        if vertical:
            box = (i * span + 3, -4, (i + 1) * span - 3, size + 4)
        else:
            box = (-4, i * span + 3, size + 4, (i + 1) * span - 3)
        d.rectangle(box, fill=col)
        # grain lines
        for k in range(7):
            if vertical:
                gx = i * span + rnd.randint(10, span - 10)
                pts = [(gx, 0)]
                for yy in range(40, size + 1, 40):
                    pts.append((gx + rnd.randint(-5, 5), yy))
                ln(d, pts, darken(col, 0.24), rnd.choice((2, 3, 4)))
            else:
                gy = i * span + rnd.randint(10, span - 10)
                pts = [(0, gy)]
                for xx in range(40, size + 1, 40):
                    pts.append((xx, gy + rnd.randint(-5, 5)))
                ln(d, pts, darken(col, 0.24), rnd.choice((2, 3, 4)))
        # plank separators
        if vertical:
            ln(d, [(i * span, 0), (i * span, size)], INK, 7)
            ln(d, [(i * span + 5, 0), (i * span + 5, size)], lighten(base, 0.16), 3)
        else:
            ln(d, [(0, i * span), (size, i * span)], INK, 7)
            ln(d, [(0, i * span + 5), (size, i * span + 5)], lighten(base, 0.16), 3)
        # nails
        if gold_nail:
            for nx in (i * span + 14, i * span + span - 14):
                for ny in (18, size - 18):
                    ell(d, (nx - 5, ny - 5, nx + 5, ny + 5), GOLD, INK, 3)
    save_tex(img, name)


def metal_tile(name, base, mortar, rows=4, cols=3, seed=1, rivets=True):
    rnd = random.Random(seed)
    size = 512
    img = Image.new("RGBA", (size, size), rgba(mortar))
    d = dctx(img)
    bh, bw = size // rows, size // cols
    for r in range(rows):
        for c in range(cols):
            j = rnd.randint(-10, 10)
            col = shade(base, j)
            x, y = c * bw + 5, r * bh + 5
            rr(d, (x, y, x + bw - 10, y + bh - 10), 10, col, INK, 7)
            d.line((x + 12, y + 10, x + bw - 24, y + 10), fill=lighten(col, 0.28), width=5)
            d.line((x + 12, y + bh - 20, x + bw - 22, y + bh - 20), fill=darken(col, 0.28), width=7)
            # diagonal brushed lines
            for k in range(3):
                sx = x + 24 + k * 40
                d.line((sx, y + 28, sx + 44, y + bh - 36), fill=darken(col, 0.14), width=3)
            if rivets:
                for rx, ry in ((x + 20, y + 20), (x + bw - 30, y + 20), (x + 20, y + bh - 30), (x + bw - 30, y + bh - 30)):
                    ell(d, (rx - 7, ry - 7, rx + 7, ry + 7), lighten(base, 0.35), INK, 4)
            if rnd.random() < 0.25:
                blob(d, [(x + bw - 110, y + 24), (x + bw - 50, y + 30), (x + bw - 36, y + 84), (x + bw - 84, y + 110), (x + bw - 128, y + 74)], (158, 92, 52, 255), None, 0, 8)
    save_tex(img, name)


def special_tiles():
    # Courtyard
    stone_tile("floor_courtyard", (96, 112, 102), (44, 48, 58), rows=4, cols=4, seed=11, accent=(86, 138, 88), accent_amt=0.36)
    stone_tile("wall_courtyard", (102, 108, 114), (42, 44, 54), rows=5, cols=3, seed=12, accent=(80, 132, 84), accent_amt=0.28, gap=8)
    # Great Hall
    stone_tile("floor_great_hall", (124, 92, 68), (60, 42, 36), rows=4, cols=4, seed=21, accent=(176, 118, 62), accent_amt=0.16, rough=9)
    wood_tile("wall_great_hall", (132, 88, 56), (66, 40, 28), rows=9, seed=22, gold_nail=True)
    # Armory
    metal_tile("floor_armory", (98, 110, 130), (44, 50, 66), rows=4, cols=4, seed=31)
    metal_tile("wall_armory", (112, 124, 146), (44, 50, 68), rows=4, cols=3, seed=32)
    # Alchemy Lab
    stone_tile("floor_alchemy_lab", (74, 102, 108), (30, 42, 56), rows=4, cols=4, seed=41, accent=(126, 194, 92), accent_amt=0.34)
    stone_tile("wall_alchemy_lab", (80, 86, 122), (32, 34, 60), rows=5, cols=3, seed=42, accent=(150, 102, 214), accent_amt=0.25, gap=8)
    # Royal Library (floor carpet + wooden shelves wall)
    carpet_tile("floor_royal_library", (74, 68, 124), (44, 38, 84), (196, 164, 86), seed=51)
    bookshelf_wall("wall_royal_library", seed=52)
    # Dungeon Cellar
    stone_tile("floor_dungeon_cellar", (80, 78, 86), (30, 28, 38), rows=4, cols=4, seed=61, accent=(72, 118, 112), accent_amt=0.26, rough=18)
    stone_tile("wall_dungeon_cellar", (86, 82, 92), (28, 26, 38), rows=5, cols=3, seed=62, accent=(64, 110, 108), accent_amt=0.22, gap=8)
    # Throne Room
    stone_tile("floor_throne_room", (90, 66, 84), (38, 28, 44), rows=4, cols=4, seed=71, accent=(206, 160, 74), accent_amt=0.22, rough=9)
    stone_tile("wall_throne_room", (108, 62, 76), (42, 28, 42), rows=5, cols=3, seed=72, accent=(214, 168, 78), accent_amt=0.22, gap=8)
    # Infinite Mode
    neon_grid("floor_infinite", (44, 32, 76), (92, 66, 164), (72, 206, 244), seed=81)
    metal_tile("wall_infinite", (64, 52, 104), (28, 22, 54), rows=4, cols=3, seed=82)
    # boss arena overlay? skip
    # Rugs / carpets overlays
    rug_tex("rug_throne_room", (150, 40, 58), (224, 174, 78), seed=91)
    rug_tex("rug_great_hall", (108, 66, 48), (218, 164, 84), seed=92)
    rug_tex("rug_infinite", (74, 46, 140), (88, 226, 248), seed=93)


def carpet_tile(name, base, dark, gold, seed=1):
    rnd = random.Random(seed)
    size = 512
    img = Image.new("RGBA", (size, size), rgba(base))
    d = dctx(img)
    # subtle woven texture
    for i in range(0, size, 8):
        d.line((0, i, size, i), fill=lighten(base, 0.07), width=2)
        d.line((i, 0, i, size), fill=darken(base, 0.12), width=2)
    # gold diamond lattice
    step = 128
    for r in range(-1, 5):
        for c in range(-1, 5):
            cx, cy = c * step + (step // 2 if r % 2 else 0), r * step
            pts = [(cx, cy - 64), (cx + 64, cy), (cx, cy + 64), (cx - 64, cy)]
            d.line(pts + [pts[0]], fill=darken(base, 0.3), width=12)
            d.line(pts + [pts[0]], fill=rgba(gold, 160), width=5)
            # center fleur
            sparkle(d, cx, cy, 17, rgba(gold, 200), None)
    # border lines per tile
    d.rectangle((0, 0, size - 1, size - 1), outline=rgba(dark, 255), width=8)
    save_tex(img, name)


def bookshelf_wall(name, seed=1):
    rnd = random.Random(seed)
    size = 512
    img = Image.new("RGBA", (size, size), (52, 34, 28, 255))
    d = dctx(img)
    shelf_h = 128
    book_cols = [(166, 58, 72), (72, 120, 174), (206, 160, 74), (104, 150, 112), (138, 90, 174), (190, 112, 72), (224, 206, 170), (78, 150, 154)]
    for row in range(4):
        y0 = row * shelf_h
        # back panel
        d.rectangle((0, y0, size, y0 + shelf_h), fill=(44, 30, 40, 255))
        x = 12
        while x < size - 10:
            w = rnd.randint(16, 34)
            h = rnd.randint(66, 98)
            col = rnd.choice(book_cols)
            if rnd.random() < 0.1:
                # gap / leaning book
                x += w + 4
                continue
            lean = rnd.choice((-1, 0, 0, 0, 1)) * 3
            top = y0 + shelf_h - 22 - h
            poly(d, [(x, y0 + shelf_h - 20), (x + lean, top), (x + w + lean, top), (x + w, y0 + shelf_h - 20)], col, INK, 5)
            # spine bands and gold title
            yy = top + 16
            while yy < y0 + shelf_h - 38:
                ln(d, [(x + 3 + lean * 0.5, yy), (x + w - 4 + lean * 0.5, yy)], rgba(GOLD, 190), 4)
                yy += 24
            if rnd.random() < 0.3:
                sparkle(d, x + w / 2 + lean * 0.5, top + h * 0.55, 7, GOLD_LIGHT, None)
            x += w + rnd.randint(2, 7)
        # shelf board
        d.rectangle((0, y0 + shelf_h - 22, size, y0 + shelf_h), fill=(98, 62, 40, 255))
        d.rectangle((0, y0 + shelf_h - 22, size, y0 + shelf_h), outline=INK, width=6)
        d.line((0, y0 + shelf_h - 16, size, y0 + shelf_h - 16), fill=(152, 100, 62, 255), width=4)
    # side posts
    for x in (0, size - 18):
        d.rectangle((x, 0, x + 18, size), fill=(82, 52, 36, 255), outline=INK, width=5)
        for y in (34, 160, 290, 420):
            ell(d, (x + 3, y, x + 15, y + 12), GOLD, INK, 3)
    save_tex(img, name)


def neon_grid(name, base, line, glow, seed=1):
    rnd = random.Random(seed)
    size = 512
    img = Image.new("RGBA", (size, size), rgba(base))
    d = dctx(img)
    step = 64
    for i in range(0, size + 1, step):
        ln(d, [(i, 0), (i, size)], rgba(glow, 210), 5)
        ln(d, [(0, i), (size, i)], rgba(glow, 210), 5)
        ln(d, [(i, 0), (i, size)], rgba(line, 90), 11)
    # diagonal shine + inner cells
    for r in range(0, size, step):
        for c in range(0, size, step):
            if (r // step + c // step) % 2 == 0:
                d.rectangle((c + 12, r + 12, c + step - 12, r + step - 12), fill=(66, 48, 110, 90))
            if rnd.random() < 0.15:
                sparkle(d, c + 32, r + 32, 11, rgba(glow, 230), None)
            if rnd.random() < 0.1:
                ln(d, [(c + 18, r + 44), (c + 46, r + 44)], rgba(line, 220), 5)
    save_tex(img, name)


def rug_tex(name, base, trim, seed=1):
    rnd = random.Random(seed)
    w, h = 1024, 256
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = dctx(img)
    rr(d, (6, 6, w - 6, h - 6), 26, base, INK, 12)
    rr(d, (28, 28, w - 28, h - 28), 14, None, trim, 10) if False else None
    d.rounded_rectangle((28, 28, w - 28, h - 28), radius=14, outline=rgba(trim), width=10)
    d.rounded_rectangle((46, 46, w - 46, h - 46), radius=10, outline=rgba(trim, 150), width=5)
    # repeating diamond pattern
    for cx in range(110, w - 80, 124):
        pts = [(cx, 88), (cx + 44, 128), (cx, 168), (cx - 44, 128)]
        d.line(pts + [pts[0]], fill=rgba(trim, 190), width=6)
        sparkle(d, cx, 128, 16, rgba(trim, 220), None)
        # side flourishes
        arc(d, (cx - 82, 96, cx - 34, 160), 250, 470, rgba(trim, 150), 5)
        arc(d, (cx + 34, 96, cx + 82, 160), 70, 290, rgba(trim, 150), 5)
    # tassels ends
    for yy in range(34, h - 30, 18):
        ln(d, [(8, yy), (0, yy + 6)], trim, 5)
        ln(d, [(w - 8, yy), (w, yy + 6)], trim, 5)
    img.save(TEX / f"{name}.png")


# ----------------------------------------------------------------------------
# Mess puddles (also reused as hazard puddles)
# ----------------------------------------------------------------------------

def mess_puddle(name, main, light, dark, seed=1, extras="bubbles", accent=None):
    rnd = random.Random(seed)
    img = new(512, 384)
    d = dctx(img)
    # main blob
    pts = [(256 + math.cos(a) * (rnd.uniform(0.82, 1.02)) * (176 + rnd.uniform(-24, 18)), 200 + math.sin(a) * (rnd.uniform(0.78, 1.0)) * (104 + rnd.uniform(-16, 12))) for a in [i * math.tau / 11 for i in range(11)]]
    blob(d, pts, main, INK, 12, 10)
    # inner darker pool
    inner = [(256 + math.cos(i * math.tau / 9) * rnd.uniform(92, 136), 204 + math.sin(i * math.tau / 9) * rnd.uniform(46, 74)) for i in range(9)]
    blob(d, inner, dark, None, 0, 10)
    blob(d, [(158, 164), (206, 134), (278, 138), (326, 162), (272, 160), (204, 176)], light, None, 0, 8)
    # droplets around
    for _ in range(7):
        a = rnd.uniform(0, math.tau)
        dist = rnd.uniform(190, 236)
        x, y = 256 + math.cos(a) * dist, 200 + math.sin(a) * dist * 0.62
        r = rnd.uniform(8, 20)
        ell(d, (x - r, y - r * 0.75, x + r, y + r * 0.75), main, INK, 8)
    if extras == "bubbles":
        for bx, by, br, col in ((170, 196, 20, light), (300, 250, 15, light), (366, 178, 12, accent or light), (224, 142, 11, light)):
            ell(d, (bx - br, by - br, bx + br, by + br), col, INK, 7)
            arc(d, (bx - br * 0.6, by - br * 0.6, bx + br * 0.6, by + br * 0.6), 190, 290, WHITE, 4)
    elif extras == "coins":
        for cx, cy, r in ((152, 192, 26), (328, 252, 22), (372, 164, 18), (242, 130, 16)):
            ell(d, (cx - r, cy - r, cx + r, cy + r), GOLD, INK, 8)
            ell(d, (cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55), GOLD_LIGHT, INK, 5)
    elif extras == "bones":
        for bx, by, rot in ((150, 210, -18), (340, 176, 24)):
            ln(d, [(bx - 26, by), (bx + 26, by)], INK, 24)
            ln(d, [(bx - 26, by), (bx + 26, by)], BONE, 12)
            ell(d, (bx - 36, by - 12, bx - 20, by + 4), BONE, INK, 6)
            ell(d, (bx + 22, by - 10, bx + 38, by + 6), BONE, INK, 6)
    elif extras == "glints":
        for sx, sy, sr in ((170, 166, 18), (336, 172, 13), (256, 264, 14), (380, 228, 10)):
            sparkle(d, sx, sy, sr, accent or GOLD_LIGHT, INK_SOFT if sr > 12 else None)
    elif extras == "shine":
        for ln_pts in ([(142, 188), (234, 158)], [(292, 178), (364, 164)], [(218, 252), (290, 246)]):
            ln(d, ln_pts, light, 9)
            ln(d, [(ln_pts[0][0] + 22, ln_pts[0][1] - 4), (ln_pts[1][0] - 12, ln_pts[1][1] - 2)], accent or light, 5)
    img.save(TEX / f"{name}.png")


def build_messes():
    mess_puddle("mess_mud", (134, 92, 58), (202, 152, 96), (92, 60, 40), 101, "bones")
    mess_puddle("mess_grease", (178, 120, 54), (250, 206, 112), (112, 70, 32), 102, "glints")
    mess_puddle("mess_oil", (54, 42, 92), (110, 208, 238), (28, 20, 54), 103, "shine", (196, 130, 250, 255))
    mess_puddle("mess_acid", (116, 190, 62), (212, 248, 134), (68, 130, 44), 104, "bubbles", (196, 130, 250, 255))
    mess_puddle("mess_ink", (68, 62, 146), (160, 150, 250), (36, 32, 88), 105, "shine", (103, 232, 249, 255))
    mess_puddle("mess_slime", (72, 162, 98), (176, 232, 150), (44, 104, 68), 106, "bubbles")
    mess_puddle("mess_gold", (212, 152, 42), (255, 230, 132), (140, 88, 22), 107, "coins")
    # hazard versions
    mess_puddle("hazard_lava", (210, 72, 42), (255, 190, 70), (128, 36, 32), 108, "glints", (255, 226, 140, 255))
    mess_puddle("hazard_dust", (128, 128, 170), (196, 196, 232), (92, 92, 136), 109, "glints", (222, 222, 255, 255))


# ----------------------------------------------------------------------------
# FX textures
# ----------------------------------------------------------------------------

def radial_tex(name, size, inner, outer, power=1.0, light=False):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    c = size / 2
    for y in range(size):
        for x in range(size):
            dist = math.hypot(x - c, y - c) / c
            t = max(0.0, 1.0 - dist)
            a = (t ** power) * outer[3]
            col = tuple(int(inner[i] + (outer[i] - inner[i]) * (1 - t)) for i in range(3)) + (int(a),)
            px[x, y] = col
    img.save(TEX / f"{name}.png")


def build_fx():
    radial_tex("fx_shadow", 128, (8, 4, 14, 185), (8, 4, 14, 185), 0.8)
    radial_tex("fx_glow", 128, (255, 255, 255, 255), (255, 255, 255, 0), 1.6)
    # fix shadow: radial alpha falloff needs custom
    size = 128
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    for y in range(size):
        for x in range(size):
            dist = math.hypot(x - 64, y - 64) / 64
            a = max(0.0, 1 - dist) ** 0.8
            px[x, y] = (8, 5, 14, int(190 * a))
    img.save(TEX / "fx_shadow.png")

    # ring
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    for w, alpha in ((18, 60), (10, 150), (5, 255)):
        d.ellipse((w, w, size - w, size - w), outline=(255, 255, 255, alpha), width=w)
    img.save(TEX / "fx_ring.png")

    # soft filled telegraph disc
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    px = img.load()
    for y in range(256):
        for x in range(256):
            dist = math.hypot(x - 128, y - 128) / 128
            if dist <= 1:
                a = int(120 * (0.55 + 0.45 * dist) * min(1.0, (1 - dist) * 12))
                edge = max(0.0, 1 - abs(dist - 0.94) * 16)
                a = min(255, a + int(255 * edge))
                px[x, y] = (255, 255, 255, a)
    img.save(TEX / "fx_telegraph.png")

    # slash arc
    img = new(512, 512)
    d = dctx(img)
    for i, (rad, width, col, a0, a1) in enumerate(((190, 74, (139, 92, 246, 170), -58, 68), (184, 44, (196, 181, 253, 235), -50, 60), (176, 16, (255, 255, 255, 255), -42, 48))):
        box = (256 - rad, 256 - rad, 256 + rad, 256 + rad)
        d.arc(box, start=a0, end=a1, fill=col, width=width)
    # bright leading tip
    sparkle(d, 420, 362, 30, (255, 246, 255, 255), (176, 134, 255, 255))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    img.save(TEX / "fx_slash.png")

    # soap bubble
    img = new(128, 128)
    d = dctx(img)
    ell(d, (10, 10, 118, 118), (188, 232, 255, 120), (212, 244, 255, 230), 6)
    ell(d, (22, 22, 100, 100), (255, 255, 255, 38), (255, 255, 255, 80), 3)
    arc(d, (26, 26, 86, 86), 180, 260, (255, 255, 255, 250), 8)
    ell(d, (82, 84, 100, 102), (196, 181, 253, 200), None)
    img.save(TEX / "fx_bubble.png")

    # star sparkle
    img = new(128, 128)
    d = dctx(img)
    sparkle(d, 64, 64, 52, WHITE, (255, 220, 140, 255), 0.0, 4, 0.26)
    sparkle(d, 64, 64, 26, WHITE, None, 0.0, 4, 0.3)
    img.save(TEX / "fx_spark.png")

    # flame
    img = new(128, 160)
    d = dctx(img)
    blob(d, [(64, 12), (88, 54), (106, 92), (96, 132), (64, 148), (30, 132), (20, 92), (40, 62), (52, 82), (50, 40)], (255, 144, 42, 255), (150, 54, 20, 255), 6, 8)
    blob(d, [(64, 58), (84, 96), (78, 128), (64, 138), (46, 126), (42, 98)], (255, 214, 92, 255), None, 0, 8)
    blob(d, [(62, 92), (72, 112), (64, 130), (54, 114)], (255, 248, 210, 255), None, 0, 8)
    img.save(TEX / "fx_flame.png")

    # dust cloud
    img = new(256, 160)
    d = dctx(img)
    for cx, cy, rx, ry, col in ((70, 90, 60, 44, (214, 214, 240, 150)), (128, 72, 72, 58, (238, 234, 250, 170)), (186, 92, 60, 46, (208, 208, 238, 150)), (126, 100, 90, 42, (190, 190, 226, 130))):
        ell(d, (cx - rx, cy - ry, cx + rx, cy + ry), col, None)
    img = img.filter(ImageFilter.GaussianBlur(7))
    img.save(TEX / "fx_dust.png")


# ----------------------------------------------------------------------------
# Props
# ----------------------------------------------------------------------------

def finish_prop(img, name, size=512):
    bbox = img.getbbox()
    x0, y0, x1, y1 = bbox
    pad = 12
    crop = img.crop((max(0, x0 - pad), max(0, y0 - pad), min(img.width, x1 + pad), min(img.height, y1 + pad)))
    scale = size / max(crop.width, crop.height)
    if scale < 1:
        crop = crop.resize((max(1, int(crop.width * scale)), max(1, int(crop.height * scale))), Image.LANCZOS)
    crop.save(TEX / f"{name}.png")


def prop_barrel():
    img = new(512, 640)
    d = dctx(img)
    blob(d, [(128, 196), (384, 196), (426, 440), (380, 570), (256, 596), (132, 570), (86, 440)], (142, 92, 52, 255), INK, 18, 8)
    for x0, x1 in ((168, 172), (246, 250), (330, 334)):
        ln(d, [(x0, 212), (x1, 566)], (94, 58, 36, 255), 9)
    ell(d, (122, 170, 390, 244), (170, 114, 66, 255), INK, 18)
    ell(d, (160, 190, 352, 228), (104, 64, 40, 255), INK, 10)
    for y in (288, 490):
        arc(d, (96, y - 32, 416, y + 42), 10, 170, INK, 34)
        arc(d, (96, y - 32, 416, y + 42), 10, 170, (156, 166, 186, 255), 18)
    blob(d, [(150, 258), (196, 232), (212, 300), (176, 356), (142, 330)], (196, 138, 84, 200), None)
    ell(d, (236, 380, 284, 428), GOLD, INK, 8)
    sparkle(d, 260, 404, 15, GOLD_LIGHT, None)
    finish_prop(img, "prop_barrel")


def prop_crate():
    img = new(512, 560)
    d = dctx(img)
    top = [(92, 196), (256, 138), (420, 196), (420, 470), (256, 520), (92, 470)]
    poly(d, [(92, 196), (256, 126), (420, 196), (256, 246)], (168, 112, 64, 255), INK, 18)
    for a, b in ((92, 196), (420, 196), (420, 470), (256, 520), (92, 470), (92, 196)):
        pass
    ln(d, [(92, 196), (256, 246), (420, 196)], INK, 16)
    # front faces
    poly(d, [(92, 196), (256, 246), (256, 520), (92, 470)], (132, 84, 50, 255), INK, 18)
    poly(d, [(420, 196), (256, 246), (256, 520), (420, 470)], (112, 70, 42, 255), INK, 18)
    for off in (60, 190):
        ln(d, [(92 + 8, 210 + off), (256, 260 + off)], (174, 114, 64, 255), 26)
        ln(d, [(264, 260 + off), (420, 206 + off)], (156, 98, 54, 255), 26)
    ln(d, [(110, 224), (246, 500)], (160, 102, 58, 255), 28)
    ln(d, [(252, 268), (408, 460)], (146, 90, 50, 255), 28)
    # nails
    for nx, ny in ((120, 230), (236, 470), (112, 454), (244, 500), (416, 228), (282, 492), (414, 460)):
        ell(d, (nx - 8, ny - 8, nx + 8, ny + 8), (210, 216, 230, 255), INK, 5)
    blob(d, [(326, 332), (390, 314), (404, 374), (356, 400)], GOLD, INK, 11, 6)
    finish_prop(img, "prop_crate")


def prop_pillar():
    img = new(384, 1024)
    d = dctx(img)
    stone = (150, 150, 168, 255)
    # shaft
    rr(d, (104, 128, 280, 918), 8, stone, INK, 18)
    for x in (144, 192, 240):
        ln(d, [(x, 150), (x, 900)], (98, 98, 122, 255), 12)
        ln(d, [(x - 10, 150), (x - 10, 900)], (204, 204, 224, 180), 4)
    # capital
    rr(d, (58, 56, 326, 156), 20, (184, 184, 204, 255), INK, 18)
    rr(d, (36, 20, 348, 76), 18, (160, 160, 186, 255), INK, 18)
    ell(d, (72, 84, 108, 120), GOLD, INK, 6)
    ell(d, (276, 84, 312, 120), GOLD, INK, 6)
    # base
    rr(d, (70, 892, 314, 956), 18, (178, 178, 200, 255), INK, 18)
    rr(d, (44, 940, 340, 1004), 18, (156, 156, 182, 255), INK, 18)
    # cracks / moss
    ln(d, [(166, 320), (198, 360), (182, 408)], (82, 84, 108, 255), 9)
    ln(d, [(232, 640), (206, 700)], (82, 84, 108, 255), 9)
    blob(d, [(108, 840), (152, 826), (188, 858), (156, 892), (112, 884)], (86, 140, 92, 255), None, 0, 8)
    finish_prop(img, "prop_pillar", 768)


def prop_torch():
    img = new(320, 640)
    d = dctx(img)
    # bracket
    rr(d, (128, 250, 192, 560), 16, (86, 58, 40, 255), INK, 16)
    poly(d, [(112, 560), (208, 560), (248, 632), (72, 632)], (104, 72, 48, 255), INK, 16)
    rr(d, (96, 236, 224, 292), 20, (146, 156, 178, 255), INK, 16)
    ell(d, (132, 324, 188, 382), (122, 132, 154, 255), INK, 10)
    # flame
    img2 = Image.open(TEX / "fx_flame.png").convert("RGBA")
    img.alpha_composite(img2, (70, 66))
    img = soft_glow_img(img, 160, 170, 130, 150, (255, 170, 70), 34, 100)
    finish_prop(img, "prop_torch", 512)


def soft_glow_img(img, cx, cy, rx, ry, color, blur, alpha):
    layer = new(img.width, img.height)
    d = dctx(layer)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=rgba(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(img, layer)


def prop_banner():
    img = new(384, 768)
    d = dctx(img)
    # rod
    rr(d, (24, 44, 360, 86), 18, (128, 84, 48, 255), INK, 15)
    ell(d, (8, 36, 56, 90), GOLD, INK, 12)
    ell(d, (328, 36, 376, 90), GOLD, INK, 12)
    # cloth
    cloth = [(66, 86), (318, 86), (318, 616), (256, 568), (192, 636), (128, 574), (66, 620)]
    poly(d, cloth, (88, 52, 150, 255), INK, 18)
    inner = [(92, 110), (292, 110), (292, 580), (256, 546), (192, 594), (128, 552), (92, 582)]
    poly(d, inner, (108, 64, 178, 255), None)
    # fold shading
    for fx in (132, 256):
        ln(d, [(fx, 130), (fx, 540)], (64, 36, 118, 180), 18)
    # gold trim
    ln(d, [(94, 112), (290, 112), (290, 572), (256, 544), (192, 584), (128, 550), (94, 578), (94, 112)], GOLD, 9)
    # emblem: golden mop swirl
    ell(d, (134, 200, 250, 316), GOLD, INK, 14)
    ell(d, (152, 218, 232, 298), (66, 36, 114, 255), INK, 9)
    arc(d, (168, 226, 228, 290), 20, 300, GOLD_LIGHT, 12)
    ln(d, [(196, 286), (218, 394)], INK, 26)
    ln(d, [(196, 286), (218, 394)], GOLD, 13)
    for i in range(3):
        poly(d, [(212 + i * 14, 382), (200 + i * 22, 456 - i * 8), (226 + i * 14, 396)], GOLD_LIGHT, INK, 8)
    # star
    sparkle(d, 192, 496, 24, GOLD_LIGHT, INK, 0.0, 4, 0.36)
    finish_prop(img, "prop_banner")


def prop_bookshelf():
    img = new(512, 768)
    d = dctx(img)
    rr(d, (42, 40, 470, 720), 18, (92, 58, 40, 255), INK, 20)
    d.rectangle((76, 82, 436, 674), fill=(44, 30, 42, 255), outline=INK, width=14)
    cols = [(166, 58, 72), (72, 120, 174), (206, 160, 74), (104, 150, 112), (138, 90, 174), (190, 112, 72)]
    rnd = random.Random(5)
    for row in range(3):
        y0 = 92 + row * 192
        x = 92
        while x < 414:
            w = rnd.randint(20, 38)
            h = rnd.randint(96, 144)
            col = rnd.choice(cols)
            poly(d, [(x, y0 + 166), (x, y0 + 166 - h), (x + w, y0 + 166 - h), (x + w, y0 + 166)], col, INK, 8)
            for yy in (y0 + 166 - h + 24, y0 + 166 - h + 54):
                ln(d, [(x + 4, yy), (x + w - 4, yy)], rgba(GOLD, 200), 6)
            x += w + 5
        rr(d, (66, y0 + 160, 446, y0 + 194), 8, (128, 84, 52, 255), INK, 14)
    # feet
    rr(d, (58, 706, 156, 760), 12, (84, 52, 36, 255), INK, 14)
    rr(d, (362, 706, 460, 760), 12, (84, 52, 36, 255), INK, 14)
    # skull ornament on top
    rr(d, (224, 4, 292, 66), 16, BONE, INK, 12)
    ell(d, (238, 26, 258, 46), INK, None)
    ell(d, (262, 26, 282, 46), INK, None)
    finish_prop(img, "prop_bookshelf", 640)


def prop_cauldron():
    img = new(512, 512)
    d = dctx(img)
    # legs
    for lx in (146, 256, 366):
        rr(d, (lx - 22, 400, lx + 22, 486), 14, (58, 52, 72, 255), INK, 14)
    # pot
    ell(d, (72, 208, 440, 448), (54, 48, 72, 255), INK, 20)
    rr(d, (72, 214, 440, 310), 22, (66, 58, 88, 255), None)
    # rim
    rr(d, (44, 196, 468, 270), 30, (88, 80, 110, 255), INK, 18)
    ell(d, (78, 196, 434, 262), (62, 196, 104, 255), INK, 14)
    ell(d, (116, 206, 396, 248), (158, 238, 98, 255), None)
    # bubbles
    for bx, by, br in ((150, 168, 26), (238, 126, 34), (334, 150, 24), (390, 96, 16), (196, 74, 16)):
        ell(d, (bx - br, by - br, bx + br, by + br), (148, 230, 96, 220), INK, 10)
        shine(d, bx - br * 0.3, by - br * 0.3, br * 0.3)
    img = soft_glow_img(img, 256, 186, 210, 150, (140, 230, 100), 36, 95)
    d = dctx(img)
    # skull motif
    ell(d, (202, 318, 310, 412), BONE, INK, 12)
    ell(d, (222, 344, 246, 370), INK, None)
    ell(d, (266, 344, 290, 370), INK, None)
    for tx in (230, 244, 258, 272):
        ln(d, [(tx, 394), (tx, 410)], INK, 6)
    finish_prop(img, "prop_cauldron", 512)


def prop_throne():
    img = new(512, 720)
    d = dctx(img)
    # tall back
    blob(d, [(120, 670), (120, 240), (180, 138), (256, 64), (332, 138), (392, 240), (392, 670)], (142, 40, 58, 255), INK, 20, 8)
    blob(d, [(160, 640), (160, 264), (206, 180), (256, 126), (306, 180), (352, 264), (352, 640)], (176, 54, 72, 255), INK, 14, 8)
    # gold trim crown
    for cx, cy, rot in ((256, 64, 0), (176, 120, -0.4), (336, 120, 0.4)):
        sparkle(d, cx, cy, 40, GOLD, INK, rot, 4, 0.38)
    # arms
    for x0, x1 in ((60, 140), (372, 452)):
        rr(d, (x0, 420, x1, 632), 22, (122, 36, 52, 255), INK, 18)
        ell(d, (x0 - 10, 392, x1 + 10, 454), GOLD, INK, 16)
    # seat
    rr(d, (104, 516, 408, 628), 24, (156, 46, 64, 255), INK, 18)
    # legs
    rr(d, (120, 616, 392, 676), 18, (84, 52, 38, 255), INK, 16)
    rr(d, (92, 660, 168, 708), 14, GOLD_DARK, INK, 14)
    rr(d, (344, 660, 420, 708), 14, GOLD_DARK, INK, 14)
    # emblem: mop crown on backrest
    ell(d, (204, 232, 308, 336), GOLD, INK, 14)
    ell(d, (222, 250, 290, 318), (98, 54, 164, 255), INK, 9)
    sparkle(d, 256, 284, 24, GOLD_LIGHT, None)
    finish_prop(img, "prop_throne", 640)


def prop_table():
    img = new(768, 512)
    d = dctx(img)
    # legs
    for lx in (130, 590):
        rr(d, (lx, 320, lx + 48, 468), 14, (100, 64, 42, 255), INK, 16)
    # table top
    poly(d, [(54, 252), (150, 184), (714, 184), (662, 256)], (176, 118, 70, 255), INK, 18)
    rr(d, (54, 250, 662, 332), 18, (132, 82, 50, 255), INK, 18)
    rr(d, (88, 280, 628, 322), 12, (102, 62, 40, 255), INK, 12)
    # tablecloth runner
    poly(d, [(288, 186), (590, 186), (566, 258), (244, 258)], (164, 46, 62, 255), INK, 14)
    ln(d, [(266, 240), (560, 240)], GOLD, 8)
    # food: roast turkey center, plates, goblets, candles
    ell(d, (310, 172, 560, 242), (214, 222, 236, 255), INK, 14)
    blob(d, [(358, 206), (374, 146), (434, 114), (498, 120), (536, 172), (510, 218), (410, 226)], (200, 118, 58, 255), INK, 16, 8)
    blob(d, [(398, 164), (438, 138), (478, 142), (452, 168), (414, 184)], (242, 172, 92, 200), None)
    outlined_ln(d, [(376, 194), (332, 158), (316, 122)], (244, 232, 208, 255), 18, INK, 11)
    # goblets
    for gx in (234, 624):
        rr(d, (gx - 18, 196, gx + 18, 246), 10, GOLD, INK, 12)
        ln(d, [(gx, 198), (gx, 160)], (92, 58, 38, 255), 8)
        ell(d, (gx - 20, 138, gx + 20, 174), GOLD_LIGHT, INK, 10)
    # candles
    for cx in (160, 694):
        rr(d, (cx - 14, 120, cx + 14, 214), 8, (240, 226, 196, 255), INK, 12)
        blob(d, [(cx - 8, 108), (cx, 58), (cx + 10, 106), (cx, 122)], (255, 176, 66, 255), INK, 9, 8)
        blob(d, [(cx - 1, 96), (cx + 2, 72), (cx + 6, 98)], (255, 238, 156, 255), None, 0, 6)
    # pie + bread
    ell(d, (590, 210, 684, 256), (218, 156, 78, 255), INK, 12)
    ell(d, (116, 214, 204, 260), (216, 174, 110, 255), INK, 12)
    finish_prop(img, "prop_table", 640)


def prop_weapons_rack():
    img = new(640, 640)
    d = dctx(img)
    rr(d, (68, 92, 106, 580), 14, (124, 80, 50, 255), INK, 16)
    rr(d, (534, 92, 572, 580), 14, (124, 80, 50, 255), INK, 16)
    rr(d, (68, 188, 572, 228), 14, (146, 96, 60, 255), INK, 16)
    rr(d, (68, 492, 572, 532), 14, (146, 96, 60, 255), INK, 16)
    rr(d, (100, 560, 540, 604), 14, (98, 62, 40, 255), INK, 14)
    # spear
    outlined_ln(d, [(198, 584), (168, 118)], (142, 92, 52, 255), 20, INK, 13)
    poly(d, [(168, 132), (132, 66), (180, 30), (206, 82), (196, 128)], (212, 224, 244, 255), INK, 13)
    # sword
    outlined_ln(d, [(302, 516), (286, 248)], (142, 92, 52, 255), 22, INK, 13)
    poly(d, [(286, 260), (264, 144), (296, 70), (326, 146), (312, 260)], (204, 216, 238, 255), INK, 14)
    ln(d, [(288, 226), (296, 96)], (246, 250, 255, 255), 7)
    rr(d, (256, 246, 338, 278), 12, GOLD, INK, 12)
    # axe
    outlined_ln(d, [(430, 580), (414, 140)], (132, 86, 52, 255), 22, INK, 13)
    poly(d, [(414, 168), (504, 128), (548, 200), (500, 270), (412, 244)], (192, 204, 226, 255), INK, 14)
    poly(d, [(430, 180), (486, 158), (506, 208), (486, 248), (426, 230)], (236, 242, 250, 200), None)
    # shield
    ell(d, (112, 324, 232, 444), (104, 66, 140, 255), INK, 16)
    ell(d, (132, 344, 212, 424), (136, 92, 184, 255), INK, 10)
    sparkle(d, 172, 384, 24, GOLD, INK, 0.0, 4, 0.36)
    finish_prop(img, "prop_weapons_rack", 512)


def prop_bones():
    img = new(512, 384)
    d = dctx(img)
    # bone pile
    for bx, by, rot in ((160, 276, -14), (350, 260, 16), (256, 312, 0)):
        ln(d, [(bx - 76, by - 22), (bx + 76, by + 22)], INK, 44)
        ln(d, [(bx - 76, by - 22), (bx + 76, by + 22)], BONE, 24)
        for sgn in (-1, 1):
            ell(d, (bx + sgn * 76 - 26, by + sgn * 22 - 26, bx + sgn * 76 + 26, by + sgn * 22 + 26), BONE, INK, 12)
    # skull
    ell(d, (178, 100, 322, 246), BONE, INK, 16)
    rr(d, (212, 208, 290, 274), 20, BONE, INK, 14)
    ell(d, (214, 158, 246, 194), INK, None)
    ell(d, (262, 158, 294, 194), INK, None)
    ell(d, (226, 174, 238, 188), (138, 226, 250, 255), None)
    ell(d, (270, 174, 282, 188), (138, 226, 250, 255), None)
    poly(d, [(256, 188), (244, 212), (268, 212)], INK, None)
    for tx in (228, 244, 260, 276):
        ln(d, [(tx, 226), (tx, 260)], INK, 7)
    finish_prop(img, "prop_bones", 384)


def prop_gold_pile():
    img = new(512, 384)
    d = dctx(img)
    rnd = random.Random(8)
    # chest back
    rr(d, (138, 110, 374, 268), 26, (118, 74, 44, 255), INK, 18)
    arc(d, (138, 54, 374, 200), 180, 360, (132, 84, 48, 255), 34)
    arc(d, (138, 54, 374, 200), 180, 360, INK, 50)
    arc(d, (138, 54, 374, 200), 180, 360, (132, 84, 48, 255), 28)
    rr(d, (138, 238, 374, 286), 16, GOLD_DARK, INK, 14)
    # coin pile spilling
    for _ in range(34):
        cx, cy = rnd.randint(96, 416), rnd.randint(240, 344) + int(abs(256 - 256) * 0.05)
        r = rnd.randint(16, 28)
        ell(d, (cx - r, cy - r * 0.62, cx + r, cy + r * 0.62), GOLD, INK, 8)
        ell(d, (cx - r * 0.52, cy - r * 0.32, cx + r * 0.52, cy + r * 0.32), GOLD_LIGHT, None)
    # gems
    for gx, gy, col in ((166, 186, (124, 80, 232, 255)), (320, 158, (124, 214, 232, 255)), (256, 204, (238, 92, 92, 255))):
        poly(d, [(gx, gy - 24), (gx + 22, gy), (gx, gy + 24), (gx - 22, gy)], col, INK, 10)
        sparkle(d, gx - 6, gy - 6, 8, WHITE, None)
    for sx, sy, sr in ((106, 154, 18), (406, 126, 14), (448, 244, 13), (80, 270, 11)):
        sparkle(d, sx, sy, sr, GOLD_LIGHT, INK_SOFT if sr > 12 else None)
    finish_prop(img, "prop_gold_pile", 384)


def prop_alembic():
    img = new(512, 640)
    d = dctx(img)
    rr(d, (86, 536, 426, 610), 18, (106, 70, 46, 255), INK, 16)
    # retort stand
    ln(d, [(128, 560), (128, 148)], INK, 30)
    ln(d, [(128, 560), (128, 148)], (154, 164, 186, 255), 14)
    rr(d, (96, 126, 202, 162), 12, (120, 84, 56, 255), INK, 12)
    # round flask
    ell(d, (220, 280, 470, 528), (210, 232, 230, 150), INK, 18)
    ell(d, (246, 338, 444, 516), (118, 210, 78, 255), INK, 12)
    blob(d, [(268, 402), (290, 358), (336, 348), (314, 390), (288, 426)], (202, 246, 134, 230), None)
    rr(d, (304, 204, 376, 308), 18, (210, 232, 230, 180), INK, 16)
    # connecting tube to small flask left
    arc(d, (130, 170, 380, 360), 190, 300, INK, 36)
    arc(d, (130, 170, 380, 360), 190, 300, (206, 228, 228, 255), 18)
    # small flask on left
    ell(d, (152, 250, 286, 384), (200, 126, 244, 255), INK, 16)
    rr(d, (204, 176, 246, 264), 14, (210, 232, 230, 180), INK, 13)
    for bx, by, br in ((206, 300, 16), (240, 334, 11), (176, 334, 9)):
        ell(d, (bx - br, by - br, bx + br, by + br), (232, 200, 255, 235), INK, 8)
    img = soft_glow_img(img, 300, 280, 200, 190, (160, 232, 110), 38, 80)
    d = dctx(img)
    # bubbles out top
    for bx, by, br, col in ((338, 162, 22, (154, 228, 110, 230)), (384, 100, 16, (154, 228, 110, 220)), (304, 86, 12, (200, 140, 250, 220))):
        ell(d, (bx - br, by - br, bx + br, by + br), col, INK, 9)
    finish_prop(img, "prop_alembic", 512)


def prop_gargoyle():
    img = new(512, 560)
    d = dctx(img)
    stone = (128, 128, 150, 255)
    # pedestal
    rr(d, (140, 456, 372, 540), 18, (146, 146, 168, 255), INK, 18)
    rr(d, (166, 420, 346, 472), 14, (160, 160, 184, 255), INK, 16)
    # body
    blob(d, [(186, 420), (172, 300), (212, 222), (300, 196), (372, 240), (388, 332), (362, 420)], stone, INK, 18, 8)
    # folded wings
    blob(d, [(198, 272), (118, 180), (98, 280), (136, 344), (184, 376)], (110, 112, 138, 255), INK, 16, 8)
    blob(d, [(364, 272), (444, 180), (474, 280), (430, 348), (380, 376)], (110, 112, 138, 255), INK, 16, 8)
    ln(d, [(144, 214), (176, 316)], (84, 86, 112, 255), 8)
    ln(d, [(422, 214), (396, 316)], (84, 86, 112, 255), 8)
    # head
    ell(d, (200, 112, 356, 252), (150, 152, 174, 255), INK, 18)
    # horns
    poly(d, [(216, 144), (160, 64), (248, 114)], stone, INK, 14)
    poly(d, [(340, 144), (396, 64), (308, 114)], stone, INK, 14)
    # eyes glow
    ell(d, (232, 162, 278, 196), (40, 30, 56, 255), INK, 8)
    ell(d, (288, 162, 334, 196), (40, 30, 56, 255), INK, 8)
    ell(d, (248, 172, 264, 190), (255, 176, 72, 255), None)
    ell(d, (300, 172, 316, 190), (255, 176, 72, 255), None)
    # fanged mouth
    blob(d, [(242, 208), (310, 208), (300, 242), (278, 226), (256, 244)], (44, 32, 58, 255), INK, 10, 8)
    # cracks & moss
    ln(d, [(262, 292), (292, 334), (276, 376)], (86, 88, 110, 255), 8)
    blob(d, [(188, 392), (232, 376), (258, 410), (214, 428)], (84, 136, 92, 255), None, 0, 8)
    finish_prop(img, "prop_gargoyle", 512)


def build_props():
    prop_barrel()
    prop_crate()
    prop_pillar()
    prop_torch()
    prop_banner()
    prop_bookshelf()
    prop_cauldron()
    prop_throne()
    prop_table()
    prop_weapons_rack()
    prop_bones()
    prop_gold_pile()
    prop_alembic()
    prop_gargoyle()


if __name__ == "__main__":
    special_tiles()
    build_messes()
    build_fx()
    build_props()
    # contact sheets for visual QA
    tex_paths = sorted(TEX.glob("floor_*.png")) + sorted(TEX.glob("wall_*.png")) + sorted(TEX.glob("rug_*.png"))
    contact_sheet(tex_paths, ROOT / "artifacts" / "contact_world.png", cols=5, cell=260)
    prop_paths = sorted(TEX.glob("prop_*.png"))
    contact_sheet(prop_paths, ROOT / "artifacts" / "contact_props.png", cols=5, cell=260)
    print("World textures, messes, FX, props generated.")
