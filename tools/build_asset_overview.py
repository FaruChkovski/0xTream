#!/usr/bin/env python3
"""Builds art_src/asset_overview.html from the inspection copy in art_src/game_assets.

    python tools/build_asset_overview.py

Guarantees exactly one card per asset in art_src/game_assets (no duplicates), embeds a clean
detail view per asset, merges each asset's signed work log from art_src/logs/<asset>.md
(written only through tools/asset_log.py), and embeds a snapshot of the review queue from
art_src/reviews/ for the Pending approvals page (refreshed live via the review server's
GET /api/reviews when available), including the Magic wand's per-candidate analysis and
recommended improvement (tools/review_analysis.py). The page is static/offline: assets load from ./game_assets.
User notes auto-save in the browser (localStorage) and export as Markdown/JSON.
NEVER edit art_src/asset_overview.html or art_src/game_assets directly for reports - it is generated.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import struct
import wave
from collections import OrderedDict, defaultdict
from datetime import datetime, timezone
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "art_src" / "game_assets"
OUT = ROOT / "art_src" / "asset_overview.html"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_log  # noqa: E402
import review_analysis  # noqa: E402
import review_status  # noqa: E402

# ---------------------------------------------------------------------------
# Content metadata
# ---------------------------------------------------------------------------

INFO: dict[str, dict] = {}

def add(path: str, title: str, desc: str, tip: str = "", tags: str = ""):
    INFO[path] = {"title": title, "desc": desc, "tip": tip, "tags": tags}

# --- Sprites: player ---
add("sprites/janitor.png", "Janitor (Player) — Maintenance Unit",
    "Reworked night-shift maintenance unit from the new character sheet: olive ball cap and grey radio headset with boom mic, safety-yellow / slate-navy jumpsuit with 0xTREAM and JANITOR chest patches plus clipped STAFF ID badge, hazard bands on arms and calves, silver elbow cuffs, brown tool belt with pouches and tools, grey-olive knee pads and brown work boots and gloves. Carries a flat grey mop with a subtle violet clean-wash glow and the grey mop bucket tote. This is the live 2D fallback sprite rendered on the 3D diorama at 2.92 m visual height; the active player character is models/characters/janitor.glb, and this sprite is shown only when the GLB cannot load.",
    "Keep the full body in frame with feet at bottom-center; transparent background. Current source is 492×640 RGBA (approved rework, iter-01 of review janitor_rework). Live 2D fallback behind models/characters/janitor.glb (also used by the menu/victory art).", "player hero character mop maintenance jumpsuit purple 2d fallback")
add("sprites/janitor_anim.png", "Janitor — Walk + Idle animation atlas",
    "8×2 frame atlas (3936×1280 RGBA, cells 492×640) generated from the same procedural drawing code as the approved reworked janitor sprite. Row 0 = Walk (8 frames @ 12 fps, 0.667 s loop: alternating 46 px foot lift, torso bounce/sway/lean, trailing mop and bucket swings). Row 1 = Idle (8 frames @ 6 fps, 1.333 s loop: breathing, gentle bucket sway, violet mop-wash glow pulse, one-frame blink on frame 5). All frames share one fixed crop window so the feet baseline and anchor never move; Sprite3D uses hframes=8, vframes=2 (frames 0–7 walk, 8–15 idle).",
    "Keep cells 492×640 RGBA in row-major order; regenerate with tools/generate_janitor_anim.py, validate with tools/verify_janitor_anim.py. Applied from review janitor_anim and live as the 2D fallback Sprite3D atlas used by player.gd when models/characters/janitor.glb is unavailable.", "player hero character animation walk idle movement sprite sheet atlas janitor 2d fallback")

# --- Sprites: enemies ---
ENEMY_INFO = [
    ("mudling", "Mudling — Chaser", "Grumpy brown mud blob with stubby arms, mossy shoulder rocks, amber eyes and a grass tuft. Room 1 Courtyard chaser (weight 3) and one of Sir Mud-a-Lot's possible summons.", "Enemy", "chaser courtyard mud"),
    ("moss_slime", "Moss Slime — Swarm", "Cheerful green slime with a two-leaf sprout, glossy jelly highlights and bubbles. Room 1 swarm unit; fast and fragile.", "Enemy", "swarm courtyard slime green"),
    ("acid_slime", "Acid Slime — Swarm", "Bright lime-green angry slime with bubbles, fangs and toxic glow. Room 4 swarm enemy and possible summon for Professor Boils.", "Enemy", "swarm alchemy acid slime green"),
    ("oil_blob", "Oil Blob — Swarm", "Glossy dark-indigo tar blob with a cyan/purple sheen and yellow glowing eyes. Rooms 3 and 4 swarm enemy.", "Enemy", "swarm armory alchemy oil"),
    ("gold_slime", "Gold Slime — Swarm", "Smug molten-gold slime wearing a tiny jeweled crown with sparkles and coins. Room 7 swarm enemy; drops bonus gold.", "Enemy", "swarm throne gold slime"),
    ("rat", "Castle Rat — Swarm", "Scrappy grey rat with big pink ears, red eyes, buck teeth and a long pink tail. Rooms 1, 2 and 6 plus the Cellar's ambient rat swarms.", "Enemy", "swarm rat courtyard hall cellar"),
    ("food_scrap", "Angry Drumstick — Swarm", "Winged roast-drumstick monster with crispy golden meat, bone handle, tiny fangs and motion sparkles. Room 2 swarm unit.", "Enemy", "swarm hall food food_scrap"),
    ("feast_guard", "Feast Guard — Brute", "Fat gluttonous knight in stained steel armor and a red tabard with a gold crossed-utensil crest, carrying a giant fork and a roast turkey leg. Room 2 slow tanky brute.", "Enemy", "brute hall knight food"),
    ("armor_scrap", "Haunted Armor — Chaser", "Floating empty suit of armor: steel helmet with lavender plume, glowing cyan eyes, floating pauldrons and chest plate, sword-wielding gauntlet and a tattered purple spectral tail. Room 3 chaser and Rustlord Clank summon.", "Enemy", "chaser armory armor ghost"),
    ("spike_imp", "Spike Imp — Charger", "Small orange imp mechanic with cream horns, bat wings, toothy grin and a huge steel wrench. Room 3 charger; telegraphs a straight-line dash.", "Enemy", "charger armory imp"),
    ("rust_knight", "Rust Knight — Brute", "Hulking knight in rusted blue-grey plate armor with a horned bucket helm, glowing orange eyes, battle axe, tattered purple cape and rust patches. Room 3 heavy brute.", "Enemy", "brute armory knight"),
    ("boil_goblin", "Boil Goblin — Shooter", "Manic green goblin chemist with oversized brass goggles, spiky white hair, lab coat, purple shirt, green tie and a bubbling flask. Room 4 shooter; the same sprite is tinted orange-red and reused as the 'Saucy Server' shooter in Room 2.", "Enemy", "shooter alchemy goblin sauce_slinger"),
    ("cursed_book", "Cursed Book — Shooter", "Floating open spellbook monster with purple cover, cream page wings, magenta eyes, fanged spine mouth, red bookmark tongue, glowing runes and a quill. Room 5 shooter, Arch-Lich summon and Overdue Books spawn.", "Enemy", "shooter library book boss_add"),
    ("dust_wraith", "Dust Wraith — Chaser", "Floating indigo-hooded ghost with glowing cyan eyes, tattered wavy shroud, small ghost arms and an overdue library slip. Room 4 (minor weight) and Room 5 chaser; Arch-Lich summon.", "Enemy", "chaser library alchemy ghost"),
    ("skeleton", "Skeleton — Chaser", "Goofy ivory skeleton warrior with a round skull, fiery eyes, ragged purple shorts, rusty short sword and raised fist. Rooms 5, 6 and 7 chaser.", "Enemy", "chaser skeleton library cellar throne"),
    ("crypt_skeleton", "Crypt Skeleton — Chaser", "Cyan-eyed palette variant of the sword skeleton. Room 6 pool unit and Warden Bones summon.", "Enemy", "chaser cellar skeleton crypt"),
    ("bone_brute", "Bone Brute — Brute", "Huge hulking skeleton brute with oversized skull, glowing eyes, thick ribcage, rusty shoulder plates and a giant bone club. Room 6 slow heavy.", "Enemy", "brute cellar skeleton"),
    ("imp_guard", "Imp Guard — Chaser", "Red devil guard imp with cream horns, bat wings, pointed tail, gold-buckled belt and a tall pitchfork. Room 7 chaser and Demon CEO summon.", "Enemy", "chaser throne imp demon"),
    ("demon_caster", "Demon Caster — Shooter", "Magenta-skinned demon in a charcoal pinstripe suit with a gold tie, briefcase and spark-snap, with horns, fangs, red eyes and wing membranes. Room 7 ranged shooter and Demon CEO summon.", "Enemy", "shooter throne demon"),
]
for name, title, desc, group, tags in ENEMY_INFO:
    add(f"sprites/{name}.png", title, desc, "Feet are anchored bottom-center; enemy height, tint, projectile colour and archetype live in GameData.ENEMIES.", tags)

# --- Sprites: bosses ---
BOSS_INFO = [
    ("boss_mud", "Sir Mud-a-Lot — Room 1 Boss", "Huge swamp knight caked in mud: bucket-shaped helm with a grass crown, glowing violet visor eyes, chest armor with moss and a gold mop crest, round shield, muddy greaves and a staff topped with a glowing purple mop head. HP 1300; cycle: slam, charge, summon, slam; phase 2 at 50%.", "big knight mud courtyard purple"),
    ("boss_feast", "The Feast Beast — Room 2 Boss", "Haunted banquet table monster: red and gold scalloped cloth, carved fanged mouth with tongue, mismatched bulging eyes, four chicken-drumstick legs, roast turkey, candles and goblets on top, fork and knife arms, ghostly flames. HP 1700; cycle: charge, greasy rain, slam, summon.", "boss feast table hall food"),
    ("boss_clank", "Rustlord Clank — Room 3 Boss", "Massive rusty animated suit of armor with horned bucket helm, orange eyes, a glowing furnace chest, mismatched spiked/chain pauldrons, huge spiked mace and giant double-bladed axe. HP 2100; cycle: charge, pull, radial shrapnel, slam.", "boss armor clank armory rust"),
    ("boss_boils", "Professor Boils — Room 4 Boss", "Giant green goblin chemistry professor: huge brass goggles with swirling green lenses, wild white hair, pointed ears with gold earrings, white lab coat, purple shirt, green tie, test tube and giant bubbling flask, toxic fog. HP 2400; cycle: acid rain, radial, summon, slam.", "boss goblin alchemy boil green"),
    ("boss_lich", "The Arch-Lich of Late Fees — Room 5 Boss", "Giant floating open spellbook lich: ivory pages with a skull emerging, glowing cyan sockets, tall gold crown with gems and a purple flame, tattered robe tail, skeletal hands with a red library stamp and giant feather quill, floating candles. HP 2700; cycle: radial bolts, summon, falling anvils, lasers.", "boss lich library book magic"),
    ("boss_bones", "Warden Bones — Room 6 Boss", "Colossal skeleton prison warden: giant skull with cyan eyes, iron morion helmet with a cyan candle flame, chain and steel hook on one arm, glowing cyan lantern in the other, spiked pauldrons, key belt and tattered dark guard cloak. HP 3000; cycle: pull, slam, summon, charge.", "boss skeleton warden cellar bones"),
    ("boss_ceo", "The Demon CEO — Room 7 Final Boss", "Tall red demon executive: slicked black hair with a gold streak, tall curved horns, pinstripe charcoal suit, white shirt, gold tie, pocket square and cufflinks, golden briefcase, golden laser pen with red beam, bat wings, pointed tail and fanged smirk. HP 3600; cycle: lasers, falling anvils, summon, charge, radial, lasers, slam. Phase 2 is faster and adds perpendicular lasers.", "boss demon ceo throne final"),
]
for name, title, desc, tags in BOSS_INFO:
    add(f"sprites/{name}.png", title, desc,
        "Shown in the arena at 1.45× visual scale and in the menu spotlight. Keep the filename tied to boss_id in RoomConfig / GameData.BOSSES.", tags)

# --- 3D models: characters & FX ---
MODEL_TIP = "Live 3D GLB at res://assets/{rel}. Approved review pass applied; keep the root a Node3D with an AnimationPlayer and re-run the relevant verifier + quick smoke tests after changes."
MODEL_INFO = [
    ("models/characters/janitor.glb", "Janitor — 3D player model",
     "Rigged, animated 3D Maintenance Unit janitor used as the live player character: olive ball cap and grey radio headset, safety-yellow / slate-navy jumpsuit, hazard bands, tool belt, flat grey mop with violet clean-wash glow and grey bucket tote. 3 skinned meshes with 14 clips (idle, walk/run, mop combos, bucket, abilities, hurt); player.gd drives it directly and falls back to sprites/janitor.png + janitor_anim.png only if the model cannot load.",
     "Feet at the origin, facing +Z in Godot; scale comes from janitor_model.gd (1.377). Validate with tools/verify_janitor_model_scene.gd and tools/verify_janitor_rig_gltf.gd.", "player hero character 3d model glb rigged animated janitor mop bucket live"),
    ("models/characters/boss_mud.glb", "Sir Mud-a-Lot — 3D boss model",
     "Animated 3D GLB of Sir Mud-a-Lot: steel bucket helm with gold rim, moss crown and sprouts, glowing yellow eyes, mud body with steel chest plate and gold star, ragged purple tunic, steel-capped boots and war maul. 7 clips; replaces the 2D boss sprite as the live Room 1 boss visual.",
     "Live at res://assets/models/characters/boss_mud.glb; boss.gd loads this model first and falls back to sprites/boss_mud.png if it cannot load.", "boss knight mud courtyard purple 3d model glb animated"),
    ("models/characters/boss_feast.glb", "The Feast Beast — 3D boss model",
     "Animated 3D GLB of The Feast Beast: squat wooden banquet table loaded with a glazed roast, candelabra, candles, pie and plate, fanged maw with ringed eyes, red-and-gold cloth, chunky fork and cleaver arms plus mint ghost flames. Replaces the 2D boss sprite as the live Room 2 boss visual.",
     "Live Room 2 boss model; falls back to sprites/boss_feast.png if the GLB cannot load.", "boss feast table hall food 3d model glb animated"),
    ("models/characters/boss_clank.glb", "Rustlord Clank — 3D boss model",
     "Animated 3D GLB of Rustlord Clank: horned ivory helm with blazing orange visor and mouth grille, huge torso-mounted pauldrons, glowing 3×3 furnace chest, anvil-headed warhammer, round shield with furnace core, purple tabard, tassets and cape. Replaces the 2D boss sprite as the live Room 3 boss visual.",
     "Live Room 3 boss model; falls back to sprites/boss_clank.png if the GLB cannot load.", "boss armor clank armory rust furnace 3d model glb animated"),
    ("models/characters/boss_boils.glb", "Professor Boils — 3D boss model",
     "Animated 3D GLB of Professor Boils: chibi green goblin chemist with brass-rimmed mint goggles, wild cream hair-spike crown, pink-lined ears, cream lab coat, green tie, purple trousers and bubbling test tube + tall potion flask. Replaces the 2D boss sprite as the live Room 4 boss visual.",
     "Live Room 4 boss model; falls back to sprites/boss_boils.png if the GLB cannot load.", "boss goblin alchemy boil green 3d model glb animated"),
    ("models/characters/boss_lich.glb", "The Arch-Lich of Late Fees — 3D boss model",
     "Animated 3D GLB of the Arch-Lich of Late Fees: giant ivory skull in a wide crescent cowl, gold gemmed crown with purple flame, bell robe with gold crescent bands, red late-fee stamp, lavender quill and haloed candles. Replaces the 2D boss sprite as the live Room 5 boss visual.",
     "Live Room 5 boss model; falls back to sprites/boss_lich.png if the GLB cannot load.", "boss lich library book magic 3d model glb animated"),
    ("models/characters/boss_bones.glb", "Warden Bones — 3D boss model",
     "Animated 3D GLB of Warden Bones: warm-ivory skull with glowing orange-red eyes, blue-steel dome helm with cyan flame, round pauldrons, rib-arc chest plate with cyan gem, anchor-hook arm, lantern, bone legs and indigo cloak. Replaces the 2D boss sprite as the live Room 6 boss visual.",
     "Live Room 6 boss model; falls back to sprites/boss_bones.png if the GLB cannot load.", "boss skeleton warden cellar bones 3d model glb animated"),
    ("models/characters/boss_ceo.glb", "The Demon CEO — 3D boss model",
     "Animated 3D GLB of the Demon CEO: chibi red demon executive with cream horns and gold bands, navy pinstripe suit, gold tie, huge plum bat wings, gold laser pen with red glow orb and gold star briefcase. Replaces the 2D boss sprite as the live Room 7 final boss visual.",
     "Live Room 7 final boss model; falls back to sprites/boss_ceo.png if the GLB cannot load.", "boss demon ceo throne final 3d model glb animated"),
    ("models/characters/mudling.glb", "Mudling — 3D enemy model",
     "Animated 3D GLB of the Mudling: wide, low warm-brown mud loaf with darker lower third, round ear lobes, chunky green tuft, big white eyes with golden irises, ink brows, toothy maw and four smooth side drips. Idle/Move/Attack/Hit clips; live Room 1 chaser visual.",
     "Live enemy model (models/characters/<enemy_id>.glb); enemy.gd falls back to sprites/mudling.png if missing.", "enemy chaser courtyard mud 3d model glb animated"),
    ("models/characters/moss_slime.glb", "Moss Slime — 3D enemy model",
     "Animated 3D GLB of the Moss Slime: wide squat bright-green gumdrop with darker belly band, pale crescent highlight, concentric round eyes, three-fang smile, two-leaf stem with dark veins and six pale bubbles. Live Room 1 swarm visual.",
     "Live enemy model; falls back to sprites/moss_slime.png if missing.", "enemy swarm courtyard slime green moss 3d model glb animated"),
    ("models/characters/rat.glb", "Castle Rat — 3D enemy model",
     "Animated 3D GLB of the Castle Rat: medium-grey quadruped with one seamless S-curved pink tail, large white eyes with red irises and ink brows, pink nose, two white buck teeth, pink-toed paws and round pink ears. Live rat-swarm visual.",
     "Live enemy model; falls back to sprites/rat.png if missing.", "enemy swarm rat courtyard hall cellar 3d model glb animated"),
    ("models/characters/food_scrap.glb", "Angry Drumstick — 3D enemy model",
     "Animated 3D GLB of the Angry Drumstick: wide golden roast drumstick with cream feathered angel wings, ringed eyes with glints, V-brows, fanged maroon maw and triple-knuckle bone; wings flap in Idle and Move. Live Room 2 swarm visual.",
     "Live enemy model; falls back to sprites/food_scrap.png if missing.", "enemy swarm hall food drumstick 3d model glb animated"),
    ("models/characters/feast_guard.glb", "Feast Guard — 3D enemy model",
     "Animated 3D GLB of the Feast Guard: chibi gluttonous knight in a steel-blue helm with dark visor slit, glowing amber eyes, tall crimson plume, round pauldrons, crimson surcoat with gold crossed fork-and-knife crest, three-prong fork and roast drumstick. Live Room 2 brute visual.",
     "Live enemy model; falls back to sprites/feast_guard.png if missing.", "enemy brute hall knight food feast 3d model glb animated"),
    ("models/characters/armor_scrap.glb", "Haunted Armor — 3D enemy model",
     "Animated 3D GLB of the Haunted Armor: floating steel loaf helm with dark visor band and cyan eyes, purple plume, round chest plate with cyan gem, huge oval pauldrons, sword gauntlet and indigo tattered ghost skirt. Live Room 3 chaser visual.",
     "Live enemy model; falls back to sprites/armor_scrap.png if missing.", "enemy chaser armory armor ghost 3d model glb animated"),
    ("models/characters/spike_imp.glb", "Spike Imp — 3D enemy model",
     "Animated 3D GLB of the Spike Imp: small orange imp mechanic with cream horns, bat wings, pointed ears, denim overalls with gold buttons, leather tool belt, hooves, arrow-tipped tail and a huge steel wrench. Live Room 3 charger visual.",
     "Live enemy model; falls back to sprites/spike_imp.png if missing.", "enemy charger armory imp mechanic 3d model glb animated"),
    ("models/characters/rust_knight.glb", "Rust Knight — 3D enemy model",
     "Animated 3D GLB of the Rust Knight: bulky chibi knight in rusted blue-grey plate armor with horned bucket helm, glowing orange eyes, purple cape and halberd. Live Room 3 brute visual.",
     "Live enemy model; falls back to sprites/rust_knight.png if missing.", "enemy brute armory knight rust 3d model glb animated"),
    ("models/characters/boil_goblin.glb", "Boil Goblin — 3D enemy model",
     "Animated 3D GLB of the Boil Goblin: green goblin chemist with huge brass goggles and glowing lenses, spiky white hair, toothy grin, white lab coat, green tie, bubbling Erlenmeyer flask and fume puffs. Live Room 4 shooter visual (also tinted for the Saucy Server in Room 2).",
     "Live enemy model; falls back to sprites/boil_goblin.png if missing.", "enemy shooter alchemy goblin chemist 3d model glb animated"),
    ("models/characters/acid_slime.glb", "Acid Slime — 3D enemy model",
     "Animated 3D GLB of the Acid Slime: low, wide bright-lime dome with darker-green underside band, white-sclera eyes with amber irises, fanged grin, pale bubbles and a translucent lime glow. Live Room 4 swarm visual.",
     "Live enemy model; falls back to sprites/acid_slime.png if missing.", "enemy swarm alchemy acid slime green 3d model glb animated"),
    ("models/characters/oil_blob.glb", "Oil Blob — 3D enemy model",
     "Animated 3D GLB of the Oil Blob: droopy deep indigo-purple dome with cel shadow, glossy cyan sheen, golden-yellow eyes in ink sockets, small frown and floating cyan bubbles. Live Room 3/4 swarm visual.",
     "Live enemy model; falls back to sprites/oil_blob.png if missing.", "enemy swarm armory alchemy oil blob 3d model glb animated"),
    ("models/characters/dust_wraith.glb", "Dust Wraith — 3D enemy model",
     "Animated 3D GLB of the Dust Wraith: floating indigo sheet ghost with violet dome highlight, glowing cyan eyes, mitten arms, pointed tattered hem, two floating cream dust notes and cyan motes. Live Room 4/5 chaser visual.",
     "Live enemy model; falls back to sprites/dust_wraith.png if missing.", "enemy chaser library alchemy ghost 3d model glb animated"),
    ("models/characters/cursed_book.glb", "Cursed Book — 3D enemy model",
     "Animated 3D GLB of the Cursed Book: floating round deep-purple hardcover with cream page block, heart-shaped open pages with hot-pink eyes and fanged mouth, lavender bookmark ribbon, loose pages and sparkles. Live Room 5 shooter visual.",
     "Live enemy model; falls back to sprites/cursed_book.png if missing.", "enemy shooter library book 3d model glb animated"),
    ("models/characters/skeleton.glb", "Skeleton — 3D enemy model",
     "Animated 3D GLB of the Skeleton: chibi skeleton warrior with oversized ivory skull, glowing orange eyes, barrel ribcage, tattered purple loincloth with gold trim and a short rusty sword. Live Room 5–7 chaser visual.",
     "Live enemy model; falls back to sprites/skeleton.png if missing.", "enemy chaser skeleton library cellar throne 3d model glb animated"),
    ("models/characters/crypt_skeleton.glb", "Crypt Skeleton — 3D enemy model",
     "Animated 3D GLB of the Crypt Skeleton: cool pale-bone variant of the chibi sword skeleton with glowing cyan eyes, dark-purple loincloth and a notched iron sword. Live Room 6 chaser visual and Warden Bones summon.",
     "Live enemy model; falls back to sprites/crypt_skeleton.png if missing.", "enemy chaser cellar skeleton crypt 3d model glb animated"),
    ("models/characters/bone_brute.glb", "Bone Brute — 3D enemy model",
     "Animated 3D GLB of the Bone Brute: hulking skeleton with boulder skull, red ringed eyes, purple pauldrons, exposed ribcage, gold-buckled belt and a knobby bone club. Live Room 6 brute visual.",
     "Live enemy model; falls back to sprites/bone_brute.png if missing.", "enemy brute cellar skeleton 3d model glb animated"),
    ("models/characters/gold_slime.glb", "Gold Slime — 3D enemy model",
     "Animated 3D GLB of the Gold Slime: squat wider-than-tall golden-yellow blob with pale-gold eyes, small fanged smile, tilted jeweled crown and floating gold sparkles. Live Room 7 swarm visual.",
     "Live enemy model; falls back to sprites/gold_slime.png if missing.", "enemy swarm throne gold slime crown 3d model glb animated"),
    ("models/characters/imp_guard.glb", "Imp Guard — 3D enemy model",
     "Animated 3D GLB of the Imp Guard: chibi red devil guard with cream horns, bat wings, pointed tail, gold-buckled belt and a tall steel pitchfork. Live Room 7 chaser visual and Demon CEO summon.",
     "Live enemy model; falls back to sprites/imp_guard.png if missing.", "enemy chaser throne imp demon guard 3d model glb animated"),
    ("models/characters/demon_caster.glb", "Demon Caster — 3D enemy model",
     "Animated 3D GLB of the Demon Caster: magenta demon-imp with cream horns, swept-back bat wings, spade tail, cream shirt and orange tie, gold flame spark in one hand and a brown briefcase in the other. Live Room 7 shooter visual.",
     "Live enemy model; falls back to sprites/demon_caster.png if missing.", "enemy shooter throne demon caster 3d model glb animated"),
    ("models/fx/fx_slash.glb", "Mop slash arc — 3D FX model",
     "Animated 3D GLB mop slash: thick crescent blade in deep violet, lavender and white-hot cutting edge with a four-point glint star; 0.292 s swing clip. Live 3D FX for Mop Combo, Bucket Combo and Mop Spin via the SpriteFactory FX hook.",
     "Used automatically when present; the 2D textures/fx_slash.png billboard remains the fallback.", "fx effect slash mop arc 3d model glb animated"),
    ("models/fx/fx_spark.glb", "Spark / projectile — 3D FX model",
     "Animated 3D GLB spark: four-point star built from three stacked stars (amber outer, hot-amber mid, white core) plus depth spikes; 0.667 s twinkle pulse. Live 3D FX for hostile projectile cores and impact sparks.",
     "Used automatically when present; the 2D textures/fx_spark.png billboard remains the fallback.", "fx effect spark projectile star 3d model glb animated"),
    ("models/fx/fx_ring.glb", "Shockwave / shield ring — 3D FX model",
     "Animated 3D GLB shockwave ring: three concentric tori (pale-lavender main ring, light outer echo, violet inner echo) with a 0.5 s pulse clip. Live 3D FX for Bucket Slam, Mop Spin, boss bursts, shields and impact rings.",
     "Used automatically when present; the 2D textures/fx_ring.png quad remains the fallback.", "fx effect ring shockwave shield 3d model glb animated"),
    ("models/fx/fx_telegraph.glb", "Telegraph disc — 3D FX model",
     "Animated 3D GLB telegraph reticle: translucent violet glass disc with white outer ring and ticks, lavender mid ring, inner ring, centre dot and a spinning reticle node; 0.5 s pulse loop. Live 3D FX for boss slams, anvils, flask rain, lava vents and summons.",
     "Used automatically when present; the 2D textures/fx_telegraph.png ground disc remains the fallback.", "fx effect telegraph warning disc reticle 3d model glb animated"),
    ("models/fx/fx_bubble.glb", "Soap bubble — 3D FX model",
     "Animated 3D GLB soap bubble: translucent cyan glass shell with inner film sphere, white gloss blobs, highlight arc, lavender sheen and two iridescent bands; 1.0 s float loop. Live 3D FX for Soap Dash trails and cleaning bubbles.",
     "Used automatically when present; the 2D textures/fx_bubble.png billboard remains the fallback.", "fx effect bubble soap cyan 3d model glb animated"),
    ("models/fx/fx_flame.glb", "Cartoon flame — 3D FX model",
     "Animated 3D GLB cartoon flame: lathed orange outer flame with curling tip and side tongue, amber middle flame, pale-cream core, base glow and four bobbing embers; 0.833 s burn loop. Live 3D flame FX via the SpriteFactory FX hook.",
     "Used automatically when present; the 2D textures/fx_flame.png sprite remains the fallback/source art.", "fx effect flame fire 3d model glb animated"),
    ("models/fx/fx_dust.glb", "Soft dust cloud — 3D FX model",
     "Animated 3D GLB dust cloud: eight ink-outlined spheres in three dusty lavender tones forming a wide low puff cluster with per-puff breathing and drift; 1.5 s loop. Live 3D FX for dust bursts and atmospheric puffs.",
     "Used automatically when present; the 2D textures/fx_dust.png sprite remains the fallback.", "fx effect dust cloud smoke 3d model glb animated"),
    ("models/fx/hazard_lava.glb", "Lava pool hazard — 3D hazard model",
     "Animated 3D GLB lava pool: ink-outlined orange dome (1.0 × 0.8 m) with dark-red crust plates, bright molten core, rising glow bubbles and rim droplets; 1.0 s churn loop. Live 3D visual for lava vents, the Throne Room hazard and Floor is Lava zones.",
     "Used automatically when present; the 2D textures/hazard_lava.png quad remains the fallback.", "hazard lava fire pool 3d model glb animated"),
    ("models/fx/hazard_dust.glb", "Dust cloud hazard — 3D hazard model",
     "Animated 3D GLB dust hazard: ink-outlined mound of eleven lavender/lilac spheres with rising motes and glint stars; 1.167 s swirl loop. Live 3D visual for Library dust hazards and Dust Storm slow zones.",
     "Used automatically when present; the 2D textures/hazard_dust.png quad remains the fallback.", "hazard dust cloud slow storm 3d model glb animated"),
    ("models/fx/mess_mud.glb", "Mud puddle — 3D mess model",
     "Animated 3D GLB mud puddle: ink-outlined brown dome (1.0 × 0.78 m) with dark inner puddle, gloss streaks, four rising bubbles and seven rim droplets; 1.0 s bubble loop. Live 3D Room 1 mess / hazard visual.",
     "Used automatically when present; the 2D textures/mess_mud.png decal remains the fallback.", "mess puddle mud courtyard dirt 3d model glb animated"),
    ("models/fx/mess_grease.glb", "Grease puddle — 3D mess model",
     "Animated 3D GLB grease puddle: ink-outlined olive-brown dome with dark inner pool, golden sheen streaks, bubbles and droplets; 1.0 s bubble loop. Live 3D Room 2 mess / slow-slick visual.",
     "Used automatically when present; the 2D textures/mess_grease.png decal remains the fallback.", "mess puddle grease great hall 3d model glb animated"),
    ("models/fx/mess_oil.glb", "Oil puddle — 3D mess model",
     "Animated 3D GLB oil puddle: ink-outlined deep-indigo dome with cyan and lavender iridescent sheen streaks, bubbles and droplets; 1.0 s bubble loop. Live 3D Room 3 mess / oil-slick visual.",
     "Used automatically when present; the 2D textures/mess_oil.png decal remains the fallback.", "mess puddle oil armory 3d model glb animated"),
    ("models/fx/mess_acid.glb", "Acid puddle — 3D mess model",
     "Animated 3D GLB acid puddle: ink-outlined lime-green dome with dark green inner pool, pale-lime gloss streaks, bubbles and droplets; 1.0 s bubble loop. Live 3D Room 4 mess / acid-hazard visual.",
     "Used automatically when present; the 2D textures/mess_acid.png decal remains the fallback.", "mess puddle acid alchemy lab 3d model glb animated"),
    ("models/fx/mess_ink.glb", "Cursed ink puddle — 3D mess model",
     "Animated 3D GLB cursed ink puddle: ink-outlined indigo dome with deep-violet inner pool, lavender and cyan sheen streaks, bubbles and droplets; 1.0 s bubble loop. Live 3D Room 5 mess visual.",
     "Used automatically when present; the 2D textures/mess_ink.png decal remains the fallback.", "mess puddle ink library 3d model glb animated"),
    ("models/fx/mess_slime.glb", "Slime puddle — 3D mess model",
     "Animated 3D GLB slime puddle: ink-outlined green dome with dark green inner pool, pale-green gloss streaks, bubbles and droplets; 1.0 s bubble loop. Live 3D Room 6 mess visual.",
     "Used automatically when present; the 2D textures/mess_slime.png decal remains the fallback.", "mess puddle slime dungeon cellar 3d model glb animated"),
    ("models/fx/mess_gold.glb", "Molten gold pile — 3D mess model",
     "Animated 3D GLB molten gold puddle: ink-outlined gold dome with dark bronze inner pool, bright yellow-white gloss streaks, three coin-like nuggets, bubbles and droplets; 1.0 s bubble loop. Live 3D Room 7 mess visual.",
     "Used automatically when present; the 2D textures/mess_gold.png decal remains the fallback.", "mess puddle gold molten throne room 3d model glb animated"),
]
for rel, title, desc, tip, tags in MODEL_INFO:
    add(rel, title, desc, tip, tags)

# --- Textures: floors & walls ---
THEME_DESC = {
    "courtyard": ("Courtyard floor — Cobweb Flagstones", "Cobweb Flagstones tile: three staggered rows of rounded grey and slate-blue flagstones with thick dark mortar, cracks, chipped edges and mottled shading; quarter cobwebs fan from all four corners (wrapping the seam) with wispy central webs, dusty nests and five small bone inlays. Tinted cool grey in Room 1.", "Floor 1 / Courtyard; 512 px seamless tile, UV-scaled ~10.5 × 6.4 in arena; generated by tools/generate_floor_structures.py."),
    "great_hall": ("Great Hall floor — Timber Plank Decking", "Timber Plank Decking tile: six rows of staggered horizontal oak planks with dark seams, top-edge highlights, wavy grain, knots and paired iron nail heads; forged iron spikes driven into the boards and straw piled in the top-right/bottom-left corners (wrapping the seam). Room 2 floor.", "Floor 2 / Great Hall; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
    "armory": ("Armory floor — Rust Rivet Plates", "Rust Rivet Plates tile: 2×2 heavy blue-grey steel plates with deep seams, bevel highlights, brushed scratches and four raised corner rivets per plate; rust patches hug the plate edges and corners. Two vent plates (louver + mesh grid). Room 3 floor.", "Floor 3 / Armory; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
    "alchemy_lab": ("Alchemy Lab floor — Toxic Slime Puddles", "Toxic Slime Puddles tile: irregular rounded slate cobbles (some merged into wide slabs) with dark outlines, cracks and mottling; purple toxic slime fills the left channels and yellow-green slime the right channels, with five open pools with glossy highlights and bubbles, slime spills and droplets. Room 4 floor.", "Floor 4 / Alchemy Lab; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
    "royal_library": ("Royal Library floor — Mana Rune Mosaic", "Mana Rune Mosaic tile: interlocking circular rune medallions (large stone-ringed discs with cyan rune bands and a central glowing rune, smaller medallions on edge midpoints) plus diamond rune tiles over a diagonal slate mosaic; 14 glowing rune glyphs. Room 5 floor.", "Floor 5 / Royal Library; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
    "dungeon_cellar": ("Dungeon Cellar floor — Bone Catacomb Tiles", "Bone Catacomb Tiles tile: 3×3 dark slate stone tiles with carved inner grooves, chipped edges, pits, cracks and etched corner ornaments; raised bone-cream inlays of diagonal/vertical long bones, skulls and forked wishbones in a repeating 3×3 relief pattern. Room 6 floor.", "Floor 6 / Dungeon Cellar; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
    "throne_room": ("Throne Room floor — Guild Banner Carpet", "Guild Banner Carpet tile: grey flagstone base with a deep-red woven carpet runner centered on the tile, ragged torn edges with notches, twin gold braided border bands, thin inner gold trim, repeating gold guild crests at the seam, fabric folds, scuffs and dust wear. Room 7 floor.", "Floor 7 / Throne Room; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
    "infinite": ("Mode 08 Infinite floor — Ember Forged Grates", "Ember Forged Grates tile: dark warm stone-block surround with a large centered iron forge grate — riveted corner caps, beams with bolts and 3×3 square bars over glowing orange/yellow ember cells with warm bloom on the surrounding blocks. Base floor for Mode 08 before theme rotation.", "Floor 8 / 0xTREAM Infinite; 512 px seamless tile, generated by tools/generate_floor_structures.py."),
}
for key, (title, desc, tip) in THEME_DESC.items():
    add(f"textures/floor_{key}.png", title, desc, tip + " Keep it a seamless 512 px tile; colour comes from RoomConfig.floor_tint.", f"floor tile {key} theme")

WALL_DESC = {
    "courtyard": "Cool grey-green stone block wall with heavy mortar, cracks, scattered moss-green patches and staggered large blocks. Wraps the back and side walls in Room 1.",
    "great_hall": "Warm vertical oak planks with dark gaps, wood-grain lines and gold nail heads. Back/side wall in Room 2.",
    "armory": "Blue-grey riveted steel wall panels with brushed marks, rivets and rust-orange blotches. Room 3 wall.",
    "alchemy_lab": "Dark indigo-violet stone wall with large blocks and green/purple chemical stains. Room 4 wall.",
    "royal_library": "Full wall of dark wooden bookshelves packed with multicolored book spines, gold spine bands and small skull/star ornaments. Room 5's signature back wall.",
    "dungeon_cellar": "Rough dark slate stone block wall with teal damp stains and thousands of cracks. Room 6 wall.",
    "throne_room": "Deep crimson-burgundy stone block wall with gold accent patches. Room 7 wall.",
    "infinite": "Dark purple metal/tech panels with rivets, violet seams and rust-orange accents. Base wall for Mode 08.",
}
for key, desc in WALL_DESC.items():
    add(f"textures/wall_{key}.png", f"{key.replace('_', ' ').title()} wall (legacy tile)", desc + " Legacy 512 px seamless tile — kept on disk as the automatic fallback when the modular wall atlas below is absent.", "512 px seamless tile applied to the 3D back/side walls; tinted by RoomConfig.wall_tint. No green screen. Fallback only: the arena now uses wall_atlas_<theme>.png when present.", f"wall {key} theme legacy fallback")

WALL_ATLAS_DESC = {
    "courtyard": ("Courtyard wall atlas", "2×2 bay atlas of cool grey-green stone bricks: plain mossy bay, big ivy cluster + cracked block, round-arched barred window with warm candle glow, stone wall lantern over a mossy ledge.", "Round-arched window, wall lantern, ivy and moss patches"),
    "great_hall": ("Great Hall wall atlas", "2×2 bay atlas of warm vertical oak planks with gold nail heads: plain bay with woven roundels, hanging purple shield with crossed mops, glowing round stained-glass window with gold sill, twin candelabra with a leaf garland.", "Crossed-mop shield, stained-glass window, candelabra"),
    "armory": ("Armory wall atlas", "2×2 bay atlas of riveted blue-grey steel plates: plain bay with stencil chevrons, crossed swords over a round shield, arrow-slit window with cool daylight, crossed axes over a round target.", "Swords + shield, arrow slit, crossbow target"),
    "alchemy_lab": ("Alchemy Lab wall atlas", "2×2 bay atlas of violet stone bricks with glowing crystal veins: plain bay with rune glows, shelf of three bubbling flasks, giant crystal cluster inside a rune ring, copper pipework with a glowing valve.", "Bubbling flasks, crystal cluster, copper pipes"),
    "royal_library": ("Royal Library wall atlas", "2×2 bay atlas of dark wood bookshelves: full bookshelf wall, arched stained-glass reading window, reading alcove with globe + book stack + candle, and a framed quill-and-ink plaque.", "Reading window, globe alcove, quill plaque"),
    "dungeon_cellar": ("Dungeon Cellar wall atlas", "2×2 bay atlas of dark slate bricks: plain bay with tally scratches, small barred window with teal moonlight and moss drips, heavy chains + gold padlock, teal torch sconce in an iron ring.", "Barred moonlit window, chains + padlock, teal sconce"),
    "throne_room": ("Throne Room wall atlas", "2×2 bay atlas of plum stone with a gold trim line: plain bay with sparkles, pointed gothic stained-glass window, royal crest (crown, shield, crossed sceptres), velvet swag with twin candelabra.", "Gothic stained glass, royal crest, velvet swag"),
    "infinite": ("Mode 08 Infinite wall atlas", "2×2 bay atlas of indigo metal panels: plain bay with neon pixel tiles, glowing cyan/magenta portal ring, pixel heart-coin neon sign, magenta hazard chevrons over a vent.", "Portal ring, neon pixel sign, hazard chevrons"),
}
for key, (title, desc, feats) in WALL_ATLAS_DESC.items():
    add(f"textures/wall_atlas_{key}.png", title, desc + f" Four 512 px bays in a 1024×1024 atlas (0 = plain, 1–3 = features: {feats}); features sit in the upper area so props and banners never cover them.", "1024×1024 RGBA atlas, 2×2 grid of 512 px bays; arena maps one bay per wall panel via uv1_scale/uv1_offset; tinted by RoomConfig.wall_tint. Generated by tools/generate_arena_art.py.", f"wall atlas {key} theme bays modular")

# --- Expanded arena floor kit ---
add("textures/floor_variation.png", "Floor variation overlay", "Seamless RGBA overlay tiled across the whole floor at constant world density (24×18 m): soft mottle stains, subtle cracks, scuffs, small ink-outlined pebbles, muted moss tufts, a few sparkles and faint ring marks. Breaks up tiling repetition in every room.", "1024×768 RGBA seamless overlay drawn under rugs, medallions and border strips; optional at runtime (hidden when absent). Generated by tools/generate_arena_art.py.", "floor overlay variation cracks pebbles seamless arena")
add("textures/floor_border_strip.png", "Playable border strip", "Tiled RGBA border strip for the playable rectangle: ink/gold rails, plum stone slabs, gold medallions with cyan/cream stars alternating with chain links. Mirrored top-to-bottom so the same strip works on all four sides. Marks the edge of the playable arena.", "512×202 RGBA, tiled every 2.4 m along 0.95 m wide runs; symmetric in V. Generated by tools/generate_arena_art.py.", "floor border strip edge arena kit")
add("textures/floor_border_corner.png", "Playable border corner", "Corner block for the playable border: gold outer rail matching the strip, plum stone field, gold studs and an 8-point teal/cream star boss.", "256×256 RGBA, laid at the four corners of the playable rectangle. Generated by tools/generate_arena_art.py.", "floor border corner edge arena kit")

MEDALLION_DESC = {
    "courtyard": ("Courtyard floor medallion", "Round stone medallion with an 8-point compass star, moss-green gems, moss patches and the mop emblem at its centre. Laid in the arena centre of Room 1.", "courtyard moss compass medallion"),
    "armory": ("Armory floor medallion", "Riveted steel dial with 12 radial panels, rivets, crossed greatswords and a round mop shield boss inside a gold rim. Laid in the arena centre of Room 3.", "armory shield swords steel medallion"),
    "alchemy_lab": ("Alchemy Lab floor medallion", "Arcane octagram with glowing rune lights, glyph arrows and a giant bubbling potion flask at the centre. Laid in the arena centre of Room 4.", "alchemy flask rune octagram medallion"),
    "royal_library": ("Royal Library floor medallion", "Wood tonneau with eight outlined pages/petals, gem studs, and an open book with a quill at its centre. Laid in the arena centre of Room 5.", "library book quill wood medallion"),
    "dungeon_cellar": ("Dungeon Cellar floor medallion", "Iron drainage wheel with chains, rivets, teal rune lights and a glowing keyhole seal at its centre. Laid in the arena centre of Room 6.", "cellar drain keyhole iron medallion"),
}
for key, (title, desc, tags) in MEDALLION_DESC.items():
    add(f"textures/floor_medallion_{key}.png", title, desc, "1024×1024 RGBA (transparent corners), laid at 12.5×12.5 m in the arena centre for themes without a rug; optional at runtime. Generated by tools/generate_arena_art.py.", f"floor medallion {key} {tags}")

# --- Rugs ---
add("textures/rug_great_hall.png", "Great Hall rug", "Wide warm brown-and-gold runner: ink-outlined gold outer border with triangle hem, omega-link trim, alternating mop-diamond and star roundel medallions linked by gold oval chain rings, corner rosettes and gold fringe tassels on both short ends. Laid at 15.5×4.2 m in the centre of the Great Hall arena.", "1848×504 RGBA transparent overlay (reworked from the 1024×256 runner), used via RoomConfig.rug_texture. Generated by tools/generate_arena_art.py.", "rug great_hall overlay runner")
add("textures/rug_throne_room.png", "Throne Room rug", "Crimson-and-gold royal runner: gold outer border, deep crimson field, alternating crown roundels and sparkle diamonds linked by gold oval chain rings, corner rosettes and gold fringe tassels. Laid at 15.5×4.2 m in the centre of the Throne Room arena.", "1848×504 RGBA transparent overlay (reworked from the 1024×256 runner), used via RoomConfig.rug_texture. Generated by tools/generate_arena_art.py.", "rug throne overlay runner")
add("textures/rug_infinite.png", "Mode 08 Infinite rug", "Violet futuristic runner with glowing cyan/magenta rails, neon pixel pips along the hem, star nodes and pixel-chip pips linked by magenta chain links, corner diamonds and cyan fringe tassels. Laid at 15.5×4.2 m in the centre of the Mode 08 arena.", "1848×504 RGBA transparent overlay (reworked from the 1024×256 runner), used via RoomConfig.rug_texture for Mode 8's starting theme. Generated by tools/generate_arena_art.py.", "rug infinite overlay neon runner")

# --- Props ---
PROPS = [
    ("prop_alembic", "Alchemy alembic prop", "Sculpted 3D alchemy alembic prop: stepped walnut stand with gold trim and feet; steel retort post with gold cap, arm and clamp ring; big round boiling flask with glowing green potion, darker brew swirl ring and glossy sheen; glass neck with gold collar and pale lip; small purple flask with gold lip and lilac sheen; curved glass delivery tube with a 3-ring condenser, gold drip collar and dripping potion; green catch vial, rising bubbles and a gold sparkle. Approved 3D isometric render (512x512); Room 4 prop and reusable lab decoration in Mode 8.", "lab alchemy alembic flask potion 3d sculpted"),
    ("prop_anvil", "Anvil prop", "Sculpted 3D anvil prop: stepped plinth, waisted neck with purple rune plaques and gold stars front and back, purple side gems in gold bezels, polished top plate with an inlaid gold star and purple gem, curved horn with gold collar and heel. Approved 3D isometric render (512×512) replacing the placeholder baseline.", "anvil prop stack review 3d sculpted"),
    ("prop_banner", "0xTREAM wall banner", "Sculpted 3D 0xTREAM hanging wall banner prop: horizontal rod with gold round finials, collar rings and hanging loops; swallowtail purple cloth with a gold outer border on both sides, raised darker/lighter fold ribs, thin gold inner trim following the swallowtail V, a raised circular gold mop emblem with three strands and a gold four-point star. Approved 3D isometric render (512x512); default wall decoration: three hung along the back wall in every arena, with boss name text handled separately by the HUD.", "banner wall flag emblem 3d sculpted"),
    ("prop_barrel", "Wooden barrel prop", "Sculpted 3D barrel prop: bulging staved oak body, raised rim and recessed lid rings, two iron hoops, plank seams, gold-rimmed purple bung with gold sparkle and gold rim studs. Approved 3D isometric render (512×512); side/back clutter in Courtyard, Great Hall, Armory, Alchemy Lab, Cellar and Mode 8.", "barrel wood prop 3d sculpted"),
    ("prop_bones", "Bone pile prop", "Sculpted 3D bone pile prop: cream skull with cranium sheen, bone cheeks and jaw with ink mouth line and tooth grooves, inverted-triangle nose cavity, dark eye sockets with glowing cyan pupils; two crossed knuckled long bones (front and back layers), a smaller front rib bone and a rubble layer of bone fragments. Approved 3D isometric render (512x512); Cellar prop, also used as library/back-row clutter.", "bones skull cellar prop 3d sculpted"),
    ("prop_bookshelf", "Bookshelf prop", "Sculpted 3D bookshelf prop: wooden carcass with side panels, plinth, cornice and two shelves; 18 colour-coded books in three rows with gold spine bands and a star-marked purple tome; ornate archive crest on top with a gothic arch tablet, purple inlay, gold star, scroll volutes, purple gems and ball finials. Approved 3D isometric render (512×512); prop for Royal Library, Alchemy Lab (weight 3) and Mode 8's default prop line-up.", "bookshelf books library prop 3d sculpted"),
    ("prop_cauldron", "Skull cauldron prop", "Sculpted 3D cauldron prop: deep round pot on three chunky legs with gold hooves, double rim with gold studs, glowing green brew with swirl rings, two floating bubbles, curling pale alchemical gas wisps and detached puffs, skull emblem on the front and a gold belt ring with a purple gem. Approved 3D isometric render (512×512); prop for Alchemy Lab, Cellar and Mode 8.", "cauldron alchemy skull green gas bubbles prop 3d sculpted"),
    ("prop_crate", "Wooden crate prop", "Sculpted 3D wooden shipping crate prop: round-cornered oak body with dark plank seams on all sides, corner posts and top/bottom rails, diagonal X braces on front, back, left and right faces, silver nails, raised lighter lid with inset panel and purple corner caps, gold shipping label plate with inner face and ink star, purple front stripe. Approved 3D isometric render (512x512); common side prop across rooms.", "crate box wood prop 3d sculpted"),
    ("prop_gargoyle", "Gargoyle statue prop", "Sculpted 3D stone gargoyle statue prop: stepped stone pedestal with purple rune plaque, gold star and gold studs; crouching torso with lighter chest, planted front limbs with paws and dark claws; folded layered wings with dark outer extrude, stone main wing, light inner panel and rib; curled segmented tail; big round head with glowing amber eyes, stone snout, open ink mouth with four fangs, long pointed horns and a green moss patch. Approved 3D isometric render (512x512); decorative prop in Courtyard, Cellar, Throne Room and Mode 8.", "gargoyle statue stone prop 3d sculpted"),
    ("prop_gold_pile", "Treasure pile prop", "Crisp repainted treasure pile: rounded wooden chest with dark recess, gold corner brackets, three faceted gems and a spilling pile of gold coins with sparkles. Throne Room prop and a bonus prop in Mode 8.", "gold treasure chest coins prop"),
    ("prop_pillar", "Stone pillar prop", "Crisp repainted fluted stone column with two-tier base plinth, capital and top slab, cel-shaded grooves, moss base and gold studs. Two tall pillars frame the left and right corners of every arena (in addition to the 3D pilasters along the back wall).", "pillar column stone prop"),
    ("prop_table", "Banquet table prop", "Crisp repainted wooden feast table with red-and-gold runner, roast turkey, candles with flames, goblets, pie and bread. Theme prop for the Great Hall.", "table feast food hall prop"),
    ("prop_throne", "Throne prop", "Sculpted 3D gothic throne prop: tall layered backrest with outer dark-red arch and raised crimson inner arch, sculpted shoulder bulges, gold crown star finial and shoulder stars, purple/gold rosette emblem, recessed tufted cushion, thick armrests with gold pads and purple inlays, and a stepped wooden base with purple/gold inlays. Approved 3D isometric render (512×512); hero prop for the Throne Room.", "throne chair gold red prop 3d sculpted"),
    ("prop_torch", "Standing torch prop", "Crisp repainted standing torch: wooden shaft, flared pedestal with gold trim, iron brazier with layered cartoon flame, rune band and embers. Placed at every other back-wall pilaster and three per side wall in the expanded arena; each has a glow sprite and the nearest four torches to the camera keep an active OmniLight3D.", "torch flame light prop"),
    ("prop_treasure_chest", "Treasure chest prop", "Sculpted 3D treasure chest prop: wooden body with purple painted panels front, sides and back, gold feet and corner studs, thick gold lip band, barrel-vault lid with four wrap-around gold hoops, gold star badge with purple gem, gold lock plate with purple inlay and ink keyhole, and side carrying handles. Approved 3D isometric render (512×512) replacing the placeholder baseline.", "treasure chest prop stack review 3d sculpted"),
    ("prop_weapons_rack", "Weapons rack prop", "Crisp repainted wooden rack holding a poleaxe/halberd, sword, axe, shield and gold star crest. Hero prop for the Armory.", "weapons rack armory prop"),
]
for name, title, desc, tags in PROPS:
    add(f"textures/{name}.png", title, desc, "Billboard prop (trimmed transparent PNG). Keep roughly the same proportions so placement in _build_decor still reads well.", tags)

# --- Messes & hazard zones ---
MESSES = [
    ("mess_mud", "Mud puddle", "Glossy mud-brown splat with a darker inner pool, tan highlight, droplets and two embedded bones. Courtyard mess to clean and Room 1 hazard pool.", "Room 1 / Courtyard; also the courtyard hazard texture."),
    ("mess_grease", "Grease puddle", "Golden-brown grease splat with tan highlights, droplets and glints. Great Hall mess, slow-slick hazard, and the landing effect of The Feast Beast's grease rain.", "Room 2 / Great Hall; Falling Anvils / greased floor chat modifiers."),
    ("mess_oil", "Oil puddle", "Dark indigo-black oil splat with cyan and violet rainbow sheen, droplets and a small moon-shaped glint. Armory mess and oil-slick hazard; also reused for Armory/Infinite visuals.", "Room 3 / Armory."),
    ("mess_acid", "Acid puddle", "Bright lime-green bubbling splat with lighter highlights, purple accent bubbles and droplets. Alchemy Lab mess; base texture for acid pools and Professor Boils' flask rain hazards; Mode 8 base mess texture.", "Room 4 / Alchemy Lab; acid hazards."),
    ("mess_ink", "Cursed ink puddle", "Blue-violet magical ink splat with bright lavender highlights, droplets and cyan glints. Royal Library mess and base texture for its dust-styled hazards.", "Room 5 / Royal Library."),
    ("mess_slime", "Slime puddle", "Green bubbling slime splat with lighter highlights and droplets. Dungeon Cellar mess to clean (the Cellar's ambient enemy hazard is rat swarms).", "Room 6 / Dungeon Cellar."),
    ("mess_gold", "Molten gold pile", "Molten-gold splat with bright yellow highlights and embedded gemstone coins. Throne Room mess and gold-themed hazard accent.", "Room 7 / Throne Room."),
]
for name, title, desc, tip in MESSES:
    add(f"textures/{name}.png", title, desc, tip + " Ground-plane transparent PNG (512×384).", "mess puddle clean hazard")

add("textures/hazard_lava.png", "Lava pool hazard", "Orange-red molten lava puddle with a bright glowing core, golden highlights and sparkle glints. Visual for Floor is Lava vents (chat prank), the Throne Room's `hazard_texture`, and lava zones.", "Used as an additive ground quad inside hazard zones. Keep a hot center and readable edge.", "hazard lava fire prank")
add("textures/hazard_dust.png", "Dust cloud hazard", "Pale violet-grey translucent dust puddle/cloud with soft highlights and sparkles. Visual for Royal Library dust hazards and the Dust Storm chat prank's slow zones.", "Used as tinted ground quads. Can be replaced with a softer Wispy cloud as long as the oval footprint stays readable.", "hazard dust slow cloud prank")

# --- FX ---
FX_INFO = [
    ("fx_shadow", "Blob shadow", "Soft radial dark ellipse (transparent PNG, 128 px) used under every character and prop to ground them on the floor plane.", "Tint/scale are applied per entity; keep it soft-edged and neutral black."),
    ("fx_glow", "Glow sprite", "White radial glow sprite used additively and colour-tinted for torch halos, projectile halos, boss phase auras, impacts, ambient motes and menu background glows.", "Keep white and soft so modulate/colour tinting works everywhere."),
    ("fx_ring", "Shockwave / shield ring", "White soft-edged ring used additively for the Bucket Slam shockwave, Mop Spin pulse, boss spawn/phase burst, shield bubble and impact rings.", "Keep it circular and centred; transparency is animated per instance."),
    ("fx_telegraph", "Telegraph disc", "White warning disc with a bright rim and translucent body (256 px), tinted red/gold/purple for all ground attack warnings: boss slams, falling anvils, flask rain, lava vents and summons.", "Any colour works because it is tinted in code; keep the rim stronger than the interior."),
    ("fx_slash", "Mop slash arc", "Layered crescent slash (dark violet, lavender, white core, sparkle) used for the janitor's Mop Combo swings, Bucket Combo bash/shockwave (gold tint) and Mop Spin effects.", "Billboard additive sprite. Keep an arc shape with a bright leading tip."),
    ("fx_bubble", "Soap bubble", "Soap bubble with translucent fill, highlight arc and violet glint. Used by Soap Dash trails, cleaning feedback bubbles and Alchemy Lab ambient particles.", "Keep it translucent with a crisp white highlight."),
    ("fx_spark", "Spark / projectile core", "Four-point white sparkle with a warm outline. Used as the bright core of hostile projectiles and for impact sparks in bursts.", "Tinted per projectile/effect colour in code."),
    ("fx_flame", "Cartoon flame", "Orange/yellow/white cartoon flame sprite (128×160) with dark outline. Embedded into the prop_torch illustration during generation; also available as a standalone flame FX.", "Keep the cartoon outline style. Not loaded directly at runtime except as part of the torch source art."),
    ("fx_dust", "Soft dust cloud sprite", "Blurred cluster of pale cloud puffs (256×160). Standalone atmospheric FX asset generated for dust clouds; the live dust hazards currently use hazard_dust.png, so this file is spare / available for future FX.", "Transparent PNG; suitable for smoke, dust bursts or footstep puffs."),
]
for name, title, desc, tip in FX_INFO:
    add(f"textures/{name}.png", title, desc, tip, "fx effect particle overlay")

# --- UI ---
UI_ICONS = [
    ("icon_spin", "Mop Spin icon", "Purple swirling ring with a wooden mop and lavender/white strands. Ability button for Mop Spin (`Q`), and icon for Quick Wrists, Wide Spin, Mop Frenzy and Wide Spin chat offers.", "ability cooldown mop spin purple"),
    ("icon_bucket", "Bucket Slam icon", "Tilted silver bucket with a gold star crest, impact motion lines and glow. HUD slot for the right-click Bucket Combo and the Bucket Slam ability (`E`); icon for Heavy Bucket, Thick Bucket and Rustproof Bucket.", "ability cooldown bucket slam combo gold"),
    ("icon_soap", "Soap Dash icon", "Tilted cyan soap bar with embossed bubbles, speed streaks and floating bubbles. Ability button for Soap Dash (`Space`); icon for Extra Suds, Slippery When Clean and Turbo Soap.", "ability cooldown soap dash cyan"),
    ("icon_mop", "Mop icon", "Diagonal wooden mop with lavender strands. HUD slot for the left-click Mop Combo; icon for Heavy Mop, Long Handle, Big Bonk and CEO Severance Package.", "upgrade mop weapon combo icon"),
    ("icon_coin", "Coin icon", "Gold coin with a star emboss and sparkle. Gold counter, coin pickups, Overtime Pay modifier and Golden Spatula perk.", "currency gold coin icon"),
    ("icon_heart", "Heart icon", "Red heart with a pink highlight. Health bar icon, heal pickups, Healing Suds modifier and Union Health Plan upgrade.", "health heart icon"),
    ("icon_xp", "XP gem icon", "Faceted purple crystal gem with a white sparkle. XP bar icon, XP pickups and Speed Reader perk.", "xp gem level icon"),
    ("icon_dirt", "Dirt icon", "Brown mud splat with bubbles, droplets and a gold cleaning sparkle. Dirt Cleaned meter, Clean Freak modifier and Elbow Grease upgrade.", "dirt clean icon"),
    ("icon_viewers", "Viewers / eye icon", "Cream eye with a violet iris, dark pupil and cyan glint. Live viewer count in the top bar and chat header; Night Vision perk icon.", "viewers eye chat icon"),
    ("icon_skull", "Skull icon", "Cream skull with orange glowing eyes and cracked forehead. Icon on every summon/chaos chat card (Sub-Train Swarm, Elite Reinforcements, Overdue Books), ready for boss/defeat UI.", "skull danger chaos icon"),
    ("icon_chat", "Live Chat bubble icon", "Violet speech bubble with three dark dots, a gold sparkle and triple-layer outline. Live Chat header and Credits modal icon.", "chat bubble icon"),
    ("icon_clock", "Clock icon", "Cream-faced analog clock with gold bell/stand, ink hands and violet centre. Main timer plaque in the HUD, and icon for cooldown upgrades (Swirl Practice, Bucket Reflex).", "time clock icon"),
    ("icon_boot", "Winged boot icon", "Brown leather boot with white wings and gold buckle. Rubber Boots perk and Fresh Socks upgrade.", "boot speed perk icon"),
    ("icon_shield", "Shield icon", "Violet heraldic shield with a gold star crest and dark inner shield. Thick Apron upgrade icon.", "shield armor upgrade icon"),
    ("icon_magnet", "Magnet icon", "Red horseshoe magnet with pale steel pole tips and a soft pink highlight. Magnet Mop upgrade and Night Vision perk icon.", "magnet pickup upgrade icon"),
    ("icon_star", "Star icon", "Golden four-point star with bright centre and dark outline. Mode 08 menu banner icon, Stable Formula perk / default perk icon, and general accent sparkle.", "star gold perk icon"),
    ("icon_xp_gain", "XP boost icon", "Three stacked upward chevrons in lavender, violet and cyan. Lucky Bucket upgrade icon.", "xp gain upgrade icon"),
    ("icon_lock", "Lock icon", "Slate-violet padlock with a pale shackle and keyhole. Locked room rows on the main menu room board.", "lock locked room icon"),
    ("icon_check", "Checkmark icon", "Bold green check mark with dark outline. Finished status icon in the asset style; currently unused in the live UI (spare for confirmations/status screens).", "check confirm icon spare"),
    ("icon_arrow", "Arrow icon", "Chunky gold right-pointing arrow with dark ink outline and cel-shaded facets. Shown on unlocked room rows in the room board; spare for navigation.", "arrow next room icon"),
    ("icon_fire", "Fire hazard icon", "Orange/yellow cartoon flame with dark outline. Icon on every prank chat card (Floor is Lava!, Falling Anvils, Greased Floor, Dust Storm, Tax Audit, Double Trouble).", "fire prank hazard icon"),
]
for name, title, desc, tags in UI_ICONS:
    add(f"ui/{name}.png", title, desc, "Trimmed transparent PNG loaded by path in UI scripts/data catalogs. Source sizes vary: 64 px (arrow), 96 px (check, lock, viewers), 112 px (skull), 128 px, or 160 px (bucket, soap, spin).", tags)

add("ui/icon.png", "Application icon (PNG)", "256 px app icon: the janitor portrait on a rounded purple tile with dark outline. Used as the project icon, window icon and web export favicon.", "Square 256 px RGBA PNG; referenced by project.godot and export_presets.cfg.", "app icon favicon logo")
add("ui/icon.ico", "Windows application icon (ICO)", "Multi-resolution Windows icon (16, 24, 32, 48, 64, 128, 256 px) generated from icon.png. Embedded into DungeonCorp.exe by the Windows export preset.", "If icon.png changes, regenerate icon.ico from it before exporting Windows.", "windows ico icon exe")
add("ui/portrait_janitor.png", "Janitor HUD portrait", "256 px rounded portrait: tired janitor face with pot helmet and gold badge, band-aid and purple rays on a violet background. Top-left HUD portrait and reused in the victory credits panel.", "Keep the rounded-corner transparent mask; it overlays the HUD panel edge.", "portrait hud character")
add("ui/menu_bg.png", "Main menu backdrop", "A clean 1886×1061 capture of the Royal Library arena with the HUD hidden and bot gameplay running. The menu lays dark gradient panels and glows over it, so it reads as a dim diorama behind the room board.", "Replace with a fresh gameplay capture (ideally 1920×1080) or bespoke key art; leave the right side uncluttered since the room board covers it.", "menu background library capture")

# --- Audio ---
AUDIO_INFO = {
    "menu_theme": ("Velvet Dread — menu theme music", "Chill psychedelic dark soul, 82 BPM, 16 bars (46.8 s), D minor: FM Rhodes chords with tape wow/flutter (Dm9–Gm9–Bbmaj7–A7#9), phaser-wobbled Mellotron strings, a wordless synth choir entering bar 5 and a sparse Mello melody. Plays on the main menu.", "music loop menu ambient dark soul"),
    "shift_loop": ("Smoke Break Shuffle — shift music loop", "Chill, swung trip-hop dark-soul dungeon-shift groove, 96 BPM, 16 bars (40.0 s), D minor: dusty soft kick, rim and brushed snare, swung hats and shaker, congas/tambourine, round sliding sub bass and Rhodes comping. Plays throughout campaign shifts and Short Shift previews.", "music loop shift campaign trip-hop"),
    "boss_loop": ("Overtime Ritual — Boss Overtime music loop", "Progressive psytrance with a dark-soul core, 132 BPM, 24 bars (43.6 s), D minor: punchy four-on-the-floor psy kick, rolling 16th psy bassline (3-3-2 offbeat pattern, octave pops, filter opening through the build), dense arpeggios, snare/clap and hats. Plays during Boss Overtime.", "music loop boss urgent psytrance"),
    "infinite_loop": ("Endless Hallucination — Mode 08 Infinite music loop", "Hypnotic modal psych-soul groove, 104 BPM, 16 bars (36.9 s), A minor drone: tanpura-like saw pad, Am9–Fmaj7#11–Dm9–G13sus pads under a slow resonant low-pass opening and 4-stage phaser, plus echoing sitar-like plucks. Plays in 0xTREAM Infinite.", "music loop infinite synthwave hypnotic"),
    "sfx_swing": ("Mop swing SFX", "Short filtered-noise whoosh with a rising whistle; played with slight random pitch on every Mop Combo swing.", "sfx whoosh mop"),
    "sfx_hit": ("Hit SFX", "Punchy low thump plus click noise; plays when mop/spin/slam/dash damage connects.", "sfx hit impact"),
    "sfx_hurt": ("Player hurt SFX", "Descending buzzy saw growl with a noise transient; plays when the janitor takes non-DoT damage.", "sfx hurt damage"),
    "sfx_dash": ("Soap Dash SFX", "Airy noise sweep with a rising sine whoosh; plays when Soap Dash activates.", "sfx dash soap movement"),
    "sfx_spin": ("Mop Spin SFX", "Tremolo-modulated noise whoosh with a rising tone; plays on Mop Spin.", "sfx spin mop ability"),
    "sfx_slam": ("Slam / anvil SFX", "Deep sub-bass drop with noise burst and a metallic ring. Used by Bucket Slam, boss ground slams, rain impacts and anvil landings.", "sfx slam impact ability"),
    "sfx_clean": ("Clean sparkle SFX", "Three rising chime notes with overtones; plays when a mess is fully cleaned.", "sfx clean sparkle"),
    "sfx_coin": ("Coin pickup SFX", "Bright two-note ping (E6 → B6) with bell overtone; plays when a gold pickup is collected.", "sfx coin pickup"),
    "sfx_xp": ("XP pickup SFX", "Quick rising blip; plays when an XP gem is collected.", "sfx xp pickup"),
    "sfx_levelup": ("Level-up SFX", "Four-note rising chime arpeggio (C5 E5 G5 C6); plays when the janitor levels up.", "sfx levelup jingle"),
    "sfx_upgrade": ("Upgrade picked SFX", "Five-note faster rising arpeggio (G4 C5 E5 G5 C6); plays when an upgrade card is chosen.", "sfx upgrade pick"),
    "sfx_vote_open": ("Chat poll opened SFX", "Two-note alert chime; plays when a new Live Chat vote opens.", "sfx vote poll chat"),
    "sfx_vote_close": ("Chat poll result SFX", "Low thump + bright bell + noise transient; plays when a Live Chat vote resolves.", "sfx vote result chat"),
    "sfx_boss_roar": ("Boss roar / phase SFX", "Deep modulated growl with low noise; plays on boss spawn and again when a boss enters phase 2.", "sfx boss roar phase"),
    "sfx_boss_hit": ("Boss hit SFX", "Short metallic inharmonic clank; throttled feedback while damaging a boss.", "sfx boss hit clank"),
    "sfx_boss_die": ("Boss defeated SFX", "Big low boom, noise burst, descending groan and a late sparkle; plays when a boss dies.", "sfx boss death victory"),
    "sfx_victory": ("Room clear / victory jingle", "Triumphant rising saw arpeggio with a warm sustained pad; plays on room clear and in the victory ending.", "sfx victory jingle"),
    "sfx_defeat": ("Defeat jingle", "Descending four-note saw phrase; plays when the janitor dies or time runs out.", "sfx defeat jingle"),
    "sfx_warn": ("Telegraph warning SFX", "Two-tone low-passed square pulse; plays when bosses or hazards begin telegraphing attacks.", "sfx warn telegraph"),
    "sfx_click": ("UI click SFX", "Tiny bright double-sine pop for menu/overlay button clicks.", "sfx click ui"),
    "sfx_ui_open": ("Modal open SFX", "Soft two-note rising blip; plays when opening the upgrade picker, pause menu or result overlays.", "sfx ui open modal"),
    "sfx_hazard": ("Hazard spawn SFX", "Low wobbling filtered-noise gurgle; plays when ambient slow zones appear.", "sfx hazard ambient"),
    "sfx_death": ("Enemy death SFX", "Noise puff + falling tone; plays when enemies die.", "sfx death enemy"),
    "sfx_spawn": ("Swarm spawn SFX", "Rising sine blip; plays when rat swarms or other summoned packs arrive.", "sfx spawn summon"),
    "sfx_explosion": ("Explosion SFX", "Low boom + noise blast; plays on radial projectile bursts and lava vents.", "sfx explosion burst"),
    "sfx_shield": ("Shield gain SFX", "Sparkling four-partial chime; plays when Thick Bucket grants shield.", "sfx shield buff"),
    "sfx_heal": ("Heal SFX", "Gentle rising chime cluster; plays on heal pickups and Healing Suds.", "sfx heal buff"),
    "sfx_sizzle": ("Damage-over-time sizzle SFX", "Short high-passed noise burst with tremolo; throttled while the janitor stands in acid/lava zones.", "sfx sizzle dot acid"),
}
for fname, info in AUDIO_INFO.items():
    title, desc, tags = info
    add(f"audio/{fname}.wav", title, desc,
        "Synthesized with tools/generate_audio.py. Music loops are looped at runtime by AudioManager; keep filenames stable or update the AudioManager/SFX lookup calls." if not fname.startswith("sfx_") else "Mono 32 kHz 16-bit WAV; SFX names are looked up by AudioManager.play_sfx('<name>') — keep the filename or update callers.",
        tags)

# --- Fonts ---
add("fonts/LilitaOne-Regular.ttf", "Lilita One (display font)", "Bold, chunky rounded display typeface used for the game logo, HUD numbers, headings, buttons, card titles, banners and chat chips.", "Licensed under SIL OFL 1.1. Keep the filename or update the font paths in HUD/menu/victory scripts.", "font heading display")
add("fonts/Nunito-Variable.ttf", "Nunito (body font)", "Humanist sans-serif variable font used for descriptions, chat messages, help copy, settings labels and small UI captions.", "Licensed under SIL OFL 1.1. Keep the filename or update the font paths in HUD/menu/victory scripts.", "font body text")
add("fonts/OFL-LilitaOne.txt", "Lilita One license", "SIL Open Font License 1.1 text for the Lilita One typeface, included as required by the license.", "Keep with the font when redistributing.", "license font ofl")
add("fonts/OFL-Nunito.txt", "Nunito license", "SIL Open Font License 1.1 text for the Nunito typeface, included as required by the license.", "Keep with the font when redistributing.", "license font ofl")

# ---------------------------------------------------------------------------
# Inventory and grouping
# ---------------------------------------------------------------------------

CATEGORIES = ["Sprites", "Models", "Textures", "UI", "Audio", "Fonts"]
CAT_DIR = {"Sprites": "sprites", "Models": "models", "Textures": "textures", "UI": "ui", "Audio": "audio", "Fonts": "fonts"}

# ---------------------------------------------------------------------------
# Curated display order (category -> group -> hand-tuned rank -> natural name)
# ---------------------------------------------------------------------------

ROOM_ORDER = ["courtyard", "great_hall", "armory", "alchemy_lab", "royal_library", "dungeon_cellar", "throne_room", "infinite"]
BOSS_ROOM_ORDER = ["boss_mud", "boss_feast", "boss_clank", "boss_boils", "boss_lich", "boss_bones", "boss_ceo"]
ENEMY_ORDER = [
    "mudling", "moss_slime", "rat",
    "food_scrap", "feast_guard",
    "armor_scrap", "spike_imp", "rust_knight",
    "boil_goblin", "acid_slime", "oil_blob", "dust_wraith",
    "cursed_book", "skeleton", "crypt_skeleton", "bone_brute",
    "gold_slime", "imp_guard", "demon_caster",
]
FX_ORDER = ["fx_slash", "fx_spark", "fx_ring", "fx_telegraph", "fx_bubble", "fx_flame", "fx_dust"]
MESS_ROOM_ORDER = ["mess_mud", "mess_grease", "mess_oil", "mess_acid", "mess_ink", "mess_slime", "mess_gold"]

ORDER = [
    # Sprites: player fallbacks, bosses R1->R7, enemies by room/roster
    ["sprites/janitor.png", "sprites/janitor_anim.png"]
    + [f"sprites/{n}.png" for n in BOSS_ROOM_ORDER]
    + [f"sprites/{n}.png" for n in ENEMY_ORDER],
    # Models: player, bosses R1->R7, enemies, FX, hazards, messes
    ["models/characters/janitor.glb"]
    + [f"models/characters/{n}.glb" for n in BOSS_ROOM_ORDER]
    + [f"models/characters/{n}.glb" for n in ENEMY_ORDER]
    + [f"models/fx/{n}.glb" for n in FX_ORDER]
    + ["models/fx/hazard_lava.glb", "models/fx/hazard_dust.glb"]
    + [f"models/fx/{n}.glb" for n in MESS_ROOM_ORDER],
    # Textures: floors by room, overlay/borders, medallions; walls (atlases then legacy); rugs; props; messes; hazards; FX
    [f"textures/floor_{k}.png" for k in ROOM_ORDER]
    + ["textures/floor_variation.png", "textures/floor_border_strip.png", "textures/floor_border_corner.png"]
    + [f"textures/floor_medallion_{k}.png" for k in ROOM_ORDER if k != "infinite" and k != "great_hall" and k != "throne_room"]
    + [f"textures/wall_atlas_{k}.png" for k in ROOM_ORDER]
    + [f"textures/wall_{k}.png" for k in ROOM_ORDER]
    + ["textures/rug_great_hall.png", "textures/rug_throne_room.png", "textures/rug_infinite.png"]
    + ["textures/prop_banner.png", "textures/prop_torch.png", "textures/prop_pillar.png", "textures/prop_crate.png",
       "textures/prop_barrel.png", "textures/prop_table.png", "textures/prop_weapons_rack.png", "textures/prop_anvil.png",
       "textures/prop_alembic.png", "textures/prop_cauldron.png", "textures/prop_bookshelf.png", "textures/prop_bones.png",
       "textures/prop_gargoyle.png", "textures/prop_throne.png", "textures/prop_gold_pile.png", "textures/prop_treasure_chest.png"]
    + [f"textures/{n}.png" for n in MESS_ROOM_ORDER]
    + ["textures/hazard_lava.png", "textures/hazard_dust.png"]
    + ["textures/fx_shadow.png", "textures/fx_glow.png", "textures/fx_slash.png", "textures/fx_spark.png",
       "textures/fx_ring.png", "textures/fx_telegraph.png", "textures/fx_bubble.png", "textures/fx_flame.png", "textures/fx_dust.png"],
    # UI: app/menu, abilities, HUD/pickups, upgrades/perks, room board/spares
    ["ui/icon.png", "ui/icon.ico", "ui/portrait_janitor.png", "ui/menu_bg.png"]
    + ["ui/icon_spin.png", "ui/icon_bucket.png", "ui/icon_soap.png", "ui/icon_mop.png"]
    + ["ui/icon_coin.png", "ui/icon_heart.png", "ui/icon_xp.png", "ui/icon_xp_gain.png", "ui/icon_dirt.png",
       "ui/icon_viewers.png", "ui/icon_chat.png", "ui/icon_clock.png", "ui/icon_skull.png", "ui/icon_fire.png"]
    + ["ui/icon_boot.png", "ui/icon_shield.png", "ui/icon_magnet.png", "ui/icon_star.png"]
    + ["ui/icon_lock.png", "ui/icon_arrow.png", "ui/icon_check.png"],
    # Audio: music loops then SFX (combat -> abilities -> pickups -> chat/UI -> boss -> hazards/feedback)
    ["audio/menu_theme.wav", "audio/shift_loop.wav", "audio/boss_loop.wav", "audio/infinite_loop.wav"]
    + [f"audio/{n}.wav" for n in [
        "sfx_swing", "sfx_hit", "sfx_hurt", "sfx_death", "sfx_dash", "sfx_spin", "sfx_slam", "sfx_shield",
        "sfx_clean", "sfx_coin", "sfx_xp", "sfx_levelup", "sfx_upgrade", "sfx_heal",
        "sfx_vote_open", "sfx_vote_close", "sfx_click", "sfx_ui_open",
        "sfx_boss_roar", "sfx_boss_hit", "sfx_boss_die", "sfx_victory", "sfx_defeat",
        "sfx_warn", "sfx_hazard", "sfx_spawn", "sfx_explosion", "sfx_sizzle",
    ]],
    # Fonts: typefaces then licenses
    ["fonts/LilitaOne-Regular.ttf", "fonts/Nunito-Variable.ttf", "fonts/OFL-LilitaOne.txt", "fonts/OFL-Nunito.txt"],
]
RANK = {rel: i for lst in ORDER for i, rel in enumerate(lst)}

GROUPS = OrderedDict([
    ("Sprites", [("Player", lambda rel, n: rel in ("sprites/janitor.png", "sprites/janitor_anim.png")),
                 ("Bosses", lambda rel, n: n.startswith("boss_")),
                 ("Enemies", lambda rel, n: True)]),
    ("Models", [("Player", lambda rel, n: rel == "models/characters/janitor.glb"),
                ("Bosses", lambda rel, n: rel.startswith("models/characters/boss_")),
                ("Enemies", lambda rel, n: rel.startswith("models/characters/")),
                ("FX Models", lambda rel, n: rel.startswith("models/fx/fx_")),
                ("Hazards", lambda rel, n: rel.startswith("models/fx/hazard_")),
                ("Messes", lambda rel, n: rel.startswith("models/fx/mess_"))]),
    ("Textures", [("Floors", lambda rel, n: n.startswith("floor_")),
                  ("Walls", lambda rel, n: n.startswith("wall_")),
                  ("Rugs", lambda rel, n: n.startswith("rug_")),
                  ("Props", lambda rel, n: n.startswith("prop_")),
                  ("Messes", lambda rel, n: n.startswith("mess_")),
                  ("Hazards", lambda rel, n: n.startswith("hazard_")),
                  ("FX Sprites", lambda rel, n: n.startswith("fx_"))]),
    ("UI", [("App, Portrait & Menu", lambda rel, n: n in ("icon.png", "icon.ico", "portrait_janitor.png", "menu_bg.png")),
            ("Ability Icons", lambda rel, n: n.startswith("icon_") and n in ("icon_spin.png", "icon_bucket.png", "icon_soap.png", "icon_mop.png")),
            ("HUD & Pickup Icons", lambda rel, n: n in ("icon_coin.png", "icon_heart.png", "icon_xp.png", "icon_xp_gain.png", "icon_dirt.png",
                                                         "icon_viewers.png", "icon_chat.png", "icon_clock.png", "icon_skull.png", "icon_fire.png")),
            ("Upgrade & Perk Icons", lambda rel, n: n in ("icon_boot.png", "icon_shield.png", "icon_magnet.png", "icon_star.png")),
            ("Room Board & Spares", lambda rel, n: True)]),
    ("Audio", [("Music Loops", lambda rel, n: n in ("menu_theme.wav", "shift_loop.wav", "boss_loop.wav", "infinite_loop.wav")),
               ("Sound Effects", lambda rel, n: n.startswith("sfx_"))]),
    ("Fonts", [("Typefaces & Licenses", lambda rel, n: True)]),
])
GROUP_INDEX = {cat: {g: i for i, (g, _) in enumerate(groups)} for cat, groups in GROUPS.items()}


def classify(cat: str, rel: str) -> str:
    name = rel.rsplit("/", 1)[-1]
    for gname, test in GROUPS[cat]:
        if test(rel, name):
            return gname
    return GROUPS[cat][-1][0]


def natural_key(text: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


PREVIEW_ROOT = ROOT / "art_src" / "previews"
GENERATED_ROOT = PREVIEW_ROOT / "generated"
ART_SRC = ROOT / "art_src"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
JANITOR_RENDER_DIR = ART_SRC / "blender_renders" / "night_shift_janitor"

RELATED = {
    "models/characters/janitor.glb": ["sprites/janitor.png", "sprites/janitor_anim.png"],
    "sprites/janitor.png": ["models/characters/janitor.glb", "sprites/janitor_anim.png"],
    "sprites/janitor_anim.png": ["models/characters/janitor.glb", "sprites/janitor.png"],
}

_HASH_CACHE: dict[str, str] = {}


def file_hash(path: Path) -> str:
    key = str(path)
    if key not in _HASH_CACHE:
        try:
            _HASH_CACHE[key] = hashlib.sha1(path.read_bytes()).hexdigest()
        except Exception:
            _HASH_CACHE[key] = "unreadable:" + key
    return _HASH_CACHE[key]


def _art_rel(path: Path) -> str:
    return path.resolve().relative_to(ART_SRC.resolve()).as_posix()


def _cache_ok(target: Path, deps: list[Path]) -> bool:
    if not target.is_file():
        return False
    try:
        t = target.stat().st_mtime
        return all(t >= d.stat().st_mtime for d in deps if d.is_file())
    except Exception:
        return False


def _pil_font(size: int, body: bool = False, bold: bool = False):
    fp = ROOT / "assets" / "fonts" / ("Nunito-Variable.ttf" if body else "LilitaOne-Regular.ttf")
    try:
        font = ImageFont.truetype(str(fp), size)
        if bold:
            try:
                font.set_variation_by_axes([800])
            except Exception:
                pass
        return font
    except Exception:
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Generated pictures (audio waveform/spectrogram, font specimens, license pages, janitor renders)
# ---------------------------------------------------------------------------

def ensure_audio_images(rel: str, path: Path) -> list[str]:
    outdir = GENERATED_ROOT / "audio"
    slug = rel.replace("/", "_").rsplit(".", 1)[0]
    wave_png = outdir / f"{slug}_waveform.png"
    spec_png = outdir / f"{slug}_spectrogram.png"
    if _cache_ok(wave_png, [path]) and _cache_ok(spec_png, [path]):
        return [_art_rel(wave_png), _art_rel(spec_png)]
    outdir.mkdir(parents=True, exist_ok=True)
    try:
        with wave.open(str(path), "rb") as w:
            nframes = w.getnframes()
            ch = w.getnchannels()
            rate = w.getframerate()
            sw = w.getsampwidth()
            raw = w.readframes(nframes)
        if sw == 2:
            data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        elif sw == 1:
            data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        elif sw == 4:
            data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            data = np.zeros(1, dtype=np.float32)
        if ch > 1:
            data = data.reshape(-1, ch).mean(axis=1)
        if data.size == 0:
            data = np.zeros(1, dtype=np.float32)
        duration = nframes / float(rate) if rate else 0.0
        label = f"{path.stem.replace('_', ' ')} · {duration:.2f} s · {rate // 1000} kHz"

        # Waveform
        W, H = 900, 260
        bg = (14, 10, 28)
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([10, 10, W - 11, H - 11], radius=16, outline=(58, 46, 102), width=2)
        mid = H // 2 + 14
        half = (H - 90) // 2
        n = len(data)
        for x in range(W - 40):
            a = int(x * n / (W - 40))
            b = max(a + 1, int((x + 1) * n / (W - 40)))
            seg = data[a:b]
            lo, hi = float(seg.min()), float(seg.max())
            y0 = mid - hi * half
            y1 = mid - lo * half
            t = min(1.0, max(abs(hi), abs(lo)))
            col = (int(167 + 80 * t), int(139 + 40 * t), 250 if t < 0.85 else 190)
            d.line([(20 + x, y0), (20 + x, max(y1, y0 + 1))], fill=col, width=1)
        d.line([(20, mid), (W - 20, mid)], fill=(70, 56, 118), width=1)
        d.text((24, 18), label, font=_pil_font(17, body=True, bold=True), fill=(245, 181, 59))
        im.save(wave_png, "PNG")

        # Spectrogram
        nfft = 1024
        if len(data) < nfft:
            data = np.pad(data, (0, nfft - len(data)))
        ncols_target = 360
        hop = max(24, (len(data) - nfft) // ncols_target) if len(data) > nfft else nfft
        frames = []
        pos = 0
        while pos + nfft <= len(data) and len(frames) < ncols_target:
            frames.append(data[pos:pos + nfft])
            pos += hop
        if not frames:
            frames = [data[:nfft]]
        win = np.hanning(nfft).astype(np.float32)
        spec = np.abs(np.fft.rfft(np.stack(frames) * win, axis=1)).astype(np.float32)
        spec = np.log1p(spec * 600.0)
        mx = float(spec.max()) or 1.0
        spec = spec / mx
        # resample spectrum columns/rows to image
        SW, SH = 900, 260
        cols = len(spec)
        spec_img = np.zeros((SH, SW), dtype=np.float32)
        xs = np.linspace(0, cols - 1, SW)
        ys = np.linspace(0, spec.shape[1] - 1, SH)
        x0 = np.floor(xs).astype(int)
        x1 = np.minimum(cols - 1, x0 + 1)
        xw = xs - x0
        col_interp = spec[x0] * (1.0 - xw)[:, None] + spec[x1] * xw[:, None]  # (SW, bins)
        for row in range(SH):
            f = ys[row]
            f0 = int(np.floor(f)); f1 = min(spec.shape[1] - 1, f0 + 1)
            w = f - f0
            spec_img[row] = col_interp[:, f0] * (1.0 - w) + col_interp[:, f1] * w
        stops = np.array([0.0, 0.25, 0.5, 0.75, 1.0], dtype=np.float32)
        pal_r = np.array([10, 58, 150, 240, 255], dtype=np.float32)
        pal_g = np.array([6, 26, 54, 140, 236], dtype=np.float32)
        pal_b = np.array([22, 104, 178, 64, 200], dtype=np.float32)
        rgb = np.stack([
            np.interp(spec_img, stops, pal_r),
            np.interp(spec_img, stops, pal_g),
            np.interp(spec_img, stops, pal_b),
        ], axis=-1).astype(np.uint8)
        sp = Image.fromarray(rgb, "RGB")
        sd = ImageDraw.Draw(sp)
        sd.text((24, 18), label + " · spectrogram", font=_pil_font(17, body=True, bold=True), fill=(255, 240, 205))
        sp.save(spec_png, "PNG")
    except Exception as exc:
        print(f"Note: audio preview generation failed for {rel}: {exc}")
        return []
    return [_art_rel(wave_png), _art_rel(spec_png)]


def ensure_font_images(rel: str, path: Path) -> list[str]:
    outdir = GENERATED_ROOT / "fonts"
    slug = rel.replace("/", "_").rsplit(".", 1)[0]
    a = outdir / f"{slug}_1.png"
    b = outdir / f"{slug}_2.png"
    if _cache_ok(a, [path]) and _cache_ok(b, [path]):
        return [_art_rel(a), _art_rel(b)]
    outdir.mkdir(parents=True, exist_ok=True)
    disp = "Lilita" in path.name
    W, H = 900, 420
    bg = (16, 12, 30)
    line = (60, 48, 100)
    lab = (167, 139, 250)
    gold = (245, 181, 59)
    white = (240, 236, 250)
    muted = (200, 190, 230)
    try:
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([14, 14, W - 15, H - 15], radius=18, outline=line, width=2)
        title = "Lilita One · Display typeface" if disp else "Nunito · Body typeface"
        d.text((38, 32), title, font=_pil_font(17, body=True, bold=True), fill=lab)
        d.text((38, 74), "Aa Bb Cc" if disp else "Aa Bb Cc 0123", font=_pil_font(108 if disp else 92, body=not disp, bold=not disp), fill=gold if disp else white)
        d.text((38, 218), "ABCDEFGHIJKLMNOPQRSTUVWXYZ", font=_pil_font(30, body=not disp, bold=False), fill=white)
        d.text((38, 260), "abcdefghijklmnopqrstuvwxyz", font=_pil_font(30, body=not disp, bold=False), fill=white)
        d.text((38, 302), "0123456789  !?&@#%·—×()[]{}", font=_pil_font(27, body=not disp, bold=False), fill=muted)
        d.text((38, 352), "The quick brown fox jumps over the lazy goblin.", font=_pil_font(24, body=True, bold=True), fill=muted)
        im.save(a, "PNG")

        im2 = Image.new("RGB", (W, H), bg)
        d2 = ImageDraw.Draw(im2)
        d2.rounded_rectangle([14, 14, W - 15, H - 15], radius=18, outline=line, width=2)
        d2.text((38, 32), ("Lilita One · display sample" if disp else "Nunito · body sample"), font=_pil_font(17, body=True, bold=True), fill=lab)
        if disp:
            d2.text((38, 78), "LEVEL UP!", font=_pil_font(86), fill=gold)
            d2.text((38, 178), "ROOM 07 · 2x MOP SPEED", font=_pil_font(48), fill=white)
            d2.text((38, 250), "0xTREAM", font=_pil_font(62), fill=(167, 139, 250))
            d2.text((38, 332), "Chat vs. Streamer: Dungeon Corp", font=_pil_font(33), fill=muted)
        else:
            d2.text((38, 82), "Clean the castle. Survive the chat.", font=_pil_font(44, body=True, bold=True), fill=white)
            d2.text((38, 150), "The Live Chat votes on buffs, swarms, pranks and chat offers while you mop the dungeon.", font=_pil_font(25, body=True), fill=muted)
            d2.text((38, 236), "Mop Combo · Bucket Slam · Soap Dash", font=_pil_font(30, body=True, bold=True), fill=gold)
            d2.text((38, 310), "0123456789  ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz", font=_pil_font(22, body=True), fill=muted)
        im2.save(b, "PNG")
    except Exception as exc:
        print(f"Note: font specimen generation failed for {rel}: {exc}")
        return []
    return [_art_rel(a), _art_rel(b)]


def _wrap_lines(draw, text: str, font, max_w: int) -> list[str]:
    lines: list[str] = []
    for para in text.splitlines():
        words = para.strip().split()
        if not words:
            lines.append("")
            continue
        cur = ""
        for word in words:
            trial = (cur + " " + word).strip()
            if draw.textlength(trial, font=font) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def ensure_text_images(rel: str, path: Path) -> list[str]:
    outdir = GENERATED_ROOT / "text"
    slug = rel.replace("/", "_").rsplit(".", 1)[0]
    # remove stale pages to avoid leftovers when page count changes
    probe = outdir / f"{slug}_p1.png"
    if _cache_ok(probe, [path]):
        pages = sorted(outdir.glob(f"{slug}_p*.png"))
        if len(pages) >= 2:
            return [_art_rel(p) for p in pages]
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob(f"{slug}_p*.png"):
        try: old.unlink()
        except Exception: pass
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        W, H = 900, 640
        font = _pil_font(16, body=True)
        title_font = _pil_font(22)
        label_font = _pil_font(15, body=True, bold=True)
        measure = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        lines = _wrap_lines(measure, text, font, W - 88)
        n_pages = max(2, min(4, math.ceil(len(lines) / 34)))
        per_page = math.ceil(max(1, len(lines)) / n_pages)
        chunks = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
        while len(chunks) < 2:
            chunks.append([])
        outs = []
        for idx, chunk in enumerate(chunks[:4], start=1):
            im = Image.new("RGB", (W, H), (14, 10, 28))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([14, 14, W - 15, H - 15], radius=18, outline=(60, 48, 100), width=2)
            d.text((38, 30), path.name, font=title_font, fill=(245, 181, 59))
            d.text((38, 62), f"Plain text license · page {idx} of {len(chunks)}", font=label_font, fill=(167, 139, 250))
            y = 98
            for ln in chunk:
                if ln:
                    d.text((38, y), ln, font=font, fill=(226, 220, 242))
                    y += 22
                else:
                    y += 12
                if y > H - 30:
                    break
            target = outdir / f"{slug}_p{idx}.png"
            im.save(target, "PNG")
            outs.append(_art_rel(target))
        return outs
    except Exception as exc:
        print(f"Note: text preview generation failed for {rel}: {exc}")
        return []


def _key_green(src: Path, target: Path, max_size=(512, 512), pad=14, force: bool = False) -> bool:
    if not force and _cache_ok(target, [src]):
        return True
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            rgb = np.asarray(im.convert("RGB")).astype(np.int16)
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        excess = g - np.maximum(r, b)
        green = (g > 90) & (excess > 26)
        alpha = np.where(green, 0, 255).astype(np.float32)
        # despeckle the anti-aliased green fringe: fade alpha and despill green
        soft = (~green) & (excess > 6) & (g > 60)
        alpha[soft] = np.clip(255.0 - (excess[soft] - 6.0) * 11.0, 70.0, 255.0)
        out_rgb = rgb.astype(np.uint8).copy()
        out_rgb[green] = 0
        out_rgb[..., 1][soft] = np.maximum(r[soft], b[soft]).astype(np.uint8)
        rgba = np.dstack([out_rgb, alpha.astype(np.uint8)])
        out = Image.fromarray(rgba, "RGBA")
        bbox = out.getchannel("A").getbbox()
        if bbox:
            x0, y0, x1, y1 = bbox
            out = out.crop((max(0, x0 - pad), max(0, y0 - pad), min(out.width, x1 + pad), min(out.height, y1 + pad)))
        out.thumbnail(max_size, getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS))
        out.save(target, "PNG")
        return True
    except Exception as exc:
        print(f"Note: could not key render {src.name}: {exc}")
        return False


def ensure_janitor_gallery() -> dict:
    """Keyed renders of the live janitor GLB (art_src/blender_renders/night_shift_janitor,
    matching assets/models/characters/janitor.glb byte-for-byte) plus 2D fallback art."""
    outdir = GENERATED_ROOT / "janitor"
    cover = PREVIEW_ROOT / "models" / "characters" / "janitor.png"
    extras: list[tuple[str, str, str]] = []  # (src_rel, label, tag)
    idle = JANITOR_RENDER_DIR / "idle_01.png"
    if idle.is_file():
        if not _key_green(idle, cover, max_size=(512, 512), force=True):
            cover = None
    else:
        cover = None
    # keyed animation strips / key frames
    strip_specs = [
        ("idle_strip.png", "Idle — 4 frames", "render"),
        ("run_strip.png", "Run — 6 frames", "render"),
        ("mop_combo_1_strip.png", "Mop Combo 1 — 4 frames", "render"),
        ("mop_spin_strip.png", "Mop Spin — 6 frames", "render"),
        ("bucket_slam_strip.png", "Bucket Slam — 5 frames", "render"),
        ("soap_dash_strip.png", "Soap Dash — 3 frames", "render"),
    ]
    for fname, label, tag in strip_specs:
        src = JANITOR_RENDER_DIR / fname
        if not src.is_file():
            continue
        out = outdir / (src.stem + ".png")
        if _key_green(src, out, max_size=(900, 520) if "strip" in fname else (512, 512)):
            extras.append((_art_rel(out), label, tag))
    # in-game capture from live build (copy into art_src previews so the server can serve it)
    shot = ROOT / "artifacts" / "screens" / "janitor_final_idle2_zoom.png"
    if shot.is_file():
        shot_out = outdir / "ingame_zoom.png"
        if not _cache_ok(shot_out, [shot]):
            try:
                shot_out.parent.mkdir(parents=True, exist_ok=True)
                with Image.open(shot) as im:
                    frame = im.convert("RGB")
                    frame.thumbnail((760, 760), getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS))
                    frame.save(shot_out, "PNG")
            except Exception as exc:
                print("Note: janitor screenshot copy failed:", exc)
        if shot_out.is_file():
            extras.append((_art_rel(shot_out), "In-game capture (live model)", "screenshot"))
    # 2D janitor assets attached to the 3D model
    for src, label in [
        (ASSETS / "sprites" / "janitor.png", "2D fallback sprite (sprites/janitor.png)"),
        (ASSETS / "sprites" / "janitor_anim.png", "2D walk + idle atlas (sprites/janitor_anim.png)"),
        (ART_SRC / "work" / "janitor_anim" / "preview.png", "2D atlas frame preview"),
    ]:
        if src.is_file():
            extras.append((_art_rel(src), label, "2d"))
    return {"cover": _art_rel(cover) if cover and cover.is_file() else "", "extras": extras}


def _ensure_fallback_card(entry: dict) -> str:
    """Generic info-card picture so every asset has at least two gallery images."""
    outdir = GENERATED_ROOT / "cards"
    slug = entry["rel"].replace("/", "_").rsplit(".", 1)[0]
    target = outdir / f"{slug}_card.png"
    if target.is_file():
        return _art_rel(target)
    try:
        outdir.mkdir(parents=True, exist_ok=True)
        W, H = 900, 420
        im = Image.new("RGB", (W, H), (16, 12, 30))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([14, 14, W - 15, H - 15], radius=18, outline=(60, 48, 100), width=2)
        d.text((38, 32), "0xTREAM · Asset Overview", font=_pil_font(17, body=True, bold=True), fill=(167, 139, 250))
        d.text((38, 72), entry["title"], font=_pil_font(42), fill=(245, 181, 59))
        d.text((38, 136), entry["rel"], font=_pil_font(19, body=True, bold=True), fill=(120, 170, 255))
        desc_lines = _wrap_lines(d, entry.get("desc", ""), _pil_font(19, body=True), W - 90)
        y = 182
        for ln in desc_lines[:7]:
            d.text((38, y), ln, font=_pil_font(19, body=True), fill=(226, 220, 242))
            y += 28
        d.text((38, H - 52), entry.get("dims", ""), font=_pil_font(17, body=True, bold=True), fill=(167, 139, 250))
        im.save(target, "PNG")
        return _art_rel(target)
    except Exception as exc:
        print(f"Note: fallback card generation failed for {entry['rel']}: {exc}")
        return ""


def _review_gallery_items(rel: str, entry: dict, reviews_payload: dict, skip_src: set[str]):
    """Newest-first pictures from every review pass targeting this asset."""
    out = []
    reviews = [r for r in reviews_payload.get("reviews", []) if str(r.get("game_path") or "") == rel]
    reviews.sort(key=lambda r: str(r.get("updated_at") or r.get("applied_at") or r.get("created_at") or ""), reverse=True)
    status_labels = {
        "applied": "Applied", "superseded": "Superseded", "awaiting-approval": "Candidate",
        "approved": "Approved", "improve": "Improve requested",
    }
    ART = ART_SRC.resolve()
    for r in reviews:
        rid = str(r.get("id") or "")
        rev_dir = ART_SRC / "reviews" / rid
        if not rev_dir.is_dir():
            continue
        latest_n = int(r.get("latest_iteration") or 0)
        status = str(r.get("status") or "")
        iter_dirs = []
        for p in rev_dir.glob("iter-*"):
            m = re.match(r"iter-(\d+)$", p.name)
            if m and p.is_dir():
                iter_dirs.append((int(m.group(1)), p))
        iter_dirs.sort(reverse=True)
        for n, it in iter_dirs:
            tag_n = f"Pass {n:02d}"
            suffix = f" ({status_labels[status]})" if n == latest_n and status in status_labels else ""
            for sub, prefix in (("after", "after"), ("before", "before")):
                folder = it / sub
                if not folder.is_dir():
                    continue
                files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (IMAGE_EXTS | {".ico"}))
                # put after.png first, then action sheets, then the rest
                def keyf(p: Path):
                    nm = p.name.lower()
                    if nm.startswith("after.png") or nm.startswith("before.png"): return (0, nm)
                    if nm.startswith("action_sheet"): return (1, nm)
                    if nm.startswith("applied_backup"): return (3, nm)
                    return (2, nm)
                for f in sorted(files, key=keyf):
                    try:
                        rel_src = _art_rel(f)
                    except Exception:
                        continue
                    if rel_src in skip_src:
                        continue
                    nm = f.name.lower()
                    if sub == "after":
                        if nm.startswith("action_sheet"):
                            label = f"{tag_n} · Action sheet{suffix}"
                            kind = "sheet"
                        elif f.suffix.lower() == ".glb":
                            continue
                        else:
                            label = f"{tag_n} · After{suffix}"
                            kind = "after"
                    else:
                        if nm.startswith("applied_backup"):
                            continue  # same content as before.png
                        label = f"{tag_n} · Before{suffix}"
                        kind = "before"
                    out.append({"abs": f, "label": label, "tag": kind})
    return out


def attach_gallery(entry: dict, reviews_payload: dict, applied_models: dict) -> None:
    """Populate cover_url / gallery (newest first) / related / review link for one asset."""
    rel = entry["rel"]
    kind = entry["kind"]
    items: list[dict] = []
    seen: set[str] = set()
    skip_src: set[str] = set()
    cover_label = "Latest · Live asset"
    extras: list[tuple[Path, str, str]] = []

    if kind == "image":
        entry["cover_url"] = f"game_assets/{rel}"
        cover_abs = ASSETS / rel
        cover_label = "Latest · Live asset"
    elif kind == "model":
        entry["cover_url"] = entry.get("preview_url", "")
        cover_abs = ART_SRC / entry["cover_url"] if entry["cover_url"] else None
        cover_label = "Latest · 3D model render"
        rv = applied_models.get(rel)
        if rv and rv.get("preview_url"):
            skip_src.add(str(rv["preview_url"]))
        if rel == "models/characters/janitor.glb":
            jg = ensure_janitor_gallery()
            if jg["cover"]:
                entry["cover_url"] = jg["cover"]
                entry["preview_url"] = jg["cover"]
                cover_abs = ART_SRC / jg["cover"]
            for src_rel, label, tag in jg["extras"]:
                extras.append((ART_SRC / src_rel, label, tag))
    elif kind == "audio":
        imgs = ensure_audio_images(rel, ASSETS / rel)
        if imgs:
            entry["cover_url"] = imgs[0]
            cover_abs = ART_SRC / imgs[0]
            cover_label = "Latest · Waveform"
            for img in imgs[1:]:
                p = ART_SRC / img
                lbl = "Spectrogram" if "spectrogram" in img else "Waveform"
                extras.append((p, lbl, "generated"))
        else:
            entry["cover_url"] = ""
            cover_abs = None
    elif kind == "font":
        imgs = ensure_font_images(rel, ASSETS / rel)
        if imgs:
            entry["cover_url"] = imgs[0]
            cover_abs = ART_SRC / imgs[0]
            cover_label = "Latest · Specimen 1"
            for i, img in enumerate(imgs[1:], start=2):
                extras.append((ART_SRC / img, f"Specimen {i}", "generated"))
        else:
            entry["cover_url"] = ""
            cover_abs = None
    else:  # text license
        imgs = ensure_text_images(rel, ASSETS / rel)
        if imgs:
            entry["cover_url"] = imgs[0]
            cover_abs = ART_SRC / imgs[0]
            cover_label = "Latest · License text p1"
            for i, img in enumerate(imgs[1:], start=2):
                extras.append((ART_SRC / img, f"License text p{i}", "generated"))
        else:
            entry["cover_url"] = ""
            cover_abs = None

    def add(abs_path: Path | None, label: str, tag: str):
        if abs_path is None or not abs_path.is_file():
            return
        try:
            abs_key = str(abs_path.resolve())
            if not abs_key.lower().startswith(str(ART_SRC.resolve()).lower()):
                # copy external file into generated cards
                dst = GENERATED_ROOT / "external" / (abs_path.name)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(abs_path.read_bytes())
                abs_path = dst
            h = file_hash(abs_path)
            if h in seen:
                return
            seen.add(h)
            items.append({"src": _art_rel(abs_path), "label": label, "tag": tag})
        except Exception as exc:
            print(f"Note: gallery item skipped for {rel}: {exc}")

    add(cover_abs, cover_label, "latest")
    if kind == "model":
        for src, label, tag in extras:
            add(src, label, tag)
    else:
        for src, label, tag in extras:
            add(src, label, tag)

    # Extra 2D animation pictures on the janitor sprite atlas card
    if rel == "sprites/janitor_anim.png":
        for src_rel, label in [
            ("work/janitor_anim/preview.png", "Frame preview sheet"),
            ("work/janitor_anim/frames/idle_00.png", "Idle frame 00"),
            ("work/janitor_anim/frames/walk_00.png", "Walk frame 00"),
        ]:
            add(ART_SRC / src_rel, label, "work")

    # Reviews history (newest first)
    for item in _review_gallery_items(rel, entry, reviews_payload, skip_src):
        add(item["abs"], item["label"], item["tag"])

    # Keep at least two pictures per asset: append a generated overview card if needed
    if len(items) < 2:
        card = _ensure_fallback_card(entry)
        if card:
            add(ART_SRC / card, "Asset information card", "generated")
    if not entry.get("cover_url") and items:
        entry["cover_url"] = items[0]["src"]
        entry["preview_url"] = items[0]["src"]
    entry["gallery"] = items
    entry["related"] = [r for r in RELATED.get(rel, [])]
    # latest review comparison link for the detail view
    revs = [r for r in reviews_payload.get("reviews", []) if str(r.get("game_path") or "") == rel and r.get("comparison_url")]
    revs.sort(key=lambda r: str(r.get("updated_at") or r.get("applied_at") or r.get("created_at") or ""), reverse=True)
    entry["review_url"] = str(revs[0]["comparison_url"]) if revs else ""
    entry["review_label"] = str(revs[0].get("title") or revs[0].get("id") or "") if revs else ""


def glb_stats(path: Path) -> dict:
    """Parse a GLB JSON chunk and return triangle / material / clip counts."""
    try:
        data = path.read_bytes()
        magic, _version, length = struct.unpack_from("<4sII", data, 0)
        if magic != b"glTF":
            return {}
        off = 12
        doc = None
        while off + 8 <= length:
            clen, ctype = struct.unpack_from("<II", data, off)
            off += 8
            if ctype == 0x4E4F534A:
                doc = json.loads(data[off:off + clen].decode("utf-8"))
                break
            off += clen
        if not isinstance(doc, dict):
            return {}
        accessors = doc.get("accessors") or []
        tris = 0
        for mesh in doc.get("meshes") or []:
            for prim in mesh.get("primitives") or []:
                if prim.get("mode", 4) != 4:
                    continue
                idx = prim.get("indices")
                if idx is not None:
                    tris += int(accessors[idx].get("count") or 0) // 3
                else:
                    pos = (prim.get("attributes") or {}).get("POSITION")
                    if pos is not None:
                        tris += int(accessors[pos].get("count") or 0) // 3
        anims = [str(a.get("name") or f"clip{i + 1}") for i, a in enumerate(doc.get("animations") or [])]
        return {
            "tris": tris,
            "materials": len(doc.get("materials") or []),
            "clips": anims,
            "joints": max((len(s.get("joints") or []) for s in doc.get("skins") or []), default=0),
        }
    except Exception:
        return {}


def model_review_map(reviews_payload: dict) -> dict:
    """Applied review per model game_path (latest applied_at wins)."""
    out: dict[str, dict] = {}
    for r in reviews_payload.get("reviews", []):
        gp = str(r.get("game_path") or "")
        if r.get("status") == "applied" and gp.startswith("models/") and (gp not in out or str(r.get("applied_at") or "") >= str(out[gp].get("applied_at") or "")):
            out[gp] = r
    return out


def superseded_map(reviews_payload: dict) -> dict:
    """game_path of a superseded 2D asset -> replacement model path."""
    out: dict[str, str] = {}
    for r in reviews_payload.get("reviews", []):
        if r.get("status") == "superseded":
            gp = str(r.get("game_path") or "")
            by = str(r.get("superseded_by") or "")
            if gp and by:
                out[gp] = by
    return out


def ensure_model_preview(rel: str, review: dict | None) -> str:
    """Create/refresh art_src/previews/models/<...>.png from the applied review preview
    (or the janitor hero render) and return its path relative to art_src."""
    target = PREVIEW_ROOT / (rel[:-4] + ".png") if rel.lower().endswith(".glb") else PREVIEW_ROOT / (rel + ".png")
    if rel == "models/characters/janitor.glb":
        # Built from the live night_shift_janitor renders in attach_gallery (ensure_janitor_gallery)
        return ""
    src = None
    if review and review.get("preview_url"):
        cand = ROOT / "art_src" / str(review["preview_url"])
        if cand.is_file():
            src = cand
    if src is None:
        return ""
    try:
        if target.is_file() and target.stat().st_mtime >= src.stat().st_mtime:
            return target.relative_to(ROOT / "art_src").as_posix()
        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            frame = im.convert("RGBA") if im.mode in ("P", "LA") else im.copy()
            if frame.mode not in ("RGB", "RGBA"):
                frame = frame.convert("RGB")
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
            frame.thumbnail((512, 512), resample)
            frame.save(target, "PNG")
        return target.relative_to(ROOT / "art_src").as_posix()
    except Exception as exc:
        print(f"Note: could not build preview for {rel}: {exc}")
        return ""


def media_meta(path: Path, cat: str, name: str) -> dict:
    ext = path.suffix.lower()
    out = {"kind": "image", "preview": "fit", "dims": "", "duration": None, "license_text": None}
    if ext in (".png", ".ico"):
        if ext == ".png":
            with Image.open(path) as im:
                out["w"] = im.width
                out["h"] = im.height
                out["dims"] = f"{im.width}×{im.height} px"
        else:
            out["w"] = 256
            out["h"] = 256
            out["dims"] = "multi-size ICO (16–256 px)"
        if name.startswith(("floor_", "wall_", "rug_")):
            out["preview"] = "tile"
    elif ext == ".glb":
        out["kind"] = "model"
        st = glb_stats(path)
        parts = ["3D GLB"]
        if st.get("tris"):
            parts.append(f"{st['tris']:,} tris")
        clips = st.get("clips") or []
        if clips:
            parts.append(f"{len(clips)} clip" + ("" if len(clips) == 1 else "s"))
        if st.get("materials"):
            parts.append(f"{st['materials']} materials")
        out["dims"] = " · ".join(parts)
        out["clips"] = clips
        out["tris"] = st.get("tris", 0)
    elif ext == ".wav":
        out["kind"] = "audio"
        with wave.open(str(path), "rb") as w:
            frames = w.getnframes()
            rate = w.getframerate()
            ch = w.getnchannels()
            out["duration"] = frames / float(rate)
            out["dims"] = f"{out['duration']:.2f}s · {'stereo' if ch == 2 else 'mono'} · {rate // 1000} kHz"
            out["channels"] = ch
            out["rate"] = rate
    elif ext == ".ttf":
        out["kind"] = "font"
        out["dims"] = "TrueType font"
    elif ext == ".txt":
        out["kind"] = "text"
        out["dims"] = "plain text"
        text = path.read_text(encoding="utf-8", errors="replace")
        out["license_text"] = text[:2200]
    return out


def check_inspection_copy() -> None:
    """Warn when art_src/game_assets and the live assets/ folder drift apart."""
    live_root = ROOT / "assets"
    if not live_root.is_dir():
        return
    def listing(base: Path) -> set[str]:
        return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file() and p.suffix != ".import"}
    have = listing(ASSETS)
    live = listing(live_root)
    stray = sorted(have - live)
    missing = sorted(live - have)
    if stray:
        print("WARNING: files in art_src/game_assets not present in live assets/ (not real assets):", ", ".join(stray))
    if missing:
        print("WARNING: live assets missing from art_src/game_assets (sync the inspection copy):", ", ".join(missing))


def build_entries(reviews_payload: dict):
    entries = []
    missing_info = []
    applied_models = model_review_map(reviews_payload)
    superseded = superseded_map(reviews_payload)
    for cat in CATEGORIES:
        d = ASSETS / CAT_DIR[cat]
        if cat == "Models":
            files = [p for p in d.rglob("*.glb") if p.is_file()]
        else:
            files = [p for p in d.iterdir() if p.is_file() and p.suffix != ".import"]
        def sort_key(p: Path):
            rel = p.relative_to(ASSETS).as_posix()
            group = classify(cat, rel)
            return (GROUP_INDEX[cat][group], RANK.get(rel, 10_000), natural_key(rel))
        for p in sorted(files, key=sort_key):
            rel = p.relative_to(ASSETS).as_posix()
            meta = INFO.get(rel)
            if meta is None:
                missing_info.append(rel)
                meta = {"title": p.stem, "desc": "(description missing)", "tip": "", "tags": ""}
            meta = dict(meta)
            mm = media_meta(p, cat, p.name)
            preview_url = ""
            action_sheet_url = ""
            fallback = False
            superseded_by = ""
            if rel in superseded and not rel.startswith("models/"):
                superseded_by = superseded[rel]
                fallback = True
                meta["desc"] = (f"2D fallback — superseded by the live 3D model {superseded_by}. " + meta["desc"])
                meta["tip"] = (f"2D fallback only: the arena prefers {superseded_by} when present. " + meta.get("tip", ""))
                meta["tags"] = (meta.get("tags", "") + " 2d fallback superseded").strip()
            if cat == "Models":
                review = applied_models.get(rel)
                preview_url = ensure_model_preview(rel, review)
                if review:
                    action_sheet_url = str(review.get("action_sheet_url") or "")
            entries.append({
                "rel": rel, "cat": cat, "group": classify(cat, rel), "name": p.name,
                "title": meta["title"], "desc": meta["desc"], "tip": meta.get("tip", ""), "tags": meta.get("tags", ""),
                "size": p.stat().st_size, **mm,
                "preview_url": preview_url, "action_sheet_url": action_sheet_url,
                "fallback": fallback, "superseded_by": superseded_by,
            })
    for e in entries:
        attach_gallery(e, reviews_payload, applied_models)
    if missing_info:
        raise SystemExit("Missing descriptions for: " + ", ".join(missing_info))
    extra = [k for k in INFO if k not in {e["rel"] for e in entries}]
    if extra:
        print("Note: INFO keys without matching files (ignored):", extra)
    return entries


def fmt_size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.2f} MB"
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n} B"


def build_haystack(e: dict) -> str:
    parts = [e["title"], e["name"], e["desc"], e["tip"], e["tags"], e["rel"], e["cat"], e["group"]]
    for le in e.get("logs", []):
        parts.extend([le.get("agent", ""), le.get("action_label", ""), le.get("summary", ""), le.get("detail", "")])
    return " ".join(parts).lower()


def attach_logs(entries: list[dict]) -> list[dict]:
    """Attach each asset's signed work log (newest first) and enforce one card per asset."""
    art = ROOT / "art_src"
    rels = [e["rel"] for e in entries]
    if len(rels) != len(set(rels)):
        dupes = sorted({r for r in rels if rels.count(r) > 1})
        raise SystemExit("Duplicate assets found (the overview allows one card per asset): " + ", ".join(dupes))
    known = set(rels)
    asset_log.LOG_ROOT.mkdir(parents=True, exist_ok=True)
    for e in entries:
        e["size_fmt"] = fmt_size(e["size"])
        enriched = []
        for le in asset_log.read_log(e["rel"]):
            item = dict(le)
            item["action_label"] = asset_log.action_label(str(le.get("action", "")))
            review = str(le.get("review", "") or "")
            valid = bool(review) and bool(asset_log.REVIEW_RE.match(review)) and ".." not in review.split("/")
            item["review_url"] = review if valid else ""
            item["review_exists"] = bool(valid) and (art / review).is_file()
            enriched.append(item)
        e["logs"] = list(reversed(enriched))  # newest first for display
        e["log_count"] = len(enriched)
    for fp in asset_log.all_log_files():
        rel = fp.relative_to(asset_log.LOG_ROOT).as_posix()[:-3]
        if rel not in known:
            print("Note: log file without a matching asset (ignored by overview):", fp.relative_to(ROOT))
    return entries


