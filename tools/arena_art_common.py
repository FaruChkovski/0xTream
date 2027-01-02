"""Shared drawing helpers for the expanded-arena environment art generator.

All art is authored in a logical pixel space (512 for a wall bay, etc.) through
`SD` (ScaledDraw), which multiplies every coordinate by `k` so the same routine
can render at 1x or 2x (supersampled and then LANCZOS-downsampled).

Style target: chibi / ink-outlined 3D-like look of the character models -
chunky rounded shapes, dark plum ink outlines (#1b1226), flat saturated fills
with a soft top-left highlight and a darker bottom shade, plus a light painterly
grain.  Existing artlib helpers are reused for smooth blobs etc.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artlib import (  # noqa: E402
    INK, INK_SOFT, WHITE, GOLD, GOLD_LIGHT, GOLD_DARK, PURPLE, PURPLE_LIGHT, PURPLE_DARK,
    PINK, RED, RED_DARK, ORANGE, GREEN, LIME, TEAL, CYAN, BLUE, BROWN, BROWN_DARK,
    WOOD, WOOD_DARK, BONE, BONE_DARK, STEEL, STEEL_LIGHT, STEEL_DARK,
    rgba, lighten, darken, mix, new, dctx, smooth_closed,
)


# ---------------------------------------------------------------------------
# Small colour helpers
# ---------------------------------------------------------------------------

def a(c, alpha):
    """Return colour `c` with the given alpha (0-255)."""
    return (int(c[0]), int(c[1]), int(c[2]), int(max(0, min(255, alpha))))


def tone(c, delta):
    """Shift a colour's RGB by `delta` (clamped), keeping alpha."""
    c = rgba(c)
    return (
        max(0, min(255, c[0] + delta)),
        max(0, min(255, c[1] + delta)),
        max(0, min(255, c[2] + delta)),
        c[3],
    )


def scale_rgb(c, f):
    c = rgba(c)
    return (
        max(0, min(255, int(c[0] * f))),
        max(0, min(255, int(c[1] * f))),
        max(0, min(255, int(c[2] * f))),
        c[3],
    )


# ---------------------------------------------------------------------------
# Scaled drawing context
# ---------------------------------------------------------------------------

