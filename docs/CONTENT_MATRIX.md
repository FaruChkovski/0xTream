# Content Matrix

Single source of truth for what is implemented in the build. Everything below exists in `scripts/data/game_data.gd`, `resources/rooms/*.tres`, and `assets/`.

## 1. Rooms & Campaign

| # | RoomConfig | Floor / Wall / Rug | Hazard | Enemy pool (weight) | Boss | Boss HP | HP / DMG / Spawn scale | Perk reward |
|---|---|---|---|---|---|---|---|---|
| 1 | `room_01_courtyard` — The Courtyard | courtyard / courtyard / — | Mud puddles (slow 0.58) every ~6.5s | Mudling 3, Moss Slime 3, Rat 1.4 | Sir Mud-a-Lot | 1300 | 1.00 / 1.00 / 1.00 | Rubber Boots |
| 2 | `room_02_great_hall` — The Great Hall | great_hall / great_hall / great_hall | Grease slicks (slow 0.58) every ~6.2s | Food Scrap 3, Rat 2, Sauce Slinger 2, Feast Guard 1.2 | The Feast Beast | 1700 | 1.10 / 1.04 / 1.06 | Golden Spatula |
| 3 | `room_03_armory` — The Armory | armory / armory / — | Oil slicks (slow 0.58) every ~5.8s | Haunted Armor 3, Oil Blob 2.5, Spike Imp 2.2, Rust Knight 1.2 | Rustlord Clank | 2100 | 1.20 / 1.08 / 1.12 | Rustproof Bucket |
| 4 | `room_04_alchemy_lab` — The Alchemy Lab | alchemy_lab / alchemy_lab / — | Acid pools (4.2–5.7 DPS) every ~5.4s | Acid Slime 3, Oil Blob 2, Boil Goblin 2, Dust Wraith 1.2 | Professor Boils | 2400 | 1.30 / 1.12 / 1.18 | Stable Formula |
| 5 | `room_05_royal_library` — The Royal Library | royal_library / royal_library (bookshelves) / — | Dust clouds (slow 0.64) every ~5.8s | Cursed Book 3, Dust Wraith 3, Skeleton 1.5 | The Arch-Lich of Late Fees | 2700 | 1.40 / 1.16 / 1.24 | Speed Reader |
| 6 | `room_06_dungeon_cellar` — The Dungeon Cellar | dungeon_cellar / dungeon_cellar / — | Rat swarms (2–3 extra rats) every ~6.8s | Rat 3, Skeleton 2.5, Crypt Skeleton 1.5, Bone Brute 1.4 | Warden Bones | 3000 | 1.46 / 1.18 / 1.28 | Night Vision |
| 7 | `room_07_throne_room` — The Throne Room | throne_room / throne_room / throne_room | Gold lasers (telegraphed sweep + cross in late shift) every ~9.0s | Imp Guard 3, Demon Caster 2, Gold Slime 2.5, Skeleton 1.5 | The Demon CEO | 3600 | 1.50 / 1.22 / 1.28 | CEO Severance Package |
| 8 | `mode_08_infinite` — 0xTREAM Infinite | Rotates every 60s through infinite → courtyard → great_hall → armory → alchemy_lab → royal_library → dungeon_cellar → throne_room | Inherited from active theme | Mixed 13-enemy pool, then themed pools per arena | None (endless) | — | Time scaling: HP +24%/75s, damage +11%/120s, speed up to +24% | — |

**Shared per-room values:** shift 480s, boss overtime 120s, poll interval 60s, poll duration 8s, poll counts 7 (at 1:00 … 7:00), Base viewers 1.4k → 8.2k. Short Shift: shift 120s, boss 60s, poll interval 30s, poll duration 6s, preview monsters have ×0.92 HP, ×0.86 damage and grant ×1.35 XP, and bosses are scaled to fit the 60s overtime in the expanded arena (HP ×0.32 with a 320 HP cap, damage ×0.55; far-away bosses sprint to close the gap). Mode 8: poll interval 45s, poll start 7s, max chaos stacks 12, arena shuffle 60s. Every room and Mode 08 share the same expanded open arena (40.04 x 23.1 world units, 7.8x the original footprint) with a smooth follow camera and HUD edge markers for off-screen bosses and dirt.

