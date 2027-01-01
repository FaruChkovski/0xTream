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
def _cache_key(root: Path, review: dict, after_path: Path | None, before_path: Path | None, dup_of: list[str], sheet_info: dict) -> tuple:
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
    dup_of: list[str] = []
    if after_path is not None and peers is not None:
        mine = _file_digest(after_path)
        if mine:
            dup_of = sorted(p for p in peers.get(mine, []) if p != rid)
    sheet_info = _match_sheet(root, review, sheets) if sheets is not None else {}

    key = _cache_key(root, review, after_path, before_path, dup_of, sheet_info)
    if use_cache and key in _CACHE:
        return copy.deepcopy(_CACHE[key])

    findings: list[dict] = []
    metrics: dict = {}
    kind = str(review.get("kind") or "").lower()
    if not review.get("notes"):
        _add(
            findings, "notes-missing", "low", "No change notes",
            "This pass has no change notes, so reviewers cannot tell what was meant to change.",
            "Record pass notes describing what changed (or what should change next).",
        )

    if after_path is None:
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
                f"Automated checks cover images and WAV audio; this {ext.upper() or 'unknown'} candidate was not inspected.",
                "Compare the before/after files manually and note what to improve.",
            )
            kind = "other"

    verdict, score = _verdict(findings)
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
