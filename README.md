# Chat vs. Streamer: Dungeon Corp

**0xTREAM presents** a 2.5D action-roguelike arena survivor for **Asmongold's AI Game Jam 2027**.

You are a tired night-shift castle janitor with a glowing purple mop and a bucket shield. Seven cursed rooms need cleaning, and a simulated **Live Chat** has opinions. Every minute, chat votes on buffs, monster swarms, or increasingly unhelpful pranks. Clean 100% of the dirt before minute 8, survive the boss in the two-minute **Boss Overtime**, unlock the next room and a permanent perk, then defeat **The Demon CEO** to win. When you are done (or when chat is not done with you), dive into **Mode 08: 0xTREAM Infinite** — 45-second votes, stacking chaos, and rotating arenas with no closing time.

| | |
|---|---|
| **Engine** | Godot 4.8 stable, GDScript, GL Compatibility renderer |
| **Platforms** | Windows PC and Web (HTML5) — both built from the same project |
| **Mode length** | Campaign: 7 rooms × 10 minutes = 70 minutes · Short Shift previews: 3:00 · Mode 8: endless |
| **Team** | Farouk "0xChikovski" Shehab — gameplay, architecture, engineering · Walid "Diesel" Shehab — art direction, content, theming |
| **Price** | Free to play |

![Main menu](docs/screenshots/menu.png)

| Live Chat vote in the Great Hall | Boss Overtime in the Throne Room |
|---|---|
| ![Gameplay](docs/screenshots/gameplay.png) | ![Boss](docs/screenshots/boss.png) |
| **Level-up upgrade picker** | **Mode 08 — poll result + active modifier chip** |
| ![Upgrade picker](docs/screenshots/upgrade.png) | ![Infinite mode](docs/screenshots/infinite.png) |
| **Room cleared — permanent perk unlocked** | **NG+ room clear — overclock rank up** |
| ![Room cleared](docs/screenshots/clear.png) | ![NG+ overclock rank up](docs/screenshots/overclock.png) |
| **Pause menu & quick controls** | |
| ![Pause menu](docs/screenshots/pause.png) | |

## Play Now

From source (requires Godot 4.8):

```powershell
godot --path .
```

Builds (generated from this project; `builds/` is git-ignored, so run the export commands below after cloning):

- **Web:** serve `builds/web/` over HTTP and open `index.html` (for example `python -m http.server 8080 --directory builds/web`). Or use `builds/0xtream_DungeonCorp_web.zip`.
- **Windows:** run `builds/windows/DungeonCorp.exe` (keep `DungeonCorp.pck` beside it). Or use `builds/0xtream_DungeonCorp_windows.zip`.

## Controls

| Action | Keyboard / Mouse | Gamepad |
|---|---|---|
| Move | `W A S D` or arrow keys | Left stick |
| Aim | Mouse cursor | Left stick / facing direction |
| Mop Combo (3 hits: swing, backhand, finisher) | Left mouse button | `RB` / `RT` |
| Bucket Combo (2 hits: bash, chained shockwave + shield) | Right mouse button | `LB` / `LT` |
| Mop Spin | `Q` | `X` |
| Bucket Slam | `E` | `Y` |
| Soap Dash | `Space` | `A` |
| Choose upgrade | `1`, `2`, `3` or click | Click |
| Pause | `Esc` / `P` | `Start` |

## How It Plays

### Campaign — The 7 Castle Rooms
Each room is a ten-minute shift.

