"""instruments.py - synthetic instruments for the HELLO, BUG arrangement.

All instruments return mono float64 numpy arrays (except pad, which is stereo).
Nothing here uses samples: every sound is generated from oscillators, noise,
Karplus-Strong strings and FM.
"""
from __future__ import annotations

import math

import numpy as np

import dsp
from dsp import TWO_PI, SR


def _norm(x, peak=1.0):
    p = float(np.max(np.abs(x))) if len(x) else 0.0
    if p <= 1e-9:
        return np.asarray(x, dtype=float)
    return np.asarray(x, dtype=float) * (peak / p)


# --------------------------------------------------------------------------- #
# drums
# --------------------------------------------------------------------------- #
def kick(dur=0.55, f_start=62.0, f_end=44.0, punch=1.0, sr=SR, seed=11):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    f = f_end + (f_start - f_end) * np.exp(-t / 0.030)
    ph = TWO_PI * np.cumsum(f) / sr
    body = np.sin(ph)
    amp = np.exp(-t / 0.105) * (1.0 - np.exp(-t / 0.0012))
    body = body * amp
    body = np.tanh(1.7 * punch * body) * 0.92
    # beater click: short high passed noise + tiny 1.6 kHz ping
    click = dsp.noise(n, seed) * np.exp(-t / 0.0035)
    click = dsp.biquad(click, "hp", 2200.0, 0.7, 0.0, sr) * 0.22
    ping = np.sin(TWO_PI * 1500.0 * t) * np.exp(-t / 0.006) * 0.10
    # 140 Hz knock: gives the kick a readable punch on small speakers
    knock = np.sin(TWO_PI * 142.0 * t) * np.exp(-t / 0.028) * (1.0 - np.exp(-t / 0.001)) * 0.22
    x = body + click + ping + knock
    # gentle sub reinforcement one octave down
    sub = np.sin(ph * 0.5) * np.exp(-t / 0.16) * (1.0 - np.exp(-t / 0.004)) * 0.12
    x = x + sub
    x = np.tanh(1.15 * x)
    x = dsp.biquad(x, "hp", 30.0, 0.707, 0.0, sr)
    return _norm(x)


def snare(dur=0.38, sr=SR, seed=3, tone=195.0):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    nz = dsp.noise(n, seed)
    nz = dsp.biquad(nz, "bp", 2100.0, 0.75, 0.0, sr)
    nz = nz * np.exp(-t / 0.085)
    f = 155.0 + 95.0 * np.exp(-t / 0.020)
    body = np.sin(TWO_PI * np.cumsum(f) / sr) * np.exp(-t / 0.062)
    body = body + 0.35 * np.sin(TWO_PI * np.cumsum(f * 1.63) / sr) * np.exp(-t / 0.045)
    x = 0.95 * nz + 0.55 * body
    x = dsp.biquad(x, "hp", 170.0, 0.7, 0.0, sr)
    # very short synthetic room
    ir = dsp.noise(dsp.sec(0.09, sr), seed + 7) * np.exp(-np.arange(dsp.sec(0.09, sr)) / (0.02 * sr))
    room = dsp.fft_convolve(x, ir)[:n] * 0.30
    x = x + room
    return _norm(x)


def hat(dur=0.07, sr=SR, seed=5, open_=False):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    nz = dsp.noise(n, seed)
    nz = dsp.biquad(nz, "hp", 7200.0, 0.8, 0.0, sr)
    # metallic character: ring modulated noise
    ring = np.sin(TWO_PI * 6100.0 * t) * 0.5 + 0.5
    nz = nz * (0.6 + 0.4 * ring)
    decay = 0.16 if open_ else 0.030
    x = nz * np.exp(-t / decay) * (1.0 - np.exp(-t / 0.0006))
    return _norm(x)


def crash(dur=1.9, sr=SR, seed=9):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    nz = dsp.noise(n, seed)
    nz = dsp.biquad(nz, "hp", 3600.0, 0.7, 0.0, sr)
    nz = dsp.biquad(nz, "lp", 13000.0, 0.7, 0.0, sr)
    metal = np.zeros(n)
    for f, g in ((3290.0, 0.5), (4470.0, 0.4), (5810.0, 0.35), (7360.0, 0.3), (9030.0, 0.22)):
        metal += g * np.sin(TWO_PI * f * t + (f * 0.13) % 1.0)
    metal = dsp.biquad(metal, "hp", 3000.0, 0.7, 0.0, sr)
    env = np.exp(-t / 0.55) * (1.0 - np.exp(-t / 0.002))
    metal_env = np.exp(-t / 0.16)
    x = nz * env + 0.28 * metal * metal_env
    x = dsp.biquad(x, "lp", 15000.0, 0.7, 0.0, sr)
    return _norm(x)


