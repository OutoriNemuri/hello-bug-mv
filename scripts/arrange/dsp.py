"""dsp.py - numpy-only offline DSP toolkit for the HELLO, BUG arrangement engine.

Everything is 48 kHz, float64 numpy, mono (n,) or stereo (n, 2).
No scipy, no external audio libraries, no audio file libraries.

Design notes
------------
* Static biquads are applied by FFT convolution with the (cached) analytic
  impulse response, which is exact for a stable 2-pole section and much faster
  than a per-sample Python loop.
* Time varying filters (filter envelopes) use windowed overlap-add with a
  biquad per block - good enough for musical filter sweeps.
* Compressors / limiters run their envelope detector at a low control rate and
  interpolate the gain curve back to audio rate.
"""
from __future__ import annotations

import math
import wave
from functools import lru_cache

import numpy as np

SR = 48000
TWO_PI = 2.0 * math.pi


# --------------------------------------------------------------------------- #
# basic helpers
# --------------------------------------------------------------------------- #
def sec(t, sr=SR):
    return int(round(float(t) * sr))


def ms(t, sr=SR):
    return int(round(float(t) * 0.001 * sr))


def db_to_lin(db):
    if np.isscalar(db):
        return float(10.0 ** (float(db) / 20.0))
    return 10.0 ** (np.asarray(db, dtype=float) / 20.0)


def lin_to_db(x, floor=1e-9):
    return 20.0 * np.log10(np.maximum(np.abs(np.asarray(x, dtype=float)), floor))


def midi_to_hz(note):
    return 440.0 * 2.0 ** ((np.asarray(note, dtype=float) - 69.0) / 12.0)


def to_mono(x):
    x = np.asarray(x, dtype=float)
    if x.ndim == 2:
        return x.mean(axis=1)
    return x


def to_stereo(x):
    x = np.asarray(x, dtype=float)
    if x.ndim == 2 and x.shape[1] == 2:
        return x
    if x.ndim == 2:
        return np.repeat(x[:, :1], 2, axis=1)
    return np.stack([x, x], axis=1)


def ensure_length(x, n):
    x = np.asarray(x, dtype=float)
    if len(x) >= n:
        return x[:n]
    pad = np.zeros((n - len(x),) + x.shape[1:], dtype=float)
    return np.concatenate([x, pad], axis=0)


def place(dst, src, at, gain=1.0):
    """Mix src into dst at integer sample offset (dB-neutral gain multiply)."""
    at = int(round(at))
    src = np.asarray(src, dtype=float)
    if at < 0:
        src = src[-at:]
        at = 0
    if dst.ndim == 2 and src.ndim == 1:
        src = np.stack([src, src], axis=1)
    if dst.ndim == 1 and src.ndim == 2:
        src = src.mean(axis=1)
    end = min(dst.shape[0], at + src.shape[0])
    if end <= at:
        return dst
    dst[at:end] += gain * src[: end - at]
    return dst


def pan_stereo(x, p=0.0):
    """Stereo balance pan (-1 left .. +1 right). Mono input is duplicated."""
    x = to_stereo(x)
    p = float(np.clip(p, -1.0, 1.0))
    if p >= 0.0:
        gl, gr = math.sqrt(1.0 - p), 1.0
    else:
        gl, gr = 1.0, math.sqrt(1.0 + p)
    out = x.copy()
    out[:, 0] *= gl
    out[:, 1] *= gr
    return out


# --------------------------------------------------------------------------- #
# oscillators (polyBLEP band limited saw / square / pulse)
# --------------------------------------------------------------------------- #
def _phase_inc(freq, n, sr):
    f = np.asarray(freq, dtype=float)
    if f.ndim == 0:
        return np.full(n, float(f) / sr)
    if f.shape[0] != n:
        f = np.interp(np.arange(n), np.linspace(0, n - 1, f.shape[0]), f)
    return f / float(sr)


def _polyblep(t, dt):
    t = np.asarray(t, dtype=float)
    dt = np.asarray(dt, dtype=float)
    out = np.zeros_like(t)
    if dt.ndim == 0:
        dt = np.full_like(t, float(dt))
    m = t < dt
    if np.any(m):
        x = t[m] / np.maximum(dt[m], 1e-12)
        out[m] = x + x - x * x - 1.0
    m2 = t > 1.0 - dt
    if np.any(m2):
        x = (t[m2] - 1.0) / np.maximum(dt[m2], 1e-12)
        out[m2] = x * x + x + x + 1.0
    return out