def build_cards(entries: list[dict]) -> str:
    cards = []
    for e in entries:
        rel = html.escape(e["rel"], quote=True)
        title = html.escape(e["title"], quote=True)
        cat = html.escape(e["cat"], quote=True)
        group = html.escape(e["group"], quote=True)
        search = html.escape(build_haystack(e), quote=True)
        cover = e.get("cover_url") or ""
        if e["kind"] == "model":
            if cover:
                prev = html.escape(cover, quote=True)
                thumb = f'<span class="thumb thumb-model"><img loading="lazy" src="{prev}" alt="" draggable="false"></span>'
            else:
                thumb = ('<span class="thumb thumb-glyph"><svg viewBox="0 0 24 24" aria-hidden="true">'
                         '<path d="M12 2 3 7v10l9 5 9-5V7z"/><path d="M3 7l9 5 9-5M12 12v10"/></svg></span>')
        elif cover:
            prev = html.escape(cover, quote=True)
            thumb = f'<span class="thumb thumb-cover"><img loading="lazy" src="{prev}" alt="" draggable="false"></span>'
        elif e["kind"] == "audio":
            thumb = '<span class="thumb thumb-glyph"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/></svg></span>'
        elif e["kind"] == "font":
            fam = "font-display" if "Lilita" in e["name"] else "font-body"
            thumb = f'<span class="thumb thumb-glyph {fam}">Aa</span>'
        else:
            thumb = '<span class="thumb thumb-glyph"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/><path d="M10 12h5M10 16h5"/></svg></span>'
        log_badge = ""
        if e["log_count"]:
            noun = "log" if e["log_count"] == 1 else "logs"
            log_badge = f'<span class="badge badge-log">{e["log_count"]} {noun}</span>'
        fallback_badge = '<span class="badge badge-fallback">2D fallback</span>' if e.get("fallback") else ""
        cards.append(
            f'<button class="asset-card" type="button" data-path="{rel}" data-cat="{cat}" data-search="{search}" aria-label="Open details for {title}">'
            f'{thumb}'
            f'<span class="card-body"><span class="card-title">{title}</span><span class="card-path">{rel}</span>'
            f'<span class="card-meta"><span class="badge badge-group">{cat} · {group}</span>{fallback_badge}{log_badge}<span class="badge badge-note" hidden>Note</span></span></span>'
            f'</button>'
        )
    return "\n".join(cards)