**Spotless Advantage:** 100% dirt cleaned before Boss Overtime → boss starts at 85% HP, visible on banner and clear summary.
**Boss Overtime transition:** wave spawning halts, active chat polls stop, all non-buff chat modifiers are removed, ambient/chat telegraphs, hazards, beams, projectiles and regular enemies are cleared; boss enters with 1.1s intro. At 50% HP: phase 2 (damage ×1.15, faster ability cooldown `phase2_cd_mult`, visual aura). Defeat boss before the 120s overtime clock or the shift fails.

## 2. Bosses & Abilities

Shared ability implementations in `ArenaBoss`: `slam` (telegraph circle + damage + persistent room hazard pool), `charge` (telegraphed short dash), `radial` (ring of projectiles), `summon` (boss adds, cap 9), `rain` (staggered falling hazard circles: grease / acid pools / anvils), `laser` (local lines around the player: 2 beams phase 1, 3 horizontal + 2 vertical phase 2), `pull` (pulls player toward boss).

**Arena-scale abilities (v1.0, Boss & Arena Depth):**
- `cross_charge` — lane warning to the arena wall, then a 22 u/s full-arena dash (hit 16 dmg, ends in a ring shock at the wall). Bosses with `charge_trail` (`mud` / `grease` / `oil`) leave slowing trail hazards every 0.17 s (radius 1.55, 4.2 s, slow 0.58 / 0.62).
- `quad_rain` — staggered flask/anvil rain across all four arena quadrants; every third drop hunts the player. Phase 1: 8 drops, phase 2: 12 drops, 0.15 s interval; reuses the boss's `rain_effect` (acid pools / anvils).
- `edge_summon` — telegraphed summon rings on the arena corners (phase 1: up to 4) plus two mid-edge points (phase 2: up to 6); near-player corners are mirrored across the arena, then boss adds spawn from the pool.
- `magnet_burst` — 0.7 s lane tell, 0.95 s pull at 4.2 u/s (15 dmg on contact), then a 12-projectile shrapnel ring (16 in phase 2, 8 dmg each).
- `laser_grid` — full-width horizontal lanes (2 in phase 1, 3 in phase 2) + 4 vertical lanes with wide safe corridors; 0.95 s telegraph, 0.55 s active, 18 dmg.

Each boss defines `arena_mechanic` (announced in the boss banner), a base cycle and a `phase2_abilities` cycle that replaces it at phase 2 (50% HP, 60% in NG+). `verify_data.gd` checks every ability name and that each boss owns at least one arena-scale ability.

| Boss | HP | Speed | Contact | Ability CD | Phase 1 cycle | Phase 2 cycle | Summons | Rain effect | Arena mechanic |
|---|---|---|---|---|---|---|---|---|---|
| Sir Mud-a-Lot | 1300 | 1.35 | 14 | 1.90s | slam, charge, summon, cross_charge | slam, cross_charge, summon, charge | Moss Slime, Mudling | grease | Mud-Wake Cross-Charge (mud trail) |
| The Feast Beast | 1700 | 1.45 | 15 | 1.80s | charge, rain, slam, summon | cross_charge, rain, slam, summon, charge | Food Scrap, Rat | grease slicks | Grease-Trail Banquet Run |
| Rustlord Clank | 2100 | 1.15 | 18 | 1.85s | charge, pull, radial, slam | magnet_burst, cross_charge, radial, slam | Haunted Armor, Spike Imp | — | Scrap Magnet Burst (oil trail) |
| Professor Boils | 2400 | 1.30 | 14 | 1.70s | rain, radial, summon, quad_rain | quad_rain, radial, summon, rain | Acid Slime, Oil Blob | acid pools | Quadrant Acid Flasks |
| Arch-Lich of Late Fees | 2700 | 1.25 | 13 | 1.70s | radial, summon, rain, laser_grid, edge_summon | laser_grid, edge_summon, radial, rain, laser | Cursed Book, Dust Wraith | falling anvils | Shelf-Line Laser Grid + Edge Tomes |
| Warden Bones | 3000 | 1.35 | 19 | 1.80s | pull, slam, edge_summon, charge | pull, slam, edge_summon, cross_charge, summon | Skeleton, Crypt Skeleton | — | Edge Pack + Chain Yank |
| The Demon CEO | 3600 | 1.45 | 18 | 1.55s | laser_grid, rain, summon, cross_charge, radial, slam | laser_grid, quad_rain, edge_summon, cross_charge, radial, laser | Imp Guard, Demon Caster, Gold Slime | falling anvils | Executive Laser Grid + Quadrant Anvils |

