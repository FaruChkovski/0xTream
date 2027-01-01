#!/usr/bin/env python3
"""True 3D sculpted scene definitions for the sprite-stacked 0xTREAM props.

Coordinate system: +X right, +Y up, +Z front (towards the front camera).
Every prop is built from many overlapping rounded 3D solids so the four
orthographic views (Top / Side / Front / Back) and the ~50 degree preview show
real volume, recesses, thickness, overhangs and profile - not flat slabs.
"""
from __future__ import annotations

import math

import numpy as np

from prop3d import GOLD, INK, PURPLE, Scene, arch_verts, rot_matrix, star_verts

_UNIT_X = np.array([1.0, 0.0, 0.0])
_UNIT_Y = np.array([0.0, 1.0, 0.0])


def _common_accents(scene: Scene):
    scene.mat("gold", "#F59E0B", "#FDE047", "#B4640A")
    scene.mat("gold_light", "#FDE047", "#FFF3A8", "#F59E0B")
    scene.mat("gold_dark", "#B4640A", "#F59E0B", "#7A3F06")
    scene.mat("purple", "#8B5CF6", "#C4B5FD", "#5B2EA8")
    scene.mat("purple_deep", "#5B2EA8", "#8B5CF6", "#3B1D73")
    scene.mat("ink", "#1B1226", "#2A1E3A", "#120B1C")


def make_barrel() -> Scene:
    s = Scene("prop_barrel")
    _common_accents(s)
    s.mat("wood", "#8E5C34", "#AA7242", "#5E3A24")
    s.mat("wood_light", "#AA7242", "#C68E58", "#7A4A28")
    s.mat("wood_dark", "#5E3A24", "#7A4C2E", "#45281A")
    s.mat("wood_deep", "#684028", "#8A5A35", "#4A2C1C")
    s.mat("steel", "#9CA6BA", "#C6CEDC", "#6D768A")
    s.mat("steel_dark", "#6D768A", "#9CA6BA", "#4B5468")

    # bulging staved oak body
    s.ell((0, 0.50, 0), (0.37, 0.44, 0.37), "wood", group="body")
    s.cyl((0, 0.47, 0), 0.315, 0.44, "wood", group="body")

    # raised top rim and recessed dark lid (true top-view depth)
    s.torus((0, 0.93, 0), 0.295, 0.048, "wood_light", group="rim")
    s.cyl((0, 0.90, 0), 0.278, 0.022, "wood_deep", group="lid")
    s.torus((0, 0.925, 0), 0.235, 0.016, "wood_dark", group="lid_ring")

    # iron hoops (thick bands wrapping the belly)
    s.cyl((0, 0.30, 0), 0.356, 0.045, "steel", group="hoop_low")
    s.cyl((0, 0.70, 0), 0.342, 0.043, "steel", group="hoop_high")

    # vertical plank seams around the barrel (dark inset strips)
    for i, ang in enumerate((-150, -90, -30, 30, 90, 150)):
        a = math.radians(ang)
        r = 0.342
        s.box(
            (math.sin(a) * r, 0.50, math.cos(a) * r),
            (0.011, 0.12, 0.022),
            "wood_dark",
            radius=0.006,
            rot=(0, ang, 0),
            group="body",
        )

    # front gold-rimmed purple bung with gold star sparkle
    s.torus((0, 0.50, 0.372), 0.076, 0.024, "gold", rot=(90, 0, 0), group="bung_ring")
    s.cyl((0, 0.50, 0.382), 0.056, 0.020, "purple", rot=(90, 0, 0), group="bung_disc")
    s.star((0, 0.50, 0.408), 0.056, 0.019, 0.012, "gold_light", points=4, phase=math.pi / 2, group="bung_star")

    # small gold rim studs
    for ang in (-135, -45, 45, 135):
        a = math.radians(ang)
        s.ell((math.sin(a) * 0.34, 0.93, math.cos(a) * 0.34), (0.020, 0.020, 0.020), "gold", group="stud")
    return s


def make_cauldron() -> Scene:
    s = Scene("prop_cauldron")
    _common_accents(s)
    s.mat("pot", "#3B3550", "#514A6E", "#28233A")
    s.mat("pot_dark", "#2C2640", "#3B3550", "#1E1A2C")
    s.mat("rim", "#565070", "#716A92", "#3B3550")
    s.mat("rim_light", "#716A92", "#8F88AE", "#565070")
    s.mat("brew", "#97EB63", "#C4FF8E", "#5FA83C")
    s.mat("brew_light", "#C4FF8E", "#E4FFB8", "#8ED65A")
    s.mat("gas", "#DDF6BD", "#F4FFE0", "#A9D683")
    s.mat("bone", "#EBDEBE", "#FFF6DC", "#C7B58E")

    # deep round belly
    s.ell((0, 0.52, 0), (0.56, 0.46, 0.56), "pot", group="belly")

    # thick double rim around the mouth
    s.cyl((0, 0.915, 0), 0.52, 0.085, "rim", group="rim")
    s.torus((0, 0.975, 0), 0.50, 0.055, "rim_light", group="rim_top")

    # glowing brew surface, recessed inside the rim
    s.cyl((0, 1.01, 0), 0.432, 0.016, "brew", group="brew")
    s.torus((0, 1.025, 0), 0.235, 0.032, "brew_light", group="brew_ring")
    s.ell((0.14, 1.03, 0.10), (0.085, 0.03, 0.085), "brew_light", group="brew_bubble")
    s.ell((-0.15, 1.03, -0.07), (0.06, 0.028, 0.06), "brew_light", group="brew_bubble2")

    # floating bubbles — reduced from five to two (iter-03: fewer bubbles)
    bubbles = [
        ("bubble_big", (-0.04, 1.27, 0.16), 0.105),
        ("bubble_small", (0.30, 1.16, 0.18), 0.068),
    ]
    for name, (bx, by, bz), br in bubbles:
        s.ell((bx, by, bz), (br, br, br), "brew", group=name)
        s.ell(
            (bx - br * 0.18, by + br * 0.32, bz + br * 0.78),
            (br * 0.38, br * 0.30, br * 0.20),
            "brew_light",
            group=name,
        )

    # pale alchemical gas: three curling vapor wisps rising out of the brew,
    # each one a continuous chain of overlapping puffs (one silhouette per wisp)
    gas_wisps = {
        "gas_curl_l": [
            (-0.20, 1.06, 0.02, 0.060, 0.055, 0.055),
            (-0.27, 1.14, 0.03, 0.070, 0.062, 0.062),
            (-0.33, 1.24, 0.02, 0.085, 0.070, 0.070),
            (-0.36, 1.35, 0.01, 0.095, 0.075, 0.075),
            (-0.32, 1.44, 0.00, 0.075, 0.060, 0.060),
        ],
        "gas_curl_c": [
            (0.04, 1.06, -0.02, 0.055, 0.055, 0.055),
            (0.08, 1.13, -0.03, 0.060, 0.060, 0.060),
            (0.01, 1.215, -0.04, 0.075, 0.070, 0.070),
            (0.07, 1.31, -0.04, 0.090, 0.080, 0.080),
            (0.04, 1.40, -0.03, 0.080, 0.070, 0.070),
            (0.10, 1.47, -0.03, 0.060, 0.055, 0.055),
        ],
        "gas_curl_r": [
            (0.22, 1.05, 0.06, 0.050, 0.045, 0.045),
            (0.29, 1.12, 0.06, 0.060, 0.055, 0.055),
            (0.35, 1.20, 0.05, 0.070, 0.060, 0.060),
            (0.32, 1.29, 0.04, 0.065, 0.060, 0.060),
        ],
    }
    for wisp_name, puffs in gas_wisps.items():
        for gi, (gx, gy, gz, grx, gry, grz) in enumerate(puffs):
            s.ell((gx, gy, gz), (grx, gry, grz), "gas", group=f"{wisp_name}_{0 if gi < 2 else 1}")
    # two small detached vapor puffs drifting off the rim
    s.ell((0.46, 1.36, 0.0), (0.055, 0.050, 0.050), "gas", group="gas_puff_r")
    s.ell((-0.45, 1.31, 0.0), (0.045, 0.042, 0.042), "gas", group="gas_puff_l")

    # gold belt ring + purple gem set in gold
    s.torus((0, 0.70, 0), 0.512, 0.028, "gold", group="gold_band")
    s.ell((0, 0.715, 0.512), (0.075, 0.085, 0.05), "purple", group="gem")
    s.torus((0, 0.715, 0.515), 0.078, 0.022, "gold", rot=(90, 0, 0), group="gem_set")

    # gold studs on the rim
    for i, ang in enumerate((-135, -45, 45, 135)):
        a = math.radians(ang)
        s.ell((math.sin(a) * 0.50, 0.985, math.cos(a) * 0.50), (0.036, 0.036, 0.036), "gold", group=f"stud_{i}")

    # skull emblem on the front (below the gem)
    s.ell((0, 0.44, 0.52), (0.17, 0.17, 0.08), "bone", group="skull")
    s.box((0, 0.295, 0.54), (0.10, 0.07, 0.055), "bone", radius=0.035, group="skull_jaw")
    for sx in (-0.068, 0.068):
        s.ell((sx, 0.458, 0.592), (0.046, 0.055, 0.03), "pot_dark", group=f"skull_eye_{sx}")
    s.ell((0, 0.372, 0.598), (0.026, 0.032, 0.02), "pot_dark", group="skull_nose")
    for tx in (-0.056, 0.0, 0.056):
        s.box((tx, 0.282, 0.598), (0.009, 0.036, 0.02), "pot_dark", radius=0.004, group=f"skull_tooth_{tx}")

    # three chunky legs with gold hooves
    for name, (lx, lz) in (("leg_fl", (-0.34, 0.32)), ("leg_fr", (0.34, 0.32)), ("leg_back", (0.0, -0.38))):
        s.cyl((lx, 0.12, lz), 0.085, 0.135, "pot_dark", group=name)
        s.cyl((lx, 0.045, lz), 0.10, 0.03, "gold", group=name + "_hoof")
    return s


