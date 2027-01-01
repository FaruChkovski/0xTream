#!/usr/bin/env python3
"""Verifies the 3D Janitor deliverable set (GLB structure + files + image sizes).

Standard library only so it runs under any Python:

    python tools/verify_janitor_3d.py
    python tools/verify_janitor_3d.py --dir art_src/work/janitor_3d
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def png_size(path: Path) -> tuple[int, int, int]:
    """Return (width, height, color_type) from a PNG IHDR without Pillow."""
    with open(path, "rb") as f:
        head = f.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    w, h = struct.unpack(">II", head[16:24])
    bit_depth, color_type = head[24], head[25]
    return w, h, color_type


def parse_glb(path: Path) -> dict:
    d = path.read_bytes()
    magic, ver, total = struct.unpack("<4sII", d[:12])
    if magic != b"glTF" or ver != 2:
        raise ValueError("not a glTF 2.0 binary")
    off = 12
    jlen, jtype = struct.unpack("<I4s", d[off:off + 8])
    if jtype != b"JSON":
        raise ValueError("first GLB chunk is not JSON")
    j = json.loads(d[off + 8:off + 8 + jlen])
    return j


def verify(root: Path) -> list[str]:
    errors: list[str] = []
    glb = root / "janitor_3d.glb"
    blend = root / "janitor_3d.blend"
    required = [
        glb, blend,
        root / "turnaround_sheet.png", root / "actions_sheet.png",
        root / "README.md", root / "index.html",
        root / "renders" / "hero.png", root / "renders" / "front.png",
        root / "renders" / "three_quarter.png", root / "renders" / "side.png",
        root / "renders" / "back.png", root / "renders" / "head.png",
        root / "renders" / "action_walk.png", root / "renders" / "action_mopswing.png",
    ]
    for p in required:
        if not p.is_file() or p.stat().st_size == 0:
            errors.append(f"missing/empty file: {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p}")
    if not glb.is_file():
        return errors

    j = parse_glb(glb)
    if j.get("asset", {}).get("version") != "2.0":
        errors.append("GLB asset.version is not 2.0")
    meshes = [m.get("name") for m in j.get("meshes", [])]
    for expected in ("Janitor_Body", "Janitor_Mop", "Janitor_Bucket"):
        if expected not in meshes:
            errors.append(f"GLB mesh missing: {expected}")
    skins = j.get("skins", [])
    if len(skins) != 1:
        errors.append(f"expected 1 skin, found {len(skins)}")
    joints = len(skins[0].get("joints", [])) if skins else 0
    if joints < 18:
        errors.append(f"skin has too few joints: {joints}")
    anims = {a.get("name"): a for a in j.get("animations", [])}
    for expected in ("Idle", "Walk", "MopSwing"):
        if expected not in anims:
            errors.append(f"GLB animation missing: {expected}")
        elif len(anims[expected].get("channels", [])) < 10:
            errors.append(f"animation {expected} has too few channels")
    if not j.get("materials"):
        errors.append("GLB has no materials")
    accessors = j.get("accessors", [])
    tris = 0
    for m in j.get("meshes", []):
        for pr in m.get("primitives", []):
            idx = pr.get("indices")
            if idx is not None:
                tris += accessors[idx].get("count", 0) // 3
    if tris < 10000:
        errors.append(f"triangle count suspiciously low: {tris}")

    # image deliverables
    checks = {
        "renders/front.png": (820, 1060),
        "renders/three_quarter.png": (820, 1060),
        "renders/side.png": (820, 1060),
        "renders/back.png": (820, 1060),
        "renders/head.png": (900, 900),
        "renders/hero.png": (1100, 1400),
        "renders/action_walk.png": (900, 1060),
        "renders/action_mopswing.png": (900, 1060),
        "turnaround_sheet.png": (2400, 1320),
        "actions_sheet.png": (1800, 1050),
    }
    for rel, (ew, eh) in checks.items():
        p = root / rel
        if p.is_file():
            w, h, ct = png_size(p)
            if (w, h) != (ew, eh):
                errors.append(f"{rel}: expected {ew}x{eh}, found {w}x{h}")
            if rel.startswith("renders/") and rel != "renders/hero.png" and ct != 6:
                errors.append(f"{rel}: expected RGBA PNG (color type 6), found {ct}")

    print(f"GLB      : {glb.relative_to(ROOT)}  {glb.stat().st_size / 1024 / 1024:.2f} MB")
    print(f"BLEND    : {blend.relative_to(ROOT)}  {blend.stat().st_size / 1024 / 1024:.2f} MB")
    print(f"MESHES   : {', '.join(meshes)}  ({tris:,} triangles, {len(j.get('materials', []))} materials)")
    print(f"SKIN     : {len(skins)} skin, {joints} joints")
    print("ACTIONS  : " + ", ".join(f"{a.get('name')} ({len(a.get('channels', []))} channels)" for a in j.get("animations", [])))
    print(f"IMAGES   : {len(checks)} checked ({sum(1 for k in checks if (root / k).is_file())} present)")
    if errors:
        print("FAILED")
        for e in errors:
            print("  -", e)
    else:
        print("OK: 3D janitor deliverables verified")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "art_src" / "work" / "janitor_3d"))
    args = ap.parse_args(argv)
    return 1 if verify(Path(args.dir).resolve()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
