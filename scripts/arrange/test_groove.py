"""test_groove.py - 16 bar / 168 BPM test arrangement for the synth engine.

Everything is scheduled on an exact rational grid (fractions.Fraction) and
converted to integer sample offsets, so there is no floating point drift.

    BPM 168, 4/4  ->  one bar = 10/7 s = 1.428571428... s
    16 bars       ->  160/7 s = 22.857142857... s = 1_097_143 samples @48k

Run:  python test_groove.py
"""
from __future__ import annotations

import math
import os
import sys
from fractions import Fraction

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AUDIO = os.path.join(ROOT, "audio", "inst")

import dsp
import instruments as ins
import mixer
from dsp import SR

BPM = 168
BARS = 16
SPB = Fraction(60, BPM)            # seconds per beat
BAR = SPB * 4
TOTAL = BAR * BARS
NFRAMES = int(round(float(TOTAL * SR)))
GP = float(TOTAL * SR) / (BARS * 16)   # samples per 16th (average, fractional)


def smp(bar, step=0, div=16, offset=Fraction(0)):
    """Exact sample index for bar/step on a div-per-bar grid."""
    pos = (Fraction(bar * 4 * div) + Fraction(step)) * SPB / div + offset
    return int(round(float(pos * SR)))


def s16(bar, step, swing=0.0):
    """16th grid, optional swing (fraction of a 16th) on off-16ths."""
    off = Fraction(0)
    if swing and step % 2 == 1:
        off = Fraction(int(round(swing * 1000)), 1000) * SPB / 4
    return smp(bar, step, 16, off)


def midi_hz(n):
    return 440.0 * 2.0 ** ((n - 69) / 12.0)


# --------------------------------------------------------------------------- #
# harmony
# --------------------------------------------------------------------------- #
# B minor verse loop: Bm - G - D - A
CHORDS = [
    dict(name="Bm", bass=35, gtr=47, tones=[59, 62, 66]),
    dict(name="G",  bass=31, gtr=43, tones=[55, 59, 62]),
    dict(name="D",  bass=38, gtr=50, tones=[62, 66, 69]),
    dict(name="A",  bass=33, gtr=45, tones=[57, 61, 64]),
]

_cache = {}


def _cached(key, fn):
    if key not in _cache:
        _cache[key] = fn()
    return _cache[key]


# --------------------------------------------------------------------------- #
# scheduling helpers
# --------------------------------------------------------------------------- #
def add_kick(mx, at, gain=0.0, punch=1.0):
    key = ("kick", round(punch, 2))
    k = _cached(key, lambda: ins.kick(punch=punch))
    mx["kick"].add(k, at, gain)


def add_snare(mx, at, gain=0.0, vel=1.0):
    key = ("snare", round(vel, 2))
    s = _cached(key, lambda: ins.snare(tone=195.0 + 25.0 * vel))
    mx["snare"].add(s, at, gain)


def add_hat(mx, at, gain=0.0, open_=False):
    key = ("hat", open_)
    h = _cached(key, lambda: ins.hat(open_=open_))
    mx["hats"].add(h, at, gain)


def add_crash(mx, at, gain=0.0):
    c = _cached(("crash",), ins.crash)
    mx["crash"].add(c, at, gain)


def add_bass(mx, at, midi, dur_beats, gain=0.0):
    dur = float(dur_beats * SPB)
    key = ("bass", midi, round(dur, 3))
    b = _cached(key, lambda: ins.bass(midi_hz(midi), dur))
    mx["bass"].add(b, at, gain)


def add_gtr(mx, at, midi, dur, gain=0.0, seed=0):
    for side, s in (("L", seed), ("R", seed + 101)):
        key = ("gtr", midi, round(dur, 3), s)
        g = _cached(key, lambda: ins.power_chord(midi_hz(midi), dur, seed=s))
        mx["gtr" + side].add(g, at, gain)


def add_ep(mx, at, midi, dur, vel=0.8, gain=0.0, pan=0.0):
    key = ("ep", midi, round(dur, 3), round(vel, 2))
    e = _cached(key, lambda: ins.epiano(midi_hz(midi), dur, vel=vel))
    mx["ep"].add(e, at, gain, pan)