def public_asset(e: dict) -> dict:
    return {
        "rel": e["rel"], "cat": e["cat"], "group": e["group"], "name": e["name"],
        "title": e["title"], "desc": e["desc"], "tip": e["tip"], "tags": e["tags"],
        "size": e["size"], "size_fmt": e["size_fmt"], "dims": e["dims"],
        "kind": e["kind"], "preview": e["preview"], "license_text": (e.get("license_text") or "")[:4000],
        "preview_url": e.get("preview_url", ""), "action_sheet_url": e.get("action_sheet_url", ""),
        "cover_url": e.get("cover_url", ""), "gallery": e.get("gallery", []),
        "related": e.get("related", []), "review_url": e.get("review_url", ""), "review_label": e.get("review_label", ""),
        "fallback": bool(e.get("fallback")), "superseded_by": e.get("superseded_by", ""),
        "clips": e.get("clips", []),
        "logs": e["logs"], "log_count": e["log_count"], "hay": build_haystack(e),
    }


def _fmt_stamp(ts: str) -> str:
    """Turn an ISO timestamp like 2027-01-01T18:52:30Z into a short readable date."""
    txt = str(ts or "").strip()
    if not txt:
        return ""
    try:
        dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y · %H:%M UTC")
    except Exception:
        return txt


