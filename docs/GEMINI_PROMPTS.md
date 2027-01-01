# Gemini Prompt Pack & Art Handoff

Use this pack when generating replacement or additional illustrations with Gemini. Drop raw images into `art_src/` (Godot-ignored), then run `tools/process_sprites.py`. Processed PNGs belong in `assets/sprites/` (or `assets/textures/`, `assets/ui/`) and keep the existing filenames so the game picks them up with no code changes.

## 1. Art Direction (apply to every character prompt)

> **Style:** hand-painted 2D indie cartoon, dark fantasy dungeon comedy, bold thick dark-ink outlines (#1B1226), clean cel-shaded fills with one highlight layer and one shadow layer, exaggerated readable silhouette, slightly chunky proportions, exhausted-but-heroic mood. Palette: deep purple (#8B5CF6, #5B2EA8), warm gold (#F59E0B, #FFE08A), parchment cream, steel blue-grey, mud brown, toxic green, crimson accents. Bright, high contrast, readable at 96 px tall. No gradients to black, no realism, no anime proportions, no thin outlines, no text, no watermark, no UI frame.

**Chroma background line (characters only):**

> Flat solid pure chroma green background (#00FF00), perfectly even lighting on the background, no ground plane, no floor shadow, no green reflections on the character, full body visible with clear empty green margin on all four sides, character centered, facing three-quarter right toward camera, feet near the bottom third.

**Technical sheet settings:** PNG (or highest-quality JPG then PNG), square 1024×1024 preferred. Generate **one character per image**. For multiple frames, ask for a clean 2×2 or 3×3 grid with equal cells and no overlapping between cells, then use `process_sprites.py --mode sheet --rows R --cols C`.

Why flood-fill keying matters: the pipeline removes only green connected to the image border. That means a green slime's body, leaves, acid, or emerald gems stay intact even when they are pure green. Still, avoid pure `#00FF00` on the outer silhouette so the subject does not get eaten by the border fill.

## 2. Ready-to-use Character Prompts

### Player — `janitor` (`assets/sprites/janitor.png`)

> A tired night-shift castle janitor hero, full body, three-quarter right, holding a glowing purple magic mop in one hand and a dented steel bucket as a shield in the other. Wears a dented cooking-pot helmet with a gold rivet badge, purple tunic, brown leather apron with stitched pocket, heavy boots, a band-aid on his cheek, five-o'clock shadow, heavy-lidded exhausted eyes, small frown. Old wooden mop handle; a swirling cluster of lavender and white magic mop fibers glows violet at the mop head. Chunky cartoon proportions, thick dark ink outlines, hand-painted indie game sprite, bold readable silhouette, deep purple and warm gold palette. Flat solid #00FF00 background, no shadow, no text, centered, full body with green margin.

### Enemies (single images, lowercase filenames)

- **`mudling`**: "A grumpy little mud monster blob with stubby arms, wet brown clay body, mossy rocks on its shoulders, glowing amber eyes, tiny grass tuft on its head, dripping mud droplets."
- **`moss_slime`**: "A cheerful green slime with two-leaf sprout on top, glossy jelly highlights, bubbles inside, stubby round body."
- **`acid_slime`**: "A bright lime-green angry slime with big bubbles rising from its back, fangs, toxic glow, glossy highlights."
- **`oil_blob`**: "A grumpy oil-spill blob, dark indigo-black body with cyan and purple rainbow sheen, yellow glowing eyes, dripping tar edges."
- **`gold_slime`**: "A smug gold-slime wearing a tiny jeweled crown, molten gold body, sparkles, coins embedded in its side."
- **`rat`**: "A scrappy grey castle rat, side-on three-quarter right, big round pink ears, red angry eyes, buck teeth, long pink tail, hunched back."
- **`food_scrap`**: "An angry flying roast-drumstick monster with small feathery angel wings, crispy golden-brown skin, bone handle, tiny fangs, motion sparkles."
- **`feast_guard`**: "A fat gluttonous knight in stained steel armor and red tabard with gold crossed-utensil emblem, plumed pot helmet, tiny glowing eyes through visor, giant fork in one hand, roast turkey leg in the other."
- **`sauce_slinger`** (uses sprite `boil_goblin.png` tinted orange at runtime): generate `boil_goblin` instead.
- **`armor_scrap`**: "A haunted empty suit of floating armor: steel knight helmet with lavender plume, glowing cyan eyes in the visor, floating pauldrons, chest plate, gauntlet holding a short sword, tattered purple spectral tail instead of legs."
- **`spike_imp`**: "A small orange imp mechanic with cream horns, bat wings, pointed ears, toothy grin, holding a big steel wrench, impish tail."
- **`rust_knight`**: "A bulky knight in rusted blue-grey plate armor with horned bucket helmet, orange glowing eyes, rust patches, big battle axe, tattered purple cape."
- **`boil_goblin`**: "A manic green goblin chemist with huge round brass goggles, spiky white hair, long pointed ears, toothy grin, white lab coat, green tie, holding a bubbling Erlenmeyer flask of glowing green potion."
- **`cursed_book`**: "A floating open spellbook monster, purple cover, cream pages like wings, angry magenta eyes, fanged mouth across the spine, red bookmark tongue, glowing runes and hovering pages."
- **`dust_wraith`**: "A floating dusty ghost wrapped in an indigo hooded shroud with a tattered wavy hem, glowing cyan eyes in a dark hood, holding a small overdue library slip, drifting motes."
- **`skeleton`**, **`crypt_skeleton`** (same pose, cyan eyes instead of orange): "A goofy cartoon skeleton warrior with ivory bones, round skull, glowing fiery eyes, ragged purple shorts, rusty short sword raised and one fist up."
- **`bone_brute`**: "A huge hulking skeleton brute with oversized skull, glowing red eyes, thick ribcage, rusty pauldrons, carrying a giant bone club, snarling." 
- **`imp_guard`**: "A red devil guard imp with cream horns, bat wings, pointed tail, holding a tall pitchfork, leather belt with gold buckle, fanged grin."
- **`demon_caster`**: "A magenta-skinned demon accountant in a charcoal pinstripe suit and gold tie, holding a briefcase, snapping his fingers with a spark, horns, fangs, glowing red eyes, wing membranes behind."

### Bosses (640 px+ final, 1024×1024 source recommended)

- **`boss_mud` — Sir Mud-a-Lot**: "A huge muddy swamp knight boss, bucket-shaped steel helm caked in dripping mud with a moss-and-grass crown, glowing violet visor eyes, chest armor covered in mud and moss with a gold mop emblem, round wooden shield with crossed mop-and-bucket crest, giant staff topped with a glowing purple mop head, muddy greaves, muddy cape. Imposing but silly."
- **`boss_feast` — The Feast Beast**: "A haunted banquet table monster: long wooden table with red and gold scalloped tablecloth, carved giant mouth full of teeth with a tongue, two bulging mismatched eyes on the front, four chicken-drumstick legs, tabletop loaded with roast turkey, candles, goblets and pie, giant fork and knife arms, ghostly green and purple flames rising behind."
- **`boss_clank` — Rustlord Clank**: "A massive rusty suit of animated knight armor, horned bucket helm with glowing orange eyes, furnace chest glowing behind bars, mismatched giant shoulder pauldrons (one spiked, one with chain), huge spiked mace in one hand, giant double-bladed axe in the other, rust patches, purple cape, embers."
- **`boss_boils` — Professor Boils**: "A giant manic goblin chemistry professor, bright green skin, huge pointed ears with gold earrings, wild white hair, oversized brass goggles with swirling green lenses, white lab coat over purple shirt and green tie, yellow rubber gloves, raising a test tube in one hand and a huge bubbling green potion flask in the other, toxic green and purple fog."
- **`boss_lich` — The Arch-Lich of Late Fees**: "A giant floating open spellbook lich: open ivory pages with a skull emerging from the center, glowing cyan eye sockets, tall golden crown decorated with gems and a purple flame, tattered purple robe streaming below like a ghost tail, skeletal hands holding a giant red library stamp and a huge feather quill, floating purple candles, rune sparkles."
- **`boss_bones` — Warden Bones**: "A colossal skeleton prison warden, giant skull with glowing cyan eyes, iron morion helmet with a cyan candle flame, chain wrapped around one arm ending in a huge steel hook, other hand holding a glowing cyan lantern, armored spiked pauldrons, belt with big old keys, tattered dark guard cloak."
- **`boss_ceo` — The Demon CEO**: "A tall red demon corporate executive, slicked-back black hair with gold streak, tall curved horns, pointed ears, sharp suit with faint pinstripes and gold cufflinks, white shirt, gold tie, gold pocket square, holding a glowing golden briefcase in one hand and a golden laser pen with a red beam in the other, bat wings behind, pointed tail, red eyes, fanged smirk."

## 3. Textures, Props & UI Prompts

Textures do **not** use green screen. Ask for seamless patterns and save them as PNG under `assets/textures/`:

- `floor_courtyard` / `wall_courtyard`: "top-down seamless hand-painted mossy grey-green dungeon flagstones, thick dark mortar, irregular cracks, small moss patches, muted stormy palette, even flat orthographic lighting."
- `floor_great_hall` / `wall_great_hall`: "warm ochre stone floor tiles; wall of vertical oak wood planks with iron nails."
- `floor_armory` / `wall_armory`: "riveted steel floor plates and riveted steel wall panels, cool blue-grey, rust spots."
- `floor_alchemy_lab` / `wall_alchemy_lab`: "teal slate lab flagstones with lime-green stains; dark violet-blue stone wall with occasional green and purple stains."
- `floor_royal_library`: "ornate deep indigo carpet with repeating gold diamond lattice and star motifs." / `wall_royal_library`: "seamless wall of wooden bookshelves packed with colorful book spines, tiny gold spine bands."
- `floor_dungeon_cellar` / `wall_dungeon_cellar`: "rough dark slate cobblestone with teal damp patches; coarse dark stone blocks."
- `floor_throne_room` / `wall_throne_room`: "regal dark burgundy marble tiles with gold flecks; crimson stone wall with gold accents."
- `floor_infinite` / `wall_infinite`: "dark violet cyber-grid floor with glowing cyan and purple neon lines; dark purple metal panel wall."
- Puddles: transparent PNG (no green screen needed), 512×384, splat shapes with dark ink outline, thick highlights, matching palette for mud, grease, oil, acid, ink, slime, gold, lava, dust.
- Props (transparent PNG, billboard sprites): barrel, crate, stone pillar, standing torch, purple 0xTREAM banner, bookshelf, skull cauldron, throne, feast table, weapon rack, bone pile, gold pile, alchemy alembic, stone gargoyle. Keep filename `prop_<name>.png` and roughly same aspect ratio as existing assets so placement remains natural.

## 4. Processing & Integrating

```powershell
# 1. Generate raw image(s) into art_src/ (outside Godot's import).
# 2. Key + trim + resize + manifest:
python tools/process_sprites.py art_src/sir_mud_raw.png assets/sprites --name boss_mud --max-side 640 --pad 14 --contact-sheet artifacts/review_boss_mud.png

# 3. Inspect the contact sheet. For green halos try --tolerance 0.20 --despill 0.85.
#    For eaten interior greens, lower tolerance; for leftover green fringes, raise tolerance slightly.
# 4. Restart / run the game. Sprites are resolved by filename.
# 5. Validate and smoke-test:
godot --headless --path . --import
godot --headless --path . --script res://tools/verify_data.gd
python tools/run_smoke_tests.py --quick
```

- Sprite anchoring in game assumes **bottom-center = feet** (transparent trim + pad). Keep the character full-body and centered; don't crop limbs or weapons.
- Enemy visual heights are defined in `GameData.ENEMIES[*].height`; tints and projectile colors are also there. Boss heights live in `GameData.BOSSES[*].height` and are scaled ×1.45 automatically in `ArenaBoss`.
- Main menu boss art pulls `assets/sprites/<boss_id>.png`; replacing that file updates both the arena boss and menu preview.
- Contact sheets from development live in `artifacts/` and are not committed. Put approved review sheets in `docs/screenshots/` if useful.
