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

**Shared per-room values:** shift 480s, boss overtime 120s, poll interval 60s, poll duration 8s, poll counts 7 (at 1:00 … 7:00), Base viewers 1.4k → 8.2k. Short Shift: shift 120s, boss 60s, poll interval 30s, poll duration 6s, preview monsters have ×0.92 HP and ×0.86 damage, and bosses are scaled to fit the 60s overtime in the expanded arena (HP ×0.45 with a 560 HP cap, damage ×0.8; far-away bosses sprint to close the gap). Mode 8: poll interval 45s, poll start 7s, max chaos stacks 12, arena shuffle 60s. Every room and Mode 08 share the same expanded open arena (40.04 x 23.1 world units, 7.8x the original footprint) with a smooth follow camera and HUD edge markers for off-screen bosses and dirt.

**Spotless Advantage:** 100% dirt cleaned before Boss Overtime → boss starts at 85% HP, visible on banner and clear summary.
**Boss Overtime transition:** wave spawning halts, active chat polls stop, all non-buff chat modifiers are removed, ambient/chat telegraphs, hazards, beams, projectiles and regular enemies are cleared; boss enters with 1.1s intro. At 50% HP: phase 2 (damage ×1.15, faster ability cooldown `phase2_cd_mult`, visual aura). Defeat boss before the 120s overtime clock or the shift fails.

## 2. Bosses & Abilities

Shared ability implementations in `ArenaBoss`: `slam` (telegraph circle + damage + persistent room hazard pool), `charge` (telegraphed long dash), `radial` (ring of projectiles), `summon` (boss adds, cap 9), `rain` (staggered falling hazard circles: grease / acid pools / anvils), `laser` (2 beams phase 1, 3 horizontal + 2 vertical phase 2), `pull` (pulls player toward boss).

| Boss | HP | Speed | Contact | Ability CD | Ability cycle | Summons | Rain effect |
|---|---|---|---|---|---|---|---|
| Sir Mud-a-Lot | 1300 | 1.35 | 14 | 1.90s | slam, charge, summon, slam | Moss Slime, Mudling | grease (unused) |
| The Feast Beast | 1700 | 1.45 | 15 | 1.80s | charge, rain, slam, summon | Food Scrap, Rat | grease slicks |
| Rustlord Clank | 2100 | 1.15 | 18 | 1.85s | charge, pull, radial, slam | Haunted Armor, Spike Imp | — |
| Professor Boils | 2400 | 1.30 | 14 | 1.70s | rain, radial, summon, slam | Acid Slime, Oil Blob | acid pools |
| Arch-Lich of Late Fees | 2700 | 1.25 | 13 | 1.70s | radial, summon, rain, laser | Cursed Book, Dust Wraith | falling anvils |
| Warden Bones | 3000 | 1.35 | 19 | 1.80s | pull, slam, summon, charge | Skeleton, Crypt Skeleton | — |
| The Demon CEO | 3600 | 1.45 | 18 | 1.55s | laser, rain, summon, charge, radial, laser, slam | Imp Guard, Demon Caster, Gold Slime | falling anvils |

## 3. Enemies

Five archetypes in `scripts/entities/enemy.gd`:

- **chaser** — approaches via a loose ring slot, contact damage with 0.86s per-enemy cooldown.
- **swarm** — fast, fragile melee units; larger bob amplitude and spawn ring spread.
- **brute** — slow, tanky, high knockback resistance.
- **charger** — chases, then telegraphs a 0.72s line and dashes 12.5 m/s; rest and cooldown afterwards.
- **shooter** — maintains ~4.9m range, strafes, fires a hostile projectile every 2.1–2.9s.

