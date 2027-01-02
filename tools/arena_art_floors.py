"""Floor pieces for the expanded arena: variation overlay, border kit, medallions, rugs."""
from __future__ import annotations

import math
import random

from PIL import Image, ImageFilter

from arena_art_common import *  # noqa: F401,F403
from arena_art_walls import rune_glow  # noqa: E402


# ===========================================================================
# floor_variation.png  (1024 x 768, seamless RGBA overlay, neutral tones)
# ===========================================================================

def _wrap_offsets(x, y, margin, w, h):
    xs = [0]
    ys = [0]
    if x < margin:
        xs.append(w)
    if x > w - margin:
        xs.append(-w)
    if y < margin:
        ys.append(h)
    if y > h - margin:
        ys.append(-h)
    return [(dx, dy) for dx in xs for dy in ys]


def render_floor_variation(log=print):
    W, H, K = 1024, 768, 2
    img = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    sd = SD(img, K)
    rnd = random.Random(4021)

    def wshape(fn, x, y, margin=260):
        for dx, dy in _wrap_offsets(x, y, margin, W, H):
            fn(x + dx, y + dy)

    # 1) soft mottled stains (large, very low alpha)
    for _ in range(20):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        rx, ry = rnd.uniform(90, 230), rnd.uniform(60, 150)
        light = rnd.random() < 0.5
        col = (246, 236, 214) if light else (26, 18, 44)
        al = rnd.randint(6, 12)

        def blob(cx, cy, rx=rx, ry=ry, col=col, al=al):
            for i in range(3):
                sd.ell(cx + rnd.uniform(-rx * 0.3, rx * 0.3), cy + rnd.uniform(-ry * 0.3, ry * 0.3),
                       rx * rnd.uniform(0.55, 0.9), ry * rnd.uniform(0.55, 0.9), a(col, al), None)
        wshape(blob, x, y, 280)

    # 2) cracks
    for _ in range(9):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        ang = rnd.uniform(0, math.tau)
        segs = [rnd.randint(3, 6)]
        length = rnd.uniform(60, 150)
        step = length / segs[0]

        def crack(cx, cy, ang=ang, segs=segs[0], step=step):
            pts = [(cx, cy)]
            a2 = ang
            for i in range(segs):
                a2 += rnd.uniform(-0.7, 0.7)
                cx += math.cos(a2) * step * rnd.uniform(0.7, 1.2)
                cy += math.sin(a2) * step * rnd.uniform(0.7, 1.2)
                pts.append((cx, cy))
            for i in range(1, len(pts) - 1):
                sd.ln([pts[i], (pts[i][0] + rnd.uniform(-14, 14), pts[i][1] + rnd.uniform(-14, 14))], a((18, 12, 34), 50), 2.2)
            sd.ln(pts, a((18, 12, 34), 76), 3.2)
            sd.ln([(px + 2, py + 2) for px, py in pts], a((250, 244, 226), 36), 1.6)
        wshape(crack, x, y, 260)

    # 3) scuffs / light scratches
    for _ in range(20):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        ang = rnd.uniform(0, math.tau)
        ln_ = rnd.uniform(22, 64)

        def scuff(cx, cy, ang=ang, ln_=ln_):
            mx = cx + math.cos(ang) * ln_ * 0.5 + rnd.uniform(-8, 8)
            my = cy + math.sin(ang) * ln_ * 0.5 + rnd.uniform(-8, 8)
            sd.ln([(cx, cy), (mx, my), (cx + math.cos(ang) * ln_, cy + math.sin(ang) * ln_)], a((250, 242, 224), 38), 3.0)
        wshape(scuff, x, y, 140)

    # 4) pebbles / dust clumps with ink outline
    for _ in range(44):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        r = rnd.uniform(2.6, 6.4)
        tone = rnd.randint(84, 140)
        col = (tone, tone + 4, tone + 16, 108)

        def peb(cx, cy, r=r, col=col):
            sd.ell(cx, cy, r * 1.25, r * 0.9, col, a((20, 14, 36), 130), 2.0)
            sd.ell(cx - r * 0.3, cy - r * 0.25, r * 0.38, r * 0.24, a(WHITE, 96), None)
        wshape(peb, x, y, 30)

    # 5) tiny grass / moss tufts (ink style, muted so they suit every theme)
    for _ in range(8):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        s = rnd.uniform(0.7, 1.0)
        tint = rnd.choice([(84, 126, 96), (98, 138, 104), (80, 118, 108)])

        def tuft(cx, cy, s=s, tint=tint):
            sd.ell(cx, cy + 3 * s, 20 * s, 8 * s, a((20, 16, 34), 46), None)
            for ox, lean, h in ((-10, -8, 22), (0, 1, 30), (10, 9, 20), (-4, -2, 16), (6, 5, 15)):
                tip = (cx + (ox + lean) * s, cy - h * s)
                sd.ln([(cx + ox * s, cy + 3 * s), tip], a(INK, 150), 5.0 * s)
                sd.ln([(cx + ox * s, cy + 3 * s), tip], a(tint, 210), 3.0 * s)
        wshape(tuft, x, y, 70)

    # 6) little stamps: sparkles + ring marks
    for _ in range(9):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        r = rnd.uniform(6, 11)
        wshape(lambda cx, cy, r=r: sd.sparkle(cx, cy, r, a((255, 238, 196), 104), rot=rnd.uniform(0, 1.0)), x, y, 30)
    for _ in range(5):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        r = rnd.uniform(20, 40)
        wshape(lambda cx, cy, r=r: sd.ring(cx, cy, r, r * rnd.uniform(0.8, 1.0), a((22, 16, 40), 28), 5), x, y, 60)

    out = downsample(img, (W, H))
    if log:
        log("floor_variation: done")
    return out