1. **Shift & Chaos · 0:00 – 8:00** — Stand near cursed messes to scrub them. Reaching 100% before 8:00 unlocks **Spotless Advantage**: the room boss starts at 85% HP. Waves escalate over time. Every 60 seconds Live Chat opens a poll with three modifiers for 8 seconds while gameplay continues; the winning modifier applies immediately. Active modifiers appear as chips under the timer.
2. **Boss Overtime · 8:00 – 10:00** — Regular spawns halt, temporary chat hazards and prank modifiers are swept away, and chat is muted. The room boss enters. Defeat it before the clock reaches zero. At 50% HP (60% in NG+) the boss becomes **Enraged** (faster cooldowns, extra attack patterns).
3. **Clear rewards** — Clear the room to unlock the next one and earn a permanent perk that applies to later rooms and Mode 8.
4. **New Game+** — Defeat The Demon CEO on your highest unlocked tier to unlock the next loop. Each tier starts a fresh room track while keeping permanent perks; NG+ adds scaling enemies, starting chaos chips, faster boss enrage, and room-specific perk overclocks.

NG+ enemy and boss HP increase by 65% per tier, damage by 25%, and gold/XP by 20%. Clearing a room on a new NG+ tier awards overclock ranks for that room's perk (up to rank 5; each rank adds +50% of the perk's base bonus). Overclock ranks are surfaced in the UI: the room board shows an `OVERCLOCK n/5` row badge, the selected-shift status line (`OC RANK n/5`) and a hover tooltip with the scaled bonus; the room-clear card shows an **Overclock Rank Up** panel (new bonus, multiplier and previous value); the campaign ending shows total ranks. The main-menu tier selector is available after NG+1 is unlocked.

### Rooms & Bosses

| # | Room | Theme hazard | Boss & arena mechanic |
|---|---|---|---|
| 1 | The Courtyard | Mud puddles | **Sir Mud-a-Lot** — slam, charge, summon, **Mud-Wake Cross-Charge** (full-arena dash that paints a slowing mud trail) |
| 2 | The Great Hall | Grease slicks | **The Feast Beast** — charge, greasy rain, slam, summon; phase 2 **Grease-Trail Cross-Charge** |
| 3 | The Armory | Oil slicks | **Rustlord Clank** — charge, pull, radial, slam; phase 2 **Scrap Magnet Burst** (long yank that ends in a 16-projectile shrapnel ring) + oil-trail cross-charge |
| 4 | The Alchemy Lab | Acid pools | **Professor Boils** — rain, radial, summon, **Quadrant Acid Flasks** (bombs all four arena quadrants, hunting the player every third drop) |
| 5 | The Royal Library | Dust clouds | **The Arch-Lich of Late Fees** — radial bolts, summon, falling books, arcane lasers, **Shelf-Line Laser Grid** (2–3 horizontal + 4 vertical arena lanes) and **Edge Tomes** (cursed books summoned from arena corners/edges) |
| 6 | The Dungeon Cellar | Rat swarms | **Warden Bones** — chain pull, slam, **Edge Pack** (adds telegraphed at arena corners, mirrored when you stand on one), charge; phase 2 cross-charge + summon |
| 7 | The Throne Room | Gold lasers | **The Demon CEO** — **Executive Laser Grid**, anvil rain, summons, cross-charge, radial, slam; phase 2 **Quadrant Anvils** + Edge Summons + laser lanes |

**Arena-scale boss mechanics (v1.0):** every boss reads the expanded 40 × 23 playfield instead of fighting in a small circle. New telegraphed primitives in `ArenaBoss` — `cross_charge` (lane warning to the wall, 22 u/s dash, optional slow trail), `quad_rain` (flask coverage across all four arena quadrants), `edge_summon` (adds from arena-edge rings, mirrored away from the player), `magnet_burst` (arena-long pull into a shrapnel ring) and `laser_grid` (arena-wide safe corridors) — are mixed into each boss's phase-1 cycle or its `phase2_abilities` swap. The boss banner announces the room's arena mechanic (and the NG+ tier), and the autoplay bot reads warning lanes and boss hazards.