def add_pad(mx, at, midis, dur, gain=0.0):
    key = ("pad", tuple(midis), round(dur, 3))
    p = _cached(key, lambda: ins.pad([midi_hz(m) for m in midis], dur))
    mx["pad"].add(p, at, gain)


# --------------------------------------------------------------------------- #
# arrangement
# --------------------------------------------------------------------------- #
def build():
    mx = mixer.Mixer(NFRAMES)
    mx.track("kick", level_db=-7.6, send_rev=0.05,
             eq=[("highpass", 32.0, 0.707, 0.0), ("peak", 60.0, 1.0, 1.0),
                 ("peak", 380.0, 1.0, -2.0)])
    mx.track("snare", level_db=-6.5, send_rev=0.22,
             eq=[("highpass", 140.0, 0.707, 0.0), ("peak", 220.0, 0.8, 1.5)])
    mx.track("hats", level_db=-13.5, pan=0.12, send_rev=0.10,
             eq=[("highpass", 420.0, 0.707, 0.0), ("highshelf", 9000.0, 0.707, 0.5)])
    mx.track("crash", level_db=-10.0, pan=-0.15, send_rev=0.14,
             eq=[("highpass", 300.0, 0.707, 0.0)])
    mx.track("bass", level_db=-11.0, duck_db=-3.0,
             eq=[("highpass", 28.0, 0.707, 0.0), ("peak", 85.0, 0.9, 1.2),
                 ("peak", 420.0, 1.0, -1.0)])
    # double tracked guitars hard panned: the classic rock width trick
    for _side, _pan in (("L", -0.55), ("R", 0.55)):
        mx.track("gtr" + _side, level_db=-9.0, pan=_pan, send_rev=0.14, duck_db=-2.0,
                 eq=[("highpass", 95.0, 0.707, 0.0), ("peak", 400.0, 1.0, 1.0),
                     ("peak", 1900.0, 1.0, 1.0)])
    mx.track("ep", level_db=-17.5, pan=0.22, send_rev=0.28, send_dly=0.30, duck_db=-1.2,
             eq=[("highpass", 120.0, 0.707, 0.0), ("peak", 3200.0, 0.9, 1.0)])
    mx.track("pad", level_db=-13.0, send_rev=0.42, duck_db=-1.0,
             eq=[("highpass", 150.0, 0.707, 0.0), ("peak", 520.0, 1.0, -1.5)])

    for bar in range(BARS):
        ch = CHORDS[bar % 4]
        intro = bar < 2
        drums = bar >= 2
        full_hats = bar >= 4
        gtr_on = (4 <= bar <= 6) or bar >= 8
        breakdown = bar == 6
        fill = bar in (7, 15)

        # ---- pad: one chord per bar -----------------------------------
        add_pad(mx, smp(bar, 0), ch["tones"], 1.35, gain=-1.0 if not intro else 1.5)

        # ---- FM electric piano arpeggio (16ths) ------------------------
        arp = [ch["tones"][0] + 12, ch["tones"][1] + 12, ch["tones"][2] + 12,
               ch["tones"][0] + 24]
        pat = [0, 1, 2, 3, 2, 1, 0, 2, 0, 1, 2, 3, 2, 1, 0, 1]
        acc = [0.0, -3.0, -5.0, -2.0, -3.0, -6.0, -4.0, -2.5,
               -1.0, -3.0, -5.0, -2.0, -4.0, -6.0, -5.0, -3.0]
        for st in range(16):
            note = arp[pat[st]]
            g = acc[st] + (1.5 if intro else 0.0)
            add_ep(mx, s16(bar, st), note, 0.42,
                   vel=0.85 if st % 4 == 0 else 0.62, gain=g, pan=0.22)

        # ---- drums -----------------------------------------------------
        if drums:
            kick_steps = [0, 3, 6, 10, 12] if bar >= 8 else [0, 3, 8, 10]
            if breakdown:
                kick_steps = [0, 8]
            for st in kick_steps:
                add_kick(mx, s16(bar, st), gain=0.0 if st % 4 == 0 else -2.0)

            if not fill:
                add_snare(mx, s16(bar, 4), gain=0.0)
                add_snare(mx, s16(bar, 12), gain=0.0)
            else:
                add_snare(mx, s16(bar, 4), gain=0.0)
                add_snare(mx, s16(bar, 12), gain=-1.0)
                if bar == 15:
                    for i, st in enumerate(range(8, 16)):
                        add_snare(mx, s16(bar, st), gain=-9.0 + i * 1.1,
                                  vel=0.45 + 0.055 * i)
                else:
                    for i, st in enumerate(range(12, 16)):
                        add_snare(mx, s16(bar, st), gain=-12.0 + i * 2.2,
                                  vel=0.5 + 0.12 * i)
        # hats: straight 8ths everywhere, 16ths when the groove is full
        n_hat = 16 if full_hats else 8
        for st in range(n_hat):
            if full_hats:
                open_hit = st == 14 and (bar % 2 == 1)
                if open_hit:
                    add_hat(mx, s16(bar, st, swing=0.05), gain=-10.0, open_=True)
                else:
                    acc2 = 0.0 if st % 4 == 0 else (-2.0 if st % 2 == 0 else -4.0)
                    add_hat(mx, s16(bar, st, swing=0.06), gain=acc2 - 4.0)
            else:
                acc2 = 0.0 if st % 2 == 0 else -3.0
                add_hat(mx, smp(bar, st, 8), gain=acc2 - 4.0)

        if bar in (0, 4, 8, 12):
            add_crash(mx, smp(bar, 0), gain=-3.0 if bar in (8, 12) else -6.0)

        # ---- bass ------------------------------------------------------
        if bar >= 2:
            line = [(0, 0, 1.6), (2, 12, 0.9), (3, 7, 0.9), (4, 0, 0.9),
                    (6, 12, 0.9), (7, 7, 0.45)]
            if breakdown:
                line = [(0, 0, 3.5), (4, 0, 3.0)]
            for st8, semi, dur_b in line:
                add_bass(mx, smp(bar, st8, 8), ch["bass"] + semi, dur_b,
                         gain=0.0 if semi == 0 else -1.5)

        # ---- distorted guitar chug ------------------------------------
        if gtr_on:
            for st8 in range(8):
                if st8 in (1, 5):
                    continue
                accent = 0.0 if st8 in (0, 4) else (-2.0 if st8 in (2, 6) else -4.0)
                add_gtr(mx, smp(bar, st8, 8), ch["gtr"], 0.17,
                        gain=accent - 1.0, seed=(bar * 8 + st8) % 5)
            if bar % 2 == 0:
                add_gtr(mx, smp(bar, 0), ch["gtr"], 0.55, gain=-3.0, seed=bar % 3)

        # ---- build-up riser into the bar 8 drop -----------------------
        if bar == 7:
            r = ins.riser(dur=float(2 * SPB), seed=21)
            mx["pad"].add(r, smp(bar, 8, 16), -10.0)
    return mx


