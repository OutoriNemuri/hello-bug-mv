# -*- coding: utf-8 -*-
"""Rewrite the Teto .ustx from melody.json with real tuning:
   - tick-exact notes, no overlaps (durations follow the next note inside a chunk)
   - per-note pitch bends: scoop on phrase start, fall on phrase end
   - varied vibrato (length/period/depth depends on note length and section)
   - small per-note tuning (cents) so repeated notes are not identical
   - voice color (clr) per section: whisper / strain / shout / edge
   - part curves: dyn (dynamics) and pitd (pitch deviation)
"""
import io, json, os, re, sys, hashlib

ROOT = r"D:\Workspace\vocaloid-song"
MEL = os.path.join(ROOT, "score", "melody.json")
REF = r"C:\Users\Akamaru\Documents\OpenUtau\Backups\Untitled-autosave.ustx"
OUT = os.path.join(ROOT, "ustx", "hello_bug_vocal.ustx")
OUT_META = os.path.join(ROOT, "score", "tuning_meta.json")

SINGER = "重音テト OU用日本語統合ライブラリー"
PHONEMIZER = "OpenUtau.Plugin.Builtin.JapanesePresampPhonemizer"
RENDERER = "WORLDLINE-R"
BPM = 168
TPB = 480

# voice colors of the voicebank, in OpenUtau's ordinal sort order
COLORS = ["", "エッジ - Vocal fry", "力み - Strain", "叫び - Shout", "囁き - Whisper", "弱 - Weak", "滑らか - Smooth"]
C_NORMAL, C_EDGE, C_STRAIN, C_SHOUT, C_WHISPER, C_WEAK, C_SMOOTH = range(7)

# per section: voice color + dynamics offset (for the dyn curve) + vibrato scale
SEC_STYLE = {
    "Intro":   dict(color=C_WHISPER, dyn=-45, vib=0.75),
    "A1":      dict(color=C_NORMAL,  dyn=-40, vib=0.85),
    "B1":      dict(color=C_STRAIN,  dyn=-20, vib=1.00),
    "C1":      dict(color=C_STRAIN,  dyn=-6,  vib=1.15),
    "A2":      dict(color=C_NORMAL,  dyn=-36, vib=0.90),
    "B2":      dict(color=C_STRAIN,  dyn=-12, vib=1.05),
    "C2":      dict(color=C_STRAIN,  dyn=-2,  vib=1.15),
    "Bridge":  dict(color=C_WEAK,    dyn=-46, vib=0.80),
    "C3":      dict(color=C_SHOUT,   dyn=-2,  vib=1.20),
    "Outro":   dict(color=C_WHISPER, dyn=-42, vib=0.85),
}


def beats_to_ms(b):
    return b * 60000.0 / BPM


def idx_hash(s, mod):
    h = int(hashlib.md5(s.encode("utf-8")).hexdigest()[:6], 16)
    return h % mod


