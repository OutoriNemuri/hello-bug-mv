r"""master_mix.py - final mix: instrumental bus + VOCALOID vocal -> master.

Signal flow
    inst  (48k) -------------------------------\
                                                +--> duck (vocal key) --> master chain --> limiter --> final
    vocal (44.1k -> 48k) -> de-ess -> EQ -> comp /--> reverb send

Usage:  python master_mix.py --inst audio/inst_master.wav --vocal audio/vocal_raw.wav --out audio/final_master.wav
"""
from __future__ import annotations

import argparse
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "arrange"))
import dsp  # noqa: E402

SR = 48000
SONG_SECONDS = 182.857143


# --------------------------------------------------------------------------- io
def read_wav(path):
    w = wave.open(path, "rb")
    n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
    raw = w.readframes(n)
    w.close()
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = (b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16))
        v = np.where(v >= 1 << 23, v - (1 << 24), v).astype(np.float64) / float(1 << 23)
    elif sw == 2:
        v = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    elif sw == 4:
        v = np.frombuffer(raw, dtype="<i4").astype(np.float64) / float(1 << 31)
    else:
        raise ValueError("unsupported sample width %d" % sw)
    v = v.reshape(-1, ch)
    if ch == 1:
        v = np.repeat(v, 2, axis=1)
    return v.astype(np.float64), sr


