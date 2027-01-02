extends Node
## Global save/profile, room routing, progression and command-line debug flags.

signal save_changed

const ROOM_ORDER: Array[String] = [
	"room_01_courtyard", "room_02_great_hall", "room_03_armory", "room_04_alchemy_lab",
	"room_05_royal_library", "room_06_dungeon_cellar", "room_07_throne_room",
]
const INFINITE_ID := "mode_08_infinite"
const SAVE_PATH := "user://profile.json"
const SAVE_VERSION := 1
const ARENA_SCENE := "res://scenes/arena/dungeon_arena.tscn"
const MENU_SCENE := "res://scenes/ui/main_menu.tscn"
const MAX_OVERCLOCK_RANK := 5
const OVERCLOCK_BONUS_PER_RANK := 0.5

var save_data: Dictionary = {}
var current_room_id: String = "room_01_courtyard"
var current_mode: String = "campaign"
var ng_plus_level: int = 0
var cli: Dictionary = {}
var _room_cache: Dictionary = {}

const DEFAULT_SAVE := {
	"version": 1,
	"unlocked_room": 1,
	"perks": [],
	"room_clears": {},
	"room_bests": {},
	"ng_plus_level": 0,
	"highest_ng_plus_unlocked": 0,
	"ng_plus_progress": {"0": {"unlocked_room": 1, "room_clears": {}, "room_bests": {}}},
	"overclock_ranks": {},
	"overclock_tiers": {},
	"best_infinite": {"time": 0.0, "cleaned": 0, "viewers": 0, "chaos": 0},
	"last_infinite": {},
	"campaign_complete": false,
	"seen_help": false,
	"settings": {
		"master_volume": 0.9, "music_volume": 0.65, "sfx_volume": 0.85,
		"fullscreen": false, "screen_shake": true, "damage_numbers": true,
	},
}


var _shot_t0: int = -1
var _shot_done: bool = false


func _process(_delta: float) -> void:
	if not cli.has("screenshot") or _shot_done:
		return
	if _shot_t0 < 0:
		_shot_t0 = Time.get_ticks_msec()
		# if autostarting, give the arena a moment to load
		if cli.has("autostart") or cli.has("room"):
			_shot_t0 += 900
	var delay_ms := int(float(cli.get("shot-delay", "2.0")) * 1000.0)
	if Time.get_ticks_msec() - _shot_t0 >= delay_ms:
		_shot_done = true
		_take_screenshot()


func _take_screenshot() -> void:
	var shot_name: String = str(cli.get("screenshot", "shot"))
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var dir_abs := ProjectSettings.globalize_path("res://artifacts/screens")
	DirAccess.make_dir_recursive_absolute(dir_abs)
	var out_path := dir_abs.path_join(shot_name + ".png")
	var err := img.save_png(out_path)
	print("[SHOT] %s -> %s (%dx%d) err=%s" % [shot_name, out_path, img.get_width(), img.get_height(), str(err)])
	await get_tree().process_frame
	get_tree().quit(0)


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_parse_cli()
	_setup_input_map()
	load_save()
	if cli.has("ng-plus"):
		ng_plus_level = maxi(0, int(cli["ng-plus"]))
	else:
		ng_plus_level = int(save_data.get("ng_plus_level", 0))
	if cli.has("unlock-all"):
		unlock_all_debug()
	apply_settings()
	if cli.has("autostart") or cli.has("room"):
		call_deferred("_debug_autostart")


# ---------------------------------------------------------------------------
# CLI flags
# ---------------------------------------------------------------------------

func _parse_cli() -> void:
	cli = {}
	for arg in OS.get_cmdline_user_args():
		var a: String = String(arg)
		if a.begins_with("--"):
			a = a.substr(2)
		if a.contains("="):
			var parts := a.split("=", true, 1)
			cli[parts[0]] = parts[1]
		else:
			cli[a] = true
	if cli.has("time-scale"):
		Engine.time_scale = max(0.05, float(cli["time-scale"]))
	if cli.has("unlock-all"):
		print("[cli] unlock-all")


