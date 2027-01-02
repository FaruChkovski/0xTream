class_name ChatDirector
extends Node
## Simulates the chaotic "Live Chat": 60s/45s votes, fake viewers, running commentary.

signal poll_opened(candidates: Array)
signal poll_updated(percents: Array)
signal poll_closed(result: Dictionary)
signal chat_message(username: String, color_hex: String, text: String)
signal viewers_changed(count: int)

const AMBIENT_LINES: Array[String] = [
	"that mop swing was personal",
	"chat we have the power to ruin this man's shift",
	"CLEAN DIFF",
	"he's sweating through the screen",
	"I believe in bucket shield supremacy",
	"this is the most stressful cleaning sim I've ever seen",
	"JANITOR MVP??",
	"chat behave. (do not behave)",
	"someone get this man a raise",
	"the floor is winning",
	"mop gaming",
	"mods wake up, new chaos vote just dropped",
	"0xTREAM never misses",
	"he's locked in fr",
	"cleanliness is next to goblin-ness",
	"can we vote 'floor is lava' twice?",
	"my streamer is a janitor and I'm proud",
	"watch the bucket, watch the bucket!",
	"that puddle had a family",
	"the castle has never been cleaner (lies)",
	"chat I think we're the villains",
	"bucket tech is real",
	"bro is mopping for his LIFE",
	"rat train incoming choo choo",
	"never trust a calm Live Chat vote",
	"I'm just here for the boss overtime",
	"shift supervisor watching from the rafters",
	"why does he look tired already",
	"job security is a mop and a dream",
	"chat vote something normal for once (impossible)",
	"SUDZ UP",
	"ok that dodge was kinda clean",
]
const HURT_LINES: Array[String] = [
	"ow that looked personal", "RIP janitor", "he's fine. walk it off", "medic! oh wait, no medic",
	"bucket supremacy in shambles", "that's gonna leave a stain", "chat we might have gone too far",
	"he's fine, that's just flavor", "somebody clip that",
]
const LOW_HP_LINES: Array[String] = [
	"HE'S ONE HIT", "CLUTCH UP JANITOR", "chat stop voting hazards NOW", "doctors hate him",
	"one HP and a dream", "I can't watch", "LOCK IN LOCK IN LOCK IN",
]
const CLEAN_LINES: Array[String] = [
	"MOP GOD", "clean diff", "that puddle never stood a chance", "spotless behavior",
	"the floor is actually getting cleaner??", "satisfying", "ASMR mopping", "clean sweep incoming",
]
const LEVELUP_LINES: Array[String] = [
	"he's upgrading mid shift", "nice pick", "that's the run right there", "ooh shiny upgrade",
	"level up lets gooo", "choose wisely king",
]
const BOSS_LINES: Array[String] = [
	"BOSS OVERTIME", "chat is he gonna make it", "LOCK IN JANITOR", "2 minutes on the clock!!",
	"here comes the manager", "chat quiet, boss fight", "we believe in you (mostly)",
]
const BOSS_PHASE2_LINES: Array[String] = [
	"HE'S MAD", "PHASE 2!!", "RUN", "he's enraged chat", "now it gets real",
]
const VICTORY_LINES: Array[String] = [
	"GG", "MOP DIFF", "EZ Clap", "he actually did it", "CLEAN SWEEP", "W janitor", "0xTREAM WINNERS",
]
const DEFEAT_LINES: Array[String] = [
	"FIRED LUL", "GG go next", "F in chat", "chat we did this", "he'll get 'em next shift", "the bucket remembers",
]
const POLL_OPEN_LINES: Array[String] = [
	"vote {title}, trust", "I'm voting {title}", "{title} or riot", "chat lock in: {title}",
	"hear me out... {title}", "{title} for content", "we all know the right pick: {title}",
]
const POLL_WIN_LINES: Array[String] = [
	"{title} WINS! LMAO", "chat chose violence: {title}", "DEMOCRACY WORKS: {title}", "{title} it is. sorry janitor",
	"{title}!! called it", "we did that. {title}.",
]

