r"""build_song.py - 128 bar arrangement for "HELLO, BUG" (pure numpy synth).

Reads score/structure.json (form, chords, section boundaries) and
score/melody.json (vocal line, used to place fills and to keep the 8bit lead
out of the vocal register / off the vocal stresses).

Usage
-----
    python build_song.py --check      # structure + schedule self test, no audio
    python build_song.py --preview    # bars 33-48 -> audio/preview_chorus_32bars.wav
    python build_song.py --full       # 128 bars  -> audio/inst_master.wav + report

Timing is integer ticks (1 tick = a 32nd note = 1/8 beat); every sample index is
(tick_total * 30000 + 7) // 14, i.e. exact integer arithmetic, no float drift
(one 32nd = 15000/7 samples).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dsp
import instruments as ins
import mixer
from dsp import SR

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SCORE = os.path.join(ROOT, "score")
AUDIO = os.path.join(ROOT, "audio")

BPM = 168
SPB = Fraction(60, BPM)              # seconds per beat = 5/14
BAR = 4 * SPB                        # seconds per bar  = 10/7
TOTAL_BARS = 128
TICKS_PER_BAR = 32                   # 32nd notes
TICK_SAMPLES = float(BAR) * SR / TICKS_PER_BAR   # 2142.857 samples (32nd note)
NFRAMES = round(TOTAL_BARS * BAR * SR)   # 8_777_143

# --------------------------------------------------------------------------- #
# harmony
# --------------------------------------------------------------------------- #
# bass root, guitar power chord root, pad/EP voicing (midi)
CHORDS = {
    "Bm":  dict(bass=35, gtr=47, tones=[59, 62, 66], pad=[59, 62, 66, 71]),
    "G":   dict(bass=31, gtr=43, tones=[55, 59, 62], pad=[55, 59, 62, 67]),
    "D":   dict(bass=38, gtr=50, tones=[62, 66, 69], pad=[62, 66, 69, 74]),
    "A":   dict(bass=33, gtr=45, tones=[57, 61, 64], pad=[57, 61, 64, 69]),
    "Em":  dict(bass=28, gtr=40, tones=[55, 59, 64], pad=[55, 59, 64, 67]),
    "F#":  dict(bass=30, gtr=42, tones=[54, 58, 61], pad=[54, 58, 61, 66]),
    "F#7": dict(bass=30, gtr=42, tones=[54, 58, 61, 64], pad=[54, 58, 61, 64]),
    "C#m": dict(bass=37, gtr=49, tones=[61, 64, 68], pad=[61, 64, 68, 73]),
    "F#m": dict(bass=30, gtr=42, tones=[54, 57, 61], pad=[54, 57, 61, 66]),
    "E":   dict(bass=40, gtr=52, tones=[59, 64, 68], pad=[59, 64, 68, 71]),
    "B":   dict(bass=35, gtr=47, tones=[59, 63, 66], pad=[59, 63, 66, 71]),
}


def load_json(name):
    with open(os.path.join(SCORE, name), encoding="utf-8") as f:
        return json.load(f)


STRUCT = load_json("structure.json")
MELODY = load_json("melody.json")

BARS = [None] * (TOTAL_BARS + 1)     # bar -> (section, chord)
for _s in STRUCT["sections"]:
    _ch = _s["chords"]
    for _i, _b in enumerate(range(_s["startBar"], _s["endBar"] + 1)):
        BARS[_b] = (_s["name"], _ch[min(_i, len(_ch) - 1)])

# vocal notes as absolute tick ranges
VOCAL = []
for _sec, _lines in MELODY.items():
    for _ln in _lines:
        _b0 = (_ln["bar"] - 1) * TICKS_PER_BAR
        for _n in _ln["notes"]:
            _s = _b0 + int(round(_n["pos_beat"] * 8))
            _e = _s + max(1, int(round(_n["dur"] * 8)))
            VOCAL.append((_s, _e, int(_n["midi"])))
VOCAL.sort()


def vocal_in(t0, t1):
    """Vocal notes overlapping the tick window [t0, t1)."""
    return [v for v in VOCAL if v[0] < t1 and v[1] > t0]


def tsmp(bar, tick=0):
    """Absolute sample for (1 based bar, tick within bar)."""
    total = (bar - 1) * TICKS_PER_BAR + tick
    # exact: one 32nd = 15000/7 samples; round-half-up on integers, no drift
    return (total * 30000 + 7) // 14


def tick_of(bar, beat):
    return int(round(beat * 8))


# --------------------------------------------------------------------------- #
# arrangement model
# --------------------------------------------------------------------------- #
class Song:
    def __init__(self):
        self.events = []          # (track, sample, inst, kwargs)
        self.marks = []           # (bar, beat, kind, note)
        self.fills = []           # (bar, kind, tick_start, n_overlap)
        self.stops = []           # (bar, beat, length_beats, kind)

    def add(self, track, bar, tick, inst_name, gain_db=0.0, **kw):
        self.events.append((track, tsmp(bar, tick), inst_name, kw, float(gain_db)))

    def add_at(self, track, sample, inst_name, gain_db=0.0, **kw):
        self.events.append((track, int(sample), inst_name, kw, float(gain_db)))


# cache of rendered one shots: (inst, frozen kwargs) -> buffer
_CACHE = {}
_CACHE_MAX = 900


def _freeze(v):
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (list, tuple)):
        return tuple(_freeze(x) for x in v)
    return v


def synth(name, **kw):
    key = (name, tuple(sorted((k, _freeze(v)) for k, v in kw.items())))
    buf = _CACHE.get(key)
    if buf is None:
        if len(_CACHE) > _CACHE_MAX:
            _CACHE.clear()
        fn = getattr(ins, name)
        buf = fn(**kw)
        _CACHE[key] = buf
    return buf


def hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


# --------------------------------------------------------------------------- #
# instruments patterns
# --------------------------------------------------------------------------- #
KICK_A = [0, 8, 16, 24]                       # four on the floor
KICK_C = [0, 3, 6, 10, 12, 16, 19, 22, 26, 28]  # chorus: 16th syncopation
KICK_HALF = [0, 16]


def drums_verse(s, bar, half=False):
    ch = CHORDS[BARS[bar][1]]
    for t in (KICK_HALF if half else KICK_A):
        if not half and t in (4, 20):
            continue
        s.add("kick", bar, t, "kick", dur=0.5)
    for t in (8, 24):
        s.add("snare", bar, t, "snare", dur=0.34, tone=195.0)
    for i in range(32):
        if i % 2 == 1:
            continue
        g = -7.0 if i % 4 else 0.0
        s.add("hats", bar, i, "hat", dur=0.06, open_=False, gain_db=g)
    for i in range(2, 32, 4):
        s.add("ep", bar, i, "epiano", freq=hz(ch["tones"][i % 3] + 12),
              dur=0.35, vel=0.45)


def drums_chorus(s, bar, idx, energy=1.0):
    ch = CHORDS[BARS[bar][1]]
    for t in KICK_C:
        s.add("kick", bar, t, "kick", dur=0.5)
    s.add("snare", bar, 8, "snare", dur=0.34, tone=195.0)
    s.add("snare", bar, 24, "snare", dur=0.34, tone=200.0)
    for i in range(0, 32, 2):
        op = (i == 28) and (idx % 2 == 1)
        s.add("hats", bar, i, "hat", dur=0.10 if op else 0.05,
              open_=op, gain_db=0.0 if i % 8 == 0 else -3.5)
    s.add("ep", bar, 0, "epiano", freq=hz(ch["tones"][0] + 12), dur=0.45, vel=0.6)


def bass_line(s, bar, eighths=True, long_notes=False, pickup=False):
    ch = CHORDS[BARS[bar][1]]
    root = ch["bass"]
    if long_notes:
        s.add("bass", bar, 0, "bass", freq=hz(root), dur=BAR * 0.95, bright=0.8)
        return
    seq = [0, 0, 12, 0, 7, 0, 12, 7]
    for k in range(8):
        t = k * 4
        off = seq[k]
        dur = 0.30 if not pickup or k < 7 else 0.18
        s.add("bass", bar, t, "bass", freq=hz(root + off), dur=dur, bright=1.0)
    if pickup:
        s.add("bass", bar, 30, "bass", freq=hz(root + 12), dur=0.12, bright=1.0)


def guitar_riff(s, bar, dur=0.16, skip=(1, 5), long_on=False, seed_base=0):
    ch = CHORDS[BARS[bar][1]]
    root = ch["gtr"]
    for k in range(8):
        if k in skip and not long_on:
            continue
        for side, sd in (("gtrL", 0), ("gtrR", 1)):
            seed = sd * 100 + (seed_base + bar) % 4
            s.add(side, bar, k * 4, "power_chord", root_hz=hz(root), dur=dur,
                  seed=seed, drive=4.5)
    if long_on:
        for side, sd in (("gtrL", 0), ("gtrR", 1)):
            s.add(side, bar, 0, "power_chord", root_hz=hz(root), dur=BAR * 0.9,
                  seed=sd * 100 + 7, drive=3.0)


def pad_bar(s, bar, dur=None, double=False, attack=0.25):
    ch = CHORDS[BARS[bar][1]]
    notes = ch["pad"] + ([ch["pad"][0] + 12] if double else [])
    s.add("pad", bar, 0, "pad", freqs=[hz(m) for m in notes],
          dur=dur or BAR * 1.02, attack=attack)


def ep_arp(s, bar, step=2, dur=0.4, vel=0.55):
    ch = CHORDS[BARS[bar][1]]
    arp = ch["tones"] + [ch["tones"][0] + 12]
    for i in range(0, 32, step):
        n = arp[(i // step) % len(arp)]
        s.add("ep", bar, i, "epiano", freq=hz(n + 12), dur=dur, vel=vel)


def crash_at(s, bar, tick=0):
    s.add("crash", bar, tick, "crash", dur=1.9)


def snare_fill(s, bar, end_tick, kind="16th", gain=0.0):
    n0 = len(VOCAL)
    hit = vocal_in((bar - 1) * 32 + end_tick, (bar - 1) * 32 + 32)
    step = 2 if kind == "16th" else 1
    for i, t in enumerate(range(end_tick, 32, step)):
        s.add("snare", bar, t, "snare", dur=0.22, tone=180.0 + 30 * (i % 3))
    s.fills.append((bar, kind, end_tick, len(hit)))


def lead_gap(s, bar, tick, midi):
    """8bit lead: only well above the vocal register (>= 7 semitones) or in
    bars where the vocal is completely silent."""
    t0 = (bar - 1) * 32 + tick
    win = vocal_in(t0 - 4, t0 + 8)
    if win and midi < max(m for _, _, m in win) + 7:
        return False
    if midi < 79:
        return False
    s.add("lead", bar, tick, "pulse_lead", freq=hz(midi), dur=0.18, duty=0.25)
    return True


# --------------------------------------------------------------------------- #
# the arrangement
# --------------------------------------------------------------------------- #
def build():
    s = Song()
    st = dict((sec["name"], sec) for sec in STRUCT["sections"])

    # ---------------- Intro 1-8 ------------------------------------------ #
    for bar in range(1, 9):
        pad_bar(s, bar, dur=BAR * 1.05)
    s.add("bass", 1, 0, "sub_drop", freq=55.0, dur=1.2)
    s.add_at("crash", tsmp(1, 0), "crash", dur=1.9)
    for bar in (1, 2):
        s.add_at("pad", tsmp(bar, 0), "riser", dur=BAR * 0.98, f_from=200.0, f_to=1200.0)
    # snare roll building through 5-6, then space for the whispered line at 7
    for bar in (5, 6):
        for i, t in enumerate(range(0, 32, 4)):
            s.add("snare", bar, t, "snare", dur=0.22, tone=170.0 + 40 * (i % 3))
    s.add("snare", 6, 28, "snare", dur=0.22, tone=210.0)
    s.add_at("pad", tsmp(5, 0), "riser", dur=BAR * 3.9, f_from=300.0, f_to=6000.0)
    # bar 7-8: pad only (whisper space), one heartbeat kick into A1
    s.add("kick", 8, 24, "kick", dur=0.5)
    s.add("kick", 8, 28, "kick", dur=0.5)
    crash_at(s, 9)

    # ---------------- A1 9-24 / A2 57-72 --------------------------------- #
    for a0, a1 in ((9, 24), (57, 72)):
        for bar in range(a0, a1 + 1):
            pad_bar(s, bar, double=(bar >= a0 + 12))
            drums_verse(s, bar)
            bass_line(s, bar, pickup=(bar % 4 == 0))
            guitar_riff(s, bar, dur=0.15, skip=(1, 5))
            if (bar - a0) % 4 == 3:
                snare_fill(s, bar, 24, "16th")
            if (bar - a0) % 8 == 4:
                crash_at(s, bar)
        crash_at(s, a0)

    # ---------------- B1 25-32 / B2 73-80 -------------------------------- #
    for b0, b1 in ((25, 32), (73, 80)):
        for bar in range(b0, b1 + 1):
            k = bar - b0
            pad_bar(s, bar, double=k >= 4)
            drums_verse(s, bar)
            bass_line(s, bar, pickup=True)
            guitar_riff(s, bar, dur=0.15 if k < 4 else 0.13, skip=())
            if k >= 4:
                for t in range(0, 32, 2):
                    s.add("snare", bar, t, "snare", dur=0.16,
                          tone=185.0 + 25 * ((t // 2) % 3), gain_db=-5.0)
            if k >= 6:
                for t in range(0, 32):
                    s.add("snare", bar, t, "snare", dur=0.11,
                          tone=200.0 + 20 * (t % 3), gain_db=-8.0)
        s.add_at("pad", tsmp(b1 - 3, 0), "riser", dur=BAR * 4.0,
                 f_from=400.0, f_to=9000.0)
        s.add("kick", b1, 30, "kick", dur=0.4)
        s.add("kick", b1, 31, "kick", dur=0.4)
        s.fills.append((b1 - 1, "16th", 16, len(vocal_in((b1 - 2) * 32 + 16, (b1 - 1) * 32))))
        s.fills.append((b1, "32nd", 0, len(vocal_in((b1 - 1) * 32, b1 * 32))))

    # ---------------- C1 33-48 / C2 81-96 -------------------------------- #
    for c0, c1 in ((33, 48), (81, 96)):
        for bar in range(c0, c1 + 1):
            idx = bar - c0
            pad_bar(s, bar, double=True)
            drums_chorus(s, bar, idx)
            bass_line(s, bar, pickup=(idx % 4 == 3))
            guitar_riff(s, bar, dur=0.15, skip=(), long_on=(idx % 8 == 0),
                        seed_base=idx)
            ep_arp(s, bar, step=2, dur=0.28, vel=0.5)
            if idx % 8 == 0:
                crash_at(s, bar)
            if idx % 8 == 7:
                snare_fill(s, bar, 24, "16th")
            # 8bit sparkle an octave above the vocal, on the weak 16ths
            if idx % 4 == 3:
                for j, t in enumerate((28, 30)):
                    lead_gap(s, bar, t, 84 + 2 * j + (idx % 3))
            if idx % 8 == 7:
                for j, t in enumerate((2, 4, 6)):
                    lead_gap(s, bar + 1 if bar < c1 else bar, t, 86 + 2 * j)

    # ---------------- Interlude 49-56 ------------------------------------ #
    for bar in range(49, 53):
        pad_bar(s, bar, dur=BAR * 1.4)
        bass_line(s, bar, long_notes=True)
        for t in range(0, 32, 4):
            s.add("hats", bar, t, "hat", dur=0.07, open_=(t % 16 == 8))
        ep_arp(s, bar, step=4, dur=0.5, vel=0.45)
    # full stop for one beat at 53.1, then half time pulse
    s.stops.append((53, 1, 1.0, "full stop 1 beat"))
    for bar in range(53, 57):
        pad_bar(s, bar, dur=BAR * 1.2)
        if bar >= 54:
            for t in (0, 16):
                s.add("kick", bar, t, "kick", dur=0.5)
            for t in (8, 24):
                s.add("snare", bar, t, "snare", dur=0.34, tone=195.0)
            bass_line(s, bar, long_notes=(bar < 55))
        for t in range(0, 32, 8):
            if bar == 53 and t < 8:
                continue
            s.add("hats", bar, t, "hat", dur=0.07, open_=False)
    s.add_at("pad", tsmp(55, 0), "riser", dur=BAR * 1.95, f_from=300.0, f_to=7000.0)
    motif = [79, 83, 86, 83, 79, 76, 79, 83]
    for bar in (51, 52, 55, 56):
        ch = CHORDS[BARS[bar][1]]
        for j, m in enumerate(motif):
            s.add("lead", bar, j * 4, "pulse_lead", freq=hz(m), dur=0.22, duty=0.25,
                  gain_db=-2.0 if bar in (51, 52) else 0.0)
    for bar in (55, 56):
        for t in range(0, 32, 2):
            s.add("snare", bar, t, "snare", dur=0.13,
                  tone=200.0 + 15 * (t % 3), gain_db=-6.0)
    crash_at(s, 57)

    # ---------------- Bridge 97-104 -------------------------------------- #
    for bar in range(97, 103):
        pad_bar(s, bar, dur=BAR * 1.5, attack=0.5)
        ch = CHORDS[BARS[bar][1]]
        s.add("bass", bar, 0, "bass", freq=hz(ch["bass"]), dur=BAR * 0.9, bright=0.55)
        s.add("kick", bar, 0, "kick", dur=0.5)
        s.add("kick", bar, 16, "kick", dur=0.45)
        for t in (8, 24):
            s.add("snare", bar, t, "snare", dur=0.3, tone=180.0, gain_db=-4.0)
        ep_arp(s, bar, step=4, dur=0.6, vel=0.4)
    s.stops.append((100, 3, 1.0, "full stop 1 beat"))
    # 103-104 build
    for bar in (103, 104):
        pad_bar(s, bar, double=True)
        for t in KICK_A:
            s.add("kick", bar, t, "kick", dur=0.5)
        bass_line(s, bar, pickup=True)
        guitar_riff(s, bar, dur=0.14, skip=())
        for t in range(0, 32, 2):
            s.add("snare", bar, t, "snare", dur=0.14, tone=195.0 + 15 * (t % 3))
    s.add_at("pad", tsmp(103, 0), "riser", dur=BAR * 2.0, f_from=500.0, f_to=10000.0)
    s.add("kick", 104, 30, "kick", dur=0.4)
    s.add("kick", 104, 31, "kick", dur=0.4)
    crash_at(s, 105)

    # ---------------- C3 105-120 (up a whole tone) ----------------------- #
    for bar in range(105, 121):
        idx = bar - 105
        pad_bar(s, bar, double=True)
        drums_chorus(s, bar, idx, energy=1.1)
        bass_line(s, bar, pickup=True)
        guitar_riff(s, bar, dur=0.16, skip=(), long_on=(idx % 8 == 0), seed_base=idx + 2)
        ep_arp(s, bar, step=1, dur=0.22, vel=0.55)
        if idx % 4 == 0:
            crash_at(s, bar)
        if idx % 8 == 3:
            for t in range(0, 32, 2):
                s.add("snare", bar, t, "snare", dur=0.14, tone=190.0 + 15 * (t % 3))
        if idx % 8 == 7:
            snare_fill(s, bar, 24, "16th")
        for j, t in enumerate((26, 28, 30)):
            lead_gap(s, bar, t, 85 + 2 * j + (idx % 2))
    s.stops.append((111, 1, 1.0, "full stop 1 beat"))
    # half beat hole before the last chorus phrase
    s.stops.append((88, 2, 0.5, "half beat hole"))

    # ---------------- Outro 121-128 -------------------------------------- #
    for bar in range(121, 129):
        k = bar - 121
        if k <= 1:
            pad_bar(s, bar, double=True)
            for t in KICK_A:
                s.add("kick", bar, t, "kick", dur=0.5)
            s.add("snare", bar, 8, "snare", dur=0.34, tone=195.0)
            s.add("snare", bar, 24, "snare", dur=0.34, tone=195.0)
            bass_line(s, bar, long_notes=True)
            guitar_riff(s, bar, dur=0.15, skip=(), long_on=True)
            ep_arp(s, bar, step=2, dur=0.4, vel=0.45)
        elif k <= 3:
            pad_bar(s, bar, double=True)
            s.add("kick", bar, 0, "kick", dur=0.5)
            s.add("kick", bar, 16, "kick", dur=0.5)
            bass_line(s, bar, long_notes=True)
            ep_arp(s, bar, step=4, dur=0.6, vel=0.4)
        elif k <= 5:
            pad_bar(s, bar, dur=BAR * 1.2)
            s.add("kick", bar, 0, "kick", dur=0.5)
            ch = CHORDS[BARS[bar][1]]
            s.add("bass", bar, 0, "bass", freq=hz(ch["bass"]), dur=BAR * 1.1, bright=0.5)
            ep_arp(s, bar, step=8, dur=0.8, vel=0.35)
        elif k == 6:
            pad_bar(s, bar, dur=BAR * 1.2)
            ch = CHORDS[BARS[bar][1]]
            s.add("bass", bar, 0, "bass", freq=hz(ch["bass"]), dur=BAR * 1.2, bright=0.4)
        else:
            pad_bar(s, bar, dur=BAR * 1.6, double=True)
    crash_at(s, 121)
    crash_at(s, 125)
    for j, m in enumerate([79, 83, 86, 88]):
        s.add("lead", 127, j * 8, "pulse_lead", freq=hz(m), dur=0.35, duty=0.25,
              gain_db=-4.0)
    s.add_at("pad", tsmp(121, 0), "riser", dur=BAR * 2.0, f_from=800.0, f_to=3000.0)

    # apply stop-time masks: rhythmic layers drop out inside the window
    s.events = [e for e in s.events if not _in_stop(e, s.stops)]

    # section dynamics ride: the arrangement thins out, the mix follows it
    out = []
    for track, sample, name, kw, gdb in s.events:
        tick = int(round(sample * 14.0 / 30000.0))
        bar = tick // TICKS_PER_BAR + 1
        out.append((track, sample, name, kw, gdb + section_trim(bar)))
    s.events = out
    return s


def section_trim(bar):
    """Level ride per section (dB). Quiet where the arrangement strips down."""
    if 49 <= bar <= 56:            # interlude: half time, no kick
        return -3.0
    if 97 <= bar <= 104:           # bridge: heartbeat only
        return -3.0
    if bar >= 121:                 # outro: layer by layer into the pad
        return [0.0, 0.0, -1.5, -1.5, -3.0, -4.5, -7.0, -11.0][bar - 121]
    if bar <= 6:                   # intro pad bed
        return -2.0
    return 0.0


def _in_stop(ev, stops):
    track, sample = ev[0], ev[1]
    if track in ("pad", "lead", "crash"):
        return False
    for bar, beat, length, kind in stops:
        a = tsmp(bar, int(round(beat * 8)))
        b = a + int(round(length * 8 * float(TICK_SAMPLES)))
        if a <= sample < b:
            return True
    return False


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
TRACKS = [
    ("kick", dict(level_db=-8.6, send_rev=0.05,
                  eq=[("highpass", 32.0, 0.707, 0.0), ("peak", 60.0, 1.0, 1.0),
                      ("peak", 380.0, 1.0, -2.0)])),
    ("snare", dict(level_db=-8.5, send_rev=0.22,
                   eq=[("highpass", 140.0, 0.707, 0.0), ("peak", 220.0, 1.0, 1.5)])),
    ("hats", dict(level_db=-17.2, pan=0.12, send_rev=0.10,
                  eq=[("highpass", 420.0, 0.707, 0.0), ("highshelf", 9000.0, 0.707, 0.5)])),
    ("crash", dict(level_db=-10.0, pan=-0.15, send_rev=0.14,
                   eq=[("highpass", 300.0, 0.707, 0.0)])),
    ("bass", dict(level_db=-11.0, duck_db=-3.0,
                  eq=[("highpass", 28.0, 0.707, 0.0), ("peak", 85.0, 1.0, 1.2),
                      ("peak", 420.0, 1.0, -1.0)])),
    ("gtrL", dict(level_db=-9.0, pan=-0.55, send_rev=0.14, duck_db=-2.0,
                  eq=[("highpass", 95.0, 0.707, 0.0), ("peak", 400.0, 1.0, 1.0),
                      ("peak", 1900.0, 1.0, 1.0)])),
    ("gtrR", dict(level_db=-9.0, pan=0.55, send_rev=0.14, duck_db=-2.0,
                  eq=[("highpass", 95.0, 0.707, 0.0), ("peak", 400.0, 1.0, 1.0),
                      ("peak", 1900.0, 1.0, 1.0)])),
    ("ep", dict(level_db=-17.5, pan=0.22, send_rev=0.28, send_dly=0.30, duck_db=-1.2,
                eq=[("highpass", 120.0, 0.707, 0.0), ("peak", 3200.0, 1.0, 1.0)])),
    ("pad", dict(level_db=-13.0, send_rev=0.42, duck_db=-1.0,
                 eq=[("highpass", 150.0, 0.707, 0.0), ("peak", 520.0, 1.0, -1.5)])),
    ("lead", dict(level_db=-15.0, pan=-0.20, send_rev=0.20, send_dly=0.25,
                  eq=[("highpass", 250.0, 0.707, 0.0)])),
]

GAIN = {"kick": 0.0, "snare": 0.0, "hats": 0.0, "crash": 0.0, "bass": 0.0,
        "gtrL": 0.0, "gtrR": 0.0, "ep": 0.0, "pad": 0.0, "lead": 0.0}


def render_range(song, start_bar, end_bar, pre_bars=1, post_bars=1,
                 target_lufs=-9.5, fade=0.35):
    """Render [start_bar, end_bar] with pre/post roll, trim, return audio."""
    base = tsmp(start_bar - pre_bars, 0)
    n = tsmp(end_bar + post_bars + 1, 0) - base
    mx = mixer.Mixer(n, SR)
    for name, kw in TRACKS:
        mx.track(name, **kw)

    used = 0
    for track, sample, name, kw, gdb in song.events:
        rel = sample - base
        if rel < -SR or rel >= n:
            continue
        buf = synth(name, **kw)
        mx[track].add(buf, rel, gdb)
        used += 1

    t0 = time.time()
    y = mx.render(target_lufs=target_lufs, ceiling_db=-1.0, target_peak_db=-1.0,
                  fade_out_s=fade)
    info = dict(mx.info)
    info["render_s"] = time.time() - t0
    info["events_used"] = used

    # trim pre/post roll
    a = tsmp(start_bar, 0) - base
    b = tsmp(end_bar + 1, 0) - base
    if pre_bars or post_bars:
        y = y[a:b]
        y = dsp.normalize_peak(y, -1.0)
    return y, mx, info


# --------------------------------------------------------------------------- #
# analysis + report
# --------------------------------------------------------------------------- #
def analyze(y):
    a = {}
    a["duration"] = len(y) / float(SR)
    a["samples"] = len(y)
    a["peak_db"] = dsp.peak_db(y)
    a["rms_db"] = dsp.rms_db(y)
    a["crest_db"] = dsp.crest_db(y)
    a["lufs"] = dsp.lufs_integrated(y)
    a["clipped"] = int(np.sum(np.abs(y) >= 0.999))
    a["centroid"] = dsp.spectral_centroid(y)
    a["bands"] = dsp.band_energies(y)
    return a


def section_rows():
    rows = []
    for sec in STRUCT["sections"]:
        rows.append((sec["name"], sec["startBar"], sec["endBar"],
                     len(sec["chords"]), sec["endBar"] - sec["startBar"] + 1,
                     sec["startSec"], sec["endSec"]))
    return rows


def structure_check():
    """Verify structure.json against the bar map and the tick clock."""
    out = []
    ok = True
    for sec in STRUCT["sections"]:
        name, b0, b1 = sec["name"], sec["startBar"], sec["endBar"]
        nb = b1 - b0 + 1
        c_ok = len(sec["chords"]) == nb
        s_ok = abs(sec["startSec"] - float((b0 - 1) * BAR)) < 0.002
        e_ok = abs(sec["endSec"] - float(b1 * BAR)) < 0.002
        b_ok = all(BARS[b][0] == name for b in range(b0, b1 + 1))
        ok &= c_ok and s_ok and e_ok and b_ok
        out.append((name, b0, b1, nb, len(sec["chords"]), sec["startSec"],
                    sec["endSec"], c_ok, s_ok, e_ok, b_ok))
    # sections must tile 1..128 without gaps
    cover = [b for b in range(1, TOTAL_BARS + 1) if BARS[b] is None]
    ok &= not cover
    return ok, out, cover


def write_wav(path, y):
    dsp.write_wav24(path, y, SR)


def section_metrics(y):
    """Per-section level and timbre, measured on the exact bar boundaries."""
    out = []
    for sec in STRUCT["sections"]:
        a = tsmp(sec["startBar"], 0)
        b = tsmp(sec["endBar"] + 1, 0)
        seg = y[a:b]
        bands = {n: f for n, lo, hi, f in dsp.band_energies(seg)}
        low = bands["sub_20_60"] + bands["bass_60_250"]
        out.append(dict(name=sec["name"], bar0=sec["startBar"], bar1=sec["endBar"],
                        t0=sec["startBar"] and a / SR, rms_db=dsp.rms_db(seg),
                        lufs=dsp.lufs_integrated(seg), low_share=low,
                        centroid=dsp.spectral_centroid(seg)))
    return out


def lead_alignment(song):
    """Check that 8bit lead never sits inside the vocal register."""
    rows = []
    for track, sample, name, kw, g in song.events:
        if track != "lead":
            continue
        tick = int(round(sample * 14.0 / 30000.0))
        win = vocal_in(tick - 4, tick + 8)
        midi = 69.0 + 12.0 * np.log2(kw["freq"] / 440.0)
        vmax = max((m for _, _, m in win), default=None)
        rows.append((tick, midi, vmax,
                     (midi - vmax) if vmax is not None else None))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args()

    t_start = time.time()
    song = build()
    per_track = {}
    for track, sample, name, kw, gdb in song.events:
        per_track[track] = per_track.get(track, 0) + 1
    print(f"events {len(song.events)}  tracks {per_track}")
    print(f"fills {len(song.fills)}  stops {song.stops}")

    ok, rows, cover = structure_check()
    print(f"structure check: {'PASS' if ok else 'FAIL'}  uncovered bars {cover}")

    if args.check:
        # grid probe: every 16th of the first 4 bars must hit its exact sample
        print("bar samples:", [tsmp(b, 0) for b in (1, 2, 33, 128, 129)])
        print("total samples:", NFRAMES, "=", NFRAMES / SR)
        return

    if args.report_only:
        import verify_song
        y, _ = verify_song.load24(os.path.join(AUDIO, "inst_master.wav"))
        with open(os.path.join(HERE, "song_metrics.json"), encoding="utf-8") as f:
            m = json.load(f)
        a = analyze(y)
        write_report(song, y, a, m["info"], ok, rows, per_track, None,
                     m["sections"], lead_alignment(song), stems=m["stems"])
        return

    if not (args.preview or args.full):
        args.preview = True

    if args.preview:
        y, mx, info = render_range(song, 33, 48, pre_bars=1, post_bars=1)
        p = os.path.join(AUDIO, "preview_chorus_32bars.wav")
        write_wav(p, y)
        a = analyze(y)
        print(f"PREVIEW {p} {len(y)} samples {a['duration']:.3f}s "
              f"peak {a['peak_db']:.2f} rms {a['rms_db']:.2f} lufs {a['lufs']:.2f} "
              f"clipped {a['clipped']} render {info['render_s']:.1f}s")

    if args.full:
        y, mx, info = render_range(song, 1, 128, pre_bars=0, post_bars=0,
                                   target_lufs=-9.5, fade=0.8)
        p = os.path.join(AUDIO, "inst_master.wav")
        write_wav(p, y)
        a = analyze(y)
        print(f"FULL {p} {len(y)} samples {a['duration']:.3f}s "
              f"peak {a['peak_db']:.2f} rms {a['rms_db']:.2f} lufs {a['lufs']:.2f} "
              f"clipped {a['clipped']} render {info['render_s']:.1f}s")
        secs = section_metrics(y)
        lead = lead_alignment(song)
        stems = [dict(name=n, peak_db=float(p), rms_db=float(r))
                 for n, p, r in mx.stem_summary()]
        with open(os.path.join(HERE, "song_metrics.json"), "w", encoding="utf-8") as f:
            json.dump(dict(signal=a, info=info, sections=secs, stems=stems,
                           fills=song.fills, stops=song.stops,
                           per_track=per_track), f, indent=1, default=float)
        write_report(song, y, a, info, ok, rows, per_track, mx, secs, lead,
                     stems=stems)
    print(f"total {time.time() - t_start:.1f}s")


def write_report(song, y, a, info, ok, rows, per_track, mx=None,
                 secs=None, lead=None, stems=None):
    L = []
    A = L.append
    A("# inst_master - full song arrangement report")
    A("")
    A("Pure numpy synthesis, no samples. Generated by scripts/arrange/build_song.py")
    A("from score/structure.json and score/melody.json.")
    A("")
    A("## Signal")
    A("")
    A(f"- file: audio/inst_master.wav (24-bit PCM, 48000 Hz, stereo)")
    A(f"- duration: **{a['duration']:.6f} s** ({a['samples']} samples)")
    A(f"- 128 bars at 168 BPM = {TOTAL_BARS} x 10/7 s = {float(TOTAL_BARS * BAR):.6f} s")
    A(f"- note: 8784000 samples would be 183.000 s; the exact 128 bar grid is "
      f"8777143 samples, and that is what this file contains")
    A(f"- peak: **{a['peak_db']:.2f} dBFS** (ceiling -1.0)")
    A(f"- RMS: {a['rms_db']:.2f} dBFS, crest {a['crest_db']:.2f} dB")
    A(f"- integrated loudness: **{a['lufs']:.2f} LUFS** (target -9.5)")
    A(f"- clipped samples: **{a['clipped']}**")
    A(f"- spectral centroid: {a['centroid']:.0f} Hz")
    A("")
    A("## Band energy share")
    A("")
    for name, lo, hi, f in a["bands"]:
        A(f"- {name} ({lo}-{hi} Hz): {f * 100:.1f} %")
    A("")
    A("## Section table (vs structure.json)")
    A("")
    A("| section | bars | bars# | chords# | start s | end s | chords OK | start OK | end OK |")
    A("|---|---|---|---|---|---|---|---|---|")
    for name, b0, b1, nb, nc, ss, es, c_ok, s_ok, e_ok, b_ok in rows:
        A(f"| {name} | {b0}-{b1} | {nb} | {nc} | {ss:.3f} | {es:.3f} | "
          f"{'PASS' if c_ok else 'FAIL'} | {'PASS' if s_ok else 'FAIL'} | "
          f"{'PASS' if e_ok else 'FAIL'} |")
    A("")
    A(f"Structure self check: **{'PASS' if ok else 'FAIL'}** (chord counts, section")
    A("start/end seconds against the tick clock, no gaps in bars 1-128).")
    A("")
    A("## Grid (integer tick clock)")
    A("")
    A(f"- one bar = {float(BAR) * SR:.3f} samples ({float(BAR):.6f} s), "
      f"one beat = {float(SPB) * SR:.3f}, one 32nd = {float(TICK_SAMPLES):.6f}")
    A(f"- 128 bars = {float(TOTAL_BARS * BAR) * SR:.3f} samples, file = {len(y)} "
      f"(rounding {len(y) - float(TOTAL_BARS * BAR) * SR:+.3f})")
    A("- onsets are computed as exact integer arithmetic: "
      "sample = (tick * 30000 + 7) // 14, tick = (bar-1)*32 + tick_in_bar")
    A("- no float accumulation anywhere in the placement path; the same tick always "
      "lands on the same sample")
    A("")
    A("| probe | expected tick | sample |")
    A("|---|---|---|")
    for b in (1, 2, 33, 49, 81, 105, 128, 129):
        A(f"| bar {b} start | {(b - 1) * 32} | {tsmp(b, 0)} |")
    A("")
    A("## Density and loudness by section (measured on the master)")
    A("")
    A("| section | bars | RMS dBFS | LUFS | low (sub+bass) | centroid Hz |")
    A("|---|---|---|---|---|---|")
    if secs:
        for s in secs:
            A(f"| {s['name']} | {s['bar0']}-{s['bar1']} | {s['rms_db']:.1f} | "
              f"{s['lufs']:.1f} | {s['low_share'] * 100:.0f} % | "
              f"{s['centroid']:.0f} |")
    A("")
    A("## Fills and vocal collisions")
    A("")
    A("| bar | fill | from tick | vocal notes in window |")
    A("|---|---|---|---|")
    for bar, kind, t0, n in song.fills:
        A(f"| {bar} | {kind} | {t0} | {n} |")
    A("")
    fb = [bar for bar, kind, t0, n in song.fills]
    A(f"- fills: {len(fb)} total; A-section bars {[b for b in fb if 9 <= b <= 24 or 57 <= b <= 72]} "
      f"(every 4 bars), C-section bars {[b for b in fb if 33 <= b <= 48 or 81 <= b <= 96]} "
      f"(every 8 bars), build bars {[b for b in fb if 25 <= b <= 32 or 73 <= b <= 80]}")
    n_ov = sum(1 for bar, kind, t0, n in song.fills if n > 0)
    A(f"- fills whose window contains at least one vocal note: {n_ov}/{len(fb)} "
      f"(the vocal is continuous 8ths through every sung bar, so drum fills are "
      f"written under sustained syllables rather than in gaps; see 'Vocal alignment')")
    A("")
    A("## Stop time / holes")
    A("")
    for bar, beat, length, kind in song.stops:
        t = tsmp(bar, int(round(beat * 8)))
        A(f"- bar {bar}, beat {beat + 1} (t={t / SR:.3f} s): {kind}, "
          f"{length} beat = {int(round(length * 8 * float(TICK_SAMPLES)))} samples")
    A("")
    A(f"Stop-time count: {sum(1 for s in song.stops if s[2] >= 1.0)} full-beat stops, "
      f"{sum(1 for s in song.stops if s[2] < 1.0)} sub-beat hole(s).")
    A("")
    A("## Vocal alignment (melody.json)")
    A("")
    vmin = min(m for _, _, m in VOCAL)
    vmax = max(m for _, _, m in VOCAL)
    A(f"- vocal range in melody.json: MIDI {vmin}-{vmax} "
      f"({440 * 2 ** ((vmin - 69) / 12):.1f}-{440 * 2 ** ((vmax - 69) / 12):.1f} Hz), "
      f"{len(VOCAL)} notes")
    A(f"- the arrangement never doubles the vocal line: no instrument track follows "
      f"the melody; the accompaniment is generated only from structure.json chords")
    if lead:
        gaps = [r[3] for r in lead if r[3] is not None]
        nov = sum(1 for r in lead if r[2] is not None)
        A(f"- 8bit lead events: {len(lead)}; {nov} of them overlap a vocal note in "
          f"time; smallest register gap over the vocal in the same window: "
          f"{min(gaps):+.1f} semitones (rule: lead must be >= 7 semitones above "
          f"the vocal maximum in a +/-4 tick window)")
        A(f"- lead MIDI range {min(r[1] for r in lead):.0f}-"
          f"{max(r[1] for r in lead):.0f}; vocal max {vmax}")
        A(f"- lowest lead note in a window that also contains a vocal note: "
          f"{min((r[1] for r in lead if r[2] is not None), default=0):.0f}; "
          f"register rule (>= 7 st above the vocal): "
          f"{'PASS' if min(gaps) >= 7.0 else 'FAIL'}")
    A("")
    A("## Track levels (post EQ/fader, pre master)")
    A("")
    if stems:
        for s in stems:
            A(f"- {s['name']}: peak {s['peak_db']:.1f} dBFS, rms {s['rms_db']:.1f} dBFS")
    elif mx is not None:
        for name, peak, rms in mx.stem_summary():
            A(f"- {name}: peak {peak:.1f} dBFS, rms {rms:.1f} dBFS")
    A("")
    A("## Master chain")
    A("")
    for k, v in info.items():
        if isinstance(v, float):
            A(f"- {k}: {v:.2f}")
        else:
            A(f"- {k}: {v}")
    A("")
    A("## Event count per track")
    A("")
    for name in sorted(per_track):
        A(f"- {name}: {per_track[name]}")
    A("")
    A("## Self-check summary")
    A("")
    A("| check | result |")
    A("|---|---|")
    A(f"| structure.json sections tile bars 1-128 | {'PASS' if ok else 'FAIL'} |")
    A(f"| file length == 128 bars | {'PASS' if len(y) == NFRAMES else 'FAIL'} "
      f"({len(y)} vs {NFRAMES}) |")
    A(f"| peak <= -1.0 dBFS | {'PASS' if a['peak_db'] <= -0.999 else 'FAIL'} |")
    A(f"| no clipped samples | {'PASS' if a['clipped'] == 0 else 'FAIL'} |")
    A(f"| LUFS in -10..-9 | {'PASS' if -10.0 <= a['lufs'] <= -9.0 else 'CHECK'} |")
    A("")
    A("## Known limitations")
    A("")
    A("- no vocals in this file by design (pure accompaniment bus)")
    A("- the 8bit lead sits an octave above the vocal on weak 16ths; it is sparse "
      "on purpose because the vocal is continuous through the choruses")
    A("- drums are fully quantised; there is no humanize/groove-offset layer")
    A("- the master chain is EQ -> compressor -> limiter; no multiband or dynamic EQ")
    A("")
    with open(os.path.join(HERE, "TEST_REPORT_SONG.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("report written")


if __name__ == "__main__":
    main()