# ===========================================================================
# floor_border_strip.png (512 x 202) + floor_border_corner.png (256 x 256)
# ===========================================================================

PLUM_D = (46, 34, 78)
PLUM = (66, 48, 104)
PLUM_L = (96, 74, 148)
GOLD_R = (244, 168, 64)
GOLD_HI = (255, 222, 138)
GOLD_LO = (156, 94, 40)
CREAM = (250, 238, 210)
TEAL_R = (72, 204, 214)
MAG_R = (228, 92, 178)


def _star4(sd, cx, cy, r, fill, outline=INK, w=4.5, inner=0.38, rot=0.0):
    sd.sparkle(cx, cy, r, fill, outline, rot=rot, points=4, inner=inner)


def _diamond(sd, cx, cy, hw, hh, fill, outline=INK, ow=6):
    sd.poly([(cx - hw, cy), (cx, cy - hh), (cx + hw, cy), (cx, cy + hh)], fill, outline, ow)


def render_border_strip(log=print):
    W, H2, K = 512, 101, 2
    img = Image.new("RGBA", (W * K, H2 * K), (0, 0, 0, 0))
    sd = SD(img, K)
    rnd = random.Random(77)
    sd.rect((0, 0, W, H2), PLUM_D, outline=None)
    # stone slabs in the field
    for row, (y0, y1) in enumerate(((30, 58), (58, 84), (84, 100))):
        off = (row % 2) * 42
        for c in range(-1, 8):
            x0 = c * 86 + off + 2
            x1 = x0 + 82
            if y1 - y0 < 20:
                continue
            col = rnd.choice([PLUM, (74, 54, 114), (60, 44, 94), (84, 62, 128)])
            sd.rr((x0, y0 + 2, x1, y1 - 2), 5, col, a((28, 20, 52), 230), 4)
            sd.ln([(x0 + 8, y0 + 7), (x1 - 8, y0 + 7)], a(PLUM_L, 120), 2.4, caps=False)
    # outer rails: ink / gold / ink
    sd.rect((0, 0, W, 6), INK, outline=None)
    sd.rect((0, 6, W, 15), GOLD_R, outline=None)
    sd.ln([(0, 8.5), (W, 8.5)], GOLD_HI, 3.0, caps=False)
    sd.ln([(0, 13.5), (W, 13.5)], GOLD_LO, 3.0, caps=False)
    sd.rect((0, 15, W, 20), INK, outline=None)
    sd.rect((0, 20, W, 25), a(darken(PLUM_D, 0.3), 255), outline=None)
    # thin inner gold trim line + rivets
    sd.rect((0, 27, W, 31), GOLD_LO, outline=None)
    for gx in range(0, W + 1, 64):
        rivet(sd, gx % W, 29, 4.5, GOLD_HI)
    # centre double line (mirrors to a 6px cream/gold core)
    sd.rect((0, 96, W, 100), GOLD_LO, outline=None)
    # chain: oval links at x = 0, 256 and diamond medallions at 128, 384
    for lx in (0, 256, 512):
        sd.ring(lx, 62, 34, 20, INK, 14)
        sd.ring(lx, 62, 34, 20, GOLD_R, 8)
        sd.ring(lx + 1, 61, 26, 13, a(GOLD_HI, 190), 2.6)
        sd.ell(lx, 62, 5.5, 5.5, TEAL_R, INK, 3)
    for i, dx in enumerate((128, 384)):
        _diamond(sd, dx, 62, 50, 34, INK, None)
        _diamond(sd, dx, 62, 44, 29, GOLD_R, INK, 5)
        _diamond(sd, dx, 62, 37, 24, PLUM_D, INK, 4.5)
        sd.ln([(dx - 34, 62), (dx, 35)], a(GOLD_HI, 190), 3.2)
        _star4(sd, dx, 62, 17, CREAM if i == 0 else TEAL_R, INK, 4)
        _star4(sd, dx, 62, 7, GOLD_HI, None)
        for sx in (-56, 56):
            rivet(sd, dx + sx, 62, 5.5, GOLD_HI)
        for sxn, syn in ((-26, -20), (26, -20), (-26, 20), (26, 20)):
            if syn < 0:
                rivet(sd, dx + sxn, 62 + syn, 3.6, GOLD_HI)
    # arc ring marks flanking diamonds on the field
    for ax in (128, 384):
        for s in (-1, 1):
            sd.arc((ax + s * 66 - 20, 44, ax + s * 66 + 20, 80), 0 if s > 0 else 180, 180 if s > 0 else 360, a(GOLD_HI, 150), 3.4)
    half = downsample(img, (W, H2))
    # mirror through the centre row -> 512 x 202, symmetric in V
    mir = half.transpose(Image.FLIP_TOP_BOTTOM)
    full = Image.new("RGBA", (W, H2 * 2), (0, 0, 0, 0))
    full.paste(half, (0, 0))
    full.paste(mir, (0, H2))
    if log:
        log("floor_border_strip: done")
    return full


