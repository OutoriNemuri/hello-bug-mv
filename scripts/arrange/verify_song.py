r"""verify_song.py - independent decode + QA of audio/inst_master.wav.

Loads the 24-bit WAV from disk (no reconstruction from the render session),
re-measures duration, peak, RMS, LUFS, band shares, mono compatibility and the
bar grid, then writes a log-magnitude spectrogram PNG for visual inspection.

Usage:  python verify_song.py [--wav path]
"""
from __future__ import annotations

import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dsp

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SR = 48000
BARS = 128


def load24(path):
    w = wave.open(path, "rb")
    n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
    raw = w.readframes(n)
    w.close()
    assert sw == 3, f"expected 24-bit, got {sw * 8}-bit"
    b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
    v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
    v = np.where(v >= (1 << 23), v - (1 << 24), v).astype(np.float32)
    y = (v / 8388608.0).reshape(-1, ch)
    return y, sr


def main():
    path = os.path.join(ROOT, "audio", "inst_master.wav")
    if "--wav" in sys.argv:
        path = sys.argv[sys.argv.index("--wav") + 1]
    y, sr = load24(path)
    n = len(y)
    print(f"file      : {path}")
    print(f"format    : {sr} Hz, {y.shape[1]} ch, 24-bit, {n} samples")
    print(f"duration  : {n / sr:.6f} s")
    exp = BARS * 4 * 60.0 / 168.0
    print(f"expected  : {exp:.6f} s ({BARS} bars at 168 BPM)")
    print(f"delta     : {(n / sr - exp) * 1000:+.3f} ms")
    print(f"peak      : {dsp.peak_db(y):.2f} dBFS")
    print(f"rms       : {dsp.rms_db(y):.2f} dBFS")
    print(f"crest     : {dsp.crest_db(y):.2f} dB")
    print(f"lufs      : {dsp.lufs_integrated(y):.2f} LUFS")
    print(f"clipped   : {int(np.sum(np.abs(y) >= 0.999))}")
    print(f"dc        : {float(np.mean(y)):+.6f}")
    print(f"centroid  : {dsp.spectral_centroid(y):.0f} Hz")
    print("bands     :")
    for name, lo, hi, f in dsp.band_energies(y):
        print(f"  {name:14s} {lo:5.0f}-{hi:5.0f} Hz  {f * 100:5.1f} %")
    L, R = y[:, 0], y[:, 1]
    corr = float(np.corrcoef(L, R)[0, 1])
    mid = (L + R) * 0.5
    side = (L - R) * 0.5
    print(f"L/R corr  : {corr:.4f}")
    print(f"side/mid  : {dsp.rms_db(side) - dsp.rms_db(mid):+.1f} dB")

    # grid: the file must be exactly 128 bars of the integer tick clock
    print(f"one bar   : {15000 * 32 / 7:.3f} samples (32 ticks x 15000/7)")
    print(f"exact grid: {n == 8777143} (8777143 = 128 x 10/7 s = 182.857143 s)")
    print(f"183.000 s : {n == 8784000} (8784000 would be 128 bars + 1.14 bar)")

    # spectrogram
    db = dsp.spectrogram(y, n_fft=4096, hop=1024)
    png = os.path.join(ROOT, "audio", "inst_master_spectrum.png")
    try:
        from PIL import Image
        img = np.clip((db + 84.0) / 84.0, 0.0, 1.0)
        rgb = np.stack([np.clip(img * 2.4, 0, 1),
                        np.clip(img * 1.5 - 0.25, 0, 1),
                        np.clip(img * 0.55 + 0.05 * (1 - img), 0, 1)], axis=-1)
        rgb = (rgb ** 0.85 * 255).astype(np.uint8)[::-1]
        im = Image.fromarray(rgb).resize((1400, 420), Image.BILINEAR)
        im.save(png)
        print(f"spectrum  : {png}")
    except Exception as e:  # pragma: no cover
        print(f"spectrum failed: {e}")


if __name__ == "__main__":
    main()