def build_shipped_cards(reviews_payload: dict) -> str:
    """Cards for reviews that are already applied to the live game (newest first)."""
    applied = [r for r in reviews_payload.get("reviews", []) if r.get("status") == "applied"]
    applied.sort(key=lambda r: str(r.get("applied_at") or r.get("updated_at") or ""), reverse=True)
    if not applied:
        return '<div class="coming-empty"><strong>No applied upgrades yet.</strong>Approved review passes will show up here as soon as they are copied into the game.</div>'
    cards = []
    for r in applied:
        title = html.escape(str(r.get("title") or r["id"]), quote=True)
        gp = html.escape(str(r.get("game_path") or ""), quote=True)
        href = html.escape(str(r.get("comparison_url") or "#"), quote=True)
        preview = str(r.get("preview_url") or "")
        if preview:
            thumb = f'<img loading="lazy" src="{html.escape(preview, quote=True)}" alt="After image for {title}" draggable="false">'
        else:
            glyph = "♪" if r.get("kind") == "audio" else "◈"
            thumb = f'<span class="ship-glyph" aria-hidden="true">{glyph}</span>'
        when = _fmt_stamp(str(r.get("applied_at") or r.get("updated_at") or ""))
        meta_bits = [f"Iter {int(r.get('latest_iteration') or 1):02d}", "review " + str(r.get("id") or "")]
        if when:
            meta_bits.append("applied " + when)
        cards.append(
            f'<a class="ship-card" href="{href}" target="_blank" rel="noopener" title="Open the applied comparison for {title}">'
            f'<span class="ship-thumb">{thumb}</span>'
            f'<span class="ship-body"><span class="ship-tag">Applied</span>'
            f'<strong class="ship-title">{title}</strong>'
            f'<code class="ship-path">{gp}</code>'
            f'<span class="ship-meta">{html.escape(" · ".join(meta_bits))}</span></span></a>'
        )
    return "\n".join(cards)


