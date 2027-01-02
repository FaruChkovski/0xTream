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

import html
import json
import re
import wave
from collections import OrderedDict
from datetime import datetime, timezone
import sys
from pathlib import Path

from PIL import Image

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
    "Reworked night-shift maintenance unit from the new character sheet: olive ball cap and grey radio headset with boom mic, safety-yellow / slate-navy jumpsuit with 0xTREAM and JANITOR chest patches plus clipped STAFF ID badge, hazard bands on arms and calves, silver elbow cuffs, brown tool belt with pouches and tools, grey-olive knee pads and brown work boots and gloves. Carries a flat grey mop with a subtle violet clean-wash glow and the grey mop bucket tote. This is the player sprite rendered on the 3D diorama at 2.92 m visual height.",
    "Keep the full body in frame with feet at bottom-center; transparent background. Current source is 492×640 RGBA (approved rework, iter-01 of review janitor_rework).", "player hero character mop maintenance jumpsuit purple")
add("sprites/janitor_anim.png", "Janitor — Walk + Idle animation atlas",
    "8×2 frame atlas (3936×1280 RGBA, cells 492×640) generated from the same procedural drawing code as the approved reworked janitor sprite. Row 0 = Walk (8 frames @ 12 fps, 0.667 s loop: alternating 46 px foot lift, torso bounce/sway/lean, trailing mop and bucket swings). Row 1 = Idle (8 frames @ 6 fps, 1.333 s loop: breathing, gentle bucket sway, violet mop-wash glow pulse, one-frame blink on frame 5). All frames share one fixed crop window so the feet baseline and anchor never move; Sprite3D uses hframes=8, vframes=2 (frames 0–7 walk, 8–15 idle).",
    "Keep cells 492×640 RGBA in row-major order; regenerate with tools/generate_janitor_anim.py, validate with tools/verify_janitor_anim.py. Candidate until review janitor_anim is approved; the player script only switches to it after approval.", "player hero character animation walk idle movement sprite sheet atlas janitor")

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
    ("prop_gold_pile", "Treasure pile prop", "Open wooden chest with gems and a spilling pile of gold coins and sparkles. Throne Room prop and a bonus prop in Mode 8.", "gold treasure chest coins prop"),
    ("prop_pillar", "Stone pillar prop", "Classical grey stone column with capital, fluting, base, cracks, moss and gold studs. Two tall pillars frame the left and right corners of every arena (in addition to the 3D pilasters along the back wall).", "pillar column stone prop"),
    ("prop_table", "Banquet table prop", "Wooden feast table with red-and-gold runner, roast turkey, candles with flames, goblets, pie and bread. Theme prop for the Great Hall.", "table feast food hall prop"),
    ("prop_throne", "Throne prop", "Sculpted 3D gothic throne prop: tall layered backrest with outer dark-red arch and raised crimson inner arch, sculpted shoulder bulges, gold crown star finial and shoulder stars, purple/gold rosette emblem, recessed tufted cushion, thick armrests with gold pads and purple inlays, and a stepped wooden base with purple/gold inlays. Approved 3D isometric render (512×512); hero prop for the Throne Room.", "throne chair gold red prop 3d sculpted"),
    ("prop_torch", "Standing torch prop", "Wooden post with iron collar and a cartoon orange/yellow flame plus soft glow. Placed at every other back-wall pilaster and three per side wall in the expanded arena; each has a glow sprite and the nearest four torches to the camera keep an active OmniLight3D.", "torch flame light prop"),
    ("prop_treasure_chest", "Treasure chest prop", "Sculpted 3D treasure chest prop: wooden body with purple painted panels front, sides and back, gold feet and corner studs, thick gold lip band, barrel-vault lid with four wrap-around gold hoops, gold star badge with purple gem, gold lock plate with purple inlay and ink keyhole, and side carrying handles. Approved 3D isometric render (512×512) replacing the placeholder baseline.", "treasure chest prop stack review 3d sculpted"),
    ("prop_weapons_rack", "Weapons rack prop", "Wooden rack holding a spear, sword, axe and round purple/gold shield. Hero prop for the Armory.", "weapons rack armory prop"),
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
    ("icon_arrow", "Arrow icon", "Chunky orange right-pointing arrow with dark outline. Shown on unlocked room rows in the room board; spare for navigation.", "arrow next room icon"),
    ("icon_fire", "Fire hazard icon", "Orange/yellow cartoon flame with dark outline. Icon on every prank chat card (Floor is Lava!, Falling Anvils, Greased Floor, Dust Storm, Tax Audit, Double Trouble).", "fire prank hazard icon"),
]
for name, title, desc, tags in UI_ICONS:
    add(f"ui/{name}.png", title, desc, "Trimmed transparent PNG, 128 px source (96 px for lock/check/arrow, 160 px for ability icons). Icons are loaded by path in UI scripts/data catalogs.", tags)

