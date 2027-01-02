#!/usr/bin/env python3
"""Procedural environment art for the expanded open arena (chibi / ink-outlined style).

Every output is deterministic and written into a work directory (never straight
into `assets/`); candidates enter the live game only through the review loop
(see docs/REVIEW_WORKFLOW.md).

Outputs
-------
    wall_atlas_<theme>.png       1024x1024  2 x 2 grid of 512 px wall-bay variants (8 themes)
    floor_variation.png          1024x768   seamless RGBA floor overlay, tiled at 24 x 18 m
    floor_border_strip.png       512x202    RGBA border strip, tiled every 2.4 m
    floor_border_corner.png      256x256    RGBA border corner block
    floor_medallion_<theme>.png  1024x1024  RGBA centre inlay (5 non-rug themes)
    rug_<theme>.png              1848x504   RGBA rugs (3 rug themes)

Usage (needs Pillow; Blender's bundled Python is the usual interpreter here):
    python tools/generate_arena_art.py --out art_src/work/arena_art_v1
    python tools/generate_arena_art.py --out art_src/work/arena_art_v1 --only wall_atlas_courtyard rug
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from arena_art_common import *  # noqa: E402,F401,F403
from arena_art_walls import THEMES as WALL_THEMES, render_wall_atlas  # noqa: E402
from arena_art_floors import (  # noqa: E402
    MEDALLION_PAINTERS, render_floor_variation, render_border_strip, render_border_corner,
    render_medallion, render_rug,
)

RUG_THEMES = ["great_hall", "throne_room", "infinite"]


def _sheet(tiles, cols, cell, bg=(30, 22, 46, 255), pad=10, labels=None, label_h=22, out_size=None):
    """Compose thumbnails into a contact sheet."""
    from PIL import ImageDraw
    rows = (len(tiles) + cols - 1) // cols
    cw, ch = cell
    W = pad + cols * (cw + pad)
    H = pad + rows * (ch + label_h + pad)
    sheet = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(sheet)
    for i, tile in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (cw + pad)
        y = pad + r * (ch + label_h + pad)
        # checker backdrop to show alpha
        d.rectangle([x, y, x + cw, y + ch], fill=(52, 40, 74, 255))
        im = tile.copy()
        im.thumbnail((cw, ch), Image.LANCZOS)
        sheet.alpha_composite(im, (x + (cw - im.width) // 2, y + (ch - im.height) // 2))
        if labels and i < len(labels):
            d.text((x + 4, y + ch + 4), labels[i], fill=(240, 230, 210, 255))
    if out_size:
        sheet.thumbnail(out_size, Image.LANCZOS)
    return sheet


def build_sheets(out: Path, log=print):
    prev = out / "_preview"
    prev.mkdir(parents=True, exist_ok=True)
    # walls: each atlas 1024 -> thumb 300
    tiles, labels = [], []
    for th in WALL_THEMES:
        p = out / f"wall_atlas_{th}.png"
        if p.exists():
            tiles.append(Image.open(p).convert("RGBA"))
            labels.append(f"wall_atlas_{th}  [0=plain 1-3=features]")
    if tiles:
        _sheet(tiles, 4, (300, 300), labels=labels).save(prev / "_walls_sheet.png")
    # floors kit
    kit = []
    for name, cell in (("floor_variation.png", "floor_variation"), ("floor_border_strip.png", "floor_border_strip"),
                       ("floor_border_corner.png", "floor_border_corner")):
        p = out / name
        if p.exists():
            kit.append((Image.open(p).convert("RGBA"), cell))
    if kit:
        _sheet([k[0] for k in kit], 3, (420, 320), labels=[k[1] for k in kit]).save(prev / "_floor_kit_sheet.png")
    meds = []
    for th in MEDALLION_PAINTERS:
        p = out / f"floor_medallion_{th}.png"
        if p.exists():
            meds.append((Image.open(p).convert("RGBA"), f"floor_medallion_{th}"))
    if meds:
        _sheet([m[0] for m in meds], 3, (380, 380), labels=[m[1] for m in meds]).save(prev / "_medallions_sheet.png")
    rugs = []
    for th in RUG_THEMES:
        p = out / f"rug_{th}.png"
        if p.exists():
            rugs.append((Image.open(p).convert("RGBA"), f"rug_{th}"))
    if rugs:
        _sheet([r[0] for r in rugs], 1, (1100, 300), labels=[r[1] for r in rugs]).save(prev / "_rugs_sheet.png")
    log(f"contact sheets -> {prev}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "art_src" / "work" / "arena_art_v1"), help="output directory (never assets/)")
    ap.add_argument("--only", default=None, help="comma-separated name filters (e.g. wall_atlas_courtyard,rug,medallion)")
    ap.add_argument("--no-sheets", action="store_true")
    args = ap.parse_args(argv)

    out = Path(args.out).resolve()
    assets = (ROOT / "assets").resolve()
    if assets in out.parents or out == assets:
        print("refusing to write candidates inside assets/ - use the review loop", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    filters = [f.strip() for f in args.only.split(",") if f.strip()] if args.only else []

    def want(name):
        return not filters or any(f in name for f in filters)

    t0 = time.time()
    log = print

    def save(img, name):
        p = out / name
        img.save(p, "PNG", optimize=True)
        log(f"  wrote {p.relative_to(ROOT)}  {img.size[0]}x{img.size[1]}  {p.stat().st_size / 1024:.0f} KiB")

    for th in WALL_THEMES:
        name = f"wall_atlas_{th}"
        if want(name):
            save(render_wall_atlas(th, log=log), name + ".png")

    if want("floor_variation"):
        save(render_floor_variation(log=log), "floor_variation.png")
    if want("floor_border_strip"):
        save(render_border_strip(log=log), "floor_border_strip.png")
    if want("floor_border_corner"):
        save(render_border_corner(log=log), "floor_border_corner.png")
    for th in MEDALLION_PAINTERS:
        name = f"floor_medallion_{th}"
        if want(name) or want("medallion"):
            save(render_medallion(th, log=log), name + ".png")
    for th in RUG_THEMES:
        name = f"rug_{th}"
        if want(name) or want("rug"):
            save(render_rug(th, log=log), name + ".png")

    if not args.no_sheets:
        build_sheets(out, log=log)
    log(f"done in {time.time() - t0:.1f}s -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
