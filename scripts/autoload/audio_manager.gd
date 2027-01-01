extends Node
## Tiny pooled audio player. All sounds are optional: missing files are skipped gracefully.

const MUSIC_TRACKS := {
	"menu": "menu_theme",
	"shift": "shift_loop",
	"boss": "boss_loop",
	"infinite": "infinite_loop",
}

var music_player: AudioStreamPlayer
var _music_name: String = ""
var _sfx_players: Array[AudioStreamPlayer] = []
var _streams: Dictionary = {}
var _master: float = 0.9
var _music: float = 0.65
var _sfx: float = 0.85
var _sfx_last_played: Dictionary = {}
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_rng.seed = 0xC0FFEE
	music_player = AudioStreamPlayer.new()
	music_player.name = "MusicPlayer"
	add_child(music_player)
	for i in 16:
		var p := AudioStreamPlayer.new()
		p.name = "SfxPlayer%d" % i
		add_child(p)
		_sfx_players.append(p)


func set_volumes(master: float, music: float, sfx: float) -> void:
	_master = clampf(master, 0.0, 1.0)
	_music = clampf(music, 0.0, 1.0)
	_sfx = clampf(sfx, 0.0, 1.0)
	if music_player and music_player.playing:
		music_player.volume_db = _db(_master * _music)


func _db(linear: float) -> float:
	if linear <= 0.001:
		return -80.0
	return linear_to_db(linear)


func _load_stream(path: String) -> AudioStream:
	if _streams.has(path):
		return _streams[path]
	if not ResourceLoader.exists(path):
		_streams[path] = null
		return null
	var s = load(path)
	_streams[path] = s
	return s


func play_music(track: String) -> void:
	var file: String = MUSIC_TRACKS.get(track, track)
	if _music_name == file and music_player.playing:
		return
	_music_name = file
	var stream: AudioStream = _load_stream("res://assets/audio/%s.wav" % file)
	if stream == null:
		music_player.stop()
		return
	if stream is AudioStreamWAV:
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_begin = 0
		stream.loop_end = int(stream.get_length() * stream.mix_rate)
	music_player.stream = stream
	music_player.volume_db = _db(_master * _music)
	music_player.play()


func stop_music() -> void:
	music_player.stop()
	_music_name = ""


func stop_all_sfx() -> void:
	for p in _sfx_players:
		p.stop()


func play_sfx(sfx_name: String, pitch: float = 1.0, volume_db: float = 0.0, min_interval: float = 0.035) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if now - float(_sfx_last_played.get(sfx_name, -999.0)) < min_interval:
		return
	_sfx_last_played[sfx_name] = now
	var stream: AudioStream = _load_stream("res://assets/audio/sfx_%s.wav" % sfx_name)
	if stream == null:
		return
	var chosen: AudioStreamPlayer = null
	for p in _sfx_players:
		if not p.playing:
			chosen = p
			break
	if chosen == null:
		chosen = _sfx_players[_rng.randi_range(0, _sfx_players.size() - 1)]
	chosen.stream = stream
	chosen.pitch_scale = clampf(pitch, 0.4, 2.2)
	chosen.volume_db = _db(_master * _sfx) + volume_db
	chosen.play()


func play_sfx_var(sfx_name: String, base_pitch: float = 1.0, spread: float = 0.08, volume_db: float = 0.0, min_interval: float = 0.035) -> void:
	play_sfx(sfx_name, base_pitch + _rng.randf_range(-spread, spread), volume_db, min_interval)
