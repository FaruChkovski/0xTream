"""Procedural music engine for 0xTREAM - "Velvet Dread" soundtrack.

Synthesizes the four looping music beds (menu, shift, boss, infinite) with NumPy only:
chill psychedelic soul with a dark undercurrent. Every sound is generated here; no
samples or third-party audio are used.

Usage:
    python tools/generate_music.py                     # all four loops -> assets/audio/
    python tools/generate_music.py --out DIR           # candidates -> DIR (live files untouched)
    python tools/generate_music.py --track menu        # render a single track
    python tools/generate_music.py --analyze           # print mix statistics for each loop
"""
from __future__ import annotations

import argparse
import math
import time
import wave
from pathlib import Path

import numpy as np

SR = 24000            # loop sample rate (matches the game's AudioStreamWAV import)
NFFT = 1024           # STFT size for spectral effects
HOP = 256             # STFT hop (n_fft / 4, 75% overlap)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "audio"

TRACKS = {
    "menu": "menu_theme",
    "shift": "shift_loop",
    "boss": "boss_loop",
    "infinite": "infinite_loop",
}

TWO_PI = 2.0 * np.pi
_SQRT_HANN = np.sqrt(np.hanning(NFFT + 1)[:-1])
_FREQS = np.fft.rfftfreq(NFFT, 1.0 / SR)
_ZINV = np.exp(-2j * np.pi * _FREQS / SR)


# ===========================================================================
# Small helpers
# ===========================================================================

def midi(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


def db(x: float) -> float:
    return 20.0 * math.log10(max(x, 1e-12))


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x))))


def smoothstep(u: np.ndarray) -> np.ndarray:
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def write_wav(path: Path, stereo: np.ndarray, sr: int = SR) -> None:
    stereo = np.asarray(stereo, dtype=np.float64)
    if stereo.ndim == 1:
        stereo = np.stack([stereo, stereo])
    data = np.clip(stereo.T, -1.0, 1.0)
    ints = np.round(data * 32767.0).astype(np.int16)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(int(data.shape[1]))
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(ints.tobytes())


# ===========================================================================
# Circular (wrap-around) DSP helpers. Every helper works on a whole loop so
# tails, echoes and filter ringing wrap seamlessly into the loop start.
# ===========================================================================

def lp_gain(f, fc, order=4):
    return 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))


def hp_gain(f, fc, order=2):
    r = (f / fc) ** (2 * order)
    return np.sqrt(r / (1.0 + r))


def band_gain(f, lo, hi, order=2):
    return hp_gain(f, lo, order) * lp_gain(f, hi, order)


def fft_filter_st(x: np.ndarray, gain_fn) -> np.ndarray:
    n = x.shape[-1]
    g = gain_fn(np.fft.rfftfreq(n, 1.0 / SR))
    return np.stack([np.fft.irfft(np.fft.rfft(x[c]) * g, n) for c in range(2)])


def noise_band(rng, n: int, lo: float, hi: float, order: int = 2) -> np.ndarray:
    """Unit-RMS band-limited noise burst of n samples."""
    x = rng.standard_normal(n)
    m = 1 << int(np.ceil(np.log2(max(8, 2 * n))))
    f = np.fft.rfftfreq(m, 1.0 / SR)
    y = np.fft.irfft(np.fft.rfft(x, m) * band_gain(f, lo, hi, order), m)[:n]
    s = float(np.std(y))
    return y / (s + 1e-12)


def circ_interp(x: np.ndarray, pos: np.ndarray) -> np.ndarray:
    n = len(x)
    i0 = np.floor(pos).astype(np.int64)
    frac = pos - i0
    a = x[i0 % n]
    b = x[(i0 + 1) % n]
    return a * (1.0 - frac) + b * frac


def wobble_st(x: np.ndarray, dur: float, rng=None, cycles_wow: int = 13, pitch_wow: float = 0.0024,
              cycles_flutter: int = 188, pitch_flutter: float = 0.0004, cycles_drift: int = 3,
              pitch_drift: float = 0.0012) -> np.ndarray:
    """Tape wow / flutter / drift as circular phase (pitch) modulation."""
    n = x.shape[-1]
    t = np.arange(n) / SR
    phase0 = float(rng.uniform(0, TWO_PI)) if rng is not None else 0.3
    off_l = np.zeros(n)
    off_r = np.zeros(n)
    for cycles, depth, extra in ((cycles_wow, pitch_wow, 0.0), (cycles_flutter, pitch_flutter, 0.7),
                                 (cycles_drift, pitch_drift, 2.1)):
        rate = max(1, cycles) / dur
        amp = depth * SR / (TWO_PI * rate)
        ph = phase0 + extra
        off_l += amp * np.sin(TWO_PI * rate * t + ph)
        off_r += amp * np.sin(TWO_PI * rate * t + ph + 0.5)
    idx = np.arange(n, dtype=np.float64)
    return np.stack([circ_interp(x[0], idx + off_l), circ_interp(x[1], idx + off_r)])


def chorus_st(x: np.ndarray, dur: float, voices: int = 2, base_ms: float = 12.0, depth_ms: float = 3.5,
              rate_cycles: int = 8, mix: float = 0.45) -> np.ndarray:
    n = x.shape[-1]
    t = np.arange(n) / n
    out = x * (1.0 - mix * 0.5)
    idx = np.arange(n, dtype=np.float64)
    for v in range(voices):
        cycles = max(1, rate_cycles) * (v + 1)
        ph = TWO_PI * cycles * t + v * 2.1
        dl = (base_ms + depth_ms * np.sin(ph)) * 1e-3 * SR
        dr = (base_ms + depth_ms * np.sin(ph + 1.9)) * 1e-3 * SR
        out[0] += circ_interp(x[0], idx - dl) * mix / voices
        out[1] += circ_interp(x[1], idx - dr) * mix / voices
    return out


def delay_st(send: np.ndarray, delay_beats: float, beat_s: float, feedback: float = 0.5, taps: int = 5,
             lowpass_hz: float = 3200.0, pingpong: bool = True, tap_gain: float = 0.5) -> np.ndarray:
    """Circular multi-tap feedback echo. In pingpong mode taps alternate channels."""
    n = send.shape[-1]
    d = max(1, int(round(delay_beats * beat_s * SR)))
    out = np.zeros_like(send)
    for k in range(1, taps + 1):
        g = tap_gain * (feedback ** (k - 1))
        if pingpong:
            src = send[0] if k % 2 == 1 else send[1]
            ch = 0 if k % 2 == 1 else 1
            out[ch] += np.roll(src, d * k) * g
        else:
            out += np.roll(send, d * k, axis=1) * g
    if lowpass_hz > 0:
        out = fft_filter_st(out, lambda f: band_gain(f, 120.0, lowpass_hz, 2))
    return out


def make_reverb_ir(rng, rt60: float = 2.6, damp: float = 4200.0, predelay_ms: float = 25.0) -> np.ndarray:
    """Synthetic stereo reverb impulse response (unit energy per channel)."""
    n_ir = int(SR * min(max(rt60 * 1.15, 0.4), 6.0))
    t = np.arange(n_ir) / SR
    pre = int(SR * predelay_ms / 1000.0)
    out = np.zeros((2, n_ir))
    for c in range(2):
        nz = rng.standard_normal(n_ir)
        # frequency-dependent decay: blend of dark and bright decaying noise
        env_bright = np.exp(-6.908 * t / (rt60 * 0.72))
        env_dark = np.exp(-6.908 * t / rt60)
        f = np.fft.rfftfreq(n_ir, 1.0 / SR)
        dark = np.fft.irfft(np.fft.rfft(nz * env_dark, n_ir) * lp_gain(f, 1400.0, 2), n_ir)
        bright = np.fft.irfft(np.fft.rfft(nz * env_bright, n_ir) * band_gain(f, 400.0, damp, 2), n_ir)
        wet = dark * 0.8 + bright * 0.55
        wet *= (1.0 - np.exp(-t / 0.018))
        # early reflections (discrete taps) for definition
        for _ in range(6):
            tap = int(rng.uniform(0.008, 0.07) * SR)
            wet[tap] += rng.uniform(-1.0, 1.0) * 0.35 * np.max(np.abs(wet))
        wet = np.concatenate([np.zeros(pre), wet])[:n_ir]
        # normalise so the average magnitude response over the musical band is 1
        h = np.abs(np.fft.rfft(wet, 1 << 17))
        fr = np.fft.rfftfreq(1 << 17, 1.0 / SR)
        band = (fr > 180.0) & (fr < 4200.0)
        norm = np.sqrt(np.mean(h[band] ** 2))
        out[c] = wet / (norm + 1e-12)
    return out


def reverb_st(send: np.ndarray, rng, rt60: float = 2.6, damp: float = 4200.0, predelay_ms: float = 25.0,
              lowcut_hz: float = 180.0) -> np.ndarray:
    """Circular convolution reverb: tails wrap around the loop seamlessly."""
    n = send.shape[-1]
    ir = make_reverb_ir(rng, rt60=rt60, damp=damp, predelay_ms=predelay_ms)
    out = np.empty_like(send)
    for c in range(2):
        out[c] = np.fft.irfft(np.fft.rfft(send[c]) * np.fft.rfft(ir[c], n), n)
        out[c] = out[c] - np.mean(out[c])
    if lowcut_hz > 0:
        out = fft_filter_st(out, lambda f: hp_gain(f, lowcut_hz, 2))
    return out


# ---- STFT (circular) for time-varying spectral effects --------------------

def stft_circ(x: np.ndarray) -> np.ndarray:
    n = len(x)
    nf = n // HOP
    idx = (np.arange(nf)[:, None] * HOP + np.arange(NFFT)[None, :]) % n
    return np.fft.rfft(x[idx] * _SQRT_HANN[None, :], axis=1)


def istft_circ(spec: np.ndarray, n: int) -> np.ndarray:
    nf = spec.shape[0]
    frames = np.fft.irfft(spec, NFFT, axis=1) * _SQRT_HANN[None, :]
    out = np.zeros(n + NFFT + HOP)
    for k in range(nf):
        out[k * HOP:k * HOP + NFFT] += frames[k]
    res = out[:n].copy()
    res[:NFFT] += out[n:n + NFFT]
    return res * (2.0 * HOP / NFFT)


def stft_fx_st(x: np.ndarray, mult_fn) -> np.ndarray:
    n = x.shape[-1]
    nf = n // HOP
    out = np.empty_like(x)
    for c in range(2):
        spec = stft_circ(x[c])
        mult = mult_fn(nf, c)
        out[c] = istft_circ(spec * mult, n)
    return out


def phaser_st(x: np.ndarray, fc_fn, u0: np.ndarray, stages: int = 4, mix: float = 0.5,
              right_offset: float = 0.0) -> np.ndarray:
    """Spectral all-pass cascade phaser (dry + phase-rotated wet)."""
    def mult(nf, c):
        u = u0[:nf] + (right_offset if c == 1 else 0.0)
        fc = np.clip(fc_fn(u), 60.0, SR * 0.42)
        w = np.pi * fc / SR
        a = (1.0 - np.tan(w)) / (1.0 + np.tan(w))
        h = (_ZINV[None, :] + a[:, None]) / (1.0 + a[:, None] * _ZINV[None, :])
        if stages > 1:
            h = h ** stages
        return (1.0 - mix) + mix * h
    return stft_fx_st(x, mult)


def wah_st(x: np.ndarray, fc_fn, u0: np.ndarray, width_oct: float = 0.55, wet: float = 0.85,
           right_offset: float = 0.0) -> np.ndarray:
    """Auto-wah: log-gaussian band emphasis whose center sweeps with fc_fn."""
    def mult(nf, c):
        u = u0[:nf] + (right_offset if c == 1 else 0.0)
        fc = fc_fn(u)[:, None]
        f = np.maximum(_FREQS, 1.0)[None, :]
        g = np.exp(-0.5 * (np.log2(f / fc) / width_oct) ** 2)
        return (1.0 - wet) + wet * g
    return stft_fx_st(x, mult)


def sweep_lp_st(x: np.ndarray, fc_fn, u0: np.ndarray, order: int = 3, res: float = 0.3,
                right_offset: float = 0.0) -> np.ndarray:
    """Time-varying resonant low-pass filter."""
    def mult(nf, c):
        u = u0[:nf] + (right_offset if c == 1 else 0.0)
        fc = fc_fn(u)[:, None]
        f = np.maximum(_FREQS, 1.0)[None, :]
        g = 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))
        if res > 0:
            g = g + res * np.exp(-0.5 * (np.log2(f / fc) / 0.15) ** 2)
        return g
    return stft_fx_st(x, mult)


# ===========================================================================
# Instruments (all return mono float arrays at SR)
# ===========================================================================

def kick_soft(rng, vel: float = 0.9, pitch: float = 46.0, sweep: float = 58.0, tau_f: float = 0.032,
              tau_a: float = 0.15, click: float = 0.05, drive: float = 1.5, dur: float = 0.55) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = pitch + sweep * np.exp(-t / tau_f)
    ph = TWO_PI * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / tau_a) * (1.0 - np.exp(-t / 0.0025))
    s = np.tanh(body * drive) / np.tanh(drive)
    thud = noise_band(rng, n, 55.0, 260.0, 2) * np.exp(-t / 0.016) * 0.18
    ck = noise_band(rng, n, 1400.0, 5200.0, 2) * np.exp(-t / 0.0022) * click
    return (s * 0.95 + thud + ck) * vel