def render_border_corner(log=print):
    S, K = 256, 2
    img = Image.new("RGBA", (S * K, S * K), (0, 0, 0, 0))
    sd = SD(img, K)
    rnd = random.Random(78)
    # outer ink frame + gold frame matching the strip rails
    sd.rr((0, 0, S, S), 16, INK, None)
    sd.rr((8, 8, S - 8, S - 8), 12, GOLD_R, INK, 5)
    sd.rr((15, 15, S - 15, S - 15), 9, GOLD_R, None)
    sd.ln([(24, 13), (S - 24, 13)], GOLD_HI, 4, caps=False)
    sd.ln([(13, 24), (13, S - 24)], GOLD_HI, 4, caps=False)
    sd.ln([(24, S - 14), (S - 24, S - 14)], GOLD_LO, 4, caps=False)
    sd.ln([(S - 14, 24), (S - 14, S - 24)], GOLD_LO, 4, caps=False)
    sd.rr((24, 24, S - 24, S - 24), 8, PLUM_D, INK, 6)
    sd.rr((30, 30, S - 30, S - 30), 6, PLUM, INK, 4.5)
    # stone speckle
    for _ in range(26):
        x, y = rnd.uniform(40, S - 40), rnd.uniform(40, S - 40)
        if (x - 128) ** 2 + (y - 128) ** 2 < 74 ** 2:
            continue
        sd.ell(x, y, rnd.uniform(2, 4), rnd.uniform(2, 4), a(PLUM_L, 110), None)
    # corner studs
    for cx, cy in ((40, 40), (S - 40, 40), (40, S - 40), (S - 40, S - 40)):
        rivet(sd, cx, cy, 10, GOLD_R, INK, 4.5)
        sd.ell(cx - 3, cy - 3, 3.2, 3.2, a(WHITE, 190), None)
    # central boss
    sd.ell(128, 128, 82, 82, INK, None)
    sd.ell(128, 128, 76, 76, GOLD_R, INK, 6)
    sd.ell(128, 128, 64, 64, GOLD_HI, None)
    sd.ell(128, 128, 58, 58, PLUM_D, INK, 5)
    sd.ring(128, 128, 46, col=a(TEAL_R, 220), w=5)
    for ang in range(0, 360, 45):
        r = math.radians(ang)
        sd.ell(128 + math.cos(r) * 46, 128 + math.sin(r) * 46, 5.5, 5.5, CREAM, INK, 2.6)
    _star4(sd, 128, 128, 36, GOLD_R, INK, 5)
    _star4(sd, 128, 128, 15, CREAM, None)
    sd.ell(128, 128, 5, 5, TEAL_R, INK, 2.6)
    # corner bracket flourishes
    for cx, cy, sx, sy in ((52, 52, 1, 1), (S - 52, 52, -1, 1), (52, S - 52, 1, -1), (S - 52, S - 52, -1, -1)):
        sd.ln([(cx, cy + sy * 20), (cx, cy), (cx + sx * 20, cy)], GOLD_R, 6)
    out = downsample(img, (S, S))
    if log:
        log("floor_border_corner: done")
    return out


# ===========================================================================
# Floor medallions (1024 x 1024, RGBA with transparent corners)
# ===========================================================================

def _medallion_disc(sd, base, edge, inner, ring_col, ring2):
    c = 512
    sd.ell(c, c, 500, 500, INK, None)
    sd.ell(c, c, 488, 488, edge, INK, 8)
    sd.ell(c, c, 470, 470, base, a(darken(edge, 0.3), 230), 8)
    # top-left sweep highlight and bottom shade
    sd.arc((60, 60, 964, 964), 196, 262, a(WHITE, 56), 14)
    sd.arc((60, 60, 964, 964), 18, 84, a(INK, 90), 16)
    # outer beaded ring
    for i in range(48):
        ang = math.tau * i / 48
        x, y = c + math.cos(ang) * 445, c + math.sin(ang) * 445
        sd.ell(x, y, 8.5, 8.5, ring_col if i % 2 == 0 else ring2, INK, 3.4)
    sd.ring(c, c, 420, col=INK, w=15)
    sd.ring(c, c, 420, col=ring_col, w=8)
    sd.ring(c, c, 398, col=INK, w=9)
    sd.ring(c, c, 398, col=ring2, w=4)
    sd.ell(c, c, 388, 388, inner, a(INK, 220), 7)


def _spokes(sd, n, r0, r1, col, w=8, rot=0.0, ink=True):
    c = 512
    for i in range(n):
        ang = rot + math.tau * i / n
        p0 = (c + math.cos(ang) * r0, c + math.sin(ang) * r0)
        p1 = (c + math.cos(ang) * r1, c + math.sin(ang) * r1)
        if ink:
            sd.ln([p0, p1], INK, w + 7, caps=False)
        sd.ln([p0, p1], col, w, caps=False)


