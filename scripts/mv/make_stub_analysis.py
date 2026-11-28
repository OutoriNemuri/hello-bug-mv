
import json, math, os
import numpy as np

OUT = r"D:\Workspace\vocaloid-song\mv\analysis"
os.makedirs(OUT, exist_ok=True)

BPM = 168.0
SPB = 60.0 / BPM
BAR = 4 * SPB
NBARS = 128
DUR = NBARS * BAR

# sections from docs/PLAN.md (1-indexed bars)
SEC = [
 (1,  8,  "intro",        "intro",        "8bit arp + heartbeat kick, title slam"),
 (9,  24, "A1 (A-melo)",  "verse",        "E.Piano/FM arpeggio, weak drums, restrained"),
 (25, 32, "B1 (B-melo)",  "pre-chorus",   "distorted guitar, 8th chug, snare build"),
 (33, 48, "C1 (sabi)",    "chorus",       "full band + future bass sub, type bursts"),
 (49, 56, "Interlude",    "interlude",    "chorus motif variation (8bit), glitch"),
 (57, 72, "A2",           "verse",        "A1 thickened: double vocal + strings pad"),
 (73, 80, "B2",           "pre-chorus",   "lift: raised chords, riser, half-bar no drums"),
 (81, 96, "C2",           "chorus",       "chorus 2 with harmony + stutter"),
 (97, 104,"Bridge",       "bridge",       "vocal + heartbeat + e.piano only, dead stop"),
 (105,120,"C3 (modulation)","chorus",     "up a whole tone to C# minor, full band + cyan"),
 (121,128,"Outro",        "outro",        "a cappella theme + tape stop, last 'hello'"),
]

beats = [round(i * SPB, 6) for i in range(NBARS * 4 + 1)]
bars = []
for n in range(1, NBARS + 1):
    t0 = (n - 1) * BAR
    bars.append({"index": n, "start": round(t0, 6), "end": round(t0 + BAR, 6),
                 "pickup": False, "beats": 4})
sections = []
for i, (b0, b1, name, label, character) in enumerate(SEC):
    t0 = (b0 - 1) * BAR
    t1 = b1 * BAR
    sections.append({"index": i, "name": name, "start": round(t0, 6), "end": round(t1, 6),
                     "label": label, "group": label, "bars": [b0, b1],
                     "bar_count": b1 - b0 + 1, "character": character})

downbeats = [round((n - 1) * BAR, 6) for n in range(1, NBARS + 1)]

audio = {
    "source": "stub (no audio yet; generated from docs/PLAN.md tempo grid)",
    "generator": "scripts/mv/make_stub_analysis.py",
    "stub": True,
    "duration": round(DUR, 6),
    "sr": 48000, "analysis_sr": 24000,
    "frames_30fps": int(round(DUR * 30)),
    "music_start": 0.0, "music_cut": round(DUR, 6), "tail_end": round(DUR, 6),
    "bpm": BPM,
    "tempo": {"bpm": BPM, "bpm_definition": "fixed 168 BPM from the plan (no detection)", "drift": "none"},
    "meter": "4/4",
    "beat_tracking": {"note": "synthetic exact grid"},
    "downbeat_info": {"assumed_meter": "4/4", "winning_phase": 0,
                      "phase_definition": "downbeat = beats[k] with k % 4 == 0"},
    "beats": beats, "beats_smooth": beats, "downbeats": downbeats, "bars": bars,
    "sections_method": "hand-written from docs/PLAN.md section table",
    "sections": sections,
    "impacts": [{"t": round((b - 1) * BAR, 6), "strength": 1.0, "kind": "downbeat", "label": lab}
                for (b, _b1, _n, lab, _c) in SEC],
    "onsets_strong": [], "vocal_activity": [], "stops": [],
}
with open(os.path.join(OUT, "audio.json"), "w", encoding="utf-8") as f:
    json.dump(audio, f, ensure_ascii=False)
with open(os.path.join(OUT, "envelope_30fps.json"), "w", encoding="utf-8") as f:
    json.dump(audio, f, ensure_ascii=False)

# ---- envelope: section-shaped synthetic energy, only used by scenes that react to loudness
fps = 30
n = int(round(DUR * fps)) + 2
tt = np.arange(n) / fps
energy = np.zeros(n)
for (b0, b1, _n, lab, _c) in SEC:
    t0, t1 = (b0 - 1) * BAR, b1 * BAR
    base = {"intro": .35, "verse": .45, "pre-chorus": .65, "chorus": .95,
            "interlude": .7, "bridge": .3, "outro": .4}[lab]
    m = (tt >= t0) & (tt < t1)
    if m.sum():
        energy[m] = base
beat_phase = np.exp(-6.0 * np.mod(tt, SPB))
energy = np.clip(energy * (0.75 + 0.35 * beat_phase), 0, 1)
rms = 10 * np.log10(1e-4 + energy) + 60
env = {"fps": fps, "duration": round(DUR, 6),
       "rms": np.round(rms, 3).tolist(),
       "low": np.round(energy * 0.9, 4).tolist(),
       "mid": np.round(energy * 0.6, 4).tolist(),
       "high": np.round(energy * 0.35, 4).tolist(),
       "onset": np.round(beat_phase, 4).tolist(),
       "vocal": np.round(np.clip(energy * 0.8, 0, 1), 4).tolist()}
with open(os.path.join(OUT, "envelope_30fps.json"), "w", encoding="utf-8") as f:
    json.dump(env, f)

print("audio.json bars=%d beats=%d sections=%d duration=%.3f" % (len(bars), len(beats), len(sections), DUR))
