extends SceneTree
## Regenerates resources/rooms/*.tres. Run with:
##   godot --headless --path . --script res://tools/build_rooms.gd

func _init() -> void:
	var rooms: Array = []
	rooms.append({
		"id": "room_01_courtyard", "index": 1, "display_name": "The Courtyard",
		"subtitle": "Rain, mud and a knight with something to prove.",
		"boss_name": "Sir Mud-a-Lot", "boss_title": "The Drenched Defender", "boss_id": "boss_mud",
		"arena_theme": "courtyard", "floor_texture": "floor_courtyard", "wall_texture": "wall_courtyard",
		"background_color": Color(0.035, 0.05, 0.085), "floor_tint": Color(0.82, 0.9, 0.88), "wall_tint": Color(0.8, 0.86, 0.9),
		"light_color": Color(0.82, 0.9, 1.0), "accent_color": Color(0.77, 0.71, 0.99), "theme_color": Color(0.35, 0.6, 0.55),
		"particle_color": Color(0.74, 0.86, 0.95),
		"props": PackedStringArray(["prop_barrel", "prop_crate", "prop_gargoyle", "prop_pillar", "prop_banner", "prop_barrel"]),
		"hazard_texture": "mess_mud", "mess_texture": "mess_mud", "hazard_type": "mud",
		"enemy_pool": [{"id": "mudling", "weight": 3.0}, {"id": "moss_slime", "weight": 3.0}, {"id": "rat", "weight": 1.4}],
		"boss_adds": PackedStringArray(["moss_slime", "mudling"]), "boss_hp": 1300.0,
		"enemy_hp_scale": 1.0, "enemy_damage_scale": 1.0, "enemy_speed_scale": 1.0, "spawn_rate_scale": 1.0,
		"viewer_base": 1400, "hazard_interval": 6.5, "mess_interval": 1.4, "mess_quota": 24, "ambient_particle": "rain",
	})
	rooms.append({
		"id": "room_02_great_hall", "index": 2, "display_name": "The Great Hall",
		"subtitle": "A banquet gone bad. The leftovers bite back.",
		"boss_name": "The Feast Beast", "boss_title": "A Haunted Banquet With Legs", "boss_id": "boss_feast",
		"arena_theme": "great_hall", "floor_texture": "floor_great_hall", "wall_texture": "wall_great_hall", "rug_texture": "rug_great_hall",
		"background_color": Color(0.07, 0.045, 0.03), "floor_tint": Color(0.95, 0.82, 0.7), "wall_tint": Color(0.9, 0.78, 0.68),
		"light_color": Color(1.0, 0.72, 0.42), "accent_color": Color(0.98, 0.75, 0.32), "theme_color": Color(0.95, 0.55, 0.2),
		"particle_color": Color(1.0, 0.7, 0.35),
		"props": PackedStringArray(["prop_table", "prop_barrel", "prop_banner", "prop_pillar", "prop_crate", "prop_barrel"]),
		"hazard_texture": "mess_grease", "mess_texture": "mess_grease", "hazard_type": "grease",
		"enemy_pool": [{"id": "food_scrap", "weight": 3.0}, {"id": "rat", "weight": 2.0}, {"id": "sauce_slinger", "weight": 2.0}, {"id": "feast_guard", "weight": 1.2}],
		"boss_adds": PackedStringArray(["food_scrap", "rat"]), "boss_hp": 1700.0,
		"enemy_hp_scale": 1.1, "enemy_damage_scale": 1.04, "enemy_speed_scale": 1.02, "spawn_rate_scale": 1.06,
		"viewer_base": 2300, "hazard_interval": 6.2, "mess_interval": 1.3, "mess_quota": 26, "ambient_particle": "embers",
	})
	rooms.append({
		"id": "room_03_armory", "index": 3, "display_name": "The Armory",
		"subtitle": "Haunted steel, oil slicks and very loose spikes.",
		"boss_name": "Rustlord Clank", "boss_title": "The Walking Scrap Pile", "boss_id": "boss_clank",
		"arena_theme": "armory", "floor_texture": "floor_armory", "wall_texture": "wall_armory",
		"background_color": Color(0.03, 0.04, 0.07), "floor_tint": Color(0.85, 0.9, 1.0), "wall_tint": Color(0.85, 0.9, 1.0),
		"light_color": Color(0.72, 0.82, 1.0), "accent_color": Color(0.98, 0.62, 0.3), "theme_color": Color(0.42, 0.52, 0.72),
		"particle_color": Color(1.0, 0.62, 0.3),
		"props": PackedStringArray(["prop_weapons_rack", "prop_crate", "prop_barrel", "prop_banner", "prop_pillar", "prop_weapons_rack"]),
		"hazard_texture": "mess_oil", "mess_texture": "mess_oil", "hazard_type": "oil",
		"enemy_pool": [{"id": "armor_scrap", "weight": 3.0}, {"id": "oil_blob", "weight": 2.5}, {"id": "spike_imp", "weight": 2.2}, {"id": "rust_knight", "weight": 1.2}],
		"boss_adds": PackedStringArray(["armor_scrap", "spike_imp"]), "boss_hp": 2100.0,
		"enemy_hp_scale": 1.2, "enemy_damage_scale": 1.08, "enemy_speed_scale": 1.04, "spawn_rate_scale": 1.12,
		"viewer_base": 3300, "hazard_interval": 5.8, "mess_interval": 1.25, "mess_quota": 27, "ambient_particle": "embers",
	})
	rooms.append({
		"id": "room_04_alchemy_lab", "index": 4, "display_name": "The Alchemy Lab",
		"subtitle": "Do not drink the floor. Or the air. Or the goblins.",
		"boss_name": "Professor Boils", "boss_title": "Tenured & Unstable", "boss_id": "boss_boils",
		"arena_theme": "alchemy_lab", "floor_texture": "floor_alchemy_lab", "wall_texture": "wall_alchemy_lab",
		"background_color": Color(0.02, 0.05, 0.055), "floor_tint": Color(0.84, 0.94, 0.9), "wall_tint": Color(0.84, 0.86, 0.98),
		"light_color": Color(0.65, 0.95, 0.78), "accent_color": Color(0.56, 0.95, 0.42), "theme_color": Color(0.38, 0.65, 0.5),
		"particle_color": Color(0.62, 0.95, 0.42),
		"props": PackedStringArray(["prop_alembic", "prop_cauldron", "prop_bookshelf", "prop_banner", "prop_barrel", "prop_alembic"]),
		"hazard_texture": "mess_acid", "mess_texture": "mess_acid", "hazard_type": "acid",
		"enemy_pool": [{"id": "acid_slime", "weight": 3.0}, {"id": "oil_blob", "weight": 2.0}, {"id": "boil_goblin", "weight": 2.0}, {"id": "dust_wraith", "weight": 1.2}],
		"boss_adds": PackedStringArray(["acid_slime", "oil_blob"]), "boss_hp": 2400.0,
		"enemy_hp_scale": 1.3, "enemy_damage_scale": 1.12, "enemy_speed_scale": 1.06, "spawn_rate_scale": 1.18,
		"viewer_base": 4300, "hazard_interval": 5.4, "mess_interval": 1.2, "mess_quota": 28, "ambient_particle": "bubbles",
	})
	rooms.append({
		"id": "room_05_royal_library", "index": 5, "display_name": "The Royal Library",
		"subtitle": "Silence is golden. The late fees are cursed.",
		"boss_name": "The Arch-Lich of Late Fees", "boss_title": "Your Borrowed Book Is Overdue", "boss_id": "boss_lich",
		"arena_theme": "royal_library", "floor_texture": "floor_royal_library", "wall_texture": "wall_royal_library",
		"background_color": Color(0.025, 0.03, 0.075), "floor_tint": Color(0.9, 0.88, 1.0), "wall_tint": Color(0.92, 0.88, 0.95),
		"light_color": Color(0.72, 0.76, 1.0), "accent_color": Color(0.42, 0.84, 0.97), "theme_color": Color(0.42, 0.38, 0.78),
		"particle_color": Color(0.7, 0.72, 1.0),
		"props": PackedStringArray(["prop_bookshelf", "prop_pillar", "prop_banner", "prop_bookshelf", "prop_bones", "prop_bookshelf"]),
		"hazard_texture": "mess_ink", "mess_texture": "mess_ink", "hazard_type": "dust",
		"enemy_pool": [{"id": "cursed_book", "weight": 3.0}, {"id": "dust_wraith", "weight": 3.0}, {"id": "skeleton", "weight": 1.5}],
		"boss_adds": PackedStringArray(["cursed_book", "dust_wraith"]), "boss_hp": 2700.0,
		"enemy_hp_scale": 1.4, "enemy_damage_scale": 1.16, "enemy_speed_scale": 1.08, "spawn_rate_scale": 1.24,
		"viewer_base": 5400, "hazard_interval": 5.8, "mess_interval": 1.2, "mess_quota": 29, "ambient_particle": "motes",
	})
	rooms.append({
		"id": "room_06_dungeon_cellar", "index": 6, "display_name": "The Dungeon Cellar",
		"subtitle": "Rats, bones and fog thick enough to chew.",
		"boss_name": "Warden Bones", "boss_title": "The Eternal Night Watch", "boss_id": "boss_bones",
		"arena_theme": "dungeon_cellar", "floor_texture": "floor_dungeon_cellar", "wall_texture": "wall_dungeon_cellar",
		"background_color": Color(0.02, 0.03, 0.04), "floor_tint": Color(0.82, 0.86, 0.9), "wall_tint": Color(0.8, 0.84, 0.92),
		"light_color": Color(0.62, 0.82, 0.92), "accent_color": Color(0.4, 0.9, 0.97), "theme_color": Color(0.24, 0.4, 0.5),
		"particle_color": Color(0.65, 0.85, 0.95),
		"props": PackedStringArray(["prop_bones", "prop_barrel", "prop_crate", "prop_gargoyle", "prop_banner", "prop_cauldron"]),
		"hazard_texture": "hazard_dust", "mess_texture": "mess_slime", "hazard_type": "rat_swarm",
		"enemy_pool": [{"id": "rat", "weight": 3.0}, {"id": "skeleton", "weight": 2.5}, {"id": "crypt_skeleton", "weight": 1.5}, {"id": "bone_brute", "weight": 1.4}],
		"boss_adds": PackedStringArray(["skeleton", "crypt_skeleton"]), "boss_hp": 3000.0,
		"enemy_hp_scale": 1.46, "enemy_damage_scale": 1.18, "enemy_speed_scale": 1.1, "spawn_rate_scale": 1.28,
		"viewer_base": 6700, "hazard_interval": 6.8, "mess_interval": 1.15, "mess_quota": 30, "ambient_particle": "drips",
	})
	rooms.append({
		"id": "room_07_throne_room", "index": 7, "display_name": "The Throne Room",
		"subtitle": "The final performance review. Bring your mop.",
		"boss_name": "The Demon CEO", "boss_title": "Chief Executive Overlord", "boss_id": "boss_ceo",
		"arena_theme": "throne_room", "floor_texture": "floor_throne_room", "wall_texture": "wall_throne_room", "rug_texture": "rug_throne_room",
		"background_color": Color(0.055, 0.02, 0.035), "floor_tint": Color(0.95, 0.86, 0.86), "wall_tint": Color(0.94, 0.84, 0.86),
		"light_color": Color(1.0, 0.68, 0.55), "accent_color": Color(0.98, 0.74, 0.32), "theme_color": Color(0.62, 0.16, 0.26),
		"particle_color": Color(1.0, 0.72, 0.3),
		"props": PackedStringArray(["prop_throne", "prop_banner", "prop_gargoyle", "prop_gold_pile", "prop_pillar", "prop_banner"]),
		"hazard_texture": "hazard_lava", "mess_texture": "mess_gold", "hazard_type": "lasers",
		"enemy_pool": [{"id": "imp_guard", "weight": 3.0}, {"id": "demon_caster", "weight": 2.0}, {"id": "gold_slime", "weight": 2.5}, {"id": "skeleton", "weight": 1.5}],
		"boss_adds": PackedStringArray(["imp_guard", "demon_caster", "gold_slime"]), "boss_hp": 3600.0,
		"enemy_hp_scale": 1.5, "enemy_damage_scale": 1.22, "enemy_speed_scale": 1.1, "spawn_rate_scale": 1.28,
		"viewer_base": 8200, "hazard_interval": 9.0, "mess_interval": 1.1, "mess_quota": 32, "ambient_particle": "embers",
	})
	rooms.append({
		"id": "mode_08_infinite", "index": 8, "display_name": "0xtream Infinite",
		"subtitle": "No closing time. No mercy. Chat votes every 45 seconds.",
		"boss_name": "", "boss_title": "", "boss_id": "", "is_infinite": true,
		"shift_duration": 999999.0, "boss_duration": 1.0,
		"poll_interval": 45.0, "poll_duration": 7.0, "max_stacked_modifiers": 12,
		"arena_theme": "infinite", "floor_texture": "floor_infinite", "wall_texture": "wall_infinite", "rug_texture": "rug_infinite",
		"background_color": Color(0.035, 0.02, 0.07), "floor_tint": Color(0.95, 0.9, 1.0), "wall_tint": Color(0.9, 0.86, 1.0),
		"light_color": Color(0.72, 0.62, 1.0), "accent_color": Color(0.28, 0.9, 0.96), "theme_color": Color(0.46, 0.3, 0.85),
		"particle_color": Color(0.62, 0.9, 1.0),
		"props": PackedStringArray(["prop_pillar", "prop_cauldron", "prop_banner", "prop_gargoyle", "prop_alembic", "prop_gold_pile"]),
		"hazard_texture": "mess_acid", "mess_texture": "mess_acid", "hazard_type": "mud",
		"enemy_pool": [
			{"id": "mudling", "weight": 1.3}, {"id": "moss_slime", "weight": 1.1}, {"id": "rat", "weight": 1.2},
			{"id": "food_scrap", "weight": 1.1}, {"id": "armor_scrap", "weight": 1.2}, {"id": "oil_blob", "weight": 1.0},
			{"id": "acid_slime", "weight": 1.1}, {"id": "skeleton", "weight": 1.2}, {"id": "imp_guard", "weight": 1.1},
			{"id": "cursed_book", "weight": 1.0}, {"id": "boil_goblin", "weight": 1.0}, {"id": "spike_imp", "weight": 0.9},
			{"id": "gold_slime", "weight": 0.8},
		],
		"boss_adds": PackedStringArray(["rat"]), "boss_hp": 1.0,
		"enemy_hp_scale": 1.0, "enemy_damage_scale": 1.0, "enemy_speed_scale": 1.0, "spawn_rate_scale": 1.0,
		"viewer_base": 2500, "hazard_interval": 7.5, "mess_interval": 1.3, "mess_quota": 30,
		"ambient_particle": "motes", "music_shift": "infinite", "music_boss": "infinite",
	})

	var out_dir := DirAccess.open("res://")
	if out_dir and not DirAccess.dir_exists_absolute("res://resources/rooms"):
		DirAccess.make_dir_recursive_absolute("res://resources/rooms")
	var ok := 0
	for d in rooms:
		var r := RoomConfig.new()
		for k in d.keys():
			r.set(k, d[k])
		var errs := r.validate()
		if not errs.is_empty():
			push_error("RoomConfig %s invalid: %s" % [r.id, ", ".join(errs)])
			continue
		var path := "res://resources/rooms/%s.tres" % r.id
		var err := ResourceSaver.save(r, path)
		if err != OK:
			push_error("Failed to save %s: %s" % [path, err])
		else:
			ok += 1
			print("saved ", path)
	print("Room resources saved: ", ok)
	quit(0 if ok == len(rooms) else 1)




