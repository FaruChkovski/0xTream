# Brief — "Velvet Dread" soundtrack (chill psychedelic soul + dark soul)

**Request:** Rework the game's music to chill psychedelic sounds with a dark-soul theme.

## Locked decisions (Q&A)

| Question | Decision |
|---|---|
| Scope | All four loops: `menu_theme`, `shift_loop`, `boss_loop`, `infinite_loop` |
| Dark vs chill | 60% chill / 40% dark — dreamy and laid-back with a smoky, sinister undertone |
| Dark-soul voices | Wordless synth choir **and** a breathy vocal-like soul lead |
| Tempo | Mixed per track (slow menu, groovier arenas) |
| Boss theme | **Progressive psy** (psytrance production carrying gothic organ, choir, fuzz bass and soul lead) |
| Loop length | 16 bars, ~38–48 s (boss: 24 bars to reach 43.6 s at psy tempo) |
| Production | 100% procedural NumPy — no samples, no external audio; SFX and filenames unchanged |

**Psychedelic flavours:** phaser/flanger pads, dub echoes & spring-like reverb, tape wow/flutter & vinyl crackle, reverse swells & filter sweeps, Mellotron-style flute/strings, sitar-like plucks, bubbly arpeggios, auto-wah textures.

**Soul palette:** Rhodes electric piano, Hammond drawbar organ, round sub + fuzz bass, dusty swung drums, congas/shaker/tambourine, bell/chime motifs, muted horn stabs.

## Track targets

1. **`menu_theme` — "Velvet Dread"** · 82 BPM · 16 bars (46.8 s) · D minor — smoky ambient soul: Rhodes chords (Dm9–Gm9–B♭maj7–A7♯9) with tape wobble, vinyl crackle, sub drone, distant wordless choir, Mellotron strings, sparse echoed flute melody and bells, reverse swells into bars 5, 9 and the loop start.
2. **`shift_loop` — "Smoke Break Shuffle"** · 96 BPM · 16 bars (40.0 s) · D minor — trip-hop soul groove: swung dusty drums, shaker/congas/tambourine, round sliding sub bass, auto-wah Rhodes, Hammond swells & stabs, muted horn stabs on phrase turns, breathy soul lead in bars 9–16 with dub echo, choir pad underneath.
3. **`infinite_loop` — "Endless Hallucination"** · 104 BPM · 16 bars (36.9 s) · A minor drone — hypnotic modal groove: Am9–Fmaj7♯11–Dm9–G13sus over an A drone, phasing pads with a slow filter opening, echoing sitar-like plucks, gentle bubbling arp, shaker/hand drums/soft kick, choir long tones, ethereal soul lead in bars 9–16, chimes, crackle.
4. **`boss_loop` — "Overtime Ritual" (progressive psy)** · 132 BPM · 24 bars (43.6 s) · D minor — punchy four-on-the-floor psy kick, rolling 16th bassline (3-3-2 offbeat pattern, octave pops), offbeat open hats, acid arp through a resonant sweep, phaser pads, risers every 8 bars; dark-soul core via gothic Hammond stabs, wordless choir, fuzz-bass riff, tritone-tinged Dm–B♭–E7♯9–A7♯9 harmony and the soul lead in bars 9–16 and 21–24. Bars 17–18 are a choir/organ/fuzz breakdown, bars 19–20 build back with a snare roll and big riser.

## Technical notes

- Same filenames and 24 kHz stereo 16-bit WAV format; `AudioManager` loops them unchanged.
- Music engine split into `tools/generate_music.py` (imported by `tools/generate_audio.py`); SFX untouched.
- All effects wrap circularly and the old 18 ms loop-edge fade is no longer applied to music, so the loop seam is continuous without a dip.
- Loudness is balanced across the four loops (no clipping; peaks ≤ −1.2 dBFS).