def build_pending_cards(reviews_payload: dict) -> str:
    """Compact queue of reviews still waiting on a decision or on being applied."""
    active = [r for r in reviews_payload.get("reviews", []) if r.get("status") in ("awaiting-approval", "improve", "approved")]
    active.sort(key=lambda r: str(r.get("updated_at") or r.get("created_at") or ""), reverse=True)
    if not active:
        return ('<div class="coming-empty"><strong>Nothing waiting in the review queue right now.</strong>'
                'When a new candidate is prepared, it lands here and in <a href="asset_overview.html#approvals">Pending approvals</a> — '
                'where you can open the comparison or vote Approve / Improve right from the card.</div>')
    cards = []
    for r in active:
        title = html.escape(str(r.get("title") or r["id"]), quote=True)
        status = html.escape(str(r.get("status") or ""), quote=True)
        label = html.escape(str(r.get("status_label") or r.get("status") or ""), quote=True)
        href = html.escape(str(r.get("comparison_url") or "asset_overview.html#approvals"), quote=True)
        preview = str(r.get("preview_url") or "")
        thumb = (f'<img loading="lazy" src="{html.escape(preview, quote=True)}" alt="Candidate for {title}" draggable="false">'
                 if preview else '<span class="ship-glyph" aria-hidden="true">◈</span>')
        cards.append(
            f'<a class="ship-card pending-card" data-status="{status}" href="{href}" target="_blank" rel="noopener">'
            f'<span class="ship-thumb">{thumb}</span>'
            f'<span class="ship-body"><span class="ship-tag status">{label}</span>'
            f'<strong class="ship-title">{title}</strong>'
            f'<span class="ship-meta">review {html.escape(str(r.get("id") or ""))} · iter {int(r.get("latest_iteration") or 1):02d}</span></span></a>'
        )
    return "\n".join(cards)