func flag(name: String, default_value = false):
	return cli.get(name, default_value)


func _debug_autostart() -> void:
	await get_tree().process_frame
	var room_id: String = str(cli.get("room", "room_01_courtyard"))
	var mode: String = str(cli.get("mode", "campaign"))
	if room_id == INFINITE_ID:
		mode = "infinite"
	start_room(room_id, mode)


# ---------------------------------------------------------------------------
# Input map
# ---------------------------------------------------------------------------

func _add_key(action: String, keycode: Key) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)
	var ev := InputEventKey.new()
	ev.physical_keycode = keycode
	InputMap.action_add_event(action, ev)


func _add_joy_button(action: String, button: JoyButton) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)
	var ev := InputEventJoypadButton.new()
	ev.button_index = button
	InputMap.action_add_event(action, ev)


func _add_joy_axis(action: String, axis: JoyAxis, value: float) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)
	var ev := InputEventJoypadMotion.new()
	ev.axis = axis
	ev.axis_value = value
	InputMap.action_add_event(action, ev)


func _add_mouse_button(action: String, button: MouseButton) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)
	var ev := InputEventMouseButton.new()
	ev.button_index = button
	InputMap.action_add_event(action, ev)


func _setup_input_map() -> void:
	_add_key("move_left", KEY_A)
	_add_key("move_left", KEY_LEFT)
	_add_key("move_right", KEY_D)
	_add_key("move_right", KEY_RIGHT)
	_add_key("move_up", KEY_W)
	_add_key("move_up", KEY_UP)
	_add_key("move_down", KEY_S)
	_add_key("move_down", KEY_DOWN)
	_add_joy_axis("move_left", JOY_AXIS_LEFT_X, -1.0)
	_add_joy_axis("move_right", JOY_AXIS_LEFT_X, 1.0)
	_add_joy_axis("move_up", JOY_AXIS_LEFT_Y, -1.0)
	_add_joy_axis("move_down", JOY_AXIS_LEFT_Y, 1.0)
	_add_mouse_button("attack_primary", MOUSE_BUTTON_LEFT)
	_add_mouse_button("attack_secondary", MOUSE_BUTTON_RIGHT)
	_add_key("ability_spin", KEY_Q)
	_add_key("ability_slam", KEY_E)
	_add_key("ability_dash", KEY_SPACE)
	_add_key("pause", KEY_ESCAPE)
	_add_key("pause", KEY_P)
	_add_joy_button("attack_primary", JOY_BUTTON_RIGHT_SHOULDER)
	_add_joy_axis("attack_primary", JOY_AXIS_TRIGGER_RIGHT, 1.0)
	_add_joy_button("attack_secondary", JOY_BUTTON_LEFT_SHOULDER)
	_add_joy_axis("attack_secondary", JOY_AXIS_TRIGGER_LEFT, 1.0)
	_add_joy_button("ability_spin", JOY_BUTTON_X)
	_add_joy_button("ability_slam", JOY_BUTTON_Y)
	_add_joy_button("ability_dash", JOY_BUTTON_A)
	_add_joy_button("pause", JOY_BUTTON_START)
	_add_key("upgrade_1", KEY_1)
	_add_key("upgrade_2", KEY_2)
	_add_key("upgrade_3", KEY_3)
	_add_key("debug_boss_damage", KEY_F5)
	_add_key("debug_levelup", KEY_F6)
	_add_key("debug_skip", KEY_F7)
	_add_key("debug_win", KEY_F8)
	_add_key("debug_unlock", KEY_F9)


# ---------------------------------------------------------------------------
# Save / settings
# ---------------------------------------------------------------------------

func _deep_merge(base: Dictionary, incoming: Dictionary) -> Dictionary:
	var out := base.duplicate(true)
	for k in incoming.keys():
		if out.has(k) and out[k] is Dictionary and incoming[k] is Dictionary:
			out[k] = _deep_merge(out[k], incoming[k])
		else:
			out[k] = incoming[k]
	return out


