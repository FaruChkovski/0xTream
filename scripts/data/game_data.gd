class_name GameData
extends RefCounted
## Central, data-only catalogs for 0xtream's reusable arena engine.

const CHAT_NAMES: Array[String] = [
	"mop_goblin", "SudsUp", "BucketBoi", "0xLurker", "CleanQueen", "RatTrainAndy",
	"grease_trap", "LavaEnjoyer", "definitely_not_chat", "DieselDave", "Chikovski_99",
	"Mod_Bob", "NightShiftNate", "soap_diff", "PuddlePirate", "SirSqueaky", "MoppingMa'am",
	"unpaid_intern", "clankposting", "LichPlease", "TidyTyrant", "DungeonDad", "MopGasm",
	"ctrl_clean", "BroomstickBob", "WetFloor", "dust_bunny", "OverTimeOscar", "GoblinGretchen",
	"HeadJanitor", "mop_supremacy", "intern_andy", "SpongeWorthy", "RinseAndRepeat",
]
const CHAT_COLORS: Array[String] = [
	"#c4b5fd", "#fbbf24", "#5eead4", "#f472b6", "#93c5fd", "#86efac", "#fb923c", "#e879f9", "#fca5a5",
]

const MODIFIERS: Dictionary = {
	"mop_frenzy": {
		"title": "2x MOP SPEED", "desc": "Mop attacks twice as fast for 35s.",
		"category": "buff", "icon": "res://assets/ui/icon_spin.png", "weight": 1.15,
		"max_stacks": 2, "duration": 35.0, "keep_on_boss": true, "pulse": 0.0, "color": "#a78bfa",
	},
	"big_bonk": {
		"title": "BIG BONK", "desc": "Mop damage +40% for 35s.",
		"category": "buff", "icon": "res://assets/ui/icon_mop.png", "weight": 1.1,
		"max_stacks": 2, "duration": 35.0, "keep_on_boss": true, "pulse": 0.0, "color": "#fbbf24",
	},
	"wide_spin": {
		"title": "WIDE SPIN", "desc": "Mop Spin +50% size, 20% faster recharge.",
		"category": "buff", "icon": "res://assets/ui/icon_spin.png", "weight": 1.0,
		"max_stacks": 2, "duration": 35.0, "keep_on_boss": true, "pulse": 0.0, "color": "#a78bfa",
	},
	"turbo_soap": {
		"title": "TURBO SOAP", "desc": "Soap Dash recharges 40% faster and refills now.",
		"category": "buff", "icon": "res://assets/ui/icon_soap.png", "weight": 0.95,
		"max_stacks": 2, "duration": 30.0, "keep_on_boss": true, "pulse": 0.0, "color": "#67e8f9",
	},
	"clean_freak": {
		"title": "CLEAN FREAK", "desc": "Cleaning is 80% faster with a bigger scrub radius.",
		"category": "buff", "icon": "res://assets/ui/icon_dirt.png", "weight": 0.95,
		"max_stacks": 2, "duration": 35.0, "keep_on_boss": true, "pulse": 0.0, "color": "#86efac",
	},
	"thick_bucket": {
		"title": "THICK BUCKET", "desc": "Gain 25 shield. Slam shields +30% for 35s.",
		"category": "buff", "icon": "res://assets/ui/icon_bucket.png", "weight": 0.85,
		"max_stacks": 2, "duration": 35.0, "keep_on_boss": true, "pulse": 0.0, "color": "#93c5fd",
	},
	"gold_rush": {
		"title": "OVERTIME PAY", "desc": "Gold from everything +50% for 35s.",
		"category": "buff", "icon": "res://assets/ui/icon_coin.png", "weight": 0.8,
		"max_stacks": 2, "duration": 35.0, "keep_on_boss": true, "pulse": 0.0, "color": "#fbbf24",
	},
	"healing_suds": {
		"title": "HEALING SUDS", "desc": "Heal 20% HP, then regenerate 1.5 HP/s for 20s.",
		"category": "buff", "icon": "res://assets/ui/icon_heart.png", "weight": 0.75,
		"max_stacks": 2, "duration": 20.0, "keep_on_boss": true, "pulse": 0.0, "color": "#fca5a5",
	},
	"rat_swarm": {
		"title": "SUB-TRAIN SWARM", "desc": "Chat summons a swarm of rats. Have fun!",
		"category": "summon", "icon": "res://assets/ui/icon_skull.png", "weight": 1.0,
		"max_stacks": 4, "duration": 8.0, "keep_on_boss": false, "pulse": 9.0, "color": "#fbbf24",
	},
	"elite_rush": {
		"title": "ELITE REINFORCEMENTS", "desc": "A pack of elite room monsters crashes the shift.",
		"category": "summon", "icon": "res://assets/ui/icon_skull.png", "weight": 0.7,
		"max_stacks": 3, "duration": 8.0, "keep_on_boss": false, "pulse": 14.0, "color": "#fb923c",
	},
	"cursed_books": {
		"title": "OVERDUE BOOKS", "desc": "Cursed books fly in to collect late fees. Bonus XP.",
		"category": "summon", "icon": "res://assets/ui/icon_skull.png", "weight": 0.8,
		"max_stacks": 3, "duration": 8.0, "keep_on_boss": false, "pulse": 12.0, "color": "#c084fc",
	},
	"floor_lava": {
		"title": "FLOOR IS LAVA!", "desc": "Telegraphed lava vents erupt all over the room.",
		"category": "prank", "icon": "res://assets/ui/icon_fire.png", "weight": 1.05,
		"max_stacks": 3, "duration": 16.0, "keep_on_boss": false, "pulse": 8.0, "color": "#fb923c",
	},
	"falling_anvils": {
		"title": "FALLING ANVILS", "desc": "Look up! Actually, don't. Dodge the red circles.",
		"category": "prank", "icon": "res://assets/ui/icon_fire.png", "weight": 1.0,
		"max_stacks": 3, "duration": 16.0, "keep_on_boss": false, "pulse": 7.5, "color": "#fb923c",
	},
	"greased_floor": {
		"title": "GREASED FLOOR", "desc": "Grease slicks slow you down. Chat is delighted.",
		"category": "prank", "icon": "res://assets/ui/icon_fire.png", "weight": 0.95,
		"max_stacks": 2, "duration": 25.0, "keep_on_boss": false, "pulse": 10.0, "color": "#fbbf24",
	},
	"dust_storm": {
		"title": "DUST STORM", "desc": "Blinding dust clouds choke the arena.",
		"category": "prank", "icon": "res://assets/ui/icon_fire.png", "weight": 0.85,
		"max_stacks": 2, "duration": 25.0, "keep_on_boss": false, "pulse": 11.0, "color": "#93c5fd",
	},
	"tax_audit": {
		"title": "TAX AUDIT", "desc": "Lose 10% gold. Enemies drop 2x XP for 25s.",
		"category": "prank", "icon": "res://assets/ui/icon_fire.png", "weight": 0.75,
		"max_stacks": 2, "duration": 25.0, "keep_on_boss": false, "pulse": 0.0, "color": "#fca5a5",
	},
	"double_trouble": {
		"title": "DOUBLE TROUBLE", "desc": "Enemy waves arrive twice as fast for 20s.",
		"category": "prank", "icon": "res://assets/ui/icon_fire.png", "weight": 0.9,
		"max_stacks": 2, "duration": 20.0, "keep_on_boss": false, "pulse": 0.0, "color": "#fb923c",
	},
}