def make_anvil() -> Scene:
    s = Scene("prop_anvil")
    _common_accents(s)
    s.mat("steel", "#55506B", "#7C7698", "#383348")
    s.mat("steel_light", "#7C7698", "#A29BC0", "#55506B")
    s.mat("steel_dark", "#383348", "#55506B", "#252134")
    s.mat("steel_deep", "#252134", "#383348", "#16131F")

    # stepped plinth base
    s.box((0, 0.09, 0), (0.40, 0.09, 0.24), "steel_dark", radius=0.04, group="base")
    s.box((0, 0.215, 0), (0.36, 0.05, 0.215), "steel", radius=0.03, group="base_step")
    s.box((0, 0.172, 0), (0.375, 0.018, 0.225), "gold", radius=0.01, group="base_trim")

    # waisted neck
    s.box((0, 0.415, 0), (0.19, 0.15, 0.14), "steel", radius=0.05, group="waist")

    # rune plaques with gold stars front and back
    for zs in (1, -1):
        s.box((0, 0.415, 0.145 * zs), (0.135, 0.105, 0.035), "purple_deep", radius=0.025, group=f"rune_plate_{zs}")
        s.star((0, 0.415, 0.185 * zs), 0.085, 0.034, 0.018, "gold_light", points=4, phase=math.pi / 2, group=f"rune_star_{zs}")

    # purple side gems with gold bezels
    for xs in (1, -1):
        s.cyl((0.20 * xs, 0.415, 0), 0.075, 0.028, "purple", rot=(0, 0, 90), group=f"side_gem_{xs}")
        s.torus((0.208 * xs, 0.415, 0), 0.078, 0.022, "gold", rot=(0, 0, 90), group=f"side_ring_{xs}")

    # main face block + raised polished top plate
    s.box((0, 0.66, 0), (0.42, 0.095, 0.24), "steel", radius=0.035, group="face_block")
    s.box((0, 0.77, 0), (0.415, 0.028, 0.235), "steel_light", radius=0.018, group="top_plate")
    s.box((0, 0.66, 0.235), (0.415, 0.032, 0.018), "gold", radius=0.008, group="face_gold_front")
    s.box((0, 0.66, -0.235), (0.415, 0.032, 0.018), "gold", radius=0.008, group="face_gold_back")

    # curved horn pointing +X with gold collar
    s.cone((0.60, 0.695, 0), 0.12, 0.028, 0.18, "steel", rot=(0, 0, -90), group="horn")
    s.torus((0.455, 0.695, 0), 0.108, 0.026, "gold", rot=(0, 0, 90), group="horn_ring")
    # heel at the back
    s.box((-0.47, 0.69, 0), (0.085, 0.075, 0.19), "steel", radius=0.045, group="heel")

    # inlaid gold star + purple gem on the top face
    s.star((0.02, 0.80, 0.0), 0.155, 0.058, 0.016, "gold_light", points=4, phase=math.pi / 2, rot=(90, 0, 0), group="top_star")
    s.ell((0.02, 0.812, 0.0), (0.045, 0.022, 0.045), "purple", group="top_gem")
    return s


def _book_row(s, prefix, base_y, widths, heights, mats, gap=0.012, star_col=None):
    total = sum(widths) + gap * (len(widths) - 1)
    x = -total / 2
    z = 0.055
    depth = 0.15
    for i, (w, h, mat) in enumerate(zip(widths, heights, mats)):
        cx = x + w / 2
        g = f"{prefix}_book_{i}"
        s.box((cx, base_y + h / 2, z), (w / 2, h / 2, depth), mat, radius=0.018, group=g)
        for b, frac in enumerate((0.42, 0.78)):
            s.box(
                (cx, base_y + h * frac, z + depth + 0.004),
                (w / 2 + 0.004, 0.017, 0.014),
                "gold",
                radius=0.006,
                group=g,
            )
        if star_col is not None and i == star_col:
            s.star((cx, base_y + h * 0.21, z + depth + 0.02), 0.05, 0.019, 0.014, "gold_light", points=4, phase=math.pi / 2, group=g)
        x += w + gap


