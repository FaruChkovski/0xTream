extends SceneTree
## Validates RoomConfig resources and GameData catalogs. Run:
##   godot --headless --path . --script res://tools/verify_data.gd

func _init() -> void:
	var errors: Array[String] = []
	var warnings: Array[String] = []
	# --- rooms ---
	var room_ids: Array[String] = ["room_01_courtyard", "room_02_great_hall", "room_03_armory", "room_04_alchemy_lab", "room_05_royal_library", "room_06_dungeon_cellar", "room_07_throne_room", "mode_08_infinite"]
	var rooms_ok := 0
	for rid in room_ids:
		var path := "res://resources/rooms/%s.tres" % rid
		if not ResourceLoader.exists(path):
			errors.append("missing room resource: " + path)
			continue
		var cfg: RoomConfig = load(path)
		if cfg == null:
			errors.append("could not load " + path)
			continue
		rooms_ok += 1
		for e in cfg.validate():
			errors.append(e)
		if cfg.id != rid:
			errors.append("%s has mismatched id %s" % [rid, cfg.id])
		if not cfg.is_infinite:
			if not GameData.BOSSES.has(cfg.boss_id):
				errors.append("%s references unknown boss %s" % [rid, cfg.boss_id])
			elif not FileAccess.file_exists("res://assets/sprites/%s.png" % GameData.BOSSES[cfg.boss_id].sprite):
				errors.append("%s boss sprite missing" % rid)
			var pool_ids := 0
			for p in cfg.enemy_pool:
				var eid: String = str(p.get("id", ""))
				if not GameData.ENEMIES.has(eid):
					errors.append("%s enemy pool has unknown enemy %s" % [rid, eid])
				elif not FileAccess.file_exists("res://assets/sprites/%s.png" % GameData.ENEMIES[eid].sprite):
					errors.append("%s enemy sprite missing for %s" % [rid, eid])
				pool_ids += 1
			if pool_ids == 0:
				errors.append("%s has no enemies in pool" % rid)
			for add in cfg.boss_adds:
				if not GameData.ENEMIES.has(add):
					errors.append("%s boss_adds unknown enemy %s" % [rid, add])
		if not FileAccess.file_exists("res://assets/textures/%s.png" % cfg.floor_texture):
			errors.append("%s floor texture missing: %s" % [rid, cfg.floor_texture])
		if not FileAccess.file_exists("res://assets/textures/%s.png" % cfg.wall_texture):
			errors.append("%s wall texture missing: %s" % [rid, cfg.wall_texture])
		if not FileAccess.file_exists("res://assets/textures/%s.png" % cfg.mess_texture):
			errors.append("%s mess texture missing: %s" % [rid, cfg.mess_texture])
		if not FileAccess.file_exists("res://assets/textures/%s.png" % cfg.hazard_texture):
			errors.append("%s hazard texture missing: %s" % [rid, cfg.hazard_texture])
		if not cfg.rug_texture.is_empty() and not FileAccess.file_exists("res://assets/textures/%s.png" % cfg.rug_texture):
			errors.append("%s rug texture missing: %s" % [rid, cfg.rug_texture])
		for pr in cfg.props:
			if not FileAccess.file_exists("res://assets/textures/%s.png" % pr):
				errors.append("%s prop texture missing: %s" % [rid, pr])
	# --- catalogs ---
	for eid in GameData.ENEMIES.keys():
		var def: Dictionary = GameData.ENEMIES[eid]
		if not def.has("sprite") or not FileAccess.file_exists("res://assets/sprites/%s.png" % def["sprite"]):
			errors.append("enemy %s sprite missing" % eid)
		for k in ["archetype", "hp", "speed", "damage", "radius", "xp", "gold", "height"]:
			if not def.has(k):
				errors.append("enemy %s missing field %s" % [eid, k])
		if not str(def.get("archetype", "")) in ["chaser", "swarm", "brute", "charger", "shooter"]:
			errors.append("enemy %s has unknown archetype %s" % [eid, def.get("archetype", "")])
	for vid in ["chaser", "swarm", "brute", "charger", "shooter"]:
		var found := false
		for eid in GameData.ENEMIES.keys():
			if GameData.ENEMIES[eid].archetype == vid:
				found = true
		if not found:
			errors.append("no enemy uses archetype " + vid)
	var boss_abilities: Array[String] = ["slam", "charge", "radial", "summon", "rain", "laser", "pull", "cross_charge", "quad_rain", "edge_summon", "magnet_burst", "laser_grid"]
	var arena_abilities: Array[String] = ["cross_charge", "quad_rain", "edge_summon", "magnet_burst", "laser_grid"]
	for bid in GameData.BOSSES.keys():
		var b: Dictionary = GameData.BOSSES[bid]
		if not FileAccess.file_exists("res://assets/sprites/%s.png" % b.sprite):
			errors.append("boss %s sprite missing" % bid)
		for ab in b.abilities:
			if not ab in boss_abilities:
				errors.append("boss %s has unknown ability %s" % [bid, ab])
		var p2: Array = b.get("phase2_abilities", [])
		for ab in p2:
			if not ab in boss_abilities:
				errors.append("boss %s has unknown phase2 ability %s" % [bid, ab])
		var has_arena_scale := false
		for ab in b.abilities:
			if ab in arena_abilities:
				has_arena_scale = true
		for ab in p2:
			if ab in arena_abilities:
				has_arena_scale = true
		if not has_arena_scale:
			errors.append("boss %s has no arena-scale ability" % bid)
		if str(b.get("arena_mechanic", "")).is_empty():
			errors.append("boss %s missing arena_mechanic" % bid)
		var trail := str(b.get("charge_trail", ""))
		if not trail.is_empty() and not trail in ["mud", "grease", "oil"]:
			errors.append("boss %s has unknown charge_trail %s" % [bid, trail])
		for sp in b.summon_pool:
			if not GameData.ENEMIES.has(sp):
				errors.append("boss %s summon pool unknown enemy %s" % [bid, sp])
	for mid in GameData.MODIFIERS.keys():
		var m: Dictionary = GameData.MODIFIERS[mid]
		for k in ["title", "desc", "category", "icon", "weight", "max_stacks", "duration", "keep_on_boss", "pulse"]:
			if not m.has(k):
				errors.append("modifier %s missing field %s" % [mid, k])
		if not str(m.get("category", "")) in ["buff", "summon", "prank"]:
			errors.append("modifier %s bad category" % mid)
		if not FileAccess.file_exists(str(m.get("icon", ""))):
			errors.append("modifier %s icon missing" % mid)
	for uid in GameData.UPGRADES.keys():
		if not FileAccess.file_exists(str(GameData.UPGRADES[uid].get("icon", ""))):
			errors.append("upgrade %s icon missing" % uid)
	for rid in GameData.PERKS.keys():
		if not FileAccess.file_exists(str(GameData.PERKS[rid].get("icon", ""))):
			errors.append("perk %s icon missing" % rid)
	# --- audio ---
	for sfx in ["swing", "hit", "hurt", "dash", "spin", "slam", "clean", "coin", "xp", "levelup", "upgrade", "vote_open", "vote_close", "boss_roar", "boss_hit", "boss_die", "victory", "defeat", "warn", "click", "ui_open", "hazard", "death", "spawn", "explosion", "shield", "heal", "sizzle"]:
		if not FileAccess.file_exists("res://assets/audio/sfx_%s.wav" % sfx):
			errors.append("missing sfx: " + sfx)
	for music in ["menu_theme", "shift_loop", "boss_loop", "infinite_loop"]:
		if not FileAccess.file_exists("res://assets/audio/%s.wav" % music):
			errors.append("missing music: " + music)
	# --- fonts / scenes ---
	for f in ["res://assets/fonts/LilitaOne-Regular.ttf", "res://assets/fonts/Nunito-Variable.ttf", "res://scenes/ui/main_menu.tscn", "res://scenes/arena/dungeon_arena.tscn", "res://scenes/ui/live_chat_hud.tscn", "res://scenes/ui/victory_screen.tscn", "res://scenes/enemies/enemy_base.tscn", "res://scenes/enemies/boss_base.tscn", "res://scenes/player/janitor.tscn"]:
		if not FileAccess.file_exists(f):
			errors.append("missing file: " + f)
	# --- summary ---
	for w in warnings:
		print("[VERIFY][WARN] ", w)
	if errors.is_empty():
		print("[VERIFY] OK rooms=%d enemies=%d bosses=%d modifiers=%d upgrades=%d perks=%d" % [rooms_ok, GameData.ENEMIES.size(), GameData.BOSSES.size(), GameData.MODIFIERS.size(), GameData.UPGRADES.size(), GameData.PERKS.size()])
		quit(0)
	else:
		for e in errors:
			print("[VERIFY][FAIL] ", e)
		print("[VERIFY] FAILED with %d error(s)" % errors.size())
		quit(1)