def write_wav(path, x, sr=SR, bits=24):
    x = np.clip(x, -1.0, 1.0)
    if bits == 24:
        q = np.round(x * (1 << 23)).astype(np.int32)
        q = np.clip(q, -(1 << 23), (1 << 23) - 1)
        b = q.astype("<i4").view(np.uint8).reshape(-1, 4)[:, :3]
        frames = b.tobytes()
    else:
        frames = np.round(x * 32767.0).astype("<i2").tobytes()
    w = wave.open(path, "wb")
    w.setnchannels(2)
    w.setsampwidth(bits // 8)
    w.setframerate(sr)
    w.writeframes(frames)
    w.close()


# ----------------------------------------------------------------------- resample
def resample_cubic(x, sr_in, sr_out):
    """Cubic Hermite (Catmull-Rom) resampling. x: (n, ch) float64.

    Cheap and memory-flat: 4-point kernel, chunked. Good enough for a 44.1->48k
    upsample of a band-limited vocal bus (error is far below -60 dB in band).
    """
    if sr_in == sr_out:
        return x
    n_in, ch = x.shape
    n_out = int(round(n_in * float(sr_out) / float(sr_in)))
    step = float(sr_in) / float(sr_out)
    y = np.empty((n_out, ch), dtype=np.float64)
    idx = np.arange(n_out, dtype=np.float64) * step   # position in input samples
    i0 = np.floor(idx).astype(np.int64)
    frac = idx - i0
    for c in range(ch):
        v = x[:, c]
        xm1 = v[np.clip(i0 - 1, 0, n_in - 1)]
        x0 = v[np.clip(i0, 0, n_in - 1)]
        x1 = v[np.clip(i0 + 1, 0, n_in - 1)]
        x2 = v[np.clip(i0 + 2, 0, n_in - 1)]
        a = -0.5 * xm1 + 1.5 * x0 - 1.5 * x1 + 0.5 * x2
        b = xm1 - 2.5 * x0 + 2.0 * x1 - 0.5 * x2
        cc = -0.5 * xm1 + 0.5 * x1
        y[:, c] = ((a * frac + b) * frac + cc) * frac + x0
    return y


# ------------------------------------------------------------------ vocal chain
def desess(x, sr=SR, split_hz=6200.0, thresh_db=-26.0, ratio=3.0):
    lo = dsp.biquad(x, "lowpass", split_hz, 0.707, 0.0, sr)
    hi = x - lo
    comp = dsp.Compressor(threshold_db=thresh_db, ratio=ratio, attack=0.001,
                          release=0.05, knee_db=4.0, makeup_db=0.0, sr=sr)
    return lo + comp.process(hi)


def vocal_chain(v, sr=SR):
    v = dsp.biquad(v, "highpass", 95.0, 0.707, 0.0, sr)
    v = dsp.biquad(v, "peak", 240.0, 1.0, -2.2, sr)        # take out the boxiness
    v = dsp.biquad(v, "peak", 3200.0, 0.9, 1.8, sr)        # presence / intelligibility
    v = dsp.biquad(v, "peak", 700.0, 1.2, -1.0, sr)
    v = desess(v, sr)
    comp = dsp.Compressor(threshold_db=-22.0, ratio=2.4, attack=0.008,
                          release=0.12, knee_db=6.0, makeup_db=3.0, sr=sr)
    v = comp.process(v)
    return v, comp.last_gr_db


# ------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", default="audio/inst_master.wav")
    ap.add_argument("--vocal", default="audio/vocal_raw.wav")
    ap.add_argument("--out", default="audio/final_master.wav")
    ap.add_argument("--vocal-db", type=float, default=0.0,
                    help="extra vocal fader trim in dB")
    ap.add_argument("--inst-db", type=float, default=-3.0,
                    help="instrumental bus trim in dB (leave headroom for the vocal)")
    ap.add_argument("--duck-db", type=float, default=-2.6)
    ap.add_argument("--pocket-db", type=float, default=-3.5)
    ap.add_argument("--vocal-target-db", type=float, default=4.0,
                    help="vocal RMS over the trimmed instrumental RMS, in dB")
    ap.add_argument("--target-lufs", type=float, default=-9.5)
    ap.add_argument("--ceiling", type=float, default=-1.0)
    args = ap.parse_args()

    inst, sr_i = read_wav(args.inst)
    voc, sr_v = read_wav(args.vocal)
    print("inst: %d ch, %d Hz, %.3f s" % (inst.shape[1], sr_i, len(inst) / sr_i))
    print("vocal: %d ch, %d Hz, %.3f s" % (voc.shape[1], sr_v, len(voc) / sr_v))

    if sr_i != SR:
        inst = resample_cubic(inst, sr_i, SR)
    if sr_v != SR:
        voc = resample_cubic(voc, sr_v, SR)
        print("vocal resampled -> %d Hz" % SR)

    n = max(len(inst), dsp.sec(SONG_SECONDS, SR))
    inst = dsp.ensure_length(inst, n)
    voc = dsp.ensure_length(voc, n)

    voc, vgr = vocal_chain(voc)
    print("vocal comp gain reduction: %.1f dB" % vgr)

    inst = inst * dsp.db_to_lin(args.inst_db)
    print("inst trimmed %+.1f dB -> rms %.2f dBFS" % (args.inst_db, dsp.rms_db(inst)))

    # vocal fader: put the vocal RMS ~1 dB above the instrumental RMS in sung bars
    inst_rms = dsp.rms_db(inst)
    voc_rms = dsp.rms_db(voc[voc.any(axis=1)]) if np.any(voc) else -99.0
    trim = (inst_rms + args.vocal_target_db) - voc_rms + args.vocal_db
    print("inst rms %.2f dBFS / vocal rms %.2f dBFS -> vocal trim %+.2f dB" % (inst_rms, voc_rms, trim))
    voc = voc * dsp.db_to_lin(trim)

    # sidechain: let the vocal push the music down a little
    key = dsp.to_mono(voc)
    duck = dsp.sidechain_gain(key, depth_db=args.duck_db, attack=0.012, release=0.22, sr=SR)
    inst = inst * duck[:, None]
    print("duck min %.2f dB" % (20.0 * np.log10(np.min(duck) + 1e-12)))

    # vocal pocket: duck ONLY the 1.5-6 kHz band of the bed while the vocal is singing.
    # A static cut dulls the snare/lead; a band-limited dynamic duck keeps the mix exciting.
    if args.pocket_db < 0.0:
        hi = dsp.biquad(inst, "highpass", 1500.0, 0.707, 0.0, SR)
        lo = inst - hi
        pkey = dsp.sidechain_gain(key, depth_db=args.pocket_db, attack=0.006, release=0.16, sr=SR)
        inst = lo + hi * pkey[:, None]
        print("pocket: 1.5-6k band ducked up to %.2f dB" % args.pocket_db)

    # vocal reverb send (short plate, keeps the voice glued to the track)
    ir = dsp.make_reverb_ir(1.35, sr=SR, t60_ratio=0.5, predelay=0.024, seed=11, damping=3400.0)
    wet = dsp.convolve_reverb(voc, ir)
    rev_db = -19.0
    mix = inst + voc + wet * dsp.db_to_lin(rev_db)

    # master chain
    mix = dsp.biquad(mix, "highpass", 26.0, 0.707, 0.0, SR)
    mix = dsp.biquad(mix, "peak", 320.0, 1.0, -0.8, SR)
    mix = dsp.biquad(mix, "highshelf", 10500.0, 0.707, 1.2, SR)
    glue = dsp.Compressor(threshold_db=-11.0, ratio=1.8, attack=0.022,
                          release=0.22, knee_db=8.0, makeup_db=1.5, sr=SR)
    mix = glue.process(mix)
    print("glue GR %.1f dB" % glue.last_gr_db)

    base = mix
    gain_db = 0.0
    lufs = dsp.lufs_integrated(base)
    for _ in range(6):
        gain_db += args.target_lufs - lufs
        y, min_g = dsp.limiter(base * dsp.db_to_lin(gain_db), ceiling_db=args.ceiling,
                               lookahead_ms=6.0, release_ms=120.0, sr=SR)
        lufs = dsp.lufs_integrated(y)
        print("  drive %+.2f dB -> %.2f LUFS (limiter min %.2f dB)"
              % (gain_db, lufs, 20.0 * np.log10(max(min_g, 1e-9))))
        if abs(lufs - args.target_lufs) < 0.25:
            break

    y = dsp.normalize_peak(y, -1.0)
    y = np.clip(y, -1.0, 1.0)
    write_wav(args.out, y, SR, 24)
    print("wrote %s: %.3f s, peak %.2f dBFS, rms %.2f dBFS, LUFS %.2f, clipped %d"
          % (args.out, len(y) / SR, dsp.peak_db(y), dsp.rms_db(y),
             dsp.lufs_integrated(y), int(np.sum(np.abs(y) >= 0.9999))))


if __name__ == "__main__":
    main()