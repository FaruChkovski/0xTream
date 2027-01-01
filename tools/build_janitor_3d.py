#!/usr/bin/env python3
"""Builds the 3D Janitor (maintenance unit) from 'janitor new 3d.jpeg' in Blender.

Run headless:
    blender -b --factory-startup --python tools/build_janitor_3d.py -- \
        --out-dir art_src/work/janitor_3d

Outputs inside --out-dir:
    janitor_3d.blend                 clean Blender source scene (rig + 3 actions + studio)
    janitor_3d.glb                   game-ready glTF binary (skinned, 3 actions)
    renders/front.png, side.png, back.png, three_quarter.png, head.png
    renders/hero.png                 dark studio beauty shot

Design follows the reference sheet: safety-yellow/slate-navy maintenance jumpsuit,
hazard bands on the upper arms and calves, silver reflective cuffs, grey-olive knee
pads, brown work boots, olive ball cap + radio headset with boom mic, brown work
gloves, grey twin-tank service backpack, webbing belt with tools and a grey mop
cart / bucket tote and flat grey mop.

All geometry is procedural (Blender Python + bmesh) and deterministic. No external
models, textures or images are loaded.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# ---------------------------------------------------------------------------
# CLI / paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
argv = sys.argv
if "--" in argv:
    argv = argv[argv.index("--") + 1:]
else:
    argv = []
ap = argparse.ArgumentParser()
ap.add_argument("--out-dir", default=str(ROOT / "art_src" / "work" / "janitor_3d"))
ap.add_argument("--skip-renders", action="store_true")
ap.add_argument("--skip-export", action="store_true")
args = ap.parse_args(argv)
OUT_DIR = Path(args.out_dir).resolve()
RENDER_DIR = OUT_DIR / "renders"
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDER_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Scene reset
# ---------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 49
scene.render.engine = "BLENDER_EEVEE"
try:
    scene.eevee.taa_render_samples = 48
    scene.eevee.use_shadows = True
    scene.eevee.use_raytracing = False
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.resolution_percentage = 100
scene.render.film_transparent = True

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


MATS = {}


def M(name, hexcol, rough=0.62, metal=0.0, spec=0.35, emit=0.0):
    h = hexcol.lstrip("#")
    rgb = tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    lin = tuple(_lin(c) for c in rgb)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*lin, 1.0)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        for key in ("Specular IOR Level", "Specular"):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = spec
                break
        if emit > 0:
            for key in ("Emission Color", "Emission"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = (*lin, 1.0)
                    break
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


# palette interpreted from the reference sheet
M("ink", "#1B1226", rough=0.55)
M("yellow", "#E5AF27", rough=0.72)
M("yellow_light", "#F6CC4E", rough=0.70)
M("yellow_dark", "#B77C18", rough=0.74)
M("yellow_deep", "#855711", rough=0.75)
M("hazard_y", "#F2C230", rough=0.65)
M("hazard_k", "#24202C", rough=0.65)
M("navy", "#3D4E68", rough=0.74)
M("navy_light", "#587090", rough=0.72)
M("navy_dark", "#28364B", rough=0.76)
M("navy_deep", "#1B2535", rough=0.78)
M("shirt", "#2D313B", rough=0.85)
M("steel", "#98A3AE", rough=0.38, metal=0.55)
M("steel_light", "#C9D2DB", rough=0.30, metal=0.60)
M("steel_dark", "#5F6975", rough=0.45, metal=0.50)
M("steel_deep", "#3A424D", rough=0.55, metal=0.35)
M("olive", "#6C6448", rough=0.82)
M("olive_light", "#918767", rough=0.80)
M("olive_dark", "#4B4633", rough=0.84)
M("pad_cloth", "#B5AD93", rough=0.84)
M("skin", "#E7A47C", rough=0.62, spec=0.28)
M("skin_light", "#F4BD99", rough=0.60, spec=0.28)
M("skin_dark", "#C1815E", rough=0.65, spec=0.25)
M("skin_deep", "#986147", rough=0.68, spec=0.22)
M("eye_socket", "#D39671", rough=0.64, spec=0.25)
M("lip", "#964F48", rough=0.58)
M("hair", "#5C3E2D", rough=0.78)
M("hair_light", "#7C5740", rough=0.78)
M("hair_dark", "#3E291E", rough=0.80)
M("leather", "#90613F", rough=0.72)
M("leather_light", "#B07D55", rough=0.70)
M("leather_dark", "#5D3D27", rough=0.75)
M("belt", "#7D6043", rough=0.78)
M("belt_light", "#A17E5C", rough=0.76)
M("belt_dark", "#523C2A", rough=0.80)
M("glove", "#B08458", rough=0.74)
M("glove_light", "#CFA475", rough=0.72)
M("glove_dark", "#7C5A39", rough=0.76)
M("boot", "#7E5539", rough=0.72)
M("boot_light", "#A2714D", rough=0.70)
M("boot_dark", "#503524", rough=0.75)
M("sole", "#36261F", rough=0.85)
M("pad", "#8B917F", rough=0.55, metal=0.15)
M("pad_light", "#B4B9A3", rough=0.52, metal=0.15)
M("pad_dark", "#5F6557", rough=0.58, metal=0.15)
M("white", "#F6F1E4", rough=0.65)
M("patch", "#EFE8D6", rough=0.78)
M("red", "#C24236", rough=0.60)
M("green_screen", "#86E6AE", rough=0.35, emit=1.1)
M("water", "#9E8CF2", rough=0.22, emit=0.35)
M("water_light", "#C9E3F4", rough=0.22, emit=0.25)
M("purple", "#8B5CF6", rough=0.55, emit=0.25)
M("rubber", "#2C3039", rough=0.86)
M("mop_grey", "#A8B2BE", rough=0.86)
M("mop_light", "#D4DAE2", rough=0.86)
M("mop_dark", "#7C8795", rough=0.86)

# ---------------------------------------------------------------------------
# Geometry helpers + rigid-skin registry
# ---------------------------------------------------------------------------
GROUPS = {"body": [], "mop": [], "bucket": []}
CTX = {"bone": "root", "group": "body"}


def set_ctx(bone: str, group: str = "body"):
    CTX["bone"] = bone
    CTX["group"] = group


def _activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def reg(obj, mat=None, smooth=True):
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    vg = obj.vertex_groups.get(CTX["bone"]) or obj.vertex_groups.new(name=CTX["bone"])
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    GROUPS[CTX["group"]].append(obj)
    return obj


def _apply_mod(obj, mod):
    _activate(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _bevel(obj, width, segments=3):
    if width <= 0:
        return
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(35)
    _apply_mod(obj, mod)
    wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.keep_sharp = True
    wn.weight = 60
    _apply_mod(obj, wn)


def align_z(direction: Vector) -> Quaternion:
    d = Vector(direction)
    if d.length < 1e-9:
        return Quaternion()
    return Vector((0, 0, 1)).rotation_difference(d.normalized())


def add_sphere(name, loc, scale, mat, rot=(0, 0, 0), segs=24, rings=12):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0,
                                         location=loc, rotation=tuple(math.radians(a) for a in rot))
    o = bpy.context.object
    o.name = name
    o.scale = scale
    _activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return reg(o, mat, smooth=True)


def add_box(name, loc, dims, mat, bevel=0.02, rot=(0, 0, 0), segments=3):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=tuple(math.radians(a) for a in rot))
    o = bpy.context.object
    o.name = name
    o.scale = dims
    _activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _bevel(o, bevel, segments)
    return reg(o, mat, smooth=True)


def add_cyl(name, loc, radius, depth, mat, axis=(0, 0, 1), rot=(0, 0, 0), bevel=0.0, vertices=24, scale=None):
    q = align_z(Vector(axis)) if axis != (0, 0, 1) else Quaternion()
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc,
                                        rotation=tuple(math.radians(a) for a in rot))
    o = bpy.context.object
    o.name = name
    if axis != (0, 0, 1):
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q @ o.rotation_quaternion
    if scale is not None:
        o.scale = scale
    _activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if bevel > 0:
        _bevel(o, bevel, 2)
    return reg(o, mat, smooth=True)


def add_torus(name, loc, major, minor, mat, axis=(0, 0, 1), rot=(0, 0, 0), scale=None, major_segs=24, minor_segs=8):
    bpy.ops.mesh.primitive_torus_add(major_segments=major_segs, minor_segments=minor_segs,
                                     major_radius=major, minor_radius=minor, location=loc,
                                     rotation=tuple(math.radians(a) for a in rot))
    o = bpy.context.object
    o.name = name
    if axis != (0, 0, 1):
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = align_z(Vector(axis)) @ o.rotation_quaternion
    if scale is not None:
        o.scale = scale
    _activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return reg(o, mat, smooth=True)


def add_limb(name, p1, p2, r1, r2, mat, segs=24):
    """Round-capped tapered limb between two world points."""
    p1, p2 = Vector(p1), Vector(p2)
    v = p2 - p1
    L = max(v.length, 1e-5)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=L)
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=10, radius=r1, matrix=Matrix.Translation((0, 0, -L / 2)))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=10, radius=r2, matrix=Matrix.Translation((0, 0, L / 2)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    q = align_z(v)
    o.matrix_world = Matrix.Translation((p1 + p2) / 2) @ q.to_matrix().to_4x4()
    return reg(o, mat, smooth=True)


def add_loft(name, rings, mat, segs=28, smooth=True):
    """rings: list of (z, rx, ry, exponent, cx, cy). Builds a closed lofted solid."""
    verts, faces = [], []
    for (z, rx, ry, expo, cx, cy) in rings:
        for i in range(segs):
            t = 2 * math.pi * i / segs
            c, s = math.cos(t), math.sin(t)
            x = cx + rx * (abs(c) ** (2.0 / expo)) * (1 if c >= 0 else -1)
            y = cy + ry * (abs(s) ** (2.0 / expo)) * (1 if s >= 0 else -1)
            verts.append((x, y, z))
    nr = len(rings)
    for r in range(nr - 1):
        for i in range(segs):
            a = r * segs + i
            b = r * segs + (i + 1) % segs
            c = (r + 1) * segs + (i + 1) % segs
            d = (r + 1) * segs + i
            faces.append((a, b, c, d))
    # caps
    cb = len(verts); verts.append((rings[0][4], rings[0][5], rings[0][0]))
    ct = len(verts); verts.append((rings[-1][4], rings[-1][5], rings[-1][0]))
    for i in range(segs):
        faces.append((cb, (i + 1) % segs, i))
        faces.append((ct, (nr - 1) * segs + i, (nr - 1) * segs + (i + 1) % segs))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return reg(o, mat, smooth=smooth)


def add_curve(name, pts, radius, mat, cyclic=False, resolution=16, bevel_res=3):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = resolution
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (co[0], co[1], co[2], 1.0)
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(pts))
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    _activate(o)
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.object
    o.name = name
    return reg(o, mat, smooth=True)


def add_text(name, body, loc, size, mat, extrude=0.004, rot=(90, 0, 0)):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_character = 1.0
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    _activate(o)
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.object
    o.name = name
    # text is authored in XY facing +Z; rotate upright to face -Y (front)
    o.rotation_euler = tuple(math.radians(a) for a in rot)
    o.location = loc
    _activate(o)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return reg(o, mat, smooth=True)


def add_hazard_band(name, center, radius, length, axis=(0, 0, 1), segs=48, rows=8, phase=0, shift=8, stripe_w=3.0,
                    mat_y=None, mat_k=None):
    """Sleeve-like cylinder band with diagonal hazard stripes (material indices)."""
    mat_y = mat_y or MATS["hazard_y"]
    mat_k = mat_k or MATS["hazard_k"]
    verts, faces, midx = [], [], []
    for r in range(rows + 1):
        z = -length / 2 + length * r / rows
        for i in range(segs):
            t = 2 * math.pi * i / segs
            verts.append((math.cos(t) * radius, math.sin(t) * radius, z))
    for r in range(rows):
        for i in range(segs):
            a = r * segs + i
            b = r * segs + (i + 1) % segs
            c = (r + 1) * segs + (i + 1) % segs
            d = (r + 1) * segs + i
            faces.append((a, b, c, d))
            # continuous diagonal stripe coordinate: clean slanted bands, no checker steps
            u = (i + 0.5) - ((r + 0.5) / rows) * shift + phase
            stripe = int(math.floor(u / stripe_w)) % 2
            midx.append(stripe)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(mat_k)
    me.materials.append(mat_y)
    for p, mi in zip(me.polygons, midx):
        p.material_index = mi
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(Vector(center)) @ align_z(Vector(axis)).to_matrix().to_4x4()
    vg = o.vertex_groups.get(CTX["bone"]) or o.vertex_groups.new(name=CTX["bone"])
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    GROUPS[CTX["group"]].append(o)
    return o


# ---------------------------------------------------------------------------
# Custom baseball-cap visor: only the forward bill (no back saucer), with a
# gently drooping curved shape, thickness and a softly rounded rim.
# ---------------------------------------------------------------------------
def add_visor(name, mat, base_z=1.794, y_base=-0.136, length=0.180, half_width=0.154,
              thickness=0.014, nu=20, nv=9):
    verts, faces = [], []
    for iv in range(nv + 1):
        v = iv / nv
        for iu in range(nu + 1):
            u = -1.0 + 2.0 * iu / nu
            w = half_width * math.sqrt(max(0.0, 1.0 - 0.16 * v * v))
            x = u * w
            # rounded front edge (sides pull back slightly) and a center bill
            y = y_base - length * v * (1.0 - 0.20 * u * u) + 0.018 * (u * u) * (1.0 - v)
            z = base_z - 0.008 * v - 0.026 * v * v - 0.010 * (u * u) * (0.35 + 0.65 * v)
            verts.append((x, y, z))
    for iv in range(nv):
        for iu in range(nu):
            a = iv * (nu + 1) + iu
            b = a + 1
            c = a + (nu + 1) + 1
            d = a + (nu + 1)
            faces.append((a, b, c, d))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    _activate(o)
    sol = o.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = thickness
    sol.offset = -1.0
    bpy.ops.object.modifier_apply(modifier=sol.name)
    bev = o.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.006
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(40)
    bpy.ops.object.modifier_apply(modifier=bev.name)
    wn = o.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=wn.name)
    return reg(o, mat, smooth=True)


# ---------------------------------------------------------------------------
# Joint landmarks (metres, Blender Z-up, character faces -Y, +X is character LEFT)
# ---------------------------------------------------------------------------
SH = {"L": Vector((0.235, 0.0, 1.405)), "R": Vector((-0.235, 0.0, 1.405))}
EL = {"L": Vector((0.365, -0.020, 1.165)), "R": Vector((-0.365, -0.020, 1.165))}
WR = {"L": Vector((0.455, -0.085, 0.955)), "R": Vector((-0.455, -0.085, 0.955))}
HT = {"L": Vector((0.490, -0.102, 0.845)), "R": Vector((-0.490, -0.102, 0.845))}
HIP = {"L": Vector((0.118, 0.0, 1.000)), "R": Vector((-0.118, 0.0, 1.000))}
KNEE = {"L": Vector((0.148, -0.004, 0.560)), "R": Vector((-0.148, -0.004, 0.560))}
ANK = {"L": Vector((0.158, 0.0, 0.105)), "R": Vector((-0.158, 0.0, 0.105))}
TOE = {"L": Vector((0.158, -0.200, 0.040)), "R": Vector((-0.158, -0.200, 0.040))}
SIDES = {"L": 1.0, "R": -1.0}

# ===========================================================================
# BUILD — body
# ===========================================================================
set_ctx("hips", "body")

# pelvis + belt
add_loft("pelvis", [
    (0.895, 0.150, 0.105, 3.0, 0, 0.005),
    (0.945, 0.185, 0.122, 3.2, 0, 0.0),
    (1.000, 0.190, 0.126, 3.3, 0, 0.0),
    (1.040, 0.186, 0.124, 3.3, 0, 0.0),
], MATS["navy"])
# front fly seam
add_curve("fly_seam", [(0, -0.123, 1.02), (0, -0.126, 0.955), (0.0, -0.108, 0.895)], 0.006, MATS["navy_deep"])
# belt band
add_loft("belt", [
    (1.018, 0.204, 0.137, 3.4, 0, 0.0),
    (1.036, 0.210, 0.142, 3.4, 0, 0.0),
    (1.062, 0.210, 0.142, 3.4, 0, 0.0),
    (1.078, 0.202, 0.136, 3.4, 0, 0.0),
], MATS["belt"])
# belt centre buckle
add_box("buckle_outer", (0, -0.142, 1.046), (0.080, 0.028, 0.064), MATS["steel"], 0.014, segments=2)
add_box("buckle_inner", (0, -0.158, 1.046), (0.044, 0.012, 0.036), MATS["steel_dark"], 0.008, segments=2)
add_box("buckle_tongue", (0.002, -0.166, 1.046), (0.030, 0.006, 0.010), MATS["steel_light"], 0.004, segments=1)
for lx in (-0.095, 0.095):
    add_box(f"belt_loop_{lx}", (lx, -0.139, 1.046), (0.022, 0.018, 0.072), MATS["belt_dark"], 0.007, segments=2)

# ---- belt pouches / tools --------------------------------------------------
# leather pouches (front + back)
for sx in (-1, 1):
    add_box(f"pouch_front_{sx}", (sx * 0.165, -0.072, 0.990), (0.080, 0.070, 0.105), MATS["belt"], 0.022)
    add_box(f"pouch_front_flap_{sx}", (sx * 0.165, -0.110, 1.020), (0.086, 0.026, 0.040), MATS["belt_light"], 0.014)
    add_sphere(f"pouch_stud_{sx}", (sx * 0.165, -0.124, 1.010), 0.009, MATS["steel_dark"])
    add_box(f"pouch_back_{sx}", (sx * 0.105, 0.140, 0.985), (0.085, 0.060, 0.108), MATS["belt"], 0.022)
    add_box(f"pouch_back_flap_{sx}", (sx * 0.105, 0.172, 1.018), (0.090, 0.024, 0.040), MATS["belt_light"], 0.013)
    add_sphere(f"pouch_back_stud_{sx}", (sx * 0.105, 0.186, 1.006), 0.009, MATS["steel_dark"])

# ring + hanging tools (character right hip = -X, viewer left)
add_torus("tool_ring_r", (-0.096, -0.150, 1.016), 0.022, 0.006, MATS["steel_light"], axis=(0, -1, 0), major_segs=18, minor_segs=6)
# wrench (ring-end spanner): handle + ring head + open notch block
add_limb("wrench_handle", (-0.212, -0.108, 1.010), (-0.230, -0.132, 0.862), 0.013, 0.016, MATS["steel"])
add_torus("wrench_head", (-0.232, -0.135, 0.848), 0.031, 0.011, MATS["steel"], axis=(0, -1, 0), major_segs=18, minor_segs=6)
add_box("wrench_jaw", (-0.232, -0.136, 0.816), (0.036, 0.022, 0.028), MATS["steel_dark"], 0.008, segments=2)
# hanging second spanner near buckle
add_torus("spanner_ring", (-0.070, -0.156, 1.006), 0.020, 0.006, MATS["steel_light"], axis=(0, -1, 0), major_segs=16, minor_segs=6)
add_limb("spanner_handle", (-0.070, -0.158, 0.990), (-0.074, -0.164, 0.892), 0.011, 0.013, MATS["steel"])
add_torus("spanner_head", (-0.074, -0.165, 0.878), 0.024, 0.009, MATS["steel"], axis=(0, -1, 0), major_segs=16, minor_segs=6)
# screwdriver
add_cyl("screwdriver_grip", (-0.155, -0.150, 1.010), 0.019, 0.062, MATS["red"], bevel=0.006)
add_cyl("screwdriver_shaft", (-0.155, -0.150, 0.955), 0.007, 0.060, MATS["steel_light"])
# hammer
add_limb("hammer_handle", (-0.045, -0.154, 1.012), (-0.040, -0.160, 0.862), 0.013, 0.014, MATS["leather"])
add_box("hammer_head", (-0.040, -0.164, 0.850), (0.094, 0.038, 0.038), MATS["steel_dark"], 0.010, segments=2)
add_box("hammer_face", (-0.093, -0.164, 0.850), (0.016, 0.042, 0.042), MATS["steel"], 0.006, segments=2)
# flashlight
add_cyl("flashlight_body", (0.012, -0.160, 0.946), 0.019, 0.118, MATS["steel_deep"], bevel=0.008)
add_cyl("flashlight_lens", (0.012, -0.160, 0.882), 0.024, 0.028, MATS["yellow_light"], bevel=0.006)
add_torus("flashlight_ring", (0.012, -0.160, 1.005), 0.022, 0.006, MATS["steel_light"], axis=(0, -1, 0), major_segs=16, minor_segs=6)

# handheld scanner / radio on the character's left hip (+X, viewer right)
add_box("scanner_body", (0.196, -0.090, 0.952), (0.066, 0.046, 0.130), MATS["steel_dark"], 0.018, rot=(0, 9, 0))
add_box("scanner_panel", (0.191, -0.116, 0.976), (0.050, 0.012, 0.040), MATS["navy_deep"], 0.008, segments=2)
add_box("scanner_screen", (0.191, -0.124, 0.978), (0.038, 0.006, 0.024), MATS["green_screen"], 0.004, segments=1)
add_torus("scanner_clip", (0.196, -0.090, 1.028), 0.022, 0.006, MATS["steel_light"], axis=(0, -1, 0), major_segs=16, minor_segs=6)
add_sphere("scanner_led", (0.208, -0.122, 0.942), 0.007, MATS["yellow_light"])
add_sphere("scanner_led2", (0.190, -0.122, 0.942), 0.007, MATS["red"])

# ---- chest bone -----------------------------------------------------------
set_ctx("chest", "body")

# torso (safety yellow jumpsuit)
add_loft("torso", [
    (1.000, 0.186, 0.120, 3.4, 0, 0.002),
    (1.070, 0.184, 0.122, 3.5, 0, 0.000),
    (1.150, 0.195, 0.130, 3.6, 0, -0.005),
    (1.240, 0.214, 0.141, 3.6, 0, -0.008),
    (1.330, 0.232, 0.147, 3.6, 0, -0.007),
    (1.400, 0.236, 0.140, 3.4, 0, -0.002),
    (1.448, 0.185, 0.116, 3.0, 0, 0.004),
    (1.478, 0.104, 0.094, 2.5, 0, 0.004),
], MATS["yellow"])
# navy lower band
add_loft("torso_band", [
    (1.002, 0.192, 0.126, 3.4, 0, 0.002),
    (1.070, 0.190, 0.128, 3.5, 0, 0.000),
    (1.135, 0.198, 0.134, 3.6, 0, -0.004),
    (1.160, 0.199, 0.134, 3.6, 0, -0.005),
], MATS["navy"])
# thin dark seam where yellow meets navy
add_loft("torso_seam", [
    (1.157, 0.201, 0.136, 3.6, 0, -0.005),
    (1.168, 0.201, 0.136, 3.6, 0, -0.005),
], MATS["navy_deep"], segs=28)

# collar + undershirt (flat folded lapels on the chest, dark tee in the V)
add_sphere("undershirt", (0, -0.132, 1.432), (0.052, 0.022, 0.060), MATS["shirt"], segs=20, rings=10)
for sx in (-1, 1):
    add_box(f"collar_{sx}", (sx * 0.060, -0.127, 1.426), (0.066, 0.036, 0.118), MATS["navy"], 0.026,
            rot=(8, -sx * 30, 0), segments=4)
    add_box(f"collar_fold_{sx}", (sx * 0.052, -0.147, 1.432), (0.026, 0.014, 0.086), MATS["navy_light"], 0.012,
            rot=(8, -sx * 30, 0), segments=3)

# zip line + pull
add_curve("zipper", [(0, -0.124, 1.010), (0, -0.136, 1.100), (0, -0.151, 1.200),
                     (0, -0.158, 1.300), (0, -0.156, 1.395), (0, -0.134, 1.445)], 0.0065, MATS["steel_dark"])
add_box("zipper_pull", (0, -0.164, 1.405), (0.020, 0.016, 0.040), MATS["steel"], 0.006, segments=2)

# chest pockets
add_box("pocket_r_panel", (-0.088, -0.151, 1.218), (0.108, 0.030, 0.110), MATS["yellow_dark"], 0.022)
add_box("pocket_r_face", (-0.088, -0.164, 1.214), (0.094, 0.018, 0.094), MATS["yellow"], 0.018)
add_box("pocket_r_flap", (-0.088, -0.170, 1.250), (0.098, 0.018, 0.028), MATS["yellow_light"], 0.010, segments=2)
add_curve("pocket_r_zip", [(-0.126, -0.175, 1.256), (-0.050, -0.175, 1.240)], 0.005, MATS["INK"] if "INK" in MATS else MATS["ink"])
add_box("pocket_l_panel", (0.088, -0.151, 1.205), (0.108, 0.030, 0.112), MATS["yellow_dark"], 0.022)
add_box("pocket_l_face", (0.088, -0.164, 1.201), (0.094, 0.018, 0.094), MATS["yellow"], 0.018)
add_box("pocket_l_flap", (0.088, -0.170, 1.238), (0.098, 0.018, 0.028), MATS["yellow_light"], 0.010, segments=2)

# name patches + text
add_box("patch_brand", (-0.090, -0.148, 1.401), (0.126, 0.016, 0.044), MATS["patch"], 0.010, segments=2)
add_text("text_brand", "0xTREAM", (-0.090, -0.159, 1.400), 0.0185, MATS["ink"], 0.0035)
add_box("patch_name", (0.090, -0.148, 1.401), (0.126, 0.016, 0.044), MATS["patch"], 0.010, segments=2)
add_text("text_name", "JANITOR", (0.090, -0.159, 1.400), 0.0200, MATS["ink"], 0.0035)
# shoulder tabs
add_box("red_tab", (0.190, -0.070, 1.395), (0.044, 0.026, 0.048), MATS["red"], 0.010, rot=(0, 0, -24))
add_text("red_tab_text", "0x", (0.202, -0.085, 1.395), 0.020, MATS["white"], 0.003, rot=(90, 0, -24))
add_box("code_tab_r", (-0.190, -0.070, 1.395), (0.044, 0.026, 0.048), MATS["patch"], 0.010, rot=(0, 0, 24))
add_box("code_tab_line1", (-0.199, -0.083, 1.404), (0.024, 0.006, 0.006), MATS["ink"], 0.002, rot=(0, 0, 24), segments=1)
add_box("code_tab_line2", (-0.205, -0.078, 1.391), (0.020, 0.006, 0.006), MATS["ink"], 0.002, rot=(0, 0, 24), segments=1)

# ID badge clipped to the left chest pocket (+X, viewer right)
add_box("badge_clip", (0.088, -0.176, 1.283), (0.020, 0.014, 0.048), MATS["steel_dark"], 0.006, segments=2)
add_sphere("badge_clip_stud", (0.088, -0.184, 1.296), 0.008, MATS["steel_light"])
add_box("badge_card", (0.088, -0.183, 1.220), (0.062, 0.010, 0.088), MATS["white"], 0.010, segments=2)
add_box("badge_header", (0.088, -0.190, 1.252), (0.050, 0.006, 0.020), MATS["navy"], 0.004, segments=1)
add_text("badge_staff", "STAFF", (0.088, -0.194, 1.252), 0.010, MATS["white"], 0.0015)
add_box("badge_photo", (0.072, -0.190, 1.213), (0.022, 0.006, 0.026), MATS["navy_light"], 0.004, segments=1)
add_sphere("badge_head", (0.072, -0.194, 1.218), (0.006, 0.003, 0.006), MATS["skin_light"])
add_box("badge_shoulders", (0.072, -0.194, 1.207), (0.012, 0.003, 0.006), MATS["navy"], 0.002, segments=1)
for i, col in enumerate((MATS["ink"], MATS["ink"], MATS["red"])):
    add_box(f"badge_line_{i}", (0.099, -0.190, 1.224 - i * 0.011), (0.022, 0.004, 0.004), col, 0.0015, segments=1)

# backpack harness straps on the chest
for sx in (-1, 1):
    add_box(f"strap_front_{sx}", (sx * 0.150, -0.155, 1.265), (0.052, 0.030, 0.340), MATS["belt"], 0.016, rot=(0, 0, 0))
    add_sphere(f"strap_shoulder_{sx}", (sx * 0.150, -0.035, 1.475), (0.036, 0.115, 0.036), MATS["belt"])
    add_box(f"strap_back_{sx}", (sx * 0.150, 0.110, 1.410), (0.052, 0.040, 0.140), MATS["belt"], 0.016, rot=(-28, 0, 0))
    add_box(f"strap_buckle_{sx}", (sx * 0.150, -0.172, 1.300), (0.060, 0.018, 0.050), MATS["steel_dark"], 0.010, segments=2)
    add_box(f"strap_buckle_in_{sx}", (sx * 0.150, -0.182, 1.300), (0.040, 0.008, 0.026), MATS["steel"], 0.006, segments=1)
    # stitch dashes on straps
    for j in range(5):
        add_box(f"strap_stitch_{sx}_{j}", (sx * 0.150, -0.172, 1.405 - j * 0.030), (0.026, 0.006, 0.006), MATS["belt_dark"], 0.002, segments=1)

# shoulder reinforcement pads (beige)
for sx in (-1, 1):
    add_sphere(f"shoulder_pad_{sx}", (sx * 0.228, -0.006, 1.448), (0.082, 0.094, 0.036), MATS["pad_cloth"], rot=(0, sx * 14, 0))

# ---- backpack (on chest bone) --------------------------------------------
add_box("pack_main", (0, 0.195, 1.275), (0.330, 0.155, 0.360), MATS["steel_dark"], 0.050, segments=3)
add_box("pack_lower", (0, 0.230, 1.105), (0.250, 0.085, 0.100), MATS["steel_deep"], 0.030, segments=3)
for sx in (-1, 1):
    # tanks
    add_cyl(f"tank_{sx}", (sx * 0.112, 0.275, 1.310), 0.060, 0.290, MATS["steel"], bevel=0.015)
    add_sphere(f"tank_top_{sx}", (sx * 0.112, 0.275, 1.455), (0.060, 0.060, 0.038), MATS["steel"])
    add_sphere(f"tank_bottom_{sx}", (sx * 0.112, 0.275, 1.165), (0.060, 0.060, 0.036), MATS["steel_dark"])
    for zz in (1.225, 1.405):
        add_torus(f"tank_band_{sx}_{zz}", (sx * 0.112, 0.275, zz), 0.061, 0.010, MATS["steel_deep"], major_segs=22, minor_segs=6)
    add_cyl(f"tank_valve_{sx}", (sx * 0.112, 0.275, 1.498), 0.022, 0.038, MATS["steel_dark"], bevel=0.006)
    add_cyl(f"tank_valve_cap_{sx}", (sx * 0.112, 0.275, 1.522), 0.028, 0.016, MATS["steel_light"], bevel=0.005)
# central control box
add_box("pack_ctrl_box", (0, 0.286, 1.335), (0.145, 0.052, 0.155), MATS["steel"], 0.020, segments=3)
add_box("pack_ctrl_plate", (0, 0.316, 1.335), (0.110, 0.012, 0.115), MATS["steel_light"], 0.014, segments=2)
add_sphere("pack_led_red", (-0.034, 0.326, 1.368), 0.014, MATS["red"])
add_sphere("pack_led_gold", (0.022, 0.326, 1.368), 0.011, MATS["yellow_light"])
add_cyl("pack_knob", (0.000, 0.326, 1.312), 0.019, 0.022, MATS["steel_dark"], axis=(0, 1, 0), bevel=0.006)
add_sphere("pack_led_small", (0.038, 0.326, 1.332), 0.008, MATS["steel_dark"])
add_box("pack_gauge", (0.000, 0.323, 1.283), (0.040, 0.010, 0.018), MATS["navy_deep"], 0.004, segments=1)
# blue coolant window on the left tank side
add_box("pack_coolant", (0.102, 0.318, 1.205), (0.048, 0.026, 0.060), MATS["navy_deep"], 0.010, segments=2)
add_box("pack_coolant_glass", (0.102, 0.333, 1.205), (0.034, 0.010, 0.044), MATS["green_screen"], 0.006, segments=1)
# carry handle
add_curve("pack_handle", [(-0.070, 0.230, 1.500), (-0.036, 0.230, 1.548), (0.036, 0.230, 1.548), (0.070, 0.230, 1.500)],
          0.013, MATS["steel_dark"])
# corrugated hoses
hoses = [
    ("hose_a", [(0.070, 0.318, 1.395), (0.135, 0.332, 1.300), (0.130, 0.330, 1.190), (0.092, 0.300, 1.115)], 0.018),
    ("hose_b", [(-0.080, 0.300, 1.150), (-0.160, 0.300, 1.080), (-0.140, 0.270, 1.020), (-0.060, 0.250, 1.060)], 0.017),
    ("hose_c", [(-0.165, 0.280, 1.300), (-0.205, 0.275, 1.210), (-0.170, 0.270, 1.150)], 0.015),
]
for nm, pts, rad in hoses:
    # smooth thick rubber hose + steel ferrules at both ends
    add_curve(nm, pts, rad * 1.08, MATS["rubber"], resolution=18)
    for end_i, seg in ((0, 0), (1, len(pts) - 1)):
        p_end = Vector(pts[seg])
        p_next = Vector(pts[1] if seg == 0 else pts[-2])
        add_torus(f"{nm}_ferrule_{end_i}", p_end, rad * 1.25, 0.007, MATS["steel_dark"], axis=(p_next - p_end),
                  major_segs=14, minor_segs=5)

# ===========================================================================
# ARMS
# ===========================================================================
for s, sx in SIDES.items():
    bone_u = f"upper_arm.{s}"
    bone_f = f"forearm.{s}"
    bone_h = f"hand.{s}"
    S, E, W, H = SH[s], EL[s], WR[s], HT[s]

    set_ctx(bone_u, "body")
    # shoulder joint ball hidden under pad
    add_sphere(f"shoulder_ball_{s}", S, 0.080, MATS["yellow"], segs=20, rings=10)
    # upper arm
    add_limb(f"upper_arm_{s}", S, E, 0.080, 0.068, MATS["yellow"])
    # hazard band around the biceps
    hb = S.lerp(E, 0.60)
    add_hazard_band(f"arm_hazard_{s}", hb, 0.0755, 0.064, axis=(E - S), segs=48, rows=8, phase=2 if s == "L" else 0)
    # silver reflective band near the elbow
    rb = S.lerp(E, 0.90)
    add_cyl(f"arm_reflective_{s}", rb, 0.0705, 0.052, MATS["steel_light"], axis=(E - S), bevel=0.010)
    add_torus(f"arm_reflective_edge1_{s}", S.lerp(E, 0.845), 0.070, 0.007, MATS["steel_dark"], axis=(E - S), major_segs=20, minor_segs=6)
    add_torus(f"arm_reflective_edge2_{s}", S.lerp(E, 0.955), 0.069, 0.007, MATS["steel_dark"], axis=(E - S), major_segs=20, minor_segs=6)

    set_ctx(bone_f, "body")
    add_sphere(f"elbow_ball_{s}", E, 0.070, MATS["navy_light"], segs=20, rings=10)
    add_limb(f"forearm_{s}", E, W, 0.069, 0.056, MATS["navy"])
    # darker cuff seam mid-forearm
    add_torus(f"forearm_seam_{s}", E.lerp(W, 0.62), 0.0605, 0.008, MATS["navy_dark"], axis=(W - E), major_segs=20, minor_segs=6)
    # glare highlight sleeve (thin stripe)
    # glove cuff
    add_cyl(f"glove_cuff_{s}", E.lerp(W, 0.985), 0.060, 0.052, MATS["leather_dark"], axis=(W - E), bevel=0.012)

    set_ctx(bone_h, "body")
    # glove palm along wrist->hand
    add_limb(f"glove_palm_{s}", W.lerp(H, 0.18), H, 0.052, 0.050, MATS["glove"], segs=20)
    # knuckle guard on the back/outside of the hand
    add_sphere(f"glove_knuckle_{s}", H + Vector((sx * 0.036, 0.010, 0.012)), (0.032, 0.046, 0.040), MATS["glove_dark"])
    # thumb wrapping toward the front/inner side
    add_limb(f"glove_thumb_{s}", H + Vector((-sx * 0.028, -0.036, 0.020)), H + Vector((-sx * 0.034, -0.058, -0.020)),
             0.023, 0.021, MATS["glove"], segs=16)
    # curled finger segments across the grip
    for j in range(4):
        fz = 0.046 - j * 0.024
        add_sphere(f"glove_finger_{s}_{j}", H + Vector((sx * 0.004, -0.042, fz - 0.020)), (0.036, 0.024, 0.014),
                   MATS["glove_light"] if j % 2 == 0 else MATS["glove"], segs=16, rings=8)
    # velcro wrist strap
    add_torus(f"glove_strap_{s}", W.lerp(H, 0.10), 0.058, 0.012, MATS["leather"], axis=(H - W), major_segs=20, minor_segs=6)

# ===========================================================================
# LEGS
# ===========================================================================
for s, sx in SIDES.items():
    bone_t = f"thigh.{s}"
    bone_s = f"shin.{s}"
    bone_f = f"foot.{s}"
    Hp, Kn, An = HIP[s], KNEE[s], ANK[s]

    set_ctx(bone_t, "body")
    add_sphere(f"hip_ball_{s}", Hp + Vector((sx * 0.018, 0, 0)), 0.112, MATS["navy"], segs=20, rings=10)
    add_limb(f"thigh_{s}", Hp, Kn, 0.110, 0.084, MATS["navy"])
    # yellow outer thigh panel (reads as yellow cargo leg from the front + outer side)
    add_limb(f"thigh_panel_{s}", Hp + Vector((sx * 0.040, -0.014, 0.010)), Kn + Vector((sx * 0.025, -0.006, 0.045)),
             0.098, 0.080, MATS["yellow"], segs=22)
    # highlight strip on the outer yellow panel
    add_limb(f"thigh_highlight_{s}", Hp + Vector((sx * 0.060, -0.052, -0.060)), Hp.lerp(Kn, 0.58) + Vector((sx * 0.052, -0.046, 0)),
             0.050, 0.040, MATS["yellow_light"], segs=18)
    # cargo pocket on the outer side
    add_box(f"cargo_pocket_{s}", (sx * 0.246, -0.010, 0.800), (0.050, 0.105, 0.145), MATS["yellow_dark"], 0.022)
    add_box(f"cargo_pocket_face_{s}", (sx * 0.264, -0.012, 0.796), (0.032, 0.092, 0.130), MATS["yellow"], 0.018)
    add_box(f"cargo_flap_{s}", (sx * 0.260, -0.012, 0.866), (0.050, 0.102, 0.036), MATS["yellow_light"], 0.014)
    add_sphere(f"cargo_stud_{s}", (sx * 0.280, -0.012, 0.862), 0.010, MATS["steel"])
    # pocket stitching
    add_box(f"cargo_stitch_{s}", (sx * 0.281, -0.012, 0.800), (0.005, 0.060, 0.006), MATS["yellow_dark"], 0.002, segments=1)
    # right thigh strap + buckle
    if s == "R":
        add_torus("thigh_strap", Hp.lerp(Kn, 0.70), 0.098, 0.017, MATS["belt"], scale=(1.0, 0.96, 1.35), major_segs=24, minor_segs=8)
        add_box("thigh_strap_buckle", (-0.070, -0.120, 0.704), (0.050, 0.026, 0.050), MATS["steel"], 0.010, rot=(0, 0, 28), segments=2)
        add_box("thigh_strap_buckle_in", (-0.070, -0.135, 0.704), (0.028, 0.010, 0.026), MATS["steel_dark"], 0.005, rot=(0, 0, 28), segments=1)

    set_ctx(bone_s, "body")
    add_sphere(f"knee_ball_{s}", Kn, 0.086, MATS["navy"], segs=20, rings=10)
    add_limb(f"shin_{s}", Kn, An, 0.084, 0.064, MATS["navy"])
    # yellow upper-calf sleeve
    add_limb(f"calf_yellow_{s}", Vector((Kn.x - sx * 0.002, 0.0, 0.505)), Vector((An.x, 0.0, 0.392)), 0.091, 0.085, MATS["yellow"], segs=22)
    add_limb(f"calf_highlight_{s}", Vector((Kn.x - sx * 0.012, -0.064, 0.488)), Vector((An.x - sx * 0.008, -0.058, 0.408)),
             0.030, 0.026, MATS["yellow_light"], segs=16)
    # hazard band on the lower calf
    add_hazard_band(f"calf_hazard_{s}", (An.x, 0.0, 0.358), 0.0895, 0.062, axis=(0, 0, 1), segs=48, rows=8,
                    phase=1 if s == "L" else 4)
    # bunched navy cuff above the boot
    add_torus(f"ankle_cuff_{s}", (An.x, 0.0, 0.300), 0.070, 0.030, MATS["navy_dark"], scale=(1.0, 1.0, 0.95), major_segs=24, minor_segs=10)
    add_torus(f"ankle_cuff_fold1_{s}", (An.x, 0.0, 0.286), 0.086, 0.010, MATS["navy"], major_segs=24, minor_segs=6)
    add_torus(f"ankle_cuff_fold2_{s}", (An.x - sx * 0.004, 0.0, 0.316), 0.084, 0.010, MATS["navy_light"], major_segs=24, minor_segs=6)
    # creases
    add_curve(f"calf_crease_{s}", [(An.x - 0.05, -0.070, 0.455), (An.x - 0.01, -0.086, 0.462), (An.x + 0.04, -0.074, 0.452)],
              0.0055, MATS["yellow_deep"])

    # knee pad
    add_box(f"knee_pad_{s}", (Kn.x, -0.090, 0.568), (0.150, 0.082, 0.165), MATS["pad"], 0.045, segments=4)
    add_box(f"knee_pad_face_{s}", (Kn.x, -0.134, 0.568), (0.100, 0.032, 0.110), MATS["pad_light"], 0.034, segments=4)
    add_torus(f"knee_strap_top_{s}", (Kn.x, 0.0, 0.628), 0.086, 0.013, MATS["leather_dark"], scale=(1.0, 0.94, 1.0), major_segs=22, minor_segs=6)
    add_torus(f"knee_strap_bot_{s}", (Kn.x, 0.0, 0.512), 0.084, 0.013, MATS["leather_dark"], scale=(1.0, 0.94, 1.0), major_segs=22, minor_segs=6)
    for dx, dz in ((-0.050, 0.060), (0.050, 0.060), (-0.050, -0.060), (0.050, -0.060)):
        add_sphere(f"knee_rivet_{s}_{dx}_{dz}", (Kn.x + dx, -0.152, 0.568 + dz), 0.010, MATS["steel_dark"], segs=12, rings=6)
    # scuffs on the pad
    add_box(f"knee_scuff1_{s}", (Kn.x - 0.012, -0.151, 0.584), (0.036, 0.006, 0.006), MATS["pad_dark"], 0.002, rot=(0, 18, 0), segments=1)
    add_box(f"knee_scuff2_{s}", (Kn.x + 0.018, -0.151, 0.558), (0.024, 0.006, 0.005), MATS["pad_dark"], 0.002, rot=(0, -12, 0), segments=1)

    # ---- boots -------------------------------------------------------------
    set_ctx(bone_f, "body")
    bx = An.x
    # chunky sole + heel
    add_box(f"boot_sole_{s}", (bx, -0.062, 0.036), (0.184, 0.342, 0.068), MATS["sole"], 0.026, segments=3)
    add_box(f"boot_heel_{s}", (bx, 0.070, 0.024), (0.176, 0.120, 0.040), MATS["sole"], 0.016, segments=2)
    # foot body + rounded toe
    add_box(f"boot_foot_{s}", (bx, -0.058, 0.096), (0.172, 0.292, 0.104), MATS["boot"], 0.046, segments=4)
    add_sphere(f"boot_toe_{s}", (bx, -0.158, 0.092), (0.086, 0.080, 0.054), MATS["boot"], segs=24, rings=12)
    add_sphere(f"boot_toecap_{s}", (bx, -0.208, 0.078), (0.069, 0.050, 0.038), MATS["boot_light"], segs=20, rings=10)
    # ankle shaft
    add_box(f"boot_shaft_{s}", (bx, 0.010, 0.208), (0.158, 0.175, 0.190), MATS["boot"], 0.048, segments=4)
    add_torus(f"boot_collar_{s}", (bx, 0.012, 0.296), 0.076, 0.019, MATS["boot_light"], scale=(1.0, 0.96, 1.15), major_segs=24, minor_segs=8)
    # padded tongue
    add_box(f"boot_tongue_{s}", (bx, -0.088, 0.235), (0.072, 0.030, 0.130), MATS["boot_dark"], 0.016, rot=(-12, 0, 0), segments=2)
    # laces + eyelets
    for i in range(3):
        z = 0.172 + i * 0.034
        y = -0.118 - i * 0.012
        add_limb(f"boot_lace_a_{s}_{i}", (bx - 0.050, y, z), (bx + 0.050, y - 0.004, z + 0.018), 0.0065, 0.0065, MATS["belt_light"], segs=10)
        add_limb(f"boot_lace_b_{s}_{i}", (bx + 0.050, y, z), (bx - 0.050, y - 0.004, z + 0.018), 0.0065, 0.0065, MATS["belt_light"], segs=10)
        for ex in (-0.052, 0.052):
            add_sphere(f"boot_eyelet_{s}_{i}_{ex}", (bx + ex, y - 0.004, z + 0.006), 0.010, MATS["steel_dark"], segs=10, rings=6)
    # toe seam
    add_curve(f"boot_seam_{s}", [(bx - 0.076, -0.130, 0.080), (bx - 0.030, -0.154, 0.084), (bx + 0.030, -0.154, 0.084), (bx + 0.076, -0.130, 0.080)],
              0.0055, MATS["boot_dark"])

# ===========================================================================
# NECK + HEAD
# ===========================================================================
set_ctx("neck", "body")
add_cyl("neck", (0, 0.004, 1.505), 0.064, 0.110, MATS["skin_dark"], bevel=0.018)
add_cyl("neck_light", (0, -0.020, 1.492), 0.048, 0.075, MATS["skin"], bevel=0.016)

set_ctx("head", "body")
# head shape (lofted face+skull)
add_loft("head", [
    (1.530, 0.062, 0.060, 2.2, 0, -0.004),
    (1.548, 0.088, 0.082, 2.3, 0, -0.010),
    (1.575, 0.112, 0.102, 2.4, 0, -0.010),
    (1.612, 0.127, 0.116, 2.3, 0, -0.006),
    (1.660, 0.138, 0.128, 2.2, 0, 0.000),
    (1.710, 0.138, 0.129, 2.1, 0, 0.002),
    (1.755, 0.131, 0.124, 2.1, 0, 0.004),
    (1.792, 0.112, 0.108, 2.0, 0, 0.004),
    (1.818, 0.074, 0.074, 2.0, 0, 0.004),
    (1.830, 0.020, 0.024, 2.0, 0, 0.004),
], MATS["skin"], segs=32)

# ears (behind the earcups)
for sx in (-1, 1):
    add_sphere(f"ear_{sx}", (sx * 0.139, 0.006, 1.662), (0.022, 0.030, 0.044), MATS["skin_dark"], segs=18, rings=10)

# ---- eyes -----------------------------------------------------------------
for sx in (-1, 1):
    ex = sx * 0.053
    # soft socket shade tucked behind the eye white
    add_sphere(f"eye_socket_{sx}", (ex, -0.114, 1.690), (0.032, 0.015, 0.025), MATS["eye_socket"], segs=20, rings=10)
    add_sphere(f"eye_white_{sx}", (ex, -0.123, 1.690), (0.0285, 0.018, 0.0215), MATS["white"], segs=24, rings=12)
    add_sphere(f"iris_{sx}", (ex, -0.136, 1.689), (0.0140, 0.008, 0.0160), MATS["hair"], segs=20, rings=10)
    add_sphere(f"iris_ring_{sx}", (ex, -0.139, 1.689), (0.0100, 0.005, 0.0120), MATS["hair_light"], segs=18, rings=9)
    add_sphere(f"pupil_{sx}", (ex, -0.143, 1.689), (0.0058, 0.0035, 0.0075), MATS["ink"], segs=16, rings=8)
    add_sphere(f"eye_glint_{sx}", (ex - 0.0045, -0.146, 1.695), (0.0032, 0.0022, 0.0036), MATS["white"], segs=12, rings=6)
    # upper eyelid fold (skin) to soften the eye
    add_sphere(f"upper_lid_{sx}", (ex, -0.128, 1.708), (0.0305, 0.014, 0.0085), MATS["skin"], segs=20, rings=8)
    # eyebrow (thick, raised)
    add_limb(f"brow_{sx}", (ex - 0.032, -0.127, 1.726), (ex + 0.032, -0.123, 1.732), 0.0100, 0.0100, MATS["hair_dark"], segs=14)
    add_sphere(f"brow_outer_{sx}", (ex + sx * 0.031, -0.123, 1.730), (0.011, 0.011, 0.0095), MATS["hair_dark"], segs=12, rings=6)

# ---- nose -----------------------------------------------------------------
add_sphere("nose_bridge", (0, -0.129, 1.684), (0.016, 0.024, 0.042), MATS["skin"], segs=20, rings=10)
add_sphere("nose", (0, -0.145, 1.650), (0.025, 0.035, 0.028), MATS["skin"], segs=24, rings=12)
add_sphere("nose_tip", (0, -0.158, 1.645), (0.020, 0.023, 0.019), MATS["skin"], segs=20, rings=10)
add_sphere("nose_under_shadow", (0, -0.143, 1.632), (0.027, 0.014, 0.009), MATS["skin_dark"], segs=18, rings=8)
for sx in (-1, 1):
    add_sphere(f"nostril_{sx}", (sx * 0.011, -0.158, 1.632), (0.0055, 0.0045, 0.0038), MATS["skin_deep"], segs=10, rings=6)
    add_sphere(f"nose_wing_{sx}", (sx * 0.021, -0.144, 1.640), (0.010, 0.013, 0.010), MATS["skin_dark"], segs=14, rings=8)

# ---- mouth (friendly closed smile) ----------------------------------------
add_curve("mouth_line", [(-0.049, -0.110, 1.612), (-0.030, -0.118, 1.602), (0.0, -0.122, 1.598),
                         (0.030, -0.118, 1.602), (0.049, -0.110, 1.612)], 0.0055, MATS["lip"], resolution=18)
add_sphere("lower_lip", (0, -0.115, 1.588), (0.030, 0.010, 0.008), MATS["skin_light"], segs=20, rings=8)
# faint smile creases
for sx in (-1, 1):
    add_curve(f"smile_crease_{sx}", [(sx * 0.056, -0.108, 1.616), (sx * 0.060, -0.104, 1.606)], 0.003, MATS["skin_dark"], resolution=8)

# ---- hair under the cap ---------------------------------------------------
add_sphere("hair_back", (0, 0.026, 1.705), (0.144, 0.120, 0.112), MATS["hair"], segs=28, rings=14)
for sx in (-1, 1):
    add_sphere(f"sideburn_{sx}", (sx * 0.126, -0.032, 1.716), (0.017, 0.038, 0.048), MATS["hair"], segs=18, rings=10)
    add_sphere(f"hair_side_{sx}", (sx * 0.116, 0.020, 1.748), (0.032, 0.066, 0.044), MATS["hair"], segs=18, rings=10)
# fringe tufts peeking under the bill
for i, (fx, fz, fsx, fsz, rz) in enumerate(((-0.075, 1.770, 0.038, 0.026, -18), (-0.030, 1.778, 0.040, 0.028, -8),
                                           (0.024, 1.776, 0.042, 0.026, 10), (0.072, 1.768, 0.036, 0.024, 20))):
    add_sphere(f"fringe_{i}", (fx, -0.112, fz), (fsx, 0.028, fsz), MATS["hair"], rot=(0, rz, 0), segs=18, rings=8)

# ---- olive baseball cap ---------------------------------------------------
add_loft("cap_crown", [
    (1.780, 0.163, 0.158, 2.15, 0, 0.004),
    (1.795, 0.163, 0.158, 2.15, 0, 0.004),
    (1.830, 0.153, 0.149, 2.10, 0, 0.004),
    (1.860, 0.126, 0.122, 2.05, 0, 0.004),
    (1.880, 0.078, 0.076, 2.00, 0, 0.004),
    (1.891, 0.025, 0.025, 2.00, 0, 0.004),
], MATS["olive"], segs=32)
# cap panel seams
for ang in (0, 60, 120, 180, 240, 300):
    t = math.radians(ang)
    sx, sy = math.sin(t), -math.cos(t)
    pts = []
    for z, r in ((1.800, 0.160), (1.840, 0.142), (1.868, 0.108), (1.886, 0.040)):
        pts.append((sx * r, 0.004 + sy * r * 0.97, z))
    add_curve(f"cap_seam_{ang}", pts, 0.0035, MATS["olive_dark"], resolution=10, bevel_res=1)
add_sphere("cap_button", (0, 0.004, 1.895), (0.022, 0.022, 0.010), MATS["olive_light"])
# front patch
add_box("cap_patch", (0, -0.154, 1.834), (0.085, 0.016, 0.040), MATS["olive_dark"], 0.012, rot=(-16, 0, 0), segments=2)
add_box("cap_patch_inner", (0, -0.164, 1.836), (0.062, 0.008, 0.024), MATS["olive_light"], 0.006, rot=(-16, 0, 0), segments=2)
# visor / bill (forward-only curved mesh with real thickness)
add_visor("cap_visor", MATS["olive_dark"])
# raised piping along the visor edge
add_curve("cap_visor_piping", [(u * 0.130, -0.136 - 0.180 * 0.90 * (1.0 - 0.20 * u * u) + 0.018 * u * u * 0.10,
                                1.794 - 0.008 * 0.90 - 0.026 * 0.81 - 0.010 * (u * u) * (0.35 + 0.65 * 0.90) + 0.004)
                               for u in (-0.92, -0.70, -0.40, 0.0, 0.40, 0.70, 0.92)],
          0.0045, MATS["olive"], resolution=12)

# ---- radio headset --------------------------------------------------------
for sx in (-1, 1):
    # earcup cushion + shell + face plate
    add_cyl(f"cup_cushion_{sx}", (sx * 0.156, 0.004, 1.665), 0.068, 0.048, MATS["rubber"], axis=(1, 0, 0), bevel=0.016)
    add_cyl(f"cup_shell_{sx}", (sx * 0.177, 0.004, 1.665), 0.061, 0.040, MATS["steel_dark"], axis=(1, 0, 0), bevel=0.014)
    add_cyl(f"cup_plate_{sx}", (sx * 0.197, 0.004, 1.665), 0.042, 0.018, MATS["steel"], axis=(1, 0, 0), bevel=0.012)
    add_torus(f"cup_ring_{sx}", (sx * 0.204, 0.004, 1.665), 0.036, 0.006, MATS["steel_light"], axis=(1, 0, 0), major_segs=22, minor_segs=6)
    add_sphere(f"cup_bolt_{sx}", (sx * 0.208, 0.004, 1.665), (0.006, 0.012, 0.012), MATS["steel_dark"], segs=12, rings=6)
    # yoke/hinge block above the cup
    add_box(f"cup_hinge_{sx}", (sx * 0.160, 0.004, 1.742), (0.030, 0.034, 0.050), MATS["steel_dark"], 0.009, segments=2)
    add_sphere(f"cup_hinge_pin_{sx}", (sx * 0.172, 0.004, 1.742), (0.010, 0.014, 0.014), MATS["steel_light"], segs=12, rings=6)
# headband over the cap
add_curve("headband", [(-0.160, 0.004, 1.742), (-0.160, 0.004, 1.815), (-0.118, 0.004, 1.880),
                       (-0.050, 0.004, 1.908), (0.0, 0.004, 1.914), (0.050, 0.004, 1.908),
                       (0.118, 0.004, 1.880), (0.160, 0.004, 1.815), (0.160, 0.004, 1.742)],
          0.014, MATS["steel_dark"], resolution=20, bevel_res=3)
add_curve("headband_highlight", [(-0.112, -0.004, 1.886), (-0.050, -0.006, 1.913), (0.0, -0.006, 1.919), (0.050, -0.006, 1.913)],
          0.004, MATS["steel_light"], resolution=18, bevel_res=1)
add_box("headband_adjuster", (0, 0.002, 1.921), (0.060, 0.040, 0.020), MATS["steel"], 0.008, segments=2)
# boom mic on the character's left (+X, viewer right)
add_curve("boom_mic", [(0.166, 0.012, 1.628), (0.170, -0.040, 1.600), (0.132, -0.112, 1.592), (0.076, -0.154, 1.598)],
          0.0065, MATS["steel_dark"], resolution=18, bevel_res=2)
add_sphere("boom_mic_tip", (0.060, -0.160, 1.598), (0.026, 0.015, 0.013), MATS["rubber"], rot=(0, 0, -18), segs=18, rings=8)
add_sphere("boom_mic_tip_glint", (0.050, -0.168, 1.602), (0.007, 0.004, 0.003), MATS["steel"], segs=10, rings=5)

# ===========================================================================
# MOP (group "mop", skinned to hand.R)
# ===========================================================================
set_ctx("hand.R", "mop")
M_TOP = Vector((-0.430, -0.075, 1.080))
M_BOT = Vector((-0.650, -0.200, 0.068))
M_HAND = Vector((-0.475, -0.100, 0.875))
# handle
add_cyl("mop_shaft", (M_TOP + M_BOT) / 2, 0.0155, (M_BOT - M_TOP).length, MATS["steel_light"], axis=(M_BOT - M_TOP), bevel=0.004)
# rubber grip at the top
add_cyl("mop_grip", M_TOP.lerp(M_BOT, 0.11), 0.0205, 0.180, MATS["rubber"], axis=(M_BOT - M_TOP), bevel=0.008)
add_torus("mop_grip_cap", M_TOP - (M_BOT - M_TOP).normalized() * 0.015, 0.022, 0.007, MATS["steel"], axis=(M_BOT - M_TOP), major_segs=18, minor_segs=6)
# couplers
for t in (0.28, 0.55, 0.80):
    add_cyl(f"mop_coupler_{t}", M_TOP.lerp(M_BOT, t), 0.024, 0.045, MATS["steel_dark"], axis=(M_BOT - M_TOP), bevel=0.007)
# socket
add_cyl("mop_socket", M_TOP.lerp(M_BOT, 0.955), 0.027, 0.070, MATS["steel"], axis=(M_BOT - M_TOP), bevel=0.010)
# head bar perpendicular to the shaft, horizontal
pdir = Vector((0.49, -0.872, 0.0)).normalized()
bar_center = Vector((-0.640, -0.198, 0.050))
bar_a = bar_center - pdir * 0.175
bar_b = bar_center + pdir * 0.175
add_limb("mop_bar", bar_a, bar_b, 0.030, 0.030, MATS["steel"], segs=20)
for t in (-0.14, -0.07, 0.0, 0.07, 0.14):
    p = bar_center + pdir * t
    add_torus(f"mop_clamp_{t}", p + Vector((0, 0, 0.002)), 0.032, 0.008, MATS["steel_dark"], axis=pdir, major_segs=16, minor_segs=6)
# cloth strands: two overlapping layers fanning from the bar toward the floor
strand_cols = [MATS["mop_dark"], MATS["mop_grey"], MATS["mop_light"], MATS["mop_grey"], MATS["mop_light"], MATS["mop_grey"], MATS["mop_dark"]]
for i, off in enumerate((-0.156, -0.104, -0.052, 0.0, 0.052, 0.104, 0.156)):
    root = bar_center + pdir * off + Vector((0, 0, -0.010))
    # strand fans out sideways and toward the front (-Y) at the tip
    tip = root + pdir * (off * 0.38) + Vector((0.020, -0.070, -0.036 - 0.014 * math.cos(i * 1.1)))
    tip.z = max(tip.z, 0.024)
    add_limb(f"mop_strand_{i}", root, tip, 0.035, 0.031, strand_cols[i], segs=16)
    add_sphere(f"mop_strand_tip_{i}", (tip.x, tip.y - 0.010, 0.022), (0.040, 0.048, 0.022), strand_cols[i], segs=16, rings=8)
# a second row of shorter, lighter strands peeking underneath
for i, off in enumerate((-0.130, -0.078, -0.026, 0.026, 0.078, 0.130)):
    root = bar_center + pdir * off + Vector((0.020, -0.032, -0.014))
    tip = root + pdir * (off * 0.26) + Vector((0.010, -0.085, -0.020))
    tip.z = max(tip.z, 0.022)
    add_limb(f"mop_strand_low_{i}", root, tip, 0.030, 0.027, MATS["mop_light"] if i % 2 else MATS["mop_grey"], segs=14)
    add_sphere(f"mop_strand_low_tip_{i}", (tip.x, tip.y - 0.012, 0.020), (0.034, 0.044, 0.020), MATS["mop_light"] if i % 2 else MATS["mop_grey"], segs=14, rings=7)
# violet clean-wash accent strands (ties to the purple mop identity)
for i, off in enumerate((-0.078, 0.026, 0.104)):
    root = bar_center + pdir * off + Vector((0.014, -0.050, -0.016))
    tip = root + pdir * (off * 0.30) + Vector((0.018, -0.095, -0.016))
    tip.z = max(tip.z, 0.022)
    add_limb(f"mop_strand_violet_{i}", root, tip, 0.021, 0.019, MATS["purple"], segs=12)
    add_sphere(f"mop_strand_violet_tip_{i}", (tip.x, tip.y - 0.012, 0.020), (0.027, 0.038, 0.018), MATS["purple"], segs=12, rings=6)

# ===========================================================================
# BUCKET / MOP TOTE (group "bucket", skinned to hand.L)
# ===========================================================================
set_ctx("hand.L", "bucket")
B_CX, B_CY, B_CZ = 0.565, -0.118, 0.580
# body
add_box("bucket_body", (B_CX, B_CY, B_CZ), (0.300, 0.220, 0.250), MATS["steel_dark"], 0.045, segments=4)
add_box("bucket_front_plate", (B_CX, B_CY - 0.114, B_CZ - 0.006), (0.190, 0.026, 0.150), MATS["steel"], 0.032, segments=4)
add_box("bucket_front_inset", (B_CX, B_CY - 0.130, B_CZ - 0.006), (0.140, 0.014, 0.105), MATS["steel_light"], 0.024, segments=3)
add_box("bucket_latch", (B_CX, B_CY - 0.140, B_CZ - 0.030), (0.046, 0.016, 0.050), MATS["steel_dark"], 0.012, segments=2)
add_box("bucket_latch_lip", (B_CX, B_CY - 0.150, B_CZ - 0.014), (0.032, 0.010, 0.012), MATS["steel_light"], 0.004, segments=1)
# left face pocket + rim details
add_box("bucket_side_pocket", (B_CX - 0.152, B_CY, B_CZ + 0.012), (0.022, 0.150, 0.110), MATS["steel"], 0.018, segments=3)
add_box("bucket_side_pocket_in", (B_CX - 0.164, B_CY, B_CZ + 0.012), (0.012, 0.118, 0.080), MATS["steel_dark"], 0.012, segments=2)
# corner rivets on the front plate
for dx, dz in ((-0.076, 0.058), (0.076, 0.058), (-0.076, -0.064), (0.076, -0.064)):
    add_sphere(f"bucket_rivet_{dx}_{dz}", (B_CX + dx, B_CY - 0.133, B_CZ + dz), 0.010, MATS["steel_light"], segs=12, rings=6)
# rim + open top with glowing clean water
rim_z = 0.712
add_box("bucket_rim", (B_CX, B_CY, rim_z), (0.336, 0.256, 0.044), MATS["steel"], 0.020, segments=3)
add_box("bucket_opening", (B_CX, B_CY, rim_z + 0.016), (0.270, 0.190, 0.030), MATS["steel_deep"], 0.020, segments=3)
add_sphere("bucket_water", (B_CX, B_CY, rim_z + 0.030), (0.118, 0.074, 0.010), MATS["water"], segs=24, rings=10)
# floating suds / cloth
add_sphere("bucket_foam1", (B_CX - 0.045, B_CY - 0.020, rim_z + 0.038), (0.036, 0.025, 0.012), MATS["water_light"], segs=16, rings=8)
add_sphere("bucket_foam2", (B_CX + 0.038, B_CY + 0.018, rim_z + 0.038), (0.028, 0.020, 0.011), MATS["water_light"], segs=16, rings=8)
add_sphere("bucket_foam3", (B_CX + 0.062, B_CY - 0.030, rim_z + 0.040), (0.016, 0.012, 0.008), MATS["white"], segs=12, rings=6)
add_sphere("bucket_rag", (B_CX + 0.070, B_CY + 0.046, rim_z + 0.040), (0.044, 0.030, 0.014), MATS["purple"], rot=(0, 0, 24), segs=16, rings=8)
# bottom bumper
add_box("bucket_bumper", (B_CX, B_CY, B_CZ - 0.128), (0.268, 0.190, 0.032), MATS["steel_deep"], 0.022, segments=3)
# side lugs
for sx in (-1, 1):
    add_cyl(f"bucket_lug_{sx}", (B_CX + sx * 0.156, B_CY, rim_z + 0.004), 0.030, 0.050, MATS["steel_dark"], axis=(1, 0, 0), bevel=0.008)
    add_torus(f"bucket_lug_ring_{sx}", (B_CX + sx * 0.176, B_CY, rim_z + 0.004), 0.022, 0.007, MATS["steel_light"], axis=(1, 0, 0), major_segs=16, minor_segs=6)
# wire handle arching up into the left glove (grip at about x=0.485,z=0.875)
add_curve("bucket_handle", [(B_CX - 0.160, B_CY, rim_z + 0.004), (B_CX - 0.158, B_CY - 0.004, 0.790),
                            (B_CX - 0.105, B_CY - 0.008, 0.866), (0.485, -0.108, 0.892),
                            (B_CX + 0.080, B_CY - 0.008, 0.870), (B_CX + 0.150, B_CY - 0.004, 0.795),
                            (B_CX + 0.160, B_CY, rim_z + 0.004)], 0.010, MATS["steel_light"], resolution=20, bevel_res=3)
# side strap / lanyard
add_curve("bucket_lanyard", [(B_CX + 0.172, B_CY, 0.690), (B_CX + 0.196, B_CY + 0.010, 0.620), (B_CX + 0.178, B_CY + 0.020, 0.548)],
          0.011, MATS["leather"], resolution=12, bevel_res=2)

# ===========================================================================
# ARMATURE
# ===========================================================================
arm_data = bpy.data.armatures.new("JanitorRig")
arm = bpy.data.objects.new("JanitorRig", arm_data)
scene.collection.objects.link(arm)
_activate(arm)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones


def bone(name, head, tail, parent=None, deform=True):
    b = eb.new(name)
    b.head = Vector(head)
    b.tail = Vector(tail)
    b.use_deform = deform
    if parent:
        b.parent = eb[parent]
    b.use_connect = False
    return b


bone("root", (0, 0, 0), (0, 0, 0.12), deform=False)
bone("hips", (0, 0, 0.93), (0, 0, 1.06), "root")
bone("spine", (0, 0, 1.06), (0, 0, 1.26), "hips")
bone("chest", (0, 0, 1.26), (0, 0, 1.455), "spine")
bone("neck", (0, 0, 1.455), (0, 0, 1.545), "chest")
bone("head", (0, 0, 1.545), (0, 0, 1.830), "neck")
for s, sx in SIDES.items():
    S, E, W, H = SH[s], EL[s], WR[s], HT[s]
    bone(f"shoulder.{s}", (sx * 0.055, 0, 1.425), S, "chest")
    bone(f"upper_arm.{s}", S, E, f"shoulder.{s}")
    bone(f"forearm.{s}", E, W, f"upper_arm.{s}")
    bone(f"hand.{s}", W, H, f"forearm.{s}")
    Hp, Kn, An, To = HIP[s], KNEE[s], ANK[s], TOE[s]
    bone(f"thigh.{s}", Hp, Kn, "hips")
    bone(f"shin.{s}", Kn, An, f"thigh.{s}")
    bone(f"foot.{s}", An, To, f"shin.{s}")
bpy.ops.object.mode_set(mode="OBJECT")

# ===========================================================================
# JOIN GROUPS + BIND
# ===========================================================================
def join_group(objs, name):
    # filter to objects still alive
    objs = [o for o in objs if o and o.name in bpy.data.objects]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    obj.data.name = name
    _activate(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


MESHES = []
for gname, mname in (("body", "Janitor_Body"), ("mop", "Janitor_Mop"), ("bucket", "Janitor_Bucket")):
    objs = GROUPS[gname]
    print(f"GROUP {gname}: {len(objs)} parts")
    mesh = join_group(objs, mname)
    mesh.parent = arm
    mesh.matrix_parent_inverse = Matrix.Identity(4)
    mod = mesh.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    # clean loose data
    MESHES.append(mesh)

BODY, MOP, BUCKET = MESHES
tri_total = 0
for mesh in MESHES:
    mesh.data.calc_loop_triangles()
    n = len(mesh.data.loop_triangles)
    tri_total += n
    print(f"MESH {mesh.name}: {len(mesh.data.vertices)} verts, {n} tris, {len(mesh.data.materials)} mats")
print(f"TOTAL TRIS: {tri_total}")

# ===========================================================================
# ANIMATION ACTIONS (Idle / Walk / MopSwing)
# ===========================================================================
arm.animation_data_create()
TRACKED_ROT = ["hips", "spine", "chest", "neck", "head", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R",
               "hand.L", "hand.R", "thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R"]
TRACKED_LOC = ["root", "hips"]


def reset_pose():
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)


def key_all(frame):
    for name in TRACKED_ROT:
        arm.pose.bones[name].keyframe_insert(data_path="rotation_euler", frame=frame)
    for name in TRACKED_LOC:
        arm.pose.bones[name].keyframe_insert(data_path="location", frame=frame)


def new_action(name):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    return act


def rotx(name, v):
    arm.pose.bones[name].rotation_euler.x = v


def roty(name, v):
    arm.pose.bones[name].rotation_euler.y = v


def rotz(name, v):
    arm.pose.bones[name].rotation_euler.z = v


# --- Idle (49 frames, 2 s loop) -------------------------------------------
new_action("Idle")
for f, ph in ((1, 0.0), (13, 1.0), (25, 0.0), (37, -1.0), (49, 0.0)):
    reset_pose()
    rotx("spine", 0.014 * ph)
    roty("chest", 0.018 * ph)
    rotx("chest", -0.010 * ph)
    roty("head", -0.040 * ph)
    rotx("head", 0.012 * ph)
    rotz("upper_arm.L", 0.022 * ph)
    rotz("upper_arm.R", -0.022 * ph)
    rotx("forearm.L", 0.020 * ph)
    rotx("forearm.R", 0.018 * ph)
    arm.pose.bones["hips"].location = (0, 0.004 * ph, 0)
    key_all(f)

# --- Walk (25 frames, 1 s loop) -------------------------------------------
new_action("Walk")
walk_keys = [
    # frame, swing (-1..+1), bob (0 = contact/low, 1 = passing/high)
    (1, 1.0, 0.0),
    (7, 0.0, 1.0),
    (13, -1.0, 0.0),
    (19, 0.0, 1.0),
]
for f, sw, bob in walk_keys:
    reset_pose()
    # sw: +1 -> left leg forward; -1 -> right leg forward
    rotx("thigh.L", 0.42 * sw)
    rotx("thigh.R", -0.42 * sw)
    # bend the trailing knee as it lifts
    rotx("shin.L", -0.50 * max(0.0, -sw) - 0.10 * max(0.0, sw))
    rotx("shin.R", -0.50 * max(0.0, sw) - 0.10 * max(0.0, -sw))
    rotx("foot.L", 0.12 * sw)
    rotx("foot.R", -0.12 * sw)
    # counter-swing arms (props are held, so keep the swing moderate)
    rotx("upper_arm.L", -0.16 * sw)
    rotx("upper_arm.R", 0.14 * sw)
    rotx("forearm.L", 0.10 + 0.06 * sw)
    rotx("forearm.R", 0.10 - 0.06 * sw)
    roty("chest", 0.05 * sw)
    roty("hips", -0.04 * sw)
    rotx("spine", 0.05)
    arm.pose.bones["hips"].location = (0.0, -0.004 - 0.022 * (1.0 - bob), 0.0)
    key_all(f)
# closing frame mirrors frame 1
reset_pose()
rotx("thigh.L", 0.42)
rotx("thigh.R", -0.42)
rotx("shin.L", -0.10)
rotx("shin.R", -0.10)
rotx("foot.L", 0.12)
rotx("foot.R", -0.12)
rotx("upper_arm.L", -0.16)
rotx("upper_arm.R", 0.14)
rotx("forearm.L", 0.16)
rotx("forearm.R", 0.04)
roty("chest", 0.05)
roty("hips", -0.04)
rotx("spine", 0.05)
arm.pose.bones["hips"].location = (0.0, -0.004, 0.0)
key_all(25)

# --- MopSwing (25 frames, 1 s loop) ---------------------------------------
new_action("MopSwing")
swing_keys = [
    # frame, torso twist, forward lean, upper_arm.R.x, upper_arm.R.z, forearm.R.x, upper_arm.L.x
    (1, 0.26, -0.12, 0.60, 0.12, 0.30, 0.06),
    (7, 0.10, -0.08, 0.30, 0.05, 0.20, 0.03),
    (13, -0.20, -0.04, -0.26, -0.08, 0.06, -0.04),
    (19, -0.27, -0.02, -0.42, -0.10, 0.02, -0.06),
    (25, 0.26, -0.12, 0.60, 0.12, 0.30, 0.06),
]
for f, twist, lean, arm_r_x, arm_r_z, fore_r_x, arm_l_x in swing_keys:
    reset_pose()
    roty("spine", twist * 0.40)
    roty("chest", twist * 0.60)
    roty("head", -twist * 0.40)
    rotx("spine", lean * 0.50)
    rotx("chest", lean * 0.50)
    rotx("head", 0.08)
    # right arm drives the mop; left arm keeps the bucket steady with a small counterbalance
    rotx("upper_arm.R", arm_r_x)
    rotz("upper_arm.R", arm_r_z)
    rotx("forearm.R", fore_r_x)
    rotx("upper_arm.L", arm_l_x)
    rotz("upper_arm.L", -0.06)
    rotx("forearm.L", 0.18)
    rotx("thigh.L", 0.08)
    rotx("thigh.R", -0.06)
    rotx("shin.L", -0.10)
    rotx("shin.R", -0.06)
    arm.pose.bones["hips"].location = (0.0, -0.010 + 0.010 * twist, 0.0)
    key_all(f)

# leave Idle as the active action, rest pose at frame 1 when not rendering
arm.animation_data.action = bpy.data.actions["Idle"]
scene.frame_set(1)

# ===========================================================================
# STUDIO (lights, camera, backdrop) — saved in .blend for easy re-rendering
# ===========================================================================
studio = bpy.data.collections.new("Studio")
scene.collection.children.link(studio)


def link_studio(obj):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    studio.objects.link(obj)
    return obj


# world
world = bpy.data.worlds.new("JanitorStudioWorld")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.035, 0.028, 0.060, 1.0)
bg.inputs[1].default_value = 0.55
scene.world = world

# backdrop cyclorama (floor + curved-ish wall) — hidden for transparent turnaround renders
bpy.ops.mesh.primitive_plane_add(size=18, location=(0, 0, 0.0))
floor = bpy.context.object
floor.name = "Studio_Floor"
fm = M("studio_floor", "#221A36", rough=0.82)
floor.data.materials.append(fm)
link_studio(floor)
# subtle grid ring on floor? skip, keep clean

# lights
def area_light(name, loc, energy, color, size, target=(0, 0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.color = color
    ld.shape = "DISK"
    ld.size = size
    ob = bpy.data.objects.new(name, ld)
    studio.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


area_light("Key_Area", (-2.6, -3.2, 3.4), 650, (1.0, 0.93, 0.82), 3.0)
area_light("Fill_Area", (3.2, -2.4, 2.2), 240, (0.72, 0.82, 1.0), 2.8)
area_light("Rim_Area", (1.4, 3.4, 3.0), 720, (1.0, 0.82, 0.60), 2.2)
area_light("Top_Area", (0.0, 0.3, 4.2), 220, (1.0, 1.0, 1.0), 2.5)

# camera
cam_data = bpy.data.cameras.new("JanitorCam")
cam = bpy.data.objects.new("JanitorCam", cam_data)
studio.objects.link(cam)
scene.camera = cam

# render color management: Khronos PBR Neutral keeps the reference palette saturated
try:
    scene.view_settings.view_transform = "Khronos PBR Neutral"
except Exception:
    scene.view_settings.view_transform = "Standard"
try:
    scene.view_settings.look = "None"
except Exception:
    pass
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0


def look_at(cam_obj, loc, target, lens=70.0, ortho=None):
    cam_obj.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if ortho is not None:
        cam_obj.data.type = "ORTHO"
        cam_obj.data.ortho_scale = ortho
    else:
        cam_obj.data.type = "PERSP"
        cam_obj.data.lens = lens


def render_still(name, loc, target, res=(900, 1100), lens=72.0, ortho=None, transparent=True, ground=False, exposure=0.0):
    scene.camera = cam
    look_at(cam, loc, target, lens=lens, ortho=ortho)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.film_transparent = transparent
    scene.view_settings.exposure = exposure
    floor.hide_render = not ground
    # hide floor for transparent turnarounds; ensure shadows still come from lights for ground shots
    scene.render.filepath = str(RENDER_DIR / name)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {name}")


# Save the source scene BEFORE switching poses (Idle frame 1, camera hero pose, floor visible)
look_at(cam, (3.10, -5.20, 1.62), (0.0, -0.02, 0.97), lens=78.0)
scene.render.resolution_x, scene.render.resolution_y = 1100, 1400
scene.render.film_transparent = False
floor.hide_render = False
scene.render.filepath = str(RENDER_DIR / "hero.png")
scene.frame_set(1)
blend_path = OUT_DIR / "janitor_3d.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print(f"SAVED {blend_path}")

# ---- exports ---------------------------------------------------------------
if not args.skip_export:
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for m in MESHES:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm
    glb_path = OUT_DIR / "janitor_3d.glb"
    export_kwargs = dict(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_skins=True,
        export_morph=False,
        export_cameras=False,
        export_lights=False,
        export_materials="EXPORT",
    )
    try:
        bpy.ops.export_scene.gltf(**export_kwargs)
    except TypeError as exc:
        print("GLTF export retry without optional options:", exc)
        for k in ("export_animation_mode", "export_morph", "export_materials"):
            export_kwargs.pop(k, None)
        bpy.ops.export_scene.gltf(**export_kwargs)
    print(f"EXPORTED {glb_path} ({glb_path.stat().st_size} bytes)")

# ---- renders ---------------------------------------------------------------
if not args.skip_renders:
    # transparent turnaround renders (orthographic, shared framing)
    render_still("front.png", (0.0, -7.0, 0.98), (-0.04, 0.0, 0.98), res=(820, 1060), ortho=2.12, transparent=True, exposure=0.0)
    render_still("three_quarter.png", (3.55, -5.7, 1.60), (-0.02, 0.0, 0.95), res=(820, 1060), ortho=2.12, transparent=True, exposure=0.0)
    render_still("side.png", (-7.0, 0.0, 0.98), (0.0, -0.02, 0.98), res=(820, 1060), ortho=2.12, transparent=True, exposure=0.0)
    render_still("back.png", (0.0, 7.0, 0.98), (0.0, 0.0, 0.98), res=(820, 1060), ortho=2.12, transparent=True, exposure=0.0)
    # head close-up
    render_still("head.png", (1.25, -3.0, 1.86), (0.0, -0.02, 1.69), res=(900, 900), lens=95.0, transparent=True, exposure=0.0)
    # dark studio beauty shot on the floor
    render_still("hero.png", (3.10, -5.20, 1.62), (0.0, -0.02, 0.97), res=(1100, 1400), lens=78.0, transparent=False, ground=True, exposure=0.0)
    # 3/4 walking pose snapshot (mid-stride)
    arm.animation_data.action = bpy.data.actions["Walk"]
    scene.frame_set(10)
    render_still("action_walk.png", (3.55, -5.7, 1.60), (-0.06, 0.0, 0.95), res=(900, 1060), ortho=2.25, transparent=True, exposure=0.0)
    # mop swing pose snapshot (strike frame)
    arm.animation_data.action = bpy.data.actions["MopSwing"]
    scene.frame_set(1)
    render_still("action_mopswing.png", (3.55, -5.7, 1.60), (-0.09, 0.0, 0.95), res=(900, 1060), ortho=2.35, transparent=True, exposure=0.0)
    arm.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_set(1)

print("JANITOR_3D_DONE")
