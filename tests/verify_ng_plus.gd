extends SceneTree
## Focused NG+ progression and legacy-save migration checks.


func _init() -> void:
	call_deferred("_run")


func _run() -> void:
	var manager_script = load("res://scripts/autoload/game_manager.gd")
	var manager = manager_script.new()
	manager.cli = {"no-save": true}
	var legacy := {
		"unlocked_room": 5,
		"perks": ["golden_spatula"],
		"room_clears": {"room_01_courtyard": 3},
		"room_bests": {"room_01_courtyard": 123.0},
	}
	manager.save_data = manager._deep_merge(manager.DEFAULT_SAVE, legacy)
	manager._migrate_ng_plus_progress(legacy)
	_expect(manager.get_unlocked_room(0) == 5, "legacy unlocked rooms migrate to NG+0")
	_expect(manager.get_room_clears(0).get("room_01_courtyard", 0) == 3, "legacy clears migrate to NG+0")
	_expect(manager.get_room_bests(0).get("room_01_courtyard", 0.0) == 123.0, "legacy bests migrate to NG+0")
	_expect(manager.save_data["perks"] == ["golden_spatula"], "legacy perks remain owned")

	var final_clear: Dictionary = manager.record_room_clear("room_07_throne_room", "campaign", {"clear_time": 600.0})
	_expect(bool(final_clear.get("new_ng_plus_unlock", false)), "clearing NG+0 unlocks NG+1")
	_expect(manager.get_unlocked_room(1) == 1, "new NG+ tier starts at room 1")
	_expect(manager.get_unlocked_room(0) == 5, "unlocking NG+1 preserves NG+0 progress")
	manager.ng_plus_level = 1
	manager.save_data["highest_ng_plus_unlocked"] = 1
	manager.record_room_clear("room_01_courtyard", "campaign", {"clear_time": 100.0})
	_expect(int(manager.save_data["overclock_ranks"].get("room_01_courtyard", 0)) == 1, "NG+1 room clear grants an overclock rank")
	_expect(is_equal_approx(float(manager.get_perk_stats()["move_speed_mult"]), 1.15), "rank 1 overclocks the permanent perk by 50%")
	manager.record_room_clear("room_01_courtyard", "campaign", {"clear_time": 90.0})
	_expect(int(manager.save_data["overclock_ranks"].get("room_01_courtyard", 0)) == 1, "replaying a tier does not award its overclock twice")
	manager.ng_plus_level = 2
	manager.save_data["highest_ng_plus_unlocked"] = 2
	manager.record_room_clear("room_01_courtyard", "campaign", {"clear_time": 80.0})
	_expect(int(manager.save_data["overclock_ranks"].get("room_01_courtyard", 0)) == 2, "each new NG+ tier adds one overclock rank")
	_expect(is_equal_approx(float(manager.get_perk_stats()["move_speed_mult"]), 1.2), "rank 2 adds a second 50% perk bonus")
	manager.free()

	var game_manager: Node = root.get_node("GameManager")
	game_manager.cli["no-save"] = true
	game_manager.save_data = game_manager.DEFAULT_SAVE.duplicate(true)
	game_manager.save_data["highest_ng_plus_unlocked"] = 1
	game_manager.ng_plus_level = 0
	var menu = load("res://scenes/ui/main_menu.tscn").instantiate()
	root.add_child(menu)
	await process_frame
	_expect(menu.tier_selector.visible, "tier selector appears after NG+1 unlock")
	menu._change_ng_plus_tier(1)
	_expect(game_manager.ng_plus_level == 1, "tier selector switches to NG+1")
	_expect(game_manager.get_unlocked_room() == 1, "selecting NG+1 opens its fresh room track")
	menu.queue_free()
	await process_frame

	print("[NG_PLUS_VERIFY] OK")
	quit(0 if _errors == 0 else 1)


var _errors := 0


func _expect(condition: bool, message: String) -> void:
	if not condition:
		_errors += 1
		push_error("[NG_PLUS_VERIFY] " + message)
