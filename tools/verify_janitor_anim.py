#!/usr/bin/env python3
"""Validation for the Janitor Walk + Idle animation atlas (tools/generate_janitor_anim.py).

    python tools/verify_janitor_anim.py [--atlas art_src/work/janitor_anim/janitor_anim.png]
                                        [--check-regen]

Checks (static):
  * atlas is 3936x1280 RGBA = 8x2 cells of 492x640 (same cell size as the approved static sprite)
  * every cell has the same size, transparent corners and no opaque pixels within 3 px of any cell edge
  * every frame is unique, has plausible opaque coverage and no empty rows/columns at the cell border
  * walk and idle are loops: no frame is a pixel duplicate of its neighbour, and every adjacent delta is non-zero
Optional (--check-regen):
  * re-running the generator produces a byte-identical PNG (determinism)
  * re-running the approved sprite generator still reproduces assets/sprites/janitor.png byte-for-byte
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CELL_W, CELL_H = 492, 640
COLS, ROWS = 8, 2
NAMES = ["walk_%d" % i for i in range(COLS)] + ["idle_%d" % i for i in range(COLS)]
OPAQUE = 32          # alpha considered opaque for edge checks
MIN_EDGE_MARGIN = 3  # px


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate the Janitor animation atlas")
    ap.add_argument("--atlas", default=str(ROOT / "art_src" / "work" / "janitor_anim" / "janitor_anim.png"))
    ap.add_argument("--check-regen", action="store_true", help="Also verify byte-identical regeneration")
    args = ap.parse_args(argv)
    atlas_path = Path(args.atlas)
    if not atlas_path.exists():
        print("FAIL atlas not found: %s" % atlas_path)
        return 1

    im = Image.open(atlas_path)
    fails = []

    def check(ok: bool, msg: str):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    check(im.mode == "RGBA", "mode RGBA (got %s)" % im.mode)
    check(im.size == (CELL_W * COLS, CELL_H * ROWS),
          "size %dx%d (expected %dx%d)" % (im.width, im.height, CELL_W * COLS, CELL_H * ROWS))
    arr = np.asarray(im)[..., 3]

    cell_arrs = []
    for row in range(ROWS):
        for col in range(COLS):
            name = NAMES[row * COLS + col]
            a = arr[row * CELL_H:(row + 1) * CELL_H, col * CELL_W:(col + 1) * CELL_W]
            cell_arrs.append((name, a))
            opaque = a >= OPAQUE
            # edge margin: no opaque pixel within MIN_EDGE_MARGIN px of any cell border
            bands = [opaque[:MIN_EDGE_MARGIN, :], opaque[-MIN_EDGE_MARGIN:, :],
                     opaque[:, :MIN_EDGE_MARGIN], opaque[:, -MIN_EDGE_MARGIN:]]
            edge_px = int(sum(int(b.sum()) for b in bands))
            check(edge_px == 0, "%s: no opaque pixels in the outer %d px border (found %d)" % (name, MIN_EDGE_MARGIN, edge_px))
            # corners transparent
            corners = [a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]]
            check(all(c == 0 for c in corners), "%s: transparent corners" % name)
            cov = float((a >= 128).sum()) / (CELL_W * CELL_H)
            check(0.28 <= cov <= 0.46, "%s: opaque coverage %.1f%% within 28-46%%" % (name, cov * 100))
            # faint fringe is allowed but should stay low
            check(int(a[0, :].max()) <= 24 and int(a[-1, :].max()) <= 24 and
                  int(a[:, 0].max()) <= 24 and int(a[:, -1].max()) <= 24,
                  "%s: edge alpha fringe <= 24/255 (L%d R%d T%d B%d)" % (
                      name, int(a[:, 0].max()), int(a[:, -1].max()), int(a[0, :].max()), int(a[-1, :].max())))

    # uniqueness: every frame differs from every other frame
    dup = []
    for i in range(len(cell_arrs)):
        for j in range(i + 1, len(cell_arrs)):
            if np.array_equal(cell_arrs[i][1], cell_arrs[j][1]):
                dup.append((cell_arrs[i][0], cell_arrs[j][0]))
    check(not dup, "all 16 frames are unique (duplicates: %s)" % (dup or "none"))

    # loop continuity: adjacent frames differ (motion) and are not near-duplicates (stall)
    for row, label in ((0, "walk"), (1, "idle")):
        deltas = []
        for col in range(COLS):
            a = cell_arrs[row * COLS + col][1].astype(int)
            b = cell_arrs[row * COLS + (col + 1) % COLS][1].astype(int)
            changed = int((np.abs(a - b) > 16).sum())
            deltas.append(changed)
        check(min(deltas) > 500, "%s loop: every step changes >500 px (min %d, max %d)" % (label, min(deltas), max(deltas)))
        # seam into frame 0 should be a normal-sized step, not a jump bigger than other steps
        seam = deltas[-1]
        others = deltas[:-1]
        check(seam <= max(others) * 2.0 + 1, "%s seam 7->0 step (%d px) <= 2x largest inner step (%d px)" % (label, seam, max(others)))

    if args.check_regen:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "regen.png"
            res = subprocess.run([sys.executable, str(ROOT / "tools" / "generate_janitor_anim.py"), "--out", str(out),
                                  "--preview-dir", td], cwd=str(ROOT), capture_output=True, text=True)
            ok = res.returncode == 0 and out.exists()
            check(ok, "generator re-run exits 0")
            if ok:
                h1, h2 = sha256(atlas_path), sha256(out)
                check(h1 == h2, "deterministic: regenerated atlas sha256 %s == %s" % (h2[:16], h1[:16]))
            rest_out = Path(td) / "rest.png"
            res = subprocess.run([sys.executable, str(ROOT / "tools" / "generate_janitor_rework.py"), "--out", str(rest_out)],
                                 cwd=str(ROOT), capture_output=True, text=True)
            live = ROOT / "assets" / "sprites" / "janitor.png"
            ok = res.returncode == 0 and rest_out.exists() and live.exists() and sha256(rest_out) == sha256(live)
            check(ok, "approved sprite generator still reproduces assets/sprites/janitor.png byte-for-byte")

    print("RESULT %s (%d checks failed)" % ("OK" if not fails else "FAILED", len(fails)))
    print("ATLAS %s sha256 %s" % (atlas_path, sha256(atlas_path)))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
