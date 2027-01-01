#!/usr/bin/env python3
"""Render true 3D sculpted orthographic 4-view sheets for the props.

Output: art_src/props_views/<prop_name>_views.png (1024x1024, 2x2 grid)

    Top-left:  Top     | Top-right:  Side (from +X)
    Bottom-left: Front | Bottom-right: Back (from -Z)

Each quadrant is a genuine orthographic ray-render of the prop's 3D SDF
sculpt (see tools/prop_scenes.py + tools/prop3d.py), rendered at a shared
world-to-pixel scale so proportions match between views.  The look follows
the BEFORE artwork: bold dark-ink outline (#1B1226), 3-tone cel shading and
locked #8B5CF6 purple / #F59E0B gold accents.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from PIL import Image

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from prop3d import frame_prop_views  # noqa: E402
from prop_scenes import get_scene  # noqa: E402

# (sheet base name, prop key) — names match the existing review / artifact files
PROPS = [
    ("prop_stack_anvil", "anvil"),
    ("prop_stack_janitor_cart", "barrel"),
    ("prop_stack_bookshelf", "bookshelf"),
    ("prop_stack_alchemy_cauldron", "cauldron"),
    ("prop_stack_ceo_throne", "throne"),
    ("prop_stack_treasure_chest", "treasure_chest"),
    ("prop_stack_alchemy_alembic", "alembic"),
    ("prop_stack_wall_banner", "banner"),
    ("prop_stack_bone_pile", "bones"),
    ("prop_stack_wooden_crate", "crate"),
    ("prop_stack_gargoyle_statue", "gargoyle"),
]

VIEW_ORDER = ["top", "side", "front", "back"]
SHEET_LAYOUT = [("top", 0, 0), ("side", 1, 0), ("front", 0, 1), ("back", 1, 1)]


def make_prop_views(prop_name: str, prop_key: str, output_path: Path, quad: int = 512, ss: int = 2) -> Image.Image:
    """Render Top/Side/Front/Back views and assemble the 2x2 sheet."""
    scene = get_scene(prop_key)
    views = frame_prop_views(scene, VIEW_ORDER, size=quad, supersample=ss, target_fill=0.84)
    sheet = Image.new("RGBA", (quad * 2, quad * 2), (0, 0, 0, 0))
    for view, col, row in SHEET_LAYOUT:
        sheet.paste(views[view], (col * quad, row * quad))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path, format="PNG")
    print(f"Saved {output_path}  ({sheet.width}x{sheet.height}, {len(scene.prims)} prims, palette {len(scene.face_palette())})")
    return sheet


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render true 3D Top/Side/Front/Back prop sheets")
    ap.add_argument("--outdir", default=str(TOOLS.parent / "art_src" / "props_views"), help="Output directory")
    ap.add_argument("--quad", type=int, default=512, help="Quadrant size in px (sheet is quad*2 square)")
    ap.add_argument("--ss", type=int, default=2, help="Supersampling factor")
    ap.add_argument("--props", default="", help="Comma separated prop names or keys (default: all six)")
    args = ap.parse_args(argv)

    wanted = [p.strip().lower() for p in args.props.split(",") if p.strip()]
    outdir = Path(args.outdir)
    t0 = time.time()
    for prop_name, key in PROPS:
        if wanted and not any(w in prop_name or w == key or w in prop_name.removeprefix("prop_stack_") for w in wanted):
            continue
        tp = time.time()
        make_prop_views(prop_name, key, outdir / f"{prop_name}_views.png", quad=args.quad, ss=args.ss)
        print(f"  {key}: {time.time() - tp:.1f}s")
    print(f"Done in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