### Mode 08 — 0xTREAM Infinite
- Unlimited survival, open from the start.
- Chat votes every **45 seconds**.
- Chaos modifiers stack persistently (capped by `max_stacked_modifiers = 12` chaos stacks; buffs stack up to their own limits).
- Arena theme, props, music mood and ambient particles **shuffle every 60 seconds**.
- Local bests tracked for survival time, messes cleaned, peak viewers, and chaos stacks.

### Short Shift Preview
Every room can be previewed from the main menu for **3:00** (2:00 shift + 1:00 boss, polls every 30 seconds). For a fair no-perk showcase, preview monsters have 8% less HP, deal 14% less damage and grant 35% more XP, and Short Shift bosses are tuned for the expanded arena and the 60-second overtime (HP ×0.32 capped at 320, damage ×0.55; far-away bosses sprint to close the gap). Preview wins do not unlock rooms, grant perks, or alter save data.

### Moment-to-moment Systems
- **Manual mouse combos + three abilities:** Left-click chains a 3-hit Mop Combo (swing, backhand, wide heavy finisher) and right-click chains a 2-hit Bucket Combo (wide bash into a shockwave with a small shield), both aimed at the cursor with a ground aim marker. Mop Spin (radial damage, knockback, strong cleaning), Bucket Slam (bigger knockback, shield, cleaning), Soap Dash (two-chargeable dash with invulnerability frames, damage and cleaning along the path).
- **XP & upgrade cards:** XP gems level up the janitor and pause for a 1-of-3 card pick from 15 upgrades (6 mop, 5 bucket/dash, 4 utility), each with rarity colours and level caps.
- **Gold:** score currency with permanent-perk and chat modifiers that multiply it.
- **Live Chat simulation:** 35 fake chatters, dozens of reactive lines, live vote bars, winner callouts, ambient chatter, and event reactions (getting hit, low HP, clean streaks, boss phases, victory, defeat). No Twitch account or network connection is needed.
- **Room hazards:** slow puddles, acid damage zones, dust clouds, rat swarm spawns, telegraphed gold lasers — all shared through one hazard system.
- **Polish:** hit flashes, screen shake (toggleable), screen-edge damage vignette, floating critical damage numbers, banners/toasts, confetti, smooth HUD bars, animated portraits, full-screen victory epilogue.

### Chat Modifiers (17)

**Buffs:** 2x Mop Speed · Big Bonk · Wide Spin · Turbo Soap · Clean Freak · Thick Bucket · Overtime Pay · Healing Suds

**Chaos:** Sub-Train Swarm · Elite Reinforcements · Overdue Books · Floor is Lava! · Falling Anvils · Greased Floor · Dust Storm · Tax Audit · Double Trouble

### Permanent Perks (7)

Rubber Boots (+10% move speed) · Golden Spatula (+15% gold) · Rustproof Bucket (+15% max HP) · Stable Formula (+15% ability damage) · Speed Reader (+20% XP) · Night Vision (+20% pickup radius, +10% cleaning speed) · CEO Severance Package (+20% mop damage).

### Enemies (20 across 5 AI archetypes)

Five archetypes drive every enemy: **chaser**, **swarm**, **brute**, **charger** (telegraphed line dash), and **shooter** (keeps range, strafes, fires projectiles). Each room draws a themed weighted pool from 20 enemy definitions, including Mudlings, Moss/Acid/Oil/Gold Slimes, Castle Rats, Angry Drumsticks, Feast Guards, Saucy Servers, Haunted Armor, Spike Imps, Rust Knights, Boil Goblins, Cursed Books, Dust Wraiths, Skeletons, Bone Brutes, Imp Guards and Demon Casters. Elites glow gold, hit harder, and drop bonus loot.

## Project Layout

