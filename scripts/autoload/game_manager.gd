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

var save_data: Dictionary = {}
var current_room_id: String = "room_01_courtyard"
var current_mode: String = "campaign"
var cli: Dictionary = {}
var _room_cache: Dictionary = {}

const DEFAULT_SAVE := {
	"version": 1,
	"unlocked_room": 1,
	"perks": [],
	"room_clears": {},
	"room_bests": {},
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
	if FileAccess.file_exists(SAVE_PATH):
		var f := FileAccess.open(SAVE_PATH, FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				save_data = _deep_merge(DEFAULT_SAVE, parsed)
	# sanitise progression values
	save_data["unlocked_room"] = clampi(int(save_data.get("unlocked_room", 1)), 1, 7)
	if not (save_data.get("perks") is Array):
		save_data["perks"] = []
	# numeric settings sanitisation
	var st: Dictionary = save_data["settings"]
	for k in ["master_volume", "music_volume", "sfx_volume"]:
		st[k] = clampf(float(st.get(k, 0.85)), 0.0, 1.0)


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
	return idx < int(save_data.get("unlocked_room", 1))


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
			"rubber_boots": s["move_speed_mult"] *= 1.10
			"golden_spatula": s["gold_mult"] *= 1.15
			"rustproof_bucket": s["max_hp_mult"] *= 1.15
			"stable_formula": s["ability_damage_mult"] *= 1.15
			"speed_reader": s["xp_mult"] *= 1.20
			"night_vision":
				s["pickup_radius_mult"] *= 1.20
				s["clean_speed_mult"] *= 1.10
			"ceo_severance": s["mop_damage_mult"] *= 1.20
	return s


func get_next_room_id(room_id: String) -> String:
	var idx := ROOM_ORDER.find(room_id)
	if idx >= 0 and idx + 1 < ROOM_ORDER.size():
		return ROOM_ORDER[idx + 1]
	return ""


func record_room_clear(room_id: String, mode: String, stats: Dictionary) -> Dictionary:
	var result := {"new_unlock": false, "perk": {}, "next_room_id": "", "campaign_finished": false, "new_best_time": false}
	var prev_perks: Array = save_data.get("perks", []).duplicate()
	var prev_unlocked := int(save_data.get("unlocked_room", 1))
	result["perk"] = GameData.PERKS.get(room_id, {})
	result["next_room_id"] = get_next_room_id(room_id)
	if mode == "campaign":
		if not result["perk"].is_empty() and not prev_perks.has(result["perk"]["id"]):
			save_data["perks"].append(result["perk"]["id"])
		else:
			result["perk"] = {}
		if room_id == ROOM_ORDER[ROOM_ORDER.size() - 1]:
			result["campaign_finished"] = true
			save_data["campaign_complete"] = true
		else:
			var next_unlock := mini(7, room_unlock_index(room_id) + 1)
			if next_unlock > prev_unlocked:
				save_data["unlocked_room"] = next_unlock
				result["new_unlock"] = true
		var clears: Dictionary = save_data.get("room_clears", {})
		clears[room_id] = int(clears.get(room_id, 0)) + 1
		save_data["room_clears"] = clears
		var bests: Dictionary = save_data.get("room_bests", {})
		var best_time := float(bests.get(room_id, 0.0))
		var clear_time := float(stats.get("clear_time", 0.0))
		if best_time <= 0.0 or clear_time < best_time:
			bests[room_id] = clear_time
			result["new_best_time"] = true
		save_data["room_bests"] = bests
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