const ENEMIES: Dictionary = {
	# NG+0 Room 1 baseline: 2-3 HP swarm/chaser, 5-8 HP brute/charger, 1 dmg per hit
	"mudling": {"name": "Mudling", "sprite": "mudling", "archetype": "chaser", "hp": 3.0, "speed": 1.9, "damage": 1.0, "radius": 0.62, "xp": 1.0, "gold": 1.0, "height": 1.35, "cost": 1.0},
	"moss_slime": {"name": "Moss Slime", "sprite": "moss_slime", "archetype": "swarm", "hp": 2.0, "speed": 2.7, "damage": 1.0, "radius": 0.5, "xp": 1.0, "gold": 1.0, "height": 1.12, "cost": 0.5},
	"rat": {"name": "Castle Rat", "sprite": "rat", "archetype": "swarm", "hp": 2.5, "speed": 3.1, "damage": 1.0, "radius": 0.45, "xp": 1.0, "gold": 1.0, "height": 0.85, "cost": 0.5},
	"food_scrap": {"name": "Angry Drumstick", "sprite": "food_scrap", "archetype": "swarm", "hp": 3.0, "speed": 2.8, "damage": 1.0, "radius": 0.5, "xp": 1.0, "gold": 1.0, "height": 1.05, "cost": 0.5},
	"feast_guard": {"name": "Feast Guard", "sprite": "feast_guard", "archetype": "brute", "hp": 8.0, "speed": 1.15, "damage": 2.0, "radius": 0.9, "xp": 3.0, "gold": 2.0, "height": 1.85, "cost": 2.0, "knock_resist": 0.6},
	"sauce_slinger": {"name": "Saucy Server", "sprite": "boil_goblin", "tint": Color(1.0, 0.72, 0.62), "archetype": "shooter", "hp": 7.0, "speed": 1.6, "damage": 2.0, "radius": 0.62, "xp": 3.0, "gold": 2.0, "height": 1.5, "cost": 1.5, "proj_color": Color(0.96, 0.62, 0.18), "proj_speed": 5.0},
	"armor_scrap": {"name": "Haunted Armor", "sprite": "armor_scrap", "archetype": "chaser", "hp": 8.0, "speed": 2.0, "damage": 3.0, "radius": 0.62, "xp": 3.0, "gold": 2.0, "height": 1.5, "cost": 1.5, "knock_resist": 0.6},
	"oil_blob": {"name": "Oil Blob", "sprite": "oil_blob", "archetype": "swarm", "hp": 2.0, "speed": 2.5, "damage": 1.0, "radius": 0.5, "xp": 1.0, "gold": 1.0, "height": 1.0, "cost": 0.5},
	"spike_imp": {"name": "Spike Imp", "sprite": "spike_imp", "archetype": "charger", "hp": 8.0, "speed": 1.8, "damage": 2.0, "radius": 0.6, "xp": 3.0, "gold": 2.0, "height": 1.35, "cost": 1.5},
	"rust_knight": {"name": "Rust Knight", "sprite": "rust_knight", "archetype": "brute", "hp": 12.0, "speed": 1.1, "damage": 4.0, "radius": 0.95, "xp": 5.0, "gold": 3.0, "height": 1.95, "cost": 2.5, "knock_resist": 0.65},
	"acid_slime": {"name": "Acid Slime", "sprite": "acid_slime", "archetype": "swarm", "hp": 4.0, "speed": 2.6, "damage": 2.0, "radius": 0.52, "xp": 2.0, "gold": 1.0, "height": 1.05, "cost": 0.7},
	"boil_goblin": {"name": "Boil Goblin", "sprite": "boil_goblin", "archetype": "shooter", "hp": 8.0, "speed": 1.6, "damage": 3.0, "radius": 0.62, "xp": 4.0, "gold": 2.0, "height": 1.5, "cost": 1.8, "proj_color": Color(0.6, 0.87, 0.24), "proj_speed": 5.4},
	"cursed_book": {"name": "Cursed Book", "sprite": "cursed_book", "archetype": "shooter", "hp": 8.0, "speed": 1.7, "damage": 3.0, "radius": 0.62, "xp": 4.0, "gold": 2.0, "height": 1.25, "cost": 1.5, "proj_color": Color(0.96, 0.45, 0.72), "proj_speed": 5.8},
	"dust_wraith": {"name": "Dust Wraith", "sprite": "dust_wraith", "archetype": "chaser", "hp": 8.0, "speed": 2.2, "damage": 3.0, "radius": 0.62, "xp": 3.0, "gold": 2.0, "height": 1.55, "cost": 1.5},
	"skeleton": {"name": "Skeleton", "sprite": "skeleton", "archetype": "chaser", "hp": 6.0, "speed": 2.1, "damage": 3.0, "radius": 0.58, "xp": 3.0, "gold": 2.0, "height": 1.55, "cost": 1.5},
	"crypt_skeleton": {"name": "Crypt Skeleton", "sprite": "crypt_skeleton", "archetype": "chaser", "hp": 8.0, "speed": 2.2, "damage": 4.0, "radius": 0.58, "xp": 4.0, "gold": 2.0, "height": 1.55, "cost": 1.8},
	"bone_brute": {"name": "Bone Brute", "sprite": "bone_brute", "archetype": "brute", "hp": 15.0, "speed": 1.05, "damage": 5.0, "radius": 0.95, "xp": 6.0, "gold": 3.0, "height": 2.05, "cost": 2.5, "knock_resist": 0.65},
	"imp_guard": {"name": "Imp Guard", "sprite": "imp_guard", "archetype": "chaser", "hp": 6.0, "speed": 2.35, "damage": 3.0, "radius": 0.58, "xp": 3.0, "gold": 2.0, "height": 1.45, "cost": 1.5},
	"demon_caster": {"name": "Demon Caster", "sprite": "demon_caster", "archetype": "shooter", "hp": 8.0, "speed": 1.65, "damage": 3.0, "radius": 0.62, "xp": 4.0, "gold": 2.0, "height": 1.5, "cost": 1.8, "proj_color": Color(1.0, 0.36, 0.36), "proj_speed": 6.0},
	"gold_slime": {"name": "Gold Slime", "sprite": "gold_slime", "archetype": "swarm", "hp": 4.0, "speed": 2.8, "damage": 2.0, "radius": 0.5, "xp": 2.0, "gold": 2.0, "height": 1.05, "cost": 0.7},
}

