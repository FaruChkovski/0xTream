#!/usr/bin/env python3
"""Signed per-asset work logs for 0xTREAM.

RULE
----
Agents must never edit ``art_src/asset_overview.html`` directly and must never paste
reports into it. Every piece of work on an asset goes into THAT asset's own log file:

    art_src/logs/<asset path>.md       e.g. art_src/logs/sprites/janitor.png.md

Each report MUST carry the agent's signature. Use this tool to append entries; it
validates the asset path, requires a signature, timestamps the entry and writes the
exact format the Asset Overview detail view reads.

CLI
---
    python tools/asset_log.py append --asset sprites/janitor.png \
        --agent "OpenCode · DeepSeek V4.1 Flash" --action proposal \
        --summary "Created review candidate with brighter mop glow" \
        --detail "Longer explanation, files touched, test results..." \
        --file assets/sprites/janitor.png \
        --review reviews/janitor_mop/iter-01/comparison.html

    python tools/asset_log.py show --asset sprites/janitor.png
    python tools/asset_log.py list

Add ``--rebuild`` to refresh ``art_src/asset_overview.html`` right after appending.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART_SRC = ROOT / "art_src"
GAME_ASSETS = ART_SRC / "game_assets"
LOG_ROOT = ART_SRC / "logs"

ACTIONS: dict[str, str] = {
    "note": "Note",
    "proposal": "Proposal",
    "improve": "Revision requested",
    "approved": "Approved",
    "applied": "Applied to game",
    "validated": "Validated",
    "rejected": "Rejected",
}

MAX_AGENT = 80
MAX_SUMMARY = 400
MAX_DETAIL = 8000
MAX_FILES = 24

FIELD_RE = re.compile(r"^- \*\*(Summary|Details|Files|Review):\*\*\s?(.*)$")
HEADER_SEP = " | "
REVIEW_RE = re.compile(r"^[A-Za-z0-9._/-]+$")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def action_label(action: str) -> str:
    return ACTIONS.get(action, action.replace("_", " ").capitalize())


def _oneline(text: str) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def normalize_asset_rel(asset: str, must_exist: bool = True) -> str:
    """Normalize an asset reference to a path relative to assets/ (e.g. sprites/janitor.png)."""
    rel = str(asset or "").strip().replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    rel = rel.lstrip("/")
    for prefix in ("asset_overview/", "art_src/game_assets/", "game_assets/", "art_src/", "assets/"):
        if rel.startswith(prefix):
            rel = rel[len(prefix):]
    parts = [p for p in rel.split("/") if p and p != "."]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"invalid asset path: {asset!r}")
    rel = "/".join(parts)
    if not REVIEW_RE.match(rel):
        raise ValueError(f"asset path contains unsupported characters: {asset!r}")
    if must_exist and not (GAME_ASSETS / rel).is_file():
        raise ValueError(f"asset not found in art_src/game_assets/: {rel}")
    return rel


def normalize_review_ref(review: str) -> str:
    """Normalize a review link to a path relative to art_src/ (e.g. reviews/x/iter-01/comparison.html)."""
    rel = str(review or "").strip().replace("\\", "/").lstrip("/")
    if rel.startswith("art_src/"):
        rel = rel[len("art_src/"):]
    if rel.startswith("http://") or rel.startswith("https://"):
        raise ValueError("review must be a path inside art_src/, not a URL")
    parts = [p for p in rel.split("/") if p and p != "."]
    if any(p == ".." for p in parts):
        raise ValueError(f"invalid review path: {review!r}")
    rel = "/".join(parts)
    if rel and not REVIEW_RE.match(rel):
        raise ValueError(f"review path contains unsupported characters: {review!r}")
    return rel


def log_path(rel: str) -> Path:
    rel = normalize_asset_rel(rel, must_exist=False)
    return LOG_ROOT / (rel + ".md")


def _clean_agent(agent: str) -> str:
    sig = _oneline(agent)
    sig = sig.replace(HEADER_SEP, " / ").replace("|", "/")
    if len(sig) < 2:
        raise ValueError("--agent is required: sign your report with your agent name / model")
    if len(sig) > MAX_AGENT:
        raise ValueError(f"--agent is too long (max {MAX_AGENT} characters)")
    return sig


def _clean_summary(summary: str) -> str:
    s = _oneline(summary)
    if not s:
        raise ValueError("--summary is required: say what you did in one line")
    if len(s) > MAX_SUMMARY:
        raise ValueError(f"--summary is too long (max {MAX_SUMMARY} characters); put details in --detail")
    return s


def _clean_detail(detail: str) -> str:
    text = str(detail or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.strip().split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    out = "\n".join(lines)
    if len(out) > MAX_DETAIL:
        raise ValueError(f"--detail is too long (max {MAX_DETAIL} characters)")
    return out


def _clean_files(files) -> list[str]:
    out: list[str] = []
    if not files:
        return out
    for raw in files:
        for piece in str(raw or "").replace(";", ",").split(","):
            item = piece.strip().replace("\\", "/")
            if not item:
                continue
            if item not in out:
                out.append(item)
            if len(out) >= MAX_FILES:
                return out
    return out


def format_entry(entry: dict) -> str:
    agent = _clean_agent(entry["agent"])
    action = entry["action"]
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; use one of: {', '.join(ACTIONS)}")
    ts = entry["ts"]
    lines = [f"## {ts}{HEADER_SEP}{action}{HEADER_SEP}{agent}", ""]
    lines.append(f"- **Summary:** {_clean_summary(entry['summary'])}")
    detail = _clean_detail(entry.get("detail", ""))
    if detail:
        lines.append("- **Details:**")
        lines.extend("  " + ln for ln in detail.split("\n"))
    files = _clean_files(entry.get("files"))
    if files:
        lines.append("- **Files:** " + ", ".join(files))
    review = normalize_review_ref(entry.get("review", ""))
    if review:
        lines.append("- **Review:** " + review)
    return "\n".join(lines) + "\n\n"


def parse_entries(text: str) -> list[dict]:
    """Parse a log markdown file into a list of entries (oldest first)."""
    entries: list[dict] = []
    chunks = re.split(r"(?m)^## ", text or "")
    for chunk in chunks[1:]:
        lines = chunk.split("\n")
        header = lines[0].strip()
        parts = [p.strip() for p in header.split(HEADER_SEP, 2)]
        if len(parts) != 3:
            continue
        ts, action, agent = parts
        entry = {"ts": ts, "action": action, "agent": agent, "summary": "", "detail": "", "files": [], "review": ""}
        current = None
        detail_lines: list[str] = []
        for ln in lines[1:]:
            m = FIELD_RE.match(ln.rstrip("\r"))
            if m:
                current = m.group(1)
                value = m.group(2).strip()
                if current == "Summary":
                    entry["summary"] = value
                elif current == "Details":
                    if value:
                        detail_lines.append(value)
                elif current == "Files":
                    entry["files"] = [f.strip() for f in value.split(",") if f.strip()]
                elif current == "Review":
                    entry["review"] = value
                continue
            if current == "Details" and ln.startswith("  "):
                detail_lines.append(ln[2:].rstrip())
        entry["detail"] = "\n".join(detail_lines).strip()
        if entry["summary"] or entry["detail"]:
            entry["action_label"] = action_label(entry["action"])
            entries.append(entry)
    return entries


def read_log(asset: str) -> list[dict]:
    """Read an asset's log entries (oldest first). Returns [] when no log exists."""
    try:
        rel = normalize_asset_rel(asset, must_exist=False)
    except ValueError:
        return []
    fp = log_path(rel)
    if not fp.is_file():
        return []
    try:
        return parse_entries(fp.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return []


def append_entry(
    asset: str,
    *,
    agent: str,
    action: str = "note",
    summary: str,
    detail: str = "",
    files=None,
    review: str = "",
    ts: str | None = None,
    must_exist: bool = True,
) -> tuple[str, Path, dict]:
    """Validate and append one signed entry to the asset's log. Returns (rel, log_path, entry)."""
    rel = normalize_asset_rel(asset, must_exist=must_exist)
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; use one of: {', '.join(ACTIONS)}")
    entry = {
        "ts": ts or now_iso(),
        "action": action,
        "agent": _clean_agent(agent),
        "summary": _clean_summary(summary),
        "detail": _clean_detail(detail),
        "files": _clean_files(files),
        "review": normalize_review_ref(review),
    }
    block = format_entry(entry)
    fp = log_path(rel)
    fp.parent.mkdir(parents=True, exist_ok=True)
    if not fp.exists():
        header = (
            f"# Work log — {rel}\n\n"
            "Signed agent reports for this asset, oldest first. Append new work with\n"
            "`python tools/asset_log.py append --asset " + rel + " --agent \"<signature>\" ...`.\n"
            "The Asset Overview reads this file inside the asset's detail view.\n\n"
        )
        fp.write_text(header + block, encoding="utf-8")
    else:
        existing = fp.read_text(encoding="utf-8", errors="replace")
        if existing and not existing.endswith("\n\n"):
            existing = existing.rstrip("\n") + "\n\n"
        fp.write_text(existing + block, encoding="utf-8")
    entry["action_label"] = action_label(entry["action"])
    return rel, fp, entry


def all_log_files() -> list[Path]:
    if not LOG_ROOT.is_dir():
        return []
    return sorted(p for p in LOG_ROOT.rglob("*.md") if p.is_file() and p.name.lower() != "readme.md")


def rebuild_overview() -> int:
    import subprocess

    gen = ROOT / "tools" / "build_asset_overview.py"
    if not gen.exists():
        return 1
    res = subprocess.run([sys.executable, str(gen)], cwd=str(ROOT), capture_output=True, text=True)
    if res.stdout.strip():
        print(res.stdout.strip())
    if res.returncode != 0 and res.stderr.strip():
        print(res.stderr.strip(), file=sys.stderr)
    return res.returncode


def _cmd_append(args) -> int:
    try:
        rel, fp, entry = append_entry(
            args.asset,
            agent=args.agent,
            action=args.action,
            summary=args.summary,
            detail=args.detail or "",
            files=args.file or [],
            review=args.review or "",
            must_exist=not getattr(args, "allow_new", False),
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"LOGGED {rel} · {entry['action']} · {entry['agent']} -> {fp.relative_to(ROOT)}")
    if args.rebuild:
        return rebuild_overview()
    return 0


def _cmd_show(args) -> int:
    try:
        rel = normalize_asset_rel(args.asset, must_exist=False)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    entries = read_log(rel)
    if not entries:
        print(f"No work log yet for {rel} (expected art_src/logs/{rel}.md)")
        return 0
    print(f"Work log — {rel} ({len(entries)} entries)")
    for e in reversed(entries):
        print(f"\n[{e['ts']}] {e['action_label']} — {e['agent']}")
        print(f"  {e['summary']}")
        if e["detail"]:
            for ln in e["detail"].split("\n"):
                print(f"    {ln}")
        if e["files"]:
            print("  Files: " + ", ".join(e["files"]))
        if e["review"]:
            print("  Review: " + e["review"])
    return 0


def _cmd_list(args) -> int:
    files = all_log_files()
    if not files:
        print("No asset work logs yet (art_src/logs/ is empty).")
        return 0
    for fp in files:
        rel = fp.relative_to(LOG_ROOT).as_posix()[:-3]
        entries = parse_entries(fp.read_text(encoding="utf-8", errors="replace"))
        last = entries[-1] if entries else None
        tail = f" · last: {last['agent']} [{last['action_label']}]" if last else ""
        print(f"{rel}: {len(entries)} entr{'y' if len(entries) == 1 else 'ies'}{tail}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Signed per-asset work logs for 0xTREAM")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("append", help="Append a signed work report to an asset's log")
    p_add.add_argument("--asset", required=True, help="Asset path, e.g. sprites/janitor.png or assets/sprites/janitor.png")
    p_add.add_argument("--agent", required=True, help="Agent signature (name / model), e.g. \"OpenCode · DeepSeek V4.1 Flash\"")
    p_add.add_argument("--action", default="note", choices=list(ACTIONS), help="Kind of work (default: note)")
    p_add.add_argument("--summary", required=True, help="One-line summary of the work")
    p_add.add_argument("--detail", default="", help="Optional longer report (multiline allowed)")
    p_add.add_argument("--file", action="append", default=[], help="File touched (repeatable, or comma-separated)")
    p_add.add_argument("--review", default="", help="Review link relative to art_src/, e.g. reviews/<id>/iter-01/comparison.html")
    p_add.add_argument("--allow-new", action="store_true", help="Allow logging a new asset path that is not in art_src/game_assets yet")
    p_add.add_argument("--rebuild", action="store_true", help="Regenerate art_src/asset_overview.html after logging")
    p_add.set_defaults(func=_cmd_append)

    p_show = sub.add_parser("show", help="Show an asset's work log")
    p_show.add_argument("--asset", required=True)
    p_show.set_defaults(func=_cmd_show)

    p_list = sub.add_parser("list", help="List assets that have work logs")
    p_list.set_defaults(func=_cmd_list)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
