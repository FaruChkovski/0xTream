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
# Music (the "Velvet Dread" soundtrack engine lives in tools/generate_music.py)
# ---------------------------------------------------------------------------

def _music_engine():
    import sys
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import generate_music
    return generate_music


def build_music(out_dir=None, tracks=None):
    """Render the looping music beds with the procedural engine in generate_music.py."""
    eng = _music_engine()
    argv = ["--out", str(out_dir or OUT)]
    for n in (tracks or []):
        argv += ["--track", n]
    eng.main(argv)


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description="Synthesize every 0xTREAM sound effect and music loop.")
    ap.add_argument("--music-only", action="store_true", help="only rebuild the four music loops")
    ap.add_argument("--sfx-only", action="store_true", help="only rebuild the 28 sound effects")
    ap.add_argument("--out", default=None, help="write music loops to this folder instead of assets/audio")
    ap.add_argument("--track", action="append", choices=["menu", "shift", "boss", "infinite"],
                    help="music track(s) to render (menu, shift, boss, infinite)")
    ap.add_argument("--analyze", action="store_true", help="print mix statistics for rendered music")
    args = ap.parse_args(argv)
    if not args.music_only:
        print("Building SFX...")
        for name, fn in SFX_BUILDERS.items():
            write_wav(name, fade_edges(fn(), ms=2.0))
    if not args.sfx_only:
        print("Building music loops...")
        eng = _music_engine()
        m_argv = ["--out", str(args.out or OUT)]
        for n in (args.track or []):
            m_argv += ["--track", n]
        if args.analyze:
            m_argv.append("--analyze")
        eng.main(m_argv)
    print("Audio complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
