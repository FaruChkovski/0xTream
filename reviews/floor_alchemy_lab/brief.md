# Floor tile structures — brief

**Reference:** `Images src/floor texture.jpeg` — concept sheet of 8 seamless 512×512 floor tiles (one per room, previewed tiled 2×2).

**Goal:** work new seamless tile structures from the reference and implement them in the game. The approved candidates replace the live `assets/textures/floor_<room>.png` files (same filenames), so every `RoomConfig.floor_texture` keeps working without renaming.

## Reference tile → game room / live asset

| Reference tile | Game room | Live asset |
|---|---|---|
| Cobweb Flagstones | Room 1 · The Courtyard | `textures/floor_courtyard.png` |
| Timber Plank Decking | Room 2 · The Great Hall | `textures/floor_great_hall.png` |
| Rust Rivet Plates | Room 3 · The Armory | `textures/floor_armory.png` |
| Toxic Slime Puddles | Room 4 · The Alchemy Lab | `textures/floor_alchemy_lab.png` |
| Mana Rune Mosaic | Room 5 · The Royal Library | `textures/floor_royal_library.png` |
| Bone Catacomb Tiles | Room 6 · The Dungeon Cellar | `textures/floor_dungeon_cellar.png` |
| Guild Banner Carpet | Room 7 · The Throne Room | `textures/floor_throne_room.png` |
| Ember Forged Grates | Mode 08 · 0xTREAM Infinite | `textures/floor_infinite.png` |

## Technical notes

- Generator: `tools/generate_floor_structures.py` (procedural, deterministic; renders at 1024×1024 with wrap-aware drawing, downsamples to 512×512 RGBA opaque).
- Validator: `tools/verify_floor_structures.py --check-regen` — size, opacity, seam continuity (wrap-edge delta vs interior adjacency) and byte-identical regeneration for all 8 tiles.
- Tiled 2×2 preview sheet: `art_src/work/floor_structures/preview.png` (and live `index.html`).
- All textures are seamless on both axes, so the existing arena floor plane UV tiling (`10.5 × 6.4` tiles) shows a continuous structure.