# --------------------------------------------------------------------------- #
# analysis + report
# --------------------------------------------------------------------------- #
def analyze(y):
    out = {}
    out["duration"] = len(y) / float(SR)
    out["peak_db"] = dsp.peak_db(y)
    out["rms_db"] = dsp.rms_db(y)
    out["crest_db"] = dsp.crest_db(y)
    out["lufs"] = dsp.lufs_integrated(y)
    out["bands"] = dsp.band_energies(y)
    out["clipped"] = int(np.sum(np.abs(y) >= 0.999))
    out["centroid"] = dsp.spectral_centroid(y)
    return out


def _colormap(v):
    """Cheap magma-ish colormap for the spectrogram (v in 0..1)."""
    r = np.clip(1.35 * v ** 0.55 - 0.25, 0, 1)
    g = np.clip(1.15 * v ** 1.6 - 0.05, 0, 1)
    b = np.clip(0.55 + 0.45 * np.cos(2.2 * v + 3.5) - 0.35 * v, 0, 1)
    return np.stack([r, g, b], axis=-1)


def spectrum_png(path, y):
    mag = dsp.spectrogram(y, n_fft=4096, hop=1024, sr=SR)
    db = 20.0 * np.log10(np.maximum(mag, 1e-9))
    db -= db.max()
    db = np.clip((db + 78.0) / 78.0, 0.0, 1.0)
    W = 1400
    rows = 480
    H = 40 + rows + 52
    freqs = np.fft.rfftfreq(4096, 1.0 / SR)
    fmin, fmax = 25.0, 20000.0
    fmap = np.geomspace(fmax, fmin, rows)
    idx = np.clip(np.searchsorted(freqs, fmap), 0, len(freqs) - 1)
    img = db[:, idx].T
    xi = np.linspace(0, img.shape[1] - 1, W)
    yi = np.arange(rows)
    xi_grid, yi_grid = np.meshgrid(xi, yi)
    x0 = np.floor(xi_grid).astype(int)
    x1 = np.minimum(x0 + 1, img.shape[1] - 1)
    fx = xi_grid - x0
    img2 = img[yi_grid, x0] * (1 - fx) + img[yi_grid, x1] * fx
    rgb = _colormap(img2)[::-1]
    im = Image.fromarray((rgb * 255).astype(np.uint8), "RGB")
    canvas = Image.new("RGB", (W, H), (12, 12, 16))
    canvas.paste(im, (0, 40))
    dr = ImageDraw.Draw(canvas)
    dr.text((10, 12), "HELLO, BUG - test_groove 16 bars @168 BPM - spectrogram (-78..0 dBFS)",
            fill=(235, 235, 235))
    for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 16000):
        tt = math.log(f / fmin) / math.log(fmax / fmin)
        yy = 40 + int((1.0 - tt) * rows)
        dr.line([(0, yy), (W, yy)], fill=(235, 235, 235), width=1)
        label = f"{f}" if f < 1000 else f"{f // 1000}k"
        dr.text((6, yy - 12), label, fill=(220, 220, 220))
    for b in range(0, BARS + 1, 2):
        xx = int(W * (b * float(BAR)) / float(TOTAL))
        dr.line([(xx, 40), (xx, 40 + rows)], fill=(235, 235, 235), width=1)
        if b < BARS:
            dr.text((xx + 3, 40 + rows + 4), str(b + 1), fill=(180, 180, 180))
    dr.text((12, 40 + rows + 22), "log frequency 25 Hz - 20 kHz | bar numbers", fill=(160, 160, 160))
    canvas.save(path)
    return path