# --------------------------------------------------------------------------- #
# bass
# --------------------------------------------------------------------------- #
def bass(freq, dur=0.30, sr=SR, bright=1.0, sub_gain=0.65, drive=1.5):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    saw = dsp.osc("saw", freq, n, sr)
    saw2 = dsp.osc("saw", freq * 1.004, n, sr, phase=0.37)
    saw = 0.6 * saw + 0.4 * saw2
    # filter envelope: bright pluck -> dark body
    f_env = 160.0 + 2600.0 * bright * np.exp(-t / 0.085)
    filt = dsp.biquad_sweep(saw, f_env, "lp", 1.15, sr, block=512)
    filt = np.tanh(1.6 * drive * filt)
    # sub layer sits on the fundamental (an octave below is wasted energy at
    # these pitches) plus a little second harmonic for small speakers
    sub = np.sin(TWO_PI * freq * t) * 0.9 + np.sin(TWO_PI * freq * 2.0 * t) * 0.22
    x = 0.62 * filt + sub_gain * sub
    env = dsp.adsr(n, 0.004, 0.10, 0.72, 0.06, sr)
    x = x * env
    x = np.tanh(1.25 * x)
    return _norm(x)


# --------------------------------------------------------------------------- #
# guitar (Karplus-Strong + waveshaping + cab EQ)
# --------------------------------------------------------------------------- #
def karplus_string(freq, dur, sr=SR, seed=0, t60=0.45, bright=0.55, pick=0.18):
    """Vectorised Karplus-Strong: one delay period per numpy block."""
    n = dsp.sec(dur, sr)
    N = max(4, int(round(sr / float(freq))))
    rng = np.random.default_rng(int(seed))
    exc = rng.uniform(-1.0, 1.0, N)
    # pick-position comb + brightness lowpass on the excitation
    k = max(1, int(pick * N))
    exc = exc - 0.6 * np.roll(exc, k)
    b = 0.35 + 0.6 * bright
    exc = dsp.biquad(exc, "lp", 1200.0 + 6000.0 * bright, 0.7, 0.0, sr)
    exc = _norm(exc, 0.9)
    # per-period damping for the requested t60
    damp = math.exp(math.log(0.001) / max(1.0, t60 * float(freq)))
    buf = exc.copy()
    out = np.zeros(n + N)
    pos = 0
    while pos < n:
        m = min(N, n - pos)
        out[pos:pos + m] = buf[:m]
        # one-pole averaging lowpass, then damping, evaluated once per period
        buf = 0.5 * (buf + np.roll(buf, -1))
        buf *= damp
        pos += N
    return out[:n]


def power_chord(root_hz, dur=0.22, sr=SR, seed=0, t60=0.40, drive=4.5, bright=0.6):
    n = dsp.sec(dur + 0.10, sr)
    x = np.zeros(n)
    voicings = ((1.0, 1.0), (2.0 ** (7.0 / 12.0), 0.72), (2.0, 0.55))
    for i, (ratio, gain) in enumerate(voicings):
        s = karplus_string(root_hz * ratio, dur + 0.10, sr, seed=seed + i * 13,
                           t60=t60 * (1.0 - 0.08 * i), bright=bright)
        x += gain * _norm(s, 1.0)
    x = _norm(x, 0.9)
    # amp-style waveshaping
    x = np.tanh(drive * x) * 0.85
    # cabinet: tight low end, mid scoop, presence lift
    x = dsp.biquad(x, "hp", 88.0, 0.7, 0.0, sr)
    x = dsp.biquad(x, "lp", 5200.0, 0.75, 0.0, sr)
    x = dsp.biquad(x, "peak", 750.0, 1.1, -4.0, sr)
    x = dsp.biquad(x, "peak", 2400.0, 1.0, 3.0, sr)
    x = dsp.biquad(x, "peak", 120.0, 1.0, 2.0, sr)
    env = dsp.adsr(n, 0.0015, 0.02, 0.55, 0.05, sr)
    x = x * env
    return _norm(x)