def osc(shape, freq, n, sr=SR, duty=0.5, phase=0.0):
    """Band-limited-ish oscillator. shape: sine|saw|square|pulse|triangle."""
    n = int(n)
    dt = _phase_inc(freq, n, sr)
    ph = (float(phase) + np.cumsum(dt)) % 1.0
    shape = shape.lower()
    if shape in ("sine", "sin"):
        return np.sin(TWO_PI * ph)
    if shape in ("saw", "sawtooth"):
        return 2.0 * ph - 1.0 - _polyblep(ph, dt)
    if shape in ("square", "sq"):
        y = np.where(ph < 0.5, 1.0, -1.0)
        y = y + _polyblep(ph, dt) - _polyblep((ph + 0.5) % 1.0, dt)
        return y
    if shape in ("pulse", "pl"):
        d = float(np.clip(duty, 0.02, 0.98))
        y = np.where(ph < d, 1.0, -1.0)
        y = y + _polyblep(ph, dt) - _polyblep((ph - d) % 1.0, dt)
        return y
    if shape in ("tri", "triangle"):
        return 4.0 * np.abs(ph - 0.5) - 1.0
    raise ValueError("unknown oscillator shape: %r" % (shape,))


# --------------------------------------------------------------------------- #
# envelopes
# --------------------------------------------------------------------------- #
def adsr(n, a=0.005, d=0.08, s=0.7, r=0.12, sr=SR):
    n = int(n)
    if n <= 0:
        return np.zeros(0)
    an = max(1, sec(a, sr))
    dn = max(1, sec(d, sr))
    rn = max(1, sec(r, sr))
    total = an + dn + rn
    if total > n:
        k = n / float(total)
        an = max(1, int(an * k))
        dn = max(1, int(dn * k))
        rn = max(1, n - an - dn)
        if rn < 1:
            rn = 1
    sn = max(0, n - an - dn - rn)
    env = np.empty(n)
    i = 0
    env[i:i + an] = (np.arange(an) / float(an)) ** 0.6
    i += an
    u = np.arange(dn) / float(dn)
    env[i:i + dn] = s + (1.0 - s) * np.exp(-4.0 * u)
    i += dn
    env[i:i + sn] = s
    i += sn
    u = np.arange(rn) / float(rn)
    env[i:i + rn] = s * (1.0 - u) ** 2
    return env


def exp_env(n, decay=0.1, attack=0.002, sr=SR):
    n = int(n)
    t = np.arange(n) / float(sr)
    return (1.0 - np.exp(-t / max(attack, 1e-5))) * np.exp(-t / max(decay, 1e-5))


def perc_env(n, decay=0.1, attack=0.001, curve=1.0, sr=SR):
    n = int(n)
    t = np.arange(n) / float(sr)
    a = 1.0 - np.exp(-t / max(attack, 1e-5))
    d = np.exp(-(t / max(decay, 1e-5)) ** curve)
    return a * d


# --------------------------------------------------------------------------- #
# noise
# --------------------------------------------------------------------------- #
def noise(n, seed=0):
    rng = np.random.default_rng(int(seed))
    return rng.standard_normal(int(n))