def make_bookshelf() -> Scene:
    s = Scene("prop_bookshelf")
    _common_accents(s)
    s.mat("wood", "#5C3A28", "#7A5036", "#3F271B")
    s.mat("wood_light", "#7A5036", "#99694A", "#5A3826")
    s.mat("wood_dark", "#3F271B", "#573623", "#2B1A12")
    s.mat("wood_deep", "#2C1E2A", "#3C2A38", "#1E141F")
    s.mat("book_gold", "#CEA04A", "#EBC46C", "#96712E")
    s.mat("book_blue", "#4878AE", "#6EA4DC", "#2E5280")
    s.mat("book_green", "#689670", "#8CBE94", "#466A4C")
    s.mat("book_red", "#A63A48", "#CE5666", "#752430")
    s.mat("book_orange", "#BE7048", "#E29066", "#8A4A2A")
    s.mat("book_purple", "#8A5AAE", "#B284D8", "#5E3880")

    # carcass: sides, plinth, feet, back, shelves, cornice
    s.box((-0.565, 0.905, 0), (0.065, 0.80, 0.22), "wood", radius=0.03, group="side_l")
    s.box((0.565, 0.905, 0), (0.065, 0.80, 0.22), "wood", radius=0.03, group="side_r")
    s.box((0, 0.17, 0), (0.62, 0.085, 0.25), "wood", radius=0.04, group="plinth")
    s.box((-0.44, 0.0425, 0), (0.14, 0.0425, 0.23), "wood_dark", radius=0.02, group="foot_l")
    s.box((0.44, 0.0425, 0), (0.14, 0.0425, 0.23), "wood_dark", radius=0.02, group="foot_r")
    s.box((0, 0.93, -0.17), (0.50, 0.675, 0.05), "wood_deep", radius=0.02, group="back_panel")
    s.box((0, 0.70, 0), (0.50, 0.045, 0.20), "wood_light", radius=0.025, group="shelf_1")
    s.box((0, 1.12, 0), (0.50, 0.045, 0.20), "wood_light", radius=0.025, group="shelf_2")
    s.box((0, 1.665, 0), (0.65, 0.06, 0.27), "wood_light", radius=0.04, group="cornice")

    # ornate archive crest on top: gold plinth, gothic arch tablet with a purple
    # inlay + gold star, flanked by gold scroll volutes and topped by a star finial
    s.box((0, 1.746, 0), (0.255, 0.021, 0.12), "gold", radius=0.013, group="crest_plinth")
    s.extrude((0, 1.764, 0), arch_verts(0.30, 0.19, shoulder=0.11, steps=8), 0.055, "gold", group="crest_arch")
    s.extrude((0, 1.786, 0.046), arch_verts(0.205, 0.135, shoulder=0.08, steps=8), 0.018, "purple", group="crest_inlay")
    s.star((0, 1.848, 0.068), 0.062, 0.026, 0.014, "gold_light", points=4, phase=math.pi / 2, group="crest_star")
    s.star((0, 1.978, 0), 0.068, 0.028, 0.026, "gold", points=4, phase=math.pi / 2, group="crest_finial")
    for suffix, xs in (("l", -0.205), ("r", 0.205)):
        s.torus((xs, 1.80, 0), 0.052, 0.022, "gold", rot=(90, 0, 0), group=f"crest_volute_{suffix}")
        s.ell((xs, 1.80, 0), (0.026, 0.026, 0.02), "purple", group=f"crest_volute_gem_{suffix}")
    for suffix, xs in (("l", -0.255), ("r", 0.255)):
        s.ell((xs, 1.788, 0), (0.026, 0.026, 0.026), "gold", group=f"crest_ball_{suffix}")
    for xs in (-0.55, 0.55):
        s.ell((xs, 1.735, 0.2), (0.034, 0.034, 0.034), "gold", group=f"stud_{xs}")

    # three rows of chunky books with flat gold spine bands
    _book_row(s, "r0", 0.255, [0.145, 0.135, 0.155, 0.14, 0.15, 0.135],
              [0.33, 0.27, 0.36, 0.26, 0.31, 0.29],
              ["book_gold", "book_green", "book_red", "book_orange", "book_blue", "book_gold"])
    _book_row(s, "r1", 0.745, [0.14, 0.15, 0.13, 0.155, 0.14, 0.145],
              [0.27, 0.23, 0.29, 0.30, 0.24, 0.26],
              ["book_blue", "book_purple", "book_gold", "book_blue", "book_orange", "book_green"])
    _book_row(s, "r2", 1.165, [0.145, 0.135, 0.155, 0.14, 0.15, 0.135],
              [0.35, 0.29, 0.38, 0.30, 0.26, 0.34],
              ["purple", "book_gold", "book_blue", "book_red", "book_green", "book_orange"], star_col=0)
    return s


def make_chest() -> Scene:
    s = Scene("prop_treasure_chest")
    _common_accents(s)
    s.mat("wood", "#8E5C34", "#AA7242", "#5E3A24")
    s.mat("wood_dark", "#684028", "#8A5A35", "#45281A")

    # body box with purple painted panels
    s.box((0, 0.30, 0), (0.50, 0.26, 0.32), "wood", radius=0.06, group="body")
    for name, (fx, fz) in (("foot_fl", (-0.40, 0.24)), ("foot_fr", (0.40, 0.24)), ("foot_bl", (-0.40, -0.24)), ("foot_br", (0.40, -0.24))):
        s.box((fx, 0.0425, fz), (0.10, 0.0425, 0.08), "gold", radius=0.025, group=name)
    s.box((0, 0.30, 0.305), (0.35, 0.165, 0.035), "purple", radius=0.04, group="front_panel")
    s.box((0, 0.30, -0.305), (0.35, 0.165, 0.035), "purple", radius=0.04, group="back_panel")
    for xs in (-0.505, 0.505):
        s.box((xs, 0.30, 0), (0.028, 0.165, 0.22), "purple", radius=0.03, group=f"side_panel_{xs}")
    for i, (sx, sy) in enumerate(((-0.40, 0.16), (0.40, 0.16), (-0.40, 0.44), (0.40, 0.44))):
        s.ell((sx, sy, 0.325), (0.04, 0.04, 0.032), "gold", group=f"stud_{i}")

    # thick gold lip band between body and lid
    s.box((0, 0.56, 0), (0.525, 0.045, 0.345), "gold", radius=0.03, group="lip_band")

    # barrel-vault lid (true curved top) with four gold hoops
    s.cyl((0, 0.60, 0), 0.30, 0.50, "wood", rot=(0, 0, 90), group="lid")
    for name, x in (("lid_hoop_l", -0.44), ("lid_hoop_r", 0.44)):
        s.torus((x, 0.60, 0), 0.275, 0.035, "gold", rot=(0, 0, 90), group=name)
    for name, x in (("lid_strap_l", -0.22), ("lid_strap_r", 0.22)):
        s.torus((x, 0.60, 0), 0.295, 0.036, "gold", rot=(0, 0, 90), group=name)

    # gold star badge + purple gem on the lid front (flat inlay)
    s.star((0, 0.75, 0.265), 0.10, 0.04, 0.03, "gold_light", points=4, phase=math.pi / 2, group="lid_badge")
    s.ell((0, 0.75, 0.30), (0.032, 0.038, 0.02), "purple", group="lid_badge")

    # big lock plate with purple inlay and keyhole (single outlined plate)
    s.box((0, 0.50, 0.35), (0.145, 0.145, 0.045), "gold", radius=0.035, group="lock_plate")
    s.box((0, 0.50, 0.386), (0.098, 0.10, 0.028), "purple", radius=0.025, group="lock_plate")
    s.ell((0, 0.53, 0.404), (0.03, 0.03, 0.016), "ink", group="lock_plate")
    s.box((0, 0.472, 0.404), (0.015, 0.048, 0.014), "ink", radius=0.008, group="lock_plate")

    # side carrying handles
    for name, xs in (("handle_l", -0.545), ("handle_r", 0.545)):
        s.torus((xs, 0.40, 0), 0.09, 0.025, "gold", rot=(0, 0, 90), group=name)
    return s


