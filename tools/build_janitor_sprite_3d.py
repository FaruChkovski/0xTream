"""Build, rig, animate and render the Night-Shift Janitor 2.5D sprite set in Blender.

Run inside Blender (via the Blender MCP server or `blender -b -P`):

    STAGE = "build"   # build scene, save .blend, render attack_03 test frame
    STAGE = "all"     # build scene and render every frame
    STAGE = "render"  # render every frame from the already-built scene

Outputs: art_src/blender_renders/night_shift_janitor/<action>_<frame:02d>.png
"""
from __future__ import annotations

import math
import os
import time

import bmesh
import bpy
from mathutils import Matrix, Vector

STAGE = globals().get("STAGE", "all")
ROOT = r"D:\Godot\new Game\0xTream"
OUT_DIR = os.path.join(ROOT, "art_src", "blender_renders", "night_shift_janitor")
BLEND_PATH = os.path.join(OUT_DIR, "night_shift_janitor.blend")

RES = 512
FPS = 12
PITCH_DEG = 50.0
PITCH = math.radians(PITCH_DEG)
RIGHT = Vector((1.0, 0.0, 0.0))
UP = Vector((0.0, math.sin(PITCH), math.cos(PITCH)))
LOOK = Vector((0.0, math.cos(PITCH), -math.sin(PITCH)))  # camera view direction

CORE_ACTIONS = {"idle": 4, "run": 6, "attack": 4, "hurt": 2}
NEW_ACTIONS = {
    "mop_combo_1": 4,
    "mop_combo_2": 4,
    "mop_combo_3": 5,
    "bucket_combo_1": 3,
    "bucket_combo_2": 4,
    "mop_spin": 6,
    "bucket_slam": 5,
    "soap_dash": 3,
    "victory": 4,
    "defeat": 4,
}
ACTIONS = {**CORE_ACTIONS, **NEW_ACTIONS}
LOOPING_ACTIONS = {"idle", "run", "victory"}


# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------

def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h: str):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


MATS = {}


def make_emit(name: str, hexcol: str):
    col = hex_lin(hexcol)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*col, 1.0)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (240, 0)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (0, 0)
    em.inputs["Color"].default_value = (*col, 1.0)
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def build_palette():
    palette = {
        "purple": "#8B5CF6",
        "purple_mid": "#6D46D9",
        "purple_dark": "#4C3494",
        "purple_deep": "#2F2158",
        "purple_light": "#C4B5FD",
        "glow": "#DDD6FE",
        "gold": "#F59E0B",
        "gold_light": "#FCD34D",
        "gold_dark": "#B45309",
        "ink": "#14101C",
        "skin": "#F2C29B",
        "skin_dark": "#D6966C",
        "glove": "#8C5A32",
        "boot": "#7A4A2C",
        "boot_dark": "#3A2417",
        "olive": "#77843F",
        "olive_dark": "#4F5C2B",
        "white": "#FAF6EE",
        "soap": "#F3EEFF",
        "mouth": "#3B1F1A",
        "smear": "#E9D5FF",
        "smear_core": "#FFFFFF",
        "flash": "#FDE68A",
        "flash_core": "#FFFFFF",
        "cyan": "#67E8F9",
        "cyan_light": "#CFFAFE",
        "aura": "#E9D5FF",
        "purple_arc": "#8B5CF6",
    }
    for k, v in palette.items():
        MATS[k] = make_emit(k, v)
    # Inverted hull ink: backface culled so only the far faces show as outline.
    MATS["ink"].use_backface_culling = True


# ---------------------------------------------------------------------------
# Scene reset / collections
# ---------------------------------------------------------------------------

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for seq in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.materials,
                bpy.data.cameras, bpy.data.lights, bpy.data.actions, bpy.data.worlds):
        for block in list(seq):
            try:
                seq.remove(block)
            except Exception:
                pass


COLS = {}


def setup_collections(scene):
    for name in ("Rig", "Mesh", "Camera_Rig"):
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
        COLS[name] = col


# ---------------------------------------------------------------------------
# Mesh building helpers (bmesh, no operators)
# ---------------------------------------------------------------------------

PARTS = {"Body": [], "Mop": [], "Bucket": []}


def _finish(bm, name, mat, bone, group, smooth=False):
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    mesh.materials.append(mat)
    COLS["Mesh"].objects.link(obj)
    if bone:
        vg = obj.vertex_groups.new(name=bone)
        vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    PARTS[group].append(obj)
    return obj