# --------------------------------------------------------------------------- #
# biquad filters
# --------------------------------------------------------------------------- #
def biquad_coeffs(kind, f0, Q=0.70710678, gain_db=0.0, sr=SR):
    kind = kind.lower()
    f0 = float(np.clip(f0, 10.0, sr * 0.49))
    Q = max(float(Q), 0.05)
    w0 = TWO_PI * f0 / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * Q)
    A = 10.0 ** (float(gain_db) / 40.0)

    if kind in ("lp", "lowpass", "low"):
        b0 = (1.0 - cw) * 0.5
        b1 = 1.0 - cw
        b2 = b0
        a0, a1, a2 = 1.0 + alpha, -2.0 * cw, 1.0 - alpha
    elif kind in ("hp", "highpass", "high"):
        b0 = (1.0 + cw) * 0.5
        b1 = -(1.0 + cw)
        b2 = b0
        a0, a1, a2 = 1.0 + alpha, -2.0 * cw, 1.0 - alpha
    elif kind in ("bp", "bandpass", "band"):
        b0, b1, b2 = alpha, 0.0, -alpha
        a0, a1, a2 = 1.0 + alpha, -2.0 * cw, 1.0 - alpha
    elif kind in ("peak", "bell", "eq"):
        b0 = 1.0 + alpha * A
        b1 = -2.0 * cw
        b2 = 1.0 - alpha * A
        a0 = 1.0 + alpha / A
        a1 = -2.0 * cw
        a2 = 1.0 - alpha / A
    elif kind in ("lowshelf", "ls"):
        s = 2.0 * math.sqrt(A) * alpha
        b0 = A * ((A + 1.0) - (A - 1.0) * cw + s)
        b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * cw)
        b2 = A * ((A + 1.0) - (A - 1.0) * cw - s)
        a0 = (A + 1.0) + (A - 1.0) * cw + s
        a1 = -2.0 * ((A - 1.0) + (A + 1.0) * cw)
        a2 = (A + 1.0) + (A - 1.0) * cw - s
    elif kind in ("highshelf", "hs"):
        s = 2.0 * math.sqrt(A) * alpha
        b0 = A * ((A + 1.0) + (A - 1.0) * cw + s)
        b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cw)
        b2 = A * ((A + 1.0) + (A - 1.0) * cw - s)
        a0 = (A + 1.0) - (A - 1.0) * cw + s
        a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cw)
        a2 = (A + 1.0) - (A - 1.0) * cw - s
    else:
        raise ValueError("unknown biquad kind: %r" % (kind,))

    b = (b0 / a0, b1 / a0, b2 / a0)
    a = (1.0, a1 / a0, a2 / a0)
    return b, a


@lru_cache(maxsize=2048)
def _biquad_ir(kind, f0, Q, gain_db, sr):
    b, a = biquad_coeffs(kind, f0, Q, gain_db, sr)
    a1, a2 = a[1], a[2]
    poles = np.roots([1.0, a1, a2])
    r = float(np.max(np.abs(poles))) if poles.size else 0.0
    if not np.isfinite(r) or r <= 1e-8:
        ln = 64
    elif r >= 1.0:
        ln = 32768
    else:
        ln = int(math.ceil(math.log(1e-5) / math.log(r)))
        ln = max(256, min(ln, 32768))
    h = np.zeros(ln, dtype=float)
    h[0] = b[0]
    if ln > 1:
        h[1] = b[1] - a1 * h[0]
    if ln > 2:
        h[2] = b[2] - a1 * h[1] - a2 * h[0]
    for i in range(3, ln):
        h[i] = -a1 * h[i - 1] - a2 * h[i - 2]
    return h


def ola_convolve(x, h, block=1 << 16):
    """Overlap-add convolution with constant memory (for full length songs)."""
    x = np.asarray(x, dtype=float)
    h = np.asarray(h, dtype=float)
    if x.ndim == 2:
        return np.stack([ola_convolve(x[:, c], h, block) for c in range(x.shape[1])], axis=1)
    n, m = len(x), len(h)
    if n == 0:
        return np.zeros(0)
    if m == 0:
        return np.zeros(n)
    nfft = 1 << int(math.ceil(math.log2(block + m - 1)))
    H = np.fft.rfft(h, nfft)
    out = np.zeros(n, dtype=float)
    for start in range(0, n, block):
        seg = x[start:start + block]
        y = np.fft.irfft(np.fft.rfft(seg, nfft) * H, nfft)[: len(seg) + m - 1]
        end = min(n, start + len(y))
        out[start:end] += y[: end - start]
    return out


def fft_convolve(x, h):
    x = np.asarray(x, dtype=float)
    h = np.asarray(h, dtype=float)
    if x.ndim == 2:
        return np.stack([fft_convolve(x[:, c], h) for c in range(x.shape[1])], axis=1)
    n = len(x) + len(h) - 1
    if n <= 0:
        return np.zeros(0)
    if n > (1 << 22):
        return ola_convolve(x, h)
    nfft = 1 << max(1, int(n - 1).bit_length())
    X = np.fft.rfft(x, nfft)
    H = np.fft.rfft(h, nfft)
    return np.fft.irfft(X * H, nfft)[:n]