def make_throne() -> Scene:
    s = Scene("prop_ceo_throne")
    _common_accents(s)
    s.mat("red", "#B03648", "#D05062", "#8E283A")
    s.mat("red_dark", "#8E283A", "#B03648", "#6E1E2C")
    s.mat("red_deep", "#7A2434", "#9C2E40", "#58182A")
    s.mat("cushion", "#C23C50", "#E2647A", "#8E283A")
    s.mat("wood", "#543426", "#6E4632", "#3B2318")
    s.mat("wood_light", "#6E4632", "#8C5C42", "#4A2E1E")

    # stepped wooden base with gold + purple front inlays
    s.box((0, 0.09, 0), (0.54, 0.09, 0.36), "wood", radius=0.04, group="base")
    s.box((0, 0.225, 0.02), (0.48, 0.048, 0.33), "wood_light", radius=0.03, group="base_step")
    s.box((0, 0.11, 0.36), (0.15, 0.05, 0.022), "purple", radius=0.012, group="base_purple")
    for name, xs in (("base_gold_l", -0.36), ("base_gold_r", 0.36)):
        s.box((xs, 0.11, 0.362), (0.08, 0.052, 0.022), "gold", radius=0.012, group=name)

    # seat block, wooden apron, front rail and recessed cushion
    s.box((0, 0.43, 0.05), (0.40, 0.16, 0.30), "red_dark", radius=0.07, group="seat_block")
    s.box((0, 0.325, 0.352), (0.32, 0.045, 0.03), "wood_light", radius=0.015, group="apron")
    for name, xs in (("apron_gold_l", -0.25), ("apron_gold_r", 0.25)):
        s.box((xs, 0.325, 0.378), (0.052, 0.038, 0.02), "gold", radius=0.01, group=name)
    s.box((0, 0.565, 0.36), (0.385, 0.045, 0.045), "red_dark", radius=0.028, group="seat_rail")
    s.box((0, 0.60, 0.07), (0.34, 0.055, 0.245), "cushion", radius=0.05, group="cushion")
    for i, (tx, tz) in enumerate(((-0.15, 0.17), (0.15, 0.17), (-0.15, -0.06), (0.15, -0.06))):
        s.ell((tx, 0.656, tz), (0.028, 0.024, 0.028), "gold", group="cushion")

    # thick armrests with gold pads and purple outer inlays
    for suffix, xs in (("l", -0.48), ("r", 0.48)):
        s.box((xs, 0.535, 0.11), (0.095, 0.245, 0.26), "red_dark", radius=0.06, group=f"arm_{suffix}")
        s.ell((xs, 0.79, 0.17), (0.105, 0.05, 0.145), "gold", group=f"arm_pad_{suffix}")
        s.box((xs * 1.2, 0.53, 0.11), (0.018, 0.14, 0.17), "purple", radius=0.02, group=f"arm_inlay_{suffix}")

    # tall outer gothic back slab + sculpted shoulders (extruded pointed arch = real depth)
    s.extrude((0, 0.62, -0.22), arch_verts(0.82, 1.30, shoulder=0.78, steps=10), 0.085, "red_dark", group="back_outer")
    for suffix, xs in (("l", -0.30), ("r", 0.30)):
        s.ell((xs, 1.53, -0.21), (0.135, 0.16, 0.10), "red_dark", group=f"shoulder_{suffix}")

    # raised inner gothic backrest panel (thin extruded pointed arch, clears the emblem)
    s.extrude((0, 0.90, -0.105), arch_verts(0.50, 0.72, shoulder=0.42, steps=10), 0.045, "red", group="back_inner")

    # gold + purple rosette emblem on the backrest (single outlined emblem)
    s.torus((0, 1.30, -0.048), 0.148, 0.035, "gold", rot=(90, 0, 0), group="emblem")
    s.cyl((0, 1.30, -0.038), 0.112, 0.032, "purple", rot=(90, 0, 0), group="emblem")
    s.star((0, 1.30, 0.01), 0.10, 0.039, 0.022, "gold_light", points=4, phase=math.pi / 2, group="emblem")

    # crown stars: center finial on spire front + two shoulder stars
    s.star((0, 2.02, -0.15), 0.14, 0.055, 0.055, "gold", points=4, phase=math.pi / 2, group="crown_star")
    for suffix, xs in (("l", -0.34), ("r", 0.34)):
        s.star((xs, 1.62, -0.155), 0.105, 0.042, 0.045, "gold", points=4, phase=math.pi / 2, group=f"shoulder_star_{suffix}")

    # rear purple panel + gold star (for the Back view)
    s.box((0, 1.20, -0.31), (0.23, 0.40, 0.03), "purple_deep", radius=0.03, group="back_panel_rear")
    s.star((0, 1.30, -0.355), 0.10, 0.04, 0.02, "gold", points=4, phase=math.pi / 2, group="back_star")
    return s


def _bead_curve(s: Scene, pts, radius: float, mat: str, group: str, step: float = 0.045) -> None:
    """Lay a smooth tube along a polyline as a chain of overlapping spheres."""
    for (x0, y0, z0), (x1, y1, z1) in zip(pts, pts[1:]):
        dist = math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2)
        n = max(1, int(math.ceil(dist / step)))
        for i in range(n):
            t = i / n
            s.ell(
                (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t),
                (radius, radius, radius),
                mat,
                group=group,
            )
    xe, ye, ze = pts[-1]
    s.ell((xe, ye, ze), (radius, radius, radius), mat, group=group)