## 3. Enemies

Five archetypes in `scripts/entities/enemy.gd`:

- **chaser** — approaches via a loose ring slot, contact damage with 0.86s per-enemy cooldown.
- **swarm** — fast, fragile melee units; larger bob amplitude and spawn ring spread.
- **brute** — slow, tanky, high knockback resistance.
- **charger** — chases, then telegraphs a 0.72s line and dashes 12.5 m/s; rest and cooldown afterwards.
- **shooter** — maintains ~4.9m range, strafes, fires a hostile projectile every 2.1–2.9s.

Flat rebalance (NG+0 Room 1 baseline): the player has 18 HP and 1 mop damage; enemies use 2–3 HP swarm/chaser, 5–8 HP brute/charger, 1 damage per hit, and room HP/damage/spawn scales multiply from there.

| Enemy | Archetype | HP | Speed | Damage | Radius | XP | Gold | Height | Visual notes |
|---|---|---|---|---|---|---|---|---|---|
| Mudling | chaser | 3 | 1.9 | 1 | 0.62 | 1 | 1 | 1.35 | Mud blob with rocks & grass; appears in Courtyard |
| Moss Slime | swarm | 2 | 2.7 | 1 | 0.50 | 1 | 1 | 1.12 | Green slime with leaf |
| Castle Rat | swarm | 2.5 | 3.1 | 1 | 0.45 | 1 | 1 | 0.85 | Gray rat |
| Angry Drumstick | swarm | 3 | 2.8 | 1 | 0.50 | 1 | 1 | 1.05 | Winged roast scrap |
| Feast Guard | brute | 8 | 1.15 | 2 | 0.90 | 3 | 2 | 1.85 | Armored glutton with fork |
| Saucy Server | shooter | 7 | 1.6 | 2 | 0.62 | 3 | 2 | 1.50 | Goblin tinted red, fires sauce orbs |
| Haunted Armor | chaser | 8 | 2.0 | 3 | 0.62 | 3 | 2 | 1.50 | Floating armor scrap with sword |
| Oil Blob | swarm | 2 | 2.5 | 1 | 0.50 | 1 | 1 | 1.00 | Dark blob with cyan shine |
| Spike Imp | charger | 8 | 1.8 | 2 | 0.60 | 3 | 2 | 1.35 | Orange mechanic imp |
| Rust Knight | brute | 12 | 1.1 | 4 | 0.95 | 5 | 3 | 1.95 | Rusted armor with axe |
| Acid Slime | swarm | 4 | 2.6 | 2 | 0.52 | 2 | 1 | 1.05 | Bright green bubbling slime |
| Boil Goblin | shooter | 8 | 1.6 | 3 | 0.62 | 4 | 2 | 1.50 | Goblin chemist with flask |
| Cursed Book | shooter | 8 | 1.7 | 3 | 0.62 | 4 | 2 | 1.25 | Floating fanged book |
| Dust Wraith | chaser | 8 | 2.2 | 3 | 0.62 | 3 | 2 | 1.55 | Hooded ghost with overdue slip |
| Skeleton | chaser | 6 | 2.1 | 3 | 0.58 | 3 | 2 | 1.55 | Sword skeleton |
| Crypt Skeleton | chaser | 8 | 2.2 | 4 | 0.58 | 4 | 2 | 1.55 | Bonus copy used in Cellar pool (shared silhouette palette) |
| Bone Brute | brute | 15 | 1.05 | 5 | 0.95 | 6 | 3 | 2.05 | Giant skeleton with bone club |
| Imp Guard | chaser | 6 | 2.35 | 3 | 0.58 | 3 | 2 | 1.45 | Red imp with pitchfork |
| Demon Caster | shooter | 8 | 1.65 | 3 | 0.62 | 4 | 2 | 1.50 | Suited demon with briefcase |
| Gold Slime | swarm | 4 | 2.8 | 2 | 0.50 | 2 | 2 | 1.05 | Crowned gold slime |

**Elites:** 2.25× HP, 1.35× damage, 3× XP/gold, +18% size, gold aura; up to 6 alive; elite chance scales from 3.5% to 10% after 32% shift progress. Later rooms and NG+ tiers grant more XP/gold (`xp = 1 + 0.8 × (hp_scale − 1)`, `gold = 1 + 0.35 × (hp_scale − 1)`, both ×(1 + 0.20 × NG+ tier)).