const BOSSES: Dictionary = {
	"boss_mud": {
		"name": "Sir Mud-a-Lot", "title": "The Drenched Defender", "sprite": "boss_mud", "hp": 1300.0,
		"speed": 1.35, "radius": 1.3, "contact_damage": 14.0, "contact_cd": 0.9, "ability_cd": 1.9,
		"abilities": ["slam", "charge", "summon", "cross_charge"], "summon_pool": ["moss_slime", "mudling"],
		"phase2_abilities": ["slam", "cross_charge", "summon", "charge"],
		"arena_mechanic": "Mud-Wake Cross-Charge", "charge_trail": "mud",
		"rain_effect": "grease", "rain_damage": 12.0, "rain_hazard": "slow", "height": 3.7,
		"accent": Color(0.66, 0.52, 0.98), "hazard_color": Color(0.55, 0.38, 0.24), "phase2_cd_mult": 0.72,
	},
	"boss_feast": {
		"name": "The Feast Beast", "title": "A Haunted Banquet With Legs", "sprite": "boss_feast", "hp": 1700.0,
		"speed": 1.45, "radius": 1.45, "contact_damage": 15.0, "contact_cd": 0.9, "ability_cd": 1.8,
		"abilities": ["charge", "rain", "slam", "summon"], "summon_pool": ["food_scrap", "rat"],
		"phase2_abilities": ["cross_charge", "rain", "slam", "summon", "charge"],
		"arena_mechanic": "Grease-Trail Banquet Run", "charge_trail": "grease",
		"rain_effect": "grease", "rain_damage": 12.0, "rain_hazard": "slow", "height": 3.55,
		"accent": Color(0.98, 0.66, 0.2), "hazard_color": Color(0.85, 0.62, 0.25), "phase2_cd_mult": 0.72,
	},
	"boss_clank": {
		"name": "Rustlord Clank", "title": "The Walking Scrap Pile", "sprite": "boss_clank", "hp": 2100.0,
		"speed": 1.15, "radius": 1.4, "contact_damage": 18.0, "contact_cd": 0.95, "ability_cd": 1.85,
		"abilities": ["charge", "pull", "radial", "slam"], "summon_pool": ["armor_scrap", "spike_imp"],
		"phase2_abilities": ["magnet_burst", "cross_charge", "radial", "slam"],
		"arena_mechanic": "Scrap Magnet Burst", "charge_trail": "oil",
		"rain_effect": "grease", "rain_damage": 13.0, "rain_hazard": "slow", "height": 3.85,
		"accent": Color(0.96, 0.56, 0.26), "hazard_color": Color(0.22, 0.18, 0.34), "phase2_cd_mult": 0.72,
	},
	"boss_boils": {
		"name": "Professor Boils", "title": "Tenured & Unstable", "sprite": "boss_boils", "hp": 2400.0,
		"speed": 1.3, "radius": 1.3, "contact_damage": 14.0, "contact_cd": 0.9, "ability_cd": 1.7,
		"abilities": ["rain", "radial", "summon", "quad_rain"], "summon_pool": ["acid_slime", "oil_blob"],
		"phase2_abilities": ["quad_rain", "radial", "summon", "rain"],
		"arena_mechanic": "Quadrant Acid Flasks",
		"rain_effect": "acid_pool", "rain_damage": 10.0, "rain_hazard": "acid", "height": 3.9,
		"accent": Color(0.61, 0.9, 0.34), "hazard_color": Color(0.45, 0.84, 0.24), "phase2_cd_mult": 0.7,
	},
	"boss_lich": {
		"name": "The Arch-Lich of Late Fees", "title": "Your Borrowed Book Is Overdue", "sprite": "boss_lich", "hp": 2700.0,
		"speed": 1.25, "radius": 1.25, "contact_damage": 13.0, "contact_cd": 0.9, "ability_cd": 1.7,
		"abilities": ["radial", "summon", "rain", "laser_grid", "edge_summon"], "summon_pool": ["cursed_book", "dust_wraith"],
		"phase2_abilities": ["laser_grid", "edge_summon", "radial", "rain", "laser"],
		"arena_mechanic": "Shelf-Line Laser Grid + Edge Tomes",
		"rain_effect": "anvil", "rain_damage": 16.0, "rain_hazard": "slow", "height": 3.9,
		"accent": Color(0.42, 0.84, 0.97), "hazard_color": Color(0.44, 0.3, 0.84), "phase2_cd_mult": 0.7,
	},
	"boss_bones": {
		"name": "Warden Bones", "title": "The Eternal Night Watch", "sprite": "boss_bones", "hp": 3000.0,
		"speed": 1.35, "radius": 1.45, "contact_damage": 19.0, "contact_cd": 0.95, "ability_cd": 1.8,
		"abilities": ["pull", "slam", "edge_summon", "charge"], "summon_pool": ["skeleton", "crypt_skeleton"],
		"phase2_abilities": ["pull", "slam", "edge_summon", "cross_charge", "summon"],
		"arena_mechanic": "Edge Pack + Chain Yank",
		"rain_effect": "grease", "rain_damage": 14.0, "rain_hazard": "slow", "height": 4.05,
		"accent": Color(0.4, 0.9, 0.97), "hazard_color": Color(0.16, 0.2, 0.32), "phase2_cd_mult": 0.7,
	},
	"boss_ceo": {
		"name": "The Demon CEO", "title": "Chief Executive Overlord", "sprite": "boss_ceo", "hp": 3600.0,
		"speed": 1.45, "radius": 1.35, "contact_damage": 18.0, "contact_cd": 1.0, "ability_cd": 1.55,
		"abilities": ["laser_grid", "rain", "summon", "cross_charge", "radial", "slam"], "summon_pool": ["imp_guard", "demon_caster", "gold_slime"],
		"phase2_abilities": ["laser_grid", "quad_rain", "edge_summon", "cross_charge", "radial", "laser"],
		"arena_mechanic": "Executive Laser Grid + Quadrant Anvils",
		"rain_effect": "anvil", "rain_damage": 17.0, "rain_hazard": "slow", "height": 3.95,
		"accent": Color(0.98, 0.45, 0.36), "hazard_color": Color(0.96, 0.72, 0.26), "phase2_cd_mult": 0.72,
	},
}