def biquad(x, kind, f0, Q=0.70710678, gain_db=0.0, sr=SR):
    """Static biquad applied by FFT convolution with its exact impulse response."""
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return x
    h = _biquad_ir(kind.lower(), float(f0), float(Q), float(gain_db), int(sr))
    y = fft_convolve(x, h)
    return y[: len(x)]


def _quant_semitone(f, steps=24):
    f = max(float(f), 10.0)
    q = 2.0 ** (round(math.log2(f) * steps) / steps)
    return float(q)


def biquad_sweep(x, freq, kind="lp", Q=0.70710678, sr=SR, block=1024, gain_db=0.0):
    """Time-varying biquad via windowed overlap-add (for filter envelopes)."""
    x = np.asarray(x, dtype=float)
    if x.ndim == 2:
        return np.stack(
            [biquad_sweep(x[:, c], freq, kind, Q, sr, block, gain_db) for c in range(x.shape[1])],
            axis=1,
        )
    n = len(x)
    if n == 0:
        return x
    f = np.asarray(freq, dtype=float)
    if f.ndim == 0:
        f = np.full(n, float(f))
    elif f.shape[0] != n:
        f = np.interp(np.arange(n), np.linspace(0, n - 1, f.shape[0]), f)
    block = int(block)
    win = 0.5 - 0.5 * np.cos(TWO_PI * np.arange(2 * block) / (2 * block))
    out = np.zeros(n + 2 * block)
    for start in range(0, n, block):
        seg = np.zeros(2 * block)
        m = min(2 * block, n - start)
        seg[:m] = x[start:start + m]
        seg *= win
        fc = _quant_semitone(f[min(start + block, n - 1)])
        h = _biquad_ir(kind.lower(), fc, float(Q), float(gain_db), int(sr))[: 2 * block].copy()
        if len(h) > 64:
            h[-64:] *= np.linspace(1.0, 0.0, 64)
        out[start:start + 2 * block] += fft_convolve(seg, h)[: 2 * block]
    return out[:n]


# --------------------------------------------------------------------------- #
# time based effects
# --------------------------------------------------------------------------- #
def delay(x, time_s, feedback=0.3, mix=0.3, sr=SR, pingpong=False, max_time=None):
    x = to_stereo(x)
    n = len(x)
    d = max(1, sec(time_s, sr))
    max_time = max_time or time_s
    nbuf = n + sec(max_time, sr) * 4
    out = np.zeros((nbuf, 2))
    buf = x.copy()
    # simple feedback comb: y = x + fb * delayed(y)
    y = np.zeros((nbuf, 2))
    y[:n] = x
    for c in range(2):
        src = 0 if (not pingpong) else 1
        dst = 1 if (not pingpong) else 0
        pos = d
        while pos < nbuf:
            end = min(nbuf, pos + n)
            seg = x[: end - pos, src if pingpong else c]
            y[pos:end, c] += feedback * seg
            pos += d
    # cross-feed for ping-pong
    if pingpong:
        for c, other in ((0, 1), (1, 0)):
            pos = 2 * d
            while pos < nbuf:
                end = min(nbuf, pos + n)
                y[pos:end, c] += feedback * feedback * x[: end - pos, other]
                pos += 2 * d
    wet = y[:n] - x
    return x * (1.0 - mix) + (x + wet) * mix


def chorus(x, rate=0.33, depth_ms=2.5, base_ms=14.0, mix=0.4, voices=3, sr=SR):
    x = to_stereo(x)
    n = len(x)
    t = np.arange(n) / float(sr)
    out = x.copy()
    for v in range(voices):
        ph = v / float(voices)
        d_ms = base_ms + depth_ms * np.sin(TWO_PI * rate * t + TWO_PI * ph)
        idx = np.arange(n) - d_ms * sr / 1000.0
        for c in range(2):
            y = np.interp(idx, np.arange(n), x[:, c], left=0.0, right=0.0)
            out[:, c] += (mix / voices) * y
    return out