add("ui/icon.png", "Application icon (PNG)", "256 px app icon: the janitor portrait on a rounded purple tile with dark outline. Used as the project icon, window icon and web export favicon.", "Square 256 px RGBA PNG; referenced by project.godot and export_presets.cfg.", "app icon favicon logo")
add("ui/icon.ico", "Windows application icon (ICO)", "Multi-resolution Windows icon (16, 24, 32, 48, 64, 128, 256 px) generated from icon.png. Embedded into DungeonCorp.exe by the Windows export preset.", "If icon.png changes, regenerate icon.ico from it before exporting Windows.", "windows ico icon exe")
add("ui/portrait_janitor.png", "Janitor HUD portrait", "256 px rounded portrait: tired janitor face with pot helmet and gold badge, band-aid and purple rays on a violet background. Top-left HUD portrait and reused in the victory credits panel.", "Keep the rounded-corner transparent mask; it overlays the HUD panel edge.", "portrait hud character")
add("ui/menu_bg.png", "Main menu backdrop", "A clean 1886×1061 capture of the Royal Library arena with the HUD hidden and bot gameplay running. The menu lays dark gradient panels and glows over it, so it reads as a dim diorama behind the room board.", "Replace with a fresh gameplay capture (ideally 1920×1080) or bespoke key art; leave the right side uncluttered since the room board covers it.", "menu background library capture")