## 4. Live Chat Modifiers

17 modifiers (`GameData.MODIFIERS`). In Campaign/Short Shift timed buffs last their duration and can stack up to 2×; chaos picks cannot repeat while active. In Mode 8 every pick is permanent, stacks up to its limit, and hazard modifiers pulse periodically (`pulse` column).

| ID | Title | Category | Effect | Max stacks | Duration / Pulse |
|---|---|---|---|---|---|
| `mop_frenzy` | 2x Mop Speed | buff | Attack speed ×(1 + 1×stacks) | 2 | 35s / — |
| `big_bonk` | Big Bonk | buff | Mop damage ×(1 + 0.4×stacks) | 2 | 35s / — |
| `wide_spin` | Wide Spin | buff | Spin radius ×(1 + 0.5×stacks); cooldown ×max(0.35, 1−0.2×stacks) | 2 | 35s / — |
| `turbo_soap` | Turbo Soap | buff | Dash cooldown ×max(0.25, 1−0.4×stacks); refills charges | 2 | 30s / — |
| `clean_freak` | Clean Freak | buff | Cleaning speed ×(1 + 0.8×stacks); radius ×(1 + 0.4×stacks) | 2 | 35s / — |
| `thick_bucket` | Thick Bucket | buff | +25×power shield; Slam shield ×(1 + 0.3×stacks) | 2 | 35s / — |
| `gold_rush` | Overtime Pay | buff | Gold ×(1 + 0.5×stacks) | 2 | 35s / — |
| `healing_suds` | Healing Suds | buff | Heal 20% max HP; regen +1.5×stacks HP/s | 2 | 20s / — |
| `rat_swarm` | Sub-Train Swarm | summon | Spawn rats around player; Mode 8 +12% spawn rate per stack | 4 | 8s / 9.0s |
| `elite_rush` | Elite Reinforcements | summon | Spawn elite room monsters; Mode 8 +8% spawn rate per stack | 3 | 8s / 14.0s |
| `cursed_books` | Overdue Books | summon | Spawn Cursed Books with 2.2× XP; Mode 8 +10% XP per stack | 3 | 8s / 12.0s |
| `floor_lava` | Floor is Lava! | prank | Telegraphed lava vents → burning zones; 1.05 popularity bias | 3 | 16s / 8.0s |
| `falling_anvils` | Falling Anvils | prank | Telegraphed anvil strikes | 3 | 16s / 7.5s |
| `greased_floor` | Greased Floor | prank | Slow grease zones; player traction 0.62 / 0.46 | 2 | 25s / 10.0s |
| `dust_storm` | Dust Storm | prank | Slow dust clouds | 2 | 25s / 11.0s |
| `tax_audit` | Tax Audit | prank | −10% gold; enemies drop 2× XP | 2 | 25s / — |
| `double_trouble` | Double Trouble | prank | Spawn rate ×(1 + 1×stacks) | 2 | 20s / — |

Poll composition: 3 offers, 50/50 between 2 buffs + 1 chaos or 1 buff + 2 chaos, weighted picks, filtered for max stacks/infinite chaos cap. Simulated votes use appeal weights + category bias + live random voting ticks. Chaos cap in Mode 8: total stacks of non-buff modifiers capped at 12; at cap, only buffs continue to be offered.

## 5. Upgrades (15)

| ID | Title | Effect | Max | Rarity |
|---|---|---|---|---|
| `mop_damage` | Heavy Mop | Mop damage +1 per level (max +6) | 6 | Common |
| `mop_speed` | Quick Wrists | Attack speed +12% | 5 | Common |
| `mop_reach` | Long Handle | Mop range +15% | 4 | Common |
| `spin_size` | Wide Spin | Spin size & damage +1 per level (max +4) | 4 | Rare |
| `spin_cd` | Swirl Practice | Spin cooldown −12% | 4 | Common |
| `slam_power` | Heavy Bucket | Slam damage +1 per level (max +4), shield +2 per level | 4 | Common |
| `slam_cd` | Bucket Reflex | Slam cooldown −12% | 4 | Common |
| `dash_charge` | Extra Suds | +1 Soap Dash charge | 2 | Epic |
| `dash_cd` | Slippery When Clean | Dash recharge −14% | 4 | Common |
| `move_speed` | Fresh Socks | Move speed +8% | 4 | Common |
| `max_hp` | Union Health Plan | Max HP +3 per level (max +15), heal +3 per level | 5 | Common |
| `clean_speed` | Elbow Grease | Clean speed +20%, scrub radius +10% | 4 | Common |
| `pickup` | Magnet Mop | Pickup radius +25% | 3 | Rare |
| `armor` | Thick Apron | Damage taken −8% | 4 | Rare |
| `luck` | Lucky Bucket | XP +12%, gold +10% | 3 | Rare |

