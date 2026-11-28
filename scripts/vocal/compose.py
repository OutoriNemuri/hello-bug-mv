# -*- coding: utf-8 -*-
"""Compose the vocal melody and emit an OpenUTAU .ustx + melody.json.

Design:
 - lyrics split into chunks (breath after each chunk) from score/lyrics_kana.json
 - each line occupies 2 bars (8 beats at 168 BPM, 4/4), quarter = 1 beat
 - rhythm: per-chunk span split into 0.25-beat grid, last note of chunk absorbs remainder
 - pitch: per line a few anchor scale-degrees (letters a=..=B3 natural minor),
   linear interpolation to the exact note count, then snap to scale
 - chord tones snap on strong beats
"""
import io, json, re, os, math

ROOT = r"D:\Workspace\vocaloid-song"
KANA = os.path.join(ROOT, "score", "lyrics_kana.json")
STRUCT = os.path.join(ROOT, "score", "structure.json")
REF = r"C:\Users\Akamaru\Documents\OpenUtau\Backups\Untitled-autosave.ustx"
OUT_USTX = os.path.join(ROOT, "ustx", "hello_bug_vocal.ustx")
OUT_MEL = os.path.join(ROOT, "score", "melody.json")

SINGER = "重音テト OU用日本語統合ライブラリー"
PHONEMIZER = "OpenUtau.Plugin.Builtin.JapanesePresampPhonemizer"
RENDERER = "WORLDLINE-R"
BPM = 168
TPB = 480
BEATS_PER_LINE = 8.0

SCALE = [0, 2, 3, 5, 7, 8, 10]   # B natural minor
BASE_MIDI = 59                    # B3