var arena = null
var poll_interval: float = 60.0
var poll_duration: float = 8.0
var time_to_next_poll: float = 60.0
var polling_enabled: bool = false
var active_poll: Dictionary = {}
var last_result: Dictionary = {}
var result_display_time: float = 0.0
var viewer_count: int = 0
var viewer_target: int = 0
var peak_viewers: int = 0
var viewer_base: int = 1400
var rng := RandomNumberGenerator.new()
var _ambient_timer: float = 1.5
var _viewer_timer: float = 0.0
var _vote_tick: float = 0.0
var _last_line: String = ""
var _last_event_time: Dictionary = {}
var _poll_result_grace: float = 0.0


func setup(arena_node, interval: float, duration: float, base_viewers: int) -> void:
	arena = arena_node
	poll_interval = interval
	poll_duration = duration
	var ng_level := maxi(0, GameManager.ng_plus_level)
	var hype_mult := 1.0 if ng_level == 0 else 1.5 * float(ng_level)
	viewer_base = int(round(float(base_viewers) * hype_mult))
	viewer_count = int(float(viewer_base) * 0.85)
	viewer_target = viewer_base
	peak_viewers = viewer_count
	time_to_next_poll = interval
	if GameManager.cli.has("bot") or GameManager.cli.has("seed"):
		# Deterministic chat polls for bot smoke tests / seeded runs (matches ArenaController).
		rng.seed = 0xC0FFEE + (hash(GameManager.current_room_id) & 0xFFFF) + int(GameManager.cli.get("seed", "0"))
	else:
		rng.seed = 0xC0FFEE + Time.get_ticks_msec()
	_ambient_timer = 1.8
	_viewer_timer = 0.4


func set_polling_enabled(enabled: bool, first_delay: float = -1.0) -> void:
	polling_enabled = enabled
	if enabled:
		if not active_poll.is_empty():
			return
		time_to_next_poll = poll_interval if first_delay < 0.0 else first_delay
	else:
		if not active_poll.is_empty():
			active_poll = {}
			result_display_time = 0.0


func start_polling_now(delay: float) -> void:
	set_polling_enabled(true, delay)


func _safe_percentages(votes: Array) -> Array:
	var total := 0.0
	for v in votes:
		total += float(v)
	var out: Array = []
	var n := votes.size()
	if total <= 0.0001:
		for i in n:
			out.append(100.0 / max(1, n))
		return out
	for v in votes:
		out.append(100.0 * float(v) / total)
	return out


func get_percentages() -> Array:
	if active_poll.is_empty():
		return []
	return _safe_percentages(active_poll.get("votes", []))


func get_poll_time_left() -> float:
	if active_poll.is_empty():
		return 0.0
	return float(active_poll.get("time_left", 0.0))


func open_poll() -> void:
	if not polling_enabled or not active_poll.is_empty():
		return
	var candidates: Array = arena.modifier_manager.get_eligible(3)
	if candidates.is_empty():
		time_to_next_poll = maxf(5.0, poll_interval * 0.5)
		return
	var appeals: Array = []
	var total := 0.0
	for i in candidates.size():
		var id: String = candidates[i]
		var def: Dictionary = GameData.MODIFIERS.get(id, {})
		var cat: String = def.get("category", "buff")
		var bias := 1.08 if cat == "prank" else (1.0 if cat == "summon" else 0.96)
		var a := float(def.get("weight", 1.0)) * bias * rng.randf_range(0.72, 1.34)
		appeals.append(a)
		total += a
	var votes: Array = []
	for i in candidates.size():
		votes.append(rng.randf_range(1.0, 3.0) * float(appeals[i]))
	active_poll = {
		"candidates": candidates, "appeals": appeals, "votes": votes,
		"time_left": poll_duration, "total": poll_duration, "elapsed": 0.0,
	}
	_vote_tick = 0.0
	last_result = {}
	result_display_time = 0.0
	poll_opened.emit(candidates.duplicate())
	AudioManager.play_sfx("vote_open", 1.0, -2.0)
	# chat reacts to each option
	var lines: Array[String] = POLL_OPEN_LINES.duplicate()
	lines.shuffle()
	for i in candidates.size():
		var def: Dictionary = GameData.MODIFIERS.get(candidates[i], {})
		var text: String = lines[i % lines.size()].format({"title": def.get("title", "???")})
		emit_chat_line(text)
	emit_chat_line("POLL OPEN: vote now, cowards")


