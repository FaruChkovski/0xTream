#!/usr/bin/env python3
"""New seamless 512x512 floor tile structures for the 0xTREAM arena rooms.

Inspired by the concept sheet `Images src/floor texture.jpeg` (8 seamless
512x512 tiles, one per room, previewed tiled 2x2).  Every tile is generated
procedurally at 1024x1024 (2x supersample) with wrap-aware drawing and then
downsampled to 512x512, so the result tiles without seams in any direction.

Mapping (reference tile -> game room / live floor asset):
    Cobweb Flagstones   -> Room 1 The Courtyard      textures/floor_courtyard.png
    Timber Plank Decking-> Room 2 The Great Hall     textures/floor_great_hall.png
    Rust Rivet Plates   -> Room 3 The Armory         textures/floor_armory.png
    Toxic Slime Puddles -> Room 4 The Alchemy Lab    textures/floor_alchemy_lab.png
    Mana Rune Mosaic    -> Room 5 The Royal Library  textures/floor_royal_library.png
    Bone Catacomb Tiles -> Room 6 The Dungeon Cellar textures/floor_dungeon_cellar.png
    Guild Banner Carpet -> Room 7 The Throne Room    textures/floor_throne_room.png
    Ember Forged Grates -> Mode 08 0xTREAM Infinite  textures/floor_infinite.png

Usage:
    python tools/generate_floor_structures.py                  # -> art_src/work/floor_structures/
    python tools/generate_floor_structures.py --out DIR
    python tools/generate_floor_structures.py --only floor_armory
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artlib import lighten, darken, mix, rgba, smooth_closed  # noqa: E402

RENDER = 1024      # working resolution (2x supersample)
FINAL = 512        # shipped tile size
TAU = math.tau
DEFAULT_OUT = ROOT / "art_src" / "work" / "floor_structures"

# Ordered list: (live texture name, room title, reference tile label)
TILES = [
    ("floor_courtyard", "Room 1 · The Courtyard", "Cobweb Flagstones"),
    ("floor_great_hall", "Room 2 · The Great Hall", "Timber Plank Decking"),
    ("floor_armory", "Room 3 · The Armory", "Rust Rivet Plates"),
    ("floor_alchemy_lab", "Room 4 · The Alchemy Lab", "Toxic Slime Puddles"),
    ("floor_royal_library", "Room 5 · The Royal Library", "Mana Rune Mosaic"),
    ("floor_dungeon_cellar", "Room 6 · The Dungeon Cellar", "Bone Catacomb Tiles"),
    ("floor_throne_room", "Room 7 · The Throne Room", "Guild Banner Carpet"),
    ("floor_infinite", "Mode 08 · 0xTREAM Infinite", "Ember Forged Grates"),
]


# ---------------------------------------------------------------------------
# Wrap-aware drawing + shared helpers (all coordinates in RENDER=1024 space)
# ---------------------------------------------------------------------------

def _offs(x0, y0, x1, y1, size=RENDER):
    xs = [0]
    if x0 < 0:
        xs.append(size)
    if x1 > size:
        xs.append(-size)
    ys = [0]
    if y0 < 0:
        ys.append(size)
    if y1 > size:
        ys.append(-size)
    return [(dx, dy) for dx in xs for dy in ys]


def wline(d, pts, fill, width, caps=True, size=RENDER):
    pts = [(float(x), float(y)) for x, y in pts]
    w = max(1, int(round(width)))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    for dx, dy in _offs(min(xs) - w, min(ys) - w, max(xs) + w, max(ys) + w, size):
        p2 = [(x + dx, y + dy) for x, y in pts]
        d.line(p2, fill=fill, width=w, joint="curve")
        if caps:
            r = w / 2.0
            for x, y in (p2[0], p2[-1]):
                d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def wpoly(d, pts, fill=None, outline=None, width=0, size=RENDER):
    pts = [(float(x), float(y)) for x, y in pts]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    for dx, dy in _offs(min(xs) - width, min(ys) - width, max(xs) + width, max(ys) + width, size):
        p2 = [(x + dx, y + dy) for x, y in pts]
        if fill is not None:
            d.polygon(p2, fill=fill)
        if outline is not None and width > 0:
            d.line(p2 + [p2[0]], fill=outline, width=int(round(width)), joint="curve")


def well(d, box, fill=None, outline=None, width=0, size=RENDER):
    x0, y0, x1, y1 = box
    w = int(round(width))
    for dx, dy in _offs(x0 - w, y0 - w, x1 + w, y1 + w, size):
        d.ellipse((x0 + dx, y0 + dy, x1 + dx, y1 + dy), fill=fill, outline=outline, width=w)


def wrr(d, box, radius, fill=None, outline=None, width=0, size=RENDER):
    x0, y0, x1, y1 = box
    w = int(round(width))
    for dx, dy in _offs(x0 - w, y0 - w, x1 + w, y1 + w, size):
        d.rounded_rectangle((x0 + dx, y0 + dy, x1 + dx, y1 + dy), radius=int(radius),
                            fill=fill, outline=outline, width=w)


def wblob(d, pts, fill=None, outline=None, width=0, samples=8, size=RENDER):
    sp = smooth_closed(pts, samples)
    wpoly(d, sp, fill, outline, width, size)


def tile_noise(size, rng, cells=4, octaves=3):
    """Smooth periodic value noise in [0,1] (seamless on all edges)."""
    total = np.zeros((size, size), np.float32)
    norm = 0.0
    amp = 1.0
    cells = max(2, int(cells))
    for o in range(octaves):
        c = cells * (2 ** o)
        npr = np.random.RandomState(rng.randrange(1 << 30))
        g = npr.random_sample((c, c)).astype(np.float32)
        big = np.tile(g, (3, 3))
        im = Image.fromarray((big * 255).astype(np.uint8), "L")
        im = im.resize((size * 3, size * 3), Image.BICUBIC)
        arr = np.asarray(im)[size:2 * size, size:2 * size].astype(np.float32) / 255.0
        total += arr * amp
        norm += amp
        amp *= 0.5
    return total / norm


def add_grain(img, rng, amount=5.0, alpha_noise=False):
    arr = np.asarray(img).astype(np.float32)
    h, w = arr.shape[:2]
    if alpha_noise:
        n = np.asarray(Image.effect_noise((w, h), 60.0)).astype(np.float32) - 128.0
        arr[..., 3] = np.clip(arr[..., 3] + n * amount * 0.2, 0, 255)
    else:
        npr = np.random.RandomState(rng.randrange(1 << 30))
        n = npr.normal(0.0, amount, size=(h, w, 1)).astype(np.float32)
        arr[..., :3] = np.clip(arr[..., :3] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def wrap_blur_rgb(layer, radius):
    """Gaussian blur a same-size RGB layer with wrap-around edges."""
    s = layer.size[0]
    big = Image.new("RGB", (s * 3, s * 3))
    for i in range(3):
        for j in range(3):
            big.paste(layer.convert("RGB"), (i * s, j * s))
    big = big.filter(ImageFilter.GaussianBlur(radius))
    return big.crop((s, s, 2 * s, 2 * s))


def add_light(base, glow_rgb, strength=1.0):
    b = np.asarray(base.convert("RGB")).astype(np.float32)
    g = np.asarray(glow_rgb.convert("RGB")).astype(np.float32)
    out = np.clip(b + g * strength, 0, 255).astype(np.uint8)
    a = np.asarray(base)[..., 3:4]
    return Image.fromarray(np.concatenate([out, a], axis=2), "RGBA")


def to_rgba_rgb(layer):
    """RGBA layer on transparent black -> RGB on black (for glow blurring)."""
    bg = Image.new("RGB", layer.size, (0, 0, 0))
    bg.paste(layer.convert("RGB"), mask=layer.split()[3])
    return bg


def finish(img):
    out = img.convert("RGBA").resize((FINAL, FINAL), Image.Resampling.LANCZOS)
    # ImageDraw's RGBA blending can lower the destination alpha; floor tiles are always opaque.
    arr = np.asarray(out).copy()
    arr[..., 3] = 255
    return Image.fromarray(arr, "RGBA")


def flag_points(x0, y0, x1, y1, rng, r=28, jit=7, n=2):
    """Chamfered, slightly irregular flagstone outline."""
    w = x1 - x0
    h = y1 - y0
    pts = []
    pts.append((x0 + r, y0 + rng.uniform(-jit, jit)))
    for i in range(1, n + 1):
        t = i / (n + 1)
        pts.append((x0 + r + (w - 2 * r) * t, y0 + rng.uniform(-jit, jit)))
    pts.append((x1 - r, y0 + rng.uniform(-jit, jit)))
    pts.append((x1 + rng.uniform(-jit * 0.4, jit * 0.4), y0 + r))
    for i in range(1, n + 1):
        t = i / (n + 1)
        pts.append((x1 + rng.uniform(-jit, jit), y0 + r + (h - 2 * r) * t))
    pts.append((x1 + rng.uniform(-jit * 0.4, jit * 0.4), y1 - r))
    for i in range(1, n + 1):
        t = i / (n + 1)
        pts.append((x1 - r - (w - 2 * r) * t, y1 + rng.uniform(-jit, jit)))
    pts.append((x0 + r, y1 + rng.uniform(-jit, jit)))
    pts.append((x0 + rng.uniform(-jit * 0.4, jit * 0.4), y1 - r))
    for i in range(1, n + 1):
        t = i / (n + 1)
        pts.append((x0 + rng.uniform(-jit, jit), y1 - r - (h - 2 * r) * t))
    pts.append((x0 + rng.uniform(-jit * 0.4, jit * 0.4), y0 + r))
    return pts


def draw_crack(d, x0, y0, x1, y1, col, rng, width=5, segs=4, alpha=150):
    pts = [(x0, y0)]
    for i in range(1, segs):
        t = i / segs
        pts.append((x0 + (x1 - x0) * t + rng.uniform(-18, 18), y0 + (y1 - y0) * t + rng.uniform(-18, 18)))
    pts.append((x1, y1))
    wline(d, pts, col[:3] + (alpha,), width)
    if rng.random() < 0.5 and len(pts) >= 3:
        bx, by = pts[len(pts) // 2]
        wline(d, [(bx, by), (bx + rng.uniform(-45, 45), by + rng.uniform(-45, 45))], col[:3] + (alpha - 30,), max(2, width - 2))


def draw_bone(d, cx, cy, length, deg, w=22, fill=(224, 210, 176, 255), out=(40, 32, 28, 255), ow=7,
              size=RENDER, shadow=True):
    a = math.radians(deg)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    half = length / 2.0 - w * 0.55
    p0 = (cx - ux * half, cy - uy * half)
    p1 = (cx + ux * half, cy + uy * half)
    knobs = []
    for (px, py, sgn) in ((p0[0], p0[1], -1.0), (p1[0], p1[1], 1.0)):
        for side in (-1.0, 1.0):
            kx = px + vx * (w * 0.62) * side + ux * (w * 0.30) * sgn
            ky = py + vy * (w * 0.62) * side + uy * (w * 0.30) * sgn
            knobs.append((kx, ky))
    if shadow:
        wline(d, [(p0[0] + 6, p0[1] + 8), (p1[0] + 6, p1[1] + 8)], (18, 16, 14, 95), w + ow * 2, size=size)
        for kx, ky in knobs:
            well(d, (kx - w * 0.62 + 6, ky - w * 0.62 + 8, kx + w * 0.62 + 6, ky + w * 0.62 + 8), fill=(18, 16, 14, 95), size=size)
    wline(d, [p0, p1], out, w + ow * 2, size=size)
    for kx, ky in knobs:
        well(d, (kx - w * 0.64 - ow, ky - w * 0.64 - ow, kx + w * 0.64 + ow, ky + w * 0.64 + ow), fill=out, size=size)
    wline(d, [p0, p1], fill, w, size=size)
    for kx, ky in knobs:
        well(d, (kx - w * 0.64, ky - w * 0.64, kx + w * 0.64, ky + w * 0.64), fill=fill, size=size)
    hl = lighten(fill, 0.38)
    wline(d, [(p0[0] - vx * w * 0.22, p0[1] - vy * w * 0.22), (p1[0] - vx * w * 0.22, p1[1] - vy * w * 0.22)], hl,
          max(2, int(w * 0.20)), size=size)
    for kx, ky in knobs:
        well(d, (kx - w * 0.30, ky - w * 0.30, kx + w * 0.16, ky + w * 0.16), fill=lighten(fill, 0.30), size=size)


# ---------------------------------------------------------------------------
# 1. Cobweb Flagstones  ->  Room 1 The Courtyard  (floor_courtyard)
# ---------------------------------------------------------------------------

def _draw_corner_web(d, cx, cy, sx, sy, radius, rng, col=(224, 224, 216)):
    n_spokes = 7
    angs = [math.radians(4 + 82 * i / (n_spokes - 1) + rng.uniform(-2.5, 2.5)) for i in range(n_spokes)]
    lens = [radius * rng.uniform(0.78, 1.0) for _ in angs]

    def pt(i, mul):
        a = angs[i]
        r = lens[i] * mul
        return (cx + sx * math.cos(a) * r, cy + sy * math.sin(a) * r)

    # radial spokes
    for i in range(n_spokes):
        r = lens[i]
        ex = cx + sx * math.cos(angs[i]) * r
        ey = cy + sy * math.sin(angs[i]) * r
        mx = cx + sx * math.cos(angs[i] + 0.04) * r * 0.55
        my = cy + sy * math.sin(angs[i] + 0.04) * r * 0.55
        wline(d, [(cx, cy), (mx, my), (ex, ey)], col + (175,), 4.2)
        wline(d, [(cx, cy), (ex, ey)], (245, 245, 240, 120), 2.0)
    # concentric arcs (sagging between spokes)
    ring_fracs = [0.22, 0.40, 0.58, 0.74, 0.88]
    for k, f in enumerate(ring_fracs):
        for i in range(n_spokes - 1):
            p0 = pt(i, f * rng.uniform(0.97, 1.03))
            p1 = pt(i + 1, f * rng.uniform(0.97, 1.03))
            m = pt(i, f * 0.92)
            m2 = pt(i + 1, f * 0.92)
            mid = ((p0[0] + p1[0]) * 0.5 * 0.4 + (m[0] + m2[0]) * 0.5 * 0.6,
                   (p0[1] + p1[1]) * 0.5 * 0.4 + (m[1] + m2[1]) * 0.5 * 0.6)
            wline(d, [p0, mid, p1], col + (140 - k * 8,), 3.2)
    # dense corner hub haze
    for _ in range(5):
        a = rng.uniform(0.05, 1.45)
        r = rng.uniform(8, 40)
        px = cx + sx * math.cos(a) * r
        py = cy + sy * math.sin(a) * r
        well(d, (px - 16, py - 16, px + 16, py + 16), fill=col + (40,))
    wline(d, [(cx, cy), (cx + sx * radius * 0.8, cy + sy * radius * 0.18)], (236, 236, 230, 160), 3.0)


def _draw_wisp_web(d, hx, hy, radius, rng, col=(220, 220, 212)):
    spokes = 6
    angs = [math.radians(rng.uniform(0, 360) + i * 360 / spokes) for i in range(spokes)]
    lens = [radius * rng.uniform(0.65, 1.1) for _ in range(spokes)]
    ends = []
    for a, r in zip(angs, lens):
        ex, ey = hx + math.cos(a) * r, hy + math.sin(a) * r
        mx = hx + math.cos(a + 0.16) * r * 0.55
        my = hy + math.sin(a + 0.16) * r * 0.55
        wline(d, [(hx, hy), (mx, my), (ex, ey)], col + (130,), 2.8)
        ends.append((ex, ey))
    for i in range(spokes):
        for f in (0.45, 0.78):
            p0 = (hx + (ends[i][0] - hx) * f, hy + (ends[i][1] - hy) * f)
            j = (i + 1) % spokes
            p1 = (hx + (ends[j][0] - hx) * f, hy + (ends[j][1] - hy) * f)
            mid = ((p0[0] + p1[0]) * 0.5 * 0.72 + hx * 0.28, (p0[1] + p1[1]) * 0.5 * 0.72 + hy * 0.28)
            wline(d, [p0, mid, p1], col + (105,), 2.2)


def _draw_dust(d, x, y, r, rng):
    for _ in range(11):
        a = rng.uniform(0, TAU)
        rr = rng.uniform(0, r)
        px = x + math.cos(a) * rr
        py = y + math.sin(a) * rr * 0.7
        s = rng.uniform(r * 0.22, r * 0.55)
        well(d, (px - s, py - s * 0.8, px + s, py + s * 0.8), fill=(196, 188, 170, rng.randint(28, 58)))
    for _ in range(14):
        px = x + rng.uniform(-r * 1.1, r * 1.1)
        py = y + rng.uniform(-r * 0.8, r * 0.8)
        s = rng.uniform(1.5, 4)
        well(d, (px - s, py - s, px + s, py + s), fill=(214, 206, 190, 130))


def floor_cobweb_flagstones():
    rng = random.Random(7101)
    img = Image.new("RGBA", (RENDER, RENDER), (50, 44, 40, 255))
    d = ImageDraw.Draw(img, "RGBA")

    row_h = [350, 342, 332]
    seam = 22
    y = 0
    for r, rh in enumerate(row_h):
        n = rng.choice([3, 4, 4])
        ws = [rng.uniform(0.24, 0.42) for _ in range(n)]
        tot = sum(ws)
        ws = [w / tot * RENDER for w in ws]
        offset = rng.uniform(-200, 60) if r % 2 else rng.uniform(-80, 120)
        x = offset
        for w in ws:
            x0, x1 = x, x + w
            y0, y1 = y, y + rh
            g = seam / 2.0
            if rng.random() < 0.22:
                col = (98, 108, 120, 255)
                j = rng.randint(-9, 9)
                col = (col[0] + j, col[1] + j, col[2] + j, 255)
            else:
                j = rng.randint(-11, 11)
                col = (122 + j, 112 + j, 102 + j, 255)
            pts = flag_points(x0 + g + 4, y0 + g + 4, x1 - g - 4, y1 - g - 4, rng, r=30, jit=8, n=2)
            wpoly(d, [(px + 5, py + 7) for px, py in pts], (20, 16, 14, 120))
            wpoly(d, pts, col, (46, 40, 36, 255), 12)
            # bevel: top / left highlight, bottom / right shade
            wline(d, [(x0 + 50, y0 + 24), (x1 - 50, y0 + 24)], lighten(col, 0.22)[:3] + (185,), 6)
            wline(d, [(x0 + 24, y0 + 50), (x0 + 24, y1 - 46)], lighten(col, 0.14)[:3] + (135,), 5)
            wline(d, [(x0 + 50, y1 - 24), (x1 - 46, y1 - 24)], darken(col, 0.36)[:3] + (170,), 8)
            wline(d, [(x1 - 24, y0 + 48), (x1 - 24, y1 - 40)], darken(col, 0.30)[:3] + (140,), 6)
            # surface mottling
            for _ in range(5):
                bx = rng.uniform(x0 + 50, x1 - 70)
                by = rng.uniform(y0 + 48, y1 - 50)
                br = rng.uniform(14, 38)
                c = lighten(col, 0.10) if rng.random() < 0.5 else darken(col, 0.12)
                wblob(d, [(bx + math.cos(a) * br * rng.uniform(0.6, 1.1), by + math.sin(a) * br * 0.7 * rng.uniform(0.6, 1.1))
                          for a in [i * TAU / 7 for i in range(7)]], c[:3] + (46,), None, 0)
            # cracks
            if rng.random() < 0.55:
                sx = rng.uniform(x0 + 60, x1 - 90)
                sy = rng.uniform(y0 + 50, y1 - 50)
                draw_crack(d, sx, sy, sx + rng.uniform(-90, 90), sy + rng.uniform(-80, 80),
                           darken(col, 0.62), rng, width=5, segs=4, alpha=165)
            # chips / pits
            for _ in range(rng.randint(2, 5)):
                cx0 = rng.uniform(x0 + 40, x1 - 40)
                cy0 = rng.uniform(y0 + 40, y1 - 40)
                s = rng.uniform(4, 9)
                wblob(d, [(cx0 + math.cos(i * TAU / 5) * s, cy0 + math.sin(i * TAU / 5) * s * 0.7) for i in range(5)],
                      darken(col, 0.42)[:3] + (130,), None, 0)
            x += w
        y += rh

    # ---- cobwebs: four corner fan webs, wrapped by wline's edge copies ----
    web_r = 250
    _draw_corner_web(d, 0, 0, 1, 1, web_r, rng)
    _draw_corner_web(d, RENDER, 0, -1, 1, web_r * 0.95, rng)
    _draw_corner_web(d, 0, RENDER, 1, -1, web_r * 0.9, rng)
    _draw_corner_web(d, RENDER, RENDER, -1, -1, web_r, rng)
    # central wispy webs + dusty nests
    _draw_wisp_web(d, 470, 430, 185, rng)
    _draw_wisp_web(d, 585, 600, 150, rng)
    _draw_dust(d, 470, 430, 52, rng)
    _draw_dust(d, 590, 610, 46, rng)
    _draw_dust(d, 455, 520, 34, rng)

    # ---- scattered bones ----
    bones = [(318, 122, 118, -36), (72, 492, 116, 24), (848, 764, 122, -34), (536, 918, 112, 16), (700, 200, 92, 62)]
    for bx, by, ln, ang in bones:
        draw_bone(d, bx, by, ln, ang, w=21, fill=(230, 216, 178, 255), out=(40, 32, 28, 255), ow=7)

    img = add_grain(img, rng, 4.5)
    return finish(img)


# ---------------------------------------------------------------------------
# 2. Timber Plank Decking  ->  Room 2 The Great Hall  (floor_great_hall)
# ---------------------------------------------------------------------------

def _draw_spike(d, x, y, deg, length=98, width=38, size=RENDER):
    a = math.radians(deg)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    tip = (x + ux * length, y + uy * length)
    h0 = (x - vx * width * 0.5, y - vy * width * 0.5)
    h1 = (x + vx * width * 0.5, y + vy * width * 0.5)
    m0 = (x + ux * length * 0.30 - vx * width * 0.38, y + uy * length * 0.30 - vy * width * 0.38)
    m1 = (x + ux * length * 0.30 + vx * width * 0.38, y + uy * length * 0.30 + vy * width * 0.38)
    pts = [h0, m0, tip, m1, h1]
    # soft contact shadow
    wpoly(d, [(px + 8, py + 8) for px, py in pts], (18, 12, 8, 130))
    wpoly(d, pts, (74, 76, 84, 255), (20, 16, 14, 255), 9)
    # iron facets: lit left face + dark right edge
    wpoly(d, [h0, m0, tip, (x + ux * length * 0.45, y + uy * length * 0.45)], (128, 132, 142, 235))
    wline(d, [(h0[0] + 7, h0[1] + 7), (m0[0] + 4, m0[1] + 4), (tip[0] - 8 * ux, tip[1] - 8 * uy)],
          (188, 192, 202, 200), 4)
    # square nail head cap
    wpoly(d, [h0, h1, (h1[0] + ux * 16, h1[1] + uy * 16), (h0[0] + ux * 16, h0[1] + uy * 16)],
          (92, 94, 102, 255), (20, 16, 14, 255), 8)


def _draw_straw(d, x, y, base_deg, spread, n, length, rng, start_jit=14):
    for i in range(n):
        ang = math.radians(base_deg + rng.uniform(-spread, spread) + rng.uniform(-6, 6))
        ln = length * rng.uniform(0.42, 1.08)
        bend = rng.uniform(-0.16, 0.16)
        sx = x + rng.uniform(-start_jit, start_jit)
        sy = y + rng.uniform(-start_jit, start_jit)
        mx = sx + math.cos(ang) * ln * 0.55
        my = sy + math.sin(ang) * ln * 0.55
        ex = mx + math.cos(ang + bend) * ln * 0.5
        ey = my + math.sin(ang + bend) * ln * 0.5
        col = rng.choice([(206, 176, 104, 235), (176, 144, 78, 240), (128, 100, 54, 230), (226, 198, 128, 220)])
        wline(d, [(sx, sy), (mx, my), (ex, ey)], (30, 20, 12, 120), rng.choice((6, 7)) + 4)
        wline(d, [(sx, sy), (mx, my), (ex, ey)], col, rng.choice((3, 4, 4, 5)))


def _draw_stalks(d, x0, y0, deg, n, length, rng):
    ang = math.radians(deg)
    for i in range(n):
        off = (i - (n - 1) / 2.0) * 11
        a = ang + math.radians(off * 0.9 + rng.uniform(-4, 4))
        sx = x0 + rng.uniform(-6, 6)
        sy = y0 + rng.uniform(-6, 6)
        ln = length * rng.uniform(0.75, 1.15)
        mx = sx + math.cos(a) * ln * 0.55
        my = sy + math.sin(a) * ln * 0.55
        ex = mx + math.cos(a + rng.uniform(-0.14, 0.14)) * ln * 0.45
        ey = my + math.sin(a + rng.uniform(-0.14, 0.14)) * ln * 0.45
        col = rng.choice([(204, 174, 102, 235), (174, 142, 78, 240), (132, 104, 56, 230)])
        wline(d, [(sx, sy), (mx, my), (ex, ey)], (30, 20, 12, 110), 7)
        wline(d, [(sx, sy), (mx, my), (ex, ey)], col, rng.choice((3, 4, 4)))


def floor_timber_planks():
    rng = random.Random(7102)
    img = Image.new("RGBA", (RENDER, RENDER), (26, 18, 12, 255))
    d = ImageDraw.Draw(img, "RGBA")
    rows = 6
    row_h = RENDER / rows
    for r in range(rows):
        y0 = r * row_h
        y1 = y0 + row_h
        ncuts = rng.choice([2, 2, 3])
        base_off = rng.uniform(0, RENDER)
        cuts = sorted([(base_off + i * RENDER / ncuts + rng.uniform(-95, 95)) % RENDER for i in range(ncuts)])
        for i in range(ncuts):
            a = cuts[i]
            b = cuts[(i + 1) % ncuts]
            if b <= a:
                b += RENDER
            tone = rng.randint(-13, 13)
            col = (122 + tone, 86 + int(tone * 0.8), 55 + int(tone * 0.6), 255)
            if rng.random() < 0.16:
                col = (lighten(col, 0.10)[0], lighten(col, 0.10)[1], lighten(col, 0.10)[2], 255)
            # plank rect with seam gap
            px0, px1 = a + 4, b - 4
            py0, py1 = y0 + 7, y1 - 7
            rect = [(px0, py0), (px1, py0), (px1, py1), (px0, py1)]
            wpoly(d, rect, col, (22, 15, 10, 255), 13)
            # bevel highlight along the top edge, shade at the bottom
            wline(d, [(px0 + 22, py0 + 15), (px1 - 22, py0 + 15)], lighten(col, 0.24)[:3] + (190,), 5)
            wline(d, [(px0 + 22, py1 - 15), (px1 - 22, py1 - 15)], darken(col, 0.42)[:3] + (170,), 7)
            # wood grain along the plank (wrapped copies handled by wline)
            for _ in range(7):
                gy = rng.uniform(py0 + 24, py1 - 24)
                gx0 = px0 + rng.uniform(14, 70)
                gx1 = px1 - rng.uniform(14, 70)
                segs = max(2, int((gx1 - gx0) / 80))
                pts = []
                for s_i in range(segs + 1):
                    t = s_i / segs
                    pts.append((gx0 + (gx1 - gx0) * t, gy + math.sin(t * math.pi * 2 + rng.uniform(0, 1)) * rng.uniform(3, 7)))
                dark = rng.random() < 0.68
                c = darken(col, 0.34)[:3] + (rng.randint(90, 150),) if dark else lighten(col, 0.24)[:3] + (rng.randint(70, 110),)
                wline(d, pts, c, rng.choice((3, 4, 4, 5)))
            # occasional knot
            if rng.random() < 0.4:
                kx = rng.uniform(px0 + 70, max(px0 + 75, px1 - 70))
                ky = rng.uniform(py0 + 38, py1 - 38)
                kr = rng.uniform(10, 17)
                well(d, (kx - kr, ky - kr * 0.62, kx + kr, ky + kr * 0.62), fill=darken(col, 0.42)[:3] + (190,),
                     outline=darken(col, 0.55)[:3] + (220,), width=4)
                well(d, (kx - kr * 0.45, ky - kr * 0.3, kx + kr * 0.45, ky + kr * 0.3), fill=darken(col, 0.30)[:3] + (200,))
            # nail heads near the plank ends
            for ex, sgn in ((a + 30, 1), (b - 30, -1)):
                for dy in (-16, 16):
                    ny = (py0 + py1) * 0.5 + dy + rng.uniform(-3, 3)
                    nx = ex + rng.uniform(-3, 3)
                    well(d, (nx - 7, ny - 7, nx + 7, ny + 7), fill=(84, 82, 80, 255), outline=(22, 18, 16, 255), width=4)
                    well(d, (nx - 3, ny - 4, nx + 1, ny), fill=(150, 148, 142, 220))
            # short end-grain highlight
            wline(d, [(px1 - 12, py0 + 20), (px1 - 12, py1 - 20)], darken(col, 0.46)[:3] + (160,), 5)

    # iron spikes driven into the decking
    spikes = [(232, 108, 112), (658, 286, 118), (128, 566, 108), (736, 700, 116), (450, 872, 114), (892, 452, 104)]
    for sx, sy, deg in spikes:
        _draw_spike(d, sx, sy, deg, length=104, width=40)

    # straw piled into two opposite corners (wraps across the tile seam) + a few loose stalks
    _draw_straw(d, RENDER + 8, -8, 136, 30, 52, 290, rng, start_jit=26)
    _draw_straw(d, -8, RENDER + 8, -44, 30, 52, 290, rng, start_jit=26)
    _draw_stalks(d, 236, 92, 28, 3, 96, rng)
    _draw_stalks(d, 850, 610, 156, 2, 84, rng)
    _draw_stalks(d, 720, 950, -12, 2, 88, rng)
    _draw_stalks(d, 86, 388, 12, 2, 70, rng)

    img = add_grain(img, rng, 4.0)
    return finish(img)


# ---------------------------------------------------------------------------
# 3. Rust Rivet Plates  ->  Room 3 The Armory  (floor_armory)
# ---------------------------------------------------------------------------

def _draw_rivet(d, x, y, r):
    well(d, (x - r, y - r, x + r, y + r), fill=(146, 154, 162, 255), outline=(24, 26, 32, 255), width=max(4, int(r * 0.42)))
    well(d, (x - r * 0.55, y - r * 0.55, x + r * 0.15, y + r * 0.15), fill=(204, 212, 220, 220))
    well(d, (x - r * 0.1, y + r * 0.1, x + r * 0.55, y + r * 0.62), fill=(88, 96, 108, 200))


def _draw_vent(d, cx, cy, size, kind):
    hs = size / 2
    wrr(d, (cx - hs, cy - hs, cx + hs, cy + hs), 18, (62, 66, 74, 255), (18, 20, 26, 255), 11)
    wrr(d, (cx - hs + 12, cy - hs + 12, cx + hs - 12, cy + hs - 12), 10, (56, 60, 68, 255), (24, 26, 32, 255), 5)
    inner = hs - 28
    wrr(d, (cx - inner, cy - inner, cx + inner, cy + inner), 8, (24, 24, 30, 255), (14, 14, 20, 255), 7)
    if kind == "louver":
        n = 5
        for i in range(n):
            yy = cy - inner + 16 + (2 * inner - 32) * i / (n - 1)
            wline(d, [(cx - inner + 10, yy), (cx + inner - 10, yy)], (120, 128, 138, 255), 15)
            wline(d, [(cx - inner + 12, yy - 6), (cx + inner - 12, yy - 6)], (172, 180, 190, 220), 4)
            wline(d, [(cx - inner + 12, yy + 8), (cx + inner - 12, yy + 8)], (48, 52, 60, 255), 5)
    else:
        n = 5
        step = (2 * inner - 12) / n
        for i in range(n):
            for j in range(n):
                x0 = cx - inner + 6 + j * step + 3
                y0 = cy - inner + 6 + i * step + 3
                wrr(d, (x0, y0, x0 + step - 6, y0 + step - 6), 4, (20, 20, 26, 255))
        for i in range(n + 1):
            p = cx - inner + 6 + i * step
            wline(d, [(p, cy - inner + 6), (p, cy + inner - 6)], (116, 124, 134, 255), 6)
            wline(d, [(cx - inner + 6, p), (cx + inner - 6, p)], (116, 124, 134, 255), 6)
        wline(d, [(cx - inner + 8, cy - inner + 8), (cx + inner - 8, cy - inner + 8)], (170, 178, 188, 200), 4)
    # frame rivets
    for sx in (-1, 1):
        for sy in (-1, 1):
            rx = cx + sx * (hs - 16)
            ry = cy + sy * (hs - 16)
            well(d, (rx - 8, ry - 8, rx + 8, ry + 8), fill=(132, 140, 150, 255), outline=(20, 22, 28, 255), width=5)
            well(d, (rx - 4, ry - 5, rx - 1, ry - 2), fill=(200, 208, 216, 220))


def floor_rust_plates():
    rng = random.Random(7103)
    img = Image.new("RGBA", (RENDER, RENDER), (24, 26, 32, 255))
    d = ImageDraw.Draw(img, "RGBA")
    cell = RENDER // 2

    # mottled steel base variation
    n_steel = tile_noise(RENDER, rng, cells=6, octaves=3)
    arr = np.asarray(img).astype(np.float32)
    arr[..., :3] = np.clip(arr[..., :3] + (n_steel[..., None] - 0.5) * 16, 0, 255)
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img, "RGBA")

    for pr in range(2):
        for pc in range(2):
            x0 = pc * cell + 9
            y0 = pr * cell + 9
            x1 = (pc + 1) * cell - 9
            y1 = (pr + 1) * cell - 9
            tone = rng.randint(-10, 10)
            base_col = (110 + tone, 122 + tone, 136 + tone, 255)
            wrr(d, (x0, y0, x1, y1), 18, base_col, (14, 16, 22, 255), 16)
            # bevel
            wline(d, [(x0 + 26, y0 + 18), (x1 - 26, y0 + 18)], lighten(base_col, 0.42)[:3] + (215,), 7)
            wline(d, [(x0 + 18, y0 + 26), (x0 + 18, y1 - 26)], lighten(base_col, 0.30)[:3] + (180,), 6)
            wline(d, [(x0 + 26, y1 - 18), (x1 - 26, y1 - 18)], darken(base_col, 0.46)[:3] + (200,), 9)
            wline(d, [(x1 - 18, y0 + 26), (x1 - 18, y1 - 26)], darken(base_col, 0.42)[:3] + (175,), 7)
            # brushed scratches
            for _ in range(14):
                sx = rng.randint(x0 + 34, x1 - 100)
                sy = rng.randint(y0 + 34, y1 - 34)
                ln = rng.randint(28, 90)
                c = lighten(base_col, 0.16)[:3] + (rng.randint(50, 110),) if rng.random() < 0.6 else darken(base_col, 0.22)[:3] + (90,)
                wline(d, [(sx, sy), (sx + ln, sy + rng.randint(-9, 9))], c, rng.choice((3, 4, 4)))
            # rivets
            for rx, ry in ((x0 + 40, y0 + 44), (x1 - 40, y0 + 44), (x0 + 40, y1 - 44), (x1 - 40, y1 - 44)):
                _draw_rivet(d, rx, ry, 22)
            # vents on a diagonal pair of plates
            if (pc, pr) == (0, 0):
                _draw_vent(d, (x0 + x1) // 2, (y0 + y1) // 2, 186, "louver")
            elif (pc, pr) == (1, 1):
                _draw_vent(d, (x0 + x1) // 2, (y0 + y1) // 2, 186, "grid")
            # occasional extra panel seam
            if (pc, pr) in ((1, 0), (0, 1)):
                for _ in range(3):
                    sy = rng.randint(y0 + 50, y1 - 50)
                    wline(d, [(x0 + 30, sy), (x0 + 110, sy + rng.randint(-10, 10))], (30, 34, 42, 150), 5)

            # ---- rust: clipped to the plate's rounded rect, concentrated on edges/corners + drips ----
            mask_img = Image.new("L", (RENDER, RENDER), 0)
            ImageDraw.Draw(mask_img).rounded_rectangle((x0 + 4, y0 + 4, x1 - 4, y1 - 4), radius=16, fill=255)
            plate_mask = np.asarray(mask_img) > 0
            n1 = tile_noise(RENDER, rng, cells=7, octaves=3)
            n2 = tile_noise(RENDER, rng, cells=18, octaves=2)
            yy, xx = np.mgrid[0:RENDER, 0:RENDER].astype(np.float32)
            dx = np.minimum(xx - x0, x1 - xx).clip(0)
            dy = np.minimum(yy - y0, y1 - yy).clip(0)
            edge = np.exp(-np.minimum(dx, dy) / 34.0)
            corner = np.exp(-np.sqrt(np.minimum(xx - x0, x1 - xx) ** 2 + np.minimum(yy - y0, y1 - yy) ** 2) / 70.0)
            # drip streaks down from the top edge and up from the bottom edge
            drip = np.exp(-dx / 12.0) * np.clip(0.5 + 0.5 * np.sin(yy / 19.0 + n1 * 14.0), 0, 1) * np.clip(1.0 - dy / 120.0, 0, 1)
            prob = (n1 * 0.42 + n2 * 0.16 + edge * 0.66 + corner * rng.uniform(0.34, 0.64)
                    + drip * rng.uniform(0.10, 0.34) - rng.uniform(0.69, 0.81))
            alpha = np.clip((prob + 0.03) / 0.075, 0.0, 1.0) * 222.0 * plate_mask
            rust_a = np.asarray(img).astype(np.float32)
            c_lo = np.array([106, 58, 34], np.float32)
            c_hi = np.array([188, 116, 60], np.float32)
            tcol = n2[..., None] * 0.75 + n1[..., None] * 0.25
            rust_rgb = c_lo + (c_hi - c_lo) * tcol
            # add speckle pitting inside rust
            speck = (n2 > 0.72)[..., None]
            rust_rgb = np.where(speck, rust_rgb * 0.82, rust_rgb)
            a = (alpha / 255.0)[..., None]
            rust_a[..., :3] = rust_a[..., :3] * (1.0 - a) + rust_rgb * a
            img = Image.fromarray(np.clip(rust_a, 0, 255).astype(np.uint8), "RGBA")
            d = ImageDraw.Draw(img, "RGBA")

    img = add_grain(img, rng, 3.8)
    return finish(img)


# ---------------------------------------------------------------------------
# 4. Toxic Slime Puddles  ->  Room 4 The Alchemy Lab  (floor_alchemy_lab)
# ---------------------------------------------------------------------------

SLIME = {
    "purple": dict(base=(142, 74, 176), dark=(96, 44, 128), light=(206, 138, 230), hi=(244, 218, 252),
                   out=(62, 28, 84), glow=(92, 42, 122)),
    "yellow": dict(base=(166, 172, 44), dark=(104, 112, 28), light=(214, 222, 96), hi=(246, 250, 176),
                   out=(64, 70, 20), glow=(104, 108, 30)),
}


def _slime_kind(fx, fy):
    """Periodic in y; neutral seam band at x=0/1 so the horizontal wrap is clean."""
    band = 0.07 * math.sin(TAU * fy + 0.6) + 0.035 * math.sin(TAU * 2 * fy + 2.1)
    if 0.055 < fx < 0.43 + band:
        return "purple"
    if 0.55 + band < fx < 0.945:
        return "yellow"
    return None


def _slime_bubbles(d, pal, cx, cy, count, rng, rmax=20):
    for _ in range(count):
        bx = cx + rng.uniform(-1, 1) * rmax * 2.2
        by = cy + rng.uniform(-1, 1) * rmax * 1.6
        r = rng.uniform(rmax * 0.35, rmax)
        well(d, (bx - r, by - r * 0.85, bx + r, by + r * 0.85), fill=pal["light"] + (235,), outline=pal["out"] + (255,),
             width=max(3, int(r * 0.3)))
        well(d, (bx - r * 0.45, by - r * 0.45, bx - r * 0.05, by - r * 0.05), fill=(255, 255, 255, 190))
        well(d, (bx + r * 0.1, by + r * 0.25, bx + r * 0.55, by + r * 0.6), fill=pal["dark"] + (150,))


def floor_toxic_slime():
    rng = random.Random(7104)
    img = Image.new("RGBA", (RENDER, RENDER), (32, 38, 46, 255))
    d = ImageDraw.Draw(img, "RGBA")
    n = 5
    cell = RENDER / n

    # ---- slime bed underneath (revealed in gaps and pools) ----
    bed = Image.new("RGBA", (RENDER, RENDER), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bed, "RGBA")
    for kind, xa, xb in (("purple", 0.0, 0.5), ("yellow", 0.5, 1.0)):
        pal = SLIME[kind]
        # full-height wavy columns covering the slime region (periodic in y)
        left_pts, right_pts = [], []
        for yy in range(0, RENDER + 1, 16):
            fy = yy / RENDER
            band = 0.07 * math.sin(TAU * fy + 0.6) + 0.035 * math.sin(TAU * 2 * fy + 2.1)
            if kind == "purple":
                xl = 0.040
                xr = 0.452 + band
            else:
                xl = 0.532 + band
                xr = 0.964
            left_pts.append((xl * RENDER, yy))
            right_pts.append((xr * RENDER, yy))
        poly = left_pts + right_pts[::-1]
        wpoly(bd, poly, pal["dark"] + (255,))
        # inner lighter flow blobs along the column
        for _ in range(10):
            fy = rng.uniform(0, 1)
            fx = rng.uniform(xl + 0.05, xr - 0.05)
            rx = rng.uniform(0.05, 0.10) * RENDER
            ry = rng.uniform(0.05, 0.11) * RENDER
            cx0, cy0 = fx * RENDER, fy * RENDER
            pts = [(cx0 + math.cos(a) * rx * rng.uniform(0.7, 1.15), cy0 + math.sin(a) * ry * rng.uniform(0.7, 1.15))
                   for a in [i * TAU / 8 for i in range(8)]]
            wblob(bd, pts, pal["base"] + (230,), None, 0)

    img = Image.alpha_composite(img, bed)
    d = ImageDraw.Draw(img, "RGBA")

    # ---- cobblestones (irregular rounded stones, some merged in pairs) ----
    consumed = set()
    stones = []
    for r in range(n):
        for c in range(n):
            if (r, c) in consumed:
                continue
            span = 1
            if c < n - 1 and (r, c + 1) not in consumed and rng.random() < 0.24:
                span = 2
                consumed.add((r, c + 1))
            x0 = c * cell
            x1 = (c + span) * cell
            y0 = r * cell
            y1 = (r + 1) * cell
            fx = (x0 + x1) / 2 / RENDER
            fy = (y0 + y1) / 2 / RENDER
            kind = _slime_kind(min(max(fx, 0.06), 0.94), fy)
            # a few cells are open pools of slime instead of stone
            if kind is not None and (r, c) in _POOL_CELLS:
                continue
            stones.append((x0, y0, x1, y1, r, c, span))

    for (x0, y0, x1, y1, r, c, span) in stones:
        g = 13
        j = rng.randint(-10, 10)
        if rng.random() < 0.22:
            col = (100 + j, 108 + j, 102 + j, 255)
        else:
            col = (86 + j, 96 + j, 107 + j, 255)
        pts = flag_points(x0 + g, y0 + g, x1 - g, y1 - g, rng, r=34, jit=7, n=2 if span == 1 else 3)
        wpoly(d, [(px + 5, py + 7) for px, py in pts], (16, 20, 26, 130))
        wpoly(d, pts, col, (26, 30, 38, 255), 14)
        # bevel
        wline(d, [(x0 + 56, y0 + 26), (x1 - 56, y0 + 26)], lighten(col, 0.20)[:3] + (170,), 6)
        wline(d, [(x0 + 26, y0 + 56), (x0 + 26, y1 - 54)], lighten(col, 0.12)[:3] + (120,), 5)
        wline(d, [(x0 + 56, y1 - 26), (x1 - 54, y1 - 26)], darken(col, 0.38)[:3] + (165,), 8)
        # small stone cracks + mottling
        if rng.random() < 0.5:
            sx = rng.uniform(x0 + 65, x1 - 95)
            sy = rng.uniform(y0 + 55, y1 - 65)
            draw_crack(d, sx, sy, sx + rng.uniform(-85, 85), sy + rng.uniform(-70, 70),
                       darken(col, 0.60), rng, width=5, segs=3, alpha=160)
        for _ in range(rng.randint(2, 4)):
            bx = rng.uniform(x0 + 50, x1 - 60)
            by = rng.uniform(y0 + 50, y1 - 50)
            br = rng.uniform(12, 30)
            wblob(d, [(bx + math.cos(a) * br, by + math.sin(a) * br * 0.65) for a in [i * TAU / 6 for i in range(6)]],
                  (lighten(col, 0.12) if rng.random() < 0.5 else darken(col, 0.18))[:3] + (70,), None, 0)

    # ---- on-top slime: channel bulges, pool swirls, bubbles and droplets ----
    for (x0, y0, x1, y1, r, c, span) in stones:
        # slime blob spilling around some stone corners in slime regions
        fx = (x0 + x1) / 2 / RENDER
        fy = (y0 + y1) / 2 / RENDER
        kind = _slime_kind(min(max(fx, 0.06), 0.94), fy)
        if kind and rng.random() < 0.55:
            pal = SLIME[kind]
            for _ in range(rng.randint(1, 2)):
                corner = rng.choice([(x0, y0), (x1, y0), (x0, y1), (x1, y1)])
                bx = corner[0] + rng.uniform(-16, 16)
                by = corner[1] + rng.uniform(-16, 16)
                pts = [(bx + math.cos(a) * rng.uniform(22, 42), by + math.sin(a) * rng.uniform(18, 34))
                       for a in [i * TAU / 8 for i in range(8)]]
                wblob(d, pts, pal["base"] + (238,), pal["out"] + (255,), 7)
                hl = [(bx + rng.uniform(-20, 20), by + rng.uniform(-16, 0))]
                wline(d, [(bx - 18, by - 6), (bx - 4, by - 16), (bx + 12, by - 12)], pal["hi"] + (190,), 5)

    # open pools: rich slime surface with bubbles + white curved highlights
    for (r, c) in _POOL_CELLS:
        kind = _POOL_KIND[(r, c)]
        pal = SLIME[kind]
        cx0 = (c + 0.5) * cell
        cy0 = (r + 0.5) * cell
        pts = [(cx0 + math.cos(a) * cell * 0.46 * rng.uniform(0.86, 1.08), cy0 + math.sin(a) * cell * 0.44 * rng.uniform(0.86, 1.08))
               for a in [i * TAU / 11 for i in range(11)]]
        wblob(d, [(px, py) for px, py in pts], pal["base"] + (170,), pal["out"] + (120,), 10)
        inner = [(cx0 + math.cos(a) * cell * 0.26 * rng.uniform(0.8, 1.15), cy0 + math.sin(a) * cell * 0.23 * rng.uniform(0.8, 1.15))
                 for a in [i * TAU / 9 for i in range(9)]]
        wblob(d, inner, pal["light"] + (190,), None, 0)
        # glossy highlight streaks
        for s_i in range(3):
            a0 = rng.uniform(0, TAU)
            rr = cell * rng.uniform(0.16, 0.32)
            sxp, syp = cx0 + math.cos(a0) * rr * 0.4, cy0 + math.sin(a0) * rr * 0.4
            arc_pts = [(sxp + math.cos(a0 + t * 1.0) * cell * 0.20, syp + math.sin(a0 + t * 1.0) * cell * 0.12) for t in (0, 0.5, 1.0)]
            wline(d, arc_pts, pal["hi"] + (215,), 6)
        _slime_bubbles(d, pal, cx0, cy0, 3, rng, rmax=17)
        # slime outline rim around pool edge
        wblob(d, pts, None, pal["out"] + (210,), 9)

    # droplets sitting on nearby stones
    for _ in range(9):
        fx = rng.uniform(0.08, 0.40) if rng.random() < 0.5 else rng.uniform(0.58, 0.92)
        fy = rng.uniform(0, 1)
        kind = "purple" if fx < 0.5 else "yellow"
        pal = SLIME[kind]
        cx0, cy0 = fx * RENDER, fy * RENDER
        r = rng.uniform(8, 15)
        well(d, (cx0 - r, cy0 - r * 0.8, cx0 + r, cy0 + r * 0.8), fill=pal["light"] + (230,), outline=pal["out"] + (255,), width=5)
        well(d, (cx0 - r * 0.4, cy0 - r * 0.45, cx0 - r * 0.05, cy0 - r * 0.1), fill=(255, 255, 255, 190))

    # soft slime glow (subtle)
    glow_src = Image.new("RGB", (RENDER, RENDER), (0, 0, 0))
    gd = ImageDraw.Draw(glow_src)
    for kind, xa, xb in (("purple", 0.04, 0.45), ("yellow", 0.54, 0.95)):
        pal = SLIME[kind]
        gd.rectangle((xa * RENDER, 0, xb * RENDER, RENDER), fill=pal["glow"])
    glow = wrap_blur_rgb(glow_src, 55)
    img = add_light(img, glow, 0.10)

    img = add_grain(img, rng, 4.0)
    return finish(img)


# pool cells: (row, col) omitted from the stone grid, with their slime kind
_POOL_CELLS = {(1, 0), (4, 0), (0, 3), (2, 4), (4, 3)}
_POOL_KIND = {(1, 0): "purple", (4, 0): "purple", (0, 3): "yellow", (2, 4): "yellow", (4, 3): "yellow"}


# ---------------------------------------------------------------------------
# 5. Mana Rune Mosaic  ->  Room 5 The Royal Library  (floor_royal_library)
# ---------------------------------------------------------------------------

RUNES = [
    [[(-0.55, -0.9), (0, -0.15), (0.55, -0.9)], [(0, -0.15), (0, 0.95)]],
    [[(-0.55, 0.0), (0, -0.9), (0.55, 0.0), (0, 0.9), (-0.55, 0.0)]],
    [[(-0.6, 0.9), (-0.6, -0.9), (0.6, 0.9), (0.6, -0.9)]],
    [[(-0.6, 0.9), (-0.6, -0.9), (0, 0.0), (0.6, -0.9), (0.6, 0.9)]],
    [[(0, -0.9), (0, 0.95)], [(-0.55, -0.35), (0, -0.9), (0.55, -0.35)]],
    [[(-0.55, -0.9), (0, 0.0), (0.55, -0.9)], [(-0.55, 0.15), (0, 0.95), (0.55, 0.15)]],
    [[(0, 0.95), (0, -0.9), (0.55, -0.45), (0, 0.0)]],
    [[(-0.55, -0.9), (0.55, -0.9), (-0.55, 0.9), (0.55, 0.9)], [(-0.55, -0.9), (-0.1, -0.45)]],
    [[(0, -0.9), (0, 0.95)], [(-0.6, -0.15), (0.6, -0.15)]],
    [[(-0.55, -0.9), (-0.55, 0.1), (0.55, 0.1), (0.55, 0.9)]],
    [[(-0.55, -0.9), (0, -0.1), (0.55, -0.9)], [(-0.35, 0.1), (0, 0.95), (0.35, 0.1)]],
    [[(-0.5, -0.9), (0.5, -0.2), (-0.5, 0.45), (0.5, 0.95)]],
    [[(-0.55, 0.0), (0.55, 0.0)], [(0, -0.9), (0, -0.25)], [(0, 0.25), (0, 0.9)]],
    [[(0, -0.9), (0, 0.95)], [(-0.6, -0.72), (0.6, -0.72)]],
]


def _rune_strokes(cx, cy, h, idx, rot=0.0):
    ca, sa = math.cos(rot), math.sin(rot)
    out = []
    for stroke in RUNES[idx % len(RUNES)]:
        out.append([(cx + (x * ca - y * sa) * h, cy + (x * sa + y * ca) * h) for x, y in stroke])
    return out


def _draw_rune_crisp(d, cx, cy, h, idx, rot, width=5.0):
    for pts in _rune_strokes(cx, cy, h, idx, rot):
        wline(d, pts, (10, 42, 62, 210), width + 6)
        wline(d, pts, (96, 210, 244, 255), width + 1.5)
        wline(d, pts, (206, 246, 255, 255), max(2.0, width * 0.55))


def floor_mana_runes():
    rng = random.Random(7105)
    stone_mid = (122, 128, 122, 255)
    stone_lt = (154, 160, 150)
    slate_dark = (42, 54, 68, 255)
    grout = (16, 22, 30, 255)
    img = Image.new("RGBA", (RENDER, RENDER), (38, 50, 64, 255))
    d = ImageDraw.Draw(img, "RGBA")

    # ---- diagonal slate mosaic background ----
    n_m = tile_noise(RENDER, rng, cells=8, octaves=2)
    arr = np.asarray(img).astype(np.float32)
    arr[..., :3] = np.clip(arr[..., :3] + (n_m[..., None] - 0.5) * 26, 0, 255)
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    step = 74
    for k in range(-RENDER, RENDER * 2 + 1, step):
        wline(d, [(k, 0), (k + RENDER, RENDER)], (24, 33, 45, 220), 8, caps=False)
        wline(d, [(k, 0), (k - RENDER, RENDER)], (24, 33, 45, 220), 8, caps=False)
    # thin lighter bevel beside the grout lines
    for k in range(-RENDER, RENDER * 2 + 1, step * 2):
        wline(d, [(k + 6, 0), (k + RENDER + 6, RENDER)], (62, 78, 96, 110), 3, caps=False)
        wline(d, [(k + 6, 0), (k - RENDER + 6, RENDER)], (62, 78, 96, 110), 3, caps=False)

    U = RENDER // 2
    runes = []  # (cx, cy, h, idx, rot, big)

    def medallion_big(cx, cy):
        R = 132
        well(d, (cx - R - 14, cy - R - 14, cx + R + 14, cy + R + 14), fill=(10, 16, 24, 120))
        # outer stone ring
        well(d, (cx - R, cy - R, cx + R, cy + R), fill=stone_mid, outline=grout, width=13)
        # stone ring bevel arcs
        for a0, a1, col in ((190, 258, stone_lt + (200,)), (272, 340, (84, 90, 90, 170))):
            pts = [(cx + math.cos(math.radians(a)) * (R - 9), cy + math.sin(math.radians(a)) * (R - 9))
                   for a in range(a0, a1 + 1, 6)]
            wline(d, pts, col, 5)
        # segmented ring blocks (radial joints through the stone ring)
        for i in range(12):
            a = i * TAU / 12 + TAU / 24
            wline(d, [(cx + math.cos(a) * 106, cy + math.sin(a) * 106),
                      (cx + math.cos(a) * R, cy + math.sin(a) * R)], (40, 48, 54, 200), 5)
        # dark rune band
        well(d, (cx - 106, cy - 106, cx + 106, cy + 106), fill=(34, 46, 60, 255), outline=grout, width=11)
        wline(d, [(cx - 78, cy), (cx + 78, cy)], (28, 38, 50, 0), 1)
        # inner slate disc
        well(d, (cx - 77, cy - 77, cx + 77, cy + 77), fill=slate_dark, outline=grout, width=9)
        for i in range(8):
            a = i * TAU / 8 + 0.24
            wline(d, [(cx + math.cos(a) * 30, cy + math.sin(a) * 30), (cx + math.cos(a) * 75, cy + math.sin(a) * 75)],
                  (24, 34, 46, 185), 5)
        well(d, (cx - 52, cy - 52, cx + 52, cy + 52), fill=None, outline=(26, 36, 48, 170), width=4)
        # ring runes on the dark band
        for i in range(12):
            a = i * TAU / 12 + TAU / 24
            rx, ry = cx + math.cos(a) * 90, cy + math.sin(a) * 90
            runes.append((rx, ry, 14.5, rng.randrange(len(RUNES)), a + math.pi / 2, "ring"))
        runes.append((cx, cy, 39, rng.randrange(len(RUNES)), 0.0, "big"))

    def medallion_small(cx, cy, rot_off):
        R = 70
        well(d, (cx - R - 10, cy - R - 10, cx + R + 10, cy + R + 10), fill=(10, 16, 24, 110))
        well(d, (cx - R, cy - R, cx + R, cy + R), fill=stone_mid, outline=grout, width=11)
        for i in range(8):
            a = i * TAU / 8 + rot_off
            wline(d, [(cx + math.cos(a) * 48, cy + math.sin(a) * 48), (cx + math.cos(a) * R, cy + math.sin(a) * R)],
                  (40, 48, 54, 200), 4.5)
        well(d, (cx - 47, cy - 47, cx + 47, cy + 47), fill=slate_dark, outline=grout, width=8)
        runes.append((cx, cy, 23, rng.randrange(len(RUNES)), 0.0, "small"))

    def diamond_tile(cx, cy):
        hd = 52
        pts = [(cx, cy - hd), (cx + hd, cy), (cx, cy + hd), (cx - hd, cy)]
        d.polygon([(px + 8, py + 8) for px, py in pts], fill=(10, 16, 24, 110))
        wpoly(d, pts, stone_mid, grout, 11)
        wline(d, [(cx - 30, cy - 8), (cx - 8, cy - 30)], stone_lt + (190,), 4)
        ih = 35
        ip = [(cx, cy - ih), (cx + ih, cy), (cx, cy + ih), (cx - ih, cy)]
        wpoly(d, ip, slate_dark, grout, 8)
        runes.append((cx, cy, 19, rng.randrange(len(RUNES)), 0.0, "small"))

    # big medallions on the period corners, small medallions on edge midpoints, diamonds at centres
    for i in range(3):
        for j in range(3):
            medallion_big(i * U, j * U)
    for i in range(3):
        for j in range(2):
            medallion_small(i * U + U // 2, j * U + 0, 0.2)
            medallion_small(i * U + 0, j * U + U // 2, 0.55)
            medallion_small(i * U + U, j * U + U // 2, 0.55)
    for i in range(2):
        for j in range(2):
            diamond_tile(i * U + U // 2, j * U + U // 2)

    # small connector diamonds at the big-medallion diagonals? keep the four main diamonds
    # ---- runes: crisp on base + glow layer ----
    glow = Image.new("RGB", (RENDER, RENDER), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for (cx, cy, h, idx, rot, tier) in runes:
        if tier == "big":
            w, gw = 6.2, 14
        elif tier == "ring":
            w, gw = 4.4, 9
        else:
            w, gw = 4.8, 10
        for pts in _rune_strokes(cx, cy, h, idx, rot):
            wline(d, pts, (10, 42, 62, 200), w + 4)
            wline(d, pts, (92, 206, 244, 255), w + 1.0)
            wline(d, pts, (206, 246, 255, 255), max(2.0, w * 0.52))
            wline(gd, pts, (74, 180, 226), gw, caps=True)
    glow = wrap_blur_rgb(glow, 12)
    img = add_light(img, glow, 0.78)
    glow2 = wrap_blur_rgb(glow, 36)
    img = add_light(img, glow2, 0.20)

    # stone wear: hairline scratches + patina
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(26):
        x, y = rng.uniform(0, RENDER), rng.uniform(0, RENDER)
        wline(d, [(x, y), (x + rng.uniform(-70, 70), y + rng.uniform(-70, 70))], (16, 22, 30, rng.randint(25, 55)), 3)

    img = add_grain(img, rng, 3.4)
    return finish(img)


# ---------------------------------------------------------------------------
# 6. Bone Catacomb Tiles  ->  Room 6 The Dungeon Cellar  (floor_dungeon_cellar)
# ---------------------------------------------------------------------------

def _draw_skull(d, cx, cy):
    cream = (218, 204, 162, 255)
    cream_lt = (242, 232, 198, 255)
    cream_dk = (160, 146, 110, 255)
    out = (36, 38, 36, 255)
    # shadow
    well(d, (cx - 66 + 7, cy - 78 + 9, cx + 70 + 7, cy + 46 + 9), fill=(16, 18, 18, 105))
    wrr(d, (cx - 44 + 7, cy + 8 + 9, cx + 46 + 7, cy + 76 + 9), 16, fill=(16, 18, 18, 105))
    # jaw
    wrr(d, (cx - 44, cy + 6, cx + 46, cy + 76), 16, cream, out, 8)
    # cranium
    well(d, (cx - 66, cy - 80, cx + 70, cy + 46), fill=cream, outline=out, width=8)
    # merge jaw seam
    wline(d, [(cx - 36, cy + 26), (cx + 38, cy + 26)], cream, 22, caps=False)
    # forehead highlight
    arc_pts = [(cx + math.cos(math.radians(a)) * 52, cy - 18 + math.sin(math.radians(a)) * 50) for a in range(196, 262, 6)]
    wline(d, arc_pts, cream_lt, 7)
    # cheek shading
    wline(d, [(cx - 54, cy + 8), (cx - 34, cy + 28)], cream_dk, 6)
    wline(d, [(cx + 56, cy + 6), (cx + 36, cy + 28)], cream_dk, 6)
    # eye sockets
    for sx in (-1, 1):
        ex = cx + sx * 25
        well(d, (ex - 19, cy - 24, ex + 19, cy + 14), fill=(24, 28, 28, 255), outline=(28, 30, 28, 255), width=6)
        well(d, (ex - 12, cy - 16, ex - 2, cy - 6), fill=(64, 70, 68, 220))
    # nose
    wpoly(d, [(cx, cy + 14), (cx - 11, cy + 34), (cx + 11, cy + 34)], (26, 30, 30, 255))
    # teeth
    for i in range(-2, 3):
        tx = cx + i * 17
        wline(d, [(tx, cy + 52), (tx, cy + 72)], (40, 42, 38, 255), 5)
    # crack on forehead
    wline(d, [(cx + 24, cy - 74), (cx + 14, cy - 50), (cx + 24, cy - 30)], (92, 82, 60, 200), 4)


def _draw_forked_bone(d, cx, cy, mirror=1):
    cream = (216, 202, 160, 255)
    out = (36, 38, 36, 255)
    # shaft
    p0 = (cx - 84 * mirror, cy)
    p1 = (cx + 44 * mirror, cy)
    wline(d, [(p0[0] + 6, p0[1] + 8), (p1[0] + 6, p1[1] + 8)], (16, 18, 18, 100), 40)
    wline(d, [p0, p1], out, 40)
    wline(d, [p0, p1], cream, 24)
    # single knob at outer end
    well(d, (p0[0] - 20, p0[1] - 26, p0[0] + 20, p0[1] + 6), fill=out)
    well(d, (p0[0] - 16, p0[1] - 30, p0[0] + 10, p0[1] - 4), fill=out)
    well(d, (p0[0] - 13, p0[1] - 19, p0[0] + 13, p0[1] + 13), fill=cream)
    well(d, (p0[0] - 10, p0[1] - 23, p0[0] + 5, p0[1] - 8), fill=cream)
    # forked prongs at inner end
    for sy in (-1, 1):
        q = (cx + 94 * mirror, cy + sy * 38)
        m = (cx + 58 * mirror, cy + sy * 20)
        wline(d, [(p1[0] + 6, p1[1] + 8), (q[0] + 6, q[1] + 8)], (16, 18, 18, 100), 34)
        wline(d, [p1, m, q], out, 34)
        wline(d, [p1, m, q], cream, 20)
        well(d, (q[0] - 19, q[1] - 19, q[0] + 19, q[1] + 19), fill=out)
        well(d, (q[0] - 14, q[1] - 14, q[0] + 14, q[1] + 14), fill=cream)
        well(d, (q[0] - 9, q[1] - 10, q[0] + 2, q[1] - 2), fill=(238, 228, 194, 255))
    wline(d, [(p0[0] + 8 * mirror, p0[1] - 7), (p1[0], p1[1] - 7)], (238, 228, 194, 210), 5)


def floor_bone_catacomb():
    rng = random.Random(7106)
    img = Image.new("RGBA", (RENDER, RENDER), (24, 26, 28, 255))
    d = ImageDraw.Draw(img, "RGBA")
    bounds = [round(i * RENDER / 3) for i in range(4)]
    inset = 11
    for r in range(3):
        for c in range(3):
            x0, x1 = bounds[c] + inset, bounds[c + 1] - inset
            y0, y1 = bounds[r] + inset, bounds[r + 1] - inset
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            j = rng.randint(-7, 7)
            col = (78 + j, 88 + j, 88 + j, 255)
            wrr(d, (x0, y0, x1, y1), 30, col, (18, 22, 24, 255), 13)
            # bevel
            wline(d, [(x0 + 34, y0 + 20), (x1 - 34, y0 + 20)], lighten(col, 0.30)[:3] + (200,), 6)
            wline(d, [(x0 + 20, y0 + 34), (x0 + 20, y1 - 34)], lighten(col, 0.18)[:3] + (140,), 5)
            wline(d, [(x0 + 34, y1 - 20), (x1 - 34, y1 - 20)], darken(col, 0.44)[:3] + (185,), 8)
            wline(d, [(x1 - 20, y0 + 34), (x1 - 20, y1 - 34)], darken(col, 0.36)[:3] + (150,), 6)
            # inner carved groove panel
            wrr(d, (x0 + 30, y0 + 30, x1 - 30, y1 - 30), 20, None, darken(col, 0.46)[:3] + (150,), 5)
            wrr(d, (x0 + 34, y0 + 34, x1 - 34, y1 - 34), 18, None, lighten(col, 0.12)[:3] + (55,), 3)
            # pits + hairline cracks
            for _ in range(rng.randint(5, 9)):
                px, py = rng.uniform(x0 + 44, x1 - 44), rng.uniform(y0 + 44, y1 - 44)
                s = rng.uniform(3, 7)
                well(d, (px - s, py - s, px + s, py + s),
                     fill=(darken(col, 0.42) if rng.random() < 0.6 else lighten(col, 0.18))[:3] + (140,))
            if rng.random() < 0.42:
                sx, sy = rng.uniform(x0 + 46, x1 - 90), rng.uniform(y0 + 46, y1 - 90)
                draw_crack(d, sx, sy, sx + rng.uniform(40, 100), sy + rng.uniform(40, 100), darken(col, 0.6), rng,
                           width=4.5, segs=3, alpha=155)

            # etched corner triangles on diagonal-bone cells
            if r in (0, 2) and c in (0, 2):
                for (tx, ty, sx, sy) in ((x0 + 44, y0 + 44, 1, 1), (x1 - 44, y1 - 44, -1, -1)):
                    leg = 66
                    wline(d, [(tx, ty), (tx + sx * leg, ty)], darken(col, 0.5)[:3] + (175,), 4.5)
                    wline(d, [(tx, ty), (tx, ty + sy * leg)], darken(col, 0.5)[:3] + (175,), 4.5)
                    wline(d, [(tx + sx * leg, ty), (tx, ty + sy * leg)], darken(col, 0.5)[:3] + (175,), 4.5)
                    wline(d, [(tx + sx * 22, ty + sy * 22), (tx + sx * 44, ty + sy * 22)], lighten(col, 0.22)[:3] + (130,), 3.5)
                    well(d, (tx + sx * 26 - 5, ty + sy * 26 - 5, tx + sx * 26 + 5, ty + sy * 26 + 5), fill=darken(col, 0.5)[:3] + (170,))

            # ---- bone / skull inlays ----
            if r in (0, 2):
                if c == 1:
                    draw_bone(d, cx, cy, 196, 90, w=25, fill=(216, 202, 160, 255), out=(36, 38, 36, 255), ow=7.5)
                elif c == 0:
                    draw_bone(d, cx, cy, 204, -40, w=25, fill=(216, 202, 160, 255), out=(36, 38, 36, 255), ow=7.5)
                else:
                    draw_bone(d, cx, cy, 204, 40, w=25, fill=(216, 202, 160, 255), out=(36, 38, 36, 255), ow=7.5)
            else:
                if c == 1:
                    _draw_skull(d, cx, cy - 4)
                elif c == 0:
                    _draw_forked_bone(d, cx, cy, mirror=1)
                else:
                    _draw_forked_bone(d, cx, cy, mirror=-1)

    img = add_grain(img, rng, 4.0)
    return finish(img)


# ---------------------------------------------------------------------------
# 7. Rust... no: Ember Forged Grates  ->  Mode 08 0xTREAM Infinite  (floor_infinite)
# ---------------------------------------------------------------------------

def floor_ember_grates():
    rng = random.Random(7107)
    img = Image.new("RGBA", (RENDER, RENDER), (28, 18, 14, 255))
    d = ImageDraw.Draw(img, "RGBA")

    # ---- dark warm stone blocks (4x4) ----
    cell = RENDER // 4
    for r in range(4):
        for c in range(4):
            x0, y0 = c * cell + 8, r * cell + 8
            x1, y1 = (c + 1) * cell - 8, (r + 1) * cell - 8
            j = rng.randint(-10, 10)
            col = (96 + j, 66 + int(j * 0.7), 48 + int(j * 0.5), 255) if rng.random() > 0.3 else (110 + j, 78 + int(j * 0.7), 58 + int(j * 0.5), 255)
            pts = flag_points(x0, y0, x1, y1, rng, r=22, jit=5, n=1)
            wpoly(d, [(px + 5, py + 6) for px, py in pts], (14, 8, 6, 140))
            wpoly(d, pts, col, (30, 18, 14, 255), 13)
            wline(d, [(x0 + 26, y0 + 18), (x1 - 26, y0 + 18)], lighten(col, 0.34)[:3] + (175,), 6)
            wline(d, [(x0 + 18, y0 + 26), (x0 + 18, y1 - 26)], lighten(col, 0.20)[:3] + (120,), 5)
            wline(d, [(x0 + 26, y1 - 18), (x1 - 26, y1 - 18)], darken(col, 0.5)[:3] + (180,), 8)
            for _ in range(4):
                bx, by = rng.uniform(x0 + 36, x1 - 46), rng.uniform(y0 + 36, y1 - 46)
                br = rng.uniform(10, 24)
                wblob(d, [(bx + math.cos(a) * br, by + math.sin(a) * br * 0.65) for a in [i * TAU / 6 for i in range(6)]],
                      (darken(col, 0.24) if rng.random() < 0.55 else lighten(col, 0.14))[:3] + (70,), None, 0)
            if rng.random() < 0.4:
                sx, sy = rng.uniform(x0 + 40, x1 - 70), rng.uniform(y0 + 40, y1 - 70)
                draw_crack(d, sx, sy, sx + rng.uniform(-40, 60), sy + rng.uniform(30, 70), darken(col, 0.62), rng,
                           width=5, segs=3, alpha=150)

    # ---- ember bed inside the grate opening ----
    gx0, gy0, gx1, gy1 = 210, 210, 814, 814          # outer frame
    ix0, iy0, ix1, iy1 = 262, 262, 762, 762          # inner opening
    ember = Image.new("RGBA", (RENDER, RENDER), (0, 0, 0, 0))
    ed = ImageDraw.Draw(ember, "RGBA")
    ed.rectangle((ix0, iy0, ix1, iy1), fill=(52, 16, 8, 255))
    n_cell = 4
    ecw = (ix1 - ix0) / n_cell
    for r in range(n_cell):
        for c in range(n_cell):
            cx0 = ix0 + (c + 0.5) * ecw
            cy0 = iy0 + (r + 0.5) * ecw
            heat = 1.0 - 0.30 * (abs(c - 1.5) + abs(r - 1.5)) / 3.0
            # one large irregular coal + smaller side coals per cell
            for sub in range(3):
                cx = cx0 + (0 if sub == 0 else rng.uniform(-ecw * 0.30, ecw * 0.30))
                cy = cy0 + (0 if sub == 0 else rng.uniform(-ecw * 0.30, ecw * 0.30))
                scale = 0.92 if sub == 0 else rng.uniform(0.42, 0.62)
                rx = ecw * rng.uniform(0.34, 0.47) * scale
                ry = ecw * rng.uniform(0.32, 0.46) * scale
                pts = [(cx + math.cos(a) * rx * rng.uniform(0.78, 1.16), cy + math.sin(a) * ry * rng.uniform(0.78, 1.16))
                       for a in [i * TAU / 9 for i in range(9)]]
                wblob(ed, pts, (138, 38, 12, 255), (40, 10, 6, 255), 9)
                pts2 = [(cx + rng.uniform(-10, 10) + math.cos(a) * rx * 0.72 * rng.uniform(0.78, 1.14),
                         cy + rng.uniform(-10, 10) + math.sin(a) * ry * 0.72 * rng.uniform(0.78, 1.14)) for a in [i * TAU / 8 for i in range(8)]]
                wblob(ed, pts2, (242, 104 + int(48 * heat), 26, 255), None, 0)
                hot_col = (255, 200 + int(38 * heat), 88, 255)
                pts3 = [(cx + rng.uniform(-14, 14) + math.cos(a) * rx * 0.42 * rng.uniform(0.72, 1.16),
                         cy + rng.uniform(-14, 14) + math.sin(a) * ry * 0.42 * rng.uniform(0.72, 1.16)) for a in [i * TAU / 7 for i in range(7)]]
                wblob(ed, pts3, hot_col, None, 0)
                if sub == 0:
                    pts4 = [(cx + rng.uniform(-14, 14) + math.cos(a) * rx * 0.20, cy + rng.uniform(-14, 14) + math.sin(a) * ry * 0.20)
                            for a in [i * TAU / 6 for i in range(6)]]
                    wblob(ed, pts4, (255, 244, 190, 255), None, 0)
            # dark char crevices between cells
            if c < n_cell - 1:
                xline = ix0 + (c + 1) * ecw
                wline(ed, [(xline + rng.uniform(-16, 16), iy0 + r * ecw), (xline + rng.uniform(-16, 16), iy0 + (r + 1) * ecw)],
                      (40, 12, 6, 190), 11)
            if r < n_cell - 1:
                yline = iy0 + (r + 1) * ecw
                wline(ed, [(ix0 + c * ecw, yline + rng.uniform(-16, 16)), (ix0 + (c + 1) * ecw, yline + rng.uniform(-16, 16))],
                      (40, 12, 6, 190), 11)
    # small sparks / bright flecks
    for _ in range(40):
        px = rng.uniform(ix0 + 14, ix1 - 14)
        py = rng.uniform(iy0 + 14, iy1 - 14)
        r = rng.uniform(3, 8)
        well(ed, (px - r, py - r, px + r, py + r), fill=(255, rng.randint(190, 240), rng.randint(70, 140), 230))
    ember = ember.filter(ImageFilter.GaussianBlur(0.6))
    img = Image.alpha_composite(img, ember)

    # warm bloom from the embers over the surrounding stone
    glow1 = wrap_blur_rgb(to_rgba_rgb(ember), 42)
    img = add_light(img, glow1, 0.55)

    d = ImageDraw.Draw(img, "RGBA")

    # ---- iron frame ----
    iron = (88, 80, 72, 255)
    iron_lt = (150, 136, 118, 255)
    iron_dk = (44, 36, 32, 255)
    frame_out = (20, 14, 12, 255)
    beam = 56
    # beams
    for box in ((gx0, gy0, gx1, gy0 + beam), (gx0, gy1 - beam, gx1, gy1), (gx0, gy0, gx0 + beam, gy1), (gx1 - beam, gy0, gx1, gy1)):
        wrr(d, box, 8, iron, frame_out, 12)
    # beam bevels
    wline(d, [(gx0 + 70, gy0 + 12), (gx1 - 70, gy0 + 12)], iron_lt, 6)
    wline(d, [(gx0 + 12, gy0 + 70), (gx0 + 12, gy1 - 70)], iron_lt, 6)
    wline(d, [(gx0 + 70, gy1 - 12), (gx1 - 70, gy1 - 12)], iron_dk, 8)
    wline(d, [(gx1 - 12, gy0 + 70), (gx1 - 12, gy1 - 70)], iron_dk, 8)
    # iron grain/weathering
    for _ in range(26):
        t = rng.uniform(0, 1)
        if rng.random() < 0.5:
            yy = gy0 + rng.choice([16, beam - 16]) + rng.uniform(-4, 4)
            sx = gx0 + 70 + t * (gx1 - gx0 - 140)
            wline(d, [(sx, yy), (sx + rng.uniform(18, 48), yy)], (40, 34, 30, 130), 4)
        else:
            xx = gx0 + rng.choice([16, beam - 16]) + rng.uniform(-4, 4)
            sy = gy0 + 70 + t * (gy1 - gy0 - 140)
            wline(d, [(xx, sy), (xx, sy + rng.uniform(18, 48))], (40, 34, 30, 130), 4)
    # corner caps
    cap = 104
    for (cxr, cyr) in ((gx0, gy0), (gx1 - cap + 8, gy0), (gx0, gy1 - cap + 8), (gx1 - cap + 8, gy1 - cap + 8)):
        wrr(d, (cxr - 4, cyr - 4, cxr + cap + 4, cyr + cap + 4), 14, (96, 86, 76, 255), frame_out, 13)
        wline(d, [(cxr + 14, cyr + 16), (cxr + cap - 14, cyr + 16)], iron_lt, 6)
        wline(d, [(cxr + 14, cyr + 30), (cxr + 14, cyr + cap - 14)], lighten(iron, 0.20)[:3] + (170,), 5)
        wline(d, [(cxr + 16, cyr + cap - 14), (cxr + cap - 16, cyr + cap - 14)], iron_dk, 8)
        rcx, rcy = cxr + cap / 2, cyr + cap / 2
        _draw_rivet(d, rcx, rcy, 18)
    # mid-beam rivets
    for (rx, ry) in ((512, gy0 + beam / 2), (512, gy1 - beam / 2), (gx0 + beam / 2, 512), (gx1 - beam / 2, 512),
                     (360, gy0 + beam / 2), (664, gy0 + beam / 2), (360, gy1 - beam / 2), (664, gy1 - beam / 2),
                     (gx0 + beam / 2, 360), (gx0 + beam / 2, 664), (gx1 - beam / 2, 360), (gx1 - beam / 2, 664)):
        _draw_rivet(d, rx, ry, 12)

    # ---- grate bars over the embers ----
    bar = 22
    for k in range(1, 4):
        p = ix0 + k * (ix1 - ix0) / 4.0
        wrr(d, (p - bar / 2, iy0, p + bar / 2, iy1), 6, (78, 70, 64, 255), (20, 14, 12, 255), 8)
        wline(d, [(p - 4, iy0 + 6), (p - 4, iy1 - 6)], (140, 126, 110, 190), 4)
        wrr(d, (ix0, p - bar / 2, ix1, p + bar / 2), 6, (78, 70, 64, 255), (20, 14, 12, 255), 8)
        wline(d, [(ix0 + 6, p - 4), (ix1 - 6, p - 4)], (140, 126, 110, 190), 4)
    # inner frame lip shadow
    wrr(d, (ix0 - 3, iy0 - 3, ix1 + 3, iy1 + 3), 4, None, (18, 12, 10, 230), 10)

    # gentle inner bloom over bars
    glow2 = wrap_blur_rgb(to_rgba_rgb(ember), 22)
    img = add_light(img, glow2, 0.20)

    img = add_grain(img, rng, 4.0)
    return finish(img)


# ---------------------------------------------------------------------------
# 8. Guild Banner Carpet  ->  Room 7 The Throne Room  (floor_throne_room)
# ---------------------------------------------------------------------------

def _carpet_edges(rng):
    """Return left/right edge x(y) arrays (RENDER+1 samples) with periodic wobble + ragged notches."""
    ys = np.arange(0, RENDER + 1, 4, dtype=np.float32)
    fy = ys / RENDER
    xl = 216 + 11 * np.sin(TAU * 1 * fy + 0.7) + 4 * np.sin(TAU * 2 * fy + 1.9)
    xr = RENDER - 216 + 10 * np.sin(TAU * 1 * fy + 2.2) + 4 * np.sin(TAU * 2 * fy + 0.4)
    notches_left = [(322, 88, 96), (742, 66, 74), (70, 26, 24), (978, 24, 22)]
    notches_right = [(168, 78, 88), (548, 92, 108), (862, 46, 48)]
    for (y0, hw, depth) in notches_left:
        d = np.clip(np.cos(np.clip((ys - y0) / hw, -1, 1) * (math.pi / 2)), 0.0, 1.0) ** 1.4
        xl = xl + depth * d * (0.9 + 0.1 * np.sin(fy * 41.0 + y0))
    for (y0, hw, depth) in notches_right:
        d = np.clip(np.cos(np.clip((ys - y0) / hw, -1, 1) * (math.pi / 2)), 0.0, 1.0) ** 1.4
        xr = xr - depth * d * (0.9 + 0.1 * np.sin(fy * 37.0 + y0 * 1.7))
    return ys, xl, xr


def _draw_crest(d, cx, cy, gold, gold_lt, gold_dk, outline, s=1.3):
    def P(pts):
        return [(cx + x * s, cy + y * s) for x, y in pts]

    def shape(pts, fill=gold, width=6):
        wpoly(d, P(pts), fill, outline, width)

    # top spear / fleur centre
    shape([(0, -86), (16, -44), (7, -26), (-7, -26), (-16, -44)])
    # side petals
    for sd in (-1, 1):
        shape([(sd * 15, -44), (sd * 62, -62), (sd * 88, -34), (sd * 72, -4),
               (sd * 42, 2), (sd * 18, -12)])
        wline(d, P([(sd * 32, -42), (sd * 60, -42), (sd * 72, -26)]), gold_lt, 5)
        wline(d, P([(sd * 88, -34), (sd * 100, -44), (sd * 94, -58)]), gold_dk, 5)
        # outer feather spike
        wpoly(d, P([(sd * 66, -54), (sd * 108, -74), (sd * 88, -34)]), gold_dk, outline, 5)
    # lower leaf / shield point
    shape([(0, 8), (24, 32), (14, 58), (0, 84), (-14, 58), (-24, 32)])
    wline(d, P([(0, 16), (0, 74)]), gold_lt, 4)
    # central medallion ring
    rcx, rcy = P([(0, 3)])[0]
    rr = 27 * s
    well(d, (rcx - rr, rcy - rr, rcx + rr, rcy + rr), fill=(118, 34, 30, 255), outline=outline, width=8)
    well(d, (rcx - rr + 2, rcy - rr + 2, rcx + rr - 2, rcy + rr - 2), fill=None, outline=gold, width=7)
    dr = 10 * s
    well(d, (rcx - dr, rcy - dr, rcx + dr, rcy + dr), fill=gold, outline=gold_dk, width=4)
    # inner ornaments
    for sd in (-1, 1):
        bx, by = P([(sd * 48, 28)])[0]
        rr2 = 6 * s
        well(d, (bx - rr2, by - rr2, bx + rr2, by + rr2), fill=gold, outline=outline, width=4)
        bx2, by2 = P([(sd * 36, -8)])[0]
        rr3 = 4.5 * s
        well(d, (bx2 - rr3, by2 - rr3, bx2 + rr3, by2 + rr3), fill=gold_lt, outline=gold_dk, width=3)


def floor_banner_carpet():
    rng = random.Random(7108)
    # ---- grey flagstone base ----
    img = Image.new("RGBA", (RENDER, RENDER), (30, 30, 34, 255))
    d = ImageDraw.Draw(img, "RGBA")
    rows = 4
    row_h = RENDER / rows
    for r in range(rows):
        y0, y1 = r * row_h, (r + 1) * row_h
        n = 5
        ws = [rng.uniform(0.14, 0.26) for _ in range(n)]
        tot = sum(ws)
        ws = [w / tot * RENDER for w in ws]
        offset = rng.uniform(-120, 40) if r % 2 else rng.uniform(-40, 80)
        x = offset
        for w in ws:
            j = rng.randint(-9, 9)
            col = (96 + j, 100 + j, 104 + j, 255) if rng.random() > 0.28 else (110 + j, 118 + j, 124 + j, 255)
            pts = flag_points(x + 10, y0 + 9, x + w - 10, y1 - 9, rng, r=24, jit=6, n=1)
            wpoly(d, [(px + 4, py + 6) for px, py in pts], (16, 14, 16, 120))
            wpoly(d, pts, col, (32, 32, 36, 255), 12)
            wline(d, [(x + 40, y0 + 22), (x + w - 40, y0 + 22)], lighten(col, 0.22)[:3] + (160,), 5)
            wline(d, [(x + 24, y0 + 42), (x + 24, y1 - 38)], lighten(col, 0.12)[:3] + (110,), 4)
            wline(d, [(x + 40, y1 - 22), (x + w - 40, y1 - 22)], darken(col, 0.4)[:3] + (160,), 7)
            if rng.random() < 0.5:
                sx, sy = rng.uniform(x + 36, x + w - 90), rng.uniform(y0 + 40, y1 - 60)
                draw_crack(d, sx, sy, sx + rng.uniform(-50, 60), sy + rng.uniform(30, 70), darken(col, 0.62), rng,
                           width=4.5, segs=3, alpha=150)
            x += w

    # ---- carpet layer (red runner with ragged edges, gold trim + crest) ----
    # Drawn on an opaque RGB surface so translucent shading blends properly, then masked.
    car = Image.new("RGB", (RENDER, RENDER), (134, 44, 36))
    cd = ImageDraw.Draw(car, "RGBA")
    ys, xl, xr = _carpet_edges(rng)
    pts_left = [(float(xl[i]), float(ys[i])) for i in range(len(ys))]
    pts_right = [(float(xr[i]), float(ys[i])) for i in range(len(ys))]
    poly = pts_left + pts_right[::-1]
    wpoly(cd, poly, (134, 44, 36, 255))

    # fabric shading: wavy darker/lighter bands + vertical folds
    for _ in range(24):
        fy = rng.uniform(0.02, 0.98)
        yy = fy * RENDER
        cx_mid = (float(xl[min(len(ys) - 1, int(yy / 4))]) + float(xr[min(len(ys) - 1, int(yy / 4))])) / 2
        wdt = rng.uniform(140, 270)
        hgt = rng.uniform(26, 70)
        dark = rng.random() < 0.62
        col = (96, 28, 24, rng.randint(45, 85)) if dark else (172, 62, 48, rng.randint(25, 50))
        wblob(cd, [(cx_mid + math.cos(a) * wdt * 0.5 * rng.uniform(0.8, 1.15), yy + math.sin(a) * hgt * 0.5) for a in [i * TAU / 8 for i in range(8)]],
              col, None, 0)
    # soft fabric grain (clipped later by mask)
    for yy in range(0, RENDER, 10):
        wline(cd, [(0, yy), (RENDER, yy)], (40, 12, 10, 9), 3, caps=False)
    for xx in range(0, RENDER, 16):
        wline(cd, [(xx, 0), (xx, RENDER)], (255, 190, 160, 5), 2, caps=False)

    # gold border bands (follow ragged edges)
    def band(xarr, side, wdt=34):
        outer = [(float(xarr[i] + side * 26), float(ys[i])) for i in range(len(ys))]
        inner = [(float(xarr[i] + side * (26 + wdt)), float(ys[i])) for i in range(len(ys))]
        return outer + inner[::-1]

    gold = (194, 146, 66, 255)
    gold_lt = (236, 198, 112, 255)
    gold_dk = (120, 78, 32, 255)
    for xarr, side in ((xl, 1), (xr, -1)):
        wpoly(cd, band(xarr, side), gold, (62, 36, 20, 255), 7)
        # braid / lozenge motif along the band centre
        for yy in range(0, RENDER, 42):
            idx = min(len(ys) - 1, int(yy / 4))
            if side == 1:
                cxm = float(xarr[idx]) + 26 + 17
            else:
                cxm = float(xarr[idx]) - 26 - 17
            dpts = [(cxm, yy - 14), (cxm + 10, yy), (cxm, yy + 14), (cxm - 10, yy)]
            wpoly(cd, dpts, (150, 96, 40, 235), None, 0)
            wline(cd, [(cxm, yy - 9), (cxm + 5, yy), (cxm, yy + 9), (cxm - 5, yy)], (248, 220, 140, 220), 3.5)
            wline(cd, [(cxm, yy + 14), (cxm, yy + 26)], gold_dk, 4)
        # light inner edge + thin inner border line
        wline(cd, [(float(xarr[i] + side * 63), float(ys[i])) for i in range(len(ys))], (92, 28, 22, 230), 4)
        wline(cd, [(float(xarr[i] + side * 74), float(ys[i])) for i in range(len(ys))], (194, 146, 66, 230), 5)
        # outer highlight on the gold band
        wline(cd, [(float(xarr[i] + side * 30), float(ys[i])) for i in range(len(ys))], (236, 198, 112, 190), 4)

    # decorative dark-gold corner scrolls near the crests: small arcs on the runner
    # crest at y=0; wrap copies place the matching half at y=RENDER so the emblem tiles vertically
    _draw_crest(cd, 512, 0, gold, gold_lt, gold_dk, (60, 32, 18, 255))

    # carpet ragged alpha mask from the same edge polygon
    mask = Image.new("L", (RENDER, RENDER), 0)
    ImageDraw.Draw(mask).polygon([(int(x), int(y)) for x, y in poly], fill=255)
    car = car.convert("RGBA")
    car.putalpha(mask)

    # fabric weave mottling + wear & scorch directly into carpet layer pixels (clipped by mask)
    arr = np.asarray(car).astype(np.float32)
    weave = tile_noise(RENDER, rng, cells=22, octaves=2)
    arr[..., :3] = arr[..., :3] * (0.92 + 0.16 * weave[..., None])
    wear = tile_noise(RENDER, rng, cells=5, octaves=3)
    scuff = tile_noise(RENDER, rng, cells=9, octaves=2)
    dark_w = np.clip((wear - 0.58) * 3.2, 0, 1)[..., None]
    arr[..., :3] = arr[..., :3] * (1.0 - dark_w * 0.40)
    dust_w = np.clip((scuff - 0.72) * 2.8, 0, 1)[..., None]
    arr[..., :3] = arr[..., :3] * (1.0 - dust_w * 0.36) + np.array([140, 122, 104], np.float32) * dust_w * 0.36
    car = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    img = Image.alpha_composite(img, car)

    # frayed threads spilling from the notches + a few stones/pebbles on the carpet
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(26):
        yy = rng.uniform(0, RENDER)
        idx = min(len(ys) - 1, int(yy / 4))
        side = rng.choice([-1, 1])
        base_x = float(xl[idx]) if side == -1 else float(xr[idx])
        wline(d, [(base_x + rng.uniform(-10, 10), yy), (base_x + side * rng.uniform(10, 34), yy + rng.uniform(-12, 12))],
              rng.choice([(170, 62, 48, 220), (120, 40, 34, 220), (198, 150, 70, 200)]), rng.choice((3, 4, 4)))
    for _ in range(8):
        px = rng.uniform(380, 640)
        py = rng.uniform(120, 900)
        r = rng.uniform(6, 12)
        well(d, (px - r, py - r * 0.7, px + r, py + r * 0.7), fill=(88, 86, 86, 230), outline=(28, 26, 28, 230), width=4)

    img = add_grain(img, rng, 4.0)
    return finish(img)


GENERATORS = {
    "floor_courtyard": floor_cobweb_flagstones,
    "floor_great_hall": floor_timber_planks,
    "floor_armory": floor_rust_plates,
    "floor_alchemy_lab": floor_toxic_slime,
    "floor_royal_library": floor_mana_runes,
    "floor_dungeon_cellar": floor_bone_catacomb,
    "floor_throne_room": floor_banner_carpet,
    "floor_infinite": floor_ember_grates,
}


# ---------------------------------------------------------------------------
# Preview sheet + index page + hashes
# ---------------------------------------------------------------------------

def _font(size, bold=True):
    for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), ("arialbd.ttf" if bold else "arial.ttf")):
        try:
            return ImageFont.truetype(str(Path("C:/Windows/Fonts") / name), size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_preview_sheet(tiles, out_path):
    """8 tiles shown tiled 2x2 in a 4x2 grid, in the spirit of the reference sheet."""
    cell_w, cell_h = 336, 420
    pad = 26
    head_h = 158
    W = pad + 4 * (cell_w + pad)
    H = head_h + 2 * (cell_h + pad) + 50
    sheet = Image.new("RGB", (W, H), (22, 26, 36))
    d = ImageDraw.Draw(sheet)
    d.text((pad + 8, 26), "Floor Textures — new tile structures", font=_font(38), fill=(246, 190, 76))
    d.text((pad + 8, 82), "Chat vs. Streamer: Dungeon Corp", font=_font(19, False), fill=(176, 184, 200))
    d.text((pad + 8, 112), "8 seamless 512 x 512 px — one per room, shown tiled 2 x 2 to reveal the pattern.",
           font=_font(19, False), fill=(176, 184, 200))
    f_title = _font(22)
    f_sub = _font(16, False)
    for i, name in enumerate([t[0] for t in TILES]):
        if name not in tiles:
            continue
        row, col = divmod(i, 4)
        x0 = pad + col * (cell_w + pad)
        y0 = head_h + row * (cell_h + pad)
        # framed 2x2 tiled preview
        frame = (x0, y0, x0 + cell_w, y0 + cell_h - 82)
        rr_d = ImageDraw.Draw(sheet)
        rr_d.rounded_rectangle(frame, radius=18, fill=(14, 16, 24))
        tile_img = tiles[name].convert("RGB")
        half = (cell_w - 16) // 2
        for ty in range(2):
            for tx in range(2):
                prev = tile_img.resize((half, half), Image.Resampling.LANCZOS)
                px = x0 + 8 + tx * half
                py = y0 + 8 + ty * half
                # round mask only on the outer corners of the whole 2x2 preview
                sheet.paste(prev, (px, py))
        # rounded corner cover mask effect: outline frame
        rr_d.rounded_rectangle(frame, radius=18, outline=(92, 100, 120), width=3)
        title = next(t[1] for t in TILES if t[0] == name)
        label = next(t[2] for t in TILES if t[0] == name)
        tw = d.textlength(title, font=f_title)
        d.text((x0 + (cell_w - tw) / 2, y0 + cell_h - 70), title, font=f_title, fill=(244, 246, 250))
        sub = f"{label}  ·  {name}.png"
        sw = d.textlength(sub, font=f_sub)
        d.text((x0 + (cell_w - sw) / 2, y0 + cell_h - 40), sub, font=f_sub, fill=(160, 172, 190))
    d.text((pad + 8, H - 34), "0xTREAM — generated by tools/generate_floor_structures.py", font=f_sub, fill=(140, 150, 168))
    sheet.save(out_path)
    return out_path


def build_index_html(tiles, out_path, hashes):
    cards = []
    for (name, title, label) in TILES:
        if name not in tiles:
            continue
        sha = hashes.get(name, "")[:12]
        cards.append(f"""
      <article class="card">
        <h2>{title}</h2>
        <p class="sub">{label} · <code>textures/{name}.png</code> · 512×512 RGBA · sha256 {sha}…</p>
        <div class="frame tiled"></div>
        <div class="frame single"></div>
        <p class="tip">Left: tiled 2×2 (seam check). Right: single 512 px tile.</p>
      </article>""")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Floor tile structures — 0xTREAM</title>
<style>
  body {{ margin:0; background:#151a24; color:#e8ecf4; font-family:Segoe UI,Arial,sans-serif; padding:28px 36px 60px; }}
  h1 {{ color:#f6be4c; margin:0 0 4px; font-size:34px; }}
  .lead {{ color:#9aa6ba; margin:0 0 26px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(430px,1fr)); gap:22px; }}
  .card {{ background:#1d2432; border:1px solid #303b52; border-radius:14px; padding:16px 18px 14px; }}
  .card h2 {{ margin:0 0 2px; font-size:19px; }}
  .card .sub {{ margin:0 0 12px; color:#93a0b6; font-size:13px; }}
  code {{ color:#8fd8f5; }}
  .frame {{ border-radius:12px; border:2px solid #46536c; overflow:hidden; display:inline-block; vertical-align:top; }}
  .frame.tiled {{ width:236px; height:236px; background-size:118px 118px; background-repeat:repeat; }}
  .frame.single {{ width:236px; height:236px; margin-left:10px; background-size:236px 236px; }}
  .tip {{ color:#7f8ca3; font-size:12px; margin:8px 0 0; }}
</style></head><body>
  <h1>Floor Textures</h1>
  <p class="lead">New tile structures for 8 arena rooms · seamless 512 × 512 px · shown tiled 2 × 2 and as a single tile.</p>
  <div class="grid">{''.join(cards)}
  </div>
<script>
  const imgs = {json.dumps({n: f"{n}.png" for n in tiles})};
  document.querySelectorAll('.card').forEach(c => {{
    const m = c.querySelector('code').textContent.match(/floor_[a-z_]+/);
    const url = imgs[m[0]];
    c.querySelectorAll('.frame').forEach(f => f.style.backgroundImage = `url("${{url}}")`);
  }});
</script>
</body></html>"""
    out_path.write_text(html, encoding="utf-8")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate seamless floor tile structures for 0xTREAM rooms")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="Output directory (default art_src/work/floor_structures)")
    ap.add_argument("--only", action="append", default=None, help="Only generate this tile name (repeatable)")
    ap.add_argument("--no-preview", action="store_true", help="Skip preview sheet / html")
    args = ap.parse_args(argv)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    names = [t[0] for t in TILES if (args.only is None or t[0] in args.only)]
    tiles = {}
    for name in names:
        img = GENERATORS[name]()
        fp = out_dir / f"{name}.png"
        img.save(fp)
        tiles[name] = img
        print(f"[floor] {name}: {img.size} {img.mode} -> {fp}")

    if not args.no_preview:
        # for the preview include already-built siblings so partial rebuilds stay complete
        for (name, _, _) in TILES:
            if name not in tiles and (out_dir / f"{name}.png").exists():
                tiles[name] = Image.open(out_dir / f"{name}.png").convert("RGBA")
        hashes = {n: sha256_file(out_dir / f"{n}.png") for n in tiles}
        build_preview_sheet(tiles, out_dir / "preview.png")
        build_index_html(tiles, out_dir / "index.html", hashes)
        manifest = {
            "tiles": [
                {"name": n, "title": t, "reference": ref,
                 "size": list(tiles[n].size), "sha256": sha256_file(out_dir / f"{n}.png")}
                for (n, t, ref) in TILES if n in tiles
            ]
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"[floor] preview -> {out_dir / 'preview.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
