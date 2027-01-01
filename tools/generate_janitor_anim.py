#!/usr/bin/env python3
"""Janitor movement animation sheet — Walk (8 frames) + Idle (8 frames), 2D.

Builds a 8x2 frame atlas (`sprites/janitor_anim.png`) from the same procedural
drawing code as the approved reworked sprite (`tools/generate_janitor_rework.py`):
no new art style, palette or outline is introduced. Body parts are rendered once
per pose variant as layers, then posed with small affine transforms around their
joints (shoulders, hips, neck, waist) and composited in the original draw order.

Atlas layout (row-major, Godot Sprite3D `frame` = row * 8 + col):
    row 0, frames 0..7   Walk   loop, 8 frames @ 12 fps  (0.667 s)
    row 1, frames 8..15  Idle   loop, 8 frames @  6 fps  (1.333 s)
Every cell is 492x640 RGBA (same size as assets/sprites/janitor.png). All frames
share one fixed design-space crop window, so the feet baseline and horizontal
anchor never move between frames or rows.

Usage:
    python tools/generate_janitor_anim.py [--out art_src/work/janitor_anim/janitor_anim.png]
                                          [--preview-dir DIR] [--dump-frames]
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_janitor_rework as base  # noqa: E402
from generate_janitor_rework import (  # noqa: E402
    H,
    S,
    W,
    Art,
    draw_backpack,
    draw_belt,
    draw_bucket,
    draw_finish,
    draw_gloves,
    draw_head,
    draw_legs,
    draw_mop,
    draw_arms,
    draw_torso,
)

CELL_W, CELL_H = 492, 640
COLS, ROWS = 8, 2
WALK_FRAMES, IDLE_FRAMES = 8, 8
WALK_FPS, IDLE_FPS = 12.0, 6.0

# Left / right split of the full-canvas part functions (nothing crosses x=548).
SPLIT_X = 548

# Joint pivots in design space (1100x1400 canvas, 2x supersampled).
WAIST = (552.0, 745.0)
NECK = (552.0, 372.0)
SHOULDER_L = (404.0, 432.0)   # viewer-left arm: carries the mop
SHOULDER_R = (700.0, 432.0)   # viewer-right arm: carries the bucket tote
HIP_L = (452.0, 752.0)
HIP_R = (650.0, 752.0)

# Walk tuning (design px / degrees).
WALK_BOB = 9.5        # torso + arms + head bounce (+down at contact, -up at passing)
WALK_SWAY = 6.5       # lateral torso shift toward the stance leg
WALK_LEAN = 1.4       # torso tilt following the sway
LEG_LIFT = 46.0       # peak foot lift
LEG_INWARD = 9.0      # lifted foot drifts toward the centre line
LEG_SWING = 3.2       # lifted leg swings inward around the hip (deg)
HEAD_TILT_WALK = 1.1
MOP_ARM_SWING = 2.3   # deg around the shoulder (mop trails the body sway)
BUCKET_ARM_SWING = 3.0
ARM_LAG = 0.07        # cycle fraction the carried props lag behind the torso

# Idle tuning.
IDLE_BREATH = 6.0     # torso rise at full inhale
IDLE_HEAD_NOD = 1.1   # deg
IDLE_MOP_ARM = 0.7    # deg
IDLE_BUCKET_ARM = 1.3
IDLE_MOP_GLOW = 0.34  # glow pulse amplitude around 1.0
IDLE_BLINK_FRAME = 5  # one-frame blink on the 6th idle frame

# Crop window padding around the union of all frame content (design px).
WINDOW_PAD = 14.0
# Work canvas margin (design px) so rotated / lifted parts are never clipped while compositing.
MARGIN = 160
# Alpha threshold used when measuring the union bounding box (ignores the faintest aura fringe).
UNION_ALPHA = 8


# ---------------------------------------------------------------------------
# Affine helpers (design-space coords, y down; positive angle = clockwise on screen)
# ---------------------------------------------------------------------------
def aff_identity():
    return (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)


def aff_translate(dx: float, dy: float):
    return (1.0, 0.0, dx, 0.0, 1.0, dy)


def aff_rot(angle_deg: float, cx: float, cy: float):
    r = math.radians(angle_deg)
    c, s = math.cos(r), math.sin(r)
    return (c, -s, cx - c * cx + s * cy, s, c, cy - s * cx - c * cy)


def aff_mul(f, g):
    """F after G: (F o G)(p) = F(G(p))."""
    a1, b1, c1, d1, e1, f1 = f
    a2, b2, c2, d2, e2, f2 = g
    return (
        a1 * a2 + b1 * d2, a1 * b2 + b1 * e2, a1 * c2 + b1 * f2 + c1,
        d1 * a2 + e1 * d2, d1 * b2 + e1 * e2, d1 * c2 + e1 * f2 + f1,
    )


def aff_point(f, x, y):
    a, b, c, d, e, ff = f
    return (a * x + b * y + c, d * x + e * y + ff)


def aff_inv(f):
    a, b, c, d, e, ff = f
    det = a * e - b * d
    ia, ib = e / det, -b / det
    id_, ie = -d / det, a / det
    ic = -(ia * c + ib * ff)
    if_ = -(id_ * c + ie * ff)
    return (ia, ib, ic, id_, ie, if_)


def _premultiply(img: Image.Image) -> Image.Image:
    arr = np.asarray(img, dtype=np.float32).copy()
    arr[..., :3] *= arr[..., 3:4] / 255.0
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA")


def _unpremultiply(img: Image.Image) -> Image.Image:
    arr = np.asarray(img, dtype=np.float32).copy()
    alpha = arr[..., 3:4]
    rgb = np.where(alpha > 0.5, arr[..., :3] * 255.0 / np.maximum(alpha, 1e-6), 0.0)
    arr[..., :3] = np.clip(rgb, 0.0, 255.0)
    return Image.fromarray((arr + 0.5).astype(np.uint8), "RGBA")


def crop_layer(img: Image.Image, pad: int = 3):
    """Crop a 2x layer to its alpha bounding box: returns (crop, origin_x, origin_y)."""
    bbox = img.getchannel("A").getbbox()
    if not bbox:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0)), 0, 0
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(img.width, bbox[2] + pad)
    y1 = min(img.height, bbox[3] + pad)
    return img.crop((x0, y0, x1, y1)), x0, y0


def transform_layer(layer, f):
    """Apply a design-space forward affine to a cropped 2x layer.

    `layer` is (crop, origin_x, origin_y) in 2x pixels. Returns (image, dest_x, dest_y)
    where the image should be alpha-composited onto the 2x frame buffer at dest.
    """
    img, ox, oy = layer
    if all(abs(x - y) < 1e-9 for x, y in zip(f, aff_identity())):
        return img, ox, oy
    a, b, c, d, e, ff = f
    w, h = img.size
    # forward map of the crop corners (2x pixel space)
    corners = []
    for x, y in ((ox, oy), (ox + w, oy), (ox, oy + h), (ox + w, oy + h)):
        corners.append((a * x + b * y + c * S, d * x + e * y + ff * S))
    dx0 = int(math.floor(min(p[0] for p in corners))) - 2
    dy0 = int(math.floor(min(p[1] for p in corners))) - 2
    dx1 = int(math.ceil(max(p[0] for p in corners))) + 2
    dy1 = int(math.ceil(max(p[1] for p in corners))) + 2
    ow, oh = dx1 - dx0, dy1 - dy0
    # inverse affine: output pixel (x, y) on frame buffer -> input pixel on cropped layer
    inv = aff_inv((a, b, c * S, d, e, ff * S))
    A, B = inv[0], inv[1]
    C = inv[0] * dx0 + inv[1] * dy0 + inv[2] - ox
    D, E = inv[3], inv[4]
    F = inv[3] * dx0 + inv[4] * dy0 + inv[5] - oy
    prem = _premultiply(img)
    out = prem.transform((ow, oh), Image.Transform.AFFINE, (A, B, C, D, E, F),
                         resample=Image.Resampling.BICUBIC)
    return _unpremultiply(out), dx0, dy0


def _paste(canvas: Image.Image, image: Image.Image, x: int, y: int) -> None:
    """Clipped alpha_composite of an already-positioned RGBA image onto the canvas."""
    cx0 = max(0, -x)
    cy0 = max(0, -y)
    cx1 = min(image.width, canvas.width - x)
    cy1 = min(image.height, canvas.height - y)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    if cx0 or cy0 or cx1 < image.width or cy1 < image.height:
        image = image.crop((cx0, cy0, cx1, cy1))
    canvas.alpha_composite(image, dest=(x + cx0, y + cy0))


# ---------------------------------------------------------------------------
# Layer construction (rendered once, 2x supersampled)
# ---------------------------------------------------------------------------
def _render(fn, *args, **kwargs) -> Image.Image:
    a = Art()
    fn(a, *args, **kwargs)
    return a.img


def _slab(img: Image.Image, x0: int, x1: int) -> Image.Image:
    """Keep only pixels whose design-space x is inside [x0, x1)."""
    arr = np.array(img)
    if x0 > 0:
        arr[:, : x0 * S, 3] = 0
    if x1 < W:
        arr[:, x1 * S :, 3] = 0
    return Image.fromarray(arr, "RGBA")


def _stack(*layers: Image.Image) -> Image.Image:
    out = layers[0]
    for layer in layers[1:]:
        out = Image.alpha_composite(out, layer)
    return out


class JanitorLayers:
    def __init__(self):
        self.backpack = crop_layer(_render(draw_backpack))
        arms = _render(draw_arms)
        gloves = _render(draw_gloves)
        arm_l = _slab(arms, 0, SPLIT_X)
        arm_r = _slab(arms, SPLIT_X, W)
        glove_l = _slab(gloves, 0, SPLIT_X)
        glove_r = _slab(gloves, SPLIT_X, W)
        bucket = _render(draw_bucket)
        self.bucket_arm = crop_layer(_stack(bucket, arm_r, glove_r))
        legs = _render(draw_legs)
        self.leg_l = crop_layer(_slab(legs, 0, SPLIT_X))
        self.leg_r = crop_layer(_slab(legs, SPLIT_X, W))
        torso = _render(draw_torso)
        belt = _render(draw_belt)
        finish = _render(draw_finish)
        self.torso = crop_layer(_stack(torso, belt, finish))
        self.head = {
            "open": crop_layer(_render(draw_head, eyes="open")),
            "closed": crop_layer(_render(draw_head, eyes="closed")),
        }
        self._arm_rest = (arm_l, glove_l)
        self._mop_cache = {}

    def mop_arm(self, glow: float):
        key = round(float(glow), 3)
        if key not in self._mop_cache:
            mop = _render(draw_mop, glow=key)
            self._mop_cache[key] = crop_layer(_stack(mop, self._arm_rest[0], self._arm_rest[1]))
        return self._mop_cache[key]


# ---------------------------------------------------------------------------
# Poses
# ---------------------------------------------------------------------------
def _pose(waist=(0.0, 0.0, 0.0), head_rot=0.0, arm_l=0.0, arm_r=0.0,
          leg_l=(0.0, 0.0, 0.0), leg_r=(0.0, 0.0, 0.0), mop_glow=1.0, eyes="open"):
    return {
        "waist": waist, "head_rot": head_rot, "arm_l": arm_l, "arm_r": arm_r,
        "leg_l": leg_l, "leg_r": leg_r, "mop_glow": mop_glow, "eyes": eyes,
    }


def walk_pose(i: int) -> dict:
    p = i / WALK_FRAMES
    tau = 2.0 * math.pi
    # body bounce: lowest at contacts (p = 0, .5), highest at passing (p = .25, .75)
    bob = WALK_BOB * math.cos(2.0 * tau * p)
    sway = WALK_SWAY * math.sin(tau * p)
    lean = WALK_LEAN * math.sin(tau * p)
    # arms trail the torso sway like carried pendulums
    lag = tau * (p - ARM_LAG)
    arm_l = MOP_ARM_SWING * math.sin(lag)
    arm_r = BUCKET_ARM_SWING * math.sin(lag)
    head_rot = -HEAD_TILT_WALK * math.sin(tau * (p - 0.08))

    rest_leg = (0.0, 0.0, 0.0)

    def leg(u, side):
        # side -1 = viewer-left leg, +1 = viewer-right leg
        a = math.sin(math.pi * u) ** 1.25 if 0.0 < u < 1.0 else 0.0
        # lifted leg swings inward around its hip and drifts toward the centre line
        return (LEG_LIFT * a, LEG_SWING * side * a, -LEG_INWARD * side * a)

    if p < 0.5:
        leg_l, leg_r = leg(p / 0.5, -1), rest_leg      # viewer-left leg steps
    else:
        leg_l, leg_r = rest_leg, leg((p - 0.5) / 0.5, +1)  # viewer-right leg steps
    return _pose((sway, bob, lean), head_rot, arm_l, arm_r, leg_l, leg_r,
                 mop_glow=1.0, eyes="open")


def idle_pose(i: int) -> dict:
    p = i / IDLE_FRAMES
    tau = 2.0 * math.pi
    breath = math.sin(tau * p)
    bob = -IDLE_BREATH * breath
    head_rot = IDLE_HEAD_NOD * math.sin(tau * (p - 0.12))
    arm_l = IDLE_MOP_ARM * math.sin(tau * (p - 0.10))
    arm_r = IDLE_BUCKET_ARM * math.sin(tau * (p - 0.16))
    glow = 1.0 + IDLE_MOP_GLOW * math.sin(tau * (p - 0.12))
    eyes = "closed" if i == IDLE_BLINK_FRAME else "open"
    return _pose((0.0, bob, 0.0), head_rot, arm_l, arm_r, mop_glow=glow, eyes=eyes)


# ---------------------------------------------------------------------------
# Frame compositing
# ---------------------------------------------------------------------------
def compose_frame(layers: JanitorLayers, pose: dict) -> Image.Image:
    """Composite one 2x frame buffer (2200x2800 RGBA) from posed layers."""
    dx_t, dy_t, rot_t = pose["waist"]
    f_torso = aff_mul(aff_translate(dx_t, dy_t), aff_rot(rot_t, WAIST[0], WAIST[1]))

    f_mop = aff_mul(f_torso, aff_rot(pose["arm_l"], SHOULDER_L[0], SHOULDER_L[1]))
    f_bucket = aff_mul(f_torso, aff_rot(pose["arm_r"], SHOULDER_R[0], SHOULDER_R[1]))
    f_head = aff_mul(f_torso, aff_rot(pose["head_rot"], NECK[0], NECK[1]))

    out = Image.new("RGBA", ((W + 2 * MARGIN) * S, (H + 2 * MARGIN) * S), (0, 0, 0, 0))
    off = MARGIN * S

    def put(layer, f):
        img, dx, dy = transform_layer(layer, f)
        _paste(out, img, dx + off, dy + off)

    put(layers.backpack, f_torso)
    put(layers.mop_arm(pose["mop_glow"]), f_mop)
    put(layers.bucket_arm, f_bucket)

    for leg, hip, side in ((pose["leg_l"], HIP_L, 0), (pose["leg_r"], HIP_R, 1)):
        lift, swing, inward = leg
        layer = layers.leg_l if side == 0 else layers.leg_r
        f_leg = aff_mul(aff_translate(inward, -lift), aff_rot(swing, hip[0], hip[1]))
        put(layer, f_leg)

    put(layers.torso, f_torso)
    put(layers.head[pose["eyes"]], f_head)
    return out


# ---------------------------------------------------------------------------
# Sheet assembly
# ---------------------------------------------------------------------------
def _alpha_bbox(img: Image.Image, thr: int = UNION_ALPHA):
    a = np.asarray(img.getchannel("A"))
    ys = np.flatnonzero(a.max(axis=1) >= thr)
    xs = np.flatnonzero(a.max(axis=0) >= thr)
    if len(xs) == 0 or len(ys) == 0:
        return None
    return (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)


def _resize_with_box(design: Image.Image, box, size) -> Image.Image:
    """LANCZOS resize of `box` (which may extend past the canvas) to `size`."""
    bx0, by0, bx1, by1 = box
    pl = max(0, int(math.ceil(-bx0)) + 1)
    pt = max(0, int(math.ceil(-by0)) + 1)
    pr = max(0, int(math.ceil(bx1 - design.width)) + 1)
    pb = max(0, int(math.ceil(by1 - design.height)) + 1)
    src = design
    if pl or pt or pr or pb:
        src = Image.new("RGBA", (design.width + pl + pr, design.height + pt + pb), (0, 0, 0, 0))
        src.paste(design, (pl, pt))
        box = (bx0 + pl, by0 + pt, bx1 + pl, by1 + pt)
    return src.resize(size, Image.Resampling.LANCZOS, box=box)


def build_sheet() -> dict:
    layers = JanitorLayers()
    specs = [("walk", i, walk_pose(i)) for i in range(WALK_FRAMES)]
    specs += [("idle", i, idle_pose(i)) for i in range(IDLE_FRAMES)]

    frames = []  # (row, col, extended design-space RGBA (W+2M)x(H+2M))
    ew, eh = W + 2 * MARGIN, H + 2 * MARGIN
    for row, (name, i, pose) in enumerate(specs):
        bit = compose_frame(layers, pose)
        design = bit.resize((ew, eh), Image.Resampling.LANCZOS)
        frames.append((0 if name == "walk" else 1, i, design))

    # one shared crop window for every frame -> zero anchor drift (coords are extended, origin -MARGIN)
    bboxes = [_alpha_bbox(img) for _, _, img in frames]
    ux0 = min(b[0] for b in bboxes)
    uy0 = min(b[1] for b in bboxes)
    ux1 = max(b[2] for b in bboxes)
    uy1 = max(b[3] for b in bboxes)
    ux0 = max(0.0, ux0 - WINDOW_PAD)
    uy0 = max(0.0, uy0 - WINDOW_PAD)
    ux1 = min(float(ew), ux1 + WINDOW_PAD)
    uy1 = min(float(eh), uy1 + WINDOW_PAD)
    ratio = CELL_W / CELL_H
    uw, uh = ux1 - ux0, uy1 - uy0
    win_h = max(uh, uw / ratio)
    win_w = win_h * ratio
    cx, cy = (ux0 + ux1) / 2.0, (uy0 + uy1) / 2.0
    box = (cx - win_w / 2.0, cy - win_h / 2.0, cx + win_w / 2.0, cy + win_h / 2.0)

    atlas = Image.new("RGBA", (CELL_W * COLS, CELL_H * ROWS), (0, 0, 0, 0))
    cells = []
    for row, col, design in frames:
        cell = _resize_with_box(design, box, (CELL_W, CELL_H))
        atlas.paste(cell, (col * CELL_W, row * CELL_H))
        cells.append(cell)

    return {
        "atlas": atlas,
        "cells": cells,
        "window": box,
        "design_union": (ux0, uy0, ux1, uy1),
        "rest_design": frames[0][2],
    }


# ---------------------------------------------------------------------------
# Previews (not game assets)
# ---------------------------------------------------------------------------
def _checker(w: int, h: int, cell: int = 24, a=(26, 21, 44), b=(31, 25, 52)) -> Image.Image:
    img = Image.new("RGBA", (w, h), a + (255,))
    d = ImageDraw.Draw(img)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2 == 0:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=b + (255,))
    return img


def make_preview(sheet: dict, out: Path) -> None:
    atlas = sheet["atlas"]
    scale = 0.5
    cw, ch = int(CELL_W * scale), int(CELL_H * scale)
    margin, top, gap = 18, 34, 10
    w = margin * 2 + cw * COLS
    h = top + (ch + gap) * ROWS + margin
    bg = _checker(w, h)
    d = ImageDraw.Draw(bg)
    small = atlas.resize((atlas.width // 2, atlas.height // 2), Image.Resampling.LANCZOS)
    labels = ["Walk %d   (12 fps, 0.667 s loop)" % i for i in range(WALK_FRAMES)]
    labels += ["Idle %d   (6 fps, 1.333 s loop)" % i for i in range(IDLE_FRAMES)]
    for row in range(ROWS):
        y = top + row * (ch + gap)
        for col in range(COLS):
            x = margin + col * cw
            d.rectangle([x - 1, y - 1, x + cw, y + ch], outline=(90, 76, 140, 255))
            tile = small.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))
            bg.alpha_composite(tile, (x, y))
            d.text((x + 6, y - 24), labels[row * COLS + col], fill=(226, 216, 255, 255))
    bg.convert("RGB").save(out)


PREVIEW_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Janitor — movement animation preview</title>
<style>
  :root { color-scheme: dark; }
  body { margin: 0; font-family: 'Segoe UI', system-ui, sans-serif; background: radial-gradient(circle at 50% 20%, #2a2148, #14101f 70%); color: #ece7ff; min-height: 100vh; }
  header { padding: 18px 24px 6px; }
  h1 { margin: 0 0 4px; font-size: 22px; }
  p { margin: 4px 0; color: #b9b0d8; font-size: 14px; }
  .row { display: flex; flex-wrap: wrap; gap: 22px; padding: 14px 24px 28px; align-items: flex-start; }
  .card { background: rgba(16, 12, 30, .72); border: 1px solid #3b3160; border-radius: 16px; padding: 14px; box-shadow: 0 12px 40px rgba(0,0,0,.35); }
  .card h2 { margin: 0 0 8px; font-size: 15px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; color: #c9b8ff; }
  .stage { position: relative; width: 328px; height: 427px; border-radius: 12px; overflow: hidden;
           background: repeating-conic-gradient(#1c1730 0% 25%, #221b3a 0% 50%) 50% / 32px 32px; }
  .sprite { position: absolute; left: 0; top: 0; width: 328px; height: 427px;
            background-image: url('janitor_anim.png'); background-repeat: no-repeat; background-size: 2624px 854px; image-rendering: auto; }
  .meta { margin-top: 8px; font-size: 13px; color: #b9b0d8; display: flex; justify-content: space-between; }
  .controls { padding: 0 24px 8px; display: flex; gap: 18px; align-items: center; flex-wrap: wrap; font-size: 14px; }
  input[type=range] { width: 180px; }
  .pill { background: #2b2350; border: 1px solid #4a3d84; border-radius: 999px; padding: 3px 10px; font-size: 12px; }
  a { color: #c9b8ff; }
</style></head>
<body>
<header>
  <h1>Janitor — movement animation</h1>
  <p>2D frame atlas built from the approved rework sprite generator (same palette / ink / shading). Walk row 0 frames 0–7, Idle row 1 frames 8–15. Each cell 492×640 RGBA.</p>
</header>
<div class="controls">
  <label>Playback speed <input id="speed" type="range" min="0.25" max="2" step="0.05" value="1"> <span id="speedv">1.00×</span></label>
  <button id="toggle" class="pill">Pause</button>
  <span class="pill">Sprite3D: hframes=8 · vframes=2 · frame 0–7 walk, 8–15 idle</span>
</div>
<div class="row">
  <div class="card"><h2>Walk — 8 frames @ 12 fps</h2>
    <div class="stage"><div id="walk" class="sprite"></div></div>
    <div class="meta"><span>0.667 s loop</span><span id="walkf">frame 0</span></div>
  </div>
  <div class="card"><h2>Idle — 8 frames @ 6 fps</h2>
    <div class="stage"><div id="idle" class="sprite"></div></div>
    <div class="meta"><span>1.333 s loop · blink on frame 5</span><span id="idlef">frame 0</span></div>
  </div>
</div>
<script>
const walk = document.getElementById('walk'), idle = document.getElementById('idle');
const walkf = document.getElementById('walkf'), idlef = document.getElementById('idlef');
const speed = document.getElementById('speed'), speedv = document.getElementById('speedv');
const toggle = document.getElementById('toggle');
let running = true, t0 = performance.now(), t = 0, last = t0, rate = 1;
function frame(el, row, col, label, idx) {
  el.style.backgroundPosition = (-col * 328) + 'px ' + (-row * 427) + 'px';
  label.textContent = 'frame ' + idx + ' (atlas ' + (row * 8 + col) + ')';
}
function tick(now) {
  if (running) t += (now - last) * rate;
  last = now;
  const wf = Math.floor(t / 1000 * 12) % 8, idf = Math.floor(t / 1000 * 6) % 8;
  frame(walk, 0, wf, walkf, wf);
  frame(idle, 1, idf, idlef, idf);
  requestAnimationFrame(tick);
}
speed.addEventListener('input', () => { rate = parseFloat(speed.value); speedv.textContent = rate.toFixed(2) + '×'; });
toggle.addEventListener('click', () => { running = !running; toggle.textContent = running ? 'Pause' : 'Play'; });
requestAnimationFrame(tick);
</script>
</body></html>
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Generate the Janitor Walk + Idle frame atlas")
    default_dir = ROOT / "art_src" / "work" / "janitor_anim"
    ap.add_argument("--out", default=str(default_dir / "janitor_anim.png"))
    ap.add_argument("--preview-dir", default=None)
    ap.add_argument("--dump-frames", action="store_true", help="Also write each cell as its own PNG")
    args = ap.parse_args(argv)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    preview_dir = Path(args.preview_dir) if args.preview_dir else out.parent
    preview_dir.mkdir(parents=True, exist_ok=True)

    sheet = build_sheet()
    atlas = sheet["atlas"]
    atlas.save(out)
    make_preview(sheet, preview_dir / "preview.png")
    (preview_dir / "index.html").write_text(PREVIEW_HTML, encoding="utf-8")
    if args.dump_frames:
        fdir = preview_dir / "frames"
        fdir.mkdir(parents=True, exist_ok=True)
        for row, name in ((0, "walk"), (1, "idle")):
            for col in range(COLS):
                sheet["cells"][row * COLS + col].save(fdir / ("%s_%02d.png" % (name, col)))
    print("WROTE %s %dx%d %s" % (out, atlas.width, atlas.height, atlas.mode))
    m = MARGIN
    print("WINDOW design-space crop box: %.1f, %.1f, %.1f, %.1f" % tuple(v - m for v in sheet["window"]))
    print("UNION design-space alpha bbox (alpha>=%d): %.1f, %.1f, %.1f, %.1f" % (UNION_ALPHA, *tuple(v - m for v in sheet["design_union"])))
    print("PREVIEW %s" % (preview_dir / "index.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