def make_alembic() -> Scene:
    s = Scene("prop_alembic")
    _common_accents(s)
    s.mat("wood", "#8E5C34", "#AA7242", "#5E3A24")
    s.mat("wood_light", "#AA7242", "#C68E58", "#7A4A28")
    s.mat("steel", "#9CA6BA", "#C6CEDC", "#6D768A")
    s.mat("steel_dark", "#6D768A", "#9CA6BA", "#4B5468")
    s.mat("glass", "#A9D6C0", "#D6F3E3", "#74A893")
    s.mat("glass_light", "#CFEFE0", "#F0FFF7", "#9CC9B5")
    s.mat("potion", "#7BD64A", "#B4F57E", "#4A9A2C")
    s.mat("potion_light", "#C4FF8E", "#E9FFC9", "#8ED65A")
    s.mat("potion_dark", "#5FA83C", "#8BD15F", "#3F7A26")
    s.mat("lilac", "#C4B5FD", "#E3D8FF", "#9A7BE0")

    # stepped wooden stand base with gold trim and feet
    s.box((0, 0.09, 0), (0.56, 0.09, 0.28), "wood", radius=0.05, group="base")
    s.box((0, 0.205, 0), (0.50, 0.035, 0.23), "wood_light", radius=0.03, group="base_step")
    s.box((0, 0.09, 0.283), (0.34, 0.04, 0.015), "gold", radius=0.012, group="base_trim")
    for i, (fx, fz) in enumerate(((-0.48, 0.20), (0.48, 0.20), (-0.48, -0.20), (0.48, -0.20))):
        s.ell((fx, 0.055, fz), (0.06, 0.052, 0.06), "gold", group=f"foot_{i}")

    # retort stand post (stacked segments keep the AABB tight for slicing)
    for i in range(4):
        s.cyl((-0.40, 0.30 + i * 0.24, 0.0), 0.038, 0.125, "steel", group="post")
    s.cyl((-0.40, 0.255, 0.0), 0.085, 0.035, "steel_dark", group="post_foot")
    s.torus((-0.40, 0.305, 0.0), 0.065, 0.022, "gold", group="post_ring")
    s.ell((-0.40, 1.145, 0.0), (0.065, 0.065, 0.065), "gold", group="post_cap")
    s.box((-0.17, 1.02, -0.01), (0.24, 0.032, 0.032), "steel_dark", radius=0.018, group="arm")
    s.torus((0.06, 1.02, 0.02), 0.108, 0.03, "gold", group="clamp")

    # big round boiling flask with glowing green potion
    s.ell((0.06, 0.54, 0.02), (0.30, 0.30, 0.30), "potion", group="flask_big")
    s.torus((0.06, 0.46, 0.298), 0.115, 0.028, "potion_dark", rot=(90, 0, 0), group="brew_swirl")
    s.ell((-0.05, 0.68, 0.245), (0.085, 0.115, 0.055), "potion_light", rot=(0, 0, 25), group="flask_sheen")
    s.cyl((0.06, 0.95, 0.02), 0.10, 0.13, "glass", group="flask_neck")
    s.torus((0.06, 0.85, 0.02), 0.105, 0.032, "gold", group="flask_collar")
    s.torus((0.06, 1.08, 0.02), 0.112, 0.026, "glass_light", group="flask_lip")
    s.cyl((0.06, 1.086, 0.02), 0.072, 0.008, "ink", group="flask_mouth")

    # small purple flask clamped in front-left
    s.ell((-0.20, 0.93, 0.20), (0.14, 0.14, 0.13), "purple", group="flask_small")
    s.cyl((-0.20, 1.10, 0.20), 0.048, 0.085, "purple_deep", group="flask_small_neck")
    s.torus((-0.20, 1.19, 0.20), 0.058, 0.02, "gold", group="flask_small_lip")
    s.ell((-0.24, 0.96, 0.30), (0.05, 0.062, 0.03), "lilac", rot=(0, 0, 20), group="flask_small_sheen")
    s.ell((-0.15, 0.885, 0.316), (0.026, 0.026, 0.02), "purple_deep", group="flask_small_bubble_a")
    s.ell((-0.245, 0.865, 0.308), (0.02, 0.02, 0.018), "purple_deep", group="flask_small_bubble_b")

    # curved glass delivery tube with a 3-ring condenser and gold drip collar
    arc_pts = [
        (0.06, 1.11, 0.02), (0.06, 1.30, 0.02), (0.13, 1.385, 0.02),
        (0.29, 1.385, 0.02), (0.41, 1.30, 0.02), (0.46, 1.14, 0.02),
        (0.46, 0.52, 0.02),
    ]
    _bead_curve(s, arc_pts, 0.042, "glass", group="delivery_tube", step=0.048)
    for gi, gy in enumerate((1.01, 0.89, 0.77)):
        s.torus((0.46, gy, 0.02), 0.082, 0.036, "glass_light", group=f"condenser_{gi}")
    s.torus((0.46, 0.52, 0.02), 0.058, 0.028, "gold", group="drip_collar")
    s.ell((0.46, 0.475, 0.02), (0.032, 0.04, 0.032), "potion_light", group="drip_drop")

    # small catch vial on the base
    s.cyl((0.46, 0.34, 0.02), 0.075, 0.10, "potion", group="catch_vial")
    s.torus((0.46, 0.25, 0.02), 0.078, 0.024, "gold", group="catch_base")
    s.torus((0.46, 0.44, 0.02), 0.075, 0.026, "glass_light", group="catch_lip")
    s.ell((0.438, 0.36, 0.082), (0.024, 0.05, 0.018), "potion_light", group="catch_sheen")

    # rising bubbles and a gold sparkle
    bubbles = [
        ("bubble_a", (0.06, 1.23, 0.02), 0.065, "potion_light"),
        ("bubble_b", (0.14, 1.36, 0.0), 0.045, "potion_light"),
        ("bubble_c", (-0.02, 1.41, 0.04), 0.032, "potion_light"),
        ("bubble_d", (0.24, 1.25, 0.10), 0.036, "potion"),
        ("bubble_e", (0.31, 1.37, 0.02), 0.022, "potion_light"),
    ]
    for name, (bx, by, bz), br, mat in bubbles:
        s.ell((bx, by, bz), (br, br, br), mat, group=name)
    s.star((0.35, 1.20, 0.12), 0.06, 0.024, 0.012, "gold_light", points=4, phase=math.pi / 2, group="sparkle")
    return s