def _rot_matrix(rot_deg):
    if not rot_deg:
        return Matrix.Identity(4)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    return (Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X"))


def add_box(name, loc, size, mat, bone, group="Body", bevel=0.04, rot=None, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bevel = min(bevel, min(size) * 0.49)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="OFFSET",
                        segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    M = Matrix.Translation(Vector(loc)) @ _rot_matrix(rot)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def add_sphere(name, loc, radii, mat, bone, group="Body", segments=18, rings=12, rot=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    M = Matrix.Translation(Vector(loc)) @ _rot_matrix(rot)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def add_cylinder(name, p1, p2, r1, r2, mat, bone, group="Body", segments=14, smooth=True):
    p1 = Vector(p1)
    p2 = Vector(p2)
    d = p2 - p1
    length = d.length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                          radius1=r1, radius2=r2, depth=length)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    M = Matrix.Translation((p1 + p2) * 0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def add_torus(name, center, major, minor, mat, bone, group="Body", axis=(0, 0, 1),
              major_seg=24, minor_seg=8, arc_start=0.0, arc_end=2.0 * math.pi, smooth=True):
    closed = abs((arc_end - arc_start) - 2.0 * math.pi) < 1e-4
    bm = bmesh.new()
    count = major_seg if closed else major_seg + 1
    rings = []
    for i in range(count):
        if closed:
            ang = 2.0 * math.pi * i / major_seg
        else:
            ang = arc_start + (arc_end - arc_start) * i / major_seg
        ca, sa = math.cos(ang), math.sin(ang)
        ring = []
        for j in range(minor_seg):
            b = 2.0 * math.pi * j / minor_seg
            rr = major + minor * math.cos(b)
            ring.append(bm.verts.new((rr * ca, rr * sa, minor * math.sin(b))))
        rings.append(ring)
    seg_count = count if closed else count - 1
    for i in range(seg_count):
        r0 = rings[i]
        r1 = rings[(i + 1) % count]
        for j in range(minor_seg):
            bm.faces.new((r0[j], r0[(j + 1) % minor_seg], r1[(j + 1) % minor_seg], r1[j]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    M = Matrix.Translation(Vector(center)) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def overlay_point(u, w, depth):
    """Point on the camera-facing overlay plane that projects to screen (u, w)."""
    return RIGHT * u + UP * w - LOOK * depth


def add_overlay_poly(name, points2d, depth, mat, group=None):
    bm = bmesh.new()
    verts = [bm.verts.new(overlay_point(u, w, depth)) for u, w in points2d]
    face = bm.faces.new(verts)
    bmesh.ops.triangulate(bm, faces=[face])
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(MATS[mat])
    obj = bpy.data.objects.new(name, mesh)
    COLS["Mesh"].objects.link(obj)
    if group is not None:
        PARTS[group].append(obj)
    return obj


def build_star(name, center_uw, radius, inner_ratio, depth, mat, points=4):
    pts = []
    cu, cw = center_uw
    for i in range(points * 2):
        ang = math.pi / 2 + math.pi * i / points
        r = radius if i % 2 == 0 else radius * inner_ratio
        pts.append((cu + r * math.cos(ang), cw + r * math.sin(ang)))
    return add_overlay_poly(name, pts, depth, mat)


def build_ribbon(name, center_uw, radius, width, a0_deg, a1_deg, depth, mat, segments=36):
    """Tapered crescent ribbon in the camera plane."""
    cu, cw = center_uw
    bm = bmesh.new()
    rings = []
    for i in range(segments + 1):
        t = i / segments
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * t)
        taper = math.sin(math.pi * t) ** 0.55 if 0.0 < t < 1.0 else 0.0
        half = max(0.002, width * 0.5 * taper)
        ro = radius + half
        ri = radius - half
        vo = bm.verts.new(overlay_point(cu + ro * math.cos(ang), cw + ro * math.sin(ang), depth))
        vi = bm.verts.new(overlay_point(cu + ri * math.cos(ang), cw + ri * math.sin(ang), depth))
        rings.append((vi, vo))
    for i in range(segments):
        vi0, vo0 = rings[i]
        vi1, vo1 = rings[i + 1]
        try:
            bm.faces.new((vi0, vo0, vo1, vi1))
        except ValueError:
            pass
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(MATS[mat])
    obj = bpy.data.objects.new(name, mesh)
    COLS["Mesh"].objects.link(obj)
    return obj


def _new_overlay_obj(bm, name, mats, depth=None):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(MATS[m])
    obj = bpy.data.objects.new(name, mesh)
    COLS["Mesh"].objects.link(obj)
    return obj


def build_disc(name, center_uw, rx, ry, depth, mat, segments=22, rot_deg=0.0):
    cu, cw = center_uw
    bm = bmesh.new()
    c = bm.verts.new(overlay_point(cu, cw, depth))
    ring = []
    rot = math.radians(rot_deg)
    for i in range(segments):
        a = 2.0 * math.pi * i / segments + rot
        ring.append(bm.verts.new(overlay_point(cu + rx * math.cos(a), cw + ry * math.sin(a), depth)))
    for i in range(segments):
        bm.faces.new((c, ring[i], ring[(i + 1) % segments]))
    return _new_overlay_obj(bm, name, [mat])


def build_ring(name, center_uw, rx, ry, thickness, depth, mat, a0_deg=0.0, a1_deg=360.0,
               segments=56, taper=False, rot_deg=0.0):
    """Elliptical ring / arc in the camera plane. Angles in degrees, 0=right, 90=up."""
    cu, cw = center_uw
    full = abs((a1_deg - a0_deg) - 360.0) < 1e-4
    n = segments if full else segments + 1
    bm = bmesh.new()
    rings = []
    rot = math.radians(rot_deg)
    for i in range(n):
        t = i / segments
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * t) + rot
        th = thickness
        if taper and not full:
            th *= max(0.03, math.sin(math.pi * t) ** 0.6)
        half = th * 0.5
        rox, roy = rx + half, ry + half
        rix, riy = max(0.001, rx - half), max(0.001, ry - half)
        vo = bm.verts.new(overlay_point(cu + rox * math.cos(ang), cw + roy * math.sin(ang), depth))
        vi = bm.verts.new(overlay_point(cu + rix * math.cos(ang), cw + riy * math.sin(ang), depth))
        rings.append((vi, vo))
    segs = n if full else n - 1
    for i in range(segs):
        vi0, vo0 = rings[i]
        vi1, vo1 = rings[(i + 1) % len(rings)]
        try:
            bm.faces.new((vi0, vo0, vo1, vi1))
        except ValueError:
            pass
    return _new_overlay_obj(bm, name, [mat])


def build_streak(name, p0, p1, width, depth, mat, point_taper=True):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    L = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    h0 = width * 0.5
    h1 = width * 0.12 if point_taper else width * 0.5
    pts = [(x0 + nx * h0, y0 + ny * h0), (x1 + nx * h1, y1 + ny * h1),
           (x1 - nx * h1, y1 - ny * h1), (x0 - nx * h0, y0 - ny * h0)]
    return add_overlay_poly(name, pts, depth, mat)


def build_bubbles(name, bubbles, depth, fill_mat="cyan_light", outline_mat="white", outline_mult=1.18):
    """One mesh, two materials (inner fill + white ring outline) for a group of soap bubbles."""
    bm = bmesh.new()
    for (cu, cw, r) in bubbles:
        segs = 20
        c = bm.verts.new(overlay_point(cu, cw, depth))
        ri = r * 0.74
        inner = []
        outer = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            inner.append(bm.verts.new(overlay_point(cu + ri * math.cos(a), cw + ri * math.sin(a), depth)))
            outer.append(bm.verts.new(overlay_point(cu + r * math.cos(a), cw + r * math.sin(a), depth)))
        for i in range(segs):
            j = (i + 1) % segs
            f1 = bm.faces.new((c, inner[i], inner[j]))
            f1.material_index = 0
            f2 = bm.faces.new((inner[i], outer[i], outer[j], inner[j]))
            f2.material_index = 1
    return _new_overlay_obj(bm, name, [fill_mat, outline_mat])


def build_star_group(name, stars, depth, mat):
    """stars: list of (u, w, radius, inner_ratio, points)."""
    bm = bmesh.new()
    for (cu, cw, rad, inner, points) in stars:
        pts = []
        for i in range(points * 2):
            ang = math.pi / 2 + math.pi * i / points
            r = rad if i % 2 == 0 else rad * inner
            pts.append((cu + r * math.cos(ang), cw + r * math.sin(ang)))
        vs = [bm.verts.new(overlay_point(u, w, depth)) for u, w in pts]
        f = bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    return _new_overlay_obj(bm, name, [mat])


# ---------------------------------------------------------------------------
# Character geometry
# ---------------------------------------------------------------------------

def build_geometry():
    # ---- pelvis / belt -----------------------------------------------------
    add_box("hips", (0, 0.0, 0.84), (0.68, 0.46, 0.28), "purple_dark", "pelvis", bevel=0.10)
    add_box("belt", (0, -0.01, 0.905), (0.73, 0.49, 0.10), "boot_dark", "pelvis", bevel=0.04)
    add_box("buckle", (0, -0.265, 0.905), (0.19, 0.07, 0.16), "gold", "pelvis", bevel=0.04)
    add_box("buckle_core", (0, -0.305, 0.905), (0.09, 0.035, 0.08), "gold_light", "pelvis", bevel=0.02)
    for sx, suffix in ((1, "L"), (-1, "R")):
        add_box(f"pouch.{suffix}", (sx * 0.31, -0.10, 0.85), (0.14, 0.17, 0.17), "glove", "pelvis", bevel=0.045)

    # ---- spine / lower torso ----------------------------------------------
    add_box("torso_lower", (0, 0.0, 1.065), (0.70, 0.47, 0.32), "purple", "spine", bevel=0.11)
    add_box("apron_lower", (0, -0.245, 1.055), (0.44, 0.075, 0.34), "purple_deep", "spine", bevel=0.035)
    add_box("apron_lower_trim", (0, -0.286, 0.91), (0.40, 0.025, 0.045), "gold", "spine", bevel=0.012)

    # ---- chest -------------------------------------------------------------
    add_box("torso_upper", (0, 0.0, 1.29), (0.82, 0.52, 0.37), "purple", "chest", bevel=0.12)
    add_box("apron_bib", (0, -0.27, 1.235), (0.42, 0.075, 0.31), "purple_deep", "chest", bevel=0.035)
    for sx in (-1, 1):
        add_sphere(f"bib_button_{sx}", (sx * 0.155, -0.315, 1.35), (0.042, 0.03, 0.042), "gold", "chest", segments=12, rings=8)
    # chest badge + mop emblem on viewer right
    add_box("chest_patch", (0.26, -0.255, 1.35), (0.15, 0.045, 0.11), "gold", "chest", bevel=0.03)
    add_box("chest_patch_inner", (0.26, -0.283, 1.35), (0.09, 0.025, 0.06), "purple_deep", "chest", bevel=0.015)
    add_box("chest_patch_detail", (-0.255, -0.265, 1.345), (0.16, 0.045, 0.085), "purple_light", "chest", bevel=0.025)
    add_box("chest_patch_stripe", (-0.255, -0.293, 1.345), (0.10, 0.02, 0.03), "gold", "chest", bevel=0.01)
    add_torus("collar", (0, 0.0, 1.435), 0.175, 0.042, "purple_deep", "chest", axis=(0, 0, 1), major_seg=20, minor_seg=8)

    # ---- neck / head -------------------------------------------------------
    add_cylinder("neck", (0, 0.0, 1.42), (0, 0.0, 1.58), 0.125, 0.12, "skin_dark", "neck", segments=14)
    add_sphere("head", (0, -0.02, 1.73), (0.30, 0.275, 0.27), "skin", "head", segments=24, rings=16)
    add_sphere("jaw", (0, -0.105, 1.60), (0.215, 0.205, 0.14), "skin", "head", segments=18, rings=12)
    add_sphere("nose", (0, -0.310, 1.665), (0.085, 0.085, 0.075), "skin_dark", "head", segments=14, rings=10)
    for sx, suffix in ((1, "L"), (-1, "R")):
        add_sphere(f"ear.{suffix}", (sx * 0.29, 0.0, 1.70), (0.06, 0.09, 0.10), "skin", "head", segments=12, rings=8)
    # eyes (kept low on the face so they stay visible from the 50-degree camera)
    for sx, suffix in ((1, "L"), (-1, "R")):
        add_sphere(f"eye_white.{suffix}", (sx * 0.105, -0.275, 1.715), (0.070, 0.036, 0.080), "white", "head", segments=14, rings=10)
        add_sphere(f"pupil.{suffix}", (sx * 0.095, -0.307, 1.708), (0.032, 0.02, 0.042), "ink", "head", segments=12, rings=8)
        add_box(f"brow.{suffix}", (sx * 0.105, -0.28, 1.80), (0.125, 0.04, 0.032), "ink", "head",
                bevel=0.012, rot=(0, -sx * 16, 0))
    # mouth + one gold tooth
    add_box("mouth", (0.005, -0.31, 1.60), (0.15, 0.035, 0.034), "mouth", "head", bevel=0.012)
    add_box("tooth", (0.045, -0.333, 1.603), (0.045, 0.022, 0.034), "gold_light", "head", bevel=0.01)
    # cap (raised crown + short upturned visor so the face reads from above)
    add_cylinder("cap_band", (0, 0.005, 1.845), (0, 0.005, 1.915), 0.305, 0.30, "olive_dark", "head", segments=24)
    add_sphere("cap_crown", (0, 0.01, 1.925), (0.31, 0.30, 0.17), "olive", "head", segments=24, rings=14)
    add_box("cap_brim", (0, -0.25, 1.87), (0.44, 0.17, 0.06), "olive", "head", bevel=0.028, rot=(-20, 0, 0))
    add_sphere("cap_badge", (0, -0.245, 1.95), (0.062, 0.038, 0.062), "gold", "head", segments=12, rings=8)
    add_sphere("cap_badge_core", (0, -0.272, 1.95), (0.030, 0.02, 0.030), "gold_light", "head", segments=10, rings=6)

    # ---- arms --------------------------------------------------------------
    joints = {
        "L": {"S": (0.40, 0.0, 1.35), "E": (0.63, -0.06, 1.17), "W": (0.66, -0.26, 1.03), "H": (0.68, -0.34, 0.96)},
        "R": {"S": (-0.40, 0.0, 1.35), "E": (-0.63, -0.06, 1.17), "W": (-0.66, -0.26, 1.03), "H": (-0.68, -0.34, 0.96)},
    }
    for side, sx in (("L", 1), ("R", -1)):
        j = joints[side]
        S, E, W, H = [Vector(j[k]) for k in ("S", "E", "W", "H")]
        # shoulder pad (gold epaulet)
        add_sphere(f"shoulder_pad.{side}", (sx * 0.43, 0.0, 1.39), (0.185, 0.185, 0.115), "gold", "shoulder." + side, segments=16, rings=10)
        add_sphere(f"shoulder_pad_core.{side}", (sx * 0.45, -0.02, 1.42), (0.11, 0.11, 0.07), "gold_light", "shoulder." + side, segments=14, rings=8)
        # upper arm sleeve + hazard band
        add_cylinder(f"upper_arm.{side}", S, E, 0.15, 0.13, "purple", "upper_arm." + side)
        band_p = S.lerp(E, 0.72)
        band_q = S.lerp(E, 0.86)
        add_cylinder(f"arm_band.{side}", band_p, band_q, 0.145, 0.14, "gold", "upper_arm." + side)
        # forearm sleeve + gold cuff + glove
        add_cylinder(f"forearm.{side}", E, W, 0.13, 0.105, "purple_dark", "forearm." + side)
        add_sphere(f"cuff.{side}", W, (0.125, 0.125, 0.10), "gold", "forearm." + side, rot=(35, 0, 0), segments=14, rings=8)
        add_sphere(f"glove.{side}", H, (0.135, 0.15, 0.125), "glove", "hand." + side, segments=16, rings=10)
        add_sphere(f"thumb.{side}", H + Vector((-sx * 0.10, -0.06, 0.045)), (0.062, 0.075, 0.065), "glove", "hand." + side, segments=12, rings=8)

    # ---- legs --------------------------------------------------------------
    for side, sx in (("L", 1), ("R", -1)):
        hip = (sx * 0.20, 0.0, 0.84)
        knee = (sx * 0.215, 0.0, 0.50)
        ankle = (sx * 0.22, 0.0, 0.17)
        add_cylinder(f"thigh.{side}", hip, knee, 0.175, 0.155, "purple_dark", "thigh." + side)
        add_cylinder(f"shin.{side}", knee, ankle, 0.145, 0.12, "purple_mid", "shin." + side)
        add_sphere(f"knee_pad.{side}", (sx * 0.22, -0.105, 0.505), (0.135, 0.085, 0.14), "gold", "shin." + side, segments=16, rings=10)
        # chunky boot + sole + gold toe cap
        add_box(f"boot.{side}", (sx * 0.22, -0.075, 0.135), (0.30, 0.47, 0.23), "boot", "foot." + side, bevel=0.075)
        add_box(f"sole.{side}", (sx * 0.22, -0.08, 0.038), (0.325, 0.49, 0.076), "boot_dark", "foot." + side, bevel=0.028)
        add_box(f"toe_cap.{side}", (sx * 0.22, -0.292, 0.13), (0.255, 0.085, 0.145), "gold", "foot." + side, bevel=0.04)
        add_box(f"boot_cuff.{side}", (sx * 0.22, -0.01, 0.245), (0.28, 0.30, 0.065), "boot_dark", "foot." + side, bevel=0.025)

    # ---- mop (bone weapon_mop) --------------------------------------------
    MX, MY = -0.72, -0.36
    add_cylinder("mop_shaft", (MX, MY, 0.38), (MX, MY, 1.90), 0.042, 0.038, "gold", "weapon_mop", group="Mop", segments=12)
    add_cylinder("mop_grip", (MX, MY, 0.86), (MX, MY, 1.08), 0.056, 0.056, "purple_deep", "weapon_mop", group="Mop", segments=12)
    add_sphere("mop_cap", (MX, MY, 1.92), (0.075, 0.075, 0.075), "gold_light", "weapon_mop", group="Mop", segments=14, rings=10)
    add_cylinder("mop_collar", (MX, MY, 0.36), (MX, MY, 0.44), 0.085, 0.075, "gold_dark", "weapon_mop", group="Mop", segments=14)
    add_torus("mop_collar_ring", (MX, MY, 0.44), 0.10, 0.035, "gold_light", "weapon_mop", group="Mop", axis=(0, 0, 1), major_seg=18, minor_seg=8)
    root = Vector((MX, MY, 0.39))
    strand_tips = [
        (-0.21, 0.00, 0.10), (-0.14, -0.07, 0.075), (-0.07, 0.065, 0.06),
        (0.00, -0.01, 0.05), (0.07, 0.06, 0.06), (0.14, -0.065, 0.075), (0.21, 0.00, 0.10),
    ]
    strand_mats = ["purple_light", "purple", "glow", "purple_light", "glow", "purple", "purple_light"]
    for i, ((dx, dy, tz), m) in enumerate(zip(strand_tips, strand_mats)):
        tip = Vector((MX + dx, MY + dy, tz))
        add_cylinder(f"mop_strand_{i}", root, tip, 0.070, 0.052, m, "weapon_mop", group="Mop", segments=8)
        add_sphere(f"mop_tip_{i}", tip, (0.068, 0.068, 0.052), m, "weapon_mop", group="Mop", segments=10, rings=7)
    # little gold sparkles around the mop head
    add_sphere("mop_spark_1", (MX - 0.30, MY - 0.08, 0.33), (0.045, 0.045, 0.045), "gold_light", "weapon_mop", group="Mop", segments=10, rings=6)
    add_sphere("mop_spark_2", (MX + 0.31, MY - 0.06, 0.42), (0.032, 0.032, 0.032), "glow", "weapon_mop", group="Mop", segments=10, rings=6)

    # ---- bucket shield (bone shield_bucket) -------------------------------
    BX, BY, BZ = 0.80, -0.44, 1.03
    add_cylinder("bucket_body", (BX, BY + 0.10, BZ), (BX, BY - 0.11, BZ), 0.205, 0.275, "purple_deep", "shield_bucket", group="Bucket", segments=24)
    add_cylinder("bucket_face", (BX, BY - 0.105, BZ), (BX, BY - 0.125, BZ), 0.240, 0.235, "purple_mid", "shield_bucket", group="Bucket", segments=24)
    add_torus("bucket_rim", (BX, BY - 0.125, BZ), 0.275, 0.050, "gold", "shield_bucket", group="Bucket", axis=(0, -1, 0), major_seg=28, minor_seg=10)
    add_sphere("bucket_boss", (BX, BY - 0.16, BZ), (0.105, 0.065, 0.105), "gold", "shield_bucket", group="Bucket", segments=18, rings=12)
    add_sphere("bucket_boss_core", (BX, BY - 0.205, BZ), (0.055, 0.035, 0.055), "gold_light", "shield_bucket", group="Bucket", segments=14, rings=8)
    # inner ring detail
    add_torus("bucket_inner_ring", (BX, BY - 0.14, BZ), 0.16, 0.022, "purple_light", "shield_bucket", group="Bucket", axis=(0, -1, 0), major_seg=24, minor_seg=8)
    # bail handle arc over the top of the face
    add_torus("bucket_handle", (BX, BY - 0.175, BZ), 0.285, 0.026, "gold_light", "shield_bucket", group="Bucket",
              axis=(0, -1, 0), major_seg=20, minor_seg=8, arc_start=math.radians(20), arc_end=math.radians(160))
    # soap bubbles on the upper rim
    add_sphere("bubble_1", (BX - 0.16, BY - 0.19, BZ + 0.20), (0.060, 0.060, 0.060), "soap", "shield_bucket", group="Bucket", segments=12, rings=8)
    add_sphere("bubble_2", (BX - 0.05, BY - 0.19, BZ + 0.27), (0.038, 0.038, 0.038), "glow", "shield_bucket", group="Bucket", segments=10, rings=6)
    add_sphere("bubble_3", (BX + 0.25, BY - 0.19, BZ + 0.13), (0.032, 0.032, 0.032), "soap", "shield_bucket", group="Bucket", segments=10, rings=6)

    return joints, (MX, MY), (BX, BY, BZ)


# ---------------------------------------------------------------------------
# Armature
# ---------------------------------------------------------------------------

BONES = [
    # name, head, tail, parent, deform
    ("root", (0, 0, 0), (0, 0.25, 0), None, False),
    ("pelvis", (0, 0, 0.82), (0, 0, 1.02), "root", True),
    ("spine", (0, 0, 1.02), (0, 0, 1.20), "pelvis", True),
    ("chest", (0, 0, 1.20), (0, 0, 1.42), "spine", True),
    ("neck", (0, 0, 1.42), (0, 0, 1.52), "chest", True),
    ("head", (0, 0, 1.52), (0, 0, 2.05), "neck", True),
    ("shoulder.L", (0.12, 0, 1.38), (0.40, 0, 1.35), "chest", True),
    ("upper_arm.L", (0.40, 0, 1.35), (0.63, -0.06, 1.17), "shoulder.L", True),
    ("forearm.L", (0.63, -0.06, 1.17), (0.66, -0.26, 1.03), "upper_arm.L", True),
    ("hand.L", (0.66, -0.26, 1.03), (0.69, -0.37, 0.93), "forearm.L", True),
    ("shield_bucket", (0.80, -0.44, 1.03), (0.80, -0.44, 1.28), "hand.L", True),
    ("shoulder.R", (-0.12, 0, 1.38), (-0.40, 0, 1.35), "chest", True),
    ("upper_arm.R", (-0.40, 0, 1.35), (-0.63, -0.06, 1.17), "shoulder.R", True),
    ("forearm.R", (-0.63, -0.06, 1.17), (-0.66, -0.26, 1.03), "upper_arm.R", True),
    ("hand.R", (-0.66, -0.26, 1.03), (-0.69, -0.37, 0.93), "forearm.R", True),
    ("weapon_mop", (-0.72, -0.36, 0.96), (-0.72, -0.36, 1.30), "hand.R", True),
    ("thigh.L", (0.20, 0, 0.84), (0.215, 0, 0.50), "pelvis", True),
    ("shin.L", (0.215, 0, 0.50), (0.22, 0, 0.17), "thigh.L", True),
    ("foot.L", (0.22, 0, 0.17), (0.22, -0.28, 0.09), "shin.L", True),
    ("thigh.R", (-0.20, 0, 0.84), (-0.215, 0, 0.50), "pelvis", True),
    ("shin.R", (-0.215, 0, 0.50), (-0.22, 0, 0.17), "thigh.R", True),
    ("foot.R", (-0.22, 0, 0.17), (-0.22, -0.28, 0.09), "shin.R", True),
]


def build_armature():
    arm_data = bpy.data.armatures.new("JanitorRig")
    rig = bpy.data.objects.new("JanitorRig", arm_data)
    COLS["Rig"].objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for name, head, tail, parent, deform in BONES:
        eb = arm_data.edit_bones.new(name)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        eb.use_deform = deform
        if parent:
            eb.parent = ebs[parent]
            eb.use_connect = False
        ebs[name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.show_in_front = True
    rig.data.display_type = "OCTAHEDRAL"
    rig["facing"] = "-Y"
    rig["pitch_deg"] = PITCH_DEG
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return rig


# ---------------------------------------------------------------------------
# Join + skin + outline
# ---------------------------------------------------------------------------

def finalize_meshes(rig):
    joined = {}
    for group, objs in PARTS.items():
        if not objs:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
        obj.name = {"Body": "Janitor_Body", "Mop": "Janitor_Mop", "Bucket": "Janitor_BucketShield"}[group]
        obj.data.name = obj.name + "_mesh"
        # ink material slot last
        ink_index = len(obj.data.materials)
        obj.data.materials.append(MATS["ink"])
        # armature modifier
        arm_mod = obj.modifiers.new("Armature", "ARMATURE")
        arm_mod.object = rig
        arm_mod.use_vertex_groups = True
        # inverted-hull outline: solidify outward, flip normals, backface-culled ink
        sol = obj.modifiers.new("InkOutline", "SOLIDIFY")
        sol.thickness = {"Body": 0.026, "Mop": 0.017, "Bucket": 0.024}[group]
        sol.offset = 1.0
        sol.use_flip_normals = True
        sol.use_rim = False
        sol.material_offset = ink_index
        sol.use_even_offset = True
        obj.parent = rig
        joined[group] = obj
    bpy.ops.object.select_all(action="DESELECT")
    return joined


# ---------------------------------------------------------------------------
# Action helpers
# ---------------------------------------------------------------------------

def reset_pose(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def quat_from_world_rot(pb, deg_xyz):
    rx, ry, rz = [math.radians(a) for a in deg_xyz]
    R = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
    B = pb.bone.matrix_local.to_3x3()
    return (B.inverted() @ R @ B).to_quaternion()


def loc_from_world(pb, vec):
    B = pb.bone.matrix_local.to_3x3()
    return B.inverted() @ Vector(vec)


def apply_pose(rig, pose):
    reset_pose(rig)
    for bone, spec in pose.items():
        pb = rig.pose.bones[bone]
        if "loc" in spec:
            pb.location = loc_from_world(pb, spec["loc"])
        if "rot" in spec:
            pb.rotation_quaternion = quat_from_world_rot(pb, spec["rot"])


def key_pose(rig, frame, pose):
    for bone, spec in pose.items():
        pb = rig.pose.bones[bone]
        if "loc" in spec:
            pb.location = loc_from_world(pb, spec["loc"])
            pb.keyframe_insert("location", frame=frame)
        if "rot" in spec:
            pb.rotation_quaternion = quat_from_world_rot(pb, spec["rot"])
            pb.keyframe_insert("rotation_quaternion", frame=frame)


def set_action(rig, act):
    ad = rig.animation_data
    ad.action = act
    if act is not None and hasattr(ad, "action_slot") and len(act.slots) > 0:
        ad.action_slot = act.slots[0]


def make_action(rig, name, frame_poses):
    reset_pose(rig)
    act = bpy.data.actions.new(name)
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    # make sure an action slot exists (Blender 4.4+ slotted actions)
    try:
        if hasattr(rig.animation_data, "action_slot") and len(act.slots) == 0:
            slot = act.slots.new(id_type="OBJECT", name=rig.name)
            rig.animation_data.action_slot = slot
    except Exception:
        pass
    for frame, pose in frame_poses:
        key_pose(rig, frame, pose)
    set_action(rig, act)
    try:
        act.use_frame_range = True
        act.frame_start = frame_poses[0][0]
        act.frame_end = frame_poses[-1][0]
    except Exception:
        pass
    # snappy Bezier handles
    try:
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
            fc.update()
    except Exception:
        # layered actions (5.x): iterate channelbags
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "BEZIER"
                                kp.handle_left_type = "AUTO_CLAMPED"
                                kp.handle_right_type = "AUTO_CLAMPED"
                            fc.update()
        except Exception as exc:
            print("[janitor] fcurve tuning skipped:", exc)
    return act


def R(x=0.0, y=0.0, z=0.0):
    return {"rot": (x, y, z)}


def L(x=0.0, y=0.0, z=0.0):
    return {"loc": (x, y, z)}


def LR(loc=(0, 0, 0), rot=(0, 0, 0)):
    return {"loc": loc, "rot": rot}


ALL_BONE_NAMES = [b[0] for b in BONES]


def full_pose(overrides):
    """Every bone keyed at every frame; unlisted bones stay at rest (zero)."""
    p = {name: {"rot": (0.0, 0.0, 0.0)} for name in ALL_BONE_NAMES if name != "root"}
    p["root"] = {"loc": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)}
    for k, v in overrides.items():
        p[k] = dict(v)
    return p


def build_new_action_specs():
    """The 10 combat / ability actions. Returns {name: [(frame, full_pose), ...]}."""
    specs = {}

    # ---- mop_combo_1: forehand right-to-left horizontal mop sweep ----------
    specs["mop_combo_1"] = [
        (1, full_pose({
            "root": LR((0.03, 0.02, -0.03), (0, 0, 0)),
            "pelvis": R(0, 0, 4), "spine": R(-2, 0, 6), "chest": R(-2, 0, 8), "head": R(2, 0, -16),
            "upper_arm.R": R(-10, -35, 0), "forearm.R": R(-5, -20, 0), "weapon_mop": R(5, -40, 0),
            "upper_arm.L": R(-15, 15, 0), "forearm.L": R(-20, 0, 0), "shield_bucket": R(0, 8, 0),
            "thigh.R": R(-8, 0, 0), "shin.R": R(12, 0, 0), "thigh.L": R(6, 0, 0), "shin.L": R(10, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0, -0.03, 0.03), (0, 0, 0)),
            "pelvis": R(1, 0, 0), "spine": R(4, 0, 0), "chest": R(4, 0, -2), "head": R(-2, 0, 4),
            "upper_arm.R": R(-20, 10, 0), "forearm.R": R(-8, 10, 0), "weapon_mop": R(-10, 15, 0),
            "upper_arm.L": R(10, 5, 0), "forearm.L": R(-5, 0, 0), "shield_bucket": R(0, -5, 0),
            "thigh.R": R(-14, 0, 0), "shin.R": R(16, 0, 0), "foot.R": R(4, 0, 0),
            "thigh.L": R(10, 0, 0), "shin.L": R(14, 0, 0), "foot.L": R(5, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, -0.06, 0.02), (0, 0, 0)),
            "pelvis": R(3, 0, -5), "spine": R(6, 0, -7), "chest": R(6, 0, -9), "head": R(-2, 0, 20),
            "upper_arm.R": R(-28, 38, 0), "forearm.R": R(-10, 22, 0), "weapon_mop": R(-12, 30, 0),
            "upper_arm.L": R(16, 20, 0), "forearm.L": R(0, 10, 0), "shield_bucket": R(0, -12, 0),
            "thigh.R": R(-20, 0, 0), "shin.R": R(22, 0, 0), "foot.R": R(5, 0, 0),
            "thigh.L": R(12, 0, 0), "shin.L": R(16, 0, 0), "foot.L": R(6, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0, -0.01, 0.0), (0, 0, 0)),
            "pelvis": R(1, 0, -3), "spine": R(3, 0, -4), "chest": R(2, 0, -5), "head": R(0, 0, 10),
            "upper_arm.R": R(-10, 15, 0), "forearm.R": R(-4, 8, 0), "weapon_mop": R(-5, 10, 0),
            "upper_arm.L": R(5, 5, 0), "shield_bucket": R(0, -3, 0),
            "thigh.R": R(-6, 0, 0), "shin.R": R(8, 0, 0), "thigh.L": R(4, 0, 0), "shin.L": R(6, 0, 0),
        })),
    ]

    # ---- mop_combo_2: backhand left-to-right return slash ------------------
    specs["mop_combo_2"] = [
        (1, full_pose({
            "root": LR((0, 0.02, -0.03), (0, 0, 0)),
            "pelvis": R(-2, 0, -3), "spine": R(-3, 0, -4), "chest": R(-3, 0, -5), "head": R(2, 0, 12),
            "upper_arm.R": R(5, 20, 0), "forearm.R": R(0, 12, 0), "weapon_mop": R(8, 28, 0),
            "upper_arm.L": R(-14, -8, 0), "forearm.L": R(-10, 0, 0), "shield_bucket": R(0, 5, 0),
            "thigh.R": R(4, 0, 0), "shin.R": R(8, 0, 0), "thigh.L": R(-8, 0, 0), "shin.L": R(10, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0, -0.03, 0.02), (0, 0, 0)),
            "pelvis": R(3, 0, 1), "spine": R(6, 0, 1), "chest": R(6, 0, 2), "head": R(-4, 0, -4),
            "upper_arm.R": R(-25, 0, 0), "forearm.R": R(-10, -2, 0), "weapon_mop": R(-12, -20, 0),
            "upper_arm.L": R(8, -10, 0), "forearm.L": R(-4, 0, 0), "shield_bucket": R(0, -6, 0),
            "thigh.R": R(-15, 0, 0), "shin.R": R(17, 0, 0), "foot.R": R(4, 0, 0),
            "thigh.L": R(11, 0, 0), "shin.L": R(15, 0, 0), "foot.L": R(5, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, -0.08, 0.01), (0, 0, 0)),
            "pelvis": R(4, 0, 4), "spine": R(8, 0, 6), "chest": R(8, 0, 8), "head": R(-4, 0, -18),
            "upper_arm.R": R(-34, -28, 0), "forearm.R": R(-12, -20, 0), "weapon_mop": R(-16, -42, 0),
            "upper_arm.L": R(16, -22, 0), "forearm.L": R(0, -8, 0), "shield_bucket": R(0, 10, 0),
            "thigh.R": R(-24, 0, 0), "shin.R": R(24, 0, 0), "foot.R": R(6, 0, 0),
            "thigh.L": R(15, 0, 0), "shin.L": R(18, 0, 0), "foot.L": R(7, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0, -0.01, 0.0), (0, 0, 0)),
            "pelvis": R(2, 0, 1), "spine": R(4, 0, 2), "chest": R(3, 0, 3), "head": R(-2, 0, -6),
            "upper_arm.R": R(-10, -8, 0), "forearm.R": R(-4, -4, 0), "weapon_mop": R(-5, -10, 0),
            "upper_arm.L": R(5, -5, 0), "shield_bucket": R(0, 3, 0),
            "thigh.R": R(-6, 0, 0), "shin.R": R(8, 0, 0), "thigh.L": R(4, 0, 0), "shin.L": R(6, 0, 0),
        })),
    ]

    # ---- mop_combo_3: heavy overhead leap slam finisher --------------------
    specs["mop_combo_3"] = [
        (1, full_pose({
            "root": LR((0, 0.02, -0.08), (0, 0, 0)),
            "pelvis": R(6, 0, -4), "spine": R(8, 0, -5), "chest": R(8, 0, -6), "head": R(-6, 0, 10),
            "upper_arm.R": R(15, 55, 0), "forearm.R": R(10, 25, 0), "weapon_mop": R(10, 35, 0),
            "upper_arm.L": R(-10, 10, 0), "forearm.L": R(-15, 0, 0), "shield_bucket": R(0, 8, 0),
            "thigh.R": R(-20, 0, 0), "shin.R": R(38, 0, 0), "foot.R": R(10, 0, 0),
            "thigh.L": R(-18, 0, 0), "shin.L": R(36, 0, 0), "foot.L": R(9, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0, 0.02, 0.42), (0, 0, 0)),
            "pelvis": R(-8, 0, -4), "spine": R(-10, 0, -4), "chest": R(-10, 0, -5), "head": R(8, 0, 8),
            "upper_arm.R": R(10, 95, 0), "forearm.R": R(0, 45, 0), "weapon_mop": R(20, 45, 0),
            "upper_arm.L": R(0, -55, 0), "forearm.L": R(0, -25, 0), "shield_bucket": R(0, 10, 0),
            "thigh.R": R(-35, 0, 0), "shin.R": R(55, 0, 0), "foot.R": R(15, 0, 0),
            "thigh.L": R(-25, 0, 0), "shin.L": R(50, 0, 0), "foot.L": R(12, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, -0.12, -0.05), (0, 0, 0)),
            "pelvis": R(10, 0, 2), "spine": R(14, 0, 3), "chest": R(12, 0, 4), "head": R(-10, 0, -4),
            "upper_arm.R": R(-55, 10, 0), "forearm.R": R(-25, 5, 0), "weapon_mop": R(-45, 5, 0),
            "upper_arm.L": R(20, -30, 0), "forearm.L": R(0, -10, 0), "shield_bucket": R(0, 12, 0),
            "thigh.R": R(-25, 0, 0), "shin.R": R(45, 0, 0), "foot.R": R(12, 0, 0),
            "thigh.L": R(-20, 0, 0), "shin.L": R(42, 0, 0), "foot.L": R(10, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0, -0.10, -0.03), (0, 0, 0)),
            "pelvis": R(12, 0, 2), "spine": R(16, 0, 3), "chest": R(12, 0, 4), "head": R(-8, 0, -2),
            "upper_arm.R": R(-45, 10, 0), "forearm.R": R(-20, 5, 0), "weapon_mop": R(-35, 5, 0),
            "upper_arm.L": R(15, -25, 0), "forearm.L": R(0, -8, 0), "shield_bucket": R(0, 8, 0),
            "thigh.R": R(-22, 0, 0), "shin.R": R(40, 0, 0), "foot.R": R(10, 0, 0),
            "thigh.L": R(-18, 0, 0), "shin.L": R(38, 0, 0), "foot.L": R(9, 0, 0),
        })),
        (5, full_pose({
            "root": LR((0, 0, -0.04), (0, 0, 0)),
            "pelvis": R(4, 0, 0), "spine": R(6, 0, 0), "chest": R(4, 0, 0), "head": R(-3, 0, 0),
            "upper_arm.R": R(-18, 10, 0), "forearm.R": R(-10, 0, 0), "weapon_mop": R(-10, 5, 0),
            "upper_arm.L": R(5, -8, 0), "forearm.L": R(-5, 0, 0), "shield_bucket": R(0, 3, 0),
            "thigh.R": R(-10, 0, 0), "shin.R": R(18, 0, 0), "foot.R": R(4, 0, 0),
            "thigh.L": R(-8, 0, 0), "shin.L": R(16, 0, 0), "foot.L": R(4, 0, 0),
        })),
    ]

    # ---- bucket_combo_1: forward shield bash -------------------------------
    specs["bucket_combo_1"] = [
        (1, full_pose({
            "root": LR((0.02, 0.03, -0.03), (0, 0, 0)),
            "pelvis": R(0, 0, 4), "spine": R(-2, 0, 5), "chest": R(-2, 0, 6), "head": R(2, 0, -10),
            "upper_arm.L": R(25, -10, 0), "forearm.L": R(-45, 0, 0), "shield_bucket": R(0, -15, 0),
            "upper_arm.R": R(8, 5, 0), "forearm.R": R(-10, 0, 0), "weapon_mop": R(0, 5, 0),
            "thigh.R": R(-10, 0, 0), "shin.R": R(18, 0, 0), "thigh.L": R(-8, 0, 0), "shin.L": R(16, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0, -0.14, 0.02), (0, 0, 0)),
            "pelvis": R(5, 0, -6), "spine": R(8, 0, -8), "chest": R(8, 0, -10), "head": R(-4, 0, 14),
            "upper_arm.L": R(-55, -8, 0), "forearm.L": R(-35, -5, 0), "shield_bucket": R(-10, 0, -8),
            "upper_arm.R": R(20, 15, 0), "forearm.R": R(-5, 0, 0), "weapon_mop": R(10, 10, 0),
            "thigh.R": R(-16, 0, 0), "shin.R": R(22, 0, 0), "foot.R": R(6, 0, 0),
            "thigh.L": R(12, 0, 0), "shin.L": R(18, 0, 0), "foot.L": R(6, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, -0.05, 0.0), (0, 0, 0)),
            "pelvis": R(2, 0, -3), "spine": R(4, 0, -4), "chest": R(3, 0, -5), "head": R(-2, 0, 6),
            "upper_arm.L": R(-25, -5, 0), "forearm.L": R(-15, 0, 0), "shield_bucket": R(-5, 0, -3),
            "upper_arm.R": R(10, 8, 0), "forearm.R": R(-5, 0, 0), "weapon_mop": R(5, 5, 0),
            "thigh.R": R(-6, 0, 0), "shin.R": R(10, 0, 0), "thigh.L": R(4, 0, 0), "shin.L": R(8, 0, 0),
        })),
    ]

    # ---- bucket_combo_2: chained upward bucket uppercut + shockwave --------
    specs["bucket_combo_2"] = [
        (1, full_pose({
            "root": LR((0.02, 0.03, -0.08), (0, 0, 0)),
            "pelvis": R(6, 0, 3), "spine": R(8, 0, 4), "chest": R(6, 0, 4), "head": R(-8, 0, -6),
            "upper_arm.L": R(20, -5, 0), "forearm.L": R(-40, 0, 0), "shield_bucket": R(0, 10, 0),
            "upper_arm.R": R(5, 10, 0), "forearm.R": R(-10, 0, 0), "weapon_mop": R(0, 5, 0),
            "thigh.R": R(-22, 0, 0), "shin.R": R(40, 0, 0), "foot.R": R(12, 0, 0),
            "thigh.L": R(-20, 0, 0), "shin.L": R(38, 0, 0), "foot.L": R(10, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0, -0.05, 0.04), (0, 0, 0)),
            "pelvis": R(-2, 0, -4), "spine": R(-2, 0, -6), "chest": R(-2, 0, -8), "head": R(4, 0, 10),
            "upper_arm.L": R(-40, -35, 0), "forearm.L": R(-15, -25, 0), "shield_bucket": R(15, -20, 0),
            "upper_arm.R": R(15, 15, 0), "forearm.R": R(-5, 5, 0), "weapon_mop": R(5, 10, 0),
            "thigh.R": R(-8, 0, 0), "shin.R": R(18, 0, 0), "thigh.L": R(-6, 0, 0), "shin.L": R(16, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, -0.06, 0.10), (0, 0, 0)),
            "pelvis": R(-5, 0, -5), "spine": R(-6, 0, -7), "chest": R(-6, 0, -9), "head": R(6, 0, 12),
            "upper_arm.L": R(-25, -75, 0), "forearm.L": R(0, -35, 0), "shield_bucket": R(20, -15, 0),
            "upper_arm.R": R(10, 25, 0), "forearm.R": R(0, 10, 0), "weapon_mop": R(0, 12, 0),
            "thigh.R": R(-8, 0, 0), "shin.R": R(12, 0, 0), "foot.R": R(8, 0, 0),
            "thigh.L": R(-4, 0, 0), "shin.L": R(10, 0, 0), "foot.L": R(6, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0, -0.01, 0.0), (0, 0, 0)),
            "pelvis": R(2, 0, -2), "spine": R(3, 0, -3), "chest": R(2, 0, -4), "head": R(-2, 0, 4),
            "upper_arm.L": R(-10, -25, 0), "forearm.L": R(-10, -10, 0), "shield_bucket": R(0, -5, 0),
            "upper_arm.R": R(5, 10, 0), "forearm.R": R(-5, 0, 0), "weapon_mop": R(0, 5, 0),
            "thigh.R": R(-8, 0, 0), "shin.R": R(16, 0, 0), "thigh.L": R(-6, 0, 0), "shin.L": R(14, 0, 0),
        })),
    ]

    # ---- mop_spin: 6-frame 360-degree whirlwind ----------------------------
    spin_base = {
        "pelvis": R(3, 0, 0), "spine": R(4, 8, 0), "chest": R(4, 8, 0), "head": R(-4, -12, 0),
        "upper_arm.R": R(0, 78, 0), "forearm.R": R(0, 10, 0), "weapon_mop": R(0, 8, 0),
        "upper_arm.L": R(0, -78, 0), "forearm.L": R(0, -10, 0), "shield_bucket": R(0, -8, 0),
        "thigh.R": R(-6, 0, 0), "shin.R": R(10, 0, 0),
        "thigh.L": R(-6, 0, 0), "shin.L": R(10, 0, 0),
    }
    spin_frames = []
    for i in range(7):
        yaw = i * 60.0
        p = full_pose(spin_base)
        p["root"] = LR((0, 0, 0.04), (0, 0, yaw))
        spin_frames.append((i + 1, p))
    specs["mop_spin"] = spin_frames

    # ---- bucket_slam: hop into two-handed ground pound ---------------------
    specs["bucket_slam"] = [
        (1, full_pose({
            "root": LR((0, 0, -0.06), (0, 0, 0)),
            "pelvis": R(6, 0, 0), "spine": R(6, 0, 0), "chest": R(4, 0, 0), "head": R(-5, 0, 0),
            "upper_arm.L": R(-35, -15, 0), "forearm.L": R(-20, 0, 0), "shield_bucket": R(0, -10, -10),
            "upper_arm.R": R(-40, -25, 0), "forearm.R": R(-25, -10, 0), "weapon_mop": R(15, -30, 0),
            "thigh.R": R(-20, 0, 0), "shin.R": R(38, 0, 0), "foot.R": R(10, 0, 0),
            "thigh.L": R(-18, 0, 0), "shin.L": R(36, 0, 0), "foot.L": R(9, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0, 0, 0.30), (0, 0, 0)),
            "pelvis": R(-4, 0, 0), "spine": R(-4, 0, 0), "chest": R(-3, 0, 0), "head": R(2, 0, 0),
            "upper_arm.L": R(-40, -60, 0), "forearm.L": R(-15, -25, 0), "shield_bucket": R(15, -20, 0),
            "upper_arm.R": R(-35, -45, 0), "forearm.R": R(-25, -20, 0), "weapon_mop": R(20, -40, 0),
            "thigh.R": R(-28, 0, 0), "shin.R": R(50, 0, 0), "foot.R": R(12, 0, 0),
            "thigh.L": R(-25, 0, 0), "shin.L": R(48, 0, 0), "foot.L": R(10, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, -0.06, -0.12), (0, 0, 0)),
            "pelvis": R(12, 0, 0), "spine": R(14, 0, 0), "chest": R(10, 0, 0), "head": R(-8, 0, 0),
            "upper_arm.L": R(-55, 15, 0), "forearm.L": R(-30, 0, 0), "shield_bucket": R(-25, 0, 0),
            "upper_arm.R": R(-55, -20, 0), "forearm.R": R(-25, -10, 0), "weapon_mop": R(-25, -25, 0),
            "thigh.R": R(-30, 0, 0), "shin.R": R(55, 0, 0), "foot.R": R(12, 0, 0),
            "thigh.L": R(-28, 0, 0), "shin.L": R(52, 0, 0), "foot.L": R(10, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0, 0, -0.05), (0, 0, 0)),
            "pelvis": R(6, 0, 0), "spine": R(6, 0, 0), "chest": R(4, 0, 0), "head": R(-4, 0, 0),
            "upper_arm.L": R(-25, 0, 0), "forearm.L": R(-15, 0, 0), "shield_bucket": R(0, 0, 0),
            "upper_arm.R": R(-20, -15, 0), "forearm.R": R(-10, -5, 0), "weapon_mop": R(-5, -10, 0),
            "thigh.R": R(-18, 0, 0), "shin.R": R(34, 0, 0), "foot.R": R(8, 0, 0),
            "thigh.L": R(-16, 0, 0), "shin.L": R(32, 0, 0), "foot.L": R(7, 0, 0),
        })),
        (5, full_pose({
            "root": LR((0, 0, 0.0), (0, 0, 0)),
            "pelvis": R(2, 0, 0), "spine": R(2, 0, 0), "chest": R(1, 0, 0), "head": R(-1, 0, 0),
            "upper_arm.L": R(-8, 0, 0), "forearm.L": R(-5, 0, 0), "shield_bucket": R(0, 0, 0),
            "upper_arm.R": R(-5, -5, 0), "forearm.R": R(-5, 0, 0), "weapon_mop": R(0, -5, 0),
            "thigh.R": R(-6, 0, 0), "shin.R": R(12, 0, 0), "thigh.L": R(-6, 0, 0), "shin.L": R(12, 0, 0),
        })),
    ]

    # ---- soap_dash: horizontal surfing/superhero lunge ---------------------
    specs["soap_dash"] = [
        (1, full_pose({
            "root": LR((0, 0.04, -0.05), (4, 4, 0)),
            "pelvis": R(5, 2, 0), "spine": R(5, 2, 0), "chest": R(4, 2, 0), "head": R(-6, -4, 0),
            "upper_arm.R": R(12, 10, 0), "forearm.R": R(-15, 0, 0), "weapon_mop": R(5, 10, 0),
            "upper_arm.L": R(10, -10, 0), "forearm.L": R(-15, 0, 0), "shield_bucket": R(0, -5, 0),
            "thigh.R": R(-16, 0, 0), "shin.R": R(28, 0, 0), "foot.R": R(8, 0, 0),
            "thigh.L": R(-14, 0, 0), "shin.L": R(26, 0, 0), "foot.L": R(7, 0, 0),
        })),
        (2, full_pose({
            "root": LR((0.30, -0.11, 0.26), (8, 38, -10)),
            "pelvis": R(4, 6, 0), "spine": R(6, 12, 0), "chest": R(6, 12, 0), "head": R(-12, -22, 6),
            "upper_arm.R": R(-55, -35, 0), "forearm.R": R(-15, -25, 0), "weapon_mop": R(-15, -88, 0),
            "upper_arm.L": R(35, 25, 0), "forearm.L": R(0, 10, 0), "shield_bucket": R(0, 15, 0),
            "thigh.R": R(28, -8, 0), "shin.R": R(35, 0, 0), "foot.R": R(15, 0, 0),
            "thigh.L": R(18, 5, 0), "shin.L": R(45, 0, 0), "foot.L": R(12, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0.12, -0.06, 0.12), (5, 18, -3)),
            "pelvis": R(3, 4, 0), "spine": R(4, 6, 0), "chest": R(3, 6, 0), "head": R(-8, -10, 4),
            "upper_arm.R": R(-25, -15, 0), "forearm.R": R(-10, -10, 0), "weapon_mop": R(-8, -52, 0),
            "upper_arm.L": R(15, 10, 0), "forearm.L": R(-5, 5, 0), "shield_bucket": R(0, 5, 0),
            "thigh.R": R(10, -4, 0), "shin.R": R(24, 0, 0), "foot.R": R(8, 0, 0),
            "thigh.L": R(6, 2, 0), "shin.L": R(28, 0, 0), "foot.L": R(6, 0, 0),
        })),
    ]

    # ---- victory: 4-frame looping pump + bounce ----------------------------
    v1 = full_pose({
        "root": LR((0, 0, -0.03), (0, 0, 0)),
        "pelvis": R(3, 0, 0), "spine": R(5, 0, 0), "chest": R(4, 0, -3), "head": R(-4, 0, 3),
        "upper_arm.R": R(10, 10, 0), "forearm.R": R(-15, 0, 0), "weapon_mop": R(0, 10, 0),
        "upper_arm.L": R(5, -10, 0), "forearm.L": R(-15, 0, 0), "shield_bucket": R(0, 5, 0),
        "thigh.R": R(-12, 0, 0), "shin.R": R(22, 0, 0), "foot.R": R(8, 0, 0),
        "thigh.L": R(-10, 0, 0), "shin.L": R(20, 0, 0), "foot.L": R(7, 0, 0),
    })
    specs["victory"] = [
        (1, v1),
        (2, full_pose({
            "root": LR((0, 0, 0.10), (0, 0, 0)),
            "pelvis": R(-2, 0, 0), "spine": R(-3, 0, 2), "chest": R(-4, 0, 4), "head": R(4, 0, -4),
            "upper_arm.R": R(0, 78, 0), "forearm.R": R(0, 18, 0), "weapon_mop": R(-5, -45, 0),
            "upper_arm.L": R(0, -65, 0), "forearm.L": R(0, -25, 0), "shield_bucket": R(0, -15, 0),
            "thigh.R": R(-4, 0, 0), "shin.R": R(8, 0, 0), "foot.R": R(2, 0, 0),
            "thigh.L": R(-4, 0, 0), "shin.L": R(8, 0, 0), "foot.L": R(2, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0, 0, 0.0), (0, 0, 0)),
            "pelvis": R(2, 0, 0), "spine": R(2, 0, 0), "chest": R(1, 0, -2), "head": R(0, 0, 2),
            "upper_arm.R": R(0, 45, 0), "forearm.R": R(0, 5, 0), "weapon_mop": R(0, -25, 0),
            "upper_arm.L": R(0, -40, 0), "forearm.L": R(0, -10, 0), "shield_bucket": R(0, -5, 0),
            "thigh.R": R(-8, 0, 0), "shin.R": R(15, 0, 0), "foot.R": R(5, 0, 0),
            "thigh.L": R(-7, 0, 0), "shin.L": R(14, 0, 0), "foot.L": R(5, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0, 0, 0.07), (0, 0, 0)),
            "pelvis": R(-1, 0, 0), "spine": R(-2, 0, 1), "chest": R(-2, 0, 2), "head": R(2, 0, -2),
            "upper_arm.R": R(-4, 70, 0), "forearm.R": R(0, 15, 0), "weapon_mop": R(-5, -38, 0),
            "upper_arm.L": R(0, -58, 0), "forearm.L": R(0, -20, 0), "shield_bucket": R(0, -10, 0),
            "thigh.R": R(-3, 0, 0), "shin.R": R(6, 0, 0),
            "thigh.L": R(-3, 0, 0), "shin.L": R(6, 0, 0),
        })),
        (5, v1),
    ]

    # ---- defeat: comedic stumble + flat collapse, bucket wobble ------------
    specs["defeat"] = [
        (1, full_pose({
            "root": LR((0.06, 0.02, 0.04), (8, 15, 22)),
            "pelvis": R(4, 0, 4), "spine": R(10, 10, 5), "chest": R(8, 8, 5), "head": R(-6, -10, -10),
            "upper_arm.R": R(20, 45, 0), "forearm.R": R(-15, 25, 0), "weapon_mop": R(-10, 35, 0),
            "upper_arm.L": R(-25, -45, 0), "forearm.L": R(-10, -20, 0), "shield_bucket": R(0, -25, 0),
            "thigh.R": R(-15, 0, 0), "shin.R": R(30, 0, 0), "foot.R": R(10, 0, 0),
            "thigh.L": R(18, 0, 0), "shin.L": R(20, 0, 0), "foot.L": R(-5, 0, 0),
        })),
        (2, full_pose({
            "root": LR((-0.05, 0.06, 0.08), (-12, -24, -28)),
            "pelvis": R(-4, 0, -4), "spine": R(-8, -10, -6), "chest": R(-6, -8, -6), "head": R(8, 12, 10),
            "upper_arm.R": R(10, 65, 0), "forearm.R": R(0, 20, 0), "weapon_mop": R(0, 25, 0),
            "upper_arm.L": R(-15, -65, 0), "forearm.L": R(0, -20, 0), "shield_bucket": R(0, -15, 0),
            "thigh.R": R(-28, 0, 0), "shin.R": R(40, 0, 0), "foot.R": R(12, 0, 0),
            "thigh.L": R(10, 0, 0), "shin.L": R(30, 0, 0), "foot.L": R(8, 0, 0),
        })),
        (3, full_pose({
            "root": LR((0.02, 0.05, 0.18), (-78, 0, 10)),
            "spine": R(-5, 0, 0), "chest": R(-4, 0, 0), "head": R(15, 0, 0),
            "upper_arm.R": R(0, 60, 0), "forearm.R": R(-10, 15, 0), "weapon_mop": R(-15, 20, 0),
            "upper_arm.L": R(0, -70, 0), "forearm.L": R(0, -20, 0), "shield_bucket": R(0, -25, 15),
            "thigh.R": R(-12, -15, 0), "shin.R": R(20, 0, 0), "foot.R": R(5, 0, 0),
            "thigh.L": R(-8, 18, 0), "shin.L": R(15, 0, 0), "foot.L": R(5, 0, 0),
        })),
        (4, full_pose({
            "root": LR((0.00, 0.02, 0.16), (-84, 0, 14)),
            "spine": R(-3, 0, 0), "chest": R(-2, 0, 0), "head": R(10, 0, 0),
            "upper_arm.R": R(0, 55, 0), "forearm.R": R(-10, 12, 0), "weapon_mop": R(-12, 18, 0),
            "upper_arm.L": R(0, -74, 0), "forearm.L": R(0, -22, 0), "shield_bucket": R(0, 18, -12),
            "thigh.R": R(-10, -18, 0), "shin.R": R(18, 0, 0), "foot.R": R(4, 0, 0),
            "thigh.L": R(-6, 20, 0), "shin.L": R(12, 0, 0), "foot.L": R(4, 0, 0),
        })),
    ]

    return specs