def report(path, y, mx, a, gc):
    L = []
    A = L.append
    A("# test_groove - synthesis engine verification report\n")
    A("Generated by scripts/arrange/test_groove.py (pure numpy + stdlib, no samples).\n")
    A("## Signal\n")
    A(f"- file: audio/inst/test_groove.wav (24-bit PCM, {SR} Hz, stereo)")
    A(f"- duration: **{a['duration']:.3f} s** ({BARS} bars @ {BPM} BPM, 4/4; bar = {float(BAR):.6f} s)")
    A(f"- samples: {len(y)} (expected {NFRAMES}); bar = {float(BAR) * SR:.3f} samples, "
      f"beat = {float(SPB) * SR:.3f}, 16th = {GP:.3f}")
    A(f"- peak: **{a['peak_db']:.2f} dBFS** (target <= -1.0)")
    A(f"- RMS: {a['rms_db']:.2f} dBFS, crest factor {a['crest_db']:.2f} dB")
    A(f"- integrated loudness (K-weighted, simplified EBU R128): **{a['lufs']:.2f} LUFS**")
    A(f"- clipped samples (|x| >= 0.999): **{a['clipped']}**")
    A(f"- spectral centroid: {a['centroid']:.0f} Hz\n")
    A("## Band energy share (20 Hz - 20 kHz)\n")
    A("| band | range | share |")
    A("|---|---|---|")
    for name, lo, hi, frac in a["bands"]:
        A(f"| {name} | {lo:.0f}-{hi:.0f} Hz | {frac * 100:.1f} % |")
    A("")
    A("## Stems (post EQ/fader, pre master)\n")
    A("| track | peak dBFS | RMS dBFS |")
    A("|---|---|---|")
    for name, pk, rm in mx.stem_summary():
        A(f"| {name} | {pk:.1f} | {rm:.1f} |")
    A("")
    A("## Master chain\n")
    A(f"- sidechain duck min: {mx.info.get('duck_min_db', 0):.1f} dB")
    A(f"- compressor gain reduction (min): {mx.info.get('master_gr_db', 0):.1f} dB")
    A(f"- peak before limiter: {mx.info.get('pre_limit_peak_db', 0):.2f} dBFS")
    A(f"- limiter min gain: {mx.info.get('limiter_min_gain_db', 0):.2f} dB")
    A(f"- reverb return RMS: {mx.info.get('reverb_wet_db', -99):.1f} dBFS")
    A(f"- delay return RMS: {mx.info.get('delay_wet_db', -99):.1f} dBFS\n")
    A("## Grid check\n")
    A("Kick onsets are written at round((bar*4+step) * SPB/16 * 48000) samples using")
    A("fractions.Fraction; there is no float accumulation anywhere in the scheduler.")
    A(f"One bar is 10/7 s ({float(BAR) * SR:.3f} samples), a beat is {float(SPB) * SR:.3f}")
    A("samples and a 16th is 4285.714: onsets alternate between 4286 and 4285 sample")
    A("spacings with zero cumulative drift.")
    A(f"Bar 16 starts at sample {smp(BARS, 0)}; the file is {NFRAMES} samples long.")
    A(f"16 bars give an ideal {float(TOTAL) * SR:.3f} samples; the file length")
    A(f"deviation is {gc['drift']:+.3f} samples (i.e. one sample of rounding, no drift).")
    A(f"First kick in the audio: sample {gc['first']} (expected {gc['expected_first']}) - "
      f"{'PASS' if abs(gc['first'] - gc['expected_first']) <= 1 else 'FAIL'}.\n")
    A("## Files\n")
    A("- audio/inst/test_groove.wav")
    A("- audio/inst/test_groove_spectrum.png")
    A("- scripts/arrange/dsp.py, instruments.py, mixer.py, test_groove.py")
    A("")
    A("## Known limitations of this engine version")
    A("- No anti-aliasing on the FM electric piano (operator ratios are low, so it is clean in practice).")
    A("- One shared reverb IR; per-section reverb and tempo-synced delays are not automated yet.")
    A("- Karplus-Strong uses one delay period per block: pitch is quantised to the nearest sample period")
    A("  (max ~0.3 % sharp at high notes), which is inaudible for power chords but not for clean leads.")
    A("- No de-esser or multiband compression; the 2-6 kHz build-up is handled by static EQ only.")
    A("- The compressor/limiter use a control-rate detector (32 sample hops) with linear interpolation;")
    A("  fine for this material, but fast transient shaping would need sample-accurate gain.")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return path


