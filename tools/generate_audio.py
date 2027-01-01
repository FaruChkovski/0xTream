"""Synthesizes 0xtream's SFX and four looping music beds with NumPy only.

Every sound in the game is original and generated here; no samples or third-party audio.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "audio"
OUT.mkdir(parents=True, exist_ok=True)

SR = 32000
SRM = 24000
RNG = np.random.default_rng(20270101)


# ---------------------------------------------------------------------------
# WAV helpers
# ---------------------------------------------------------------------------

def write_wav(name: str, data: np.ndarray, sr: int = SR) -> None:
    data = np.asarray(data, dtype=np.float64)
    peak = float(np.max(np.abs(data))) if data.size else 1.0
    if peak > 0.0:
        data = data / peak * 0.88
    ints = np.int16(np.clip(data, -1.0, 1.0) * 32767)
    path = OUT / f"{name}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if ints.ndim == 1 else ints.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(ints.tobytes())
    print(f"  {name}.wav  {len(ints) / sr:.2f}s  {path.stat().st_size // 1024} KB")


def t_axis(dur: float, sr: int = SR) -> np.ndarray:
    return np.arange(int(dur * sr), dtype=np.float64) / sr


def fade_edges(x: np.ndarray, sr: int = SR, ms: float = 4.0) -> np.ndarray:
    n = int(sr * ms / 1000.0)
    if len(x) > n * 2 + 2:
        ramp = np.linspace(0.0, 1.0, n)
        x = x.copy()
        if x.ndim == 1:
            x[:n] *= ramp
            x[-n:] *= ramp[::-1]
        else:
            x[:n] *= ramp[:, None]
            x[-n:] *= ramp[::-1, None]
    return x


def noise(n: int) -> np.ndarray:
    return RNG.uniform(-1.0, 1.0, n)


def lowpass(x: np.ndarray, k: int = 8) -> np.ndarray:
    if k <= 1:
        return x
    kernel = np.ones(k) / k
    return np.convolve(x, kernel, mode="same")


def highpass(x: np.ndarray, k: int = 8) -> np.ndarray:
    return x - lowpass(x, k)


def env_exp(n: int, sr: int = SR, attack: float = 0.005, decay: float = 0.2) -> np.ndarray:
    t = np.arange(n) / sr
    a = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    return a * np.exp(-t / max(decay, 1e-4))


def midi(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


# ---------------------------------------------------------------------------
# SFX
# ---------------------------------------------------------------------------

def sfx_swing():
    dur = 0.17
    t = t_axis(dur)
    n = len(t)
    nz = noise(n)
    sweep = np.sin(2 * np.pi * (500 * t + 2600 * t * t)) * 0.22
    env = np.sin(np.pi * t / dur) ** 1.5
    x = lowpass(nz, 5) * env * 0.75 + sweep * env
    return highpass(x, 4)


def sfx_hit():
    dur = 0.14
    t = t_axis(dur)
    thump = np.sin(2 * np.pi * (150 * t - 360 * t * t)) * np.exp(-t * 34)
    click = noise(len(t)) * np.exp(-t * 90) * 0.5
    return thump * 0.9 + lowpass(click, 3)


def sfx_hurt():
    dur = 0.28
    t = t_axis(dur)
    f = 180 * np.exp(-t * 3.0) + 60
    phase = 2 * np.pi * np.cumsum(f) / SR
    saw = sum(np.sin(k * phase) / k for k in range(1, 6))
    env = env_exp(len(t), decay=0.12)
    return (lowpass(saw, 6) * 0.8 + noise(len(t)) * np.exp(-t * 45) * 0.35) * env


def sfx_dash():
    dur = 0.24
    t = t_axis(dur)
    nz = noise(len(t))
    env = np.sin(np.pi * t / dur) ** 1.2
    sweep = np.sin(2 * np.pi * (280 * t + 1500 * t * t))
    return (highpass(lowpass(nz, 4), 3) * 0.7 + sweep * 0.22) * env


def sfx_spin():
    dur = 0.45
    t = t_axis(dur)
    nz = noise(len(t))
    trem = 0.5 + 0.5 * np.sin(2 * np.pi * 17 * t)
    env = np.sin(np.pi * t / dur) ** 1.2
    base = np.sin(2 * np.pi * (200 * t + 500 * t * t)) * 0.25
    return (lowpass(nz, 5) * (0.45 + 0.4 * trem) + base) * env


def sfx_slam():
    dur = 0.55
    t = t_axis(dur)
    sub = np.sin(2 * np.pi * (105 * t - 75 * t * t)) * np.exp(-t * 6.5)
    nz = lowpass(noise(len(t)), 9) * np.exp(-t * 12) * 0.8
    ring = np.sin(2 * np.pi * 196 * t) * np.exp(-t * 14) * 0.25
    return sub * 1.0 + nz + ring


def sfx_clean():
    dur = 0.34
    t = t_axis(dur)
    x = np.zeros(len(t))
    for f, st, amp, dec in ((880, 0.0, 0.5, 0.12), (1318.5, 0.07, 0.45, 0.14), (1760, 0.14, 0.4, 0.16)):
        tt = t - st
        m = tt >= 0
        e = np.exp(-np.maximum(tt, 0) / dec) * (tt >= 0)
        x += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2.01 * tt)) * e * amp
    return fade_edges(x, ms=2.0)


def sfx_coin():
    dur = 0.24
    t = t_axis(dur)
    x = np.zeros(len(t))
    for f, st, dec in ((1318.5, 0.0, 0.055), (1975.5, 0.055, 0.11)):
        tt = t - st
        e = np.where(tt >= 0, np.exp(-np.maximum(tt, 0) / dec), 0.0)
        x += (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2.0 * tt)) * e
    return fade_edges(x, ms=2.0)


def sfx_xp():
    dur = 0.12
    t = t_axis(dur)
    f = 880 + 500 * t / dur
    e = np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * e + 0.25 * np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * e


def sfx_sequence(freqs, dur_each, decay, wave="sine", amp=0.7):
    total = dur_each * len(freqs)
    t = t_axis(total)
    x = np.zeros(len(t))
    for i, f in enumerate(freqs):
        st = i * dur_each
        tt = t - st
        e = np.where(tt >= 0, np.exp(-np.maximum(tt, 0) / decay), 0.0)
        e *= np.clip(tt / 0.006, 0.0, 1.0)
        if wave == "sine":
            s = np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)
        else:
            s = sum(np.sin(2 * np.pi * f * k * tt) / k for k in range(1, 6))
        x += s * e * amp
    return fade_edges(x, ms=3.0)


def sfx_levelup():
    return sfx_sequence([midi(72), midi(76), midi(79), midi(84)], 0.095, 0.16, "sine")


def sfx_upgrade():
    x = sfx_sequence([midi(67), midi(72), midi(76), midi(79), midi(84)], 0.065, 0.2, "sine")
    return x


def sfx_vote_open():
    t = t_axis(0.36)
    x = np.zeros(len(t))
    for f, st, dec in ((midi(74), 0.0, 0.12), (midi(81), 0.12, 0.18)):
        tt = t - st
        e = np.where(tt >= 0, np.exp(-np.maximum(tt, 0) / dec), 0.0)
        x += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 3 * tt)) * e
    return fade_edges(x, ms=2.0)


def sfx_vote_close():
    t = t_axis(0.42)
    thump = np.sin(2 * np.pi * (110 * t - 70 * t * t)) * np.exp(-t * 18)
    bell = (np.sin(2 * np.pi * midi(84) * t) + 0.4 * np.sin(2 * np.pi * midi(91) * t)) * np.exp(-t * 9) * 0.6
    return thump * 0.8 + bell + lowpass(noise(len(t)), 4) * np.exp(-t * 40) * 0.3


def sfx_boss_roar():
    dur = 0.95
    t = t_axis(dur)
    f = 78 + 24 * np.sin(2 * np.pi * 3.5 * t) + 20 * np.exp(-t * 3)
    phase = 2 * np.pi * np.cumsum(f) / SR
    growl = sum(np.sin(k * phase + 0.3 * np.sin(2 * np.pi * 27 * t)) / k for k in range(1, 8))
    env = np.clip(t / 0.08, 0, 1) * np.exp(-t * 2.3)
    nz = lowpass(noise(len(t)), 14) * 0.55
    return (growl * 0.7 + nz) * env


def sfx_boss_hit():
    dur = 0.18
    t = t_axis(dur)
    x = np.zeros(len(t))
    for f, amp, dec in ((420, 0.5, 0.05), (673, 0.35, 0.075), (1131, 0.25, 0.06), (1620, 0.18, 0.04)):
        x += amp * np.sin(2 * np.pi * f * t) * np.exp(-t / dec)
    x += lowpass(noise(len(t)), 3) * np.exp(-t * 60) * 0.5
    return x


def sfx_boss_die():
    dur = 1.5
    t = t_axis(dur)
    boom = np.sin(2 * np.pi * (80 * t - 42 * t * t)) * np.exp(-t * 2.6)
    nz = lowpass(noise(len(t)), 16) * np.exp(-t * 4.0) * 0.9
    groan_f = 170 * np.exp(-t * 0.7) + 38
    groan = sum(np.sin(k * 2 * np.pi * np.cumsum(groan_f) / SR) / k for k in range(1, 6)) * np.exp(-t * 1.5) * 0.4
    sparkle = np.sin(2 * np.pi * midi(84) * t) * np.exp(-np.maximum(t - 0.35, 0) * 8) * (t > 0.35) * 0.3
    return boom + nz + groan + sparkle


def sfx_victory():
    notes = [midi(60), midi(64), midi(67), midi(72), midi(76), midi(79), midi(84)]
    x = sfx_sequence(notes, 0.12, 0.35, "saw", 0.35)
    t = t_axis(len(x) / SR)
    pad = sum(np.sin(2 * np.pi * midi(n) * t) for n in (60, 64, 67, 72)) * 0.12 * np.clip(t / 0.15, 0, 1) * np.exp(-np.maximum(t - 0.5, 0) * 2.0)
    return fade_edges(x + pad, ms=15.0)


def sfx_defeat():
    notes = [midi(67), midi(63), midi(60), midi(55)]
    return sfx_sequence(notes, 0.22, 0.36, "saw", 0.38)


def sfx_warn():
    dur = 0.24
    t = t_axis(dur)
    f = 740.0
    x = np.sign(np.sin(2 * np.pi * f * t)) * 0.25 + np.sin(2 * np.pi * f * t) * 0.4
    env = np.minimum(1.0, t / 0.01) * np.clip((dur - t) / 0.05, 0, 1)
    return lowpass(x, 5) * env


def sfx_click():
    dur = 0.06
    t = t_axis(dur)
    return (np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 80)


def sfx_ui_open():
    t = t_axis(0.25)
    x = np.zeros(len(t))
    for f, st, dec in ((midi(76), 0.0, 0.08), (midi(83), 0.06, 0.12)):
        tt = t - st
        e = np.where(tt >= 0, np.exp(-np.maximum(tt, 0) / dec), 0.0)
        x += np.sin(2 * np.pi * f * tt) * e
    return fade_edges(x, ms=2.0)


def sfx_hazard():
    t = t_axis(0.45)
    nz = lowpass(noise(len(t)), 18)
    wobble = 0.55 + 0.45 * np.sin(2 * np.pi * 7 * t)
    return nz * wobble * np.sin(np.pi * t / 0.45) ** 0.8


def sfx_death():
    dur = 0.25
    t = t_axis(dur)
    nz = highpass(noise(len(t)), 3) * np.exp(-t * 22) * 0.55
    f = 500 * np.exp(-t * 7) + 90
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14) * 0.8
    return nz + tone


def sfx_spawn():
    dur = 0.22
    t = t_axis(dur)
    f = 220 + 520 * (t / dur) ** 0.6
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / dur) ** 1.2 * 0.8


def sfx_explosion():
    dur = 0.65
    t = t_axis(dur)
    boom = np.sin(2 * np.pi * (92 * t - 58 * t * t)) * np.exp(-t * 6)
    return boom * 0.9 + lowpass(noise(len(t)), 14) * np.exp(-t * 8) * 1.0


def sfx_shield():
    t = t_axis(0.42)
    x = np.zeros(len(t))
    for f, amp, dec in ((523, 0.4, 0.18), (784, 0.3, 0.14), (1046, 0.25, 0.11), (1568, 0.16, 0.08)):
        x += amp * np.sin(2 * np.pi * f * t) * np.exp(-t / dec)
    return fade_edges(x, ms=3.0)


def sfx_heal():
    t = t_axis(0.5)
    x = np.zeros(len(t))
    for i, f in enumerate((523, 659, 784, 1046)):
        st = i * 0.06
        tt = t - st
        e = np.where(tt >= 0, np.exp(-np.maximum(tt, 0) / 0.14), 0.0)
        x += np.sin(2 * np.pi * f * tt) * e * (0.5 - i * 0.05)
    return fade_edges(x, ms=3.0)


def sfx_sizzle():
    t = t_axis(0.24)
    return highpass(noise(len(t)), 2) * np.exp(-t * 11) * 0.6 * (0.6 + 0.4 * np.sin(2 * np.pi * 31 * t) ** 2)


SFX_BUILDERS = {
    "sfx_swing": sfx_swing, "sfx_hit": sfx_hit, "sfx_hurt": sfx_hurt, "sfx_dash": sfx_dash,
    "sfx_spin": sfx_spin, "sfx_slam": sfx_slam, "sfx_clean": sfx_clean, "sfx_coin": sfx_coin,
    "sfx_xp": sfx_xp, "sfx_levelup": sfx_levelup, "sfx_upgrade": sfx_upgrade,
    "sfx_vote_open": sfx_vote_open, "sfx_vote_close": sfx_vote_close, "sfx_boss_roar": sfx_boss_roar,
    "sfx_boss_hit": sfx_boss_hit, "sfx_boss_die": sfx_boss_die, "sfx_victory": sfx_victory,
    "sfx_defeat": sfx_defeat, "sfx_warn": sfx_warn, "sfx_click": sfx_click, "sfx_ui_open": sfx_ui_open,
    "sfx_hazard": sfx_hazard, "sfx_death": sfx_death, "sfx_spawn": sfx_spawn, "sfx_explosion": sfx_explosion,
    "sfx_shield": sfx_shield, "sfx_heal": sfx_heal, "sfx_sizzle": sfx_sizzle,
}


# ---------------------------------------------------------------------------
# Music
# ---------------------------------------------------------------------------

def render_music(name: str, bpm: float, bars: int, chords: list, style: str) -> None:
    sr = SRM
    beat = 60.0 / bpm
    bar = beat * 4.0
    total = bar * bars
    n = int(round(total * sr))
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    def add(start_s: float, data: np.ndarray, gain: float = 1.0, pan: float = 0.0, wrap: bool = False):
        nonlocal left, right
        i0 = int(round(start_s * sr))
        if wrap:
            # seamless loop: wrap audio around the end of the buffer
            idx = (i0 + np.arange(len(data))) % n
            lg = gain * math.sqrt(max(0.0, 0.5 - pan * 0.5)) * 1.414
            rg = gain * math.sqrt(max(0.0, 0.5 + pan * 0.5)) * 1.414
            np.add.at(left, idx, data * lg)
            np.add.at(right, idx, data * rg)
            return
        if i0 >= n:
            return
        end = min(n, i0 + len(data))
        m = end - i0
        if m <= 0:
            return
        lg = gain * math.sqrt(max(0.0, 0.5 - pan * 0.5)) * 1.414
        rg = gain * math.sqrt(max(0.0, 0.5 + pan * 0.5)) * 1.414
        left[i0:end] += data[:m] * lg
        right[i0:end] += data[:m] * rg

    def synth_note(freq: float, dur: float, kind: str, attack: float = 0.008, decay: float = 0.25, sustain: float = 0.0, release: float = 0.05, cutoff: float = 0.0) -> np.ndarray:
        m = int(max(0.02, dur) * sr)
        t = np.arange(m) / sr
        env = np.clip(t / attack, 0.0, 1.0)
        if sustain > 0.0:
            env2 = np.clip(1.0 - (t - attack) / max(0.01, decay), 0.0, 1.0)
            env = env * ((1.0 - env2) * sustain + env2 * 0.0 + (1.0 - sustain) * env2 * 0.0)  # placeholder, overwritten below
            env = np.minimum(t / attack, 1.0) * (sustain + (1.0 - sustain) * np.exp(-np.maximum(t - attack, 0.0) / max(0.01, decay)))
            env *= np.clip((dur - t) / release, 0.0, 1.0)
        else:
            env *= np.exp(-t / max(0.01, decay)) * np.clip((dur - t) / 0.04, 0.0, 1.0)
        ph = 2 * np.pi * freq * t
        if kind == "sine":
            s = np.sin(ph) + 0.25 * np.sin(2 * ph)
        elif kind == "bell":
            s = np.sin(ph) + 0.4 * np.sin(2.01 * ph) * np.exp(-t * 5) + 0.2 * np.sin(3.0 * ph) * np.exp(-t * 8)
        elif kind == "saw":
            s = sum(np.sin(k * ph) / k for k in range(1, 9))
        elif kind == "square":
            s = sum(np.sin((2 * k + 1) * ph) / (2 * k + 1) for k in range(5))
        else:
            s = np.sin(ph)
        if cutoff > 0.0:
            k = max(2, int(sr / cutoff))
            s = lowpass(s, k)
        return s * env

    def kick() -> np.ndarray:
        t = np.arange(int(0.26 * sr)) / sr
        f = 115 * np.exp(-t * 24) + 42
        return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 12) * 0.95

    def snare() -> np.ndarray:
        t = np.arange(int(0.2 * sr)) / sr
        nz = highpass(lowpass(noise(len(t)), 3), 2) * np.exp(-t * 24)
        body = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 28)
        return (nz * 0.7 + body * 0.5)

    def hat(open_h: bool = False) -> np.ndarray:
        d = 0.16 if open_h else 0.055
        t = np.arange(int(d * sr)) / sr
        return highpass(noise(len(t)), 2) * np.exp(-t * (22 if open_h else 70)) * 0.4

    def clap() -> np.ndarray:
        t = np.arange(int(0.2 * sr)) / sr
        nz = lowpass(highpass(noise(len(t)), 3), 3)
        e = np.zeros(len(t))
        for st in (0.0, 0.015, 0.032):
            tt = t - st
            e += np.where(tt >= 0, np.exp(-np.maximum(tt, 0) * 55), 0.0)
        return nz * e * 0.35

    # style parameters
    cfg = {
        "menu": dict(pad_gain=0.15, arp_gain=0.11, bass_gain=0.22, kick_gain=0.0, hat_gain=0.0, clap_gain=0.0, arp_kind="bell", arp_step=1.0, bass_kind="sine"),
        "shift": dict(pad_gain=0.11, arp_gain=0.18, bass_gain=0.34, kick_gain=0.5, hat_gain=0.2, clap_gain=0.28, arp_kind="square", arp_step=0.5, bass_kind="saw"),
        "boss": dict(pad_gain=0.09, arp_gain=0.2, bass_gain=0.42, kick_gain=0.75, hat_gain=0.24, clap_gain=0.38, arp_kind="saw", arp_step=0.25, bass_kind="saw"),
        "infinite": dict(pad_gain=0.14, arp_gain=0.18, bass_gain=0.36, kick_gain=0.62, hat_gain=0.26, clap_gain=0.32, arp_kind="square", arp_step=0.25, bass_kind="saw"),
    }[style]

    # chord entries: (root_midi, minor?, chord_tones relative to root)
    chords_expanded = []
    for c in chords:
        root, kind, tones = c
        if kind == "m":
            chord = [root + x for x in tones]
        else:
            chord = [root + x for x in tones]
        chords_expanded.append(chord)
    bars_per_chord = max(1, bars // len(chords_expanded)) if len(chords_expanded) <= bars else 1

    # Pad chords
    for bi in range(bars):
        chord = chords_expanded[(bi // max(1, bars // len(chords_expanded))) % len(chords_expanded)] if len(chords_expanded) > 0 else [50, 53, 57]
        dur = bar * 1.02
        for ni, note in enumerate(chord):
            for det, pan in ((-0.06, -0.35), (0.06, 0.35)):
                f = midi(note + 12) * (1.0 + det * 0.01)
                data = synth_note(f, dur, "saw", attack=0.35, decay=1.2, sustain=0.85, release=0.3, cutoff=900)
                add(bi * bar, data, gain=cfg["pad_gain"] / len(chord), pan=pan, wrap=True)

    # Bass, arps, drums per bar
    for bi in range(bars):
        chord = chords_expanded[(bi // max(1, bars // len(chords_expanded))) % len(chords_expanded)]
        root = chord[0]
        t0 = bi * bar
        # bass: root / octave pattern on eighth notes
        if style != "menu":
            for k in range(8):
                note = root - 12 + (12 if k % 4 == 2 else 0)
                if style == "boss" and k % 4 == 3:
                    note += 7
                data = synth_note(midi(note), beat * 0.46, cfg["bass_kind"], attack=0.006, decay=0.16, cutoff=420 if style != "boss" else 520)
                add(t0 + k * beat * 0.5, data, gain=cfg["bass_gain"], pan=0.0)
        else:
            data = synth_note(midi(root - 12), bar * 0.95, "sine", attack=0.15, decay=1.8, sustain=0.8, release=0.2, cutoff=600)
            add(t0, data, gain=cfg["bass_gain"], pan=0.0, wrap=True)

        # arpeggio
        step = float(cfg["arp_step"])
        steps_per_bar = int(round(4.0 / step))
        arp_notes = [chord[i % len(chord)] + 12 for i in range(4)]
        arp_notes = [arp_notes[0], arp_notes[1], arp_notes[2], arp_notes[1]]
        if style == "boss":
            seq = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 4, 3, 2, 1, 2, 1]
            arp_notes = chord + [chord[0] + 12]
        elif style == "infinite":
            seq = [0, 1, 2, 3, 2, 1, 0, 2, 1, 2, 3, 2, 0, 1, 3, 2]
        elif style == "menu":
            seq = [0, -1, -1, 2, -1, -1, 1, -1, -1, 0, -1, -1, 2, -1, 1, -1]
        else:
            seq = [0, 1, 2, 3, 2, 1, 0, 2]
        for k in range(steps_per_bar):
            idx = seq[k % len(seq)]
            if idx < 0:
                continue
            note = chord[idx % len(chord)] + (12 if style in ("shift", "menu") else 12)
            if style == "boss":
                note += 12
            data = synth_note(midi(note), beat * step * 1.6, cfg["arp_kind"], attack=0.004, decay=0.14 if style != "menu" else 0.35, cutoff=2200)
            pan = math.sin(k * 1.7 + bi) * 0.45
            add(t0 + k * beat * step, data, gain=cfg["arp_gain"], pan=pan)

        # drums
        if cfg["kick_gain"] > 0.0:
            if style == "shift":
                kicks = [0, 2.5] if bi % 2 == 0 else [0, 1.5, 2.5]
            elif style == "boss":
                kicks = [0, 1, 2, 3] if bi % 4 != 3 else [0, 1, 2, 3, 3.5]
            else:
                kicks = [0, 2, 2.75] if bi % 2 == 0 else [0, 1.5, 2.5]
            for kb in kicks:
                add(t0 + kb * beat, kick(), gain=cfg["kick_gain"] * 0.5)
            # snare/clap on 2 and 4
            for sb in (1, 3):
                add(t0 + sb * beat, snare() * 0.65 + clap() * 0.55, gain=cfg["clap_gain"] + 0.12, pan=0.05)
            # hats on eighths or sixteenths
            hstep = 0.25 if style in ("boss", "infinite") else 0.5
            hcount = int(round(4.0 / hstep))
            for hk in range(hcount):
                g = cfg["hat_gain"] * (0.45 if hk % 2 else 0.3)
                add(t0 + hk * hstep * beat, hat(open_h=(hk % 8 == 7)), gain=g, pan=0.25 if hk % 2 else -0.2)
        else:
            # sparse ambient shimmer in menu
            if bi % 2 == 1:
                for k, note in enumerate((chord[0] + 24, chord[2] + 24)):
                    data = synth_note(midi(note), beat * 2.0, "bell", attack=0.01, decay=0.6)
                    add(t0 + (1.5 + k * 1.2) * beat, data, gain=0.09, pan=-0.3 + 0.6 * k)

    # melody / lead hook: simple motif on top for shift/boss/infinite
    if style != "menu":
        motifs = {
            "shift": [(0, 0.5, 4), (0.5, 0.5, 2), (1.5, 0.5, 3), (2.0, 1.0, 4), (3.0, 0.5, 3), (3.5, 0.5, 2)],
            "boss": [(0, .5, 3), (.5, .5, 4), (1, .5, 5), (1.5, .5, 4), (2, .75, 3), (2.75, .25, 2), (3, .5, 3), (3.5, .5, 4)],
            "infinite": [(0, .75, 4), (.75, .75, 3), (1.5, .5, 2), (2, 1.0, 4), (3, .5, 5), (3.5, .5, 4)],
        }
        motif = motifs[style]
        for bi in range(bars):
            chord = chords_expanded[(bi // max(1, bars // len(chords_expanded))) % len(chords_expanded)]
            if bi % 2 == 1 or style == "infinite":
                for (st, du, deg) in motif:
                    note = chord[deg % len(chord)] + 24
                    data = synth_note(midi(note), du * beat * 0.95, "bell" if style == "inf" else "square", attack=0.01, decay=0.24, cutoff=2600)
                    add(bi * bar + st * beat, data, gain=0.13 if style == "shift" else 0.12, pan=-0.1)

    # Echo for shimmer (simple wrap-around delay)
    delay = int(round(beat * 0.75 * sr))
    if style in ("menu", "infinite"):
        wet_l = np.roll(left, delay) * 0.16
        wet_r = np.roll(right, delay * 2) * 0.12
        left += wet_l
        right += wet_r

    stereo = np.stack([left, right], axis=1)
    # gentle master soft clip and loop-edge fades
    stereo = np.tanh(stereo * 1.15) / 1.15
    stereo = fade_edges(stereo, sr=sr, ms=18.0)
    # normalize
    peak = float(np.max(np.abs(stereo)))
    if peak > 0:
        stereo = stereo / peak * 0.82
    write_wav(name, stereo, sr=sr)


def build_music():
    # chords as (root midi, kind, [intervals])
    minor = [0, 3, 7, 10]
    major = [0, 4, 7, 11]
    # Menu: D minor -> Bb major -> F major -> C major (2 bars each, 84 BPM, 8 bars)
    render_music("menu_theme", 84.0, 8, [
        (50, "m", minor), (46, "M", major), (41, "M", major), (48, "M", major),
    ], "menu")
    # Shift: Dm - Bb - F - C  (16 bars, 104 BPM)
    render_music("shift_loop", 104.0, 16, [
        (50, "m", minor), (50, "m", minor), (46, "M", major), (46, "M", major),
        (41, "M", major), (41, "M", major), (48, "M", major), (48, "M", major),
    ], "shift")
    # Boss: Dm - Bb - Gm - A (16 bars, 136 BPM)
    render_music("boss_loop", 136.0, 16, [
        (50, "m", minor), (46, "M", major), (43, "m", minor), (45, "M", [0, 4, 7, 10]),
    ], "boss")
    # Infinite: Am - F - C - G (16 bars, 118 BPM)
    render_music("infinite_loop", 118.0, 16, [
        (45, "m", minor), (41, "M", major), (48, "M", major), (43, "M", major),
    ], "infinite")


if __name__ == "__main__":
    print("Building SFX...")
    for name, fn in SFX_BUILDERS.items():
        write_wav(name, fade_edges(fn(), ms=2.0))
    print("Building music loops...")
    build_music()
    print("Audio complete.")
