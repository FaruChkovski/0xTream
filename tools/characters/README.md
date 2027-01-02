# Character generator & verifier (snapshot)

Versioned snapshot of the procedural character tooling from `art_src/work/characters/` (taken 2027-01-02).
`art_src/` is git-ignored, so these copies keep the pipeline under version control in `tools/`.

## Files

- `build_character.py` — runs inside Blender (via the Blender MCP `exec`), builds one rigged, animated low-poly character GLB (`<asset>.glb`), `.blend` and `renders/*.png` under `art_src/work/characters/<asset>/`. Select the character with `CHARACTER` in the exec globals, e.g. `exec(compile(open(SCRIPT).read(), SCRIPT, 'exec'), {'CHARACTER': 'mudling'})`.
- `assemble_sheets.py` — Pillow script that turns `renders/*.png` into `turnaround_sheet.png` (4 views) and `action_sheet.png` (pose strip). Run with the asset folder names as arguments.
- `verify_character_glb.py` — stdlib-only validator for a built `<asset>.glb`: required meshes, skin/joints, required clips, Idle/Move loop seam, clip durations, triangle/vertex counts, materials, Y bounds (ground, authored height) per the `SPECS` table. Its `ROOT` points to `art_src/work/characters`; `SPECS`, `parse_glb` and `read_accessor` can be imported safely (the tools do this lazily, not at module import time).

## Swarm iterations

Newer per-asset work from the parallel swarm lives in `art_src/work/characters/_swarm/<asset>/` (builders, renders, generated GLBs/sheets). Those are working files and are not mirrored here.

## Known gap in the shared builder

Five character builders are **not present** in the current shared `build_character.py`: `bone_brute`, `imp_guard`, `moss_slime`, `demon_caster` and `feast_guard`. Their generators live only in the unversioned per-asset `_swarm/<asset>/` folders (or were added by other sessions). Do not assume `build_character.py` can rebuild every character; check `SPECS` in `verify_character_glb.py` for the full expected roster.