def build_actions(rig, names=None):
    if rig.animation_data is None:
        rig.animation_data_create()
    idle_f1 = {
        "root": LR((0, 0, 0), (0, 0, 0)),
        "pelvis": R(0, 0, 0), "spine": R(0, 0, 0), "chest": R(0, 0, 0),
        "neck": R(0, 0, 0), "head": R(0, 0, 0),
        "upper_arm.R": R(0, 0, 0), "forearm.R": R(0, 0, 0), "hand.R": R(0, 0, 0),
        "upper_arm.L": R(0, 0, 0), "forearm.L": R(0, 0, 0), "hand.L": R(0, 0, 0),
        "weapon_mop": R(0, 0, 0), "shield_bucket": R(0, 0, 0),
    }

    def pose_merge(base, **over):
        p = {k: dict(v) for k, v in base.items()}
        for k, v in over.items():
            p[k] = v
        return p

    idle = [
        (1, idle_f1),
        (2, pose_merge(idle_f1,
                       root=LR((0, 0, 0.018), (0, 0, 0)), pelvis=R(-1, 0, 1), spine=R(-2, 0, 1),
                       chest=R(-3, 0, 1), head=R(2, 0, -2),
                       **{"upper_arm.R": R(-2, 3, 0), "weapon_mop": R(0, 5, 0),
                          "upper_arm.L": R(-2, -3, 0), "shield_bucket": R(0, -4, 0)})),
        (3, pose_merge(idle_f1,
                       root=LR((0, 0, 0.006), (0, 0, 0)), pelvis=R(0, 0, 0), spine=R(0, 0, 0),
                       chest=R(0, 0, 0), head=R(0, 0, 0),
                       **{"upper_arm.R": R(0, 0, 0), "weapon_mop": R(0, -2, 0),
                          "upper_arm.L": R(0, 0, 0), "shield_bucket": R(0, 2, 0)})),
        (4, pose_merge(idle_f1,
                       root=LR((0, 0, -0.012), (0, 0, 0)), pelvis=R(1, 0, -1), spine=R(2, 0, -1),
                       chest=R(3, 0, -1), head=R(-2, 0, 2),
                       **{"upper_arm.R": R(2, 0, 0), "weapon_mop": R(0, -5, 0),
                          "upper_arm.L": R(2, 0, 0), "shield_bucket": R(0, 4, 0)})),
        (5, idle_f1),
    ]

    # ---- run cycle (6 frames, f7 = f1) ------------------------------------
    RUN_KEYS = ["root", "pelvis", "spine", "chest", "neck", "head",
                "thigh.R", "shin.R", "foot.R", "thigh.L", "shin.L", "foot.L",
                "upper_arm.R", "forearm.R", "hand.R", "upper_arm.L", "forearm.L", "hand.L",
                "weapon_mop", "shield_bucket"]

    def run_pose(root, pelvis, spine, chest, head, thighR, shinR, footR, thighL, shinL, footL,
                 armR, foreR, armL, foreL, mop, shield):
        return {
            "root": LR(root, (0, 0, 0)), "pelvis": R(*pelvis), "spine": R(*spine),
            "chest": R(*chest), "neck": R(0, 0, 0), "head": R(*head),
            "thigh.R": R(*thighR), "shin.R": R(*shinR), "foot.R": R(*footR),
            "thigh.L": R(*thighL), "shin.L": R(*shinL), "foot.L": R(*footL),
            "upper_arm.R": R(*armR), "forearm.R": R(*foreR), "hand.R": R(0, 0, 0),
            "upper_arm.L": R(*armL), "forearm.L": R(*foreL), "hand.L": R(0, 0, 0),
            "weapon_mop": R(*mop), "shield_bucket": R(*shield),
        }

    run1 = run_pose((0, 0, 0.03), (2, 0, 3), (6, 0, 2), (8, 0, 2), (-8, 0, -5),
                    (-34, 0, 0), (18, 0, 0), (8, 0, 0), (24, 0, 0), (34, 0, 0), (16, 0, 0),
                    (12, 4, 0), (-4, 0, 0), (-14, -4, 0), (-10, 0, 0), (0, 4, 0), (0, -3, 0))
    run2 = run_pose((0, 0, -0.02), (3, 0, 1), (7, 0, 1), (9, 0, 1), (-8, 0, -2),
                    (-16, 0, 0), (26, 0, 0), (5, 0, 0), (10, 0, 0), (42, 0, 0), (20, 0, 0),
                    (6, 3, 0), (-2, 0, 0), (-8, -3, 0), (-6, 0, 0), (0, -2, 0), (0, 2, 0))
    run3 = run_pose((0, 0, 0.10), (0, 0, -1), (5, 0, -1), (7, 0, -2), (-6, 0, 3),
                    (10, 0, 0), (36, 0, 0), (12, 0, 0), (-22, 0, 0), (46, 0, 0), (8, 0, 0),
                    (-6, 4, 0), (-8, 0, 0), (6, -4, 0), (-4, 0, 0), (0, 3, 0), (0, -2, 0))
    run4 = run_pose((0, 0, 0.03), (2, 0, -3), (6, 0, -2), (8, 0, -2), (-8, 0, 5),
                    (24, 0, 0), (34, 0, 0), (16, 0, 0), (-34, 0, 0), (18, 0, 0), (8, 0, 0),
                    (-14, 4, 0), (-10, 0, 0), (14, -4, 0), (-4, 0, 0), (0, -4, 0), (0, 3, 0))
    run5 = run_pose((0, 0, -0.02), (3, 0, -1), (7, 0, -1), (9, 0, -1), (-8, 0, 2),
                    (10, 0, 0), (42, 0, 0), (20, 0, 0), (-16, 0, 0), (26, 0, 0), (5, 0, 0),
                    (-6, 3, 0), (-6, 0, 0), (8, -3, 0), (-2, 0, 0), (0, 2, 0), (0, -2, 0))
    run6 = run_pose((0, 0, 0.10), (0, 0, 1), (5, 0, 1), (7, 0, 2), (-6, 0, -3),
                    (-22, 0, 0), (46, 0, 0), (8, 0, 0), (10, 0, 0), (36, 0, 0), (12, 0, 0),
                    (6, 4, 0), (-4, 0, 0), (-6, -4, 0), (-8, 0, 0), (0, -3, 0), (0, 2, 0))
    run = [(1, run1), (2, run2), (3, run3), (4, run4), (5, run5), (6, run6), (7, run1)]

    # ---- attack (4 frames, one-shot) --------------------------------------
    ATT_KEYS = ["root", "pelvis", "spine", "chest", "neck", "head",
                "thigh.R", "shin.R", "foot.R", "thigh.L", "shin.L", "foot.L",
                "upper_arm.R", "forearm.R", "hand.R", "upper_arm.L", "forearm.L", "hand.L",
                "weapon_mop", "shield_bucket"]

    def attack_pose(root, pelvis, spine, chest, head, thighR, shinR, footR, thighL, shinL, footL,
                    armR, foreR, handR, armL, foreL, mop, shield):
        return {
            "root": LR(root, (0, 0, 0)), "pelvis": R(*pelvis), "spine": R(*spine),
            "chest": R(*chest), "neck": R(0, 0, 0), "head": R(*head),
            "thigh.R": R(*thighR), "shin.R": R(*shinR), "foot.R": R(*footR),
            "thigh.L": R(*thighL), "shin.L": R(*shinL), "foot.L": R(*footL),
            "upper_arm.R": R(*armR), "forearm.R": R(*foreR), "hand.R": R(*handR),
            "upper_arm.L": R(*armL), "forearm.L": R(*foreL), "hand.L": R(0, 0, 0),
            "weapon_mop": R(*mop), "shield_bucket": R(*shield),
        }

    attack1 = attack_pose((0.02, 0.02, -0.03), (-2, 0, -2), (-4, 0, -3), (-4, 0, -4), (4, 0, 10),
                          (4, 0, 0), (8, 0, 0), (0, 0, 0), (-8, 0, 0), (10, 0, 0), (0, 0, 0),
                          (8, 20, 0), (0, 12, 0), (0, 0, -8), (-14, -10, 0), (-12, 0, 0),
                          (10, 28, 0), (0, 6, 0))
    attack2 = attack_pose((0, -0.03, 0.02), (2, 0, 2), (4, 0, 3), (4, 0, 4), (-4, 0, -10),
                          (-14, 0, 0), (16, 0, 0), (4, 0, 0), (10, 0, 0), (14, 0, 0), (5, 0, 0),
                          (-18, -2, 0), (-8, -6, 0), (0, 0, 0), (8, -12, 0), (-4, 0, 0),
                          (-10, -30, 0), (0, -8, 0))
    attack3 = attack_pose((0, -0.08, 0.02), (2, 0, 4), (6, 0, 6), (6, 0, 8), (-2, 0, -18),
                          (-22, 0, 0), (24, 0, 0), (6, 0, 0), (14, 0, 0), (18, 0, 0), (8, 0, 0),
                          (-25, -22, 0), (-10, -18, 0), (0, 0, 0), (18, -25, 0), (0, -10, 0),
                          (-15, -45, 0), (0, 12, 0))
    attack4 = attack_pose((0, -0.01, 0.0), (1, 0, 2), (2, 0, 2), (2, 0, 3), (0, 0, -8),
                          (-6, 0, 0), (8, 0, 0), (0, 0, 0), (4, 0, 0), (6, 0, 0), (0, 0, 0),
                          (-8, -5, 0), (-3, -3, 0), (0, 0, 0), (5, -5, 0), (0, 0, 0),
                          (0, -10, 0), (0, 0, 0))
    attack = [(1, attack1), (2, attack2), (3, attack3), (4, attack4)]

    # ---- hurt (2 frames, one-shot) ----------------------------------------
    hurt1 = {
        "root": LR((0, 0.10, 0.04), (0, 0, 0)), "pelvis": R(-8, 0, 0), "spine": R(-18, 0, 6),
        "chest": R(-14, 0, 8), "neck": R(6, 0, 0), "head": R(16, 0, -8),
        "upper_arm.R": R(10, 50, 0), "forearm.R": R(-10, 25, 0), "hand.R": R(0, 0, 0),
        "weapon_mop": R(-15, 30, 0),
        "upper_arm.L": R(-10, -45, 0), "forearm.L": R(-10, -20, 0), "hand.L": R(0, 0, 0),
        "shield_bucket": R(0, -25, 0),
        "thigh.R": R(18, 0, 0), "shin.R": R(25, 0, 0), "foot.R": R(12, 0, 0),
        "thigh.L": R(-22, 0, 0), "shin.L": R(35, 0, 0), "foot.L": R(-8, 0, 0),
    }
    hurt2 = {
        "root": LR((0, 0.02, -0.04), (0, 0, 0)), "pelvis": R(5, 0, 0), "spine": R(12, 0, -4),
        "chest": R(12, 0, -5), "neck": R(0, 0, 0), "head": R(-12, 0, 4),
        "upper_arm.R": R(-15, 5, 0), "forearm.R": R(-25, 0, 0), "hand.R": R(0, 0, 0),
        "weapon_mop": R(10, 8, 0),
        "upper_arm.L": R(-12, -5, 0), "forearm.L": R(-25, 0, 0), "hand.L": R(0, 0, 0),
        "shield_bucket": R(0, 8, 0),
        "thigh.R": R(-10, 0, 0), "shin.R": R(30, 0, 0), "foot.R": R(10, 0, 0),
        "thigh.L": R(-8, 0, 0), "shin.L": R(28, 0, 0), "foot.L": R(8, 0, 0),
    }
    hurt = [(1, hurt1), (2, hurt2)]

    specs = {"idle": idle, "run": run, "attack": attack, "hurt": hurt}
    specs.update(build_new_action_specs())
    if names is None:
        names = list(ACTIONS.keys())
    actions = {}
    for name in names:
        actions[name] = make_action(rig, name, specs[name])
    # push every built action onto its own NLA track; mute tracks so rendering uses the active action only
    rig.animation_data.action = None
    for name in names:
        for old_track in list(rig.animation_data.nla_tracks):
            if old_track.name == name:
                rig.animation_data.nla_tracks.remove(old_track)
        act = actions[name]
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        try:
            strip = track.strips.new(name, int(act.frame_range[0]), act)
            strip.name = name
        except Exception as exc:
            print(f"[janitor] NLA push failed for {name}: {exc}")
        track.mute = True
    set_action(rig, actions[names[0]])
    return actions