Level-up pauses the game and presents 3 weighted eligible cards (with fallback skip if none). Pending level-ups chain without unpausing. Bot runs resolve cards immediately.

## 6. Permanent Perks (7)

Overclock: clearing a room on a new NG+ tier awards +1 rank for that room's perk (max rank 5). Each rank adds +50% of the base bonus: `effective = base × (1 + 0.5 × rank)`. Ranks are surfaced on the menu room board (badge + status + tooltip with scaled bonus), on the room-clear card (Overclock Rank Up panel with new bonus, multiplier and previous value) and on the campaign ending (total ranks / 35).

| Room | Perk | ID | Base effect | Rank 5 (max overclock) |
|---|---|---|---|---|
| Courtyard | Rubber Boots | `rubber_boots` | +10% move speed | +35% move speed |
| Great Hall | Golden Spatula | `golden_spatula` | +15% gold | +52.5% gold |
| Armory | Rustproof Bucket | `rustproof_bucket` | +15% max HP | +52.5% max HP |
| Alchemy Lab | Stable Formula | `stable_formula` | +15% Mop Spin & Bucket Slam damage | +52.5% ability damage |
| Royal Library | Speed Reader | `speed_reader` | +20% XP | +70% XP |
| Dungeon Cellar | Night Vision | `night_vision` | +20% pickup radius, +10% cleaning speed | +70% pickup radius, +35% cleaning speed |
| Throne Room | CEO Severance Package | `ceo_severance` | +20% mop damage | +70% mop damage |

## 7. Audio (32 files, all synthesized)

- **Music loops:** `menu_theme` (46.8s, 82 BPM, D minor — smoky psychedelic dark soul), `shift_loop` (40.0s, 96 BPM, swung trip-hop), `boss_loop` (43.6s, 132 BPM, progressive psytrance), `infinite_loop` (36.9s, 104 BPM, hypnotic modal groove) — all circular loops rendered by `tools/generate_music.py`.
- **SFX:** swing, hit, hurt, dash, spin, slam, clean, coin, xp, levelup, upgrade, vote_open, vote_close, boss_roar, boss_hit, boss_die, victory, defeat, warn, click, ui_open, hazard, death, spawn, explosion, shield, heal, sizzle.

## 8. Art Inventory

- **Characters (3D, all live):** animated cel-shaded GLBs in `assets/models/characters/` take over from the 2D sprite whenever the file exists (`enemy.gd` / `boss.gd` fall back to the Sprite3D billboard otherwise). Live: janitor + all 20 enemy definitions (15 dedicated GLBs + `boil_goblin.glb` reused by `sauce_slinger` with tint) + all 7 boss GLBs (`boss_mud`, `boss_feast`, `boss_clank`, `boss_boils`, `boss_lich`, `boss_bones`, `boss_ceo`). Each GLB is one skinned mesh (weapon split optional) with `Idle/Move/Attack/Hit` clips (+ `Intro/Windup/Charge/Summon` for bosses), ≤ 6k tris / ≤ 6 materials for regular mobs and ≤ 15k tris / ≤ 10 materials for bosses, ink outline shell, flat emission palette.
- **Characters (2D fallback):** janitor + 20 enemy sprite definitions (19 unique sprite files, one palette variant reuses Boil Goblin via tint).
- **Bosses (2D fallback):** 7 unique 640px illustrations.
- **FX (3D, all live):** 16 animated GLBs in `assets/models/fx/<name>.glb` (`fx_spark`, `fx_slash`, `fx_ring`, `fx_bubble`, `fx_telegraph`, `fx_flame`, `fx_dust`, `hazard_lava`, `hazard_dust`, `mess_mud`, `mess_grease`, `mess_acid`, `mess_oil`, `mess_gold`, `mess_slime`, `mess_ink`), one merged loop/swing clip each. `SpriteFactory.has_fx_model()` / `fx_model()` + `arena_controller.gd` use the GLB when present and keep the 2D billboards/textures as fallback. `fx_glow` and `fx_shadow` stay 2D (light and blob shadow).
- **World:** 8 floor textures, 8 wall textures (including bookshelf wall), 8 modular wall atlases (`wall_atlas_<theme>.png`, 2×2 bay grid), floor variation overlay, border strip/corner kit, 5 floor medallions, 3 rugs, 14 refreshed prop billboards (torch, pillar, table, weapons rack, gold pile + stack), 7 mess puddles, 2 extra hazard textures (lava, dust), 9 FX textures (2D fallbacks / particle textures).
- **UI:** 21 refreshed icons, janitor portrait, app icon (PNG + ICO), refreshed main menu backdrop.
- Raw inputs use `art_src/` (Godot-ignored). Procedural generator contact sheets live in `artifacts/` during development.