def make_reverb_ir(dur=1.9, sr=SR, t60_ratio=0.55, predelay=0.018, seed=7, damping=2600.0):
    """Synthetic stereo reverb IR: decorrelated noise with exponential decay,
    progressive high frequency damping and a handful of early reflections."""
    n = sec(dur, sr)
    t = np.arange(n) / float(sr)
    tau = dur * t60_ratio / 6.907755
    env = np.exp(-t / tau)
    rng_l = np.random.default_rng(seed)
    rng_r = np.random.default_rng(seed + 101)
    a = rng_l.standard_normal(n)
    b = rng_r.standard_normal(n)
    common = 0.6 * (a + b) / math.sqrt(2.0)
    left = 0.7 * common + 0.7 * a / math.sqrt(2.0)
    right = 0.7 * common + 0.7 * b / math.sqrt(2.0)
    # progressive damping: high frequencies die faster
    bright_l = left - biquad(left, "lp", damping, 0.707, 0.0, sr)
    bright_r = right - biquad(right, "lp", damping, 0.707, 0.0, sr)
    w = np.exp(-t / (dur * 0.30))
    left = left * (1.0 - w) + bright_l * w * 1.6
    right = right * (1.0 - w) + bright_r * w * 1.6
    left *= env
    right *= env
    # early reflections
    for i, (ts, g) in enumerate(((0.011, 0.55), (0.019, -0.42), (0.027, 0.33), (0.037, -0.25))):
        k = sec(ts, sr)
        if k < n:
            left[k] += g * (1.0 if i % 2 == 0 else 0.8)
            right[k + 37] += g * (0.8 if i % 2 == 0 else 1.0)
    ir = np.stack([left, right], axis=1)
    ir = np.concatenate([np.zeros((sec(predelay, sr), 2)), ir], axis=0)
    peak = np.max(np.abs(ir))
    if peak > 0:
        ir /= peak
    return ir


def convolve_reverb(x, ir):
    x = to_stereo(x)
    ir = to_stereo(ir)
    n = len(x)
    out = np.zeros((n, 2))
    for c in range(2):
        y = fft_convolve(x[:, c], ir[:, c])
        out[:, c] = y[:n]
    return out


# --------------------------------------------------------------------------- #
# saturation / dynamics
# --------------------------------------------------------------------------- #
def soft_clip(x, drive=2.0, mix=1.0, bias=0.0):
    x = np.asarray(x, dtype=float)
    d = max(float(drive), 1e-6)
    y = np.tanh(d * x + bias) / np.tanh(d)
    return x * (1.0 - mix) + y * mix


def hard_clip(x, ceiling_db=-0.1):
    c = db_to_lin(ceiling_db)
    return np.clip(x, -c, c)


