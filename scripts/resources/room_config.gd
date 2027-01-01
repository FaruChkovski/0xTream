class_name RoomConfig
extends Resource
## Everything the reusable ArenaController needs to run one shift.
## Campaign rooms, the Short Shift preview and Mode 8 all use this same resource.

@export_group("Identity")
@export var id: String = "room"
@export var index: int = 1
@export var display_name: String = "The Courtyard"
@export var subtitle: String = "Mud, rain and questionable topiary."
@export var boss_name: String = "Sir Mud-a-Lot"
@export var boss_title: String = "The Drenched Defender"
@export var boss_id: String = "boss_mud"
@export var is_infinite: bool = false

@export_group("Timing")
@export var shift_duration: float = 480.0
@export var boss_duration: float = 120.0
@export var poll_interval: float = 60.0
@export var poll_duration: float = 8.0
@export var max_stacked_modifiers: int = 12
@export var hazard_interval: float = 6.5
@export var mess_interval: float = 1.35
@export var mess_quota: int = 26

@export_group("Look")
@export var arena_theme: String = "courtyard"
@export var floor_texture: String = "floor_courtyard"
@export var wall_texture: String = "wall_courtyard"
@export var rug_texture: String = ""
@export var background_color: Color = Color(0.05, 0.06, 0.1)
@export var floor_tint: Color = Color.WHITE
@export var wall_tint: Color = Color.WHITE
@export var light_color: Color = Color(1.0, 0.82, 0.62)
@export var accent_color: Color = Color("#c4b5fd")
@export var theme_color: Color = Color("#8B5CF6")
@export var particle_color: Color = Color(0.78, 0.95, 0.86)
@export var props: PackedStringArray = PackedStringArray(["prop_barrel", "prop_crate", "prop_gargoyle", "prop_banner"])
@export var banner_texture: String = "prop_banner"
@export var hazard_texture: String = "mess_mud"
@export var mess_texture: String = "mess_mud"

@export_group("Difficulty")
@export var enemy_pool: Array = []
@export var boss_adds: PackedStringArray = PackedStringArray(["moss_slime"])
@export var hazard_type: String = "mud"
@export var boss_hp: float = 1400.0
@export var enemy_hp_scale: float = 1.0
@export var enemy_damage_scale: float = 1.0
@export var enemy_speed_scale: float = 1.0
@export var spawn_rate_scale: float = 1.0
@export var viewer_base: int = 1400
@export var music_shift: String = "shift"
@export var music_boss: String = "boss"
@export var ambient_particle: String = "embers"


func validate() -> PackedStringArray:
	var errs: PackedStringArray = PackedStringArray()
	if id.is_empty():
		errs.append("RoomConfig has an empty id")
	if shift_duration <= 0.0 or boss_duration <= 0.0:
		errs.append("%s has non-positive timing" % id)
	if poll_interval <= poll_duration:
		errs.append("%s poll_interval must exceed poll_duration" % id)
	if not is_infinite and enemy_pool.is_empty():
		errs.append("%s has an empty enemy pool" % id)
	if boss_id.is_empty() and not is_infinite:
		errs.append("%s has no boss id" % id)
	return errs
