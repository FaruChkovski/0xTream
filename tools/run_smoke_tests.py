#!/usr/bin/env python3
"""Automated smoke tests for Chat vs. Streamer: Dungeon Corp.

Runs the real game headlessly with the built-in bot on every room and Mode 8.

    python tools/run_smoke_tests.py                # verify data + 7 Short Shift rooms + Mode 8
    python tools/run_smoke_tests.py --quick        # verify data + Room 1 Short Shift + Mode 8 (60s)
    python tools/run_smoke_tests.py --campaign     # also run all seven full 10-minute campaign rooms

Set GODOT_BIN to your Godot console executable if it is not in the default location.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GODOT = r"D:\Godot\Godot_v4.8-stable_win64.exe\Godot_v4.8-stable_win64_console.exe"
ROOMS = [
    "room_01_courtyard", "room_02_great_hall", "room_03_armory", "room_04_alchemy_lab",
    "room_05_royal_library", "room_06_dungeon_cellar", "room_07_throne_room",
]


def find_godot(explicit: str | None) -> str:
    candidates = [explicit, os.environ.get("GODOT_BIN"), DEFAULT_GODOT, "godot", "godot4", "godot_console.exe"]
    for c in candidates:
        if not c:
            continue
        p = Path(c)
        if p.exists() or (not p.is_absolute() and shutil_which(c)):
            return str(p)
    raise SystemExit("Godot console executable not found. Pass --godot PATH or set GODOT_BIN.")


def shutil_which(name: str):
    import shutil
    return shutil.which(name)


def run(cmd: list[str], timeout: float) -> tuple[int, str, float]:
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout, time.time() - t0
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return -9, out + "\n[TIMEOUT]", time.time() - t0


def parse_result(log: str) -> str:
    found = re.findall(r"^\[RESULT\].*$", log, flags=re.M)
    return found[-1].strip() if found else ""


def script_errors(log: str) -> int:
    return len(re.findall(r"SCRIPT ERROR|Parse Error|Invalid call\.|Invalid access to", log))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--godot", default=None)
    ap.add_argument("--quick", action="store_true", help="Only Room 1 + 60s of Mode 8")
    ap.add_argument("--campaign", action="store_true", help="Also run full 10-minute campaign rooms")
    ap.add_argument("--infinite-seconds", type=float, default=200.0)
    ap.add_argument("--rooms", default=None, help="Comma separated room ids to test in Short Shift")
    ap.add_argument("--timeout", type=float, default=240.0, help="Timeout per run in seconds")
    ap.add_argument("--logs-dir", default=str(ROOT / "artifacts" / "test_logs"))
    args = ap.parse_args()

    godot = find_godot(args.godot)
    logs_dir = Path(args.logs_dir)
    logs_dir.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    # 1) data validation
    code, out, dt = run([godot, "--headless", "--path", str(ROOT), "--script", "res://tools/verify_data.gd"], 90)
    ok = code == 0 and "[VERIFY] OK" in out
    summary = next((ln for ln in out.splitlines() if "[VERIFY]" in ln), "(no verify output)")
    results.append(("verify_data", ok, summary))
    print(f"[{'PASS' if ok else 'FAIL'}] verify_data ({dt:.1f}s) {summary}")

    # 2) Short Shift rooms
    rooms = ROOMS
    if args.rooms:
        rooms = [r.strip() for r in args.rooms.split(",") if r.strip()]
    elif args.quick:
        rooms = ROOMS[:1]
    for rid in rooms:
        log_path = logs_dir / f"short_{rid}.log"
        cmd = [godot, "--headless", "--path", str(ROOT), "--fixed-fps", "60", "--quit-after", "16000", "--",
               f"--room={rid}", "--mode=short", "--bot", "--no-save", "--exit-on-end"]
        code, out, dt = run(cmd, args.timeout)
        log_path.write_text(out, encoding="utf-8")
        res = parse_result(out)
        errs = script_errors(out)
        ok = "VICTORY" in res and errs == 0
        detail = f"{dt:.1f}s errs={errs} {res or '(no result)'}"
        results.append((f"short:{rid}", ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] short:{rid} ({detail})")

    # 3) Mode 8 (bot survives; test ends the run at the configured time)
    inf_seconds = 60.0 if args.quick else args.infinite_seconds
    log_path = logs_dir / "infinite.log"
    cmd = [godot, "--headless", "--path", str(ROOT), "--fixed-fps", "60", "--quit-after", "22000", "--",
           f"--room=mode_08_infinite", "--mode=infinite", "--bot", "--no-save", "--exit-on-end",
           f"--debug-end-at={inf_seconds}", "--trace"]
    code, out, dt = run(cmd, args.timeout)
    log_path.write_text(out, encoding="utf-8")
    res = parse_result(out)
    errs = script_errors(out)
    m = re.search(r"time=([0-9.]+)", res)
    sim_time = float(m.group(1)) if m else 0.0
    mods = re.findall(r"mods=(\d+)", out)
    ok = ("DEFEAT" in res or "VICTORY" in res) and errs == 0 and sim_time >= inf_seconds - 1.0
    detail = f"{dt:.1f}s errs={errs} sim_time={sim_time:.1f}s max_mods={max([int(x) for x in mods] or [0])} {res or '(no result)'}"
    results.append(("infinite", ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] infinite ({detail})")

    # 4) Optional full campaign rooms with all perks
    if args.campaign:
        for rid in rooms:
            log_path = logs_dir / f"campaign_{rid}.log"
            cmd = [godot, "--headless", "--path", str(ROOT), "--fixed-fps", "60", "--quit-after", "41000", "--",
                   f"--room={rid}", "--mode=campaign", "--bot", "--no-save", "--unlock-all", "--exit-on-end"]
            code, out, dt = run(cmd, args.timeout)
            log_path.write_text(out, encoding="utf-8")
            res = parse_result(out)
            errs = script_errors(out)
            ok = "VICTORY" in res and errs == 0
            detail = f"{dt:.1f}s errs={errs} {res or '(no result)'}"
            results.append((f"campaign:{rid}", ok, detail))
            print(f"[{'PASS' if ok else 'FAIL'}] campaign:{rid} ({detail})")

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\nSmoke tests: {passed}/{len(results)} passed. Logs: {logs_dir}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
