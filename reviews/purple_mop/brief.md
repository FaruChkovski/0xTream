# Brief — Purple Mop (`models/weapons/purple_mop.glb` + `sprites/purple_mop_anim.png`)

Build the hero weapon **Purple Mop** for *Chat vs. Streamer: Dungeon Corp* through the modular
3D asset pipeline (blueprint -> per-part geometry -> per-material PBR -> per-part polish ->
assembly / rig / 24 fps animation -> export -> review -> log).

## Deliverables (new assets — nothing goes into `assets/` until approved)

1. `models/weapons/purple_mop.glb` — rigged, animated unified GLB, 4 modular parts:
   - `grip` (mop_handle_wood + purple_mop_cloth) — hand-grip centre at local (0, 0, 0)
   - `guard_or_mount` (gold_trim + scratched_steel) — socket (0, 0, 0.50)
   - `head_or_blade` (purple_mop_cloth + glowing_purple_magic) — socket (0, 0, 0.55)
   - `pommel_or_trim` (gold_trim + glowing_purple_magic) — socket (0, 0, -0.30)
2. `sprites/purple_mop_anim.png` — 4x2 2.5D atlas (1024x512, 256 px cells, transparent): row 0 Idle
   (f01/13/25/37), row 1 Attack (f01/04/06/08), rendered orthographic at 50 deg pitch and keyed
   through `tools/process_sprites.py`.

## Specs

- Category: weapon | target length 1.25 m (pommel tip z -0.36 .. head tip z 0.89) | facing +Z (Blender Z-up, shaft +Z -> glTF +Y)
- Pivot rule: root origin = exact hand-grip centre
- Tri budget: < 4,500 (raw 3,548 | polished 4,332 | re-imported GLB 4,276)
- Materials (5): mop_handle_wood, gold_trim, purple_mop_cloth, glowing_purple_magic, scratched_steel — 512px PBR maps
- Rig: root -> grip -> {mount -> head, pommel}; rigid bone parenting
- Clips @ 24 fps: Idle (49f / 2.0 s loop), Windup (13f / 0.5 s), Attack (17f / 0.667 s), Spin (25f / 1.0 s loop)
- Tooling note: Sculta MCP and Material Maker CLI are not installed on this machine -> Blender-only
  fallback (`tools/modular_pipeline.py`, `tools/modular_pipeline_blender.py`, `tools/pipeline_materials.py`)
  keeping the blueprint / parts / materials / polished / assemblies folder contract.

## Evidence

- `art_src/work/purple_mop/parts_silhouette_sheet.png` — raw part silhouettes (50 deg ortho)
- `art_src/work/purple_mop/reports/{lint,bake,polish,assemble,check,glb_info}.json`
- `art_src/work/purple_mop/renders/{turnaround.png,action_sheet.png,greenscreen/}`
- `art_src/work/purple_mop/out/sprites/` — sprite atlas + keyed cells + manifest
- Signed work log: `art_src/logs/models/weapons/purple_mop.glb.md`, `art_src/logs/sprites/purple_mop_anim.png.md`

## Approval

Click **Approve** to apply: copies the GLB to `assets/models/weapons/purple_mop.glb`, runs the Godot
import + verification, then opens the sprite review (`purple_mop_sprite`) for `sprites/purple_mop_anim.png`.
Click **Improve** with notes for `iter-02`.