func _finish_poll() -> void:
	if active_poll.is_empty():
		return
	var candidates: Array = active_poll.get("candidates", [])
	var votes: Array = active_poll.get("votes", [])
	if candidates.is_empty():
		active_poll = {}
		return
	var best_i := 0
	for i in candidates.size():
		if float(votes[i]) > float(votes[best_i]):
			best_i = i
	var winner: String = candidates[best_i]
	var percents: Array = _safe_percentages(votes)
	var def: Dictionary = GameData.MODIFIERS.get(winner, {})
	last_result = {
		"winner": winner, "title": def.get("title", winner), "candidates": candidates.duplicate(),
		"percents": percents, "def": def, "category": def.get("category", "buff"),
	}
	result_display_time = 3.4
	active_poll = {}
	var applied: Dictionary = arena.apply_chat_modifier(winner)
	last_result["applied"] = applied
	poll_closed.emit(last_result)
	AudioManager.play_sfx("vote_close", 1.0, -1.0)
	var win_lines: Array[String] = POLL_WIN_LINES.duplicate()
	win_lines.shuffle()
	emit_chat_line(str(win_lines[0]).format({"title": def.get("title", winner)}))
	for i in candidates.size():
		if i == best_i:
			continue
		var other: Dictionary = GameData.MODIFIERS.get(candidates[i], {})
		if rng.randf() < 0.55:
			emit_chat_line("we were so close with %s" % str(other.get("title", "???")).to_lower())
	time_to_next_poll = maxf(1.0, poll_interval - poll_duration)


func _process(delta: float) -> void:
	if arena == null:
		return
	if arena.state != "shift" and arena.state != "boss":
		return
	if result_display_time > 0.0:
		result_display_time = maxf(0.0, result_display_time - delta)
	# viewers
	_viewer_timer -= delta
	if _viewer_timer <= 0.0:
		_viewer_timer = 0.6
		_update_viewers()
	# ambient chatter
	_ambient_timer -= delta
	if _ambient_timer <= 0.0:
		var polling := not active_poll.is_empty()
		_ambient_timer = rng.randf_range(0.36, 0.66) if polling else rng.randf_range(1.9, 3.4)
		_emit_ambient()
	if not polling_enabled:
		return
	if active_poll.is_empty():
		time_to_next_poll -= delta
		if time_to_next_poll <= 0.0:
			open_poll()
		return
	# active poll
	active_poll["time_left"] = float(active_poll["time_left"]) - delta
	active_poll["elapsed"] = float(active_poll["elapsed"]) + delta
	_vote_tick += delta
	if _vote_tick >= 0.11:
		_vote_tick = 0.0
		var candidates: Array = active_poll["candidates"]
		var appeals: Array = active_poll["appeals"]
		var total_appeal := 0.0
		for a in appeals:
			total_appeal += float(a)
		var chunk := 2.2 + 1.4 * (0.4 + 0.6 * float(active_poll["elapsed"]) / maxf(0.1, poll_duration))
		var votes: Array = active_poll["votes"]
		for i in candidates.size():
			var jitter := rng.randf_range(0.72, 1.32)
			votes[i] = float(votes[i]) + chunk * (float(appeals[i]) / maxf(0.001, total_appeal)) * jitter
		poll_updated.emit(_safe_percentages(votes))
	if float(active_poll["time_left"]) <= 0.0:
		_finish_poll()


func _update_viewers() -> void:
	var bonus: int = 0
	if arena != null and arena.has_method("get_viewer_bonus"):
		bonus = int(arena.get_viewer_bonus())
	var base: int = viewer_base + bonus
	viewer_target = base
	var drift := viewer_count + (viewer_target - viewer_count) * 0.3
	var noise := rng.randf_range(-0.016, 0.016)
	viewer_count = maxi(50, int(drift * (1.0 + noise)))
	peak_viewers = maxi(peak_viewers, viewer_count)
	viewers_changed.emit(viewer_count)