def build():
    mel = json.load(io.open(MEL, encoding="utf-8"))
    notes = []
    meta = {"notes": 0, "sections": {}}

    for sec, lines in mel.items():
        st = SEC_STYLE[sec]
        meta["sections"][sec] = {"color": COLORS[st["color"]], "dyn": st["dyn"], "lines": len(lines)}
        for line in lines:
            bar = line["bar"]
            base_tick = (bar - 1) * 4 * TPB
            span = 8 * TPB          # two bars per line
            ns = line["notes"]
            if not ns:
                continue
            # cut the line into chunks at the breath gaps of the original melody
            chunks = [[ns[0]]]
            for a, b in zip(ns, ns[1:]):
                if (b["pos_beat"] - (a["pos_beat"] + a["dur"])) >= 0.2:
                    chunks.append([b])
                else:
                    chunks[-1].append(b)
            g = TPB // 8                       # layout grid: 1/8 beat
            breath = int(round(0.125 * TPB))   # breath between chunks
            avail = span - breath * (len(chunks) - 1)
            weights = [sum(n["dur"] for n in c) for c in chunks]
            wsum = sum(weights) or 1.0
            cticks = [max(g, int(round(avail * w / wsum / g)) * g) for w in weights]
            diff = avail - sum(cticks)
            i = 0
            while diff != 0 and i < 4000:
                j = i % len(cticks)
                step = g if diff > 0 else -g
                if cticks[j] + step >= g:
                    cticks[j] += step
                    diff -= step
                i += 1
            cursor = base_tick
            for c, ct in zip(chunks, cticks):
                cw = sum(n["dur"] for n in c) or 1.0
                ticks = [max(g, int(round(ct * n["dur"] / cw / g)) * g) for n in c]
                d2 = ct - sum(ticks)
                k = len(ticks) - 1
                while d2 != 0 and k >= 0:
                    step = g if d2 > 0 else -g
                    if ticks[k] + step >= g:
                        ticks[k] += step
                        d2 -= step
                    else:
                        k -= 1
                pos = cursor
                for k, n in enumerate(c):
                    dur = ticks[k]
                    notes.append(dict(sec=sec, pos=pos, dur=dur, tone=n["midi"], lyric=n["lyric"],
                                      beats=dur / float(TPB), chunk_start=(k == 0),
                                      chunk_end=(k == len(c) - 1), i=len(notes),
                                      color=st["color"], vib=st["vib"], dyn=st["dyn"]))
                    pos += dur
                cursor += ct + breath

    notes.sort(key=lambda z: (z["pos"], z["i"]))
    for a, b in zip(notes, notes[1:]):
        assert a["pos"] + a["dur"] <= b["pos"], (a, b)
    meta["notes"] = len(notes)
    return notes, meta


def pitch_for(n):
    dur_ms = beats_to_ms(n["dur"] / float(TPB))
    pts = []
    if n["chunk_start"]:
        pts.append((-55.0, -5.0, "io"))   # slide up into the syllable
        pts.append((70.0, 0.0, "io"))
    else:
        pts.append((-40.0, 0.0, "io"))
    if n["chunk_end"] and n["beats"] >= 0.75 and dur_ms > 260.0:
        pts.append((dur_ms - 110.0, 0.0, "io"))
        pts.append((dur_ms + 40.0, -7.0, "o"))   # gentle release fall
    elif n["chunk_end"]:
        pts.append((dur_ms + 30.0, -3.0, "o"))
    else:
        pts.append((dur_ms + 30.0, 0.0, "io"))
    return pts


def vibrato_for(n):
    d = n["beats"]
    s = n["vib"]
    if d >= 1.5:
        length, period, depth, fin, fout = 70, 150, 26, 22, 28
    elif d >= 0.75:
        length, period, depth, fin, fout = 60, 162, 20, 28, 32
    elif d >= 0.5:
        length, period, depth, fin, fout = 45, 172, 13, 35, 40
    else:
        length, period, depth, fin, fout = 0, 175, 10, 40, 40
    depth = int(round(depth * s))
    depth = max(5, min(120, depth))
    drift = idx_hash(str(n["i"]) + n["lyric"], 7) - 3
    return dict(length=length, period=period, depth=depth, **{"in": fin, "out": fout},
                shift=idx_hash(n["lyric"], 21), drift=drift, vol_link=100)


def tuning_for(n):
    return idx_hash(n["lyric"] + str(n["tone"]), 13) - 6


def load_head():
    lines = io.open(REF, encoding="utf-8-sig").read().splitlines()
    cut = next(i for i, ln in enumerate(lines) if ln.startswith("time_signatures:"))
    return lines[:cut]


def curve_yaml(name, pairs):
    xs = ", ".join(str(int(x)) for x, _ in pairs)
    ys = ", ".join(str(int(y)) for _, y in pairs)
    return ["  - abbr: " + name, "    xs: [" + xs + "]", "    ys: [" + ys + "]"]