```text
res://
├── assets/
│   ├── audio/                 # 28 synthesized SFX + 4 music loops (WAV)
│   ├── fonts/                 # Lilita One, Nunito (+ OFL licenses)
│   ├── sprites/               # 20 enemy sprites + janitor + 7 boss illustrations
│   ├── textures/              # floors, walls, rugs, 14 props, messes, FX
│   └── ui/                    # icons, portrait, app icon, menu backdrop
├── docs/                      # content matrix, AI usage, prompt pack, QA & submission notes
├── resources/rooms/           # 7 campaign RoomConfig .tres + mode_08_infinite.tres
├── scenes/
│   ├── arena/dungeon_arena.tscn
│   ├── enemies/{enemy_base,boss_base}.tscn
│   ├── player/janitor.tscn
│   └── ui/{main_menu,live_chat_hud,victory_screen}.tscn
├── scripts/
│   ├── autoload/              # GameManager, AudioManager
│   ├── controllers/           # ArenaController, ChatDirector, ModifierManager
│   ├── data/game_data.gd      # enemies, bosses, modifiers, upgrades, perks catalogs
│   ├── entities/              # Janitor, ArenaEnemy, ArenaBoss
│   ├── fx/sprite_factory.gd   # billboards, shadows, ground quads
│   ├── resources/room_config.gd
│   └── ui/                    # main_menu, hud, victory_screen, widgets
├── tools/                     # generators, chroma-key pipeline, validators, smoke tests
├── export_presets.cfg
└── project.godot
```

### Architecture Notes

- **One scene, eight rooms.** `scenes/arena/dungeon_arena.tscn` is the only gameplay scene. `ArenaController` reads a `RoomConfig` and builds the 3D diorama, enemy pools, hazards, boss, chat configuration, HUD theme and music from data. `resources/rooms/*.tres` are generated by `tools/build_rooms.gd`.
- **`ArenaController`** owns the shift/boss state machine, scaling, wave budget, cleaning, telegraphs, hazards, beams, pickups, boss/mooks, upgrade rolls, camera shake, FX pooling, and debug hooks. It exposes a clean API to entities and the HUD.
- **`ChatDirector`** schedules 60s/45s polls, filters eligible modifiers, simulates votes and viewer growth, and feeds the chat. **`ModifierManager`** applies timers/stacks, recomputes stat modifiers, pulses persistent chaos in Mode 8, and sweeps prank effects when Boss Overtime starts.
- **2.5D rendering:** orthographic camera tilted ~50°, cel-shaded 3D character models (animated GLBs for the janitor, all 20 enemy definitions and all 7 bosses) over 3D floors/walls with real-time torch lighting, blob shadows, tiled procedural textures, and ambient particles. Every character also keeps its procedural 2D sprite/billboard as an automatic fallback; 16 3D FX/mess/hazard models are live through `SpriteFactory.fx_model()`. Renderer is GL Compatibility so the same project targets Windows and Web.
- **Expanded open arena (one larger playfield):** every room and Mode 08 share the same ~40 × 23 world-unit playable rectangle (7.8× the original 14.3 × 8.25 footprint, `ARENA_LINEAR_SCALE = 2.8`, centred on the old arena centre). A smooth follow camera at the same 13.8 orthographic zoom tracks the player with look-ahead and edge clamps; off-screen bosses and remaining dirt are flagged by HUD edge markers (no minimap). Walls use modular 2×2 bay atlases (`wall_atlas_<theme>.png`, legacy `wall_<theme>.png` as fallback) with pilasters, banners, torches lit by the nearest four lights, and floor props in the back bays. The floor adds an optional variation overlay, a tiled playable border strip kit, centre medallions (5 themes) or rugs (3 themes). All new textures are optional at runtime and resolve from `res://assets/textures/`; `--art-dir=<folder>` lets screenshots preview candidates before they are applied through the review loop.
- **Data-first content:** 20 enemies, 7 bosses, 17 modifiers, 15 upgrades, 7 perks and 8 room configs are driven by `scripts/data/game_data.gd` and `RoomConfig` resources. `tools/verify_data.gd` validates every reference and asset before tests.

## Tooling

All asset generators and tools are reproducible and require no external services.