def build_build_status_html() -> str:
    """Short factual build status for the project overview page."""
    checks = [
        ("Web export", ROOT / "builds" / "web" / "index.html", "builds/web/index.html"),
        ("Windows export", ROOT / "builds" / "windows" / "DungeonCorp.exe", "builds/windows/DungeonCorp.exe"),
        ("Web ZIP", ROOT / "builds" / "0xtream_DungeonCorp_web.zip", "builds/0xtream_DungeonCorp_web.zip"),
        ("Windows ZIP", ROOT / "builds" / "0xtream_DungeonCorp_windows.zip", "builds/0xtream_DungeonCorp_windows.zip"),
    ]
    rows = []
    for label, path, rel in checks:
        if path.is_file():
            when = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%b %d, %Y · %H:%M UTC")
            size = fmt_size(path.stat().st_size)
            rows.append(
                f'<li class="build-row"><span class="build-dot ready"></span><span class="build-name">{html.escape(label)}</span>'
                f'<span class="build-meta">{html.escape(size)} · built {html.escape(when)}</span>'
                f'<code>{html.escape(rel)}</code></li>'
            )
        else:
            rows.append(
                f'<li class="build-row"><span class="build-dot"></span><span class="build-name">{html.escape(label)}</span>'
                f'<span class="build-meta">not built yet</span><code>{html.escape(rel)}</code></li>'
            )
    return '<ul class="build-list">' + "".join(rows) + '</ul>'


