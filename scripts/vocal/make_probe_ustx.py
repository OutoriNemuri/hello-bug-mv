
# -*- coding: utf-8 -*-
"""Generate a minimal OpenUTAU .ustx probe project.

Strategy: reuse the header (expressions / exp_selectors) of an existing real
.ustx file produced by OpenUTAU itself, then write our own time signature,
tempo, tracks and voice parts. This guarantees the YAML schema matches the
target OpenUTAU version.
"""
import io, os, sys, datetime

REF = r"C:\Users\Akamaru\Documents\OpenUtau\Backups\Untitled-autosave.ustx"
OUT = r"D:\Workspace\vocaloid-song\ustx\probe.ustx"
SINGER = "重音テト OU用日本語統合ライブラリー"
PHONEMIZER = "OpenUtau.Plugin.Builtin.JapanesePresampPhonemizer"
RENDERER = "WORLDLINE-R"
BPM = 168
TPB = 480  # ticks per beat

# (position_ticks, duration_ticks, midi_tone, lyric)
NOTES = [
    (0,    480, 71, "は"),   # B4
    (480,  480, 73, "ろ"),   # C#5
    (960,  960, 74, "ー"),   # D5
    (1920, 480, 76, "ば"),   # E5
    (2400, 480, 78, "ぐ"),   # F#5
    (2880, 960, 76, "は"),   # E5
    (3840, 960, 71, "ろ"),   # B4
]

def load_header():
    with io.open(REF, "r", encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    cut = None
    for i, ln in enumerate(lines):
        if ln.startswith("time_signatures:"):
            cut = i
            break
    if cut is None:
        raise SystemExit("time_signatures not found in reference")
    return lines[:cut]

def note_block(pos, dur, tone, lyric):
    return f"""  - position: {pos}
    duration: {dur}
    tone: {tone}
    lyric: {lyric}
    pitch:
      data:
      - {{x: -40, y: 0, shape: io}}
      - {{x: 40, y: 0, shape: io}}
      snap_first: true
    vibrato: {{length: 0, period: 175, depth: 25, in: 10, out: 10, shift: 0, drift: 0, vol_link: 100}}
    tuning: 0
    phoneme_expressions: []
    phoneme_overrides: []
"""

def main():
    header = load_header()
    out = []
    out.append("\n".join(header))
    out.append("time_signatures:")
    out.append("- bar_position: 0")
    out.append("  beat_per_bar: 4")
    out.append("  beat_unit: 4")
    out.append("tempos:")
    out.append("- position: 0")
    out.append(f"  bpm: {BPM}")
    out.append("tracks:")
    out.append(f"- singer: {SINGER}")
    out.append(f"  phonemizer: {PHONEMIZER}")
    out.append("  renderer_settings:")
    out.append(f"    renderer: {RENDERER}")
    out.append("  track_name: Teto")
    out.append("  track_color: Green")
    out.append("  mute: false")
    out.append("  solo: false")
    out.append("  volume: 0")
    out.append("  pan: 0")
    out.append("  track_expressions: []")
    out.append("  voice_color_names:")
    out.append('  - ""')
    out.append("voice_parts:")
    out.append("- duration: 9600")
    out.append("  name: Probe")
    out.append('  comment: ""')
    out.append("  track_no: 0")
    out.append("  position: 0")
    out.append("  notes:")
    for (p, d, t, ly) in NOTES:
        out.append(note_block(p, d, t, ly).rstrip("\n"))
    txt = "\n".join(out) + "\n"
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("wrote", OUT, len(txt), "bytes,", len(NOTES), "notes")

if __name__ == "__main__":
    main()