func _emit_ambient() -> void:
	if not active_poll.is_empty():
		# Bias ambient chatter slightly toward candidate names.
		var candidates: Array = active_poll.get("candidates", [])
		if not candidates.is_empty() and rng.randf() < 0.33:
			var cid: String = candidates[rng.randi_range(0, candidates.size() - 1)]
			var def: Dictionary = GameData.MODIFIERS.get(cid, {})
			var opts: Array[String] = ["vote %s", "why is %s winning", "%s is the only answer", "chat please pick %s", "don't pick %s again", "I'm spamming %s"]
			var title_low: String = str(def.get("title", "???")).to_lower()
			var text: String = opts[rng.randi_range(0, opts.size() - 1)] % title_low
			emit_chat_line(text)
			return
	var pool: Array[String] = AMBIENT_LINES
	var line: String = str(pool[rng.randi_range(0, pool.size() - 1)])
	var guard := 0
	while line == _last_line and guard < 4:
		line = str(pool[rng.randi_range(0, pool.size() - 1)])
		guard += 1
	_last_line = line
	emit_chat_line(line)


func emit_chat_line(text: String) -> void:
	var uname: String = str(GameData.CHAT_NAMES[rng.randi_range(0, GameData.CHAT_NAMES.size() - 1)])
	var color_hex: String = str(GameData.CHAT_COLORS[rng.randi_range(0, GameData.CHAT_COLORS.size() - 1)])
	chat_message.emit(uname, color_hex, text)


func emit_chat_from(username: String, text: String) -> void:
	var color_hex: String = str(GameData.CHAT_COLORS[absi(username.hash()) % GameData.CHAT_COLORS.size()])
	chat_message.emit(username, color_hex, text)


func push_event_message(event: String, data: Dictionary = {}) -> void:
	# Game-time cooldown keeps seeded/bot runs deterministic (and pauses with the game).
	var now: float = float(arena.total_time) if arena != null else Time.get_ticks_msec() / 1000.0
	var cooldown := 0.0
	var pool: Array[String] = []
	match event:
		"hurt":
			pool = HURT_LINES
			cooldown = 2.2
		"low_hp":
			pool = LOW_HP_LINES
			cooldown = 5.0
		"clean":
			pool = CLEAN_LINES
			cooldown = 1.4
		"levelup":
			pool = LEVELUP_LINES
			cooldown = 1.5
		"boss":
			pool = BOSS_LINES
			cooldown = 1.0
		"boss_phase2":
			pool = BOSS_PHASE2_LINES
			cooldown = 2.0
		"victory":
			pool = VICTORY_LINES
			cooldown = 0.4
		"defeat":
			pool = DEFEAT_LINES
			cooldown = 0.4
		_:
			return
	if now - float(_last_event_time.get(event, -999.0)) < cooldown:
		return
	_last_event_time[event] = now
	# Batch-emit 1-2 lines so boss/defeat moments feel alive.
	var n := 2 if event in ["boss", "boss_phase2", "victory", "defeat"] else 1
	for i in n:
		var line: String = str(pool[rng.randi_range(0, pool.size() - 1)])
		emit_chat_line(line)


func get_snapshot() -> Dictionary:
	## HUD helper: describes what the chat panel should currently display.
	if not active_poll.is_empty():
		return {
			"mode": "poll", "candidates": active_poll["candidates"], "percents": get_percentages(),
			"time_left": float(active_poll["time_left"]), "total": float(active_poll["total"]),
			"elapsed": float(active_poll["elapsed"]),
		}
	if result_display_time > 0.0 and not last_result.is_empty():
		return {"mode": "result", "result": last_result, "time_left": result_display_time}
	if not polling_enabled:
		return {"mode": "muted"}
	return {"mode": "idle", "time_left": time_to_next_poll, "last_result": last_result}
