#!/usr/bin/env python3
"""Cut a sculpted 3D prop into 28-36 palette-locked horizontal slices.

Pipeline step 2 (after ``tools/generate_prop_views.py``):

  * verifies the 2x2 Top/Side/Front/Back 4-view sheet exists and is populated;
  * cuts the matching 3D scene into N horizontal cross-sections (default 32,
    allowed 28-36) rendered as 256x256 cells, each with palette locking
    (``--colours``) and 1px dark-ink outline + 1px light/shadow edge shading;
  * stacks the cells into a raw vertical strip work artifact;
  * renders the clean 512x512 angled ~50 degree isometric preview (the AFTER
    review candidate — never the raw strip) and locks it to the same palette;
  * optionally writes an interactive slice viewer HTML.

Usage:
    python tools/views_to_slices.py --sheet art_src/props_views/prop_stack_anvil_views.png \
        --name prop_stack_anvil --slices 32 --colours "#1B1226,#8B5CF6,#F59E0B,..." \
        --preview artifacts/prop_stack_anvil_iso.png \
        --strip artifacts/prop_stack_anvil_slices.strip.png \
        --html artifacts/prop_stack_anvil_viewer.html
"""
from __future__ import annotations

import argparse
import html
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from prop3d import INK, frame_prop, hex_rgb, quantize_rgba, slice_scene, tight_y_range  # noqa: E402
from prop_scenes import get_scene  # noqa: E402

MIN_SLICES = 28
MAX_SLICES = 36
DEFAULT_SLICES = 32
DEFAULT_CELL = 256
DEFAULT_SIZE = 512
DEFAULT_YAW = 26.0
DEFAULT_ELEV = 50.0


def parse_colours(text: str | None) -> list[str] | None:
    if not text:
        return None
    out: list[str] = []
    for tok in text.replace(";", ",").split(","):
        tok = tok.strip()
        if not tok:
            continue
        if not tok.startswith("#"):
            tok = "#" + tok
        if len(tok) != 7:
            raise ValueError(f"invalid colour {tok!r} (expected #RRGGBB)")
        int(tok[1:], 16)
        tok = tok.upper()
        if tok not in out:
            out.append(tok)
    if not out:
        raise ValueError("--colours was empty")
    return out


def verify_sheet(sheet_path: Path) -> tuple[int, int, list[int]]:
    """Verify the 4-view sheet is a populated 2x2 Top|Side / Front|Back grid."""
    img = Image.open(sheet_path).convert("RGBA")
    if img.width != img.height or img.width < 256:
        raise ValueError(f"sheet must be a square 2x2 grid (got {img.width}x{img.height})")
    q = img.width // 2
    counts = []
    for name, (x, y) in (("top", (0, 0)), ("side", (q, 0)), ("front", (0, q)), ("back", (q, q))):
        quad = np.asarray(img.crop((x, y, x + q, y + q)))[..., 3]
        n = int((quad > 0).sum())
        if n < 50:
            raise ValueError(f"sheet quadrant {name!r} is empty — regenerate the 4-view sheet first")
        counts.append(n)
    return img.width, img.height, counts


def palette_usage(img: Image.Image, palette: list[str]) -> tuple[int, int, list[tuple[int, int, int]]]:
    """Return (opaque_pixels, locked_pixels, offending_colours)."""
    arr = np.asarray(img.convert("RGBA"))
    mask = arr[..., 3] > 0
    opaque = int(mask.sum())
    if opaque == 0:
        return 0, 0, []
    cols, counts = np.unique(arr[mask][:, :3].reshape(-1, 3), axis=0, return_counts=True)
    allowed = {tuple(hex_rgb(h)) for h in palette}
    locked = 0
    bad = []
    for col, cnt in zip(cols.tolist(), counts.tolist()):
        if tuple(col) in allowed:
            locked += cnt
        else:
            bad.append(tuple(col))
    return opaque, locked, bad


def rel_src(target: Path, html_path: Path) -> str:
    try:
        rel = os.path.relpath(target.resolve(), html_path.resolve().parent)
    except ValueError:
        rel = target.resolve().as_posix()
    return html.escape(Path(rel).as_posix(), quote=True)