func load_save() -> void:
	save_data = DEFAULT_SAVE.duplicate(true)
	var loaded_profile: Dictionary = {}
	if FileAccess.file_exists(SAVE_PATH):
		var f := FileAccess.open(SAVE_PATH, FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				loaded_profile = parsed
				save_data = _deep_merge(DEFAULT_SAVE, parsed)
	# sanitise progression values
	save_data["unlocked_room"] = clampi(int(save_data.get("unlocked_room", 1)), 1, 7)
	if not (save_data.get("perks") is Array):
		save_data["perks"] = []
	if not save_data.get("room_clears", {}) is Dictionary:
		save_data["room_clears"] = {}
	if not save_data.get("room_bests", {}) is Dictionary:
		save_data["room_bests"] = {}
	_migrate_ng_plus_progress(loaded_profile)
	# numeric settings sanitisation
	var st: Dictionary = save_data["settings"]
	for k in ["master_volume", "music_volume", "sfx_volume"]:
		st[k] = clampf(float(st.get(k, 0.85)), 0.0, 1.0)


func _migrate_ng_plus_progress(loaded_profile: Dictionary) -> void:
	save_data["highest_ng_plus_unlocked"] = maxi(0, int(save_data.get("highest_ng_plus_unlocked", 0)))
	save_data["ng_plus_level"] = clampi(int(save_data.get("ng_plus_level", 0)), 0, int(save_data["highest_ng_plus_unlocked"]))
	var progress: Dictionary = save_data.get("ng_plus_progress", {})
	if not loaded_profile.has("ng_plus_progress") or not progress.has("0"):
		progress["0"] = {
			"unlocked_room": save_data["unlocked_room"],
			"room_clears": save_data.get("room_clears", {}).duplicate(true),
			"room_bests": save_data.get("room_bests", {}).duplicate(true),
		}
	for tier_key in progress.keys():
		var tier = progress[tier_key]
		if not tier is Dictionary:
			progress[tier_key] = {"unlocked_room": 1, "room_clears": {}, "room_bests": {}}
			tier = progress[tier_key]
		tier["unlocked_room"] = clampi(int(tier.get("unlocked_room", 1)), 1, 7)
		if not tier.get("room_clears", {}) is Dictionary:
			tier["room_clears"] = {}
		if not tier.get("room_bests", {}) is Dictionary:
			tier["room_bests"] = {}
	save_data["ng_plus_progress"] = progress
	if not save_data.get("overclock_ranks", {}) is Dictionary:
		save_data["overclock_ranks"] = {}
	if not save_data.get("overclock_tiers", {}) is Dictionary:
		save_data["overclock_tiers"] = {}
	var ranks: Dictionary = save_data["overclock_ranks"]
	for room_id in ranks.keys():
		ranks[room_id] = clampi(int(ranks[room_id]), 0, MAX_OVERCLOCK_RANK)
	var claimed: Dictionary = save_data["overclock_tiers"]
	for room_id in claimed.keys():
		if not claimed[room_id] is Array:
			claimed[room_id] = []
	_sync_legacy_progress()


func save_profile() -> void:
	if cli.has("no-save"):
		emit_signal("save_changed")
		return
	var f := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(save_data, "\t"))
	emit_signal("save_changed")


func apply_settings() -> void:
	var st: Dictionary = save_data.get("settings", {})
	if AudioManager:
		AudioManager.set_volumes(float(st.get("master_volume", 0.9)), float(st.get("music_volume", 0.65)), float(st.get("sfx_volume", 0.85)))
	if not cli.has("no-fullscreen"):
		var want_full: bool = bool(st.get("fullscreen", false))
		if not cli.has("autostart") and not cli.has("smoke") and not cli.has("shot"):
			var mode := DisplayServer.window_get_mode()
			if want_full and mode != DisplayServer.WINDOW_MODE_FULLSCREEN:
				DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
			elif not want_full and mode == DisplayServer.WINDOW_MODE_FULLSCREEN:
				DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)