def _control_env(x, sr, hop):
    mono = np.max(np.abs(to_stereo(x)), axis=1)
    nb = max(1, len(mono) // hop)
    blocks = mono[: nb * hop].reshape(nb, hop)
    env = blocks.max(axis=1)
    if len(mono) > nb * hop:
        env = np.append(env, np.max(np.abs(mono[nb * hop:])))
    return env


class Compressor:
    """Feed-forward compressor with soft knee, control-rate detector."""

    def __init__(self, threshold_db=-18.0, ratio=2.0, attack=0.01, release=0.15,
                 knee_db=6.0, makeup_db=0.0, sr=SR, hop=32):
        self.threshold_db = float(threshold_db)
        self.ratio = max(float(ratio), 1.0)
        self.attack = float(attack)
        self.release = float(release)
        self.knee_db = float(knee_db)
        self.makeup_db = float(makeup_db)
        self.sr = int(sr)
        self.hop = int(hop)
        self.last_gr_db = 0.0

    def _static_gr(self, level_db):
        over = level_db - self.threshold_db
        k = self.knee_db
        if k <= 0.0:
            return np.maximum(0.0, over * (1.0 - 1.0 / self.ratio))
        lo, hi = -k * 0.5, k * 0.5
        gr_hi = np.maximum(0.0, over) * (1.0 - 1.0 / self.ratio)
        gr_knee = (1.0 - 1.0 / self.ratio) * (over + k * 0.5) ** 2 / (2.0 * k)
        return np.where(over <= lo, 0.0, np.where(over >= hi, gr_hi, np.where(over > lo, gr_knee, 0.0)))

    def gain_curve(self, x, key=None):
        src = x if key is None else key
        env = _control_env(src, self.sr, self.hop)
        level = 20.0 * np.log10(np.maximum(env, 1e-9))
        target = -self._static_gr(level)  # negative dB of gain change
        fs = self.sr / float(self.hop)
        att = math.exp(-1.0 / (max(self.attack, 1e-4) * fs))
        rel = math.exp(-1.0 / (max(self.release, 1e-4) * fs))
        g = np.empty(len(target))
        prev = 0.0
        for i in range(len(target)):
            t = target[i]
            c = att if t < prev else rel
            prev = c * prev + (1.0 - c) * t
            g[i] = prev
        n = len(to_mono(x))
        idx = np.arange(n) / float(self.hop)
        gr_s = np.interp(idx, np.arange(len(g)), g)
        self.last_gr_db = float(np.min(gr_s)) if len(gr_s) else 0.0
        return gr_s  # dB (<= 0)

    def process(self, x, key=None):
        x = np.asarray(x, dtype=float)
        gr = self.gain_curve(x, key)
        gain = 10.0 ** ((gr + self.makeup_db) / 20.0)
        if x.ndim == 2:
            return x * gain[:, None]
        return x * gain


def limiter(x, ceiling_db=-1.0, lookahead_ms=6.0, release_ms=90.0, sr=SR, hop=32):
    x = to_stereo(x)
    n = len(x)
    ceil = db_to_lin(ceiling_db)
    env = _control_env(x, sr, hop)
    env = np.maximum(env, 1e-9)
    target = np.minimum(1.0, ceil / env)
    la = max(1, int(round(lookahead_ms * 0.001 * sr / hop)))
    gl = target.copy()
    for k in range(1, la + 1):
        gl[:-k] = np.minimum(gl[:-k], target[k:])
    fs = sr / float(hop)
    rel = math.exp(-1.0 / (max(release_ms, 1e-4) * 0.001 * fs))
    out_g = np.empty(len(gl))
    cur = 1.0
    for i in range(len(gl)):
        t = gl[i]
        if t < cur:
            cur = t
        else:
            cur = rel * cur + (1.0 - rel) * t
        out_g[i] = cur
    idx = np.arange(n) / float(hop)
    g = np.interp(idx, np.arange(len(out_g)), out_g)
    y = x * g[:, None]
    y = np.clip(y, -ceil, ceil)
    return y, float(np.min(g))


def sidechain_gain(key, depth_db=-3.0, attack=0.005, release=0.12, sr=SR, hop=32):
    """Ducking gain curve that follows the kick (negative depth in dB)."""
    env = _control_env(key, sr, hop)
    peak = float(np.max(env)) or 1.0
    duck = np.clip(env / peak, 0.0, 1.0)
    fs = sr / float(hop)
    att = math.exp(-1.0 / (max(attack, 1e-4) * fs))
    rel = math.exp(-1.0 / (max(release, 1e-4) * fs))
    sm = np.empty(len(duck))
    prev = 0.0
    for i in range(len(duck)):
        c = att if duck[i] > prev else rel
        prev = c * prev + (1.0 - c) * duck[i]
        sm[i] = prev
    n = len(to_mono(key))
    g_db = float(depth_db) * sm
    idx = np.arange(n) / float(hop)
    gdb_s = np.interp(idx, np.arange(len(g_db)), g_db)
    return 10.0 ** (gdb_s / 20.0)


# --------------------------------------------------------------------------- #
# stereo / levels / metering
# --------------------------------------------------------------------------- #
def stereo_width(x, width=1.0, bass_mono_hz=0.0, sr=SR):
    x = to_stereo(x)
    mid = 0.5 * (x[:, 0] + x[:, 1])
    side = 0.5 * (x[:, 0] - x[:, 1])
    if bass_mono_hz > 0:
        # keep the side signal only above the mono-bass crossover
        side = biquad(side, "hp", bass_mono_hz, 0.707, 0.0, sr)
    side *= float(width)
    return np.stack([mid + side, mid - side], axis=1)


def peak(x):
    x = np.asarray(x, dtype=float)
    return float(np.max(np.abs(x))) if x.size else 0.0


def peak_db(x):
    return float(lin_to_db(peak(x), 1e-12))


def rms(x):
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(x))))


def rms_db(x):
    return float(lin_to_db(rms(x), 1e-12))


def crest_db(x):
    return peak_db(x) - rms_db(x)


