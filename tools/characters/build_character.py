"""Procedural low-poly rigged + animated character glTF builder (runs inside Blender).

Usage from Blender MCP:  exec(compile(open(SCRIPT).read(), SCRIPT, 'exec'), {'CHARACTER': 'mudling'})

Outputs under art_src/work/characters/<character>/:
    <character>.blend, <character>.glb, renders/*.png
"""
from __future__ import annotations

import math
import os
import time

import bmesh
import bpy
from mathutils import Matrix, Vector

CHARACTER = globals().get("CHARACTER", "mudling")
ROOT = r"D:\Godot\new Game\0xTream"
OUT_ROOT = os.path.join(ROOT, "art_src", "work", "characters")
OUT_DIR = os.path.join(OUT_ROOT, CHARACTER)
RENDER_DIR = os.path.join(OUT_DIR, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)

MATS = {}
PARTS = {}


# ---------------------------------------------------------------------------
# Colour / materials
# ---------------------------------------------------------------------------

def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h: str):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def make_emit(name: str, hexcol: str):
    col = hex_lin(hexcol)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*col, 1.0)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*col, 1.0)
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


PALETTE = {
    "ink": "#14101C",
    "purple": "#8B5CF6", "purple_dark": "#4C3494", "purple_deep": "#2F2158", "purple_light": "#C4B5FD",
    "gold": "#F59E0B", "gold_light": "#FCD34D", "gold_dark": "#B45309",
    "white": "#FAF6EE",
    "bone": "#EDE3C8", "bone_dark": "#B9A77C",
    "crypt_bone": "#CFE0DC", "crypt_bone_dark": "#8FA6A4",
    "mud": "#7A5230", "mud_dark": "#523420", "mud_light": "#9A6B40",
    "moss": "#6E8B3D", "moss_dark": "#445A22",
    "rock": "#7C7468", "rock_dark": "#565048",
    "amber": "#FBBF24", "amber_dark": "#B45309",
    "eye_orange": "#FF8A1E", "eye_red": "#FF4A2E", "eye_cyan": "#67E8F9", "eye_dark": "#2A1420",
    "steel": "#9CA6BA", "steel_dark": "#5E687C", "steel_deep": "#3D4456",
    "rust": "#A85A2A", "rust_dark": "#6E3A1C",
    "wood": "#7A4A2C", "wood_dark": "#4E2F1B", "leather": "#5E3A24",
    "crimson": "#DC2626", "crimson_dark": "#7F1D1D",
    "cyan": "#67E8F9", "cyan_light": "#CFFAFE",
    "glow_purple": "#DDD6FE",
    "furnace": "#FF9A3C",
    "imp_red": "#D93A2B", "imp_dark": "#8F1D18", "cream": "#F5E6C8", "hoof": "#3A2A22",
    "demon_skin": "#C23373", "demon_dark": "#8A1F52", "suit": "#2E2E3A", "suit_dark": "#1C1C26",
    "slime_green": "#5FCB3C", "slime_dark": "#2F8F2A", "slime_light": "#B8F07A",
    "turkey": "#B97A3E", "turkey_dark": "#7A4A22",
    # --- v2 painted-cel tones (iter-02) ---
    "bone_light": "#FFF6DC", "bone_shadow": "#D6C49A",
    "crypt_bone_light": "#F0FBF8", "crypt_bone_shadow": "#A9BFBC",
    "steel_light": "#C9D2E2", "steel_shadow": "#7C879F",
    "rust_light": "#D97A3A", "rust_edge": "#F4A85A",
    "ivory": "#F7E9CD", "ivory_dark": "#D9C39B", "horn_brown": "#8A5A33", "horn_brown_dark": "#5E3A1F",
    "mud_gloss": "#D9A66C", "mud_shine": "#F4D6AC", "mud_deep": "#3E2718",
    "moss_glow": "#9BE564", "moss_bright": "#D0FA84",
    "amber_glow": "#FFB020", "amber_hot": "#FFE066", "amber_deep": "#E08A0C",
    "petal": "#A78BFA", "petal_light": "#DDD6FE", "petal_deep": "#7C5CE0",
    "gold_bright": "#FFE08A", "white_glow": "#FFFFFF",
    "cloth_purple": "#6D4AC4", "cloth_purple_dark": "#49308F", "cloth_purple_light": "#9B7CE8",
    "wood_light": "#A0673F", "wood_dark": "#4E2F1B",
    "acid_green": "#8CE83C", "acid_dark": "#3F9B1E", "acid_glow": "#D9FF66",
    "oil_dark": "#1B1730", "oil_mid": "#2D2548", "oil_cyan": "#4FD8E0", "oil_purple": "#9B7CF8",
    "oil_yellow": "#FDE047", "oil_sheen": "#7FE9F0",
    "gold_core": "#FFD24A", "gold_deep": "#C78A12",
    "rat_fur": "#8A8A96", "rat_dark": "#5C5C68", "rat_pink": "#E8A0A8", "rat_red": "#E23A3A",
    "wing_feather": "#F5ECD8", "wing_cream": "#FFF9EC",
    # --- iter-03 polishes (boss_mud / mudling) + iter-02 rebuilds (gold_slime / oil_blob / rat) ---
    "mud_purple_rim": "#9A78C8", "mud_gold_edge": "#F3C06A",
    "mouth_brown": "#5B3216", "amber_band": "#C97A0E", "slime_glow": "#FFF3B0",
    "oil_deep": "#141026", "oil_cyan_spec": "#38BDF8", "oil_purple_spec": "#8B5CF6",
    "oil_eye_glow": "#FFE45C", "oil_bubble": "#7FE0F5", "oil_frown": "#120E24",
    "rat_charcoal": "#3B3B48", "rat_slate": "#4C4C5C", "rat_hi": "#7B7B92",
    "rat_ear_rim": "#26232F", "rat_pink_deep": "#D1637C", "rat_red_glow": "#FF5A4A",
    "rat_brow": "#141019",
    "book_eye": "#FF4FA3", "book_eye_light": "#FF8AC4", "page_cream": "#F5E9C8",
    "dust_indigo": "#4B4A8E", "dust_dark": "#2C2B5C", "dust_deep": "#161536", "dust_light": "#7F7EC4",
    "dust_pale": "#C9C3E0",
    "imp_orange": "#F28C28", "imp_orange_dark": "#B85C12", "denim": "#3B5B8C", "denim_dark": "#263C5E",
    "goblin_green": "#5FBF4A", "goblin_dark": "#357F2A", "tie_green": "#2FA34A", "coat_white": "#F7F4EC",
    "coat_shadow": "#CFC9BC", "brass": "#C9973A", "brass_light": "#F0C860", "hair_white": "#F2F0E8",
    "glass": "#BFE9E0", "potion_green": "#8CFF4A", "potion_glow": "#D9FF66", "lavender": "#B8A4F0",
    "ghost_green": "#6BE38A", "ghost_purple": "#9B6CF0", "tablecloth": "#B91C2E", "tablecloth_dark": "#7C1020",
    "pie_gold": "#D99A2B", "iron": "#6E7686", "iron_dark": "#3E4452", "chain": "#7A8292",
    "ember": "#FF7B2E", "lens_green": "#8CFF4A", "robe_purple": "#5B3AA8", "robe_dark": "#38226B",
    "stamp_red": "#C81E2E", "quill_white": "#FFFDF5", "candle_purple": "#8B5CF6", "bone_ivory": "#F2E8CE",
    "hook_steel": "#A6B0C2", "lantern_glow": "#7EF9FF",
    "demon_red": "#C2262E", "demon_red_dark": "#7E1418", "laser_red": "#FF2A2A",
    "oil_body": "#3D2E78", "rat_grey": "#8E8E9C",
}

# Global per-character detail multiplier (set by a builder before adding parts) and
# optional triangle budget handling in finalize_meshes.
DETAIL = 1.0


def build_palette():
    for k, v in PALETTE.items():
        MATS[k] = make_emit(k, v)
    MATS["ink"].use_backface_culling = True


# ---------------------------------------------------------------------------
# Scene helpers / mesh primitives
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
    bpy.context.scene.collection.objects.link(obj)
    if bone:
        vg = obj.vertex_groups.new(name=bone)
        vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    PARTS.setdefault(group, []).append(obj)
    return obj


def _rot_matrix(rot_deg):
    if not rot_deg:
        return Matrix.Identity(4)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    return (Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X"))


def add_box(name, loc, size, mat, bone, group="Body", bevel=0.03, rot=None, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bv = min(bevel, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bv, offset_type="OFFSET",
                        segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    M = Matrix.Translation(Vector(loc)) @ _rot_matrix(rot)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def add_sphere(name, loc, radii, mat, bone, group="Body", segments=16, rings=10, rot=None, smooth=True):
    # clamp detail so painted-cel parts stay game-friendly on Web
    segments = min(segments, 12)
    rings = min(rings, 8)
    if DETAIL < 1.0:
        segments = max(6, int(round(segments * DETAIL)))
        rings = max(4, int(round(rings * DETAIL)))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    M = Matrix.Translation(Vector(loc)) @ _rot_matrix(rot)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def add_cyl(name, p1, p2, r1, r2, mat, bone, group="Body", segments=12, smooth=True):
    segments = min(segments, 16)
    if DETAIL < 1.0:
        segments = max(5, int(round(segments * DETAIL)))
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


def add_cone(name, base, tip, radius, mat, bone, group="Body", segments=10):
    return add_cyl(name, base, tip, radius, 0.005, mat, bone, group, segments=segments, smooth=False)


def add_torus(name, center, major, minor, mat, bone, group="Body", axis=(0, 0, 1), major_seg=20, minor_seg=8):
    major_seg = min(major_seg, 16)
    minor_seg = min(minor_seg, 6)
    if DETAIL < 1.0:
        major_seg = max(8, int(round(major_seg * DETAIL)))
        minor_seg = max(4, int(round(minor_seg * DETAIL)))
    bm = bmesh.new()
    rings = []
    for i in range(major_seg):
        ang = 2.0 * math.pi * i / major_seg
        ca, sa = math.cos(ang), math.sin(ang)
        ring = []
        for j in range(minor_seg):
            b = 2.0 * math.pi * j / minor_seg
            rr = major + minor * math.cos(b)
            ring.append(bm.verts.new((rr * ca, rr * sa, minor * math.sin(b))))
        rings.append(ring)
    for i in range(major_seg):
        r0 = rings[i]
        r1 = rings[(i + 1) % major_seg]
        for j in range(minor_seg):
            bm.faces.new((r0[j], r0[(j + 1) % minor_seg], r1[(j + 1) % minor_seg], r1[j]))
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    M = Matrix.Translation(Vector(center)) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=True)


def add_prism(name, pts_xz, thickness, mat, bone, group="Body", y=0.0, bevel=0.0):
    """Flat extruded polygon in the XZ plane (blade silhouettes, petals, cloth)."""
    bm = bmesh.new()
    n = len(pts_xz)
    front = [bm.verts.new((x, y - thickness * 0.5, z)) for x, z in pts_xz]
    back = [bm.verts.new((x, y + thickness * 0.5, z)) for x, z in pts_xz]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], back[i], back[j], front[j]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="OFFSET",
                        segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return _finish(bm, name, MATS[mat], bone, group, smooth=False)


def add_curve_horn(name, pts, radii, mats, bone, group="Body", segments=10, smooth=True):
    """Segmented curved horn/tendril following a polyline. mats may be a single name or a list per point."""
    objs = []
    mid = len(pts) // 2
    for i in range(len(pts) - 1):
        m = mats if isinstance(mats, str) else mats[min(i, len(mats) - 1)]
        objs.append(add_cyl(f"{name}_{i}", pts[i], pts[i + 1], radii[i], radii[i + 1], m, bone, group,
                            segments=segments, smooth=smooth))
        if i > 0:
            add_sphere(f"{name}_joint{i}", pts[i], (radii[i] * 1.02,) * 3, m, bone, group,
                       segments=10, rings=6)
    return objs


def star_pts(cx, cz, r_out, r_in, n=5, rot_deg=90.0):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot_deg) + i * math.pi / n
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(a) * r, cz + math.sin(a) * r))
    return pts


def leaf_pts(cx, cz, length, width, tilt_deg=0.0):
    """Pointed leaf silhouette in XZ, root at bottom (cx, cz), tip up after tilt."""
    a = math.radians(tilt_deg)
    raw = [(0.0, 0.0), (width * 0.5, length * 0.38), (width * 0.32, length * 0.72), (0.0, length),
           (-width * 0.32, length * 0.72), (-width * 0.5, length * 0.38)]
    out = []
    for x, z in raw:
        out.append((cx + x * math.cos(a) - z * math.sin(a), cz + x * math.sin(a) + z * math.cos(a)))
    return out


def add_leaf(name, cx, cz, length, width, thickness, mat, bone, group="Body", y=0.0, tilt_deg=0.0):
    return add_prism(name, leaf_pts(cx, cz, length, width, tilt_deg), thickness, mat, bone, group, y=y)


def add_lathe(name, profile, mat, bone, group="Body", segments=24, scale=(1.0, 1.0),
              center=(0.0, 0.0), smooth=True, rot=None):
    """Solid of revolution around Z from a bottom->top [(radius, z), ...] profile.
    Radius 0 at either end creates a pole; non-zero ends are capped."""
    if DETAIL < 1.0:
        segments = max(8, int(round(segments * DETAIL)))
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((center[0], center[1], z))])
        else:
            ring = []
            for i in range(segments):
                a = 2.0 * math.pi * i / segments
                ring.append(bm.verts.new((center[0] + r * scale[0] * math.cos(a),
                                          center[1] + r * scale[1] * math.sin(a), z)))
            rings.append(ring)
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for i in range(segments):
                bm.faces.new((a[0], b[(i + 1) % segments], b[i]))
        elif len(b) == 1:
            for i in range(segments):
                bm.faces.new((a[i], a[(i + 1) % segments], b[0]))
        else:
            for i in range(segments):
                j = (i + 1) % segments
                bm.faces.new((a[i], a[j], b[j], b[i]))
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if rot:
        bmesh.ops.transform(bm, matrix=_rot_matrix(rot), verts=bm.verts)
    return _finish(bm, name, MATS[mat], bone, group, smooth=smooth)


def add_arc(name, pts, radii, mats, bone, group="Body", segments=8, smooth=True):
    """Curved tube along a 3D polyline (radii/mats may be scalars or per-point/per-segment lists)."""
    n = len(pts)
    rs = list(radii) if isinstance(radii, (list, tuple)) else [radii] * n
    ms = list(mats) if isinstance(mats, (list, tuple)) else [mats] * (n - 1)
    for i in range(n - 1):
        add_cyl(f"{name}_{i}", pts[i], pts[i + 1], rs[i], rs[i + 1], ms[min(i, len(ms) - 1)], bone, group,
                segments=segments, smooth=smooth)
        if i > 0:
            add_sphere(f"{name}_j{i}", pts[i], (rs[i] * 1.02,) * 3, ms[min(i - 1, len(ms) - 1)], bone, group,
                       segments=10, rings=6)


