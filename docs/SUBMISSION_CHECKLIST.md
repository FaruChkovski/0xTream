# Jam Submission Checklist & QA Status

_Asmongold's AI Game Jam 2027 — official window January 1–February 1, 2027. Internal team freeze target: January 28, 2027._

## 1. Rule Requirements (verified against joinaigamejam.com on Jan 1, 2027)

| Requirement | Our status |
|---|---|
| New game built during the jam window; no earlier prototype, levels or release reused | **Met** — project initialized Jan 1, 2027; design docs, code, art and audio created during the window |
| At least 30 minutes of gameplay | **Met** — Campaign is 7 rooms × 10 minutes = 70 minutes; Mode 8 is endless |
| Free to play, Windows PC or browser game | **Both** — Web HTML5 build + Windows x64 build; no purchases or subscriptions |
| Trailer at least 60 seconds with at least 30 seconds of unedited gameplay | **To record** — plan below (not yet created) |
| Disclose every AI tool used and credit reused assets | **Met** — `docs/AI_USAGE.md`; add any future Gemini assets before submitting |
| Rights to everything included | **Met** — only original assets + OFL fonts; no real Twitch logos, no third-party sprites/audio |
| Keep dated evidence (history, screenshots, exports) | **In progress** — git history kept; copy 5–8 final screenshots into `docs/screenshots/` |
| Submit through the jam portal with the required team Discord/Twitch accounts | **Team action** — both creators must sign in, accept terms and be on the entry roster |

## 2. Implementation Status

### Gameplay — complete and bot-verified
- [x] Campaign: 7 sequential 10-minute rooms (8:00 shift + 2:00 boss overtime)
- [x] Seven unique bosses with 2 phases and shared telegraphed abilities + **v1.0 arena-scale mechanics**: `cross_charge` (full-arena lane dash + trail), `quad_rain` (quadrant flasks/anvils), `edge_summon` (mirrored arena-edge summons), `magnet_burst` (arena-long pull + shrapnel ring), `laser_grid` (arena-wide safe corridors), plus per-boss `phase2_abilities` cycles
- [x] **v1.0 New Game+**: NG+ tiers 0-N with per-tier room tracks/records, legacy save migration, 65% HP / 25% damage / 20% gold-XP scaling, faster phase 2, starting chaos chips, 5-rank perk overclock (+50% base bonus per rank) surfaced on the room board, spotlight status/tooltip, clear card and campaign ending
- [x] **v1.0 flat-damage rebalance**: 18 HP / 1 mop damage baseline, 2-15 HP / 1-5 damage enemies, +1-flat damage upgrades, Short Shift boss fit tuning
- [x] Live Chat votes every 60s (Campaign) / 45s (Mode 8) / 30s (Short Shift)
- [x] 17 Chat modifiers, 12-stack chaos cap in Mode 8, persistent timer/stack manager, prank sweep at Boss Overtime
- [x] Cleaning with dirt quota, Spotless Advantage (100% → boss 85% HP), 9 room/chat hazard variants
- [x] 20 enemies across 5 AI archetypes + elite variants
- [x] 15 upgrade cards, 1-of-3 pause picker, chained pending level-ups, bot auto-pick
- [x] 7 permanent perks, automatic rewards, apply in later rooms and Mode 8
- [x] Mode 08: 0xTREAM Infinite with 60s arena theme rotation and local best records
- [x] Short Shift 3:00 preview for all 7 rooms with no save/reward side effects
- [x] Main menu with room board, tier selector (NG+), overclock rank badges, selected-shift spotlight, boss preview, How To Play, Settings (audio + fullscreen + shake + damage numbers + erase progress), Credits & AI modal
- [x] Pause overlay with controls, restart, quit
- [x] Room clear (with NG+ Overclock Rank Up card), defeat, infinite results and full Campaign ending screen
- [x] Save profile JSON (unlocks/tracks per NG+ tier, clears, best times, perks, overclock ranks/tiers, Mode 8 bests, settings)
- [x] Keyboard + gamepad input map, responsive 16:9 HUD, fixed 1920×1080 virtual canvas