# ---------------------------------------------------------------------------
# FX overlays (smear arcs + hurt flash)
# ---------------------------------------------------------------------------

def build_fx():
    fx = {}
    # Attack smear: U-shaped crescent sweeping across the front
    fx["attack_2"] = [
        build_ribbon("AttackSmear_A", (0.0, 0.86), 0.74, 0.14, 182, 272, 1.05, "smear"),
        build_ribbon("AttackSmear_A_core", (0.0, 0.86), 0.74, 0.055, 186, 268, 1.06, "smear_core"),
    ]
    fx["attack_3"] = [
        build_ribbon("AttackSmear_B", (0.0, 0.86), 0.76, 0.165, 180, 356, 1.05, "smear"),
        build_ribbon("AttackSmear_B_core", (0.0, 0.86), 0.76, 0.065, 184, 352, 1.06, "smear_core"),
    ]
    # Hurt flash: chunky stars around the head/torso
    flash_objs = []
    f = bpy.data.objects.new("HurtFlash", None)  # dummy container avoided; keep list
    bpy.data.objects.remove(f)
    # build all stars into one mesh for a single visibility toggle
    import bmesh as _bm
    bm = _bm.new()
    stars = [((-0.64, 1.24), 0.125, 0.40), ((0.67, 1.20), 0.115, 0.40),
             ((-0.52, 0.86), 0.090, 0.42), ((0.58, 0.82), 0.105, 0.40),
             ((0.04, 1.49), 0.095, 0.40)]
    for (cu, cw), rad, inner in stars:
        pts = []
        for i in range(8):
            ang = math.pi / 2 + math.pi * i / 4
            r = rad if i % 2 == 0 else rad * inner
            pts.append(overlay_point(cu + r * math.cos(ang), cw + r * math.sin(ang), 1.35))
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new(vs)
    _bm.ops.triangulate(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new("HurtFlash")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(MATS["flash"])
    flash = bpy.data.objects.new("HurtFlash", mesh)
    COLS["Mesh"].objects.link(flash)
    flash_objs.append(flash)
    fx["hurt_2"] = flash_objs
    for key, objs in fx.items():
        for o in objs:
            o["fx_key"] = key
            o.hide_render = True
    return fx


def tag_existing_fx():
    """Tag pre-existing core FX objects from the loaded .blend with fx_key custom props."""
    mapping = {"AttackSmear_A": "attack_2", "AttackSmear_A_core": "attack_2",
               "AttackSmear_B": "attack_3", "AttackSmear_B_core": "attack_3",
               "HurtFlash": "hurt_2"}
    for name, key in mapping.items():
        obj = bpy.data.objects.get(name)
        if obj is not None:
            obj["fx_key"] = key
    # also tag any previously created new FX objects that carry a name prefix convention
    for obj in bpy.data.objects:
        if "fx_key" not in obj and obj.name.startswith("FX_"):
            # fallback: parse "<ACTION>_F<frame>_..."
            parts = obj.name.split("_")
            for i, part in enumerate(parts):
                if part.startswith("F") and part[1:].isdigit() and i > 0:
                    action = "_".join(parts[1:i]).lower()
                    obj["fx_key"] = f"{action}_{int(part[1:])}"
                    break


def collect_fx():
    fx = {}
    for obj in bpy.data.objects:
        key = obj.get("fx_key")
        if key:
            fx.setdefault(str(key), []).append(obj)
    for objs in fx.values():
        for o in objs:
            o.hide_render = True
    return fx


def build_new_fx():
    fx = {}

    def add(key, objs):
        if not isinstance(objs, (list, tuple)):
            objs = [objs]
        for o in objs:
            o["fx_key"] = key
            o.hide_render = True
        fx.setdefault(key, []).extend(objs)

    # ---- mop_combo_1: glowing purple arc smear (frames 2-3) ----------------
    add("mop_combo_1_2", [
        build_ribbon("FX_MC1_F2_Main", (0.0, 0.86), 0.78, 0.155, 270, 360, 1.05, "purple_arc"),
        build_ribbon("FX_MC1_F2_Core", (0.0, 0.86), 0.78, 0.060, 274, 356, 1.06, "purple_light"),
    ])
    add("mop_combo_1_3", [
        build_ribbon("FX_MC1_F3_Main", (0.0, 0.86), 0.80, 0.175, 185, 360, 1.05, "purple_arc"),
        build_ribbon("FX_MC1_F3_Core", (0.0, 0.86), 0.80, 0.070, 190, 356, 1.06, "purple_light"),
    ])

    # ---- mop_combo_2: gold tip sparks (frames 2-3) -------------------------
    add("mop_combo_2_2", [
        build_star_group("FX_MC2_F2_SparksGold",
                         [(0.46, 0.34, 0.10, 0.36, 4), (0.28, 0.20, 0.065, 0.38, 4), (0.62, 0.46, 0.07, 0.38, 4)],
                         1.05, "gold"),
        build_star_group("FX_MC2_F2_SparksLight",
                         [(0.55, 0.26, 0.055, 0.40, 4), (0.36, 0.42, 0.045, 0.40, 4)], 1.06, "gold_light"),
        build_star("FX_MC2_F2_SparkWhite", (0.72, 0.36), 0.045, 0.35, 1.07, "flash_core"),
    ])
    add("mop_combo_2_3", [
        build_star_group("FX_MC2_F3_SparksGold",
                         [(1.30, 0.60, 0.12, 0.36, 4), (1.02, 0.48, 0.075, 0.38, 4),
                          (1.50, 0.46, 0.07, 0.38, 4), (1.55, 0.72, 0.06, 0.40, 4)], 1.05, "gold"),
        build_star_group("FX_MC2_F3_SparksLight",
                         [(1.42, 0.64, 0.085, 0.38, 4), (1.16, 0.74, 0.06, 0.40, 4), (0.86, 0.40, 0.055, 0.40, 4)],
                         1.06, "gold_light"),
        build_star("FX_MC2_F3_SparkWhite", (1.36, 0.52), 0.06, 0.35, 1.07, "flash_core"),
        build_streak("FX_MC2_F3_GoldStreak", (0.78, 0.62), (1.46, 0.60), 0.09, 1.04, "gold"),
    ])

    # ---- mop_combo_3: wide purple/gold shockwave crescent (frames 3-4) -----
    add("mop_combo_3_3", [
        build_ribbon("FX_MC3_F3_GoldOuter", (0.0, 0.98), 1.00, 0.26, 188, 352, 1.04, "gold"),
        build_ribbon("FX_MC3_F3_PurpleMid", (0.0, 0.98), 1.00, 0.155, 188, 352, 1.055, "purple_arc"),
        build_ribbon("FX_MC3_F3_Core", (0.0, 0.98), 1.00, 0.060, 192, 348, 1.07, "smear_core"),
        build_star("FX_MC3_F3_ImpactGold", (0.0, 0.24), 0.18, 0.34, 1.08, "gold_light", points=6),
        build_star("FX_MC3_F3_ImpactWhite", (0.0, 0.24), 0.095, 0.38, 1.09, "flash_core", points=6),
    ])
    add("mop_combo_3_4", [
        build_ribbon("FX_MC3_F4_GoldOuter", (0.0, 1.05), 1.16, 0.13, 192, 348, 1.04, "gold"),
        build_ribbon("FX_MC3_F4_PurpleMid", (0.0, 1.05), 1.16, 0.075, 192, 348, 1.055, "purple_arc"),
        build_ribbon("FX_MC3_F4_Core", (0.0, 1.05), 1.16, 0.030, 196, 344, 1.07, "smear_core"),
    ])

    # ---- bucket_combo_1: impact lines on shield bash (frame 2) -------------
    bcx, bcy = 0.86, 0.64
    lines = [
        (10, 0.22, 0.64, 0.070, "white"), (50, 0.20, 0.54, 0.055, "gold_light"),
        (95, 0.20, 0.58, 0.065, "white"), (138, 0.20, 0.52, 0.050, "gold"),
        (182, 0.20, 0.56, 0.060, "white"), (226, 0.20, 0.50, 0.050, "gold_light"),
        (270, 0.20, 0.44, 0.055, "white"), (316, 0.20, 0.52, 0.055, "gold"),
    ]
    b1_objs = []
    for i, (ang, r0, r1, wd, mat) in enumerate(lines):
        a = math.radians(ang)
        p0 = (bcx + r0 * math.cos(a), bcy + r0 * math.sin(a))
        p1 = (bcx + r1 * math.cos(a), bcy + r1 * math.sin(a))
        b1_objs.append(build_streak(f"FX_BC1_F2_Line{i}", p0, p1, wd, 1.06, mat))
    b1_objs.append(build_star("FX_BC1_F2_Burst", (bcx, bcy), 0.15, 0.36, 1.07, "gold_light", points=6))
    b1_objs.append(build_star("FX_BC1_F2_BurstWhite", (bcx, bcy), 0.075, 0.4, 1.08, "flash_core", points=6))
    add("bucket_combo_1_2", b1_objs)

    # ---- bucket_combo_2: shield aura (frames 2-4) + golden ring (frame 3-4) -
    def aura_objs(prefix, rx, ry, thick, depth):
        objs = [
            build_ring(prefix + "_Aura", (0.0, 0.88), rx, ry, thick, depth, "aura"),
            build_ring(prefix + "_AuraInner", (0.0, 0.88), rx - 0.16, ry - 0.14, thick * 0.42, depth + 0.01, "purple_light"),
            build_star_group(prefix + "_AuraGlints",
                             [(rx * 0.82, 0.88 + ry * 0.58, 0.055, 0.34, 4),
                              (-rx * 0.86, 0.88 + ry * 0.48, 0.048, 0.34, 4),
                              (rx * 0.70, 0.88 - ry * 0.72, 0.042, 0.36, 4),
                              (-rx * 0.62, 0.88 - ry * 0.78, 0.038, 0.36, 4)], depth + 0.02, "white"),
        ]
        return objs

    add("bucket_combo_2_2", aura_objs("FX_BC2_F2", 0.66, 0.60, 0.055, 1.10))
    bc2_f3 = aura_objs("FX_BC2_F3", 0.86, 0.76, 0.070, 1.10)
    bc2_f3 += [
        build_ring("FX_BC2_F3_GoldRing", (0.98, 1.08), 0.56, 0.39, 0.095, 1.06, "gold"),
        build_ring("FX_BC2_F3_GoldRingInner", (0.98, 1.08), 0.42, 0.29, 0.040, 1.07, "gold_light"),
        build_star("FX_BC2_F3_RingGlint", (0.98, 1.47), 0.075, 0.34, 1.08, "flash_core"),
    ]
    add("bucket_combo_2_3", bc2_f3)
    bc2_f4 = aura_objs("FX_BC2_F4", 0.80, 0.71, 0.045, 1.10)
    bc2_f4 += [
        build_ring("FX_BC2_F4_GoldRing", (1.03, 1.14), 0.72, 0.49, 0.035, 1.06, "gold_light"),
    ]
    add("bucket_combo_2_4", bc2_f4)

    # ---- mop_spin: circular purple whirl ring on every frame (1-6) ----------
    for i in range(6):
        phase = 12.0 + i * 57.0
        add(f"mop_spin_{i + 1}", [
            build_ring(f"FX_MSpin_F{i + 1}_Main", (0.0, 0.86), 1.20, 0.52, 0.13, 1.04, "purple_arc",
                       a0_deg=phase, a1_deg=phase + 286, segments=44),
            build_ring(f"FX_MSpin_F{i + 1}_Core", (0.0, 0.86), 1.20, 0.52, 0.050, 1.05, "purple_light",
                       a0_deg=phase + 18, a1_deg=phase + 262, segments=40, taper=False),
            build_star_group(f"FX_MSpin_F{i + 1}_Dots",
                             [(1.20 * math.cos(math.radians(phase + 300)), 0.86 + 0.52 * math.sin(math.radians(phase + 300)), 0.07, 0.38, 4),
                              (1.20 * math.cos(math.radians(phase + 135)), 0.86 + 0.52 * math.sin(math.radians(phase + 135)), 0.05, 0.38, 4)],
                             1.06, "glow"),
        ])

    # ---- bucket_slam: radial gold shockwave + bubble pulse (frame 3) -------
    bs_objs = [
        build_ring("FX_BS_F3_ShockWhite", (0.0, 0.24), 1.46, 0.64, 0.032, 1.03, "white"),
        build_ring("FX_BS_F3_ShockGold", (0.0, 0.24), 1.26, 0.55, 0.115, 1.04, "gold"),
        build_ring("FX_BS_F3_ShockGoldInner", (0.0, 0.24), 0.96, 0.42, 0.052, 1.05, "gold_light"),
        build_ring("FX_BS_F3_Bubble", (0.0, 0.84), 1.08, 0.98, 0.080, 1.09, "aura"),
        build_ring("FX_BS_F3_BubbleInner", (0.0, 0.84), 0.92, 0.84, 0.034, 1.10, "white"),
    ]
    for k, (ang, rr) in enumerate(((25, 0.050), (150, 0.042), (215, 0.036), (310, 0.046), (85, 0.034))):
        a = math.radians(ang)
        bs_objs.append(build_disc(f"FX_BS_F3_BubbleHi{k}",
                                  (1.08 * math.cos(a), 0.84 + 0.98 * math.sin(a)),
                                  rr, rr, 1.11, "white", segments=12))
    add("bucket_slam_3", bs_objs)

    # ---- soap_dash: white/cyan/purple suds trailing behind (frames 1-3) -----
    add("soap_dash_1", [
        build_bubbles("FX_SD_F1_BubblesCyan", [(-0.25, 0.14, 0.075), (-0.45, 0.23, 0.060), (-0.08, 0.07, 0.050)], 1.05, "cyan_light", "white"),
        build_bubbles("FX_SD_F1_BubblesPurple", [(-0.34, 0.31, 0.055), (-0.58, 0.16, 0.045)], 1.05, "purple_light", "white"),
    ])
    add("soap_dash_2", [
        build_streak("FX_SD_F2_StreakWhite", (-1.34, 0.40), (-0.48, 0.34), 0.070, 1.03, "white"),
        build_streak("FX_SD_F2_StreakCyan", (-1.20, 0.60), (-0.62, 0.52), 0.055, 1.03, "cyan_light"),
        build_bubbles("FX_SD_F2_BubblesCyan",
                      [(-0.55, 0.28, 0.135), (-0.86, 0.47, 0.175), (-1.08, 0.27, 0.110), (-0.35, 0.13, 0.090), (-1.22, 0.55, 0.085)],
                      1.05, "cyan_light", "white"),
        build_bubbles("FX_SD_F2_BubblesPurple",
                      [(-0.70, 0.63, 0.120), (-1.00, 0.72, 0.100), (-0.42, 0.44, 0.080)],
                      1.05, "purple_light", "white"),
        build_bubbles("FX_SD_F2_BubblesWhite", [(-0.15, 0.24, 0.065), (-0.90, 0.20, 0.070)], 1.05, "white", "cyan_light"),
    ])
    add("soap_dash_3", [
        build_streak("FX_SD_F3_StreakWhite", (-1.48, 0.34), (-0.42, 0.30), 0.065, 1.03, "white"),
        build_streak("FX_SD_F3_StreakCyan", (-1.30, 0.56), (-0.55, 0.46), 0.050, 1.03, "cyan_light"),
        build_bubbles("FX_SD_F3_BubblesCyan",
                      [(-0.95, 0.22, 0.160), (-1.30, 0.38, 0.190), (-0.62, 0.46, 0.110), (-1.46, 0.62, 0.100), (-1.14, 0.76, 0.120)],
                      1.05, "cyan_light", "white"),
        build_bubbles("FX_SD_F3_BubblesPurple",
                      [(-0.84, 0.60, 0.100), (-1.26, 0.52, 0.130), (-0.55, 0.20, 0.085)],
                      1.05, "purple_light", "white"),
        build_bubbles("FX_SD_F3_BubblesWhite", [(-0.28, 0.22, 0.060), (-1.02, 0.36, 0.075)], 1.05, "white", "cyan_light"),
    ])

    # ---- victory sparkles (frames 2-4) -------------------------------------
    add("victory_2", [
        build_star_group("FX_Vic_F2_Gold",
                         [(-0.80, 1.46, 0.12, 0.35, 4), (0.88, 1.36, 0.125, 0.35, 4), (0.50, 1.66, 0.075, 0.36, 4)], 1.05, "gold"),
        build_star_group("FX_Vic_F2_Light",
                         [(-0.46, 1.74, 0.080, 0.36, 4), (0.16, 1.88, 0.065, 0.38, 4), (1.02, 1.08, 0.055, 0.38, 4)],
                         1.05, "gold_light"),
        build_star("FX_Vic_F2_White", (0.68, 1.82), 0.055, 0.34, 1.06, "flash_core"),
    ])
    add("victory_3", [
        build_star_group("FX_Vic_F3_Gold",
                         [(-0.72, 1.26, 0.090, 0.35, 4), (0.82, 1.22, 0.095, 0.35, 4)], 1.05, "gold"),
        build_star_group("FX_Vic_F3_Light",
                         [(0.22, 1.62, 0.062, 0.36, 4), (-0.26, 1.56, 0.048, 0.38, 4)], 1.05, "gold_light"),
        build_star("FX_Vic_F3_White", (0.88, 1.48), 0.045, 0.34, 1.06, "flash_core"),
    ])
    add("victory_4", [
        build_star_group("FX_Vic_F4_Gold",
                         [(-0.78, 1.42, 0.105, 0.35, 4), (0.86, 1.34, 0.110, 0.35, 4), (-0.10, 1.84, 0.065, 0.36, 4)], 1.05, "gold"),
        build_star_group("FX_Vic_F4_Light",
                         [(0.50, 1.66, 0.070, 0.36, 4), (0.98, 1.06, 0.050, 0.38, 4)], 1.05, "gold_light"),
        build_star("FX_Vic_F4_White", (-0.48, 1.74), 0.050, 0.34, 1.06, "flash_core"),
    ])

    # ---- defeat: dizzy stars (frames 1-2) + bucket wobble marks (frame 4) ---
    add("defeat_1", [
        build_star_group("FX_Def_F1_Stars",
                         [(-0.28, 1.56, 0.090, 0.36, 4), (0.22, 1.64, 0.075, 0.36, 4), (0.54, 1.46, 0.055, 0.38, 4)], 1.05, "gold"),
        build_star("FX_Def_F1_White", (-0.02, 1.42), 0.045, 0.34, 1.06, "flash_core"),
    ])
    add("defeat_2", [
        build_star_group("FX_Def_F2_Stars",
                         [(-0.38, 1.52, 0.080, 0.36, 4), (0.16, 1.68, 0.090, 0.36, 4), (0.46, 1.42, 0.055, 0.38, 4)], 1.05, "gold_light"),
        build_star("FX_Def_F2_White", (-0.10, 1.36), 0.050, 0.34, 1.06, "flash_core"),
    ])
    add("defeat_4", [
        build_ring("FX_Def_F4_WobbleA", (1.06, 1.40), 0.25, 0.25, 0.040, 1.05, "gold",
                   a0_deg=-70, a1_deg=20, segments=14, taper=True),
        build_ring("FX_Def_F4_WobbleB", (1.06, 1.40), 0.25, 0.25, 0.040, 1.05, "gold_light",
                   a0_deg=110, a1_deg=200, segments=14, taper=True),
        build_star("FX_Def_F4_Spark", (1.36, 1.60), 0.065, 0.36, 1.06, "flash_core"),
    ])

    return fx


def set_fx_visibility(fx, action_name, frame):
    key = f"{action_name}_{frame}"
    visible = set(fx.get(key, []))
    all_objs = set()
    for objs in fx.values():
        all_objs.update(objs)
    for obj in all_objs:
        hide = obj not in visible
        obj.hide_render = hide
        obj.hide_viewport = hide


# ---------------------------------------------------------------------------
# World / render / camera
# ---------------------------------------------------------------------------

def setup_world_and_render(scene):
    world = bpy.data.worlds.new("ChromaKey_Green_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (250, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (0, 0)
    bg.inputs["Color"].default_value = (0.0, 1.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    world.color = (0.0, 1.0, 0.0)

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = RES
    scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.render.film_transparent = False
    scene.render.filter_size = 0.75
    scene.render.dither_intensity = 0.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    scene.render.use_file_extension = True
    scene.render.use_overwrite = True
    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    try:
        scene.view_settings.use_curve_mapping = False
    except Exception:
        pass
    try:
        scene.display_settings.display_device = "sRGB"
    except Exception:
        pass
    ee = scene.eevee
    for attr, val in (("taa_render_samples", 32), ("use_raytracing", False), ("use_gtao", False),
                      ("use_shadows", False), ("use_bloom", False)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    scene.frame_start = 1
    scene.frame_end = 7


def compute_bounds_and_camera(scene, rig, meshes, actions, fx):
    frames = list(ACTIONS.items())
    lo_u = lo_v = 1e9
    hi_u = hi_v = -1e9
    dg = bpy.context.evaluated_depsgraph_get()
    for act_name, nframes in frames:
        act = actions[act_name]
        set_action(rig, act)
        for f in range(1, nframes + 1):
            scene.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for obj in meshes.values():
                eo = obj.evaluated_get(dg)
                me = eo.to_mesh()
                mw = eo.matrix_world
                for v in me.vertices:
                    co = mw @ v.co
                    u = co.x
                    vv = co.y * math.sin(PITCH) + co.z * math.cos(PITCH)
                    if u < lo_u: lo_u = u
                    if u > hi_u: hi_u = u
                    if vv < lo_v: lo_v = vv
                    if vv > hi_v: hi_v = vv
                eo.to_mesh_clear()
    # include static FX overlay bounds so the smear/flash never clip
    for objs in fx.values():
        for obj in objs:
            for v in obj.data.vertices:
                co = obj.matrix_world @ v.co
                u = co.x
                vv = co.y * math.sin(PITCH) + co.z * math.cos(PITCH)
                if u < lo_u: lo_u = u
                if u > hi_u: hi_u = u
                if vv < lo_v: lo_v = vv
                if vv > hi_v: hi_v = vv
    width = hi_u - lo_u
    height = hi_v - lo_v
    cu = (lo_u + hi_u) * 0.5
    cv = (lo_v + hi_v) * 0.5
    ortho_scale = max(width, height) * 1.10
    target = RIGHT * cu + UP * cv
    cam_data = bpy.data.cameras.get("SpriteCamera")
    cam = bpy.data.objects.get("SpriteCamera")
    if cam_data is None:
        cam_data = bpy.data.cameras.new("SpriteCamera")
    if cam is None:
        cam = bpy.data.objects.new("SpriteCamera", cam_data)
        cam_col = bpy.data.collections.get("Camera_Rig")
        if cam_col is None:
            cam_col = bpy.data.collections.new("Camera_Rig")
            scene.collection.children.link(cam_col)
        cam_col.objects.link(cam)
    elif cam.name not in bpy.data.collections.get("Camera_Rig").objects:
        bpy.data.collections.get("Camera_Rig").objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho_scale
    cam.data.clip_start = 0.1
    cam.data.clip_end = 100.0
    cam.rotation_euler = (math.radians(90.0 - PITCH_DEG), 0.0, 0.0)
    cam.location = target - LOOK * 6.0
    scene.camera = cam
    info = {"bounds_u": [lo_u, hi_u], "bounds_v": [lo_v, hi_v], "width": width, "height": height,
            "center_uv": [cu, cv], "ortho_scale": ortho_scale, "camera_loc": list(cam.location),
            "camera_rot_deg": [math.degrees(a) for a in cam.rotation_euler], "pitch_deg": PITCH_DEG}
    print("[janitor] camera:", info)
    return cam, info


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_frame(scene, rig, actions, fx, action_name, frame, out_dir):
    set_action(rig, actions[action_name])
    reset_pose(rig)
    set_fx_visibility(fx, action_name, frame)
    scene.frame_set(frame)
    # re-apply action pose (frame_set evaluates fcurves)
    path = os.path.join(out_dir, f"{action_name}_{frame:02d}.png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def render_all(scene, rig, actions, fx, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    rendered = []
    for act_name, nframes in ACTIONS.items():
        for f in range(1, nframes + 1):
            p = render_frame(scene, rig, actions, fx, act_name, f, out_dir)
            rendered.append(p)
            print("[janitor] rendered", p)
    return rendered


def export_glb(path=None):
    """Export the rig + 3 skinned meshes + all 14 actions as a game-ready GLB (Y-up)."""
    path = path or os.path.join(OUT_DIR, "night_shift_janitor.glb")
    rig = bpy.data.objects["JanitorRig"]
    meshes = [bpy.data.objects[n] for n in ("Janitor_Body", "Janitor_Mop", "Janitor_BucketShield")]
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = rig
    kw = dict(
        filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
        export_animations=True, export_animation_mode="ACTIONS", export_skins=True, export_morph=False,
        export_cameras=False, export_lights=False, export_materials="EXPORT",
        export_anim_slide_to_zero=True, export_force_sampling=True,
        export_optimize_animation_size=False, export_action_filter=False, export_nla_strips=False,
        export_reset_pose_bones=True, export_def_bones=False,
    )
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError as exc:
        print("[janitor] glTF export retry:", exc)
        for k in ("export_anim_slide_to_zero", "export_optimize_animation_size", "export_nla_strips", "export_action_filter"):
            kw.pop(k, None)
        bpy.ops.export_scene.gltf(**kw)
    print("[janitor] exported", path, os.path.getsize(path) if os.path.exists(path) else "MISSING")
    return path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    if STAGE == "render":
        scene = bpy.context.scene
        rig = bpy.data.objects["JanitorRig"]
        meshes = {k: bpy.data.objects[n] for k, n in (("Body", "Janitor_Body"), ("Mop", "Janitor_Mop"), ("Bucket", "Janitor_BucketShield"))}
        actions = {n: bpy.data.actions[n] for n in ACTIONS}
        fx = collect_fx()
        render_all(scene, rig, actions, fx, OUT_DIR)
        print(f"[janitor] render stage done in {time.time() - t0:.1f}s")
        return

    if STAGE == "extend":
        # Incremental update of the loaded night_shift_janitor.blend:
        # keep the existing rig / meshes / core actions intact and add the new 10 actions + FX.
        scene = bpy.context.scene
        for cname in ("Rig", "Mesh", "Camera_Rig"):
            col = bpy.data.collections.get(cname)
            if col is not None:
                COLS[cname] = col
        rig = bpy.data.objects["JanitorRig"]
        meshes = {k: bpy.data.objects[n] for k, n in (("Body", "Janitor_Body"), ("Mop", "Janitor_Mop"), ("Bucket", "Janitor_BucketShield"))}
        # refresh palette materials in case new material names were added to the script
        for m in bpy.data.materials:
            MATS.setdefault(m.name, m)
        ensure = {"cyan": "#67E8F9", "cyan_light": "#CFFAFE", "aura": "#E9D5FF", "purple_arc": "#8B5CF6",
                  "flash_core": "#FFFFFF", "smear_core": "#FFFFFF", "flash": "#FDE68A"}
        for k, v in ensure.items():
            MATS.setdefault(k, bpy.data.materials.get(k) or make_emit(k, v))
        # remove only previously-created new actions + tracks (never the core 4)
        if rig.animation_data is None:
            rig.animation_data_create()
        rig.animation_data.action = None
        for old_track in list(rig.animation_data.nla_tracks):
            if old_track.name in NEW_ACTIONS:
                rig.animation_data.nla_tracks.remove(old_track)
        for name in NEW_ACTIONS:
            old_act = bpy.data.actions.get(name)
            if old_act is not None:
                bpy.data.actions.remove(old_act)
        # remove only FX_* overlay objects from any earlier extend run
        for obj in list(bpy.data.objects):
            if obj.name.startswith("FX_"):
                bpy.data.objects.remove(obj, do_unlink=True)
        tag_existing_fx()
        new_actions = build_actions(rig, names=list(NEW_ACTIONS.keys()))
        new_fx = build_new_fx()
        fx = collect_fx()
        rig.animation_data.action = None
        # re-apply render/world settings (keeps the existing world; no duplicate world datablock)
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = RES
        scene.render.resolution_y = RES
        scene.render.resolution_percentage = 100
        scene.render.fps = FPS
        scene.render.fps_base = 1.0
        scene.render.film_transparent = False
        scene.render.filter_size = 0.75
        scene.render.dither_intensity = 0.0
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = "8"
        scene.view_settings.view_transform = "Standard"
        try:
            scene.view_settings.look = "None"
        except Exception:
            pass
        scene.view_settings.exposure = 0.0
        scene.view_settings.gamma = 1.0
        cam, info = compute_bounds_and_camera(scene, rig, meshes, {**{n: bpy.data.actions[n] for n in CORE_ACTIONS}, **new_actions}, fx)
        try:
            bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
            print("[janitor] saved", BLEND_PATH)
        except Exception as exc:
            print("[janitor] save failed:", exc)
        try:
            export_glb()
        except Exception as exc:
            print("[janitor] glb export failed:", exc)
        print(f"[janitor] extend done in {time.time() - t0:.1f}s; actions={[a.name for a in bpy.data.actions]} fx_keys={len(fx)}")
        return

    if STAGE == "export":
        export_glb()
        print(f"[janitor] export stage done in {time.time() - t0:.1f}s")
        return

    clear_scene()
    scene = bpy.context.scene
    setup_collections(scene)
    build_palette()
    build_geometry()
    rig = build_armature()
    meshes = finalize_meshes(rig)
    actions = build_actions(rig)
    fx = build_fx()
    fx.update(build_new_fx())
    for objs in fx.values():
        for o in objs:
            o.hide_render = True
    setup_world_and_render(scene)
    cam, info = compute_bounds_and_camera(scene, rig, meshes, actions, fx)
    try:
        bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
        print("[janitor] saved", BLEND_PATH)
    except Exception as exc:
        print("[janitor] save failed:", exc)
    try:
        export_glb()
    except Exception as exc:
        print("[janitor] glb export failed:", exc)
    print(f"[janitor] build done in {time.time() - t0:.1f}s; objects={len(bpy.data.objects)} actions={list(actions)}")

    if STAGE == "build":
        # verification frame: attack peak
        p = render_frame(scene, rig, actions, fx, "attack", 3, OUT_DIR)
        print("[janitor] TEST FRAME:", p)
    elif STAGE == "all":
        render_all(scene, rig, actions, fx, OUT_DIR)


if globals().get("RUN_MAIN", True):
    main()