def _star_pts(cx, cy, r_out, r_in, n=4, rot=-math.pi / 2):
    pts = []
    for i in range(n * 2):
        ang = rot + math.pi * i / n
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def _medallion_courtyard(sd):
    base, edge, inner = (124, 132, 144), (82, 90, 106), (96, 104, 118)
    ring, ring2 = (108, 164, 110), (236, 196, 108)
    _medallion_disc(sd, base, edge, inner, ring, ring2)
    # stone slabs inside the inner dial
    rnd = random.Random(11)
    for i in range(28):
        ang = math.tau * i / 28
        r = 150 + (i % 2) * 130
        x, y = 512 + math.cos(ang) * r, 512 + math.sin(ang) * r
        sd.ell(x, y, 5, 5, a((52, 58, 72), 130), None)
    # moss patches between ring and dial
    for ang in (0.4, 1.9, 3.5, 5.1):
        cx, cy = 512 + math.cos(ang) * 408, 512 + math.sin(ang) * 408
        pts = [(cx + math.cos(math.tau * i / 9) * (34 + 8 * math.sin(i * 2.1)),
                cy + math.sin(math.tau * i / 9) * (24 + 6 * math.cos(i * 1.7))) for i in range(9)]
        sd.blob(pts, (96, 160, 96), INK, 6)
    # big 8-point compass star
    sd.poly(_star_pts(512, 512, 360, 150, 8, rot=-math.pi / 2 + math.pi / 8), (140, 150, 166), INK, 12)
    sd.poly(_star_pts(512, 512, 360, 150, 4, rot=-math.pi / 2), (188, 198, 214), INK, 12)
    for i in range(4):
        ang = -math.pi / 2 + i * math.pi / 2
        cx, cy = 512 + math.cos(ang) * 250, 512 + math.sin(ang) * 250
        sd.ln([(cx - math.cos(ang) * 60, cy - math.sin(ang) * 60), (cx + math.cos(ang) * 60, cy + math.sin(ang) * 60)], a(WHITE, 80), 9)
    # small diagonal points with moss-green gems
    for i in range(4):
        ang = -math.pi / 4 + i * math.pi / 2
        cx, cy = 512 + math.cos(ang) * 290, 512 + math.sin(ang) * 290
        _diamond(sd, cx, cy, 46, 46, (104, 172, 108), INK, 9)
        _diamond(sd, cx, cy, 22, 22, (170, 224, 150), None)
        sd.sparkle(cx - 12, cy - 12, 10, a(WHITE, 200))
    # centre boss: stone circle with mop emblem
    sd.ell(512, 512, 118, 118, (112, 120, 136), INK, 12)
    sd.ell(512, 512, 96, 96, (150, 158, 172), INK, 7)
    mop_emblem(sd, 512, 520, 74, cloth=(118, 168, 110), handle=BONE, band=GOLD, ow=5)
    # corner fleur dots
    for ang in range(0, 360, 45):
        r = math.radians(ang)
        sd.ell(512 + math.cos(r) * 424, 512 + math.sin(r) * 424, 9, 9, (232, 238, 248) if ang % 90 else (108, 164, 110), INK, 3.5)


def _medallion_armory(sd):
    base, edge, inner = (94, 112, 148), (58, 70, 104), (72, 86, 120)
    ring, ring2 = (236, 176, 74), (176, 190, 214)
    _medallion_disc(sd, base, edge, inner, ring, ring2)
    # riveted plating: 12 radial panels with rivets
    _spokes(sd, 12, 118, 396, (128, 146, 184), 6, ink=True)
    for i in range(12):
        ang = math.tau * (i + 0.5) / 12
        for rr_ in (200, 300, 372):
            x, y = 512 + math.cos(ang) * rr_, 512 + math.sin(ang) * rr_
            rivet(sd, x, y, 7.5, (200, 212, 234), INK, 3.4)
    # crossed swords behind the boss shield
    for s in (-1, 1):
        ang = -math.pi / 2 + s * 0.72
        x0, y0 = 512 - math.cos(ang) * 330, 512 - math.sin(ang) * 330
        x1, y1 = 512 + math.cos(ang) * 330, 512 + math.sin(ang) * 330
        sd.ln([(x0, y0), (x1, y1)], INK, 66, caps=False)
        sd.ln([(x0, y0), (x1, y1)], (200, 212, 234), 46, caps=False)
        sd.ln([(x0 + 8, y0 + 8), (x1 - 8, y1 - 8)], a(WHITE, 130), 12, caps=False)
        # crossguard
        gx, gy = 512 - math.cos(ang) * 190, 512 - math.sin(ang) * 190
        px, py = -math.sin(ang), math.cos(ang)
        sd.ln([(gx - px * 70, gy - py * 70), (gx + px * 70, gy + py * 70)], INK, 44)
        sd.ln([(gx - px * 70, gy - py * 70), (gx + px * 70, gy + py * 70)], GOLD_R, 28)
        sd.ell(x0, y0, 30, 30, GOLD_R, INK, 9)
    # round boss shield
    sd.ell(512, 512, 178, 178, INK, None)
    sd.ell(512, 512, 166, 166, GOLD_R, INK, 10)
    sd.ell(512, 512, 140, 140, (110, 130, 172), INK, 10)
    sd.ell(512, 512, 110, 110, (148, 168, 206), INK, 7)
    sd.ell(512, 512, 74, 74, (94, 112, 152), INK, 7)
    # emblem: mop inside shield ring
    mop_emblem(sd, 512, 520, 72, cloth=PURPLE_LIGHT, handle=BONE, band=GOLD, ow=5)
    for i in range(8):
        ang = math.tau * i / 8 + math.pi / 8
        rivet(sd, 512 + math.cos(ang) * 124, 512 + math.sin(ang) * 124, 8, (224, 232, 248), INK, 3.6)
    # outer panel gems
    for ang in (0, 90, 180, 270):
        r = math.radians(ang)
        x, y = 512 + math.cos(r) * 352, 512 + math.sin(r) * 352
        _diamond(sd, x, y, 50, 50, GOLD_R, INK, 9)
        _diamond(sd, x, y, 24, 24, (190, 64, 72), INK, 5)
        sd.sparkle(x - 10, y - 12, 10, a(WHITE, 200))