def make_banner() -> Scene:
    s = Scene("prop_banner")
    _common_accents(s)
    s.mat("cloth", "#8B5CF6", "#A78BFA", "#6D3FD4")
    s.mat("cloth_dark", "#5B2EA8", "#7C4CD0", "#3B1D73")
    s.mat("rod", "#B4640A", "#D98A1E", "#7A3F06")

    # hanging rod with gold finials and collar rings
    s.cyl((0, 1.80, 0), 0.045, 0.40, "rod", rot=(0, 0, 90), group="rod")
    for suffix, xs in (("l", -0.46), ("r", 0.46)):
        s.ell((xs, 1.80, 0), (0.075, 0.075, 0.075), "gold", group=f"finial_{suffix}")
    for suffix, xs in (("l", -0.37), ("r", 0.37)):
        s.torus((xs, 1.80, 0), 0.06, 0.02, "gold_light", rot=(0, 0, 90), group=f"rod_collar_{suffix}")
    for suffix, xs in (("l", -0.22), ("r", 0.22)):
        s.torus((xs, 1.80, 0), 0.075, 0.022, "gold", rot=(0, 0, 90), group=f"hanger_{suffix}")

    # gold outer swallowtail silhouette (reads as the gold border frame)
    outer_cy = 0.945
    outer = [(-0.40, 1.79 - outer_cy), (0.40, 1.79 - outer_cy), (0.40, 0.10 - outer_cy),
             (0.0, 0.36 - outer_cy), (-0.40, 0.10 - outer_cy)]
    s.extrude((0, outer_cy, 0.02), outer, 0.03, "gold", group="border_gold")

    # purple cloth drape inset over the gold frame
    cloth_cy = 0.975
    cloth = [(-0.345, 1.765 - cloth_cy), (0.345, 1.765 - cloth_cy), (0.345, 0.185 - cloth_cy),
             (0.0, 0.425 - cloth_cy), (-0.345, 0.185 - cloth_cy)]
    s.extrude((0, cloth_cy, 0.02), cloth, 0.05, "cloth", group="cloth")
    # wrap-over sleeve at the top around the rod
    s.cyl((0, 1.735, 0.0), 0.06, 0.345, "cloth_dark", rot=(0, 0, 90), group="sleeve")

    # drape folds (raised darker and lighter vertical ribs for real cloth relief)
    s.box((-0.20, 1.02, 0.085), (0.03, 0.60, 0.022), "cloth_dark", radius=0.02, group="fold_l")
    s.box((0.20, 1.02, 0.085), (0.03, 0.60, 0.022), "cloth_dark", radius=0.02, group="fold_r")
    s.box((0.0, 1.03, 0.085), (0.04, 0.60, 0.022), "cloth", radius=0.02, group="fold_c")

    # thin gold inner border line (sides all the way down into the swallowtail V)
    s.box((-0.27, 0.971, 0.085), (0.013, 0.734, 0.014), "gold", radius=0.008, group="inner_trim_l")
    s.box((0.27, 0.971, 0.085), (0.013, 0.734, 0.014), "gold", radius=0.008, group="inner_trim_r")
    s.box((0.0, 1.695, 0.085), (0.275, 0.013, 0.014), "gold", radius=0.008, group="inner_trim_top")
    s.box((-0.135, 0.3265, 0.085), (0.162, 0.014, 0.014), "gold", radius=0.008, rot=(0, 0, 33.5), group="inner_trim_bl")
    s.box((0.135, 0.3265, 0.085), (0.162, 0.014, 0.014), "gold", radius=0.008, rot=(0, 0, -33.5), group="inner_trim_br")

    # circular mop emblem: gold ring, darker disc, crescent, diagonal mop + 3 strands
    s.torus((0, 1.20, 0.115), 0.20, 0.036, "gold", rot=(90, 0, 0), group="emblem_ring")
    s.cyl((0, 1.20, 0.09), 0.165, 0.022, "cloth_dark", rot=(90, 0, 0), group="emblem_disc")
    s.torus((0, 1.20, 0.135), 0.11, 0.03, "gold_light", rot=(90, 0, 0), group="emblem_crescent")
    s.cap((0.05, 1.055, 0.15), 0.03, 0.175, "gold", rot=(0, 0, 22), group="mop_handle")
    s.box((0.115, 0.925, 0.15), (0.055, 0.022, 0.022), "gold_light", radius=0.012, rot=(0, 0, 22), group="mop_collar")
    for suffix, (sx, sy, sz, rx) in (
        ("a", (0.105, 0.835, 0.15, 20)),
        ("b", (0.155, 0.825, 0.15, 10)),
        ("c", (0.205, 0.84, 0.15, -2)),
    ):
        s.box((sx, sy, sz), (0.024, 0.085, 0.02), "gold", radius=0.016, rot=(0, 0, rx), group=f"mop_strand_{suffix}")

    # gold four-point star below the emblem
    s.star((0, 0.66, 0.105), 0.10, 0.035, 0.026, "gold_light", points=4, phase=math.pi / 2, group="star")
    return s


def _bone(s: Scene, center, length: float, radius: float, rz: float, ry: float, mat: str, group: str, shade: str) -> None:
    cx, cy, cz = center
    s.cap(center, radius, length * 0.43, mat, rot=(0, ry, rz), group=group)
    R = rot_matrix(0, ry, rz)
    for end_index, sy in enumerate((-1.0, 1.0)):
        base = R @ (sy * length * 0.46 * _UNIT_Y)
        s.ell(
            (cx + base[0], cy + base[1], cz + base[2]),
            (radius * 1.02, radius * 1.34, radius * 1.02),
            mat,
            rot=(0, ry, rz),
            group=group,
        )
        for bump_index, sx in enumerate((-1.0, 1.0)):
            off = R @ (sy * length * 0.47 * _UNIT_Y + sx * radius * 0.70 * _UNIT_X)
            s.ell(
                (cx + off[0], cy + off[1], cz + off[2]),
                (radius * 0.74, radius * 0.86, radius * 0.74),
                shade,
                rot=(0, ry, rz),
                group=group,
            )


def make_bones() -> Scene:
    s = Scene("prop_bones")
    _common_accents(s)
    s.mat("bone", "#EBDEBE", "#FFF6DC", "#C7B58E")
    s.mat("bone_light", "#FFF6DC", "#FFFDF2", "#E0D2B0")
    s.mat("bone_shade", "#D6C7A2", "#EADDBD", "#AD9C78")
    s.mat("bone_dark", "#B7A680", "#CDBD98", "#8C7C5A")
    s.mat("cyan", "#5BC8E8", "#9BE8FF", "#2A8FB0")

    # back rubble layer for pile depth (visible in Top / Side / Back views)
    s.ell((-0.34, 0.14, -0.20), (0.16, 0.11, 0.15), "bone_shade", group="rubble_l")
    s.ell((0.34, 0.13, -0.18), (0.15, 0.10, 0.14), "bone_dark", group="rubble_r")
    s.ell((0.02, 0.11, -0.26), (0.22, 0.09, 0.14), "bone", group="rubble_mid")
    s.ell((-0.20, 0.10, 0.02), (0.14, 0.08, 0.16), "bone_dark", group="rubble_fl")
    s.ell((0.26, 0.09, 0.04), (0.13, 0.08, 0.15), "bone_shade", group="rubble_fr")

    # crossed long bones (front + back) and a smaller front rib bone
    _bone(s, (-0.05, 0.36, 0.11), 1.12, 0.075, -112.0, 0.0, "bone", "bone_front_a", "bone_shade")
    _bone(s, (0.04, 0.31, -0.07), 1.10, 0.075, -70.0, 0.0, "bone", "bone_back_b", "bone_shade")
    _bone(s, (0.02, 0.15, 0.24), 0.70, 0.052, -96.0, 0.0, "bone_shade", "bone_front_c", "bone_dark")

    # skull (pushed forward so the face reads clearly in the iso view)
    s.ell((0, 0.99, 0.16), (0.29, 0.28, 0.26), "bone", group="cranium")
    s.ell((-0.09, 1.08, 0.365), (0.10, 0.075, 0.045), "bone_light", rot=(0, 0, 28), group="cranium_sheen")
    s.ell((0, 0.755, 0.24), (0.21, 0.17, 0.18), "bone", group="face")
    for suffix, xs in (("l", -0.20), ("r", 0.20)):
        s.ell((xs, 0.84, 0.295), (0.078, 0.06, 0.07), "bone", group=f"cheek_{suffix}")
    s.box((0, 0.615, 0.28), (0.15, 0.078, 0.10), "bone", radius=0.05, group="jaw")
    s.box((0, 0.68, 0.378), (0.115, 0.018, 0.02), "ink", radius=0.008, group="mouth_line")

    # eye sockets with glowing cyan pupils
    for suffix, xs in (("l", -0.115), ("r", 0.115)):
        s.ell((xs, 0.855, 0.395), (0.087, 0.097, 0.045), "ink", group=f"socket_{suffix}")
        s.ell((xs, 0.848, 0.426), (0.048, 0.053, 0.026), "cyan", group=f"eye_{suffix}")
        s.ell((xs + 0.016, 0.866, 0.445), (0.017, 0.019, 0.01), "bone_light", group=f"eye_glint_{suffix}")

    # inverted-triangle nose cavity and three tooth grooves
    nose = [(-0.055, 0.052), (0.055, 0.052), (0.0, -0.055)]
    s.extrude((0, 0.735, 0.40), nose, 0.03, "ink", group="nose")
    for tx in (-0.06, 0.0, 0.06):
        s.box((tx, 0.625, 0.375), (0.012, 0.055, 0.02), "ink", radius=0.006, group=f"tooth_{tx}")
    return s


