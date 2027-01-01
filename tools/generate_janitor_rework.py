#!/usr/bin/env python3
"""Reworked janitor sprite — drawn from the 'janitor new 3d.jpeg' design sheet.

Design cues taken from the reference sheet:
  * safety-yellow / slate-navy maintenance jumpsuit with silver cuff bands
  * hazard-stripe arm bands and calf bands, grey knee pads, brown work boots
  * olive ball cap + grey radio headset with boom mic, brown work gloves
  * grey twin-tank service backpack, brown webbing belt with tools and pouches
  * grey mop cart / bucket tote and flat grey mop (subtle violet clean-glow kept
    so the player still reads instantly on the purple/gold dungeon palette)

Usage:
    python tools/generate_janitor_rework.py [--out art_src/work/janitor_rework/janitor.png]
                                           [--max-side 640] [--preview-dir DIR]

The generator is deterministic: running it twice produces byte-identical pixels
apart from PNG encoder metadata.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artlib import smooth_closed  # noqa: E402

# Design space. Everything is drawn at 2x and downsampled for clean ink edges.
W, H = 1100, 1400
S = 2

# ---------------------------------------------------------------------------
# Palette (sampled/interpreted from the reference sheet, with the game's ink)
# ---------------------------------------------------------------------------
INK = (27, 18, 38, 255)
INK_SOFT = (48, 35, 64, 255)
WHITE = (250, 248, 242, 255)

Y = (233, 178, 40, 255)          # safety yellow
Y_LT = (250, 212, 92, 255)
Y_DK = (184, 126, 22, 255)
Y_DEEP = (138, 90, 16, 255)

NAVY = (61, 78, 103, 255)
NAVY_LT = (88, 108, 136, 255)
NAVY_DK = (40, 53, 74, 255)
NAVY_DEEP = (27, 36, 52, 255)
SHIRT = (45, 49, 59, 255)

STEEL = (146, 157, 169, 255)
STEEL_LT = (205, 214, 224, 255)
STEEL_DK = (92, 102, 114, 255)
STEEL_DEEP = (58, 65, 76, 255)

OLIVE = (128, 121, 90, 255)
OLIVE_LT = (164, 155, 119, 255)
OLIVE_DK = (88, 83, 59, 255)

SKIN = (233, 166, 126, 255)
SKIN_LT = (247, 193, 158, 255)
SKIN_DK = (192, 126, 94, 255)
SKIN_DEEP = (150, 92, 68, 255)

HAIR = (86, 58, 42, 255)
HAIR_LT = (122, 86, 62, 255)
HAIR_DK = (55, 36, 27, 255)

LEATHER = (142, 96, 62, 255)
LEATHER_LT = (176, 126, 85, 255)
LEATHER_DK = (92, 60, 38, 255)

BELT = (126, 95, 66, 255)
BELT_LT = (164, 128, 92, 255)
BELT_DK = (80, 58, 40, 255)

GLOVE = (178, 132, 86, 255)
GLOVE_LT = (206, 161, 113, 255)
GLOVE_DK = (122, 86, 52, 255)

BOOT = (126, 84, 56, 255)
BOOT_LT = (164, 114, 78, 255)
BOOT_DK = (80, 52, 36, 255)
SOLE = (55, 39, 32, 255)

PAD = (137, 143, 125, 255)
PAD_LT = (181, 185, 163, 255)
PAD_DK = (91, 96, 82, 255)

PURPLE = (139, 92, 246, 255)
PURPLE_LT = (196, 181, 253, 255)
PURPLE_PALE = (226, 216, 255, 255)

FONT_BOLD = ROOT / "assets" / "fonts" / "Nunito-Variable.ttf"
FONT_DISPLAY = ROOT / "assets" / "fonts" / "LilitaOne-Regular.ttf"


def font(size: int, display: bool = False, weight: int = 850):
    path = FONT_DISPLAY if display else FONT_BOLD
    f = ImageFont.truetype(str(path), int(size * S))
    if not display:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


# ---------------------------------------------------------------------------
# Scaled drawing canvas
# ---------------------------------------------------------------------------
class Art:
    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    @staticmethod
    def _p(pts):
        return [(float(x) * S, float(y) * S) for x, y in pts]

    @staticmethod
    def _b(box):
        x0, y0, x1, y1 = box
        return [x0 * S, y0 * S, x1 * S, y1 * S]

    def ell(self, box, fill=None, outline=INK, w=11):
        self.d.ellipse(self._b(box), fill=fill, outline=outline,
                       width=int(w * S) if outline else 0)

    def rr(self, box, radius, fill=None, outline=INK, w=11):
        self.d.rounded_rectangle(self._b(box), radius=int(radius * S), fill=fill,
                                 outline=outline, width=int(w * S) if outline else 0)

    def poly(self, pts, fill=None, outline=INK, w=11):
        p = self._p(pts)
        if fill:
            self.d.polygon(p, fill=fill)
        if outline:
            self.d.line(p + [p[0]], fill=outline, width=int(w * S), joint="curve")
            self._round_joints(p, outline, w)

    def blob(self, pts, fill=None, outline=INK, w=11, samples=10):
        sp = self._p(smooth_closed(pts, samples))
        if fill:
            self.d.polygon(sp, fill=fill)
        if outline:
            self.d.line(sp + [sp[0]], fill=outline, width=int(w * S), joint="curve")
            self._round_joints(sp, outline, w)

    def _round_joints(self, p, color, w):
        r = w * S / 2.0
        # only the original corner density matters; sampling all points is cheap enough
        for x, y in p:
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def line(self, pts, fill=INK, w=11, caps=True):
        p = self._p(pts)
        self.d.line(p, fill=fill, width=int(w * S), joint="curve")
        if caps:
            r = w * S / 2.0
            for x, y in (p[0], p[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def oline(self, pts, fill, w=15, outline=INK, ow=9, caps=True):
        self.line(pts, outline, w + 2 * ow, caps)
        self.line(pts, fill, w, caps)

    def arc(self, box, start, end, fill, w=10):
        self.d.arc(self._b(box), start=start, end=end, fill=fill, width=int(w * S))

    def chord(self, box, start, end, fill, outline=None, w=0):
        self.d.chord(self._b(box), start=start, end=end, fill=fill, outline=outline,
                     width=int(w * S) if outline else 1)

    def pie(self, box, start, end, fill):
        self.d.pieslice(self._b(box), start=start, end=end, fill=fill)

    def text(self, xy, s, f, fill=INK, anchor="mm", stroke=0, stroke_fill=INK):
        self.d.text((xy[0] * S, xy[1] * S), s, font=f, fill=fill, anchor=anchor,
                    stroke_width=int(stroke * S), stroke_fill=stroke_fill)

    def dashed(self, pts, fill, w=5, dash=14, gap=10):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            if ln <= 1e-6:
                continue
            ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
            t = 0.0
            while t < ln:
                t2 = min(ln, t + dash)
                self.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * t2, y0 + uy * t2)], fill, w)
                t += dash + gap

    def rotated_rect(self, cx, cy, w, h, angle_deg, fill, outline=INK, ow=10, radius=10):
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        corners = []
        for lx, ly in ((-w / 2, -h / 2), (w / 2, -h / 4), (w / 2, h / 2), (-w / 2, h / 2)):
            corners.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
        self.poly(corners, fill, outline, ow)


def hazard_band(a: Art, cx, cy, w, h, tilt_deg=0.0, stripe=19, outline=True, ow=8, radius=None):
    """Yellow/ink hazard block (drawn as a clipped stripe stack)."""
    layer = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer, "RGBA")
    # mask rounded rectangle in design coords
    mask = Image.new("L", (W * S, H * S), 0)
    md = ImageDraw.Draw(mask)
    box = [(cx - w / 2) * S, (cy - h / 2) * S, (cx + w / 2) * S, (cy + h / 2) * S]
    rad = int((radius if radius is not None else min(w, h) * 0.22) * S)
    md.rounded_rectangle(box, radius=rad, fill=255)
    # if tilted, rotate mask + layer around the center later
    ld.rectangle([box[0] - 40 * S, box[1] - 40 * S, box[2] + 40 * S, box[3] + 40 * S], fill=(242, 194, 48, 255))
    stripe_col = (36, 30, 40, 255)
    start = box[0] - (box[3] - box[1]) - 40 * S
    step = stripe * 2 * S
    n = int((box[2] - box[0] + (box[3] - box[1]) * 2 + 120 * S) / step) + 3
    for i in range(n):
        x0 = start + i * step
        s = stripe * S * 0.92
        skew = (h + 60) * S * 0.62
        pts = [(x0, box[3] + 30 * S), (x0 + s, box[3] + 30 * S),
               (x0 + s + skew, box[1] - 30 * S), (x0 + skew, box[1] - 30 * S)]
        ld.polygon(pts, fill=stripe_col)
    layer.putalpha(Image.composite(layer.getchannel("A"), Image.new("L", mask.size, 0), mask))
    if abs(tilt_deg) > 1e-3:
        layer = layer.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, center=(cx * S, cy * S))
    a.img = Image.alpha_composite(a.img, layer)
    a.d = ImageDraw.Draw(a.img, "RGBA")
    if outline:
        a.rr((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius if radius is not None else min(w, h) * 0.22,
             fill=None, outline=INK, w=ow)


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------
def draw_backpack(a: Art):
    # top carry loop peeking over the right shoulder behind the head
    a.oline([(592, 386), (592, 336), (610, 316), (642, 314), (660, 334), (664, 388)], STEEL_DK, w=13, ow=8)
    a.line([(600, 344), (614, 326), (640, 324)], STEEL, 4)
    # right-side service tank, visible past the shoulder and sleeve
    a.rr((720, 398, 800, 612), 28, STEEL_DK, INK, 12)
    a.rr((730, 408, 768, 596), 18, STEEL, None)
    a.rr((738, 420, 750, 552), 6, STEEL_LT, None)
    a.rr((726, 388, 760, 410), 9, STEEL_DK, INK, 10)
    a.rr((724, 440, 798, 468), 9, STEEL_DEEP, None)
    a.rr((724, 558, 798, 586), 9, STEEL_DEEP, None)
    a.rr((738, 500, 788, 544), 10, (70, 108, 146, 255), INK, 8)
    a.rr((746, 508, 770, 530), 6, (132, 200, 230, 255), None)
    a.ell((772, 510, 780, 518), (226, 240, 248, 255), None)
    # corrugated hose looping from the tank top across the back of the neck
    hose = [(746, 390), (732, 368), (690, 360), (656, 372), (640, 392)]
    a.oline(hose, STEEL_DEEP, w=10, ow=6)
    for t in range(1, 12):
        x = 746 - 104 * t / 12
        y = 388 - 32 * math.sin(math.pi * t / 12) - (t / 12) * 4
        a.line([(x - 5, y - 3), (x + 5, y + 4)], STEEL, 2.5)
    # second pack mass peeking left of the torso
    a.rr((356, 438, 398, 610), 18, STEEL_DK, INK, 11)
    a.rr((362, 446, 382, 590), 10, STEEL, None)
    a.line([(367, 462), (367, 540)], STEEL_LT, 4)


def draw_mop(a: Art, glow: float = 1.0):
    # Soft violet cleaning aura behind the mop head (kept from the purple mop identity).
    # `glow` scales the aura size/strength and the sparkles for the idle pulse (1.0 = rest pose).
    glow_scale = float(glow)
    halo = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(halo, "RGBA")
    for rx, ry, cy, alpha in ((112, 94, 1290, 34), (86, 66, 1288, 48), (54, 42, 1286, 62)):
        rx = rx * glow_scale
        ry = ry * glow_scale
        alpha = min(255, int(round(alpha * glow_scale)))
        gd.ellipse([(124 - rx) * S, (cy - ry) * S, (124 + rx) * S, (cy + ry) * S],
                   fill=(139, 92, 246, alpha))
    glow = halo.filter(ImageFilter.GaussianBlur(22 * S))
    a.img = Image.alpha_composite(a.img, glow)
    a.d = ImageDraw.Draw(a.img, "RGBA")

    # handle line: rubber grip top -> steel shaft -> socket -> mop head
    top = (332, 640)
    hand = (260, 800)
    ferrule = (132, 1166)
    # rubber grip
    a.oline([top, (315, 696)], (86, 72, 66, 255), w=24, ow=8)
    a.line([(330, 652), (316, 688)], (142, 122, 104, 255), 5)
    a.ell((320, 626, 346, 652), STEEL, INK, 8)
    # steel shaft
    a.oline([(315, 696), hand, ferrule], STEEL_LT, w=20, ow=8)
    a.line([(310, 708), (252, 806), (126, 1155)], STEEL, 8)
    a.line([(306, 705), (247, 797), (122, 1150)], (240, 245, 250, 255), 4)
    # couplers
    for (cx, cy, ang) in ((295, 738, 21), (210, 930, 21), (156, 1102, 21)):
        a.rotated_rect(cx, cy, 34, 22, ang, STEEL_DK, INK, 7, 7)
        a.rotated_rect(cx - 4, cy - 3, 18, 5, ang, STEEL_LT, None, 0, 3)
    # socket joining handle to the head bar
    a.rotated_rect(125, 1170, 34, 48, 21, STEEL, INK, 9, 9)
    a.rotated_rect(120, 1164, 12, 30, 21, STEEL_LT, None, 0, 6)

    # ---- broad grey mop cloth: overlapping rounded strands fanning down ----
    # (drawn first, roots are tucked under the steel mop bar so it reads as one mop)
    strands = [
        ([(36, 1196), (64, 1206), (66, 1248), (52, 1290), (26, 1296), (12, 1258), (20, 1216)], (148, 160, 176, 255)),
        ([(58, 1204), (96, 1214), (96, 1262), (84, 1320), (56, 1330), (34, 1296), (40, 1244)], (186, 196, 210, 255)),
        ([(88, 1212), (130, 1220), (132, 1272), (120, 1340), (88, 1352), (68, 1312), (72, 1256)], (164, 176, 192, 255)),
        ([(120, 1218), (164, 1226), (170, 1280), (160, 1348), (128, 1358), (104, 1320), (106, 1262)], (214, 222, 232, 255)),
        ([(152, 1224), (196, 1232), (208, 1276), (198, 1334), (168, 1344), (144, 1310), (144, 1258)], (176, 187, 202, 255)),
        ([(184, 1228), (220, 1234), (238, 1266), (230, 1310), (204, 1318), (182, 1290), (176, 1248)], (198, 208, 220, 255)),
        ([(208, 1228), (232, 1232), (252, 1256), (250, 1282), (230, 1288), (210, 1268)], (152, 164, 180, 255)),
    ]
    for pts, col in strands:
        a.blob(pts, col, INK, 10, 9)
    # soft cloth folds inside the strands
    for pts, col, w in (
        ([(48, 1240), (40, 1280)], (112, 124, 140, 255), 5),
        ([(76, 1244), (62, 1304)], (132, 144, 160, 255), 5),
        ([(108, 1250), (98, 1320)], (112, 124, 140, 255), 5),
        ([(140, 1256), (136, 1328)], (158, 170, 184, 255), 5),
        ([(176, 1258), (184, 1318)], (124, 136, 152, 255), 5),
        ([(208, 1254), (222, 1296)], (140, 152, 168, 255), 5),
    ):
        a.line(pts, col, w)
    # violet cleaning-wash at the strand tips (ties the mop to the purple kit)
    for pts in (
        [(30, 1280), (52, 1276), (62, 1290), (40, 1300), (20, 1292)],
        [(84, 1322), (112, 1318), (124, 1338), (96, 1350), (74, 1338)],
        [(158, 1324), (186, 1316), (198, 1334), (170, 1344), (148, 1336)],
        [(220, 1284), (246, 1274), (252, 1288), (230, 1296)],
    ):
        a.blob(pts, (167, 139, 250, 150), None, 0, 8)

    # steel mop bar over the strand roots (perpendicular to the handle)
    ang = 18
    a.rotated_rect(133, 1192, 190, 42, ang, STEEL, INK, 11, 18)
    a.rotated_rect(130, 1183, 160, 12, ang, STEEL_LT, None, 0, 6)
    # clamp teeth / rivets along the bar
    for i, dx in enumerate((-66, -33, 0, 33, 66)):
        cx = 132 + dx
        cy = 1204 + dx * 0.31
        a.ell((cx - 8, cy - 8, cx + 8, cy + 8), STEEL_DK, INK, 6)
        a.ell((cx - 3, cy - 4, cx + 2, cy + 1), STEEL_LT, None)

    # sparkles
    for sx, sy, r, col in ((26, 1166, 16, PURPLE_LT), (270, 1232, 12, PURPLE_PALE), (236, 1354, 10, PURPLE_LT), (58, 1350, 9, WHITE)):
        pts = []
        for i in range(8):
            ang2 = -math.pi / 2 + i * math.pi / 4
            rr = (r if i % 2 == 0 else r * 0.34) * glow_scale
            pts.append((sx + math.cos(ang2) * rr, sy + math.sin(ang2) * rr))
        a.poly(pts, col, INK, 5)


def draw_bucket(a: Art):
    # Wire handle arch behind the hand, attached to the rim lugs.
    a.oline([(756, 838), (752, 766), (786, 730), (850, 724), (912, 744), (936, 806), (940, 842)],
            STEEL_LT, w=13, ow=8)
    a.line([(760, 770), (792, 738), (850, 732)], (238, 243, 248, 255), 4)

    # main tote body (slightly 3/4 perspective: left side face + front face)
    body = [(754, 838), (950, 842), (934, 1004), (910, 1028), (790, 1024), (772, 1000)]
    a.blob(body, STEEL_DK, INK, 12, 4)
    # left highlight face
    a.poly([(766, 848), (806, 850), (818, 1010), (792, 1000)], (164, 176, 189, 255), None)
    a.poly([(778, 860), (794, 860), (800, 990), (786, 984)], (200, 211, 222, 255), None)
    # front face plate
    a.rr((822, 862, 930, 998), 15, (126, 138, 152, 255), INK, 8)
    a.rr((834, 874, 918, 986), 10, (150, 162, 176, 255), None)
    a.rr((842, 880, 910, 902), 7, (112, 124, 138, 255), None)
    # center latch / embossed plate
    a.rr((862, 922, 892, 972), 7, (96, 108, 122, 255), INK, 6)
    a.rr((868, 930, 886, 938), 3, STEEL_LT, None)
    # rivets
    for rx, ry in ((770, 862), (778, 982), (928, 870), (922, 992), (812, 860)):
        a.ell((rx - 5, ry - 5, rx + 5, ry + 5), STEEL_LT, INK, 4)
    # bottom rim
    a.rr((784, 1004, 920, 1028), 11, (88, 98, 110, 255), INK, 8)

    # rim / open top
    a.rr((738, 808, 970, 860), 23, STEEL, INK, 12)
    a.rr((746, 818, 962, 850), 15, STEEL_LT, None)
    a.ell((766, 822, 946, 858), (64, 74, 88, 255), INK, 8)
    # soapy blue-violet water + cleaning cloth inside
    a.ell((776, 829, 936, 856), (112, 146, 182, 255), None)
    a.blob([(790, 842), (810, 832), (842, 836), (856, 846), (828, 852), (800, 850)], (188, 212, 232, 255), None, 0, 8)
    a.blob([(862, 842), (882, 832), (914, 838), (922, 848), (892, 852), (870, 850)], (178, 158, 246, 230), None, 0, 8)
    for bx, by, br in ((826, 838, 9), (848, 842, 5), (892, 838, 7), (908, 842, 4)):
        a.ell((bx - br, by - br, bx + br, by + br), (226, 238, 249, 255), (88, 108, 136, 255), 3)

    # lugs where handle meets rim
    a.rr((744, 820, 772, 854), 9, STEEL_DK, INK, 8)
    a.rr((934, 824, 962, 858), 9, STEEL_DK, INK, 8)
    # handle arch in front of rim
    a.oline([(758, 838), (756, 774), (792, 742), (850, 738), (906, 758), (932, 812), (946, 842)],
            STEEL_LT, w=12, ow=7)
    a.line([(764, 780), (794, 750), (846, 744)], (244, 248, 252, 255), 4)

    # clipboard / long tool tucked into the side
    a.oline([(964, 842), (986, 884), (978, 950)], (118, 98, 80, 255), w=14, ow=7)
    a.line([(970, 850), (984, 886), (978, 934)], BELT_LT, 5)
    # purple clean-water glint + sparkle
    a.ell((774, 834, 792, 846), PURPLE_PALE, None)
    for sx, sy, r, col in ((978, 762, 12, PURPLE_LT), (728, 930, 10, PURPLE_PALE)):
        pts = []
        for i in range(8):
            ang2 = -math.pi / 2 + i * math.pi / 4
            rr = r if i % 2 == 0 else r * 0.34
            pts.append((sx + math.cos(ang2) * rr, sy + math.sin(ang2) * rr))
        a.poly(pts, col, INK, 4)


def draw_legs(a: Art):
    # ---- rear leg silhouettes (navy base) ---------------------------------
    left_leg = [(398, 728), (520, 728), (526, 840), (520, 930), (512, 1000), (508, 1090), (506, 1168), (494, 1206),
                (406, 1206), (394, 1168), (394, 1090), (394, 1000), (388, 920), (386, 840)]
    right_leg = [(584, 728), (706, 728), (716, 840), (714, 930), (706, 1000), (706, 1090), (704, 1168), (692, 1206),
                 (604, 1206), (592, 1168), (592, 1090), (584, 1000), (578, 930), (576, 840)]
    a.blob(left_leg, NAVY, INK, 12, 5)
    a.blob(right_leg, NAVY, INK, 12, 5)

    # navy shading strips on outer edges
    a.blob([(398, 770), (424, 786), (418, 912), (400, 930), (392, 870)], NAVY_DK, None, 0, 6)
    a.blob([(690, 770), (706, 792), (710, 900), (698, 932), (682, 900)], NAVY_DK, None, 0, 6)

    # ---- yellow cargo panels (outer thigh) --------------------------------
    a.blob([(386, 772), (476, 770), (500, 802), (496, 892), (470, 938), (402, 932), (382, 882), (380, 820)],
           Y, INK, 11, 6)
    a.blob([(402, 790), (462, 788), (478, 812), (468, 830), (408, 830), (392, 812)], Y_LT, None, 0, 5)
    a.blob([(404, 850), (466, 846), (476, 880), (464, 920), (414, 922), (396, 892)], Y_DK, (120, 80, 16, 255), 6, 5)
    a.poly([(420, 872), (452, 870), (452, 904), (420, 906)], Y, None)
    a.line([(386, 834), (486, 828)], (120, 80, 16, 255), 5)
    # left thigh strap + buckle
    a.poly([(378, 904), (498, 880), (502, 906), (382, 934)], BELT, INK, 10)
    a.line([(388, 908), (492, 886)], BELT_LT, 5)
    a.rr((438, 892, 474, 922), 7, STEEL, INK, 7)
    a.rr((447, 899, 464, 915), 4, STEEL_DK, None)

    a.blob([(630, 770), (718, 772), (724, 842), (718, 902), (694, 938), (636, 930), (614, 890), (612, 812)],
           Y, INK, 11, 6)
    a.blob([(644, 790), (702, 790), (714, 812), (700, 828), (650, 828), (632, 812)], Y_LT, None, 0, 5)
    a.blob([(636, 842), (700, 842), (706, 882), (690, 918), (646, 920), (624, 884)], Y_DK, (120, 80, 16, 255), 6, 5)
    a.poly([(650, 866), (682, 866), (684, 900), (650, 902)], Y, None)
    # little violet 0xTREAM tab on right cargo pocket
    a.rr((662, 872, 678, 894), 4, PURPLE, INK, 4)
    a.rr((667, 878, 673, 888), 2, PURPLE_PALE, None)
    a.line([(626, 832), (712, 832)], (120, 80, 16, 255), 5)

    # ---- yellow knee-to-mid-calf panels + hazard bands ---------------------
    for (x0, x1, cxm, side) in ((392, 520, 456, -1), (584, 712, 648, 1)):
        a.blob([(x0 + 8, 982), (x1 - 8, 982), (x1 - 2, 1044), (x1 - 6, 1100), (x0 + 6, 1100), (x0 + 2, 1044)],
               Y, INK, 10, 5)
        a.blob([(x0 + 16, 990), (x0 + 38, 990), (x0 + 32, 1088), (x0 + 12, 1088)], Y_LT, None, 0, 5)
        a.blob([(x1 - 38, 990), (x1 - 10, 992), (x1 - 12, 1090), (x1 - 32, 1090)], Y_DK, None, 0, 5)
        a.line([(x0 + 12, 1088), (x1 - 12, 1088)], (120, 80, 16, 255), 5)
        # crease lines above knee pad
        a.line([(cxm - 20, 1006), (cxm - 6, 1050)], Y_DEEP, 4)
        a.line([(cxm + 16, 1008), (cxm + 2, 1052)], Y_DEEP, 4)

    # hazard stripe bands over lower calf, just above the cuff
    hazard_band(a, 452, 1136, 120, 36, tilt_deg=0, stripe=16, ow=8)
    hazard_band(a, 648, 1136, 120, 36, tilt_deg=0, stripe=16, ow=8)
    # cuff bunched above the boots
    for (x0, x1) in ((398, 508), (592, 702)):
        a.rr((x0, 1158, x1, 1214), 20, NAVY_DK, INK, 12)
        a.line([(x0 + 18, 1174), (x0 + 12, 1200)], NAVY_LT, 6)
        a.line([(x0 + 48, 1174), (x0 + 48, 1202)], NAVY_LT, 6)
        a.line([(x0 + 78, 1174), (x0 + 84, 1200)], NAVY, 6)

    # ---- knee pads ---------------------------------------------------------
    for cxm in (452, 648):
        # strap tabs behind the pad
        a.rr((cxm - 74, 988, cxm - 54, 1026), 8, BELT_DK, INK, 8)
        a.rr((cxm + 54, 988, cxm + 74, 1026), 8, BELT_DK, INK, 8)
        # pad shell
        a.rr((cxm - 62, 954, cxm + 62, 1048), 34, PAD, INK, 12)
        a.rr((cxm - 48, 964, cxm - 8, 1034), 22, PAD_LT, None)
        a.rr((cxm + 20, 972, cxm + 52, 1038), 18, PAD_DK, None)
        a.arc((cxm - 46, 964, cxm + 34, 1040), 200, 300, (221, 223, 203, 255), 7)
        # rivets
        for dx, dy in ((-40, 974), (40, 974), (-40, 1028), (40, 1028)):
            a.ell((cxm + dx - 5, dy - 5, cxm + dx + 5, dy + 5), PAD_DK, INK, 4)
        # scuffs
        a.line([(cxm - 24, 1002), (cxm - 8, 1018)], (105, 110, 94, 255), 4)
        a.line([(cxm + 4, 990), (cxm + 18, 998)], (105, 110, 94, 255), 4)

    # ---- boots -------------------------------------------------------------
    def boot(x0, x1, toe_dir, cx_boot):
        # sole
        if toe_dir < 0:
            sole = [(x0 - 68, 1284), (x0 - 74, 1316), (x0 - 48, 1328), (x1 + 4, 1328), (x1 + 12, 1302), (x1 - 6, 1272)]
            upper = [(x0 - 2, 1190), (x1 - 2, 1190), (x1 + 8, 1250), (x1 + 10, 1296), (x0 - 48, 1304), (x0 - 66, 1284), (x0 - 44, 1250), (x0 - 6, 1224)]
        else:
            sole = [(x1 + 68, 1284), (x1 + 74, 1316), (x1 + 48, 1328), (x0 - 4, 1328), (x0 - 12, 1302), (x0 + 6, 1272)]
            upper = [(x1 + 2, 1190), (x0 + 2, 1190), (x0 - 8, 1250), (x0 - 10, 1296), (x1 + 48, 1304), (x1 + 66, 1284), (x1 + 44, 1250), (x1 + 6, 1224)]
        a.blob(sole, SOLE, INK, 11, 5)
        a.blob(upper, BOOT, INK, 12, 5)
        # toe cap highlight
        if toe_dir < 0:
            a.blob([(x0 - 44, 1264), (x0 - 24, 1248), (x0 + 4, 1254), (x0 - 10, 1280), (x0 - 42, 1282)], BOOT_LT, None, 0, 6)
            a.blob([(x0 - 64, 1290), (x0 - 34, 1298), (x1, 1296), (x1, 1310), (x0 - 44, 1312)], BOOT_DK, None, 0, 5)
            a.line([(x0 - 62, 1310), (x0 - 70, 1320), (x0 - 46, 1331)], (30, 22, 22, 255), 8)
        else:
            a.blob([(x1 + 44, 1264), (x1 + 24, 1248), (x1 - 4, 1254), (x1 + 10, 1280), (x1 + 42, 1282)], BOOT_LT, None, 0, 6)
            a.blob([(x1 + 64, 1290), (x1 + 34, 1298), (x1, 1296), (x1, 1310), (x1 + 44, 1312)], BOOT_DK, None, 0, 5)
            a.line([(x1 + 62, 1310), (x1 + 70, 1320), (x1 + 46, 1331)], (30, 22, 22, 255), 8)
        # shaft shading + panel seams
        a.line([(x0 + 20, 1206), (x0 + 12, 1262)], BOOT_DK, 5)
        a.line([(x1 - 20, 1206), (x1 - 12, 1262)], BOOT_DK, 5)
        # padded collar
        a.rr((x0 - 8, 1182, x1 + 8, 1216), 13, BOOT_LT, INK, 11)
        a.line([(x0 + 8, 1192), (x0 + 36, 1186), (x0 + 54, 1192)], (214, 164, 120, 255), 4)
        # tongue + laces
        a.rr((cx_boot - 20, 1218, cx_boot + 20, 1272), 10, BOOT_DK, INK, 8)
        for i in range(4):
            ly = 1228 + i * 12
            a.line([(cx_boot - 20, ly), (cx_boot + 20, ly + 7)], (224, 188, 142, 255), 5)
            a.line([(cx_boot + 20, ly), (cx_boot - 20, ly + 7)], (200, 162, 120, 255), 5)
        for ex in (cx_boot - 22, cx_boot + 22):
            for i in range(4):
                ly = 1227 + i * 12
                a.ell((ex - 4, ly - 4, ex + 4, ly + 4), STEEL_LT, INK, 3)
        # toe seam
        if toe_dir < 0:
            a.arc((x0 - 48, 1238, x0 + 14, 1308), 120, 250, BOOT_DK, 5)
        else:
            a.arc((x1 - 14, 1238, x1 + 48, 1308), 290, 60, BOOT_DK, 5)

    boot(406, 496, -1, 448)
    boot(604, 694, 1, 650)


def draw_torso(a: Art):
    # Base yellow jumpsuit torso
    torso = [(416, 392), (452, 368), (505, 356), (552, 352), (600, 356), (650, 368), (688, 392), (706, 456),
             (704, 540), (692, 610), (690, 706), (412, 706), (408, 610), (398, 540), (396, 456)]
    a.blob(torso, Y, INK, 13, 7)

    # dark side shading + right-side shadow
    a.blob([(650, 386), (692, 404), (706, 470), (700, 560), (688, 606), (666, 600), (674, 500), (658, 430)], Y_DK, None, 0, 6)
    a.blob([(420, 398), (456, 380), (482, 386), (462, 420), (436, 452), (410, 464), (402, 438)], Y_LT, None, 0, 6)
    # central belly highlight / scuffs
    a.blob([(466, 560), (520, 552), (560, 570), (606, 556), (646, 574), (632, 612), (486, 614)], Y_LT, None, 0, 5)
    a.blob([(520, 614), (568, 604), (612, 620), (590, 642), (534, 638)], Y_DK, None, 0, 5)
    a.blob([(678, 622), (698, 604), (704, 660), (686, 680)], Y_DEEP, None, 0, 5)

    # navy lower band (clipped by drawing inside the torso outline)
    band = [(409, 604), (448, 594), (500, 600), (552, 612), (602, 600), (654, 594), (692, 604), (692, 706),
            (412, 706), (408, 640)]
    a.blob(band, NAVY, None, 0, 7)
    # ensure the navy band respects the outer torso outline: redraw the outer ink line on the sides
    a.line([(409, 604), (404, 610), (408, 660), (412, 706)], INK, 13)
    a.line([(692, 604), (696, 612), (694, 660), (690, 706)], INK, 13)
    a.blob([(430, 616), (500, 608), (548, 622), (534, 650), (456, 648)], NAVY_LT, None, 0, 6)
    a.blob([(590, 620), (662, 608), (688, 630), (678, 674), (604, 668)], NAVY_DK, None, 0, 6)
    # soft seam where yellow and navy meet
    a.blob([(448, 594), (500, 600), (552, 612), (602, 600), (654, 594)], None, NAVY_DEEP, 5, 7)

    # center zipper
    a.line([(552, 408), (552, 704)], NAVY_DEEP, 6)
    a.line([(557, 414), (557, 700)], (94, 108, 132, 255), 3)
    a.rr((544, 404, 560, 448), 6, STEEL, INK, 7)
    a.rr((548, 414, 556, 428), 3, STEEL_DK, None)

    # ---- chest pockets -----------------------------------------------------
    # viewer-left pocket with diagonal zip
    a.rr((418, 486, 518, 578), 14, Y, INK, 10)
    a.rr((426, 494, 510, 570), 10, (238, 186, 54, 255), None)
    a.line([(430, 506), (498, 494)], (116, 78, 20, 255), 6)
    a.line([(434, 511), (500, 499)], Y_LT, 3)
    a.rr((488, 492, 504, 510), 5, STEEL_LT, INK, 6)
    a.line([(426, 512), (426, 570)], Y_DK, 4)
    # viewer-right pocket holding the ID badge
    a.rr((586, 468, 680, 566), 14, Y, INK, 10)
    a.rr((594, 476, 672, 556), 10, (238, 186, 54, 255), None)
    a.line([(598, 488), (654, 482)], (116, 78, 20, 255), 6)
    a.line([(598, 494), (650, 488)], Y_LT, 3)
    a.line([(596, 505), (596, 556)], Y_DK, 4)

    # name / brand patches (white with ink border)
    a.rr((424, 424, 512, 458), 8, (244, 238, 220, 255), INK, 8)
    a.text((468, 440), "0xTREAM", font(17), INK, "mm")
    a.rr((590, 424, 678, 458), 8, (244, 238, 220, 255), INK, 8)
    a.text((634, 440), "JANITOR", font(19, display=True), INK, "mm")
    # tiny red 0xTREAM tab on the viewer-right shoulder
    a.rr((674, 400, 700, 432), 5, (196, 66, 54, 255), INK, 6)
    a.text((687, 415), "0x", font(13, display=True), WHITE, "mm")
    # small white shoulder code tab on viewer-left
    a.rr((402, 402, 428, 434), 5, (232, 230, 220, 255), INK, 6)
    a.line([(408, 412), (422, 412)], INK_SOFT, 3)
    a.line([(408, 420), (420, 420)], INK_SOFT, 3)

    # ID badge clipped to the right chest pocket
    a.rr((618, 468, 636, 498), 5, STEEL_DK, INK, 6)
    a.rr((621, 474, 633, 492), 3, STEEL_LT, None)
    a.rr((594, 500, 644, 558), 8, (246, 242, 232, 255), INK, 8)
    a.rr((600, 506, 638, 520), 4, (68, 92, 124, 255), None)
    a.text((619, 513), "STAFF", font(9, display=True), WHITE, "mm")
    a.rr((602, 526, 620, 548), 4, (146, 172, 190, 255), INK, 4)
    a.ell((607, 530, 615, 538), SKIN_LT, None)
    a.blob([(605, 548), (607, 541), (615, 541), (618, 548)], NAVY, None, 0, 5)
    a.line([(625, 530), (638, 530)], INK_SOFT, 3)
    a.line([(625, 538), (635, 538)], INK_SOFT, 3)
    a.line([(625, 546), (638, 546)], (190, 80, 66, 255), 3)
    # badge reflective clip glint
    a.ell((626, 476, 631, 482), WHITE, None)

    # ---- collar + undershirt ----------------------------------------------
    a.poly([(500, 372), (550, 456), (602, 372), (576, 352), (552, 368), (526, 352)], SHIRT, INK, 10)
    a.line([(524, 384), (550, 436)], (72, 78, 92, 255), 4)
    # collar flaps
    a.blob([(488, 350), (520, 352), (522, 394), (500, 436), (462, 418), (476, 380)], NAVY_LT, INK, 11, 6)
    a.blob([(616, 350), (584, 352), (582, 394), (604, 436), (642, 418), (628, 380)], NAVY, INK, 11, 6)
    a.line([(480, 388), (500, 418)], NAVY_DK, 4)
    a.line([(624, 388), (604, 418)], NAVY_DK, 4)

    # beige shoulder reinforcement pads on top of the torso
    a.blob([(398, 386), (428, 366), (468, 368), (458, 402), (420, 416), (394, 408)], (196, 186, 156, 255), INK, 11, 6)
    a.line([(414, 384), (446, 376)], (236, 226, 196, 255), 5)
    a.line([(410, 394), (440, 388)], (146, 136, 110, 255), 4)
    a.blob([(706, 386), (676, 366), (636, 368), (646, 402), (684, 416), (710, 408)], (178, 168, 140, 255), INK, 11, 6)
    a.line([(690, 384), (658, 376)], (224, 214, 186, 255), 5)
    a.line([(694, 394), (664, 388)], (130, 120, 96, 255), 4)

    # backpack straps over the shoulders, running down the chest
    a.blob([(436, 370), (472, 362), (486, 400), (470, 486), (444, 554), (418, 548), (430, 462), (434, 404)],
           BELT, INK, 10, 6)
    a.line([(454, 376), (464, 404), (446, 476), (426, 534)], BELT_LT, 6)
    a.line([(440, 396), (448, 398)], (60, 42, 28, 255), 4)
    a.rr((422, 500, 462, 526), 6, STEEL_DK, INK, 7)
    a.rr((430, 506, 454, 520), 4, STEEL_LT, None)
    a.blob([(668, 370), (632, 362), (618, 400), (634, 486), (660, 554), (686, 548), (674, 462), (670, 404)],
           BELT, INK, 10, 6)
    a.line([(650, 376), (640, 404), (658, 476), (678, 534)], BELT_LT, 6)
    a.rr((638, 500, 678, 526), 6, STEEL_DK, INK, 7)
    a.rr((646, 506, 670, 520), 4, STEEL_LT, None)
    # strap stitches
    for i in range(4):
        y = 420 + i * 22
        a.line([(445 - i * 3, y), (451 - i * 3, y + 5)], (60, 42, 28, 255), 3)
        a.line([(659 + i * 3, y), (653 + i * 3, y + 5)], (60, 42, 28, 255), 3)

    # subtle ink side seam at the waist
    a.line([(412, 690), (692, 690)], NAVY_DEEP, 6)


def draw_arms(a: Art):
    # ============ viewer-left arm (character's right) holding the mop ======
    upper = [(382, 396), (442, 398), (452, 450), (430, 528), (402, 586), (334, 592), (320, 560), (342, 484)]
    a.blob(upper, Y, INK, 13, 7)
    a.blob([(384, 412), (414, 404), (422, 456), (398, 532), (366, 560), (354, 540)], Y_LT, None, 0, 6)
    a.blob([(414, 510), (438, 470), (430, 530), (404, 580), (370, 584), (390, 548)], Y_DK, None, 0, 6)
    # hazard band around the upper sleeve
    hazard_band(a, 388, 528, 116, 34, tilt_deg=22, stripe=14, ow=8)
    # seam shadow
    a.line([(338, 558), (370, 574)], Y_DEEP, 5)
    a.line([(398, 456), (376, 506)], Y_DEEP, 4)

    # silver reflective band at the elbow
    a.poly([(326, 580), (424, 578), (418, 614), (322, 616)], (198, 204, 210, 255), INK, 10)
    a.line([(334, 590), (410, 588)], (242, 246, 250, 255), 6)
    a.line([(330, 604), (412, 602)], (138, 146, 156, 255), 4)

    # navy forearm sleeve, angled down to the mop grip
    fore = [(322, 610), (420, 608), (388, 698), (342, 776), (264, 780), (258, 744), (286, 656)]
    a.blob(fore, NAVY, INK, 13, 7)
    a.blob([(322, 622), (358, 620), (340, 690), (302, 752), (280, 748), (300, 668)], NAVY_LT, None, 0, 6)
    a.blob([(372, 624), (406, 614), (380, 694), (342, 760), (322, 760), (356, 686)], NAVY_DK, None, 0, 6)
    # fabric folds
    a.line([(300, 700), (356, 712)], NAVY_DEEP, 5)
    a.line([(282, 738), (338, 752)], NAVY_DEEP, 5)
    # grey cuff
    a.poly([(262, 752), (348, 754), (342, 794), (256, 790)], NAVY_DK, INK, 10)
    a.line([(268, 764), (338, 766)], NAVY_LT, 5)

    # ============ viewer-right arm (character's left) holding the bucket ===
    upper_r = [(668, 396), (718, 396), (760, 448), (786, 528), (774, 590), (708, 594), (690, 532), (662, 464)]
    a.blob(upper_r, Y, INK, 13, 7)
    a.blob([(676, 408), (704, 400), (726, 456), (744, 522), (724, 564), (700, 540)], Y_LT, None, 0, 6)
    a.blob([(742, 500), (772, 470), (778, 530), (762, 580), (716, 582), (742, 548)], Y_DK, None, 0, 6)
    hazard_band(a, 744, 526, 116, 34, tilt_deg=-22, stripe=14, ow=8)
    a.line([(712, 574), (752, 566)], Y_DEEP, 5)
    # silver reflective band
    a.poly([(698, 586), (790, 576), (798, 610), (706, 622)], (198, 204, 210, 255), INK, 10)
    a.line([(714, 596), (786, 586)], (242, 246, 250, 255), 6)
    a.line([(718, 610), (790, 600)], (138, 146, 156, 255), 4)

    # navy forearm sleeve
    fore_r = [(704, 614), (798, 604), (824, 692), (846, 768), (780, 786), (742, 704)]
    a.blob(fore_r, NAVY, INK, 13, 7)
    a.blob([(722, 628), (754, 624), (784, 692), (808, 758), (786, 764), (758, 704)], NAVY_LT, None, 0, 6)
    a.blob([(778, 622), (798, 616), (818, 690), (836, 752), (820, 756), (794, 690)], NAVY_DK, None, 0, 6)
    a.line([(748, 692), (804, 678)], NAVY_DEEP, 5)
    a.line([(768, 742), (824, 728)], NAVY_DEEP, 5)
    # grey cuff
    a.poly([(786, 760), (852, 750), (858, 790), (792, 800)], NAVY_DK, INK, 10)
    a.line([(796, 772), (850, 764)], NAVY_LT, 5)


def draw_gloves(a: Art):
    # ---- left glove gripping the mop shaft around (260,800) ---------------
    # palm + back of hand
    a.blob([(236, 774), (282, 760), (312, 792), (306, 842), (272, 862), (236, 844), (220, 812)], GLOVE, INK, 12, 7)
    a.blob([(244, 786), (278, 774), (294, 796), (282, 832), (252, 836), (234, 816)], GLOVE_LT, None, 0, 6)
    a.blob([(280, 824), (304, 816), (308, 840), (288, 854), (270, 848)], GLOVE_DK, None, 0, 6)
    # padded knuckle guard
    a.rr((244, 778, 290, 804), 11, (152, 114, 76, 255), INK, 8)
    a.line([(254, 790), (280, 788)], GLOVE_LT, 4)
    # fingers wrapping over the handle (mop shaft passes behind the palm)
    for i in range(4):
        fx = 232 + i * 15
        a.rr((fx, 812, fx + 17, 856 - i * 2), 9, GLOVE, INK, 8)
        a.line([(fx + 5, 824), (fx + 5, 842 - i)], GLOVE_DK, 3)
    # thumb across the front
    a.blob([(276, 792), (306, 800), (314, 824), (296, 838), (274, 822)], GLOVE, INK, 10, 6)
    a.line([(286, 806), (300, 814)], GLOVE_LT, 4)
    # glove cuff strap
    a.rr((232, 846, 282, 870), 8, LEATHER_DK, INK, 8)
    a.rr((248, 850, 266, 864), 4, STEEL, INK, 5)

    # ---- right glove gripping the bucket handle around (840,750) ----------
    a.blob([(804, 760), (838, 742), (874, 756), (888, 790), (872, 826), (832, 834), (802, 812)], GLOVE, INK, 12, 7)
    a.blob([(816, 768), (842, 754), (864, 768), (868, 798), (842, 812), (814, 800)], GLOVE_LT, None, 0, 6)
    # padded knuckle guard on top
    a.rr((812, 752, 872, 782), 12, (152, 114, 76, 255), INK, 8)
    a.line([(824, 766), (858, 764)], GLOVE_LT, 4)
    a.line([(826, 774), (854, 773)], GLOVE_DK, 3)
    # fingers curling around the handle
    for i in range(4):
        fx = 804 + i * 16
        a.rr((fx, 790, fx + 18, 834 - i * 2), 9, GLOVE, INK, 8)
        a.line([(fx + 6, 802), (fx + 6, 822 - i)], GLOVE_DK, 3)
    # thumb
    a.blob([(864, 776), (894, 786), (894, 812), (874, 822), (858, 802)], GLOVE, INK, 10, 6)
    a.line([(876, 792), (884, 802)], GLOVE_LT, 4)
    # cuff
    a.rr((800, 824, 858, 848), 8, LEATHER_DK, INK, 8)
    a.rr((820, 828, 840, 842), 4, STEEL, INK, 5)


def draw_belt(a: Art):
    # main webbing belt
    a.rr((396, 678, 708, 732), 15, BELT, INK, 13)
    a.rr((408, 688, 696, 702), 6, BELT_LT, None)
    a.rr((408, 710, 696, 722), 6, BELT_DK, None)
    # belt loops
    for lx in (432, 500, 602, 672):
        a.rr((lx, 674, lx + 16, 736), 5, (92, 70, 48, 255), INK, 8)
    # center buckle
    a.rr((522, 668, 582, 740), 13, STEEL, INK, 12)
    a.rr((532, 678, 572, 730), 8, STEEL_DK, INK, 7)
    a.rr((541, 691, 563, 717), 5, STEEL_LT, INK, 6)
    a.line([(546, 704), (558, 704)], STEEL_DEEP, 4)

    # ---- viewer-left hip: tool holster, wrench, screwdriver, hammer loop ----
    # holster pouch
    a.blob([(364, 720), (406, 712), (420, 788), (412, 842), (368, 842), (354, 780)], LEATHER, INK, 11, 6)
    a.line([(370, 736), (408, 730)], LEATHER_DK, 5)
    a.rr((382, 740, 396, 762), 4, LEATHER_LT, None)
    # wrench sticking up out of the holster
    a.oline([(372, 718), (356, 642)], STEEL_LT, w=14, ow=8)
    a.ell((332, 606, 380, 654), STEEL, INK, 10)
    a.poly([(346, 604), (358, 622), (372, 606), (364, 594), (356, 604), (350, 594)], (0, 0, 0, 0), INK, 9)
    a.line([(364, 650), (366, 704)], (238, 243, 248, 255), 4)
    # screwdriver / slim tool
    a.oline([(404, 706), (410, 650)], BELT_LT, w=12, ow=7)
    a.rr((400, 628, 420, 660), 7, (176, 64, 52, 255), INK, 7)
    a.line([(406, 636), (406, 650)], (232, 120, 100, 255), 4)
    # metal ring + hanging wrench
    a.ell((424, 690, 462, 728), None, STEEL, 8)
    a.ell((424, 690, 462, 728), None, INK, 3)
    a.oline([(442, 722), (446, 784)], STEEL_LT, w=12, ow=7)
    a.ell((430, 778, 464, 812), STEEL, INK, 9)
    a.ell((440, 788, 454, 802), (0, 0, 0, 0), None, 0)
    a.poly([(440, 780), (448, 788), (454, 780), (444, 774)], (0, 0, 0, 0), INK, 7)
    # hammer loop further in
    a.oline([(486, 724), (478, 800)], LEATHER_LT, w=13, ow=8)
    a.rr((462, 794, 502, 830), 9, STEEL, INK, 9)
    a.line([(470, 806), (490, 804)], STEEL_LT, 4)

    # ---- viewer-right hip: twin pouches, flashlight, tool scanner -----------
    a.rr((594, 712, 648, 772), 12, BELT, INK, 11)
    a.rr((598, 714, 644, 738), 9, BELT_LT, INK, 8)
    a.rr((614, 734, 628, 752), 4, BELT_DK, INK, 6)
    a.rr((644, 706, 706, 778), 13, BELT, INK, 11)
    a.rr((650, 710, 700, 738), 9, BELT_LT, INK, 8)
    a.rr((668, 734, 682, 754), 4, BELT_DK, INK, 6)
    a.line([(602, 748), (640, 748)], BELT_DK, 4)
    a.line([(652, 752), (698, 752)], BELT_DK, 4)

    # flashlight on a clip ring
    a.ell((498, 730, 532, 764), None, STEEL, 8)
    a.oline([(512, 760), (504, 824)], (70, 80, 92, 255), w=18, ow=8)
    a.rr((494, 796, 518, 806), 4, STEEL, None)
    a.rr((488, 820, 522, 858), 9, STEEL_LT, INK, 8)
    a.rr((494, 828, 516, 846), 5, (250, 232, 150, 255), None)

    # handheld scanner / radio on right hip with mint LCD
    a.ell((568, 732, 602, 766), None, STEEL, 8)
    a.blob([(590, 760), (636, 744), (654, 804), (642, 866), (584, 872), (568, 812)], STEEL_DK, INK, 11, 6)
    a.rr((592, 768, 634, 792), 7, (52, 62, 74, 255), INK, 7)
    a.rr((598, 772, 628, 788), 4, (126, 232, 178, 255), None)
    a.line([(604, 780), (614, 780)], (228, 255, 240, 255), 4)
    a.rr((596, 804, 632, 862), 9, (112, 124, 138, 255), INK, 8)
    a.rr((604, 812, 624, 830), 4, (76, 86, 98, 255), INK, 5)
    a.ell((610, 838, 620, 848), (230, 190, 70, 255), INK, 4)


def draw_head(a: Art, eyes: str = "open"):
    # `eyes="closed"` draws the blink frame (eyelids down); default "open" is the rest pose.
    # neck
    a.rr((516, 314, 588, 392), 27, SKIN_DK, INK, 12)
    a.rr((530, 322, 574, 386), 20, SKIN, None)
    # neck shadow under chin
    a.blob([(516, 322), (552, 340), (588, 322), (584, 350), (552, 362), (520, 350)], SKIN_DEEP, None, 0, 6)

    # ---- headset earcups sit BEHIND the face so they only frame the cheeks ----
    for x0, x1, mirror in ((446, 500, False), (604, 658, True)):
        # dark cushion + steel shell
        a.rr((x0, 238, x1, 322), 25, (48, 54, 64, 255), INK, 12)
        a.rr((x0 + 5, 246, x1 - 5, 314), 20, STEEL_DK, INK, 8)
        a.rr((x0 + 11, 254, x1 - 11, 304), 15, STEEL, None)
        # outer highlight strip + speaker disc
        hx = x1 - 30 if mirror else x0 + 11
        a.rr((hx, 256, hx + 10, 300), 5, STEEL_LT, None)
        dx = x0 + 18 if mirror else x1 - 38
        a.rr((dx, 266, dx + 20, 294), 8, (108, 120, 134, 255), INK, 5)
        a.line([(dx + 5, 275), (dx + 15, 275)], STEEL_LT, 3)
        a.line([(dx + 5, 282), (dx + 15, 282)], STEEL_DK, 3)

    # ---- face ---------------------------------------------------------------
    face = [(486, 206), (508, 182), (552, 174), (598, 182), (618, 206), (625, 256), (620, 300), (602, 338),
            (574, 360), (552, 364), (530, 360), (502, 338), (484, 300), (480, 256)]
    a.blob(face, SKIN, INK, 13, 10)
    # jaw / cheek shading
    a.blob([(492, 288), (510, 326), (546, 352), (552, 364), (526, 358), (502, 336), (488, 304)], SKIN_DK, None, 0, 8)
    a.blob([(616, 276), (620, 304), (604, 336), (586, 354), (604, 326), (610, 300)], SKIN_DK, None, 0, 7)
    # forehead + cheek highlights
    a.blob([(502, 214), (530, 202), (566, 206), (548, 224), (514, 230)], SKIN_LT, None, 0, 7)
    a.ell((492, 286, 514, 306), (242, 176, 142, 150), None)
    a.ell((598, 286, 616, 304), (228, 158, 126, 130), None)
    # chin dimple
    a.arc((538, 338, 568, 356), 20, 160, SKIN_DK, 5)
    # light stubble tint along the jaw
    a.line([(506, 326), (526, 346)], (196, 142, 120, 120), 7)
    a.line([(596, 326), (578, 346)], (196, 142, 120, 120), 7)

    # ---- eyes (warm brown, friendly) -----------------------------------------
    if eyes == "closed":
        # blink: skin patch over each eye socket, then relaxed lash curves
        for ex in (518, 586):
            a.blob([(ex - 23, 252), (ex - 12, 246), (ex + 12, 246), (ex + 23, 252),
                    (ex + 23, 280), (ex + 14, 288), (ex - 14, 288), (ex - 23, 280)], SKIN, None, 0, 6)
        for ex in (518, 586):
            a.line([(ex - 19, 261), (ex - 10, 269), (ex, 272), (ex + 10, 269), (ex + 19, 261)], INK, 7)
            a.line([(ex - 15, 258), (ex - 19, 253)], INK, 4)
            a.line([(ex + 15, 258), (ex + 19, 253)], INK, 4)
            a.arc((ex - 16, 274, ex + 16, 288), 25, 155, (190, 124, 96, 255), 4)
    else:
        for ex in (518, 586):
            a.ell((ex - 20, 249, ex + 20, 279), (252, 248, 240, 255), INK, 7)
            a.ell((ex - 11, 254, ex + 11, 277), (136, 92, 58, 255), INK, 5)
            a.ell((ex - 6, 259, ex + 6, 274), (34, 24, 30, 255), None)
            a.ell((ex - 9, 256, ex - 1, 265), WHITE, None)
            a.ell((ex + 2, 270, ex + 7, 275), (224, 186, 150, 190), None)
            # upper lid shadow + subtle lower lid
            a.arc((ex - 21, 247, ex + 21, 281), 200, 340, INK, 6)
            a.arc((ex - 15, 268, ex + 15, 286), 20, 160, (190, 124, 96, 255), 4)
    # eyebrows (thick, slightly raised at the inner ends)
    a.blob([(490, 236), (510, 226), (540, 230), (538, 243), (512, 238), (494, 247)], HAIR_DK, INK, 8, 6)
    a.blob([(614, 236), (594, 226), (564, 230), (566, 243), (592, 238), (610, 247)], HAIR_DK, INK, 8, 6)

    # ---- nose ---------------------------------------------------------------
    a.blob([(556, 264), (560, 288), (568, 298), (564, 310), (550, 314), (540, 306), (546, 294)], SKIN_DK, None, 0, 7)
    a.line([(552, 258), (544, 288), (540, 299), (548, 309), (560, 309), (566, 298)], INK, 6)
    a.ell((536, 298, 548, 313), SKIN, None)
    a.ell((559, 298, 569, 311), SKIN_LT, None)
    a.line([(545, 304), (551, 308)], SKIN_DEEP, 5)
    a.line([(561, 303), (556, 308)], SKIN_DEEP, 5)
    a.line([(547, 268), (549, 286)], SKIN_LT, 4)

    # ---- mouth: relaxed, friendly closed smile --------------------------------
    a.blob([(528, 328), (544, 334), (556, 335), (570, 333), (583, 325), (579, 337), (560, 345), (540, 342), (530, 335)],
           (150, 78, 70, 255), INK, 7, 7)
    a.line([(534, 332), (552, 338), (570, 335), (579, 330)], (244, 194, 164, 255), 4)
    a.line([(523, 320), (521, 329)], INK_SOFT, 4)
    a.line([(588, 317), (589, 326)], INK_SOFT, 4)
    a.blob([(542, 347), (560, 350), (576, 345), (562, 353), (546, 352)], SKIN_LT, None, 0, 6)

    # ---- hair peeking under the cap (small sideburns + fringe) ----------------
    a.blob([(480, 220), (494, 224), (500, 248), (495, 274), (484, 278), (476, 252), (472, 232)], HAIR, INK, 9, 6)
    a.blob([(624, 220), (610, 224), (604, 248), (609, 274), (620, 278), (628, 252), (632, 232)], HAIR, INK, 9, 6)
    a.blob([(490, 206), (520, 192), (552, 198), (584, 192), (614, 208), (598, 222), (552, 212), (506, 222)], HAIR, None, 0, 6)
    a.line([(504, 208), (526, 202)], HAIR_LT, 4)
    a.line([(578, 202), (604, 210)], HAIR_DK, 4)

    # ---- baseball cap --------------------------------------------------------
    crown = [(480, 208), (484, 168), (508, 138), (552, 122), (594, 128), (622, 152), (634, 188), (634, 214), (552, 204)]
    a.blob(crown, OLIVE, INK, 13, 8)
    a.blob([(492, 190), (502, 154), (530, 136), (548, 134), (522, 154), (506, 190)], OLIVE_LT, None, 0, 6)
    a.blob([(572, 134), (600, 138), (622, 164), (630, 200), (608, 200), (588, 166)], OLIVE_DK, None, 0, 6)
    a.line([(532, 132), (524, 200)], (66, 62, 44, 255), 5)
    a.line([(586, 132), (600, 202)], (66, 62, 44, 255), 5)
    a.line([(552, 124), (554, 198)], (68, 64, 46, 255), 4)
    a.ell((544, 114, 560, 130), OLIVE_LT, INK, 8)
    a.rr((520, 144, 574, 176), 8, (104, 100, 76, 255), INK, 7)
    a.line([(530, 156), (564, 152)], (148, 140, 108, 255), 4)
    # curved bill, projecting slightly to the viewer's left
    bill = [(462, 212), (478, 192), (528, 186), (584, 194), (628, 208), (636, 222), (598, 222), (552, 214), (506, 226), (472, 228)]
    a.blob(bill, (112, 106, 82, 255), INK, 12, 7)
    a.blob([(478, 210), (522, 196), (578, 200), (614, 214), (592, 214), (550, 206), (506, 216)], (142, 134, 102, 255), None, 0, 6)
    a.line([(486, 220), (548, 208), (616, 220)], (72, 68, 50, 255), 5)
    a.dashed([(500, 198), (560, 196), (616, 208)], (86, 82, 62, 255), 3, 9, 9)

    # ---- headset band + hinges (over the cap) --------------------------------
    band = [(466, 250), (462, 204), (476, 160), (508, 126), (552, 110), (596, 122), (630, 158), (644, 204), (642, 252)]
    a.line(band, INK, 34)
    a.line(band, STEEL, 18)
    a.line([(474, 196), (492, 150), (524, 124), (552, 116)], STEEL_LT, 6)
    a.line([(584, 122), (614, 152), (634, 194)], STEEL_DK, 5)
    a.rr((536, 104, 566, 124), 6, STEEL_DK, INK, 6)
    a.line([(544, 112), (558, 112)], STEEL_LT, 3)
    # earcup yokes (hinge blocks) connecting the band to the cups
    for x0, x1 in ((462, 494), (610, 642)):
        a.rr((x0, 226, x1, 250), 8, STEEL_DK, INK, 8)
        a.line([(x0 + 7, 234), (x1 - 7, 234)], STEEL_LT, 4)
    # tiny yaw stem + side detail on the outer cup faces
    a.line([(452, 270), (452, 300)], (88, 98, 112, 255), 5)
    a.line([(652, 270), (652, 300)], (88, 98, 112, 255), 5)
    a.ell((447, 280, 457, 290), STEEL_LT, INK, 4)
    a.ell((647, 280, 657, 290), STEEL_LT, INK, 4)

    # ---- boom mic: curves from the viewer-right earcup to the mouth corner ----
    boom = [(632, 320), (632, 338), (616, 348), (600, 344)]
    a.oline(boom, STEEL_DK, w=10, ow=7)
    a.line([(632, 326), (630, 336)], STEEL_LT, 3)
    a.rr((582, 335, 610, 353), 9, (52, 56, 64, 255), INK, 8)
    a.rr((588, 339, 604, 343), 2, STEEL, None)


def draw_finish(a: Art):
    # small fabric seams / scuffs over everything for a hand-inked feel
    # shoulder stitching
    a.dashed([(406, 392), (424, 374), (452, 368)], (104, 72, 24, 255), 3, 10, 8)
    a.dashed([(698, 392), (680, 374), (650, 368)], (104, 72, 24, 255), 3, 10, 8)
    # tiny dust specks and repair stitch on the yellow chest
    a.line([(628, 590), (644, 584)], (124, 86, 22, 255), 4)
    a.line([(630, 598), (642, 593)], (124, 86, 22, 255), 4)
    # belt side stitching
    a.dashed([(400, 720), (690, 720)], (62, 44, 30, 255), 3, 11, 9)


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------
def build_sprite() -> Image.Image:
    a = Art()
    draw_backpack(a)
    draw_mop(a)
    draw_bucket(a)
    draw_legs(a)
    draw_arms(a)          # sleeves go behind torso edge at the shoulder
    draw_torso(a)
    draw_gloves(a)        # gloves sit over the tool handles
    draw_belt(a)
    draw_head(a)
    draw_finish(a)

    # downscale 2x -> design resolution
    img = a.img.resize((W, H), Image.Resampling.LANCZOS)
    return img


def crop_and_fit(img: Image.Image, max_side: int = 640, pad: int = 18) -> Image.Image:
    bbox = img.getbbox()
    if not bbox:
        raise RuntimeError("empty sprite")
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(img.width, x1 + pad)
    y1 = min(img.height, y1 + pad)
    crop = img.crop((x0, y0, x1, y1))
    scale = min(max_side / crop.width, max_side / crop.height)
    nw, nh = max(1, round(crop.width * scale)), max(1, round(crop.height * scale))
    return crop.resize((nw, nh), Image.Resampling.LANCZOS)


def make_preview(sprite: Image.Image, out: Path, size=(900, 900)) -> None:
    """Dark-preview tile (not the game asset) for quick visual checks."""
    bg = Image.new("RGBA", size, (22, 17, 38, 255))
    d = ImageDraw.Draw(bg, "RGBA")
    for yy in range(0, size[1], 36):
        d.line([(0, yy), (size[0], yy)], fill=(255, 255, 255, 10), width=1)
    for xx in range(0, size[0], 36):
        d.line([(xx, 0), (xx, size[1])], fill=(255, 255, 255, 10), width=1)
    # soft spotlight
    spot = Image.new("RGBA", size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(spot, "RGBA")
    sd.ellipse((110, 90, 790, 770), fill=(139, 92, 246, 46))
    spot = spot.filter(ImageFilter.GaussianBlur(60))
    bg = Image.alpha_composite(bg, spot)
    fg = sprite.copy()
    fg.thumbnail((size[0] - 110, size[1] - 90), Image.Resampling.LANCZOS)
    bg.alpha_composite(fg, ((size[0] - fg.width) // 2, (size[1] - fg.height) // 2 + 8))
    bg.convert("RGB").save(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Generate the reworked janitor sprite")
    ap.add_argument("--out", default=str(ROOT / "art_src" / "work" / "janitor_rework" / "janitor.png"))
    ap.add_argument("--preview-dir", default=None, help="Optional folder for dark preview PNGs")
    ap.add_argument("--max-side", type=int, default=640)
    args = ap.parse_args(argv)

    raw = build_sprite()
    sprite = crop_and_fit(raw, args.max_side)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sprite.save(out)
    print(f"WROTE {out} {sprite.width}x{sprite.height} {sprite.mode}")
    if args.preview_dir:
        pd = Path(args.preview_dir)
        pd.mkdir(parents=True, exist_ok=True)
        make_preview(sprite, pd / "janitor_rework_preview.png")
        raw.save(pd / "janitor_rework_full_canvas.png")
        print(f"WROTE previews in {pd}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
