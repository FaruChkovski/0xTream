#!/usr/bin/env python3
"""0xtream Gemini green-screen art pipeline.

Turns raw #00FF00 (or auto-detected) chroma-key images into game-ready transparent PNGs.

Examples
--------
Single image:
    python tools/process_sprites.py art_src/janitor_raw.png assets/sprites --name janitor --pad 8 --max-side 512

Fixed grid sprite sheet (3 rows x 4 columns, 12 frames):
    python tools/process_sprites.py art_src/rat_sheet.png assets/sprites --mode sheet --rows 3 --cols 4 --name rat --names rat_idle_0,rat_idle_1,...

(Keep --names shorter than the cell count to only export the first N cells.)

Separated characters in one image (no grid):
    python tools/process_sprites.py art_src/lineup.png assets/sprites --mode components --prefix enemy_ --max-side 512

Requirements: Pillow + NumPy (both already installed in 0xtream's Python).
All outputs are written with a manifest entry and an optional contact sheet for review.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_hex(value: str) -> tuple[int, int, int]:
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(ch * 2 for ch in v)
    if len(v) != 6:
        raise ValueError(f"Expected a hex colour like 00ff00, got: {value}")
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def detect_key(arr: np.ndarray) -> np.ndarray:
    """Median border colour, robust to shading and gradients in AI-generated backgrounds."""
    h, w, _ = arr.shape
    border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    return np.median(border, axis=0)


def border_connected_mask(candidate: np.ndarray) -> np.ndarray:
    """Flood-fill only from the image border so interior greens (slime, acid, leaves) survive."""
    h, w = candidate.shape
    seen = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    cand_list = candidate.tolist()
    seen_l = seen.tolist() if False else None
    # Use flat bytearrays for speed on 1-4 megapixel images.
    cand_flat = candidate.ravel().tobytes()
    seen_flat = bytearray(h * w)

    def push(x: int, y: int):
        i = y * w + x
        if not seen_flat[i] and cand_flat[i]:
            seen_flat[i] = 1
            q.append(i)

    for x in range(w):
        push(x, 0)
        push(x, h - 1)
    for y in range(h):
        push(0, y)
        push(w - 1, y)
    while q:
        idx = q.popleft()
        y, x = divmod(idx, w)
        if x > 0:
            j = idx - 1
            if not seen_flat[j] and cand_flat[j]:
                seen_flat[j] = 1
                q.append(j)
        if x + 1 < w:
            j = idx + 1
            if not seen_flat[j] and cand_flat[j]:
                seen_flat[j] = 1
                q.append(j)
        if y > 0:
            j = idx - w
            if not seen_flat[j] and cand_flat[j]:
                seen_flat[j] = 1
                q.append(j)
        if y + 1 < h:
            j = idx + w
            if not seen_flat[j] and cand_flat[j]:
                seen_flat[j] = 1
                q.append(j)
    return np.frombuffer(bytes(seen_flat), dtype=np.uint8).reshape(h, w).astype(bool)


def dilate(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    m = mask.copy()
    for _ in range(radius):
        n = m.copy()
        n[1:, :] |= m[:-1, :]
        n[:-1, :] |= m[1:, :]
        n[:, 1:] |= m[:, :-1]
        n[:, :-1] |= m[:, 1:]
        m = n
    return m


def erode(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    return ~dilate(~mask, radius)


def soft_alpha(alpha: np.ndarray, radius: int = 1) -> np.ndarray:
    """Tiny feather on the alpha edge; preserves crisp ink outlines."""
    if radius <= 0:
        return alpha
    a = alpha.astype(np.float32)
    for _ in range(radius):
        b = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5.0
        # only soften pixels that are on the boundary
        edge = (alpha > 0) & (dilate(alpha == 0, 1))
        a = np.where(edge, b, a)
    return np.clip(a, 0, 255).astype(np.uint8)


def connected_components(mask: np.ndarray, min_area: int):
    """4-connected components over a boolean mask. Returns [(x0,y0,x1,y1,area,mask_slice_indices?)]."""
    h, w = mask.shape
    flat = mask.ravel().tobytes()
    (h * w)
    seen = bytearray(h * w)
    comps = []
    for start in range(h * w):
        if not flat[start] or seen[start]:
            continue
        q = deque([start])
        seen[start] = 1
        idxs = []
        minx = maxx = start % w
        miny = maxy = start // w
        while q:
            idx = q.popleft()
            idxs.append(idx)
            y, x = divmod(idx, w)
            if x < minx: minx = x
            if x > maxx: maxx = x
            if y < miny: miny = y
            if y > maxy: maxy = y
            if x > 0:
                j = idx - 1
                if flat[j] and not seen[j]: seen[j] = 1; q.append(j)
            if x + 1 < w:
                j = idx + 1
                if flat[j] and not seen[j]: seen[j] = 1; q.append(j)
            if y > 0:
                j = idx - w
                if flat[j] and not seen[j]: seen[j] = 1; q.append(j)
            if y + 1 < h:
                j = idx + w
                if flat[j] and not seen[j]: seen[j] = 1; q.append(j)
        if len(idxs) >= min_area:
            comps.append((minx, miny, maxx + 1, maxy + 1, len(idxs)))
    comps.sort(key=lambda c: (c[1] // max(1, h // 12), c[0]))
    return comps


# ---------------------------------------------------------------------------
# Keying
# ---------------------------------------------------------------------------

def key_image(img: Image.Image, key_rgb: tuple[int, int, int], tol: float, despill: float, feather: int = 1, debug: bool = False) -> Image.Image:
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba).astype(np.float32) / 255.0
    rgb = arr[:, :, :3]
    key = np.array(key_rgb, dtype=np.float32) / 255.0
    dist = np.sqrt(np.sum((rgb - key) ** 2, axis=2))  # 0..~1.73
    # Chroma-key distance should be tolerant of shading while rejecting greens in the subject.
    # A pixel is a key candidate when it's close to the border key colour OR strongly near-pure green.
    candidate = dist < tol
    # pure chroma spill candidates (e.g. #00ff00 highlights), only when connected to the border
    pure_green = (rgb[:, :, 1] > 0.72) & (rgb[:, :, 0] < 0.35) & (rgb[:, :, 2] < 0.35)
    candidate |= pure_green & (np.sqrt(np.sum((rgb - np.array([0.0, 1.0, 0.0], dtype=np.float32)) ** 2, axis=2)) < tol + 0.12)
    bg = border_connected_mask(candidate)
    alpha = np.where(bg, 0.0, 1.0).astype(np.float32)

    # Soft matte on the fringe: pixels that survived but are a blend of key + foreground.
    fringe = dilate(bg, 2) & (~bg) & (dist < tol * 2.6)
    if feather > 0:
        fringe_alpha = np.clip((dist - tol * 0.55) / max(0.001, tol * 1.65), 0.0, 1.0)
        alpha = np.where(fringe, np.minimum(alpha, fringe_alpha), alpha)

    # Despill edge pixels (and any strongly green-tinted near-background pixels).
    r, g, b = rgb[:, :, 0].copy(), rgb[:, :, 1].copy(), rgb[:, :, 2].copy()
    if despill > 0.0:
        edge = dilate(bg, 3) & (~bg)
        limit = np.maximum(r, b)
        spill = np.clip((g - limit) * 1.0, 0.0, 1.0)  # excess green over max(red, blue)
        g_new = np.where(edge, g - spill * despill * 1.2, g)
        g_new = np.where(~bg, np.minimum(g_new, np.maximum(r, b) + 0.12 + (1.0 - despill) * 0.3), g_new)
        g = np.clip(g_new, 0.0, 1.0)
        rgb_out = np.stack([r, g, b], axis=2)
    else:
        rgb_out = rgb
    alpha_u8 = soft_alpha((alpha * 255.0).astype(np.uint8), feather)
    out = np.zeros_like(arr)
    out[:, :, :3] = rgb_out
    out[:, :, 3] = alpha_u8.astype(np.float32) / 255.0
    out_img = Image.fromarray((np.clip(out, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "RGBA")
    if debug:
        # show removed background as magenta for inspection
        dbg = np.asarray(rgba).copy()
        dbg[bg, :3] = np.array([255, 0, 255], dtype=np.uint8)
        dbg[:, :, 3] = 255
        out_img.info["debug_mask"] = Image.fromarray(dbg, "RGBA")
    return out_img


def trim_and_resize(rgba: Image.Image, pad: int, max_side: int, anchor: str = "bottom") -> tuple[Image.Image, dict]:
    arr = np.asarray(rgba)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0:
        return None, {}
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    crop = rgba.crop((max(0, x0 - pad), max(0, y0 - pad), min(rgba.width, x1 + pad), min(rgba.height, y1 + pad)))
    if max_side > 0 and max(crop.width, crop.height) > max_side:
        s = max_side / float(max(crop.width, crop.height))
        crop = crop.resize((max(1, int(round(crop.width * s))), max(1, int(round(crop.height * s)))), Image.LANCZOS)
    info = {"bbox": [x0, y0, x1, y1], "trimmed_size": [crop.width, crop.height], "anchor": anchor}
    return crop, info


# ---------------------------------------------------------------------------
# Contact sheet
# ---------------------------------------------------------------------------

def build_contact_sheet(images: list[tuple[str, Image.Image]], path: Path, cols: int = 6, cell: int = 256):
    if not images:
        return
    rows = math.ceil(len(images) / cols)
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (28, 22, 42, 255))
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(images):
        cx = (i % cols) * cell
        cy = (i // cols) * cell
        d.rectangle((cx + 3, cy + 3, cx + cell - 4, cy + cell - 4), outline=(76, 60, 104, 255), width=2)
        s = min((cell - 34) / max(1, im.width), (cell - 46) / max(1, im.height))
        thumb = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        sheet.alpha_composite(thumb, (cx + (cell - thumb.width) // 2, cy + (cell - 20 - thumb.height) // 2))
        d.text((cx + 10, cy + cell - 24), name[:26], fill=(236, 226, 200, 255), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(path)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="0xtream green-screen sprite processor")
    ap.add_argument("input", help="Raw input image (png/jpg/webp)")
    ap.add_argument("output_dir", nargs="?", default="assets/sprites", help="Output directory")
    ap.add_argument("--name", default=None, help="Output base name (single/components prefix). Defaults to input stem.")
    ap.add_argument("--names", default=None, help="Comma separated names for sheet frames (in row-major order)")
    ap.add_argument("--mode", choices=["single", "sheet", "components"], default="single")
    ap.add_argument("--rows", type=int, default=1, help="Sheet rows (sheet mode)")
    ap.add_argument("--cols", type=int, default=1, help="Sheet columns (sheet mode)")
    ap.add_argument("--key", default="auto", help="Chroma hex like 00ff00, or 'auto' to sample the border")
    ap.add_argument("--tolerance", type=float, default=0.24, help="Key colour tolerance (0.1 tight .. 0.35 loose)")
    ap.add_argument("--despill", type=float, default=0.65, help="Green fringe suppression 0..1")
    ap.add_argument("--feather", type=int, default=1, help="Alpha feather radius in px (0-2)")
    ap.add_argument("--pad", type=int, default=8, help="Transparent padding around trimmed output")
    ap.add_argument("--max-side", type=int, default=512, help="Resize longest side to this many px (0 = keep)")
    ap.add_argument("--min-area", type=int, default=400, help="Minimum foreground area for components mode")
    ap.add_argument("--manifest", default=None, help="Manifest JSON path (default: <output_dir>/manifest.json)")
    ap.add_argument("--merge-manifest", action="store_true", help="Merge into existing manifest instead of replacing entries with the same file")
    ap.add_argument("--contact-sheet", default=None, help="Optional contact sheet output path")
    ap.add_argument("--debug-mask", default=None, help="Optional debug mask output path")
    ap.add_argument("--keep-all", action="store_true", help="When slicing sheets, export empty cells too (skipped by default)")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    in_path = Path(args.input)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    img = Image.open(in_path)
    arr = np.asarray(img.convert("RGB")).astype(np.float32) / 255.0
    if args.key.lower() == "auto":
        key_rgb = tuple(int(round(c * 255)) for c in detect_key(arr))
    else:
        key_rgb = parse_hex(args.key)
    print(f"[process_sprites] input={in_path} size={img.size} key=#{key_rgb[0]:02x}{key_rgb[1]:02x}{key_rgb[2]:02x} tol={args.tolerance} mode={args.mode}")

    manifest_path = Path(args.manifest) if args.manifest else out_dir / "manifest.json"
    manifest = {}
    if manifest_path.exists():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                manifest = existing.get("sprites", existing)
        except Exception:
            manifest = {}

    exported: list[tuple[str, Image.Image]] = []
    debug_mask_img = None

    def export_one(rgba: Image.Image, out_name: str, extra: dict):
        nonlocal debug_mask_img
        crop, info = trim_and_resize(rgba, args.pad, args.max_side)
        if crop is None:
            return False
        out_path = out_dir / f"{out_name}.png"
        crop.save(out_path)
        entry = {"file": out_path.name, "source": in_path.name, "width": crop.width, "height": crop.height, **info, **extra}
        manifest[out_path.name] = entry
        exported.append((out_name, crop))
        if debug_mask_img is None and "debug_mask" in rgba.info:
            debug_mask_img = rgba.info["debug_mask"]
        return True

    if args.mode == "single":
        base = args.name or in_path.stem
        keyed = key_image(img, key_rgb, args.tolerance, args.despill, args.feather, bool(args.debug_mask))
        if not export_one(keyed, base, {"mode": "single"}):
            print("ERROR: no foreground left after keying. Try --tolerance lower or check the input image.", file=sys.stderr)
            return 2
    elif args.mode == "sheet":
        rows, cols = args.rows, args.cols
        if rows < 1 or cols < 1:
            print("ERROR: --rows and --cols must be >= 1", file=sys.stderr)
            return 2
        cw, ch = img.width // cols, img.height // rows
        names = [n.strip() for n in args.names.split(",")] if args.names else []
        base = args.name or in_path.stem
        idx = 0
        for r in range(rows):
            for c in range(cols):
                cell = img.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
                keyed = key_image(cell, key_rgb, args.tolerance, args.despill, args.feather, False)
                alpha = np.asarray(keyed)[:, :, 3]
                if int((alpha > 16).sum()) < args.min_area:
                    if args.keep_all:
                        pass
                    else:
                        idx += 1
                        continue
                if idx < len(names) and names[idx]:
                    out_name = names[idx]
                elif len(names) > 0 and idx >= len(names):
                    idx += 1
                    continue
                else:
                    out_name = f"{base}_r{r + 1}_c{c + 1}"
                export_one(keyed, out_name, {"mode": "sheet", "row": r, "col": c, "cell_index": idx})
                idx += 1
    else:  # components
        base = args.name or in_path.stem
        keyed = key_image(img, key_rgb, args.tolerance, args.despill, args.feather, bool(args.debug_mask))
        alpha = np.asarray(keyed)[:, :, 3]
        mask = alpha > 24
        # Join tiny gaps between parts of a character (neck, sword, glow) a little.
        merged = dilate(mask, 3)
        comps = connected_components(merged, args.min_area)
        comps.sort(key=lambda c: (c[1] // max(1, img.height // 14), c[0]))
        if not comps:
            print("ERROR: no components found. Try --min-area lower.", file=sys.stderr)
            return 2
        n = 0
        for (x0, y0, x1, y1, area) in comps:
            pad = 10
            cx0, cy0 = max(0, x0 - pad), max(0, y0 - pad)
            cx1, cy1 = min(img.width, x1 + pad), min(img.height, y1 + pad)
            crop = keyed.crop((cx0, cy0, cx1, cy1))
            # Mask the dilated merge area out so only real foreground pixels remain.
            c_arr = np.asarray(crop).copy()
            real = mask[cy0:cy1, cx0:cx1]
            # keep alpha only inside the original (undilated) region, union close connected parts
            c_arr[:, :, 3] = np.where(real, c_arr[:, :, 3], 0)
            im = Image.fromarray(c_arr, "RGBA")
            n += 1
            out_name = f"{base}_{n:02d}"
            export_one(im, out_name, {"mode": "components", "component": n, "area": int(area)})

    if not exported:
        print("ERROR: nothing exported.", file=sys.stderr)
        return 2

    manifest_path.write_text(json.dumps({"version": 1, "generator": "0xtream process_sprites.py", "sprites": manifest}, indent=2), encoding="utf-8")
    if args.contact_sheet:
        build_contact_sheet(exported, Path(args.contact_sheet))
    if args.debug_mask and debug_mask_img is not None:
        Path(args.debug_mask).parent.mkdir(parents=True, exist_ok=True)
        debug_mask_img.convert("RGB").save(args.debug_mask)
    print(f"[process_sprites] exported {len(exported)} sprite(s) -> {out_dir} | manifest: {manifest_path}")
    for name, im in exported:
        print(f"  {name}.png  {im.width}x{im.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