def make_crate() -> Scene:
    s = Scene("prop_crate")
    _common_accents(s)
    s.mat("wood", "#8E5C34", "#AA7242", "#5E3A24")
    s.mat("wood_light", "#AA7242", "#C68E58", "#7A4A28")
    s.mat("wood_top", "#B07A4A", "#C99160", "#805430")
    s.mat("wood_dark", "#684028", "#8A5A35", "#45281A")
    s.mat("wood_deep", "#4A2C1C", "#633D27", "#321C10")
    s.mat("steel", "#9CA6BA", "#C6CEDC", "#6D768A")

    # main crate body + raised plank seams on all four sides
    s.box((0, 0.46, 0), (0.42, 0.42, 0.42), "wood", radius=0.04, group="body")
    for gy in (0.31, 0.61):
        for gz in (0.422, -0.422):
            s.box((0, gy, gz), (0.40, 0.013, 0.012), "wood_deep", radius=0.006, group="seam_front_back")
        for gx in (0.422, -0.422):
            s.box((gx, gy, 0), (0.012, 0.013, 0.40), "wood_deep", radius=0.006, group="seam_sides")

    # corner posts and top/bottom rails on all four sides
    for sx in (-1, 1):
        for sz in (-1, 1):
            s.box((0.40 * sx, 0.46, 0.40 * sz), (0.055, 0.43, 0.055), "wood_dark", radius=0.022, group=f"corner_{sx}_{sz}")
    for sy in (0.06, 0.86):
        for sz in (-1, 1):
            s.box((0, sy, 0.40 * sz), (0.40, 0.052, 0.045), "wood_dark", radius=0.02, group=f"rail_fb_{sy}_{sz}")
        for sx in (-1, 1):
            s.box((0.40 * sx, sy, 0), (0.045, 0.052, 0.40), "wood_dark", radius=0.02, group=f"rail_lr_{sy}_{sx}")

    # raised lid with dark edge trim and purple corner caps
    s.box((0, 0.895, 0), (0.445, 0.05, 0.445), "wood_top", radius=0.035, group="lid")
    s.box((0, 0.95, 0), (0.36, 0.02, 0.36), "wood_light", radius=0.025, group="lid_inset")
    for sx in (-1, 1):
        for sz in (-1, 1):
            s.box((0.40 * sx, 0.90, 0.40 * sz), (0.07, 0.06, 0.07), "purple", radius=0.02, group=f"lid_corner_{sx}_{sz}")

    # diagonal X braces on front, back, right and left faces
    for gz in (0.437, -0.437):
        for ang in (45, -45):
            s.box((0, 0.46, gz), (0.40, 0.05, 0.026), "wood_light", radius=0.022, rot=(0, 0, ang), group=f"brace_fb_{gz}_{ang}")
    for gx in (0.437, -0.437):
        for ang in (45, -45):
            s.box((gx, 0.46, 0), (0.026, 0.052, 0.40), "wood_light", radius=0.022, rot=(ang, 0, 0), group=f"brace_lr_{gx}_{ang}")

    # silver nails on brace ends, corners and lid
    front_nails = [(-0.34, 0.12), (0.34, 0.12), (-0.34, 0.80), (0.34, 0.80), (-0.16, 0.46), (0.16, 0.46)]
    for i, (nx, ny) in enumerate(front_nails):
        s.ell((nx, ny, 0.466), (0.03, 0.03, 0.022), "steel", group=f"nail_f_{i}")
        s.ell((nx, ny, -0.466), (0.03, 0.03, 0.022), "steel", group=f"nail_b_{i}")
    for i, (nz, ny) in enumerate(front_nails):
        s.ell((0.466, ny, nz), (0.022, 0.03, 0.03), "steel", group=f"nail_r_{i}")
        s.ell((-0.466, ny, nz), (0.022, 0.03, 0.03), "steel", group=f"nail_l_{i}")
    for sx in (-1, 1):
        for sz in (-1, 1):
            s.ell((0.34 * sx, 0.972, 0.34 * sz), (0.028, 0.02, 0.028), "steel", group=f"nail_top_{sx}_{sz}")

    # gold shipping label plate stuck over the right-face braces
    s.box((0.466, 0.60, 0.02), (0.035, 0.12, 0.125), "gold", radius=0.055, group="label_plate")
    s.box((0.492, 0.60, 0.02), (0.02, 0.085, 0.088), "gold_light", radius=0.04, group="label_inner")
    s.star((0.514, 0.60, 0.02), 0.055, 0.023, 0.012, "ink", points=4, phase=math.pi / 2, rot=(0, 90, 0), group="label_star")
    # small purple brand stripe on the front top rail
    s.box((0, 0.86, 0.448), (0.16, 0.028, 0.012), "purple", radius=0.01, group="front_stripe")
    return s


