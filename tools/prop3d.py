#!/usr/bin/env python3
"""Deterministic 3D SDF sculpting + cel-shading renderer for 0xTREAM props.

One scene definition feeds:
  * the four true orthographic views (Top / Side / Front / Back) assembled
    into the 4-view sheet used by tools/generate_prop_views.py;
  * true horizontal cross-sections for the 28-36 slice vertical strips built
    by tools/views_to_slices.py (palette locked, 1px outline shading);
  * the large 512x512 angled ~50 degree stacked 2.5D preview used as AFTER.

Style matches the BEFORE artwork: bold dark-ink outline (#1B1226), 3-tone
cel fills and locked #8B5CF6 purple / #F59E0B gold accents.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageFilter

INK = "#1B1226"
PURPLE = "#8B5CF6"
GOLD = "#F59E0B"


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def rgb_hex(c) -> str:
    return "#%02X%02X%02X" % (int(c[0]), int(c[1]), int(c[2]))


def rot_matrix(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> np.ndarray:
    """Euler degrees (X then Y then Z) -> 3x3 local-to-world rotation."""
    ax, ay, az = np.radians([rx, ry, rz])
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return Rz @ Ry @ Rx


# ---------------------------------------------------------------------------
# 2D helpers (used by extruded polygon SDF)
# ---------------------------------------------------------------------------

def sd_polygon2d(px: np.ndarray, py: np.ndarray, verts) -> np.ndarray:
    """Signed distance to a simple 2D polygon (vectorised over px, py)."""
    v = np.asarray(verts, dtype=np.float64)
    n = len(v)
    d2 = np.full(px.shape, 1e18, dtype=np.float64)
    inside = np.zeros(px.shape, dtype=bool)
    for i in range(n):
        xi, yi = v[i]
        xj, yj = v[(i + 1) % n]
        ex, ey = xj - xi, yj - yi
        wx, wy = px - xi, py - yi
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-18), 0.0, 1.0)
        bx, by = wx - ex * t, wy - ey * t
        d2 = np.minimum(d2, bx * bx + by * by)
        cond = ((yi > py) != (yj > py)) & (px < ex * (py - yi) / (ey + 1e-18) + xi)
        inside ^= cond
    d = np.sqrt(d2)
    return np.where(inside, -d, d)


def star_verts(outer: float, inner: float, points: int = 4, phase: float = 0.0):
    verts = []
    for i in range(points * 2):
        ang = phase + i * math.pi / points
        r = outer if i % 2 == 0 else inner
        verts.append((math.cos(ang) * r, math.sin(ang) * r))
    return verts


def arch_verts(w: float, h: float, shoulder: float = 0.0, steps: int = 10):
    """Rounded-point gothic arch polygon in local XY (origin bottom-centre)."""
    pts = [(-w / 2, 0.0), (w / 2, 0.0)]
    # right side ascending into an arch that peaks at (0, h)
    ys = shoulder + (h - shoulder) * np.linspace(0.0, 1.0, steps)
    right = []
    for i, y in enumerate(ys):
        t = (y - shoulder) / max(1e-6, (h - shoulder))
        x = (w / 2) * math.sqrt(max(0.0, 1.0 - t ** 2.2))
        right.append((x, y))
    left = [(-x, y) for (x, y) in reversed(right)]
    return pts + right + left


# ---------------------------------------------------------------------------
# Primitive SDF evaluation (local coordinates, arrays shape (M,))
# ---------------------------------------------------------------------------

def eval_sdf(prim: "Prim", x, y, z):
    typ = prim.typ
    p = prim.params
    if typ == "ellipsoid":
        rx, ry, rz = p["radii"]
        qx, qy, qz = x / rx, y / ry, z / rz
        k0 = np.sqrt(qx * qx + qy * qy + qz * qz)
        k1 = np.sqrt((qx / rx) ** 2 + (qy / ry) ** 2 + (qz / rz) ** 2)
        k1 = np.maximum(k1, 1e-9)
        return k0 * (k0 - 1.0) / k1
    if typ == "round_box":
        hx, hy, hz = p["half"]
        r = p.get("radius", 0.0)
        qx = np.abs(x) - (hx - r)
        qy = np.abs(y) - (hy - r)
        qz = np.abs(z) - (hz - r)
        outside = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
        inside = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0.0)
        return outside + inside - r
    if typ == "cylinder":
        rad, hh = p["radius"], p["half_h"]
        dx = np.sqrt(x * x + z * z) - rad
        dy = np.abs(y) - hh
        return np.minimum(np.maximum(dx, dy), 0.0) + np.sqrt(
            np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2
        )
    if typ == "capsule":
        rad, hh = p["radius"], p["half_h"]
        qy = np.maximum(np.abs(y) - hh, 0.0)
        return np.sqrt(x * x + z * z + qy * qy) - rad
    if typ == "cone":
        r1, r2, h = p["r1"], p["r2"], p["half_h"]
        qx = np.sqrt(x * x + z * z)
        k1x, k1y = r2, h
        k2x, k2y = r2 - r1, 2.0 * h
        cax = qx - np.minimum(qx, np.where(y < 0.0, r1, r2))
        cay = np.abs(y) - h
        t = np.clip(((k1x - qx) * k2x + (k1y - y) * k2y) / (k2x * k2x + k2y * k2y + 1e-18), 0.0, 1.0)
        cbx = qx - k1x + k2x * t
        cby = y - k1y + k2y * t
        s = np.where((cbx < 0.0) & (cay < 0.0), -1.0, 1.0)
        return s * np.sqrt(np.minimum(cax * cax + cay * cay, cbx * cbx + cby * cby))
    if typ == "torus":
        R, r = p["R"], p["r"]
        qx = np.sqrt(x * x + z * z) - R
        return np.sqrt(qx * qx + y * y) - r
    if typ == "extrude":
        d2 = sd_polygon2d(x, y, p["verts"])
        dz = np.abs(z) - p["half_depth"]
        return np.minimum(np.maximum(d2, dz), 0.0) + np.sqrt(
            np.maximum(d2, 0) ** 2 + np.maximum(dz, 0) ** 2
        )
    raise ValueError(f"unknown primitive type {typ}")


def prim_bounds(prim: "Prim") -> tuple[np.ndarray, np.ndarray]:
    typ, p = prim.typ, prim.params
    if typ == "ellipsoid":
        hx, hy, hz = p["radii"]
    elif typ == "round_box":
        hx, hy, hz = p["half"]
    elif typ in ("cylinder", "capsule"):
        hx = hy = hz = max(p["radius"], p["half_h"])
    elif typ == "cone":
        hx = hy = hz = math.hypot(max(p["r1"], p["r2"]), p["half_h"])
    elif typ == "torus":
        hx = hy = hz = p["R"] + p["r"]
    elif typ == "extrude":
        xs = [v[0] for v in p["verts"]]
        ys = [v[1] for v in p["verts"]]
        hx = max(abs(min(xs)), abs(max(xs)))
        hy = max(abs(min(ys)), abs(max(ys)))
        hz = p["half_depth"]
    else:
        hx = hy = hz = 1.0
    # Local AABB corners transformed to world, then take AABB
    corners = np.array(
        [[sx * hx, sy * hy, sz * hz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
        dtype=np.float64,
    ) @ prim.R.T + prim.center
    return corners.min(axis=0), corners.max(axis=0)


@dataclass
class Prim:
    typ: str
    center: np.ndarray
    R: np.ndarray
    params: dict
    mat: str
    group: str
    radius: float = 1.0

    def finalize(self):
        lo, hi = prim_bounds(self)
        self.aabb_min, self.aabb_max = lo, hi
        self.center_b = 0.5 * (lo + hi)
        self.radius = float(np.linalg.norm(hi - lo) * 0.5)
        return self


@dataclass
class Scene:
    name: str
    materials: dict = field(default_factory=dict)
    prims: list = field(default_factory=list)
    _gid: int = 0
    _groups: dict = field(default_factory=dict)

    def mat(self, name, base, light=None, dark=None):
        light = light or base
        dark = dark or base
        self.materials[name] = {
            "base": hex_rgb(base),
            "light": hex_rgb(light),
            "dark": hex_rgb(dark),
            "base_hex": base.upper(),
        }
        return self

    def _group(self, group):
        if group is None:
            self._gid += 1
            return self._gid
        if group not in self._groups:
            self._gid += 1
            self._groups[group] = self._gid
        return self._groups[group]

    def _add(self, typ, center, R, params, mat, group):
        if mat not in self.materials:
            raise KeyError(f"material {mat!r} not defined in scene {self.name}")
        pr = Prim(typ, np.asarray(center, dtype=np.float64), R, params, mat, self._group(group)).finalize()
        self.prims.append(pr)
        return pr

    # -- builders ----------------------------------------------------------
    def ell(self, center, radii, mat, rot=(0, 0, 0), group=None):
        return self._add("ellipsoid", center, rot_matrix(*rot), {"radii": tuple(radii)}, mat, group)

    def box(self, center, half, mat, radius=0.0, rot=(0, 0, 0), group=None):
        return self._add("round_box", center, rot_matrix(*rot), {"half": tuple(half), "radius": radius}, mat, group)

    def cyl(self, center, radius, half_h, mat, rot=(0, 0, 0), group=None):
        return self._add("cylinder", center, rot_matrix(*rot), {"radius": radius, "half_h": half_h}, mat, group)

    def cap(self, center, radius, half_h, mat, rot=(0, 0, 0), group=None):
        return self._add("capsule", center, rot_matrix(*rot), {"radius": radius, "half_h": half_h}, mat, group)

    def cone(self, center, r1, r2, half_h, mat, rot=(0, 0, 0), group=None):
        return self._add("cone", center, rot_matrix(*rot), {"r1": r1, "r2": r2, "half_h": half_h}, mat, group)

    def torus(self, center, R, r, mat, rot=(0, 0, 0), group=None):
        return self._add("torus", center, rot_matrix(*rot), {"R": R, "r": r}, mat, group)

    def extrude(self, center, verts, half_depth, mat, rot=(0, 0, 0), group=None):
        return self._add("extrude", center, rot_matrix(*rot), {"verts": tuple(verts), "half_depth": half_depth}, mat, group)

    def star(self, center, outer, inner, half_depth, mat, points=4, phase=math.pi / 2, rot=(0, 0, 0), group=None):
        return self.extrude(center, star_verts(outer, inner, points, phase), half_depth, mat, rot=rot, group=group)

    # -- info --------------------------------------------------------------
    def face_palette(self):
        """Ordered unique palette (hex) for palette locking: ink + all material tones."""
        out = [INK.upper(), PURPLE.upper(), GOLD.upper()]
        for m in self.materials.values():
            for k in ("base_hex",):
                if m[k] not in out:
                    out.append(m[k])
            for k in ("light", "dark"):
                hx = rgb_hex(m[k]).upper()
                if hx not in out:
                    out.append(hx)
        return out

    def palette_rgb(self):
        return np.array([hex_rgb(h) for h in self.face_palette()], dtype=np.int32)

    def bbox(self):
        lo = np.min([p.aabb_min for p in self.prims], axis=0)
        hi = np.max([p.aabb_max for p in self.prims], axis=0)
        return lo, hi


# ---------------------------------------------------------------------------
# Camera / rendering
# ---------------------------------------------------------------------------

def camera_basis(view: str, yaw_deg: float = 28.0, elev_deg: float = 50.0):
    if view == "front":
        c = np.array([0.0, 0.0, 1.0])
        f = -c
        r = np.array([1.0, 0.0, 0.0])
        u = np.array([0.0, 1.0, 0.0])
        return c, f, r, u
    if view == "back":
        return np.array([0.0, 0.0, -1.0]), np.array([0.0, 0.0, 1.0]), np.array([-1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
    if view == "side":
        return np.array([1.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0]), np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0])
    if view == "top":
        # Top-down: +X right, +Z (front) down, looking along -Y.
        return np.array([0.0, 1.0, 0.0]), np.array([0.0, -1.0, 0.0]), np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, -1.0])
    if view == "iso":
        yaw, elev = math.radians(yaw_deg), math.radians(elev_deg)
        c = np.array([math.sin(yaw) * math.cos(elev), math.sin(elev), math.cos(yaw) * math.cos(elev)])
        f = -c
        r = np.cross(f, np.array([0.0, 1.0, 0.0]))
        r = r / np.linalg.norm(r)
        u = np.cross(r, f)
        return c, f, r, u
    raise ValueError(view)


def _project_span(scene: Scene, views, center: np.ndarray, margin: float = 1.16) -> float:
    lo, hi = scene.bbox()
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    best = 0.0
    for view in views:
        c, f, r, u = camera_basis(view)
        rel = corners - center
        sx = rel @ r
        sy = rel @ u
        best = max(best, (sx.max() - sx.min()), (sy.max() - sy.min()))
    return best * margin


def _march_prim(prim: Prim, ox, oy, oz, fx, fy, fz, tmax_scene=8.0):
    """Ray-march a single primitive over arrays of rays (world ray origin + dir f).

    Returns (hit_mask, t_hit) with t along the world ray.
    """
    # bounding sphere intersection
    cx, cy, cz = prim.center_b
    ocx, ocy, ocz = ox - cx, oy - cy, oz - cz
    b = ocx * fx + ocy * fy + ocz * fz
    cc = ocx * ocx + ocy * ocy + ocz * ocz - prim.radius * prim.radius
    disc = b * b - cc
    ok = disc > 0.0
    if not np.any(ok):
        return np.zeros(ox.shape, dtype=bool), np.zeros(ox.shape, dtype=np.float64)
    sq = np.sqrt(np.where(ok, disc, 0.0))
    t0 = np.where(ok, -b - sq, 0.0)
    t1 = np.where(ok, -b + sq, 0.0)
    ok &= t1 > 0.0
    t0 = np.maximum(t0, 0.0)
    ok &= t0 < tmax_scene
    if not np.any(ok):
        return np.zeros(ox.shape, dtype=bool), np.zeros(ox.shape, dtype=np.float64)

    idx = np.nonzero(ok)[0]
    o = np.stack([ox[idx], oy[idx], oz[idx]], axis=1)
    f = np.array([fx, fy, fz], dtype=np.float64)
    t = t0[idx].copy()
    t_end = np.minimum(t1[idx], tmax_scene)
    R = prim.R
    ctr = prim.center
    # local origin (constant) and local dir
    lo = (o - ctr) @ R
    ld = f @ R
    active = np.ones(idx.shape[0], dtype=bool)
    hit_t = np.zeros(idx.shape[0], dtype=np.float64)
    eps = 0.0012
    for _ in range(72):
        act = np.nonzero(active)[0]
        if act.size == 0:
            break
        tt = t[act]
        px = lo[act, 0] + ld[0] * tt
        py = lo[act, 1] + ld[1] * tt
        pz = lo[act, 2] + ld[2] * tt
        d = eval_sdf(prim, px, py, pz)
        hit = d < eps
        if np.any(hit):
            ha = act[hit]
            hit_t[ha] = t[ha]
            active[ha] = False
        miss = (~hit) & (d > 0.0)
        if np.any(miss):
            ma = act[miss]
            t[ma] = t[ma] + np.maximum(d[miss] * 0.78, 0.0015)
            gone = t[ma] > t_end[ma]
            if np.any(gone):
                active[ma[gone]] = False
        # points with negative sdf (entered due to step) also count as hit
        neg = (~hit) & (d <= 0.0)
        if np.any(neg):
            na = act[neg]
            hit_t[na] = t[na]
            active[na] = False

    res_hit = np.zeros(ox.shape, dtype=bool)
    res_t = np.zeros(ox.shape, dtype=np.float64)
    good = hit_t > 0.0
    res_hit[idx[good]] = True
    res_t[idx[good]] = hit_t[good]
    return res_hit, res_t


def _normal_world(prim: Prim, p_world: np.ndarray):
    """Central-difference SDF gradient in local space, rotated to world."""
    local = (p_world - prim.center) @ prim.R
    e = 0.0022
    g = np.zeros_like(local)
    for axis in range(3):
        dp = np.zeros(3)
        dp[axis] = e
        d1 = eval_sdf(prim, local[:, 0] + dp[0], local[:, 1] + dp[1], local[:, 2] + dp[2])
        d0 = eval_sdf(prim, local[:, 0] - dp[0], local[:, 1] - dp[1], local[:, 2] - dp[2])
        g[:, axis] = (d1 - d0) / (2 * e)
    n = g @ prim.R.T
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.maximum(ln, 1e-9)
    return n


def quantize_rgba(img: Image.Image, palette_rgb: np.ndarray) -> Image.Image:
    """Palette-lock RGB of every non-transparent pixel; alpha preserved."""
    arr = np.asarray(img.convert("RGBA")).copy()
    h, w = arr.shape[:2]
    alpha = arr[..., 3]
    mask = alpha > 0
    if np.any(mask):
        rgb = arr[mask, :3].astype(np.int32)
        # nearest palette colour (squared euclidean)
        d = ((rgb[:, None, :] - palette_rgb[None, :, :]) ** 2).sum(axis=2)
        nearest = d.argmin(axis=1)
        arr[mask, :3] = palette_rgb[nearest].astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def render_scene(
    scene: Scene,
    view: str,
    size: int = 512,
    supersample: int = 2,
    center: np.ndarray | None = None,
    span: float | None = None,
    margin: float = 1.16,
    yaw_deg: float = 28.0,
    elev_deg: float = 50.0,
    outline: bool = True,
    ink_scale: float = 1.0,
    palette_lock: bool = True,
    add_slice_lines: bool = False,
) -> Image.Image:
    """Render one view of the scene with cel shading + bold ink outlines."""
    if center is None:
        lo, hi = scene.bbox()
        center = 0.5 * (lo + hi)
    if span is None:
        span = _project_span(scene, [view], center, margin=margin)
    c, f, r, u = camera_basis(view, yaw_deg, elev_deg)
    N = size * supersample
    # light from camera upper-left-front
    L = r * (-0.415) + u * 0.652 + c * 0.652
    L = L / np.linalg.norm(L)

    # pixel grid -> world rays in plane at center
    xs = ((np.arange(N) + 0.5) / N - 0.5) * span
    ys = (0.5 - (np.arange(N) + 0.5) / N) * span
    SX, SY = np.meshgrid(xs, ys)
    plane = (
        center[None, None, :]
        + SX[..., None] * r[None, None, :]
        + SY[..., None] * u[None, None, :]
    )
    origin = plane - f[None, None, :] * 5.0

    zbuf = np.full((N, N), np.inf, dtype=np.float64)
    pid = np.full((N, N), -1, dtype=np.int32)
    nx = np.zeros((N, N), dtype=np.float32)
    ny = np.zeros((N, N), dtype=np.float32)
    nz = np.zeros((N, N), dtype=np.float32)

    for pi, prim in enumerate(scene.prims):
        # quick screen-space bbox from world AABB corners
        lo, hi = prim.aabb_min, prim.aabb_max
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        rel = corners - center
        sx = (rel @ r) / span + 0.5
        sy = 0.5 - (rel @ u) / span
        # add bounding sphere padding in pixels
        pad = prim.radius / span
        ix0 = max(0, int(math.floor((sx.min() - pad) * N)) - 1)
        ix1 = min(N, int(math.ceil((sx.max() + pad) * N)) + 1)
        iy0 = max(0, int(math.floor((sy.min() - pad) * N)) - 1)
        iy1 = min(N, int(math.ceil((sy.max() + pad) * N)) + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ox = origin[iy0:iy1, ix0:ix1, 0].ravel()
        oy = origin[iy0:iy1, ix0:ix1, 1].ravel()
        oz = origin[iy0:iy1, ix0:ix1, 2].ravel()
        hit, t = _march_prim(prim, ox, oy, oz, f[0], f[1], f[2], tmax_scene=12.0)
        if not np.any(hit):
            continue
        sub = zbuf[iy0:iy1, ix0:ix1].ravel()
        upd = hit & (t < sub - 1e-5)
        if not np.any(upd):
            continue
        hy, hx = np.nonzero(upd.reshape(iy1 - iy0, ix1 - ix0))
        hy += iy0
        hx += ix0
        tt = t[upd]
        # world hit points
        p_world = origin[hy, hx, :] + f[None, :] * tt[:, None]
        n_world = _normal_world(prim, p_world)
        # flip normal to face the camera (outward should oppose ray dir)
        facing = n_world @ f
        flip = facing > 0.0
        n_world[flip] *= -1.0
        zbuf[hy, hx] = tt
        pid[hy, hx] = pi
        nx[hy, hx] = n_world[:, 0]
        ny[hy, hx] = n_world[:, 1]
        nz[hy, hx] = n_world[:, 2]

    hit = pid >= 0
    rgba = np.zeros((N, N, 4), dtype=np.uint8)
    if np.any(hit):
        hy, hx = np.nonzero(hit)
        pids = pid[hy, hx]
        dots = nx[hy, hx] * L[0] + ny[hy, hx] * L[1] + nz[hy, hx] * L[2]
        # materials per pixel
        mat_names = np.array([p.mat for p in scene.prims], dtype=object)
        pmat = mat_names[pids]
        bases = np.array([scene.materials[m]["base"] for m in pmat], dtype=np.uint8)
        lights = np.array([scene.materials[m]["light"] for m in pmat], dtype=np.uint8)
        darks = np.array([scene.materials[m]["dark"] for m in pmat], dtype=np.uint8)
        tone = np.where(dots > 0.72, 2, np.where(dots > 0.08, 1, 0))
        cols = np.where((tone == 2)[:, None], lights, np.where((tone == 1)[:, None], bases, darks))
        rgba[hy, hx, :3] = cols
        rgba[hy, hx, 3] = 255

    # optional subtle slice banding on exposed side walls (1px shading lines)
    if add_slice_lines and np.any(hit):
        # vertical world-y bands derived from 32 slice levels
        lo, hi = scene.bbox()
        ys_hit = np.zeros((N, N), dtype=np.float32)
        # approximate world y from screen y and hit point: not stored; skip cost by using depth
        # (kept optional; slicer already draws 1px outline shading per slice)
        pass

    # ---- bold ink outline mask ------------------------------------------
    if outline and np.any(hit):
        group_map = np.full((N, N), -1, dtype=np.int32)
        for pi, prim in enumerate(scene.prims):
            m = pid == pi
            if np.any(m):
                group_map[m] = prim.group
        hit_img = Image.fromarray((hit * 255).astype(np.uint8), "L")
        # resolution-relative bold ink stroke (≈ +-5px final at 512/SS2)
        k = (N / 1024.0) * ink_scale
        r_out = max(1, int(round(7.0 * k)))
        r_in = max(1, int(round(5.0 * k)))
        dil = np.asarray(hit_img.filter(ImageFilter.MaxFilter(2 * r_out + 1))) > 127
        ero = np.asarray(hit_img.filter(ImageFilter.MinFilter(2 * r_in + 1))) > 127
        sil_ink = dil & ~ero

        # group boundaries (inner lines): base edge then dilate
        edge = np.zeros((N, N), dtype=bool)
        g = group_map
        edge[1:, :] |= g[1:, :] != g[:-1, :]
        edge[:-1, :] |= g[:-1, :] != g[1:, :]
        edge[:, 1:] |= g[:, 1:] != g[:, :-1]
        edge[:, :-1] |= g[:, :-1] != g[:, 1:]
        edge &= hit
        r_inner = max(1, int(round(3.5 * k)))
        edge_img = Image.fromarray((edge * 255).astype(np.uint8), "L")
        inner_ink = (np.asarray(edge_img.filter(ImageFilter.MaxFilter(2 * r_inner + 1))) > 127) & dil

        ink_mask = sil_ink | inner_ink
        rgba[ink_mask, 0] = 0x1B
        rgba[ink_mask, 1] = 0x12
        rgba[ink_mask, 2] = 0x26
        rgba[ink_mask, 3] = 255

    out = Image.fromarray(rgba, "RGBA")
    if supersample > 1:
        out = out.resize((size, size), Image.Resampling.BOX)
    if palette_lock:
        out = quantize_rgba(out, scene.palette_rgb())
    return out


# ---------------------------------------------------------------------------
# Auto-framed orthographic / isometric prop render
# ---------------------------------------------------------------------------

def frame_prop(
    scene: Scene,
    view: str,
    size: int = 512,
    supersample: int = 2,
    target_fill: float = 0.85,
    yaw_deg: float = 26.0,
    elev_deg: float = 50.0,
    ink_scale: float = 1.0,
    palette_lock: bool = True,
    probe: int = 160,
) -> Image.Image:
    """Render a view auto-centred and auto-scaled so the prop fills the frame."""
    lo, hi = scene.bbox()
    center = 0.5 * (lo + hi)
    span = _project_span(scene, [view], center, margin=1.16)
    p = render_scene(
        scene, view, size=probe, supersample=1, center=center, span=span,
        yaw_deg=yaw_deg, elev_deg=elev_deg, outline=False, palette_lock=False,
    )
    a = np.asarray(p)[..., 3] > 24
    ys, xs = np.nonzero(a)
    if xs.size:
        x0, x1 = float(xs.min()), float(xs.max() + 1)
        y0, y1 = float(ys.min()), float(ys.max() + 1)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        _, _, r, u = camera_basis(view, yaw_deg, elev_deg)
        center = center + r * ((cx - probe * 0.5) * span / probe) + u * (-(cy - probe * 0.5) * span / probe)
        fill = max(x1 - x0, y1 - y0) / probe
        if fill > 1e-3:
            span *= fill / target_fill
    return render_scene(
        scene, view, size=size, supersample=supersample, center=center, span=span,
        yaw_deg=yaw_deg, elev_deg=elev_deg, ink_scale=ink_scale, palette_lock=palette_lock,
    )


def frame_prop_views(
    scene: Scene,
    views,
    size: int = 512,
    supersample: int = 2,
    target_fill: float = 0.84,
    probe: int = 160,
    ink_scale: float = 1.0,
    palette_lock: bool = True,
) -> dict:
    """Render several orthographic views at a shared world-to-pixel scale.

    Each view is centred on its own projected silhouette, but every view uses
    the same ``span`` (world units across the frame) so the turnaround sheet
    keeps true relative proportions (e.g. the top view of a tall throne is
    small, not blown up to fill its quadrant).
    """
    lo, hi = scene.bbox()
    center0 = 0.5 * (lo + hi)
    centers = {}
    extents = {}
    for view in views:
        center = center0.copy()
        span = _project_span(scene, [view], center, margin=1.16)
        p = render_scene(
            scene, view, size=probe, supersample=1, center=center, span=span,
            outline=False, palette_lock=False,
        )
        a = np.asarray(p)[..., 3] > 24
        ys, xs = np.nonzero(a)
        if xs.size:
            x0, x1 = float(xs.min()), float(xs.max() + 1)
            y0, y1 = float(ys.min()), float(ys.max() + 1)
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            _, _, r, u = camera_basis(view)
            center = center + r * ((cx - probe * 0.5) * span / probe) + u * (-(cy - probe * 0.5) * span / probe)
            extents[view] = max(x1 - x0, y1 - y0) * span / probe
        else:
            extents[view] = span
        centers[view] = center
    common_span = max(extents.values()) / target_fill
    out = {}
    for view in views:
        out[view] = render_scene(
            scene, view, size=size, supersample=supersample, center=centers[view],
            span=common_span, ink_scale=ink_scale, palette_lock=palette_lock,
        )
    return out


# ---------------------------------------------------------------------------
# True horizontal cross-sections (slices) directly from the 3D scene
# ---------------------------------------------------------------------------

def tight_y_range(scene: Scene, grid: int = 96, samples: int = 64) -> tuple[float, float]:
    """Find the true occupied vertical (Y) range by coarse SDF probing.

    Primitive AABBs are intentionally conservative for rotated tori/cones, so
    slicing across raw AABBs wastes slices on empty air. Probing a coarse grid
    gives the real bottom/top so all 28-36 slices cut actual geometry.
    """
    lo, hi = scene.bbox()
    ys = np.linspace(lo[1], hi[1], samples)
    xs = np.linspace(lo[0], hi[0], grid)
    zs = np.linspace(lo[2], hi[2], grid)
    GX, GZ = np.meshgrid(xs, zs)
    gx = GX.ravel()
    gz = GZ.ravel()
    occ = np.zeros(samples, dtype=bool)
    for yi, y in enumerate(ys):
        py = np.full_like(gx, y)
        for prim in scene.prims:
            if y < prim.aabb_min[1] - 1e-6 or y > prim.aabb_max[1] + 1e-6:
                continue
            mask = (
                (gx >= prim.aabb_min[0] - 1e-6) & (gx <= prim.aabb_max[0] + 1e-6)
                & (gz >= prim.aabb_min[2] - 1e-6) & (gz <= prim.aabb_max[2] + 1e-6)
            )
            idx = np.nonzero(mask)[0]
            if idx.size == 0:
                continue
            wx = gx[idx] - prim.center[0]
            wy = py[idx] - prim.center[1]
            wz = gz[idx] - prim.center[2]
            lx = wx * prim.R[0, 0] + wy * prim.R[1, 0] + wz * prim.R[2, 0]
            ly = wx * prim.R[0, 1] + wy * prim.R[1, 1] + wz * prim.R[2, 1]
            lz = wx * prim.R[0, 2] + wy * prim.R[1, 2] + wz * prim.R[2, 2]
            if np.any(eval_sdf(prim, lx, ly, lz) < 0.0):
                occ[yi] = True
                break
    if not occ.any():
        return float(lo[1]), float(hi[1])
    first, last = int(np.nonzero(occ)[0][0]), int(np.nonzero(occ)[0][-1])
    step = (hi[1] - lo[1]) / (samples - 1)
    y0 = max(float(lo[1]), float(ys[first] - step * 0.75))
    y1 = min(float(hi[1]), float(ys[last] + step * 0.75))
    return y0, y1


def slice_scene(
    scene: Scene,
    n_slices: int = 32,
    cell: int = 256,
    palette_hex=None,
    ink_hex: str = INK,
    span: float | None = None,
    margin: float = 1.10,
    y_range: tuple[float, float] | None = None,
) -> tuple[list[Image.Image], Image.Image]:
    """Cut the scene into n_slices true horizontal cross-sections (top-down).

    Each cell is RGBA cell x cell with 1px dark-ink outline + 1px light/dark
    edge shading. Returns (cells, vertical_strip cell x n*cell).
    """
    lo, hi = scene.bbox()
    cx = 0.5 * (lo[0] + hi[0])
    cz = 0.5 * (lo[2] + hi[2])
    if span is None:
        span = max(hi[0] - lo[0], hi[2] - lo[2]) * margin
    # pixel grid in top view: x right, z down
    xs = ((np.arange(cell) + 0.5) / cell - 0.5) * span + cx
    zs = ((np.arange(cell) + 0.5) / cell - 0.5) * span + cz
    GX, GZ = np.meshgrid(xs, zs)
    gx = GX.ravel()
    gz = GZ.ravel()
    if y_range is None:
        y0, y1 = tight_y_range(scene)
    else:
        y0, y1 = y_range
    palette_rgb = np.array([hex_rgb(h) for h in (palette_hex or scene.face_palette())], dtype=np.int32)
    ink_rgb = np.array(hex_rgb(ink_hex), dtype=np.uint8)
    mat_names = [p.mat for p in scene.prims]

    cells: list[Image.Image] = []
    for si in range(n_slices):
        # bottom -> top
        y = y0 + (si + 0.5) / n_slices * (y1 - y0)
        best_sdf = np.full(gx.shape, 1e9, dtype=np.float64)
        best_mat = np.full(gx.shape, -1, dtype=np.int32)
        for pi, prim in enumerate(scene.prims):
            # quick bbox reject in x,z
            if gx.min() > prim.aabb_max[0] or gx.max() < prim.aabb_min[0]:
                continue
            if gz.min() > prim.aabb_max[2] or gz.max() < prim.aabb_min[2]:
                continue
            if y > prim.aabb_max[1] + 1e-4 or y < prim.aabb_min[1] - 1e-4:
                # primitive may still be non-convex rotated; check y locally via AABB
                continue
            # only evaluate pixels inside primitive's xz AABB
            mx = (gx >= prim.aabb_min[0] - 0.01) & (gx <= prim.aabb_max[0] + 0.01)
            mz = (gz >= prim.aabb_min[2] - 0.01) & (gz <= prim.aabb_max[2] + 0.01)
            idx = np.nonzero(mx & mz)[0]
            if idx.size == 0:
                continue
            wx = gx[idx] - prim.center[0]
            wy = np.full(idx.shape, y) - prim.center[1]
            wz = gz[idx] - prim.center[2]
            # world -> local (row vectors) : local = world @ R
            lx = wx * prim.R[0, 0] + wy * prim.R[1, 0] + wz * prim.R[2, 0]
            ly = wx * prim.R[0, 1] + wy * prim.R[1, 1] + wz * prim.R[2, 1]
            lz = wx * prim.R[0, 2] + wy * prim.R[1, 2] + wz * prim.R[2, 2]
            d = eval_sdf(prim, lx, ly, lz)
            inside = d < 0.0
            if not np.any(inside):
                continue
            sel = idx[inside]
            ds = d[inside]
            upd = ds < best_sdf[sel]
            if np.any(upd):
                us = sel[upd]
                best_sdf[us] = ds[upd]
                best_mat[us] = pi

        mask = (best_mat >= 0).reshape(cell, cell)
        cell_rgba = np.zeros((cell, cell, 4), dtype=np.uint8)
        if np.any(mask):
            base_cols = np.zeros((cell, cell, 3), dtype=np.uint8)
            light_cols = np.zeros((cell, cell, 3), dtype=np.uint8)
            dark_cols = np.zeros((cell, cell, 3), dtype=np.uint8)
            bm = best_mat.reshape(cell, cell)
            for pi in np.unique(bm[mask]):
                m = bm == pi
                md = scene.materials[mat_names[pi]]
                base_cols[m] = md["base"]
                light_cols[m] = md["light"]
                dark_cols[m] = md["dark"]
            cell_rgba[mask, :3] = base_cols[mask]
            cell_rgba[mask, 3] = 255

            # 1px outline + 1px directional shading (light top/left, dark bottom/right)
            m_img = Image.fromarray((mask * 255).astype(np.uint8), "L")
            ero = np.asarray(m_img.filter(ImageFilter.MinFilter(3))) > 127
            outline = mask & ~ero
            # 1px highlight along top or left boundary of eroded interior
            hi = ero & (~np.roll(ero, 1, axis=0) | ~np.roll(ero, 1, axis=1))
            sh = ero & (~np.roll(ero, -1, axis=0) | ~np.roll(ero, -1, axis=1))
            hi &= ~outline
            sh &= ~outline & ~hi
            cell_rgba[hi, :3] = light_cols[hi]
            cell_rgba[sh, :3] = dark_cols[sh]
            cell_rgba[outline, :3] = ink_rgb
            cell_rgba[outline, 3] = 255

            # palette lock
            alpha = cell_rgba[..., 3]
            nz = alpha > 0
            if np.any(nz):
                rgb = cell_rgba[nz, :3].astype(np.int32)
                d = ((rgb[:, None, :] - palette_rgb[None, :, :]) ** 2).sum(axis=2)
                cell_rgba[nz, :3] = palette_rgb[d.argmin(axis=1)].astype(np.uint8)

        cell_img = Image.fromarray(cell_rgba, "RGBA")
        cells.append(cell_img)

    strip = Image.new("RGBA", (cell, cell * n_slices), (0, 0, 0, 0))
    for i, cimg in enumerate(cells):
        strip.paste(cimg, (0, i * cell))
    return cells, strip
