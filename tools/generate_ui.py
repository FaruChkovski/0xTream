"""Generates portraits, ability icons, badges and menu fallback art."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artlib import *  # noqa
from generate_sprites import shine, soft_glow, draw_skull

UI.mkdir(parents=True, exist_ok=True)


def save_icon(img, name, out_size=128, trim=True, pad=8):
    if trim:
        bbox = img.getbbox()
        if bbox:
            x0, y0, x1, y1 = bbox
            img = img.crop((max(0, x0 - pad), max(0, y0 - pad), min(img.width, x1 + pad), min(img.height, y1 + pad)))
    side = max(img.width, img.height)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.alpha_composite(img, ((side - img.width) // 2, (side - img.height) // 2))
    canvas = canvas.resize((out_size, out_size), Image.LANCZOS)
    canvas.save(UI / f"{name}.png")


def new_icon():
    return new(512, 512)


# ----------------------------------------------------------------------------
# Ability icons
# ----------------------------------------------------------------------------

def icon_spin():
    img = new_icon()
    img = soft_glow(img, 256, 260, 210, 200, (139, 92, 246), blur=40, alpha=140)
    d = dctx(img)
    # swirl arcs
    for rad, col, w, a0, a1 in ((176, (76, 44, 148, 255), 44, 20, 310), (166, (167, 139, 250, 255), 26, 20, 300), (120, (196, 181, 253, 210), 16, 120, 320)):
        d.arc((256 - rad, 256 - rad, 256 + rad, 256 + rad), a0, a1, fill=col, width=w)
    # mop handle
    outlined_ln(d, [(350, 134), (238, 286)], (152, 98, 58, 255), 32, INK, 18)
    # mop strands
    for pts, col in (
        ([(238, 278), (146, 292), (92, 342), (168, 332), (232, 320)], (221, 214, 254, 255)),
        ([(240, 292), (170, 364), (130, 426), (202, 394), (256, 334)], (196, 181, 253, 255)),
        ([(254, 300), (242, 388), (254, 448), (286, 384), (286, 306)], (167, 139, 250, 255)),
        ([(268, 292), (338, 360), (384, 420), (334, 400), (286, 330)], (139, 92, 246, 255)),
    ):
        blob(d, pts, col, INK, 16, 8)
    rr(d, (218, 264, 294, 314), 16, GOLD, INK, 16)
    for sx, sy, sr in ((116, 204, 26), (398, 234, 20), (366, 408, 16), (106, 384, 14)):
        sparkle(d, sx, sy, sr, GOLD_LIGHT, INK_SOFT if sr > 18 else None)
    save_icon(img, "icon_spin", 160)


def icon_bucket():
    img = new_icon()
    img = soft_glow(img, 256, 280, 190, 180, (245, 158, 11), blur=40, alpha=90)
    d = dctx(img)
    # impact burst behind
    for a in range(0, 360, 45):
        ang = math.radians(a + 22)
        p1 = (256 + math.cos(ang) * 140, 276 + math.sin(ang) * 116)
        p2 = (256 + math.cos(ang) * 214, 276 + math.sin(ang) * 174)
        ln(d, [p1, p2], INK, 34)
        ln(d, [p1, p2], GOLD_LIGHT if a % 90 else (196, 181, 253, 255), 18)
    # handle
    arc(d, (176, 90, 380, 330), 185, 355, INK, 42)
    arc(d, (176, 90, 380, 330), 185, 355, (206, 218, 236, 255), 22)
    # bucket
    bucket = [(134, 200), (388, 172), (350, 448), (190, 470)]
    poly(d, bucket, (166, 180, 204, 255), INK, 22)
    poly(d, [(164, 220), (224, 212), (238, 438), (204, 454)], (234, 240, 250, 255), None)
    poly(d, [(322, 188), (370, 184), (340, 430), (302, 446)], (100, 112, 140, 255), None)
    rr(d, (112, 166, 414, 234), 30, (218, 228, 244, 255), INK, 22)
    rr(d, (136, 184, 390, 204), 8, (248, 250, 255, 170), None)
    ell(d, (150, 184, 184, 218), (104, 116, 144, 255), INK, 8)
    ell(d, (344, 176, 378, 210), (104, 116, 144, 255), INK, 8)
    for cx, cy in ((188, 264), (344, 248), (180, 420), (326, 408)):
        ell(d, (cx - 12, cy - 12, cx + 12, cy + 12), (104, 116, 144, 255), INK, 6)
    sparkle(d, 258, 322, 54, GOLD_LIGHT, INK, 0.0, 4, 0.36)
    sparkle(d, 258, 322, 26, WHITE, None)
    save_icon(img, "icon_bucket", 160)


def icon_soap():
    img = new_icon()
    img = soft_glow(img, 256, 260, 210, 200, (103, 232, 249), blur=40, alpha=125)
    d = dctx(img)
    # speed streaks
    for y, x0, x1, col in ((180, 40, 210, (188, 244, 255, 255)), (280, 24, 180, (139, 92, 246, 255)), (382, 46, 220, (103, 232, 249, 255))):
        outlined_ln(d, [(x0, y), (x1, y - 12)], col, 26, INK, 16)
    # bubbles behind
    for cx, cy, r in ((368, 118, 46), (432, 220, 28), (160, 126, 34), (390, 222, 22)):
        ell(d, (cx - r, cy - r, cx + r, cy + r), (190, 236, 255, 200), INK, 14)
        arc(d, (cx - r * 0.6, cy - r * 0.6, cx + r * 0.6, cy + r * 0.6), 185, 280, WHITE, 8)
    # soap bar tilted
    layer = new(512, 512)
    ld = dctx(layer)
    rr(ld, (136, 186, 386, 378), 64, (140, 220, 246, 255), INK, 24)
    rr(ld, (164, 208, 350, 282), 28, (212, 246, 255, 230), None)
    rr(ld, (154, 304, 360, 350), 20, (82, 172, 220, 255), None)
    # embossed bubbles
    for cx, cy, r in ((216, 264, 18), (254, 244, 12), (318, 270, 22)):
        ell(ld, (cx - r, cy - r, cx + r, cy + r), (222, 250, 255, 230), (42, 120, 182, 255), 8)
    # sparkle on bar
    sparkle(ld, 330, 224, 26, WHITE, None)
    layer = layer.rotate(-12, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(layer, (56, 100))
    save_icon(img, "icon_soap", 160)


def icon_mop():
    img = new_icon()
    d = dctx(img)
    outlined_ln(d, [(352, 58), (220, 302)], (158, 102, 58, 255), 34, INK, 18)
    for pts, col in (
        ([(220, 294), (110, 322), (62, 404), (162, 372), (220, 340)], (221, 214, 254, 255)),
        ([(228, 322), (140, 420), (138, 470), (210, 410), (252, 342)], (167, 139, 250, 255)),
        ([(246, 326), (262, 438), (300, 462), (298, 376), (268, 320)], (139, 92, 246, 255)),
    ):
        blob(d, pts, col, INK, 16, 8)
    rr(d, (202, 280, 268, 326), 14, GOLD, INK, 14)
    save_icon(img, "icon_mop", 128)


def icon_coin():
    img = new_icon()
    d = dctx(img)
    ell(d, (44, 50, 468, 474), GOLD_DARK, INK, 22)
    ell(d, (64, 44, 448, 448), GOLD, INK, 20)
    ell(d, (98, 78, 414, 414), None, (255, 224, 120, 255), 16) if False else None
    arc(d, (100, 80, 412, 412), 190, 290, GOLD_LIGHT, 22)
    poly(d, star5(256, 248, 132, 58), GOLD_LIGHT, INK, 16)
    sparkle(d, 368, 132, 30, WHITE, INK, 0, 4, 0.3)
    save_icon(img, "icon_coin", 128)


def icon_heart():
    img = new_icon()
    d = dctx(img)
    pts = heart_shape(256, 238, 212)
    poly(d, pts, (238, 68, 86, 255), INK, 24)
    blob(d, [(160, 176), (210, 128), (292, 138), (252, 176), (212, 210), (180, 206)], (255, 152, 152, 220), None, 0, 10)
    shine(d, 180, 160, 22)
    save_icon(img, "icon_heart", 128)


def icon_xp():
    img = new_icon()
    d = dctx(img)
    gem = [(256, 32), (430, 160), (470, 306), (256, 488), (42, 306), (82, 160)]
    poly(d, gem, (124, 84, 236, 255), INK, 24)
    poly(d, [(256, 40), (256, 480), (46, 306), (86, 160)], (168, 134, 252, 190), None)
    poly(d, [(256, 40), (426, 160), (256, 236)], (216, 200, 255, 210), None)
    poly(d, [(82, 160), (256, 236), (430, 160)], (92, 60, 184, 200), None)
    poly(d, [(42, 306), (256, 236), (470, 306), (256, 480)], (92, 60, 184, 170), None)
    ln(d, [(256, 40), (256, 480)], (58, 34, 136, 180), 10)
    sparkle(d, 358, 160, 34, WHITE, INK, 0, 4, 0.3)
    save_icon(img, "icon_xp", 128)


def icon_dirt():
    img = new_icon()
    d = dctx(img)
    blob(d, [(76, 330), (96, 208), (196, 128), (330, 122), (438, 196), (444, 324), (366, 406), (246, 426), (142, 410)], (134, 92, 58, 255), INK, 22)
    blob(d, [(152, 208), (226, 154), (318, 154), (356, 202), (282, 216), (198, 248)], (196, 144, 92, 255), None)
    for bx, by, r in ((150, 320, 24), (348, 306, 30), (252, 350, 16)):
        ell(d, (bx - r, by - r, bx + r, by + r), (176, 126, 82, 255), INK, 10)
    # sparkle clean slash
    sparkle(d, 366, 122, 46, GOLD_LIGHT, INK, 0.0, 4, 0.32)
    sparkle(d, 366, 122, 20, WHITE, None)
    # little droplets
    for x, y, r in ((444, 388, 18), (86, 420, 14), (386, 446, 12)):
        ell(d, (x - r, y - r, x + r, y + r), (134, 92, 58, 255), INK, 8)
    save_icon(img, "icon_dirt", 128)


def icon_viewers():
    img = new_icon()
    d = dctx(img)
    # eye
    blob(d, [(40, 256), (150, 128), (256, 100), (362, 128), (472, 256), (362, 384), (256, 412), (150, 384)], (244, 236, 226, 255), INK, 22)
    ell(d, (150, 144, 362, 368), (139, 92, 246, 255), INK, 18)
    ell(d, (202, 196, 310, 316), (32, 22, 54, 255), None)
    ell(d, (244, 226, 286, 270), WHITE, None)
    ell(d, (208, 282, 236, 310), (103, 232, 249, 255), None)
    save_icon(img, "icon_viewers", 96)


def icon_skull():
    img = new_icon()
    d = dctx(img)
    draw_skull(d, 256, 232, 1.72, eye_glow=(255, 150, 66, 255))
    save_icon(img, "icon_skull", 112)


def icon_chat():
    img = new_icon()
    d = dctx(img)
    blob(d, [(56, 100), (456, 100), (456, 336), (300, 336), (210, 448), (212, 336), (56, 336)], (139, 92, 246, 255), INK, 24, 6)
    blob(d, [(100, 150), (412, 150), (412, 290), (264, 290), (212, 336), (212, 290), (100, 290)], (196, 181, 253, 255), None, 0, 6)
    for cx in (176, 256, 336):
        ell(d, (cx - 24, 202, cx + 24, 250), INK, None)
    sparkle(d, 404, 110, 32, GOLD_LIGHT, INK, 0, 4, 0.34)
    save_icon(img, "icon_chat", 128)


def icon_clock():
    img = new_icon()
    d = dctx(img)
    ell(d, (54, 64, 458, 468), (238, 230, 210, 255), INK, 24)
    arc(d, (74, 84, 438, 448), 190, 280, WHITE, 16)
    rr(d, (222, 26, 290, 82), 16, GOLD, INK, 16)
    ell(d, (236, 42, 276, 82), GOLD_LIGHT, INK, 8)
    ell(d, (196, 434, 316, 502), GOLD, INK, 16)
    ln(d, [(256, 264), (256, 138)], INK, 26)
    ln(d, [(256, 264), (352, 312)], INK, 26)
    ell(d, (226, 234, 286, 294), (139, 92, 246, 255), INK, 12)
    for a in range(0, 360, 30):
        ang = math.radians(a)
        x1, y1 = 256 + math.cos(ang) * 148, 264 + math.sin(ang) * 148
        x2, y2 = 256 + math.cos(ang) * 162, 264 + math.sin(ang) * 162
        ln(d, [(x1, y1), (x2, y2)], INK, 10)
    save_icon(img, "icon_clock", 128)


def icon_boot():
    img = new_icon()
    d = dctx(img)
    # winged boot
    boot = [(180, 90), (298, 78), (310, 294), (446, 330), (470, 414), (170, 420), (160, 296)]
    poly(d, boot, (134, 86, 58, 255), INK, 22)
    poly(d, [(196, 118), (276, 108), (288, 304), (204, 338)], (186, 126, 78, 255), None)
    rr(d, (156, 394, 474, 438), 16, (62, 42, 38, 255), INK, 18)
    rr(d, (178, 262, 310, 298), 12, GOLD, INK, 14)
    # wings on side
    for i, pts in enumerate(([(150, 200), (52, 132), (96, 224), (44, 238), (140, 272)], [(148, 280), (62, 312), (128, 336)])):
        blob(d, pts, (204, 214, 236, 255), INK, 14, 8)
    save_icon(img, "icon_boot", 128)


def icon_shield():
    img = new_icon()
    d = dctx(img)
    shield = [(256, 46), (432, 104), (420, 302), (338, 414), (256, 470), (174, 414), (92, 302), (80, 104)]
    poly(d, shield, (124, 80, 220, 255), INK, 24)
    poly(d, [(256, 68), (256, 448), (176, 396), (112, 296), (102, 122)], (174, 140, 252, 180), None)
    poly(d, [(256, 144), (358, 218), (326, 338), (256, 388), (186, 338), (154, 218)], (64, 42, 128, 255), INK, 14)
    sparkle(d, 256, 260, 56, GOLD_LIGHT, INK, 0, 4, 0.38)
    save_icon(img, "icon_shield", 128)


def icon_magnet():
    img = new_icon()
    d = dctx(img)
    # horseshoe magnet
    arc(d, (92, 72, 420, 412), 180, 360, INK, 112)
    arc(d, (92, 72, 420, 412), 180, 360, (238, 68, 86, 255), 70)
    ln(d, [(92, 242), (92, 390)], INK, 112)
    ln(d, [(420, 242), (420, 390)], INK, 112)
    ln(d, [(92, 242), (92, 390)], (238, 68, 86, 255), 70)
    ln(d, [(420, 242), (420, 390)], (238, 68, 86, 255), 70)
    rr(d, (38, 354, 146, 426), 18, (204, 216, 236, 255), INK, 18)
    rr(d, (366, 354, 474, 426), 18, (204, 216, 236, 255), INK, 18)
    arc(d, (150, 132, 362, 356), 200, 340, (255, 152, 164, 220), 16)
    for sx, sy in ((208, 90), (256, 68), (304, 90)):
        sparkle(d, sx, sy, 12, GOLD_LIGHT, None)
    save_icon(img, "icon_magnet", 128)


def icon_star():
    img = new_icon()
    d = dctx(img)
    sparkle(d, 256, 256, 216, GOLD, INK, 0.0, 4, 0.3)
    sparkle(d, 256, 256, 132, GOLD_LIGHT, None, 0.0, 4, 0.32)
    sparkle(d, 256, 256, 58, WHITE, None)
    save_icon(img, "icon_star", 128)


def icon_xp_gain():
    img = new_icon()
    d = dctx(img)
    # up arrow chevrons
    for i, col in enumerate(((196, 181, 253, 255), (139, 92, 246, 255), (103, 232, 249, 255))):
        y = 360 - i * 104
        pts = [(96, y), (256, y - 132), (416, y), (416, y + 68), (256, y - 64), (96, y + 68)]
        poly(d, pts, col, INK, 18)
    save_icon(img, "icon_xp_gain", 128)


def icon_lock():
    img = new_icon()
    d = dctx(img)
    arc(d, (140, 56, 372, 320), 180, 360, INK, 64)
    arc(d, (140, 56, 372, 320), 180, 360, (172, 184, 206, 255), 34)
    rr(d, (88, 208, 424, 462), 40, (100, 76, 148, 255), INK, 24)
    rr(d, (118, 238, 394, 432), 24, None, (152, 124, 204, 255), 12) if False else None
    ell(d, (222, 288, 290, 356), (32, 22, 54, 255), INK, 10)
    poly(d, [(240, 340), (272, 340), (288, 404), (224, 404)], (32, 22, 54, 255), INK, 10)
    save_icon(img, "icon_lock", 96)


def icon_check():
    img = new_icon()
    d = dctx(img)
    outlined_ln(d, [(86, 264), (206, 386), (430, 112)], (74, 214, 126, 255), 64, INK, 30)
    save_icon(img, "icon_check", 96)


def icon_arrow():
    img = new_icon()
    d = dctx(img)
    poly(d, [(72, 192), (278, 192), (278, 82), (456, 256), (278, 430), (278, 320), (72, 320)], GOLD, INK, 24)
    save_icon(img, "icon_arrow", 64)


def icon_fire():
    img = new_icon()
    d = dctx(img)
    blob(d, [(256, 36), (346, 184), (416, 286), (388, 410), (256, 472), (122, 410), (88, 294), (164, 206), (188, 288), (208, 142)], (255, 132, 42, 255), INK, 24, 10)
    blob(d, [(256, 200), (326, 318), (304, 410), (256, 444), (196, 402), (184, 326)], (255, 208, 86, 255), None, 0, 10)
    blob(d, [(248, 318), (280, 374), (256, 420), (226, 382)], (255, 246, 208, 255), None, 0, 8)
    save_icon(img, "icon_fire", 128)


# ----------------------------------------------------------------------------
# Portrait + app icon
# ----------------------------------------------------------------------------

def portrait():
    img = new(512, 512)
    # purple background with glow rays
    d = dctx(img)
    rr(d, (8, 8, 504, 504), 84, (70, 42, 124, 255), INK, 18)
    for a in range(0, 360, 30):
        ang = math.radians(a)
        x1, y1 = 256 + math.cos(ang) * 230, 280 + math.sin(ang) * 230
        x2, y2 = 256 + math.cos(ang + 0.16) * 240, 280 + math.sin(ang + 0.16) * 240
        ln(d, [(256 + math.cos(ang + 0.08) * 140, 280 + math.sin(ang + 0.08) * 140), (256 + math.cos(ang + 0.08) * 350, 280 + math.sin(ang + 0.08) * 350)], (98, 62, 168, 255), 26)
    # shoulders / tunic
    blob(d, [(112, 512), (136, 414), (214, 380), (256, 420), (302, 380), (392, 414), (424, 512)], (124, 74, 214, 255), INK, 22, 8)
    poly(d, [(208, 386), (256, 444), (304, 386), (284, 500), (228, 500)], (156, 102, 62, 255), INK, 18)
    # neck
    rr(d, (208, 344, 310, 424), 26, (218, 152, 116, 255), INK, 18)
    # head
    ell(d, (126, 140, 394, 426), SKIN, INK, 22)
    # ear
    ell(d, (372, 288, 422, 356), SKIN_DARK, INK, 14)
    # stubble
    blob(d, [(160, 344), (212, 396), (310, 404), (360, 350), (340, 414), (256, 448), (178, 424)], (94, 70, 86, 115), None)
    # hair tufts
    for pts in ([(112, 244), (72, 300), (58, 354), (108, 332), (132, 288)], [(402, 242), (448, 292), (462, 350), (420, 338), (392, 292)]):
        blob(d, pts, (86, 54, 40, 255), INK, 15, 8)
    # nose
    ell(d, (234, 282, 306, 358), (226, 150, 116, 255), INK, 15)
    shine(d, 258, 302, 14)
    # eyes tired
    eyes(d, 196, 316, 290, 33, 32, pupil=(52, 35, 66, 255), mood="tired", look=(0.2, 0.15), lid=(210, 142, 106, 255), w=12)
    arc(d, (168, 314, 226, 344), 20, 160, (170, 106, 92, 200), 6)
    arc(d, (288, 314, 346, 344), 20, 160, (170, 106, 92, 200), 6)
    # bandaid
    poly(d, [(144, 350), (198, 338), (202, 368), (148, 380)], (252, 205, 152, 255), INK, 10)
    rr(d, (164, 344, 180, 368), 4, (238, 180, 120, 255), None)
    # mouth exhausted
    mouth(d, 268, 366, 46, "frown", fill=(96, 42, 46, 255), outline=(68, 28, 36, 255), lw=10)
    ln(d, [(272, 382), (292, 394)], (180, 80, 80, 180), 7)
    # pot helmet (cropped top is fine)
    dome = [(88, 246), (94, 164), (144, 88), (246, 48), (350, 72), (414, 142), (432, 242)]
    blob(d, dome, (172, 186, 212, 255), INK, 24, 8)
    blob(d, [(328, 78), (398, 146), (420, 226), (376, 220), (352, 140)], (108, 122, 152, 200), None)
    blob(d, [(144, 160), (182, 104), (248, 70), (218, 108), (174, 176)], (232, 240, 252, 230), None)
    rr(d, (66, 218, 458, 292), 30, (204, 218, 240, 255), INK, 22)
    rr(d, (92, 236, 434, 258), 10, (242, 247, 254, 170), None)
    for rx in (112, 256, 404):
        ell(d, (rx - 14, 242, rx + 14, 270), (110, 124, 152, 255), INK, 8)
    arc(d, (170, 112, 226, 172), 150, 260, (106, 118, 144, 255), 10)
    ell(d, (238, 134, 296, 192), GOLD, INK, 11)
    sparkle(d, 267, 163, 22, GOLD_LIGHT, None)
    # vignette shine
    img = soft_glow(img, 256, 250, 240, 240, (139, 92, 246), blur=90, alpha=22)
    # rounded mask to keep within frame corners
    mask = Image.new("L", (512, 512), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((10, 10, 502, 502), radius=82, fill=255)
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    out = out.resize((256, 256), Image.LANCZOS)
    out.save(UI / "portrait_janitor.png")


def app_icon():
    img = Image.open(UI / "portrait_janitor.png").convert("RGBA").resize((256, 256), Image.LANCZOS)
    bg = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle((6, 6, 250, 250), radius=54, fill=(70, 42, 124, 255), outline=(27, 18, 38, 255), width=8)
    bg.alpha_composite(img, (0, 0))
    bg.save(UI / "icon.png")


def menu_fallback():
    w, h = 1920, 1080
    img = Image.new("RGBA", (w, h), (16, 12, 30, 255))
    px = img.load()
    for y in range(h):
        for x in range(0, w, 2):
            t = y / h
            col = (int(16 + 20 * (1 - t)), int(10 + 12 * (1 - t)), int(30 + 34 * (1 - t)), 255)
            px[x, y] = col
            if x + 1 < w:
                px[x + 1, y] = col
    img = soft_glow(img, 1480, 280, 420, 300, (139, 92, 246), blur=150, alpha=100)
    img = soft_glow(img, 520, 820, 420, 260, (245, 158, 11), blur=150, alpha=70)
    d = dctx(img)
    for i in range(18):
        x = 980 + i * 52
        y = 760 + int(40 * math.sin(i * 0.7))
        rr(d, (x, y, x + 38, 1080), 8, (24 + (i % 3) * 6, 18 + (i % 4) * 4, 44 + (i % 3) * 10, 255), None)
    img.convert("RGB").save(UI / "menu_bg.png")


def build():
    icon_spin()
    icon_bucket()
    icon_soap()
    icon_mop()
    icon_coin()
    icon_heart()
    icon_xp()
    icon_dirt()
    icon_viewers()
    icon_skull()
    icon_chat()
    icon_clock()
    icon_boot()
    icon_shield()
    icon_magnet()
    icon_star()
    icon_xp_gain()
    icon_lock()
    icon_check()
    icon_arrow()
    icon_fire()
    portrait()
    app_icon()
    menu_fallback()
    paths = sorted(UI.glob("icon_*.png"))
    contact_sheet(paths, ROOT / "artifacts" / "contact_icons.png", cols=7, cell=190)
    print("UI icons, portrait, app icon generated.")


if __name__ == "__main__":
    build()
