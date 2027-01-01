#!/usr/bin/env python3
"""Compose the presentation sheets + local showcase page for the 3D Janitor.

Renders come from tools/build_janitor_3d.py (Blender). This script only uses
Pillow + the standard library:

    python tools/assemble_janitor_3d_sheet.py

Outputs (inside art_src/work/janitor_3d/):
    turnaround_sheet.png   2400x1320 four-view reference-style sheet
    actions_sheet.png      1800x1050 animation + head detail sheet
    index.html             local showcase page (also served by tools/review_server.py)
    README.md              asset handoff notes
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DISPLAY = ROOT / "assets" / "fonts" / "LilitaOne-Regular.ttf"
FONT_BODY = ROOT / "assets" / "fonts" / "Nunito-Variable.ttf"

BG = "#0C1624"
BG_PANEL = "#101E30"
GRID_MINOR = "#142338"
GRID_MAJOR = "#1C3049"
LINE = "#2B4A6A"
TEXT = "#E9F2FA"
MUTED = "#8FB0CC"
ACCENT = "#F5B53B"
ACCENT2 = "#7DD3FC"


def font(size: int, display: bool = False, weight: int = 700):
    f = ImageFont.truetype(str(FONT_DISPLAY if display else FONT_BODY), size)
    if not display:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def blueprint_bg(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    for x in range(0, w + 1, 40):
        d.line([(x, 0), (x, h)], fill=GRID_MINOR, width=1)
    for y in range(0, h + 1, 40):
        d.line([(0, y), (w, y)], fill=GRID_MINOR, width=1)
    for x in range(0, w + 1, 200):
        d.line([(x, 0), (x, h)], fill=GRID_MAJOR, width=2)
    for y in range(0, h + 1, 200):
        d.line([(0, y), (w, y)], fill=GRID_MAJOR, width=2)
    # frame ticks
    for x in range(24, w, 24):
        ln = 12 if x % 120 == 0 else 6
        d.line([(x, 0), (x, ln)], fill=LINE, width=2)
        d.line([(x, h - ln), (x, h)], fill=LINE, width=2)
    for y in range(24, h, 24):
        ln = 12 if y % 120 == 0 else 6
        d.line([(0, y), (ln, y)], fill=LINE, width=2)
        d.line([(w - ln, y), (w, y)], fill=LINE, width=2)
    return img


def fit_paste(canvas: Image.Image, src: Image.Image, box, align_top=True) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    src = src.convert("RGBA")
    scale = min(bw / src.width, bh / src.height)
    nw, nh = max(1, int(src.width * scale)), max(1, int(src.height * scale))
    rs = src.resize((nw, nh), Image.Resampling.LANCZOS)
    px = x0 + (bw - nw) // 2
    py = y0 + ((bh - nh) // 2 if not align_top else (bh - nh) // 2)
    canvas.alpha_composite(rs, (px, py))
    return px, py, nw, nh


def load_glb_stats(path: Path) -> dict:
    d = path.read_bytes()
    _, _, _ = struct.unpack("<4sII", d[:12])
    ln, _ = struct.unpack("<I4s", d[12:20])
    j = json.loads(d[20:20 + ln])
    accessors = j.get("accessors", [])
    verts = tris = 0
    for mesh in j.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos = prim.get("attributes", {}).get("POSITION")
            if pos is not None:
                verts += int(accessors[pos].get("count", 0))
            ind = prim.get("indices")
            if ind is not None:
                tris += int(accessors[ind].get("count", 0)) // 3
            else:
                mode = prim.get("mode", 4)
                if mode == 4 and pos is not None:
                    tris += int(accessors[pos].get("count", 0)) // 3
    joints = 0
    for sk in j.get("skins", []):
        joints = max(joints, len(sk.get("joints", [])))
    anims = []
    for a in j.get("animations", []):
        # duration = max accessor max of input samplers
        dur = 0.0
        for s in a.get("samplers", []):
            acc = accessors[s.get("input", 0)]
            if acc.get("max"):
                dur = max(dur, float(acc["max"][0]))
        anims.append({"name": a.get("name", "?"), "channels": len(a.get("channels", [])), "duration": dur})
    return {
        "bytes": path.stat().st_size,
        "meshes": len(j.get("meshes", [])),
        "primitives": sum(len(m.get("primitives", [])) for m in j.get("meshes", [])),
        "materials": len(j.get("materials", [])),
        "skins": len(j.get("skins", [])),
        "joints": joints,
        "animations": anims,
        "verts": verts,
        "tris": tris,
        "mesh_names": [m.get("name", "?") for m in j.get("meshes", [])],
    }


def make_turnaround(rdir: Path, out: Path, stats: dict, active_joints: int):
    W, H = 2400, 1320
    img = blueprint_bg(W, H).convert("RGBA")
    d = ImageDraw.Draw(img)
    # header
    d.text((64, 42), "0xTREAM // CHARACTER ASSET SPECIFICATION", font=font(46, True), fill=TEXT)
    d.text((64, 104), "ASSET: THE JANITOR  //  HUMAN MAINTENANCE UNIT", font=font(28, True), fill=ACCENT2)
    d.text((64, 142), "3D MODEL TURNAROUND  //  BLENDER BUILD  //  RIGGED + 3 ANIMATIONS", font=font(22), fill=MUTED)
    d.line([(64, 180), (W - 64, 180)], fill=LINE, width=2)
    # panels
    views = [("front.png", "FRONT VIEW", "ORTHOGRAPHIC  //  FACING -Y IN BLENDER"),
             ("three_quarter.png", "3/4 VIEW", "PERSPECTIVE-READY  //  MOP + BUCKET TOTE"),
             ("side.png", "SIDE VIEW", "RIGHT SIDE  //  BACKPACK DEPTH"),
             ("back.png", "BACK VIEW", "TWIN-TANK SERVICE PACK  //  HARNESS")]
    n = len(views)
    margin = 54
    gap = 22
    pw = (W - 2 * margin - gap * (n - 1)) // n
    top, bottom = 204, 1204
    for i, (fname, label, sub) in enumerate(views):
        x0 = margin + i * (pw + gap)
        x1 = x0 + pw
        # panel fill + border corners
        d.rectangle([x0, top, x1, bottom], fill=BG_PANEL, outline=LINE, width=2)
        # corner brackets
        for cx, cy, sx, sy in ((x0, top, 1, 1), (x1, top, -1, 1), (x0, bottom, 1, -1), (x1, bottom, -1, -1)):
            d.line([(cx, cy), (cx + sx * 34, cy)], fill=ACCENT, width=4)
            d.line([(cx, cy), (cx, cy + sy * 34)], fill=ACCENT, width=4)
        # faint grid inside panel
        for gx in range(x0 + 40, x1, 40):
            d.line([(gx, top + 12), (gx, bottom - 84)], fill="#16263B", width=1)
        for gy in range(top + 40, bottom - 80, 40):
            d.line([(x0 + 12, gy), (x1 - 12, gy)], fill="#16263B", width=1)
        src = Image.open(rdir / fname)
        fit_paste(img, src, (x0 + 12, top + 14, x1 - 12, bottom - 92))
        # label bar
        d.rectangle([x0, bottom - 80, x1, bottom], fill="#0E1B2B", outline=LINE, width=2)
        d.text((x0 + pw // 2, bottom - 54), label, font=font(26, True), fill=TEXT, anchor="mm")
        d.text((x0 + pw // 2, bottom - 24), sub, font=font(14), fill=MUTED, anchor="mm")
        # index tag
        d.text((x0 + 18, top + 16), f"{i + 1:02d}", font=font(20, True), fill=ACCENT)
    # footer
    d.line([(64, 1228), (W - 64, 1228)], fill=LINE, width=2)
    anims = " / ".join(a["name"].upper() for a in stats["animations"])
    footer = (f"{active_joints} BONES  •  3 SKINNED MESHES ({', '.join(stats['mesh_names'])})  •  "
              f"{stats['tris']:,} TRIS  •  {stats['materials']} MATERIALS  •  {len(stats['animations'])} ACTIONS ({anims})  •  "
              f"GLB {stats['bytes'] / 1024 / 1024:.2f} MB")
    d.text((64, 1246), footer, font=font(19), fill=TEXT)
    d.text((W - 64, 1246), "source: tools/build_janitor_3d.py  •  reference: Images src/janitor new 3d.jpeg",
           font=font(17), fill=MUTED, anchor="ra")
    d.text((64, 1278), "Mop is skinned to hand.R  •  bucket tote is skinned to hand.L  •  rigid-weight stylized rig  •  front = -Y (Blender) / +Z (glTF Y-up)",
           font=font(16), fill=MUTED)
    img.convert("RGB").save(out)
    print(f"WROTE {out} {img.size}")


def make_actions(rdir: Path, out: Path, stats: dict):
    W, H = 1800, 1050
    img = blueprint_bg(W, H).convert("RGBA")
    d = ImageDraw.Draw(img)
    d.text((56, 38), "0xTREAM // JANITOR 3D  //  ANIMATION + DETAIL PASS", font=font(38, True), fill=TEXT)
    d.text((56, 92), "Rigid-weight stylized rig  •  loops exported as glTF actions  •  key poses shown in Eevee",
           font=font(20), fill=MUTED)
    d.line([(56, 128), (W - 56, 128)], fill=LINE, width=2)
    panels = [("action_walk.png", "WALK  //  mid-stride (action Walk)", "contralateral leg / arm swing, prop carry"),
              ("action_mopswing.png", "MOP SWING  //  strike frame 1 of 24", "torso wind-up + right-arm mop swing"),
              ("head.png", "HEAD DETAIL  //  cap • headset • boom mic", "olive ball cap, radio earpieces, collar + ID badge")]
    gap = 22
    pw = (W - 2 * 50 - gap * 2) // 3
    top, bottom = 152, 1000
    for i, (fname, title, sub) in enumerate(panels):
        x0 = 50 + i * (pw + gap)
        x1 = x0 + pw
        d.rectangle([x0, top, x1, bottom], fill=BG_PANEL, outline=LINE, width=2)
        for cx, cy, sx, sy in ((x0, top, 1, 1), (x1, top, -1, 1), (x0, bottom, 1, -1), (x1, bottom, -1, -1)):
            d.line([(cx, cy), (cx + sx * 28, cy)], fill=ACCENT, width=4)
            d.line([(cx, cy), (cx, cy + sy * 28)], fill=ACCENT, width=4)
        fit_paste(img, Image.open(rdir / fname), (x0 + 10, top + 12, x1 - 10, bottom - 88))
        d.rectangle([x0, bottom - 80, x1, bottom], fill="#0E1B2B", outline=LINE, width=2)
        d.text((x0 + pw // 2, bottom - 54), title, font=font(21, True), fill=TEXT, anchor="mm")
        d.text((x0 + pw // 2, bottom - 25), sub, font=font(15), fill=MUTED, anchor="mm")
    d.line([(56, 1018), (W - 56, 1018)], fill=LINE, width=2)
    d.text((56, 1026), f"Idle 2.0 s  •  Walk 1.0 s  •  MopSwing 1.0 s  (24 fps)   |   {stats['tris']:,} tris, {stats['verts']:,} exported vertices",
           font=font(15), fill=MUTED)
    img.convert("RGB").save(out)
    print(f"WROTE {out} {img.size}")


def make_showcase(out_dir: Path, stats: dict, active_joints: int) -> None:
    anims = stats["animations"]
    anim_rows = "".join(
        f"<tr><td><code>{a['name']}</code></td><td>{a['duration']:.2f} s</td><td>{a['duration'] * 24:.0f} frames @ 24 fps</td><td>{a['channels']} channels</td></tr>"
        for a in anims)
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Janitor 3D — Maintenance Unit (Blender build)</title>
<style>
:root{{--bg:#0b1220;--panel:#111c2e;--line:#28435f;--text:#eaf2fa;--muted:#93aec7;--gold:#f5b53b;--cyan:#7dd3fc;}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(1100px 700px at 80% -10%,#17314c 0%,transparent 60%),var(--bg);color:var(--text);font:16px/1.55 system-ui,'Segoe UI',sans-serif}}
a{{color:var(--cyan)}} code{{background:#0a1422;border:1px solid var(--line);border-radius:6px;padding:1px 6px;font-size:.92em}}
.wrap{{max-width:1280px;margin:0 auto;padding:30px 26px 70px}}
.top{{display:flex;justify-content:space-between;align-items:flex-start;gap:20px;flex-wrap:wrap;margin-bottom:22px}}
h1{{font-size:34px;line-height:1.1;margin:0 0 6px;letter-spacing:.2px}} h2{{font-size:21px;margin:34px 0 12px}}
.kicker{{color:var(--gold);font-weight:800;letter-spacing:1.4px;text-transform:uppercase;font-size:12px}}
.sub{{color:var(--muted);margin:0}} .pill{{display:inline-block;border:1px solid var(--line);background:rgba(17,28,46,.8);border-radius:99px;padding:5px 12px;font-size:13px;color:var(--muted);margin:3px 4px 0 0}}
.grid{{display:grid;grid-template-columns:1.15fr .85fr;gap:18px}} @media(max-width:900px){{.grid{{grid-template-columns:1fr}}}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:0 18px 50px rgba(0,0,0,.32)}}
.card img{{display:block;width:100%;height:auto}} .pad{{padding:18px 20px}}
.hero{{width:100%;border-radius:16px;display:block;border:1px solid var(--line)}}
.btnrow{{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}}
.btn{{display:inline-block;text-decoration:none;font-weight:800;padding:10px 15px;border-radius:10px;border:1px solid var(--line);color:var(--text);background:#13233a}}
.btn.primary{{background:linear-gradient(180deg,#ffdf8e,#f5b53b);color:#231605;border-color:#f5b53b}}
table{{width:100%;border-collapse:collapse;font-size:14px}} td,th{{padding:8px 10px;border-bottom:1px solid #20364d;text-align:left}} th{{color:var(--muted);font-weight:700}}
.note{{background:#102033;border-left:4px solid var(--cyan);padding:12px 15px;border-radius:8px;color:#c8dcef;margin-top:14px;font-size:14px}}
model-viewer{{width:100%;height:520px;background:radial-gradient(500px 360px at 50% 42%,#213a57,#0d1828 70%);border-radius:14px;border:1px solid var(--line);--poster-color:transparent}}
ul{{margin:8px 0 0 18px;padding:0}} li{{margin:4px 0;color:#c9d9e9}}
.warn{{border-left-color:var(--gold);background:#231d10;color:#f2e2bd}}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <div class="kicker">0xTREAM // Character Asset Specification</div>
      <h1>The Janitor <span style="color:var(--muted);font-weight:500">// Human Maintenance Unit</span></h1>
      <p class="sub">3D model built in Blender from <code>Images src/janitor new 3d.jpeg</code> &nbsp;·&nbsp; rigged, skinned, exported as GLB.</p>
      <div style="margin-top:10px">
        <span class="pill">Procedural Blender 5.2 build</span><span class="pill">Rigged: {active_joints} bones</span><span class="pill">{stats['tris']:,} tris</span><span class="pill">GLB {stats['bytes']/1024/1024:.2f} MB</span><span class="pill">{len(anims)} actions</span>
      </div>
    </div>
    <div class="btnrow" style="margin-top:4px">
      <a class="btn primary" href="janitor_3d.glb" download>Download GLB</a>
      <a class="btn" href="janitor_3d.blend" download>Download .blend</a>
      <a class="btn" href="../../reviews/janitor_rework/iter-01/comparison.html">2D sprite review →</a>
    </div>
  </div>

  <div class="grid">
    <div class="card"><img src="renders/hero.png" alt="Janitor 3D hero render"><div class="pad"><b>Maintenance unit, ready for the night shift.</b> Safety-yellow / slate-navy jumpsuit, hazard bands, silver reflective cuffs, grey-olive knee pads, brown boots, olive cap + radio headset, twin-tank service backpack, tool belt, mop and mop tote.</div></div>
    <div class="card pad">
      <h2 style="margin-top:0">Inspect the GLB (live)</h2>
      <model-viewer src="janitor_3d.glb" poster="renders/three_quarter.png" alt="Interactive Janitor 3D model" camera-controls auto-rotate rotation-per-second="22deg" shadow-intensity="0.6" exposure="1.1" environment-image="neutral" camera-orbit="28deg 78deg 2.9m"></model-viewer>
      <p class="sub" style="font-size:13px;margin-top:10px">Needs internet for the <code>model-viewer</code> module; if offline, the poster + sheets below still work.</p>
      <div class="note">Front axis: <code>-Y</code> in Blender, <code>+Z</code> after glTF Y-up conversion. Scale: metres. Rest pose: arms down, mop in <code>hand.R</code>, tote in <code>hand.L</code>.</div>
    </div>
  </div>

  <h2>Turnaround sheet</h2>
  <div class="card"><a href="turnaround_sheet.png"><img src="turnaround_sheet.png" alt="Four-view turnaround sheet"></a></div>

  <h2>Animation + detail pass</h2>
  <div class="card"><a href="actions_sheet.png"><img src="actions_sheet.png" alt="Walk, Mop Swing and head detail"></a></div>

  <div class="grid" style="margin-top:26px">
    <div class="card pad">
      <h2 style="margin-top:0">Export contents</h2>
      <table>
        <tr><th>Meshes</th><td>{', '.join(stats['mesh_names'])} ({stats['primitives']} material primitives)</td></tr>
        <tr><th>Skin</th><td>{stats['skins']} skin · {active_joints} joints · rigid per-part weights (1.0)</td></tr>
        <tr><th>Materials</th><td>{stats['materials']} Principled BSDF materials (no image textures)</td></tr>
        <tr><th>Geometry</th><td>{stats['tris']:,} triangles · {stats['verts']:,} exported vertices</td></tr>
        <tr><th>Height</th><td>1.90 m to the top of the headset band (cap dome ≈ 1.89 m)</td></tr>
      </table>
      <h2>Actions</h2>
      <table><tr><th>Name</th><th>Loop</th><th>Length</th><th>Export</th></tr>{anim_rows}</table>
    </div>
    <div class="card pad">
      <h2 style="margin-top:0">Design checklist (from the sheet)</h2>
      <ul>
        <li>Olive ball cap + grey headset earcups, headband and boom mic</li>
        <li>Safety-yellow chest with navy lower band, folded navy collar, dark tee</li>
        <li><b>0xTREAM</b> and <b>JANITOR</b> chest patches, STAFF ID badge, pocket zips</li>
        <li>Hazard-striped upper arms and calves, silver reflective elbow cuffs</li>
        <li>Quilted shoulder pads, brown harness straps with metal buckles</li>
        <li>Belt with pouches, wrench, spanner, screwdriver, hammer, flashlight, green-screen scanner</li>
        <li>Yellow cargo thigh panels + outer pockets, right thigh strap, grey-olive knee pads</li>
        <li>Twin-tank service backpack with control box, LEDs, coolant window and hoses</li>
        <li>Brown work gloves, chunky lace-up work boots, flat grey mop with violet clean-wash + grey mop tote with soapy water</li>
      </ul>
      <div class="note warn"><b>Review loop:</b> the 2D sprite candidate is waiting for your Approve at the review link above. The 3D model is a companion candidate under <code>art_src/work/janitor_3d/</code>; live <code>assets/</code> and game scripts are untouched until you approve how to integrate it.</div>
    </div>
  </div>
</div>
<script type="module" src="https://unpkg.com/@google/model-viewer/dist/model-viewer.min.js"></script>
</body>
</html>
"""
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"WROTE {out_dir / 'index.html'}")


