#!/usr/bin/env python3
"""Magic-wand analysis for pending review candidates.

The Asset Overview's "Pending approvals" page has a Magic wand button that asks
this module to inspect every pending candidate (the latest ``after/`` file,
compared with ``before/`` and the pass notes) and turn the measurements into
concrete findings plus a ready-to-use "Improve note".

Image checks (PNG/JPG/WebP via Pillow + NumPy):
  * candidate file shared with another review (not asset-specific)
  * 4-view source sheet in art_src/props_views/ shared with other props
  * slice-strip sanity (height is a multiple of width): unique frames, duplicate
    runs, baked full-width opaque bars, content clipped at tile edges, tile
    fill %, off-centre drift, baseline jumps, flat palette
  * single-image upgrades: subject coverage, edge clipping, palette, size drift
    versus before, candidate identical to before

Audio checks (WAV via the standard library): duration drift, peak / clipping,
loudness, silent tail.

3D model checks (GLB parsed with the standard library + character SPECS from
tools/characters/verify_character_glb.py, loaded lazily): missing/unreadable GLB,
byte-identical to before.glb, missing required clips, loop seams for Idle/Move,
clip duration drift, triangle + material budgets, joint budget, authored height,
geometry below ground, hovering rest height, web file size, and preview /
action-sheet sanity (never sprite-vs-sheet framing).

Public API:
    enrich_payload(root, payload, use_cache=True) -> payload
        adds ``analysis`` to every review whose status is awaiting-approval or
        improve. Returns the same payload object for convenience.
    analyze_pending(root, use_cache=True) -> dict
        {"generated", "counts": {"pending", "analyzed"}, "items": [analysis...]}
    analyze_review(root, review, peers=None, use_cache=True) -> dict

The analysis is deterministic and offline; it never edits any file.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import struct
from datetime import datetime, timezone
from pathlib import Path

try:  # Pillow + NumPy ship with the asset generators; keep a graceful fallback.
    from PIL import Image
    import numpy as np
except Exception:  # pragma: no cover - optional at runtime
    Image = None
    np = None

ANALYZED_STATUSES = ("awaiting-approval", "improve")
STATUS_LABELS = {
    "awaiting-approval": "Pending approval",
    "improve": "Improve requested",
}

# Image thresholds
ALPHA_OPAQUE = 16          # alpha above this counts as visible content
BAR_ALPHA = 200            # a full-width row at/above this alpha is a "baked bar"
BAR_FILL = 0.98            # fraction of the row that must be opaque
FILL_TARGET_LO = 40.0      # recommended tile coverage range for a slice / sprite
FILL_TARGET_HI = 78.0
FILL_HIGH = 88.0
CENTER_TOL_FRAC = 0.10     # centroid offset (fraction of tile size) -> off-centre
BASELINE_DRIFT_FRAC = 0.08 # bottom-edge range (fraction of tile height) -> drift
COLOR_MIN = 8              # fewer unique opaque colours -> flat palette

# Finding weights -> readiness score (100 - penalties)
SEVERITY_WEIGHT = {"high": 22, "medium": 12, "low": 5}
VERDICT_LABEL = {"ready": "Looks ready", "close": "Almost ready", "rework": "Needs rework"}

# Model thresholds
MODEL_EXT = {".glb"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
TRI_BUDGET = 6000
TRI_BUDGET_BOSS = 15000
MAT_BUDGET = 6
MAT_BUDGET_BOSS = 10
MAX_GLB_BYTES = int(1.2 * 1024 * 1024)
HORDE_IDS = {
    "mudling", "rat", "oil_blob", "acid_slime", "moss_slime", "gold_slime",
    "food_scrap", "cursed_book", "dust_wraith", "armor_scrap",
}
EXPECTED_CLIP_DURATIONS = {"Idle": 2.0, "Move": 1.0, "Attack": 0.5, "Hit": 0.333}
BOSS_EXPECTED_CLIP_DURATIONS = {"Intro": 1.0, "Windup": 0.5, "Charge": 0.5, "Summon": 0.667}

# Short, concrete silhouette hints for known assets (used when the result is
# too abstract to read as the asset it replaces).
SUBJECT_HINTS = (
    ("anvil", "flat top face with a horn on one end, a narrow waist and a wide base, with gold rune engraving"),
    ("throne", "high gothic back with gold crown finials, armrests, a crimson cushion and a mop emblem"),
    ("bookshelf", "tall wooden case with rows of coloured book spines, gold bands and a skull topper"),
    ("shelf", "tall wooden case with rows of coloured book spines, gold bands and a top ornament"),
    ("chest", "domed lid with iron bands, a gold lock plate, corner brackets and a small glow of treasure"),
    ("cauldron", "round iron pot on three legs with a bubbling green brew, skull emblem and rising bubbles"),
    ("cart", "cart body with two brass wheels, a purple bucket and a mop holder"),
    ("barrel", "banded oak barrel with metal hoops, wood grain and a gold-rimmed bung"),
    ("torch", "wooden post with an iron collar and a cartoon orange-yellow flame"),
    ("banner", "hanging purple banner with gold trim, tassels and a gold mop emblem"),
)

_CACHE: dict[tuple, dict] = {}
_DIGEST_CACHE: dict[tuple, str] = {}
_MAX_CACHE = 256


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def _file_digest(path: Path) -> str:
    try:
        st = path.stat()
    except OSError:
        return ""
    key = (str(path), st.st_mtime_ns, st.st_size)
    hit = _DIGEST_CACHE.get(key)
    if hit is not None:
        return hit
    h = hashlib.sha256()
    try:
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return ""
    digest = h.hexdigest()
    if len(_DIGEST_CACHE) > 512:
        _DIGEST_CACHE.clear()
    _DIGEST_CACHE[key] = digest
    return digest


def _fmt_pct(v: float) -> str:
    return f"{v:.1f}%"


def _fmt_range(a: int, b: int | None = None) -> str:
    a = int(a)
    if b is None or b == a:
        return f"{a:02d}"
    return f"{a:02d}–{int(b):02d}"


def _human_list(items: list[str], conj: str = "and") -> str:
    items = [str(i) for i in items if str(i)]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} {conj} {items[1]}"
    return ", ".join(items[:-1]) + f" {conj} " + items[-1]


def _subject_name(review: dict) -> str:
    title = str(review.get("title") or review.get("id") or "asset").strip()
    for sep in (" — ", " – ", " - ", ": "):
        if sep in title:
            title = title.split(sep, 1)[0].strip()
            break
    return title


def _subject_hint(review: dict) -> str:
    hay = " ".join(
        str(review.get(k) or "") for k in ("id", "title", "game_path")
    ).lower()
    for key, hint in SUBJECT_HINTS:
        if key in hay:
            return hint
    return "the asset's own silhouette taken from a prop-specific 4-view sheet"


def _add(findings: list[dict], code: str, severity: str, title: str, detail: str, fix: str) -> None:
    findings.append({"code": code, "severity": severity, "title": title, "detail": detail, "fix": fix})


# --------------------------------------------------------------------------- #
# image analysis
# --------------------------------------------------------------------------- #
def _slice_runs(sigs: list[str]) -> list[tuple[int, int]]:
    """Return 1-based inclusive runs of consecutive identical slice signatures."""
    runs: list[tuple[int, int]] = []
    start = 0
    for i in range(1, len(sigs) + 1):
        if i == len(sigs) or sigs[i] != sigs[start]:
            runs.append((start + 1, i))
            start = i
    return runs


def _hex_rgb(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(int(rgb[0]), int(rgb[1]), int(rgb[2]))


def _sheet_groups(root: Path) -> dict[str, list[str]]:
    """Return {sheet filename: [other identical sheet filenames]} for art_src/props_views/*.png."""
    folder = root / "props_views"
    if not folder.is_dir():
        return {}
    digests: dict[str, list[str]] = {}
    for p in sorted(folder.glob("*.png")):
        d = _file_digest(p)
        if d:
            digests.setdefault(d, []).append(p.name)
    out: dict[str, list[str]] = {}
    for names in digests.values():
        if len(names) > 1:
            for n in names:
                out[n] = [m for m in names if m != n]
    return out


def _match_sheet(root: Path, review: dict, groups: dict[str, list[str]]) -> dict:
    """Find the 4-view source sheet under art_src/props_views/ that belongs to this review."""
    folder = root / "props_views"
    if not folder.is_dir():
        return {}
    rid = str(review.get("id") or "").lower()
    rid_c = rid.replace("_", "")
    title = str(review.get("title") or "").lower()
    subject_c = title.split(" — ")[0].split(" - ")[0].strip().replace(" ", "")
    for p in sorted(folder.glob("*.png")):
        stem = p.stem.lower()
        stem_c = stem.replace("_", "")
        if (rid and rid in stem) or (rid_c and rid_c in stem_c) or (subject_c and subject_c in stem_c):
            return {"name": p.name, "rel": f"props_views/{p.name}", "identical_to": groups.get(p.name, [])}
    return {}


def _analyze_image(after_path: Path, before_path: Path | None, review: dict, dup_of: list[str], sheet_info: dict | None = None) -> tuple[list[dict], dict]:
    findings: list[dict] = []
    metrics: dict = {}
    hint = _subject_hint(review)
    subject = _subject_name(review)

    if Image is None or np is None:
        _add(
            findings, "analysis-unavailable", "medium", "Image libraries unavailable",
            "Pillow/NumPy are not installed, so the candidate image could not be inspected.",
            "Install Pillow and NumPy, then run the Magic wand again.",
        )
        return findings, metrics

    try:
        im = Image.open(after_path)
        fmt = str(im.format or after_path.suffix.lstrip(".").upper())
        arr = np.asarray(im.convert("RGBA"))
    except Exception as exc:
        _add(
            findings, "unreadable", "high", "Candidate image cannot be read",
            f"Could not decode {after_path.name}: {exc}.",
            "Re-export the candidate as a valid PNG and run the Magic wand again.",
        )
        return findings, metrics

    h, w = int(arr.shape[0]), int(arr.shape[1])
    alpha = arr[:, :, 3]
    rgb = arr[:, :, :3]
    metrics.update({"format": fmt, "width": w, "height": h})

    # Before-image metrics for comparisons
    before_meta: dict = {}
    if before_path and before_path.is_file():
        try:
            bim = Image.open(before_path)
            barr = np.asarray(bim.convert("RGBA"))
            bh, bw = int(barr.shape[0]), int(barr.shape[1])
            bmask = barr[:, :, 3] > ALPHA_OPAQUE
            before_meta = {
                "width": bw, "height": bh,
                "fill_pct": round(float(bmask.mean() * 100.0), 1) if bmask.size else 0.0,
                "digest": _file_digest(before_path),
            }
            metrics.update({"before_width": bw, "before_height": bh, "before_fill_pct": before_meta["fill_pct"]})
        except Exception:
            before_meta = {}

    # Same file as Before -> nothing changed
    after_digest = _file_digest(after_path)
    if before_meta.get("digest") and before_meta["digest"] == after_digest:
        _add(
            findings, "same-as-before", "high", "Candidate identical to Before",
            f"The after/ file is byte-identical to before/ ({before_meta['width']}×{before_meta['height']}). Nothing changed.",
            "Produce a visibly different candidate — the after file must differ from the live asset.",
        )

    # Same file as another review's candidate -> not asset-specific
    metrics["duplicate_of"] = dup_of
    if dup_of:
        shared_sheet = bool(sheet_info and sheet_info.get("identical_to"))
        cand_fix = f"Generate a prop-specific candidate for {subject} instead of reusing the shared strip"
        cand_fix += " — the same strip is reused across reviews." if shared_sheet else f" — draw a recognisable {subject}: {hint}."
        _add(
            findings, "duplicate-candidate", "high", "Candidate shared with other reviews",
            "This candidate file is byte-identical to the candidate for "
            f"{len(dup_of)} other review{'s' if len(dup_of) != 1 else ''} "
            f"({_human_list(dup_of)}) — the result is not asset-specific.",
            cand_fix,
        )

    if sheet_info:
        metrics["source_sheet"] = sheet_info
        if sheet_info.get("identical_to"):
            others_sheets = sheet_info["identical_to"]
            _add(
                findings, "duplicate-sheet", "high", "Shared 4-view source sheet",
                f"The 4-view sheet art_src/{sheet_info['rel']} is byte-identical to "
                f"{len(others_sheets)} other prop sheet{'s' if len(others_sheets) != 1 else ''} "
                f"({_human_list(others_sheets)}) — the same generic sheet feeds every prop's strip.",
                f"Redraw art_src/{sheet_info['rel']} for {subject} ({hint}), then rebuild the strip with "
                f"tools/views_to_slices.py --sheet art_src/{sheet_info['rel']} --name {Path(sheet_info['name']).stem.replace('_views', '')}.",
            )

    is_strip = w >= 32 and h > w * 1.5 and h % w == 0
    if is_strip:
        n = h // w
        metrics.update({"is_strip": True, "slice_count": n, "slice_size": [w, w]})
        sigs: list[str] = []
        slice_cov: list[float] = []
        content_cov: list[float] = []
        content_centroids: list[tuple[float, float]] = []
        bottoms: list[int] = []
        bar_counts: list[int] = []
        bar_any_other: list[int] = []
        edge_px = {"left": 0, "right": 0, "top": 0, "bottom": 0}
        clipped_slices = 0
        unique_colors_set: set[tuple[int, int, int]] = set()
        color_counts: dict[tuple[int, int, int], int] = {}
        cx0 = (w - 1) / 2.0
        cy0 = (w - 1) / 2.0

        for i in range(n):
            sl = arr[i * w:(i + 1) * w]
            sl_alpha = alpha[i * w:(i + 1) * w]
            mask = sl_alpha > ALPHA_OPAQUE
            sigs.append(hashlib.md5(sl.tobytes()).hexdigest())
            slice_cov.append(float(mask.mean() * 100.0))
            # baked full-width opaque rows (UI bars translated into the sprite)
            row_fill = (sl_alpha >= BAR_ALPHA).mean(axis=1)
            bar_rows = np.nonzero(row_fill >= BAR_FILL)[0]
            bar_counts.append(int(bar_rows.size))
            if bar_rows.size and int(bar_rows.min()) > 0:
                bar_any_other.append(i + 1)
            content = mask.copy()
            if bar_rows.size:
                # Measure the actual prop without the baked bars.
                content[bar_rows, :] = False
            content_cov.append(float(content.mean() * 100.0))
            ys, xs = np.nonzero(content)
            if xs.size:
                content_centroids.append((float(xs.mean()), float(ys.mean())))
                bottoms.append(int(ys.max()))
                left = int(content[:, 0].sum())
                right = int(content[:, -1].sum())
                top = int(content[0, :].sum())
                bottom = int(content[-1, :].sum())
                edge_px["left"] += left
                edge_px["right"] += right
                edge_px["top"] += top
                edge_px["bottom"] += bottom
                if left or right or top or bottom:
                    clipped_slices += 1
            else:
                bottoms.append(-1)
            if content.any():
                cols = rgb[i * w:(i + 1) * w][content]
                uniq = np.unique(cols, axis=0)
                for c in map(tuple, uniq.tolist()):
                    unique_colors_set.add(c)
                # count pixels per colour (only when palette is small enough to matter)
                if len(unique_colors_set) <= 64:
                    for c in map(tuple, cols.tolist()):
                        color_counts[c] = color_counts.get(c, 0) + 1

        runs = _slice_runs(sigs)
        unique_slices = len(set(sigs))
        dup_slices = n - unique_slices
        fill = float(sum(content_cov) / max(1, len(content_cov)))
        unique_colors = len(unique_colors_set)
        palette = [_hex_rgb(c) for c, _ in sorted(color_counts.items(), key=lambda kv: -kv[1])[:5]] if color_counts else []

        offsets = [math.hypot(cx - cx0, cy - cy0) for cx, cy in content_centroids] or [0.0]
        mean_off = float(sum(offsets) / len(offsets))
        max_off = float(max(offsets))
        valid_bottoms = [b for b in bottoms if b >= 0]
        baseline_jump = int(max(valid_bottoms) - min(valid_bottoms)) if valid_bottoms else 0
        bar_slices = sum(1 for c in bar_counts if c > 0)
        bar_px = int(round(sum(bar_counts) / max(1, bar_slices))) if bar_slices else 0

        metrics.update({
            "unique_slices": unique_slices,
            "duplicate_slices": dup_slices,
            "runs": [list(r) for r in runs],
            "fill_pct": round(fill, 1),
            "unique_colors": unique_colors,
            "palette": palette,
            "baked_bar_px": bar_px,
            "baked_bar_slices": bar_slices,
            "clipped_slices": clipped_slices,
            "edge_px": edge_px,
            "centroid_offset_px": {"mean": round(mean_off, 1), "max": round(max_off, 1)},
            "baseline_jump_px": baseline_jump,
            "slice_size": [w, w],
        })

        # --- findings -------------------------------------------------------
        if dup_slices > 0:
            repeat_runs = [_fmt_range(a, b) for a, b in runs if b > a]
            runs_text = _human_list(repeat_runs)
            pct = dup_slices * 100.0 / n
            sev = "high" if unique_slices <= max(2, n // 4) else "medium"
            _add(
                findings, "duplicate-slices", sev, "Repeated frames in the rotation",
                f"Only {unique_slices} of {n} slices are unique — {dup_slices} ({pct:.0f}%) are repeats "
                f"(repeated runs: {runs_text}). There is no real rotation between frames.",
                f"Render {n} distinct azimuth frames around the prop; only {unique_slices} are unique today "
                f"({runs_text} repeat).",
            )

        if bar_slices >= max(2, n // 2):
            where = "the top of every slice" if not bar_any_other else "slice boundaries"
            _add(
                findings, "baked-bar", "high", "Baked accent bar in the sprite",
                f"{bar_px} opaque rows span the full {w} px width at {where} in {bar_slices}/{n} slices "
                "(the accent stripe is baked into the pixels).",
                f"Remove the {bar_px} px opaque accent bar baked across {where} — separators must stay transparent.",
            )

        if clipped_slices > 0:
            sides = [name for name in ("left", "right", "top", "bottom") if edge_px[name] > 0]
            _add(
                findings, "clipped", "high", "Prop clipped by the tile edge",
                f"Content touches the tile edge in {clipped_slices}/{n} slices "
                f"({', '.join(f'{s} {edge_px[s]} px' for s in sides)}) — the silhouette is cut off by the frame.",
                f"Keep the whole prop inside the {w}×{w} tile with at least 8 px transparent margin — "
                f"it is clipped at the {_human_list(sides, 'and')} edge in {clipped_slices}/{n} slices.",
            )

        if fill < 25.0:
            _add(
                findings, "underfilled", "medium", "Prop is tiny in the tile",
                f"The prop fills only {_fmt_pct(fill)} of each {w}×{w} tile (recommended ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}%).",
                f"Scale the prop up to fill ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}% of each {w}×{w} tile "
                f"(currently {_fmt_pct(fill)}), keeping the 8 px margin.",
            )
        elif fill < FILL_TARGET_LO:
            _add(
                findings, "underfilled", "low", "Prop under-fills the tile",
                f"Tile coverage is {_fmt_pct(fill)} (recommended ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}%).",
                f"Scale the prop up slightly towards ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}% tile coverage (now {_fmt_pct(fill)}).",
            )
        elif fill > FILL_HIGH:
            _add(
                findings, "overfilled", "medium", "Prop fills the tile edge-to-edge",
                f"Tile coverage is {_fmt_pct(fill)} — there is no breathing room around the silhouette.",
                f"Leave a transparent margin: target ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}% tile coverage (now {_fmt_pct(fill)}).",
            )

        if max_off > w * CENTER_TOL_FRAC:
            _add(
                findings, "off-center", "medium", "Prop drifts off-centre",
                f"The prop's centre of mass is up to {max_off:.0f} px (mean {mean_off:.0f} px) away from the tile centre "
                f"({cx0:.0f}, {cy0:.0f}).",
                f"Recentre each frame on the {w}×{w} tile — the prop is up to {max_off:.0f} px off-centre today.",
            )

        if baseline_jump > w * BASELINE_DRIFT_FRAC:
            lo, hi = min(valid_bottoms), max(valid_bottoms)
            _add(
                findings, "baseline-drift", "medium", "Base jumps between frames",
                f"The lowest opaque row swings from {lo} to {hi} ({baseline_jump} px) across slices — the prop bobs instead of standing still.",
                f"Anchor the prop on one baseline — the bottom edge currently jumps {baseline_jump} px between slices.",
            )

        if unique_colors < COLOR_MIN:
            pal = ", ".join(palette[:4]) if palette else "n/a"
            _add(
                findings, "flat-palette", "medium", "Flat 3-colour look" if unique_colors <= 3 else "Flat palette",
                f"Only {unique_colors} flat colour{'s' if unique_colors != 1 else ''} ({pal}) — no shading, highlights or outline depth.",
                f"Add shading, highlights and outline depth — the strip uses only {unique_colors} flat colours ({pal}).",
            )
    else:
        # ---- single-image upgrade ------------------------------------------
        mask = alpha > ALPHA_OPAQUE
        fill = float(mask.mean() * 100.0) if mask.size else 0.0
        cols = rgb[mask]
        uniq_set = set(map(tuple, np.unique(cols, axis=0).tolist())) if cols.size else set()
        unique_colors = len(uniq_set)
        color_counts = {}
        if 0 < unique_colors <= 64:
            for c in map(tuple, cols.tolist()):
                color_counts[c] = color_counts.get(c, 0) + 1
        palette = [_hex_rgb(c) for c, _ in sorted(color_counts.items(), key=lambda kv: -kv[1])[:5]] if color_counts else []
        edge = {
            "left": int(mask[:, 0].sum()), "right": int(mask[:, -1].sum()),
            "top": int(mask[0, :].sum()), "bottom": int(mask[-1, :].sum()),
        }
        metrics.update({
            "is_strip": False, "fill_pct": round(fill, 1), "unique_colors": unique_colors,
            "palette": palette, "edge_px": edge,
        })

        if fill < 15.0:
            _add(
                findings, "tiny-subject", "medium", "Subject is tiny in the frame",
                f"Opaque content covers only {_fmt_pct(fill)} of the {w}×{h} image — it will read as a speck in game.",
                f"Scale the subject up to fill ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}% of the frame (currently {_fmt_pct(fill)}).",
            )
        elif fill > FILL_HIGH:
            _add(
                findings, "overfilled", "low", "No transparent margin",
                f"Opaque content covers {_fmt_pct(fill)} of the {w}×{h} image.",
                f"Trim or leave a transparent margin (target ~{FILL_TARGET_LO:.0f}–{FILL_TARGET_HI:.0f}% coverage, now {_fmt_pct(fill)}).",
            )
        touching = [name for name in ("left", "right", "top", "bottom") if edge[name] > 0]
        if touching:
            _add(
                findings, "edge-clip", "medium", "Subject touches the frame edge",
                f"Opaque pixels touch the image border ({', '.join(f'{s} {edge[s]} px' for s in touching)}) — the subject is clipped.",
                f"Add a transparent margin so the subject stays off the frame edge ({_human_list(touching, 'and')}).",
            )
        if unique_colors < COLOR_MIN:
            pal = ", ".join(palette[:4]) if palette else "n/a"
            _add(
                findings, "flat-palette", "low", "Flat palette",
                f"Only {unique_colors} flat colour{'s' if unique_colors != 1 else ''} ({pal}) in the candidate.",
                f"Add shading, highlights and outline depth — the image uses only {unique_colors} flat colours ({pal}).",
            )
        if before_meta:
            bw, bh = before_meta["width"], before_meta["height"]
            longest_b = max(bw, bh) or 1
            longest_a = max(w, h) or 1
            drift = abs(longest_a - longest_b) * 100.0 / longest_b
            ratio_a = w / max(1, h)
            ratio_b = bw / max(1, bh)
            aspect_drift = abs(ratio_a - ratio_b) / max(1e-6, ratio_b) * 100.0
            metrics["size_drift_pct"] = round(drift, 1)
            metrics["aspect_drift_pct"] = round(aspect_drift, 1)
            if drift > 20.0 or aspect_drift > 15.0:
                _add(
                    findings, "size-drift", "medium", "Dimensions drift from the live asset",
                    f"Size changed from {bw}×{bh} (Before) to {w}×{h} ({drift:.0f}% on the longest side, "
                    f"{aspect_drift:.0f}% aspect change).",
                    f"Match the live asset's framing: {bw}×{bh} → {w}×{h} is a {drift:.0f}% size / {aspect_drift:.0f}% aspect change.",
                )
    return findings, metrics


# --------------------------------------------------------------------------- #
# audio analysis
# --------------------------------------------------------------------------- #
def _analyze_audio(after_path: Path, before_path: Path | None, review: dict) -> tuple[list[dict], dict]:
    findings: list[dict] = []
    metrics: dict = {}
    if after_path.suffix.lower() != ".wav":
        metrics["format"] = after_path.suffix.lstrip(".").upper()
        _add(
            findings, "manual-review", "low", "Audio needs a manual listen",
            f"Automated audio checks read WAV only; this candidate is {after_path.suffix.upper() or 'unknown format'}.",
            "Listen to the before/after pair and judge timing, tone and level by ear.",
        )
        return findings, metrics
    try:
        import wave

        with wave.open(str(after_path), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            rate = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
    except Exception as exc:
        _add(
            findings, "unreadable", "high", "Audio file cannot be read",
            f"Could not decode {after_path.name}: {exc}.",
            "Re-export the WAV and run the Magic wand again.",
        )
        return findings, metrics

    duration = nframes / float(rate or 1)
    metrics.update({"format": "WAV", "duration": round(duration, 2), "sample_rate": rate, "channels": ch, "sample_width": sw})

    if np is not None and len(raw):
        dtype = {1: np.uint8, 2: np.int16, 4: np.int32}.get(sw)
        if dtype is not None:
            data = np.frombuffer(raw, dtype=dtype).astype(np.float64)
            if sw == 1:
                data = (data - 128.0) / 128.0
            else:
                data = data / float(2 ** (8 * sw - 1))
            data = data.reshape(-1, ch) if ch > 1 else data.reshape(-1, 1)
            mono = data.mean(axis=1)
            peak = float(np.max(np.abs(data))) if data.size else 0.0
            rms = float(np.sqrt(np.mean(mono ** 2))) if mono.size else 0.0
            clip_frac = float(np.mean(np.abs(data) >= 0.999)) * 100.0
            peak_db = 20 * math.log10(peak) if peak > 0 else -120.0
            rms_db = 20 * math.log10(rms) if rms > 0 else -120.0
            # trailing silence: walk back from the end while |sample| < -60 dBFS
            thresh = 0.001
            silent = np.abs(mono) < thresh
            tail = 0
            for i in range(len(silent) - 1, -1, -1):
                if silent[i]:
                    tail += 1
                else:
                    break
            tail_sec = tail / float(rate or 1)
            metrics.update({
                "peak_dbfs": round(peak_db, 1), "rms_dbfs": round(rms_db, 1),
                "clipped_pct": round(clip_frac, 2), "silent_tail": round(tail_sec, 2),
            })
            if clip_frac > 0.01 or peak >= 0.999:
                _add(
                    findings, "audio-clipping", "high" if clip_frac > 0.5 else "medium", "Audio hits full scale",
                    f"Peak reaches {peak_db:.1f} dBFS and {clip_frac:.2f}% of samples sit at full scale.",
                    "Lower the level by about 3 dB and add a limiter so peaks stay under -1 dBFS.",
                )
            elif rms_db < -30.0:
                _add(
                    findings, "audio-quiet", "low", "Mix is quiet",
                    f"RMS level is {rms_db:.1f} dBFS with peaks at {peak_db:.1f} dBFS.",
                    "Raise the level so RMS sits around -18 to -14 dBFS with peaks near -3 dBFS.",
                )
            if duration > 0.2 and tail_sec > max(0.15, duration * 0.15):
                _add(
                    findings, "audio-silent-tail", "medium", "Silent tail at the end",
                    f"{tail_sec:.2f} s of the {duration:.2f} s clip ({tail_sec * 100 / max(duration, 0.01):.0f}%) is silence at the end.",
                    f"Trim the trailing silence and end on a clean decay (currently {tail_sec:.2f} s silent tail).",
                )

    if before_path and before_path.is_file() and before_path.suffix.lower() == ".wav":
        try:
            import wave

            with wave.open(str(before_path), "rb") as wf:
                bdur = wf.getnframes() / float(wf.getframerate() or 1)
            metrics["before_duration"] = round(bdur, 2)
            diff = abs(duration - bdur)
            if diff > max(0.2, bdur * 0.3):
                _add(
                    findings, "audio-duration-drift", "medium", "Duration drift from the live asset",
                    f"Clip length changed from {bdur:.2f} s (Before) to {duration:.2f} s.",
                    f"Keep the clip close to the live asset's length ({bdur:.2f} s) unless the brief asks for a different duration.",
                )
        except Exception:
            pass
    return findings, metrics


# --------------------------------------------------------------------------- #
# model (GLB) analysis
# --------------------------------------------------------------------------- #
_CT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
_CHAR_TOOLS: dict | None = None


def _character_tools() -> dict:
    """Lazily load SPECS from tools/characters/verify_character_glb.py (never at import time)."""
    global _CHAR_TOOLS
    if _CHAR_TOOLS is not None:
        return _CHAR_TOOLS
    result: dict = {"specs": {}}
    try:
        import importlib.util

        path = Path(__file__).resolve().parent / "characters" / "verify_character_glb.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_xtream_character_verify", path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                result["specs"] = dict(getattr(mod, "SPECS", {}) or {})
    except Exception:
        result = {"specs": {}}
    _CHAR_TOOLS = result
    return result


def _glb_parse(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError("file is too small to be a GLB")
    magic, version, _total = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError("missing glTF magic header")
    if version != 2:
        raise ValueError(f"unsupported glTF container version {version}")
    jlen, jtype = struct.unpack_from("<I4s", data, 12)
    if jtype != b"JSON":
        raise ValueError("first GLB chunk is not JSON")
    json_end = 20 + int(jlen)
    if json_end > len(data):
        raise ValueError("truncated JSON chunk")
    j = json.loads(data[20:json_end].decode("utf-8"))
    if not isinstance(j, dict):
        raise ValueError("GLB JSON chunk is not an object")
    binc = b""
    if json_end + 8 <= len(data):
        blen, btype = struct.unpack_from("<I4s", data, json_end)
        if btype == b"BIN\x00":
            binc = data[json_end + 8:json_end + 8 + int(blen)]
    return j, binc


def _glb_accessor(j: dict, binc: bytes, idx: int) -> list:
    acc = j["accessors"][idx]
    bv = j["bufferViews"][acc["bufferView"]]
    fmt, size = _CT[acc["componentType"]]
    n = _NC[acc["type"]]
    stride = bv.get("byteStride", size * n)
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    out = []
    for i in range(int(acc["count"])):
        vals = struct.unpack_from("<" + fmt * n, binc, off + i * stride)
        out.append(vals if n > 1 else vals[0])
    return out


def _glb_time_max(j: dict, binc: bytes, idx: int) -> float:
    acc = j["accessors"][idx]
    mx = acc.get("max")
    if isinstance(mx, list) and mx:
        try:
            return float(mx[0])
        except Exception:
            pass
    best = 0.0
    for v in _glb_accessor(j, binc, idx):
        try:
            best = max(best, float(v[0] if isinstance(v, (tuple, list)) else v))
        except Exception:
            continue
    return best


def _glb_loop_bad_channels(j: dict, binc: bytes, anim: dict) -> tuple[int, float]:
    bad = 0
    worst = 0.0
    samplers = anim.get("samplers") or []
    for ch in anim.get("channels") or []:
        try:
            s = samplers[ch["sampler"]]
            out_idx = s.get("output")
            if out_idx is None:
                continue
            vals = _glb_accessor(j, binc, out_idx)
            if len(vals) < 2:
                continue
            first, last = vals[0], vals[-1]
            if isinstance(first, (tuple, list)):
                diff = max(abs(float(a) - float(b)) for a, b in zip(first, last))
                if (ch.get("target") or {}).get("path") == "rotation":
                    # q and -q are the same rotation; accept either sign match.
                    diff = min(diff, max(abs(float(a) + float(b)) for a, b in zip(first, last)))
            else:
                diff = abs(float(first) - float(last))
        except Exception:
            continue
        if diff > 1e-3:
            bad += 1
            worst = max(worst, diff)
    return bad, worst


def _resolve_spec(review: dict, model_path: Path | None) -> tuple[str, dict]:
    specs = _character_tools().get("specs") or {}
    candidates: list[str] = []
    rid = str(review.get("id") or "").lower()
    if rid:
        candidates.append(rid)
    gp = Path(str(review.get("game_path") or "")).stem.lower()
    if gp:
        candidates.append(gp)
    ao = Path(str(review.get("after_original") or "")).stem.lower()
    if ao:
        candidates.append(ao)
    if model_path is not None and model_path.stem.lower() != "after":
        candidates.append(model_path.stem.lower())
    for c in candidates:
        if c in specs:
            return c, specs[c]
    return (candidates[0] if candidates else ""), {}


def _pick_glb(folder: Path, review_id: str = "") -> Path | None:
    if not folder.is_dir():
        return None
    glbs = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in MODEL_EXT), key=lambda p: p.name)
    if not glbs:
        return None
    for p in glbs:
        if p.name.lower() == "after.glb":
            return p
    for p in glbs:
        if review_id and p.stem.lower() == review_id.lower():
            return p
    return glbs[0]


def _pick_preview_image(folder: Path) -> Path | None:
    if not folder.is_dir():
        return None
    images = sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif") and p.name.lower().startswith("after")),
        key=lambda p: p.name,
    )
    for p in images:
        if p.name.lower() == "after.png":
            return p
    return images[0] if images else None


def _pick_action_sheet(folder: Path) -> Path | None:
    if not folder.is_dir():
        return None
    for p in sorted(folder.iterdir(), key=lambda p: p.name):
        if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif") and p.name.lower().startswith("action_sheet"):
            return p
    return None


def _pick_before_glb(iter_dir: Path | None) -> Path | None:
    if iter_dir is None:
        return None
    folder = iter_dir / "before"
    if not folder.is_dir():
        return None
    glbs = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in MODEL_EXT), key=lambda p: p.name)
    if not glbs:
        return None
    for p in glbs:
        if p.name.lower() == "before.glb":
            return p
    return glbs[0]


def _locate_model(root: Path, review: dict, after_path: Path | None) -> Path | None:
    rel = str(review.get("model_url") or "")
    if rel:
        p = root / rel
        if p.is_file():
            return p
    if after_path is not None and after_path.suffix.lower() in MODEL_EXT and after_path.is_file():
        return after_path
    if after_path is not None:
        found = _pick_glb(after_path.parent, str(review.get("id") or ""))
        if found is not None:
            return found
    rid = str(review.get("id") or "")
    latest = review.get("latest_iteration")
    if rid and latest is not None:
        try:
            folder = root / "reviews" / rid / f"iter-{int(latest):02d}" / "after"
        except Exception:
            folder = None
        if folder is not None:
            found = _pick_glb(folder, rid)
            if found is not None:
                return found
    return None


def _sheet_metrics(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    info: dict = {"name": path.name, "bytes": path.stat().st_size}
    if Image is not None:
        try:
            with Image.open(path) as im:
                info["width"] = int(im.width)
                info["height"] = int(im.height)
                blank = False
                if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
                    alpha_ext = im.convert("RGBA").getchannel("A").getextrema()
                    blank = bool(alpha_ext[1] < 8)
                if not blank:
                    ext = im.convert("L").getextrema()
                    if isinstance(ext, tuple):
                        blank = bool(ext[1] - ext[0] < 4)
                info["blank"] = blank
        except Exception as exc:
            info["error"] = str(exc)
    return info


def _analyze_model(
    model_path: Path | None,
    before_glb: Path | None,
    review: dict,
    preview_path: Path | None,
    action_path: Path | None,
) -> tuple[list[dict], dict]:
    findings: list[dict] = []
    metrics: dict = {"format": "GLB"}
    if model_path is None or not model_path.is_file():
        _add(
            findings, "no-candidate", "high", "No candidate GLB",
            f"Iteration {review.get('latest_iteration')} has no .glb model file in after/.",
            "Build the GLB candidate and store it as after/after.glb (or after/<id>.glb) before running the Magic wand.",
        )
        return findings, metrics

    try:
        model_bytes = model_path.stat().st_size
    except OSError as exc:
        _add(
            findings, "unreadable", "high", "Candidate GLB cannot be read",
            f"Could not stat {model_path.name}: {exc}.",
            "Re-export the GLB and run the Magic wand again.",
        )
        return findings, metrics
    metrics.update({"model_file": model_path.name, "bytes": model_bytes, "size_mb": round(model_bytes / (1024 * 1024), 2)})

    try:
        j, binc = _glb_parse(model_path)
    except Exception as exc:
        _add(
            findings, "unreadable", "high", "Candidate GLB cannot be read",
            f"Could not parse {model_path.name}: {exc}.",
            "Re-export a valid binary glTF (.glb) from Blender and run the Magic wand again.",
        )
        return findings, metrics

    if before_glb is not None and before_glb.is_file():
        metrics["before_glb"] = before_glb.name
        bd, ad = _file_digest(before_glb), _file_digest(model_path)
        if bd and bd == ad:
            _add(
                findings, "same-as-before", "high", "Candidate GLB identical to Before",
                f"{model_path.name} is byte-identical to before/{before_glb.name} — nothing changed.",
                "Produce a changed GLB candidate; the after model must differ from the live before model.",
            )

    accessors = j.get("accessors") or []
    meshes = j.get("meshes") or []
    tris = 0
    verts = 0
    prim_count = 0
    lo_y, hi_y = 1e9, -1e9
    bounds_ok = False
    mesh_names: list[str] = []
    for m in meshes:
        if m.get("name"):
            mesh_names.append(str(m.get("name")))
        for p in m.get("primitives") or []:
            prim_count += 1
            attrs = p.get("attributes") or {}
            pos_idx = attrs.get("POSITION")
            pos_count = 0
            if pos_idx is not None and 0 <= pos_idx < len(accessors):
                pos_acc = accessors[pos_idx]
                pos_count = int(pos_acc.get("count") or 0)
                verts += pos_count
                mn = pos_acc.get("min")
                mx = pos_acc.get("max")
                if isinstance(mn, list) and isinstance(mx, list) and len(mn) >= 2 and len(mx) >= 2:
                    lo_y = min(lo_y, float(mn[1]))
                    hi_y = max(hi_y, float(mx[1]))
                    bounds_ok = True
                else:
                    try:
                        vals = _glb_accessor(j, binc, pos_idx)
                        ys = [float(v[1]) for v in vals if isinstance(v, (tuple, list)) and len(v) >= 2]
                        if ys:
                            lo_y = min(lo_y, min(ys))
                            hi_y = max(hi_y, max(ys))
                            bounds_ok = True
                    except Exception:
                        pass
            idx_idx = p.get("indices")
            if idx_idx is not None and 0 <= idx_idx < len(accessors):
                tris += int(accessors[idx_idx].get("count") or 0) // 3
            else:
                tris += pos_count // 3

    materials = len(j.get("materials") or [])
    skins = j.get("skins") or []
    joints = len(skins[0].get("joints") or []) if skins else 0
    anims = {str(a.get("name")): a for a in (j.get("animations") or []) if a.get("name")}
    durations: dict[str, float] = {}
    for an, a in anims.items():
        dur = 0.0
        for s in a.get("samplers") or []:
            inp = s.get("input")
            if inp is not None and 0 <= inp < len(accessors):
                try:
                    dur = max(dur, _glb_time_max(j, binc, inp))
                except Exception:
                    continue
        durations[an] = round(dur, 3)

    spec_name, spec = _resolve_spec(review, model_path)
    metrics.update({
        "spec": spec_name if spec else "",
        "meshes": mesh_names,
        "mesh_count": len(meshes),
        "primitives": prim_count,
        "tris": tris,
        "verts": verts,
        "materials": materials,
        "joints": joints,
        "skins": len(skins),
        "animations": durations,
        "bounds_y": [round(lo_y, 3), round(hi_y, 3)] if bounds_ok else None,
    })

    if not meshes or tris == 0:
        _add(
            findings, "empty-mesh", "high", "GLB has no geometry",
            f"{model_path.name} contains {len(meshes)} mesh(es) and {tris} triangles.",
            "Re-export the candidate with its skinned meshes included.",
        )

    rid = str(review.get("id") or "").lower()
    game_stem = Path(str(review.get("game_path") or "")).stem.lower()
    subject_key = rid or game_stem or spec_name.lower()
    is_boss = any(x.startswith("boss_") for x in (rid, game_stem, spec_name.lower()) if x)
    is_horde = any(x in HORDE_IDS for x in (subject_key, game_stem, spec_name.lower()) if x)
    game_path_norm = str(review.get("game_path") or "").replace("\\", "/").lower()
    is_fx = game_path_norm.startswith("models/fx/") or "/fx/" in game_path_norm

    required_clips: list[str] = []
    if not is_fx:
        required_clips = ["Idle", "Move", "Attack", "Hit"]
        if is_boss:
            required_clips += ["Intro", "Windup", "Charge", "Summon"]
    present_clips = [c for c in required_clips if c in anims]
    missing_clips = [c for c in required_clips if c not in anims]
    metrics.update({
        "required_clips": required_clips,
        "required_clips_present": present_clips,
        "required_clips_missing": missing_clips,
        "skinned": bool(skins and joints > 0),
    })

    # --- spec checks (clips, loops, rig) ------------------------------------
    if spec:
        want_anims = list(spec.get("anims") or [])
        missing = [a for a in want_anims if a not in anims]
        if missing:
            _add(
                findings, "missing-animations", "high", "Missing required animation clips",
                f"Missing {', '.join(missing)} — {spec_name} expects {', '.join(want_anims)} (found: {', '.join(anims) or 'none'}).",
                f"Export the required clip{'s' if len(missing) != 1 else ''} ({', '.join(missing)}) in the GLB.",
            )
        for loop in spec.get("loops") or []:
            a = anims.get(loop)
            if not a:
                continue
            try:
                bad, worst = _glb_loop_bad_channels(j, binc, a)
            except Exception:
                bad, worst = 0, 0.0
            if bad:
                _add(
                    findings, "loop-seam", "medium", f"{loop} loop does not close",
                    f"{bad} channel{'s' if bad != 1 else ''} in the {loop} clip end on a different pose than they start "
                    f"(largest first/last keyframe gap {worst:.3f}); the animation will pop when it loops.",
                    f"Make the first and last {loop} keyframes identical on every channel (currently {bad} channel{'s' if bad != 1 else ''} differ).",
                )
        max_joints = spec.get("max_joints")
        if max_joints and (not skins or joints == 0):
            _add(
                findings, "not-rigged", "medium", "Model has no skin / rig",
                f"{spec_name} expects a skinned rig with up to {max_joints} joints, but the GLB has {len(skins)} skin(s).",
                f"Export the armature as one skin with ≤ {max_joints} joints and skin the meshes to it.",
            )
    else:
        if is_fx:
            if not anims:
                _add(
                    findings, "missing-animations", "medium", "FX model has no animation",
                    f"{model_path.name} contains no glTF animation; a 3D VFX asset should carry its loop/pulse clip "
                    "(Idle / Loop / Animation).",
                    "Keyframe the root/Body object (scale, rotation or location) and export one merged animation clip.",
                )
        elif missing_clips:
            _add(
                findings, "missing-animations", "high", "Missing required animation clips",
                f"Missing {', '.join(missing_clips)} — {'bosses' if is_boss else 'regular characters'} expect "
                f"{', '.join(required_clips)} (found: {', '.join(anims) or 'none'}).",
                f"Export the required clip{'s' if len(missing_clips) != 1 else ''} ({', '.join(missing_clips)}) in the GLB.",
            )
        if len(skins) > 1:
            _add(
                findings, "multiple-skins", "low", "Multiple skins in one GLB",
                f"The GLB contains {len(skins)} skins; one skin per character is expected.",
                "Merge the rig into a single skin before export.",
            )

    # Generic joint ceiling: only flag truly excessive rigs (> 40 joints), as a low-severity note.
    if joints > 40:
        _add(
            findings, "joints-over-budget", "low", "Joint count over budget",
            f"The skin has {joints} joints; the ceiling is 40 joints (≤ 20 for blob/swarm regulars, 28–30 for humanoids, 40 for bosses).",
            f"Reduce the skin to ≤ 40 joints (currently {joints}).",
        )

    # --- clip durations -----------------------------------------------------
    expected = dict(EXPECTED_CLIP_DURATIONS)
    if is_boss:
        expected.update(BOSS_EXPECTED_CLIP_DURATIONS)
    off: list[str] = []
    for clip, exp in expected.items():
        if clip not in durations:
            continue
        actual = durations[clip]
        if exp > 0 and abs(actual - exp) / exp > 0.15:
            off.append(f"{clip} {actual:.2f}s (expected ~{exp:.2f}s)")
    if off:
        _add(
            findings, "clip-duration", "low", "Clip durations drift from expected",
            "Clip length is off by more than 15%: " + "; ".join(off) + ".",
            "Retime clips to the expected lengths: " + ", ".join(f"{c} {e:g}s" for c, e in expected.items()) + ".",
        )

    # --- triangles / materials / size budgets -------------------------------
    tri_limit = TRI_BUDGET_BOSS if is_boss else TRI_BUDGET
    if is_fx:
        tri_limit = 5000
    if tris > tri_limit:
        if is_horde:
            detail = (
                f"{tris:,} triangles including outline shells, over the {tri_limit:,}-triangle budget for regular characters. "
                f"As a horde/swarm enemy with up to 85 active, that is ~{tris * 85 / 1_000_000:.2f}M triangles on screen."
            )
            fix = f"Cut geometry to ≤ {tri_limit:,} triangles (now {tris:,}) — horde enemies can have up to 85 active at once."
        else:
            scope = "for bosses" if is_boss else "for regular characters"
            detail = f"{tris:,} triangles including outline shells, over the {tri_limit:,}-triangle budget {scope}."
            fix = f"Cut geometry to ≤ {tri_limit:,} triangles (now {tris:,}) — reduce outline shells, bevels and segment counts."
        _add(findings, "triangle-budget", "medium", "Triangle budget exceeded", detail, fix)

    mat_limit = MAT_BUDGET_BOSS if is_boss else MAT_BUDGET
    if is_fx:
        mat_limit = 8
    if materials > mat_limit:
        extra = f" As a horde enemy with up to 85 active, that is ~{materials * 85} draw calls." if is_horde else ""
        _add(
            findings, "material-count", "medium", "Too many materials (draw calls)",
            f"{materials} materials/surfaces, over the {mat_limit}-material budget. Each material is a separate surface "
            f"and costs one draw call per mesh.{extra}",
            f"Merge materials down to ≤ {mat_limit} (now {materials}) — share palette swatches via vertex colours or one atlas.",
        )

    if model_bytes > MAX_GLB_BYTES:
        sev = "medium" if model_bytes > 2.5 * 1024 * 1024 else "low"
        _add(
            findings, "file-size", sev, "GLB is large for web delivery",
            f"{model_path.name} is {model_bytes / (1024 * 1024):.2f} MB ({model_bytes:,} bytes), above the 1.2 MB web budget.",
            f"Trim the GLB under 1.2 MB for web delivery (now {model_bytes / (1024 * 1024):.2f} MB) — cut geometry/materials, strip unused data or use mesh compression.",
        )

    # --- geometry / proportions --------------------------------------------
    if bounds_ok:
        metrics["authored_height"] = round(hi_y, 3)
        metrics["min_y"] = round(lo_y, 3)
        target = spec.get("height") if spec else None
        if target:
            target = float(target)
            pct = abs(hi_y - target) / target * 100.0
            if pct > 6.0:
                _add(
                    findings, "height-drift", "medium", "Authored height drifts from target",
                    f"Model is {hi_y:.2f} m tall (max Y) vs the {spec_name} target of {target:.2f} m — {pct:.1f}% off (limit 6%).",
                    f"Scale the model to {target:.2f} m tall (currently {hi_y:.2f} m, {pct:.1f}% off).",
                )
        if lo_y < -0.03 and not is_fx:
            _add(
                findings, "below-ground", "medium", "Geometry below ground",
                f"Lowest vertex is at Y={lo_y:.3f} m, {abs(lo_y) * 100:.1f} cm below the ground plane (limit -0.03 m).",
                f"Raise the feet/geometry so minY is ≥ 0 (currently {lo_y:.3f} m).",
            )
        if lo_y > 0.05 and not is_fx:
            cm = lo_y * 100.0
            navis = "medium" if lo_y > 0.30 else "low"
            _add(
                findings, "hovering", navis, "Resting height hovers above ground",
                f"Lowest vertex sits {cm:.1f} cm above Y=0 (minY={lo_y:.3f} m) — in game the character floats unless intended.",
                f"Hovers {cm:.0f} cm — confirm the hover is intentional (flying enemy) or ground the feet at Y=0.",
            )

    # --- preview / action-sheet sanity only (never sprite-vs-sheet framing) --
    after_dir = model_path.parent
    if preview_path is None:
        preview_path = _pick_preview_image(after_dir)
    if action_path is None:
        action_path = _pick_action_sheet(after_dir)

    preview_info = _sheet_metrics(preview_path)
    metrics["preview"] = preview_info or {}
    metrics["preview_present"] = preview_info is not None
    if preview_info is None:
        _add(
            findings, "preview-missing", "low", "No turnaround preview attached",
            "No preview PNG (after/after.png) was found, so reviewers cannot see the candidate turnaround on the review page.",
            "Render a turnaround sheet and attach it with --preview <png> so the review page shows the 3D candidate.",
        )
    elif preview_info.get("error"):
        _add(
            findings, "preview-unreadable", "low", "Preview image cannot be read",
            f"Could not decode the turnaround preview {preview_info.get('name')}: {preview_info.get('error')}.",
            "Re-render the turnaround sheet as a valid PNG and attach it with --preview <png>.",
        )
    elif preview_info.get("blank"):
        _add(
            findings, "preview-blank", "medium", "Turnaround preview looks blank",
            f"{preview_info.get('name')} ({preview_info.get('width')}×{preview_info.get('height')}) is a flat/empty image with no visible character.",
            "Re-render the turnaround sheet with the character visible and attach it with --preview <png>.",
        )

    action_info = _sheet_metrics(action_path)
    metrics["action_sheet"] = action_info or {}
    if action_info is None:
        _add(
            findings, "action-sheet-missing", "low", "No action sheet attached",
            "No action_sheet.png was found for this model review, so the animation poses cannot be checked at a glance.",
            "Render the action contact sheet and attach it with --action-sheet <png>.",
        )
    elif action_info.get("error"):
        _add(
            findings, "action-sheet-unreadable", "low", "Action sheet cannot be read",
            f"Could not decode the action sheet {action_info.get('name')}: {action_info.get('error')}.",
            "Re-render the action contact sheet as a valid PNG and attach it with --action-sheet <png>.",
        )
    elif action_info.get("blank"):
        _add(
            findings, "action-sheet-blank", "medium", "Action sheet looks blank",
            f"{action_info.get('name')} ({action_info.get('width')}×{action_info.get('height')}) is a flat/empty image with no visible poses.",
            "Re-render the action sheet with the animation poses visible and attach it with --action-sheet <png>.",
        )

    return findings, metrics


def _model_summary_and_recommendation(verdict: str, findings: list[dict]) -> tuple[str, str]:
    if not findings:
        return (
            "Passes the automated 3D model checks — no blocking or polish issues found.",
            "Ready to approve — the GLB passes the automated model checks.",
        )
    order = {"high": 0, "medium": 1, "low": 2}
    ordered = sorted(findings, key=lambda f: order.get(f.get("severity", "low"), 3))
    highs = [f for f in ordered if f["severity"] == "high"]
    mediums = [f for f in ordered if f["severity"] == "medium"]
    if verdict == "ready":
        summary = f"Looks ready — only {len(findings)} minor polish point{'s' if len(findings) != 1 else ''}."
        lines = ["Ready to approve — no blocking 3D model issues."]
        optional = [f["fix"] for f in ordered if f["severity"] == "low"]
        if optional:
            lines.append("Optional polish: " + " ".join(optional))
        recommendation = "\n".join(lines)
    else:
        if verdict == "rework":
            lead = f"Not ready to approve: {highs[0]['detail']}" if highs else f"Not ready to approve: {ordered[0]['detail']}"
            if len(highs) > 1:
                lead += f" {highs[1]['detail']}"
            summary = (
                f"Rework this pass — {len(highs)} blocking issue{'s' if len(highs) != 1 else ''} "
                f"and {len(mediums)} polish point{'s' if len(mediums) != 1 else ''} to fix."
            )
            headline = "Rework this 3D model:"
        else:
            lead = f"Almost ready: {ordered[0]['detail']}"
            summary = f"Almost ready — fix {len(findings)} point{'s' if len(findings) != 1 else ''} before approving the GLB."
            headline = "Fix these points in the 3D model before approving:"
        lines = [headline, ""]
        for f in ordered:
            lines.append("• " + str(f.get("fix") or f.get("title") or ""))
        recommendation = "\n".join(lines).rstrip()
    words = recommendation.split()
    if len(words) > 120:
        recommendation = " ".join(words[:118]).rstrip(",;:") + " …"
    return summary, recommendation


# --------------------------------------------------------------------------- #
# verdict / recommendation
# --------------------------------------------------------------------------- #
def _verdict(findings: list[dict]) -> tuple[str, int]:
    penalty = sum(SEVERITY_WEIGHT.get(f.get("severity", "low"), 5) for f in findings)
    score = max(0, min(100, 100 - penalty))
    if any(f.get("severity") == "high" for f in findings) or score < 55:
        return "rework", score
    if any(f.get("severity") == "medium" for f in findings) or score < 85:
        return "close", score
    return "ready", score


def _summary_and_recommendation(verdict: str, findings: list[dict], review: dict) -> tuple[str, str]:
    if not findings:
        return (
            "Passes the automated checks — no blocking or polish issues found.",
            "No blocking issues found — the candidate meets the automated checks.\n\n"
            "Approve it if the look matches the brief; otherwise leave a style note as the Improve comment.",
        )
    highs = [f for f in findings if f["severity"] == "high"]
    mediums = [f for f in findings if f["severity"] == "medium"]
    lows = [f for f in findings if f["severity"] == "low"]

    if verdict == "rework":
        lead = f"Not ready to approve: {highs[0]['detail']}" if highs else f"Not ready to approve: {findings[0]['detail']}"
        if len(highs) > 1:
            lead += f" {highs[1]['detail']}"
        headline = f"Rework this pass — {len(highs)} blocking issue{'s' if len(highs) != 1 else ''} and {len(mediums)} polish point{'s' if len(mediums) != 1 else ''} to fix."
    elif verdict == "close":
        lead = f"Almost ready: {findings[0]['detail']}"
        headline = f"Almost ready — fix {len(findings)} point{'s' if len(findings) != 1 else ''} before approving:"
    else:
        lead = f"Looks ready: {findings[0]['detail']}"
        headline = f"Looks ready — only {len(findings)} minor polish point{'s' if len(findings) != 1 else ''}:"

    # Recommendation body: one bullet per finding, most severe first.
    ordered = highs + mediums + lows
    lines = [headline, ""]
    for f in ordered:
        lines.append("• " + f["fix"])
    recommendation = "\n".join(lines).rstrip()
    return lead, recommendation


# --------------------------------------------------------------------------- #
# review-level analysis
# --------------------------------------------------------------------------- #
def _cache_key(root: Path, review: dict, after_path: Path | None, before_path: Path | None, dup_of: list[str], sheet_info: dict, extra: tuple = ()) -> tuple:
    def sig(p: Path | None):
        if p is None:
            return None
        try:
            st = p.stat()
            return (str(p), st.st_mtime_ns, st.st_size)
        except OSError:
            return (str(p), 0, 0)

    return (
        str(root), str(review.get("id") or ""), review.get("status"), review.get("kind"),
        review.get("latest_iteration"), str(review.get("title") or ""), str(review.get("game_path") or ""),
        hashlib.md5(str(review.get("notes") or "").encode("utf-8", "replace")).hexdigest(),
        sig(after_path), sig(before_path), tuple(dup_of),
        str(sheet_info.get("name") or ""), tuple(sheet_info.get("identical_to") or []),
        extra,
    )


def analyze_review(
    root: str | Path,
    review: dict,
    peers: dict[str, list[str]] | None = None,
    sheets: dict[str, list[str]] | None = None,
    use_cache: bool = True,
) -> dict:
    """Inspect one review's latest candidate and return its analysis dict."""
    root = Path(root)
    after_rel = str(review.get("after_url") or "")
    before_rel = str(review.get("before_url") or "")
    after_path = (root / after_rel) if after_rel else None
    before_path = (root / before_rel) if before_rel else None
    if after_path is not None and not after_path.is_file():
        after_path = None
    if before_path is not None and not before_path.is_file():
        before_path = None

    rid = str(review.get("id") or "")
    kind_hint = str(review.get("kind") or "").lower()
    game_path = str(review.get("game_path") or "")
    is_model = (
        kind_hint == "model"
        or bool(review.get("model_url"))
        or game_path.lower().endswith(".glb")
        or (after_path is not None and after_path.suffix.lower() in MODEL_EXT)
    )

    def _path_sig(p: Path | None):
        if p is None:
            return None
        try:
            st = p.stat()
            return (str(p), st.st_mtime_ns, st.st_size)
        except OSError:
            return (str(p), 0, 0)

    dup_of: list[str] = []
    sheet_info: dict = {}
    model_path: Path | None = None
    preview_path: Path | None = None
    action_path: Path | None = None
    before_glb: Path | None = None
    extra_key: tuple = ()
    if is_model:
        model_path = _locate_model(root, review, after_path)
        anchor = model_path or after_path
        if anchor is not None and anchor.parent.name == "after":
            after_dir = anchor.parent
            iter_dir = after_dir.parent
            preview_path = _pick_preview_image(after_dir)
            if preview_path is None and after_path is not None and after_path.suffix.lower() in IMAGE_EXT and after_path.parent == after_dir:
                preview_path = after_path
            action_rel = str(review.get("action_sheet_url") or "")
            if action_rel:
                p = root / action_rel
                if p.is_file():
                    action_path = p
            if action_path is None:
                action_path = _pick_action_sheet(after_dir)
            before_glb = _pick_before_glb(iter_dir)
        elif after_path is not None and after_path.suffix.lower() in IMAGE_EXT:
            preview_path = after_path
        extra_key = (_path_sig(model_path), _path_sig(preview_path), _path_sig(action_path), _path_sig(before_glb))
        cache_after, cache_before = model_path, before_glb
    else:
        if after_path is not None and peers is not None:
            mine = _file_digest(after_path)
            if mine:
                dup_of = sorted(p for p in peers.get(mine, []) if p != rid)
        sheet_info = _match_sheet(root, review, sheets) if sheets is not None else {}
        cache_after, cache_before = after_path, before_path

    key = _cache_key(root, review, cache_after, cache_before, dup_of, sheet_info, extra_key)
    if use_cache and key in _CACHE:
        return copy.deepcopy(_CACHE[key])

    findings: list[dict] = []
    metrics: dict = {}
    kind = kind_hint
    if not review.get("notes"):
        _add(
            findings, "notes-missing", "low", "No change notes",
            "This pass has no change notes, so reviewers cannot tell what was meant to change.",
            "Record pass notes describing what changed (or what should change next).",
        )

    if is_model:
        findings_a, metrics = _analyze_model(model_path, before_glb, review, preview_path, action_path)
        findings = findings + findings_a
        kind = "model"
    elif after_path is None:
        _add(
            findings, "no-candidate", "high", "No candidate file",
            f"Iteration {review.get('latest_iteration')} has no after/ file to inspect.",
            "Build the after/ candidate with tools/build_review.py and run the Magic wand again.",
        )
    else:
        ext = after_path.suffix.lower()
        if kind == "audio" or ext in (".wav", ".ogg", ".mp3", ".flac"):
            findings_a, metrics = _analyze_audio(after_path, before_path, review)
            findings = findings + findings_a
            kind = "audio"
        elif kind == "image" or ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"):
            findings_a, metrics = _analyze_image(after_path, before_path, review, dup_of, sheet_info=sheet_info)
            findings = findings + findings_a
            kind = "image"
        else:
            metrics["format"] = ext.lstrip(".").upper()
            _add(
                findings, "manual-review", "low", "Needs a manual check",
                f"Automated checks cover images, WAV audio and GLB models; this {ext.upper() or 'unknown'} candidate was not inspected.",
                "Compare the before/after files manually and note what to improve.",
            )
            kind = "other"

    verdict, score = _verdict(findings)
    if kind == "model":
        summary, recommendation = _model_summary_and_recommendation(verdict, findings)
    else:
        summary, recommendation = _summary_and_recommendation(verdict, findings, review)
    analysis = {
        "review_id": rid,
        "iteration": review.get("latest_iteration"),
        "kind": kind,
        "generated_at": now_iso(),
        "verdict": verdict,
        "verdict_label": VERDICT_LABEL[verdict],
        "score": score,
        "summary": summary,
        "recommendation": recommendation,
        "findings": findings,
        "metrics": metrics,
    }
    if len(_CACHE) > _MAX_CACHE:
        _CACHE.clear()
    _CACHE[key] = copy.deepcopy(analysis)
    return analysis


def _peers_map(root: Path, reviews: list[dict]) -> dict[str, list[str]]:
    peers: dict[str, list[str]] = {}
    for r in reviews:
        rel = str(r.get("after_url") or "")
        if not rel:
            continue
        p = root / rel
        if not p.is_file():
            continue
        d = _file_digest(p)
        if d:
            peers.setdefault(d, []).append(str(r.get("id") or ""))
    return peers


def enrich_payload(root: str | Path, payload: dict, use_cache: bool = True) -> dict:
    """Add ``analysis`` to every pending (awaiting-approval / improve) review in payload."""
    root = Path(root)
    reviews = payload.get("reviews") if isinstance(payload, dict) else None
    if not isinstance(reviews, list):
        return payload
    peers = _peers_map(root, reviews)
    sheets = _sheet_groups(root)
    for r in reviews:
        if not isinstance(r, dict):
            continue
        if r.get("status") not in ANALYZED_STATUSES:
            continue
        try:
            r["analysis"] = analyze_review(root, r, peers=peers, sheets=sheets, use_cache=use_cache)
        except Exception as exc:  # never break the overview because of one bad candidate
            r["analysis"] = {
                "review_id": str(r.get("id") or ""),
                "iteration": r.get("latest_iteration"),
                "kind": str(r.get("kind") or ""),
                "generated_at": now_iso(),
                "verdict": "close",
                "verdict_label": VERDICT_LABEL["close"],
                "score": 50,
                "summary": f"Analysis failed: {exc}",
                "recommendation": "Automated analysis could not inspect this candidate. Open the comparison page and review it manually.",
                "findings": [{
                    "code": "analysis-error", "severity": "medium", "title": "Analysis failed",
                    "detail": f"The Magic wand could not inspect this candidate: {exc}",
                    "fix": "Open the comparison page and review the candidate manually.",
                }],
                "metrics": {},
            }
    return payload


def analyze_pending(root: str | Path, use_cache: bool = True) -> dict:
    """Return fresh analyses for every pending (awaiting-approval / improve) review."""
    import review_status

    root = Path(root)
    payload = review_status.collect_reviews(root)
    enrich_payload(root, payload, use_cache=use_cache)
    items = []
    for r in payload.get("reviews", []):
        if r.get("status") in ANALYZED_STATUSES and isinstance(r.get("analysis"), dict):
            items.append(r["analysis"])
    return {
        "generated": now_iso(),
        "counts": {"pending": len(items), "total_reviews": len(payload.get("reviews", []))},
        "items": items,
    }


if __name__ == "__main__":
    import sys

    root_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "art_src"
    print(json.dumps(analyze_pending(root_arg, use_cache=False), indent=2, ensure_ascii=False))