def build_remaining_props_html(reviews_payload: dict) -> str:
    """Props that have not received an approved 3D-sculpt pass yet."""
    upgraded = {str(r.get("game_path") or "") for r in reviews_payload.get("reviews", []) if r.get("status") == "applied"}
    remaining = []
    for name, title, _desc, _tags in PROPS:
        if f"textures/{name}.png" not in upgraded:
            remaining.append(title.replace(" prop", ""))
    if not remaining:
        return '<span class="prop-chip done">Every prop has an approved pass.</span>'
    return "".join(f'<span class="prop-chip">{html.escape(t)}</span>' for t in remaining)


def build_project_overview(entries: list[dict], total_logs: int, total_size: int, reviews_payload: dict, generated: str) -> None:
    """Write art_src/project_overview.html — what we have and what's coming soon."""
    template_fp = ROOT / "tools" / "project_overview_template.html"
    if not template_fp.exists():
        return
    counts = reviews_payload.get("counts", {})
    pending_count = int(counts.get("pending", 0))
    applied_count = int(counts.get("applied", 0))
    superseded_count = int(counts.get("superseded", 0))
    cat_bits = []
    for c in CATEGORIES:
        n = sum(1 for e in entries if e["cat"] == c)
        cat_bits.append(f'<span class="cat-pill"><strong>{n}</strong> {html.escape(c)}</span>')
    replacements = {
        "__GENERATED__": generated,
        "__TOTAL__": str(len(entries)),
        "__TOTAL_SIZE__": fmt_size(total_size),
        "__TOTAL_LOGS__": str(total_logs),
        "__APPLIED_COUNT__": str(applied_count),
        "__PENDING_COUNT__": str(pending_count),
        "__PENDING_HIDDEN__": "" if pending_count else " hidden",
        "__CATEGORY_BREAKDOWN__": "".join(cat_bits),
        "__SHIPPED_CARDS__": build_shipped_cards(reviews_payload),
        "__PENDING_CARDS__": build_pending_cards(reviews_payload),
        "__BUILD_STATUS_HTML__": build_build_status_html(),
        "__REMAINING_PROPS_HTML__": build_remaining_props_html(reviews_payload),
    }
    page = template_fp.read_text(encoding="utf-8")
    for k, v in replacements.items():
        page = page.replace(k, v)
    out = ASSETS.parent / "project_overview.html"
    out.write_text(page, encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size / 1024:.1f} KB) — project overview ({applied_count} applied, {pending_count} pending, {superseded_count} superseded).")