| Enemy | Archetype | HP | Speed | Damage | Radius | XP | Gold | Height | Visual notes |
|---|---|---|---|---|---|---|---|---|---|
| Mudling | chaser | 34 | 1.9 | 8 | 0.62 | 3 | 2 | 1.35 | Mud blob with rocks & grass; appears in Courtyard |
| Moss Slime | swarm | 16 | 2.7 | 5 | 0.50 | 2 | 1 | 1.12 | Green slime with leaf |
| Castle Rat | swarm | 15 | 3.1 | 4 | 0.45 | 2 | 1 | 0.85 | Gray rat |
| Angry Drumstick | swarm | 22 | 2.8 | 6 | 0.50 | 3 | 2 | 1.05 | Winged roast scrap |
| Feast Guard | brute | 115 | 1.15 | 15 | 0.90 | 9 | 5 | 1.85 | Armored glutton with fork |
| Saucy Server | shooter | 52 | 1.6 | 7 | 0.62 | 6 | 3 | 1.50 | Goblin tinted red, fires sauce orbs |
| Haunted Armor | chaser | 48 | 2.0 | 9 | 0.62 | 5 | 2 | 1.50 | Floating armor scrap with sword |
| Oil Blob | swarm | 20 | 2.5 | 5 | 0.50 | 2 | 1 | 1.00 | Dark blob with cyan shine |
| Spike Imp | charger | 58 | 1.8 | 11 | 0.60 | 6 | 3 | 1.35 | Orange mechanic imp |
| Rust Knight | brute | 130 | 1.1 | 16 | 0.95 | 10 | 6 | 1.95 | Rusted armor with axe |
| Acid Slime | swarm | 26 | 2.6 | 6 | 0.52 | 3 | 1 | 1.05 | Bright green bubbling slime |
| Boil Goblin | shooter | 56 | 1.6 | 8 | 0.62 | 7 | 3 | 1.50 | Goblin chemist with flask |
| Cursed Book | shooter | 48 | 1.7 | 8 | 0.62 | 6 | 3 | 1.25 | Floating fanged book |
| Dust Wraith | chaser | 46 | 2.2 | 9 | 0.62 | 5 | 2 | 1.55 | Hooded ghost with overdue slip |
| Skeleton | chaser | 40 | 2.1 | 8 | 0.58 | 4 | 2 | 1.55 | Sword skeleton |
| Crypt Skeleton | chaser | 48 | 2.2 | 9 | 0.58 | 5 | 2 | 1.55 | Bonus copy used in Cellar pool (shared silhouette palette) |
| Bone Brute | brute | 125 | 1.05 | 16 | 0.95 | 10 | 5 | 2.05 | Giant skeleton with bone club |
| Imp Guard | chaser | 44 | 2.35 | 9 | 0.58 | 5 | 2 | 1.45 | Red imp with pitchfork |
| Demon Caster | shooter | 60 | 1.65 | 9 | 0.62 | 7 | 4 | 1.50 | Suited demon with briefcase |
| Gold Slime | swarm | 30 | 2.8 | 6 | 0.50 | 4 | 6 | 1.05 | Crowned gold slime |

**Elites:** 2.25× HP, 1.35× damage, 3× XP/gold, +18% size, gold aura; up to 6 alive; elite chance scales from 3.5% to 10% after 32% shift progress. Additional perk: later rooms grant more XP/gold (`xp = 1 + 0.8 × (hp_scale − 1)`).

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
| `mop_damage` | Heavy Mop | Mop damage +20% | 6 | Common |
| `mop_speed` | Quick Wrists | Attack speed +12% | 5 | Common |
| `mop_reach` | Long Handle | Mop range +15% | 4 | Common |
| `spin_size` | Wide Spin | Spin size & damage +16% | 4 | Rare |
| `spin_cd` | Swirl Practice | Spin cooldown −12% | 4 | Common |
| `slam_power` | Heavy Bucket | Slam damage +22%, shield +8 | 4 | Common |
| `slam_cd` | Bucket Reflex | Slam cooldown −12% | 4 | Common |
| `dash_charge` | Extra Suds | +1 Soap Dash charge | 2 | Epic |
| `dash_cd` | Slippery When Clean | Dash recharge −14% | 4 | Common |
| `move_speed` | Fresh Socks | Move speed +8% | 4 | Common |
| `max_hp` | Union Health Plan | Max HP +20, heal 20 | 5 | Common |
| `clean_speed` | Elbow Grease | Clean speed +20%, scrub radius +10% | 4 | Common |
| `pickup` | Magnet Mop | Pickup radius +25% | 3 | Rare |
| `armor` | Thick Apron | Damage taken −8% | 4 | Rare |
| `luck` | Lucky Bucket | XP +12%, gold +10% | 3 | Rare |

Level-up pauses the game and presents 3 weighted eligible cards (with fallback skip if none). Pending level-ups chain without unpausing. Bot runs resolve cards immediately.

## 6. Permanent Perks (7)

| Room | Perk | ID | Effect |
|---|---|---|---|
| Courtyard | Rubber Boots | `rubber_boots` | +10% move speed |
| Great Hall | Golden Spatula | `golden_spatula` | +15% gold |
| Armory | Rustproof Bucket | `rustproof_bucket` | +15% max HP |
| Alchemy Lab | Stable Formula | `stable_formula` | +15% Mop Spin & Bucket Slam damage |
| Royal Library | Speed Reader | `speed_reader` | +20% XP |
| Dungeon Cellar | Night Vision | `night_vision` | +20% pickup radius, +10% cleaning speed |
| Throne Room | CEO Severance Package | `ceo_severance` | +20% mop damage |

