class_name ModifierManager
extends Node
## Applies, stacks, expires and scores Live Chat modifiers.

signal changed

var arena = null
var active: Dictionary = {}          # id -> {"stacks": int, "time_left": float, "permanent": bool}
var stats: Dictionary = {}
var rng := RandomNumberGenerator.new()
var _pulse_timers: Dictionary = {}
var _recompute_queued := false

const STAT_DEFAULTS := {
	"attack_speed_mult": 1.0, "mop_damage_mult": 1.0, "spin_radius_mult": 1.0, "spin_cd_mult": 1.0,
	"dash_cd_mult": 1.0, "clean_speed_mult": 1.0, "clean_radius_mult": 1.0, "slam_shield_mult": 1.0,
	"damage_taken_mult": 1.0, "gold_mult": 1.0, "regen": 0.0, "traction": 1.0, "xp_mult": 1.0,
	"spawn_rate_mult": 1.0,
}


func setup(arena_node) -> void:
	arena = arena_node
	rng.seed = 0x5EED1234
	stats = STAT_DEFAULTS.duplicate()


func apply_starting_chaos(count: int) -> Array[String]:
	var eligible: Array[String] = []
	for id in GameData.MODIFIERS.keys():
		var def: Dictionary = GameData.MODIFIERS[id]
		if def.get("category", "buff") != "buff" and can_offer(str(id)):
			eligible.append(str(id))
	var applied: Array[String] = []
	while applied.size() < count and not eligible.is_empty():
		var index := rng.randi_range(0, eligible.size() - 1)
		var id := eligible[index]
		eligible.remove_at(index)
		apply_modifier(id)
		applied.append(str(GameData.MODIFIERS[id].get("title", id)))
	return applied


func _is_infinite() -> bool:
	return arena != null and arena.is_infinite


func max_chaos_stacks() -> int:
	if arena != null and arena.config != null:
		return int(arena.config.max_stacked_modifiers)
	return 12


func get_chaos_stacks() -> int:
	var total := 0
	for id in active.keys():
		var def: Dictionary = GameData.MODIFIERS.get(id, {})
		if def.get("category", "buff") != "buff":
			total += int(active[id]["stacks"])
	return total


func can_offer(id: String) -> bool:
	if not GameData.MODIFIERS.has(id):
		return false
	var def: Dictionary = GameData.MODIFIERS[id]
	var cat: String = def.get("category", "buff")
	var has := active.has(id)
	if _is_infinite():
		if has and int(active[id]["stacks"]) >= int(def.get("max_stacks", 1)):
			return false
		if cat != "buff" and get_chaos_stacks() >= max_chaos_stacks() and not has:
			return false
		return true
	# Campaign / Short Shift: don't repeat an active chaos prank; allow buffs to stack.
	if cat != "buff" and has:
		return false
	if has and int(active[id]["stacks"]) >= int(def.get("max_stacks", 1)):
		return false
	return true


func get_eligible(count: int = 3) -> Array[String]:
	var buffs: Array[String] = []
	var chaos: Array[String] = []
	for id in GameData.MODIFIERS.keys():
		if not can_offer(id):
			continue
		var cat: String = GameData.MODIFIERS[id].get("category", "buff")
		if cat == "buff":
			buffs.append(id)
		else:
			chaos.append(id)
	var chosen: Array[String] = []
	# 50/50 between 2 buffs + 1 chaos and 1 buff + 2 chaos. Always include at least one of each when possible.
	var want_buffs := 2 if rng.randf() < 0.5 else 1
	if buffs.is_empty():
		want_buffs = 0
	if chaos.is_empty():
		want_buffs = count
	want_buffs = mini(want_buffs, buffs.size())
	want_buffs = mini(want_buffs, count)
	while chosen.size() < want_buffs and not buffs.is_empty():
		var pick := _weighted_pick(buffs)
		chosen.append(pick)
		buffs.erase(pick)
	while chosen.size() < count and not chaos.is_empty():
		var pick2 := _weighted_pick(chaos)
		chosen.append(pick2)
		chaos.erase(pick2)
	while chosen.size() < count and not buffs.is_empty():
		var pick3 := _weighted_pick(buffs)
		chosen.append(pick3)
		buffs.erase(pick3)
	while chosen.size() < count and not chaos.is_empty():
		var pick4 := _weighted_pick(chaos)
		chosen.append(pick4)
		chaos.erase(pick4)
	chosen.shuffle()
	return chosen


func _weighted_pick(ids: Array[String]) -> String:
	var total := 0.0
	for id in ids:
		total += float(GameData.MODIFIERS[id].get("weight", 1.0))
	var roll := rng.randf() * total
	for id in ids:
		roll -= float(GameData.MODIFIERS[id].get("weight", 1.0))
		if roll <= 0.0:
			return id
	return ids[ids.size() - 1]