def make_readme(out_dir: Path, stats: dict, active_joints: int) -> None:
    anims = "\n".join(f"- **{a['name']}** — {a['duration']:.2f} s loop ({a['duration'] * 24:.0f} frames @ 24 fps), {a['channels']} glTF channels" for a in stats["animations"])
    txt = f"""# Janitor 3D — Human Maintenance Unit

Companion 3D model for the reworked janitor (reference: `Images src/janitor new 3d.jpeg`).

## Files

| File | Purpose |
|---|---|
| `janitor_3d.blend` | Blender 5.2 source scene: rig, 3 skinned meshes, 3 actions, lights, camera |
| `janitor_3d.glb` | Game-ready GLB (Y-up, metres, Principled materials, skinned, 3 actions) |
| `renders/hero.png` | Dark studio beauty shot (1100×1400) |
| `renders/front.png`, `three_quarter.png`, `side.png`, `back.png` | Transparent orthographic turnaround renders |
| `renders/head.png` | Face / cap / headset close-up |
| `renders/action_walk.png`, `action_mopswing.png` | Key poses of two exported actions |
| `turnaround_sheet.png` | 2400×1320 reference-style 4-view presentation sheet |
| `actions_sheet.png` | 1800×1050 animation + detail sheet |
| `index.html` | Local showcase page (with interactive `<model-viewer>` when online) |
| `README.md` | This handoff note |

Rebuild everything from source:

```powershell
# 1. model, rig, actions, GLB + renders (Blender 5.2)
& "C:\\Users\\faruc\\Blender\\blender-5.2.3-windows-x64\\blender.exe" -b --factory-startup `
  --python tools/build_janitor_3d.py -- --out-dir art_src/work/janitor_3d
# 2. presentation sheets + showcase page (Pillow + stdlib)
python tools/assemble_janitor_3d_sheet.py
```

## Specs

- **Height:** 1.90 m (headset band top); cap dome ~1.89 m. Ground at Z = 0 in Blender.
- **Facing:** -Y in Blender → +Z after glTF Y-up conversion. +X is the character's left (bucket side).
- **Meshes:** {', '.join(stats['mesh_names'])}; {stats['primitives']} material primitives, {stats['materials']} materials, {stats['tris']:,} triangles, {stats['verts']:,} exported vertices.
- **Skin:** 1 skin, {active_joints} exported joints, rigid 1.0 weights per part (stylized figurine-style deformation; parts overlap at joints).
- **Textures:** none — all colour is Principled BSDF base colour, so the GLB is self-contained at {stats['bytes'] / 1024 / 1024:.2f} MB.
- **Bones:** `root` → `hips` → `spine` → `chest` → `neck` → `head`; `chest` → `shoulder.L/R` → `upper_arm` → `forearm` → `hand`; `hips` → `thigh.L/R` → `shin` → `foot`.
- **Props:** mop is skinned to `hand.R`, bucket tote to `hand.L` (separate meshes, so they can be hidden/swapped in-engine if needed).

## Actions

{anims}

Loop ranges are 1–49 (Idle, 2.0 s) and 1–25 (Walk, MopSwing, 1.0 s) at 24 fps.

## Godot import notes (not wired yet)

1. Drop `janitor_3d.glb` into `assets/models/characters/` (proposed path: `models/characters/janitor.glb`).
2. Let Godot import it; set the root `JanitorRig` as an `AnimationTree`/`AnimationPlayer` source.
3. The current live player uses a `Sprite3D` billboard (`SpriteFactory.add_character`) and `player.gd` animation math; swapping to this skinned model is a gameplay/presentation change that needs its own review after the asset is approved.
4. For a toon look in-engine, use a StandardMaterial override or a cel shader on the mesh primitives; the GLB base colours already follow the reference palette.

## Status

Candidate only. Live `assets/`, `scenes/` and scripts are untouched. The 2D sprite candidate is under
`art_src/reviews/janitor_rework/iter-01/`; approve it on the review page to apply the sprite.
"""
    (out_dir / "README.md").write_text(txt, encoding="utf-8")
    print(f"WROTE {out_dir / 'README.md'}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "art_src" / "work" / "janitor_3d"))
    args = ap.parse_args(argv)
    out = Path(args.dir).resolve()
    rdir = out / "renders"
    glb = out / "janitor_3d.glb"
    stats = load_glb_stats(glb)
    active_joints = stats["joints"]
    print("GLB_STATS", json.dumps(stats))
    make_turnaround(rdir, out / "turnaround_sheet.png", stats, active_joints)
    make_actions(rdir, out / "actions_sheet.png", stats)
    make_showcase(out, stats, active_joints)
    make_readme(out, stats, active_joints)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