const UPGRADES: Dictionary = {
	# Flat +1 damage per level, max_level caps total flat bonus.
	# Starting at 1 dmg (NG+0 Room 1) a full build reaches ~3-5 dmg per hit.
	"mop_damage": {"title": "Heavy Mop", "desc": "Mop damage +1 per level (max +6)", "icon": "res://assets/ui/icon_mop.png", "max_level": 6, "weight": 1.1, "rarity": "common"},
	"mop_speed": {"title": "Quick Wrists", "desc": "Mop attacks 12% faster", "icon": "res://assets/ui/icon_spin.png", "max_level": 5, "weight": 1.1, "rarity": "common"},
	"mop_reach": {"title": "Long Handle", "desc": "Mop range +15%", "icon": "res://assets/ui/icon_mop.png", "max_level": 4, "weight": 0.9, "rarity": "common"},
	"spin_size": {"title": "Wide Spin", "desc": "Mop Spin size and damage +1 per level (max +4)", "icon": "res://assets/ui/icon_spin.png", "max_level": 4, "weight": 0.95, "rarity": "rare"},
	"spin_cd": {"title": "Swirl Practice", "desc": "Mop Spin recharges 12% faster", "icon": "res://assets/ui/icon_clock.png", "max_level": 4, "weight": 0.9, "rarity": "common"},
	"slam_power": {"title": "Heavy Bucket", "desc": "Bucket Slam damage +1 per level (max +4) and shield +2 per level", "icon": "res://assets/ui/icon_bucket.png", "max_level": 4, "weight": 0.95, "rarity": "common"},
	"slam_cd": {"title": "Bucket Reflex", "desc": "Bucket Slam recharges 12% faster", "icon": "res://assets/ui/icon_clock.png", "max_level": 4, "weight": 0.85, "rarity": "common"},
	"dash_charge": {"title": "Extra Suds", "desc": "Soap Dash gets +1 charge", "icon": "res://assets/ui/icon_soap.png", "max_level": 2, "weight": 0.55, "rarity": "epic"},
	"dash_cd": {"title": "Slippery When Clean", "desc": "Soap Dash recharges 14% faster", "icon": "res://assets/ui/icon_soap.png", "max_level": 4, "weight": 0.9, "rarity": "common"},
	"move_speed": {"title": "Fresh Socks", "desc": "Move speed +8%", "icon": "res://assets/ui/icon_boot.png", "max_level": 4, "weight": 0.95, "rarity": "common"},
	"max_hp": {"title": "Union Health Plan", "desc": "Max HP +3 per level (max +15) and heal +3 per level", "icon": "res://assets/ui/icon_heart.png", "max_level": 5, "weight": 0.9, "rarity": "common"},
	"clean_speed": {"title": "Elbow Grease", "desc": "Cleaning speed +20%, scrub radius +10%", "icon": "res://assets/ui/icon_dirt.png", "max_level": 4, "weight": 0.95, "rarity": "common"},
	"pickup": {"title": "Magnet Mop", "desc": "Pickup radius +25%", "icon": "res://assets/ui/icon_magnet.png", "max_level": 3, "weight": 0.75, "rarity": "rare"},
	"armor": {"title": "Thick Apron", "desc": "Damage taken -8%", "icon": "res://assets/ui/icon_shield.png", "max_level": 4, "weight": 0.8, "rarity": "rare"},
	"luck": {"title": "Lucky Bucket", "desc": "XP +12% and gold +10%", "icon": "res://assets/ui/icon_xp_gain.png", "max_level": 3, "weight": 0.7, "rarity": "rare"},
}