## 7. Audio (32 files, all synthesized)

- **Music loops:** `menu_theme` (22.9s, 84 BPM), `shift_loop` (36.9s, 104 BPM), `boss_loop` (28.2s, 136 BPM), `infinite_loop` (32.5s, 118 BPM).
- **SFX:** swing, hit, hurt, dash, spin, slam, clean, coin, xp, levelup, upgrade, vote_open, vote_close, boss_roar, boss_hit, boss_die, victory, defeat, warn, click, ui_open, hazard, death, spawn, explosion, shield, heal, sizzle.

## 8. Art Inventory

- **Characters (3D):** animated cel-shaded GLBs in `assets/models/characters/` take over from the 2D sprite whenever the file exists (`enemy.gd` / `boss.gd` fall back to the Sprite3D billboard otherwise). Live: `skeleton`, `crypt_skeleton`, `spike_imp`, `boil_goblin` (+ `janitor.glb` during the janitor 3D pass). Pending approval (review candidates, not yet in `assets/`): the other 15 regular enemies and all 7 bosses. Each GLB is one skinned mesh (weapon split optional) with `Idle/Move/Attack/Hit` clips (+ `Intro/Windup/Charge/Summon` for bosses), ≤ 6k tris / ≤ 6 materials for regular mobs and ≤ 15k tris / ≤ 10 materials for bosses, ink outline shell, flat emission palette.
- **Characters (2D fallback):** janitor + 20 enemy sprite definitions (19 unique sprite files, one palette variant reuses Boil Goblin via tint).
- **Bosses (2D fallback):** 7 unique 640px illustrations.
- **FX (3D):** 16 animated GLB candidates under review as `models/fx/<name>.glb` (`fx_spark`, `fx_slash`, `fx_ring`, `fx_bubble`, `fx_telegraph`, `fx_flame`, `fx_dust`, `hazard_lava`, `hazard_dust`, `mess_mud`, `mess_grease`, `mess_acid`, `mess_oil`, `mess_gold`, `mess_slime`, `mess_ink`), one merged loop/swing clip each. `SpriteFactory.has_fx_model()` / `fx_model()` + `arena_controller.gd` use a GLB only when it is present in `assets/models/fx/`, so the 2D billboards/textures remain the live fallback until approval. `fx_glow` and `fx_shadow` stay 2D (light and blob shadow).
- **World:** 8 floor textures, 8 wall textures (including bookshelf wall), 3 rugs, 14 prop billboards, 7 mess puddles, 2 extra hazard textures (lava, dust), 9 FX textures (2D fallbacks / particle textures).
- **UI:** 21 icons, janitor portrait, app icon (PNG + ICO), main menu backdrop captured from the live library arena.
- Raw inputs use `art_src/` (Godot-ignored). Procedural generator contact sheets live in `artifacts/` during development.

## 9. Verification Status

See the latest `python tools/run_smoke_tests.py` output and `docs/SUBMISSION_CHECKLIST.md`. Last verified:

- `verify_data.gd`: **OK** — 8 rooms, 20 enemies, 7 bosses, 17 modifiers, 15 upgrades, 7 perks, all audio/font/scene references.
- Final smoke run (`python tools/run_smoke_tests.py --infinite-seconds 200`): **9/9 PASS** — verify + all 7 Short Shift rooms + Mode 8 (200 s simulated, 3 active modifiers).
- Short Shift bot run: all 7 rooms cleared (128.9 s – 169.1 s each, 0 script errors).
- Campaign bot run with all perks: all 7 rooms cleared (498.0 s – 515.5 s each, 0 script errors).
- Mode 8 bot run: 330+ seconds simulated in an extended soak (arena rotations + stacked modifiers, 0 script errors); harness verifies 200 s.
- Web export: loads in a real browser, no console errors; synthetic click on "CLOCK IN" starts Room 1 and the game renders/runs.
- Windows x64 export: `DungeonCorp.exe` launched from the packaged PCK, rendered the menu and ran a Room 4 Short Shift gameplay session; packaged `DungeonCorp.exe` is 104.5 MB + 10.7 MB PCK.
- Balance tuning: Room 6 Cellar rat swarms reduced to 2–3 rats @ ~6.8 s and short-preview combat grace added; Room 6 passed 6/6 seeded bot runs + final smoke run.