def deg2midi(k):
    k = int(round(k))
    return BASE_MIDI + 12 * (k // 7) + SCALE[k % 7]

def letter2deg(ch):
    if isinstance(ch, int):
        return ch
    return ord(ch) - ord('a')

def snap_scale(midi, prefer=None):
    # quantize to nearest pitch in B natural minor
    best = None
    for octv in range(-2, 4):
        for s in SCALE:
            cand = BASE_MIDI + 12 * octv + s
            d = abs(cand - midi)
            if best is None or d < best[0]:
                best = (d, cand)
    return best[1]

def interpolate(anchors, n):
    """anchors: list of degree ints. Return n degrees interpolated linearly."""
    if n == 1:
        return [anchors[0]]
    seg = len(anchors) - 1
    out = []
    for i in range(n):
        t = i / (n - 1) * seg
        j = min(int(t), seg - 1)
        f = t - j
        v = anchors[j] * (1 - f) + anchors[j + 1] * f
        out.append(v)
    return out

# ---------------- melody: per line anchors ----------------
# registers: verse ~ c..g (D4..A4), chorus ~ e..k (F#4..C#5)
MEL = {
 "Intro": [[2, 4]],                                  # はろー (whisper)
 "A1": [
   [2, 4, 3, 2], [2, 4, 6, 4, 2], [2, 4, 6, 3], [3, 5, 4, 2],
   [2, 4, 5, 4, 2], [3, 5, 6, 4, 2], [4, 6, 5, 3], [2, 4, 6, 5, 2],
 ],
 "B1": [
   [4, 6, 7, 6, 4], [5, 7, 6, 4], [4, 6, 7, 9, 7], [4, 6, 5, 4],
 ],
 "C1": [
   [4, 5, 7, 6, 4], [6, 7, 9, 7, 6], [4, 5, 7, 5, 4], [6, 5, 4, 2, 4],
   [4, 7, 9, 7, 4], [6, 7, 8, 6, 4], [4, 5, 7, 6, 5], [6, 7, 9, 8, 4],
 ],
 "A2": [
   [3, 5, 4, 3, 2], [2, 4, 6, 4, 2], [2, 4, 6, 3, 2], [4, 5, 4, 2],
   [3, 5, 6, 4, 2], [4, 6, 5, 3], [4, 5, 6, 4, 2], [3, 5, 4, 2],
 ],
 "B2": [
   [4, 6, 7, 6, 4], [5, 7, 9, 7], [4, 6, 7, 6, 4], [4, 6, 5, 4],
 ],
 "C2": [
   [4, 5, 7, 6, 4], [6, 7, 9, 7, 6], [4, 5, 7, 5, 4], [6, 5, 4, 2, 4],
   [4, 7, 9, 7, 4], [6, 7, 8, 6, 4], [4, 5, 7, 6, 5], [6, 7, 9, 8, 4],
 ],
 "Bridge": [
   [5, 7, 5, 7], [9, 11, 9], [7, 9, 11, 9, 7], [6, 7, 5],
 ],
 "C3": [
   [4, 5, 7, 6, 4], [6, 7, 9, 7, 6], [4, 5, 7, 6, 4], [6, 5, 4, 3, 4],
   [4, 7, 9, 8, 4], [6, 7, 8, 6, 4], [4, 5, 7, 6, 5], [6, 7, 9, 9, 4],
 ],
 "Outro": [[7, 5, 2], [4, 5, 4]],
}

# section -> (first line start bar, transpose semitones)
SEC = {
 "Intro": (7, 0),
 "A1": (9, 0),
 "B1": (25, 0),
 "C1": (33, 0),
 "A2": (57, 0),
 "B2": (73, 0),
 "C2": (81, 0),
 "Bridge": (97, 0),
 "C3": (105, 2),
 "Outro": (122, 0),
}

NOTE_PC = {"C":0,"C#":1,"Db":1,"D":2,"D#":3,"Eb":3,"E":4,"F":5,"F#":6,"Gb":6,
           "G":7,"G#":8,"Ab":8,"A":9,"A#":10,"Bb":10,"B":11}

def chord_pcs(name):
    """Parse chord symbol -> pitch classes (root, third, fifth, +7th/sus)."""
    m = re.match(r"^([A-G][#b]?)(.*)$", name)
    root = NOTE_PC[m.group(1)]
    qual = m.group(2)
    if qual.startswith("m") and not qual.startswith("maj"):
        third = 3
    elif qual.startswith("sus4"):
        third = 5
    elif qual.startswith("sus2"):
        third = 2
    elif qual.startswith("dim"):
        third = 3
    elif qual.startswith("aug"):
        third = 4
    else:
        third = 4
    fifth = 6 if (qual.startswith("dim") or "b5" in qual) else (8 if qual.startswith("aug") or "#5" in qual else 7)
    pcs = [root % 12, (root + third) % 12, (root + fifth) % 12]
    if qual.endswith("7") or "7" in qual:
        pcs.append((root + 10) % 12 if not qual.startswith("maj") else (root + 11) % 12)
    return pcs

def rhythm_for_chunks(chunks, span=BEATS_PER_LINE):
    """Return list of durations (in beats, multiple of 0.25) matching chunk notes."""
    nc = len(chunks)
    breath = 0.25 if nc > 1 else 0.0
    avail = span - breath * (nc - 1)
    total = sum(len(c) for c in chunks)
    # allocate spans proportional to note count, snapped to 0.25
    raw = [avail * len(c) / total for c in chunks]
    spans = [max(0.25, round(r * 4) / 4.0) for r in raw]
    diff = round((avail - sum(spans)) * 4)
    i = 0
    while diff != 0:
        j = i % nc
        step = 0.25 if diff > 0 else -0.25
        if spans[j] + step >= 0.25:
            spans[j] += step
            diff += -1 if diff > 0 else 1
        i += 1
        if i > 1000:
            break
    out = []
    for c, sp in zip(chunks, spans):
        n = len(c)
        durs = [max(0.25, round((sp / n) * 4) / 4.0) for _ in range(n)]
        # fix last to absorb remainder
        diff2 = round((sp - sum(durs)) * 4)
        durs[-1] = max(0.25, durs[-1] + diff2 / 4.0)
        out.append(durs)
    return out

def main():
    kana = json.load(io.open(KANA, encoding="utf-8"))
    struct = json.load(io.open(STRUCT, encoding="utf-8"))
    secinfo = {s["name"]: s for s in struct["sections"]}

    notes = []
    melody_dump = {}
    for sec, (startbar, transp) in SEC.items():
        lines = kana.get(sec, [])
        anchors_all = MEL[sec]
        assert len(lines) == len(anchors_all), (sec, len(lines), len(anchors_all))
        sec_struct = secinfo[sec]
        chords = sec_struct["chords"]
        melody_dump[sec] = []
        for li, (ln, anchors) in enumerate(zip(lines, anchors_all)):
            chunks = ln["chunks"]
            flat = [n for c in chunks for n in c]
            n = len(flat)
            base_bar = startbar + 2 * li
            # chord per bar
            pos_beats = base_bar*4 + 0
            degs = interpolate([letter2deg(a) for a in anchors], n)
            durs_by_chunk = rhythm_for_chunks(chunks)
            idx = 0
            beat = 0.0
            line_notes = []
            for ci, (c, durs) in enumerate(zip(chunks, durs_by_chunk)):
                for k, lyric in enumerate(c):
                    d = degs[idx]
                    midi = snap_scale(int(round(deg2midi(d))))
                    # chord tone snap on beat boundaries
                    abs_beat = beat
                    bar_in_sec = int(abs_beat // 4)
                    chord = chords[min(bar_in_sec, len(chords)-1)]
                    pcs = chord_pcs(chord)
                    if abs_beat % 1.0 == 0:  # on a beat
                        if midi % 12 not in pcs:
                            cands = []
                            for dd in (-2, -1, 1, 2):
                                m2 = midi + dd
                                if m2 % 12 in pcs and snap_scale(m2) == m2:
                                    cands.append((abs(dd), m2))
                            if cands:
                                midi = min(cands)[1]
                    midi += transp
                    dur = durs[k]
                    line_notes.append({"pos_beat": beat, "dur": dur, "midi": midi, "lyric": lyric})
                    beat += dur
                    idx += 1
                if ci < len(chunks) - 1:
                    beat += 0.25
            melody_dump[sec].append({"bar": base_bar, "text": "".join(flat), "notes": line_notes})
            for nn in line_notes:
                pos = int(round(((base_bar - 1) * 4 + nn["pos_beat"]) * TPB))
                dur = max(TPB // 4, int(round(nn["dur"] * TPB)))
                notes.append((pos, dur, nn["midi"], nn["lyric"]))

    notes.sort(key=lambda z: z[0])
    # header from reference
    lines = io.open(REF, encoding="utf-8-sig").read().splitlines()
    cut = next(i for i, ln in enumerate(lines) if ln.startswith("time_signatures:"))
    head = lines[:cut]
    total_ticks = 128 * 4 * TPB
    out = []
    out.extend(head)
    out += ["time_signatures:", "- bar_position: 0", "  beat_per_bar: 4", "  beat_unit: 4",
            "tempos:", "- position: 0", f"  bpm: {BPM}", "tracks:",
            f"- singer: {SINGER}", f"  phonemizer: {PHONEMIZER}", "  renderer_settings:",
            f"    renderer: {RENDERER}", "  track_name: Teto", "  track_color: Green",
            "  mute: false", "  solo: false", "  volume: 0", "  pan: 0",
            "  track_expressions: []", "  voice_color_names:", '  - ""', "voice_parts:",
            f"- duration: {total_ticks}", "  name: Vocal", '  comment: ""', "  track_no: 0",
            "  position: 0", "  notes:"]
    for (p, d, t, ly) in notes:
        out.append(f"""  - position: {p}
    duration: {d}
    tone: {t}
    lyric: {ly}
    pitch:
      data:
      - {{x: -40, y: 0, shape: io}}
      - {{x: 40, y: 0, shape: io}}
    snap_first: true
    vibrato: {{length: {0 if d < TPB else 60}, period: 175, depth: 18, in: 12, out: 18, shift: 0, drift: 0, vol_link: 100}}
    tuning: 0
    phoneme_expressions: []
    phoneme_overrides: []""")
    os.makedirs(os.path.dirname(OUT_USTX), exist_ok=True)
    io.open(OUT_USTX, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    json.dump(melody_dump, io.open(OUT_MEL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("notes:", len(notes), "ustx:", OUT_USTX, "bytes:", os.path.getsize(OUT_USTX))
    # sanity: last note end time
    last = notes[-1]
    print("last note bar:", round(last[0] / (4 * TPB) + 1, 2), "end sec:", round((last[0]+last[1])/TPB * 60/BPM, 2))

if __name__ == "__main__":
    main()
