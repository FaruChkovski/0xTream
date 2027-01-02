"""Assemble turnaround + action contact sheets for character GLB candidates."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(r"D:\Godot\new Game\0xTream\art_src\work\characters")
BG = (27, 18, 38, 255)

TURN = [("front", "FRONT"), ("three_quarter", "3/4"), ("side", "SIDE"), ("back", "BACK")]
ACTIONS = [("pose_move", "MOVE"), ("pose_attack", "ATTACK"), ("pose_hit", "HIT"),
           ("pose_windup", "WINDUP"), ("pose_charge", "CHARGE"), ("pose_summon", "SUMMON"),
           ("pose_intro", "INTRO")]


def cell(path: Path, label: str, size: int = 512) -> Image.Image:
    im = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size + 34), BG)
    out.alpha_composite(im, (0, 0))
    d = ImageDraw.Draw(out)
    d.text((10, size + 8), label, fill=(245, 240, 255, 255))
    return out


def grid(items, cols, size=512):
    rows = (len(items) + cols - 1) // cols
    w, h = cols * size, rows * (size + 34)
    sheet = Image.new("RGBA", (w, h), BG)
    for i, im in enumerate(items):
        x = (i % cols) * size
        y = (i // cols) * (size + 34)
        sheet.alpha_composite(im, (x, y))
    return sheet


def main(chars):
    for ch in chars:
        d = ROOT / ch
        r = d / "renders"
        if not r.is_dir():
            print("skip", ch)
            continue
        turn = [cell(r / f"{n}.png", lab) for n, lab in TURN if (r / f"{n}.png").exists()]
        if turn:
            grid(turn, 2).convert("RGB").save(d / "turnaround_sheet.png")
        acts = [cell(r / f"{n}.png", lab) for n, lab in ACTIONS if (r / f"{n}.png").exists()]
        if acts:
            cols = 3 if len(acts) <= 6 else 4
            grid(acts, cols).convert("RGB").save(d / "action_sheet.png")
        print("sheets", ch, len(turn), len(acts))


if __name__ == "__main__":
    main(sys.argv[1:] or ["mudling"])