## 9. Verification Status

See the latest `python tools/run_smoke_tests.py` output and `docs/SUBMISSION_CHECKLIST.md`. Last verified (v1.0 "Full 3D Castle" update):

- `verify_data.gd`: **OK** — 8 rooms, 20 enemies, 7 bosses, 17 modifiers, 15 upgrades, 7 perks, all audio/font/scene references, every boss has a valid `arena_mechanic` + `phase2_abilities` + at least one arena-scale ability.
- Static/unit verifications: `verify_arena_map.gd` **OK** (101 checks); `verify_ng_plus.gd` **OK** (legacy migration, tier unlocks, overclock rank cap, bonus helpers, room-board badge/tooltip); `verify_boss_arena_depth.gd` **OK** (147 checks, 0 errors: catalog, 7-boss phase-2 swaps, cross_charge lane/trail/wall travel, quad_rain quadrant coverage, edge_summon mirroring, magnet_burst yank + shrapnel, laser_grid lanes); `verify_character_models.gd` **OK** (383 checks, 0 failed, all 22 enemy/boss GLBs + janitor); `verify_fx_models.gd` **OK** (16/16 installed and passed); `verify_janitor_model_scene.gd` **OK**.
- Review queue: **101/101 pending candidates applied** through the approval loop (0 pending remain; 168 total reviews logged), including 22 enemy/boss GLBs, 16 FX GLBs, 8 wall atlases, floor kit + 5 medallions + 3 rugs, 4 new music loops, 21 icons, props, app icon/portrait/menu backdrop.
- Short Shift bot smoke (`python tools/run_smoke_tests.py`, deterministic bot seeds): **9/9 PASS** — verify + all 7 Short Shift rooms cleared (129.1 s – 157.4 s each, 0 script errors; Room 1 138.0 s, Room 2 134.1 s) + Mode 8 200 s simulated with 3 stacked modifiers.
- Campaign bot run with all perks (headless, fixed 60 fps): **7/7 rooms cleared** — Room 1 507.2 s, Room 2 515.1 s, Room 3 516.1 s, Room 4 533.6 s, Room 5 533.5 s, Room 6 544.1 s, Room 7 558.5 s; 0 script errors.
- NG+1 campaign bot run (Room 1, all perks): **VICTORY** at 527.2 s (level 73, 0 script errors); the clear card showed the NG+1 Overclock Rank 1/5 panel (`docs/screenshots/overclock.png`).
- Screenshots refreshed (8 × 1886×1061): menu, gameplay, boss, upgrade, infinite, clear, overclock, pause in `docs/screenshots/`.
- Web export rebuilt: `builds/web/index.html` + `index.wasm` 32.0 MB + `index.pck` 30.6 MB; zip `builds/0xtream_DungeonCorp_web.zip` 38.2 MB.
- Windows x64 export rebuilt: `builds/windows/DungeonCorp.exe` 104.5 MB + `DungeonCorp.pck` 30.6 MB; zip `builds/0xtream_DungeonCorp_windows.zip` 64.6 MB. Packaged `DungeonCorp.exe` launched headless from its exported PCK, booted Room 3, activated the 3D janitor model and exited with 0 script errors.
- Balance tuning (v1.0): flat-damage model; Short Shift previews tuned for reliability (bosses ×0.32 HP capped at 320, ×0.55 damage; preview monsters ×0.92 HP / ×0.86 damage / ×1.35 XP); bot targets bosses in reach, avoids lane telegraphs and takes less add-repel pressure during Boss Overtime; deterministic bot chat seeds.