def kick_psy(rng, vel: float = 1.0, dur: float = 0.34) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 50.0 + 150.0 * np.exp(-t / 0.016) + 20.0 * np.exp(-t / 0.06)
    ph = TWO_PI * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.105) * (1.0 - np.exp(-t / 0.0012))
    s = np.tanh(body * 2.3) / np.tanh(2.3)
    ck = noise_band(rng, n, 1800.0, 6500.0, 2) * np.exp(-t / 0.0022) * 0.20
    tail = noise_band(rng, n, 70.0, 380.0, 2) * np.exp(-t / 0.018) * 0.12
    return (s + ck + tail) * vel


def hat(rng, open_: bool = False, vel: float = 0.5) -> np.ndarray:
    d = 0.34 if open_ else 0.085
    n = int(d * SR)
    t = np.arange(n) / SR
    nz = noise_band(rng, n, 6500.0, 10800.0, 3)
    met = (np.sin(TWO_PI * 7320.0 * t) + np.sin(TWO_PI * 8410.0 * t + 1.0) +
           np.sin(TWO_PI * 9360.0 * t + 2.0) + np.sin(TWO_PI * 10250.0 * t + 0.5)) * 0.25
    s = nz * (0.82 + 0.22 * met)
    env = (1.0 - np.exp(-t / 0.0012)) * np.exp(-t / (0.085 if open_ else 0.017))
    return s * env * vel * 0.5


def shaker(rng, vel: float = 0.4, bright: float = 1.0) -> np.ndarray:
    n = int(0.15 * SR)
    t = np.arange(n) / SR
    nz = noise_band(rng, n, 3800.0 * bright, 9800.0, 2)
    env = (1.0 - np.exp(-t / 0.014)) * np.exp(-t / 0.034)
    return nz * env * vel * 0.35


def snare_dusty(rng, vel: float = 0.7) -> np.ndarray:
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    nz1 = noise_band(rng, n, 650.0, 5200.0, 2) * np.exp(-t / 0.072)
    nz2 = noise_band(rng, n, 3000.0, 8500.0, 2) * np.exp(-t / 0.03)
    fb = 175.0 + 70.0 * np.exp(-t / 0.018)
    body = np.sin(TWO_PI * np.cumsum(fb) / SR) * np.exp(-t / 0.05)
    return (nz1 * 0.42 + nz2 * 0.18 + body * 0.5) * vel * 0.72


def rim(rng, vel: float = 0.6) -> np.ndarray:
    n = int(0.075 * SR)
    t = np.arange(n) / SR
    s = (np.sin(TWO_PI * 1740.0 * t) * np.exp(-t / 0.008) + 0.55 * np.sin(TWO_PI * 830.0 * t) * np.exp(-t / 0.012) +
         noise_band(rng, n, 1500.0, 6200.0, 2) * np.exp(-t / 0.004) * 0.5)
    return s * vel * 0.5


def clap(rng, vel: float = 0.6) -> np.ndarray:
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    nz = noise_band(rng, n, 850.0, 3700.0, 2)
    env = np.zeros(n)
    for off, g, tau in ((0.0, 0.6, 0.012), (0.011, 0.7, 0.012), (0.023, 0.8, 0.014), (0.036, 1.0, 0.085)):
        tt = t - off
        env += np.where(tt >= 0.0, g * np.exp(-np.maximum(tt, 0.0) / tau), 0.0)
    return nz * env * vel * 0.34


def conga(rng, freq: float = 200.0, vel: float = 0.6, slap: float = 0.5) -> np.ndarray:
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    f = freq * (1.0 + 0.18 * np.exp(-t / 0.018))
    ph = TWO_PI * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.095) + 0.28 * np.sin(1.52 * ph + 0.3) * np.exp(-t / 0.045)
    sl = noise_band(rng, n, 800.0, 3200.0, 2) * np.exp(-t / 0.007) * 0.16 * slap
    return (body * 0.85 + sl) * vel


def tambourine(rng, vel: float = 0.4) -> np.ndarray:
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    nz = noise_band(rng, n, 5000.0, 10600.0, 2)
    jingle = 0.62 + 0.38 * np.sin(TWO_PI * 31.0 * t + 0.8 * np.sin(TWO_PI * 57.0 * t))
    env = (1.0 - np.exp(-t / 0.004)) * np.exp(-t / 0.095)
    return nz * jingle * env * vel * 0.3


def reverse_swell(rng, dur_s: float, notes=(), gain: float = 1.0, lo: float = 350.0, hi: float = 6500.0) -> np.ndarray:
    """Reverse-cymbal style swell that ends on the next downbeat."""
    n = int(dur_s * SR)
    n = max(HOP, int(round(n / HOP)) * HOP)
    t = np.arange(n) / SR
    u = np.arange(n) / n
    nz = noise_band(rng, n, lo, hi, 2)
    amp = u ** 2.6
    tail = int(0.012 * SR)
    amp[-tail:] *= np.linspace(1.0, 0.0, tail) ** 0.5
    s = nz * amp * 0.55
    for m in notes:
        f = midi(m)
        s += np.sin(TWO_PI * f * t * (1.0 + 0.003 * u ** 5) + 0.3) * amp * 0.14
    return s * gain


def riser(rng, dur_s: float, fc0: float = 260.0, fc1: float = 7000.0, shape: float = 2.2,
          tone_midi: float | None = None) -> np.ndarray:
    """Noise riser with rising resonant low-pass, optional pitch-rising saw tone."""
    n = max(HOP, int(round(int(dur_s * SR) / HOP) * HOP))
    nz = rng.standard_normal(n)
    spec = stft_circ(nz)
    nf = spec.shape[0]
    u = np.linspace(0.0, 1.0, nf)
    fc = fc0 * (fc1 / fc0) ** (u ** 1.5)
    f = np.maximum(_FREQS, 1.0)
    g = 1.0 / np.sqrt(1.0 + (f[None, :] / fc[:, None]) ** 6)
    g += 0.4 * np.exp(-0.5 * (np.log2(f[None, :] / fc[:, None]) / 0.15) ** 2)
    y = istft_circ(spec * g, n)
    y /= float(np.max(np.abs(y))) + 1e-9
    t = np.arange(n) / SR
    if tone_midi is not None:
        ff = midi(tone_midi) * (2.0 ** (1.0 * np.linspace(0.0, 1.0, n) ** 2)) * (1.0 + 0.004 * np.sin(TWO_PI * 6.0 * t))
        ph = TWO_PI * np.cumsum(ff) / SR
        saw = sum(np.sin(k * ph) / k for k in range(1, 9))
        y = y * 0.8 + saw * 0.35
    uu = np.arange(n) / n
    env = uu ** shape
    out_n = int(0.03 * SR)
    env[-out_n:] *= np.linspace(1.0, 0.0, out_n) ** 0.5
    in_n = int(0.01 * SR)
    env[:in_n] *= np.linspace(0.0, 1.0, in_n)
    y = y * env
    return y / (float(np.max(np.abs(y))) + 1e-9)


def sub_bass(freq: float, dur_s: float, vel: float = 0.9, prev_freq: float | None = None, glide: float = 0.09,
             attack: float = 0.012, decay: float = 1.0, sustain: float = 0.78, release: float = 0.1,
             harm: float = 0.25, drive: float = 1.15) -> np.ndarray:
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    f = np.full(n, float(freq))
    if prev_freq is not None and prev_freq > 0:
        f = freq * (prev_freq / freq) ** np.exp(-t / glide)
    ph = TWO_PI * np.cumsum(f) / SR
    s = np.sin(ph) + harm * np.sin(2.0 * ph) + 0.07 * np.sin(3.0 * ph)
    s = np.tanh(s * drive) / np.tanh(drive)
    env = smoothstep(t / max(attack, 1e-4)) * (sustain + (1.0 - sustain) * np.exp(-t / max(decay, 1e-3)))
    env *= smoothstep((dur_s - t) / max(release, 1e-3))
    return s * env * vel


def epiano(freq: float, dur_s: float, vel: float = 0.8, bright: float = 1.0) -> np.ndarray:
    """FM Rhodes-style electric piano."""
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    ph = TWO_PI * freq * t
    idx = (0.5 + 1.9 * vel * bright) * np.exp(-t / 0.2) + 0.28 * np.exp(-t / 1.1)
    body = np.sin(ph + idx * np.sin(ph))
    tine = 0.20 * vel * np.exp(-t / 0.022) * np.sin(ph * 7.0 + 0.6 * np.sin(ph * 7.0))
    sub = 0.10 * np.sin(2.0 * ph) * np.exp(-t / 0.5)
    env = (1.0 - np.exp(-t / 0.004)) * (0.16 + 0.84 * np.exp(-t / (0.9 + 0.5 * vel)))
    env *= smoothstep((dur_s - t) / 0.12)
    s = np.tanh((body * 0.85 + tine + sub) * env * vel * 1.1) / 1.1
    return s * 0.62


def organ(freq: float, dur_s: float, vel: float = 0.8, rng=None, drawbars=(0.55, 1.0, 0.0, 0.6, 0.42, 0.28, 0.18),
          perc: float = 0.25, click: float = 0.1, vib: float = 1.0, attack: float = 0.008, release: float = 0.07,
          sustain: float = 0.85) -> np.ndarray:
    """Hammond-style drawbar organ with key click, percussion and rotary warble."""
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    ratios = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
    ph0 = float(rng.uniform(0, TWO_PI)) if rng is not None else 0.0
    ph = TWO_PI * freq * t + 0.045 * vib * np.sin(TWO_PI * 6.1 * t + ph0)
    s = np.zeros(n)
    tot = 0.0
    for a, k in zip(drawbars, ratios):
        if a > 0:
            if freq * k < SR * 0.45:
                s += a * np.sin(k * ph)
            tot += a
    s /= max(tot, 1e-6)
    if perc > 0:
        s += perc * 0.55 * np.exp(-t / 0.07) * np.sin(3.0 * ph)
    if click > 0 and rng is not None:
        s += click * 0.5 * noise_band(rng, n, 1200.0, 5200.0, 2) * np.exp(-t / 0.004)
    env = smoothstep(t / attack) * (sustain + (1.0 - sustain) * np.exp(-t / 1.2)) * smoothstep((dur_s - t) / release)
    return s * env * vel


_VOWELS = {
    "aah": [(720.0, 1.0, 100.0), (1200.0, 0.55, 110.0), (2650.0, 0.30, 160.0), (3400.0, 0.14, 190.0), (4200.0, 0.05, 250.0)],
    "ooh": [(340.0, 1.0, 80.0), (760.0, 0.40, 90.0), (2550.0, 0.15, 150.0), (3300.0, 0.06, 190.0)],
    "oh": [(500.0, 1.0, 90.0), (900.0, 0.50, 100.0), (2600.0, 0.22, 160.0), (3350.0, 0.10, 190.0)],
    "eh": [(560.0, 1.0, 90.0), (1750.0, 0.50, 120.0), (2550.0, 0.30, 160.0), (3450.0, 0.12, 190.0)],
}


def _formant_gain(vowel: str, freqs: np.ndarray, shift: float = 1.0) -> np.ndarray:
    g = np.zeros_like(freqs, dtype=np.float64)
    for ff, aa, bb in _VOWELS[vowel]:
        g += aa * np.exp(-0.5 * ((freqs - ff * shift) / (bb * shift)) ** 2)
    return g


