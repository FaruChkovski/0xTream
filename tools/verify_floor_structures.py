#!/usr/bin/env python3
"""Validates the generated floor tile structures (size, opacity, seam continuity, determinism).

    python tools/verify_floor_structures.py [--dir art_src/work/floor_structures] [--check-regen]
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_floor_structures as gen  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(gen.DEFAULT_OUT))
    ap.add_argument("--check-regen", action="store_true", help="Re-run every generator and assert identical pixels")
    args = ap.parse_args(argv)
    d = Path(args.dir)
    errors: list[str] = []
    warnings: list[str] = []
    tiles_ok = 0

    def fail(msg: str) -> None:
        errors.append(msg)
        print("FAIL " + msg)

    for name, title, ref in gen.TILES:
        fp = d / f"{name}.png"
        if not fp.exists():
            fail(f"{name}: missing {fp}")
            continue
        im = Image.open(fp)
        if im.size != (gen.FINAL, gen.FINAL):
            fail(f"{name}: size {im.size} != {(gen.FINAL, gen.FINAL)}")
        if im.mode != "RGBA":
            fail(f"{name}: mode {im.mode} != RGBA")
        arr = np.asarray(im.convert("RGBA"))
        alpha = arr[..., 3]
        if int(alpha.min()) != 255:
            fail(f"{name}: has transparent pixels (min alpha {int(alpha.min())})")
        rgb = arr[..., :3].astype(np.float32)
        std = float(rgb.std())
        if std < 15.0:
            fail(f"{name}: too flat (std {std:.1f})")
        n_unique = len(np.unique((rgb // 8).astype(np.uint8).reshape(-1, 3), axis=0))
        if n_unique < 40:
            warnings.append(f"{name}: low colour variety ({n_unique} coarse colours)")

        # seam continuity: adjacent-column/row difference across the wrap edge should be
        # in the same range as normal interior adjacency (a hard seam would spike it).
        dh = np.abs(rgb[:, 1:] - rgb[:, :-1]).mean(axis=(0, 2))
        dv = np.abs(rgb[1:, :] - rgb[:-1, :]).mean(axis=(1, 2))
        seam_h = float(np.abs(rgb[:, 0] - rgb[:, -1]).mean())
        seam_v = float(np.abs(rgb[0, :] - rgb[-1, :]).mean())
        int_h = float(dh.mean())
        int_v = float(dv.mean())
        ratio_h = seam_h / max(int_h, 1e-6)
        ratio_v = seam_v / max(int_v, 1e-6)
        if ratio_h > 2.2:
            fail(f"{name}: horizontal wrap seam jumps ({seam_h:.1f} vs interior {int_h:.1f}, x{ratio_h:.2f})")
        if ratio_v > 2.2:
            fail(f"{name}: vertical wrap seam jumps ({seam_v:.1f} vs interior {int_v:.1f}, x{ratio_v:.2f})")

        regen_note = ""
        if args.check_regen:
            ref_img = gen.GENERATORS[name]()
            ref_arr = np.asarray(ref_img.convert("RGBA"))
            if ref_arr.shape != arr.shape or not np.array_equal(ref_arr, arr):
                diff = float(np.abs(ref_arr.astype(np.float32) - arr.astype(np.float32)).mean()) if ref_arr.shape == arr.shape else -1.0
                fail(f"{name}: regenerated pixels differ (mean abs diff {diff:.3f})")
            else:
                regen_note = " regen=identical"
        ok = not any(e.startswith(name + ":") for e in errors)
        if ok:
            tiles_ok += 1
            print(f"PASS {name}: 512x512 RGBA opaque, std={std:.1f}, seam x{ratio_h:.2f}/x{ratio_v:.2f} "
                  f"(h {seam_h:.1f} vs {int_h:.1f}; v {seam_v:.1f} vs {int_v:.1f}), sha256 {sha256_file(fp)[:16]}…{regen_note}")

    for w in warnings:
        print("WARN " + w)
    print(f"RESULT {'OK' if not errors else 'FAILED'} ({tiles_ok}/{len(gen.TILES)} tiles, {len(errors)} failed)")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