def main():
    notes, meta = build()
    out_path = OUT
    start_tick = 0
    end_tick = 128 * 4 * TPB
    if "--probe" in sys.argv:
        i = sys.argv.index("--probe")
        start_tick = int(sys.argv[i + 1])
        end_tick = int(sys.argv[i + 2])
        out_path = sys.argv[i + 3]
        picked = []
        for n in notes:
            if n["pos"] >= start_tick and n["pos"] < end_tick:
                m = dict(n)
                m["pos"] = n["pos"] - start_tick
                picked.append(m)
        notes = picked
        for n in notes:
            n["sec"] = n["sec"]
        end_tick = max(n["pos"] + n["dur"] for n in notes)
    head = load_head()
    total_ticks = (end_tick - start_tick) if "--probe" in sys.argv else 128 * 4 * TPB
    out = []
    out.extend(head)
    out += ["time_signatures:", "- bar_position: 0", "  beat_per_bar: 4", "  beat_unit: 4",
            "tempos:", "- position: 0", "  bpm: " + str(BPM), "tracks:",
            "- singer: " + SINGER, "  phonemizer: " + PHONEMIZER, "  renderer_settings:",
            "    renderer: " + RENDERER, "  track_name: Teto", "  track_color: Green",
            "  mute: false", "  solo: false", "  volume: 0", "  pan: 0",
            "  track_expressions: []", "  voice_color_names:"]
    for c in COLORS:
        out.append('  - "' + c + '"')
    out += ["voice_parts:",
            "- duration: " + str(total_ticks), "  name: Vocal", '  comment: ""', "  track_no: 0",
            "  position: 0", "  notes:"]

    for n in notes:
        pitch = pitch_for(n)
        v = vibrato_for(n)
        color = n["color"]
        out.append("  - position: %d" % n["pos"])
        out.append("    duration: %d" % n["dur"])
        out.append("    tone: %d" % n["tone"])
        out.append("    lyric: \"%s\"" % n["lyric"])
        out.append("    pitch:")
        out.append("      data:")
        for x, y, sh in pitch:
            out.append("      - {x: %.1f, y: %.1f, shape: %s}" % (x, y, sh))
        out.append("      snap_first: false")
        out.append("    vibrato: {length: %d, period: %d, depth: %d, in: %d, out: %d, shift: %d, drift: %d, vol_link: %d}"
                   % (v["length"], v["period"], v["depth"], v["in"], v["out"], v["shift"], v["drift"], v["vol_link"]))
        out.append("    tuning: %d" % tuning_for(n))
        out.append("    phoneme_expressions:")
        out.append("    - index: 0")
        out.append("      abbr: clr")
        out.append("      value: %d" % color)
        out.append("    phoneme_overrides: []")

    # part curves: dyn (loudness shape) and pitd (cents)
    dyn_pts, pitd_pts = [], []
    cur_dyn = notes[0]["dyn"]
    for a, b in zip(notes, notes[1:]):
        if a["sec"] != b["sec"]:
            dyn_pts.append((a["pos"] + a["dur"] - 60, cur_dyn))
            cur_dyn = b["dyn"]
            dyn_pts.append((b["pos"], cur_dyn))
    dyn_pts.append((notes[-1]["pos"] + notes[-1]["dur"], cur_dyn - 60))
    if dyn_pts[0][0] > 0:
        dyn_pts.insert(0, (0, dyn_pts[0][1]))

    sec_order = [s for s in ["Intro", "A1", "B1", "C1", "A2", "B2", "C2", "Bridge", "C3", "Outro"]]
    first_pos = {}
    for n in notes:
        first_pos.setdefault(n["sec"], n["pos"])
    pitd_pts = []
    for s in sec_order:
        if s in first_pos:
            pitd_pts.append((first_pos[s], 0))
            pitd_pts.append((first_pos[s] + 240, 0))
    # a slow rise through C3 and a drift down at the very end
    end_pos = notes[-1]["pos"] + notes[-1]["dur"]
    pitd_pts.append((end_pos - 480, -20))
    pitd_pts.append((end_pos, -35))

    out.append("  curves:")
    out.extend(curve_yaml("dyn", dyn_pts))
    out.extend(curve_yaml("pitd", pitd_pts))
    out.append("  masked_curves: []")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    io.open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    json.dump(meta, io.open(OUT_META, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("notes", len(notes), "bytes", os.path.getsize(OUT))
    print("colors", {s: COLORS[st["color"]] for s, st in SEC_STYLE.items()})
    print("last end sec", round(end_pos / float(TPB) * 60.0 / BPM, 3))


if __name__ == "__main__":
    main()
