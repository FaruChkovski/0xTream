#!/usr/bin/env python3
"""Mark a review as superseded (e.g. a 2D sprite polish pass replaced by a 3D model).

Usage:
    python tools/mark_superseded.py --id imp_guard_sprite \
        --reason "2D sprite polish is superseded by the animated 3D character model models/characters/imp_guard.glb (3D is the priority for moving assets)." \
        --by models/characters/imp_guard.glb \
        --agent "OpenCode · DeepSeek V4.1 Flash"

    python tools/mark_superseded.py --id imp_guard_sprite --unmark        # remove superseded.json
    python tools/mark_superseded.py --unmark imp_guard_sprite             # same, id as value

What it does:
  1. Writes art_src/reviews/<id>/superseded.json (review_id, iteration,
     latest_iteration, reason, superseded_by, agent, created_at).
  2. Appends a line to art_src/reviews/<id>/decisions.log (created if missing).
  3. Appends ONE signed "note" entry to the asset's work log via tools/asset_log.py.
  4. Rebuilds art_src/asset_overview.html + asset_index.json (unless --no-rebuild).

Re-running for the same reason/superseded_by/agent is idempotent: the review file
is refreshed but no duplicate log lines are appended. review_status.py reports
the review as "superseded" until --unmark is run (an already applied review stays
"applied"). apply_review.py refuses to apply an iteration that is superseded.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIEWS = ROOT / "art_src" / "reviews"
GAME_ASSETS = ROOT / "art_src" / "game_assets"
REVIEW_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ITER_RE = re.compile(r"^iter-(\d+)$")
DEFAULT_AGENT = "OpenCode · DeepSeek V4.1 Flash"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_log  # noqa: E402


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(fp: Path) -> dict:
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def latest_iteration(review_root: Path) -> int:
    nums = []
    if review_root.is_dir():
        for child in review_root.iterdir():
            m = ITER_RE.match(child.name)
            if m and child.is_dir():
                nums.append(int(m.group(1)))
    return max(nums) if nums else 0


def _append_decision_log(review_root: Path, ts: str, text: str) -> None:
    log_fp = review_root / "decisions.log"
    existing = log_fp.read_text(encoding="utf-8", errors="replace") if log_fp.is_file() else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    log_fp.write_text(existing + f"{ts} {text}\n", encoding="utf-8")


def _append_asset_log(game_path: str, review_id: str, iteration: int, ts: str, reason: str,
                      superseded_by: str, agent: str, unmark: bool = False) -> str:
    rel = game_path
    must_exist = (GAME_ASSETS / game_path).is_file() if game_path else False
    if not rel:
        return ""
    if unmark:
        summary = f"Review {review_id} is no longer marked superseded"
        detail = f"Removed art_src/reviews/{review_id}/superseded.json. Review {review_id} returns to the normal decision state."
    else:
        summary = f"Marked review {review_id} as superseded" + (f" by {superseded_by}" if superseded_by else "")
        detail = (
            f"Review {review_id} (iteration {iteration:02d}) was marked superseded at {ts}. "
            f"Reason: {reason}"
            + (f"\nSuperseded by: {superseded_by}" if superseded_by else "")
            + f"\nRecorded in art_src/reviews/{review_id}/superseded.json; the candidate is no longer pending approval."
        )
    review_rel = f"reviews/{review_id}/iter-{iteration:02d}/comparison.html" if iteration else ""
    if review_rel and not (ROOT / "art_src" / review_rel).is_file():
        review_rel = ""
    try:
        logged_rel, fp, _entry = asset_log.append_entry(
            rel,
            agent=agent,
            action="note",
            summary=summary,
            detail=detail,
            files=[f"art_src/reviews/{review_id}/superseded.json"],
            review=review_rel,
            ts=ts,
            must_exist=must_exist,
        )
        return str(fp.relative_to(ROOT))
    except Exception as exc:
        print(f"WARNING: could not append signed asset work log for {rel}: {exc}", file=sys.stderr)
        return ""


def rebuild_overview() -> int:
    gen = ROOT / "tools" / "build_asset_overview.py"
    if not gen.exists():
        return 1
    res = subprocess.run([sys.executable, str(gen)], cwd=str(ROOT), capture_output=True, text=True)
    if res.stdout.strip():
        print(res.stdout.strip())
    if res.returncode != 0 and res.stderr.strip():
        print(res.stderr.strip(), file=sys.stderr)
    return res.returncode


def mark(review_id: str, reason: str, superseded_by: str, agent: str, rebuild: bool) -> int:
    if not REVIEW_ID_RE.match(review_id or ""):
        print(f"ERROR: invalid review id: {review_id!r}", file=sys.stderr)
        return 2
    review_root = REVIEWS / review_id
    if not review_root.is_dir():
        print(f"ERROR: review folder not found: art_src/reviews/{review_id}", file=sys.stderr)
        return 2
    reason = " ".join(str(reason or "").split())
    if not reason:
        print("ERROR: --reason is required and cannot be empty", file=sys.stderr)
        return 2
    superseded_by = str(superseded_by or "").strip()
    agent = asset_log._clean_agent(agent or DEFAULT_AGENT)
    meta = _load_json(review_root / "meta.json") if (review_root / "meta.json").is_file() else {}
    iteration = latest_iteration(review_root)
    sup_fp = review_root / "superseded.json"
    previous = _load_json(sup_fp) if sup_fp.is_file() else {}
    unchanged = bool(previous) and (
        str(previous.get("reason") or "") == reason
        and str(previous.get("superseded_by") or "") == superseded_by
        and str(previous.get("agent") or "") == agent
    )
    ts = now_iso()
    data = {
        "review_id": review_id,
        "iteration": iteration,
        "latest_iteration": iteration,
        "reason": reason,
        "superseded_by": superseded_by,
        "agent": agent,
        "created_at": str(previous.get("created_at") or ts) if unchanged else ts,
    }
    sup_fp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if unchanged:
        print(f"SUPERSEDED (unchanged) {review_id} iter-{iteration:02d} — superseded.json already up to date")
    else:
        _append_decision_log(review_root, ts, f"iter-{iteration:02d} SUPERSEDED: {reason}" + (f" (by: {superseded_by})" if superseded_by else ""))
        game_path = str(meta.get("game_path") or "").replace("\\", "/").lstrip("/")
        log_fp = _append_asset_log(game_path, review_id, iteration, ts, reason, superseded_by, agent)
        print(f"SUPERSEDED {review_id} iter-{iteration:02d} -> {sup_fp.relative_to(ROOT)}")
        print(f"  reason: {reason}")
        if superseded_by:
            print(f"  superseded by: {superseded_by}")
        print(f"  decisions.log updated; asset log: {log_fp or 'not written'}")
    if rebuild:
        return rebuild_overview()
    return 0


def unmark(review_id: str, agent: str, rebuild: bool) -> int:
    if not REVIEW_ID_RE.match(review_id or ""):
        print(f"ERROR: invalid review id: {review_id!r}", file=sys.stderr)
        return 2
    review_root = REVIEWS / review_id
    if not review_root.is_dir():
        print(f"ERROR: review folder not found: art_src/reviews/{review_id}", file=sys.stderr)
        return 2
    sup_fp = review_root / "superseded.json"
    if not sup_fp.is_file():
        print(f"NOT SUPERSEDED {review_id} — nothing to remove")
        return 0
    previous = _load_json(sup_fp)
    sup_fp.unlink()
    ts = now_iso()
    agent = asset_log._clean_agent(agent or str(previous.get("agent") or DEFAULT_AGENT))
    _append_decision_log(review_root, ts, "UNSUPERSEDED: superseded.json removed")
    meta = _load_json(review_root / "meta.json") if (review_root / "meta.json").is_file() else {}
    game_path = str(meta.get("game_path") or "").replace("\\", "/").lstrip("/")
    log_fp = _append_asset_log(game_path, review_id, latest_iteration(review_root), ts, "", "", agent, unmark=True)
    print(f"UNMARKED {review_id} — removed {sup_fp.relative_to(ROOT)}; asset log: {log_fp or 'not written'}")
    if rebuild:
        return rebuild_overview()
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mark a review as superseded (or remove the flag)")
    ap.add_argument("--id", default="", help="Review id under art_src/reviews/")
    ap.add_argument("--reason", default="", help="Why the review is superseded")
    ap.add_argument("--by", dest="superseded_by", default="", help="What supersedes it, e.g. models/characters/imp_guard.glb")
    ap.add_argument("--agent", default=DEFAULT_AGENT, help="Agent signature for the asset work log")
    ap.add_argument("--no-rebuild", action="store_true", help="Do not regenerate the asset overview")
    ap.add_argument("--unmark", nargs="?", const="__FROM_ID__", default=None,
                    help="Remove superseded.json (optionally pass the review id)")
    ap.add_argument("--remove", action="store_true", help="Alias for --unmark")
    args = ap.parse_args(argv)

    review_id = args.id
    if args.unmark is not None:
        if args.unmark and args.unmark != "__FROM_ID__":
            review_id = args.unmark
        return unmark(review_id, args.agent, not args.no_rebuild)
    if args.remove:
        return unmark(review_id, args.agent, not args.no_rebuild)
    if not review_id:
        ap.error("--id is required")
    return mark(review_id, args.reason, args.superseded_by, args.agent, not args.no_rebuild)


if __name__ == "__main__":
    raise SystemExit(main())