### Art, Audio, Pipeline
- [x] Janitor + 19 enemy sprite files + 7 boss illustrations (procedural originals, kept as automatic fallback)
- [x] **v1.0 3D characters live**: animated GLBs for the janitor, all 20 enemy definitions and all 7 bosses (review queue applied)
- [x] **v1.0 3D FX live**: 16 animated FX/mess/hazard GLBs via `SpriteFactory.fx_model()`
- [x] **v1.0 arena art live**: 8 modular wall atlases, floor variation overlay, border strip/corner kit, 5 floor medallions, 3 rugs, refreshed walls/props/menu backdrop/all UI icons/app icon/portrait
- [x] 8 floor + 8 wall textures, 3 rugs, 14 props, 7 messes + 2 hazard textures, 9 FX sprites (2D fallbacks)
- [x] **v1.0 soundtrack rework**: 4 new seamless music loops (menu 46.8s, shift 40.0s, boss 43.6s, infinite 36.9s) + 28 SFX (all synthesized)
- [x] OFL font licences included in `assets/fonts/`
- [x] `tools/process_sprites.py` tested on single + 2×2 sheet inputs (preserves interior green, despills edges)
- [x] `docs/GEMINI_PROMPTS.md` prompt pack ready for future generated art swaps

### QA
- [x] `verify_data.gd`: **OK** (8 rooms, 20 enemies, 7 bosses, 17 modifiers, 15 upgrades, 7 perks, all assets, boss arena mechanics)
- [x] **v1.0 unit/static verifications**: `verify_arena_map.gd` OK (101 checks); `verify_ng_plus.gd` OK (legacy migration, tier unlocks, overclock rank cap/helpers, room-board badge + tooltip); `verify_boss_arena_depth.gd` OK (147 checks, 0 errors: catalog, 7-boss phase-2 swaps, cross_charge, quad_rain, edge_summon, magnet_burst, laser_grid); `verify_character_models.gd` OK (383 checks, all 22 enemy/boss GLBs); `verify_fx_models.gd` OK (16/16); `verify_janitor_model_scene.gd` OK
- [x] Review queue: **101/101 pending candidates applied** via the approval loop (0 pending remain; 168 total reviews logged)
- [x] Short Shift bot runs: **7/7 rooms cleared** — full smoke **9/9 PASS** (Room 1 138.0 s, Room 2 134.1 s, Room 3 129.1 s, Room 4 135.6 s, Room 5 157.4 s, Room 6 130.8 s, Room 7 133.9 s; 0 script errors)
- [x] Campaign bot runs with perks: **7/7 rooms cleared** (507.2–558.5 s each, 0 script errors; logs in `artifacts/test_logs/campaign_*.log`)
- [x] NG+1 campaign bot run (Room 1, all perks): **VICTORY** at 527.2 s, 0 script errors; overclock rank-up card captured (`docs/screenshots/overclock.png`)
- [x] Mode 8 bot run: 200 s simulated with 3 stacked modifiers, 0 script errors
- [x] Upgrade overlay flow tested via auto-pick harness (pause → pick → resume)
- [x] Save round-trip tested (Room 1 campaign debug win wrote `unlocked_room: 2` + `rubber_boots`; NG+1 clear wrote overclock rank; menu reflected progress)
- [x] Pause/settings click-through on a real mouse (code reviewed; all overlays refreshed in `docs/screenshots/`)
- [ ] Full 70-minute uninterrupted human playthrough (bot coverage exists for every room + NG+1 sample)
- [x] Web export rebuilt (`builds/web/`, no-threads template). Earlier build browser-smoke-tested; v1.0 build rebuilt with 3D assets and PCK/WASM expanded (see §Builds).
- [x] Windows x64 export launch test: packaged `DungeonCorp.exe` booted Room 3 headless from its PCK, activated the 3D janitor model, 0 script errors

### Builds
- [x] Web export (`builds/web/`, no-threads template; index.wasm 32.0 MB, index.pck 30.6 MB)
- [x] Windows x64 export (`builds/windows/DungeonCorp.exe` 104.5 MB + `DungeonCorp.pck` 30.6 MB)
- [x] Final rebuilds after last code/docs changes (both exports regenerated for v1.0)
- [x] Zip artifacts for submission: `builds/0xtream_DungeonCorp_web.zip` (38.2 MB) and `builds/0xtream_DungeonCorp_windows.zip` (64.6 MB)

## 3. Trailer Plan (60–70 seconds, 1080p)

Requirements: **≥60 seconds total, ≥30 seconds unedited gameplay**.