func apply_modifier(id: String) -> Dictionary:
	if not GameData.MODIFIERS.has(id):
		return {}
	var def: Dictionary = GameData.MODIFIERS[id]
	var cat: String = def.get("category", "buff")
	var max_stacks := int(def.get("max_stacks", 1))
	var entry: Dictionary = active.get(id, {})
	if _is_infinite():
		if entry.is_empty():
			entry = {"stacks": 0, "time_left": -1.0, "permanent": true}
		if int(entry["stacks"]) >= max_stacks:
			# At cap: still trigger the immediate effect so the pick is never a dud.
			arena.apply_modifier_burst(id, int(entry["stacks"]), 1.0)
			return {"id": id, "stacks": int(entry["stacks"]), "capped": true, "def": def}
		entry["stacks"] = int(entry["stacks"]) + 1
		entry["permanent"] = true
		entry["time_left"] = -1.0
		active[id] = entry
		if not _pulse_timers.has(id):
			_pulse_timers[id] = float(def.get("pulse", 0.0)) * 0.5
	else:
		if entry.is_empty():
			entry = {"stacks": 0, "time_left": 0.0, "permanent": false}
		var stack_cap := max_stacks if cat == "buff" else mini(max_stacks, 2)
		entry["stacks"] = mini(int(entry["stacks"]) + 1, stack_cap)
		entry["permanent"] = false
		entry["time_left"] = float(def.get("duration", 20.0))
		active[id] = entry
	_recompute()
	arena.apply_modifier_burst(id, int(entry["stacks"]), 1.0 + 0.35 * float(int(entry["stacks"]) - 1))
	_recompute()
	changed.emit()
	return {"id": id, "stacks": int(entry["stacks"]), "capped": false, "def": def}


func _recompute() -> void:
	var s: Dictionary = STAT_DEFAULTS.duplicate()
	for id in active.keys():
		var def: Dictionary = GameData.MODIFIERS.get(id, {})
		if def.is_empty():
			continue
		var n: int = int(active[id].get("stacks", 1))
		var inf := _is_infinite()
		match id:
			"mop_frenzy":
				s["attack_speed_mult"] *= 1.0 + 1.0 * n
			"big_bonk":
				s["mop_damage_mult"] *= 1.0 + 0.4 * n
			"wide_spin":
				s["spin_radius_mult"] *= 1.0 + 0.5 * n
				s["spin_cd_mult"] *= maxf(0.35, 1.0 - 0.2 * n)
			"turbo_soap":
				s["dash_cd_mult"] *= maxf(0.25, 1.0 - 0.4 * n)
			"clean_freak":
				s["clean_speed_mult"] *= 1.0 + 0.8 * n
				s["clean_radius_mult"] *= 1.0 + 0.4 * n
			"thick_bucket":
				s["slam_shield_mult"] *= 1.0 + 0.3 * n
			"gold_rush":
				s["gold_mult"] *= 1.0 + 0.5 * n
			"healing_suds":
				s["regen"] += 1.5 * n
			"tax_audit":
				s["xp_mult"] *= 2.0
			"double_trouble":
				s["spawn_rate_mult"] *= 1.0 + 1.0 * n
			"greased_floor":
				s["traction"] = minf(s["traction"], 0.62 if n <= 1 else 0.46)
			"rat_swarm":
				if inf:
					s["spawn_rate_mult"] *= 1.0 + 0.12 * n
			"elite_rush":
				if inf:
					s["spawn_rate_mult"] *= 1.0 + 0.08 * n
			"cursed_books":
				if inf:
					s["xp_mult"] *= 1.0 + 0.1 * n
	stats = s
	if arena != null and arena.player != null:
		arena.player.on_stats_changed()


func on_stats_changed() -> void:
	pass


func clear_for_boss() -> Array[String]:
	var removed: Array[String] = []
	for id in active.keys():
		var def: Dictionary = GameData.MODIFIERS.get(id, {})
		if not bool(def.get("keep_on_boss", true)):
			removed.append(id)
	for id in removed:
		active.erase(id)
		_pulse_timers.erase(id)
	_recompute()
	changed.emit()
	return removed


func clear_all() -> void:
	active.clear()
	_pulse_timers.clear()
	_recompute()
	changed.emit()


func _process(delta: float) -> void:
	if arena == null or active.is_empty():
		return
	if arena.state != "shift" and arena.state != "boss":
		return
	var changed_any := false
	var remove_list: Array[String] = []
	for id in active.keys():
		var entry: Dictionary = active[id]
		var def: Dictionary = GameData.MODIFIERS.get(id, {})
		if not bool(entry.get("permanent", false)):
			entry["time_left"] = float(entry["time_left"]) - delta
			if float(entry["time_left"]) <= 0.0:
				remove_list.append(id)
		elif _is_infinite():
			var pulse := float(def.get("pulse", 0.0))
			if pulse > 0.0:
				var stacks := int(entry.get("stacks", 1))
				var interval := pulse / (1.0 + 0.25 * float(stacks - 1))
				_pulse_timers[id] = float(_pulse_timers.get(id, 0.0)) + delta
				if float(_pulse_timers[id]) >= interval:
					_pulse_timers[id] = 0.0
					arena.apply_modifier_burst(id, stacks, 0.62)
	for id in remove_list:
		active.erase(id)
		_pulse_timers.erase(id)
		changed_any = true
	if changed_any:
		_recompute()
		changed.emit()


func get_active_list() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for id in active.keys():
		var def: Dictionary = GameData.MODIFIERS.get(id, {})
		var entry: Dictionary = active[id]
		out.append({
			"id": id, "title": def.get("title", id), "category": def.get("category", "buff"),
			"icon": def.get("icon", ""), "stacks": int(entry.get("stacks", 1)),
			"time_left": float(entry.get("time_left", -1.0)), "permanent": bool(entry.get("permanent", false)),
			"color": Color(str(def.get("color", "#a78bfa"))),
		})
	out.sort_custom(func(a, b): return (a["category"] + a["id"]) < (b["category"] + b["id"]))
	return out


func get_stat(stat_name: String, default_value: float = 0.0) -> float:
	return float(stats.get(stat_name, default_value))
