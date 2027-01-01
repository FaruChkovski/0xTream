#!/usr/bin/env python3
"""True 3D sculpted scene definitions for the six sprite-stacked 0xTREAM props.

Coordinate system: +X right, +Y up, +Z front (towards the front camera).
Every prop is built from many overlapping rounded 3D solids so the four
orthographic views (Top / Side / Front / Back) and the ~50 degree preview show
real volume, recesses, thickness, overhangs and profile - not flat slabs.
"""
from __future__ import annotations

import math

from prop3d import GOLD, INK, PURPLE, Scene, arch_verts, star_verts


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


BUILDERS = {
    "barrel": make_barrel,
    "cauldron": make_cauldron,
    "anvil": make_anvil,
    "bookshelf": make_bookshelf,
    "treasure_chest": make_chest,
    "throne": make_throne,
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
    }
    key = aliases.get(key, key)
    if key not in BUILDERS:
        raise KeyError(f"no 3D scene registered for prop key {key!r}")
    return BUILDERS[key]()


def scene_keys():
    return list(BUILDERS.keys())
