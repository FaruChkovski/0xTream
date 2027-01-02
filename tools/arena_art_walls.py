"""Wall-bay painters for the expanded arena (2 x 2 atlas, 512 px bays).

Each theme paints four variants of a 512 x 512 bay (rendered at 2x and
downsampled): index 0 is the plain wall, 1-3 add a feature kept inside the
upper area (y 40..300) so floor props and banners never cover the focal art.
The bottom ~40 px is hidden by the skirting board in game.
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageFilter

from arena_art_common import *  # noqa: F401,F403


BAY = 512
K = 2


# ---------------------------------------------------------------------------
# Base wall masonry
# ---------------------------------------------------------------------------

def _jitter(rnd, col, amt=10, alpha=None):
    c = rgba(col)
    n = rnd.randint(-amt, amt)
    return (clamp8(c[0] + n), clamp8(c[1] + n), clamp8(c[2] + n), c[3] if alpha is None else alpha)


def _bevel(sd, x0, y0, x1, y1, r, lit, shade, w=3.0):
    """Inner bevel lines on a brick / plate (top-left lit, bottom-right shaded)."""
    sd.ln([(x0 + r, y0 + w), (x1 - r, y0 + w)], a(lit, 120), w)
    sd.ln([(x0 + w, y0 + r), (x0 + w, y1 - r)], a(lit, 90), w)
    sd.ln([(x0 + r, y1 - w), (x1 - r, y1 - w)], a(shade, 110), w)
    sd.ln([(x1 - w, y0 + r), (x1 - w, y1 - r)], a(shade, 80), w)


def brick_base(sd, rnd, cols, rows, palette, mortar, *, gap=9, r=10, ow=5.5,
               bevel=True, jitter=10, size_off=0.0, highlight=None):
    sd.rect((0, 0, BAY, BAY), mortar, outline=None)
    row_h = BAY / float(rows)
    w = BAY / float(cols)
    for rr_ in range(rows):
        y0 = rr_ * row_h + gap * 0.5
        y1 = (rr_ + 1) * row_h - gap * 0.5
        off = 0.5 if rr_ % 2 else 0.0
        for cc in range(-1, cols + 1):
            dx = rnd.uniform(-size_off, size_off)
            x0 = cc * w + off * w + gap * 0.5 + dx
            x1 = x0 + w - gap
            col = _jitter(rnd, rnd.choice(palette), jitter)
            sd.rr((x0, y0, x1, y1), r, col, INK, ow)
            if bevel:
                _bevel(sd, x0, y0, x1, y1, r, highlight or lighten(col, 0.30), darken(col, 0.28), 2.6)
            # small notches / wear on some bricks
            if rnd.random() < 0.38:
                nx = rnd.uniform(x0 + w * 0.25, x1 - w * 0.25)
                ny = rnd.uniform(y0 + (y1 - y0) * 0.3, y1 - (y1 - y0) * 0.3)
                sd.ln([(nx - 7, ny), (nx + 5, ny + rnd.choice([-4, 3, 5]))], a(darken(col, 0.42), 130), 2.4)


def plank_base(sd, rnd, palette, edge, *, planks=12, grain=None, nails=True, nail_col=GOLD, ow=5.5):
    sd.rect((0, 0, BAY, BAY), edge, outline=None)
    pw = BAY / float(planks)
    for i in range(planks):
        x0 = i * pw + 2.0
        x1 = (i + 1) * pw - 2.0
        col = _jitter(rnd, rnd.choice(palette), 8)
        sd.rr((x0, -6, x1, BAY + 6), 5, col, INK, ow)
        # lit left edge + shaded right edge
        sd.ln([(x0 + 5, 0), (x0 + 5, BAY)], a(lighten(col, 0.32), 90), 4, caps=False)
        sd.ln([(x1 - 5, 0), (x1 - 5, BAY)], a(darken(col, 0.32), 110), 4, caps=False)
        # grain lines
        gcol = grain or darken(col, 0.30)
        for _ in range(3):
            gx = rnd.uniform(x0 + 8, x1 - 8)
            pts = [(gx, 0)]
            y = 0.0
            while y < BAY:
                y += rnd.uniform(36, 70)
                pts.append((gx + rnd.uniform(-3.5, 3.5), y))
            sd.ln(pts, a(gcol, 115), 2.2, caps=False)
        if rnd.random() < 0.45:
            kx, ky = rnd.uniform(x0 + 12, x1 - 12), rnd.uniform(40, BAY - 40)
            sd.ell(kx, ky, 4.5, 7.0, a(darken(col, 0.36), 190), None)
            sd.ell(kx - 1, ky - 1.5, 1.6, 2.2, a(darken(col, 0.55), 190), None)
        if nails:
            for ny in (16, BAY - 16):
                sd.ell(x0 + pw * 0.5 - 3, ny, 4.2, 4.2, nail_col, INK, 2.4)
                sd.ell(x0 + pw * 0.5 - 2.0, ny - 1.0, 1.3, 1.3, a(WHITE, 190), None)
    # horizontal seam bands
    for ny in (16, BAY - 16):
        sd.ln([(0, ny), (BAY, ny)], a(edge, 150), 3, caps=False)


def panel_base(sd, rnd, cols, rows, palette, groove, *, gap=14, r=10, ow=5.5, rivets=True,
               rivet_col=None, diagonal=True, highlight=None):
    sd.rect((0, 0, BAY, BAY), groove, outline=None)
    w = BAY / float(cols)
    h = BAY / float(rows)
    for rr_ in range(rows):
        for cc in range(cols):
            x0 = cc * w + gap * 0.5
            y0 = rr_ * h + gap * 0.5
            x1 = (cc + 1) * w - gap * 0.5
            y1 = (rr_ + 1) * h - gap * 0.5
            col = _jitter(rnd, rnd.choice(palette), 7)
            sd.rr((x0, y0, x1, y1), r, col, INK, ow)
            _bevel(sd, x0, y0, x1, y1, r, highlight or lighten(col, 0.32), darken(col, 0.3), 2.8)
            if diagonal:
                for dy in (-18, 36):
                    sd.ln([(x0 + w * 0.34, y0 + h * 0.46 + dy), (x0 + w * 0.56, y0 + h * 0.20 + dy)],
                          a(WHITE, 42), 5)
            if rivets:
                rc = rivet_col or lighten(col, 0.35)
                m = 15.0
                for rx, ry in ((x0 + m, y0 + m), (x1 - m, y0 + m), (x0 + m, y1 - m), (x1 - m, y1 - m)):
                    rivet(sd, rx, ry, 4.6, rc, INK, 2.2)


def rune_glow(sd, x, y, col, r=7.0):
    glow_halo(sd, x, y, r * 3.4, r * 3.4, col, layers=4, alpha=72)
    sd.ell(x, y, r, r, lighten(col, 0.45), None)
    sd.ell(x, y, r * 0.5, r * 0.5, a(WHITE, 230), None)


def iron_bracket(sd, x, y, flip=1):
    """Small dark bracket used under sconces / lamps."""
    sd.poly([(x - 16 * flip, y), (x + 16 * flip, y), (x + 10 * flip, y + 14), (x - 4 * flip, y + 14)], STEEL_DARK, INK, 4)


def wall_lantern(sd, cx, cy, glow=ORANGE, scale=1.0, body=STEEL_DARK):
    s = scale
    glow_halo(sd, cx, cy, 92 * s, 92 * s, glow, layers=5, alpha=72)
    # bracket
    sd.rr((cx - 10 * s, cy - 78 * s, cx + 10 * s, cy - 44 * s), 6 * s, body, INK, 4.5)
    # cap + base
    sd.poly([(cx - 34 * s, cy - 30 * s), (cx, cy - 54 * s), (cx + 34 * s, cy - 30 * s)], body, INK, 5)
    sd.rr((cx - 26 * s, cy - 32 * s, cx + 26 * s, cy + 34 * s), 9 * s, lighten(glow, 0.55), INK, 5)
    sd.rr((cx - 13 * s, cy - 24 * s, cx + 13 * s, cy + 26 * s), 8 * s, lighten(glow, 0.78), None)
    sd.rr((cx - 32 * s, cy + 30 * s, cx + 32 * s, cy + 46 * s), 7 * s, body, INK, 5)
    sd.ell(cx, cy + 52 * s, 7 * s, 7 * s, GOLD, INK, 3.5)
    # glints
    sd.sparkle(cx - 30 * s, cy - 6 * s, 9 * s, a(WHITE, 220))
    sd.sparkle(cx + 34 * s, cy + 26 * s, 6 * s, a(WHITE, 180))


# ---------------------------------------------------------------------------
# COURTYARD - grey-blue stone bricks + moss
# ---------------------------------------------------------------------------

def _leaves(sd, rnd, cx, cy, r, cols, n=7):
    for i in range(n):
        ang = rnd.uniform(0, math.tau)
        d = rnd.uniform(0.15, 0.85) * r
        lx, ly = cx + math.cos(ang) * d, cy + math.sin(ang) * d * 0.8
        lr = rnd.uniform(0.24, 0.38) * r
        col = rnd.choice(cols)
        sd.ell(lx, ly, lr * 1.25, lr, col, INK, 4.0)
        sd.ell(lx - lr * 0.3, ly - lr * 0.25, lr * 0.45, lr * 0.28, a(lighten(col, 0.4), 170), None)


def _moss_patch(sd, rnd, cx, cy, rx, ry, cols):
    pts = []
    n = 11
    for i in range(n):
        ang = math.tau * i / n
        f = rnd.uniform(0.72, 1.12)
        pts.append((cx + math.cos(ang) * rx * f, cy + math.sin(ang) * ry * f))
    sd.blob(pts, cols[0], INK, 4.5)
    sd.blob([(cx + (x - cx) * 0.62 - rx * 0.10, cy + (y - cy) * 0.52 - ry * 0.14) for x, y in pts],
            cols[1], None, 0)
    for _ in range(5):
        sd.ell(cx + rnd.uniform(-rx, rx) * 0.6, cy + rnd.uniform(-ry, ry) * 0.5, 3.2, 3.2, a(lighten(cols[1], 0.4), 200), None)


def draw_courtyard(sd, rnd, variant):
    palette = [(126, 134, 146), (112, 121, 135), (138, 142, 150), (104, 114, 128), (131, 138, 145)]
    brick_base(sd, rnd, 6, 9, palette, (46, 50, 66), gap=10, r=11, ow=5.5, jitter=9)
    moss = [(74, 128, 82), (104, 162, 96)]
    if variant == 0:
        for cx, cy, rx, ry in ((96, 330, 46, 24), (420, 118, 52, 26), (250, 470, 70, 26)):
            _moss_patch(sd, rnd, cx, cy, rx, ry, moss)
    elif variant == 1:
        # mossy ivy corner + cracked block
        _moss_patch(sd, rnd, 150, 180, 96, 68, moss)
        _leaves(sd, rnd, 148, 164, 86, [(94, 168, 100), (62, 148, 86), (128, 190, 112)], n=9)
        sd.ln([(300, 240), (322, 280), (306, 318), (336, 356)], INK, 8)
        sd.ln([(300, 240), (322, 280), (306, 318), (336, 356)], (60, 66, 82), 3.5)
        _moss_patch(sd, rnd, 330, 368, 44, 26, moss)
    elif variant == 2:
        # round-arched barred window with candle glow
        round_window(sd, 256, 168, 156, 214, (150, 156, 168), (255, 214, 120), (240, 168, 74),
                     glow=ORANGE, cols=2, rows=2, ow=7, sill=(128, 136, 150), streak=True, glow_alpha=52)
        for bx in (-34, 0, 34):
            sd.ln([(256 + bx, 118), (256 + bx, 262)], INK, 9, caps=False)
            sd.ln([(256 + bx, 118), (256 + bx, 262)], STEEL_DARK, 4, caps=False)
        _moss_patch(sd, rnd, 256, 276, 112, 18, moss)
        _leaves(sd, rnd, 170, 120, 34, [(94, 168, 100), (62, 148, 86)], n=5)
    else:
        # stone lantern bracket over mossy ledge
        wall_lantern(sd, 256, 158, ORANGE, 1.18)
        _moss_patch(sd, rnd, 170, 250, 46, 20, moss)
        _moss_patch(sd, rnd, 346, 250, 42, 18, moss)
        _leaves(sd, rnd, 370, 250, 34, [(94, 168, 100), (62, 148, 86), (128, 190, 112)], n=6)


# ---------------------------------------------------------------------------
# GREAT HALL - warm vertical planks with iron studs
# ---------------------------------------------------------------------------

def draw_great_hall(sd, rnd, variant):
    palette = [(154, 100, 62), (142, 92, 58), (166, 110, 68), (134, 86, 54)]
    plank_base(sd, rnd, palette, (60, 36, 26), planks=12, nail_col=(236, 176, 74), ow=5.5)
    if variant == 0:
        # two woven wood roundels
        for cy in (150, 350):
            sd.ell(256, cy, 34, 34, (176, 120, 74), INK, 5.5)
            sd.ell(256, cy, 22, 22, None, a(darken((176, 120, 74), 0.34), 220), 4)
            sd.ell(256, cy, 9, 9, (236, 176, 74), INK, 3.5)
    elif variant == 1:
        # hanging heater shield with crossed mops
        sd.ln([(196, 78), (318, 250)], INK, 16)
        sd.ln([(196, 78), (318, 250)], (214, 186, 142), 10)
        sd.ln([(316, 78), (194, 250)], INK, 16)
        sd.ln([(316, 78), (194, 250)], (214, 186, 142), 10)
        for hx, hy in ((196, 78), (316, 78)):
            sd.ell(hx, hy, 15, 15, (196, 110, 70), INK, 5.5)
            sd.ell(hx, hy, 7.5, 7.5, (236, 176, 74), INK, 3)
        shield_shape(sd, 256, 168, 132, 156, (126, 62, 132), (236, 176, 74), INK, 6.5,
                     emblem=lambda s, cx, cy, r: mop_emblem(s, cx, cy, r * 0.95, cloth=PURPLE_LIGHT, band=GOLD, ow=3.5), emblem_scale=0.62)
    elif variant == 2:
        # round stained-glass window, warm
        round_window(sd, 256, 160, 168, 206, (92, 58, 40), (255, 206, 112), (232, 140, 66),
                     glow=GOLD_LIGHT, cols=2, rows=3, ow=7.5, sill=(236, 176, 74), streak=True, glow_alpha=66)
        # inner radial spokes to make it read round
        for ang in (-50, 50):
            r = math.radians(ang)
            sd.ln([(256, 84), (256 + math.sin(r) * 78, 84 + math.cos(r) * 78)], a(INK, 170), 6, caps=False)
        sd.rr((176, 262, 336, 284), 9, (236, 176, 74), INK, 5.5)
    else:
        # crossed golden candelabra / sconce with two flames and garland
        for sx in (-70, 70):
            cx = 256 + sx
            sd.rr((cx - 8, 118, cx + 8, 214), 6, GOLD, INK, 5)
            sd.rr((cx - 30, 206, cx + 30, 222), 7, GOLD, INK, 5)
            sd.ell(cx, 108, 15, 20, (255, 220, 120), INK, 5)
            sd.ell(cx, 114, 8, 11, (255, 246, 200), None)
            glow_halo(sd, cx, 108, 60, 60, ORANGE, layers=4, alpha=56)
        sd.arc((186, 128, 326, 300), 20, 160, (102, 160, 92), 11)
        for i in range(5):
            t = i / 4.0
            gx = 256 + (t - 0.5) * 136
            gy = 246 + math.sin(t * math.pi) * 58
            sd.ell(gx, gy, 11, 9, (236, 176, 74), INK, 4)
            sd.ell(gx - 3, gy - 2, 3.5, 3, a(WHITE, 180), None)


# ---------------------------------------------------------------------------
# ARMORY - riveted steel plates, banners of blades
# ---------------------------------------------------------------------------

def draw_armory(sd, rnd, variant):
    palette = [(118, 132, 158), (106, 120, 146), (126, 140, 168), (98, 112, 136)]
    panel_base(sd, rnd, 4, 5, palette, (44, 50, 72), gap=16, r=11, ow=5.5, rivet_col=(178, 190, 212))
    steel, bright, gold = (150, 164, 190), (214, 224, 240), (236, 176, 74)
    if variant == 0:
        # stencilled chevrons
        for i in range(3):
            y = 168 + i * 62
            sd.ln([(210, y + 24), (256, y), (302, y + 24)], a(INK, 130), 13)
            sd.ln([(210, y + 24), (256, y), (302, y + 24)], a(bright, 150), 6)
    elif variant == 1:
        # crossed swords + round shield
        for s in (-1, 1):
            sd.ln([(256 - s * 94, 90), (256 + s * 72, 252)], INK, 24)
            sd.ln([(256 - s * 94, 90), (256 + s * 72, 252)], bright, 15)
            sd.ln([(256 + s * 72, 252), (256 + s * 102, 276)], INK, 15)
            sd.ln([(256 + s * 72, 252), (256 + s * 102, 276)], gold, 8)
            sd.ln([(256 + s * 26, 194), (256 + s * 58, 172)], INK, 22)
            sd.ln([(256 + s * 26, 194), (256 + s * 58, 172)], gold, 12)
        sd.ell(256, 172, 58, 58, (94, 112, 150), INK, 6.5)
        sd.ell(256, 172, 42, 42, (126, 146, 186), INK, 4.5)
        sd.ell(256, 172, 16, 16, gold, INK, 4.5)
        sd.ell(250, 166, 6, 6, a(WHITE, 180), None)
    elif variant == 2:
        # arrow-slit window with cool daylight
        glow_halo(sd, 256, 168, 96, 118, (160, 214, 255), layers=4, alpha=46)
        sd.rr((206, 62, 306, 278), 44, (76, 88, 118), INK, 7)
        sd.rr((224, 78, 288, 264), 30, (176, 220, 255), INK, 5)
        for bx in (240, 256, 272):
            sd.ln([(bx, 82), (bx, 260)], INK, 8, caps=False)
            sd.ln([(bx, 82), (bx, 260)], (98, 112, 142), 4, caps=False)
        sd.rr((180, 262, 332, 286), 9, steel, INK, 6)
        for rx in (192, 256, 320):
            rivet(sd, rx, 274, 4.5, bright)
    else:
        # crossed axes over a round target with rivets
        sd.ell(256, 168, 78, 78, steel, INK, 6.5)
        sd.ell(256, 168, 62, 62, (196, 68, 76), INK, 4.5)
        sd.ell(256, 168, 44, 44, (236, 226, 210), INK, 4.5)
        sd.ell(256, 168, 24, 24, (196, 68, 76), INK, 4)
        sd.ell(256, 168, 8, 8, gold, INK, 3)
        for s in (-1, 1):
            sd.ln([(256 - s * 84, 262), (256 + s * 56, 86)], INK, 18)
            sd.ln([(256 - s * 84, 262), (256 + s * 56, 86)], (150, 110, 74), 10)
            blade = [(256 + s * 56, 86), (256 + s * 44, 62), (256 + s * 96, 72), (256 + s * 86, 108)]
            sd.poly(blade, bright, INK, 5.5)


# ---------------------------------------------------------------------------
# ALCHEMY LAB - violet stone + glowing brews
# ---------------------------------------------------------------------------

def _flask(sd, cx, cy, s, liquid, liquid2=None):
    liquid2 = liquid2 or lighten(liquid, 0.35)
    glow_halo(sd, cx, cy, 76 * s, 76 * s, liquid, layers=4, alpha=60)
    # neck
    sd.rr((cx - 13 * s, cy - 62 * s, cx + 13 * s, cy - 16 * s), 6 * s, (206, 220, 246), INK, 5.5)
    # body
    sd.ell(cx, cy + 12 * s, 48 * s, 46 * s, (176, 196, 236), INK, 6)
    # liquid fill (lower part)
    sd.chord((cx - 42 * s, cy - 30 * s, cx + 42 * s, cy + 54 * s), 0, 180, liquid, None)
    sd.ell(cx, cy + 13 * s, 42 * s, 29 * s, liquid, None)
    sd.ell(cx, cy + 3 * s, 36 * s, 12 * s, liquid2, None)
    # neck + lip over liquid
    sd.rr((cx - 13 * s, cy - 62 * s, cx + 13 * s, cy - 14 * s), 6 * s, None, INK, 5.5)
    sd.ell(cx, cy - 64 * s, 20 * s, 10 * s, (196, 160, 110), INK, 5)
    # outline ring redraw + bubbles
    sd.ell(cx, cy + 12 * s, 48 * s, 46 * s, None, INK, 6)
    for bx, by, br in ((-14, 18, 7), (10, 28, 5), (18, 10, 4)):
        sd.ell(cx + bx * s, cy + by * s, br * s, br * s, a(WHITE, 170), INK, 2.6)
    sd.ln([(cx - 30 * s, cy - 6 * s), (cx - 18 * s, cy - 26 * s)], a(WHITE, 150), 7 * s)
    # sparkles
    sd.sparkle(cx + 58 * s, cy - 44 * s, 11 * s, lighten(liquid, 0.55))
    sd.sparkle(cx - 56 * s, cy + 34 * s, 8 * s, lighten(liquid, 0.55))


def draw_alchemy_lab(sd, rnd, variant):
    palette = [(88, 84, 140), (78, 76, 128), (98, 92, 152), (72, 72, 120), (86, 80, 134)]
    brick_base(sd, rnd, 5, 8, palette, (34, 30, 62), gap=10, r=12, ow=5.5, jitter=9)
    # glowing crystal veins in the mortar
    for _ in range(14):
        x, y = rnd.uniform(20, 492), rnd.uniform(20, 492)
        col = rnd.choice([(80, 220, 190), (150, 230, 90), (190, 120, 255)])
        sd.ln([(x, y), (x + rnd.uniform(-16, 16), y + rnd.uniform(10, 20))], a(col, 90), 3)
    if variant == 0:
        rune_glow(sd, 170, 150, (90, 224, 196), 8)
        rune_glow(sd, 342, 150, (190, 130, 255), 8)
        rune_glow(sd, 256, 300, (150, 230, 90), 7)
    elif variant == 1:
        # shelf of three bubbling flasks
        sd.rr((120, 214, 392, 234), 8, (120, 82, 58), INK, 5.5)
        _flask(sd, 174, 140, 0.72, (96, 222, 176))
        _flask(sd, 256, 126, 0.86, (168, 120, 248))
        _flask(sd, 340, 142, 0.70, (150, 230, 96))
        sd.ln([(120, 234), (392, 234)], a(INK, 160), 5)
    elif variant == 2:
        # giant crystal cluster with rune ring
        sd.ell(256, 168, 104, 104, None, a((150, 120, 255), 160), 9)
        sd.ell(256, 168, 84, 84, None, a((90, 224, 196), 130), 5)
        for ang in range(0, 360, 45):
            r = math.radians(ang)
            rune_glow(sd, 256 + math.cos(r) * 104, 168 + math.sin(r) * 104, (150, 230, 90) if ang % 90 else (190, 130, 255), 6)
        for cx, cy, w, h, col in (
            (256, 168, 44, 122, (172, 126, 250)), (214, 186, 32, 86, (102, 226, 200)),
            (298, 186, 32, 86, (150, 234, 110)), (234, 196, 24, 62, (214, 160, 255)),
            (280, 198, 24, 60, (120, 224, 216)),
        ):
            pts = [(cx, cy - h * 0.56), (cx + w * 0.5, cy - h * 0.1), (cx + w * 0.42, cy + h * 0.46),
                   (cx - w * 0.42, cy + h * 0.46), (cx - w * 0.5, cy - h * 0.1)]
            sd.poly(pts, col, INK, 5.5)
            sd.ln([(cx, cy - h * 0.44), (cx - w * 0.16, cy + h * 0.34)], a(WHITE, 120), 4)
            sd.ln([(cx, cy - h * 0.44), (cx + w * 0.02, cy + h * 0.34)], a(darken(col, 0.3), 150), 3)
    else:
        # copper pipework with a glowing valve
        pipe, pipe_hi = (196, 134, 86), (238, 184, 126)
        for pts in ([(64, 112), (200, 112), (200, 200), (256, 200)], [(448, 232), (318, 232), (318, 140), (256, 140)]):
            sd.ln(pts, INK, 26)
            sd.ln(pts, pipe, 17)
            sd.ln([(x, y - 4) for x, y in pts], pipe_hi, 5)
        for px, py in ((112, 112), (200, 112), (392, 232), (318, 232)):
            sd.ell(px, py, 19, 19, pipe_hi, INK, 6)
            sd.ell(px, py, 8, 8, (120, 82, 58), INK, 3.5)
        sd.ell(256, 170, 42, 42, (120, 82, 58), INK, 6.5)
        sd.ell(256, 170, 27, 27, (96, 222, 176), INK, 5)
        sd.ell(248, 162, 9, 9, a(WHITE, 190), None)
        glow_halo(sd, 256, 170, 80, 80, (96, 222, 176), layers=4, alpha=54)
        rune_glow(sd, 130, 268, (150, 230, 90), 6)
        rune_glow(sd, 384, 274, (190, 130, 255), 6)


# ---------------------------------------------------------------------------
# ROYAL LIBRARY - dark wood shelves, colourful book spines, gold
# ---------------------------------------------------------------------------

BOOK_COLS = [
    (206, 70, 76), (236, 176, 74), (86, 160, 186), (128, 96, 184), (232, 140, 72),
    (96, 172, 124), (232, 214, 170), (166, 86, 160), (70, 122, 176), (244, 196, 96),
]


def _bookshelf_rows(sd, rnd, y0, y1, rows=4, skip=None):
    wood, wood_d = (104, 64, 44), (72, 42, 32)
    sd.rect((0, y0 - 8, BAY, y1 + 8), wood_d, outline=None)
    rh = (y1 - y0) / float(rows)
    for r in range(rows):
        ry0 = y0 + r * rh
        ry1 = ry0 + rh - 12
        # shelf back
        sd.rect((10, ry0, BAY - 10, ry1), (54, 34, 34), outline=None)
        x = 16.0 + rnd.uniform(0, 8)
        while x < BAY - 20:
            if skip and skip(r, x):
                x += 44
                continue
            bw = rnd.uniform(20, 33)
            bh = rnd.uniform(rh * 0.56, rh * 0.86)
            col = _jitter(rnd, rnd.choice(BOOK_COLS), 8)
            if x + bw > BAY - 14:
                break
            sd.rr((x, ry1 - bh, x + bw - 3, ry1), 4.5, col, INK, 4.2)
            sd.ln([(x + 5, ry1 - bh + 6), (x + 5, ry1 - 6)], a(lighten(col, 0.42), 130), 3.2, caps=False)
            sd.ln([(x + bw - 8, ry1 - bh + 6), (x + bw - 8, ry1 - 6)], a(darken(col, 0.34), 140), 2.8, caps=False)
            # spine bands + gold label
            by = ry1 - bh * rnd.uniform(0.52, 0.72)
            sd.rr((x + 2, by, x + bw - 5, by + bh * 0.16), 2.5, GOLD, a(INK, 200), 2.4)
            if rnd.random() < 0.5:
                sd.ln([(x + 4, ry1 - bh * 0.2), (x + bw - 7, ry1 - bh * 0.2)], a(GOLD_LIGHT, 160), 2.6, caps=False)
            x += bw + rnd.uniform(1.5, 4.0)
        # shelf board
        sd.rr((4, ry1, BAY - 4, ry1 + 15), 6, wood, INK, 4.8)
        sd.ln([(14, ry1 + 4), (BAY - 14, ry1 + 4)], a(lighten(wood, 0.4), 120), 3, caps=False)
    # side posts
    for x0, x1 in ((0, 16), (BAY - 16, BAY)):
        sd.rr((x0, y0 - 8, x1, y1 + 10), 4, wood, INK, 5)
        sd.ln([(x0 + 5, y0), (x0 + 5, y1)], a(lighten(wood, 0.35), 110), 3.4, caps=False)


def _book_window(sd, rnd, cx=256):
    # Tall arched stained-glass window with dark wood frame, shelves skip around it
    glow = (255, 196, 110)
    glow_halo(sd, cx, 162, 132, 160, glow, layers=5, alpha=56)
    frame, frame_d = (96, 60, 42), (64, 38, 30)
    sd.rr((cx - 96, 36, cx + 96, 286), 84, frame, INK, 8, corners=(True, True, False, False))
    sd.rr((cx - 78, 50, cx + 78, 278), 68, (70, 44, 58), INK, 5.5, corners=(True, True, False, False))
    # stained panes in three vertical lights
    cols = [(255, 200, 112), (236, 140, 76), (132, 112, 210), (96, 190, 200), (240, 224, 170)]
    for i, (lx0, lx1) in enumerate(((cx - 68, cx - 24), (cx - 20, cx + 20), (cx + 24, cx + 68))):
        sd.rr((lx0, 72 + (i % 2) * 10, lx1, 266), 20, cols[i], INK, 4.5, corners=(True, True, False, False))
        sd.rr((lx0 + 6, 84 + (i % 2) * 10, lx1 - 6, 140), 14, cols[(i + 2) % len(cols)], a(INK, 170), 3, corners=(True, True, False, False))
        sd.rr((lx0 + 6, 152, lx1 - 6, 200), 8, cols[(i + 3) % len(cols)], a(INK, 170), 3)
        sd.rr((lx0 + 6, 210, lx1 - 6, 258), 8, cols[(i + 1) % len(cols)], a(INK, 170), 3)
        sd.ln([(lx0 + 10, 238), (lx1 - 10, 96 + (i % 2) * 10)], a(WHITE, 70), 5)
    # mullions
    for bx in (cx - 22, cx + 22):
        sd.ln([(bx, 52), (bx, 278)], frame, 12, caps=False)
        sd.ln([(bx, 52), (bx, 278)], a(INK, 190), 4, caps=False)
    for by in (128, 196):
        sd.ln([(cx - 76, by), (cx + 76, by)], frame, 10, caps=False)
        sd.ln([(cx - 76, by), (cx + 76, by)], a(INK, 170), 3, caps=False)
    sd.ln([(cx, 52), (cx, 72)], frame, 12, caps=False)
    # sill
    sd.rr((cx - 112, 270, cx + 112, 294), 8, (146, 96, 60), INK, 6)
    sd.ln([(cx - 100, 279), (cx + 100, 279)], a(lighten((146, 96, 60), 0.4), 130), 3.4, caps=False)


def draw_royal_library(sd, rnd, variant):
    if variant == 0:
        _bookshelf_rows(sd, rnd, 18, 494, rows=4)
    elif variant == 1:
        _bookshelf_rows(sd, rnd, 18, 494, rows=4, skip=lambda r, x: (r in (0, 1, 2)) and 178 < x < 336)
        _book_window(sd, rnd)
    elif variant == 2:
        # shelves with an arched reading alcove holding a globe + stack of books
        _bookshelf_rows(sd, rnd, 18, 494, rows=4, skip=lambda r, x: (r in (0, 1)) and 150 < x < 362)
        wood = (120, 76, 50)
        sd.rr((136, 58, 376, 284), 20, (48, 30, 38), INK, 7, corners=(True, True, False, False))
        sd.rr((152, 74, 360, 284), 16, (66, 42, 46), INK, 4.5, corners=(True, True, False, False))
        sd.rr((138, 266, 374, 292), 8, wood, INK, 5.5)
        # globe
        sd.ell(238, 186, 52, 52, (86, 160, 186), INK, 6)
        sd.blob([(220, 154), (252, 150), (272, 172), (250, 190), (226, 184), (212, 170)], (112, 184, 120), None, 0)
        sd.blob([(204, 200), (232, 196), (250, 214), (226, 228), (206, 218)], (112, 184, 120), None, 0)
        sd.arc((186, 134, 290, 238), 200, 320, a(WHITE, 130), 6)
        sd.ell(238, 186, 52, 52, None, INK, 6)
        sd.rr((224, 100, 252, 140), 12, (86, 160, 186), INK, 8)
        sd.rr((196, 232, 280, 244), 5, GOLD, INK, 4.5)
        sd.rr((222, 240, 254, 266), 5, (120, 76, 50), INK, 4.5)
        # book stack
        for i, (bc, bw_) in enumerate((((132, 96, 184), 54), ((236, 176, 74), 62), ((206, 70, 76), 58))):
            sd.rr((312 - bw_ * 0.5, 236 - i * 22, 312 + bw_ * 0.5, 254 - i * 22), 4, bc, INK, 4.5)
            sd.ln([(312 - bw_ * 0.5 + 8, 245 - i * 22), (312 + bw_ * 0.5 - 8, 245 - i * 22)], a(GOLD_LIGHT, 150), 2.6, caps=False)
        # candle with glow
        sd.rr((300, 180, 314, 214), 4, (236, 224, 190), INK, 4)
        sd.ell(307, 170, 8, 12, (255, 206, 112), INK, 4)
        sd.ell(307, 173, 4, 6, (255, 246, 200), None)
        glow_halo(sd, 307, 170, 42, 42, ORANGE, layers=4, alpha=54)
        sd.sparkle(170, 130, 10, GOLD_LIGHT)
        sd.sparkle(338, 126, 8, GOLD_LIGHT)
    else:
        # shelf + wall plaque framed with quill & ink bottle
        _bookshelf_rows(sd, rnd, 18, 494, rows=4, skip=lambda r, x: (r in (0, 1)) and 134 < x < 378)
        sd.rr((150, 58, 362, 268), 14, (146, 96, 60), INK, 7.5)
        sd.rr((168, 76, 344, 250), 10, (240, 226, 190), INK, 5)
        glow_halo(sd, 256, 162, 90, 84, GOLD_LIGHT, layers=3, alpha=34)
        # quill
        sd.poly([(200, 226), (286, 92), (322, 84), (318, 118), (244, 218)], (232, 226, 244), INK, 5.5)
        sd.ln([(204, 226), (302, 102)], a(darken((232, 226, 244), 0.36), 210), 4)
        for i in range(4):
            t = i / 3.0
            sd.ln([(232 + t * 52, 184 - t * 54), (244 + t * 52, 196 - t * 54)], a(darken((232, 226, 244), 0.30), 150), 3)
        # ink bottle
        sd.rr((232, 196, 280, 244), 12, (86, 62, 128), INK, 5.5)
        sd.rr((246, 184, 266, 200), 5, (120, 92, 160), INK, 4.5)
        sd.rr((238, 210, 274, 228), 5, (236, 176, 74), a(INK, 210), 3)
        sd.ln([(240, 202), (250, 198)], a(WHITE, 150), 4)
        for cx, cy in ((188, 88), (324, 88), (188, 238), (324, 238)):
            rivet(sd, cx, cy, 5.5, GOLD)
        for cx, cy in ((256, 50), (256, 280)):
            sd.sparkle(cx, cy, 12, GOLD_LIGHT)


# ---------------------------------------------------------------------------
# DUNGEON CELLAR - dark stone bricks, chains, teal torchlight
# ---------------------------------------------------------------------------

def draw_dungeon_cellar(sd, rnd, variant):
    palette = [(86, 92, 108), (74, 80, 98), (96, 102, 118), (68, 74, 92), (80, 86, 102)]
    brick_base(sd, rnd, 5, 8, palette, (28, 30, 44), gap=11, r=9, ow=5.5, jitter=9)
    for _ in range(9):
        x, y = rnd.uniform(30, 482), rnd.uniform(30, 482)
        sd.ln([(x, y), (x + rnd.uniform(-10, 10), y + rnd.uniform(8, 16))], a((24, 26, 40), 150), 3.4)
    if variant == 0:
        # tiled scratched tally marks + damp stain
        for i in range(7):
            x = 168 + i * 16
            sd.ln([(x, 132), (x + rnd.uniform(-3, 3), 196)], a((220, 226, 240), 120), 5)
        sd.ln([(160, 176), (276, 166)], a((220, 226, 240), 110), 5)
    elif variant == 1:
        # small barred window with cold teal moonlight
        glow_halo(sd, 256, 162, 106, 100, (110, 224, 222), layers=5, alpha=52)
        sd.rr((184, 72, 328, 250), 18, (60, 66, 84), INK, 8)
        sd.rr((202, 90, 310, 250), 12, (70, 132, 148), INK, 5.5)
        sd.rr((202, 90, 310, 190), 12, (60, 98, 132), None)
        for bx in range(218, 306, 22):
            sd.ln([(bx, 84), (bx, 252)], INK, 11, caps=False)
            sd.ln([(bx, 88), (bx, 248)], (108, 118, 140), 5.5, caps=False)
        sd.rr((170, 242, 342, 264), 9, (92, 100, 122), INK, 6.5)
        sd.ln([(180, 188), (298, 100)], a(WHITE, 44), 8)
        # moss drips
        for mx, mh in ((196, 26), (242, 34), (296, 22)):
            sd.rr((mx - 9, 252, mx + 9, 252 + mh), 8, (74, 128, 100), INK, 4.5)
    elif variant == 2:
        # heavy chains + padlock hanging from an iron bar
        sd.rr((156, 62, 356, 86), 12, (110, 120, 142), INK, 6.5)
        for rx in (174, 256, 338):
            rivet(sd, rx, 74, 5.5, (178, 190, 212))
        chain(sd, 210, 86, 198, 214, (140, 152, 176), 20, 6.0)
        chain(sd, 304, 86, 312, 186, (140, 152, 176), 20, 6.0)
        # padlock on the shorter chain
        glow_halo(sd, 312, 216, 74, 74, (110, 224, 222), layers=4, alpha=46)
        sd.ell(312, 204, 24, 24, (236, 176, 74), INK, 6)
        sd.ell(312, 208, 11, 11, (60, 66, 84), INK, 3)
        sd.rr((282, 204, 342, 262), 12, (236, 176, 74), INK, 6.5)
        sd.ell(312, 228, 8, 8, INK, None)
        sd.rr((309, 230, 315, 246), 3, INK, None)
        sd.ln([(288, 212), (300, 210)], a(WHITE, 160), 5)
        chain(sd, 198, 214, 198, 250, (140, 152, 176), 20, 6.0)
    else:
        # teal torch sconce in a round iron frame
        glow_halo(sd, 256, 176, 122, 122, (80, 224, 216), layers=5, alpha=58)
        sd.ell(256, 168, 74, 74, (54, 60, 80), INK, 7.5)
        sd.ell(256, 168, 58, 58, (34, 38, 56), INK, 4.5)
        for ang in range(0, 360, 60):
            r = math.radians(ang)
            sd.ln([(256, 168), (256 + math.cos(r) * 56, 168 + math.sin(r) * 56)], (86, 94, 116), 6, caps=False)
        sd.rr((244, 170, 268, 232), 8, (110, 120, 142), INK, 6)
        sd.rr((228, 228, 284, 248), 8, (110, 120, 142), INK, 6)
        # teal flame
        flame = [(256, 104), (278, 146), (284, 178), (256, 204), (228, 178), (234, 146)]
        sd.blob(flame, (70, 214, 204), INK, 5.5)
        sd.blob([(256, 132), (270, 162), (256, 188), (242, 162)], (170, 246, 232), None, 0)
        sd.sparkle(168, 122, 11, (170, 246, 232))
        sd.sparkle(350, 224, 8, (170, 246, 232))


# ---------------------------------------------------------------------------
# THRONE ROOM - plum stone, gold trim, stained glass, crest
# ---------------------------------------------------------------------------

def draw_throne_room(sd, rnd, variant):
    palette = [(112, 62, 92), (100, 54, 84), (124, 70, 100), (94, 50, 82), (118, 66, 96)]
    brick_base(sd, rnd, 5, 9, palette, (42, 22, 42), gap=9, r=8, ow=5.5, jitter=8)
    gold, gold_l, gold_d = (244, 168, 64), (255, 216, 128), (156, 98, 40)
    # thin gold trim line along the top of the wall
    sd.rr((0, 24, BAY, 40), 5, gold, INK, 5)
    sd.ln([(10, 30), (BAY - 10, 30)], a(gold_l, 190), 3.2, caps=False)
    for gx in range(40, BAY, 86):
        sd.ell(gx, 32, 6, 6, (196, 52, 74), INK, 3)
    if variant == 0:
        for cx, cy in ((140, 172), (372, 172), (256, 332)):
            sd.sparkle(cx, cy, 22, a(gold_l, 200), rot=0.3)
    elif variant == 1:
        # pointed gothic stained-glass window
        gothic_window(sd, 256, 168, 168, 226, (122, 70, 104), [(244, 168, 64), (176, 68, 164), (236, 92, 122), (116, 82, 196), (255, 214, 128)],
                      glow=(236, 150, 240), ow=7.5, sill=(238, 176, 80), glass_pool=(96, 48, 128))
        # rose accent at the apex
        sd.ell(256, 78, 15, 15, (236, 92, 122), INK, 5)
        sd.ell(256, 78, 6, 6, gold_l, None)
    elif variant == 2:
        # royal crest: crown over shield with crossed sceptres
        for s in (-1, 1):
            sd.ln([(256 - s * 96, 252), (256 + s * 74, 84)], INK, 14)
            sd.ln([(256 - s * 96, 252), (256 + s * 74, 84)], gold, 8)
            sd.ell(256 + s * 76, 82, 16, 16, (196, 52, 74), INK, 5.5)
            sd.ell(250 + s * 76, 76, 5, 5, a(WHITE, 200), None)
        shield_shape(sd, 256, 176, 146, 164, (84, 40, 104), gold, INK, 7,
                     emblem=lambda s, cx, cy, r: crown_emblem(s, cx, cy, r * 1.5, GOLD, (196, 52, 74), ow=4.5), emblem_scale=0.6)
        crown_emblem(sd, 256, 90, 96, gold, (196, 52, 74), ow=6)
    else:
        # velvet swag with gold tassels + twin candelabra
        swag, swag_d = (128, 40, 82), (86, 28, 64)
        pts_top = [(128, 96), (256, 118), (384, 96)]
        for x0, x1, sag in ((128, 256, 96), (256, 384, 96)):
            sd.poly([(x0, 96), (x1, 96), (x1, 124), (x0, 124)], swag_d, INK, 5.5)
            sw = [(x0, 124)]
            for i in range(1, 8):
                t = i / 8.0
                sw.append((x0 + (x1 - x0) * t, 124 + math.sin(t * math.pi) * sag * 0.72))
            sw += [(x1, 124)]
            sd.blob(sw + [(x1 - 12, 132), (x0 + 12, 132)], swag, INK, 5.5)
            sd.ln([(x0 + 20, 116), (x0 + 60, 142)], a(lighten(swag, 0.35), 140), 5)
        for tx in (128, 256, 384):
            sd.ell(tx, 112, 14, 14, gold, INK, 5)
            sd.ln([(tx, 124), (tx, 150)], INK, 12)
            sd.ln([(tx, 124), (tx, 150)], gold, 6)
            sd.ell(tx, 156, 9, 11, gold_l, INK, 4)
        # candelabra
        for cx in (176, 336):
            sd.rr((cx - 6, 178, cx + 6, 250), 5, gold, INK, 4.5)
            sd.rr((cx - 22, 244, cx + 22, 258), 7, gold, INK, 4.5)
            sd.rr((cx - 16, 190, cx + 16, 202), 6, gold, INK, 4.5)
            for ox in (-14, 0, 14):
                sd.rr((cx + ox - 4, 172, cx + ox + 4, 192), 3, (250, 236, 204), INK, 3.5)
                sd.ell(cx + ox, 162, 7, 11, (255, 206, 112), INK, 3.5)
                glow_halo(sd, cx + ox, 160, 30, 30, ORANGE, layers=3, alpha=46)


# ---------------------------------------------------------------------------
# INFINITE (Mode 08) - indigo metal + cyan/magenta neon
# ---------------------------------------------------------------------------

def draw_infinite(sd, rnd, variant):
    palette = [(68, 54, 134), (58, 46, 118), (78, 62, 148), (52, 42, 108)]
    panel_base(sd, rnd, 4, 5, palette, (26, 20, 62), gap=16, r=11, ow=5.5, rivets=True, rivet_col=(140, 132, 220), diagonal=False)
    cyan, magenta, violet = (72, 228, 240), (244, 92, 200), (166, 128, 255)
    # faint circuit groove lines on every bay
    for _ in range(5):
        x, y = rnd.choice([64, 192, 320, 448]), rnd.choice([64, 166, 268, 370, 472])
        sd.ln([(x, y), (x + rnd.choice([-64, 64]), y), (x + rnd.choice([-64, 64]), y + rnd.choice([-48, 48]))], a((40, 30, 96), 190), 4)
    if variant == 0:
        sd.rr((192, 190, 320, 242), 14, (34, 26, 82), INK, 5.5)
        for i, col in enumerate((cyan, magenta, cyan, violet)):
            sd.rr((204 + i * 27, 202, 222 + i * 27, 230), 5, col, a(INK, 210), 3)
            glow_halo(sd, 213 + i * 27, 216, 26, 26, col, layers=3, alpha=50)
    elif variant == 1:
        # portal ring
        glow_halo(sd, 256, 170, 122, 122, cyan, layers=5, alpha=56)
        sd.ell(256, 170, 92, 92, (32, 26, 82), INK, 8)
        sd.ring(256, 170, 74, col=cyan, w=10)
        sd.ring(256, 170, 74, col=a(magenta, 210), w=4)
        sd.ell(256, 170, 54, 54, violet, INK, 5)
        sd.blob([(256, 132), (282, 158), (286, 186), (256, 208), (226, 186), (230, 158)], cyan, INK, 4.5)
        sd.blob([(256, 152), (270, 172), (256, 194), (242, 172)], (220, 252, 255), None, 0)
        for ang in range(0, 360, 45):
            r = math.radians(ang)
            rune_glow(sd, 256 + math.cos(r) * 106, 170 + math.sin(r) * 106, cyan if ang % 90 else magenta, 6.5)
    elif variant == 2:
        # pixel heart-coin pixel sign / neon "OPEN 24H" style glyph blocks
        glow_halo(sd, 256, 164, 140, 92, magenta, layers=4, alpha=44)
        # pixel sparkle icon (heart-like coin)
        cell = 18
        icon = ["01100110", "11111111", "11111111", "01111110", "00111100", "00011000"]
        ox, oy = 256 - 4 * cell, 112
        for r_, row in enumerate(icon):
            for c_, ch in enumerate(row):
                if ch == "1":
                    x0, y0 = ox + c_ * cell, oy + r_ * cell
                    sd.rr((x0 + 2, y0 + 2, x0 + cell - 2, y0 + cell - 2), 4, magenta if r_ < 3 else (255, 148, 222), INK, 4)
        # neon underline
        sd.ln([(164, 244), (348, 244)], INK, 16)
        sd.ln([(164, 244), (348, 244)], cyan, 8)
        for bx in (164, 256, 348):
            rune_glow(sd, bx, 244, cyan, 7)
    else:
        # hazard chevrons over a vent
        for i in range(5):
            y = 86 + i * 30
            sd.ln([(178, y + 16), (256, y), (334, y + 16)], a(magenta, 220), 12)
            sd.ln([(178, y + 16), (256, y), (334, y + 16)], a((40, 30, 96), 200), 3.4)
        glow_halo(sd, 256, 160, 124, 86, magenta, layers=4, alpha=38)
        sd.rr((178, 226, 334, 286), 12, (36, 28, 86), INK, 6.5)
        for vy in (242, 256, 270):
            sd.rr((196, vy - 5, 316, vy + 5), 5, (72, 54, 138), INK, 3.5)
        for sx in (190, 256, 322):
            rivet(sd, sx, 234, 4.5, (150, 140, 232))


# ---------------------------------------------------------------------------
# Theme table
# ---------------------------------------------------------------------------

THEMES = {
    "courtyard": draw_courtyard,
    "great_hall": draw_great_hall,
    "armory": draw_armory,
    "alchemy_lab": draw_alchemy_lab,
    "royal_library": draw_royal_library,
    "dungeon_cellar": draw_dungeon_cellar,
    "throne_room": draw_throne_room,
    "infinite": draw_infinite,
}


def render_bay(theme, variant):
    """Render one 512 x 512 bay at 2x and downsample."""
    fn = THEMES[theme]
    img = Image.new("RGBA", (BAY * K, BAY * K), (0, 0, 0, 255))
    sd = SD(img, K)
    rnd = random.Random(sum(ord(c) * (i + 3) for i, c in enumerate(theme)) * 97 + variant * 7919)
    fn(sd, rnd, variant)
    # atmosphere: soft top light + floor AO; keeps bottom 40 px dark under the skirting
    apply_lighting(img, top_light=20, bottom_shade=40, top_h=0.22, bottom_h=0.30)
    out = downsample(img, (BAY, BAY))
    # painterly grain (deterministic)
    gr = random.Random(1000 + variant * 31 + len(theme))
    grain_block(out, gr, 3, 5)
    return out


def render_wall_atlas(theme, log=print):
    atlas = Image.new("RGBA", (BAY * 2, BAY * 2), (0, 0, 0, 255))
    for i in range(4):
        bay = render_bay(theme, i)
        atlas.paste(bay, ((i % 2) * BAY, (i // 2) * BAY))
    if log:
        log(f"wall_atlas_{theme}: done")
    return atlas
