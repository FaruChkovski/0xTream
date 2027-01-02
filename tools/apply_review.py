#!/usr/bin/env python3
"""Applies an APPROVED review iteration to the live game assets and syncs inspection copies.

    python tools/apply_review.py --id janitor_mop              # latest approved iter (default)
    python tools/apply_review.py --id janitor_mop --iteration 2

What it does:
  1. Reads art_src/reviews/<id>/meta.json and the chosen iter-NN/decision.json.
  2. Refuses unless that decision is "approved" (Improve requests never touch the game).
  3. Copies the iter-NN/after/ deliverable matching the target extension (prefers after.<ext>,
     then <id>.<ext>) over assets/<game_path>, backing up the old file under the review folder
     as iter-NN/before/ (already present) and appending an "applied" log.
  4. Syncs the inspection copy art_src/game_assets/<game_path>.
  5. Regenerates art_src/asset_overview.html + asset_index.json.
  6. Updates meta.json (status=applied, approved_iteration=N).

After running this, the agent still validates (verify_data.gd, smoke tests, screenshot if visible),
rebuilds exports when appropriate, commits, and posts the after screenshot.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_log  # noqa: E402


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def select_candidate(after_dir: Path, target_suffix: str, review_id: str = "") -> Path | None:
    """Pick the after/ file that matches the game target's extension.

    Preference order: after.<ext>, <review_id>.<ext>, any after* file with that
    extension, then any other non-preview file with that extension (so GLB
    reviews never pick the turnaround PNG preview, and image reviews never pick
    an action sheet). Returns None when no candidate matches the target.
    """
    suffix = target_suffix.lower()
    if not after_dir.is_dir():
        return None
    files = sorted((p for p in after_dir.iterdir() if p.is_file()), key=lambda p: p.name)
    matching = [p for p in files if p.suffix.lower() == suffix]
    if not matching:
        return None
    for p in matching:
        if p.name.lower() == f"after{suffix}":
            return p
    if review_id:
        for p in matching:
            if p.stem.lower() == review_id.lower():
                return p
    afterish = [p for p in matching if p.name.lower().startswith("after")]
    if afterish:
        return afterish[0]
    ignored = ("action_sheet", "preview", "turnaround", "sheet")
    remaining = [p for p in matching if not p.name.lower().startswith(ignored)]
    return remaining[0] if remaining else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Apply an approved 0xtream review iteration to the game")
    ap.add_argument("--id", required=True, help="Review id")
    ap.add_argument("--iteration", type=int, default=None, help="Iteration number (default: latest approved, else latest)")
    ap.add_argument("--no-overview", action="store_true", help="Skip regenerating the asset overview page")
    ap.add_argument("--agent", default="OpenCode agent", help="Agent signature recorded in the asset's signed work log")
    args = ap.parse_args(argv)

    if not re.match(r"^[a-z0-9][a-z0-9_-]{0,63}$", args.id):
        print("ERROR: invalid review id", file=sys.stderr)
        return 2
    review_root = ROOT / "art_src" / "reviews" / args.id
    meta_fp = review_root / "meta.json"
    if not meta_fp.exists():
        print(f"ERROR: no review found at {review_root}", file=sys.stderr)
        return 2
    meta = json.loads(meta_fp.read_text(encoding="utf-8"))
    game_path = str(meta.get("game_path", "")).replace("\\", "/").lstrip("/")
    target = (ROOT / "assets" / game_path).resolve()
    assets_root = (ROOT / "assets").resolve()
    try:
        target.relative_to(assets_root)
    except ValueError:
        print("ERROR: review game_path escapes assets/", file=sys.stderr)
        return 2
    new_asset = bool(meta.get("new_asset"))
    if not target.is_file() and not new_asset:
        print(f"ERROR: target game asset does not exist: {target}", file=sys.stderr)
        return 2

    # locate iterations with decisions
    iters = []
    for d in sorted(review_root.glob("iter-*")):
        m = re.match(r"iter-(\d+)$", d.name)
        if d.is_dir() and m:
            iters.append(int(m.group(1)))
    if not iters:
        print("ERROR: no iterations in review", file=sys.stderr)
        return 2
    chosen = args.iteration
    if chosen is None:
        approved = []
        for n in iters:
            dfp = review_root / f"iter-{n:02d}" / "decision.json"
            if dfp.exists():
                try:
                    dec = json.loads(dfp.read_text(encoding="utf-8"))
                except Exception:
                    dec = {}
                if dec.get("decision") == "approved":
                    approved.append(n)
        if approved:
            chosen = max(approved)
        else:
            last = max(iters)
            dfp = review_root / f"iter-{last:02d}" / "decision.json"
            if not dfp.exists():
                print(f"ERROR: no decision recorded for {args.id} iter-{last:02d}. Open the review page and click Approve first.", file=sys.stderr)
            else:
                dec = json.loads(dfp.read_text(encoding="utf-8"))
                print(f"ERROR: latest decision on {args.id} iter-{last:02d} is '{dec.get('decision')}', not approved. Nothing applied.", file=sys.stderr)
            return 3

    iter_dir = review_root / f"iter-{chosen:02d}"
    dec_fp = iter_dir / "decision.json"
    if not dec_fp.exists():
        print(f"ERROR: missing decision file for iter-{chosen:02d}", file=sys.stderr)
        return 3
    dec = json.loads(dec_fp.read_text(encoding="utf-8"))
    if dec.get("decision") != "approved":
        print(f"ERROR: iter-{chosen:02d} decision is '{dec.get('decision')}' — only approved iterations can be applied.", file=sys.stderr)
        return 3
    superseded_fp = review_root / "superseded.json"
    if superseded_fp.is_file():
        try:
            sup = json.loads(superseded_fp.read_text(encoding="utf-8"))
        except Exception:
            sup = {}
        try:
            sup_iter = int(sup.get("iteration", sup.get("latest_iteration", 0)) or 0)
        except Exception:
            sup_iter = 0
        if sup_iter <= 0:
            sup_iter = max(iters)
        if chosen <= sup_iter:
            print(
                f"ERROR: review {args.id} is superseded (see {superseded_fp}) — "
                f"iter-{chosen:02d} cannot be applied. Build a later iteration or remove superseded.json with "
                f"tools/mark_superseded.py --id {args.id} --unmark first.",
                file=sys.stderr,
            )
            return 3
    after_dir = iter_dir / "after"
    candidate = select_candidate(after_dir, target.suffix, args.id)
    if candidate is None:
        present = sorted(p.name for p in after_dir.iterdir() if p.is_file()) if after_dir.is_dir() else []
        if present:
            print(
                f"ERROR: no after/ candidate in {after_dir} matches target extension {target.suffix} "
                f"(found: {', '.join(present)}); convert it before applying.",
                file=sys.stderr,
            )
        else:
            print(f"ERROR: no after/ candidate found in {after_dir}", file=sys.stderr)
        return 2

    backup = iter_dir / "before" / ("applied_backup" + target.suffix.lower())
    if target.is_file():
        shutil.copy2(target, backup)
    else:
        backup = None  # brand-new asset: nothing to back up, the file is added on approve
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidate, target)
    # sync inspection copy
    copy_target = ROOT / "art_src" / "game_assets" / game_path
    copy_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidate, copy_target)
    # metadata
    meta["status"] = "applied"
    meta["approved_iteration"] = chosen
    meta["applied_at"] = now_iso()
    meta["applied_by_comment"] = dec.get("comment", "")
    meta["updated_at"] = now_iso()
    meta_fp.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    applied_dir = review_root / "approved"
    applied_dir.mkdir(exist_ok=True)
    shutil.copy2(candidate, applied_dir / ("approved_" + target.name))
    shutil.copy2(dec_fp, applied_dir / f"decision_iter-{chosen:02d}.json")
    log_fp = review_root / "decisions.log"
    with log_fp.open("a", encoding="utf-8") as fh:
        fh.write(f"{now_iso()} iter-{chosen:02d} APPLIED -> assets/{game_path} (approve comment: {dec.get('comment', '') or 'none'})\n")

    print(f"APPLIED {args.id} iter-{chosen:02d}")
    print(f"  source candidate: {candidate}")
    print(f"  game asset:       {target}")
    print(f"  inspection copy:  {copy_target}")
    print(f"  previous backup:  {backup if backup else 'none (new asset added)'}")

    # Record the approved & applied work in the asset's own signed log.
    try:
        comment = str(dec.get("comment", "") or "").strip()
        summary = f"Applied approved iteration {chosen:02d} to the game"
        if comment:
            short = " ".join(comment.split())
            if len(short) > 220:
                short = short[:217].rstrip() + "…"
            summary += f" — {short}"
        detail = comment or f"Approved via {dec.get('source', 'review page')} on {dec.get('created_at', '')}."
        rel_logged, log_fp, entry = asset_log.append_entry(
            game_path,
            agent=args.agent,
            action="applied",
            summary=summary,
            detail=detail,
            files=[f"assets/{game_path}", f"art_src/game_assets/{game_path}"],
            review=f"reviews/{args.id}/iter-{chosen:02d}/comparison.html",
        )
        print(f"LOGGED {rel_logged} · applied · {entry['agent']} -> {log_fp.relative_to(ROOT)}")
    except Exception as exc:
        print(f"WARNING: could not append signed work log entry: {exc}", file=sys.stderr)

    if not args.no_overview:
        gen = ROOT / "tools" / "build_asset_overview.py"
        if gen.exists():
            res = subprocess.run([sys.executable, str(gen)], cwd=str(ROOT), capture_output=True, text=True)
            print(res.stdout.strip())
            if res.returncode != 0:
                print(res.stderr.strip(), file=sys.stderr)
                print("WARNING: asset overview regeneration failed; run tools/build_asset_overview.py manually.")
    print("NEXT: run import/validation/smoke tests, rebuild exports, commit, then report the applied pass.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
