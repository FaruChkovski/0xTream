#!/usr/bin/env python3
"""Summarises the review folders under art_src/reviews for the Asset Overview.

The Asset Overview's "Pending approvals" page and the review server's
GET /api/reviews endpoint both read the same structure from this module:

    {
      "generated": "2027-01-01T12:00:00Z",
      "counts": {
        "awaiting-approval": 1, "improve": 0, "approved": 0, "applied": 0,
        "superseded": 0, "pending": 1, "total": 1
      },
      "reviews": [
        {
          "id": "janitor_mop", "title": "...", "game_path": "sprites/janitor.png",
          "kind": "image", "status": "awaiting-approval", "status_label": "Pending approval",
          "latest_iteration": 2, "iteration_count": 2, "notes": "...", "agent": "...",
          "created_at": "...", "updated_at": "...", "applied_at": "",
          "decision": { ... } | null,
          "superseded": { "review_id": "...", "reason": "...", "superseded_by": "...",
                          "agent": "...", "created_at": "..." } | null,
          "superseded_by": "...", "reason": "...",
          "comparison_url": "reviews/<id>/iter-02/comparison.html",
          "preview_url": "reviews/<id>/iter-02/after/after.png",   # preview / image candidates
          "model_url": "reviews/<id>/iter-02/after/after.glb",     # GLB candidates (kind = "model")
          "action_sheet_url": "...",                               # optional action-sheet strip
          "before_url": "...", "after_url": "...", "after_original": "...",
          "iterations": [ { "n": 1, "decision": "approved", ... }, ... ]
        }
      ]
    }

Status rules (latest iteration wins):
  - no decision on the latest pass         -> "awaiting-approval" (pending approval)
  - latest decision is "improve"           -> "improve" (waiting for the next pass)
  - latest decision is "approved"          -> "approved" (ready to apply)
    unless apply_review.py already applied that exact iteration -> "applied"
  - superseded.json exists in the review folder -> "superseded" (regardless of
    the latest decision, except that an already "applied" review stays "applied").
    Superseded reviews are NOT pending / awaiting-approval and sort last.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

REVIEW_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ITER_RE = re.compile(r"^iter-(\d+)$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
AUDIO_EXT = {".wav", ".ogg", ".mp3"}
MODEL_EXT = {".glb"}

STATUS_ORDER = ("awaiting-approval", "approved", "improve", "applied", "superseded")
STATUS_LABELS = {
    "awaiting-approval": "Pending approval",
    "improve": "Improve requested",
    "approved": "Approved — ready to apply",
    "applied": "Applied",
    "superseded": "Superseded",
}
STATUS_RANK = {key: i for i, key in enumerate(STATUS_ORDER)}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(fp: Path) -> dict:
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _pick_candidate(folder: Path, prefix: str) -> Path | None:
    if not folder.is_dir():
        return None
    for p in sorted(folder.iterdir(), key=lambda x: x.name):
        if p.is_file() and p.name.startswith(prefix):
            return p
    return None


def _pick_model_file(files: list[Path], review_id: str) -> Path | None:
    """Pick the candidate GLB: prefer after.glb, then <id>.glb, else any *.glb."""
    glbs = sorted((p for p in files if p.suffix.lower() in MODEL_EXT), key=lambda p: p.name)
    if not glbs:
        return None
    for p in glbs:
        if p.name.lower() == "after.glb":
            return p
    for p in glbs:
        if p.stem.lower() == review_id.lower():
            return p
    return glbs[0]


def _pick_preview_image(files: list[Path], folder_prefix: str = "after") -> Path | None:
    """Pick the preview PNG: prefer after.png, then any other image starting with after."""
    images = sorted(
        (p for p in files if p.suffix.lower() in IMAGE_EXT and p.name.startswith(folder_prefix)),
        key=lambda p: p.name,
    )
    for p in images:
        if p.name.lower() == f"{folder_prefix}.png":
            return p
    return images[0] if images else None


def _pick_action_sheet(files: list[Path]) -> Path | None:
    for p in sorted(files, key=lambda x: x.name):
        if p.suffix.lower() in IMAGE_EXT and p.name.lower().startswith("action_sheet"):
            return p
    return None


def _iter_summary(review_id: str, iter_dir: Path, n: int) -> dict:
    pass_fp = iter_dir / "pass.json"
    pass_data = _load_json(pass_fp) if pass_fp.is_file() else {}
    dec_fp = iter_dir / "decision.json"
    dec_data = _load_json(dec_fp) if dec_fp.is_file() else {}
    decision = str(dec_data.get("decision", "") or "")
    if decision not in ("approved", "improve"):
        decision = ""
    comparison = iter_dir / "comparison.html"
    before_file = _pick_candidate(iter_dir / "before", "before")
    after_dir = iter_dir / "after"
    after_files = sorted((p for p in after_dir.iterdir() if p.is_file()), key=lambda x: x.name) if after_dir.is_dir() else []
    glb_files = [p for p in after_files if p.suffix.lower() in MODEL_EXT]
    game_path = str(pass_data.get("game_path") or "")
    is_model = bool(glb_files) or game_path.lower().endswith(".glb") or str(pass_data.get("kind") or "").lower() == "model"
    base = f"reviews/{review_id}/iter-{n:02d}"
    before_url = f"{base}/before/{before_file.name}" if before_file else ""
    model_file = None
    action_file = None
    if is_model:
        model_file = _pick_model_file(after_files, review_id)
        preview_file = _pick_preview_image(after_files)
        action_file = _pick_action_sheet(after_files)
        kind = "model"
        preview_url = f"{base}/after/{preview_file.name}" if preview_file else ""
        model_url = f"{base}/after/{model_file.name}" if model_file else ""
        after_url = preview_url or model_url
    else:
        after_file = next((p for p in after_files if p.name.startswith("after")), None)
        after_url = f"{base}/after/{after_file.name}" if after_file else ""
        preview_url = after_url if after_file and after_file.suffix.lower() in IMAGE_EXT else ""
        model_url = ""
        if after_file:
            ext = after_file.suffix.lower()
            kind = "image" if ext in IMAGE_EXT else ("audio" if ext in AUDIO_EXT else "other")
        else:
            kind = str(pass_data.get("kind") or "")
    action_sheet_url = f"{base}/after/{action_file.name}" if action_file else ""
    return {
        "n": n,
        "created_at": str(pass_data.get("created_at") or ""),
        "notes": str(pass_data.get("notes") or ""),
        "agent": str(pass_data.get("agent") or ""),
        "kind": kind,
        "game_path": game_path,
        "after_original": str(pass_data.get("after_original") or ""),
        "before_desc": str(pass_data.get("before_desc") or ""),
        "after_desc": str(pass_data.get("after_desc") or ""),
        "decision": decision,
        "decision_comment": str(dec_data.get("comment") or "") if decision else "",
        "decision_at": str(dec_data.get("created_at") or "") if decision else "",
        "decision_source": str(dec_data.get("source") or "") if decision else "",
        "comparison_url": f"{base}/comparison.html" if comparison.is_file() else "",
        "before_url": before_url,
        "after_url": after_url,
        "preview_url": preview_url,
        "model_url": model_url,
        "action_sheet_url": action_sheet_url,
    }


def _summarize_review(review_root: Path, entry: Path) -> dict | None:
    rid = entry.name
    meta = _load_json(entry / "meta.json") if (entry / "meta.json").is_file() else {}
    iterations: list[dict] = []
    for child in entry.iterdir():
        m = ITER_RE.match(child.name)
        if not m or not child.is_dir():
            continue
        has_page = (child / "comparison.html").is_file()
        has_pass = (child / "pass.json").is_file()
        if not has_page and not has_pass:
            continue
        iterations.append(_iter_summary(rid, child, int(m.group(1))))
    if not iterations:
        return None
    iterations.sort(key=lambda it: it["n"])
    latest = iterations[-1]

    game_path = str(meta.get("game_path") or latest["game_path"] or "").replace("\\", "/").lstrip("/")
    kind = latest["kind"] or str(meta.get("kind") or "other")
    approved_iteration = meta.get("approved_iteration")
    applied_here = (
        str(meta.get("status") or "") == "applied"
        and approved_iteration is not None
        and str(approved_iteration) == str(latest["n"])
    )
    if latest["decision"] == "approved":
        status = "applied" if applied_here else "approved"
    elif latest["decision"] == "improve":
        status = "improve"
    else:
        status = "awaiting-approval"

    superseded_fp = entry / "superseded.json"
    superseded = _load_json(superseded_fp) if superseded_fp.is_file() else {}
    if superseded and status != "applied":
        status = "superseded"
    superseded_or_none = (
        {
            "review_id": str(superseded.get("review_id") or rid),
            "iteration": superseded.get("iteration", superseded.get("latest_iteration")),
            "latest_iteration": superseded.get("latest_iteration", superseded.get("iteration")),
            "reason": str(superseded.get("reason") or ""),
            "superseded_by": str(superseded.get("superseded_by") or ""),
            "agent": str(superseded.get("agent") or ""),
            "created_at": str(superseded.get("created_at") or ""),
        }
        if superseded else None
    )

    decision = None
    if latest["decision"]:
        decision = {
            "decision": latest["decision"],
            "comment": latest["decision_comment"],
            "created_at": latest["decision_at"],
            "source": latest["decision_source"],
        }
    timestamps = [
        str(meta.get("updated_at") or ""),
        latest["created_at"],
        latest["decision_at"],
        str(meta.get("applied_at") or "") if status == "applied" else "",
        str(superseded.get("created_at") or "") if superseded else "",
    ]
    updated_at = max((t for t in timestamps if t), default="")

    return {
        "id": rid,
        "title": str(meta.get("title") or rid.replace("_", " ").title()),
        "game_path": game_path,
        "kind": kind,
        "status": status,
        "status_label": STATUS_LABELS[status],
        "latest_iteration": latest["n"],
        "iteration_count": len(iterations),
        "notes": latest["notes"],
        "agent": latest["agent"],
        "created_at": str(meta.get("created_at") or latest["created_at"] or ""),
        "updated_at": updated_at,
        "applied_at": str(meta.get("applied_at") or "") if status == "applied" else "",
        "decision": decision,
        "superseded": superseded_or_none,
        "superseded_by": str(superseded.get("superseded_by") or "") if superseded else "",
        "reason": str(superseded.get("reason") or "") if superseded else "",
        "comparison_url": latest["comparison_url"],
        "before_url": latest["before_url"],
        "after_url": latest["after_url"],
        "preview_url": latest["preview_url"],
        "model_url": latest["model_url"],
        "action_sheet_url": latest["action_sheet_url"],
        "after_original": latest["after_original"],
        "iterations": [
            {
                "n": it["n"],
                "created_at": it["created_at"],
                "notes": it["notes"],
                "decision": it["decision"],
                "decision_comment": it["decision_comment"],
                "comparison_url": it["comparison_url"],
            }
            for it in iterations
        ],
    }


def collect_reviews(root: str | Path) -> dict:
    """Return the pending-approvals payload for an art_src root folder."""
    root = Path(root)
    reviews_dir = root / "reviews"
    reviews: list[dict] = []
    if reviews_dir.is_dir():
        for entry in sorted(reviews_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir() or entry.name.startswith(".") or not REVIEW_ID_RE.match(entry.name):
                continue
            item = _summarize_review(root, entry)
            if item:
                reviews.append(item)
    counts = {key: 0 for key in STATUS_ORDER}
    for r in reviews:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    counts["total"] = len(reviews)
    counts["pending"] = counts["awaiting-approval"]
    # Sort: awaiting-approval first, then approved, improve, applied, superseded; newest first inside each group.
    reviews.sort(key=lambda r: r["id"])
    reviews.sort(key=lambda r: str(r.get("updated_at") or ""), reverse=True)
    reviews.sort(key=lambda r: STATUS_RANK.get(r["status"], 99))
    return {"generated": now_iso(), "counts": counts, "reviews": reviews}


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "art_src"
    print(json.dumps(collect_reviews(root), indent=2, ensure_ascii=False))