def _medallion_alchemy(sd):
    base, edge, inner = (74, 68, 132), (40, 36, 84), (56, 52, 110)
    ring, ring2 = (96, 222, 194), (168, 120, 250)
    _medallion_disc(sd, base, edge, inner, ring, ring2)
    for ang in range(0, 360, 15):
        r = math.radians(ang)
        rune_glow(sd, 512 + math.cos(r) * 410, 512 + math.sin(r) * 410, TEAL_R if (ang // 15) % 2 else (166, 128, 255), 10)
    # inner arcane ring with glyph marks
    sd.ring(512, 512, 318, col=INK, w=17)
    sd.ring(512, 512, 318, col=ring2, w=9)
    for i in range(8):
        ang = math.tau * i / 8 - math.pi / 2
        x, y = 512 + math.cos(ang) * 352, 512 + math.sin(ang) * 352
        pts = [(512 + math.cos(ang + d) * (322 if d in (0,) else 360), 512 + math.sin(ang + d) * (322 if d == 0 else 360)) for d in (-0.16, 0, 0.16)]
        sd.poly([(x + (px - x) * 0.9, y + (py - y) * 0.9) for px, py in pts], LIME if i % 2 else (190, 140, 255), INK, 6)
    # octagram star lines
    for i in range(8):
        a0 = math.tau * i / 8
        a1 = math.tau * (i + 3) / 8
        p0 = (512 + math.cos(a0) * 310, 512 + math.sin(a0) * 310)
        p1 = (512 + math.cos(a1) * 310, 512 + math.sin(a1) * 310)
        sd.ln([p0, p1], a(INK, 170), 9, caps=False)
        sd.ln([p0, p1], a(TEAL_R, 190), 4.5, caps=False)
    # giant central flask
    glow_halo(sd, 512, 520, 250, 250, (150, 232, 120), layers=5, alpha=46)
    cx, cy, s = 512, 536, 2.35
    sd.rr((cx - 15 * s, cy - 66 * s, cx + 15 * s, cy - 18 * s), 7 * s, (206, 220, 246), INK, 6.5)
    sd.ell(cx, cy + 12 * s, 54 * s, 52 * s, (176, 196, 236), INK, 7)
    sd.chord((cx - 47 * s, cy - 32 * s, cx + 47 * s, cy + 58 * s), 0, 180, (138, 226, 104), None)
    sd.ell(cx, cy + 13 * s, 47 * s, 32 * s, (138, 226, 104), None)
    sd.ell(cx, cy + 2 * s, 40 * s, 13 * s, (196, 246, 146), None)
    sd.rr((cx - 15 * s, cy - 66 * s, cx + 15 * s, cy - 16 * s), 7 * s, None, INK, 6.5)
    sd.ell(cx, cy - 68 * s, 22 * s, 11 * s, (196, 160, 110), INK, 6)
    sd.ell(cx, cy + 12 * s, 54 * s, 52 * s, None, INK, 7)
    for bx, by, br in ((-16, 22, 8), (12, 34, 6), (22, 14, 5), (-4, 44, 4)):
        sd.ell(cx + bx * s, cy + by * s, br * s, br * s, a(WHITE, 170), INK, 3)
    sd.ln([(cx - 36 * s, cy - 6 * s), (cx - 22 * s, cy - 28 * s)], a(WHITE, 150), 8 * s)
    # floating bubbles / sparkles around
    for bx, by, br in ((-250, -160, 22), (250, -120, 18), (280, 180, 24), (-270, 170, 16), (0, -280, 16)):
        sd.ell(512 + bx, 512 + by, br, br, a((170, 240, 210), 190), INK, 6)
        sd.ell(512 + bx - br * 0.3, 512 + by - br * 0.3, br * 0.32, br * 0.32, a(WHITE, 200), None)
    for bx, by, br in ((-170, -260, 16), (190, 260, 18), (-300, 20, 13), (320, -20, 13)):
        sd.sparkle(512 + bx, 512 + by, br, LIME if (bx + by) % 2 else (214, 170, 255))


def _medallion_royal_library(sd):
    base, edge, inner = (150, 100, 64), (92, 58, 42), (120, 78, 52)
    ring, ring2 = (236, 176, 74), (250, 226, 178)
    _medallion_disc(sd, base, edge, inner, ring, ring2)
    # wood plank grain inside
    rnd = random.Random(23)
    for i in range(40):
        x = rnd.uniform(120, 900)
        y = rnd.uniform(130, 890)
        if (x - 512) ** 2 + (y - 512) ** 2 > 380 ** 2:
            continue
        sd.ln([(x, y), (x + rnd.uniform(-26, 26), y + rnd.uniform(18, 44))], a((84, 52, 36), 90), 3)
    # open-book rosette petals (8 large + 8 small)
    for i in range(8):
        ang = -math.pi / 2 + math.tau * i / 8
        cx, cy = 512 + math.cos(ang) * 250, 512 + math.sin(ang) * 250
        pts = []
        for j in range(24):
            t = math.tau * j / 24
            lx, ly = math.cos(t) * 92, math.sin(t) * 52
            px = cx + lx * math.cos(ang) - ly * math.sin(ang)
            py = cy + lx * math.sin(ang) + ly * math.cos(ang)
            pts.append((px, py))
        sd.blob(pts, (196, 140, 86), INK, 9)
        sd.blob([(cx + (x - cx) * 0.66, cy + (y - cy) * 0.66) for x, y in pts], (232, 186, 120), None, 0)
        sd.poly(_star_pts(cx, cy, 26, 10, 4), GOLD_R, INK, 5)
    for i in range(8):
        ang = -math.pi / 2 + math.tau * (i + 0.5) / 8
        cx, cy = 512 + math.cos(ang) * 320, 512 + math.sin(ang) * 320
        sd.ell(cx, cy, 26, 26, (128, 92, 184), INK, 7)
        sd.ell(cx, cy, 13, 13, GOLD_HI, INK, 4)
    # centre open book
    glow_halo(sd, 512, 512, 190, 190, GOLD_HI, layers=4, alpha=36)
    sd.ell(512, 512, 158, 158, (120, 78, 52), INK, 10)
    sd.ell(512, 512, 138, 138, (240, 222, 186), INK, 7)
    # book pages
    sd.poly([(512, 438), (392, 460), (380, 586), (512, 566)], (252, 242, 216), INK, 9)
    sd.poly([(512, 438), (632, 460), (644, 586), (512, 566)], (244, 230, 200), INK, 9)
    sd.ln([(512, 440), (512, 566)], INK, 9)
    for i in range(4):
        y = 478 + i * 20
        sd.ln([(408 + i * 6, y - 2), (492, y - 12 + i * 3)], a((120, 86, 60), 170), 5)
        sd.ln([(532, y - 10 + i * 3), (616 - i * 6, y - 4)], a((120, 86, 60), 170), 5)
    # quill across the top
    sd.poly([(560, 470), (640, 356), (690, 338), (676, 392), (610, 486)], (238, 232, 250), INK, 8)
    sd.ln([(566, 470), (668, 362)], a((120, 104, 168), 220), 5)
    # gold corner studs
    for ang in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
        rivet(sd, 512 + math.cos(ang) * 430, 512 + math.sin(ang) * 430, 11, GOLD_HI, INK, 4.5)


def _medallion_dungeon_cellar(sd):
    base, edge, inner = (88, 100, 116), (50, 58, 76), (66, 76, 94)
    ring, ring2 = (84, 206, 198), (188, 200, 222)
    _medallion_disc(sd, base, edge, inner, ring, ring2)
    # iron grating wheel: big spokes + ring
    _spokes(sd, 16, 120, 392, (110, 124, 148), 9, ink=True)
    sd.ring(512, 512, 280, col=INK, w=34)
    sd.ring(512, 512, 280, col=(128, 142, 168), w=24)
    sd.ring(512, 512, 280, col=a(INK, 120), w=10)
    for i in range(16):
        ang = math.tau * i / 16
        rivet(sd, 512 + math.cos(ang) * 280, 512 + math.sin(ang) * 280, 12, (194, 206, 230), INK, 4.5)
    # teal rune lights
    for i in range(16):
        ang = math.tau * (i + 0.5) / 16
        if i % 2:
            rune_glow(sd, 512 + math.cos(ang) * 336, 512 + math.sin(ang) * 336, (80, 220, 210), 11)
    # chains radiating from the rim
    for i in range(4):
        ang = math.tau * (i + 0.125) / 4
        chain(sd, 512 + math.cos(ang) * 158, 512 + math.sin(ang) * 158,
              512 + math.cos(ang) * 262, 512 + math.sin(ang) * 262, (150, 164, 190), 26, 8.5)
    # central drain seal: skull-and-keyhole motif (friendly chibi)
    glow_halo(sd, 512, 512, 190, 190, (72, 216, 208), layers=4, alpha=42)
    sd.ell(512, 512, 168, 168, (60, 70, 88), INK, 12)
    sd.ell(512, 512, 148, 148, (92, 104, 124), INK, 8)
    sd.ell(512, 512, 112, 112, (44, 52, 70), INK, 8)
    # keyhole
    sd.ell(512, 486, 34, 34, (86, 224, 214), INK, 8)
    sd.poly([(492, 504), (532, 504), (548, 566), (476, 566)], (86, 224, 214), INK, 8)
    sd.ell(504, 478, 10, 10, a(WHITE, 200), None)
    for ang in (0, 60, 120, 180, 240, 300):
        r = math.radians(ang + 30)
        _diamond(sd, 512 + math.cos(r) * 360, 512 + math.sin(r) * 360, 34, 34, (186, 200, 222), INK, 8)
        _diamond(sd, 512 + math.cos(r) * 360, 512 + math.sin(r) * 360, 15, 15, (84, 206, 198), INK, 4)


MEDALLION_PAINTERS = {
    "courtyard": _medallion_courtyard,
    "armory": _medallion_armory,
    "alchemy_lab": _medallion_alchemy,
    "royal_library": _medallion_royal_library,
    "dungeon_cellar": _medallion_dungeon_cellar,
}


def render_medallion(theme, log=print):
    S, K = 1024, 2
    img = Image.new("RGBA", (S * K, S * K), (0, 0, 0, 0))
    sd = SD(img, K)
    MEDALLION_PAINTERS[theme](sd)
    # soft drop shadow under the disc so it sits on the floor
    out = downsample(img, (S, S))
    gr = random.Random(555 + len(theme))
    grain_block(out, gr, 4, 4)
    if log:
        log(f"floor_medallion_{theme}: done")
    return out


# ===========================================================================
# Rugs (1848 x 504 RGBA) for great_hall / throne_room / infinite
# ===========================================================================

def _tassel(sd, x, y, dx, col, trim):
    sd.ln([(x, y), (x + dx * 30, y)], INK, 15)
    sd.ln([(x, y), (x + dx * 30, y)], col, 9)
    sd.ell(x + dx * 32, y, 9, 9, trim, INK, 4.5)


def render_rug(theme, log=print):
    W, H, K = 1848, 504, 2
    img = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    sd = SD(img, K)
    rnd = random.Random(900 + len(theme))

    if theme == "great_hall":
        field, field2 = (122, 74, 52), (146, 92, 62)
        trim, trim2, trim_d = (244, 172, 70), (255, 222, 138), (160, 98, 42)
        emblem_col, accent = (255, 222, 138), (118, 170, 106)
        fringe = (244, 172, 70)
    elif theme == "throne_room":
        field, field2 = (170, 44, 66), (198, 62, 82)
        trim, trim2, trim_d = (250, 190, 78), (255, 232, 150), (166, 96, 36)
        emblem_col, accent = (255, 224, 130), (128, 52, 132)
        fringe = (250, 190, 78)
    else:  # infinite
        field, field2 = (74, 48, 146), (94, 62, 176)
        trim, trim2, trim_d = (82, 226, 240), (190, 250, 255), (44, 132, 170)
        emblem_col, accent = (244, 96, 204), (82, 226, 240)
        fringe = (82, 226, 240)

    x0, y0, x1, y1 = 46, 26, W - 46, H - 26

    # fringe tassels on both short ends
    for side, fx, dx in ((-1, x0 - 8, -1), (1, x1 + 8, 1)):
        n = 25
        for i in range(n):
            fy = y0 + 30 + (y1 - y0 - 60) * i / (n - 1)
            _tassel(sd, fx, fy, dx, fringe if i % 2 == 0 else trim2, trim if theme != "infinite" else accent)

    # body shadow + base
    sd.rr((x0 + 8, y0 + 10, x1 + 8, y1 + 12), 46, a(INK, 110), None)
    sd.rr((x0, y0, x1, y1), 46, trim, INK, 14)
    # outer border band with highlight / shade
    sd.rr((x0 + 16, y0 + 16, x1 - 16, y1 - 16), 34, trim, None)
    sd.ln([(x0 + 60, y0 + 20), (x1 - 60, y0 + 20)], a(WHITE, 120), 5, caps=False)
    sd.ln([(x0 + 60, y1 - 20), (x1 - 60, y1 - 20)], a(trim_d, 200), 5, caps=False)
    # inner trim line + field
    sd.rr((x0 + 32, y0 + 32, x1 - 32, y1 - 32), 26, trim_d, INK, 8)
    sd.rr((x0 + 44, y0 + 44, x1 - 44, y1 - 44), 20, field, INK, 8)
    # field inner frame lines
    sd.rr((x0 + 62, y0 + 62, x1 - 62, y1 - 62), 14, None, a(trim, 230), 7)
    sd.rr((x0 + 76, y0 + 76, x1 - 76, y1 - 76), 10, None, a(trim2, 110), 3.5)

    # subtle weave texture (horizontal soft bands)
    for i in range(22):
        yy = y0 + 80 + i * ((y1 - y0 - 160) / 21.0)
        sd.ln([(x0 + 86, yy), (x1 - 86, yy)], a(WHITE if i % 2 else INK, 16), 7, caps=False)

    # top & bottom edge motif: little triangles / chevrons along the border band
    n_chev = 33
    for i in range(n_chev):
        cx = x0 + 92 + (x1 - x0 - 184) * i / (n_chev - 1)
        for cy, s in ((y0 + 24, 1), (y1 - 24, -1)):
            if theme == "infinite":
                sd.rr((cx - 7, cy - 5, cx + 7, cy + 5), 3, accent if i % 3 else emblem_col, INK, 3)
            else:
                sd.poly([(cx - 9, cy - 6 * s), (cx + 9, cy - 6 * s), (cx, cy + 6 * s)], accent if theme == "great_hall" else emblem_col, INK, 3)

    # central medallion chain
    n_med = 7
    cy = H * 0.5
    span0, span1 = x0 + 190, x1 - 190
    step = (span1 - span0) / (n_med - 1)
    for i in range(n_med):
        cx = span0 + i * step
        if theme == "great_hall":
            # gold diamond + mop roundel on alternating
            if i % 2 == 0:
                _diamond(sd, cx, cy, 62, 62, trim, INK, 8)
                _diamond(sd, cx, cy, 48, 48, field2, INK, 6)
                sd.ell(cx, cy, 38, 38, (110, 66, 46), INK, 6)
                mop_emblem(sd, cx, cy + 4, 27, cloth=(118, 170, 106), handle=BONE, band=GOLD, ow=3.2)
            else:
                sd.ell(cx, cy, 44, 44, trim, INK, 8)
                sd.ell(cx, cy, 33, 33, field2, INK, 5.5)
                sd.star(cx, cy, 26, 11, trim2, INK, 4.5)
        elif theme == "throne_room":
            if i % 2 == 0:
                sd.ell(cx, cy, 58, 58, emblem_col, INK, 8)
                sd.ell(cx, cy, 46, 46, accent, INK, 6)
                crown_emblem(sd, cx, cy, 58, GOLD_R, (236, 92, 110), ow=4.5)
            else:
                _diamond(sd, cx, cy, 46, 46, emblem_col, INK, 8)
                _diamond(sd, cx, cy, 33, 33, field2, INK, 6)
                sd.sparkle(cx, cy, 22, emblem_col, INK, 4.5)
        else:
            # neon hex pixel nodes
            if i % 2 == 0:
                sd.ell(cx, cy, 52, 52, (32, 24, 82), INK, 8)
                sd.ring(cx, cy, 40, col=emblem_col, w=9)
                sd.ring(cx, cy, 40, col=a(accent, 200), w=3.5)
                glow_halo(sd, cx, cy, 66, 66, emblem_col, layers=4, alpha=44)
                _star4(sd, cx, cy, 26, accent, INK, 4.5)
            else:
                sd.rr((cx - 40, cy - 30, cx + 40, cy + 30), 14, (32, 24, 82), INK, 8)
                sd.rr((cx - 28, cy - 18, cx + 28, cy + 18), 8, accent, INK, 5)
                sd.rr((cx - 12, cy - 8, cx + 12, cy + 8), 4, (220, 252, 255), None)
                glow_halo(sd, cx, cy, 54, 44, accent, layers=4, alpha=40)
        # connecting links
        if i < n_med - 1:
            mx = cx + step * 0.5
            if theme == "infinite":
                sd.ln([(cx + 62, cy), (mx - 22, cy)], a(accent, 230), 8)
                sd.ln([(mx + 22, cy), (cx + step - 62, cy)], a(accent, 230), 8)
                sd.rr((mx - 18, cy - 12, mx + 18, cy + 12), 9, emblem_col, INK, 5)
            else:
                sd.ring(mx, cy, 38, 24, INK, 13)
                sd.ring(mx, cy, 38, 24, trim, 7.5)
                sd.ell(mx, cy, 8, 8, accent if theme == "great_hall" else emblem_col, INK, 4)

    # corner rosettes inside the field
    for cx in (x0 + 118, x1 - 118):
        for cy2 in (y0 + 112, y1 - 112):
            if theme == "infinite":
                _diamond(sd, cx, cy2, 26, 26, accent, INK, 6)
                _diamond(sd, cx, cy2, 12, 12, emblem_col, INK, 3.5)
            else:
                sd.ell(cx, cy2, 24, 24, trim, INK, 6)
                sd.ell(cx, cy2, 12, 12, accent if theme == "great_hall" else emblem_col, INK, 4)

    # top highlight / bottom shade along the body
    sd.ln([(x0 + 80, y0 + 54), (x1 - 80, y0 + 54)], a(WHITE, 60), 7, caps=False)
    sd.ln([(x0 + 80, y1 - 54), (x1 - 80, y1 - 54)], a(INK, 70), 9, caps=False)

    if theme == "infinite":
        # neon edge glow on the border
        for i in range(0, W - 120, 70):
            sd.rr((100 + i, y0 + 4, 132 + i, y0 + 12), 4, accent, None)
            sd.rr((100 + i, y1 - 12, 132 + i, y1 - 4), 4, emblem_col, None)

    out = downsample(img, (W, H))
    gr = random.Random(321 + len(theme))
    grain_block(out, gr, 4, 4)
    if log:
        log(f"rug_{theme}: done")
    return out