def normalize_peak(x, target_db=-1.5):
    p = peak(x)
    if p <= 0:
        return np.asarray(x, dtype=float)
    return np.asarray(x, dtype=float) * (db_to_lin(target_db) / p)


def k_weight(x, sr=SR):
    """EBU R128 K-weighting (two biquads)."""
    y = biquad(x, "highshelf", 1681.974450955533, 0.7071752369554196, 3.999843853973347, sr)
    y = biquad(y, "highpass", 38.13547087602444, 0.5003270373238773, 0.0, sr)
    return y


def lufs_integrated(x, sr=SR):
    """Integrated loudness (LUFS) with absolute + relative gating, R128 style."""
    y = k_weight(to_stereo(x), sr)
    n = len(y)
    block = sec(0.4, sr)
    step = max(1, block // 4)
    if n < block:
        return float("-inf")
    powers = []
    for s in range(0, n - block + 1, step):
        seg = y[s:s + block]
        p = float(np.mean(seg[:, 0] ** 2) + np.mean(seg[:, 1] ** 2))
        powers.append(p)
    powers = np.asarray(powers)
    powers = powers[powers > 0]
    if powers.size == 0:
        return float("-inf")
    loud = -0.691 + 10.0 * np.log10(powers + 1e-15)
    keep = powers[loud > -70.0]
    if keep.size == 0:
        return float("-inf")
    rel = -0.691 + 10.0 * np.log10(np.mean(keep)) - 10.0
    keep2 = powers[loud > rel]
    if keep2.size == 0:
        keep2 = keep
    return float(-0.691 + 10.0 * np.log10(np.mean(keep2)))


BANDS = [
    ("sub_20_60", 20.0, 60.0),
    ("bass_60_250", 60.0, 250.0),
    ("lowmid_250_500", 250.0, 500.0),
    ("mid_500_2k", 500.0, 2000.0),
    ("highmid_2k_6k", 2000.0, 6000.0),
    ("high_6k_20k", 6000.0, 20000.0),
]


def band_energies(x, sr=SR, bands=BANDS):
    """Fraction of total spectral energy per band (mono sum, whole file)."""
    m = to_mono(x)
    n = len(m)
    nfft = 1 << max(12, int(n - 1).bit_length())
    spec = np.abs(np.fft.rfft(m, nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    total = float(np.sum(spec[(freqs >= 20) & (freqs <= 20000)])) or 1.0
    out = []
    for name, lo, hi in bands:
        e = float(np.sum(spec[(freqs >= lo) & (freqs < hi)]))
        out.append((name, lo, hi, e / total))
    return out


def spectral_centroid(x, sr=SR):
    m = to_mono(x)
    nfft = 1 << max(12, int(len(m) - 1).bit_length())
    mag = np.abs(np.fft.rfft(m, nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    s = float(np.sum(mag)) or 1.0
    return float(np.sum(freqs * mag) / s)


def spectrogram(x, n_fft=4096, hop=1024, sr=SR):
    m = to_mono(x)
    win = 0.5 - 0.5 * np.cos(TWO_PI * np.arange(n_fft) / n_fft)
    n_frames = max(1, 1 + max(0, len(m) - n_fft) // hop)
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    idx = np.clip(idx, 0, len(m) - 1)
    frames = m[idx] * win
    return np.abs(np.fft.rfft(frames, axis=1))


def write_wav24(path, x, sr=SR):
    """Write 24-bit PCM WAV using only the standard library."""
    x = to_stereo(x)
    x = np.nan_to_num(np.asarray(x, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    x = np.clip(x, -1.0, 1.0)
    i = np.round(x * 8388607.0).astype(np.int32)
    i = np.clip(i, -8388608, 8388607)
    u = i.astype(np.int64) & 0xFFFFFF
    data = np.empty((len(x), 6), dtype=np.uint8)
    data[:, 0] = (u[:, 0] & 0xFF)
    data[:, 1] = ((u[:, 0] >> 8) & 0xFF)
    data[:, 2] = ((u[:, 0] >> 16) & 0xFF)
    data[:, 3] = (u[:, 1] & 0xFF)
    data[:, 4] = ((u[:, 1] >> 8) & 0xFF)
    data[:, 5] = ((u[:, 1] >> 16) & 0xFF)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(int(sr))
        w.writeframes(data.tobytes())
    return str(path)