const PERKS: Dictionary = {
	"room_01_courtyard": {"id": "rubber_boots", "title": "Rubber Boots", "desc": "+10% move speed in every room.", "icon": "res://assets/ui/icon_boot.png"},
	"room_02_great_hall": {"id": "golden_spatula", "title": "Golden Spatula", "desc": "+15% gold from everything.", "icon": "res://assets/ui/icon_coin.png"},
	"room_03_armory": {"id": "rustproof_bucket", "title": "Rustproof Bucket", "desc": "+15% max HP.", "icon": "res://assets/ui/icon_bucket.png"},
	"room_04_alchemy_lab": {"id": "stable_formula", "title": "Stable Formula", "desc": "+15% Mop Spin and Bucket Slam damage.", "icon": "res://assets/ui/icon_star.png"},
	"room_05_royal_library": {"id": "speed_reader", "title": "Speed Reader", "desc": "+20% XP from all sources.", "icon": "res://assets/ui/icon_xp.png"},
	"room_06_dungeon_cellar": {"id": "night_vision", "title": "Night Vision", "desc": "+20% pickup radius and +10% cleaning speed.", "icon": "res://assets/ui/icon_magnet.png"},
	"room_07_throne_room": {"id": "ceo_severance", "title": "CEO Severance Package", "desc": "+20% mop damage.", "icon": "res://assets/ui/icon_mop.png"},
}

const RARITY_COLORS: Dictionary = {
	"common": Color("#cbd5e1"),
	"rare": Color("#60a5fa"),
	"epic": Color("#c084fc"),
}

const CATEGORY_COLORS: Dictionary = {
	"buff": Color("#a78bfa"),
	"summon": Color("#fbbf24"),
	"prank": Color("#fb7185"),
}


static func enemy_cost(enemy_id: String) -> float:
	return float(ENEMIES.get(enemy_id, {}).get("cost", 2.0))


static func category_color(category: String) -> Color:
	return CATEGORY_COLORS.get(category, Color("#c4b5fd"))


static func upgrade_rarity_color(rarity: String) -> Color:
	return RARITY_COLORS.get(rarity, Color("#cbd5e1"))