def write_viewer(
    html_path: Path,
    args,
    scene,
    sheet_path: Path,
    preview_path: Path,
    strip_path: Path,
    palette: list[str],
    y0: float,
    y1: float,
    stats: dict,
) -> None:
    tpl = (TOOLS / "slice_viewer_template.html").read_text(encoding="utf-8")
    n = args.slices
    rows = "\n".join(
        f'        <div><span>{html.escape(k)}</span><span>{html.escape(str(v))}</span></div>'
        for k, v in stats.items()
    )
    chips = "".join(
        f'<span class="chip" style="background:{h}" title="{h}"></span>' for h in palette
    )
    title = f"{scene.name} · {n}-slice 2.5D pipeline"
    subtitle = f"{args.name} — 3D-sculpted · {n} palette-locked horizontal slices · 1px outline shading · 512×512 ~50° preview"
    subs = {
        "__TITLE__": html.escape(title),
        "__SUBTITLE__": html.escape(subtitle),
        "__STATS_ROWS__": rows,
        "__PALETTE_CHIPS__": chips,
        "__ISO_SRC__": rel_src(preview_path, html_path),
        "__SHEET_SRC__": rel_src(sheet_path, html_path),
        "__STRIP_SRC__": rel_src(strip_path, html_path),
        "__STRIP_NAME__": html.escape(strip_path.name),
        "__SLICES__": str(n),
        "__SLICES_MAX__": str(n - 1),
        "__CELL__": str(args.cell),
        "__STRIP_DIMS__": f"{args.cell}×{args.cell * n}",
        "__YAW__": f"{args.yaw:.0f}",
        "__ELEV__": f"{args.elev:.0f}",
        "__Y_MIN__": f"{y0:.4f}",
        "__Y_MAX__": f"{y1:.4f}",
    }
    out = tpl
    for key, val in subs.items():
        out = out.replace(key, val)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(out, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Cut a 3D prop into 28-36 palette-locked, outline-shaded slices and render a 512x512 ~50deg preview")
    ap.add_argument("--sheet", required=True, help="Path to the 2x2 Top/Side/Front/Back 4-view sheet PNG")
    ap.add_argument("--name", required=True, help="Prop name (e.g. prop_stack_anvil or prop_stack_janitor_cart)")
    ap.add_argument("--slices", type=int, default=DEFAULT_SLICES, help="Number of horizontal slices (28-36, default 32)")
    ap.add_argument("--colours", default=None, help="Comma-separated #RRGGBB palette for palette locking (default: scene palette)")
    ap.add_argument("--preview", required=True, help="Output path for the 512x512 isometric preview (AFTER candidate)")
    ap.add_argument("--strip", default=None, help="Output path for the raw vertical slice strip work artifact")
    ap.add_argument("--html", default=None, help="Optional output path for an interactive slice viewer HTML")
    ap.add_argument("--cell", type=int, default=DEFAULT_CELL, help="Slice cell size in px (default 256)")
    ap.add_argument("--size", type=int, default=DEFAULT_SIZE, help="Isometric preview size in px (default 512)")
    ap.add_argument("--yaw", type=float, default=DEFAULT_YAW, help="Isometric camera yaw in degrees (default 26)")
    ap.add_argument("--elev", type=float, default=DEFAULT_ELEV, help="Isometric camera elevation in degrees (default 50)")
    args = ap.parse_args(argv)

    if not (MIN_SLICES <= args.slices <= MAX_SLICES):
        print(f"ERROR: --slices must be within {MIN_SLICES}..{MAX_SLICES} (got {args.slices})", file=sys.stderr)
        return 2
    if args.cell < 64 or args.cell % 2:
        print("ERROR: --cell must be an even integer >= 64", file=sys.stderr)
        return 2
    if args.size < 64 or args.size % 2:
        print("ERROR: --size must be an even integer >= 64", file=sys.stderr)
        return 2

    sheet_path = Path(args.sheet)
    if not sheet_path.exists():
        print(f"ERROR: sheet not found: {sheet_path}", file=sys.stderr)
        return 2

    try:
        sw, sh, quad_px = verify_sheet(sheet_path)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    try:
        scene = get_scene(args.name)
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    try:
        palette = parse_colours(args.colours) or scene.face_palette()
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    palette = [h.upper() for h in palette]
    if INK.upper() not in palette:
        print(f"WARNING: palette has no {INK} ink; outlines will map to the nearest palette colour", file=sys.stderr)

    lo, hi = scene.bbox()
    y0, y1 = tight_y_range(scene)
    # inset the slice range by 2% per end so no slice grazes an empty tangent plane
    pad = 0.02 * (y1 - y0)
    y0, y1 = y0 + pad, y1 - pad

    preview_path = Path(args.preview)
    strip_path = Path(args.strip) if args.strip else TOOLS.parent / "artifacts" / f"{args.name}_slices.strip.png"

    t0 = time.time()
    cells, strip = slice_scene(
        scene, n_slices=args.slices, cell=args.cell, palette_hex=palette, ink_hex=INK, y_range=(y0, y1)
    )
    t_slices = time.time() - t0

    t0 = time.time()
    preview = frame_prop(
        scene, "iso", size=args.size, supersample=2, target_fill=0.86,
        yaw_deg=args.yaw, elev_deg=args.elev, palette_lock=False,
    )
    pal_rgb = np.array([hex_rgb(h) for h in palette], dtype=np.int32)
    preview = quantize_rgba(preview, pal_rgb)
    t_iso = time.time() - t0

    # palette lock verification
    strip_opaque, strip_locked, strip_bad = palette_usage(strip, palette)
    prev_opaque, prev_locked, prev_bad = palette_usage(preview, palette)
    if strip_bad or prev_bad:
        print(f"ERROR: palette lock failed (strip offenders: {strip_bad[:5]}, preview offenders: {prev_bad[:5]})", file=sys.stderr)
        return 3

    # save outputs
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    preview.save(preview_path, format="PNG")
    strip_path.parent.mkdir(parents=True, exist_ok=True)
    strip.save(strip_path, format="PNG")

    total_opaque = strip_opaque + prev_opaque
    total_locked = strip_locked + prev_locked
    lock_pct = 100.0 * total_locked / max(1, total_opaque)

    print(f"Sheet verified: {sheet_path} ({sw}x{sh} 2x2, quadrant alpha px {quad_px})")
    print(f"Scene: {scene.name} - {len(scene.prims)} primitives, {len(scene.materials)} materials")
    print(f"Slices: {args.slices} x {args.cell}x{args.cell} ({t_slices:.1f}s) | true y-range {y0:.3f} .. {y1:.3f}")
    print(f"Palette lock (--colours, {len(palette)} colours): {lock_pct:.2f}% of {total_opaque:,} opaque px in palette")
    print(f"Raw slice strip: {strip_path} ({strip.width}x{strip.height})")
    print(f"ISO preview: {preview_path} ({preview.width}x{preview.height}) yaw {args.yaw:.0f}deg elev {args.elev:.0f}deg ({t_iso:.1f}s)")
    print(f"Outline shading: 1px {INK} ink outline + 1px light/shadow edge per slice; 3-tone cel + bold ink on preview")

    if args.html:
        stats = {
            "Asset / review name": args.name,
            "Scene key": scene.name,
            "Slices": f"{args.slices} (allowed {MIN_SLICES}-{MAX_SLICES})",
            "Slice cell": f"{args.cell}x{args.cell} RGBA",
            "Raw strip": f"{strip.width}x{strip.height} px (work artifact)",
            "Slice y-range": f"{y0:.3f} .. {y1:.3f} world units",
            "Palette lock (--colours)": f"{len(palette)} colours · {lock_pct:.2f}% of {total_opaque:,} px",
            "Per-slice shading": f"1px {INK} ink + 1px light/shadow",
            "Accents": "#8B5CF6 purple · #F59E0B gold",
            "4-view sheet": f"{sw}x{sh} 2x2 (Top/Side/Front/Back)",
            "AFTER candidate": f"{preview.width}x{preview.height} PNG · yaw {args.yaw:.0f}° · elev {args.elev:.0f}°",
            "Stacked form": "3D SDF sculpt → 4 orthographic views + N horizontal slices + iso preview",
        }
        html_path = Path(args.html)
        write_viewer(html_path, args, scene, sheet_path, preview_path, strip_path, palette, y0, y1, stats)
        print(f"Viewer HTML: {html_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