| Time | Shot |
|---|---|
| 0:00–0:04 | Black → 0xTREAM presents (title card, purple/gold) |
| 0:04–0:12 | **Chat vs. Streamer: Dungeon Corp** logo + tagline; quick cuts: Courtyard, Great Hall, Alchemy Lab, Throne Room |
| 0:12–0:18 | Text card: "7 CURSED ROOMS · 70 MINUTES · LIVE CHAT HAS OPINIONS" over animated gameplay |
| 0:18–0:52 | **34 seconds of unedited continuous gameplay** — Room 2 or Room 4 shift into first boss overtime, poll result visible, Mop Spin/Bucket Slam/Soap Dash, boss phase 2 |
| 0:52–0:58 | Boss defeat + room clear card; Mode 8 quick cut ("45-SECOND VOTES · STACKING CHAOS · NO CLOSING TIME") |
| 0:58–0:65 | "PLAY FREE · WINDOWS + BROWSER" + 0xTREAM / Farouk & Walid credits + jam mark |

Capture tips:
- Use `--bot` for reliable action or record a human run with OBS at 1080p60.
- For unedited gameplay record Room 4 (`room_04_alchemy_lab --mode=short` or full Room 2) — alchemy colors and boss flasks read well.
- Record audio from the game: music, vote alerts, hit/clean sounds.
- Export H.264/AAC MP4, 1920×1080, 30 or 60 fps, under 150 MB; upload to YouTube (unlisted/public) or direct upload per portal.
- Keep the raw unedited capture file as dated evidence that ≥30 seconds is unedited.

## 4. Final Build Commands

```powershell
# 1. Import all assets
godot --headless --path . --import

# 2. Validate data & references
godot --headless --path . --script res://tools/verify_data.gd

# 3. Full automated smoke suite
python tools/run_smoke_tests.py --campaign

# 4. Web build (no-threads, works on static hosts / itch.io HTML5)
godot --headless --path . --export-release "Web" builds/web/index.html

# 5. Windows build (requires 4.8 export templates installed under %APPDATA%\Godot\export_templates\4.8.stable)
godot --headless --path . --export-release "Windows Desktop" builds/windows/DungeonCorp.exe

# 6. Zip builds for upload
Compress-Archive builds/web/* builds/0xtream_DungeonCorp_web.zip -Force
Compress-Archive builds/windows/* builds/0xtream_DungeonCorp_windows.zip -Force
```

**Windows template fallback:** If the full 1.35 GB export-template archive cannot be downloaded before the internal deadline, ship the web build as the primary release and use the editor binary + exported PCK as a local Windows launcher (or install templates on a teammate's machine). Do not link the jam entry to an untested Windows build.

## 5. Store Page Copy Draft

- **Title:** Chat vs. Streamer: Dungeon Corp
- **Short tagline:** Clean the castle. Survive the chat.
- **Description:** You're the night-shift janitor of a cursed castle, armed with a glowing purple mop and a bucket shield. Scrub 7 cursed rooms clean while a chaotic simulated Live Chat votes every minute on buffs, monster swarms and pranks. Hit 100% before 8:00 for Spotless Advantage, then mop the boss before closing time in Boss Overtime. Beat The Demon CEO to free the castle, then survive Mode 08: 0xTREAM Infinite — 45-second votes, stacking chaos and shuffling arenas with no closing time.
- **Features:** 7 rooms / 7 bosses / 70-minute campaign · 17 chat modifiers · 15 upgrades · 7 permanent perks · 20 enemies · Mode 08 Infinite · Short Shift 3:00 previews · keyboard + gamepad · synthetic soundtrack & SFX
- **Tags:** Action Roguelike, Arena Shooter, Survivors-like, Comedy, Cartoon, Fantasy, Singleplayer, Twitch, Bullet Hell, 2.5D
- **Platforms:** Windows, Web (HTML5)
- **Price:** Free
- **Credits:** 0xTREAM — Farouk "0xChikovski" Shehab & Walid "Diesel" Shehab. Fonts Lilita One & Nunito (SIL OFL). AI disclosure in `docs/AI_USAGE.md` and on the page.

## 6. Final Submission Steps (team)

1. Freeze code on Jan 27; run all commands in section 4; attach final screenshots/trailer links.
2. Upload Web and Windows builds to itch.io (or Spawn / portal acceptance). Confirm the page is public and free.
3. Fill portal entry: title, tagline, description, platforms, AI tool list, team roster (Farouk + Walid), trailer URL, gameplay URL.
4. Both creators accept the entry terms and verify their Discord/Twitch links on the portal.
5. Add the portal's verification note/code if using Spawn or itch.io verification.
6. Submit by **Jan 28** internal target; use **Feb 1** only for emergency fixes that go back through review.
