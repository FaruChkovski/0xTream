"""Generates 0xtream's placeholder-proof cartoon sprite art with PIL.

All character art is original procedural illustration.  The green-screen pipeline in
process_sprites.py can replace any asset later; keep the same filenames.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artlib import *  # noqa


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------

def finish(img, name, max_side=512, seed=1, grain=6):
    # Returns the uncropped canvas; build_all()/save_sprite crops and writes it.
    return add_grain(img, strength=grain, seed=seed)


def soft_glow(img, cx, cy, rx, ry, color, blur=40, alpha=170):
    layer = new(img.width, img.height)
    d = dctx(layer)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=rgba(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(img, layer)


def shine(d, cx, cy, r, color=WHITE, alpha=210):
    d.ellipse((cx - r, cy - r * 0.6, cx + r, cy + r * 0.6), fill=rgba(color, alpha))


def rotate_pts(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


# ----------------------------------------------------------------------------
# The Janitor (player)
# ----------------------------------------------------------------------------

def make_janitor():
    img = new()
    img = soft_glow(img, 850, 830, 190, 160, (139, 92, 246), blur=46, alpha=155)
    img = soft_glow(img, 520, 760, 230, 260, (91, 46, 168), blur=70, alpha=55)
    d = dctx(img)

    # legs + boots
    rr(d, (424, 742, 522, 916), 34, (74, 65, 112, 255))
    rr(d, (548, 742, 646, 916), 34, (84, 74, 126, 255))
    ln(d, [(472, 800), (472, 870)], (50, 42, 82, 255), 8)
    ln(d, [(596, 800), (596, 870)], (58, 49, 90, 255), 8)
    rr(d, (398, 872, 536, 954), 30, (112, 72, 46, 255))
    rr(d, (532, 872, 670, 954), 30, (128, 82, 52, 255))
    ln(d, [(414, 930), (520, 930)], (70, 42, 28, 255), 10)
    ln(d, [(548, 930), (654, 930)], (82, 50, 32, 255), 10)
    rr(d, (424, 884, 500, 902), 8, (176, 122, 74, 255), None)
    rr(d, (562, 884, 638, 902), 8, (188, 132, 82, 255), None)

    # torso: purple tunic
    torso = [(380, 590), (388, 530), (455, 488), (590, 486), (664, 524), (684, 620), (678, 770), (612, 814), (448, 812), (386, 770)]
    blob(d, torso, (124, 74, 214, 255), INK, 16)
    # tunic shading + highlight
    blob(d, [(586, 530), (652, 556), (666, 650), (640, 760), (604, 790), (620, 640)], (94, 50, 174, 150), None)
    blob(d, [(430, 540), (480, 514), (512, 540), (460, 580)], (160, 120, 246, 160), None)

    # leather apron
    apron = [(454, 598), (620, 598), (646, 748), (610, 816), (466, 816), (430, 748)]
    poly(d, apron, (150, 96, 58, 255), INK, 14)
    poly(d, [(474, 610), (600, 610), (618, 734), (592, 790), (486, 790), (458, 734)], (176, 116, 68, 255), None)
    # stitches
    for i in range(5):
        yy = 640 + i * 26
        ln(d, [(466, yy), (608, yy - 4)], (112, 68, 40, 180), 5)
    rr(d, (492, 682, 580, 748), 16, (116, 72, 44, 255), INK, 10)
    # tiny mop icon on pocket
    outlined_ln(d, [(516, 700), (548, 738)], GOLD_LIGHT, 8, INK, 6)
    ln(d, [(532, 740), (544, 744)], (196, 181, 253, 255), 8)
    # belt + buckle
    rr(d, (428, 708, 656, 742), 12, (84, 52, 34, 255), INK, 10)
    rr(d, (512, 700, 566, 750), 12, GOLD, INK, 10)
    ell(d, (528, 715, 550, 737), GOLD_LIGHT, None)
    # collar
    poly(d, [(456, 500), (510, 548), (540, 518), (570, 548), (622, 498), (590, 484), (456, 484)], (200, 184, 160, 255), INK, 12)

    # left arm holding bucket shield
    sleeve = [(408, 540), (340, 566), (296, 650), (350, 688), (408, 620)]
    blob(d, sleeve, (112, 64, 196, 255), INK, 14)
    blob(d, [(384, 556), (348, 582), (322, 632), (350, 654), (384, 600)], (160, 120, 246, 140), None)

    # bucket shield
    # handle arc behind rim
    ln(d, [(292, 658), (286, 590), (330, 552), (382, 560), (410, 604), (404, 650)], INK, 26)
    ln(d, [(292, 658), (286, 590), (330, 552), (382, 560), (410, 604), (404, 650)], (176, 188, 208, 255), 12)
    bucket = [(250, 650), (414, 630), (392, 838), (286, 860)]
    poly(d, bucket, (142, 156, 182, 255), INK, 16)
    poly(d, [(272, 668), (316, 662), (316, 832), (296, 840)], (206, 218, 236, 255), None)
    poly(d, [(352, 656), (396, 648), (378, 836), (350, 842)], (104, 116, 144, 255), None)
    rr(d, (232, 620, 430, 676), 22, (188, 202, 224, 255), INK, 16)
    ell(d, (262, 634, 282, 654), (92, 104, 132, 255), INK, 6)
    ell(d, (380, 628, 400, 648), (92, 104, 132, 255), INK, 6)
    # painted purple swirl emblem
    arc(d, (292, 690, 384, 790), 20, 310, INK, 26)
    arc(d, (292, 690, 384, 790), 20, 310, (167, 139, 250, 255), 14)
    ell(d, (320, 724, 352, 756), PURPLE_LIGHT, INK, 8)
    # little shine
    ln(d, [(276, 700), (286, 710)], WHITE, 8)

    # head
    ell(d, (426, 248, 662, 514), SKIN, INK, 16)
    # ear
    ell(d, (628, 366, 674, 430), SKIN_DARK, INK, 12)
    # jaw stubble
    blob(d, [(446, 420), (508, 480), (580, 484), (634, 432), (618, 492), (560, 522), (486, 514)], (94, 70, 86, 105), None)
    # nose
    ell(d, (526, 374, 590, 448), (224, 148, 116, 255), INK, 12)
    shine(d, 548, 394, 12)
    # band-aid
    poly(d, rotate_pts([(448, 440), (492, 432), (494, 456), (450, 464)], 470, 448, 12), (252, 205, 152, 255), INK, 8)
    rr(d, (464, 438, 478, 456), 4, (238, 180, 120, 255), None)
    # eyes (tired)
    eyes(d, 500, 596, 382, 28, 27, pupil=(52, 35, 66, 255), mood="tired", look=(0.2, 0.15), lid=(210, 142, 106, 255))
    # bags under eyes
    arc(d, (474, 402, 524, 428), 20, 160, (170, 106, 92, 200), 5)
    arc(d, (572, 402, 622, 428), 20, 160, (170, 106, 92, 200), 5)
    # mouth: tired frown
    mouth(d, 560, 462, 48, "frown", fill=(96, 42, 46, 255), outline=(68, 28, 36, 255), lw=9)
    ln(d, [(574, 472), (592, 486)], (180, 80, 80, 180), 6)

    # messy brown hair tufts
    for pts in ([(404, 320), (372, 356), (354, 398), (396, 382), (420, 350)], [(668, 320), (696, 350), (708, 398), (676, 392), (652, 350)]):
        blob(d, pts, (86, 54, 40, 255), INK, 12, 8)

    # pot helmet
    dome = [(402, 356), (408, 288), (448, 232), (520, 204), (596, 222), (648, 268), (674, 342), (672, 364)]
    blob(d, dome, (172, 186, 210, 255), INK, 16, 8)
    # helmet shading & highlights
    blob(d, [(576, 226), (642, 272), (664, 338), (628, 334), (602, 276)], (112, 126, 154, 190), None)
    blob(d, [(432, 298), (456, 248), (506, 222), (486, 254), (454, 304)], (226, 236, 250, 230), None)
    rr(d, (386, 336, 686, 402), 26, (200, 214, 236, 255), INK, 16)
    rr(d, (404, 350, 668, 368), 9, (236, 243, 252, 170), None)
    # rivets
    for rx in (420, 536, 652):
        ell(d, (rx - 11, 365, rx + 11, 387), (110, 124, 152, 255), INK, 6)
    # dent + gold badge
    arc(d, (466, 250, 512, 300), 150, 260, (106, 118, 144, 255), 8)
    ell(d, (520, 280, 566, 326), GOLD, INK, 8)
    sparkle(d, 543, 303, 16, GOLD_LIGHT, None)

    # mop handle behind right arm
    outlined_ln(d, [(760, 448), (804, 600), (874, 792)], (150, 96, 58, 255), 24, INK, 12)
    ln(d, [(760, 448), (804, 600), (874, 792)], (198, 138, 86, 255), 7)
    rr(d, (738, 418, 780, 470), 16, (108, 66, 42, 255), INK, 12)
    # right sleeve + arm
    arm = [(638, 534), (706, 548), (772, 590), (792, 648), (740, 674), (688, 628), (630, 606)]
    blob(d, arm, (124, 74, 214, 255), INK, 14)
    blob(d, [(654, 550), (704, 564), (748, 600), (742, 620), (690, 598)], (166, 128, 248, 140), None)
    rr(d, (736, 630, 796, 684), 20, (124, 80, 52, 255), INK, 12)
    ell(d, (744, 600, 812, 672), SKIN, INK, 13)
    # fingers
    for i in range(3):
        arc(d, (762 + i * 10, 610, 812 + i * 8, 660), 270, 90, INK, 8)

    # mop ferrule + head
    poly(d, [(848, 770), (894, 760), (926, 862), (880, 884)], (170, 184, 206, 255), INK, 14)
    rr(d, (842, 756, 902, 800), 16, (212, 224, 240, 255), INK, 12)
    # strands (three layered strands)
    strands = [
        [(884, 860), (826, 900), (776, 922), (824, 932), (884, 910), (928, 922), (952, 900), (916, 860)],
        [(876, 842), (812, 866), (760, 892), (810, 884), (872, 878)],
        [(896, 850), (942, 874), (972, 898), (938, 898), (890, 882)],
        [(880, 880), (850, 920), (840, 940), (880, 928), (906, 908), (914, 932), (938, 922), (922, 882)],
    ]
    cols = [(139, 92, 246, 255), (196, 181, 253, 255), (167, 139, 250, 255), (221, 214, 254, 255)]
    for i, pts in enumerate(strands):
        blob(d, pts, cols[i], INK, 12, 8)
    for sx, sy in ((808, 908), (850, 926), (918, 924), (952, 902)):
        ell(d, (sx - 8, sy - 8, sx + 8, sy + 8), (245, 243, 255, 235), None)

    # sparkles around mop
    for sx, sy, sr, col in ((762, 800, 20, PURPLE_LIGHT), (928, 760, 16, GOLD_LIGHT), (948, 836, 12, PURPLE_LIGHT), (790, 944, 11, GOLD_LIGHT), (942, 704, 10, WHITE)):
        sparkle(d, sx, sy, sr, col, INK_SOFT if sr > 14 else None)

    img = soft_glow(img, 864, 876, 110, 80, (167, 139, 250), blur=32, alpha=70)
    return finish(img, "janitor", 512, seed=11)


# ----------------------------------------------------------------------------
# Slimes, mudling, rat, food scrap
# ----------------------------------------------------------------------------

def make_slime(name, main, light, dark, accessory=None, eyes_style="normal", eye_color=WHITE, pupil=(38, 24, 58, 255), smile="grin", seed=2, bubbles=3, sparkles=False):
    img = new()
    d = dctx(img)
    body = [(268, 900), (246, 824), (278, 742), (360, 670), (494, 642), (628, 664), (716, 730), (764, 818), (744, 900), (664, 936), (530, 924), (388, 940), (306, 936)]
    if sparkles:
        img = soft_glow(img, 512, 820, 300, 200, main, blur=55, alpha=120)
        d = dctx(img)
    blob(d, body, main, INK, 16)
    # dark underside
    blob(d, [(304, 878), (366, 838), (512, 824), (654, 838), (718, 882), (666, 920), (522, 908), (384, 924)], dark, None)
    # highlight top-left
    blob(d, [(318, 774), (354, 716), (424, 678), (470, 682), (408, 722), (356, 790), (336, 838)], light, None)
    shine(d, 372, 744, 26)
    shine(d, 418, 704, 12)
    # small bubble highlights
    for bx, by, br in ((648, 780, 22), (690, 834, 13), (606, 842, 10)):
        ell(d, (bx - br, by - br, bx + br, by + br), light, INK, 8)
        arc(d, (bx - br * 0.6, by - br * 0.6, bx + br * 0.6, by + br * 0.6), 190, 280, WHITE, 5)
    # eyes
    ec = eye_color
    eyes(d, 444, 588, 782, 42, 46, pupil=pupil, mood="angry" if eyes_style == "angry" else "none", look=(0.1, 0.15), white=ec, w=12)
    if eyes_style == "sleepy":
        for ex in (444, 588):
            d.chord((ex - 42, 736, ex + 42, 830), 180, 360, fill=rgba(main), outline=rgba(INK), width=12)
            ln(d, [(ex - 42, 782), (ex + 42, 782)], INK, 12)
    if eyes_style == "glow":
        for ex in (444, 588):
            d.ellipse((ex - 44, 734, ex + 44, 832), fill=rgba((28, 18, 42, 255)), outline=rgba(INK), width=12)
            ell(d, (ex - 20, 762, ex + 20, 812), eye_color, None)
            shine(d, ex - 6, 778, 8, WHITE, 230)
    mouth(d, 512, 842, 74, smile, fill=(66, 26, 48, 255), teeth=True)

    if accessory == "leaf":
        outlined_ln(d, [(510, 654), (506, 572), (530, 520)], (74, 138, 70, 255), 16, INK, 10)
        leaf1 = [(520, 588), (560, 510), (632, 490), (616, 552), (560, 598)]
        leaf2 = [(498, 592), (448, 536), (382, 538), (416, 594), (476, 620)]
        blob(d, leaf1, (110, 208, 112, 255), INK, 12, 8)
        blob(d, leaf2, (92, 184, 96, 255), INK, 12, 8)
        ln(d, [(540, 580), (610, 514)], (58, 122, 64, 255), 7)
        ln(d, [(476, 604), (406, 552)], (58, 122, 64, 255), 7)
    elif accessory == "bubbles":
        for bx, by, br in ((660, 600, 36), (742, 684, 22), (592, 540, 20)):
            ell(d, (bx - br, by - br, bx + br, by + br), light, INK, 11)
            shine(d, bx - br * 0.3, by - br * 0.3, br * 0.3)
    elif accessory == "crown":
        crown = [(416, 620), (446, 532), (484, 586), (520, 512), (560, 590), (602, 536), (624, 626)]
        poly(d, crown, GOLD, INK, 14)
        for gx, gy in ((450, 566), (520, 548), (594, 566)):
            ell(d, (gx - 13, gy - 13, gx + 13, gy + 13), (239, 68, 68, 255), INK, 7)
        shine(d, 500, 590, 12, GOLD_LIGHT, 220)
    elif accessory == "coins":
        for cx, cy, r in ((312, 702, 42), (718, 744, 34), (384, 644, 24)):
            ell(d, (cx - r, cy - r, cx + r, cy + r), GOLD, INK, 12)
            ell(d, (cx - r * 0.58, cy - r * 0.58, cx + r * 0.58, cy + r * 0.58), GOLD_LIGHT, INK, 6)
            star = star5(cx, cy, r * 0.4, r * 0.18)
            poly(d, star, GOLD_DARK, None, 0)
    if bubbles > 0 and accessory not in ("bubbles",):
        for bx, by, br in ((316, 640, 16), (722, 656, 12), (742, 700, 8))[:bubbles]:
            ell(d, (bx - br, by - br, bx + br, by + br), light, INK, 7)
    if sparkles:
        for sx, sy, sr, col in ((286, 666, 20, GOLD_LIGHT), (752, 780, 16, GOLD_LIGHT), (384, 932, 12, WHITE), (704, 602, 11, GOLD_LIGHT)):
            sparkle(d, sx, sy, sr, col, INK_SOFT if sr > 14 else None)
    return finish(img, name, 512, seed=seed)


def make_mudling():
    img = new()
    d = dctx(img)
    # muddy arms
    blob(d, [(316, 742), (232, 718), (186, 756), (206, 806), (276, 804), (338, 802)], (120, 82, 52, 255), INK, 16, 8)
    blob(d, [(708, 742), (792, 704), (846, 736), (840, 794), (774, 806), (692, 800)], (120, 82, 52, 255), INK, 16, 8)
    body = [(286, 902), (262, 822), (310, 742), (402, 680), (512, 654), (624, 682), (714, 742), (762, 824), (738, 900), (652, 940), (512, 920), (372, 940), (312, 932)]
    blob(d, body, (140, 96, 62, 255), INK, 16)
    blob(d, [(322, 870), (392, 826), (512, 814), (636, 828), (700, 874), (646, 916), (512, 900), (390, 920)], (100, 66, 46, 255), None)
    blob(d, [(330, 766), (374, 712), (442, 680), (464, 700), (398, 742), (356, 800)], (182, 132, 88, 255), None)
    # mud drips
    for x, y in ((290, 804), (736, 808), (404, 918), (636, 924), (512, 902)):
        ell(d, (x - 18, y - 14, x + 18, y + 26), (128, 88, 58, 255), INK, 10)
        shine(d, x - 5, y - 2, 5, (206, 162, 116, 255), 220)
    # rocks / moss
    blob(d, [(372, 702), (406, 676), (438, 688), (448, 722), (400, 732)], (92, 104, 96, 255), INK, 12, 8)
    blob(d, [(604, 690), (642, 676), (676, 704), (666, 730), (620, 726)], (96, 112, 92, 255), INK, 12, 8)
    # eyes + brows
    eyes(d, 440, 588, 782, 42, 46, pupil=(255, 214, 92, 255), mood="angry", look=(0.15, 0.2), w=12)
    mouth(d, 514, 846, 84, "fang", fill=(58, 28, 40, 255), outline=INK, lw=12)
    # grass tuft
    for pts in ([(500, 662), (486, 604), (520, 636), (532, 586), (548, 638), (580, 610), (560, 664)],):
        blob(d, pts, (74, 160, 96, 255), INK, 11, 6)
    for sx, sy, sr in ((246, 664, 14), (778, 650, 12), (700, 918, 10)):
        sparkle(d, sx, sy, sr, (240, 202, 120, 255), None)
    return finish(img, "mudling", 512, seed=21)


def make_rat():
    img = new()
    d = dctx(img)
    fur = (132, 122, 144, 255)
    fur_d = (88, 80, 104, 255)
    fur_l = (176, 168, 190, 255)
    pink = (236, 150, 160, 255)
    # tail curling behind
    tail = [(360, 830), (260, 860), (176, 820), (150, 738), (196, 690), (238, 714)]
    ln(d, tail, INK, 42)
    ln(d, tail, pink, 20)
    ln(d, [(206, 704), (224, 714)], INK, 8)
    # back feet
    ell(d, (332, 862, 456, 924), fur_d, INK, 14)
    ell(d, (560, 866, 686, 928), fur_d, INK, 14)
    # body
    ell(d, (292, 620, 692, 910), fur, INK, 16)
    ell(d, (384, 760, 670, 904), fur_l, None)
    blob(d, [(340, 700), (392, 664), (452, 682), (410, 742), (352, 760)], fur_l, None)
    # front paw
    ell(d, (560, 764, 664, 842), fur_d, INK, 14)
    for px in (590, 612, 636):
        ln(d, [(px, 814), (px - 4, 840)], INK, 8)
    # head
    head = [(560, 636), (640, 582), (742, 584), (826, 640), (888, 708), (858, 782), (756, 806), (646, 786), (578, 736)]
    blob(d, head, fur, INK, 16, 10)
    # snout lighter
    blob(d, [(766, 670), (840, 680), (882, 722), (848, 772), (764, 762), (732, 722)], fur_l, None)
    ell(d, (852, 704, 900, 752), pink, INK, 12)
    ell(d, (872, 712, 886, 726), (120, 52, 66, 255), None)
    # ears
    ell(d, (610, 502, 722, 624), fur, INK, 16)
    ell(d, (646, 538, 694, 592), pink, INK, 8)
    ell(d, (736, 486, 846, 606), fur, INK, 16)
    ell(d, (770, 522, 816, 574), pink, INK, 8)
    # eyes (angry, red)
    eyes(d, 716, 800, 674, 26, 28, pupil=(228, 66, 66, 255), mood="angry", look=(0.45, 0.2), w=10)
    # whiskers
    for wy in (716, 736, 754):
        ln(d, [(812, wy), (936, wy - 20 + (wy - 716))], INK, 7)
    # teeth
    rr(d, (826, 754, 852, 794), 7, WHITE, INK, 8)
    rr(d, (850, 752, 876, 790), 7, WHITE, INK, 8)
    ln(d, [(850, 758), (850, 786)], INK, 5)
    # scratch mark on ear
    ln(d, [(764, 504), (790, 540)], (228, 92, 92, 220), 8)
    return finish(img, "rat", 512, seed=31)


def make_food_scrap():
    img = new()
    img = soft_glow(img, 520, 660, 260, 220, (245, 158, 11), blur=55, alpha=70)
    d = dctx(img)
    # wings
    wing_l = [(360, 680), (250, 590), (150, 568), (196, 636), (144, 672), (254, 706), (350, 734)]
    wing_r = [(680, 662), (790, 570), (892, 556), (846, 622), (902, 652), (790, 696), (690, 724)]
    blob(d, wing_l, (246, 242, 232, 255), INK, 15, 8)
    blob(d, wing_r, (246, 242, 232, 255), INK, 15, 8)
    for pts in ([(314, 654), (216, 604), (180, 600)], [(300, 686), (196, 656), (168, 668)], [(704, 646), (808, 594), (860, 588)], [(716, 678), (820, 652), (858, 664)]):
        ln(d, pts, (186, 178, 170, 255), 7)
    # bone
    outlined_ln(d, [(690, 760), (806, 852)], (242, 232, 212, 255), 42, INK, 14)
    ell(d, (784, 806, 852, 874), (242, 232, 212, 255), INK, 14)
    ell(d, (818, 838, 882, 900), (242, 232, 212, 255), INK, 14)
    ell(d, (794, 836, 846, 884), (205, 192, 172, 255), None)
    # meat
    meat = [(284, 724), (266, 632), (328, 548), (436, 506), (546, 520), (634, 570), (720, 600), (762, 676), (736, 762), (656, 820), (548, 848), (430, 836), (342, 798)]
    blob(d, meat, (196, 114, 54, 255), INK, 16)
    # darker underside + glazed highlight
    blob(d, [(334, 760), (426, 800), (548, 812), (660, 786), (716, 730), (628, 788), (520, 798), (414, 772)], (144, 78, 40, 255), None)
    blob(d, [(328, 586), (400, 544), (486, 540), (514, 566), (430, 584), (376, 630), (338, 686)], (236, 152, 72, 255), None)
    blob(d, [(410, 580), (466, 558), (506, 570), (470, 594)], (255, 206, 128, 200), None)
    shine(d, 370, 610, 18)
    # crispy spots
    for cx, cy, cr in ((586, 566, 15), (668, 646, 12), (412, 754, 13), (622, 768, 10)):
        ell(d, (cx - cr, cy - cr, cx + cr, cy + cr), (150, 78, 42, 255), None)
    # face
    eyes(d, 444, 566, 668, 34, 38, pupil=(48, 28, 34, 255), mood="angry", look=(0.15, 0.15), w=11)
    mouth(d, 512, 744, 66, "fang", fill=(72, 26, 36, 255), outline=INK, lw=12)
    # steam / angel halo? little sparkles
    for sx, sy, sr, col in ((276, 484, 16, GOLD_LIGHT), (736, 500, 13, GOLD_LIGHT), (798, 720, 11, WHITE), (230, 760, 10, GOLD_LIGHT)):
        sparkle(d, sx, sy, sr, col, INK_SOFT if sr > 14 else None)
    return finish(img, "food_scrap", 512, seed=41)


# ----------------------------------------------------------------------------
# Skeletons
# ----------------------------------------------------------------------------

def draw_skull(d, cx, cy, s=1.0, eye_glow=(255, 160, 72, 255), jaw=True, dark_eyes=True):
    """Skull centered around (cx, cy), base radius ~100*s."""
    # cranium
    ell(d, (cx - 108 * s, cy - 114 * s, cx + 108 * s, cy + 68 * s), BONE, INK, int(15 * s + 4))
    # cheek/jaw
    rr(d, (cx - 76 * s, cy + 24 * s, cx + 76 * s, cy + 112 * s), int(34 * s), BONE, INK, int(14 * s + 4))
    # highlight
    blob(d, [(cx - 76 * s, cy - 76 * s), (cx - 30 * s, cy - 98 * s), (cx - 10 * s, cy - 70 * s), (cx - 54 * s, cy - 38 * s), (cx - 86 * s, cy - 20 * s)], lighten(BONE, 0.45), None)
    # eye sockets
    for sign in (-1, 1):
        ex = cx + sign * 43 * s
        ell(d, (ex - 34 * s, cy - 30 * s, ex + 34 * s, cy + 28 * s), (42, 28, 56, 255), INK, int(8 * s + 2))
        # pupil glow
        ell(d, (ex - 13 * s, cy - 6 * s, ex + 13 * s, cy + 20 * s), eye_glow, None)
        ell(d, (ex - 5 * s, cy + 2 * s, ex + 5 * s, cy + 12 * s), lighten(eye_glow, 0.6), None)
    # nose
    poly(d, [(cx, cy + 6 * s), (cx - 16 * s, cy + 42 * s), (cx + 16 * s, cy + 42 * s)], (42, 28, 56, 255), INK, int(7 * s + 2))
    # teeth
    if jaw:
        ln(d, [(cx - 56 * s, cy + 64 * s), (cx + 56 * s, cy + 64 * s)], INK, int(12 * s + 2))
        for i in range(-3, 4):
            tx = cx + i * 15 * s
            ln(d, [(tx, cy + 40 * s), (tx, cy + 92 * s)], INK, int(5 * s + 1))
    # crack
    ln(d, [(cx + 48 * s, cy - 104 * s), (cx + 34 * s, cy - 76 * s), (cx + 52 * s, cy - 58 * s)], INK, int(6 * s + 1))


def make_skeleton(name="skeleton", seed=51, eye_glow=(255, 150, 70, 255), sword=True, ragged=True, scale=1.0):
    img = new()
    d = dctx(img)

    def X(x):
        return 512 + (x - 512) * scale

    def Y(y):
        return 940 + (y - 940) * scale

    def P(pts):
        return [(X(x), Y(y)) for x, y in pts]

    w = scale
    # back arm + sword
    if sword:
        # blade behind right arm
        blade = [(770, 430), (822, 372), (912, 270), (912, 340), (838, 454), (790, 482)]
        poly(d, P(blade), (196, 208, 230, 255), INK, int(13 * w))
        ln(d, P([(808, 392), (884, 304)]), (238, 244, 252, 255), int(7 * w))
        ln(d, P([(750, 474), (830, 520)]), (176, 118, 62, 255), int(20 * w))
        ln(d, P([(750, 474), (830, 520)]), INK, int(34 * w))
        ln(d, P([(750, 474), (830, 520)]), (176, 118, 62, 255), int(18 * w))
        ell(d, P([(826, 506), (854, 534)])[0] + P([(826, 506), (854, 534)])[1], (212, 164, 84, 255), INK, int(10 * w))
    # legs
    for hip, foot in (((466, 760), (420, 902)), ((558, 760), (604, 902))):
        outlined_ln(d, P([hip, ((hip[0] + foot[0]) / 2 - 10, 840), foot]), BONE, int(30 * w), INK, int(13 * w))
        ell(d, P([(foot[0] - 52, foot[1] - 42), (foot[0] + 46, foot[1] + 18)])[0] + P([(foot[0] - 52, foot[1] - 42), (foot[0] + 46, foot[1] + 18)])[1], BONE, INK, int(13 * w))
        ell(d, P([(hip[0] - 30, hip[1] - 28), (hip[0] + 34, hip[1] + 30)])[0] + P([(hip[0] - 30, hip[1] - 28), (hip[0] + 34, hip[1] + 30)])[1], BONE, INK, int(12 * w))
    # pelvis
    blob(d, P([(416, 716), (470, 692), (512, 716), (554, 692), (610, 718), (590, 780), (512, 796), (434, 780)]), BONE, INK, int(14 * w), 8)
    # ragged shorts
    if ragged:
        poly(d, P([(420, 726), (604, 726), (624, 806), (576, 772), (550, 824), (512, 780), (476, 824), (448, 772), (400, 806)]), (90, 70, 134, 255), INK, int(12 * w))
    # spine
    outlined_ln(d, P([(512, 566), (512, 730)]), BONE, int(20 * w), INK, int(12 * w))
    # ribs
    for i, yy in enumerate((590, 630, 672)):
        rw = 128 - i * 8
        arc(d, P([(512 - rw, yy - 50), (512 + rw, yy + 90)])[0] + P([(512 - rw, yy - 50), (512 + rw, yy + 90)])[1], 20, 160, INK, int(32 * w))
        arc(d, P([(512 - rw, yy - 50), (512 + rw, yy + 90)])[0] + P([(512 - rw, yy - 50), (512 + rw, yy + 90)])[1], 20, 160, BONE, int(17 * w))
    # left arm (viewer left) waving fist
    outlined_ln(d, P([(424, 570), (338, 642), (318, 520)]), BONE, int(28 * w), INK, int(13 * w))
    ell(d, P([(286, 470), (362, 552)])[0] + P([(286, 470), (362, 552)])[1], BONE, INK, int(13 * w))
    # right arm to sword grip
    outlined_ln(d, P([(600, 574), (692, 610), (780, 490)]), BONE, int(28 * w), INK, int(13 * w))
    ell(d, P([(756, 458), (820, 522)])[0] + P([(756, 458), (820, 522)])[1], BONE, INK, int(13 * w))
    # skull
    # neck
    rr(d, P([(482, 512), (542, 560)])[0] + P([(482, 512), (542, 560)])[1], int(14 * w), BONE, INK, int(11 * w))
    cx, cy = X(512), Y(418)
    draw_skull(d, cx, cy, 1.02 * w, eye_glow=eye_glow)
    # cracked little helmet? leave bare for common skeleton
    return finish(img, name, 512, seed=seed)


def make_bone_brute():
    img = new()
    d = dctx(img)
    eye_glow = (255, 86, 70, 255)
    # giant bone club behind, right side
    outlined_ln(d, [(800, 590), (884, 420), (906, 310)], BONE, 46, INK, 16)
    blob(d, [(806, 296), (870, 196), (964, 190), (994, 266), (932, 356), (840, 360)], BONE, INK, 16, 10)
    for bx, by in ((876, 260), (930, 240), (942, 308)):
        ell(d, (bx - 16, by - 16, bx + 16, by + 16), BONE_DARK, INK, 8)
    # legs
    for hip, foot in (((420, 790), (360, 920)), ((580, 790), (650, 922))):
        outlined_ln(d, [hip, ((hip[0] + foot[0]) / 2 - 18, 862), foot], BONE, 58, INK, 18)
        ell(d, (foot[0] - 88, foot[1] - 62, foot[0] + 78, foot[1] + 20), BONE, INK, 18)
        ell(d, (hip[0] - 46, hip[1] - 46, hip[0] + 52, hip[1] + 48), BONE, INK, 16)
    # pelvis
    blob(d, [(334, 744), (440, 706), (512, 742), (586, 706), (692, 746), (662, 834), (512, 856), (364, 832)], BONE, INK, 18, 8)
    # tattered belt
    rr(d, (344, 760, 686, 810), 18, (86, 52, 40, 255), INK, 14)
    rr(d, (472, 746, 560, 824), 16, GOLD_DARK, INK, 14)
    ell(d, (494, 764, 538, 808), GOLD, None)
    # spine
    outlined_ln(d, [(512, 538), (512, 748)], BONE, 42, INK, 18)
    # ribcage (big)
    for i, yy in enumerate((566, 624, 684)):
        rw = 206 - i * 14
        arc(d, (512 - rw, yy - 50, 512 + rw, yy + 120), 18, 162, INK, 52)
        arc(d, (512 - rw, yy - 50, 512 + rw, yy + 120), 18, 162, BONE, 30)
        ln(d, [(524, yy + 38), (524, yy + 62)], INK, 10)
    # cracked sternum plate
    blob(d, [(478, 552), (548, 552), (556, 650), (512, 676), (470, 650)], BONE, INK, 14, 6)
    # pauldrons: rusty iron shoulder plates
    for cx, sign in ((298, -1), (724, 1)):
        blob(d, [(cx - 92, 604), (cx - 66, 540), (cx + 4, 516), (cx + 74, 546), (cx + 94, 610), (cx + 48, 654), (cx - 50, 652)], (126, 108, 130, 255), INK, 16, 8)
        blob(d, [(cx - 42, 558), (cx + 2, 540), (cx + 34, 558)], (190, 172, 196, 200), None)
        for sx, sy in ((cx - 40, 600), (cx + 36, 592)):
            ell(d, (sx - 12, sy - 12, sx + 12, sy + 12), GOLD, INK, 7)
        # rust drips
        blob(d, [(cx + 20, 642), (cx + 40, 636), (cx + 46, 690), (cx + 30, 704), (cx + 18, 674)], (160, 92, 52, 255), None)
    # arms
    outlined_ln(d, [(312, 618), (232, 736), (288, 824)], BONE, 48, INK, 17)
    ell(d, (234, 790, 340, 884), BONE, INK, 16)
    outlined_ln(d, [(716, 620), (810, 588), (806, 600)], BONE, 48, INK, 17)
    ell(d, (748, 550, 856, 652), BONE, INK, 16)
    # skull (bigger, lower brow)
    rr(d, (464, 476, 560, 546), 20, BONE, INK, 16)
    draw_skull(d, 512, 356, 1.42, eye_glow=eye_glow)
    # extra angry brow shadow
    ln(d, [(406, 316), (476, 342)], INK, 20)
    ln(d, [(618, 316), (548, 342)], INK, 20)
    # war paint
    ln(d, [(430, 408), (450, 438)], (200, 62, 54, 220), 10)
    ln(d, [(594, 408), (574, 438)], (200, 62, 54, 220), 10)
    # small bone necklace
    arc(d, (412, 498, 612, 592), 20, 160, INK, 12)
    for i in range(5):
        tx = 444 + i * 34
        ty = 558 + math.sin(i / 4 * math.pi) * 20
        ell(d, (tx - 8, ty - 16, tx + 8, ty + 16), BONE, INK, 6)
    return finish(img, "bone_brute", 512, seed=61)


# ----------------------------------------------------------------------------
# Big knights, armors, goblins, imps
# ----------------------------------------------------------------------------

def make_feast_guard():
    img = new()
    d = dctx(img)
    # legs
    for x0, x1 in ((398, 504), (536, 642)):
        rr(d, (x0, 792, x1, 924), 30, (104, 116, 140, 255))
        rr(d, (x0 - 16, 868, x1 + 18, 948), 28, (140, 152, 176, 255))
        rr(d, (x0 - 10, 878, x1 + 12, 892), 8, (208, 218, 236, 255), None)
    # huge round belly armor
    ell(d, (288, 452, 742, 864), (160, 172, 194, 255), INK, 18)
    ell(d, (330, 500, 560, 820), (212, 222, 238, 160), None)
    # red/gold tabard draped over belly
    tab = [(424, 496), (604, 496), (630, 820), (512, 876), (394, 820)]
    poly(d, tab, (168, 48, 64, 255), INK, 16)
    poly(d, [(456, 520), (572, 520), (590, 800), (512, 842), (434, 800)], (204, 62, 78, 255), None)
    # gold emblem: crossed fork & spoon
    outlined_ln(d, [(472, 594), (548, 698)], GOLD_LIGHT, 16, INK, 10)
    outlined_ln(d, [(552, 594), (476, 698)], GOLD_LIGHT, 16, INK, 10)
    for pts in ([(448, 572), (486, 600), (466, 620), (454, 592)], [(576, 572), (538, 600), (558, 620), (570, 592)]):
        blob(d, pts, GOLD, INK, 8, 6)
    for pts in ([(444, 710), (480, 738), (456, 766), (448, 744)], [(580, 710), (544, 738), (568, 766), (576, 744)]):
        blob(d, pts, GOLD, INK, 8, 6)
    # belt
    rr(d, (288, 760, 736, 822), 26, (78, 52, 38, 255), INK, 16)
    rr(d, (470, 742, 560, 838), 18, GOLD, INK, 14)
    ell(d, (492, 768, 538, 814), GOLD_LIGHT, INK, 7)
    # pauldrons
    for cx in (286, 738):
        blob(d, [(cx - 104, 574), (cx - 68, 490), (cx + 10, 466), (cx + 84, 500), (cx + 106, 582), (cx + 44, 614), (cx - 46, 610)], (172, 184, 206, 255), INK, 18, 8)
        ell(d, (cx - 16, 512, cx + 16, 544), GOLD, INK, 8)
    # arms
    # left arm holds giant fork
    outlined_ln(d, [(264, 600), (190, 700), (238, 760)], (144, 156, 180, 255), 52, INK, 18)
    ell(d, (196, 720, 300, 812), (170, 182, 204, 255), INK, 16)
    # fork (left side, tines up)
    outlined_ln(d, [(164, 884), (206, 604), (188, 364)], (182, 132, 78, 255), 22, INK, 12)
    for tx in (-24, 10, 44):
        outlined_ln(d, [(188 + tx, 382), (188 + tx, 268)], (214, 224, 240, 255), 16, INK, 11)
    rr(d, (140, 380, 238, 420), 16, (214, 224, 240, 255), INK, 12)
    # right arm holding turkey leg
    outlined_ln(d, [(762, 600), (848, 658), (876, 596)], (144, 156, 180, 255), 52, INK, 18)
    ell(d, (822, 548, 918, 640), (170, 182, 204, 255), INK, 16)
    # turkey leg
    outlined_ln(d, [(886, 628), (938, 534)], (244, 232, 208, 255), 30, INK, 12)
    blob(d, [(830, 486), (876, 420), (950, 420), (990, 480), (956, 544), (880, 552)], (190, 108, 52, 255), INK, 14, 8)
    blob(d, [(862, 454), (902, 438), (930, 454)], (240, 164, 86, 200), None)
    # helmet (kettle with visor)
    rr(d, (420, 330, 606, 512), 84, (176, 188, 210, 255), INK, 18)
    rr(d, (442, 366, 584, 430), 22, (40, 30, 54, 255), INK, 14)
    for ex in (478, 548):
        ell(d, (ex - 14, 386, ex + 14, 416), (255, 196, 84, 255), None)
    rr(d, (398, 444, 628, 486), 16, (212, 224, 240, 255), INK, 14)
    # plume
    blob(d, [(496, 334), (462, 256), (488, 184), (558, 160), (610, 210), (574, 282), (552, 330)], (196, 58, 76, 255), INK, 16, 10)
    blob(d, [(506, 292), (500, 226), (536, 194), (564, 218), (544, 276)], (238, 102, 114, 200), None)
    # crumbs / stains
    ell(d, (376, 690, 408, 722), (120, 76, 42, 255), None)
    ell(d, (660, 590, 684, 614), (120, 76, 42, 255), None)
    return finish(img, "feast_guard", 512, seed=71)


def make_rust_knight():
    img = new()
    d = dctx(img)
    # cape
    blob(d, [(342, 560), (262, 650), (228, 820), (310, 900), (370, 800), (420, 620)], (72, 54, 112, 255), INK, 16, 8)
    blob(d, [(356, 640), (300, 748), (296, 842), (342, 826), (380, 718)], (108, 82, 154, 160), None)
    # legs
    for x0, x1 in ((392, 504), (532, 644)):
        rr(d, (x0, 760, x1, 920), 28, (102, 114, 134, 255))
        rr(d, (x0 - 18, 860, x1 + 18, 950), 28, (132, 144, 166, 255))
        rr(d, (x0 - 10, 876, x1 + 12, 892), 8, (196, 208, 228, 255), None)
    # torso armor
    blob(d, [(350, 520), (420, 470), (604, 470), (682, 520), (714, 690), (640, 818), (512, 846), (384, 818), (310, 690)], (136, 150, 174, 255), INK, 18, 8)
    # chest shading + rust patches
    blob(d, [(560, 502), (660, 540), (688, 690), (628, 794), (600, 680)], (96, 108, 134, 190), None)
    blob(d, [(364, 566), (444, 520), (492, 544), (424, 590), (390, 666)], (206, 218, 236, 170), None)
    for pts in ([(610, 560), (666, 550), (672, 612), (640, 638), (612, 608)], [(372, 736), (424, 720), (444, 768), (398, 796)], [(500, 780), (548, 772), (566, 818), (516, 832)]):
        blob(d, pts, (166, 96, 54, 255), None, 0, 8)
    # purple shirt gap / gold buckle straps
    rr(d, (322, 704, 706, 760), 20, (70, 48, 40, 255), INK, 15)
    rr(d, (476, 686, 552, 778), 16, GOLD_DARK, INK, 14)
    ell(d, (494, 706, 534, 746), GOLD_LIGHT, None)
    # pauldrons with spikes
    for cx, sign in ((276, -1), (750, 1)):
        blob(d, [(cx - 106, 576), (cx - 74, 496), (cx + 6, 468), (cx + 82, 496), (cx + 110, 576), (cx + 42, 620), (cx - 44, 618)], (150, 164, 188, 255), INK, 18, 8)
        poly(d, [(cx + sign * 30, 478), (cx + sign * 82, 392), (cx + sign * 86, 492)], (198, 210, 230, 255), INK, 14)
        ell(d, (cx - 14, 540, cx + 16, 570), GOLD_DARK, INK, 7)
        blob(d, [(cx + 28, 596), (cx + 62, 590), (cx + 52, 644), (cx + 36, 654)], (166, 96, 54, 255), None)
    # arms
    outlined_ln(d, [(254, 608), (180, 704), (220, 792)], (132, 146, 170, 255), 52, INK, 18)
    ell(d, (176, 750, 280, 844), (154, 168, 192, 255), INK, 16)
    outlined_ln(d, [(776, 604), (854, 666), (838, 598)], (132, 146, 170, 255), 52, INK, 18)
    ell(d, (796, 550, 902, 650), (154, 168, 192, 255), INK, 16)
    # axe held on right: shaft from bottom right up to top-left? put giant axe vertical right side
    outlined_ln(d, [(890, 900), (888, 342)], (132, 86, 52, 255), 24, INK, 14)
    axe = [(880, 368), (966, 328), (994, 420), (956, 486), (870, 462)]
    poly(d, axe, (186, 198, 220, 255), INK, 16)
    poly(d, [(904, 380), (950, 360), (966, 420), (938, 460), (896, 444)], (232, 240, 250, 220), None)
    blob(d, [(918, 448), (954, 458), (944, 494), (914, 480)], (166, 96, 54, 255), None)
    # horned bucket helm
    blob(d, [(424, 330), (436, 280), (512, 252), (588, 280), (600, 330), (592, 470), (512, 500), (432, 470)], (146, 160, 184, 255), INK, 18, 8)
    # horns
    horn_l = [(432, 304), (368, 260), (334, 170), (396, 206), (458, 264)]
    horn_r = [(592, 304), (656, 260), (690, 170), (628, 206), (566, 264)]
    for pts in (horn_l, horn_r):
        blob(d, pts, (216, 204, 184, 255), INK, 16, 8)
    blob(d, [(392, 230), (368, 194), (390, 214), (420, 260)], (246, 238, 222, 200), None)
    # visor
    rr(d, (448, 352, 576, 408), 20, (40, 30, 54, 255), INK, 14)
    for ex in (484, 542):
        ell(d, (ex - 16, 366, ex + 16, 398), (255, 150, 60, 255), None)
        ell(d, (ex - 6, 376, ex + 6, 388), (255, 230, 170, 255), None)
    rr(d, (430, 440, 594, 478), 14, (196, 208, 228, 255), INK, 13)
    for vx in (470, 512, 554):
        ell(d, (vx - 8, 464, vx + 8, 480), (78, 86, 106, 255), INK, 5)
    # rust streaks on helm
    blob(d, [(562, 414), (580, 410), (584, 474), (568, 488), (560, 452)], (164, 96, 54, 255), None)
    return finish(img, "rust_knight", 512, seed=72)


def make_armor_scrap():
    img = new()
    img = soft_glow(img, 512, 560, 250, 240, (96, 165, 250), blur=60, alpha=60)
    d = dctx(img)
    # spectral tail wisp
    wisp = [(394, 620), (330, 760), (390, 880), (322, 940), (450, 902), (512, 950), (580, 900), (704, 940), (640, 868), (700, 760), (630, 620)]
    blob(d, wisp, (82, 70, 154, 180), INK, 14, 10)
    blob(d, [(422, 700), (380, 800), (432, 872), (476, 812), (470, 700)], (142, 128, 226, 150), None)
    # shoulder plates floating
    for cx, cy, rot in ((306, 622, -12), (718, 622, 12)):
        layer = new(320, 260)
        ld = dctx(layer)
        blob(ld, [(30, 138), (70, 60), (160, 30), (250, 62), (292, 142), (220, 190), (110, 192)], (150, 164, 188, 255), INK, 18, 8)
        ell(ld, (128, 94, 168, 134), GOLD, INK, 8)
        blob(ld, [(190, 110), (236, 104), (228, 160), (196, 172)], (166, 96, 54, 255), None)
        layer = layer.rotate(rot, expand=True, resample=Image.BICUBIC)
        img.alpha_composite(layer, (cx - layer.width // 2, cy - layer.height // 2))
    d = dctx(img)
    # chest plate
    chest = [(388, 560), (462, 530), (562, 530), (636, 560), (622, 690), (512, 728), (402, 690)]
    blob(d, chest, (132, 146, 174, 255), INK, 16, 8)
    blob(d, [(412, 576), (468, 554), (500, 566), (452, 610), (420, 656)], (202, 214, 234, 170), None)
    ell(d, (488, 606, 536, 654), (58, 42, 82, 255), INK, 10)
    ell(d, (500, 618, 524, 642), (96, 165, 250, 255), None)
    # sword (viewer right)
    blade = [(706, 600), (766, 570), (838, 404), (804, 378), (704, 548)]
    poly(d, blade, (196, 208, 230, 255), INK, 15)
    ln(d, [(748, 558), (808, 410)], (244, 248, 255, 255), 8)
    rg = [(664, 558), (768, 606), (760, 634), (654, 586)]
    poly(d, rg, (176, 118, 62, 255), INK, 13)
    outlined_ln(d, [(690, 620), (656, 708)], (142, 92, 52, 255), 22, INK, 11)
    ell(d, (636, 694, 678, 736), GOLD, INK, 10)
    # gauntlet holding sword
    ell(d, (662, 562, 754, 646), (156, 170, 194, 255), INK, 15)
    for fx in (690, 714, 738):
        ln(d, [(fx, 590), (fx - 6, 634)], INK, 8)
    # floating helm
    blob(d, [(414, 352), (430, 284), (512, 248), (594, 284), (610, 352), (596, 472), (512, 508), (428, 472)], (154, 168, 192, 255), INK, 18, 8)
    blob(d, [(454, 296), (508, 270), (524, 300), (478, 334), (450, 368)], (216, 226, 242, 190), None)
    rr(d, (438, 362, 586, 420), 20, (38, 28, 54, 255), INK, 14)
    for ex in (478, 546):
        ell(d, (ex - 15, 376, ex + 15, 406), (96, 210, 250, 255), None)
        ell(d, (ex - 5, 386, ex + 5, 396), WHITE, None)
    rr(d, (454, 442, 570, 476), 12, (70, 60, 96, 255), INK, 11)
    for vx in (478, 512, 546):
        ln(d, [(vx, 448), (vx, 472)], (18, 12, 30, 255), 8)
    # purple plume
    blob(d, [(474, 270), (434, 196), (456, 132), (528, 118), (574, 170), (548, 242), (536, 276)], (124, 82, 214, 255), INK, 16, 10)
    blob(d, [(484, 232), (470, 176), (506, 150), (534, 176), (516, 228)], (176, 144, 250, 180), None)
    return finish(img, "armor_scrap", 512, seed=73)


def make_imp(name, main, dark, light, prop="wrench", outfit=None, seed=80, wings=True, horn_color=BONE, eye_color=(255, 222, 110, 255), belt=True):
    img = new()
    d = dctx(img)
    # wings
    if wings:
        wl = [(390, 600), (286, 520), (190, 474), (226, 560), (168, 618), (262, 648), (228, 706), (340, 700)]
        wr = [(634, 600), (738, 520), (834, 474), (798, 560), (856, 618), (762, 648), (796, 706), (684, 700)]
        for pts in (wl, wr):
            blob(d, pts, darken(main, 0.32), INK, 15, 8)
        for pts in ([(350, 616), (266, 552), (218, 520)], [(336, 658), (226, 642), (194, 648)], [(674, 616), (758, 552), (806, 520)], [(688, 658), (798, 642), (830, 648)]):
            ln(d, pts, darken(main, 0.42), 10)
    # tail
    tail = [(600, 800), (738, 800), (806, 730), (786, 660), (742, 690)]
    ln(d, tail, INK, 40)
    ln(d, tail, main, 20)
    blob(d, [(722, 678), (762, 632), (790, 676), (762, 706)], light, INK, 11, 6)
    # legs
    for x0, x1 in ((424, 508), (536, 620)):
        rr(d, (x0, 770, x1, 916), 30, darken(main, 0.14))
        rr(d, (x0 - 16, 872, x1 + 22, 946), 26, darken(main, 0.3))
        ln(d, [(x0 + 4, 900), (x1 + 4, 900)], INK, 8)
    # body
    ell(d, (398, 548, 630, 826), main, INK, 17)
    if outfit == "tie":
        # shirt belly + suit lapels + tie
        ell(d, (438, 582, 590, 790), (230, 226, 236, 255), INK, 12)
        blob(d, [(400, 560), (468, 540), (504, 620), (472, 724), (408, 720)], (46, 40, 66, 255), INK, 13, 8)
        blob(d, [(628, 560), (560, 540), (524, 620), (556, 724), (620, 720)], (46, 40, 66, 255), INK, 13, 8)
        poly(d, [(496, 574), (532, 574), (544, 660), (514, 700), (484, 660)], GOLD, INK, 12)
        poly(d, [(496, 616), (532, 616), (538, 660), (514, 684), (490, 660)], GOLD_LIGHT, None)
        rr(d, (430, 742, 606, 800), 18, (34, 28, 50, 255), INK, 12)
        rr(d, (506, 754, 534, 788), 8, GOLD, INK, 7)
    elif belt:
        rr(d, (402, 748, 626, 798), 18, (84, 52, 38, 255), INK, 12)
        rr(d, (488, 738, 540, 808), 12, GOLD, INK, 10)
    # head: wide imp head
    head = [(362, 440), (384, 330), (464, 266), (560, 266), (638, 330), (662, 440), (630, 540), (560, 580), (512, 566), (462, 580), (392, 540)]
    blob(d, head, main, INK, 18, 10)
    # shading + highlight
    blob(d, [(566, 292), (620, 342), (640, 438), (606, 520), (588, 438), (594, 350)], dark, None)
    blob(d, [(396, 378), (432, 322), (492, 298), (456, 342), (420, 414)], light, None)
    # ears
    ear_l = [(376, 400), (270, 358), (320, 446), (356, 494)]
    ear_r = [(648, 400), (754, 358), (704, 446), (668, 494)]
    for pts in (ear_l, ear_r):
        blob(d, pts, main, INK, 16, 6)
        inner = [(pts[0][0] + (16 if pts is ear_l else -16), pts[0][1] + 26), (pts[1][0] + (26 if pts is ear_l else -26), pts[1][1] + 24), (pts[2][0], pts[2][1] - 14)]
        blob(d, inner, darken(main, 0.26), None, 0, 6)
    # horns
    horn_l = [(424, 300), (376, 232), (346, 142), (390, 166), (444, 210), (472, 272)]
    horn_r = [(600, 300), (648, 232), (678, 142), (634, 166), (580, 210), (552, 272)]
    for pts in (horn_l, horn_r):
        blob(d, pts, horn_color, INK, 16, 8)
    blob(d, [(392, 200), (370, 164), (388, 190), (412, 252)], lighten(horn_color, 0.4), None)
    # eyes
    eyes(d, 446, 572, 438, 38, 40, pupil=eye_color, mood="angry", look=(0.1, 0.2), w=11)
    # pupils have dark slit? overlay
    for ex in (450, 568):
        ell(d, (ex - 7, 428, ex + 7, 460), (44, 24, 42, 255), None)
    # nose
    ln(d, [(510, 462), (498, 486), (522, 486)], INK, 10)
    # grin
    mouth(d, 512, 500, 94, "fang", fill=(64, 22, 38, 255), outline=INK, lw=13)
    # freckles / cheek mark
    ell(d, (404, 478, 420, 494), dark, None)
    ell(d, (606, 478, 622, 494), dark, None)
    # arms + props
    if prop == "wrench":
        # right arm holding big wrench
        outlined_ln(d, [(632, 622), (760, 640), (812, 590)], main, 42, INK, 15)
        ell(d, (778, 548, 856, 624), main, INK, 15)
        outlined_ln(d, [(826, 706), (870, 448)], (172, 184, 206, 255), 36, INK, 15)
        rr(d, (846, 420, 886, 478), 14, (216, 226, 240, 255), INK, 12)
        # open jaw of wrench
        ell(d, (838, 386, 898, 452), (52, 40, 74, 255), INK, 12)
        poly(d, [(846, 404), (882, 392), (880, 444), (848, 440)], (172, 184, 206, 255), INK, 10)
        # left arm scratch head
        outlined_ln(d, [(414, 630), (318, 600), (356, 500)], main, 42, INK, 15)
        ell(d, (322, 458, 398, 534), main, INK, 15)
    elif prop == "pitchfork":
        outlined_ln(d, [(634, 624), (760, 690), (806, 650)], main, 42, INK, 15)
        ell(d, (772, 612, 850, 688), main, INK, 15)
        outlined_ln(d, [(318, 636), (232, 690), (252, 750)], main, 42, INK, 15)
        ell(d, (210, 710, 292, 790), main, INK, 15)
        # pitchfork held left, taller than head
        outlined_ln(d, [(216, 918), (206, 292)], (138, 90, 54, 255), 22, INK, 13)
        rr(d, (150, 322, 272, 362), 14, (202, 214, 234, 255), INK, 12)
        for tx in (154, 197, 240):
            poly(d, [(tx - 12, 332), (tx, 194), (tx + 12, 332)], (216, 228, 244, 255), INK, 12)
    elif prop == "briefcase":
        outlined_ln(d, [(632, 630), (748, 690), (812, 656)], main, 42, INK, 15)
        ell(d, (780, 620, 856, 696), main, INK, 15)
        rr(d, (778, 680, 950, 842), 26, (72, 48, 38, 255), INK, 17)
        rr(d, (802, 704, 926, 820), 16, (104, 70, 48, 255), None)
        arc(d, (830, 640, 900, 716), 180, 360, INK, 22)
        arc(d, (830, 640, 900, 716), 180, 360, GOLD, 12)
        rr(d, (844, 736, 884, 782), 10, GOLD, INK, 9)
        # left arm pointing / snap
        outlined_ln(d, [(410, 626), (296, 638), (236, 566)], main, 42, INK, 15)
        ell(d, (194, 522, 270, 598), main, INK, 15)
        outlined_ln(d, [(236, 566), (196, 518)], main, 24, INK, 12)
        # star burst near snap
        sparkle(d, 176, 496, 24, GOLD_LIGHT, INK, 0.2)
    return finish(img, name, 512, seed=seed)


def make_boil_goblin():
    img = new()
    img = soft_glow(img, 760, 640, 160, 180, (132, 204, 22), blur=48, alpha=80)
    d = dctx(img)
    green = (104, 176, 84, 255)
    green_d = (62, 124, 68, 255)
    green_l = (162, 220, 118, 255)
    coat = (238, 236, 226, 255)
    # legs
    for x0, x1 in ((432, 506), (530, 604)):
        rr(d, (x0, 780, x1, 916), 28, (82, 66, 128, 255))
        rr(d, (x0 - 14, 872, x1 + 20, 942), 24, (62, 46, 38, 255))
    # messy white coat body
    blob(d, [(414, 560), (450, 512), (582, 512), (632, 566), (666, 780), (610, 828), (512, 804), (420, 830), (372, 782)], coat, INK, 17, 8)
    blob(d, [(420, 580), (452, 546), (478, 592), (460, 760), (414, 790)], (214, 206, 196, 180), None)
    # shirt + tie
    poly(d, [(478, 526), (512, 604), (550, 526)], (128, 78, 196, 255), INK, 12)
    poly(d, [(504, 548), (522, 548), (530, 652), (512, 680), (496, 652)], (76, 190, 130, 255), INK, 10)
    # pocket with vials
    rr(d, (560, 658, 638, 756), 14, (224, 220, 208, 255), INK, 11)
    rr(d, (580, 616, 606, 670), 8, (120, 230, 140, 255), INK, 9)
    rr(d, (614, 630, 638, 674), 8, (196, 122, 250, 255), INK, 9)
    # buttons
    for by in (604, 680, 750):
        ell(d, (506, by, 526, by + 20), (90, 82, 96, 255), INK, 6)
    # left arm raised with claw
    outlined_ln(d, [(414, 618), (318, 664), (286, 566)], coat, 44, INK, 16)
    ell(d, (300, 590, 380, 664), coat, INK, 15)
    ell(d, (246, 512, 326, 592), green, INK, 15)
    for fx, fy, ang in ((244, 520, -0.6), (260, 500, -0.1), (288, 500, 0.4)):
        ln(d, [(fx, fy), (fx - 28, fy - 56)], INK, 22)
        ln(d, [(fx, fy), (fx - 28, fy - 56)], green, 10)
    # right arm holding flask
    outlined_ln(d, [(606, 618), (716, 672), (778, 640)], coat, 44, INK, 16)
    ell(d, (752, 612, 830, 686), green, INK, 15)
    # flask
    neck = [(744, 492), (824, 492), (824, 548), (780, 572), (744, 548)]
    poly(d, neck, (218, 240, 238, 210), INK, 14)
    rr(d, (730, 470, 838, 504), 14, (160, 128, 92, 255), INK, 12)
    body_flask = [(700, 656), (704, 582), (750, 546), (818, 546), (864, 582), (868, 656), (842, 728), (782, 750), (722, 728)]
    blob(d, body_flask, (214, 238, 238, 200), INK, 15, 8)
    # green liquid inside (opaque for readability)
    liq = [(720, 652), (726, 610), (760, 578), (812, 578), (842, 610), (850, 650), (828, 702), (782, 720), (736, 702)]
    blob(d, liq, (132, 222, 84, 255), INK, 10, 8)
    for bx, by, br in ((756, 636, 18), (806, 616, 12), (790, 674, 10), (750, 680, 8)):
        ell(d, (bx - br, by - br, bx + br, by + br), (210, 250, 138, 255), INK, 6)
    shine(d, 750, 596, 14, WHITE, 190)
    # bubbles above flask
    for bx, by, br in ((762, 430, 20), (820, 388, 14), (742, 356, 10)):
        ell(d, (bx - br, by - br, bx + br, by + br), (168, 240, 128, 230), INK, 8)
        shine(d, bx - br * 0.3, by - br * 0.3, br * 0.28)
    # head
    ell(d, (372, 262, 654, 548), green, INK, 18)
    blob(d, [(406, 420), (430, 496), (512, 536), (592, 494), (620, 416), (578, 474), (512, 496), (448, 472)], green_d, None)
    blob(d, [(404, 356), (436, 302), (486, 284), (460, 330), (430, 388)], green_l, None)
    # ears
    ear_l = [(392, 388), (268, 346), (308, 446), (364, 496)]
    ear_r = [(632, 388), (758, 346), (716, 446), (660, 496)]
    for pts in (ear_l, ear_r):
        blob(d, pts, green, INK, 16, 6)
    blob(d, [(340, 388), (286, 366), (322, 428), (356, 458)], (186, 104, 112, 255), None, 0, 6)
    blob(d, [(684, 388), (740, 366), (704, 428), (668, 458)], (186, 104, 112, 255), None, 0, 6)
    # wild white hair
    for pts in ([(384, 304), (310, 246), (366, 226), (420, 280)], [(424, 276), (390, 180), (456, 214), (480, 268)], [(500, 264), (520, 160), (566, 214), (556, 268)], [(588, 280), (680, 198), (666, 266), (624, 310)], [(636, 310), (736, 268), (700, 334), (654, 344)]):
        blob(d, pts, (244, 240, 232, 255), INK, 14, 8)
    # goggles
    for gx in (454, 574):
        ell(d, (gx - 64, 372, gx + 64, 480), (204, 156, 84, 255), INK, 15)
        ell(d, (gx - 46, 390, gx + 46, 462), (50, 138, 92, 255), INK, 10)
        ell(d, (gx - 28, 406, gx + 10, 444), (156, 240, 180, 255), None)
        shine(d, gx - 24, 412, 9, WHITE, 230)
        # spiral reflection
        arc(d, (gx - 24, 410, gx + 24, 458), 10, 280, (214, 250, 230, 200), 7)
    rr(d, (512, 412, 548, 438), 8, (176, 124, 68, 255), INK, 8)
    # nose
    ell(d, (490, 456, 554, 520), green_l, INK, 13)
    # mouth: toothy grin
    mouth(d, 512, 522, 88, "grin", fill=(54, 24, 40, 255), outline=INK, lw=12)
    # drool/bubble
    ell(d, (588, 544, 616, 572), (178, 240, 160, 230), INK, 7)
    return finish(img, "boil_goblin", 512, seed=81)


# ----------------------------------------------------------------------------
# Magic enemies: book, wraith
# ----------------------------------------------------------------------------

def make_cursed_book():
    img = new()
    img = soft_glow(img, 512, 520, 260, 230, (139, 92, 246), blur=55, alpha=90)
    d = dctx(img)
    # floating pages/runes behind
    for pts in ([(250, 360), (310, 300), (350, 332), (296, 402)], [(704, 290), (776, 320), (790, 386), (728, 356)], [(740, 460), (804, 476), (820, 530), (764, 514)]):
        poly(d, pts, (232, 220, 192, 255), INK, 11)
    # cover back
    blob(d, [(270, 512), (320, 398), (444, 340), (580, 340), (704, 398), (754, 512), (704, 626), (580, 684), (444, 684), (320, 626)], (78, 44, 138, 255), INK, 18, 10)
    # open pages
    left_page = [(302, 506), (336, 420), (456, 370), (506, 418), (512, 656), (426, 640), (342, 592)]
    right_page = [(722, 506), (688, 420), (568, 370), (518, 418), (512, 656), (598, 640), (682, 592)]
    for pts in (left_page, right_page):
        blob(d, pts, (238, 224, 192, 255), INK, 16, 10)
    # page lines & shading
    for i in range(4):
        y = 452 + i * 38
        ln(d, [(346 + i * 8, y + 52), (428, y + 66)], (178, 160, 132, 255), 6)
        ln(d, [(678 - i * 8, y + 52), (596, y + 66)], (178, 160, 132, 255), 6)
    # central spine
    outlined_ln(d, [(512, 398), (512, 668)], BONE_DARK, 14, INK, 10)
    # face on pages
    eyes(d, 426, 598, 506, 34, 36, pupil=(255, 96, 210, 255), mood="angry", look=(0.1, 0.2), w=10)
    # fanged mouth spanning spine
    blob(d, [(438, 572), (474, 554), (512, 574), (550, 554), (586, 572), (572, 632), (512, 614), (452, 632)], (54, 22, 48, 255), INK, 13, 8)
    for tx in (462, 488, 512, 536, 562):
        poly(d, [(tx - 12, 568), (tx + 12, 568), (tx, 602)], WHITE, INK, 6)
    # bookmark tongue
    blob(d, [(492, 636), (522, 640), (534, 704), (512, 684), (492, 712)], (228, 72, 96, 255), INK, 12, 6)
    # rune glow on cover corners
    for sx, sy in ((340, 590), (684, 590), (354, 392), (670, 392)):
        sparkle(d, sx, sy, 16, (196, 181, 253, 255), INK_SOFT)
    # tiny hovering reading glasses? no, add glowing ink quill top
    blob(d, [(590, 320), (612, 216), (690, 162), (716, 184), (646, 240), (622, 326)], (214, 202, 236, 255), INK, 12, 8)
    ln(d, [(612, 270), (680, 190)], (139, 92, 246, 255), 7)
    return finish(img, "cursed_book", 512, seed=91)


def make_dust_wraith():
    img = new()
    img = soft_glow(img, 512, 560, 250, 260, (96, 165, 250), blur=60, alpha=85)
    d = dctx(img)
    shroud = [(358, 518), (368, 398), (430, 310), (512, 274), (596, 310), (658, 398), (668, 520), (716, 654), (694, 820), (654, 730), (614, 906), (570, 800), (526, 930), (488, 810), (444, 900), (406, 790), (352, 864), (330, 730), (314, 644)]
    blob(d, shroud, (96, 80, 166, 255), INK, 17, 10)
    # shading folds
    blob(d, [(566, 320), (636, 404), (646, 530), (618, 650), (588, 770), (596, 560), (572, 420)], (62, 48, 126, 200), None)
    blob(d, [(410, 342), (462, 304), (498, 330), (452, 386), (420, 476), (396, 440)], (148, 136, 228, 170), None)
    # hood void
    hood = [(402, 474), (420, 376), (512, 326), (604, 376), (622, 474), (572, 556), (512, 574), (452, 556)]
    blob(d, hood, (34, 24, 58, 255), INK, 15, 10)
    hood_inner = [(434, 470), (448, 406), (512, 372), (576, 406), (590, 470), (556, 530), (512, 542), (468, 530)]
    blob(d, hood_inner, (20, 14, 38, 255), None, 0, 10)
    # glowing eyes
    for ex in (472, 552):
        ell(d, (ex - 26, 436, ex + 26, 492), (132, 222, 250, 255), None)
        ell(d, (ex - 10, 450, ex + 10, 480), (244, 252, 255, 255), None)
    img2 = soft_glow(img, 512, 464, 100, 42, (103, 232, 249), blur=20, alpha=100)
    img = Image.alpha_composite(img, img2)
    d = dctx(img)
    # little ghost arms
    blob(d, [(368, 590), (272, 620), (228, 690), (286, 712), (376, 678)], (112, 96, 186, 255), INK, 15, 8)
    blob(d, [(654, 590), (744, 604), (804, 652), (770, 700), (664, 674)], (112, 96, 186, 255), INK, 15, 8)
    for fx, fy in ((246, 700), (270, 712), (762, 692), (786, 680)):
        sparkle(d, fx, fy, 12, (186, 230, 252, 255), INK_SOFT)
    # floating overdue slip
    layer = new(200, 180)
    ld = dctx(layer)
    poly(ld, [(26, 36), (166, 22), (180, 130), (40, 150)], (230, 220, 196, 255), INK, 12)
    for i in range(3):
        ln(ld, [(48, 62 + i * 24), (158, 52 + i * 24)], (164, 146, 132, 255), 8)
    ld.rectangle((124, 96, 168, 134), fill=(214, 62, 72, 255), outline=(27, 18, 38, 255), width=8)
    layer = layer.rotate(-9, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(layer, (668, 270))
    return finish(img, "dust_wraith", 512, seed=101)


# ----------------------------------------------------------------------------
# Run all standard enemies
# ----------------------------------------------------------------------------

def build_all():
    results = []

    def save(img, name, seed):
        size = save_sprite(img, name, 512)
        results.append((name, size))

    save(make_janitor(), "janitor", 11)
    save(make_mudling(), "mudling", 21)
    save(make_slime("moss_slime", (82, 190, 108, 255), (174, 232, 150, 255), (48, 134, 82, 255), accessory="leaf", seed=22), "moss_slime", 22)
    save(make_slime("acid_slime", (154, 222, 62, 255), (226, 252, 140, 255), (96, 158, 40, 255), accessory="bubbles", eyes_style="angry", sparkles=True, seed=23), "acid_slime", 23)
    save(make_slime("oil_blob", (64, 46, 108, 255), (88, 196, 236, 255), (36, 24, 68, 255), eyes_style="glow", eye_color=(250, 214, 92, 255), pupil=(18, 12, 34, 255), smile="frown", bubbles=1, seed=24), "oil_blob", 24)
    save(make_slime("gold_slime", (238, 170, 42, 255), (255, 236, 150, 255), (178, 112, 18, 255), accessory="crown", sparkles=True, seed=25), "gold_slime", 25)
    save(make_rat(), "rat", 31)
    save(make_food_scrap(), "food_scrap", 41)
    save(make_skeleton("skeleton", seed=51), "skeleton", 51)
    save(make_skeleton("crypt_skeleton", seed=52, eye_glow=(120, 236, 250, 255)), "crypt_skeleton", 52)
    save(make_bone_brute(), "bone_brute", 61)
    save(make_feast_guard(), "feast_guard", 71)
    save(make_rust_knight(), "rust_knight", 72)
    save(make_armor_scrap(), "armor_scrap", 73)
    save(make_imp("spike_imp", (238, 118, 52, 255), (164, 68, 34, 255), (255, 184, 106, 255), prop="wrench", seed=82), "spike_imp", 82)
    save(make_imp("imp_guard", (206, 62, 74, 255), (128, 36, 60, 255), (250, 122, 114, 255), prop="pitchfork", seed=83), "imp_guard", 83)
    save(make_imp("demon_caster", (176, 62, 150, 255), (102, 32, 108, 255), (244, 132, 212, 255), prop="briefcase", outfit="tie", seed=84, horn_color=(236, 208, 172, 255), eye_color=(255, 96, 96, 255)), "demon_caster", 84)
    save(make_boil_goblin(), "boil_goblin", 81)
    save(make_cursed_book(), "cursed_book", 91)
    save(make_dust_wraith(), "dust_wraith", 101)
    return results


if __name__ == "__main__":
    res = build_all()
    for n, s in res:
        print(f"  {n}: {s[0]}x{s[1]}")
    paths = sorted(SPRITES.glob("*.png"))
    paths = [p for p in paths if p.stem != "icon"]
    contact_sheet(paths, ROOT / "artifacts" / "contact_sprites.png", cols=6, cell=256)
    print(f"Built {len(res)} sprites + contact sheet")