class SD:
    """Scaled ImageDraw wrapper. Coordinates are logical pixels, multiplied by k.

    Semi-transparent fills/outlines are drawn on a scratch layer and alpha-composited
    onto the target, because PIL's ImageDraw overwrites pixels instead of blending.
    """

    def __init__(self, img, k=1.0, direct=False):
        self.img = img
        self.d = dctx(img)
        self.k = float(k)
        self.direct = direct

    # -- coordinate helpers -------------------------------------------------
    def _w(self, w):
        return max(1, int(round(w * self.k)))

    def _b(self, box):
        k = self.k
        return [v * k for v in box]

    def _p(self, pts):
        k = self.k
        return [(x * k, y * k) for x, y in pts]

    def _needs_layer(self, *cols):
        if self.direct:
            return False
        for c in cols:
            if c is not None and rgba(c)[3] < 255:
                return True
        return False

    def _on_layer(self, cols, fn):
        """Run fn(sd) on a scratch layer and composite if any colour is translucent."""
        if not self._needs_layer(*cols):
            return False
        lay = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        fn(SD(lay, self.k, direct=True))
        bb = lay.getbbox()
        if bb is None:
            return True
        x0, y0 = (bb[0] // 4) * 4, (bb[1] // 4) * 4
        x1 = min(self.img.size[0], ((bb[2] + 3) // 4) * 4)
        y1 = min(self.img.size[1], ((bb[3] + 3) // 4) * 4)
        if x1 <= x0 or y1 <= y0:
            return True
        self.img.alpha_composite(lay.crop((x0, y0, x1, y1)), (x0, y0))
        return True

    # -- primitives ---------------------------------------------------------
    def rect(self, box, fill, outline=INK, w=6):
        def go(sd):
            sd.d.rectangle(
                sd._b(box),
                fill=rgba(fill) if fill is not None else None,
                outline=rgba(outline) if outline else None,
                width=sd._w(w) if outline else 0,
            )
        if not self._on_layer((fill, outline), go):
            go(self)

    def rr(self, box, r, fill, outline=INK, w=6, corners=None):
        def go(sd):
            kw = {}
            if corners is not None:
                kw["corners"] = corners
            b = sd._b(box)
            hw = max(1.0, abs(b[2] - b[0]) / 2.0)
            hh = max(1.0, abs(b[3] - b[1]) / 2.0)
            rp = r * sd.k
            wpx = sd._w(w) if outline else 0
            rp = min(rp, hw - wpx * 0.5 - 1.0, hh - wpx * 0.5 - 1.0)
            rp = max(rp, 0.0)
            sd.d.rounded_rectangle(
                b,
                radius=int(rp),
                fill=rgba(fill) if fill is not None else None,
                outline=rgba(outline) if outline else None,
                width=sd._w(w) if outline else 0,
                **kw,
            )
        if not self._on_layer((fill, outline), go):
            go(self)

    def ell(self, cx, cy, rx, ry=None, fill=None, outline=INK, w=6):
        ry = rx if ry is None else ry

        def go(sd):
            k = sd.k
            sd.d.ellipse(
                [(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k],
                fill=rgba(fill) if fill is not None else None,
                outline=rgba(outline) if outline else None,
                width=sd._w(w) if outline else 0,
            )
        if not self._on_layer((fill, outline), go):
            go(self)

    def ring(self, cx, cy, rx, ry=None, col=INK, w=6):
        self.ell(cx, cy, rx, ry=ry, fill=None, outline=col, w=w)

    def poly(self, pts, fill, outline=INK, w=6):
        def go(sd):
            p = [(int(round(x)), int(round(y))) for x, y in sd._p(pts)]
            if fill is not None:
                sd.d.polygon(p, fill=rgba(fill))
            if outline:
                sd.d.line(p + [p[0]], fill=rgba(outline), width=sd._w(w), joint="curve")
        if not self._on_layer((fill, outline), go):
            go(self)

    def blob(self, pts, fill, outline=INK, w=6, samples=10):
        sp = smooth_closed(pts, samples)

        def go(sd):
            p = [(int(round(x)), int(round(y))) for x, y in sd._p(sp)]
            if fill is not None:
                sd.d.polygon(p, fill=rgba(fill))
            if outline:
                sd.d.line(p + [p[0]], fill=rgba(outline), width=sd._w(w), joint="curve")
        if not self._on_layer((fill, outline), go):
            go(self)
        return sp

    def ln(self, pts, col, w=6, caps=True):
        def go(sd):
            p = [(x * sd.k, y * sd.k) for x, y in pts]
            ww = sd._w(w)
            sd.d.line(p, fill=rgba(col), width=ww, joint="curve")
            if caps:
                r = ww / 2.0
                for x, y in (p[0], p[-1]):
                    sd.d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(col))
        if not self._on_layer((col,), go):
            go(self)

    def arc(self, box, start, end, col, w=6):
        def go(sd):
            sd.d.arc(sd._b(box), start=start, end=end, fill=rgba(col), width=sd._w(w))
        if not self._on_layer((col,), go):
            go(self)

    def pie(self, box, start, end, fill, outline=None, w=6):
        def go(sd):
            sd.d.pieslice(
                sd._b(box), start=start, end=end,
                fill=rgba(fill) if fill is not None else None,
                outline=rgba(outline) if outline else None,
                width=sd._w(w) if outline else 0,
            )
        if not self._on_layer((fill, outline), go):
            go(self)

    def chord(self, box, start, end, fill, outline=None, w=6):
        def go(sd):
            sd.d.chord(
                sd._b(box), start=start, end=end,
                fill=rgba(fill) if fill is not None else None,
                outline=rgba(outline) if outline else None,
                width=sd._w(w) if outline else 0,
            )
        if not self._on_layer((fill, outline), go):
            go(self)

    def sparkle(self, cx, cy, r, fill=GOLD_LIGHT, outline=None, rot=0.0, points=4, inner=0.36):
        pts = []
        for i in range(points * 2):
            ang = rot + math.pi * i / points - math.pi / 2
            rad = r if i % 2 == 0 else r * inner
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        self.poly(pts, fill, outline=outline, w=max(2.0, r * 0.14))

    def star(self, cx, cy, r_out, r_in, fill, outline=INK, w=5, rot=-math.pi / 2):
        pts = []
        for i in range(10):
            ang = rot + i * math.pi / 5
            rad = r_out if i % 2 == 0 else r_in
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        self.poly(pts, fill, outline, w)


# ---------------------------------------------------------------------------
# Image-level helpers
# ---------------------------------------------------------------------------

def clamp8(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def grain(img, rnd, count, strength):
    """Sprinkle `count` tiny painterly specks over an opaque RGBA image."""
    px = img.load()
    w, h = img.size
    for _ in range(count):
        x = rnd.randrange(w)
        y = rnd.randrange(h)
        r, g, b, al = px[x, y]
        n = rnd.randint(-strength, strength)
        px[x, y] = (clamp8(r + n), clamp8(g + n), clamp8(b + n), al)


def grain_block(img, rnd, step, strength):
    """Cheap regular grain: every `step` px gets a small brightness jitter."""
    px = img.load()
    w, h = img.size
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b, al = px[x, y]
            if al < 30:
                continue
            n = rnd.randint(-strength, strength)
            px[x, y] = (clamp8(r + n), clamp8(g + n), clamp8(b + n), al)


def apply_lighting(img, top_light=26, bottom_shade=34, top_h=0.34, bottom_h=0.42,
                   light_col=(255, 244, 224), shade_col=(16, 10, 30)):
    """Atmosphere pass: warm light from above + ambient occlusion toward the floor."""
    w, h = img.size
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = dctx(lay)
    y_end = max(1, int(h * top_h))
    for y in range(y_end):
        t = 1.0 - y / float(y_end - 1)
        al = int(round(top_light * (t ** 1.6)))
        if al > 0:
            d.line([(0, y), (w, y)], fill=(light_col[0], light_col[1], light_col[2], al))
    y_start = int(h * (1.0 - bottom_h))
    span = max(1, h - y_start - 1)
    for y in range(y_start, h):
        t = (y - y_start) / float(span)
        al = int(round(bottom_shade * (t ** 1.5)))
        if al > 0:
            d.line([(0, y), (w, y)], fill=(shade_col[0], shade_col[1], shade_col[2], al))
    lay = lay.filter(ImageFilter.GaussianBlur(max(1.0, h / 180.0)))
    img.alpha_composite(lay)


def glow_halo(sd, cx, cy, rx, ry, col, layers=5, alpha=64, spread=0.62):
    """Soft stacked-alpha halo (no blur needed, reads as a painted glow)."""
    for i in range(layers, 0, -1):
        t = i / float(layers)
        f = (1.0 - spread) + spread * t
        al = int(round(alpha * ((1.0 - t) ** 1.6) + 5))
        sd.ell(cx, cy, rx * f, ry * f, a(col, al), outline=None)


def downsample(img, size):
    return img.resize(size, Image.LANCZOS)


# ---------------------------------------------------------------------------
# Shared motif painters (all logical-size agnostic; coordinates passed in)
# ---------------------------------------------------------------------------

def mop_emblem(sd, cx, cy, r, cloth=None, handle=None, band=None, ink=INK, ow=4.5, outline=True):
    """The game's chibi mop logo: diagonal handle + scalloped head + gold band."""
    cloth = cloth or PURPLE_LIGHT
    handle = handle or BONE
    band = band or GOLD
    hx0, hy0 = cx + r * 0.42, cy - r * 0.62
    hx1, hy1 = cx - r * 0.10, cy + r * 0.16
    # handle with ink outline
    if outline:
        sd.ln([(hx0, hy0), (hx1, hy1)], ink, r * 0.20 + ow * 2)
    sd.ln([(hx0, hy0), (hx1, hy1)], handle, r * 0.20)
    sd.ln([(hx0 - r * 0.04, hy0 + r * 0.03), (hx1 + r * 0.02, hy1 - r * 0.02)], lighten(handle, 0.35), r * 0.06)
    # scalloped mop head
    hcx, hcy = cx - r * 0.24, cy + r * 0.36
    lobes = []
    n = 7
    for i in range(n * 2):
        ang = math.pi * 0.05 + (math.pi * 1.15) * i / (n * 2 - 1)
        rad = r * (0.56 if i % 2 == 0 else 0.44)
        lobes.append((hcx + math.cos(ang) * rad, hcy + math.sin(ang) * rad))
    lobes += [(hcx + r * 0.34, hcy - r * 0.10), (hcx - r * 0.30, hcy - r * 0.16)]
    sd.blob(lobes, cloth, ink if outline else None, ow)
    sd.ln([(hcx - r * 0.22, hcy + r * 0.06), (hcx - r * 0.30, hcy + r * 0.32)], darken(cloth, 0.22), r * 0.08)
    sd.ln([(hcx + r * 0.02, hcy + r * 0.10), (hcx + r * 0.02, hcy + r * 0.40)], darken(cloth, 0.22), r * 0.08)
    sd.ln([(hcx + r * 0.18, hcy + r * 0.06), (hcx + r * 0.26, hcy + r * 0.28)], darken(cloth, 0.22), r * 0.08)
    # gold binding band
    bx0, by0 = hx1, hy1
    sd.ln([(bx0 - r * 0.22, by0 - r * 0.04), (bx0 + r * 0.22, by0 - r * 0.12)], ink, r * 0.26 + ow * 1.4)
    sd.ln([(bx0 - r * 0.22, by0 - r * 0.04), (bx0 + r * 0.22, by0 - r * 0.12)], band, r * 0.26)


def crown_emblem(sd, cx, cy, w, fill=GOLD, gem=RED, ink=INK, ow=5):
    """Three-point crown with gem; `w` = full width."""
    h = w * 0.62
    pts = [
        (cx - w * 0.5, cy + h * 0.42),
        (cx - w * 0.56, cy - h * 0.28),
        (cx - w * 0.24, cy + h * 0.06),
        (cx, cy - h * 0.5),
        (cx + w * 0.24, cy + h * 0.06),
        (cx + w * 0.56, cy - h * 0.28),
        (cx + w * 0.5, cy + h * 0.42),
    ]
    sd.poly(pts, fill, ink, ow)
    sd.ln([(cx - w * 0.52, cy + h * 0.22), (cx + w * 0.52, cy + h * 0.22)], darken(fill, 0.28), max(3, w * 0.07), caps=False)
    for px, py in ((cx - w * 0.56, cy - h * 0.28), (cx, cy - h * 0.5), (cx + w * 0.56, cy - h * 0.28)):
        sd.ell(px, py, w * 0.085, w * 0.085, GOLD_LIGHT, ink, max(2.5, w * 0.045))
    sd.ell(cx, cy + h * 0.20, w * 0.10, w * 0.085, gem, ink, max(2.5, w * 0.04))
    sd.ell(cx - w * 0.03, cy + h * 0.17, w * 0.03, w * 0.03, a(WHITE, 200), outline=None)


def shield_shape(sd, cx, cy, w, h, fill, trim, ink=INK, ow=6, emblem=None, emblem_scale=0.5, highlight=True):
    """Heater shield with trim line, highlight and optional emblem callback."""
    pts = [
        (cx - w * 0.5, cy - h * 0.44),
        (cx - w * 0.34, cy - h * 0.5),
        (cx + w * 0.34, cy - h * 0.5),
        (cx + w * 0.5, cy - h * 0.44),
        (cx + w * 0.5, cy + h * 0.06),
        (cx + w * 0.36, cy + h * 0.34),
        (cx, cy + h * 0.5),
        (cx - w * 0.36, cy + h * 0.34),
        (cx - w * 0.5, cy + h * 0.06),
    ]
    # drop shadow
    sd.poly([(x + w * 0.035, y + h * 0.045) for x, y in pts], a(INK, 90), outline=None)
    sd.poly(pts, trim if trim else fill, ink, ow)
    ip = [(cx + (x - cx) * 0.86, cy + (y - cy) * 0.86) for x, y in pts]
    sd.poly(ip, fill, ink, max(3.0, ow * 0.55))
    if highlight:
        hl = [(cx - w * 0.36, cy - h * 0.34), (cx - w * 0.06, cy - h * 0.38), (cx - w * 0.30, cy + h * 0.02), (cx - w * 0.40, cy - h * 0.04)]
        sd.poly(hl, a(WHITE, 52), outline=None)
    if emblem:
        emblem(sd, cx, cy + h * 0.02, min(w, h) * emblem_scale)
    return pts


def round_window(sd, cx, cy, w, h, frame, glass_a, glass_b=None, *, trim=None, glow=None,
                 cols=2, rows=3, ow=7, sill=None, arch_col=None, streak=True, glow_alpha=62):
    """Round-arched window with mullioned panes and optional glow/sill."""
    glass_b = glass_b or darken(glass_a, 0.16)
    x0, y0, x1, y1 = cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5
    R = max(8.0, w * 0.5 - ow)
    if glow is not None:
        glow_halo(sd, cx, cy - h * 0.04, w * 0.95, h * 0.86, glow, layers=5, alpha=glow_alpha)
    sd.rr((x0, y0, x1, y1), R, frame, INK, ow, corners=(True, True, False, False))
    m = max(12.0, w * 0.085)
    ix0, iy0, ix1, iy1 = x0 + m, y0 + m, x1 - m, y1 - m
    Ri = max(4.0, R - m)
    sd.rr((ix0, iy0, ix1, iy1), Ri, glass_a, INK, max(3.5, ow * 0.55), corners=(True, True, False, False))
    # panes: lower body grid
    body_top = iy0 + Ri * 1.02
    body_h = iy1 - body_top
    bw = 7.0 if cols < 4 else 5.0
    if rows > 0 and body_h > bw * 2 and cols > 0:
        cw = (ix1 - ix0 - bw * (cols + 1)) / float(cols)
        ch = (body_h - bw * (rows + 1)) / float(rows)
        for r in range(rows):
            for c in range(cols):
                col = glass_a if (r + c) % 2 == 0 else glass_b
                px0 = ix0 + bw + c * (cw + bw)
                py0 = body_top + bw + r * (ch + bw)
                sd.rr((px0, py0, px0 + cw, py0 + ch), min(8.0, cw * 0.22), col, a(INK, 120), 2.5)
    # arch head
    head_ell = (ix0 + 2, iy0 + 2, ix1 - 2, 2 * Ri + iy0 - 2)
    sd.chord(head_ell, 180, 360, arch_col or glass_b, a(INK, 120), 2.5)
    sd.ln([(cx, iy0 + 3), (cx, body_top)], a(INK, 200), 6, caps=False)
    sd.ln([(ix0 + 4, body_top - Ri * 0.34), (cx, body_top - Ri * 0.34)], a(INK, 150), 5, caps=False)
    # central + body bars
    top_y = iy0 + 3
    sd.ln([(cx, top_y), (cx, iy1 - 2)], a(INK, 190), bw + 2.5, caps=False)
    sd.ln([(ix0 + 2, body_top), (ix1 - 2, body_top)], a(INK, 190), bw + 2.5, caps=False)
    # glass highlight streaks
    if streak:
        sd.ln([(ix0 + w * 0.16, body_top + body_h * 0.16), (ix0 + w * 0.30, body_top + body_h * 0.44)], a(WHITE, 88), max(5.0, w * 0.05))
        sd.ln([(ix0 + w * 0.28, body_top + body_h * 0.12), (ix0 + w * 0.36, body_top + body_h * 0.28)], a(WHITE, 70), max(4.0, w * 0.035))
        sd.ln([(cx - w * 0.20, iy0 + Ri * 0.42), (cx - w * 0.10, iy0 + Ri * 0.70)], a(WHITE, 64), max(4.0, w * 0.035))
    if sill is not None:
        sd.rr((x0 - 16, y1 - 8, x1 + 16, y1 + 18), 8, sill, INK, ow * 0.8)
        sd.ln([(x0 - 8, y1 + 1), (x1 + 8, y1 + 1)], lighten(sill, 0.3), 4, caps=False)


def ink_line(col):
    """Mullion colour: dark ink always (keeps the cartoon outline language)."""
    return a(INK, 200)


def gothic_window(sd, cx, cy, w, h, frame, panes, *, glow=None, ow=7, sill=None, glass_pool=None):
    """Pointed gothic window with leaded stained glass (purple / rose / gold)."""
    x0, y0, x1, y1 = cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5
    apex_y = y0 - h * 0.05
    if glow is not None:
        glow_halo(sd, cx, cy, w * 1.0, h * 0.9, glow, layers=5, alpha=58)
    outer = [(x0, y1), (x0, cy - h * 0.02), (cx - w * 0.36, y0 + h * 0.10), (cx, apex_y),
             (cx + w * 0.36, y0 + h * 0.10), (x1, cy - h * 0.02), (x1, y1)]
    sd.poly(outer, frame, INK, ow)
    m = max(12.0, w * 0.075)
    inner = [(x0 + m, y1 - m), (x0 + m, cy + h * 0.02), (cx - w * 0.33, y0 + h * 0.11 + m * 1.2),
             (cx, apex_y + m * 1.6), (cx + w * 0.33, y0 + h * 0.11 + m * 1.2), (x1 - m, cy + h * 0.02), (x1 - m, y1 - m)]
    base_col = glass_pool or panes[0]
    sd.poly(inner, base_col, a(INK, 200), max(3.5, ow * 0.55))
    # stained panes: clipped to the window using a mask layer
    mask = Image.new("L", sd.img.size, 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(int(x * sd.k), int(y * sd.k)) for x, y in inner], fill=255)
    layer = Image.new("RGBA", sd.img.size, (0, 0, 0, 0))
    ld = dctx(layer)
    lsd = SD(layer, sd.k)
    cell = max(36.0, w / 3.4)
    nx = int(math.ceil(w / cell)) + 1
    ny = int(math.ceil(h / cell)) + 1
    rnd = random.Random(int(cx * 31 + cy * 17 + w * 7))
    for r in range(ny):
        for c in range(nx):
            px = x0 + c * cell + (cell * 0.5 if r % 2 else 0)
            py = y0 + r * cell * 0.86
            col = panes[(r * 3 + c * 5 + r * c) % len(panes)]
            lsd.rr((px + 3, py + 3, px + cell - 3, py + cell * 0.86 - 3), 5, col, a(INK, 210), 3)
            if rnd.random() < 0.35:
                lsd.ln([(px + 10, py + cell * 0.5), (px + cell * 0.55, py + cell * 0.24)], a(WHITE, 70), 4)
    # composite panes through the window mask
    masked = Image.composite(layer, Image.new("RGBA", sd.img.size, (0, 0, 0, 0)), mask)
    sd.img.alpha_composite(masked)
    # bold leading over the glass
    sd.ln([(cx, apex_y + m * 1.7), (cx, y1 - m)], a(INK, 220), 7, caps=False)
    for yy in (y0 + h * 0.26, y0 + h * 0.50, y0 + h * 0.74):
        half = w * (0.28 if yy < cy else 0.42)
        sd.ln([(cx - half, yy), (cx + half, yy)], a(INK, 200), 6, caps=False)
    sd.ln([(x0 + m + w * 0.16, y1 - h * 0.22), (x0 + m + w * 0.26, y0 + h * 0.30)], a(WHITE, 62), max(4.0, w * 0.035))
    if sill is not None:
        sd.rr((x0 - 14, y1 - 8, x1 + 14, y1 + 18), 8, sill, INK, ow * 0.8)
        sd.ln([(x0 - 6, y1 + 1), (x1 + 6, y1 + 1)], lighten(sill, 0.3), 4, caps=False)


def chain(sd, x0, y0, x1, y1, col=STEEL_DARK, link=15.0, w=5.0, ink=INK):
    """Hanging chain made of alternating front/back oval links."""
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 1.0:
        return
    n = max(1, int(dist / (link * 0.95)))
    ux, uy = dx / dist, dy / dist
    ang = math.degrees(math.atan2(dy, dx))
    for i in range(n):
        t = (i + 0.5) / n
        px, py = x0 + dx * t, y0 + dy * t
        if i % 2 == 0:
            sd.ell(px, py, link * 0.62, link * 0.36, None, ink, w + 3)
            sd.ell(px, py, link * 0.62, link * 0.36, None, col, w)
            sd.arc((px - link * 0.5, py - link * 0.26, px + link * 0.5, py + link * 0.26), 200, 320, lighten(col, 0.4), max(2.0, w * 0.45))
        else:
            sd.ln([(px - ux * link * 0.42, py - uy * link * 0.42), (px + ux * link * 0.42, py + uy * link * 0.42)], ink, w + 3)
            sd.ln([(px - ux * link * 0.42, py - uy * link * 0.42), (px + ux * link * 0.42, py + uy * link * 0.42)], col, w)


def rivet(sd, x, y, r, fill=STEEL_LIGHT, ink=INK, ow=None):
    ow = ow if ow is not None else max(2.2, r * 0.42)
    sd.ell(x, y, r, r, fill, ink, ow)
    sd.ell(x - r * 0.28, y - r * 0.28, r * 0.32, r * 0.32, a(WHITE, 150), outline=None)