def make_gargoyle() -> Scene:
    s = Scene("prop_gargoyle")
    _common_accents(s)
    s.mat("stone", "#8C90A8", "#B0B4CC", "#6A6E88")
    s.mat("stone_light", "#B0B4CC", "#D2D6EA", "#8C90A8")
    s.mat("stone_dark", "#5D6078", "#787C96", "#444760")
    s.mat("eye", "#F5A623", "#FFD166", "#C97C0A")
    s.mat("eye_light", "#FFE6A8", "#FFF7DC", "#FFD166")
    s.mat("fang", "#E8E2D0", "#FFFDF0", "#BDB59C")
    s.mat("moss", "#5E8C52", "#7CB06A", "#3F6638")
    s.mat("moss_light", "#7CB06A", "#9FD089", "#5E8C52")

    # stepped stone pedestal with purple rune plaque + gold star
    s.box((0, 0.10, 0), (0.50, 0.10, 0.36), "stone_dark", radius=0.05, group="pedestal_base")
    s.box((0, 0.265, 0), (0.42, 0.08, 0.30), "stone", radius=0.04, group="pedestal_mid")
    s.box((0, 0.365, 0), (0.38, 0.035, 0.27), "stone_light", radius=0.03, group="pedestal_top")
    s.box((0, 0.265, 0.305), (0.105, 0.075, 0.025), "purple_deep", radius=0.02, group="plaque")
    s.star((0, 0.265, 0.335), 0.06, 0.026, 0.016, "gold_light", points=4, phase=math.pi / 2, group="plaque_star")
    for suffix, xs in (("l", -0.38), ("r", 0.38)):
        s.ell((xs, 0.10, 0.362), (0.04, 0.04, 0.03), "gold", group=f"pedestal_stud_{suffix}")

    # crouching torso
    s.ell((0, 0.70, 0), (0.36, 0.34, 0.28), "stone", group="torso")
    s.ell((0, 0.82, 0.13), (0.26, 0.20, 0.18), "stone_light", group="chest")
    s.ell((0, 0.55, 0.05), (0.32, 0.19, 0.26), "stone", group="belly")

    # planted front limbs with paws and dark claws
    for suffix, xs in (("l", -0.30), ("r", 0.30)):
        s.ell((xs, 0.55, 0.17), (0.125, 0.20, 0.145), "stone_dark", group=f"leg_{suffix}")
        s.ell((xs, 0.43, 0.24), (0.145, 0.075, 0.17), "stone_light", group=f"paw_{suffix}")
        for ci, cx in enumerate((-0.065, 0.0, 0.065)):
            s.ell((xs + cx, 0.405, 0.375), (0.028, 0.035, 0.035), "stone_dark", group=f"claw_{suffix}_{ci}")

    # folded wings: dark outer extrude, stone main wing, light inner panel + ribs
    wing_main = [(-0.16, -0.28), (0.08, -0.14), (0.23, 0.10), (0.15, 0.36), (-0.04, 0.28), (-0.20, 0.05), (-0.23, -0.14)]
    wing_big = [(x * 1.14, y * 1.10) for (x, y) in wing_main]
    wing_inner = [(x * 0.62, y * 0.62) for (x, y) in wing_main]
    for suffix, side in (("r", 1.0), ("l", -1.0)):
        def mx(verts):
            return [(x * side, y) for (x, y) in verts]
        cx = 0.42 * side
        ry = 18.0 * side
        s.extrude((cx, 0.76, -0.185), mx(wing_big), 0.055, "stone_dark", rot=(0, ry, 0), group=f"wing_back_{suffix}")
        s.extrude((cx, 0.76, -0.11), mx(wing_main), 0.075, "stone", rot=(0, ry, 0), group=f"wing_{suffix}")
        s.extrude((cx + 0.02 * side, 0.78, -0.045), mx(wing_inner), 0.035, "stone_light", rot=(0, ry, 0), group=f"wing_panel_{suffix}")
        s.box((0.44 * side, 0.80, 0.005), (0.022, 0.19, 0.03), "stone_dark", radius=0.015, rot=(0, 0, -24 * side), group=f"wing_rib_{suffix}")

    # curled tail behind for side/back depth
    tail = [((0.26, 0.48, -0.24), 0.09), ((0.36, 0.46, -0.34), 0.078), ((0.47, 0.44, -0.30), 0.068), ((0.53, 0.43, -0.16), 0.06), ((0.50, 0.43, -0.02), 0.052)]
    for i, (tc, tr) in enumerate(tail):
        s.ell(tc, (tr, tr, tr), "stone_dark" if i < 2 else "stone", group=f"tail_{i}")
    s.cone((0.44, 0.44, 0.06), 0.07, 0.012, 0.09, "stone_dark", rot=(90, 0, 0), group="tail_tip")

    # big round head with brow ridges, glowing eyes, snout, fanged mouth
    s.ell((0, 1.42, 0.05), (0.28, 0.26, 0.26), "stone", group="head")
    for suffix, xs in (("l", -0.115), ("r", 0.115)):
        s.ell((xs, 1.56, 0.20), (0.115, 0.04, 0.06), "stone_dark", rot=(0, 0, 18 if xs < 0 else -18), group=f"brow_{suffix}")
        s.ell((xs, 1.455, 0.265), (0.10, 0.09, 0.04), "ink", group=f"socket_{suffix}")
        s.ell((xs, 1.45, 0.295), (0.074, 0.07, 0.028), "eye", group=f"eye_{suffix}")
        s.ell((xs + 0.02, 1.468, 0.315), (0.022, 0.024, 0.011), "eye_light", group=f"eye_glint_{suffix}")
    s.ell((0, 1.355, 0.30), (0.088, 0.065, 0.075), "stone_light", group="snout")
    for suffix, xs in (("l", -0.038), ("r", 0.038)):
        s.ell((xs, 1.34, 0.368), (0.02, 0.017, 0.014), "stone_dark", group=f"nostril_{suffix}")
    s.ell((0, 1.225, 0.27), (0.148, 0.075, 0.05), "ink", group="mouth")
    s.ell((0, 1.285, 0.26), (0.18, 0.048, 0.065), "stone", group="lip")
    for suffix, (fx, fy, fh, rt) in (
        ("ul", (-0.085, 1.205, 0.055, 180)),
        ("ur", (0.085, 1.205, 0.055, 180)),
        ("ll", (-0.042, 1.188, 0.036, 0)),
        ("lr", (0.042, 1.188, 0.036, 0)),
    ):
        s.cone((fx, fy, 0.305), 0.036 if fh > 0.04 else 0.026, 0.006, fh, "fang", rot=(0, 0, rt), group=f"fang_{suffix}")

    # horns / pointed ears
    for suffix, side in (("l", -1.0), ("r", 1.0)):
        s.cone((0.24 * side, 1.76, 0.0), 0.115, 0.012, 0.20, "stone_dark", rot=(0, 0, -28 * side), group=f"horn_{suffix}")
        s.cone((0.235 * side, 1.75, 0.075), 0.06, 0.008, 0.13, "stone", rot=(0, 0, -28 * side), group=f"horn_inner_{suffix}")

    # green moss patch on the lower-left hip + a clump on the pedestal
    s.ell((-0.27, 0.575, 0.22), (0.14, 0.085, 0.10), "moss", rot=(0, 0, -18), group="moss_a")
    s.ell((-0.18, 0.53, 0.27), (0.07, 0.05, 0.06), "moss_light", group="moss_b")
    s.ell((-0.36, 0.60, 0.15), (0.06, 0.048, 0.055), "moss", group="moss_c")
    s.ell((-0.33, 0.398, 0.14), (0.07, 0.03, 0.06), "moss", group="moss_pedestal")
    return s


BUILDERS = {
    "barrel": make_barrel,
    "cauldron": make_cauldron,
    "anvil": make_anvil,
    "bookshelf": make_bookshelf,
    "treasure_chest": make_chest,
    "throne": make_throne,
    "alembic": make_alembic,
    "banner": make_banner,
    "bones": make_bones,
    "crate": make_crate,
    "gargoyle": make_gargoyle,
}


def get_scene(key: str) -> Scene:
    key = key.lower()
    for suffix in ("_views", ".png"):
        if key.endswith(suffix):
            key = key[: -len(suffix)]
    for prefix in ("prop_stack_", "prop_", "stack_"):
        if key.startswith(prefix):
            key = key[len(prefix):]
            break
    aliases = {
        "janitor_cart": "barrel",
        "alchemy_cauldron": "cauldron",
        "ceo_throne": "throne",
        "treasure": "treasure_chest",
        "alchemy_alembic": "alembic",
        "wall_banner": "banner",
        "bone_pile": "bones",
        "wooden_crate": "crate",
        "gargoyle_statue": "gargoyle",
    }
    key = aliases.get(key, key)
    if key not in BUILDERS:
        raise KeyError(f"no 3D scene registered for prop key {key!r}")
    return BUILDERS[key]()


def scene_keys():
    return list(BUILDERS.keys())