def _voice(freq: float, dur_s: float, vowel: str = "ooh", vel: float = 0.7, rng=None, shift: float = 1.0,
           vib_rate: float = 5.4, vib_cents: float = 22.0, vib_delay: float = 0.22, vib_fade: float = 0.35,
           attack: float = 0.22, release: float = 0.5, breath: float = 0.05, prev_freq: float | None = None,
           glide: float = 0.06, scoop_cents: float = 0.0, harmonics: int = 24, bright: float = 1.0,
           detune_cents: float = 0.0, sustain: float = 1.0, decay: float = 1.6) -> np.ndarray:
    """Formant additive voice: wordless choir singer or vocal-like soul lead."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    f = np.full(n, float(freq))
    if prev_freq is not None and prev_freq > 0.0:
        f = f * (prev_freq / freq) ** np.exp(-t / max(glide, 1e-3))
    elif scoop_cents:
        f = f * 2.0 ** ((scoop_cents / 1200.0) * np.exp(-t / 0.05))
    if detune_cents:
        f = f * 2.0 ** (detune_cents / 1200.0)
    if vib_cents:
        venv = np.clip((t - vib_delay) / max(vib_fade, 1e-3), 0.0, 1.0)
        vph = float(rng.uniform(0.0, TWO_PI)) if rng is not None else 0.0
        f = f * 2.0 ** ((vib_cents * venv * np.sin(TWO_PI * vib_rate * t + vph)) / 1200.0)
    phase = TWO_PI * np.cumsum(f) / SR
    k_max = int(min(harmonics, max(1, SR * 0.42 / freq)))
    ks = np.arange(1, k_max + 1, dtype=np.float64)
    fk = freq * ks
    g = (0.03 + _formant_gain(vowel, fk, shift)) * (1.0 / ks ** 1.12) * bright
    ph0 = rng.uniform(0.0, TWO_PI, k_max) if rng is not None else np.zeros(k_max)
    sig = (np.sin(phase[None, :] * ks[:, None] + ph0[:, None]) * g[:, None]).sum(axis=0)
    sig /= float(np.max(np.abs(sig))) + 1e-9
    if breath > 0.0:
        nz = noise_band(rng, n, 450.0 * shift, 3900.0 * shift, 1)
        sig = sig + nz * breath
    env = smoothstep(t / max(attack, 1e-4))
    if sustain < 1.0:
        env = env * (sustain + (1.0 - sustain) * np.exp(-t / decay))
    env *= smoothstep((dur_s - t) / max(release, 1e-4))
    return sig * env * vel


def choir_note(freq: float, dur_s: float, vowel: str = "ooh", vel: float = 0.6, rng=None, singers: int = 3,
               shift: float = 1.0, attack: float = 0.35, release: float = 0.55, detune: float = 11.0) -> np.ndarray:
    """Section of detuned synthetic singers on one pitch."""
    n = max(16, int(dur_s * SR))
    out = np.zeros(n)
    cents = np.linspace(-detune, detune, singers) + rng.uniform(-3.0, 3.0, singers)
    for c in cents:
        out += _voice(freq, dur_s, vowel=vowel, vel=1.0, rng=rng, shift=shift * (1.0 + rng.uniform(-0.03, 0.03)),
                      vib_rate=rng.uniform(4.7, 5.9), vib_cents=rng.uniform(14.0, 26.0), vib_delay=rng.uniform(0.15, 0.4),
                      vib_fade=rng.uniform(0.3, 0.6), attack=attack, release=release, breath=0.05, harmonics=24,
                      detune_cents=c, bright=0.9)
    return out / singers * vel * 1.55


def soul_lead(freq: float, dur_s: float, vowel: str = "aah", vel: float = 0.8, rng=None, prev_freq: float | None = None,
              attack: float = 0.05, release: float = 0.14, glide: float = 0.055, scoop: bool = True,
              vib_cents: float = 34.0) -> np.ndarray:
    """Breathy, vocal-like soul lead (vibrato, portamento, scoops)."""
    out = _voice(freq, dur_s, vowel=vowel, vel=vel, rng=rng, shift=1.12, vib_rate=5.6, vib_cents=vib_cents,
                 vib_delay=0.16, vib_fade=0.32, attack=attack, release=release, breath=0.07, prev_freq=prev_freq,
                 glide=glide, scoop_cents=(-170.0 if (scoop and prev_freq is None) else 0.0), harmonics=30,
                 bright=1.25, sustain=0.82, decay=1.4)
    return np.tanh(out * 1.4) / 1.4


def mello_flute(freq: float, dur_s: float, vel: float = 0.7, rng=None, warble_cents: float = 8.0) -> np.ndarray:
    """Mellotron-style tape flute: sine + harmonics + breath + pitch warble."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    vph = float(rng.uniform(0.0, TWO_PI)) if rng is not None else 0.0
    f = freq * 2.0 ** ((warble_cents * np.clip(t / 0.3, 0.0, 1.0) * np.sin(TWO_PI * 5.2 * t + vph)) / 1200.0)
    ph = TWO_PI * np.cumsum(f) / SR
    sig = np.sin(ph) + 0.30 * np.sin(2.0 * ph + 0.3) + 0.11 * np.sin(3.0 * ph + 0.7) + 0.05 * np.sin(4.0 * ph + 0.2)
    nz = noise_band(rng, n, 900.0, 4500.0, 1)
    breath = nz * (0.13 + 0.20 * np.exp(-t / 0.045))
    env = (1.0 - np.exp(-t / 0.05)) * (0.72 + 0.28 * np.exp(-t / 0.9)) * smoothstep((dur_s - t) / 0.11)
    return (sig * 0.42 + breath * 0.30) * env * vel


def mello_strings(freq: float, dur_s: float, vel: float = 0.6, rng=None, voices: int = 2, harmonics: int = 10,
                  attack: float = 0.45, release: float = 0.7) -> np.ndarray:
    """Mellotron-style string pad: detuned rolled-off saws with slow vibrato."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    k_max = int(min(harmonics, max(2, 4200.0 / freq)))
    ks = np.arange(1, k_max + 1, dtype=np.float64)
    g = (1.0 / ks ** 1.15) * np.exp(-ks / (k_max * 0.85))
    out = np.zeros(n)
    for _ in range(voices):
        det = float(rng.uniform(-13.0, 13.0))
        vib = float(rng.uniform(4.0, 8.0))
        vr = float(rng.uniform(4.6, 5.6))
        vp = float(rng.uniform(0.0, TWO_PI))
        f = freq * 2.0 ** ((det + vib * np.sin(TWO_PI * vr * t + vp)) / 1200.0)
        ph = TWO_PI * np.cumsum(f) / SR
        ph0 = rng.uniform(0.0, TWO_PI, k_max)
        out += (np.sin(ph[None, :] * ks[:, None] + ph0[:, None]) * g[:, None]).sum(axis=0)
    env = smoothstep(t / attack) * smoothstep((dur_s - t) / release) * (0.75 + 0.25 * np.exp(-t / 2.4))
    return out / voices * env * vel * 0.22


def saw_pad(freq: float, dur_s: float, vel: float = 0.6, rng=None, attack: float = 0.3, release: float = 0.6,
            detune: float = 9.0, harmonics: int = 12, hi_limit: float = 4200.0) -> np.ndarray:
    """Analog-style detuned saw pad (three oscillators, rolled-off partials)."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    k_max = int(min(harmonics, max(2, hi_limit / freq)))
    ks = np.arange(1, k_max + 1, dtype=np.float64)
    g = (1.0 / ks ** 1.25) * np.exp(-ks / (k_max * 0.8))
    out = np.zeros(n)
    for d in (-detune, 0.0, detune):
        drift = 1.0 + 0.0025 * np.sin(TWO_PI * float(rng.uniform(0.2, 0.5)) * t + float(rng.uniform(0, TWO_PI)))
        f = freq * 2.0 ** (d / 1200.0) * drift
        ph = TWO_PI * np.cumsum(f) / SR
        ph0 = rng.uniform(0.0, TWO_PI, k_max)
        out += (np.sin(ph[None, :] * ks[:, None] + ph0[:, None]) * g[:, None]).sum(axis=0)
    env = smoothstep(t / attack) * smoothstep((dur_s - t) / release) * (0.8 + 0.2 * np.exp(-t / 2.5))
    return out / 3.0 * env * vel * 0.24


def bell(freq: float, vel: float = 0.6, rng=None, dur_s: float = 2.6) -> np.ndarray:
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    partials = [(1.0, 1.0, 1.3), (2.0, 0.42, 0.8), (2.76, 0.28, 0.55), (5.40, 0.16, 0.32), (8.93, 0.08, 0.2)]
    s = np.zeros(n)
    tot = 0.0
    for i, (r, a, dec) in enumerate(partials):
        if freq * r > SR * 0.45:
            continue
        ph0 = float(rng.uniform(0, TWO_PI)) if rng is not None else 0.0
        s += a * np.sin(TWO_PI * freq * r * t + ph0 + i) * np.exp(-t * dec)
        tot += a
    s *= (1.0 - np.exp(-t / 0.003)) * smoothstep((dur_s - t) / 0.15)
    return s / max(tot, 1e-6) * vel


def sitar(freq: float, dur_s: float = 1.8, vel: float = 0.7, rng=None, bend_cents: float = 24.0) -> np.ndarray:
    """Additive sitar-like pluck with jawari buzz emphasis and sharp attack bend."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for string_i, (det, gmul, bnd) in enumerate(((0.0, 1.0, bend_cents), (6.0, 0.5, bend_cents * 0.6), (-5.0, 0.35, 0.0))):
        f = freq * 2.0 ** ((det + bnd * np.exp(-t / 0.035)) / 1200.0)
        ph = TWO_PI * np.cumsum(f) / SR
        k_max = int(min(20, max(2, 9000.0 / freq)))
        ks = np.arange(1, k_max + 1, dtype=np.float64)
        fk = freq * ks
        base = 1.0 / np.sqrt(ks)
        jaw = 1.0 + 0.9 * np.exp(-0.5 * ((fk - 2800.0) / 1100.0) ** 2)
        dec = np.exp(-t[None, :] * (0.9 + 0.22 * ks[:, None]))
        ph0 = rng.uniform(0.0, TWO_PI, k_max) if rng is not None else np.zeros(k_max)
        part = (np.sin(ks[:, None] * ph[None, :] + (ph0 + string_i)[:, None]) * (base * jaw)[:, None] * dec).sum(axis=0)
        sig += part * gmul
    sig /= float(np.max(np.abs(sig))) + 1e-9
    click = noise_band(rng, n, 1500.0, 6000.0, 2) * np.exp(-t / 0.004) * 0.16
    sig = sig * (1.0 - np.exp(-t / 0.0025)) + click
    return sig * smoothstep((dur_s - t) / 0.2) * vel * 0.6


def arp_pluck(freq: float, dur_s: float, vel: float = 0.6, rng=None) -> np.ndarray:
    """Soft bubbling FM pluck for gentle arpeggios."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    ph = TWO_PI * freq * t
    idx = 1.4 * np.exp(-t / 0.055) + 0.25
    sig = np.sin(ph + idx * np.sin(ph)) + 0.25 * np.sin(2.0 * ph + 0.5) * np.exp(-t / 0.09)
    env = (1.0 - np.exp(-t / 0.003)) * np.exp(-t / 0.13) * smoothstep((dur_s - t) / 0.03)
    return sig * env * vel * 0.5


def horn_stab(freq: float, dur_s: float, vel: float = 0.6, rng=None) -> np.ndarray:
    """Muffled synthetic brass stab with a tiny pitch fall."""
    n = max(16, int(dur_s * SR))
    t = np.arange(n) / SR
    fall = -55.0 * np.exp(-t / 0.12) + 55.0 * np.exp(-t / 0.12) * (t / dur_s)
    out = np.zeros(n)
    for det in (-7.0, 6.0):
        f = freq * 2.0 ** ((det + fall) / 1200.0)
        ph = TWO_PI * np.cumsum(f) / SR
        k_max = int(min(14, SR * 0.42 / freq))
        ks = np.arange(1, k_max + 1, dtype=np.float64)
        g = (1.0 / ks ** 1.05) * np.exp(-ks / (k_max * 0.7))
        out += (np.sin(ks[:, None] * ph[None, :]) * g[:, None]).sum(axis=0)
    m = 1 << int(np.ceil(np.log2(max(8, 2 * n))))
    fr = np.fft.rfftfreq(m, 1.0 / SR)
    out = np.fft.irfft(np.fft.rfft(out, m) * band_gain(fr, 220.0, 1500.0, 2), m)[:n]
    env = smoothstep(t / 0.03) * np.exp(-t / (0.35 + dur_s * 1.5)) * smoothstep((dur_s - t) / 0.06)
    nz = noise_band(rng, n, 300.0, 1400.0, 1) * np.exp(-t / 0.02) * 0.25
    return (out * 0.45 + nz) * env * vel


def psy_bass(freq: float, dur_s: float, vel: float = 0.9, bright: float = 0.5, octave_pop: bool = False) -> np.ndarray:
    """Rolling psytrance bass note: saturated saw/square body + sub sine, bright attack."""
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    f = freq * (1.0 + (0.5 if octave_pop else 0.0) * smoothstep(t / 0.02)) * (1.0 + 0.05 * np.exp(-t / 0.01))
    ph = TWO_PI * np.cumsum(f) / SR
    k_max = int(min(36, max(4, 5200.0 / freq)))
    saw = np.zeros(n)
    sq = np.zeros(n)
    for k in range(1, k_max + 1):
        saw += np.sin(k * ph) / k
        if k % 2 == 1:
            sq += np.sin(k * ph) / k
    raw = 0.62 * saw + 0.38 * sq * 1.15
    body = np.tanh(raw * 1.6)
    # dark / bright split: dark = low-passed saturated body (circular FFT on zero-padded note)
    m = 1 << int(np.ceil(np.log2(max(8, 2 * n))))
    fr = np.fft.rfftfreq(m, 1.0 / SR)
    dark = np.fft.irfft(np.fft.rfft(body, m) * lp_gain(fr, max(160.0, freq * 2.6), 2), m)[:n]
    high = body - dark
    gate = smoothstep(t / 0.004) * smoothstep((dur_s - t) / 0.016)
    b_env = 0.18 + 0.82 * np.exp(-t / 0.045)
    s = dark * 0.9 + high * bright * b_env + 0.55 * np.sin(ph) * 0.6
    return s * gate * vel * 0.5


def psy_mid(freq: float, dur_s: float, vel: float = 0.5) -> np.ndarray:
    """Mid-bass offbeat stab: filtered saw."""
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    ph = TWO_PI * freq * t
    k_max = int(min(20, max(4, 3600.0 / freq)))
    s = np.zeros(n)
    for k in range(1, k_max + 1):
        s += np.sin(k * ph) / k * np.exp(-k / (k_max * 0.6))
    env = (1.0 - np.exp(-t / 0.004)) * (0.35 + 0.65 * np.exp(-t / 0.07)) * smoothstep((dur_s - t) / 0.02)
    return np.tanh(s * 1.2) * env * vel * 0.4