func update_setting(key: String, value) -> void:
	save_data["settings"][key] = value
	apply_settings()
	save_profile()


func screen_shake_enabled() -> bool:
	return bool(save_data.get("settings", {}).get("screen_shake", true)) and not cli.has("no-shake")


func damage_numbers_enabled() -> bool:
	return bool(save_data.get("settings", {}).get("damage_numbers", true))


func unlock_all_debug() -> void:
	var progress := _ensure_ng_plus_progress(ng_plus_level)
	progress["unlocked_room"] = 7
	_store_ng_plus_progress(ng_plus_level, progress)
	if ng_plus_level == 0:
		save_data["unlocked_room"] = 7
	for rid in ROOM_ORDER:
		var p: Dictionary = GameData.PERKS.get(rid, {})
		if not p.is_empty() and not save_data["perks"].has(p["id"]):
			save_data["perks"].append(p["id"])
	if not cli.has("no-save"):
		save_profile()


# ---------------------------------------------------------------------------
# Rooms & progression
# ---------------------------------------------------------------------------

func get_room_config(room_id: String) -> RoomConfig:
	if _room_cache.has(room_id):
		return _room_cache[room_id]
	var path := "res://resources/rooms/%s.tres" % room_id
	if not ResourceLoader.exists(path):
		push_error("Missing room resource: " + path)
		return null
	var cfg: RoomConfig = load(path)
	if cfg:
		var errs := cfg.validate()
		for e in errs:
			push_warning("RoomConfig: " + e)
		_room_cache[room_id] = cfg
	return cfg


func get_room_configs() -> Array[RoomConfig]:
	var out: Array[RoomConfig] = []
	for id in ROOM_ORDER:
		var cfg := get_room_config(id)
		if cfg:
			out.append(cfg)
	return out


func get_infinite_config() -> RoomConfig:
	return get_room_config(INFINITE_ID)


func get_theme_config(theme_id: String) -> RoomConfig:
	# Theme source configs are the seven campaign rooms; used for Mode 8 rotation.
	for id in ROOM_ORDER:
		var cfg := get_room_config(id)
		if cfg and cfg.arena_theme == theme_id:
			return cfg
	return get_room_config("room_01_courtyard")


func is_room_unlocked(room_id: String) -> bool:
	var idx := ROOM_ORDER.find(room_id)
	if idx < 0:
		return false
	return idx < get_unlocked_room()


func _ensure_ng_plus_progress(level: int) -> Dictionary:
	var progress: Dictionary = save_data.get("ng_plus_progress", {})
	var key := str(maxi(0, level))
	if not progress.has(key) or not progress[key] is Dictionary:
		progress[key] = {"unlocked_room": 1, "room_clears": {}, "room_bests": {}}
	var tier: Dictionary = progress[key]
	tier["unlocked_room"] = clampi(int(tier.get("unlocked_room", 1)), 1, 7)
	if not tier.get("room_clears", {}) is Dictionary:
		tier["room_clears"] = {}
	if not tier.get("room_bests", {}) is Dictionary:
		tier["room_bests"] = {}
	progress[key] = tier
	save_data["ng_plus_progress"] = progress
	return tier


func _store_ng_plus_progress(level: int, tier: Dictionary) -> void:
	var progress: Dictionary = save_data.get("ng_plus_progress", {})
	progress[str(maxi(0, level))] = tier
	save_data["ng_plus_progress"] = progress
	_sync_legacy_progress()


func _sync_legacy_progress() -> void:
	var progress: Dictionary = save_data.get("ng_plus_progress", {})
	var tier: Dictionary = progress.get("0", {})
	if tier.is_empty():
		return
	save_data["unlocked_room"] = int(tier.get("unlocked_room", 1))
	save_data["room_clears"] = tier.get("room_clears", {}).duplicate(true)
	save_data["room_bests"] = tier.get("room_bests", {}).duplicate(true)