# --- Audio ---
AUDIO_INFO = {
    "menu_theme": ("Menu theme music", "84 BPM, D minor, 8 bars (~22.9 s) looping ambient groove: Dm–Bb–F–C pad chords, sparse bell melody, sub-bass drone and delay shimmer. Plays on the main menu.", "music loop menu ambient"),
    "shift_loop": ("Shift music loop", "104 BPM, D minor, 16 bars (~36.9 s) dungeon-shift groove: saw bass eighth notes, square arpeggio, pad chords, kick/snare/clap/hat and a simple lead motif. Plays throughout campaign shifts and Short Shift previews.", "music loop shift campaign"),
    "boss_loop": ("Boss Overtime music loop", "136 BPM, 16 bars (~28.2 s) urgent arcade loop: four-on-the-floor kick, driving saw bass, dense 16th arpeggios, snare/clap, hats and motif over Dm–Bb–Gm–A. Plays during Boss Overtime.", "music loop boss urgent"),
    "infinite_loop": ("Mode 08 Infinite music loop", "118 BPM, 16-bar (~32.5 s) synthwave loop over Am–F–C–G with pulsing square arps, kick/clap/hats, pads and echo. Plays in 0xTREAM Infinite.", "music loop infinite synthwave"),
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

CATEGORIES = ["Sprites", "Textures", "UI", "Audio", "Fonts"]
CAT_DIR = {"Sprites": "sprites", "Textures": "textures", "UI": "ui", "Audio": "audio", "Fonts": "fonts"}

GROUPS = OrderedDict([
    ("Sprites", [("Player", lambda n: n == "janitor.png"),
                 ("Bosses", lambda n: n.startswith("boss_")),
                 ("Enemies", lambda n: n != "janitor.png" and not n.startswith("boss_"))]),
    ("Textures", [("Floors", lambda n: n.startswith("floor_")),
                  ("Walls", lambda n: n.startswith("wall_")),
                  ("Rugs", lambda n: n.startswith("rug_")),
                  ("Props", lambda n: n.startswith("prop_")),
                  ("Messes", lambda n: n.startswith("mess_")),
                  ("Hazards", lambda n: n.startswith("hazard_")),
                  ("FX Sprites", lambda n: n.startswith("fx_"))]),
    ("UI", [("Portrait, Icons & Backgrounds", lambda n: True)]),
    ("Audio", [("Music Loops", lambda n: n in ("menu_theme.wav", "shift_loop.wav", "boss_loop.wav", "infinite_loop.wav")),
               ("Sound Effects", lambda n: n.startswith("sfx_"))]),
    ("Fonts", [("Typefaces & Licenses", lambda n: True)]),
])


def classify(cat: str, name: str) -> str:
    for gname, test in GROUPS[cat]:
        if test(name):
            return gname
    return GROUPS[cat][-1][0]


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


def build_entries():
    entries = []
    missing_info = []
    for cat in CATEGORIES:
        d = ASSETS / CAT_DIR[cat]
        files = sorted(p for p in d.iterdir() if p.is_file() and p.suffix != ".import")
        # hand-tuned order within groups
        def sort_key(p: Path):
            n = p.name
            if cat == "Sprites":
                if n == "janitor.png": return (0, n)
                if n.startswith("boss_"): return (1, n)
                return (2, n)
            if cat == "Audio":
                return (0 if n in ("menu_theme.wav", "shift_loop.wav", "boss_loop.wav", "infinite_loop.wav") else 1, n)
            return (0, n)
        for p in sorted(files, key=sort_key):
            rel = f"{CAT_DIR[cat]}/{p.name}"
            meta = INFO.get(rel)
            if meta is None:
                missing_info.append(rel)
                meta = {"title": p.stem, "desc": "(description missing)", "tip": "", "tags": ""}
            mm = media_meta(p, cat, p.name)
            entries.append({
                "rel": rel, "cat": cat, "group": classify(cat, p.name), "name": p.name,
                "title": meta["title"], "desc": meta["desc"], "tip": meta.get("tip", ""), "tags": meta.get("tags", ""),
                "size": p.stat().st_size, **mm,
            })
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
        if e["kind"] == "image":
            thumb = f'<span class="thumb thumb-image"><img loading="lazy" src="game_assets/{rel}" alt="" draggable="false"></span>'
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
        cards.append(
            f'<button class="asset-card" type="button" data-path="{rel}" data-cat="{cat}" data-search="{search}" aria-label="Open details for {title}">'
            f'{thumb}'
            f'<span class="card-body"><span class="card-title">{title}</span><span class="card-path">{rel}</span>'
            f'<span class="card-meta"><span class="badge badge-group">{cat} · {group}</span>{log_badge}<span class="badge badge-note" hidden>Note</span></span></span>'
            f'</button>'
        )
    return "\n".join(cards)


def public_asset(e: dict) -> dict:
    return {
        "rel": e["rel"], "cat": e["cat"], "group": e["group"], "name": e["name"],
        "title": e["title"], "desc": e["desc"], "tip": e["tip"], "tags": e["tags"],
        "size": e["size"], "size_fmt": e["size_fmt"], "dims": e["dims"],
        "kind": e["kind"], "preview": e["preview"], "license_text": (e.get("license_text") or "")[:4000],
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
        return '<span class="prop-chip done">Every prop has an approved 3D pass.</span>'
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
    entries = attach_logs(build_entries())
    counts = {c: sum(1 for e in entries if e["cat"] == c) for c in CATEGORIES}
    counts["All"] = len(entries)
    total_size = sum(e["size"] for e in entries)
    total_logs = sum(e["log_count"] for e in entries)
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    reviews_payload = review_status.collect_reviews(ROOT / "art_src")
    review_analysis.enrich_payload(ROOT / "art_src", reviews_payload)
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
        index.append(row)
    (ASSETS.parent / "asset_index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    build_project_overview(entries, total_logs, total_size, reviews_payload, generated)


if __name__ == "__main__":
    main()