def acid_pluck(freq: float, dur_s: float, vel: float = 0.6) -> np.ndarray:
    """Bright saw pluck meant to be driven through a sweeping resonant low-pass."""
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    ph = TWO_PI * freq * t
    k_max = int(min(18, max(4, 6500.0 / freq)))
    s = np.zeros(n)
    for k in range(1, k_max + 1):
        s += np.sin(k * ph) / k
    env = (1.0 - np.exp(-t / 0.003)) * np.exp(-t / 0.09) * smoothstep((dur_s - t) / 0.02)
    return s * env * vel * 0.45


def fuzz_bass(freq: float, dur_s: float, vel: float = 0.8, drive: float = 4.0, attack: float = 0.006,
              decay: float = 0.35, sustain: float = 0.75, release: float = 0.05) -> np.ndarray:
    """Gritty gothic fuzz bass."""
    n = max(8, int(dur_s * SR))
    t = np.arange(n) / SR
    ph = TWO_PI * freq * t
    k_max = int(min(30, max(6, 3000.0 / freq)))
    s = np.zeros(n)
    for k in range(1, k_max + 1):
        s += np.sin(k * ph) / k
        s += 0.4 * (np.sin(k * ph) / k if k % 2 == 1 else 0.0)
    s = np.tanh(s * drive) / np.tanh(drive)
    m = 1 << int(np.ceil(np.log2(max(8, 2 * n))))
    fr = np.fft.rfftfreq(m, 1.0 / SR)
    s = np.fft.irfft(np.fft.rfft(s, m) * band_gain(fr, 45.0, 1300.0, 2), m)[:n]
    env = smoothstep(t / attack) * (sustain + (1.0 - sustain) * np.exp(-t / decay)) * smoothstep((dur_s - t) / release)
    return np.tanh(s * 1.3) * env * vel * 0.75


# ===========================================================================
# Circular loop mixer
# ===========================================================================