def flip_last_object(obj):
    """Reverse face winding of a freshly created part (for explicit ink shells)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


# ---------------------------------------------------------------------------
# Armature
# ---------------------------------------------------------------------------

def build_armature(rig_name, bones):
    arm_data = bpy.data.armatures.new(rig_name)
    rig = bpy.data.objects.new(rig_name, arm_data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for bname, head, tail, parent in bones:
        b = arm_data.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
        eb[bname] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def finalize_meshes(rig, mesh_names, outline=0.026, outlines=None, target_tris=None):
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
        obj.name = mesh_names[group]
        obj.data.name = obj.name + "_mesh"
        ink_index = len(obj.data.materials)
        obj.data.materials.append(MATS["ink"])
        arm_mod = obj.modifiers.new("Armature", "ARMATURE")
        arm_mod.object = rig
        arm_mod.use_vertex_groups = True
        # optional triangle budget: decimate the base mesh before the outline shell
        # (Solidify duplicates the mesh, so the final count is ~2x the decimated base)
        tgt = None
        if isinstance(target_tris, dict):
            tgt = target_tris.get(group)
        elif isinstance(target_tris, (int, float)):
            tgt = target_tris
        if tgt:
            base_tris = sum(max(len(p.vertices) - 2, 1) for p in obj.data.polygons)
            ratio = max(0.05, min(1.0, (float(tgt) * 0.5) / max(base_tris, 1)))
            if ratio < 0.995:
                dec = obj.modifiers.new("TriBudget", "DECIMATE")
                dec.decimate_type = "COLLAPSE"
                dec.ratio = ratio
                dec.use_collapse_triangulate = True
                print(f"[char] {CHARACTER} {group} decimate {base_tris}->~{int(base_tris * ratio)} tris (ratio {ratio:.2f})")
        sol = obj.modifiers.new("InkOutline", "SOLIDIFY")
        sol.thickness = (outlines or {}).get(group, outline)
        sol.offset = 1.0
        sol.use_flip_normals = True
        sol.use_rim = False
        sol.material_offset = ink_index
        sol.use_even_offset = False
        obj.parent = rig
        joined[group] = obj
    bpy.ops.object.select_all(action="DESELECT")
    return joined


# ---------------------------------------------------------------------------
# Animation helpers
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
    try:
        fcurves = list(act.fcurves)
    except Exception:
        fcurves = []
    if not fcurves:
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        fcurves.extend(list(bag.fcurves))
        except Exception:
            pass
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()
    return act


def P(base, overrides):
    """Fill every animated bone with a pose (defaults to identity)."""
    pose = {}
    for b in base:
        pose[b] = {"rot": (0.0, 0.0, 0.0), "loc": (0.0, 0.0, 0.0)}
    for b, spec in overrides.items():
        pose.setdefault(b, {"rot": (0.0, 0.0, 0.0), "loc": (0.0, 0.0, 0.0)})
        pose[b] = dict(pose[b])
        pose[b].update(spec)
    return pose


# ---------------------------------------------------------------------------
# Character definitions
# ---------------------------------------------------------------------------

def humanoid_bones(scale=1.0, prefix=""):
    s = scale
    def v(x, y, z):
        return (x * s, y * s, z * s)
    return [
        ("root", v(0, 0, 0.0), v(0, 0, 0.15), None),
        ("hips", v(0, 0, 0.78), v(0, 0, 0.94), "root"),
        ("spine", v(0, 0, 0.94), v(0, 0, 1.20), "hips"),
        ("head", v(0, 0, 1.22), v(0, 0, 1.55), "spine"),
        ("upper_arm.L", v(0.28, 0, 1.15), v(0.42, 0, 0.94), "spine"),
        ("forearm.L", v(0.42, 0, 0.94), v(0.42, 0, 0.66), "upper_arm.L"),
        ("hand.L", v(0.42, 0, 0.66), v(0.42, 0, 0.55), "forearm.L"),
        ("upper_arm.R", v(-0.28, 0, 1.15), v(-0.42, 0, 0.94), "spine"),
        ("forearm.R", v(-0.42, 0, 0.94), v(-0.42, 0, 0.66), "upper_arm.R"),
        ("hand.R", v(-0.42, 0, 0.66), v(-0.42, 0, 0.55), "forearm.R"),
        ("thigh.L", v(0.12, 0, 0.78), v(0.12, 0, 0.40), "hips"),
        ("shin.L", v(0.12, 0, 0.40), v(0.12, 0, 0.05), "thigh.L"),
        ("thigh.R", v(-0.12, 0, 0.78), v(-0.12, 0, 0.40), "hips"),
        ("shin.R", v(-0.12, 0, 0.40), v(-0.12, 0, 0.05), "thigh.R"),
    ]


HUMANOID_ANIM_BONES = ["hips", "spine", "head", "upper_arm.L", "forearm.L", "upper_arm.R", "forearm.R",
                       "thigh.L", "shin.L", "thigh.R", "shin.R"]


def humanoid_actions(rig, extra_boss=False, weapon_side="R"):
    B = HUMANOID_ANIM_BONES

    def _swap(ov):
        if weapon_side != "L":
            return ov
        swapmap = {"upper_arm.R": "upper_arm.L", "forearm.R": "forearm.L", "hand.R": "hand.L",
                   "upper_arm.L": "upper_arm.R", "forearm.L": "forearm.R", "hand.L": "hand.R"}
        return {swapmap.get(k, k): v for k, v in ov.items()}

    def fp(frames):
        out = []
        for f, ov in frames:
            out.append((f, P(B, _swap(ov))))
        return out

    actions = {}
    # Idle 2.04s loop (1..49 @24fps)
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"spine": {"rot": (2, 0, 0)}, "head": {"rot": (0, 4, 0)},
              "upper_arm.L": {"rot": (0, 0, 5)}, "upper_arm.R": {"rot": (0, 0, -5)}}),
        (25, {"spine": {"rot": (-2, 0, 0)}, "head": {"rot": (0, 0, 0)},
              "upper_arm.L": {"rot": (0, 0, -3)}, "upper_arm.R": {"rot": (0, 0, 3)}}),
        (37, {"spine": {"rot": (2, 0, 0)}, "head": {"rot": (0, -4, 0)},
              "upper_arm.L": {"rot": (0, 0, 5)}, "upper_arm.R": {"rot": (0, 0, -5)}}),
        (49, {}),
    ])
    # Move 1.0s loop (1..25) in place
    actions["Move"] = fp([
        (1,  {"thigh.L": {"rot": (24, 0, 0)}, "shin.L": {"rot": (-8, 0, 0)},
              "thigh.R": {"rot": (-22, 0, 0)}, "shin.R": {"rot": (-30, 0, 0)},
              "upper_arm.R": {"rot": (22, 0, 0)}, "upper_arm.L": {"rot": (-22, 0, 0)},
              "spine": {"rot": (4, 0, 0)}, "hips": {"loc": (0, 0, 0.0), "rot": (0, 0, 4)}}),
        (7,  {"thigh.L": {"rot": (0, 0, 0)}, "shin.L": {"rot": (0, 0, 0)},
              "thigh.R": {"rot": (0, 0, 0)}, "shin.R": {"rot": (0, 0, 0)},
              "upper_arm.R": {"rot": (0, 0, 0)}, "upper_arm.L": {"rot": (0, 0, 0)},
              "spine": {"rot": (6, 0, 0)}, "hips": {"loc": (0, 0, 0.045), "rot": (0, 0, 0)}}),
        (13, {"thigh.R": {"rot": (24, 0, 0)}, "shin.R": {"rot": (-8, 0, 0)},
              "thigh.L": {"rot": (-22, 0, 0)}, "shin.L": {"rot": (-30, 0, 0)},
              "upper_arm.L": {"rot": (22, 0, 0)}, "upper_arm.R": {"rot": (-22, 0, 0)},
              "spine": {"rot": (4, 0, 0)}, "hips": {"loc": (0, 0, 0.0), "rot": (0, 0, -4)}}),
        (19, {"thigh.L": {"rot": (0, 0, 0)}, "shin.L": {"rot": (0, 0, 0)},
              "thigh.R": {"rot": (0, 0, 0)}, "shin.R": {"rot": (0, 0, 0)},
              "upper_arm.R": {"rot": (0, 0, 0)}, "upper_arm.L": {"rot": (0, 0, 0)},
              "spine": {"rot": (6, 0, 0)}, "hips": {"loc": (0, 0, 0.045), "rot": (0, 0, 0)}}),
        (25, {"thigh.L": {"rot": (24, 0, 0)}, "shin.L": {"rot": (-8, 0, 0)},
              "thigh.R": {"rot": (-22, 0, 0)}, "shin.R": {"rot": (-30, 0, 0)},
              "upper_arm.R": {"rot": (22, 0, 0)}, "upper_arm.L": {"rot": (-22, 0, 0)},
              "spine": {"rot": (4, 0, 0)}, "hips": {"loc": (0, 0, 0.0), "rot": (0, 0, 4)}}),
    ])
    # Attack 0.54s one-shot (1..13): strike lands on frame 5
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"upper_arm.R": {"rot": (-95, 0, 0)}, "forearm.R": {"rot": (-25, 0, 0)},
              "spine": {"rot": (-8, 0, -18)}, "head": {"rot": (0, 0, 12)}}),
        (5,  {"upper_arm.R": {"rot": (85, 0, 10)}, "forearm.R": {"rot": (10, 0, 0)},
              "spine": {"rot": (16, 0, 22)}, "head": {"rot": (0, 0, -10)},
              "upper_arm.L": {"rot": (-25, 0, 0)}}),
        (7,  {"upper_arm.R": {"rot": (55, 0, 6)}, "forearm.R": {"rot": (5, 0, 0)},
              "spine": {"rot": (9, 0, 14)}, "upper_arm.L": {"rot": (-12, 0, 0)}}),
        (13, {}),
    ])
    # Hit 0.33s one-shot (1..9)
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"spine": {"rot": (-20, 0, 0)}, "head": {"rot": (-14, 0, 0)},
              "upper_arm.L": {"rot": (0, 0, 26)}, "upper_arm.R": {"rot": (0, 0, -26)}}),
        (5,  {"spine": {"rot": (-10, 0, 0)}, "head": {"rot": (-6, 0, 0)},
              "upper_arm.L": {"rot": (0, 0, 12)}, "upper_arm.R": {"rot": (0, 0, -12)}}),
        (9,  {}),
    ])

    if extra_boss:
        # Intro 1.04s (1..25)
        actions["Intro"] = fp([
            (1,  {"spine": {"rot": (-14, 0, 0)}, "head": {"rot": (-12, 0, 0)},
                  "upper_arm.L": {"rot": (0, 0, 35)}, "upper_arm.R": {"rot": (0, 0, -35)}}),
            (9,  {"spine": {"rot": (-8, 0, 0)}, "head": {"rot": (-6, 0, 0)},
                  "upper_arm.L": {"rot": (-15, 0, 42)}, "upper_arm.R": {"rot": (-15, 0, -42)}}),
            (17, {"spine": {"rot": (14, 0, 0)}, "head": {"rot": (8, 0, 0)},
                  "upper_arm.L": {"rot": (18, 0, 12)}, "upper_arm.R": {"rot": (18, 0, -12)}}),
            (25, {}),
        ])
        # Windup 0.54s (1..13)
        actions["Windup"] = fp([
            (1,  {}),
            (5,  {"spine": {"rot": (-16, 0, -18)}, "upper_arm.R": {"rot": (-105, 0, 0)},
                  "forearm.R": {"rot": (-20, 0, 0)}, "head": {"rot": (0, 0, 14)}}),
            (9,  {"spine": {"rot": (-18, 0, -20)}, "upper_arm.R": {"rot": (-110, 0, 0)},
                  "forearm.R": {"rot": (-22, 0, 0)}, "head": {"rot": (0, 0, 16)}}),
            (13, {"spine": {"rot": (-16, 0, -18)}, "upper_arm.R": {"rot": (-105, 0, 0)},
                  "forearm.R": {"rot": (-20, 0, 0)}, "head": {"rot": (0, 0, 14)}}),
        ])
        # Charge 0.54s (1..13)
        actions["Charge"] = fp([
            (1,  {}),
            (5,  {"spine": {"rot": (24, 0, 14)}, "upper_arm.R": {"rot": (70, 0, 8)},
                  "thigh.L": {"rot": (26, 0, 0)}, "thigh.R": {"rot": (-22, 0, 0)},
                  "head": {"rot": (6, 0, 0)}}),
            (9,  {"spine": {"rot": (20, 0, 10)}, "upper_arm.R": {"rot": (55, 0, 8)},
                  "thigh.R": {"rot": (26, 0, 0)}, "thigh.L": {"rot": (-22, 0, 0)},
                  "head": {"rot": (6, 0, 0)}}),
            (13, {"spine": {"rot": (22, 0, 12)}, "upper_arm.R": {"rot": (60, 0, 8)},
                  "thigh.L": {"rot": (24, 0, 0)}, "thigh.R": {"rot": (-20, 0, 0)},
                  "head": {"rot": (6, 0, 0)}}),
        ])
        # Summon 0.70s (1..17): raises the flower staff arm (left) and presents the shield arm (right)
        actions["Summon"] = fp([
            (1,  {}),
            (5,  {"upper_arm.L": {"rot": (-16, 0, 10)}, "forearm.L": {"rot": (-4, 0, 0)},
                  "spine": {"rot": (-8, 0, 6)}, "head": {"rot": (-8, 0, 0)},
                  "upper_arm.R": {"rot": (-18, 0, -12)}}),
            (9,  {"upper_arm.L": {"rot": (-24, 0, 12)}, "forearm.L": {"rot": (-6, 0, 0)},
                  "spine": {"rot": (-12, 0, 8)}, "head": {"rot": (-12, 0, 0)},
                  "upper_arm.R": {"rot": (-26, 0, -16)}, "forearm.R": {"rot": (-10, 0, 0)}}),
            (13, {"upper_arm.L": {"rot": (-18, 0, 10)}, "forearm.L": {"rot": (-4, 0, 0)},
                  "spine": {"rot": (-8, 0, 6)}, "head": {"rot": (-8, 0, 0)},
                  "upper_arm.R": {"rot": (-18, 0, -12)}}),
            (17, {}),
        ])
    return actions


def chibi_humanoid_bones(s=1.0):
    """Short-legged, wide-set chibi skeleton/proportion rig (s scales everything)."""
    def v(x, y, z):
        return (x * s, y * s, z * s)
    return [
        ("root", v(0, 0, 0.0), v(0, 0, 0.12), None),
        ("hips", v(0, 0, 0.56), v(0, 0, 0.72), "root"),
        ("spine", v(0, 0, 0.72), v(0, 0, 1.02), "hips"),
        ("head", v(0, 0, 1.03), v(0, 0, 1.51), "spine"),
        ("upper_arm.L", v(0.305, 0, 0.985), v(0.47, 0, 0.805), "spine"),
        ("forearm.L", v(0.47, 0, 0.805), v(0.47, 0, 0.60), "upper_arm.L"),
        ("hand.L", v(0.47, 0, 0.60), v(0.47, 0, 0.48), "forearm.L"),
        ("upper_arm.R", v(-0.305, 0, 0.985), v(-0.47, 0, 0.805), "spine"),
        ("forearm.R", v(-0.47, 0, 0.805), v(-0.47, 0, 0.60), "upper_arm.R"),
        ("hand.R", v(-0.47, 0, 0.60), v(-0.47, 0, 0.48), "forearm.R"),
        ("thigh.L", v(0.175, 0, 0.60), v(0.175, 0, 0.335), "hips"),
        ("shin.L", v(0.175, 0, 0.335), v(0.175, 0, 0.085), "thigh.L"),
        ("thigh.R", v(-0.175, 0, 0.60), v(-0.175, 0, 0.335), "hips"),
        ("shin.R", v(-0.175, 0, 0.335), v(-0.175, 0, 0.085), "thigh.R"),
    ]


def build_humanoid_base_parts(s, name, color_overrides=None, weapon="dagger"):
    """v2 chibi Skeleton / Crypt Skeleton: oversized skull, glowing sockets, stitched teeth,
    tattered purple-and-gold loincloth and a wide notched dagger with brown-and-gold hilt."""
    ov = color_overrides or {}
    eye_mat = ov.get("eye", "eye_orange")
    eye_hot = ov.get("eye_hot", "amber_hot")
    eye_glow = ov.get("eye_glow", "amber_glow")
    bone_mat = ov.get("bone", "bone")
    bone_dark = ov.get("bone_dark", "bone_dark")
    bone_light = ov.get("bone_light", "bone_light")
    blade_mat = ov.get("blade", "steel")
    blade_light = ov.get("blade_light", "steel_light")
    blade_dark = ov.get("blade_dark", "steel_dark")
    gem_mat = ov.get("gem", "gold_light")
    cloth = ov.get("cloth", "cloth_purple")
    cloth_dark = ov.get("cloth_dark", "cloth_purple_dark")
    cloth_light = ov.get("cloth_light", "cloth_purple_light")

    def p3(x, y, z):
        return (x * s, y * s, z * s)

    def sc(vals):
        return tuple(v * s for v in vals)

    def B(n, x, y, z, size, mat, bone, group="Body", **kw):
        return add_box(n, p3(x, y, z), sc(size), mat, bone, group=group, **kw)

    def S(n, x, y, z, radii, mat, bone, group="Body", **kw):
        return add_sphere(n, p3(x, y, z), sc(radii), mat, bone, group=group, **kw)

    def C(n, a, b, r1, r2, mat, bone, group="Body", **kw):
        return add_cyl(n, p3(*a), p3(*b), r1 * s, r2 * s, mat, bone, group=group, **kw)

    def K(n, base, tip, radius, mat, bone, group="Body"):
        return add_cone(n, p3(*base), p3(*tip), radius * s, mat, bone, group=group)

    def Pr(n, pts, thick, mat, bone, y=0.0, group="Body"):
        return add_prism(n, [(x * s, z * s) for x, z in pts], thick * s, mat, bone, group=group, y=y * s)

    def T(n, center, major, minor, mat, bone, axis=(0, 0, 1), **kw):
        return add_torus(n, p3(*center), major * s, minor * s, mat, bone, group="Body", axis=axis, **kw)

    # ---------------- oversized chibi skull ----------------
    S("skull", 0, -0.01, 1.275, (0.305, 0.29, 0.275), bone_mat, "head", segments=24, rings=16)
    S("skull_shade", 0, 0.06, 1.16, (0.255, 0.235, 0.13), bone_dark, "head", segments=16, rings=10)
    # warm ivory paint highlight (upper-left) + wet dot
    S("skull_hl1", -0.115, -0.225, 1.415, (0.105, 0.05, 0.062), bone_light, "head", segments=14, rings=8,
      rot=(0, -18, -14))
    S("skull_hl2", -0.175, -0.215, 1.452, (0.032, 0.022, 0.018), bone_light, "head", segments=10, rings=6)
    # skull crack
    B("crack1", 0.165, -0.205, 1.435, (0.034, 0.025, 0.085), "ink", "head", bevel=0.008, rot=(0, 26, 0))
    B("crack2", 0.195, -0.195, 1.385, (0.028, 0.025, 0.06), "ink", "head", bevel=0.008, rot=(0, -32, 0))
    # dark eye sockets with glowing round pupils
    for side in (-1, 1):
        S("socket", side * 0.118, -0.262, 1.285, (0.098, 0.06, 0.108), "eye_dark", "head", segments=16, rings=10)
        S("eye_glow", side * 0.112, -0.300, 1.280, (0.062, 0.035, 0.066), eye_glow, "head", segments=14, rings=8)
        S("eye_pupil", side * 0.112, -0.312, 1.280, (0.046, 0.032, 0.050), eye_mat, "head", segments=14, rings=8)
        S("eye_hot", side * 0.104, -0.338, 1.284, (0.022, 0.015, 0.024), eye_hot, "head", segments=10, rings=6)
        B("brow", side * 0.12, -0.288, 1.378, (0.165, 0.055, 0.042), bone_dark, "head", bevel=0.016,
          rot=(0, -side * 17, 0))
    # nose cavity (inverted triangle)
    Pr("nose", [(-0.036, 1.205), (0.036, 1.205), (0.0, 1.152)], 0.035, "eye_dark", "head", y=-0.292)
    # upper jaw mass
    B("upper_jaw", 0, -0.10, 1.115, (0.36, 0.27, 0.13), bone_mat, "head", bevel=0.045)
    # mouth cavity + jagged stitched teeth
    B("mouth", 0, -0.238, 1.085, (0.30, 0.08, 0.082), "eye_dark", "head", bevel=0.022)
    for i in range(-3, 4):
        h = 0.072 if abs(i) in (1, 3) else 0.052
        B("tooth", i * 0.0365, -0.276, 1.131 - h * 0.5, (0.032, 0.025, h), "white", "head", bevel=0.007)
    for i, x in enumerate((-0.092, -0.018, 0.056, 0.128)):
        B("stitch", x, -0.298, 1.102, (0.011, 0.022, 0.074), "ink", "head", bevel=0.003)
    # lower jaw + chin
    B("lower_jaw", 0, -0.085, 1.022, (0.30, 0.25, 0.062), bone_dark, "head", bevel=0.028)
    B("chin", 0, -0.185, 1.012, (0.16, 0.07, 0.042), bone_mat, "head", bevel=0.016)
    for side in (-1, 1):
        S("jaw_corner", side * 0.155, -0.10, 1.05, (0.058, 0.072, 0.066), bone_dark, "head", segments=12, rings=8)

    # ---------------- neck + spine ----------------
    C("neck", (0, 0, 0.975), (0, 0, 1.075), 0.058, 0.052, bone_dark, "head", segments=12)
    C("spine_col", (0, 0.015, 0.70), (0, 0.015, 1.02), 0.052, 0.052, bone_dark, "spine", segments=10)
    for z in (0.76, 0.83, 0.90, 0.97):
        S("vertebra", 0, 0.065, z, (0.06, 0.05, 0.045), bone_dark, "spine", segments=10, rings=6)

    # ---------------- compact ribcage ----------------
    B("chest_cavity", 0, 0.015, 0.93, (0.40, 0.17, 0.25), "eye_dark", "spine", bevel=0.06)
    for i, (z, w) in enumerate(((0.855, 0.50), (0.925, 0.56), (0.995, 0.50))):
        B("rib", 0, -0.045, z, (w, 0.16, 0.064), bone_mat, "spine", bevel=0.032)
        for side in (-1, 1):
            S("rib_end", side * w * 0.5, -0.03, z, (0.048, 0.062, 0.046), bone_dark, "spine",
              segments=12, rings=6)
        B("rib_hl", -0.08, -0.128, z + 0.012, (0.16, 0.02, 0.018), bone_light, "spine", bevel=0.007)
    B("sternum", 0, -0.105, 0.93, (0.072, 0.06, 0.24), bone_mat, "spine", bevel=0.022)
    B("sternum_hl", 0, -0.14, 0.93, (0.03, 0.02, 0.19), bone_light, "spine", bevel=0.008)
    # collar bones
    for side in (-1, 1):
        C("clavicle", (side * 0.03, -0.075, 1.012), (side * 0.265, -0.035, 1.0), 0.036, 0.042, bone_mat, "spine",
          segments=10)
        S("clavicle_end", side * 0.27, -0.03, 1.0, (0.052, 0.052, 0.05), bone_dark, "spine", segments=12, rings=8)

    # ---------------- pelvis + tattered purple/gold loincloth ----------------
    B("pelvis", 0, 0, 0.66, (0.36, 0.24, 0.15), bone_dark, "hips", bevel=0.05)
    B("pelvis_hl", 0, -0.115, 0.672, (0.18, 0.03, 0.045), bone_mat, "hips", bevel=0.014)
    # flared ragged skirt
    C("skirt", (0, 0, 0.70), (0, 0, 0.56), 0.248, 0.292, cloth, "hips", segments=14)
    C("skirt_shade", (0, 0.03, 0.60), (0, 0.03, 0.56), 0.275, 0.292, cloth_dark, "hips", segments=14)
    # folded purple sash + gold trim + gold gem buckle
    C("sash", (0, 0, 0.688), (0, 0, 0.766), 0.258, 0.252, cloth_dark, "hips", segments=16)
    T("sash_gold_top", (0, 0, 0.765), 0.255, 0.027, "gold", "hips", major_seg=20, minor_seg=8)
    T("sash_gold_low", (0, 0, 0.69), 0.26, 0.022, "gold_dark", "hips", major_seg=20, minor_seg=8)
    B("buckle", 0, -0.262, 0.728, (0.105, 0.05, 0.095), "gold", "hips", bevel=0.022)
    B("buckle_in", 0, -0.29, 0.728, (0.052, 0.022, 0.048), gem_mat, "hips", bevel=0.01)
    for side in (-1, 1):
        S("sash_stud", side * 0.175, -0.19, 0.762, (0.032, 0.032, 0.032), "gold", "hips", segments=10, rings=6)
        S("sash_stud2", side * 0.215, -0.115, 0.728, (0.024, 0.024, 0.024), "gold_light", "hips",
          segments=10, rings=6)
    # gold-bordered tattered front loincloth panel
    Pr("cloth_gold", [(-0.15, 0.612), (0.15, 0.612), (0.0, 0.425)], 0.055, "gold", "hips", y=-0.238)
    Pr("cloth_front", [(-0.118, 0.62), (0.118, 0.62), (0.0, 0.462)], 0.07, cloth, "hips", y=-0.258)
    Pr("cloth_front_hl", [(-0.06, 0.612), (0.0, 0.612), (-0.02, 0.50)], 0.074, cloth_light, "hips", y=-0.259)
    # back panel + hanging ragged points around the hem
    Pr("cloth_back", [(-0.13, 0.61), (0.13, 0.61), (0.04, 0.45), (-0.03, 0.47), (-0.08, 0.43)], 0.06,
       cloth_dark, "hips", y=0.245)
    for side in (-1, 1):
        K("rag_side", (side * 0.215, -0.165, 0.60), (side * 0.265, -0.20, 0.445), 0.078, cloth_dark, "hips")
        K("rag_side2", (side * 0.27, 0.06, 0.60), (side * 0.31, 0.07, 0.47), 0.07, cloth, "hips")
        K("rag_back", (side * 0.16, 0.205, 0.60), (side * 0.19, 0.23, 0.47), 0.07, cloth, "hips")
    # hip bones visible above sash
    for side in (-1, 1):
        S("hip_knob", side * 0.20, 0, 0.70, (0.072, 0.08, 0.062), bone_dark, "hips", segments=12, rings=8)

    # ---------------- chunky arms ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        S("shoulder_" + suf, side * 0.305, 0, 0.985, (0.088, 0.085, 0.088), bone_dark, "upper_arm." + suf,
          segments=14, rings=8)
        C("upper_arm_" + suf, (side * 0.305, 0, 0.985), (side * 0.465, 0, 0.815), 0.058, 0.05, bone_mat,
          "upper_arm." + suf, segments=12)
        B("upper_arm_hl_" + suf, side * 0.385, -0.048, 0.895, (0.03, 0.025, 0.13), bone_light,
          "upper_arm." + suf, bevel=0.01, rot=(0, side * -38, 0))
        S("elbow_" + suf, side * 0.47, 0, 0.805, (0.07, 0.068, 0.07), bone_dark, "forearm." + suf,
          segments=14, rings=8)
        C("forearm_" + suf, (side * 0.47, 0, 0.80), (side * 0.47, 0, 0.62), 0.052, 0.044, bone_mat,
          "forearm." + suf, segments=12)
        S("wrist_" + suf, side * 0.47, 0, 0.595, (0.06, 0.058, 0.036), bone_dark, "hand." + suf,
          segments=12, rings=6)
        # big rounded mitten hand with knuckle highlight + thumb
        S("hand_" + suf, side * 0.47, -0.015, 0.528, (0.09, 0.084, 0.094), bone_mat, "hand." + suf,
          segments=16, rings=10)
        S("knuckle_" + suf, side * 0.47, -0.078, 0.56, (0.048, 0.03, 0.032), bone_light, "hand." + suf,
          segments=12, rings=6)
        S("thumb_" + suf, side * 0.408, -0.065, 0.552, (0.034, 0.04, 0.046), bone_mat, "hand." + suf,
          segments=12, rings=6)

    # ---------------- short wide-set legs ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        S("hip_joint_" + suf, side * 0.175, 0, 0.60, (0.088, 0.085, 0.072), bone_dark, "thigh." + suf,
          segments=12, rings=8)
        C("thigh_" + suf, (side * 0.175, 0, 0.60), (side * 0.175, 0, 0.36), 0.08, 0.068, bone_mat,
          "thigh." + suf, segments=12)
        B("thigh_hl_" + suf, side * 0.175 - 0.022, -0.068, 0.47, (0.026, 0.022, 0.14), bone_light,
          "thigh." + suf, bevel=0.009)
        S("knee_" + suf, side * 0.175, -0.01, 0.335, (0.086, 0.084, 0.084), bone_dark, "shin." + suf,
          segments=14, rings=8)
        S("kneecap_" + suf, side * 0.175, -0.075, 0.345, (0.05, 0.032, 0.05), bone_mat, "shin." + suf,
          segments=12, rings=6)
        C("shin_" + suf, (side * 0.175, 0, 0.335), (side * 0.175, 0, 0.115), 0.07, 0.058, bone_mat,
          "shin." + suf, segments=12)
        S("ankle_" + suf, side * 0.175, 0, 0.105, (0.064, 0.066, 0.05), bone_dark, "shin." + suf,
          segments=12, rings=6)
        S("foot_" + suf, side * 0.18, -0.075, 0.085, (0.132, 0.20, 0.075), bone_mat, "shin." + suf,
          segments=16, rings=10)
        S("toe_hl_" + suf, side * 0.18, -0.205, 0.095, (0.072, 0.06, 0.045), bone_light, "shin." + suf,
          segments=12, rings=6)
        S("foot_shade_" + suf, side * 0.18, 0.06, 0.07, (0.11, 0.075, 0.05), bone_dark, "shin." + suf,
          segments=12, rings=6)

    # ---------------- wide notched dagger with brown-and-gold hilt (right hand) ----------------
    hx, hy = -0.47, -0.078
    C("grip", (hx, hy, 0.425), (hx, hy, 0.64), 0.04, 0.038, "wood", "hand.R", group="Weapon", segments=10)
    for z in (0.475, 0.525, 0.575):
        T("grip_wrap", (hx, hy, z), 0.041, 0.012, "wood_dark", "hand.R", axis=(0, 0, 1), major_seg=12, minor_seg=6)
    S("pommel", hx, hy, 0.418, (0.062, 0.058, 0.06), "gold", "hand.R", group="Weapon", segments=14, rings=8)
    S("pommel_in", hx, hy - 0.045, 0.418, (0.03, 0.025, 0.03), "gold_light", "hand.R", group="Weapon",
      segments=10, rings=6)
    B("guard", hx, hy, 0.646, (0.28, 0.08, 0.062), "gold", "hand.R", group="Weapon", bevel=0.022)
    for side in (-1, 1):
        S("guard_cap", hx + side * 0.138, hy, 0.648, (0.036, 0.044, 0.036), "gold_light", "hand.R",
          group="Weapon", segments=12, rings=6)
    B("guard_gem", hx, hy - 0.045, 0.646, (0.06, 0.022, 0.04), gem_mat, "hand.R", group="Weapon", bevel=0.012)
    # broad blade silhouette with a notch cut out of the right edge
    blade = [(hx - 0.10, 0.678), (hx + 0.10, 0.678), (hx + 0.118, 0.78), (hx + 0.112, 0.95),
             (hx + 0.058, 1.005), (hx + 0.118, 1.058), (hx + 0.10, 1.155), (hx, 1.282),
             (hx - 0.10, 1.155), (hx - 0.118, 1.058), (hx - 0.112, 0.80)]
    Pr("blade", blade, 0.052, blade_mat, "hand.R", y=hy, group="Weapon")
    # bright cutting edge on the left, darker fuller down the centre
    Pr("blade_edge", [(hx - 0.10, 0.688), (hx - 0.074, 0.688), (hx - 0.086, 1.04), (hx - 0.092, 1.14),
                      (hx - 0.10, 1.155), (hx - 0.118, 1.058), (hx - 0.112, 0.80)], 0.058, blade_light,
       "hand.R", y=hy, group="Weapon")
    Pr("blade_tip_hl", [(hx - 0.012, 1.20), (hx + 0.008, 1.19), (hx, 1.272)], 0.058, blade_light, "hand.R",
       y=hy, group="Weapon")
    B("fuller", hx, hy - 0.032, 0.94, (0.034, 0.018, 0.42), blade_dark, "hand.R", group="Weapon", bevel=0.006)
    B("blade_collar", hx, hy, 0.684, (0.215, 0.062, 0.028), "gold_dark", "hand.R", group="Weapon", bevel=0.01)


def build_skeleton():
    build_humanoid_base_parts(1.0, "Skeleton")
    return {
        "height": 1.55, "rig": "SkeletonRig",
        "mesh_names": {"Body": "Skeleton_Body", "Weapon": "Skeleton_Weapon"},
        "bones": chibi_humanoid_bones(1.0),
        "actions": humanoid_actions,
        "outline": 0.024,
        "zoom": 1.24,
    }


def build_crypt_skeleton():
    build_humanoid_base_parts(1.0, "CryptSkeleton", color_overrides={
        "eye": "cyan", "eye_hot": "cyan_light", "eye_glow": "cyan", "bone": "crypt_bone",
        "bone_dark": "crypt_bone_dark", "bone_light": "crypt_bone_light",
        "blade": "steel_dark", "blade_light": "steel", "blade_dark": "steel_deep",
        "gem": "cyan", "cloth": "cloth_purple", "cloth_dark": "purple_deep", "cloth_light": "purple_light",
    })
    return {
        "height": 1.55, "rig": "CryptSkeletonRig",
        "mesh_names": {"Body": "CryptSkeleton_Body", "Weapon": "CryptSkeleton_Weapon"},
        "bones": chibi_humanoid_bones(1.0),
        "actions": humanoid_actions,
        "outline": 0.024,
        "zoom": 1.24,
    }


def build_rust_knight():
    """v2 chibi brute: barrel chest, short thick legs, big ivory/brown curved horns,
    glowing orange round eyes in a dark visor, rust patches, purple tunic + cape, gold buckle,
    long-shafted halberd in the LEFT hand."""
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.15), None),
        ("hips", (0, 0, 0.64), (0, 0, 0.80), "root"),
        ("spine", (0, 0, 0.80), (0, 0, 1.28), "hips"),
        ("head", (0, 0, 1.32), (0, 0, 1.86), "spine"),
        ("upper_arm.L", (0.55, 0, 1.22), (0.60, 0, 0.94), "spine"),
        ("forearm.L", (0.60, 0, 0.94), (0.60, 0, 0.68), "upper_arm.L"),
        ("hand.L", (0.60, 0, 0.68), (0.60, 0, 0.54), "forearm.L"),
        ("upper_arm.R", (-0.55, 0, 1.22), (-0.60, 0, 0.94), "spine"),
        ("forearm.R", (-0.60, 0, 0.94), (-0.60, 0, 0.68), "upper_arm.R"),
        ("hand.R", (-0.60, 0, 0.68), (-0.60, 0, 0.54), "forearm.R"),
        ("thigh.L", (0.25, 0, 0.62), (0.25, 0, 0.36), "hips"),
        ("shin.L", (0.25, 0, 0.36), (0.25, 0, 0.09), "thigh.L"),
        ("thigh.R", (-0.25, 0, 0.62), (-0.25, 0, 0.36), "hips"),
        ("shin.R", (-0.25, 0, 0.36), (-0.25, 0, 0.09), "thigh.R"),
    ]

    # ---------------- cape (behind, purple with ragged hem) ----------------
    cape_pts = [(-0.42, 1.30), (0.42, 1.30), (0.47, 0.78), (0.40, 0.44), (0.30, 0.52), (0.19, 0.37),
                (0.07, 0.50), (-0.05, 0.36), (-0.17, 0.48), (-0.28, 0.37), (-0.39, 0.50), (-0.47, 0.74)]
    add_prism("cape", cape_pts, 0.075, "cloth_purple_dark", "spine", y=0.33)
    add_prism("cape_in", [(-0.34, 1.24), (0.34, 1.24), (0.36, 0.66), (0.16, 0.52), (0.0, 0.44),
                          (-0.16, 0.52), (-0.36, 0.66)], 0.055, "cloth_purple", "spine", y=0.30)
    add_prism("cape_fold", [(-0.05, 1.22), (0.06, 1.22), (0.09, 0.58), (0.0, 0.48), (-0.07, 0.60)],
              0.045, "cloth_purple_light", "spine", y=0.272)

    # ---------------- short thick legs ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("thigh_" + suf, (side * 0.25, 0, 0.66), (side * 0.25, 0, 0.38), 0.195, 0.17, "steel_dark",
                "thigh." + suf, segments=14)
        add_sphere("knee_" + suf, (side * 0.25, -0.06, 0.38), (0.175, 0.175, 0.155), "steel", "shin." + suf,
                   segments=16, rings=10)
        add_sphere("knee_rivet_" + suf, (side * 0.25, -0.215, 0.38), (0.052, 0.032, 0.052), "gold_dark",
                   "shin." + suf, segments=12, rings=6)
        add_cyl("shin_" + suf, (side * 0.25, 0, 0.38), (side * 0.25, 0, 0.16), 0.165, 0.178, "steel_dark",
                "shin." + suf, segments=14)
        add_box("greave_" + suf, (side * 0.25, -0.135, 0.285), (0.25, 0.11, 0.27), "steel", "shin." + suf,
                bevel=0.05)
        add_box("greave_hl_" + suf, (side * 0.25 - 0.055, -0.195, 0.31), (0.055, 0.022, 0.17), "steel_light",
                "shin." + suf, bevel=0.012)
        add_box("greave_trim_" + suf, (side * 0.25, -0.19, 0.405), (0.20, 0.03, 0.035), "gold_dark", "shin." + suf,
                bevel=0.012)
        add_box("boot_" + suf, (side * 0.25, -0.07, 0.125), (0.32, 0.45, 0.23), "steel_deep", "shin." + suf,
                bevel=0.07)
        add_box("toe_" + suf, (side * 0.25, -0.24, 0.115), (0.29, 0.17, 0.185), "steel", "shin." + suf,
                bevel=0.055)
        add_sphere("toe_hl_" + suf, (side * 0.25 - 0.05, -0.30, 0.145), (0.055, 0.03, 0.035), "steel_light",
                   "shin." + suf, segments=12, rings=6)
    # rust patches on boots/greaves
    add_sphere("rust_boot_L", (0.29, -0.315, 0.115), (0.095, 0.04, 0.055), "rust", "shin.L", segments=12, rings=6)
    add_sphere("rust_boot_R", (-0.21, -0.325, 0.10), (0.075, 0.035, 0.05), "rust", "shin.R", segments=12, rings=6)
    add_sphere("rust_greave_R", (-0.25, -0.20, 0.27), (0.07, 0.03, 0.06), "rust", "shin.R", segments=12, rings=6)

    # ---------------- pelvis, purple tunic, heavy belt with gold buckle ----------------
    add_box("pelvis", (0, 0, 0.68), (0.72, 0.48, 0.26), "steel_deep", "hips", bevel=0.09)
    add_cyl("tunic", (0, 0, 0.475), (0, 0, 0.75), 0.455, 0.415, "cloth_purple", "hips", segments=18)
    add_cyl("tunic_shade", (0, 0.03, 0.475), (0, 0.03, 0.56), 0.452, 0.445, "cloth_purple_dark", "hips",
            segments=18)
    for x, y, tx, tz in ((-0.30, -0.30, -0.08, 0.38), (0.0, -0.42, 0.0, 0.375), (0.30, -0.30, 0.08, 0.38),
                         (-0.40, -0.12, -0.04, 0.38), (0.40, -0.12, 0.04, 0.38)):
        add_cone("tunic_rag", (x, y, 0.50), (x + tx, y, tz), 0.10, "cloth_purple_dark", "hips", segments=8)
    # front tabard panel
    add_prism("tabard", [(-0.15, 0.74), (0.15, 0.74), (0.13, 0.50), (0.0, 0.42), (-0.13, 0.50)], 0.055,
              "cloth_purple", "hips", y=-0.415)
    add_prism("tabard_trim", [(-0.16, 0.50), (0.16, 0.50), (0.13, 0.46), (0.0, 0.40), (-0.13, 0.46)], 0.03,
              "gold", "hips", y=-0.45)
    add_box("belt", (0, 0, 0.775), (0.90, 0.57, 0.135), "leather", "hips", bevel=0.045)
    add_box("belt_trim_t", (0, -0.292, 0.825), (0.86, 0.03, 0.028), "gold_dark", "hips", bevel=0.01)
    add_box("belt_trim_b", (0, -0.292, 0.725), (0.86, 0.03, 0.028), "gold_dark", "hips", bevel=0.01)
    for side in (-1, 1):
        add_sphere("belt_stud", (side * 0.33, -0.292, 0.775), (0.036, 0.03, 0.036), "gold", "hips",
                   segments=12, rings=6)
    add_box("buckle", (0, -0.305, 0.775), (0.225, 0.075, 0.205), "gold", "hips", bevel=0.035)
    add_box("buckle_in", (0, -0.348, 0.775), (0.115, 0.032, 0.105), "gold_light", "hips", bevel=0.02)
    add_sphere("buckle_gem", (0, -0.37, 0.775), (0.038, 0.025, 0.038), "gold_bright", "hips", segments=12, rings=6)

    # ---------------- barrel chest + chest plate + rust patches ----------------
    add_box("torso", (0, 0, 1.04), (0.86, 0.57, 0.52), "steel_dark", "spine", bevel=0.20)
    add_sphere("torso_top", (0, 0, 1.235), (0.43, 0.29, 0.185), "steel_dark", "spine", segments=20, rings=12)
    add_box("chest_plate", (0, -0.278, 1.075), (0.60, 0.105, 0.39), "steel", "spine", bevel=0.085)
    add_box("chest_hl", (0.145, -0.337, 1.17), (0.22, 0.022, 0.085), "steel_light", "spine", bevel=0.028,
            rot=(0, -12, 0))
    add_box("chest_ridge", (0, -0.337, 1.06), (0.028, 0.022, 0.30), "steel_dark", "spine", bevel=0.008)
    add_sphere("chest_rivet", (0, -0.345, 1.235), (0.045, 0.032, 0.045), "gold", "spine", segments=12, rings=6)
    for name, x, y, z, rx, ry, rz, mat in (
            ("rust_chest1", -0.17, -0.332, 1.16, 0.135, 0.036, 0.10, "rust"),
            ("rust_chest1_hl", -0.19, -0.358, 1.18, 0.06, 0.022, 0.04, "rust_light"),
            ("rust_chest2", 0.155, -0.332, 0.965, 0.155, 0.036, 0.095, "rust"),
            ("rust_chest2_hl", 0.18, -0.358, 0.99, 0.06, 0.022, 0.04, "rust_light"),
            ("rust_chest3", 0.215, -0.334, 1.21, 0.065, 0.028, 0.055, "rust"),
            ("rust_chest4", -0.05, -0.33, 0.93, 0.05, 0.026, 0.035, "rust_dark"),
            ("rust_side", 0.425, -0.12, 0.94, 0.055, 0.15, 0.085, "rust")):
        add_sphere(name, (x, y, z), (rx, ry, rz), mat, "spine", segments=14, rings=8)

    # ---------------- big pauldrons ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("pauldron_" + suf, (side * 0.56, 0, 1.255), (0.275, 0.275, 0.225), "steel", "upper_arm." + suf,
                   segments=20, rings=12)
        add_torus("pauldron_rim_" + suf, (side * 0.56, 0, 1.175), 0.235, 0.052, "steel_dark", "upper_arm." + suf,
                  axis=(0, 0, 1), major_seg=20, minor_seg=8)
        add_sphere("pauldron_hl_" + suf, (side * 0.52, -0.145, 1.385), (0.12, 0.085, 0.06), "steel_light",
                   "upper_arm." + suf, segments=14, rings=8)
        add_sphere("pauldron_rivet_" + suf, (side * 0.56, -0.26, 1.22), (0.036, 0.03, 0.036), "gold",
                   "upper_arm." + suf, segments=12, rings=6)
        add_cone("pauldron_spike_" + suf, (side * 0.70, 0.02, 1.41), (side * 0.80, 0.02, 1.645), 0.075,
                 "steel_light", "upper_arm." + suf, segments=10)
        add_sphere("pauldron_spike_base_" + suf, (side * 0.70, 0.02, 1.41), (0.085, 0.085, 0.045), "steel_dark",
                   "upper_arm." + suf, segments=12, rings=6)
    # big rust patches on the LEFT pauldron + a small one on the right
    add_sphere("rust_pauldron_L", (0.615, -0.215, 1.31), (0.16, 0.055, 0.105), "rust", "upper_arm.L",
               segments=16, rings=8, rot=(0, 0, -18))
    add_sphere("rust_pauldron_L_hl", (0.635, -0.252, 1.335), (0.07, 0.025, 0.045), "rust_light", "upper_arm.L",
               segments=12, rings=6, rot=(0, 0, -18))
    add_sphere("rust_pauldron_L2", (0.745, -0.105, 1.17), (0.07, 0.06, 0.05), "rust", "upper_arm.L",
               segments=12, rings=6)
    add_sphere("rust_pauldron_R", (-0.62, -0.21, 1.33), (0.085, 0.045, 0.06), "rust", "upper_arm.R",
               segments=12, rings=6)

    # ---------------- chunky arms + gauntlets ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("upper_arm_" + suf, (side * 0.55, 0, 1.19), (side * 0.60, 0, 0.95), 0.14, 0.125, "steel_dark",
                "upper_arm." + suf, segments=14)
        add_sphere("elbow_" + suf, (side * 0.60, 0, 0.94), (0.135, 0.135, 0.13), "steel", "forearm." + suf,
                   segments=16, rings=10)
        add_cyl("forearm_" + suf, (side * 0.60, 0, 0.94), (side * 0.60, 0, 0.73), 0.125, 0.115, "steel_dark",
                "forearm." + suf, segments=14)
        add_torus("cuff_" + suf, (side * 0.60, 0, 0.735), 0.122, 0.036, "gold_dark", "forearm." + suf,
                  axis=(0, 0, 1), major_seg=16, minor_seg=6)
        add_sphere("gauntlet_" + suf, (side * 0.60, -0.02, 0.635), (0.155, 0.145, 0.145), "steel", "hand." + suf,
                   segments=16, rings=10)
        add_sphere("gauntlet_hl_" + suf, (side * 0.60 - 0.045, -0.145, 0.66), (0.055, 0.035, 0.04), "steel_light",
                   "hand." + suf, segments=12, rings=6)
    add_sphere("rust_gauntlet_L", (0.645, -0.135, 0.665), (0.07, 0.032, 0.055), "rust", "hand.L",
               segments=12, rings=6)
    add_sphere("rust_gauntlet_R", (-0.66, -0.09, 0.565), (0.055, 0.05, 0.05), "rust", "hand.R",
               segments=12, rings=6)

    # ---------------- helmet: big rounded steel bucket, dark visor, orange eyes, curved horns ----------------
    add_cyl("helm_bucket", (0, -0.01, 1.39), (0, -0.01, 1.62), 0.295, 0.305, "steel", "head", segments=24)
    add_sphere("helm_dome", (0, -0.01, 1.62), (0.305, 0.29, 0.255), "steel", "head", segments=24, rings=14)
    add_torus("helm_rim", (0, -0.01, 1.395), 0.295, 0.042, "steel_dark", "head", axis=(0, 0, 1),
              major_seg=24, minor_seg=8)
    add_sphere("helm_hl", (-0.16, -0.16, 1.79), (0.10, 0.06, 0.055), "steel_light", "head", segments=14, rings=8,
               rot=(0, -28, 0))
    # wide dark visor band
    add_box("visor", (0, -0.275, 1.56), (0.47, 0.105, 0.175), "eye_dark", "head", bevel=0.055)
    for side in (-1, 1):
        add_box("visor_wing", (side * 0.285, -0.19, 1.56), (0.10, 0.10, 0.12), "eye_dark", "head", bevel=0.04)
        # bright glowing orange round eyes
        add_sphere("eye_glow", (side * 0.118, -0.318, 1.565), (0.086, 0.038, 0.086), "amber_glow", "head",
                   segments=16, rings=10)
        add_sphere("eye", (side * 0.118, -0.335, 1.565), (0.066, 0.04, 0.066), "eye_orange", "head",
                   segments=16, rings=10)
        add_sphere("eye_hot", (side * 0.118, -0.36, 1.565), (0.03, 0.022, 0.03), "amber_hot", "head",
                   segments=12, rings=6)
    # brow plate + jaw guard + cheek plates
    add_box("brow_plate", (0, -0.292, 1.668), (0.43, 0.075, 0.078), "steel_light", "head", bevel=0.032)
    add_sphere("brow_rivet", (0, -0.335, 1.668), (0.034, 0.028, 0.034), "gold", "head", segments=12, rings=6)
    add_box("jaw_guard", (0, -0.24, 1.43), (0.40, 0.17, 0.135), "steel_dark", "head", bevel=0.055)
    for side in (-1, 1):
        add_box("cheek_" + ("L" if side > 0 else "R"), (side * 0.205, -0.245, 1.50), (0.125, 0.11, 0.15),
                "steel", "head", bevel=0.042)
        add_sphere("helm_rivet", (side * 0.292, -0.10, 1.585), (0.036, 0.036, 0.036), "gold", "head",
                   segments=12, rings=6)
        for i in range(3):
            add_box("vent", ( -0.07 + i * 0.07, -0.332, 1.43), (0.028, 0.022, 0.085), "eye_dark", "head",
                    bevel=0.008)
    # rust on the helm
    add_sphere("rust_helm1", (0.175, -0.205, 1.795), (0.105, 0.05, 0.06), "rust", "head", segments=14, rings=8)
    add_sphere("rust_helm1_hl", (0.195, -0.238, 1.805), (0.045, 0.022, 0.03), "rust_light", "head",
               segments=10, rings=6)
    add_sphere("rust_helm2", (-0.21, -0.16, 1.725), (0.07, 0.045, 0.05), "rust", "head", segments=12, rings=6)
    # big ivory-and-brown curved horns
    for side, suf in ((1, "L"), (-1, "R")):
        pts = [(side * 0.262, -0.01, 1.665), (side * 0.345, -0.01, 1.69), (side * 0.435, -0.005, 1.735),
               (side * 0.507, 0.0, 1.795), (side * 0.553, 0.0, 1.865), (side * 0.568, 0.0, 1.945)]
        radii = [0.102, 0.098, 0.086, 0.068, 0.046, 0.012]
        add_curve_horn("horn_" + suf, pts, radii, ["horn_brown", "horn_brown", "ivory", "ivory", "ivory"], "head",
                       segments=12)
        # brown base collar + ivory paint highlight
        add_torus("horn_collar_" + suf, (side * 0.268, -0.01, 1.668), 0.10, 0.03, "horn_brown_dark", "head",
                  axis=(side * 0.75, 0, 0.66), major_seg=14, minor_seg=6)
        add_sphere("horn_hl_" + suf, (side * 0.425, -0.068, 1.735), (0.062, 0.03, 0.028), "ivory_dark", "head",
                   segments=12, rings=6, rot=(0, side * 40, 0))

    # ---------------- tall long-shafted halberd in the LEFT hand (+X) ----------------
    # held forward of the pauldron so the broad axe head stays visible in every turnaround view
    hx, hy = 0.60, -0.285
    add_sphere("grip_fingers_L", (hx, -0.215, 0.635), (0.115, 0.10, 0.082), "steel", "hand.L",
               segments=14, rings=8)
    add_sphere("grip_knuckle_L", (hx, -0.30, 0.665), (0.075, 0.045, 0.04), "steel_light", "hand.L",
               segments=12, rings=6)
    add_cyl("halberd_shaft", (hx, hy, 0.03), (hx, hy, 1.74), 0.04, 0.037, "wood", "hand.L", group="Weapon",
            segments=10)
    add_sphere("halberd_foot", (hx, hy, 0.075), (0.055, 0.055, 0.05), "gold_dark", "hand.L", group="Weapon",
               segments=12, rings=6)
    for z in (0.52, 0.58, 0.64, 0.70):
        add_torus("halberd_wrap", (hx, hy, z), 0.041, 0.013, "gold_dark", "hand.L", group="Weapon",
                  axis=(0, 0, 1), major_seg=12, minor_seg=6)
    add_box("halberd_collar", (hx, hy, 1.705), (0.115, 0.11, 0.085), "gold", "hand.L", group="Weapon", bevel=0.025)
    add_torus("halberd_ring", (hx, hy, 1.675), 0.065, 0.024, "gold_light", "hand.L", group="Weapon",
              axis=(0, 0, 1), major_seg=14, minor_seg=6)
    # broad axe blade sweeping outward (+X)
    axe = [(hx - 0.02, 1.70), (hx + 0.09, 1.735), (hx + 0.21, 1.72), (hx + 0.335, 1.64),
           (hx + 0.425, 1.50), (hx + 0.405, 1.405), (hx + 0.315, 1.345), (hx + 0.17, 1.385),
           (hx + 0.05, 1.425), (hx - 0.02, 1.445)]
    add_prism("halberd_blade", axe, 0.06, "steel", "hand.L", group="Weapon", y=hy)
    edge = [(hx + 0.30, 1.69), (hx + 0.40, 1.63), (hx + 0.468, 1.50), (hx + 0.447, 1.40),
            (hx + 0.36, 1.37), (hx + 0.39, 1.405), (hx + 0.41, 1.49), (hx + 0.345, 1.60),
            (hx + 0.24, 1.68)]
    add_prism("halberd_edge", edge, 0.068, "steel_light", "hand.L", group="Weapon", y=hy)
    add_box("halberd_blade_hl", (hx + 0.11, hy - 0.036, 1.60), (0.16, 0.02, 0.035), "steel_shadow", "hand.L",
            group="Weapon", bevel=0.008, rot=(0, 20, 0))
    # rear hook on the back side (-X) + top spike
    hook = [(hx - 0.02, 1.665), (hx - 0.15, 1.69), (hx - 0.235, 1.61), (hx - 0.165, 1.56), (hx - 0.04, 1.60)]
    add_prism("halberd_hook", hook, 0.052, "steel", "hand.L", group="Weapon", y=hy)
    spike = [(hx - 0.05, 1.70), (hx + 0.05, 1.70), (hx + 0.028, 1.79), (hx + 0.004, 1.952), (hx - 0.022, 1.80)]
    add_prism("halberd_spike", spike, 0.056, "steel", "hand.L", group="Weapon", y=hy)
    add_prism("halberd_spike_hl", [(hx - 0.014, 1.74), (hx + 0.012, 1.74), (hx + 0.004, 1.93)], 0.062,
              "steel_light", "hand.L", group="Weapon", y=hy)
    add_sphere("rust_halberd", (hx + 0.105, hy - 0.045, 1.60), (0.05, 0.024, 0.04), "rust", "hand.L",
               group="Weapon", segments=12, rings=6)

    return {
        "height": 1.95, "rig": "RustKnightRig",
        "mesh_names": {"Body": "RustKnight_Body", "Weapon": "RustKnight_Weapon"},
        "bones": bones,
        "actions": lambda rig: humanoid_actions(rig, weapon_side="L"),
        "outline": 0.03,
        "zoom": 1.30,
    }


def build_mudling():
    """v3 mudling: iter-02 silhouette, proportions, moss placement and fangs preserved; wet-mud
    rim highlights shifted to purple (#8B5CF6) bounce on the shadow side and warm gold (#F59E0B)
    specular edges on the lit side, gold/purple puddle reflections, deeper ink outline around the
    tendrils + dirt specks (Detail mesh) and a lightweight clean-topology body that stays inside
    the 6-8k tri horde budget including the outline shells."""
    global DETAIL
    DETAIL = 1.0
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.12), None),
        ("body", (0, 0, 0.16), (0, 0, 0.88), "root"),
        ("arm.L", (0.36, 0, 0.62), (0.56, 0, 0.46), "body"),
        ("arm.R", (-0.36, 0, 0.62), (-0.56, 0, 0.46), "body"),
        ("top", (0, 0.02, 0.88), (0, 0.02, 1.26), "body"),
    ]
    YS = 0.86
    # main low wide mud blob as smooth lathes (lower dome -> body, upper cap -> top bone)
    lower_dome = [(0.0, 0.10), (0.42, 0.14), (0.575, 0.26), (0.60, 0.40), (0.572, 0.56), (0.525, 0.70),
                  (0.46, 0.82), (0.405, 0.92)]
    upper_dome = [(0.405, 0.92), (0.335, 1.02), (0.25, 1.11), (0.145, 1.185), (0.0, 1.215)]
    add_lathe("blob_lower", lower_dome, "mud", "body", segments=16, scale=(1.0, YS), smooth=True)
    add_lathe("blob_upper", upper_dome, "mud", "top", segments=16, scale=(1.0, YS), smooth=True)
    # cel-shadow lower band + deep underside (slightly proud of the dome)
    low_band = [(0.0, 0.095), (0.432, 0.134), (0.586, 0.256), (0.611, 0.40), (0.583, 0.532),
                (0.566, 0.572)]
    add_lathe("blob_band", low_band, "mud_dark", "body", segments=16, scale=(1.0, YS), smooth=True)
    base_deep = [(0.0, 0.094), (0.36, 0.10), (0.52, 0.17), (0.598, 0.28), (0.610, 0.335)]
    add_lathe("blob_base", base_deep, "mud_deep", "body", segments=16, scale=(1.0, YS), smooth=True)

    # v3 palette tie-in: warm gold (#F59E0B) specular edges on the lit side (-X), subtle purple
    # (#8B5CF6) ambient bounce on the shadow side (+X)
    rim = [("rim1", (-0.27, -0.30, 1.00), (0.185, 0.10, 0.082), "mud_gold_edge", "top", (0, 0, -22)),
           ("rim2", (-0.43, -0.14, 0.90), (0.12, 0.085, 0.07), "mud_gold_edge", "body", (0, 0, -30)),
           ("rim3", (-0.49, -0.04, 0.78), (0.085, 0.075, 0.10), "gold", "body", (0, 0, -10))]
    for n, loc, rad, mat, bone, rot in rim:
        add_sphere(n, loc, rad, mat, bone, segments=8, rings=5, rot=rot)
    add_sphere("shine1", (-0.29, -0.385, 1.04), (0.07, 0.035, 0.03), "gold_light", "top", segments=8, rings=5)
    add_sphere("cel_brow_shadow", (0, -0.44, 0.68), (0.30, 0.16, 0.16), "mud_dark", "body", segments=8, rings=5)

    # 4 larger bold smooth mud drips merged along the sides (clean outer silhouette)
    for i, (ang, endz) in enumerate(((-140, 0.15), (-40, 0.13), (50, 0.14), (140, 0.12))):
        a = math.radians(ang)
        x, y = math.cos(a) * 0.49, math.sin(a) * 0.42
        ex, ey = x * 1.03, y * 1.03
        add_cyl("tendril", (x, y, 0.38), (ex, ey, endz + 0.06), 0.115, 0.055, "mud_dark", "body", segments=10)
        add_sphere("tendril_drop", (ex, ey, endz + 0.02), (0.085, 0.085, 0.10), "mud_dark", "body",
                   segments=10, rings=6)
    # two clean base puddles
    for px, py, pr in ((-0.42, -0.26, 0.14), (0.42, -0.24, 0.13)):
        add_sphere("puddle", (px, py, 0.045), (pr, pr * 0.8, 0.04), "mud_dark", "body", segments=10, rings=5)

    # arms
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("arm_" + suf, (side * 0.53, -0.02, 0.585), (0.205, 0.165, 0.175), "mud_dark", "arm." + suf,
                   segments=8, rings=5)
        add_sphere("hand_" + suf, (side * 0.645, -0.06, 0.48), (0.135, 0.125, 0.12), "mud", "arm." + suf,
                   segments=8, rings=5)
        # finger drips
        for j, dx in enumerate((-0.025, 0.05)):
            add_cyl("finger_drip", (side * (0.58 + dx), -0.10, 0.40), (side * (0.585 + dx), -0.10, 0.335),
                    0.032, 0.014, "mud_dark", "arm." + suf, segments=5)
            add_sphere("finger_drop", (side * (0.585 + dx), -0.10, 0.325), (0.026, 0.026, 0.028), "mud_dark",
                       "arm." + suf, segments=6, rings=4)

    # fiery golden-amber glowing eyes + angry ink brows
    for side in (-1, 1):
        add_sphere("eye_halo", (side * 0.158, -0.362, 0.80), (0.14, 0.075, 0.15), "amber_glow", "body",
                   segments=6, rings=4)
        add_sphere("eye", (side * 0.158, -0.402, 0.80), (0.108, 0.066, 0.115), "amber", "body",
                   segments=8, rings=5)
        add_sphere("eye_hot", (side * 0.152, -0.452, 0.80), (0.07, 0.036, 0.075), "amber_hot", "body",
                   segments=6, rings=4)
        add_sphere("pupil", (side * 0.148, -0.478, 0.80), (0.027, 0.02, 0.036), "eye_dark", "body",
                   segments=6, rings=4)
        add_sphere("eye_glint", (side * 0.158 - 0.035, -0.49, 0.832), (0.02, 0.014, 0.02), "white_glow", "body",
                   segments=6, rings=4)
        add_box("brow", (side * 0.175, -0.405, 0.93), (0.215, 0.065, 0.062), "mud_deep", "body", bevel=0.022,
                rot=(0, -side * 19, 0))
        add_box("brow_hl", (side * 0.205, -0.44, 0.948), (0.085, 0.018, 0.022), "mud_light", "body", bevel=0.0,
                rot=(0, -side * 19, 0))

    # wide maw with 3 clean sharp white teeth + crimson tongue (simplified)
    add_sphere("mouth", (0, -0.468, 0.56), (0.245, 0.10, 0.105), "eye_dark", "body", segments=12, rings=6)
    add_sphere("tongue", (0, -0.535, 0.528), (0.13, 0.035, 0.042), "crimson_dark", "body", segments=10, rings=5)
    for side in (-1, 1):
        add_cone("fang_big", (side * 0.155, -0.535, 0.64), (side * 0.15, -0.545, 0.508), 0.062, "white", "body",
                 segments=8)
    add_cone("fang_low", (0.0, -0.532, 0.512), (0.0, -0.540, 0.60), 0.045, "white", "body", segments=8)

    # single clean chunky green moss tuft on top (matches the live sprite silhouette)
    add_leaf("tuft_c", 0.0, 1.085, 0.25, 0.155, 0.11, "moss_glow", "top", y=-0.02)
    add_leaf("tuft_l", -0.115, 1.075, 0.20, 0.135, 0.09, "moss", "top", y=-0.015, tilt_deg=36)
    add_leaf("tuft_r", 0.115, 1.075, 0.20, 0.135, 0.09, "moss", "top", y=-0.015, tilt_deg=-36)

    return {
        "height": 1.35, "rig": "MudlingRig",
        "mesh_names": {"Body": "Mudling_Body"},
        "bones": bones,
        "outline": 0.032,
        "zoom": 1.32,
        "actions": mudling_actions,
    }


def mudling_actions(rig, extra_boss=False):
    B = ["body", "arm.L", "arm.R", "top"]
    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]
    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"body": {"loc": (0, 0, 0.035)}, "arm.L": {"rot": (0, 0, 8)}, "arm.R": {"rot": (0, 0, -8)},
              "top": {"rot": (0, 4, 0)}}),
        (25, {"body": {"loc": (0, 0, 0.0)}, "top": {"rot": (0, 0, 0)}}),
        (37, {"body": {"loc": (0, 0, 0.035)}, "arm.L": {"rot": (0, 0, -6)}, "arm.R": {"rot": (0, 0, 6)},
              "top": {"rot": (0, -4, 0)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "arm.L": {"rot": (0, 0, 18)},
              "arm.R": {"rot": (0, 0, -18)}, "top": {"rot": (-6, 0, 0)}}),
        (7,  {"body": {"loc": (0, 0, 0.14), "rot": (2, 0, 0)}, "arm.L": {"rot": (0, 0, -26)},
              "arm.R": {"rot": (0, 0, 26)}, "top": {"rot": (8, 0, 0)}}),
        (13, {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "arm.L": {"rot": (0, 0, 18)},
              "arm.R": {"rot": (0, 0, -18)}, "top": {"rot": (-6, 0, 0)}}),
        (19, {"body": {"loc": (0, 0, 0.14), "rot": (2, 0, 0)}, "arm.L": {"rot": (0, 0, -26)},
              "arm.R": {"rot": (0, 0, 26)}, "top": {"rot": (8, 0, 0)}}),
        (25, {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "arm.L": {"rot": (0, 0, 18)},
              "arm.R": {"rot": (0, 0, -18)}, "top": {"rot": (-6, 0, 0)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-16, 0, 0)}, "arm.L": {"rot": (0, 0, 32)}, "arm.R": {"rot": (0, 0, -32)},
              "top": {"rot": (-12, 0, 0)}}),
        (5,  {"body": {"rot": (28, 0, 0), "loc": (0, -0.10, 0.02)}, "arm.L": {"rot": (-58, 0, -10)},
              "arm.R": {"rot": (-58, 0, 10)}, "top": {"rot": (16, 0, 0)}}),
        (7,  {"body": {"rot": (12, 0, 0), "loc": (0, -0.04, 0.0)}, "arm.L": {"rot": (-24, 0, 0)},
              "arm.R": {"rot": (-24, 0, 0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-22, 0, 0)}, "arm.L": {"rot": (0, 0, 36)}, "arm.R": {"rot": (0, 0, -36)},
              "top": {"rot": (-18, 0, 0)}}),
        (5,  {"body": {"rot": (-10, 0, 0)}, "arm.L": {"rot": (0, 0, 16)}, "arm.R": {"rot": (0, 0, -16)},
              "top": {"rot": (-8, 0, 0)}}),
        (9,  {}),
    ])
    return actions


def build_boss_mud():
    """v2 Sir Mud-a-Lot: bulky top-heavy tank silhouette, massive brown-and-gold pauldrons
    with green leaf sprouts, wide mud torso, short thick legs, glowing purple eyes, heavy gold
    buckle, big glowing purple flower staff (left hand) and round mud-and-skull shield (right)."""
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.3), None),
        ("hips", (0, 0, 0.82), (0, 0, 1.06), "root"),
        ("spine", (0, 0, 1.06), (0, 0, 2.20), "hips"),
        ("head", (0, 0, 2.24), (0, 0, 3.22), "spine"),
        ("upper_arm.L", (1.02, 0, 2.05), (1.30, 0, 1.62), "spine"),
        ("forearm.L", (1.30, 0, 1.62), (1.32, 0, 1.16), "upper_arm.L"),
        ("hand.L", (1.32, 0, 1.16), (1.32, 0, 0.95), "forearm.L"),
        ("upper_arm.R", (-1.02, 0, 2.05), (-1.30, 0, 1.62), "spine"),
        ("forearm.R", (-1.30, 0, 1.62), (-1.32, 0, 1.16), "upper_arm.R"),
        ("hand.R", (-1.32, 0, 1.16), (-1.32, 0, 0.95), "forearm.R"),
        ("thigh.L", (0.50, 0, 0.90), (0.50, 0, 0.54), "hips"),
        ("shin.L", (0.50, 0, 0.54), (0.50, 0, 0.17), "thigh.L"),
        ("thigh.R", (-0.50, 0, 0.90), (-0.50, 0, 0.54), "hips"),
        ("shin.R", (-0.50, 0, 0.54), (-0.50, 0, 0.17), "thigh.R"),
    ]

    # ---------------- short thick legs ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("thigh_" + suf, (side * 0.50, 0, 0.94), (side * 0.50, 0, 0.54), 0.34, 0.31, "steel_dark",
                "thigh." + suf, segments=16)
        add_sphere("knee_" + suf, (side * 0.50, -0.10, 0.55), (0.33, 0.33, 0.25), "mud", "shin." + suf,
                   segments=18, rings=10)
        add_sphere("knee_hl_" + suf, (side * 0.50 - 0.07, -0.375, 0.635), (0.105, 0.06, 0.06), "mud_gloss",
                   "shin." + suf, segments=12, rings=6)
        add_sphere("knee_moss_" + suf, (side * 0.50 + 0.12, -0.34, 0.66), (0.13, 0.07, 0.08), "moss", "shin." + suf,
                   segments=14, rings=8)
        add_cyl("shin_" + suf, (side * 0.50, 0, 0.55), (side * 0.50, 0, 0.17), 0.31, 0.34, "steel_dark",
                "shin." + suf, segments=16)
        add_box("greave_" + suf, (side * 0.50, -0.24, 0.36), (0.46, 0.15, 0.38), "steel", "shin." + suf,
                bevel=0.085)
        add_box("greave_hl_" + suf, (side * 0.50 - 0.09, -0.325, 0.40), (0.09, 0.03, 0.22), "steel_light",
                "shin." + suf, bevel=0.02)
        add_box("greave_band_" + suf, (side * 0.50, -0.33, 0.515), (0.38, 0.04, 0.055), "gold_dark", "shin." + suf,
                bevel=0.018)
        add_box("boot_" + suf, (side * 0.52, -0.14, 0.215), (0.66, 0.90, 0.38), "steel_deep", "shin." + suf,
                bevel=0.13)
        add_box("toe_" + suf, (side * 0.52, -0.46, 0.195), (0.58, 0.32, 0.28), "steel", "shin." + suf,
                bevel=0.10)
        add_sphere("boot_mud_" + suf, (side * 0.50, -0.08, 0.385), (0.33, 0.42, 0.165), "mud", "shin." + suf,
                   segments=18, rings=10)
        add_sphere("boot_mud_hl_" + suf, (side * 0.50 - 0.10, -0.34, 0.47), (0.10, 0.07, 0.045), "mud_gloss",
                   "shin." + suf, segments=12, rings=6)
        add_sphere("boot_toe_mud_" + suf, (side * 0.52 + 0.16, -0.545, 0.255), (0.10, 0.075, 0.07), "mud_dark",
                   "shin." + suf, segments=12, rings=8)
        # subtle rim bounce: purple (#8B5CF6) on the shadow side, warm gold (#F59E0B) on the lit edge
        add_sphere("boot_purple_rim_" + suf, (side * 0.52 + 0.30, 0.02, 0.235), (0.055, 0.24, 0.062),
                   "purple", "shin." + suf, segments=12, rings=6)
        add_sphere("boot_gold_rim_" + suf, (side * 0.50 - 0.27, -0.31, 0.44), (0.060, 0.080, 0.040),
                   "gold", "shin." + suf, segments=12, rings=6, rot=(0, -side * 22, 0))

    # ---------------- hips, purple tunic hem, heavy gold belt + buckle ----------------
    add_box("pelvis", (0, 0, 1.00), (1.20, 0.80, 0.42), "steel_deep", "hips", bevel=0.14)
    add_cyl("tunic", (0, 0, 0.70), (0, 0, 0.99), 0.74, 0.62, "cloth_purple", "hips", segments=22)
    add_cyl("tunic_shade", (0, 0.04, 0.70), (0, 0.04, 0.80), 0.735, 0.72, "cloth_purple_dark", "hips",
            segments=22)
    for i, ang in enumerate((-118, -86, -54, -24, 12, 44, 76, 110, 142, 176, -150)):
        a = math.radians(ang)
        x, y = math.cos(a) * 0.70, math.sin(a) * 0.70
        add_cone("tunic_rag", (x, y, 0.76), (x * 1.08, y * 1.08, 0.585 + (i % 2) * 0.03), 0.15,
                 "cloth_purple_dark" if i % 2 else "cloth_purple", "hips", segments=8)
    add_box("belt", (0, -0.02, 1.10), (1.36, 0.86, 0.20), "leather", "hips", bevel=0.05)
    add_box("belt_gold_t", (0, -0.462, 1.188), (1.22, 0.045, 0.055), "gold", "hips", bevel=0.016)
    add_box("belt_gold_b", (0, -0.462, 1.012), (1.22, 0.045, 0.055), "gold", "hips", bevel=0.016)
    for side in (-1, 1):
        add_sphere("belt_stud", (side * 0.44, -0.478, 1.10), (0.06, 0.04, 0.06), "gold", "hips", segments=14, rings=8)
        add_sphere("belt_stud2", (side * 0.60, -0.40, 1.10), (0.045, 0.038, 0.045), "gold_dark", "hips",
                   segments=12, rings=6)
        add_sphere("belt_stud_hl", (side * 0.44 - 0.015, -0.515, 1.118), (0.024, 0.014, 0.022), "gold_light",
                   "hips", segments=10, rings=6)
    add_box("buckle", (0, -0.475, 1.10), (0.36, 0.125, 0.32), "gold", "hips", bevel=0.06)
    add_box("buckle_in", (0, -0.542, 1.10), (0.205, 0.04, 0.175), "gold_light", "hips", bevel=0.025)
    add_sphere("buckle_gem", (0, -0.565, 1.10), (0.055, 0.032, 0.055), "gold_bright", "hips", segments=14, rings=8)

    # ---------------- cape behind ----------------
    cape = [(-0.80, 2.22), (0.80, 2.22), (0.92, 1.32), (0.74, 0.68), (0.52, 0.82), (0.34, 0.58),
            (0.12, 0.77), (-0.10, 0.55), (-0.32, 0.75), (-0.54, 0.60), (-0.76, 0.82), (-0.94, 1.32)]
    add_prism("cape", cape, 0.11, "cloth_purple_dark", "spine", y=0.60)
    add_prism("cape_in", [(-0.66, 2.12), (0.66, 2.12), (0.72, 1.30), (0.50, 0.86), (0.24, 0.96), (0.0, 0.78),
                          (-0.26, 0.96), (-0.52, 0.86), (-0.74, 1.30)], 0.075, "cloth_purple", "spine", y=0.66)

    # ---------------- massive wide mud torso ----------------
    add_sphere("torso", (0, 0, 1.80), (1.00, 0.62, 0.66), "steel_dark", "spine", segments=28, rings=16)
    add_sphere("belly_mud", (0, -0.24, 1.58), (0.80, 0.45, 0.47), "mud", "spine", segments=24, rings=14)
    add_sphere("belly_hl", (-0.30, -0.60, 1.74), (0.22, 0.09, 0.13), "mud_gloss", "spine", segments=14, rings=8,
               rot=(0, 0, 20))
    add_sphere("belly_hl2", (0.34, -0.58, 1.46), (0.15, 0.075, 0.085), "mud_light", "spine", segments=14, rings=8)
    add_box("chest_plate", (0, -0.375, 2.03), (0.94, 0.24, 0.54), "steel", "spine", bevel=0.13)
    add_box("chest_hl", (-0.28, -0.505, 2.15), (0.20, 0.03, 0.13), "steel_light", "spine", bevel=0.04,
            rot=(0, 20, 0))
    # gold star emblem
    add_torus("emblem_ring", (0, -0.53, 1.97), 0.175, 0.052, "gold", "spine", axis=(0, 1, 0), major_seg=22,
              minor_seg=8)
    add_prism("emblem_star", star_pts(0.0, 1.97, 0.165, 0.072, 5, 90), 0.07, "gold_light", "spine", y=-0.585)
    add_sphere("emblem_core", (0, -0.625, 1.97), (0.038, 0.022, 0.038), "gold_bright", "spine", segments=12, rings=6)
    # mud caked across the armor
    for name, x, y, z, rx, ry, rz, mat, rot in (
            ("chest_mud1", -0.64, -0.34, 2.12, 0.23, 0.165, 0.20, "mud", (0, 0, 0)),
            ("chest_mud1_hl", -0.70, -0.46, 2.19, 0.09, 0.055, 0.065, "mud_gloss", (0, 0, 0)),
            ("chest_mud2", 0.60, -0.37, 1.86, 0.27, 0.145, 0.20, "mud", (0, 0, 18)),
            ("chest_mud2_hl", 0.64, -0.475, 1.93, 0.11, 0.05, 0.06, "mud_gloss", (0, 0, 18)),
            ("chest_mud3", 0.56, -0.29, 2.28, 0.17, 0.125, 0.105, "mud_dark", (0, 0, 0)),
            ("chest_mud4", -0.30, -0.50, 1.37, 0.23, 0.165, 0.12, "mud_dark", (0, 0, 0)),
            ("chest_mud5", 0.28, -0.505, 1.43, 0.19, 0.145, 0.10, "mud", (0, 0, 0)),
            ("chest_mud6", -0.84, -0.12, 1.86, 0.20, 0.26, 0.30, "mud", (0, 0, 0)),
            ("chest_mud7", 0.86, -0.10, 1.72, 0.18, 0.24, 0.26, "mud_dark", (0, 0, 0)),
            ("chest_mud8", 0.05, -0.51, 2.31, 0.14, 0.11, 0.09, "mud", (0, 0, 0))):
        add_sphere(name, (x, y, z), (rx, ry, rz), mat, "spine", segments=16, rings=10, rot=rot)
    # gold trim swirls on the torso sides
    add_torus("torso_gold_L", (0.78, -0.30, 1.36), 0.18, 0.045, "gold_dark", "spine", axis=(1, 0.3, 0.2),
              major_seg=16, minor_seg=6)
    add_torus("torso_gold_R", (-0.78, -0.30, 1.36), 0.18, 0.045, "gold_dark", "spine", axis=(1, -0.3, 0.2),
              major_seg=16, minor_seg=6)

    # ---------------- giant brown-and-gold pauldrons with leaf sprouts ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("pauldron_" + suf, (side * 1.03, 0, 2.20), (0.58, 0.54, 0.46), "mud", "upper_arm." + suf,
                   segments=24, rings=14)
        add_sphere("pauldron_under_" + suf, (side * 1.03, 0.02, 2.09), (0.53, 0.49, 0.36), "mud_dark",
                   "upper_arm." + suf, segments=22, rings=12)
        add_torus("pauldron_gold_" + suf, (side * 1.03, 0, 2.08), 0.50, 0.065, "gold", "upper_arm." + suf,
                  axis=(0, 0, 1), major_seg=24, minor_seg=8)
        add_sphere("pauldron_hl_" + suf, (side * 0.94, -0.335, 2.37), (0.26, 0.14, 0.12), "mud_gloss",
                   "upper_arm." + suf, segments=16, rings=8, rot=(0, 0, side * 20))
        add_sphere("pauldron_dark_" + suf, (side * 1.27, 0.10, 2.40), (0.20, 0.21, 0.11), "mud_dark",
                   "upper_arm." + suf, segments=16, rings=8)
        add_sphere("pauldron_stud1_" + suf, (side * 1.36, -0.25, 2.17), (0.062, 0.055, 0.062), "gold",
                   "upper_arm." + suf, segments=12, rings=6)
        add_sphere("pauldron_stud2_" + suf, (side * 0.91, -0.45, 2.23), (0.052, 0.045, 0.052), "gold_light",
                   "upper_arm." + suf, segments=12, rings=6)
        add_sphere("pauldron_stud3_" + suf, (side * 1.06, -0.30, 2.56), (0.05, 0.045, 0.04), "gold",
                   "upper_arm." + suf, segments=12, rings=6)
        add_sphere("pauldron_gold_cap_" + suf, (side * 1.26, -0.04, 2.60), (0.12, 0.13, 0.07), "gold_dark",
                   "upper_arm." + suf, segments=16, rings=8)
        # subtle purple (shadow/rear rim) and gold (lit front rim) bounce on the mud pauldrons
        add_sphere("pauldron_purple_rim_" + suf, (side * 1.36, 0.30, 2.06), (0.10, 0.12, 0.055), "purple",
                   "upper_arm." + suf, segments=12, rings=6)
        add_sphere("pauldron_gold_rim_" + suf, (side * 1.30, -0.34, 2.42), (0.085, 0.085, 0.038), "gold",
                   "upper_arm." + suf, segments=12, rings=6, rot=(0, side * 26, 0))
        # brown stem + green leaf sprouts
        add_cyl("sprout_stem_" + suf, (side * 1.03, 0.0, 2.56), (side * 1.06, 0.0, 2.74), 0.045, 0.03,
                "horn_brown", "upper_arm." + suf, segments=10)
        add_leaf("sprout_a_" + suf, side * 1.055, 2.60, 0.36, 0.18, 0.12, "moss_glow", "upper_arm." + suf,
                 y=-0.03, tilt_deg=-side * 20)
        add_leaf("sprout_b_" + suf, side * 1.045, 2.60, 0.27, 0.15, 0.11, "moss_bright", "upper_arm." + suf,
                 y=0.04, tilt_deg=side * 20)
        add_leaf("sprout_c_" + suf, side * 1.09, 2.58, 0.23, 0.13, 0.10, "moss", "upper_arm." + suf,
                 y=0.0, tilt_deg=-side * 52)
        add_leaf("sprout_hl_" + suf, side * 1.045, 2.68, 0.17, 0.075, 0.04, "moss_bright", "upper_arm." + suf,
                 y=-0.082, tilt_deg=-side * 20)

    # ---------------- arms + gauntlets ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("upper_arm_" + suf, (side * 1.02, 0, 2.05), (side * 1.30, 0, 1.63), 0.25, 0.225, "steel_dark",
                "upper_arm." + suf, segments=16)
        add_sphere("elbow_" + suf, (side * 1.30, 0, 1.61), (0.265, 0.26, 0.245), "mud", "forearm." + suf,
                   segments=18, rings=10)
        add_sphere("elbow_hl_" + suf, (side * 1.33, -0.22, 1.69), (0.10, 0.07, 0.06), "mud_gloss", "forearm." + suf,
                   segments=12, rings=6)
        add_cyl("forearm_" + suf, (side * 1.30, 0, 1.61), (side * 1.32, 0, 1.16), 0.23, 0.215, "steel_dark",
                "forearm." + suf, segments=16)
        add_torus("cuff_" + suf, (side * 1.32, 0, 1.28), 0.245, 0.055, "gold", "forearm." + suf, axis=(0, 0, 1),
                  major_seg=20, minor_seg=6)
        add_sphere("gauntlet_" + suf, (side * 1.32, -0.04, 1.03), (0.30, 0.28, 0.28), "steel", "hand." + suf,
                   segments=20, rings=12)
        add_sphere("gauntlet_hl_" + suf, (side * 1.32 - 0.08, -0.27, 1.10), (0.085, 0.05, 0.06), "steel_light",
                   "hand." + suf, segments=14, rings=8)
        add_sphere("gauntlet_mud_" + suf, (side * 1.34 + 0.07, -0.255, 1.02), (0.17, 0.10, 0.13), "mud", "hand." + suf,
                   segments=16, rings=8)

    # ---------------- big bucket helm, dark visor, glowing purple eyes, moss crown ----------------
    add_cyl("helm_bucket", (0, -0.04, 2.48), (0, -0.04, 2.88), 0.53, 0.56, "steel", "head", segments=28)
    add_sphere("helm_dome", (0, -0.04, 2.88), (0.56, 0.52, 0.40), "steel", "head", segments=28, rings=16)
    add_torus("helm_rim", (0, -0.04, 2.46), 0.53, 0.065, "steel_dark", "head", axis=(0, 0, 1), major_seg=28,
              minor_seg=8)
    add_sphere("helm_hl", (-0.30, -0.34, 3.04), (0.18, 0.09, 0.075), "steel_light", "head", segments=16, rings=8,
               rot=(0, -30, 0))
    # dark visor + cheek plates
    add_box("visor", (0, -0.50, 2.78), (0.79, 0.145, 0.27), "eye_dark", "head", bevel=0.07)
    for side in (-1, 1):
        add_box("visor_wing", (side * 0.44, -0.40, 2.77), (0.15, 0.12, 0.15), "eye_dark", "head", bevel=0.05)
        # glowing purple eyes (outer halo -> iris -> hot core -> glint)
        add_sphere("eye_halo", (side * 0.20, -0.555, 2.78), (0.158, 0.045, 0.158), "purple", "head",
                   segments=18, rings=10)
        add_sphere("eye", (side * 0.20, -0.588, 2.78), (0.118, 0.052, 0.118), "purple_light", "head",
                   segments=18, rings=10)
        add_sphere("eye_hot", (side * 0.20, -0.628, 2.78), (0.06, 0.032, 0.064), "glow_purple", "head",
                   segments=16, rings=8)
        add_sphere("eye_glint", (side * 0.20 - 0.035, -0.664, 2.815), (0.022, 0.014, 0.022), "white_glow", "head",
                   segments=10, rings=6)
        add_box("brow_angry", (side * 0.20, -0.585, 2.925), (0.24, 0.055, 0.055), "purple_deep", "head",
                bevel=0.02, rot=(0, side * 14, 0))
        add_sphere("helm_rivet", (side * 0.545, -0.20, 2.92), (0.058, 0.052, 0.058), "gold", "head",
                   segments=12, rings=6)
        add_sphere("helm_rivet2", (side * 0.49, -0.20, 2.56), (0.045, 0.042, 0.045), "gold_dark", "head",
                   segments=12, rings=6)
    add_box("brow_plate", (0, -0.515, 2.965), (0.75, 0.11, 0.10), "steel_light", "head", bevel=0.045)
    # lower helmet jaw / chin guard with a row of white rectangular grille teeth below the visor
    add_box("helm_jaw", (0, -0.50, 2.535), (0.80, 0.22, 0.215), "steel_dark", "head", bevel=0.075)
    add_box("grille_recess", (0, -0.605, 2.545), (0.61, 0.05, 0.145), "eye_dark", "head", bevel=0.03)
    for i in range(5):
        gx = -0.24 + i * 0.12
        add_box("grille_tooth", (gx, -0.632, 2.545), (0.072, 0.045, 0.115), "white", "head", bevel=0.016)
    add_box("jaw_trim", (0, -0.615, 2.452), (0.68, 0.05, 0.048), "gold", "head", bevel=0.016)
    # mud caked on the helm
    for name, x, y, z, rx, ry, rz, mat in (
            ("helm_mud1", -0.26, -0.34, 3.10, 0.29, 0.20, 0.14, "mud"),
            ("helm_mud1_hl", -0.34, -0.465, 3.15, 0.10, 0.05, 0.06, "mud_gloss"),
            ("helm_mud2", 0.22, -0.36, 3.14, 0.25, 0.185, 0.125, "mud_dark"),
            ("helm_mud3", -0.43, -0.22, 2.98, 0.15, 0.13, 0.105, "mud"),
            ("helm_mud4", 0.43, -0.20, 2.99, 0.13, 0.13, 0.10, "mud"),
            ("helm_mud5", 0.05, -0.28, 3.22, 0.20, 0.18, 0.10, "mud")):
        add_sphere(name, (x, y, z), (rx, ry, rz), mat, "head", segments=16, rings=10)
    # mossy crown: pad + chunky leaf blades (two-tone)
    add_sphere("crown_pad", (0, -0.02, 3.205), (0.40, 0.34, 0.14), "moss_dark", "head", segments=20, rings=10)
    for n, cx, cz, ln, wd, tilt, mat, yy, tk in (
            ("crown_r2", 0.40, 3.13, 0.28, 0.18, -58, "moss", -0.06, 0.13),
            ("crown_l2", -0.40, 3.13, 0.28, 0.18, 58, "moss", -0.06, 0.13),
            ("crown_r1", 0.24, 3.17, 0.40, 0.22, -33, "moss_glow", -0.07, 0.14),
            ("crown_l1", -0.24, 3.17, 0.40, 0.22, 33, "moss_glow", -0.07, 0.14),
            ("crown_c", 0.0, 3.18, 0.445, 0.255, 0, "moss_glow", -0.08, 0.15)):
        add_leaf(n, cx, cz, ln, wd, tk, mat, "head", y=yy, tilt_deg=tilt)
    for n, cx, cz, ln, wd, tilt, yy in (
            ("crown_c_hl", 0.0, 3.24, 0.35, 0.13, 0, -0.16),
            ("crown_l1_hl", -0.24, 3.22, 0.29, 0.11, 33, -0.158),
            ("crown_r1_hl", 0.24, 3.22, 0.29, 0.11, -33, -0.158)):
        add_leaf(n, cx, cz, ln, wd, 0.06, "moss_bright", "head", y=yy, tilt_deg=tilt)
    # small side sprouts on the helm
    add_leaf("helm_sprout_L", 0.50, 2.98, 0.20, 0.12, 0.10, "moss_glow", "head", y=-0.18, tilt_deg=-42)
    add_leaf("helm_sprout_R", -0.50, 2.96, 0.18, 0.11, 0.10, "moss", "head", y=-0.18, tilt_deg=40)

    # ---------------- round mud-and-skull shield on the RIGHT hand (-X) ----------------
    scx, scy, scz = -1.46, -0.36, 1.26
    add_cyl("shield_base", (scx, scy + 0.12, scz), (scx, scy, scz), 0.78, 0.78, "mud_dark", "hand.R",
            group="Weapon", segments=28)
    add_cyl("shield_face", (scx, scy, scz), (scx, scy - 0.035, scz), 0.68, 0.68, "wood_dark", "hand.R",
            group="Weapon", segments=28)
    add_torus("shield_rim", (scx, scy - 0.03, scz), 0.735, 0.075, "gold", "hand.R", group="Weapon",
              axis=(0, 1, 0), major_seg=28, minor_seg=8)
    add_torus("shield_ring", (scx, scy - 0.055, scz), 0.515, 0.045, "purple", "hand.R", group="Weapon",
              axis=(0, 1, 0), major_seg=24, minor_seg=6)
    for name, dx, dz, rx, rz, mat, rr in (
            ("swirl1", -0.26, 0.24, 0.21, 0.13, "mud", 32), ("swirl2", 0.27, 0.27, 0.19, 0.12, "mud", -28),
            ("swirl3", 0.31, -0.23, 0.19, 0.11, "mud_light", -22), ("swirl4", -0.30, -0.24, 0.17, 0.11, "mud", 24),
            ("swirl5", -0.02, 0.42, 0.16, 0.09, "mud_gloss", -4), ("swirl6", -0.04, -0.43, 0.15, 0.085, "mud_dark", 4)):
        add_sphere(name, (scx + dx, scy - 0.065, scz + dz), (rx, 0.035, rz), mat, "hand.R", group="Weapon",
                   segments=14, rings=8, rot=(0, rr, 0))
    # bold gold 4-point star emblem on a darker mud recess (consistent with the chestplate star)
    add_sphere("shield_recess", (scx, scy - 0.075, scz), (0.435, 0.045, 0.435), "mud_deep", "hand.R",
               group="Weapon", segments=20, rings=10)
    add_torus("shield_recess_ring", (scx, scy - 0.108, scz), 0.435, 0.034, "purple", "hand.R", group="Weapon",
              axis=(0, 1, 0), major_seg=20, minor_seg=6)
    add_prism("shield_star", star_pts(scx, scz, 0.36, 0.125, 4, 90), 0.075, "gold_light", "hand.R",
              group="Weapon", y=scy - 0.16)
    add_prism("shield_star_in", star_pts(scx, scz, 0.20, 0.072, 4, 45), 0.045, "gold_bright", "hand.R",
              group="Weapon", y=scy - 0.21)
    add_sphere("shield_star_core", (scx, scy - 0.238, scz), (0.07, 0.04, 0.07), "gold", "hand.R",
               group="Weapon", segments=12, rings=6)
    # purple + gold rivets around the rim
    for i in range(8):
        ang = math.radians(i * 45 + 22.5)
        add_sphere("shield_rivet", (scx + math.cos(ang) * 0.62, scy - 0.125, scz + math.sin(ang) * 0.62),
                   (0.048, 0.032, 0.048), "purple" if i % 2 == 0 else "gold_light", "hand.R", group="Weapon",
                   segments=12, rings=6)

    # ---------------- big glowing purple flower staff on the LEFT hand (+X) ----------------
    stx, sty = 1.40, -0.16
    add_cyl("staff_shaft", (stx, sty, 0.10), (stx, sty, 3.0), 0.082, 0.068, "wood", "hand.L", group="Weapon",
            segments=12)
    add_sphere("staff_foot", (stx, sty, 0.150), (0.105, 0.105, 0.085), "gold_dark", "hand.L", group="Weapon",
               segments=14, rings=8)
    for z, maj, mat in ((1.13, 0.105, "gold"), (2.40, 0.095, "gold_dark"), (2.90, 0.12, "gold")):
        add_torus("staff_collar", (stx, sty, z), maj, 0.038, mat, "hand.L", group="Weapon", axis=(0, 0, 1),
                  major_seg=16, minor_seg=6)
    cxf, czf = stx, 3.06
    add_sphere("flower_halo", (cxf, sty + 0.02, czf), (0.37, 0.16, 0.37), "purple_dark", "hand.L", group="Weapon",
               segments=20, rings=12)
    # 8 long outer petals + 8 shorter inner petals
    for i in range(8):
        ang = i * 45.0
        a = math.radians(ang)
        dx, dz = math.sin(a), math.cos(a)
        mat = "petal_light" if i % 2 == 0 else "petal"
        add_sphere("petal_out", (cxf + dx * 0.37, sty - 0.02, czf + dz * 0.37), (0.135, 0.075, 0.295), mat,
                   "hand.L", group="Weapon", segments=16, rings=10, rot=(0, ang, 0))
        add_sphere("petal_hl", (cxf + dx * 0.42, sty - 0.085, czf + dz * 0.42), (0.055, 0.03, 0.17), "white",
                   "hand.L", group="Weapon", segments=12, rings=6, rot=(0, ang, 0))
    for i in range(8):
        ang = i * 45.0 + 22.5
        a = math.radians(ang)
        dx, dz = math.sin(a), math.cos(a)
        add_sphere("petal_in", (cxf + dx * 0.26, sty - 0.085, czf + dz * 0.26), (0.085, 0.065, 0.185),
                   "petal_deep" if i % 2 == 0 else "petal", "hand.L", group="Weapon", segments=14, rings=8,
                   rot=(0, ang, 0))
    add_sphere("flower_core", (cxf, sty - 0.12, czf), (0.255, 0.155, 0.255), "glow_purple", "hand.L",
               group="Weapon", segments=20, rings=12)
    add_sphere("flower_core_hot", (cxf, sty - 0.235, czf), (0.12, 0.055, 0.12), "white_glow", "hand.L",
               group="Weapon", segments=16, rings=8)
    # floating sparkles around the flower
    for dx, dy, dz, r, mat in ((-0.80, -0.02, 0.36, 0.045, "petal_light"), (0.62, -0.05, 0.55, 0.04, "white_glow"),
                               (0.72, -0.03, -0.16, 0.036, "gold_light"), (-0.62, -0.04, -0.44, 0.032, "petal_light"),
                               (-0.55, -0.02, 0.66, 0.03, "gold_light"), (0.20, -0.02, 0.56, 0.032, "petal")):
        add_sphere("flower_spark", (cxf + dx, sty + dy, czf + dz), (r, r * 0.7, r), mat, "hand.L", group="Weapon",
                   segments=10, rings=6)

    return {
        "height": 3.70, "rig": "BossMudRig",
        "mesh_names": {"Body": "BossMud_Body", "Weapon": "BossMud_Weapon"},
        "bones": bones,
        "actions": lambda rig: humanoid_actions(rig, extra_boss=True),
        "outline": 0.045,
        "outlines": {"Weapon": 0.064},
        "zoom": 1.34,
    }


def simple_blob_actions(bones, base_z=0.03, hop_z=0.11, lunge=0.10, sway=18.0):
    """Generic slime actions for a [body, top] rig (extra bones default identity)."""
    B = bones

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"body": {"loc": (0, 0, base_z)}, "top": {"rot": (0, 4, 0)}}),
        (25, {}),
        (37, {"body": {"loc": (0, 0, base_z)}, "top": {"rot": (0, -4, 0)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "top": {"rot": (-6, 0, 0)}}),
        (7,  {"body": {"loc": (0, 0, hop_z), "rot": (2, 0, 0)}, "top": {"rot": (8, 0, 0)}}),
        (13, {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "top": {"rot": (-6, 0, 0)}}),
        (19, {"body": {"loc": (0, 0, hop_z), "rot": (2, 0, 0)}, "top": {"rot": (8, 0, 0)}}),
        (25, {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "top": {"rot": (-6, 0, 0)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-18, 0, 0)}, "top": {"rot": (-14, 0, 0)}}),
        (5,  {"body": {"rot": (30, 0, 0), "loc": (0, -lunge, 0.02)}, "top": {"rot": (18, 0, 0)}}),
        (7,  {"body": {"rot": (12, 0, 0), "loc": (0, -lunge * 0.4, 0.0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-24, 0, 0)}, "top": {"rot": (-18, 0, 0)}}),
        (5,  {"body": {"rot": (-10, 0, 0)}, "top": {"rot": (-8, 0, 0)}}),
        (9,  {}),
    ])
    return actions


def _slime_eyes(side, y, z, mat="eye_dark", size=0.125, r=0.06):
    add_sphere("eye", (side * size, y, z), (r, r * 0.68, r * 1.1), mat, "body", segments=10, rings=6)
    add_sphere("eye_glint", (side * (size - 0.015), y - 0.03, z + 0.02), (r * 0.36, r * 0.22, r * 0.38), "white",
               "body", segments=8, rings=5)
    add_box("brow", (side * (size + 0.02), y - 0.015, z + r * 1.5), (0.14, 0.04, 0.045), "eye_dark", "body",
            bevel=0.015, rot=(0, 0, side * 24))


def build_acid_slime():
    bones = [("root", (0, 0, 0.0), (0, 0, 0.10), None),
             ("body", (0, 0, 0.14), (0, 0, 0.74), "root"),
             ("top", (0, 0, 0.74), (0, 0, 0.98), "body"),
             ("bubble", (0, 0.08, 0.84), (0, 0.08, 1.02), "top")]
    add_sphere("blob_low", (0, 0, 0.34), (0.46, 0.41, 0.32), "acid_dark", "body", segments=14, rings=8)
    add_sphere("blob_mid", (0, 0, 0.52), (0.41, 0.36, 0.42), "acid_green", "body", segments=14, rings=8)
    add_sphere("blob_hi", (0, -0.02, 0.72), (0.31, 0.28, 0.25), "acid_green", "top", segments=12, rings=6)
    add_sphere("highlight", (-0.24, -0.22, 0.80), (0.10, 0.06, 0.07), "acid_glow", "body", segments=10, rings=5)
    # big angry bubbles rising from the back
    for x, y, z, r in ((0.14, 0.20, 0.86, 0.12), (-0.19, 0.22, 0.78, 0.085), (0.02, 0.31, 0.66, 0.09),
                       (-0.02, 0.24, 0.94, 0.06)):
        add_sphere("bubble", (x, y, z), (r, r, r), "acid_glow", "bubble", segments=10, rings=6)
        add_sphere("bubble_glint", (x - r * 0.35, y - r * 0.5, z + r * 0.35), (r * 0.3, r * 0.3, r * 0.3), "white",
                   "bubble", segments=8, rings=5)
    # toxic drips along base
    for x, y, r in ((-0.36, -0.14, 0.075), (-0.18, -0.33, 0.06), (0.2, -0.32, 0.07), (0.37, -0.1, 0.065),
                    (0.3, 0.23, 0.06), (-0.32, 0.2, 0.06)):
        add_sphere("drip", (x, y, 0.2), (r, r, r * 1.2), "acid_dark", "body", segments=8, rings=5)
    # angry glowing eyes + fanged mouth
    for side in (-1, 1):
        add_sphere("eye_socket", (side * 0.125, -0.30, 0.64), (0.085, 0.045, 0.075), "eye_dark", "body",
                   segments=10, rings=6)
        add_sphere("pupil", (side * 0.115, -0.33, 0.64), (0.04, 0.025, 0.042), "oil_yellow", "body",
                   segments=8, rings=6, rot=(0, 0, side * 14))
        add_box("brow", (side * 0.13, -0.31, 0.745), (0.17, 0.045, 0.05), "acid_dark", "body", bevel=0.018,
                rot=(0, 0, side * 26))
    add_box("mouth", (0, -0.335, 0.50), (0.22, 0.05, 0.085), "eye_dark", "body", bevel=0.025)
    for side in (-1, 1):
        add_cone("fang_up", (side * 0.085, -0.355, 0.475), (side * 0.085, -0.365, 0.555), 0.034, "white", "body",
                 segments=6)
        add_cone("fang_dn", (side * 0.05, -0.355, 0.535), (side * 0.05, -0.365, 0.475), 0.03, "white", "body",
                 segments=6)
    add_sphere("tongue", (0.0, -0.34, 0.47), (0.055, 0.025, 0.022), "crimson", "body", segments=8, rings=5)
    return {
        "height": 1.05, "rig": "AcidSlimeRig", "mesh_names": {"Body": "AcidSlime_Body"}, "bones": bones,
        "actions": lambda rig: simple_blob_actions(["body", "top", "bubble"], base_z=0.035, hop_z=0.12, lunge=0.10),
        "outline": 0.024,
    }


def build_oil_blob():
    """Oil Blob v2: low wide slumped/puddle silhouette (~0.90 m) on a flat dark-indigo oil puddle,
    grumpy frown between glowing yellow slit-pupil eyes, smooth cyan->purple oil-sheen ribbons
    hugging the upper-left curve, crisp ink outline, glossy droplets/drips around the lower rim.
    Built at native low-poly detail so it stays on the ~3.8k tri lightweight budget."""
    global DETAIL
    DETAIL = 0.5
    bones = [("root", (0, 0, 0.0), (0, 0, 0.10), None),
             ("body", (0, 0, 0.12), (0, 0, 0.66), "root"),
             ("top", (0, 0, 0.66), (0, 0, 0.88), "body"),
             ("drip", (0.42, -0.30, 0.34), (0.45, -0.32, 0.14), "body")]

    DOME = [(0.0, 0.014), (0.50, 0.014), (0.60, 0.07), (0.645, 0.17), (0.648, 0.30), (0.615, 0.46),
            (0.565, 0.60), (0.475, 0.74), (0.335, 0.845), (0.17, 0.895), (0.0, 0.90)]
    YS = 0.80

    def r_at(z):
        for k in range(len(DOME) - 1):
            r0, z0 = DOME[k]
            r1, z1 = DOME[k + 1]
            if z0 <= z <= z1 + 1e-6 and z1 > z0:
                t = (z - z0) / (z1 - z0)
                return r0 + (r1 - r0) * t
        return 0.08

    def dome_y(x, z):
        r = r_at(z)
        return -YS * math.sqrt(max(r * r - x * x, 0.0015))

    # wide, droopy, squashed dome in rich deep indigo-purple with a cel-shadow lower band
    add_lathe("dome", DOME, "oil_body", "body", segments=28, scale=(1.0, YS), smooth=True)
    low = [(0.0, 0.012), (0.512, 0.012), (0.612, 0.068), (0.657, 0.17), (0.660, 0.30), (0.640, 0.38),
           (0.622, 0.425)]
    add_lathe("dome_shadow", low, "oil_deep", "body", segments=28, scale=(1.0, YS), smooth=True)
    # flat dark-indigo oil puddle skirt at Z=0
    puddle = [(0.0, 0.006), (0.66, 0.006), (0.80, 0.02), (0.82, 0.042), (0.72, 0.058),
              (0.55, 0.046), (0.0, 0.032)]
    add_lathe("puddle", puddle, "oil_mid", "body", segments=28, scale=(1.0, 0.86), smooth=True)
    # puddle reflections: warm gold on the lit side (-X), purple bounce on the shadow side (+X)
    for px, py, rx, ry, mat in ((-0.50, -0.25, 0.105, 0.040, "gold_light"),
                                (0.51, -0.26, 0.110, 0.042, "oil_purple_spec"),
                                (0.36, -0.40, 0.058, 0.026, "oil_purple")):
        add_sphere("puddle_refl", (px, py, 0.058), (rx, ry, 0.013), mat, "body", segments=10, rings=5)

    # smooth iridescent sheen ribbons hugging the upper-left curve (cyan -> purple gradient)
    def ribbon(name, spec, radii, mats):
        pts = []
        for z, phi in spec:
            r = r_at(z) * 1.02
            a = math.radians(phi)
            pts.append((-r * math.sin(a), -r * math.cos(a) * YS - 0.014, z))
        add_arc(name, pts, radii, mats, "body", segments=6)

    ribbon("sheen_cyan",
           [(0.34, 56), (0.50, 48), (0.65, 38), (0.755, 26), (0.825, 14)],
           [0.022, 0.040, 0.038, 0.028, 0.013],
           ["oil_cyan_spec", "oil_cyan_spec", "oil_purple_spec", "oil_purple_spec"])
    ribbon("sheen_purple",
           [(0.28, 66), (0.44, 59), (0.59, 49), (0.71, 37), (0.80, 25)],
           [0.012, 0.026, 0.028, 0.020, 0.009],
           ["oil_purple_spec", "oil_purple_spec", "oil_cyan_spec", "oil_cyan_spec"])
    # glossy light-cyan highlight band curving across the top forehead
    ribbon("sheen_forehead",
           [(0.79, 26), (0.835, 15), (0.865, 0), (0.835, -15), (0.79, -26)],
           [0.012, 0.026, 0.032, 0.026, 0.012],
           ["oil_cyan_spec", "oil_cyan_spec", "cyan_light", "oil_cyan_spec", "oil_cyan_spec"])
    # crisp glossy white-sheen spots on the ribbon
    for z, phi, rx, rz in ((0.66, 36, 0.026, 0.044), (0.55, 45, 0.020, 0.032), (0.855, 4, 0.022, 0.026)):
        r = r_at(z) * 1.03
        a = math.radians(phi)
        add_sphere("sheen_gloss", (-r * math.sin(a), -r * math.cos(a) * YS - 0.026, z),
                   (rx, 0.024, rz), "white", "body", segments=8, rings=5, rot=(0, -phi * 0.35, 0))

    # grumpy glowing golden-yellow eyes with dark socket rings + dark vertical slit pupils
    for side in (-1, 1):
        ex = side * 0.132
        add_sphere("eye_socket", (ex, -0.428, 0.60), (0.112, 0.048, 0.118), "oil_deep", "body", segments=12,
                   rings=6)
        add_sphere("eye", (ex, -0.450, 0.60), (0.085, 0.040, 0.092), "oil_yellow", "body", segments=12,
                   rings=6)
        add_sphere("pupil", (ex, -0.482, 0.60), (0.023, 0.028, 0.058), "oil_deep", "body", segments=8, rings=5)
        add_sphere("eye_glint", (ex - 0.028, -0.488, 0.63), (0.015, 0.010, 0.017), "white", "body",
                   segments=6, rings=4)
    # small sad/droopy dark mouth below the eyes
    for fx, fz, tilt in ((-0.14, 0.425, -28), (-0.07, 0.448, -12), (0.0, 0.456, 0),
                         (0.07, 0.448, 12), (0.14, 0.425, 28)):
        add_box("frown", (fx, dome_y(fx, fz) - 0.030, fz), (0.075, 0.040, 0.038), "oil_frown", "body",
                bevel=0.0, rot=(0, tilt, 0))

    # glossy oil droplets hanging around the lower rim (no back-left horn/drop)
    for ang, z, rr, mat in ((-70, 0.21, 0.056, "oil_dark"), (36, 0.20, 0.054, "oil_body"),
                            (130, 0.18, 0.048, "oil_body"), (-28, 0.155, 0.044, "oil_body")):
        a = math.radians(ang)
        rad = r_at(z + 0.02) + 0.010
        px, py = math.sin(a) * rad, -math.cos(a) * rad * YS
        add_sphere("oil_drop", (px, py, z), (rr, rr, rr * 1.35), mat, "body", segments=8, rings=5)
        if ang == 36:
            add_sphere("oil_drop_hl", (px - rr * 0.3, py - rr * 0.5, z + rr * 0.4),
                       (rr * 0.30, rr * 0.30, rr * 0.42), "oil_purple_spec", "body", segments=6, rings=4)
    # hanging drip tendril (weighted to the "drip" bone)
    add_cyl("drip_stem", (0.42, -0.30, 0.35), (0.45, -0.32, 0.16), 0.046, 0.026, "oil_dark", "drip", segments=6)
    add_sphere("drip_bulb", (0.45, -0.32, 0.145), (0.048, 0.048, 0.062), "oil_dark", "drip", segments=8, rings=5)
    add_sphere("drip_hl", (0.432, -0.352, 0.168), (0.016, 0.012, 0.022), "oil_sheen", "drip", segments=6, rings=4)
    # small floating cyan bubbles around the sides
    for bx, by, bz, br in ((-0.57, -0.24, 0.80, 0.064), (0.63, -0.18, 0.58, 0.046),
                           (-0.66, -0.06, 0.52, 0.042), (0.58, -0.28, 0.80, 0.036)):
        add_sphere("bubble", (bx, by, bz), (br, br * 0.95, br), "oil_cyan_spec", "body", segments=10, rings=6)
        add_box("bubble_hl", (bx - br * 0.3, by - br * 0.5, bz + br * 0.3), (br * 0.5, br * 0.3, br * 0.5),
                "white", "body", bevel=0.0)
    return {
        "height": 0.90, "rig": "OilBlobRig", "mesh_names": {"Body": "OilBlob_Body"}, "bones": bones,
        "actions": lambda rig: simple_blob_actions(["body", "top", "drip"], base_z=0.03, hop_z=0.09, lunge=0.09),
        "outline": 0.024, "zoom": 1.42,
    }


def build_gold_slime():
    """Gold Slime v3: smooth glossy wide gelatinous dome on a flat golden puddle, centered
    bullseye face with bubble rings + fanged smile, bold 3-point jeweled gold crown, liquid-gold
    cel shading (darker amber lower band, white-yellow specular arcs, rim glow)."""
    global DETAIL
    DETAIL = 0.66
    bones = [("root", (0, 0, 0.0), (0, 0, 0.10), None),
             ("body", (0, 0, 0.14), (0, 0, 0.74), "root"),
             ("top", (0, 0, 0.74), (0, 0, 0.94), "body"),
             ("crown", (0, 0.0, 0.86), (0, 0.0, 1.04), "top")]

    # dome profile: sleek bell/dome, wider at the base than the top
    DOME = [(0.0, 0.004), (0.44, 0.004), (0.545, 0.035), (0.585, 0.12), (0.59, 0.24), (0.575, 0.36),
            (0.54, 0.47), (0.485, 0.57), (0.41, 0.66), (0.315, 0.735), (0.205, 0.787), (0.10, 0.81),
            (0.0, 0.815)]
    YS = 0.84  # depth squash

    def r_at(z):
        for k in range(len(DOME) - 1):
            r0, z0 = DOME[k]
            r1, z1 = DOME[k + 1]
            if z0 <= z <= z1 + 1e-6 and z1 > z0:
                t = (z - z0) / (z1 - z0)
                return r0 + (r1 - r0) * t
        return 0.05

    def dome_y(x, z):
        r = r_at(z)
        return -YS * math.sqrt(max(r * r - x * x, 0.0015))

    # main smooth dome (rich warm gold #F59E0B)
    add_lathe("dome", DOME, "gold", "body", segments=28, scale=(1.0, YS), smooth=True)
    # darker amber lower cel-shadow band (slightly proud of the dome, crisp top edge)
    band = [(0.0, 0.004), (0.452, 0.004), (0.557, 0.036), (0.598, 0.12), (0.603, 0.24),
            (0.590, 0.33), (0.576, 0.355)]
    add_lathe("dome_shadow", band, "amber_band", "body", segments=28, scale=(1.0, YS), smooth=True)
    # clean flat golden-amber puddle skirt at Z=0
    puddle = [(0.0, 0.012), (0.60, 0.012), (0.70, 0.022), (0.735, 0.04), (0.70, 0.056),
              (0.61, 0.06), (0.50, 0.048), (0.40, 0.038), (0.0, 0.034)]
    add_lathe("puddle", puddle, "gold_dark", "body", segments=28, scale=(1.0, 0.90), smooth=True)
    add_lathe("puddle_rim", [(0.60, 0.014), (0.705, 0.024), (0.74, 0.042), (0.708, 0.058),
                             (0.64, 0.058)], "amber_band", "body", segments=28, scale=(1.0, 0.90),
              smooth=True)
    # subtle translucent-gel rim glow ring around the base
    add_torus("gel_rim", (0, 0, 0.062), 0.602, 0.034, "gold_light", "body", axis=(0, 0, 1),
              major_seg=28, minor_seg=6)

    # big lower-face cel shadow oval behind the mouth
    add_sphere("face_shadow", (0, -0.448, 0.345), (0.29, 0.05, 0.115), "amber_band", "body",
               segments=12, rings=8)

    # centered bullseye eyes: bold concentric dark/white rings
    EYE_X, EYE_Z = 0.215, 0.575
    for side in (-1, 1):
        ex = side * EYE_X
        layers = (("eye_dark", 0.146, 0.055, 0.156, -0.360),
                  ("white", 0.122, 0.050, 0.131, -0.392),
                  ("eye_dark", 0.091, 0.045, 0.098, -0.420),
                  ("white", 0.055, 0.038, 0.059, -0.443),
                  ("eye_dark", 0.027, 0.030, 0.029, -0.465))
        for mat, rx, ry, rz, ey in layers:
            add_sphere("eye_ring", (ex, ey, EYE_Z), (rx, ry, rz), mat, "body", segments=12, rings=8)
        add_sphere("eye_glint", (ex - 0.042, -0.482, EYE_Z + 0.042), (0.021, 0.014, 0.023), "white_glow",
                   "body", segments=8, rings=5)

    # wide curved dark-brown mouth band (relaxed smile arc)
    mouth_spec = [(-0.275, 0.385, 0.024), (-0.19, 0.355, 0.034), (-0.08, 0.342, 0.040),
                  (0.08, 0.342, 0.040), (0.19, 0.355, 0.034), (0.275, 0.385, 0.024)]
    mpts = [(x, dome_y(x, z) - 0.015, z) for x, z, _ in mouth_spec]
    mrad = [r for _, _, r in mouth_spec]
    add_arc("mouth", mpts, mrad, "mouth_brown", "body", segments=10)
    add_sphere("mouth_tip_L", mpts[0], (0.026, 0.032, 0.026), "mouth_brown", "body", segments=8, rings=5)
    add_sphere("mouth_tip_R", mpts[-1], (0.026, 0.032, 0.026), "mouth_brown", "body", segments=8, rings=5)
    # three sharp white triangular teeth hanging under the mouth
    for xc in (-0.105, 0.0, 0.105):
        ty = dome_y(xc, 0.30) - 0.05
        add_prism("tooth", [(xc - 0.052, 0.348), (xc + 0.052, 0.348), (xc, 0.252)], 0.055,
                  "white", "body", y=ty, bevel=0.006)

    # liquid-gold specular arcs across the upper-left forehead (smooth tapering tubes)
    arc1 = [(-0.405, 0.552), (-0.378, 0.60), (-0.338, 0.645), (-0.286, 0.686), (-0.224, 0.717),
            (-0.158, 0.740)]
    add_arc("spec_arc", [(x, dome_y(x, z) - 0.008, z) for x, z in arc1],
            [0.010, 0.022, 0.030, 0.032, 0.026, 0.012], "gold_bright", "body", segments=10)
    arc2 = [(-0.352, 0.59), (-0.325, 0.63), (-0.288, 0.666), (-0.243, 0.696), (-0.196, 0.716)]
    add_arc("spec_arc_hi", [(x, dome_y(x, z) - 0.026, z) for x, z in arc2],
            [0.006, 0.012, 0.016, 0.014, 0.007], "white", "body", segments=10)
    add_sphere("spec_oval", (-0.418, dome_y(-0.418, 0.525) - 0.006, 0.525), (0.028, 0.032, 0.056),
               "white", "body", segments=10, rings=6)
    add_sphere("spec_dot", (-0.372, dome_y(-0.372, 0.586) - 0.014, 0.586), (0.018, 0.022, 0.026),
               "white", "body", segments=8, rings=5)

    # floating golden-white bubble rings beside the right eye (+ two small ones on the left)
    for bx, by, bz, bmaj, bmin, bmat in (
            (0.49, -0.31, 0.565, 0.046, 0.015, "gold_bright"),
            (0.565, -0.27, 0.69, 0.029, 0.011, "white"),
            (-0.565, -0.23, 0.71, 0.026, 0.010, "white"),
            (-0.50, -0.25, 0.835, 0.020, 0.009, "gold_bright")):
        add_torus("bubble_ring", (bx, by, bz), bmaj, bmin, bmat, "body", axis=(0, 1, 0),
                  major_seg=12, minor_seg=5)

    # bold 3-point golden crown: open ring band + three pointed peaks, red/purple jewels
    add_torus("crown_band", (0, 0, 0.822), 0.188, 0.046, "gold", "crown", axis=(0, 0, 1),
              major_seg=20, minor_seg=6)
    add_torus("crown_rim", (0, 0, 0.860), 0.194, 0.019, "gold_light", "crown", axis=(0, 0, 1),
              major_seg=20, minor_seg=5)
    add_torus("crown_base", (0, 0, 0.790), 0.196, 0.020, "gold_dark", "crown", axis=(0, 0, 1),
              major_seg=20, minor_seg=5)
    for ang, gem in ((0.0, "crimson"), (120.0, "purple"), (240.0, "purple")):
        peak = add_prism("crown_peak", [(-0.085, 0.848), (0.085, 0.848), (0.0, 1.035)], 0.060,
                         "gold_light", "crown", y=-0.196)
        peak.rotation_euler[2] = math.radians(ang)
        a = math.radians(ang - 90.0)
        gx, gy = math.cos(a) * 0.236, math.sin(a) * 0.236
        add_sphere("peak_jewel", (gx, gy, 0.888), (0.025, 0.025, 0.025), gem, "crown", segments=8, rings=5)
    for ang, gem in ((-60.0, "purple"), (0.0, "crimson"), (60.0, "purple"), (120.0, "crimson"),
                     (180.0, "purple"), (240.0, "crimson")):
        a = math.radians(ang - 90.0)
        add_sphere("band_jewel", (math.cos(a) * 0.244, math.sin(a) * 0.244, 0.826),
                   (0.024, 0.024, 0.024), gem, "crown", segments=8, rings=5)

    # little gold sparkles floating clearly outside the dome silhouette (inside the frame)
    for sx, sz, s in ((0.60, 0.90, 0.060), (-0.61, 0.80, 0.055), (0.64, 0.18, 0.048),
                      (-0.64, 0.24, 0.044)):
        add_prism("sparkle", star_pts(sx, sz, s, s * 0.3, 4, 90), 0.036, "gold_light", "body",
                  y=-0.06)
    return {
        "height": 1.05, "rig": "GoldSlimeRig", "mesh_names": {"Body": "GoldSlime_Body"}, "bones": bones,
        "actions": lambda rig: simple_blob_actions(["body", "top", "crown"], base_z=0.035, hop_z=0.10, lunge=0.09),
        "outline": 0.028, "zoom": 1.34, "target_tris": {"Body": 7400},
    }


def build_rat():
    """Castle Rat v2: low forward-hunched wedge silhouette, dark charcoal-slate fur with painted-cel
    highlight bands, big round disc ears with dark rims + pink bowls, thick V-shaped angry brows,
    crimson eyes, pointed snout with pink nose, buck teeth, 3 black whiskers per cheek, four
    grounded pink-toed paws, and a thick zigzag/S-curve pink tail."""
    global DETAIL
    DETAIL = 0.8
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.10), None),
        ("body", (0, 0.10, 0.34), (0, -0.16, 0.36), "root"),
        ("head", (0, -0.30, 0.46), (0, -0.66, 0.40), "body"),
        ("ear.L", (0.17, -0.34, 0.63), (0.24, -0.34, 0.80), "head"),
        ("ear.R", (-0.17, -0.34, 0.63), (-0.24, -0.34, 0.80), "head"),
        ("tail1", (0, 0.44, 0.29), (0, 0.68, 0.34), "body"),
        ("tail2", (0, 0.68, 0.34), (0, 0.98, 0.32), "tail1"),
    ]

    # ---------------- clean solid medium-grey hunched wedge body ----------------
    add_sphere("haunch", (0, 0.24, 0.36), (0.285, 0.30, 0.30), "rat_grey", "body", segments=14, rings=8)
    add_sphere("torso", (0, 0.02, 0.31), (0.255, 0.30, 0.245), "rat_grey", "body", segments=14, rings=8)
    add_sphere("chest", (0, -0.17, 0.33), (0.225, 0.22, 0.205), "rat_grey", "body", segments=14, rings=8)
    add_sphere("underbelly", (0, 0.05, 0.20), (0.225, 0.34, 0.15), "rat_fur", "body", segments=12, rings=6)

    # ---------------- head, pointed snout, pink button nose ----------------
    add_sphere("head", (0, -0.40, 0.48), (0.21, 0.23, 0.20), "rat_grey", "head", segments=14, rings=8)
    add_cyl("snout", (0, -0.52, 0.455), (0, -0.745, 0.385), 0.135, 0.048, "rat_grey", "head", segments=10)
    add_sphere("nose", (0, -0.765, 0.392), (0.052, 0.048, 0.045), "rat_pink", "head", segments=10, rings=6)
    add_sphere("nose_hl", (0.017, -0.806, 0.408), (0.018, 0.014, 0.013), "white", "head", segments=6, rings=4)

    # ---------------- big round cartoon-disc ears: dark charcoal rim + pink bowls ----------------
    for side, suf in ((1, "L"), (-1, "R")):
        tilt = side * 16
        add_sphere("ear_rim_" + suf, (side * 0.215, -0.32, 0.705), (0.165, 0.055, 0.16), "rat_ear_rim",
                   "ear." + suf, segments=14, rings=8, rot=(0, tilt, 0))
        add_sphere("ear_bowl_" + suf, (side * 0.215, -0.352, 0.705), (0.120, 0.045, 0.116), "rat_pink",
                   "ear." + suf, segments=12, rings=6, rot=(0, tilt, 0))
        add_sphere("ear_deep_" + suf, (side * 0.215, -0.372, 0.705), (0.074, 0.035, 0.072), "rat_pink_deep",
                   "ear." + suf, segments=10, rings=6, rot=(0, tilt, 0))

    # ---------------- mean face: larger round crimson eyes, bold dark brows, buck teeth ----------------
    for side in (-1, 1):
        ex = side * 0.112
        add_sphere("eye_socket", (ex, -0.552, 0.525), (0.096, 0.046, 0.092), "eye_dark", "head",
                   segments=12, rings=6)
        add_sphere("eye_glow", (ex, -0.565, 0.525), (0.080, 0.044, 0.076), "rat_red_glow", "head",
                   segments=12, rings=6)
        add_sphere("eye", (ex, -0.580, 0.525), (0.070, 0.042, 0.066), "rat_red", "head", segments=12, rings=6)
        add_sphere("pupil", (ex + side * 0.004, -0.608, 0.525), (0.024, 0.022, 0.044), "eye_dark", "head",
                   segments=8, rings=5)
        add_sphere("eye_glint", (ex - 0.024, -0.620, 0.545), (0.016, 0.011, 0.016), "white", "head",
                   segments=6, rings=4)
        # thick black V-shaped angry eyebrow, angled sharply down toward the centre
        add_box("brow", (side * 0.118, -0.556, 0.628), (0.215, 0.070, 0.068), "rat_brow", "head", bevel=0.020,
                rot=(0, -side * 32, 0))
    # dark menacing mouth line + two large square buck teeth
    mouth_pts = [(-0.118, -0.598, 0.386), (-0.058, -0.704, 0.352), (0.058, -0.704, 0.352),
                 (0.118, -0.598, 0.386)]
    add_arc("mouth_line", mouth_pts, [0.016, 0.020, 0.020, 0.016], "rat_brow", "head", segments=6)
    add_box("teeth_back", (0, -0.688, 0.312), (0.11, 0.03, 0.094), "eye_dark", "head", bevel=0.01)
    for side in (-1, 1):
        add_box("tooth", (side * 0.0275, -0.708, 0.312), (0.048, 0.034, 0.094), "white", "head", bevel=0.012)

    # ---------------- four crouched legs + small grounded pink-toed paws (bottoms at Z=0) ----------------
    for side in (-1, 1):
        for y in (-0.20, 0.27):
            add_cyl("leg", (side * 0.185, y, 0.245), (side * 0.20, y, 0.075), 0.074, 0.062, "rat_charcoal",
                    "body", segments=8)
            add_sphere("paw", (side * 0.20, y - 0.035, 0.058), (0.088, 0.115, 0.058), "rat_slate", "body",
                       segments=10, rings=6)
            for i in range(3):
                tx = side * (0.20 + (i - 1) * 0.055)
                add_sphere("toe", (tx, y - 0.135, 0.034), (0.030, 0.050, 0.032), "rat_pink", "body",
                           segments=8, rings=4)

    # ---------------- smooth thick S-curved pink tail with rounded tip (2 weighted segments) ----------------
    t1 = [(0, 0.44, 0.29), (0, 0.57, 0.345), (0, 0.70, 0.335)]
    add_curve_horn("tail1", t1, [0.076, 0.068, 0.060], ["rat_pink", "rat_pink", "rat_pink"], "tail1", segments=10)
    t2 = [(0, 0.70, 0.335), (0, 0.82, 0.325), (0, 0.94, 0.345), (0, 1.03, 0.39)]
    add_curve_horn("tail2", t2, [0.060, 0.054, 0.048, 0.038], ["rat_pink", "rat_pink", "rat_pink", "rat_pink"],
                   "tail2", segments=10)
    add_sphere("tail_joint", t2[0], (0.060, 0.060, 0.060), "rat_pink", "tail2", segments=8, rings=5)
    add_sphere("tail_tip", t2[-1], (0.042, 0.042, 0.042), "rat_pink", "tail2", segments=10, rings=5)

    return {
        "height": 0.85, "rig": "RatRig", "mesh_names": {"Body": "Rat_Body"}, "bones": bones,
        "actions": rat_actions, "outline": 0.024, "zoom": 1.85, "target_tris": {"Body": 5500},
    }


def rat_actions(rig, extra_boss=False):
    B = ["body", "head", "ear.L", "ear.R", "tail1", "tail2"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"body": {"loc": (0, 0, 0.025)}, "head": {"rot": (6, 0, 0)}, "ear.L": {"rot": (0, 0, 10)},
              "ear.R": {"rot": (0, 0, -10)}, "tail1": {"rot": (0, 0, 14)}, "tail2": {"rot": (0, 0, 10)}}),
        (25, {"head": {"rot": (0, 0, 4)}}),
        (37, {"body": {"loc": (0, 0, 0.025)}, "head": {"rot": (6, 0, 0)}, "ear.L": {"rot": (0, 0, -8)},
              "ear.R": {"rot": (0, 0, 8)}, "tail1": {"rot": (0, 0, -14)}, "tail2": {"rot": (0, 0, -10)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "head": {"rot": (-6, 0, 0)},
              "tail1": {"rot": (0, 0, 18)}, "tail2": {"rot": (0, 0, 16)}}),
        (7,  {"body": {"loc": (0, 0, 0.06), "rot": (2, 0, 0)}, "head": {"rot": (4, 0, 0)},
              "tail1": {"rot": (-8, 0, 0)}, "tail2": {"rot": (-6, 0, 0)}}),
        (13, {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "head": {"rot": (-6, 0, 0)},
              "tail1": {"rot": (0, 0, -18)}, "tail2": {"rot": (0, 0, -16)}}),
        (19, {"body": {"loc": (0, 0, 0.06), "rot": (2, 0, 0)}, "head": {"rot": (4, 0, 0)},
              "tail1": {"rot": (8, 0, 0)}, "tail2": {"rot": (6, 0, 0)}}),
        (25, {"body": {"loc": (0, 0, 0.0), "rot": (6, 0, 0)}, "head": {"rot": (-6, 0, 0)},
              "tail1": {"rot": (0, 0, 18)}, "tail2": {"rot": (0, 0, 16)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-12, 0, 0)}, "head": {"rot": (-18, 0, 0)}, "ear.L": {"rot": (0, 0, 14)},
              "ear.R": {"rot": (0, 0, -14)}}),
        (5,  {"body": {"rot": (16, 0, 0), "loc": (0, -0.10, 0.03)}, "head": {"rot": (28, 0, 0)}}),
        (7,  {"body": {"rot": (8, 0, 0), "loc": (0, -0.04, 0.02)}, "head": {"rot": (12, 0, 0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-18, 0, 0), "loc": (0, 0.05, 0.0)}, "head": {"rot": (-16, 0, 0)},
              "ear.L": {"rot": (0, 0, -22)}, "ear.R": {"rot": (0, 0, 22)}}),
        (5,  {"body": {"rot": (-9, 0, 0)}, "head": {"rot": (-8, 0, 0)}}),
        (9,  {}),
    ])
    return actions


def build_food_scrap():
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.10), None),
        ("meat", (0, 0, 0.50), (0, 0, 0.86), "root"),
        ("wing.L", (0.26, 0, 0.74), (0.52, 0, 0.86), "meat"),
        ("wing.R", (-0.26, 0, 0.74), (-0.52, 0, 0.86), "meat"),
        ("bone", (0, 0, 0.42), (0, 0, 0.18), "root"),
    ]
    # crispy roast drumstick body
    add_sphere("meat", (0, 0, 0.70), (0.30, 0.26, 0.30), "turkey", "meat", segments=16, rings=10)
    add_sphere("meat_under", (0, 0.02, 0.58), (0.26, 0.22, 0.20), "turkey_dark", "meat", segments=12, rings=8)
    add_sphere("glaze", (-0.12, -0.18, 0.86), (0.11, 0.06, 0.07), "gold_light", "meat", segments=10, rings=5)
    for x, y, z, r in ((0.16, -0.16, 0.62, 0.035), (-0.20, -0.12, 0.72, 0.03), (0.08, -0.22, 0.80, 0.028),
                       (0.22, -0.08, 0.78, 0.03)):
        add_sphere("crisp", (x, y, z), (r, r, r), "gold_light", "meat", segments=7, rings=4)
    # bone handle + knobs
    add_cyl("bone_shaft", (0, 0, 0.46), (0, 0.03, 0.22), 0.065, 0.055, "white", "bone", segments=10)
    add_sphere("bone_knob_l", (-0.06, 0.04, 0.18), (0.065, 0.065, 0.06), "white", "bone", segments=10, rings=6)
    add_sphere("bone_knob_r", (0.06, 0.04, 0.18), (0.065, 0.065, 0.06), "white", "bone", segments=10, rings=6)
    add_sphere("bone_tip", (0, 0.045, 0.15), (0.05, 0.05, 0.045), "white", "bone", segments=10, rings=6)
    # tiny feathery angel wings
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("wing_base_" + suf, (side * 0.36, 0.02, 0.78), (0.15, 0.065, 0.10), "wing_feather", "wing." + suf,
                   segments=12, rings=6, rot=(0, 0, side * -24))
        add_sphere("wing_mid_" + suf, (side * 0.50, 0.035, 0.86), (0.13, 0.05, 0.075), "wing_cream", "wing." + suf,
                   segments=12, rings=6, rot=(0, 0, side * -38))
        add_sphere("wing_tip_" + suf, (side * 0.60, 0.045, 0.92), (0.09, 0.04, 0.055), "wing_cream", "wing." + suf,
                   segments=10, rings=5, rot=(0, 0, side * -48))
    # angry little face
    for side in (-1, 1):
        add_sphere("eye", (side * 0.10, -0.235, 0.76), (0.055, 0.03, 0.05), "eye_dark", "meat", segments=10, rings=6)
        add_sphere("pupil", (side * 0.095, -0.26, 0.76), (0.03, 0.02, 0.028), "rat_red", "meat", segments=8, rings=5)
        add_box("brow", (side * 0.105, -0.23, 0.825), (0.13, 0.035, 0.04), "turkey_dark", "meat", bevel=0.014,
                rot=(0, 0, side * 24))
        add_cone("fang", (side * 0.065, -0.265, 0.625), (side * 0.065, -0.28, 0.565), 0.032, "white", "meat",
                 segments=6)
    add_box("mouth", (0, -0.245, 0.60), (0.19, 0.04, 0.055), "eye_dark", "meat", bevel=0.02)
    add_box("tooth_top", (0, -0.258, 0.625), (0.10, 0.025, 0.025), "white", "meat", bevel=0.008)
    # motion sparkles
    for x, y, z, r in ((0.40, -0.10, 0.56, 0.035), (-0.42, -0.08, 0.62, 0.03), (0.28, -0.16, 0.40, 0.025),
                       (-0.26, -0.14, 0.42, 0.025)):
        add_sphere("sparkle", (x, y, z), (r, r, r), "gold_light", "meat", segments=6, rings=4)
    return {
        "height": 1.05, "rig": "FoodScrapRig", "mesh_names": {"Body": "FoodScrap_Body"}, "bones": bones,
        "actions": food_scrap_actions, "outline": 0.024, "zoom": 1.75,
    }


def food_scrap_actions(rig, extra_boss=False):
    B = ["meat", "wing.L", "wing.R", "bone"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"meat": {"loc": (0, 0, 0.04)}, "wing.L": {"rot": (0, 0, 24)}, "wing.R": {"rot": (0, 0, -24)},
              "bone": {"rot": (0, 0, 8)}}),
        (25, {"meat": {"loc": (0, 0, 0.0)}}),
        (37, {"meat": {"loc": (0, 0, 0.04)}, "wing.L": {"rot": (0, 0, -20)}, "wing.R": {"rot": (0, 0, 20)},
              "bone": {"rot": (0, 0, -8)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"meat": {"loc": (0, 0, 0.0), "rot": (8, 0, 0)}, "wing.L": {"rot": (0, 0, 30)},
              "wing.R": {"rot": (0, 0, -30)}, "bone": {"rot": (10, 0, 0)}}),
        (7,  {"meat": {"loc": (0, 0, 0.08), "rot": (4, 0, 0)}, "wing.L": {"rot": (0, 0, -32)},
              "wing.R": {"rot": (0, 0, 32)}, "bone": {"rot": (-8, 0, 0)}}),
        (13, {"meat": {"loc": (0, 0, 0.0), "rot": (8, 0, 0)}, "wing.L": {"rot": (0, 0, 30)},
              "wing.R": {"rot": (0, 0, -30)}, "bone": {"rot": (10, 0, 0)}}),
        (19, {"meat": {"loc": (0, 0, 0.08), "rot": (4, 0, 0)}, "wing.L": {"rot": (0, 0, -32)},
              "wing.R": {"rot": (0, 0, 32)}, "bone": {"rot": (-8, 0, 0)}}),
        (25, {"meat": {"loc": (0, 0, 0.0), "rot": (8, 0, 0)}, "wing.L": {"rot": (0, 0, 30)},
              "wing.R": {"rot": (0, 0, -30)}, "bone": {"rot": (10, 0, 0)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"meat": {"rot": (-20, 0, 0), "loc": (0, 0.05, 0.02)}, "wing.L": {"rot": (0, 0, 40)},
              "wing.R": {"rot": (0, 0, -40)}, "bone": {"rot": (-18, 0, 0)}}),
        (5,  {"meat": {"rot": (28, 0, 0), "loc": (0, -0.16, -0.02)}, "wing.L": {"rot": (0, 0, -26)},
              "wing.R": {"rot": (0, 0, 26)}, "bone": {"rot": (22, 0, 0)}}),
        (7,  {"meat": {"rot": (12, 0, 0), "loc": (0, -0.06, 0.0)}, "bone": {"rot": (10, 0, 0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"meat": {"rot": (-24, 0, 0), "loc": (0, 0.09, 0.03)}, "wing.L": {"rot": (0, 0, 48)},
              "wing.R": {"rot": (0, 0, -48)}, "bone": {"rot": (-20, 0, 0)}}),
        (5,  {"meat": {"rot": (-10, 0, 0)}, "wing.L": {"rot": (0, 0, 22)}, "wing.R": {"rot": (0, 0, -22)}}),
        (9,  {}),
    ])
    return actions


def build_cursed_book():
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.12), None),
        ("book", (0, 0, 0.42), (0, 0, 0.94), "root"),
        ("page.L", (0.18, 0.0, 0.80), (0.52, 0.04, 0.92), "book"),
        ("page.R", (-0.18, 0.0, 0.80), (-0.52, 0.04, 0.92), "book"),
        ("tongue", (0, -0.06, 0.54), (0, -0.12, 0.34), "book"),
    ]
    # covers (open V, facing -Y) + spine + gold corners
    for side in (1, -1):
        add_box("cover", (side * 0.18, 0.06, 0.70), (0.34, 0.075, 0.64), "purple_dark", "book", bevel=0.04,
                rot=(0, side * -10, side * -6))
        add_box("cover_trim", (side * 0.18, 0.015, 0.70), (0.28, 0.03, 0.56), "purple", "book", bevel=0.03,
                rot=(0, side * -10, side * -6))
        # cream page block on the inner face
        add_box("pages", (side * 0.18, -0.035, 0.70), (0.29, 0.035, 0.55), "page_cream", "book", bevel=0.025,
                rot=(0, side * -10, side * -6))
        add_box("page_edge", (side * 0.18, -0.02, 0.70), (0.31, 0.02, 0.58), "white", "book", bevel=0.02,
                rot=(0, side * -10, side * -6))
        for k in range(3):
            add_box("page_line", (side * 0.18, -0.06 - k * 0.012, 0.60 + k * 0.10), (0.24, 0.012, 0.018),
                    "book_eye_light", "book", bevel=0.005, rot=(0, side * -10, side * -6))
        for zz in (0.42, 0.97):
            add_sphere("corner_gold", (side * 0.33, 0.02, zz), (0.055, 0.06, 0.055), "gold", "book", segments=8,
                       rings=5)
    add_box("spine", (0, 0.075, 0.70), (0.11, 0.14, 0.66), "purple_deep", "book", bevel=0.035)
    add_box("spine_band", (0, 0.095, 0.70), (0.04, 0.03, 0.58), "gold", "book", bevel=0.012)
    # page wings (animated)
    for side, suf in ((1, "L"), (-1, "R")):
        add_box("wing_page_" + suf, (side * 0.46, 0.02, 0.82), (0.30, 0.04, 0.38), "page_cream", "page." + suf,
                bevel=0.025, rot=(0, side * -18, side * 22))
        add_box("wing_page2_" + suf, (side * 0.56, 0.04, 0.94), (0.22, 0.035, 0.24), "white", "page." + suf,
                bevel=0.02, rot=(0, side * -24, side * 30))
        for k in range(2):
            add_box("wing_line_" + suf, (side * (0.42 + k * 0.10), -0.005, 0.84), (0.16, 0.02, 0.016), "purple",
                    "page." + suf, bevel=0.005, rot=(0, side * -18, side * 22))
    # glowing runes floating on the pages
    for x, z, mat in ((0.12, 0.86, "purple_light"), (-0.14, 0.64, "gold_light"), (0.16, 0.58, "gold_light"),
                      (-0.10, 0.90, "purple_light")):
        add_box("rune", (x, -0.075, z), (0.05, 0.015, 0.06), mat, "book", bevel=0.008, rot=(0, 0, 18))
    # angry magenta eyes
    for side in (-1, 1):
        add_sphere("eye", (side * 0.12, -0.075, 0.80), (0.06, 0.03, 0.07), "book_eye", "book", segments=10, rings=6,
                   rot=(0, 0, side * 14))
        add_sphere("eye_core", (side * 0.115, -0.098, 0.80), (0.028, 0.015, 0.04), "book_eye_light", "book",
                   segments=8, rings=5, rot=(0, 0, side * 14))
        add_box("brow", (side * 0.125, -0.07, 0.885), (0.15, 0.03, 0.035), "purple_deep", "book", bevel=0.012,
                rot=(0, 0, side * 24))
    # fanged mouth across the spine
    add_box("mouth", (0, -0.07, 0.62), (0.17, 0.05, 0.11), "eye_dark", "book", bevel=0.025)
    for side in (-1, 1):
        add_cone("fang_top", (side * 0.045, -0.095, 0.672), (side * 0.045, -0.105, 0.585), 0.028, "white", "book",
                 segments=6)
        add_cone("fang_bot", (side * 0.05, -0.095, 0.565), (side * 0.05, -0.105, 0.64), 0.024, "white", "book",
                 segments=6)
    # red bookmark tongue
    add_box("bookmark", (0, -0.13, 0.42), (0.075, 0.025, 0.24), "crimson", "tongue", bevel=0.015, rot=(8, 0, 0))
    add_box("bookmark_tip", (0, -0.155, 0.30), (0.09, 0.03, 0.06), "crimson_dark", "tongue", bevel=0.015,
            rot=(8, 0, 0))
    # hovering loose pages + sparks
    for x, y, z, rz, rx in ((0.50, -0.02, 0.52, 16, 8), (-0.48, 0.0, 0.48, -14, -8), (0.30, 0.12, 1.06, 18, 12),
                            (-0.30, 0.10, 1.04, -20, -10)):
        add_box("float_page", (x, y, z), (0.17, 0.02, 0.21), "page_cream", "book", bevel=0.012, rot=(rx, 0, rz))
    for x, y, z, r in ((0.42, -0.08, 1.00, 0.028), (-0.40, -0.06, 1.02, 0.024), (0.0, 0.10, 1.12, 0.03),
                       (-0.34, -0.10, 0.58, 0.026), (0.36, 0.08, 0.42, 0.024)):
        add_sphere("spark", (x, y, z), (r, r, r), "purple_light", "book", segments=6, rings=4)
    return {
        "height": 1.25, "rig": "CursedBookRig", "mesh_names": {"Body": "CursedBook_Body"}, "bones": bones,
        "actions": cursed_book_actions, "outline": 0.024, "zoom": 1.45,
    }


def cursed_book_actions(rig, extra_boss=False):
    B = ["book", "page.L", "page.R", "tongue"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"book": {"loc": (0, 0, 0.05)}, "page.L": {"rot": (0, 0, 8)}, "page.R": {"rot": (0, 0, -8)},
              "tongue": {"rot": (10, 0, 4)}}),
        (25, {"book": {"loc": (0, 0, 0.01)}, "tongue": {"rot": (0, 0, 0)}}),
        (37, {"book": {"loc": (0, 0, 0.05)}, "page.L": {"rot": (0, 0, -6)}, "page.R": {"rot": (0, 0, 6)},
              "tongue": {"rot": (8, 0, -4)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"book": {"loc": (0, 0, 0.0), "rot": (7, 0, 0)}, "page.L": {"rot": (0, 0, 14)},
              "page.R": {"rot": (0, 0, -14)}, "tongue": {"rot": (18, 0, 8)}}),
        (7,  {"book": {"loc": (0, 0, 0.07), "rot": (3, 0, 0)}, "page.L": {"rot": (0, 0, -12)},
              "page.R": {"rot": (0, 0, 12)}, "tongue": {"rot": (-10, 0, 0)}}),
        (13, {"book": {"loc": (0, 0, 0.0), "rot": (7, 0, 0)}, "page.L": {"rot": (0, 0, 14)},
              "page.R": {"rot": (0, 0, -14)}, "tongue": {"rot": (18, 0, -8)}}),
        (19, {"book": {"loc": (0, 0, 0.07), "rot": (3, 0, 0)}, "page.L": {"rot": (0, 0, -12)},
              "page.R": {"rot": (0, 0, 12)}, "tongue": {"rot": (-10, 0, 0)}}),
        (25, {"book": {"loc": (0, 0, 0.0), "rot": (7, 0, 0)}, "page.L": {"rot": (0, 0, 14)},
              "page.R": {"rot": (0, 0, -14)}, "tongue": {"rot": (18, 0, 8)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"book": {"rot": (-14, 0, 0), "loc": (0, 0.05, 0.04)}, "page.L": {"rot": (0, 0, 34)},
              "page.R": {"rot": (0, 0, -34)}, "tongue": {"rot": (-18, 0, 0)}}),
        (5,  {"book": {"rot": (24, 0, 0), "loc": (0, -0.13, 0.0)}, "page.L": {"rot": (0, 0, -30)},
              "page.R": {"rot": (0, 0, 30)}, "tongue": {"rot": (34, 0, 0)}}),
        (7,  {"book": {"rot": (10, 0, 0), "loc": (0, -0.05, 0.02)}, "page.L": {"rot": (0, 0, -10)},
              "page.R": {"rot": (0, 0, 10)}, "tongue": {"rot": (12, 0, 0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"book": {"rot": (-20, 0, 0), "loc": (0, 0.07, 0.05)}, "page.L": {"rot": (0, 0, 40)},
              "page.R": {"rot": (0, 0, -40)}, "tongue": {"rot": (-24, 0, 0)}}),
        (5,  {"book": {"rot": (-10, 0, 0), "loc": (0, 0.02, 0.03)}, "page.L": {"rot": (0, 0, 18)},
              "page.R": {"rot": (0, 0, -18)}}),
        (9,  {}),
    ])
    return actions


def build_dust_wraith():
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.12), None),
        ("body", (0, 0, 0.42), (0, 0, 1.04), "root"),
        ("hood", (0, 0, 1.04), (0, 0, 1.46), "body"),
        ("arm.L", (0.27, 0, 1.0), (0.44, -0.08, 0.80), "body"),
        ("arm.R", (-0.27, 0, 1.0), (-0.42, -0.06, 0.80), "body"),
        ("tail", (0, 0.02, 0.56), (0, 0.05, 0.20), "body"),
    ]
    # indigo hooded shroud
    add_sphere("torso", (0, 0, 0.86), (0.32, 0.26, 0.36), "dust_indigo", "body", segments=14, rings=8)
    add_sphere("chest_fold", (0, -0.16, 0.92), (0.22, 0.12, 0.24), "dust_dark", "body", segments=12, rings=6)
    add_sphere("hood", (0, -0.02, 1.28), (0.27, 0.25, 0.28), "dust_indigo", "hood", segments=14, rings=8)
    add_sphere("hood_top", (0, 0.02, 1.42), (0.20, 0.19, 0.16), "dust_dark", "hood", segments=12, rings=6)
    add_sphere("hood_shadow", (0, -0.205, 1.27), (0.17, 0.085, 0.17), "dust_deep", "hood", segments=12, rings=8)
    # glowing cyan eyes in the dark hood
    for side in (-1, 1):
        add_sphere("eye_glow", (side * 0.07, -0.255, 1.28), (0.048, 0.03, 0.05), "cyan", "hood", segments=10, rings=6)
        add_sphere("eye_core", (side * 0.07, -0.275, 1.28), (0.024, 0.015, 0.026), "cyan_light", "hood", segments=8,
                   rings=5)
    # tattered wavy hem (cone strips around the base)
    for i in range(8):
        ang = i * (2.0 * math.pi / 8.0) + 0.2
        rr = 0.24 + (i % 2) * 0.03
        x = math.cos(ang) * rr
        y = math.sin(ang) * rr * 0.8
        drop = 0.16 + (i % 3) * 0.08
        add_cone("hem_strip", (x, y, 0.56), (x * 1.12, y * 1.10, 0.56 - drop), 0.105, "dust_indigo" if i % 2 else "dust_dark",
                 "tail", segments=7)
    add_cone("tail_core", (0, 0.02, 0.58), (0.02, 0.06, 0.22), 0.26, "dust_dark", "tail", segments=12)
    add_sphere("tail_wisp", (0.03, 0.06, 0.20), (0.08, 0.07, 0.07), "dust_light", "tail", segments=8, rings=5)
    # sleeves + dusty hands
    for side, suf in ((1, "L"), (-1, "R")):
        add_cone("sleeve_" + suf, (side * 0.26, 0, 1.00), (side * 0.43, -0.08, 0.80), 0.12, "dust_indigo",
                 "arm." + suf, segments=9)
        add_sphere("hand_" + suf, (side * 0.45, -0.10, 0.77), (0.07, 0.06, 0.07), "dust_pale", "arm." + suf,
                   segments=9, rings=6)
        for k in range(3):
            add_sphere("finger_" + suf, (side * (0.47 + k * 0.01), -0.14 + k * 0.03, 0.72), (0.025, 0.025, 0.04),
                       "dust_pale", "arm." + suf, segments=6, rings=4)
    # overdue library slip in the left hand (+X)
    add_box("slip", (0.47, -0.155, 0.76), (0.17, 0.025, 0.21), "page_cream", "arm.L", bevel=0.012, rot=(0, 0, -10))
    for k in range(3):
        add_box("slip_line", (0.47, -0.172, 0.80 - k * 0.045), (0.11, 0.012, 0.018), "dust_indigo", "arm.L",
                bevel=0.004, rot=(0, 0, -10))
    add_box("slip_stamp", (0.505, -0.175, 0.715), (0.06, 0.015, 0.05), "crimson", "arm.L", bevel=0.01, rot=(0, 0, -10))
    # drifting motes + dusty wisps
    for x, y, z, r in ((0.24, -0.14, 1.10, 0.03), (-0.28, -0.10, 0.98, 0.025), (0.34, 0.05, 0.66, 0.03),
                       (-0.34, 0.06, 0.60, 0.028), (0.10, 0.18, 1.36, 0.025), (-0.16, 0.16, 0.52, 0.026),
                       (0.0, -0.24, 0.62, 0.022)):
        add_sphere("mote", (x, y, z), (r, r, r), "dust_pale", "body", segments=6, rings=4)
    return {
        "height": 1.55, "rig": "DustWraithRig", "mesh_names": {"Body": "DustWraith_Body"}, "bones": bones,
        "actions": dust_wraith_actions, "outline": 0.024, "zoom": 1.4,
    }


def dust_wraith_actions(rig, extra_boss=False):
    B = ["body", "hood", "arm.L", "arm.R", "tail"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"body": {"loc": (0, 0, 0.06)}, "hood": {"rot": (4, 0, 0)}, "arm.L": {"rot": (0, 0, 6)},
              "arm.R": {"rot": (0, 0, -6)}, "tail": {"rot": (0, 8, 0)}}),
        (25, {"body": {"loc": (0, 0, 0.0)}}),
        (37, {"body": {"loc": (0, 0, 0.06)}, "hood": {"rot": (-4, 0, 0)}, "arm.L": {"rot": (0, 0, -5)},
              "arm.R": {"rot": (0, 0, 5)}, "tail": {"rot": (0, -8, 0)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"body": {"loc": (0, 0, 0.0), "rot": (9, 0, 0)}, "hood": {"rot": (4, 0, 0)}, "tail": {"rot": (-12, 8, 0)},
              "arm.L": {"rot": (0, 0, 10)}, "arm.R": {"rot": (0, 0, -10)}}),
        (7,  {"body": {"loc": (0, 0, 0.08), "rot": (5, 0, 0)}, "tail": {"rot": (-18, -6, 0)},
              "arm.L": {"rot": (0, 0, -10)}, "arm.R": {"rot": (0, 0, 10)}}),
        (13, {"body": {"loc": (0, 0, 0.0), "rot": (9, 0, 0)}, "hood": {"rot": (4, 0, 0)}, "tail": {"rot": (-12, 8, 0)},
              "arm.L": {"rot": (0, 0, 10)}, "arm.R": {"rot": (0, 0, -10)}}),
        (19, {"body": {"loc": (0, 0, 0.08), "rot": (5, 0, 0)}, "tail": {"rot": (-18, -6, 0)},
              "arm.L": {"rot": (0, 0, -10)}, "arm.R": {"rot": (0, 0, 10)}}),
        (25, {"body": {"loc": (0, 0, 0.0), "rot": (9, 0, 0)}, "hood": {"rot": (4, 0, 0)}, "tail": {"rot": (-12, 8, 0)},
              "arm.L": {"rot": (0, 0, 10)}, "arm.R": {"rot": (0, 0, -10)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-14, 0, 0), "loc": (0, 0.05, 0.04)}, "arm.L": {"rot": (-40, 0, 14)},
              "arm.R": {"rot": (-40, 0, -14)}, "tail": {"rot": (14, 0, 0)}}),
        (5,  {"body": {"rot": (24, 0, 0), "loc": (0, -0.14, 0.02)}, "hood": {"rot": (10, 0, 0)},
              "arm.L": {"rot": (58, 0, -12)}, "arm.R": {"rot": (58, 0, 12)}, "tail": {"rot": (-24, 0, 0)}}),
        (7,  {"body": {"rot": (10, 0, 0), "loc": (0, -0.05, 0.02)}, "arm.L": {"rot": (20, 0, 0)},
              "arm.R": {"rot": (20, 0, 0)}, "tail": {"rot": (-8, 0, 0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-22, 0, 0), "loc": (0, 0.06, 0.05)}, "hood": {"rot": (-14, 0, 0)},
              "arm.L": {"rot": (-30, 0, 26)}, "arm.R": {"rot": (-30, 0, -26)}, "tail": {"rot": (20, 0, 0)}}),
        (5,  {"body": {"rot": (-10, 0, 0)}, "hood": {"rot": (-6, 0, 0)}, "arm.L": {"rot": (-12, 0, 12)},
              "arm.R": {"rot": (-12, 0, -12)}}),
        (9,  {}),
    ])
    return actions


def build_spike_imp():
    s = 1.35 / 1.55
    def v(x, y, z):
        return (x * s, y * s, z * s)
    add_box("chest", v(0, 0, 1.05), (0.42 * s, 0.28 * s, 0.38 * s), "imp_orange", "spine", bevel=0.07 * s)
    # mechanic overalls bib + straps + pocket
    add_box("bib", v(0, -0.145, 1.02), (0.28 * s, 0.03 * s, 0.30 * s), "denim", "spine", bevel=0.02 * s)
    add_box("bib_pocket", v(0, -0.168, 0.98), (0.14 * s, 0.02 * s, 0.11 * s), "denim_dark", "spine", bevel=0.015 * s)
    for side in (-1, 1):
        add_box("strap", v(side * 0.12, -0.10, 1.23), (0.05 * s, 0.05 * s, 0.18 * s), "denim", "spine",
                bevel=0.015 * s, rot=(0, side * -10, 0))
        add_sphere("button", v(side * 0.11, -0.17, 1.15), (0.026 * s, 0.018 * s, 0.026 * s), "gold", "spine",
                   segments=8, rings=5)
    # limbs (orange imp body, overall legs, hooves)
    add_sphere("belly", v(0, -0.01, 0.86), (0.21 * s, 0.17 * s, 0.16 * s), "imp_orange", "spine", segments=12, rings=8)
    add_box("shorts", v(0, 0, 0.72), (0.34 * s, 0.24 * s, 0.18 * s), "denim", "hips", bevel=0.04 * s)
    add_box("belt", v(0, 0, 0.82), (0.37 * s, 0.26 * s, 0.07 * s), "leather", "hips", bevel=0.025 * s)
    add_box("buckle", v(0, -0.14, 0.82), (0.09 * s, 0.04 * s, 0.075 * s), "gold", "hips", bevel=0.02 * s)
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("shoulder_" + suf, v(side * 0.25, 0, 1.15), (0.085 * s, 0.085 * s, 0.085 * s), "imp_orange",
                   "upper_arm." + suf, segments=10, rings=6)
        add_cyl("upper_arm_" + suf, v(side * 0.26, 0, 1.14), v(side * 0.40, 0, 0.94), 0.06 * s, 0.052 * s,
                "imp_orange", "upper_arm." + suf, segments=9)
        add_sphere("elbow_" + suf, v(side * 0.40, 0, 0.94), (0.055 * s, 0.055 * s, 0.055 * s), "imp_orange_dark",
                   "forearm." + suf, segments=8, rings=6)
        add_cyl("forearm_" + suf, v(side * 0.40, 0, 0.94), v(side * 0.40, 0, 0.70), 0.052 * s, 0.048 * s,
                "imp_orange", "forearm." + suf, segments=9)
        add_sphere("hand_" + suf, v(side * 0.40, -0.01, 0.64), (0.07 * s, 0.06 * s, 0.07 * s), "imp_orange_dark",
                   "forearm." + suf, segments=9, rings=6)
        add_cyl("thigh_" + suf, v(side * 0.11, 0, 0.72), v(side * 0.11, 0, 0.40), 0.075 * s, 0.062 * s, "denim_dark",
                "thigh." + suf, segments=9)
        add_sphere("knee_" + suf, v(side * 0.11, -0.01, 0.40), (0.065 * s, 0.065 * s, 0.065 * s), "leather",
                   "shin." + suf, segments=8, rings=6)
        add_cyl("shin_" + suf, v(side * 0.11, 0, 0.40), v(side * 0.11, 0, 0.10), 0.058 * s, 0.05 * s, "denim_dark",
                "shin." + suf, segments=9)
        add_box("hoof_" + suf, v(side * 0.11, -0.05, 0.06), (0.16 * s, 0.25 * s, 0.11 * s), "hoof", "shin." + suf,
                bevel=0.035 * s)
        # bat wings
        add_box("wing_" + suf, v(side * 0.30, 0.20, 1.12), (0.42 * s, 0.035 * s, 0.30 * s), "purple_dark", "spine",
                bevel=0.04 * s, rot=(0, side * 22, side * 14))
        add_box("wing_tip_" + suf, v(side * 0.46, 0.20, 1.30), (0.24 * s, 0.03 * s, 0.16 * s), "purple_deep", "spine",
                bevel=0.03 * s, rot=(0, side * 40, side * 14))
        # ears + horns
        add_cone("ear_" + suf, v(side * 0.16, 0, 1.38), v(side * 0.34, 0.01, 1.52), 0.06 * s, "imp_orange", "head",
                 segments=8)
        add_cone("horn_" + suf, v(side * 0.085, 0.0, 1.48), v(side * 0.16, 0.03, 1.60), 0.05 * s, "cream", "head",
                 segments=8)
    add_cyl("neck", v(0, 0, 1.18), v(0, 0, 1.28), 0.055 * s, 0.055 * s, "imp_orange_dark", "head", segments=8)
    add_sphere("head", v(0, -0.02, 1.37), (0.185 * s, 0.175 * s, 0.175 * s), "imp_orange", "head", segments=14, rings=8)
    add_box("jaw", v(0, -0.13, 1.28), (0.17 * s, 0.12 * s, 0.10 * s), "imp_orange", "head", bevel=0.035 * s)
    add_box("mouth", v(0, -0.19, 1.29), (0.17 * s, 0.035 * s, 0.06 * s), "eye_dark", "head", bevel=0.015 * s)
    for i in range(-2, 3):
        add_box("tooth", v(i * 0.032, -0.20, 1.30), (0.028 * s, 0.02 * s, 0.05 * s), "white", "head", bevel=0.006 * s)
    for side in (-1, 1):
        add_sphere("eye", v(side * 0.075, -0.165, 1.40), (0.045 * s, 0.028 * s, 0.04 * s), "amber", "head",
                   segments=10, rings=6)
        add_box("pupil", v(side * 0.072, -0.19, 1.40), (0.016 * s, 0.02 * s, 0.05 * s), "eye_dark", "head",
                bevel=0.004 * s)
        add_box("brow", v(side * 0.085, -0.17, 1.455), (0.10 * s, 0.035 * s, 0.035 * s), "imp_orange_dark", "head",
                bevel=0.012 * s, rot=(0, 0, side * 20))
    # tail
    add_cyl("tail1", v(0, 0.14, 0.74), v(0.05, 0.34, 0.66), 0.045 * s, 0.03 * s, "imp_orange", "hips", segments=8)
    add_cyl("tail2", v(0.05, 0.34, 0.66), v(0.13, 0.50, 0.74), 0.03 * s, 0.02 * s, "imp_orange_dark", "hips", segments=8)
    add_cone("tail_tip", v(0.13, 0.50, 0.74), v(0.18, 0.56, 0.84), 0.045 * s, "imp_orange_dark", "hips", segments=6)
    # big steel wrench in right hand (-X)
    hx = -0.40 * s
    add_cyl("wrench_shaft", (hx, -0.04 * s, 0.28 * s), (hx, -0.04 * s, 1.08 * s), 0.048 * s, 0.042 * s, "steel",
            "hand.R", group="Weapon", segments=9)
    add_box("wrench_neck", (hx, -0.04 * s, 1.10 * s), (0.16 * s, 0.11 * s, 0.10 * s), "steel_dark", "hand.R",
            group="Weapon", bevel=0.03 * s)
    for side in (-1, 1):
        add_box("wrench_jaw", (hx + side * 0.08 * s, -0.04 * s, 1.22 * s), (0.075 * s, 0.12 * s, 0.22 * s), "steel",
                "hand.R", group="Weapon", bevel=0.03 * s, rot=(0, side * -8, 0))
    add_box("wrench_grip", (hx, -0.04 * s, 0.42 * s), (0.10 * s, 0.10 * s, 0.20 * s), "leather", "hand.R",
            group="Weapon", bevel=0.025 * s)
    return {
        "height": 1.35, "rig": "SpikeImpRig",
        "mesh_names": {"Body": "SpikeImp_Body", "Weapon": "SpikeImp_Weapon"},
        "bones": humanoid_bones(s), "actions": humanoid_actions, "outline": 0.020,
    }


def build_boil_goblin():
    s = 1.5 / 1.55
    def v(x, y, z):
        return (x * s, y * s, z * s)
    # white lab coat torso + tails
    add_box("coat", v(0, 0, 1.04), (0.46 * s, 0.30 * s, 0.44 * s), "coat_white", "spine", bevel=0.06 * s)
    add_box("coat_shadow", v(0, 0.0, 0.86), (0.40 * s, 0.26 * s, 0.14 * s), "coat_shadow", "hips", bevel=0.04 * s)
    for side in (-1, 1):
        add_box("coat_tail", v(side * 0.12, 0.06, 0.72), (0.18 * s, 0.22 * s, 0.30 * s), "coat_white", "hips",
                bevel=0.04 * s, rot=(0, 0, side * 6))
        add_box("lapel", v(side * 0.10, -0.155, 1.12), (0.09 * s, 0.025 * s, 0.26 * s), "coat_shadow", "spine",
                bevel=0.015 * s, rot=(0, side * 12, 0))
        add_box("coat_button", v(side * 0.12, -0.16, 1.02), (0.035 * s, 0.02 * s, 0.035 * s), "gold_dark", "spine",
                bevel=0.01 * s)
    add_box("shirt", v(0, -0.155, 1.12), (0.15 * s, 0.03 * s, 0.30 * s), "white", "spine", bevel=0.015 * s)
    add_box("tie_knot", v(0, -0.18, 1.18), (0.065 * s, 0.03 * s, 0.06 * s), "tie_green", "spine", bevel=0.015 * s)
    add_box("tie", v(0, -0.18, 1.04), (0.055 * s, 0.025 * s, 0.22 * s), "tie_green", "spine", bevel=0.012 * s)
    add_box("belt", v(0, 0, 0.83), (0.42 * s, 0.28 * s, 0.07 * s), "leather", "hips", bevel=0.025 * s)
    add_box("buckle", v(0, -0.15, 0.83), (0.09 * s, 0.035 * s, 0.07 * s), "brass", "hips", bevel=0.015 * s)
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("shoulder_" + suf, v(side * 0.26, 0, 1.15), (0.10 * s, 0.10 * s, 0.095 * s), "coat_white",
                   "upper_arm." + suf, segments=10, rings=6)
        add_cyl("upper_arm_" + suf, v(side * 0.27, 0, 1.13), v(side * 0.40, 0, 0.94), 0.075 * s, 0.064 * s,
                "coat_white", "upper_arm." + suf, segments=9)
        add_sphere("elbow_" + suf, v(side * 0.40, 0, 0.94), (0.064 * s, 0.064 * s, 0.064 * s), "coat_shadow",
                   "forearm." + suf, segments=8, rings=6)
        add_cyl("forearm_" + suf, v(side * 0.40, 0, 0.94), v(side * 0.40, 0, 0.72), 0.064 * s, 0.058 * s,
                "coat_white", "forearm." + suf, segments=9)
        add_sphere("cuff_" + suf, v(side * 0.40, 0, 0.74), (0.068 * s, 0.068 * s, 0.05 * s), "coat_shadow",
                   "forearm." + suf, segments=10, rings=5)
        add_sphere("hand_" + suf, v(side * 0.40, -0.02, 0.64), (0.075 * s, 0.065 * s, 0.075 * s), "goblin_green",
                   "forearm." + suf, segments=10, rings=6)
        add_cyl("thigh_" + suf, v(side * 0.11, 0, 0.80), v(side * 0.11, 0, 0.42), 0.085 * s, 0.07 * s, "suit_dark",
                "thigh." + suf, segments=9)
        add_sphere("knee_" + suf, v(side * 0.11, -0.01, 0.42), (0.07 * s, 0.07 * s, 0.07 * s), "suit", "shin." + suf,
                   segments=8, rings=6)
        add_cyl("shin_" + suf, v(side * 0.11, 0, 0.42), v(side * 0.11, 0, 0.08), 0.07 * s, 0.06 * s, "suit_dark",
                "shin." + suf, segments=9)
        add_box("shoe_" + suf, v(side * 0.11, -0.06, 0.05), (0.15 * s, 0.26 * s, 0.10 * s), "leather", "shin." + suf,
                bevel=0.03 * s)
        # long pointed ears
        add_cone("ear_" + suf, v(side * 0.16, 0.0, 1.36), v(side * 0.44, 0.02, 1.46), 0.07 * s, "goblin_green",
                 "head", segments=8)
        add_cone("ear_inner_" + suf, v(side * 0.18, -0.04, 1.36), v(side * 0.40, -0.02, 1.44), 0.038 * s,
                 "goblin_dark", "head", segments=7)
    # goblin head
    add_cyl("neck", v(0, 0, 1.18), v(0, 0, 1.28), 0.055 * s, 0.055 * s, "goblin_dark", "head", segments=8)
    add_sphere("head", v(0, -0.02, 1.38), (0.20 * s, 0.18 * s, 0.18 * s), "goblin_green", "head", segments=14, rings=8)
    add_sphere("nose", v(0, -0.19, 1.35), (0.055 * s, 0.06 * s, 0.05 * s), "goblin_green", "head", segments=10, rings=6)
    add_box("mouth", v(0, -0.175, 1.27), (0.19 * s, 0.04 * s, 0.07 * s), "eye_dark", "head", bevel=0.02 * s)
    for i in range(-2, 3):
        add_box("tooth", v(i * 0.035, -0.19, 1.285), (0.03 * s, 0.025 * s, 0.05 * s), "white", "head", bevel=0.007 * s)
    # huge round brass goggles with glowing lenses
    for side in (-1, 1):
        add_torus("goggle_rim", v(side * 0.085, -0.18, 1.42), 0.075 * s, 0.024 * s, "brass", "head",
                  axis=(0, 1, 0), major_seg=16, minor_seg=6)
        add_sphere("lens", v(side * 0.085, -0.185, 1.42), (0.068 * s, 0.03 * s, 0.068 * s), "potion_glow", "head",
                   segments=12, rings=6)
        add_sphere("pupil", v(side * 0.082, -0.205, 1.42), (0.026 * s, 0.018 * s, 0.026 * s), "goblin_dark", "head",
                   segments=8, rings=5)
        add_sphere("lens_glint", v(side * 0.085 - 0.03 * s, -0.21, 1.45), (0.016 * s, 0.01 * s, 0.016 * s), "white",
                   "head", segments=6, rings=4)
    add_box("goggle_bridge", v(0, -0.19, 1.42), (0.07 * s, 0.04 * s, 0.045 * s), "brass_light", "head", bevel=0.015 * s)
    add_box("goggle_strap", v(0, -0.02, 1.42), (0.42 * s, 0.37 * s, 0.06 * s), "leather", "head", bevel=0.02 * s)
    # spiky white hair
    for i, (x, ang, h) in enumerate(((-0.12, -22, 0.20), (-0.06, -8, 0.24), (0.0, 4, 0.22), (0.07, 16, 0.23),
                                     (0.13, 28, 0.19), (-0.02, -12, 0.16))):
        add_cone("hair_spike", v(x, 0.03 + i * 0.012, 1.46), v(x + math.sin(math.radians(ang)) * h,
                 0.04 + i * 0.014, 1.46 + h * 0.38), 0.055 * s, "hair_white", "head", segments=7)
    # Erlenmeyer flask with glowing green potion in left hand (+X)
    gx = 0.44 * s
    add_sphere("flask_base", (gx, -0.10 * s, 0.58 * s), (0.125 * s, 0.125 * s, 0.115 * s), "glass", "hand.L",
               group="Weapon", segments=12, rings=8)
    add_sphere("potion", (gx, -0.10 * s, 0.565 * s), (0.095 * s, 0.095 * s, 0.085 * s), "potion_green", "hand.L",
               group="Weapon", segments=12, rings=8)
    add_cyl("flask_neck", (gx, -0.10 * s, 0.66 * s), (gx, -0.10 * s, 0.80 * s), 0.052 * s, 0.04 * s, "glass",
            "hand.L", group="Weapon", segments=9)
    add_cyl("flask_lip", (gx, -0.10 * s, 0.795 * s), (gx, -0.10 * s, 0.82 * s), 0.058 * s, 0.058 * s, "glass", "hand.L",
            group="Weapon", segments=9)
    add_cyl("flask_cork", (gx, -0.10 * s, 0.82 * s), (gx, -0.10 * s, 0.86 * s), 0.036 * s, 0.032 * s, "wood", "hand.L",
            group="Weapon", segments=8)
    for i, (dx, dy, dz, r) in enumerate(((0.02, 0.0, 0.92, 0.035), (-0.05, 0.02, 1.00, 0.026),
                                         (0.05, -0.01, 1.08, 0.02), (-0.01, 0.02, 1.14, 0.016))):
        add_sphere("bubble", (gx + dx * s, (-0.10 + dy) * s, dz * s), (r * s, r * s, r * s), "potion_glow", "hand.L",
                   group="Weapon", segments=8, rings=5)
    # right hand: bubbling test tube drawn from coat (small swirl accent)
    add_sphere("fumes", (-0.42 * s, -0.10 * s, 0.70 * s), (0.07 * s, 0.06 * s, 0.06 * s), "potion_glow", "hand.R",
               group="Weapon", segments=10, rings=6)
    for dx, dz, r in ((0.02, 0.10, 0.03), (-0.04, 0.15, 0.022)):
        add_sphere("fume_puff", (-0.42 * s + dx * s, -0.10 * s, (0.70 + dz) * s), (r * s, r * s, r * s), "potion_green",
                   "hand.R", group="Weapon", segments=8, rings=5)
    return {
        "height": 1.50, "rig": "BoilGoblinRig",
        "mesh_names": {"Body": "BoilGoblin_Body", "Weapon": "BoilGoblin_Weapon"},
        "bones": humanoid_bones(s), "actions": humanoid_actions, "outline": 0.022,
    }


def build_armor_scrap():
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.12), None),
        ("chest", (0, 0, 0.92), (0, 0, 1.24), "root"),
        ("head", (0, 0, 1.24), (0, 0, 1.54), "chest"),
        ("arm.L", (0.36, 0, 1.16), (0.40, -0.02, 0.86), "chest"),
        ("arm.R", (-0.36, 0, 1.16), (-0.40, -0.02, 0.86), "chest"),
        ("hand.R", (-0.40, -0.02, 0.84), (-0.40, -0.04, 0.70), "arm.R"),
        ("tail1", (0, 0, 0.88), (0, 0.05, 0.56), "root"),
        ("tail2", (0, 0.05, 0.56), (0.02, 0.10, 0.22), "tail1"),
    ]
    # floating chest plate
    add_box("chest_plate", (0, 0, 1.06), (0.50, 0.34, 0.40), "steel", "chest", bevel=0.10)
    add_box("chest_center", (0, -0.19, 1.08), (0.26, 0.08, 0.28), "steel_light", "chest", bevel=0.05)
    add_sphere("chest_gem", (0, -0.24, 1.10), (0.065, 0.04, 0.07), "purple", "chest", segments=10, rings=6)
    add_sphere("chest_gem_core", (0, -0.26, 1.10), (0.032, 0.02, 0.035), "glow_purple", "chest", segments=8, rings=5)
    add_box("gorget", (0, 0, 1.27), (0.34, 0.26, 0.10), "steel_dark", "chest", bevel=0.04)
    add_box("belt_rim", (0, 0, 0.87), (0.44, 0.30, 0.08), "steel_dark", "chest", bevel=0.03)
    for side in (-1, 1):
        add_sphere("platemail_glow", (side * 0.20, -0.20, 1.18), (0.055, 0.03, 0.045), "purple_light", "chest",
                   segments=8, rings=5)
        add_box("scrap_plate", (side * 0.30, 0.10, 0.94), (0.12, 0.10, 0.10), "steel_dark", "chest", bevel=0.03,
                rot=(0, side * 22, side * 18))
    # helmet + lavender plume + glowing cyan eyes in dark visor
    add_sphere("helm", (0, -0.01, 1.37), (0.19, 0.19, 0.185), "steel", "head", segments=14, rings=8)
    add_cyl("helm_rim", (0, -0.01, 1.25), (0, -0.01, 1.31), 0.195, 0.195, "steel_dark", "head", segments=12)
    add_box("visor", (0, -0.17, 1.37), (0.26, 0.05, 0.085), "eye_dark", "head", bevel=0.025)
    for side in (-1, 1):
        add_box("visor_eye", (side * 0.06, -0.20, 1.37), (0.06, 0.03, 0.045), "cyan", "head", bevel=0.012)
        add_box("visor_eye_core", (side * 0.06, -0.218, 1.37), (0.028, 0.02, 0.022), "cyan_light", "head",
                bevel=0.006)
        add_box("helm_vent", (side * 0.105, -0.165, 1.30), (0.035, 0.03, 0.055), "steel_deep", "head", bevel=0.01)
    add_box("crest", (0, 0.0, 1.50), (0.06, 0.26, 0.04), "gold", "head", bevel=0.015)
    for i, (x, y, z, rz) in enumerate(((0.0, 0.02, 1.49, 0), (0.05, 0.08, 1.51, 12), (-0.05, 0.08, 1.51, -12))):
        add_sphere("plume", (x, y, z), (0.065, 0.13, 0.05), "lavender", "head", segments=10, rings=6, rot=(0, 0, rz))
    # floating pauldrons + arms + gauntlets
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("pauldron_" + suf, (side * 0.37, 0, 1.20), (0.19, 0.17, 0.15), "steel", "arm." + suf,
                   segments=12, rings=8)
        add_box("pauldron_trim_" + suf, (side * 0.37, -0.08, 1.29), (0.28, 0.06, 0.05), "gold", "arm." + suf,
                bevel=0.02, rot=(0, 0, side * -12))
        add_cyl("upper_arm_" + suf, (side * 0.36, 0, 1.14), (side * 0.39, -0.01, 0.96), 0.085, 0.075, "steel_dark",
                "arm." + suf, segments=10)
        add_sphere("elbow_" + suf, (side * 0.39, -0.01, 0.95), (0.085, 0.085, 0.085), "steel", "arm." + suf,
                   segments=10, rings=6)
        add_cyl("vambrace_" + suf, (side * 0.39, -0.01, 0.95), (side * 0.40, -0.02, 0.80), 0.08, 0.085, "steel_dark",
                "arm." + suf, segments=10)
        add_sphere("gauntlet_" + suf, (side * 0.40, -0.03, 0.76), (0.11, 0.10, 0.11), "steel", "arm." + suf,
                   segments=10, rings=6)
        add_box("knuckle_" + suf, (side * 0.40, -0.11, 0.76), (0.10, 0.04, 0.07), "steel_dark", "arm." + suf,
                bevel=0.02)
    # short sword in right hand (-X), group Weapon
    hx = -0.40
    add_cyl("grip", (hx, -0.02, 0.68), (hx, -0.06, 0.58), 0.035, 0.032, "leather", "hand.R", group="Weapon",
            segments=8)
    add_box("guard", (hx, -0.06, 0.57), (0.20, 0.055, 0.045), "gold", "hand.R", group="Weapon", bevel=0.015)
    add_box("blade", (hx, -0.065, 0.38), (0.095, 0.03, 0.36), "steel_light", "hand.R", group="Weapon", bevel=0.035)
    add_box("blade_edge", (hx, -0.08, 0.38), (0.05, 0.02, 0.30), "steel", "hand.R", group="Weapon", bevel=0.015)
    add_sphere("pommel", (hx, -0.015, 0.70), (0.045, 0.045, 0.045), "gold", "hand.R", group="Weapon", segments=8,
               rings=5)
    # tattered purple spectral tail instead of legs
    add_cone("tail_core", (0, 0.0, 0.90), (0.02, 0.10, 0.24), 0.28, "purple_dark", "tail1", segments=12)
    add_sphere("tail_mid", (0, 0.03, 0.56), (0.24, 0.22, 0.20), "purple_dark", "tail1", segments=12, rings=6)
    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0) + 0.3
        rr = 0.19 + (i % 2) * 0.03
        x = math.cos(ang) * rr
        y = math.sin(ang) * rr * 0.8
        drop = 0.16 + (i % 3) * 0.07
        add_cone("tail_rag", (x, y + 0.03, 0.56), (x * 1.12, y * 1.16 + 0.04, 0.56 - drop), 0.085,
                 "purple" if i % 2 else "purple_deep", "tail2", segments=7)
    add_sphere("tail_wisp1", (0.04, 0.10, 0.26), (0.07, 0.06, 0.06), "purple_light", "tail2", segments=8, rings=5)
    add_sphere("tail_wisp2", (-0.10, 0.06, 0.40), (0.045, 0.04, 0.04), "purple_light", "tail2", segments=8, rings=5)
    # drifting spectral motes / dust
    for x, y, z, r in ((0.28, -0.10, 0.42, 0.03), (-0.30, -0.06, 0.50, 0.026), (0.12, 0.12, 0.30, 0.028),
                       (-0.16, -0.04, 0.22, 0.024), (0.34, 0.06, 0.88, 0.024)):
        add_sphere("mote", (x, y, z), (r, r, r), "lavender", "tail2" if z < 0.6 else "chest", segments=6, rings=4)
    return {
        "height": 1.50, "rig": "ArmorScrapRig",
        "mesh_names": {"Body": "ArmorScrap_Body", "Weapon": "ArmorScrap_Weapon"},
        "bones": bones, "actions": armor_scrap_actions, "outline": 0.024, "zoom": 1.4,
    }


def armor_scrap_actions(rig, extra_boss=False):
    B = ["chest", "head", "arm.L", "arm.R", "tail1", "tail2"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"chest": {"loc": (0, 0, 0.04)}, "head": {"rot": (0, 4, 0)}, "arm.L": {"rot": (0, 0, 6)},
              "arm.R": {"rot": (0, 0, -6)}, "tail1": {"rot": (0, 6, 0)}, "tail2": {"rot": (0, 10, 0)}}),
        (25, {"chest": {"loc": (0, 0, 0.01)}}),
        (37, {"chest": {"loc": (0, 0, 0.04)}, "head": {"rot": (0, -4, 0)}, "arm.L": {"rot": (0, 0, -5)},
              "arm.R": {"rot": (0, 0, 5)}, "tail1": {"rot": (0, -6, 0)}, "tail2": {"rot": (0, -10, 0)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"chest": {"loc": (0, 0, 0.0), "rot": (8, 0, 0)}, "head": {"rot": (2, 0, 0)}, "arm.L": {"rot": (0, 0, 10)},
              "arm.R": {"rot": (0, 0, -10)}, "tail1": {"rot": (-10, 8, 0)}, "tail2": {"rot": (-12, 6, 0)}}),
        (7,  {"chest": {"loc": (0, 0, 0.06), "rot": (4, 0, 0)}, "arm.L": {"rot": (0, 0, -10)},
              "arm.R": {"rot": (0, 0, 10)}, "tail1": {"rot": (-16, -6, 0)}, "tail2": {"rot": (-8, -10, 0)}}),
        (13, {"chest": {"loc": (0, 0, 0.0), "rot": (8, 0, 0)}, "head": {"rot": (2, 0, 0)}, "arm.L": {"rot": (0, 0, 10)},
              "arm.R": {"rot": (0, 0, -10)}, "tail1": {"rot": (-10, 8, 0)}, "tail2": {"rot": (-12, 6, 0)}}),
        (19, {"chest": {"loc": (0, 0, 0.06), "rot": (4, 0, 0)}, "arm.L": {"rot": (0, 0, -10)},
              "arm.R": {"rot": (0, 0, 10)}, "tail1": {"rot": (-16, -6, 0)}, "tail2": {"rot": (-8, -10, 0)}}),
        (25, {"chest": {"loc": (0, 0, 0.0), "rot": (8, 0, 0)}, "head": {"rot": (2, 0, 0)}, "arm.L": {"rot": (0, 0, 10)},
              "arm.R": {"rot": (0, 0, -10)}, "tail1": {"rot": (-10, 8, 0)}, "tail2": {"rot": (-12, 6, 0)}}),
    ])
    actions["Attack"] = fp([
        (1,  {}),
        (3,  {"chest": {"rot": (-10, 0, -14)}, "head": {"rot": (0, 0, 10)}, "arm.R": {"rot": (-95, 0, 0)},
              "arm.L": {"rot": (0, 0, 22)}, "tail1": {"rot": (10, 0, 0)}}),
        (5,  {"chest": {"rot": (14, 0, 18)}, "head": {"rot": (0, 0, -10)}, "arm.R": {"rot": (80, 0, 8)},
              "arm.L": {"rot": (-22, 0, 0)}, "tail1": {"rot": (-16, 0, 0)}, "tail2": {"rot": (10, 0, 0)}}),
        (7,  {"chest": {"rot": (8, 0, 10)}, "arm.R": {"rot": (48, 0, 4)}, "arm.L": {"rot": (-10, 0, 0)}}),
        (13, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"chest": {"rot": (-18, 0, 0), "loc": (0, 0.05, 0.03)}, "head": {"rot": (-14, 0, 0)},
              "arm.L": {"rot": (0, 0, 28)}, "arm.R": {"rot": (0, 0, -28)}, "tail1": {"rot": (14, 0, 0)},
              "tail2": {"rot": (10, 0, 0)}}),
        (5,  {"chest": {"rot": (-8, 0, 0)}, "head": {"rot": (-6, 0, 0)}, "arm.L": {"rot": (0, 0, 12)},
              "arm.R": {"rot": (0, 0, -12)}}),
        (9,  {}),
    ])
    return actions


def build_boss_feast():
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.4), None),
        ("body", (0, 0, 1.5), (0, 0, 2.6), "root"),
        ("tongue", (0, -0.75, 1.95), (0, -1.0, 1.65), "body"),
        ("arm.L", (1.25, 0, 2.45), (1.9, -0.05, 2.2), "body"),
        ("arm.R", (-1.25, 0, 2.45), (-1.9, -0.05, 2.2), "body"),
        ("leg.FL", (0.85, -0.45, 1.45), (0.85, -0.45, 0.18), "root"),
        ("leg.FR", (-0.85, -0.45, 1.45), (-0.85, -0.45, 0.18), "root"),
        ("leg.BL", (0.85, 0.45, 1.45), (0.85, 0.45, 0.18), "root"),
        ("leg.BR", (-0.85, 0.45, 1.45), (-0.85, 0.45, 0.18), "root"),
        ("flame.L", (0.95, 0.85, 2.72), (1.1, 1.0, 3.36), "body"),
        ("flame.R", (-0.95, 0.85, 2.72), (-1.1, 1.0, 3.36), "body"),
    ]
    # long wooden banquet table + red/gold scalloped tablecloth
    add_box("table", (0, 0, 2.05), (2.46, 1.24, 0.54), "wood_dark", "body", bevel=0.10)
    add_box("table_top", (0, 0, 2.36), (2.74, 1.50, 0.15), "wood", "body", bevel=0.07)
    add_box("cloth_front", (0, -0.72, 2.06), (2.42, 0.10, 0.56), "tablecloth", "body", bevel=0.05)
    add_box("cloth_back", (0, 0.72, 2.08), (2.42, 0.08, 0.48), "tablecloth_dark", "body", bevel=0.05)
    for side in (-1, 1):
        add_box("cloth_side", (side * 1.23, 0, 2.06), (0.08, 1.36, 0.54), "tablecloth", "body", bevel=0.05)
        add_box("side_gold", (side * 1.27, 0, 1.80), (0.05, 1.32, 0.055), "gold", "body", bevel=0.02)
    add_box("front_gold", (0, -0.775, 1.80), (2.38, 0.05, 0.055), "gold", "body", bevel=0.02)
    add_box("top_gold", (0, -0.79, 2.33), (2.62, 0.05, 0.06), "gold", "body", bevel=0.02)
    for i in range(-4, 5):
        add_cone("scallop", (i * 0.27, -0.78, 1.84), (i * 0.27, -0.80, 1.69), 0.115, "tablecloth", "body",
                 segments=8)
        add_sphere("scallop_dot", (i * 0.27, -0.82, 1.72), (0.035, 0.03, 0.035), "gold", "body", segments=6, rings=4)
    # carved mouth with teeth, tongue, and mismatched bulging eyes on the front
    add_sphere("mouth", (0, -0.84, 1.98), (0.58, 0.13, 0.31), "eye_dark", "body", segments=16, rings=10)
    add_box("lip_top", (0, -0.87, 2.27), (1.12, 0.12, 0.10), "tablecloth_dark", "body", bevel=0.05)
    add_box("lip_bot", (0, -0.87, 1.68), (1.06, 0.12, 0.09), "tablecloth_dark", "body", bevel=0.045)
    for i in range(-3, 4):
        add_cone("tooth_top", (i * 0.15, -0.94, 2.18), (i * 0.15, -0.98, 2.00), 0.07, "white", "body", segments=7)
        add_cone("tooth_bot", (i * 0.15 + 0.04, -0.94, 1.80), (i * 0.15 + 0.04, -0.98, 1.97), 0.062, "white", "body",
                 segments=7)
    add_sphere("tongue", (0, -0.95, 1.81), (0.34, 0.11, 0.10), "crimson", "tongue", segments=12, rings=6)
    add_sphere("tongue_tip", (0.16, -1.05, 1.75), (0.15, 0.09, 0.07), "crimson_dark", "tongue", segments=10, rings=6)
    # bulging mismatched eyes
    add_sphere("eye_big_white", (0.40, -0.72, 2.60), (0.24, 0.17, 0.24), "white", "body", segments=14, rings=8)
    add_sphere("eye_big_iris", (0.43, -0.86, 2.60), (0.11, 0.06, 0.11), "gold", "body", segments=10, rings=6)
    add_sphere("eye_big_pupil", (0.44, -0.90, 2.60), (0.05, 0.035, 0.06), "eye_dark", "body", segments=8, rings=5)
    add_sphere("eye_small_white", (-0.47, -0.72, 2.52), (0.18, 0.13, 0.18), "white", "body", segments=12, rings=8)
    add_sphere("eye_small_iris", (-0.48, -0.82, 2.52), (0.08, 0.045, 0.08), "crimson", "body", segments=10, rings=6)
    add_sphere("eye_small_pupil", (-0.49, -0.855, 2.52), (0.04, 0.028, 0.045), "eye_dark", "body", segments=8, rings=5)
    add_box("brow_big", (0.42, -0.80, 2.88), (0.42, 0.10, 0.075), "wood_dark", "body", bevel=0.03, rot=(0, 0, -16))
    add_box("brow_small", (-0.47, -0.78, 2.76), (0.32, 0.09, 0.065), "wood_dark", "body", bevel=0.028, rot=(0, 0, 22))
    # feast on top: roast turkey, pie, goblets, candles, plates, apples
    add_sphere("turkey", (0.62, 0.12, 2.68), (0.36, 0.29, 0.25), "turkey", "body", segments=14, rings=8)
    add_sphere("turkey_glaze", (0.54, -0.04, 2.78), (0.14, 0.10, 0.08), "gold_light", "body", segments=10, rings=5)
    add_cyl("turkey_leg1", (0.36, 0.10, 2.62), (0.18, 0.04, 2.72), 0.075, 0.045, "turkey_dark", "body", segments=8)
    add_sphere("turkey_bone1", (0.16, 0.03, 2.73), (0.05, 0.05, 0.05), "white", "body", segments=8, rings=5)
    add_cyl("turkey_leg2", (0.88, 0.14, 2.62), (1.04, 0.08, 2.72), 0.075, 0.045, "turkey_dark", "body", segments=8)
    add_sphere("turkey_bone2", (1.06, 0.07, 2.73), (0.05, 0.05, 0.05), "white", "body", segments=8, rings=5)
    add_cyl("pie", (-0.56, -0.10, 2.46), (-0.56, -0.10, 2.60), 0.27, 0.30, "pie_gold", "body", segments=14)
    add_sphere("pie_top", (-0.56, -0.10, 2.62), (0.28, 0.28, 0.10), "gold", "body", segments=12, rings=6)
    for k in range(2):
        add_box("pie_lattice", (-0.56, -0.10, 2.70 + k * 0.01), (0.42 - k * 0.0, 0.05, 0.025), "gold_light", "body",
                bevel=0.008, rot=(0, 0, 40 if k else -40))
    for side in (-1, 1):
        gx = side * 1.02
        add_cyl("goblet_stem", (gx, 0.34, 2.44), (gx, 0.34, 2.60), 0.035, 0.035, "gold", "body", segments=8)
        add_sphere("goblet_bowl", (gx, 0.34, 2.66), (0.11, 0.11, 0.10), "gold_light", "body", segments=10, rings=6)
        add_cyl("goblet_base", (gx, 0.34, 2.43), (gx, 0.34, 2.46), 0.09, 0.09, "gold", "body", segments=10)
    for k, (cx, cy) in enumerate(((-0.16, 0.40), (0.02, 0.46), (0.20, 0.40))):
        add_cyl("candle", (cx, cy, 2.44), (cx, cy, 2.72 - k * 0.04), 0.045, 0.04, "page_cream", "body", segments=8)
        add_sphere("candle_flame", (cx, cy, 2.80 - k * 0.04), (0.05, 0.05, 0.09), "amber" if k % 2 else "gold_light",
                   "body", segments=8, rings=5)
    add_cyl("plate", (0.12, -0.02, 2.43), (0.12, -0.02, 2.47), 0.24, 0.26, "page_cream", "body", segments=14)
    add_sphere("apple_r", (0.34, 0.30, 2.52), (0.075, 0.075, 0.075), "crimson", "body", segments=8, rings=5)
    add_sphere("apple_g", (0.47, 0.42, 2.50), (0.065, 0.065, 0.065), "moss", "body", segments=8, rings=5)
    # ghostly green/purple flames behind the table
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("flame_lo_" + suf, (side * 0.95, 0.85, 2.86), (0.22, 0.20, 0.30), "purple", "flame." + suf,
                   segments=12, rings=6)
        add_sphere("flame_mid_" + suf, (side * 1.02, 0.92, 3.10), (0.18, 0.16, 0.28), "ghost_green", "flame." + suf,
                   segments=10, rings=6)
        add_cone("flame_tip_" + suf, (side * 1.06, 0.96, 3.16), (side * 1.12, 1.00, 3.44), 0.14, "ghost_purple",
                 "flame." + suf, segments=8)
        add_sphere("flame_spark_" + suf, (side * 1.18, 0.92, 3.34), (0.045, 0.045, 0.06), "mint" if False else "ghost_green",
                   "flame." + suf, segments=6, rings=4)
    # four chicken-drumstick legs
    for side, fy, suf in ((1, -0.45, "FL"), (-1, -0.45, "FR"), (1, 0.45, "BL"), (-1, 0.45, "BR")):
        x = side * 0.85
        add_sphere("leg_meat_" + suf, (x, fy, 1.34), (0.25, 0.25, 0.33), "turkey", "leg." + suf, segments=14, rings=8)
        add_sphere("leg_glaze_" + suf, (x - side * 0.08, fy - 0.14, 1.44), (0.10, 0.07, 0.08), "gold_light", "leg." + suf,
                   segments=10, rings=5)
        add_cyl("leg_bone_" + suf, (x, fy, 1.06), (x, fy, 0.22), 0.075, 0.06, "white", "leg." + suf, segments=10)
        add_sphere("leg_knob1_" + suf, (x - 0.07, fy, 0.14), (0.085, 0.085, 0.08), "white", "leg." + suf,
                   segments=10, rings=6)
        add_sphere("leg_knob2_" + suf, (x + 0.07, fy, 0.14), (0.085, 0.085, 0.08), "white", "leg." + suf,
                   segments=10, rings=6)
    # giant fork arm (left, +X) and giant knife arm (right, -X)
    add_cyl("fork_shaft", (1.22, 0, 2.42), (1.95, -0.10, 2.52), 0.075, 0.06, "wood_dark", "arm.L", segments=10)
    add_box("fork_neck", (1.98, -0.10, 2.54), (0.42, 0.09, 0.12), "steel", "arm.L", bevel=0.04)
    for dx in (-0.14, 0.0, 0.14):
        add_cyl("fork_tine", (1.98 + dx, -0.10, 2.56), (1.98 + dx, -0.12, 2.86), 0.05, 0.028, "steel_light", "arm.L",
                segments=8)
    add_sphere("fork_rivet", (1.98, -0.145, 2.54), (0.035, 0.02, 0.035), "gold", "arm.L", segments=8, rings=5)
    add_cyl("knife_shaft", (-1.22, 0, 2.42), (-1.95, -0.10, 2.52), 0.08, 0.065, "wood_dark", "arm.R", segments=10)
    add_box("knife_guard", (-1.98, -0.10, 2.55), (0.10, 0.42, 0.10), "gold", "arm.R", bevel=0.035)
    add_box("knife_blade", (-1.98, -0.10, 2.82), (0.07, 0.38, 0.50), "steel_light", "arm.R", bevel=0.16)
    add_box("knife_edge", (-1.98, -0.24, 2.82), (0.05, 0.12, 0.42), "steel", "arm.R", bevel=0.04)
    add_sphere("handle_knob", (-1.20, 0.0, 2.42), (0.10, 0.10, 0.10), "gold", "arm.R", segments=10, rings=6)
    return {
        "height": 3.55, "rig": "BossFeastRig", "mesh_names": {"Body": "BossFeast_Body"}, "bones": bones,
        "actions": boss_feast_actions, "outline": 0.045, "zoom": 1.32,
    }


def boss_feast_actions(rig, extra_boss=False):
    B = ["body", "tongue", "arm.L", "arm.R", "leg.FL", "leg.FR", "leg.BL", "leg.BR", "flame.L", "flame.R"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"body": {"loc": (0, 0, 0.05)}, "tongue": {"rot": (10, 0, 8)}, "arm.L": {"rot": (0, 0, 8)},
              "arm.R": {"rot": (0, 0, -8)}, "flame.L": {"rot": (0, 0, 10)}, "flame.R": {"rot": (0, 0, -10)}}),
        (25, {"body": {"loc": (0, 0, 0.0)}, "tongue": {"rot": (0, 0, 0)}}),
        (37, {"body": {"loc": (0, 0, 0.05)}, "tongue": {"rot": (8, 0, -8)}, "arm.L": {"rot": (0, 0, -6)},
              "arm.R": {"rot": (0, 0, 6)}, "flame.L": {"rot": (0, 0, -8)}, "flame.R": {"rot": (0, 0, 8)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"body": {"loc": (0, 0, 0.0), "rot": (4, 0, 0)}, "leg.FL": {"rot": (18, 0, 0)},
              "leg.BR": {"rot": (18, 0, 0)}, "leg.FR": {"rot": (-18, 0, 0)}, "leg.BL": {"rot": (-18, 0, 0)},
              "tongue": {"rot": (12, 0, 10)}, "flame.L": {"rot": (0, 0, 14)}, "flame.R": {"rot": (0, 0, -14)}}),
        (7,  {"body": {"loc": (0, 0, 0.10), "rot": (6, 0, 0)}, "leg.FL": {"rot": (0, 0, 0)},
              "leg.BR": {"rot": (0, 0, 0)}, "leg.FR": {"rot": (0, 0, 0)}, "leg.BL": {"rot": (0, 0, 0)},
              "tongue": {"rot": (-8, 0, 0)}}),
        (13, {"body": {"loc": (0, 0, 0.0), "rot": (4, 0, 0)}, "leg.FR": {"rot": (18, 0, 0)},
              "leg.BL": {"rot": (18, 0, 0)}, "leg.FL": {"rot": (-18, 0, 0)}, "leg.BR": {"rot": (-18, 0, 0)},
              "tongue": {"rot": (12, 0, -10)}, "flame.L": {"rot": (0, 0, -14)}, "flame.R": {"rot": (0, 0, 14)}}),
        (19, {"body": {"loc": (0, 0, 0.10), "rot": (6, 0, 0)}, "leg.FR": {"rot": (0, 0, 0)},
              "leg.BL": {"rot": (0, 0, 0)}, "leg.FL": {"rot": (0, 0, 0)}, "leg.BR": {"rot": (0, 0, 0)},
              "tongue": {"rot": (-8, 0, 0)}}),
        (25, {"body": {"loc": (0, 0, 0.0), "rot": (4, 0, 0)}, "leg.FL": {"rot": (18, 0, 0)},
              "leg.BR": {"rot": (18, 0, 0)}, "leg.FR": {"rot": (-18, 0, 0)}, "leg.BL": {"rot": (-18, 0, 0)},
              "tongue": {"rot": (12, 0, 10)}, "flame.L": {"rot": (0, 0, 14)}, "flame.R": {"rot": (0, 0, -14)}}),
    ])
    actions["Intro"] = fp([
        (1,  {"body": {"rot": (-12, 0, 0), "loc": (0, 0.10, 0.0)}, "arm.L": {"rot": (-40, 0, 30)},
              "arm.R": {"rot": (-40, 0, -30)}, "flame.L": {"rot": (0, 0, 22)}, "flame.R": {"rot": (0, 0, -22)},
              "tongue": {"rot": (-14, 0, 0)}}),
        (9,  {"body": {"rot": (-8, 0, 0)}, "arm.L": {"rot": (-25, 0, 40)}, "arm.R": {"rot": (-25, 0, -40)},
              "flame.L": {"rot": (0, 0, 14)}, "flame.R": {"rot": (0, 0, -14)}}),
        (17, {"body": {"rot": (10, 0, 0), "loc": (0, -0.08, 0.06)}, "arm.L": {"rot": (20, 0, 10)},
              "arm.R": {"rot": (20, 0, -10)}, "tongue": {"rot": (18, 0, 0)}}),
        (25, {}),
    ])
    actions["Windup"] = fp([
        (1,  {}),
        (5,  {"body": {"rot": (-14, 0, -10), "loc": (0, 0.10, 0.04)}, "arm.L": {"rot": (-85, 0, 20)},
              "arm.R": {"rot": (-40, 0, -20)}, "tongue": {"rot": (-18, 0, 10)}, "flame.L": {"rot": (0, 0, 26)}}),
        (9,  {"body": {"rot": (-16, 0, -12), "loc": (0, 0.12, 0.05)}, "arm.L": {"rot": (-95, 0, 22)},
              "arm.R": {"rot": (-45, 0, -22)}, "tongue": {"rot": (-20, 0, 12)}, "flame.L": {"rot": (0, 0, 30)}}),
        (13, {"body": {"rot": (-14, 0, -10), "loc": (0, 0.10, 0.04)}, "arm.L": {"rot": (-85, 0, 20)},
              "arm.R": {"rot": (-40, 0, -20)}}),
    ])
    actions["Charge"] = fp([
        (1,  {}),
        (5,  {"body": {"rot": (24, 0, 8), "loc": (0, -0.22, 0.04)}, "arm.L": {"rot": (70, 0, 6)},
              "arm.R": {"rot": (60, 0, -6)}, "leg.FL": {"rot": (26, 0, 0)}, "leg.BR": {"rot": (26, 0, 0)},
              "leg.FR": {"rot": (-22, 0, 0)}, "leg.BL": {"rot": (-22, 0, 0)}, "tongue": {"rot": (28, 0, 0)}}),
        (9,  {"body": {"rot": (20, 0, -6), "loc": (0, -0.16, 0.06)}, "arm.L": {"rot": (55, 0, 6)},
              "arm.R": {"rot": (50, 0, -6)}, "leg.FR": {"rot": (26, 0, 0)}, "leg.BL": {"rot": (26, 0, 0)},
              "leg.FL": {"rot": (-22, 0, 0)}, "leg.BR": {"rot": (-22, 0, 0)}, "tongue": {"rot": (22, 0, 0)}}),
        (13, {"body": {"rot": (22, 0, 6), "loc": (0, -0.20, 0.04)}, "arm.L": {"rot": (62, 0, 6)},
              "arm.R": {"rot": (55, 0, -6)}, "leg.FL": {"rot": (24, 0, 0)}, "leg.BR": {"rot": (24, 0, 0)},
              "leg.FR": {"rot": (-20, 0, 0)}, "leg.BL": {"rot": (-20, 0, 0)}}),
    ])
    actions["Summon"] = fp([
        (1,  {}),
        (5,  {"body": {"rot": (-12, 0, 0)}, "arm.L": {"rot": (-150, 0, 24)}, "arm.R": {"rot": (-150, 0, -24)},
              "flame.L": {"rot": (0, 0, 30)}, "flame.R": {"rot": (0, 0, -30)}, "tongue": {"rot": (-20, 0, 0)}}),
        (9,  {"body": {"rot": (-16, 0, 0), "loc": (0, 0, 0.06)}, "arm.L": {"rot": (-170, 0, 30)},
              "arm.R": {"rot": (-170, 0, -30)}, "flame.L": {"rot": (0, 0, 40)}, "flame.R": {"rot": (0, 0, -40)}}),
        (13, {"body": {"rot": (-12, 0, 0)}, "arm.L": {"rot": (-150, 0, 24)}, "arm.R": {"rot": (-150, 0, -24)}}),
        (17, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"body": {"rot": (-18, 0, 0), "loc": (0, 0.10, 0.03)}, "tongue": {"rot": (-26, 0, 16)},
              "arm.L": {"rot": (-25, 0, 26)}, "arm.R": {"rot": (-25, 0, -26)},
              "flame.L": {"rot": (0, 0, -18)}, "flame.R": {"rot": (0, 0, 18)}}),
        (5,  {"body": {"rot": (-8, 0, 0)}, "tongue": {"rot": (-10, 0, 8)}}),
        (9,  {}),
    ])
    actions["Attack"] = actions["Charge"]
    return actions


def build_boss_clank():
    s = 3.85 / 1.555
    def v(x, y, z):
        return (x * s, y * s, z * s)
    # bulky armor torso
    add_box("chest", v(0, 0, 1.08), (0.64 * s, 0.48 * s, 0.48 * s), "steel_dark", "spine", bevel=0.10 * s)
    add_box("chest_plate", v(0, -0.23, 1.13), (0.42 * s, 0.10 * s, 0.34 * s), "steel", "spine", bevel=0.045 * s)
    add_box("furnace_dark", v(0, -0.285, 1.09), (0.24 * s, 0.05 * s, 0.24 * s), "eye_dark", "spine", bevel=0.03 * s)
    add_box("furnace_glow", v(0, -0.305, 1.09), (0.19 * s, 0.035 * s, 0.19 * s), "furnace", "spine", bevel=0.03 * s)
    for z in (1.02, 1.16):
        add_box("furnace_bar", v(0, -0.33, z), (0.24 * s, 0.035 * s, 0.035 * s), "steel_deep", "spine", bevel=0.01 * s)
    add_box("furnace_bar_v", v(0, -0.33, 1.09), (0.035 * s, 0.035 * s, 0.22 * s), "steel_deep", "spine", bevel=0.01 * s)
    for x, y, z, sz in ((-0.22, -0.24, 1.24, 0.11), (0.18, -0.25, 1.0, 0.08), (0.25, -0.18, 1.26, 0.07),
                        (-0.1, -0.26, 0.98, 0.07)):
        add_box("rust_patch", v(x, y, z), (sz * s, 0.03 * s, sz * 0.8 * s), "rust", "spine", bevel=0.02 * s)
    for i in range(4):
        add_box("pinstripe", v(-0.24 + i * 0.16, -0.285, 1.09), (0.025 * s, 0.03 * s, 0.24 * s), "steel_deep", "spine")
    add_box("belt", v(0, 0, 0.86), (0.46 * s, 0.32 * s, 0.12 * s), "leather", "hips", bevel=0.035 * s)
    add_box("buckle", v(0, -0.17, 0.86), (0.12 * s, 0.05 * s, 0.11 * s), "gold", "hips", bevel=0.025 * s)
    # purple tunic / cape
    add_cyl("tunic", v(0, 0, 0.62), v(0, 0, 0.84), 0.25 * s, 0.23 * s, "purple_dark", "hips", segments=12)
    for x, y, rz in ((-0.16, -0.10, 8), (0.02, -0.14, -4), (0.17, -0.09, -10)):
        add_box("tunic_rag", v(x, y, 0.50), (0.11 * s, 0.06 * s, 0.18 * s), "purple_deep", "hips", bevel=0.02 * s, rot=(0, 0, rz))
    add_box("cape", v(0, 0.22, 0.84), (0.66 * s, 0.06 * s, 0.86 * s), "purple_dark", "spine", bevel=0.03 * s, rot=(-6, 0, 0))
    add_box("cape_rag1", v(-0.2, 0.26, 0.38), (0.24 * s, 0.05 * s, 0.20 * s), "purple_deep", "spine", bevel=0.025 * s, rot=(0, 10, 0))
    add_box("cape_rag2", v(0.16, 0.26, 0.36), (0.22 * s, 0.05 * s, 0.24 * s), "purple_deep", "spine", bevel=0.025 * s, rot=(0, -8, 0))
    # helm with horns, visor, orange eyes
    add_sphere("helm", v(0, -0.01, 1.41), (0.20 * s, 0.20 * s, 0.185 * s), "steel", "head", segments=14, rings=8)
    add_cyl("helm_bucket", v(0, -0.01, 1.28), v(0, -0.01, 1.48), 0.18 * s, 0.19 * s, "steel_dark", "head", segments=12)
    add_box("visor", v(0, -0.18, 1.42), (0.26 * s, 0.06 * s, 0.085 * s), "eye_dark", "head", bevel=0.025 * s)
    for side in (-1, 1):
        add_box("helm_eye", v(side * 0.062, -0.21, 1.42), (0.06 * s, 0.035 * s, 0.05 * s), "eye_orange", "head",
                bevel=0.015 * s)
        add_sphere("horn_base", v(side * 0.17, 0.0, 1.50), (0.08 * s, 0.08 * s, 0.075 * s), "horn_brown", "head",
                   segments=10, rings=6)
        add_cone("horn_big", v(side * 0.17, 0.0, 1.50), v(side * 0.34, 0.03, 1.57), 0.07 * s, "ivory", "head",
                 segments=9)
        add_cone("horn_tip", v(side * 0.32, 0.03, 1.565), v(side * 0.43, 0.06, 1.55), 0.04 * s, "ivory_dark", "head",
                 segments=8)
    add_box("helm_rust", v(0.08, -0.16, 1.59), (0.11 * s, 0.07 * s, 0.055 * s), "rust", "head", bevel=0.025 * s)
    add_box("helm_band", v(0, -0.02, 1.50), (0.42 * s, 0.40 * s, 0.05 * s), "steel_deep", "head", bevel=0.02 * s)
    add_cyl("neck", v(0, 0, 1.18), v(0, 0, 1.30), 0.08 * s, 0.08 * s, "steel_deep", "head", segments=10)
    # mismatched pauldrons: spiked left (+X), chained right (-X)
    add_sphere("pauldron_L", v(0.45, 0.0, 1.26), (0.23 * s, 0.22 * s, 0.19 * s), "steel", "upper_arm.L",
               segments=14, rings=8)
    add_box("pauldron_L_plate", v(0.47, -0.09, 1.38), (0.30 * s, 0.22 * s, 0.07 * s), "steel_light", "upper_arm.L",
            bevel=0.035 * s, rot=(0, 0, 22))
    for dx, dz in ((0.04, 0.12), (-0.08, 0.10), (0.14, 0.04)):
        add_cone("pauldron_spike", v(0.45 + dx, 0.0, 1.32 + dz * 0.4), v(0.50 + dx, 0.0, 1.44 + dz), 0.055 * s,
                 "rust_dark", "upper_arm.L", segments=8)
    add_box("rust_pauldron_L", v(0.52, -0.06, 1.30), (0.14 * s, 0.12 * s, 0.05 * s), "rust", "upper_arm.L",
            bevel=0.025 * s, rot=(0, 0, 22))
    add_sphere("pauldron_R", v(-0.44, 0.0, 1.24), (0.21 * s, 0.20 * s, 0.17 * s), "steel_dark", "upper_arm.R",
               segments=14, rings=8)
    for i, z in enumerate((1.14, 1.22, 1.30)):
        add_torus("arm_chain", v(-0.45, -0.02, z), 0.105 * s, 0.028 * s, "iron", "upper_arm.R", axis=(1, 0, 0),
                  major_seg=12, minor_seg=6)
    add_sphere("chain_hook_ring", v(-0.52, -0.06, 1.10), (0.055 * s, 0.055 * s, 0.045 * s), "iron_dark", "upper_arm.R",
               segments=10, rings=6)
    # arms + gauntlets + legs + boots
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("upper_arm_" + suf, v(side * 0.43, 0, 1.20), v(side * 0.47, 0, 0.93), 0.11 * s, 0.10 * s, "steel_dark",
                "upper_arm." + suf, segments=12)
        add_sphere("elbow_" + suf, v(side * 0.47, 0, 0.92), (0.115 * s, 0.115 * s, 0.115 * s), "steel", "forearm." + suf,
                   segments=12, rings=6)
        add_cyl("forearm_" + suf, v(side * 0.47, 0, 0.92), v(side * 0.47, 0, 0.64), 0.11 * s, 0.10 * s, "steel_dark",
                "forearm." + suf, segments=12)
        add_sphere("gauntlet_" + suf, v(side * 0.47, -0.01, 0.58), (0.13 * s, 0.12 * s, 0.13 * s), "steel",
                   "forearm." + suf, segments=12, rings=8)
        add_box("gauntlet_rust_" + suf, v(side * 0.51, -0.03, 0.55), (0.10 * s, 0.09 * s, 0.08 * s), "rust",
                "forearm." + suf, bevel=0.025 * s)
        add_cyl("thigh_" + suf, v(side * 0.15, 0, 0.78), v(side * 0.15, 0, 0.42), 0.14 * s, 0.12 * s, "steel_dark",
                "thigh." + suf, segments=12)
        add_sphere("knee_" + suf, v(side * 0.15, -0.04, 0.42), (0.125 * s, 0.125 * s, 0.125 * s), "steel",
                   "shin." + suf, segments=12, rings=6)
        add_cone("knee_spike_" + suf, v(side * 0.15, -0.12, 0.42), v(side * 0.15, -0.28, 0.45), 0.055 * s, "rust_dark",
                 "shin." + suf, segments=8)
        add_cyl("shin_" + suf, v(side * 0.15, 0, 0.42), v(side * 0.15, 0, 0.10), 0.12 * s, 0.11 * s, "steel_dark",
                "shin." + suf, segments=12)
        add_box("greave_" + suf, v(side * 0.15, -0.11, 0.27), (0.20 * s, 0.07 * s, 0.26 * s), "steel", "shin." + suf,
                bevel=0.035 * s)
        add_box("boot_" + suf, v(side * 0.15, -0.08, 0.105), (0.26 * s, 0.38 * s, 0.16 * s), "steel_deep", "shin." + suf,
                bevel=0.045 * s)
        add_box("boot_rust_" + suf, v(side * 0.15, -0.24, 0.10), (0.18 * s, 0.10 * s, 0.06 * s), "rust", "shin." + suf,
                bevel=0.02 * s)
    # spiked mace in right hand (-X)
    hx = -0.47 * s
    add_cyl("mace_shaft", (hx, -0.02 * s, 0.28 * s), (hx, -0.02 * s, 1.26 * s), 0.048 * s, 0.042 * s, "wood_dark",
            "hand.R", group="Weapon", segments=10)
    add_sphere("mace_head", (hx, -0.02 * s, 1.34 * s), (0.19 * s, 0.19 * s, 0.19 * s), "steel", "hand.R",
               group="Weapon", segments=14, rings=8)
    for ang in range(0, 360, 60):
        a = math.radians(ang)
        bx, bz = math.cos(a) * 0.15, math.sin(a) * 0.15
        add_cone("mace_spike", (hx + bx * s, -0.02 * s, (1.34 + bz) * s),
                 (hx + bx * 1.82 * s, -0.02 * s, (1.34 + bz * 1.82) * s), 0.06 * s, "rust_dark", "hand.R",
                 group="Weapon", segments=8)
    add_torus("mace_collar", (hx, -0.02 * s, 1.18 * s), 0.075 * s, 0.03 * s, "gold", "hand.R", group="Weapon",
              axis=(0, 0, 1), major_seg=12, minor_seg=6)
    # giant double-bladed axe in left hand (+X)
    gx = 0.47 * s
    add_cyl("axe_shaft_L", (gx, -0.02 * s, 0.26 * s), (gx, -0.02 * s, 1.40 * s), 0.048 * s, 0.042 * s, "wood_dark",
            "hand.L", group="Weapon", segments=10)
    for side in (-1, 1):
        add_box("axe_blade", (gx + side * 0.26 * s, -0.02 * s, 1.30 * s), (0.40 * s, 0.07 * s, 0.36 * s),
                "steel_light", "hand.L", group="Weapon", bevel=0.10 * s, rot=(0, side * -16, 0))
        add_box("axe_edge", (gx + side * 0.45 * s, -0.02 * s, 1.27 * s), (0.09 * s, 0.085 * s, 0.46 * s), "steel",
                "hand.L", group="Weapon", bevel=0.03 * s, rot=(0, side * -16, 0))
    add_box("axe_rust", (gx + 0.18 * s, -0.06 * s, 1.34 * s), (0.14 * s, 0.03 * s, 0.12 * s), "rust", "hand.L",
            group="Weapon", bevel=0.025 * s)
    add_cone("axe_top_spike", (gx, -0.02 * s, 1.40 * s), (gx, -0.02 * s, 1.56 * s), 0.065 * s, "steel", "hand.L",
             group="Weapon", segments=8)
    add_torus("axe_collar", (gx, -0.02 * s, 1.07 * s), 0.078 * s, 0.032 * s, "gold", "hand.L", group="Weapon",
              axis=(0, 0, 1), major_seg=12, minor_seg=6)
    return {
        "height": 3.85, "rig": "BossClankRig",
        "mesh_names": {"Body": "BossClank_Body", "Weapon": "BossClank_Weapon"},
        "bones": humanoid_bones(s), "actions": lambda rig: humanoid_actions(rig, extra_boss=True),
        "outline": 0.050, "zoom": 1.34,
    }


def build_boss_boils():
    s = 3.9 / 1.555
    def v(x, y, z):
        return (x * s, y * s, z * s)
    # giant white lab coat over purple shirt + green tie
    add_box("coat", v(0, 0, 1.04), (0.50 * s, 0.34 * s, 0.48 * s), "coat_white", "spine", bevel=0.07 * s)
    add_box("coat_lower", v(0, 0, 0.86), (0.42 * s, 0.28 * s, 0.16 * s), "coat_shadow", "hips", bevel=0.045 * s)
    for side in (-1, 1):
        add_box("coat_tail", v(side * 0.13, 0.07, 0.72), (0.20 * s, 0.24 * s, 0.32 * s), "coat_white", "hips",
                bevel=0.045 * s, rot=(0, 0, side * 6))
        add_box("lapel", v(side * 0.11, -0.175, 1.13), (0.10 * s, 0.03 * s, 0.28 * s), "coat_shadow", "spine",
                bevel=0.018 * s, rot=(0, side * 12, 0))
        add_box("coat_button", v(side * 0.13, -0.18, 1.01), (0.04 * s, 0.025 * s, 0.04 * s), "gold_dark", "spine",
                bevel=0.012 * s)
    add_box("shirt", v(0, -0.175, 1.13), (0.17 * s, 0.035 * s, 0.33 * s), "purple", "spine", bevel=0.02 * s)
    add_box("tie_knot", v(0, -0.20, 1.20), (0.075 * s, 0.035 * s, 0.07 * s), "tie_green", "spine", bevel=0.018 * s)
    add_box("tie", v(0, -0.20, 1.05), (0.065 * s, 0.03 * s, 0.25 * s), "tie_green", "spine", bevel=0.015 * s)
    add_box("belt", v(0, 0, 0.83), (0.44 * s, 0.30 * s, 0.075 * s), "leather", "hips", bevel=0.025 * s)
    add_box("buckle", v(0, -0.16, 0.83), (0.10 * s, 0.04 * s, 0.075 * s), "brass", "hips", bevel=0.02 * s)
    # long sleeves + yellow rubber gloves + trousers + shoes
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("shoulder_" + suf, v(side * 0.28, 0, 1.16), (0.11 * s, 0.11 * s, 0.105 * s), "coat_white",
                   "upper_arm." + suf, segments=12, rings=6)
        add_cyl("upper_arm_" + suf, v(side * 0.29, 0, 1.13), v(side * 0.42, 0, 0.94), 0.082 * s, 0.07 * s, "coat_white",
                "upper_arm." + suf, segments=10)
        add_sphere("elbow_" + suf, v(side * 0.42, 0, 0.94), (0.07 * s, 0.07 * s, 0.07 * s), "coat_shadow",
                   "forearm." + suf, segments=10, rings=6)
        add_cyl("forearm_" + suf, v(side * 0.42, 0, 0.94), v(side * 0.42, 0, 0.72), 0.07 * s, 0.064 * s, "coat_white",
                "forearm." + suf, segments=10)
        add_sphere("cuff_" + suf, v(side * 0.42, 0, 0.74), (0.075 * s, 0.075 * s, 0.055 * s), "coat_shadow",
                   "forearm." + suf, segments=10, rings=5)
        add_sphere("glove_cuff_" + suf, v(side * 0.42, 0, 0.68), (0.085 * s, 0.085 * s, 0.08 * s), "amber_glow",
                   "forearm." + suf, segments=12, rings=6)
        add_sphere("glove_hand_" + suf, v(side * 0.42, -0.02, 0.60), (0.095 * s, 0.085 * s, 0.095 * s), "oil_yellow",
                   "forearm." + suf, segments=12, rings=8)
        for k in range(3):
            add_sphere("glove_finger", v(side * (0.40 + k * 0.035), -0.09, 0.56), (0.032 * s, 0.045 * s, 0.05 * s),
                       "oil_yellow", "forearm." + suf, segments=8, rings=5)
        add_cyl("thigh_" + suf, v(side * 0.12, 0, 0.80), v(side * 0.12, 0, 0.42), 0.09 * s, 0.075 * s, "suit_dark",
                "thigh." + suf, segments=10)
        add_sphere("knee_" + suf, v(side * 0.12, -0.01, 0.42), (0.075 * s, 0.075 * s, 0.075 * s), "suit", "shin." + suf,
                   segments=10, rings=6)
        add_cyl("shin_" + suf, v(side * 0.12, 0, 0.42), v(side * 0.12, 0, 0.08), 0.075 * s, 0.065 * s, "suit_dark",
                "shin." + suf, segments=10)
        add_box("shoe_" + suf, v(side * 0.12, -0.07, 0.085), (0.17 * s, 0.29 * s, 0.11 * s), "leather", "shin." + suf,
                bevel=0.035 * s)
        # huge pointed ears with gold earrings
        add_cone("ear_" + suf, v(side * 0.17, 0.0, 1.37), v(side * 0.50, 0.02, 1.50), 0.08 * s, "goblin_green",
                 "head", segments=9)
        add_cone("ear_inner_" + suf, v(side * 0.20, -0.04, 1.37), v(side * 0.45, -0.02, 1.47), 0.042 * s,
                 "goblin_dark", "head", segments=8)
        add_torus("earring_" + suf, v(side * 0.36, 0.0, 1.33), 0.045 * s, 0.018 * s, "gold", "head", axis=(0, 1, 0),
                  major_seg=10, minor_seg=5)
    # head
    add_cyl("neck", v(0, 0, 1.18), v(0, 0, 1.28), 0.06 * s, 0.06 * s, "goblin_dark", "head", segments=8)
    add_sphere("head", v(0, -0.02, 1.38), (0.21 * s, 0.19 * s, 0.19 * s), "goblin_green", "head", segments=16, rings=8)
    add_sphere("nose", v(0, -0.20, 1.34), (0.065 * s, 0.07 * s, 0.06 * s), "goblin_green", "head", segments=10, rings=6)
    add_box("mouth", v(0, -0.185, 1.25), (0.22 * s, 0.045 * s, 0.08 * s), "eye_dark", "head", bevel=0.025 * s)
    for i in range(-3, 4):
        add_box("tooth", v(i * 0.032, -0.20, 1.268), (0.03 * s, 0.025 * s, 0.05 * s), "white", "head", bevel=0.008 * s)
    for side in (-1, 1):
        add_box("eyebrow", v(side * 0.10, -0.185, 1.50), (0.14 * s, 0.04 * s, 0.035 * s), "hair_white", "head",
                bevel=0.014 * s, rot=(0, 0, side * -18))
    # oversized brass goggles with swirling green lenses
    for side in (-1, 1):
        gx = side * 0.095 * s
        add_torus("goggle_rim", (gx, -0.185 * s, 1.43 * s), 0.095 * s, 0.026 * s, "brass", "head", axis=(0, 1, 0),
                  major_seg=18, minor_seg=7)
        add_sphere("goggle_lens", (gx, -0.19 * s, 1.43 * s), (0.088 * s, 0.035 * s, 0.088 * s), "lens_green", "head",
                   segments=14, rings=8)
        add_sphere("lens_swirl", (gx + side * 0.015 * s, -0.225 * s, 1.43 * s), (0.04 * s, 0.02 * s, 0.04 * s),
                   "goblin_dark", "head", segments=8, rings=5)
        add_sphere("lens_swirl2", (gx - side * 0.02 * s, -0.23 * s, 1.46 * s), (0.02 * s, 0.015 * s, 0.02 * s), "white",
                   "head", segments=6, rings=4)
        add_sphere("goggle_rivet", (gx + side * 0.10 * s, -0.185 * s, 1.43 * s), (0.025 * s, 0.025 * s, 0.025 * s),
                   "brass_light", "head", segments=8, rings=5)
    add_box("goggle_bridge", v(0, -0.195, 1.43), (0.075 * s, 0.045 * s, 0.05 * s), "brass_light", "head",
            bevel=0.018 * s)
    add_box("goggle_strap", v(0, -0.01, 1.43), (0.44 * s, 0.40 * s, 0.065 * s), "leather", "head", bevel=0.025 * s)
    # wild white hair
    for i, (x, ang, h) in enumerate(((-0.14, -26, 0.18), (-0.07, -10, 0.22), (0.0, 2, 0.20), (0.08, 14, 0.21),
                                     (0.14, 28, 0.17), (-0.03, -16, 0.15), (0.04, 20, 0.15))):
        add_cone("hair_spike", v(x, 0.04 + i * 0.014, 1.46), v(x + math.sin(math.radians(ang)) * h,
                 0.05 + i * 0.014, 1.46 + h * 0.42), 0.06 * s, "hair_white", "head", segments=8)
    add_sphere("hair_back", v(0, 0.14, 1.42), (0.19 * s, 0.12 * s, 0.17 * s), "hair_white", "head", segments=12,
               rings=6)
    # huge bubbling green flask in left hand (+X)
    gx = 0.42 * s
    add_sphere("flask_base", (gx, -0.14 * s, 0.52 * s), (0.165 * s, 0.165 * s, 0.155 * s), "glass", "hand.L",
               group="Weapon", segments=14, rings=8)
    add_sphere("potion", (gx, -0.14 * s, 0.50 * s), (0.13 * s, 0.13 * s, 0.115 * s), "potion_green", "hand.L",
               group="Weapon", segments=14, rings=8)
    add_sphere("potion_glow", (gx - 0.05 * s, -0.23 * s, 0.52 * s), (0.05 * s, 0.03 * s, 0.04 * s), "potion_glow",
               "hand.L", group="Weapon", segments=8, rings=5)
    add_cyl("flask_neck", (gx, -0.14 * s, 0.62 * s), (gx, -0.14 * s, 0.80 * s), 0.07 * s, 0.052 * s, "glass", "hand.L",
            group="Weapon", segments=10)
    add_cyl("flask_lip", (gx, -0.14 * s, 0.79 * s), (gx, -0.14 * s, 0.83 * s), 0.078 * s, 0.078 * s, "glass", "hand.L",
            group="Weapon", segments=10)
    add_cyl("flask_cork", (gx, -0.14 * s, 0.83 * s), (gx, -0.14 * s, 0.88 * s), 0.05 * s, 0.045 * s, "wood", "hand.L",
            group="Weapon", segments=8)
    for dx, dz, r in ((0.03, 0.94, 0.05), (-0.04, 1.04, 0.04), (0.04, 1.12, 0.03), (-0.01, 0.99, 0.035)):
        add_sphere("bubble", (gx + dx * s, -0.14 * s, dz * s), (r * s, r * s, r * s), "potion_glow", "hand.L",
                   group="Weapon", segments=8, rings=5)
    # giant test tube + toxic fumes in right hand (-X)
    tx = -0.42 * s
    add_cyl("tube_glass", (tx, -0.14 * s, 0.56 * s), (tx, -0.14 * s, 0.94 * s), 0.075 * s, 0.075 * s, "glass", "hand.R",
            group="Weapon", segments=10)
    add_sphere("tube_bottom", (tx, -0.14 * s, 0.56 * s), (0.075 * s, 0.075 * s, 0.06 * s), "glass", "hand.R",
               group="Weapon", segments=10, rings=6)
    add_cyl("tube_potion", (tx, -0.14 * s, 0.60 * s), (tx, -0.14 * s, 0.78 * s), 0.058 * s, 0.058 * s, "potion_green",
            "hand.R", group="Weapon", segments=10)
    add_sphere("tube_bubble1", (tx - 0.02 * s, -0.14 * s, 0.84 * s), (0.04 * s, 0.04 * s, 0.04 * s), "potion_glow",
               "hand.R", group="Weapon", segments=8, rings=5)
    add_sphere("tube_bubble2", (tx + 0.03 * s, -0.14 * s, 0.95 * s), (0.03 * s, 0.03 * s, 0.03 * s), "potion_glow",
               "hand.R", group="Weapon", segments=8, rings=5)
    # toxic green/purple fog clouds behind shoulders
    for x, y, z, r, mat in ((0.34, 0.20, 1.30, 0.14, "potion_green"), (-0.36, 0.20, 1.24, 0.12, "ghost_purple"),
                            (0.18, 0.26, 1.42, 0.10, "ghost_purple"), (-0.20, 0.24, 1.36, 0.09, "potion_green"),
                            (0.42, 0.16, 1.10, 0.08, "potion_glow")):
        add_sphere("fog", v(x, y, z), (r * s, r * s, r * s), mat, "spine", segments=10, rings=6)
    return {
        "height": 3.90, "rig": "BossBoilsRig",
        "mesh_names": {"Body": "BossBoils_Body", "Weapon": "BossBoils_Weapon"},
        "bones": humanoid_bones(s), "actions": lambda rig: humanoid_actions(rig, extra_boss=True),
        "outline": 0.050, "zoom": 1.34,
    }


def build_boss_lich():
    bones = [
        ("root", (0, 0, 0.0), (0, 0, 0.4), None),
        ("book", (0, 0, 1.55), (0, 0, 2.5), "root"),
        ("page.L", (0.35, 0, 1.95), (0.95, 0.05, 2.15), "book"),
        ("page.R", (-0.35, 0, 1.95), (-0.95, 0.05, 2.15), "book"),
        ("head", (0, -0.1, 2.45), (0, -0.1, 2.95), "book"),
        ("jaw", (0, -0.42, 2.5), (0, -0.55, 2.32), "head"),
        ("crown", (0, -0.05, 2.95), (0, -0.05, 3.3), "head"),
        ("flame", (0, 0, 3.28), (0, 0, 3.78), "crown"),
        ("arm.L", (0.80, 0, 2.10), (1.36, -0.22, 1.72), "book"),
        ("arm.R", (-0.80, 0, 2.10), (-1.36, -0.22, 1.72), "book"),
        ("tail1", (0, 0.10, 1.60), (0, 0.28, 1.05), "root"),
        ("tail2", (0, 0.28, 1.05), (0, 0.42, 0.40), "tail1"),
        ("candle.L", (0.72, 0.22, 2.30), (0.72, 0.22, 2.70), "book"),
        ("candle.R", (-0.72, 0.22, 2.30), (-0.72, 0.22, 2.70), "book"),
    ]
    # giant open ivory spellbook (purple covers) with gold corners
    for side in (1, -1):
        add_box("cover", (side * 0.46, 0.10, 2.05), (0.86, 0.11, 1.14), "purple_dark", "book", bevel=0.07,
                rot=(0, side * -8, side * -5))
        add_box("cover_trim", (side * 0.46, 0.045, 2.05), (0.76, 0.05, 1.02), "purple", "book", bevel=0.05,
                rot=(0, side * -8, side * -5))
        add_box("pages", (side * 0.46, -0.01, 2.05), (0.74, 0.05, 0.98), "page_cream", "book", bevel=0.04,
                rot=(0, side * -8, side * -5))
        add_box("page_edge", (side * 0.46, 0.02, 2.05), (0.79, 0.03, 1.03), "white", "book", bevel=0.03,
                rot=(0, side * -8, side * -5))
        for zz in (1.53, 2.57):
            add_sphere("corner_gold", (side * 0.84, 0.06, zz), (0.09, 0.09, 0.09), "gold", "book", segments=10, rings=6)
    add_box("spine", (0, 0.12, 2.05), (0.22, 0.22, 1.18), "purple_deep", "book", bevel=0.06)
    add_box("spine_gold", (0, 0.145, 2.05), (0.08, 0.05, 1.04), "gold", "book", bevel=0.025)
    # page wings (animated)
    for side, suf in ((1, "L"), (-1, "R")):
        add_box("wing_page_" + suf, (side * 1.10, 0.06, 2.12), (0.62, 0.07, 0.94), "page_cream", "page." + suf,
                bevel=0.05, rot=(0, side * -14, side * 20))
        add_box("wing_page2_" + suf, (side * 1.36, 0.08, 2.28), (0.40, 0.06, 0.58), "white", "page." + suf,
                bevel=0.04, rot=(0, side * -22, side * 30))
        for k in range(3):
            add_box("wing_rune_" + suf, (side * (0.98 + k * 0.15), -0.02, 2.12 + (k % 2) * 0.18), (0.14, 0.025, 0.08),
                    "cyan" if k % 2 else "gold", "page." + suf, bevel=0.012, rot=(0, side * -14, side * 20))
    # skull emerging from the pages
    add_cyl("neck_bone", (0, -0.12, 2.10), (0, -0.18, 2.34), 0.20, 0.22, "bone", "head", segments=12)
    add_sphere("skull", (0, -0.28, 2.58), (0.44, 0.40, 0.43), "bone_ivory", "head", segments=18, rings=10)
    add_box("brow_ridge", (0, -0.58, 2.70), (0.52, 0.16, 0.10), "bone", "head", bevel=0.05)
    for side in (-1, 1):
        add_sphere("socket", (side * 0.17, -0.60, 2.57), (0.125, 0.08, 0.135), "eye_dark", "head", segments=12, rings=8)
        add_sphere("eye_glow", (side * 0.17, -0.66, 2.57), (0.065, 0.04, 0.07), "cyan", "head", segments=10, rings=6)
        add_sphere("eye_core", (side * 0.165, -0.685, 2.57), (0.032, 0.02, 0.036), "cyan_light", "head", segments=8,
                   rings=5)
        add_box("cheek", (side * 0.25, -0.54, 2.44), (0.12, 0.10, 0.14), "bone", "head", bevel=0.04)
    add_cone("nose_hole", (0, -0.66, 2.47), (0, -0.68, 2.36), 0.075, "eye_dark", "head", segments=8)
    for i in range(-3, 4):
        add_box("skull_tooth", (i * 0.085, -0.60, 2.32), (0.06, 0.07, 0.10), "bone_ivory", "head", bevel=0.018)
    add_box("jaw_bone", (0, -0.38, 2.22), (0.46, 0.30, 0.14), "bone", "jaw", bevel=0.055)
    for i in range(-3, 4):
        add_box("jaw_tooth", (i * 0.08, -0.50, 2.29), (0.055, 0.06, 0.075), "bone_ivory", "jaw", bevel=0.016)
    # tall golden crown with gems + purple flame
    add_torus("crown_band", (0, -0.22, 2.97), 0.36, 0.055, "gold", "crown", axis=(0, 0, 1), major_seg=18, minor_seg=7)
    add_cyl("crown_base", (0, -0.22, 2.92), (0, -0.22, 2.98), 0.36, 0.38, "gold_dark", "crown", segments=16)
    for i, ang in enumerate((-150, -100, -50, 0, 50, 100, 150)):
        a = math.radians(ang)
        bx, by = math.sin(a) * 0.34, -0.22 - math.cos(a) * 0.34 * 0.55
        h = 0.42 if ang in (-100, 0, 100) else 0.30
        add_cone("crown_spike", (bx, by, 3.00), (bx, by - 0.03, 3.00 + h), 0.095 if ang == 0 else 0.075, "gold",
                 "crown", segments=8)
        gem = "crimson" if ang == 0 else ("cyan" if abs(ang) == 50 else "purple")
        add_sphere("crown_gem", (bx, by - 0.07, 2.99), (0.05, 0.045, 0.05), gem, "crown", segments=8, rings=5)
    add_sphere("flame_a", (0, -0.10, 3.44), (0.20, 0.18, 0.26), "purple", "flame", segments=12, rings=6)
    add_sphere("flame_b", (0.04, -0.08, 3.62), (0.14, 0.12, 0.20), "purple_light", "flame", segments=10, rings=6)
    add_cone("flame_c", (0, -0.06, 3.66), (0.02, -0.04, 3.84), 0.12, "petal_light", "flame", segments=8)
    add_sphere("flame_spark1", (0.20, -0.06, 3.58), (0.04, 0.04, 0.05), "purple_light", "flame", segments=6, rings=4)
    add_sphere("flame_spark2", (-0.18, -0.05, 3.50), (0.035, 0.035, 0.045), "petal", "flame", segments=6, rings=4)
    # tattered purple robe streaming below like a ghost tail
    add_sphere("robe_top", (0, 0.14, 1.46), (0.60, 0.46, 0.38), "robe_purple", "tail1", segments=16, rings=8)
    add_sphere("robe_mid", (0, 0.24, 1.08), (0.46, 0.38, 0.34), "purple_dark", "tail1", segments=14, rings=8)
    add_cyl("robe_tail", (0, 0.30, 0.95), (0, 0.42, 0.42), 0.34, 0.12, "robe_dark", "tail2", segments=14)
    for i in range(7):
        ang = i * (2.0 * math.pi / 7.0) + 0.25
        rr = 0.34 + (i % 2) * 0.05
        x = math.cos(ang) * rr
        y = 0.20 + math.sin(ang) * rr * 0.8
        drop = 0.26 + (i % 3) * 0.10
        add_cone("robe_rag", (x, y, 1.22), (x * 1.12, y * 1.12 + 0.06, 1.22 - drop), 0.14,
                 "robe_purple" if i % 2 else "robe_dark", "tail2", segments=8)
    add_sphere("tail_wisp1", (0.04, 0.44, 0.34), (0.09, 0.08, 0.07), "purple_light", "tail2", segments=8, rings=5)
    add_sphere("tail_wisp2", (-0.12, 0.38, 0.56), (0.06, 0.05, 0.05), "purple_light", "tail2", segments=8, rings=5)
    # skeletal arms/hands: left (+X) holds giant red library stamp, right (-X) huge feather quill
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("upper_arm_" + suf, (side * 0.78, 0, 2.07), (side * 1.20, -0.14, 1.86), 0.07, 0.06, "bone",
                "arm." + suf, segments=9)
        add_sphere("elbow_" + suf, (side * 1.20, -0.14, 1.86), (0.085, 0.085, 0.085), "bone_dark", "arm." + suf,
                   segments=10, rings=6)
        add_cyl("forearm_" + suf, (side * 1.20, -0.14, 1.86), (side * 1.42, -0.28, 1.68), 0.065, 0.055, "bone",
                "arm." + suf, segments=9)
        add_sphere("palm_" + suf, (side * 1.47, -0.31, 1.65), (0.10, 0.07, 0.10), "bone", "arm." + suf, segments=10,
                   rings=6)
        for k in range(3):
            add_cyl("finger_" + suf, (side * (1.44 + k * 0.035), -0.34, 1.62),
                    (side * (1.46 + k * 0.035), -0.44, 1.52), 0.028, 0.02, "bone_dark", "arm." + suf, segments=7)
    # giant red library stamp (left hand, +X)
    add_cyl("stamp_handle", (1.47, -0.31, 1.62), (1.62, -0.40, 2.02), 0.08, 0.065, "wood", "arm.L", segments=10)
    add_sphere("stamp_knob", (1.63, -0.41, 2.05), (0.12, 0.12, 0.11), "gold", "arm.L", segments=10, rings=6)
    add_cyl("stamp_head", (1.47, -0.31, 1.42), (1.47, -0.31, 1.64), 0.32, 0.32, "stamp_red", "arm.L", segments=16)
    add_cyl("stamp_band", (1.47, -0.31, 1.56), (1.47, -0.31, 1.62), 0.335, 0.335, "gold", "arm.L", segments=16)
    add_cyl("stamp_face", (1.47, -0.31, 1.37), (1.47, -0.31, 1.42), 0.30, 0.30, "crimson_dark", "arm.L", segments=16)
    add_box("stamp_mark", (1.47, -0.64, 1.52), (0.16, 0.05, 0.16), "crimson_dark", "arm.L", bevel=0.03, rot=(0, 0, 18))
    # huge feather quill (right hand, -X)
    add_cyl("quill_shaft", (-1.47, -0.31, 1.62), (-2.02, -0.40, 2.92), 0.035, 0.022, "quill_white", "arm.R",
            segments=8)
    add_sphere("quill_vane1", (-1.76, -0.36, 2.36), (0.20, 0.08, 0.52), "quill_white", "arm.R", segments=12, rings=8,
               rot=(0, 26, 0))
    add_sphere("quill_vane2", (-1.86, -0.37, 2.58), (0.16, 0.07, 0.42), "white", "arm.R", segments=12, rings=8,
               rot=(0, 30, 0))
    for k in range(4):
        add_box("quill_barb", (-1.68 - k * 0.05, -0.40, 2.20 + k * 0.16), (0.16, 0.04, 0.05), "purple_light" if k % 2 else "cyan_light",
                "arm.R", bevel=0.012, rot=(0, 30, 0))
    add_sphere("quill_tip", (-1.47, -0.31, 1.62), (0.05, 0.05, 0.05), "gold", "arm.R", segments=8, rings=5)
    # floating purple candles
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("candle", (side * 0.72, 0.22, 2.28), (side * 0.72, 0.22, 2.56), 0.07, 0.065, "candle_purple",
                "candle." + suf, segments=10)
        add_sphere("candle_wax", (side * 0.76, 0.20, 2.44), (0.045, 0.04, 0.10), "purple_light", "candle." + suf,
                   segments=8, rings=5)
        add_sphere("candle_flame", (side * 0.72, 0.22, 2.64), (0.07, 0.065, 0.13), "purple_light", "candle." + suf,
                   segments=8, rings=5)
        add_sphere("candle_core", (side * 0.72, 0.20, 2.63), (0.03, 0.03, 0.06), "white", "candle." + suf, segments=6,
                   rings=4)
    add_cyl("candle_center", (0.18, 0.30, 2.40), (0.18, 0.30, 2.68), 0.065, 0.06, "candle_purple", "book", segments=10)
    add_sphere("candle_center_flame", (0.18, 0.30, 2.76), (0.06, 0.06, 0.11), "purple_light", "book", segments=8,
               rings=5)
    # floating rune sparkles
    for x, y, z, r in ((0.95, -0.12, 2.62, 0.045), (-0.95, -0.12, 2.44, 0.04), (0.55, -0.20, 3.12, 0.035),
                       (-0.62, -0.16, 3.02, 0.03), (1.30, 0.05, 1.86, 0.04), (-1.30, 0.05, 2.05, 0.035),
                       (0.30, 0.42, 1.32, 0.035), (-0.34, 0.40, 1.20, 0.03)):
        add_sphere("rune_spark", (x, y, z), (r, r, r), "cyan_light" if r > 0.035 else "purple_light", "book",
                   segments=6, rings=4)
    return {
        "height": 3.90, "rig": "BossLichRig", "mesh_names": {"Body": "BossLich_Body"}, "bones": bones,
        "actions": boss_lich_actions, "outline": 0.045, "zoom": 1.42,
    }


def boss_lich_actions(rig, extra_boss=False):
    B = ["book", "page.L", "page.R", "head", "jaw", "crown", "flame", "arm.L", "arm.R", "tail1", "tail2",
         "candle.L", "candle.R"]

    def fp(frames):
        return [(f, P(B, ov)) for f, ov in frames]

    actions = {}
    actions["Idle"] = fp([
        (1,  {}),
        (13, {"book": {"loc": (0, 0, 0.07)}, "head": {"rot": (2, 0, 0)}, "jaw": {"rot": (6, 0, 0)},
              "crown": {"rot": (0, 0, 4)}, "flame": {"rot": (0, 6, 0)}, "arm.L": {"rot": (0, 0, 6)},
              "arm.R": {"rot": (0, 0, -6)}, "tail1": {"rot": (0, 6, 0)}, "tail2": {"rot": (0, 10, 0)},
              "page.L": {"rot": (0, 0, 8)}, "page.R": {"rot": (0, 0, -8)}, "candle.L": {"rot": (0, 0, 6)},
              "candle.R": {"rot": (0, 0, -6)}}),
        (25, {"book": {"loc": (0, 0, 0.0)}, "jaw": {"rot": (0, 0, 0)}}),
        (37, {"book": {"loc": (0, 0, 0.07)}, "head": {"rot": (2, 0, 0)}, "jaw": {"rot": (4, 0, 0)},
              "crown": {"rot": (0, 0, -4)}, "flame": {"rot": (0, -6, 0)}, "arm.L": {"rot": (0, 0, -5)},
              "arm.R": {"rot": (0, 0, 5)}, "tail1": {"rot": (0, -6, 0)}, "tail2": {"rot": (0, -10, 0)},
              "page.L": {"rot": (0, 0, -6)}, "page.R": {"rot": (0, 0, 6)}, "candle.L": {"rot": (0, 0, -5)},
              "candle.R": {"rot": (0, 0, 5)}}),
        (49, {}),
    ])
    actions["Move"] = fp([
        (1,  {"book": {"loc": (0, 0, 0.0), "rot": (9, 0, 0)}, "head": {"rot": (2, 0, 0)}, "tail1": {"rot": (-12, 8, 0)},
              "tail2": {"rot": (-8, 12, 0)}, "page.L": {"rot": (0, 0, 14)}, "page.R": {"rot": (0, 0, -14)},
              "flame": {"rot": (-8, 0, 0)}}),
        (7,  {"book": {"loc": (0, 0, 0.10), "rot": (5, 0, 0)}, "tail1": {"rot": (-18, -6, 0)}, "tail2": {"rot": (-10, -10, 0)},
              "page.L": {"rot": (0, 0, -12)}, "page.R": {"rot": (0, 0, 12)}, "flame": {"rot": (8, 0, 0)}}),
        (13, {"book": {"loc": (0, 0, 0.0), "rot": (9, 0, 0)}, "tail1": {"rot": (-12, 8, 0)}, "tail2": {"rot": (-8, 12, 0)},
              "page.L": {"rot": (0, 0, 14)}, "page.R": {"rot": (0, 0, -14)}}),
        (19, {"book": {"loc": (0, 0, 0.10), "rot": (5, 0, 0)}, "tail1": {"rot": (-18, -6, 0)}, "tail2": {"rot": (-10, -10, 0)},
              "page.L": {"rot": (0, 0, -12)}, "page.R": {"rot": (0, 0, 12)}}),
        (25, {"book": {"loc": (0, 0, 0.0), "rot": (9, 0, 0)}, "head": {"rot": (2, 0, 0)}, "tail1": {"rot": (-12, 8, 0)},
              "tail2": {"rot": (-8, 12, 0)}, "page.L": {"rot": (0, 0, 14)}, "page.R": {"rot": (0, 0, -14)},
              "flame": {"rot": (-8, 0, 0)}}),
    ])
    actions["Intro"] = fp([
        (1,  {"book": {"rot": (-12, 0, 0), "loc": (0, 0.06, 0.10)}, "head": {"rot": (-10, 0, 0)}, "jaw": {"rot": (-14, 0, 0)},
              "arm.L": {"rot": (-35, 0, 26)}, "arm.R": {"rot": (-35, 0, -26)}, "page.L": {"rot": (0, 0, 30)},
              "page.R": {"rot": (0, 0, -30)}, "flame": {"rot": (-12, 0, 0)}}),
        (9,  {"book": {"rot": (-8, 0, 0), "loc": (0, 0, 0.06)}, "arm.L": {"rot": (-50, 0, 30)},
              "arm.R": {"rot": (-50, 0, -30)}, "page.L": {"rot": (0, 0, 36)}, "page.R": {"rot": (0, 0, -36)},
              "jaw": {"rot": (-8, 0, 0)}}),
        (17, {"book": {"rot": (10, 0, 0), "loc": (0, -0.08, 0.02)}, "head": {"rot": (6, 0, 0)}, "jaw": {"rot": (12, 0, 0)},
              "arm.L": {"rot": (18, 0, 8)}, "arm.R": {"rot": (18, 0, -8)}, "page.L": {"rot": (0, 0, -16)},
              "page.R": {"rot": (0, 0, 16)}}),
        (25, {}),
    ])
    actions["Windup"] = fp([
        (1,  {}),
        (5,  {"book": {"rot": (-12, 0, -10), "loc": (0, 0.05, 0.06)}, "arm.L": {"rot": (-95, 0, 16)},
              "arm.R": {"rot": (-20, 0, -18)}, "head": {"rot": (0, 0, 12)}, "page.L": {"rot": (0, 0, 26)},
              "page.R": {"rot": (0, 0, -10)}, "flame": {"rot": (0, 0, 12)}}),
        (9,  {"book": {"rot": (-15, 0, -12), "loc": (0, 0.07, 0.08)}, "arm.L": {"rot": (-110, 0, 18)},
              "arm.R": {"rot": (-25, 0, -20)}, "head": {"rot": (0, 0, 14)}, "page.L": {"rot": (0, 0, 30)},
              "page.R": {"rot": (0, 0, -12)}}),
        (13, {"book": {"rot": (-12, 0, -10), "loc": (0, 0.05, 0.06)}, "arm.L": {"rot": (-95, 0, 16)},
              "arm.R": {"rot": (-20, 0, -18)}, "head": {"rot": (0, 0, 12)}}),
    ])
    actions["Charge"] = fp([
        (1,  {}),
        (5,  {"book": {"rot": (22, 0, 8), "loc": (0, -0.18, 0.02)}, "arm.L": {"rot": (62, 0, 6)},
              "arm.R": {"rot": (40, 0, -8)}, "head": {"rot": (10, 0, -8)}, "jaw": {"rot": (16, 0, 0)},
              "tail1": {"rot": (-18, 0, 0)}, "tail2": {"rot": (-12, 0, 0)}, "page.L": {"rot": (0, 0, -22)},
              "page.R": {"rot": (0, 0, 22)}, "flame": {"rot": (14, 0, 0)}}),
        (9,  {"book": {"rot": (18, 0, -6), "loc": (0, -0.12, 0.04)}, "arm.L": {"rot": (52, 0, 6)},
              "arm.R": {"rot": (30, 0, -6)}, "tail1": {"rot": (-12, 0, 0)}, "tail2": {"rot": (-8, 0, 0)}}),
        (13, {"book": {"rot": (20, 0, 6), "loc": (0, -0.16, 0.02)}, "arm.L": {"rot": (58, 0, 6)},
              "arm.R": {"rot": (36, 0, -8)}, "page.L": {"rot": (0, 0, -16)}, "page.R": {"rot": (0, 0, 16)}}),
    ])
    actions["Summon"] = fp([
        (1,  {}),
        (5,  {"book": {"rot": (-12, 0, 0), "loc": (0, 0, 0.10)}, "head": {"rot": (-12, 0, 0)}, "jaw": {"rot": (-18, 0, 0)},
              "arm.L": {"rot": (-150, 0, 24)}, "arm.R": {"rot": (-150, 0, -24)}, "page.L": {"rot": (0, 0, 38)},
              "page.R": {"rot": (0, 0, -38)}, "crown": {"rot": (-6, 0, 0)}, "flame": {"rot": (-16, 0, 0)}}),
        (9,  {"book": {"rot": (-16, 0, 0), "loc": (0, 0, 0.14)}, "head": {"rot": (-16, 0, 0)}, "jaw": {"rot": (-22, 0, 0)},
              "arm.L": {"rot": (-170, 0, 30)}, "arm.R": {"rot": (-170, 0, -30)}, "page.L": {"rot": (0, 0, 46)},
              "page.R": {"rot": (0, 0, -46)}, "flame": {"rot": (-22, 0, 0)}}),
        (13, {"book": {"rot": (-12, 0, 0), "loc": (0, 0, 0.10)}, "arm.L": {"rot": (-150, 0, 24)},
              "arm.R": {"rot": (-150, 0, -24)}, "page.L": {"rot": (0, 0, 38)}, "page.R": {"rot": (0, 0, -38)}}),
        (17, {}),
    ])
    actions["Hit"] = fp([
        (1,  {}),
        (3,  {"book": {"rot": (-18, 0, 0), "loc": (0, 0.08, 0.06)}, "head": {"rot": (-16, 0, 0)}, "jaw": {"rot": (-12, 0, 0)},
              "arm.L": {"rot": (-28, 0, 26)}, "arm.R": {"rot": (-28, 0, -26)}, "page.L": {"rot": (0, 0, 34)},
              "page.R": {"rot": (0, 0, -34)}, "tail1": {"rot": (14, 0, 0)}, "tail2": {"rot": (10, 0, 0)},
              "crown": {"rot": (-8, 0, 0)}}),
        (5,  {"book": {"rot": (-8, 0, 0), "loc": (0, 0.03, 0.03)}, "head": {"rot": (-6, 0, 0)}, "page.L": {"rot": (0, 0, 14)},
              "page.R": {"rot": (0, 0, -14)}}),
        (9,  {}),
    ])
    actions["Attack"] = actions["Charge"]
    return actions


def build_boss_bones():
    s = 4.05 / 1.555
    def v(x, y, z):
        return (x * s, y * s, z * s)
    # giant skull with glowing cyan eyes
    add_sphere("skull", v(0, -0.01, 1.39), (0.18 * s, 0.175 * s, 0.18 * s), "bone_ivory", "head", segments=16, rings=10)
    add_box("brow_ridge", v(0, -0.16, 1.46), (0.28 * s, 0.06 * s, 0.055 * s), "bone", "head", bevel=0.022 * s)
    add_box("jaw", v(0, -0.10, 1.26), (0.20 * s, 0.16 * s, 0.09 * s), "bone", "head", bevel=0.035 * s)
    for side in (-1, 1):
        add_sphere("socket", v(side * 0.075, -0.155, 1.39), (0.06 * s, 0.04 * s, 0.065 * s), "eye_dark", "head",
                   segments=10, rings=6)
        add_sphere("eye_glow", v(side * 0.075, -0.185, 1.39), (0.038 * s, 0.025 * s, 0.042 * s), "cyan", "head",
                   segments=10, rings=6)
        add_sphere("eye_core", v(side * 0.073, -0.20, 1.39), (0.018 * s, 0.012 * s, 0.02 * s), "cyan_light", "head",
                   segments=8, rings=5)
    add_cone("nose_hole", v(0, -0.195, 1.34), v(0, -0.205, 1.30), 0.03 * s, "eye_dark", "head", segments=8)
    for i in range(-3, 4):
        add_box("tooth_top", v(i * 0.024, -0.18, 1.27), (0.02 * s, 0.025 * s, 0.045 * s), "bone_ivory", "head",
                bevel=0.007 * s)
        add_box("tooth_bot", v(i * 0.024 + 0.01, -0.175, 1.235), (0.018 * s, 0.022 * s, 0.032 * s), "bone", "head",
                bevel=0.006 * s)
    # iron morion helmet with gold band + cyan candle flame on top
    add_sphere("helm", v(0, 0.0, 1.46), (0.205 * s, 0.195 * s, 0.135 * s), "iron_dark", "head", segments=14, rings=8)
    add_cyl("helm_brim", v(0, 0.0, 1.38), v(0, 0.0, 1.44), 0.27 * s, 0.24 * s, "iron", "head", segments=16)
    add_torus("helm_band", v(0, 0.0, 1.51), 0.19 * s, 0.032 * s, "gold", "head", axis=(0, 0, 1), major_seg=16, minor_seg=6)
    add_sphere("helm_rust", v(0.10, -0.08, 1.54), (0.07 * s, 0.065 * s, 0.04 * s), "rust", "head", segments=8, rings=5)
    add_cyl("candle_stub", v(0, 0.0, 1.55), v(0, 0.0, 1.585), 0.045 * s, 0.04 * s, "cyan", "head", segments=8)
    add_sphere("candle_flame", v(0, 0.0, 1.58), (0.04 * s, 0.04 * s, 0.04 * s), "cyan_light", "head", segments=8,
               rings=5)
    # neck + ribcage with dark cavity, spine, pelvis
    add_cyl("neck", v(0, 0, 1.17), v(0, 0, 1.27), 0.05 * s, 0.05 * s, "bone_dark", "head", segments=10)
    add_box("cavity", v(0, 0, 1.08), (0.38 * s, 0.20 * s, 0.30 * s), "eye_dark", "spine", bevel=0.07 * s)
    add_cyl("spine_col", v(0, 0, 0.88), v(0, 0, 1.22), 0.05 * s, 0.05 * s, "bone", "spine", segments=10)
    for z, w in ((1.00, 0.46), (1.09, 0.50), (1.18, 0.46)):
        add_box("rib", v(0, -0.02, z), (w * s, 0.14 * s, 0.045 * s), "bone_ivory", "spine", bevel=0.022 * s)
    add_box("sternum", v(0, -0.10, 1.08), (0.06 * s, 0.05 * s, 0.26 * s), "bone", "spine", bevel=0.018 * s)
    add_box("pelvis", v(0, 0, 0.82), (0.34 * s, 0.20 * s, 0.13 * s), "bone_dark", "hips", bevel=0.045 * s)
    add_box("belt", v(0, 0, 0.84), (0.40 * s, 0.24 * s, 0.09 * s), "leather", "hips", bevel=0.03 * s)
    add_box("buckle", v(0, -0.14, 0.84), (0.12 * s, 0.05 * s, 0.10 * s), "gold", "hips", bevel=0.025 * s)
    # big old keys hanging from the belt
    for side in (-1, 1):
        add_torus("key_ring", v(side * 0.16, -0.14, 0.80), 0.05 * s, 0.02 * s, "gold", "hips", axis=(0, 1, 0),
                  major_seg=12, minor_seg=6)
        add_cyl("key_shaft", v(side * 0.16, -0.15, 0.78), v(side * 0.16, -0.15, 0.62), 0.022 * s, 0.022 * s, "gold_dark",
                "hips", segments=8)
        add_box("key_bit", v(side * 0.16 + 0.04, -0.15, 0.65), (0.07 * s, 0.035 * s, 0.045 * s), "gold", "hips",
                bevel=0.012 * s)
        add_box("key_bit2", v(side * 0.16 + 0.03, -0.15, 0.70), (0.05 * s, 0.03 * s, 0.03 * s), "gold", "hips",
                bevel=0.01 * s)
    # tattered dark guard cloak behind
    add_box("cloak", v(0, 0.20, 0.84), (0.64 * s, 0.06 * s, 0.82 * s), "steel_deep", "spine", bevel=0.035 * s,
            rot=(-5, 0, 0))
    for x, y, z, rz, sz in ((-0.22, 0.24, 0.34, 10, 0.20), (-0.02, 0.25, 0.30, -4, 0.24), (0.20, 0.24, 0.33, -12, 0.20)):
        add_cone("cloak_rag", v(x, y, z + 0.18), v(x * 1.05, y, z - sz), 0.115 * s, "iron_dark", "spine", segments=8)
    # tattered purple sash / cloak inner
    add_box("sash", v(0, 0.16, 0.94), (0.46 * s, 0.05 * s, 0.42 * s), "purple_dark", "spine", bevel=0.03 * s)
    # spiked iron pauldrons
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("pauldron_" + suf, v(side * 0.38, 0, 1.22), (0.22 * s, 0.20 * s, 0.16 * s), "iron_dark",
                   "upper_arm." + suf, segments=14, rings=8)
        add_box("pauldron_plate_" + suf, v(side * 0.40, -0.06, 1.33), (0.30 * s, 0.20 * s, 0.07 * s), "iron",
                "upper_arm." + suf, bevel=0.035 * s, rot=(0, 0, side * 20))
        for dx, dz in ((0.05, 0.10), (-0.07, 0.08), (0.15, 0.02)):
            add_cone("pauldron_spike", v(side * 0.38 + dx, 0, 1.30 + dz * 0.4), v(side * 0.38 + dx * 1.2, 0, 1.50 + dz),
                     0.055 * s, "rust_dark", "upper_arm." + suf, segments=8)
        add_box("pauldron_rust_" + suf, v(side * 0.45, -0.05, 1.27), (0.12 * s, 0.10 * s, 0.05 * s), "rust",
                "upper_arm." + suf, bevel=0.022 * s, rot=(0, 0, side * 20))
    # arms, legs, feet
    for side, suf in ((1, "L"), (-1, "R")):
        add_cyl("upper_arm_" + suf, v(side * 0.36, 0, 1.16), v(side * 0.44, 0, 0.94), 0.06 * s, 0.052 * s, "bone",
                "upper_arm." + suf, segments=10)
        add_sphere("elbow_" + suf, v(side * 0.44, 0, 0.93), (0.07 * s, 0.07 * s, 0.07 * s), "bone_dark",
                   "forearm." + suf, segments=10, rings=6)
        add_cyl("forearm_" + suf, v(side * 0.44, 0, 0.93), v(side * 0.44, 0, 0.66), 0.055 * s, 0.048 * s, "bone",
                "forearm." + suf, segments=10)
        add_sphere("hand_" + suf, v(side * 0.44, -0.01, 0.60), (0.08 * s, 0.07 * s, 0.08 * s), "bone_ivory",
                   "forearm." + suf, segments=10, rings=6)
        add_cyl("thigh_" + suf, v(side * 0.13, 0, 0.76), v(side * 0.13, 0, 0.41), 0.072 * s, 0.06 * s, "bone",
                "thigh." + suf, segments=10)
        add_sphere("knee_" + suf, v(side * 0.13, -0.01, 0.41), (0.07 * s, 0.07 * s, 0.07 * s), "bone_dark",
                   "shin." + suf, segments=10, rings=6)
        add_cyl("shin_" + suf, v(side * 0.13, 0, 0.41), v(side * 0.13, 0, 0.08), 0.06 * s, 0.05 * s, "bone",
                "shin." + suf, segments=10)
        add_box("boot_" + suf, v(side * 0.13, -0.06, 0.09), (0.16 * s, 0.28 * s, 0.11 * s), "iron_dark", "shin." + suf,
                bevel=0.035 * s)
        add_box("greave_" + suf, v(side * 0.13, -0.07, 0.26), (0.15 * s, 0.05 * s, 0.22 * s), "iron", "shin." + suf,
                bevel=0.025 * s)
    # chain wrapped around right arm (-X) ending in a huge steel hook
    hx = -0.44 * s
    for z in (0.90, 0.82, 0.74, 0.66):
        add_torus("arm_chain", (hx, 0, z * s), 0.095 * s, 0.028 * s, "chain", "forearm.R", axis=(0, 0, 1),
                  major_seg=12, minor_seg=6)
    add_cyl("hook_shaft", (hx, -0.02 * s, 0.58 * s), (hx, -0.04 * s, 0.38 * s), 0.05 * s, 0.045 * s, "hook_steel",
            "hand.R", group="Weapon", segments=10)
    add_cyl("hook_curve1", (hx, -0.04 * s, 0.38 * s), (hx - 0.10 * s, -0.04 * s, 0.27 * s), 0.048 * s, 0.042 * s,
            "hook_steel", "hand.R", group="Weapon", segments=10)
    add_cyl("hook_curve2", (hx - 0.10 * s, -0.04 * s, 0.27 * s), (hx - 0.22 * s, -0.04 * s, 0.33 * s), 0.042 * s,
            0.03 * s, "hook_steel", "hand.R", group="Weapon", segments=10)
    add_cone("hook_tip", (hx - 0.22 * s, -0.04 * s, 0.33 * s), (hx - 0.28 * s, -0.04 * s, 0.46 * s), 0.048 * s,
             "hook_steel", "hand.R", group="Weapon", segments=9)
    add_torus("hook_ring", (hx, -0.03 * s, 0.60 * s), 0.07 * s, 0.026 * s, "chain", "hand.R", group="Weapon",
              axis=(0, 0, 1), major_seg=12, minor_seg=6)
    # glowing cyan lantern in left hand (+X)
    gx = 0.44 * s
    add_cyl("lantern_chain", (gx, -0.04 * s, 0.56 * s), (gx, -0.04 * s, 0.42 * s), 0.018 * s, 0.018 * s, "iron_dark",
            "hand.L", group="Weapon", segments=8)
    add_torus("lantern_ring", (gx, -0.04 * s, 0.40 * s), 0.035 * s, 0.016 * s, "gold", "hand.L", group="Weapon",
              axis=(0, 1, 0), major_seg=10, minor_seg=5)
    add_cyl("lantern_top", (gx, -0.04 * s, 0.34 * s), (gx, -0.04 * s, 0.39 * s), 0.14 * s, 0.09 * s, "iron_dark",
            "hand.L", group="Weapon", segments=12)
    add_cyl("lantern_bottom", (gx, -0.04 * s, 0.13 * s), (gx, -0.04 * s, 0.17 * s), 0.12 * s, 0.14 * s, "iron_dark",
            "hand.L", group="Weapon", segments=12)
    add_sphere("lantern_glow", (gx, -0.04 * s, 0.25 * s), (0.10 * s, 0.10 * s, 0.11 * s), "lantern_glow", "hand.L",
               group="Weapon", segments=14, rings=8)
    add_sphere("lantern_core", (gx, -0.04 * s, 0.25 * s), (0.055 * s, 0.055 * s, 0.06 * s), "cyan_light", "hand.L",
               group="Weapon", segments=10, rings=6)
    for ang in (0, 60, 120, 180, 240, 300):
        a = math.radians(ang)
        px, py = gx + math.cos(a) * 0.105 * s, -0.04 * s + math.sin(a) * 0.105 * s
        add_cyl("lantern_post", (px, py, 0.16 * s), (px, py, 0.35 * s), 0.016 * s, 0.016 * s, "iron", "hand.L",
                group="Weapon", segments=6)
    return {
        "height": 4.05, "rig": "BossBonesRig",
        "mesh_names": {"Body": "BossBones_Body", "Weapon": "BossBones_Weapon"},
        "bones": humanoid_bones(s), "actions": lambda rig: humanoid_actions(rig, extra_boss=True),
        "outline": 0.052, "zoom": 1.36,
    }


def build_boss_ceo():
    s = 3.95 / 1.555
    def v(x, y, z):
        return (x * s, y * s, z * s)
    # sharp charcoal pinstripe suit torso
    add_box("suit", v(0, 0, 1.04), (0.48 * s, 0.32 * s, 0.46 * s), "suit", "spine", bevel=0.07 * s)
    add_box("suit_waist", v(0, 0, 0.86), (0.40 * s, 0.27 * s, 0.14 * s), "suit_dark", "hips", bevel=0.04 * s)
    add_box("shirt", v(0, -0.165, 1.11), (0.18 * s, 0.035 * s, 0.34 * s), "white", "spine", bevel=0.02 * s)
    add_box("tie_knot", v(0, -0.19, 1.21), (0.08 * s, 0.035 * s, 0.075 * s), "gold", "spine", bevel=0.02 * s)
    add_box("tie", v(0, -0.19, 1.05), (0.07 * s, 0.03 * s, 0.26 * s), "gold", "spine", bevel=0.016 * s)
    add_box("pocket_square", v(-0.145, -0.185, 1.16), (0.085 * s, 0.025 * s, 0.05 * s), "gold_light", "spine",
            bevel=0.012 * s)
    for side in (-1, 1):
        add_box("lapel", v(side * 0.11, -0.17, 1.14), (0.10 * s, 0.03 * s, 0.28 * s), "suit_dark", "spine",
                bevel=0.02 * s, rot=(0, side * 12, 0))
        for k in range(3):
            add_box("pinstripe", v(side * (0.06 + k * 0.055), -0.172, 1.04), (0.014 * s, 0.02 * s, 0.42 * s),
                    "gold_dark", "spine")
    add_box("belt", v(0, 0, 0.83), (0.43 * s, 0.29 * s, 0.07 * s), "leather", "hips", bevel=0.025 * s)
    add_box("buckle", v(0, -0.155, 0.83), (0.10 * s, 0.04 * s, 0.075 * s), "gold", "hips", bevel=0.018 * s)
    # bat wings behind
    for side, suf in ((1, "L"), (-1, "R")):
        add_box("wing_" + suf, v(side * 0.34, 0.22, 1.12), (0.46 * s, 0.04 * s, 0.36 * s), "purple_dark", "spine",
                bevel=0.05 * s, rot=(0, side * 22, side * 14))
        add_box("wing2_" + suf, v(side * 0.52, 0.22, 1.32), (0.28 * s, 0.035 * s, 0.20 * s), "purple_deep", "spine",
                bevel=0.035 * s, rot=(0, side * 40, side * 14))
        add_box("wing3_" + suf, v(side * 0.42, 0.22, 0.92), (0.26 * s, 0.035 * s, 0.20 * s), "purple_deep", "spine",
                bevel=0.035 * s, rot=(0, side * 12, side * 14))
    # pointed demon tail
    add_cyl("tail1", v(0, 0.15, 0.80), v(0.06, 0.36, 0.66), 0.05 * s, 0.034 * s, "demon_red", "hips", segments=9)
    add_cyl("tail2", v(0.06, 0.36, 0.66), v(0.14, 0.52, 0.74), 0.034 * s, 0.022 * s, "demon_red_dark", "hips",
            segments=9)
    add_cone("tail_tip", v(0.14, 0.52, 0.74), v(0.20, 0.60, 0.86), 0.055 * s, "demon_red_dark", "hips", segments=8)
    # head: red demon executive, slick black hair with gold streak, tall curved horns, pointed ears
    add_cyl("neck", v(0, 0, 1.18), v(0, 0, 1.29), 0.06 * s, 0.06 * s, "demon_red_dark", "head", segments=9)
    add_sphere("head", v(0, -0.02, 1.39), (0.195 * s, 0.185 * s, 0.19 * s), "demon_red", "head", segments=16, rings=10)
    add_sphere("hair", v(0, 0.03, 1.47), (0.205 * s, 0.20 * s, 0.145 * s), "eye_dark", "head", segments=14, rings=8)
    add_box("hair_slick", v(0, 0.10, 1.43), (0.24 * s, 0.18 * s, 0.18 * s), "eye_dark", "head", bevel=0.055 * s)
    add_box("hair_streak", v(0.06, 0.0, 1.54), (0.055 * s, 0.27 * s, 0.045 * s), "gold_light", "head", bevel=0.015 * s,
            rot=(0, 0, -8))
    add_box("jaw", v(0, -0.13, 1.30), (0.17 * s, 0.12 * s, 0.09 * s), "demon_red_dark", "head", bevel=0.035 * s)
    add_box("smirk", v(0.01, -0.19, 1.32), (0.16 * s, 0.035 * s, 0.04 * s), "white", "head", bevel=0.014 * s,
            rot=(0, 0, 4))
    for side in (-1, 1):
        add_sphere("eye_socket", v(side * 0.08, -0.165, 1.41), (0.06 * s, 0.035 * s, 0.05 * s), "eye_dark", "head",
                   segments=10, rings=6)
        add_sphere("eye", v(side * 0.08, -0.19, 1.41), (0.04 * s, 0.024 * s, 0.032 * s), "eye_red", "head",
                   segments=10, rings=6)
        add_box("pupil", v(side * 0.078, -0.212, 1.41), (0.014 * s, 0.018 * s, 0.042 * s), "eye_dark", "head",
                bevel=0.004 * s)
        add_box("brow", v(side * 0.09, -0.185, 1.465), (0.115 * s, 0.035 * s, 0.035 * s), "eye_dark", "head",
                bevel=0.012 * s, rot=(0, 0, side * 18))
        add_cone("ear", v(side * 0.17, 0.0, 1.41), v(side * 0.36, 0.02, 1.49), 0.055 * s, "demon_red", "head",
                 segments=9)
        add_cone("fang", v(side * 0.045, -0.20, 1.325), v(side * 0.05, -0.215, 1.365), 0.022 * s, "white", "head",
                 segments=6)
        # tall curved horns: two segments sweeping up and outward
        add_sphere("horn_base", v(side * 0.11, 0.02, 1.53), (0.07 * s, 0.07 * s, 0.065 * s), "eye_dark", "head",
                   segments=10, rings=6)
        add_cone("horn_mid", v(side * 0.11, 0.02, 1.51), v(side * 0.21, 0.03, 1.56), 0.06 * s, "eye_dark", "head",
                 segments=9)
        add_cone("horn_tip", v(side * 0.21, 0.03, 1.56), v(side * 0.29, 0.03, 1.52), 0.036 * s, "demon_red_dark",
                 "head", segments=8)
    # arms in suit sleeves with gold cufflinks, red hands
    for side, suf in ((1, "L"), (-1, "R")):
        add_sphere("shoulder_" + suf, v(side * 0.27, 0, 1.16), (0.10 * s, 0.10 * s, 0.095 * s), "suit",
                   "upper_arm." + suf, segments=12, rings=6)
        add_cyl("upper_arm_" + suf, v(side * 0.28, 0, 1.13), v(side * 0.42, 0, 0.94), 0.078 * s, 0.066 * s, "suit",
                "upper_arm." + suf, segments=10)
        add_sphere("elbow_" + suf, v(side * 0.42, 0, 0.94), (0.068 * s, 0.068 * s, 0.068 * s), "suit_dark",
                   "forearm." + suf, segments=10, rings=6)
        add_cyl("forearm_" + suf, v(side * 0.42, 0, 0.94), v(side * 0.42, 0, 0.72), 0.066 * s, 0.058 * s, "suit",
                "forearm." + suf, segments=10)
        add_cyl("cuff_" + suf, v(side * 0.42, 0, 0.76), v(side * 0.42, 0, 0.70), 0.068 * s, 0.068 * s, "white",
                "forearm." + suf, segments=10)
        add_sphere("cufflink_" + suf, v(side * 0.465, -0.04, 0.73), (0.028 * s, 0.025 * s, 0.028 * s), "gold",
                   "forearm." + suf, segments=8, rings=5)
        add_sphere("hand_" + suf, v(side * 0.42, -0.02, 0.64), (0.075 * s, 0.065 * s, 0.075 * s), "demon_red",
                   "forearm." + suf, segments=10, rings=6)
        # sharp pinstripe trousers + dress shoes
        add_cyl("thigh_" + suf, v(side * 0.12, 0, 0.80), v(side * 0.12, 0, 0.42), 0.085 * s, 0.072 * s, "suit",
                "thigh." + suf, segments=10)
        add_box("trouser_stripe", v(side * 0.12, -0.08, 0.60), (0.02 * s, 0.02 * s, 0.36 * s), "gold_dark", "thigh." + suf)
        add_sphere("knee_" + suf, v(side * 0.12, -0.01, 0.42), (0.075 * s, 0.075 * s, 0.075 * s), "suit_dark",
                   "shin." + suf, segments=10, rings=6)
        add_cyl("shin_" + suf, v(side * 0.12, 0, 0.42), v(side * 0.12, 0, 0.08), 0.072 * s, 0.062 * s, "suit",
                "shin." + suf, segments=10)
        add_box("shoe_" + suf, v(side * 0.12, -0.07, 0.085), (0.17 * s, 0.30 * s, 0.11 * s), "eye_dark", "shin." + suf,
                bevel=0.035 * s)
        add_sphere("shoe_toe_" + suf, v(side * 0.12, -0.18, 0.095), (0.085 * s, 0.08 * s, 0.055 * s), "eye_dark",
                   "shin." + suf, segments=10, rings=6)
    # glowing golden briefcase in left hand (+X)
    gx = 0.44 * s
    add_box("briefcase", v(0.44, -0.04, 0.44), (0.16 * s, 0.36 * s, 0.28 * s), "gold", "hand.L", group="Weapon",
            bevel=0.045 * s)
    add_box("case_glow", v(0.44, -0.04, 0.44), (0.175 * s, 0.30 * s, 0.22 * s), "gold_light", "hand.L",
            group="Weapon", bevel=0.04 * s)
    add_box("case_seam", v(0.44, -0.04, 0.44), (0.19 * s, 0.37 * s, 0.04 * s), "gold_dark", "hand.L", group="Weapon",
            bevel=0.012 * s)
    add_box("case_clasp", v(0.44, -0.20, 0.46), (0.10 * s, 0.05 * s, 0.08 * s), "gold_light", "hand.L", group="Weapon",
            bevel=0.02 * s)
    add_cyl("case_handle", v(0.44, -0.04, 0.58), v(0.44, -0.04, 0.64), 0.022 * s, 0.022 * s, "gold_dark", "hand.L",
            group="Weapon", segments=8)
    # golden laser pen in right hand (-X) with a short red beam
    hx = -0.42 * s
    add_cyl("pen_body", (hx, -0.02 * s, 0.60 * s), (hx, -0.05 * s, 0.82 * s), 0.035 * s, 0.028 * s, "gold", "hand.R",
            group="Weapon", segments=10)
    add_cyl("pen_grip", (hx, -0.02 * s, 0.58 * s), (hx, -0.015 * s, 0.64 * s), 0.04 * s, 0.037 * s, "gold_dark",
            "hand.R", group="Weapon", segments=10)
    add_sphere("pen_tip", (hx, -0.055 * s, 0.84 * s), (0.03 * s, 0.03 * s, 0.035 * s), "laser_red", "hand.R",
               group="Weapon", segments=10, rings=6)
    add_cone("pen_beam", (hx, -0.06 * s, 0.86 * s), (hx, -0.10 * s, 1.18 * s), 0.045 * s, "laser_red", "hand.R",
             group="Weapon", segments=8)
    add_sphere("pen_beam_core", (hx, -0.07 * s, 0.95 * s), (0.018 * s, 0.018 * s, 0.08 * s), "white", "hand.R",
               group="Weapon", segments=6, rings=4)
    # gold watch / glow accent on right cuff
    add_torus("watch", (hx + 0.05 * s, -0.02 * s, 0.70 * s), 0.072 * s, 0.022 * s, "gold_dark", "forearm.R",
              axis=(1, 0, 0), major_seg=12, minor_seg=6)
    return {
        "height": 3.95, "rig": "BossCeoRig",
        "mesh_names": {"Body": "BossCeo_Body", "Weapon": "BossCeo_Weapon"},
        "bones": humanoid_bones(s), "actions": lambda rig: humanoid_actions(rig, extra_boss=True),
        "outline": 0.050, "zoom": 1.36,
    }


BUILDERS = {
    "mudling": build_mudling,
    "boss_mud": build_boss_mud,
    "skeleton": build_skeleton,
    "crypt_skeleton": build_crypt_skeleton,
    "rust_knight": build_rust_knight,
    "acid_slime": build_acid_slime,
    "oil_blob": build_oil_blob,
    "gold_slime": build_gold_slime,
    "rat": build_rat,
    "food_scrap": build_food_scrap,
    "cursed_book": build_cursed_book,
    "dust_wraith": build_dust_wraith,
    "spike_imp": build_spike_imp,
    "boil_goblin": build_boil_goblin,
    "armor_scrap": build_armor_scrap,
    "boss_feast": build_boss_feast,
    "boss_clank": build_boss_clank,
    "boss_boils": build_boss_boils,
    "boss_lich": build_boss_lich,
    "boss_bones": build_boss_bones,
    "boss_ceo": build_boss_ceo,
}


# ---------------------------------------------------------------------------
# Export + render
# ---------------------------------------------------------------------------

def export_glb(rig, meshes, path):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for m in meshes.values():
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
        print("[char] glTF export retry:", exc)
        for k in ("export_anim_slide_to_zero", "export_optimize_animation_size", "export_nla_strips", "export_action_filter"):
            kw.pop(k, None)
        bpy.ops.export_scene.gltf(**kw)
    return path


def setup_render(scene):
    world = bpy.data.worlds.new("CharWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    for wanted in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        if wanted in engines:
            scene.render.engine = wanted
            break
    else:
        try:
            scene.render.engine = "BLENDER_EEVEE"
        except Exception as exc:
            print("[char] engine fallback:", exc)
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.filter_size = 0.9
    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    try:
        scene.display_settings.display_device = "sRGB"
    except Exception:
        pass
    ee = getattr(scene, "eevee", None)
    if ee is not None:
        for attr, val in (("taa_render_samples", 16), ("use_raytracing", False), ("use_gtao", False),
                          ("use_shadows", False), ("use_bloom", False)):
            if hasattr(ee, attr):
                try:
                    setattr(ee, attr, val)
                except Exception:
                    pass
    cam_data = bpy.data.cameras.new("CharCam")
    cam_data.type = "ORTHO"
    cam = bpy.data.objects.new("CharCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def place_camera(cam, height, yaw_deg, pitch_deg=16.0, zoom=1.22):
    target = Vector((0.0, 0.0, height * 0.5))
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    dist = max(height * 3.0, 4.0)
    offset = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch))) * dist
    cam.location = target + offset
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = height * zoom
    cam.data.clip_start = 0.01
    cam.data.clip_end = 200.0


def render_shot(scene, cam, height, yaw, pitch, path, zoom=1.22):
    place_camera(cam, height, yaw, pitch, zoom)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    t0 = time.time()
    clear_scene()
    build_palette()
    PARTS.clear()
    global DETAIL
    DETAIL = 1.0
    scene = bpy.context.scene
    cfg = BUILDERS[CHARACTER]()
    rig_name = cfg["rig"]
    rig = build_armature(rig_name, cfg["bones"])
    # geometry builder functions already added parts into PARTS (before armature build)
    meshes = finalize_meshes(rig, cfg["mesh_names"], outline=cfg.get("outline", 0.025),
                             outlines=cfg.get("outlines"), target_tris=cfg.get("target_tris"))
    specs = cfg["actions"](rig)
    actions = {name: make_action(rig, name, frames) for name, frames in specs.items()}
    # leave Idle assigned
    if "Idle" in actions:
        set_action(rig, actions["Idle"])
    reset_pose(rig)
    scene.frame_set(1)

    blend_path = os.path.join(OUT_DIR, CHARACTER + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    glb_path = os.path.join(OUT_DIR, CHARACTER + ".glb")
    export_glb(rig, meshes, glb_path)

    # validate GLB structure using pure python
    with open(glb_path, "rb") as fh:
        data = fh.read()
    import json as _json
    import struct as _struct
    magic, ver, total = _struct.unpack("<4sII", data[:12])
    jlen, jtype = _struct.unpack("<II", data[12:20])
    gltf = _json.loads(data[20:20 + jlen].decode("utf-8"))
    anim_names = [a.get("name") for a in gltf.get("animations", [])]
    mesh_names = [m.get("name") for m in gltf.get("meshes", [])]
    skin_count = len(gltf.get("skins", []))
    joints = len(gltf["skins"][0]["joints"]) if gltf.get("skins") else 0
    nodes = gltf.get("nodes", [])
    tris = 0
    for m in gltf.get("meshes", []):
        for p in m.get("primitives", []):
            acc = gltf["accessors"][p["indices"]] if "indices" in p else None
            if acc:
                tris += acc.get("count", 0) // 3
    print(f"[char] {CHARACTER} glb={len(data)}B meshes={mesh_names} skins={skin_count} joints={joints} "
          f"anims={anim_names} tris={tris} materials={len(gltf.get('materials', []))}")

    cam = setup_render(scene)
    height = cfg["height"]
    zoom = cfg.get("zoom", 1.24)
    pitch = cfg.get("pitch", 32.0)
    renders = []
    def shot(name, action, frame, yaw, pitch=pitch, zoom=zoom):
        if action in actions:
            set_action(rig, actions[action])
        scene.frame_set(frame)
        path = os.path.join(RENDER_DIR, name + ".png")
        render_shot(scene, cam, height, yaw, pitch, path, zoom)
        renders.append(path)

    # 4 turnaround views share the same isometric-style camera elevation (pitch) and framing
    shot("front", "Idle", 1, 0)
    shot("three_quarter", "Idle", 1, 45)
    shot("side", "Idle", 1, 90)
    shot("back", "Idle", 1, 180)
    shot("pose_move", "Move", 7, 35)
    shot("pose_attack", "Attack", 5, 35)
    shot("pose_hit", "Hit", 3, 35)
    if "Windup" in actions:
        shot("pose_windup", "Windup", 9, 35)
        shot("pose_charge", "Charge", 5, 35)
        shot("pose_summon", "Summon", 9, 35)
    if "Intro" in actions:
        shot("pose_intro", "Intro", 9, 35)
    print(f"[char] {CHARACTER} done in {time.time() - t0:.1f}s renders={len(renders)}")


main()