# --------------------------------------------------------------------------- #
# FM electric piano (DX7 Rhodes-ish, 2 operators + tine)
# --------------------------------------------------------------------------- #
def epiano(freq, dur=1.2, sr=SR, vel=0.8, tine=0.55, bright=1.0):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    ph = TWO_PI * freq * t
    # body: 1:1 FM, index decays quickly -> bell attack then mellow body
    idx = (0.6 + 1.9 * vel) * np.exp(-t / 0.30) + 0.12
    car = np.sin(ph + idx * np.sin(ph))
    # tine: high ratio operator, very fast decay
    tine_idx = (1.5 + 3.5 * tine * bright) * np.exp(-t / 0.018)
    tine_sig = np.sin(ph * 14.0 + tine_idx * np.sin(ph * 14.0)) * np.exp(-t / 0.035)
    # slight detune second voice for width
    det = np.sin(ph * 1.0021 + 0.8 * idx * np.sin(ph * 1.0021 + 0.5))
    body_env = (1.0 - np.exp(-t / 0.0018)) * (0.65 * np.exp(-t / 1.4) + 0.35 * np.exp(-t / 0.35))
    rel = np.ones(n)
    rn = min(n, dsp.sec(0.12, sr))
    if rn > 1:
        rel[-rn:] = np.linspace(1.0, 0.0, rn) ** 2
    x = (0.62 * car + 0.22 * det) * body_env + 0.30 * tine_sig * vel
    x = x * rel
    # Rhodes bark / pickup colour
    x = np.tanh(1.3 * x)
    x = dsp.biquad(x, "hp", 55.0, 0.7, 0.0, sr)
    x = dsp.biquad(x, "peak", 2600.0, 0.9, 2.0, sr)
    return _norm(x, 0.9)


# --------------------------------------------------------------------------- #
# pad / strings
# --------------------------------------------------------------------------- #
def pad(freqs, dur=1.4, sr=SR, attack=0.35, release=0.7, bright=0.45, width=0.8, detune_cents=9.0):
    """Detuned saw ensemble with slow attack, lowpass and chorus. Stereo out."""
    n = dsp.sec(dur + release, sr)
    t = np.arange(n) / float(sr)
    voices = []
    for i, f in enumerate(freqs):
        for v, cents in enumerate((-detune_cents, 0.0, detune_cents)):
            fv = float(f) * 2.0 ** (cents / 1200.0)
            s = dsp.osc("saw", fv, n, sr, phase=(0.13 * i + 0.31 * v) % 1.0)
            voices.append(s)
    x = np.mean(voices, axis=0)
    cutoff = 900.0 + 2600.0 * bright
    x = dsp.biquad(x, "lp", cutoff, 0.85, 0.0, sr)
    x = dsp.biquad(x, "hp", 120.0, 0.7, 0.0, sr)
    env = dsp.adsr(n, attack, 0.4, 0.85, release, sr)
    x = x * env
    st = dsp.to_stereo(x)
    # slow LFO detune/pan shimmer
    lfo = np.sin(TWO_PI * 0.23 * t)
    st[:, 0] *= 1.0 + 0.06 * lfo
    st[:, 1] *= 1.0 - 0.06 * lfo
    st = dsp.chorus(st, rate=0.19, depth_ms=3.0, base_ms=17.0, mix=0.35, voices=3, sr=sr)
    return dsp.stereo_width(st, width)


# --------------------------------------------------------------------------- #
# 8-bit pulse lead
# --------------------------------------------------------------------------- #
def pulse_lead(freq, dur=0.25, sr=SR, duty=0.25, vib=10.0, bright=0.7, glide_from=None):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    f = np.full(n, float(freq))
    if glide_from is not None:
        f = float(glide_from) * (float(freq) / float(glide_from)) ** np.minimum(1.0, t / 0.03)
    vib_env = np.clip((t - 0.12) / 0.15, 0.0, 1.0)
    f = f * 2.0 ** (vib * vib_env * np.sin(TWO_PI * 5.6 * t) / 1200.0)
    x = dsp.osc("pulse", f, n, sr, duty=duty)
    x = dsp.biquad(x, "lp", 2500.0 + 6000.0 * bright, 0.8, 0.0, sr)
    x = x * dsp.adsr(n, 0.003, 0.06, 0.75, 0.05, sr)
    # light bitcrush for 8-bit character
    q = 5
    x = np.round(x * (2 ** q)) / (2 ** q)
    return _norm(x, 0.85)


# --------------------------------------------------------------------------- #
# fx
# --------------------------------------------------------------------------- #
def riser(dur=2.0, sr=SR, seed=21, f_from=300.0, f_to=9000.0):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    nz = dsp.noise(n, seed)
    fc = f_from * (f_to / f_from) ** (t / dur)
    x = dsp.biquad_sweep(nz, fc, "bp", 2.2, sr, block=1024)
    env = (t / dur) ** 2.2
    x = x * env
    return _norm(x, 0.8)


def sub_drop(freq=55.0, dur=1.2, sr=SR):
    n = dsp.sec(dur, sr)
    t = np.arange(n) / float(sr)
    f = freq * (1.0 + 2.6 * np.exp(-t / 0.12))
    x = np.sin(TWO_PI * np.cumsum(f) / sr)
    x = x * np.exp(-t / 0.45) * (1.0 - np.exp(-t / 0.005))
    return _norm(x)