func get_unlocked_room(level: int = -1) -> int:
	var tier_level := ng_plus_level if level < 0 else level
	return int(_ensure_ng_plus_progress(tier_level).get("unlocked_room", 1))


func get_room_clears(level: int = -1) -> Dictionary:
	var tier_level := ng_plus_level if level < 0 else level
	return _ensure_ng_plus_progress(tier_level).get("room_clears", {})


func get_room_bests(level: int = -1) -> Dictionary:
	var tier_level := ng_plus_level if level < 0 else level
	return _ensure_ng_plus_progress(tier_level).get("room_bests", {})


func set_ng_plus_level(level: int) -> bool:
	var selected := maxi(0, level)
	if selected > int(save_data.get("highest_ng_plus_unlocked", 0)):
		return false
	ng_plus_level = selected
	save_data["ng_plus_level"] = selected
	_ensure_ng_plus_progress(selected)
	save_profile()
	return true


func _perk_bonus_multiplier(perk_id: String, base_bonus: float) -> float:
	var room_id := ""
	for rid in GameData.PERKS:
		if str(GameData.PERKS[rid].get("id", "")) == perk_id:
			room_id = str(rid)
			break
	var rank := int(save_data.get("overclock_ranks", {}).get(room_id, 0))
	return 1.0 + base_bonus * (1.0 + OVERCLOCK_BONUS_PER_RANK * float(rank))


func room_unlock_index(room_id: String) -> int:
	return ROOM_ORDER.find(room_id) + 1


func has_perk(perk_id: String) -> bool:
	return save_data.get("perks", []).has(perk_id)


func get_perk_stats() -> Dictionary:
	var s := {
		"move_speed_mult": 1.0, "gold_mult": 1.0, "max_hp_mult": 1.0, "ability_damage_mult": 1.0,
		"xp_mult": 1.0, "pickup_radius_mult": 1.0, "clean_speed_mult": 1.0, "mop_damage_mult": 1.0,
	}
	for pid in save_data.get("perks", []):
		match pid:
			"rubber_boots": s["move_speed_mult"] *= _perk_bonus_multiplier("rubber_boots", 0.10)
			"golden_spatula": s["gold_mult"] *= _perk_bonus_multiplier("golden_spatula", 0.15)
			"rustproof_bucket": s["max_hp_mult"] *= _perk_bonus_multiplier("rustproof_bucket", 0.15)
			"stable_formula": s["ability_damage_mult"] *= _perk_bonus_multiplier("stable_formula", 0.15)
			"speed_reader": s["xp_mult"] *= _perk_bonus_multiplier("speed_reader", 0.20)
			"night_vision":
				s["pickup_radius_mult"] *= _perk_bonus_multiplier("night_vision", 0.20)
				s["clean_speed_mult"] *= _perk_bonus_multiplier("night_vision", 0.10)
			"ceo_severance": s["mop_damage_mult"] *= _perk_bonus_multiplier("ceo_severance", 0.20)
	return s


func get_next_room_id(room_id: String) -> String:
	var idx := ROOM_ORDER.find(room_id)
	if idx >= 0 and idx + 1 < ROOM_ORDER.size():
		return ROOM_ORDER[idx + 1]
	return ""