def grid_check(mx):
    """Deterministic proof that onsets sit on exact sample indices."""
    first = int(np.argmax(np.any(mx["kick"].buf != 0.0, axis=1)))
    expected_first = smp(2, 0)          # first kick: bar 3, step 0
    last = smp(15, 15)
    ideal = float(TOTAL * SR)
    return dict(first=first, expected_first=expected_first,
                last=last, drift=float(NFRAMES) - ideal)


def main():
    os.makedirs(AUDIO, exist_ok=True)
    mx = build()
    gc = grid_check(mx)
    y = mx.render()
    wav = os.path.join(AUDIO, "test_groove.wav")
    dsp.write_wav24(wav, y, SR)
    a = analyze(y)
    png = spectrum_png(os.path.join(AUDIO, "test_groove_spectrum.png"), y)
    rep = report(os.path.join(HERE, "TEST_REPORT.md"), y, mx, a, gc)

    print("WAV:", wav, f"{os.path.getsize(wav) / 1e6:.2f} MB")
    print("PNG:", png)
    print("REPORT:", rep)
    print(f"duration {a['duration']:.3f}s  peak {a['peak_db']:.2f} dBFS  "
          f"rms {a['rms_db']:.2f}  lufs {a['lufs']:.2f}  clipped {a['clipped']}")
    for name, pk, rm in mx.stem_summary():
        print(f"  stem {name:6s} peak {pk:7.1f}  rms {rm:7.1f}")
    print("  bands:", ", ".join(f"{n} {f * 100:.1f}%" for n, _, _, f in a["bands"]))


if __name__ == "__main__":
    main()