class Loop:
    def __init__(self, bpm: float, bars: int, seed: int):
        raw = bars * 4.0 * 60.0 / bpm * SR
        self.n = int(round(raw / HOP)) * HOP       # whole multiple of HOP -> exact STFT tiling
        self.dur = self.n / SR
        self.bars = bars
        self.total_beats = bars * 4.0
        self.beat = self.dur / self.total_beats
        self.bar = self.beat * 4.0
        self.bpm = self.total_beats * 60.0 / self.dur
        self.rng = np.random.default_rng(seed)
        self.buses: dict[str, np.ndarray] = {}
        self.u0 = ((np.arange(self.n // HOP) * HOP + NFFT / 2) / SR) / self.beat   # beat position per STFT frame

    def bus(self, name: str) -> np.ndarray:
        if name not in self.buses:
            self.buses[name] = np.zeros((2, self.n))
        return self.buses[name]

    def _add_ring(self, buf: np.ndarray, i0: int, data: np.ndarray, gl: float, gr: float) -> None:
        n = self.n
        m = len(data)
        if m == 0:
            return
        pos = i0 % n
        done = 0
        while done < m:
            k = min(n - pos, m - done)
            seg = data[done:done + k]
            buf[0, pos:pos + k] += seg * gl
            buf[1, pos:pos + k] += seg * gr
            done += k
            pos = (pos + k) % n

    def add(self, bus: str, data: np.ndarray, beat: float, gain: float = 1.0, pan: float = 0.0) -> None:
        buf = self.bus(bus)
        i0 = int(round(beat * self.beat * SR))
        if data.ndim == 1:
            gl = gain * min(1.0, 1.0 - pan)
            gr = gain * min(1.0, 1.0 + pan)
            self._add_ring(buf, i0, data, gl, gr)
        else:
            # stereo data: add both channels (wrap-safe)
            n = self.n
            for c in range(2):
                m = data.shape[1]
                pos = i0 % n
                done = 0
                while done < m:
                    k = min(n - pos, m - done)
                    buf[c, pos:pos + k] += data[c, done:done + k] * gain
                    done += k
                    pos = (pos + k) % n

    def frames_beats(self, right_offset: float = 0.0):
        return lambda nf, c: self.u0[:nf] + (right_offset if c == 1 else 0.0)


def vinyl_crackle(lo: Loop, rng, density: float = 12.0, hiss: float = 0.006, pop_rate: float = 0.35) -> np.ndarray:
    """Circular vinyl crackle + hiss bed."""
    n = lo.n
    out = np.zeros((2, n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    hiss_g = band_gain(f, 600.0, 5200.0, 1) * lp_gain(f, 7000.0, 2)
    for c in range(2):
        y = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * hiss_g, n)
        out[c] += y / (rms(y) + 1e-12) * hiss
    n_events = int(density * lo.dur)
    for _ in range(n_events):
        i = int(rng.integers(0, n))
        amp = float(rng.uniform(0.05, 1.0) ** 1.7) * 0.22
        length = int(rng.integers(3, 36))
        env = np.exp(-np.arange(length) / max(1.0, length * 0.22))
        burst = rng.standard_normal(length) * env * amp
        pan = float(rng.uniform(-0.7, 0.7))
        lo._add_ring(out, i, burst, 1.0 - max(0.0, pan), 1.0 + min(0.0, pan))
    n_pops = int(pop_rate * lo.dur)
    for _ in range(n_pops):
        i = int(rng.integers(0, n))
        ln = int(0.012 * SR)
        tt = np.arange(ln) / SR
        burst = np.sin(TWO_PI * rng.uniform(90.0, 240.0) * tt) * np.exp(-tt / 0.0025) * rng.uniform(0.05, 0.14)
        lo._add_ring(out, i, burst, 0.8, 0.8)
    return out


def bus_rms_report(lo: Loop, buses: dict[str, np.ndarray]) -> None:
    parts = [f"{k}={db(rms(v)):.1f}" for k, v in buses.items()]
    print("    buses(dB rms): " + ", ".join(parts))
    # loop-seam diagnostics: largest sample step across the wrap per bus
    seams = []
    for k, v in buses.items():
        if v.shape[1] != lo.n:
            continue
        step = float(np.max(np.abs(v[:, 0] - v[:, -1])))
        if step > 0.02:
            seams.append(f"{k}={step:.3f}")
    if seams:
        print("    seam steps: " + ", ".join(seams))


def stereo_width(x: np.ndarray, width: float = 1.2) -> np.ndarray:
    """Mid/side width control (width > 1 widens the stereo image)."""
    mid = 0.5 * (x[0] + x[1])
    side = 0.5 * (x[0] - x[1]) * width
    return np.stack([mid + side, mid - side])


def master(mix: np.ndarray, target_rms_db: float = -15.0, ceiling_db: float = -1.2, width: float = 1.0) -> np.ndarray:
    """Master bus: DC removal, optional stereo width, RMS-targeted gain, smooth tanh soft limiter."""
    mix = mix - mix.mean(axis=1, keepdims=True)
    if width != 1.0:
        mix = stereo_width(mix, width)
        mix = mix - mix.mean(axis=1, keepdims=True)
    ceiling = 10.0 ** (ceiling_db / 20.0)
    target = 10.0 ** (target_rms_db / 20.0)
    x = mix * (target / max(rms(mix), 1e-9))
    y = ceiling * np.tanh(x / ceiling)
    for _ in range(6):
        cur = rms(y)
        if abs(db(cur) - target_rms_db) < 0.03:
            break
        x = x * (target / max(cur, 1e-9))
        y = ceiling * np.tanh(x / ceiling)
    peak = float(np.max(np.abs(y)))
    if peak > ceiling:
        y = y * (ceiling / peak)
    return y - y.mean(axis=1, keepdims=True)


# ===========================================================================
# Track 1 - menu_theme "Velvet Dread"  (82 BPM, 16 bars, D minor)
# ===========================================================================

def build_menu(out_dir: Path) -> dict:
    lo = Loop(bpm=82.0, bars=16, seed=8201)
    rng = np.random.default_rng(8202)
    beat, T = lo.beat, lo.total_beats

    Dm9 = dict(bass=38, chord=[50, 57, 60, 64], top=[74, 77, 81])
    Gm9 = dict(bass=31, chord=[55, 58, 62, 65], top=[74, 77, 81])
    Bbmaj7 = dict(bass=34, chord=[58, 62, 65, 69], top=[74, 77, 81])
    A7s9 = dict(bass=33, chord=[57, 61, 64, 67], top=[73, 76, 79])
    prog = [Dm9, Gm9, Bbmaj7, A7s9] * 4

    prev_bass = None
    for bi, ch in enumerate(prog):
        t0 = bi * 4.0
        # --- sub drone
        f_bass = midi(ch["bass"])
        d = sub_bass(f_bass, 4.18 * beat, vel=0.85, prev_freq=prev_bass, glide=0.12, attack=0.1,
                     decay=2.2, sustain=0.72, release=0.42, harm=0.32, drive=1.3)
        lo.add("sub", d, t0, gain=0.24)
        prev_bass = f_bass
        # --- Rhodes comping
        for off, dur, vel in ((0.0, 2.7, 0.62), (1.75, 1.1, 0.30), (2.5, 1.5, 0.5)):
            for j, m in enumerate(ch["chord"]):
                d = epiano(midi(m), dur * beat, vel=vel, bright=0.9)
                lo.add("keys", d, t0 + off + j * 0.014 + float(rng.uniform(-0.004, 0.004)),
                       gain=0.5, pan=-0.32 + 0.21 * j)
        if bi % 4 == 2:
            d = epiano(midi(ch["top"][2]), 1.9 * beat, vel=0.42, bright=1.0)
            lo.add("keys", d, t0 + 3.0 + 0.02, gain=0.5, pan=0.28)
        if bi % 4 == 3:
            d = epiano(midi(ch["top"][1]), 1.6 * beat, vel=0.36, bright=1.0)
            lo.add("keys", d, t0 + 3.25, gain=0.5, pan=-0.22)
        # --- Mellotron strings pad (chord tones one octave up)
        for j, m in enumerate(ch["chord"]):
            d = mello_strings(midi(m + 12), 4.3 * beat, vel=0.5, rng=rng, voices=2, harmonics=10)
            lo.add("pad", d, t0 - 0.05, gain=1.05, pan=-0.5 + 0.33 * j)
        # --- wordless choir from bar 5
        if bi >= 4:
            vowel = "ooh" if bi < 8 else "aah"
            for j, m in enumerate((ch["chord"][1] + 12, ch["chord"][-1] + 12)):
                d = choir_note(midi(m), 4.4 * beat, vowel=vowel, vel=0.5 if bi < 8 else 0.58, rng=rng,
                               attack=0.55, release=0.9)
                lo.add("choir", d, t0 - 0.08, gain=0.34, pan=-0.38 + 0.76 * j)

    # --- flute melody (bars 9-16)
    melody = [
        (31.0, 0.9, 69, 0.42),
        (32.0, 2.0, 65, 0.62), (34.0, 0.5, 64, 0.55), (34.5, 1.5, 62, 0.58),
        (36.0, 1.0, 69, 0.62), (37.0, 0.5, 67, 0.55), (37.5, 0.5, 65, 0.55), (38.0, 2.0, 62, 0.6),
        (40.0, 1.5, 74, 0.66), (41.5, 0.5, 72, 0.58), (42.0, 2.0, 69, 0.62),
        (44.0, 0.5, 67, 0.55), (44.5, 0.5, 65, 0.52), (45.0, 1.0, 64, 0.56), (46.0, 1.0, 61, 0.52), (47.0, 0.9, 64, 0.5),
        (48.0, 1.0, 69, 0.62), (49.0, 1.0, 72, 0.66), (50.0, 1.0, 74, 0.68), (51.0, 1.0, 76, 0.66),
        (52.0, 1.5, 74, 0.66), (53.5, 0.5, 72, 0.58), (54.0, 1.0, 69, 0.6), (55.0, 1.0, 65, 0.56),
        (56.0, 1.0, 67, 0.58), (57.0, 1.0, 69, 0.6), (58.0, 1.5, 72, 0.64), (59.5, 0.5, 69, 0.55),
        (60.0, 0.75, 67, 0.55), (60.75, 0.75, 64, 0.54), (61.5, 1.0, 61, 0.5), (62.5, 1.5, 69, 0.52),
    ]
    for t0, dur, m, vel in melody:
        d = mello_flute(midi(m), (dur + 0.25) * beat, vel=vel, rng=rng)
        lo.add("flute", d, t0, gain=0.62, pan=float(rng.uniform(-0.18, 0.18)))

    # --- sparse echoing bells
    for t0, m, vel in ((9.0, 86, 0.45), (25.0, 81, 0.4), (41.0, 89, 0.42), (57.0, 84, 0.42),
                       (17.0, 77, 0.3), (49.0, 79, 0.32)):
        d = bell(midi(m), vel=vel, rng=rng, dur_s=2.8)
        lo.add("bells", d, t0, gain=0.8, pan=float(rng.uniform(-0.4, 0.4)))

    # --- reverse swells into bars 5, 9 and the loop start
    lo.add("swell", reverse_swell(rng, 1.0 * beat, notes=(57, 64, 69), gain=0.55), 15.0, gain=0.6, pan=-0.2)
    lo.add("swell", reverse_swell(rng, 1.3 * beat, notes=(58, 65, 69, 74), gain=0.7), 30.7, gain=0.72, pan=0.15)
    lo.add("swell", reverse_swell(rng, 1.6 * beat, notes=(57, 61, 67, 72), gain=0.75), 62.4, gain=0.78, pan=-0.1)

    lo.bus("crackle")
    lo.buses["crackle"] = vinyl_crackle(lo, rng, density=16.0, hiss=0.010, pop_rate=0.3)

    # ---- bus effects
    u0 = lo.u0
    keys = lo.buses["keys"]
    keys = wobble_st(keys, lo.dur, rng=rng, cycles_wow=16, pitch_wow=0.0028, cycles_flutter=240, pitch_flutter=0.0005,
                     cycles_drift=3, pitch_drift=0.0015)
    keys = chorus_st(keys, lo.dur, voices=2, base_ms=10.0, depth_ms=3.0, rate_cycles=8, mix=0.45)
    keys = fft_filter_st(keys, lambda f: band_gain(f, 80.0, 5200.0, 2))
    keys = np.tanh(keys * 1.6) / 1.6

    pad = lo.buses["pad"]
    pad = phaser_st(pad, lambda u: 520.0 * 2.0 ** (1.55 * (0.5 + 0.5 * np.sin(TWO_PI * 2.0 * u / T + 0.6))),
                    u0, stages=4, mix=0.55, right_offset=T * 0.125)
    pad = fft_filter_st(pad, lambda f: band_gain(f, 170.0, 3600.0, 2))

    choir = lo.buses["choir"]
    choir = chorus_st(choir, lo.dur, voices=2, base_ms=16.0, depth_ms=5.0, rate_cycles=5, mix=0.4)
    choir = fft_filter_st(choir, lambda f: band_gain(f, 170.0, 4200.0, 2))

    flute = lo.buses["flute"]
    flute = wobble_st(flute, lo.dur, rng=rng, cycles_wow=16, pitch_wow=0.0022, cycles_flutter=240, pitch_flutter=0.0003,
                      cycles_drift=3, pitch_drift=0.0008)
    flute = fft_filter_st(flute, lambda f: band_gain(f, 180.0, 5600.0, 2))

    sub = fft_filter_st(lo.buses["sub"], lambda f: lp_gain(f, 750.0, 2) * hp_gain(f, 28.0, 2))
    bells = fft_filter_st(lo.buses["bells"], lambda f: hp_gain(f, 250.0, 2))
    swell = lo.buses["swell"]
    crackle = lo.buses["crackle"]

    # ---- sends
    rev_in = 0.38 * keys + 0.52 * pad + 0.62 * choir + 0.58 * flute + 0.8 * bells + 0.5 * swell
    dly_in = 0.45 * flute + 0.85 * bells + 0.22 * keys
    dly = delay_st(dly_in, 0.75, beat, feedback=0.55, taps=6, lowpass_hz=3000.0, pingpong=True, tap_gain=0.45)
    rev = reverb_st(rev_in + 0.3 * dly, rng, rt60=3.4, damp=5000.0, predelay_ms=35.0, lowcut_hz=220.0)

    parts = {"keys": 0.95 * keys, "pad": 0.95 * pad, "choir": 0.95 * choir, "flute": 1.1 * flute, "sub": 0.78 * sub,
             "bells": 1.3 * bells, "swell": 1.0 * swell, "dly": 1.7 * dly, "rev": 0.62 * rev, "crackle": 1.0 * crackle}
    bus_rms_report(lo, parts)
    mix = sum(parts.values())
    out = master(mix, target_rms_db=-14.5, ceiling_db=-1.2, width=1.12)
    name = TRACKS["menu"]
    write_wav(Path(out_dir) / f"{name}.wav", out)
    return {"name": name, "bpm": round(lo.bpm, 2), "dur": round(lo.dur, 2), "rms": db(rms(out)), "peak": db(float(np.max(np.abs(out))))}


# ===========================================================================
# Track 2 - shift_loop "Smoke Break Shuffle"  (96 BPM, 16 bars, D minor)
# ===========================================================================

def build_shift(out_dir: Path) -> dict:
    lo = Loop(bpm=96.0, bars=16, seed=9601)
    rng = np.random.default_rng(9602)
    beat, T = lo.beat, lo.total_beats

    Dm9 = dict(bass=38, chord=[50, 57, 60, 64], add=53)
    Gm9 = dict(bass=31, chord=[55, 58, 62, 65], add=57)
    A7s9 = dict(bass=33, chord=[57, 61, 64, 67], add=72)
    Fmaj9 = dict(bass=41, chord=[53, 57, 60, 64], add=67)
    Bbmaj7 = dict(bass=34, chord=[58, 62, 65, 69], add=72)
    prog = [Dm9, Dm9, Gm9, A7s9, Dm9, Fmaj9, Bbmaj7, A7s9,
            Dm9, Dm9, Gm9, A7s9, Dm9, Fmaj9, Gm9, A7s9]

    kick_pat = [[0.0, 2.5], [0.0, 2.5], [0.0, 1.75, 2.5], [0.0, 2.5, 3.0]]
    prev_bass = None

    for bi, ch in enumerate(prog):
        t0 = bi * 4.0
        root = ch["bass"]

        # ---------------- drums / percussion
        for kb in kick_pat[bi % 4]:
            k = kick_soft(rng, vel=0.86 if kb == 0.0 else 0.72, pitch=44.0, sweep=52.0, tau_a=0.17, click=0.04)
            lo.add("kick", k, t0 + kb, gain=0.9)
        for sb in (1.0, 3.0):
            lo.add("snare", rim(rng, vel=0.62), t0 + sb, gain=0.7, pan=0.08)
            lo.add("snare", snare_dusty(rng, vel=0.55), t0 + sb, gain=0.62, pan=-0.04)
        if bi % 2 == 1:
            lo.add("snare", snare_dusty(rng, vel=0.25), t0 + 2.75, gain=0.6, pan=0.12)
            lo.add("snare", rim(rng, vel=0.3), t0 + 3.75, gain=0.6, pan=-0.18)
        # swung 8th hats
        for k in range(8):
            p = k * 0.5 + (0.145 if k % 2 == 1 else 0.0)
            acc = 1.0 if k % 2 == 0 else 0.62
            open_h = (k == 7 and bi % 2 == 1)
            lo.add("hat", hat(rng, open_=open_h, vel=0.5 * acc), t0 + p, gain=0.85, pan=0.22 if k % 2 else -0.18)
        # swung 16th shaker from bar 3
        if bi >= 2:
            for k in range(16):
                p = k * 0.25 + (0.062 if k % 2 == 1 else 0.0)
                g = 0.85 if k % 4 == 2 else (0.5 if k % 4 == 0 else 0.68)
                lo.add("shaker", shaker(rng, vel=0.42), t0 + p, gain=g * 0.8, pan=-0.3)
        # tambourine + congas from bar 5
        if bi >= 4:
            for sb in (1.0, 3.0):
                lo.add("perc", tambourine(rng, vel=0.36), t0 + sb, gain=0.75, pan=0.3)
            if bi % 2 == 0:
                congas = [(1.5, 215.0, 0.42), (2.75, 155.0, 0.5), (3.25, 235.0, 0.36), (3.75, 155.0, 0.32)]
            else:
                congas = [(1.25, 215.0, 0.36), (1.5, 155.0, 0.42), (2.25, 235.0, 0.36), (2.75, 155.0, 0.48), (3.5, 215.0, 0.36)]
            for cb, cf, cv in congas:
                lo.add("perc", conga(rng, freq=cf, vel=cv), t0 + cb, gain=0.8, pan=-0.25 if cf < 180.0 else 0.35)

        # ---------------- round sub bass
        notes = [(0.0, 1.65, root, 0.85), (2.5, 0.78, root, 0.75)]
        if bi % 2 == 0:
            notes.append((3.25, 0.3, root + 12, 0.55))
        else:
            notes.append((3.5, 0.45, root + 7, 0.68))
        prev_note = prev_bass
        for off, dur, m, vel in notes:
            d = sub_bass(midi(m), dur * beat + 0.05, vel=vel, prev_freq=(prev_note if prev_note and prev_note != midi(m) else None),
                         glide=0.07, attack=0.012, decay=0.85, sustain=0.72, release=0.09, harm=0.3, drive=1.35)
            lo.add("sub", d, t0 + off + 0.008, gain=0.24)
            prev_note = midi(m)
        prev_bass = midi(root)

        # ---------------- Rhodes comp (auto-wah applied on the bus)
        hits = [(0.0, 1.9, 0.6), (1.75, 0.8, 0.4), (2.5, 1.5, 0.55)]
        for hi, (off, dur, vel) in enumerate(hits):
            notes = list(ch["chord"]) + ([ch["add"]] if (hi == 2 and bi % 2 == 1) else [])
            for j, m in enumerate(notes):
                d = epiano(midi(m), dur * beat, vel=vel, bright=1.0)
                lo.add("keys", d, t0 + off + j * 0.012 + float(rng.uniform(-0.006, 0.006)), gain=0.55, pan=-0.3 + 0.15 * j)
        if bi >= 4:
            if bi % 4 == 0:
                lo.add("keys", epiano(midi(ch["chord"][2] + 12), 1.4 * beat, vel=0.4, bright=1.1), t0 + 3.25, gain=0.55, pan=0.25)
            if bi % 4 == 2:
                lo.add("keys", epiano(midi(ch["add"]), 1.2 * beat, vel=0.36, bright=1.1), t0 + 3.5, gain=0.55, pan=-0.25)

        # ---------------- soft strings pad
        for j, m in enumerate(ch["chord"]):
            d = mello_strings(midi(m + 12), 4.3 * beat, vel=0.45, rng=rng, voices=2, harmonics=8)
            lo.add("pad", d, t0 - 0.05, gain=0.8, pan=-0.45 + 0.3 * j)

        # ---------------- Hammond organ (bars 5-8 & 13-16) + horn stabs
        if 4 <= bi < 12:
            for j, m in enumerate((ch["chord"][0], ch["chord"][1], ch["chord"][3])):
                d = organ(midi(m), 3.6 * beat, vel=0.42, rng=rng, drawbars=(0.5, 1.0, 0.0, 0.5, 0.35, 0.22, 0.12),
                          perc=0.18, click=0.06, release=0.25, sustain=0.8)
                lo.add("organ", d, t0 + 0.02, gain=0.36, pan=-0.28 + 0.28 * j)
        elif bi >= 12:
            for off, dur, vel in ((1.5, 0.4, 0.55), (2.5, 0.35, 0.5), (3.5, 0.3, 0.42)):
                for j, m in enumerate((ch["chord"][1] + 12, ch["chord"][3] + 12)):
                    d = organ(midi(m), dur * beat + 0.06, vel=vel, rng=rng, perc=0.35, click=0.15, release=0.06, sustain=0.8)
                    lo.add("organ", d, t0 + off, gain=0.4, pan=-0.25 + 0.5 * j)
        if bi in (3, 7, 11, 15):
            t_stab = t0 + (3.5 if bi != 15 else 3.0)
            for j, m in enumerate((ch["chord"][0] + 12, ch["chord"][2] + 12, ch["chord"][3] + 12)):
                d = horn_stab(midi(m), 0.5 * beat, vel=0.55, rng=rng)
                lo.add("horn", d, t_stab, gain=0.6, pan=-0.3 + 0.3 * j)

    # ---------------- breathy soul lead (bars 9-16)
    lead = [
        (32.0, 1.5, 62), (33.5, 0.5, 65), (34.0, 1.0, 67), (35.0, 1.0, 69),
        (36.0, 0.75, 69), (36.75, 0.75, 72), (37.5, 0.9, 69), (38.5, 0.75, 67), (39.25, 0.8, 65),
        (40.0, 2.0, 67), (42.0, 0.75, 70), (42.75, 0.75, 69), (43.5, 0.5, 65),
        (44.0, 1.5, 64), (45.5, 0.75, 61), (46.25, 0.75, 64), (47.0, 1.0, 69),
        (48.0, 1.25, 74), (49.25, 0.5, 72), (49.75, 0.75, 69), (50.5, 0.75, 65), (51.25, 0.75, 67),
        (52.0, 1.75, 69), (53.75, 0.5, 67), (54.25, 0.75, 65), (55.0, 1.0, 62),
        (56.0, 1.5, 67), (57.5, 0.5, 69), (58.0, 0.75, 70), (58.75, 0.75, 74), (59.5, 0.5, 72),
        (60.0, 1.75, 69), (61.75, 0.6, 67), (62.35, 0.75, 64), (63.1, 0.9, 61),
    ]
    prev_m, prev_end = None, -99.0
    for t0, dur, m in lead:
        gap = t0 - prev_end
        prev = midi(prev_m) if (prev_m is not None and gap < 0.35) else None
        scoop = (prev is None and dur >= 1.0 and gap > 0.5)
        d = soul_lead(midi(m), dur * beat, vowel="aah" if dur >= 0.75 else "oh",
                      vel=0.8 if dur >= 0.75 else 0.7, rng=rng, prev_freq=prev, scoop=scoop, release=0.16)
        lo.add("lead", d, t0, gain=0.62, pan=float(rng.uniform(-0.06, 0.06)))
        prev_m, prev_end = m, t0 + dur

    # ---------------- small bell accents, reverse swells, crackle
    for t0, m in ((16.5, 81), (22.5, 84), (30.0, 86), (36.5, 84), (48.5, 86), (56.5, 88)):
        lo.add("bells", bell(midi(m), vel=0.4, rng=rng, dur_s=2.2), t0, gain=0.75, pan=float(rng.uniform(-0.35, 0.35)))
    lo.add("swell", reverse_swell(rng, 1.3 * beat, notes=(57, 64, 69), gain=0.55), 14.7, gain=0.6, pan=-0.15)
    lo.add("swell", reverse_swell(rng, 1.3 * beat, notes=(58, 65, 69, 74), gain=0.7), 30.7, gain=0.72, pan=0.15)
    lo.add("swell", reverse_swell(rng, 1.5 * beat, notes=(57, 61, 67, 72), gain=0.72), 62.5, gain=0.72, pan=-0.1)
    lo.buses["crackle"] = vinyl_crackle(lo, rng, density=9.0, hiss=0.0035, pop_rate=0.2)

    # ---- bus effects
    u0 = lo.u0
    keys = lo.buses["keys"]
    keys = wobble_st(keys, lo.dur, rng=rng, cycles_wow=13, pitch_wow=0.0022, cycles_flutter=188, pitch_flutter=0.0004,
                     cycles_drift=3, pitch_drift=0.0012)
    keys = wah_st(keys, lambda u: 760.0 * 2.0 ** (1.15 * (0.5 + 0.5 * np.sin(TWO_PI * 128.0 * u / T + 0.5))),
                  u0, width_oct=0.6, wet=0.85, right_offset=T / 24.0)
    keys = fft_filter_st(keys, lambda f: band_gain(f, 85.0, 5600.0, 2))
    keys = np.tanh(keys * 1.5) / 1.5

    pad = phaser_st(lo.buses["pad"], lambda u: 520.0 * 2.0 ** (1.5 * (0.5 + 0.5 * np.sin(TWO_PI * 2.0 * u / T + 1.1))),
                    u0, stages=4, mix=0.5, right_offset=T * 0.125)
    pad = fft_filter_st(pad, lambda f: band_gain(f, 180.0, 3600.0, 2))

    org_b = chorus_st(lo.buses["organ"], lo.dur, voices=2, base_ms=3.5, depth_ms=2.2, rate_cycles=120, mix=0.5)
    org_b = fft_filter_st(org_b, lambda f: band_gain(f, 130.0, 5200.0, 2))
    org_b = np.tanh(org_b * 1.4) / 1.4

    lead_b = lo.buses["lead"]
    lead_b = wobble_st(lead_b, lo.dur, rng=rng, cycles_wow=11, pitch_wow=0.0018, cycles_flutter=160, pitch_flutter=0.0003,
                       cycles_drift=2, pitch_drift=0.0008)
    lead_b = chorus_st(lead_b, lo.dur, voices=2, base_ms=9.0, depth_ms=2.5, rate_cycles=16, mix=0.25)
    lead_b = fft_filter_st(lead_b, lambda f: band_gain(f, 190.0, 6200.0, 2))
    lead_b = np.tanh(lead_b * 1.5) / 1.5

    sub_b = fft_filter_st(lo.buses["sub"], lambda f: lp_gain(f, 900.0, 2) * hp_gain(f, 28.0, 2))
    kick_b = lo.buses["kick"]
    snare_b = lo.buses["snare"]
    hat_b = lo.buses["hat"]
    shk_b = lo.buses["shaker"]
    perc_b = lo.buses["perc"]
    horn_b = fft_filter_st(lo.buses["horn"], lambda f: band_gain(f, 160.0, 3400.0, 2))
    bells_b = fft_filter_st(lo.buses["bells"], lambda f: hp_gain(f, 250.0, 2))
    swell_b = lo.buses["swell"]
    crackle_b = lo.buses["crackle"]

    # ---- sends
    rev_in = (0.4 * snare_b + 0.2 * perc_b + 0.18 * horn_b + 0.26 * keys + 0.32 * pad + 0.32 * org_b + 0.4 * lead_b +
              0.55 * bells_b + 0.4 * swell_b)
    dly_in = 0.6 * lead_b + 0.55 * bells_b + 0.1 * keys
    dly = delay_st(dly_in, 0.75, beat, feedback=0.46, taps=5, lowpass_hz=2600.0, pingpong=True, tap_gain=0.42)
    rev = reverb_st(rev_in + 0.25 * dly, rng, rt60=2.2, damp=4400.0, predelay_ms=22.0, lowcut_hz=230.0)

    parts = {"kick": 0.55 * kick_b, "snare": 2.1 * snare_b, "hat": 1.55 * hat_b, "shaker": 1.85 * shk_b, "perc": 0.85 * perc_b,
             "sub": 0.82 * sub_b, "keys": 2.25 * keys, "pad": 0.9 * pad, "organ": 1.6 * org_b, "horn": 1.3 * horn_b,
             "lead": 0.75 * lead_b, "bells": 0.98 * bells_b, "swell": 0.8 * swell_b, "dly": 1.7 * dly, "rev": 0.58 * rev,
             "crackle": 1.0 * crackle_b}
    bus_rms_report(lo, parts)
    mix = sum(parts.values())
    out = master(mix, target_rms_db=-13.8, ceiling_db=-1.2, width=1.2)
    name = TRACKS["shift"]
    write_wav(Path(out_dir) / f"{name}.wav", out)
    return {"name": name, "bpm": round(lo.bpm, 2), "dur": round(lo.dur, 2), "rms": db(rms(out)), "peak": db(float(np.max(np.abs(out))))}


# ===========================================================================
# Track 3 - infinite_loop "Endless Hallucination"  (104 BPM, 16 bars, A minor drone)
# ===========================================================================

def build_infinite(out_dir: Path) -> dict:
    lo = Loop(bpm=104.0, bars=16, seed=10401)
    rng = np.random.default_rng(10402)
    beat, T = lo.beat, lo.total_beats

    Am9 = [57, 60, 64, 67, 71]       # A3 C4 E4 G4 B4
    Fmaj711 = [53, 57, 60, 64, 71]   # F3 A3 C4 E4 B4
    Dm9 = [50, 53, 57, 60, 64]       # D3 F3 A3 C4 E4
    G13 = [55, 60, 62, 65, 69]       # G3 C4 D4 F4 A4
    cycle = [Am9, Am9, Fmaj711, Fmaj711, Dm9, Dm9, G13, G13]
    prog = cycle * 2

    # ---------------- drones (sub A1 + tanpura-like saw drone on A2/E3/A3)
    for bi in range(16):
        t0 = bi * 4.0
        pulse = 0.84 + 0.16 * math.sin(TWO_PI * bi / 8.0 + 0.4)
        d = sub_bass(midi(33), 4.15 * beat, vel=0.8 * pulse, attack=0.14, decay=2.5, sustain=0.8, release=0.3,
                     harm=0.3, drive=1.1)
        lo.add("sub", d, t0, gain=0.24)
    for q in range(4):
        t0 = q * 16.0
        for j, m in enumerate((45, 52, 57)):
            d = saw_pad(midi(m), 16.2 * beat, vel=0.5, rng=rng, attack=1.2, release=1.4, detune=7.0, harmonics=10,
                        hi_limit=2200.0)
            lo.add("drone", d, t0 - 0.1, gain=0.8, pan=-0.3 + 0.3 * j)

    # ---------------- chord pads, arp, sitar, drums, choir per bar
    seq_arp = [0, 2, 1, 3, 2, 4, 3, 1, 0, 2, 4, 3, 1, 2, 0, 1]
    sitar_pats = [
        [(0.0, 69, 0.65), (0.75, 67, 0.5), (1.5, 64, 0.55), (2.5, 60, 0.5), (3.0, 62, 0.5)],
        [(0.5, 72, 0.55), (1.25, 69, 0.5), (2.0, 67, 0.55), (2.75, 64, 0.5), (3.5, 67, 0.4)],
        [(0.0, 76, 0.6), (0.5, 74, 0.5), (1.25, 72, 0.55), (2.25, 69, 0.5), (3.0, 64, 0.45), (3.5, 62, 0.4)],
        [(0.0, 69, 0.6), (1.0, 64, 0.5), (1.75, 67, 0.5), (2.5, 69, 0.55), (3.25, 72, 0.45)],
    ]
    for bi, chord in enumerate(prog):
        t0 = bi * 4.0
        # pad chord (tones one octave up)
        for j, m in enumerate(chord[1:]):
            d = saw_pad(midi(m + 12), 4.3 * beat, vel=0.5, rng=rng, attack=0.42, release=0.6, detune=8.0, harmonics=12,
                        hi_limit=3400.0)
            lo.add("pad", d, t0 - 0.06, gain=0.75, pan=-0.5 + 0.33 * j)
        # sitar pattern (first two bars keep it sparse)
        pat = sitar_pats[bi % 4]
        for off, m, vel in pat:
            if bi < 2 and off not in (0.0, 1.5, 2.5, 3.0):
                continue
            d = sitar(midi(m), 1.9 * beat, vel=vel * (0.82 if bi < 2 else 1.0), rng=rng)
            lo.add("sitar", d, t0 + off, gain=0.62, pan=float(rng.uniform(-0.3, 0.3)))
        # drums / percussion
        if bi >= 2:
            for k in range(16):
                p = k * 0.25 + (0.05 if k % 2 == 1 else 0.0)
                g = 0.85 if k % 4 == 2 else (0.5 if k % 4 == 0 else 0.68)
                lo.add("shaker", shaker(rng, vel=0.42), t0 + p, gain=g * 0.8, pan=-0.28)
            kicks = [0.0, 2.5] if bi % 2 == 0 else [0.0, 1.75, 2.5]
            for kb in kicks:
                k = kick_soft(rng, vel=0.8 if kb == 0.0 else 0.66, pitch=45.0, sweep=50.0, tau_a=0.17, click=0.03)
                lo.add("kick", k, t0 + kb, gain=0.9)
            if bi % 2 == 0:
                con = [(1.5, 235.0, 0.4), (2.75, 155.0, 0.46), (3.25, 235.0, 0.32)]
            else:
                con = [(0.75, 235.0, 0.3), (1.5, 155.0, 0.4), (2.25, 235.0, 0.34), (2.75, 155.0, 0.44), (3.5, 235.0, 0.32)]
            for cb, cf, cv in con:
                lo.add("perc", conga(rng, freq=cf, vel=cv), t0 + cb, gain=0.8, pan=-0.25 if cf < 180.0 else 0.35)
        if bi >= 8:
            for sb in (1.5, 3.5):
                lo.add("perc", tambourine(rng, vel=0.34), t0 + sb, gain=0.75, pan=0.3)
        # choir from bar 5
        if bi >= 4:
            vowel = "ooh" if bi < 8 else "aah"
            for j, m in enumerate((chord[1] + 12, chord[3] + 12)):
                d = choir_note(midi(m), 4.35 * beat, vowel=vowel, vel=0.46 if bi < 8 else 0.54, rng=rng,
                               attack=0.55, release=0.9)
                lo.add("choir", d, t0 - 0.08, gain=0.34, pan=-0.36 + 0.72 * j)

    # ---------------- bubbling arp from bar 3
    step = 0.25
    count = int((T - 8.0) / step)
    for k in range(count):
        if k % 8 in (3, 6):
            continue
        p = 8.0 + k * step
        chord = prog[int(p // 4.0) % 16]
        m = chord[seq_arp[k % len(seq_arp)] % len(chord)] + 12
        vel = 0.6 if k % 4 == 0 else 0.48
        d = arp_pluck(midi(m), 0.3 * beat, vel=vel, rng=rng)
        lo.add("arp", d, p, gain=0.5, pan=float(rng.uniform(-0.25, 0.25)))

    # ---------------- ethereal soul lead (bars 9-16)
    lead = [(33.0, 2.0, 72), (35.0, 1.0, 71), (36.0, 2.5, 69), (38.5, 0.5, 67), (39.0, 1.0, 64),
            (40.0, 1.5, 69), (41.5, 0.5, 72), (42.0, 1.0, 76), (43.0, 1.5, 74), (44.5, 1.0, 72),
            (45.5, 1.0, 69), (46.5, 0.5, 67), (47.0, 1.0, 64),
            (48.0, 2.0, 65), (50.0, 0.5, 67), (50.5, 1.0, 69), (52.0, 2.0, 72), (54.0, 1.0, 69), (55.0, 0.75, 67),
            (56.0, 2.0, 69), (58.0, 0.75, 72), (58.75, 0.75, 74), (59.5, 1.25, 72), (60.75, 1.25, 69),
            (62.0, 1.0, 67), (63.0, 0.9, 64)]
    prev_m, prev_end = None, -99.0
    for t0, dur, m in lead:
        gap = t0 - prev_end
        prev = midi(prev_m) if (prev_m is not None and gap < 0.4) else None
        scoop = (prev is None and dur >= 1.25 and gap > 0.5)
        d = soul_lead(midi(m), dur * beat, vowel="aah" if dur >= 1.5 else "oh", vel=0.62 if dur >= 1.5 else 0.56,
                      rng=rng, prev_freq=prev, scoop=scoop, release=0.2)
        lo.add("lead", d, t0, gain=0.55, pan=float(rng.uniform(-0.08, 0.08)))
        prev_m, prev_end = m, t0 + dur

    # ---------------- chimes, swells, crackle
    for t0, m, vel in ((6.0, 81, 0.4), (14.5, 84, 0.35), (22.0, 86, 0.35), (30.0, 88, 0.35), (34.0, 84, 0.4),
                       (42.0, 86, 0.4), (50.0, 88, 0.35), (57.5, 84, 0.4), (61.5, 81, 0.4)):
        lo.add("bells", bell(midi(m), vel=vel, rng=rng, dur_s=2.8), t0, gain=0.75, pan=float(rng.uniform(-0.4, 0.4)))
    lo.add("swell", reverse_swell(rng, 1.3 * beat, notes=(57, 64, 71), gain=0.55), 14.7, gain=0.6, pan=-0.15)
    lo.add("swell", reverse_swell(rng, 1.4 * beat, notes=(57, 60, 64, 71), gain=0.7), 30.6, gain=0.7, pan=0.15)
    lo.add("swell", reverse_swell(rng, 1.4 * beat, notes=(57, 65, 69, 76), gain=0.65), 46.6, gain=0.66, pan=-0.1)
    lo.add("swell", reverse_swell(rng, 1.5 * beat, notes=(57, 62, 69, 74), gain=0.72), 62.5, gain=0.72, pan=0.1)
    lo.buses["crackle"] = vinyl_crackle(lo, rng, density=10.0, hiss=0.004, pop_rate=0.2)

    # ---------------- bus effects
    u0 = lo.u0
    pad_b = sweep_lp_st(lo.buses["pad"], lambda u: 400.0 * 6.5 ** (0.5 - 0.5 * np.cos(TWO_PI * u / T)), u0, order=2, res=0.35)
    pad_b = phaser_st(pad_b, lambda u: 480.0 * 2.0 ** (1.8 * (0.5 + 0.5 * np.sin(TWO_PI * 2.0 * u / T + 0.6))),
                      u0, stages=4, mix=0.5, right_offset=T * 0.125)
    pad_b = fft_filter_st(pad_b, lambda f: hp_gain(f, 160.0, 2))

    drone_b = phaser_st(lo.buses["drone"], lambda u: 300.0 * 2.0 ** (1.6 * (0.5 + 0.5 * np.sin(TWO_PI * u / T + 1.3))),
                        u0, stages=4, mix=0.5, right_offset=T * 0.2)
    drone_b = fft_filter_st(drone_b, lambda f: band_gain(f, 70.0, 1900.0, 2))

    arp_b = sweep_lp_st(lo.buses["arp"], lambda u: 600.0 * 4.2 ** ((1.0 - np.cos(TWO_PI * u / T)) * 0.5), u0,
                        order=2, res=0.55)
    arp_b = fft_filter_st(arp_b, lambda f: band_gain(f, 150.0, 6500.0, 2))

    sitar_b = wobble_st(lo.buses["sitar"], lo.dur, rng=rng, cycles_wow=10, pitch_wow=0.0015, cycles_flutter=145,
                        pitch_flutter=0.0003, cycles_drift=2, pitch_drift=0.0006)
    sitar_b = fft_filter_st(sitar_b, lambda f: band_gain(f, 150.0, 6000.0, 2))
    sitar_b = np.tanh(sitar_b * 1.2) / 1.2

    choir_b = chorus_st(lo.buses["choir"], lo.dur, voices=2, base_ms=16.0, depth_ms=5.0, rate_cycles=5, mix=0.4)
    choir_b = fft_filter_st(choir_b, lambda f: band_gain(f, 170.0, 4200.0, 2))

    lead_b = wobble_st(lo.buses["lead"], lo.dur, rng=rng, cycles_wow=10, pitch_wow=0.0016, cycles_flutter=145,
                       pitch_flutter=0.0003, cycles_drift=2, pitch_drift=0.0007)
    lead_b = fft_filter_st(lead_b, lambda f: band_gain(f, 190.0, 5800.0, 2))
    lead_b = np.tanh(lead_b * 1.3) / 1.3

    sub_b = fft_filter_st(lo.buses["sub"], lambda f: lp_gain(f, 800.0, 2) * hp_gain(f, 28.0, 2))
    kick_b = lo.buses["kick"]
    shk_b = lo.buses["shaker"]
    perc_b = lo.buses["perc"]
    bells_b = fft_filter_st(lo.buses["bells"], lambda f: hp_gain(f, 250.0, 2))
    swell_b = lo.buses["swell"]
    crackle_b = lo.buses["crackle"]

    # ---------------- sends
    rev_in = (0.35 * pad_b + 0.25 * drone_b + 0.25 * arp_b + 0.42 * sitar_b + 0.5 * choir_b + 0.55 * lead_b +
              0.65 * bells_b + 0.45 * swell_b + 0.2 * perc_b)
    dly_in = 0.55 * sitar_b + 0.55 * bells_b + 0.35 * arp_b + 0.3 * lead_b
    dly = delay_st(dly_in, 0.75, beat, feedback=0.5, taps=6, lowpass_hz=3000.0, pingpong=True, tap_gain=0.42)
    rev = reverb_st(rev_in + 0.28 * dly, rng, rt60=3.3, damp=4600.0, predelay_ms=30.0, lowcut_hz=210.0)

    parts = {"kick": 0.5 * kick_b, "shaker": 2.35 * shk_b, "perc": 0.85 * perc_b, "sub": 0.8 * sub_b,
             "drone": 1.05 * drone_b, "pad": 1.6 * pad_b, "arp": 1.25 * arp_b, "sitar": 1.35 * sitar_b,
             "choir": 0.95 * choir_b, "lead": 0.78 * lead_b, "bells": 0.85 * bells_b, "swell": 0.92 * swell_b,
             "dly": 1.9 * dly, "rev": 0.58 * rev, "crackle": 1.0 * crackle_b}
    bus_rms_report(lo, parts)
    mix = sum(parts.values())
    out = master(mix, target_rms_db=-13.8, ceiling_db=-1.2, width=1.2)
    name = TRACKS["infinite"]
    write_wav(Path(out_dir) / f"{name}.wav", out)
    return {"name": name, "bpm": round(lo.bpm, 2), "dur": round(lo.dur, 2), "rms": db(rms(out)), "peak": db(float(np.max(np.abs(out))))}


# ===========================================================================
# Track 4 - boss_loop "Overtime Ritual"  (132 BPM, 24 bars, progressive psy + dark soul)
# ===========================================================================

def build_boss(out_dir: Path) -> dict:
    lo = Loop(bpm=132.0, bars=24, seed=13201)
    rng = np.random.default_rng(13202)
    beat, T = lo.beat, lo.total_beats      # 96 beats

    Dm = dict(bass=38, chord=[50, 53, 57, 60, 64])       # Dm(add9)
    Bb = dict(bass=34, chord=[58, 62, 65, 69, 72])       # Bbmaj9
    E7s9 = dict(bass=40, chord=[52, 56, 59, 62, 67])     # E7#9
    A7s9 = dict(bass=33, chord=[57, 61, 64, 67, 72])     # A7#9
    cycle = [Dm, Bb, Dm, Bb, E7s9, E7s9, Bb, A7s9]
    prog = cycle * 3

    for bi, ch in enumerate(prog):
        t0 = bi * 4.0
        breakdown = bi in (16, 17)         # bars 17-18
        build = bi in (18, 19)             # bars 19-20
        peak = bi >= 20                    # bars 21-24
        groove = not breakdown

        # ---------------- drums
        if groove:
            kvel = 0.72 if bi == 18 else (0.88 if bi == 19 else 0.98)
            for kb in (0.0, 1.0, 2.0, 3.0):
                lo.add("kick", kick_psy(rng, vel=kvel), t0 + kb, gain=0.9)
            h_gain = 0.75 if bi == 18 else 1.0
            for k in range(16):
                is_off = (k % 4) == 2
                vel = 0.52 if is_off else (0.34 if k % 4 == 0 else 0.3)
                lo.add("hat", hat(rng, open_=False, vel=vel), t0 + k * 0.25, gain=h_gain * 0.85, pan=0.22 if k % 2 else -0.2)
            if bi >= 19:
                for ob in (0.5, 1.5, 2.5, 3.5):
                    lo.add("hat", hat(rng, open_=True, vel=0.55), t0 + ob, gain=0.9, pan=0.12)
            for k in range(16):
                lo.add("shaker", shaker(rng, vel=0.4), t0 + k * 0.25, gain=(0.8 if k % 4 == 2 else 0.55) * h_gain, pan=-0.28)
            if bi < 16 or peak:
                for sb in (1.0, 3.0):
                    lo.add("snare", clap(rng, vel=0.62), t0 + sb, gain=0.7, pan=-0.06)
                    lo.add("snare", snare_dusty(rng, vel=0.5), t0 + sb, gain=0.55, pan=0.06)
                for sb in (1.0, 3.0):
                    lo.add("perc", tambourine(rng, vel=0.34), t0 + sb, gain=0.7, pan=0.3)
            for cb, cf, cv in ((1.5, 235.0, 0.42), (2.75, 155.0, 0.46), (3.25, 235.0, 0.36)):
                if bi % 2 == 1 and cb == 2.75:
                    cb, cf = 2.25, 155.0
                lo.add("perc", conga(rng, freq=cf, vel=cv), t0 + cb, gain=0.8, pan=-0.32 if cf < 180.0 else 0.4)
            if bi == 19:
                # snare roll build across bar 20 (beats 2 -> 4)
                step = 0.125
                n_steps = int(2.0 / step)
                for sk in range(n_steps):
                    frac = sk / max(1, n_steps - 1)
                    lo.add("snare", snare_dusty(rng, vel=0.2 + 0.5 * frac ** 1.4), t0 + 2.0 + sk * step, gain=0.7, pan=0.05 * (sk % 2))

        # ---------------- rolling psytrance bass (gaps on kick slots)
        if groove:
            root = ch["bass"]
            bright = 0.5 if (bi < 16 or peak) else (0.16 if bi == 18 else 0.34)
            bg = 0.9 if (bi < 16 or peak) else 0.8
            for k in range(16):
                if k % 4 == 0:
                    continue
                m = root
                if k == 15 and bi % 2 == 1:
                    m = root + 12
                elif k == 7 and bi % 4 == 3:
                    m = root + 7
                d = psy_bass(midi(m), 0.238 * beat, vel=0.9 if k % 4 == 1 else 0.8, bright=bright)
                lo.add("bass", d, t0 + k * 0.25 + 0.004, gain=bg)
            if (4 <= bi < 8) or bi >= 19:
                mg = 0.8 if bi < 16 else 1.0
                for ob in (0.5, 1.5, 2.5, 3.5):
                    m = root + 12 + (7 if (ob == 3.5 and bi % 2 == 1) else 0)
                    lo.add("midbass", psy_mid(midi(m), 0.27 * beat, vel=0.55), t0 + ob, gain=mg)

        # ---------------- acid arp
        if (4 <= bi < 16) or peak:
            chord = ch["chord"]
            seq = [0, 1, 2, 3, 2, 1, 0, 2, 1, 2, 3, 4, 3, 2, 1, 0]
            ag = 0.75 if bi < 16 else 1.0
            for k in range(16):
                if k % 8 == 3 or k % 8 == 6:
                    continue
                m = chord[seq[k % 16] % len(chord)] + 12
                d = acid_pluck(midi(m), 0.3 * beat, vel=0.62 if k % 4 == 0 else 0.48)
                lo.add("arp", d, t0 + k * 0.25, gain=ag, pan=float(rng.uniform(-0.2, 0.2)))

        # ---------------- phaser pads
        for j, m in enumerate(ch["chord"][1:]):
            d = saw_pad(midi(m + 12), 4.25 * beat, vel=0.45, rng=rng, attack=0.3, release=0.5, detune=8.0,
                        harmonics=10, hi_limit=3200.0)
            lo.add("pad", d, t0 - 0.04, gain=0.7, pan=-0.4 + 0.26 * j)

        # ---------------- wordless choir
        if breakdown:
            vowel, cvel, cg = ("ooh" if bi == 16 else "aah"), 0.74, 0.44
        elif peak:
            vowel, cvel, cg = "aah", 0.56, 0.38
        else:
            vowel, cvel, cg = ("aah" if bi >= 8 else "oh"), 0.44, 0.32
        for j, m in enumerate((ch["chord"][1] + 12, ch["chord"][3] + 12)):
            d = choir_note(midi(m), 4.4 * beat, vowel=vowel, vel=cvel, rng=rng, attack=0.4, release=0.8)
            lo.add("choir", d, t0 - 0.06, gain=cg, pan=-0.4 + 0.8 * j)

        # ---------------- gothic Hammond organ
        if breakdown:
            for j, m in enumerate((ch["chord"][0], ch["chord"][1], ch["chord"][3])):
                d = organ(midi(m), 3.9 * beat, vel=0.6, rng=rng, drawbars=(0.6, 1.0, 0.0, 0.55, 0.45, 0.3, 0.2),
                          perc=0.22, click=0.08, release=0.22, sustain=0.85)
                lo.add("organ", d, t0 + 0.02, gain=0.42, pan=-0.3 + 0.3 * j)
        else:
            hits = ((0.0, 0.55, 0.55), (1.5, 0.45, 0.5), (2.25, 0.5, 0.55), (3.5, 0.32, 0.42))
            if bi == 18:
                hits = ((0.0, 0.55, 0.45), (2.25, 0.5, 0.45))
            og = 0.4 if (peak or bi >= 18) else 0.36
            for off, dur, vel in hits:
                for j, m in enumerate((ch["chord"][0] + 12, ch["chord"][2] + 12)):
                    d = organ(midi(m), dur * beat + 0.05, vel=vel, rng=rng, perc=0.3, click=0.12, release=0.05, sustain=0.8)
                    lo.add("organ", d, t0 + off, gain=og, pan=-0.25 + 0.5 * j)

        # ---------------- gothic fuzz bass riff
        if bi == 16:
            riff = [(0.0, 0.6, 38), (0.75, 0.25, 38), (1.0, 0.5, 41), (1.75, 0.25, 41), (2.0, 0.5, 43),
                    (2.75, 0.25, 45), (3.0, 0.5, 50), (3.5, 0.5, 45)]
        elif bi == 17:
            riff = [(0.0, 0.6, 34), (0.75, 0.25, 34), (1.0, 0.5, 38), (1.75, 0.25, 38), (2.0, 0.5, 41),
                    (2.75, 0.25, 43), (3.0, 0.5, 46), (3.5, 0.5, 41)]
        elif peak:
            r = ch["bass"]
            riff = [(0.0, 1.9, r), (2.0, 1.85, r if bi % 2 == 0 else r + 7)]
        else:
            riff = []
        for off, dur, m in riff:
            d = fuzz_bass(midi(m), dur * beat + 0.04, vel=0.8 if bi < 20 else 0.58)
            lo.add("fuzz", d, t0 + off, gain=0.8)

    # ---------------- soul lead (bars 9-16 and peak bars 21-24)
    lead = [(32.0, 1.5, 74), (33.5, 0.5, 72), (34.0, 1.0, 69), (35.0, 1.0, 72),
            (36.0, 1.75, 74), (37.75, 0.5, 76), (38.25, 0.75, 74), (39.0, 1.0, 72),
            (40.0, 1.5, 70), (41.5, 0.5, 72), (42.0, 1.0, 74), (43.0, 1.0, 77),
            (44.0, 2.0, 76), (46.0, 0.75, 74), (46.75, 1.25, 72),
            (48.0, 1.5, 74), (49.5, 0.5, 72), (50.0, 1.0, 69), (51.0, 0.75, 72), (51.75, 0.75, 74),
            (52.5, 1.5, 76), (54.0, 1.0, 74), (55.0, 1.0, 72),
            (56.0, 1.5, 71), (57.5, 0.5, 74), (58.0, 1.0, 76), (59.0, 0.5, 79), (59.5, 0.5, 74),
            (60.0, 2.0, 76), (62.0, 1.0, 74), (63.0, 0.9, 71),
            (80.0, 1.0, 76), (81.0, 1.0, 74), (82.0, 0.5, 71), (82.5, 0.5, 74), (83.0, 1.0, 76),
            (84.0, 1.5, 79), (85.5, 0.5, 76), (86.0, 1.0, 74), (87.0, 1.0, 71),
            (88.0, 1.5, 70), (89.5, 0.5, 72), (90.0, 1.0, 74), (91.0, 1.0, 77),
            (92.0, 1.0, 76), (93.0, 0.75, 79), (93.75, 0.5, 76), (94.25, 0.75, 73), (95.0, 0.95, 69)]
    prev_m, prev_end = None, -99.0
    for t0, dur, m in lead:
        gap = t0 - prev_end
        prev = midi(prev_m) if (prev_m is not None and gap < 0.3) else None
        scoop = (prev is None and dur >= 1.0 and gap > 0.5)
        d = soul_lead(midi(m), dur * beat, vowel="aah" if dur >= 0.9 else "oh", vel=0.8 if dur >= 0.75 else 0.72,
                      rng=rng, prev_freq=prev, scoop=scoop, release=0.13)
        lo.add("lead", d, t0, gain=0.62, pan=float(rng.uniform(-0.05, 0.05)))
        prev_m, prev_end = m, t0 + dur

    # ---------------- risers, reverse swells, eerie bells
    lo.add("fx", riser(rng, 4.0 * beat, fc0=260.0, fc1=6500.0, shape=2.2), 28.0, gain=0.42, pan=-0.1)
    lo.add("fx", riser(rng, 4.0 * beat, fc0=260.0, fc1=6500.0, shape=2.2), 44.0, gain=0.34, pan=0.1)
    lo.add("fx", riser(rng, 8.0 * beat, fc0=220.0, fc1=7500.0, shape=2.0, tone_midi=50.0), 72.0, gain=0.62, pan=0.0)
    lo.add("fx", riser(rng, 4.0 * beat, fc0=240.0, fc1=7000.0, shape=2.2, tone_midi=50.0), 92.0, gain=0.5, pan=0.0)
    lo.add("swell", reverse_swell(rng, 1.4 * beat, notes=(57, 62, 65), gain=0.6), 14.6, gain=0.6, pan=-0.15)
    lo.add("swell", reverse_swell(rng, 1.5 * beat, notes=(58, 63, 70), gain=0.7), 30.5, gain=0.7, pan=0.15)
    lo.add("swell", reverse_swell(rng, 1.6 * beat, notes=(50, 57, 64, 69), gain=0.8), 62.4, gain=0.8, pan=-0.1)
    lo.add("swell", reverse_swell(rng, 1.5 * beat, notes=(58, 65, 69, 74), gain=0.75), 86.5, gain=0.72, pan=0.12)
    lo.add("swell", reverse_swell(rng, 1.6 * beat, notes=(57, 61, 67, 72), gain=0.8), 94.4, gain=0.78, pan=-0.08)
    for t0, m, vel in ((0.5, 88, 0.38), (12.5, 86, 0.36), (32.5, 88, 0.36), (64.0, 81, 0.42), (66.0, 88, 0.36),
                       (80.5, 88, 0.38), (88.5, 84, 0.36)):
        lo.add("bells", bell(midi(m), vel=vel, rng=rng, dur_s=2.6), t0, gain=0.75, pan=float(rng.uniform(-0.4, 0.4)))

    # ---------------- bus effects
    u0 = lo.u0
    bass_b = fft_filter_st(lo.buses["bass"], lambda f: band_gain(f, 32.0, 2000.0, 2))
    mid_b = np.tanh(fft_filter_st(lo.buses["midbass"], lambda f: band_gain(f, 110.0, 2800.0, 2)) * 1.2) / 1.2

    arp_b = sweep_lp_st(lo.buses["arp"], lambda u: 420.0 * 6.0 ** (0.5 + 0.5 * np.sin(TWO_PI * 3.0 * u / T + 0.4)),
                        u0, order=2, res=0.8)
    arp_b = fft_filter_st(arp_b, lambda f: band_gain(f, 180.0, 7000.0, 2))

    pad_b = phaser_st(lo.buses["pad"], lambda u: 600.0 * 2.0 ** (1.4 * (0.5 + 0.5 * np.sin(TWO_PI * 2.0 * u / T + 0.7))),
                      u0, stages=4, mix=0.5, right_offset=T * 0.125)
    pad_b = fft_filter_st(pad_b, lambda f: band_gain(f, 170.0, 4400.0, 2))

    choir_b = chorus_st(lo.buses["choir"], lo.dur, voices=2, base_ms=15.0, depth_ms=4.5, rate_cycles=12, mix=0.4)
    choir_b = fft_filter_st(choir_b, lambda f: band_gain(f, 170.0, 4500.0, 2))

    org_b = chorus_st(lo.buses["organ"], lo.dur, voices=2, base_ms=3.5, depth_ms=2.3, rate_cycles=204, mix=0.5)
    org_b = fft_filter_st(org_b, lambda f: band_gain(f, 120.0, 5600.0, 2))
    org_b = np.tanh(org_b * 1.5) / 1.5

    lead_b = wobble_st(lo.buses["lead"], lo.dur, rng=rng, cycles_wow=12, pitch_wow=0.0016, cycles_flutter=174,
                       pitch_flutter=0.0003, cycles_drift=2, pitch_drift=0.0007)
    lead_b = chorus_st(lead_b, lo.dur, voices=2, base_ms=9.0, depth_ms=2.5, rate_cycles=24, mix=0.25)
    lead_b = fft_filter_st(lead_b, lambda f: band_gain(f, 190.0, 6400.0, 2))
    lead_b = np.tanh(lead_b * 1.45) / 1.45

    fuzz_b_bus = fft_filter_st(lo.buses["fuzz"], lambda f: band_gain(f, 38.0, 2400.0, 2))
    kick_b = lo.buses["kick"]
    snare_b = lo.buses["snare"]
    hat_b = lo.buses["hat"]
    shk_b = lo.buses["shaker"]
    perc_b = lo.buses["perc"]
    bells_b = fft_filter_st(lo.buses["bells"], lambda f: hp_gain(f, 250.0, 2))
    fx_b = lo.buses["fx"]
    swell_b = lo.buses["swell"]

    # ---------------- sends
    rev_in = (0.35 * snare_b + 0.22 * pad_b + 0.45 * choir_b + 0.42 * lead_b + 0.22 * org_b + 0.6 * bells_b +
              0.3 * fx_b + 0.35 * swell_b + 0.16 * arp_b)
    dly_in = 0.55 * arp_b + 0.5 * lead_b + 0.6 * bells_b
    dly = delay_st(dly_in, 0.75, beat, feedback=0.42, taps=5, lowpass_hz=2800.0, pingpong=True, tap_gain=0.42)
    rev = reverb_st(rev_in + 0.25 * dly, rng, rt60=2.4, damp=4600.0, predelay_ms=24.0, lowcut_hz=230.0)

    parts = {"kick": 0.30 * kick_b, "snare": 1.3 * snare_b, "hat": 1.05 * hat_b, "shaker": 1.4 * shk_b,
             "perc": 0.9 * perc_b, "bass": 0.42 * bass_b, "midbass": 2.9 * mid_b, "arp": 1.15 * arp_b,
             "pad": 1.9 * pad_b, "choir": 0.72 * choir_b, "organ": 1.38 * org_b, "lead": 0.72 * lead_b,
             "fuzz": 0.52 * fuzz_b_bus, "bells": 1.1 * bells_b, "fx": 2.6 * fx_b, "swell": 1.05 * swell_b,
             "dly": 1.5 * dly, "rev": 0.5 * rev}
    bus_rms_report(lo, parts)
    mix = sum(parts.values())
    out = master(mix, target_rms_db=-13.2, ceiling_db=-1.2, width=1.35)
    name = TRACKS["boss"]
    write_wav(Path(out_dir) / f"{name}.wav", out)
    return {"name": name, "bpm": round(lo.bpm, 2), "dur": round(lo.dur, 2), "rms": db(rms(out)), "peak": db(float(np.max(np.abs(out))))}


BUILDERS = {
    "menu": build_menu,
    "shift": build_shift,
    "infinite": build_infinite,
    "boss": build_boss,
}


# ===========================================================================
# CLI
# ===========================================================================

def analyze_wav(path: Path) -> dict:
    with wave.open(str(path), "rb") as w:
        ch = w.getnchannels()
        sr = w.getframerate()
        nf = w.getnframes()
        raw = np.frombuffer(w.readframes(nf), dtype=np.int16).astype(np.float64) / 32768.0
    data = raw.reshape(-1, ch).T
    mono = data.mean(axis=0)
    n = mono.size
    f = np.fft.rfftfreq(n, 1.0 / sr)
    mag = np.abs(np.fft.rfft(mono)) ** 2
    tot = float(np.sum(mag)) + 1e-12
    bands = [(20, 80), (80, 250), (250, 1000), (1000, 4000), (4000, 12000)]
    bd = {f"{a}-{b}": round(100.0 * float(np.sum(mag[(f >= a) & (f < b)])) / tot, 1) for a, b in bands}
    seam = abs(float(mono[0] - mono[-1]))
    steps = np.abs(np.diff(mono))
    centroid = float(np.sum(f * mag) / tot)
    corr = float(np.corrcoef(data[0], data[1])[0, 1]) if ch == 2 else 1.0
    return {"dur": round(n / sr, 2), "rms_db": round(db(float(np.sqrt(np.mean(mono ** 2)))), 1),
            "peak_db": round(db(float(np.max(np.abs(data)))), 1), "bands_pct": bd,
            "centroid_hz": round(centroid), "stereo_corr": round(corr, 2),
            "seam_jump": round(seam, 4), "median_step": round(float(np.median(steps)), 4),
            "p99_step": round(float(np.percentile(steps, 99)), 4)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Synthesize the 0xTREAM 'Velvet Dread' music loops (NumPy only).")
    ap.add_argument("--out", default=str(OUT), help="output directory (default: assets/audio)")
    ap.add_argument("--track", action="append", choices=sorted(TRACKS), help="render only this track (repeatable)")
    ap.add_argument("--analyze", action="store_true", help="print mix statistics after rendering")
    args = ap.parse_args(argv)
    names = args.track or list(TRACKS)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    t_all = time.time()
    for name in names:
        t0 = time.time()
        print(f"Rendering {name} ({TRACKS[name]}) ...")
        info = BUILDERS[name](out_dir)
        print(f"  -> {info['name']}.wav  {info['dur']:.2f}s  {info['bpm']} BPM  "
              f"rms {info['rms']:.1f} dBFS  peak {info['peak']:.1f} dBFS  ({time.time() - t0:.1f}s)")
        if args.analyze:
            st = analyze_wav(out_dir / f"{info['name']}.wav")
            print("     " + str(st))
    print(f"Done in {time.time() - t_all:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