func record_room_clear(room_id: String, mode: String, stats: Dictionary) -> Dictionary:
	var result := {
		"new_unlock": false, "perk": {}, "next_room_id": "", "campaign_finished": false,
		"new_best_time": false, "new_ng_plus_unlock": false, "ng_plus_unlocked": -1,
		"overclock_rank": 0,
	}
	var prev_perks: Array = save_data.get("perks", []).duplicate()
	result["perk"] = GameData.PERKS.get(room_id, {})
	result["next_room_id"] = get_next_room_id(room_id)
	if mode == "campaign":
		if not result["perk"].is_empty() and not prev_perks.has(result["perk"]["id"]):
			save_data["perks"].append(result["perk"]["id"])
		else:
			result["perk"] = {}
		if room_id == ROOM_ORDER[ROOM_ORDER.size() - 1]:
			result["campaign_finished"] = true
			if ng_plus_level == 0:
				save_data["campaign_complete"] = true
			if ng_plus_level == int(save_data.get("highest_ng_plus_unlocked", 0)):
				var next_tier := ng_plus_level + 1
				save_data["highest_ng_plus_unlocked"] = next_tier
				_ensure_ng_plus_progress(next_tier)
				result["new_ng_plus_unlock"] = true
				result["ng_plus_unlocked"] = next_tier
		else:
			var tier := _ensure_ng_plus_progress(ng_plus_level)
			var next_unlock := mini(7, room_unlock_index(room_id) + 1)
			if next_unlock > int(tier.get("unlocked_room", 1)):
				tier["unlocked_room"] = next_unlock
				result["new_unlock"] = true
				_store_ng_plus_progress(ng_plus_level, tier)
		var tier_progress := _ensure_ng_plus_progress(ng_plus_level)
		var clears: Dictionary = tier_progress.get("room_clears", {})
		clears[room_id] = int(clears.get(room_id, 0)) + 1
		tier_progress["room_clears"] = clears
		var bests: Dictionary = tier_progress.get("room_bests", {})
		var best_time := float(bests.get(room_id, 0.0))
		var clear_time := float(stats.get("clear_time", 0.0))
		if best_time <= 0.0 or clear_time < best_time:
			bests[room_id] = clear_time
			result["new_best_time"] = true
		tier_progress["room_bests"] = bests
		_store_ng_plus_progress(ng_plus_level, tier_progress)
		if ng_plus_level > 0:
			var claimed: Dictionary = save_data.get("overclock_tiers", {})
			var tiers_for_room: Array = claimed.get(room_id, [])
			if not tiers_for_room.has(ng_plus_level):
				var ranks: Dictionary = save_data.get("overclock_ranks", {})
				var rank := mini(MAX_OVERCLOCK_RANK, int(ranks.get(room_id, 0)) + 1)
				ranks[room_id] = rank
				save_data["overclock_ranks"] = ranks
				tiers_for_room.append(ng_plus_level)
				claimed[room_id] = tiers_for_room
				save_data["overclock_tiers"] = claimed
				result["overclock_rank"] = rank
		save_profile()
	return result


func record_infinite(stats: Dictionary) -> Dictionary:
	var best: Dictionary = save_data.get("best_infinite", {"time": 0.0, "cleaned": 0, "viewers": 0, "chaos": 0})
	var rec := {
		"new_time": float(stats.get("time", 0.0)) > float(best.get("time", 0.0)),
		"new_cleaned": int(stats.get("cleaned", 0)) > int(best.get("cleaned", 0)),
		"new_viewers": int(stats.get("peak_viewers", 0)) > int(best.get("viewers", 0)),
	}
	best["time"] = maxf(float(best.get("time", 0.0)), float(stats.get("time", 0.0)))
	best["cleaned"] = maxi(int(best.get("cleaned", 0)), int(stats.get("cleaned", 0)))
	best["viewers"] = maxi(int(best.get("viewers", 0)), int(stats.get("peak_viewers", 0)))
	best["chaos"] = maxi(int(best.get("chaos", 0)), int(stats.get("chaos_stacks", 0)))
	save_data["best_infinite"] = best
	save_data["last_infinite"] = stats.duplicate(true)
	save_profile()
	return rec


func start_room(room_id: String, mode: String = "campaign") -> void:
	if room_id == INFINITE_ID:
		mode = "infinite"
	current_room_id = room_id
	current_mode = mode
	get_tree().paused = false
	if AudioManager:
		AudioManager.stop_all_sfx()
	get_tree().change_scene_to_file(ARENA_SCENE)


func retry_current_room() -> void:
	start_room(current_room_id, current_mode)


func go_to_menu() -> void:
	get_tree().paused = false
	if AudioManager:
		AudioManager.stop_all_sfx()
	get_tree().change_scene_to_file(MENU_SCENE)