```powershell
# Regenerate all shipped art (procedural Python + Pillow + NumPy)
python tools/generate_sprites.py      # janitor + 19 enemies + contact sheet
python tools/generate_bosses.py       # 7 boss illustrations + contact sheet
python tools/generate_world.py        # floors, walls, rugs, props, messes, FX
python tools/generate_arena_art.py --out art_src/work/arena_art_v1   # expanded-arena wall atlases, floor kit, medallions, rugs (candidates; review loop applies them)
python tools/generate_ui.py           # icons, portrait, app icon, fallback backdrop

# Synthesize every sound effect and music loop
python tools/generate_audio.py      # 28 SFX
python tools/generate_music.py      # 4 looping music beds (menu, shift, boss, infinite) -> assets/audio/

# Rebuild resources/rooms/*.tres from the room catalog
godot --headless --path . --script res://tools/build_rooms.gd

# Validate data + assets
godot --headless --path . --script res://tools/verify_data.gd

# Verify the expanded arena layout, follow camera, HUD edge markers and optional texture preview
godot --headless --path . --script res://tests/verify_arena_map.gd

# Verify NG+ progression, legacy save migration, overclock helpers and room-board overclock surfacing
godot --headless --path . --script res://tests/verify_ng_plus.gd

# Verify arena-scale boss mechanics (cross charge, quadrant rain, edge summon, magnet burst, laser grid)
godot --headless --path . --script res://tests/verify_boss_arena_depth.gd

# Automated headless bot tests (Short Shift rooms + Mode 8; add --campaign for full 10-min rooms)
python tools/run_smoke_tests.py
python tools/run_smoke_tests.py --campaign
```

### Gemini Green-Screen Pipeline

When you want to swap procedurally generated sprites for Gemini illustrations, the promised pipeline is ready in `tools/process_sprites.py`:

```powershell
# Single character: auto-samples the border key colour, flood-fills only border-connected green,
# despills edges, trims, resizes, and updates assets/sprites/manifest.json
python tools/process_sprites.py art_src/new_janitor.png assets/sprites --name janitor --max-side 512 --contact-sheet artifacts/new_janitor_sheet.png

# 2x2 sprite sheet
python tools/process_sprites.py art_src/rat_sheet.png assets/sprites --mode sheet --rows 2 --cols 2 --name rat --names rat_0,rat_1,rat_2,rat_3

# Separated characters in one image (gridless)
python tools/process_sprites.py art_src/lineup.png assets/sprites --mode components --name enemy --min-area 900
```

Why flood fill instead of a global green wipe: green slime, acid, leaves and potion glass are supposed to be green. Only pixels connected to the image border are removed; interior green stays. See `docs/GEMINI_PROMPTS.md` for ready-to-use prompts and art specs. Raw inputs belong in `art_src/` (ignored by Godot via `.gdignore`); processed outputs go in `assets/sprites/`.

### Exporting

```powershell
godot --headless --path . --import
godot --headless --path . --export-release "Web" builds/web/index.html
godot --headless --path . --export-release "Windows Desktop" builds/windows/DungeonCorp.exe
```

The Web preset uses the no-threads template, so no special COOP/COEP headers are required. Web and Windows presets exclude `tools/`, `docs/`, `artifacts/`, `tests/` and raw reference art.

### Debug & Automation Flags

Pass user flags after `--`, for example `godot --path . -- --room=room_03_armory --mode=short --bot`:

| Flag | Purpose |
|---|---|
| `--room=ID`, `--mode=campaign\|short\|infinite` | Start directly in a run |
| `--ng-plus=N` | Launch directly in NG+ tier N |
| `--bot` | Autoplay bot (kiting, cleaning, dodging lane telegraphs/boss hazards, ability usage, upgrade picks; seeds Live Chat deterministically for repeatable smoke runs) |
| `--seed=N` | Fixed RNG seed (with `--bot` also fixes Live Chat polls; default 0) |
| `--unlock-all`, `--no-save` | Unlock all rooms/perks; do not write profile.json |
| `--first-poll=SECONDS` | Override the first Live Chat poll delay |
| `--trace` | Print 5-second state traces (`[TRACE]`) |
| `--exit-on-end` | Print `[RESULT] ...` then quit when the run ends |
| `--time-scale=N` | Engine time scale |
| `--start-phase=boss` | Skip to Boss Overtime (debug/screenshots) |
| `--debug-levelup-at=S`, `--debug-autopick-upgrade` | Test upgrade overlay flow |
| `--debug-win-at=S`, `--debug-kill-player-at=S`, `--debug-end-at=S` | Force endings for screenshot/testing |
| `--screenshot=NAME`, `--shot-delay=S`, `--hide-hud` | Save viewport PNG to `artifacts/screens/` and exit |
| `--menu-modal=help\|settings\|credits`, `--selected-room=ID` | Open menu state directly |
| `--debug-pause-at=S` | Open the pause overlay at a game time |

Screenshot runs use `--resolution 1920x1080 --audio-driver Dummy` for deterministic captures.

## Save Data & Settings

- Profile stored at `user://profile.json` (JSON, versioned, merged over defaults).
- Tracks unlocked NG+ tiers with a separate room track and clear/best records per tier, shared permanent perks and overclock ranks, best Mode 8 stats, and settings. Legacy single-track profiles migrate to NG+0 without losing room or perk progress.
- Settings: Master / Music / SFX volume, Fullscreen, Screen Shake, Damage Numbers, plus a two-click "Erase all progress" control.
- Progress saves after room clears, Mode 8 runs, and settings changes.

## Credits & Licenses

- **Game design, code, procedural illustration, audio synthesis, UI & writing:** 0xTREAM (Farouk "0xChikovski" Shehab & Walid "Diesel" Shehab), created for Asmongold's AI Game Jam 2027.
- **Fonts:** [Lilita One](assets/fonts/OFL-LilitaOne.txt) and [Nunito](assets/fonts/OFL-Nunito.txt), both under the SIL Open Font License 1.1.
- **All sprites, textures, icons, sound effects and music are original and generated by the included Python scripts.** No third-party art, music, sound effects or code libraries are bundled.
- Full disclosure of AI-assisted tools and reusable assets is in [docs/AI_USAGE.md](docs/AI_USAGE.md).

## QA & Submission Docs

- [Content matrix](docs/CONTENT_MATRIX.md)
- [AI usage & disclosure](docs/AI_USAGE.md)
- [Gemini prompt pack](docs/GEMINI_PROMPTS.md)
- [Jam submission checklist](docs/SUBMISSION_CHECKLIST.md)

## Asset Overview & Review Tools

- **Asset overview (presentation link):** run `python tools/review_server.py --port 8770 --root art_src`, then open `http://127.0.0.1:8770/`. It serves the generated `art_src/asset_overview.html` — one card per asset, with a detail view (preview, description, signed work log, notes). The HTML also works offline.
- **Signed asset log rule:** every agent report goes into the asset's own log `art_src/logs/<asset path>.md` via `python tools/asset_log.py append --asset <path> --agent "<signature>" --summary "<line>" ...`. Never edit the overview directly. See [docs/ASSET_LOG_RULE.md](docs/ASSET_LOG_RULE.md) and [AGENTS.md](AGENTS.md).
- **Before/After review loop:** `tools/build_review.py` → approve or improve at `http://127.0.0.1:8770/reviews/<id>/` → `tools/apply_review.py` when approved. Review passes auto-append signed `proposal` / `applied` log entries. See [docs/REVIEW_WORKFLOW.md](docs/REVIEW_WORKFLOW.md).
- Rebuild the overview any time with `python tools/build_asset_overview.py` (reads `art_src/game_assets/` and `art_src/logs/`).