def main():
    if not ASSETS.exists():
        raise SystemExit(f"Asset copy not found at {ASSETS}. Copy assets/ to art_src/game_assets first.")
    check_inspection_copy()
    reviews_payload = review_status.collect_reviews(ROOT / "art_src")
    review_analysis.enrich_payload(ROOT / "art_src", reviews_payload)
    entries = attach_logs(build_entries(reviews_payload))
    counts = {c: sum(1 for e in entries if e["cat"] == c) for c in CATEGORIES}
    counts["All"] = len(entries)
    total_size = sum(e["size"] for e in entries)
    total_logs = sum(e["log_count"] for e in entries)
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pending_count = int(reviews_payload["counts"].get("pending", 0))
    superseded_count = int(reviews_payload["counts"].get("superseded", 0))
    payload = {
        "generated": generated,
        "total": len(entries),
        "total_size": fmt_size(total_size),
        "total_logs": total_logs,
        "categories": counts,
        "assets": [public_asset(e) for e in entries],
        "reviews": reviews_payload,
    }
    data_json = (
        json.dumps(payload, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    tabs_html = "\n".join(
        f'<button class="tab{" active" if c == "All" else ""}" type="button" data-cat="{html.escape(c)}">{html.escape(c)} <span>{counts[c]}</span></button>'
        for c in ["All"] + CATEGORIES
    )
    template = (ROOT / "tools" / "asset_overview_template.html").read_text(encoding="utf-8")
    replacements = {
        "__GENERATED__": generated,
        "__TOTAL__": str(len(entries)),
        "__TOTAL_SIZE__": fmt_size(total_size),
        "__TOTAL_LOGS__": str(total_logs),
        "__CATEGORY_TABS__": tabs_html,
        "__CARDS__": build_cards(entries),
        "__ASSET_DATA_JSON__": data_json,
        "__PENDING_COUNT__": str(pending_count),
        "__PENDING_HIDDEN__": "" if pending_count else " hidden",
    }
    for k, v in replacements.items():
        template = template.replace(k, v)
    OUT.write_text(template, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB) with {len(entries)} unique assets (one card each), {total_logs} work log entries, {len(INFO)} descriptions, {pending_count} pending approval(s), {superseded_count} superseded.")
    # Also write a small machine-readable index next to the HTML (no notes, no full log bodies).
    index = []
    for e in entries:
        row = {k: e[k] for k in ("rel", "cat", "group", "title", "desc", "tip", "size", "dims", "kind", "log_count")}
        row["cover_url"] = e.get("cover_url", "")
        row["gallery_count"] = len(e.get("gallery", []))
        row["related"] = e.get("related", [])
        index.append(row)
    (ASSETS.parent / "asset_index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    build_project_overview(entries, total_logs, total_size, reviews_payload, generated)


if __name__ == "__main__":
    main()
