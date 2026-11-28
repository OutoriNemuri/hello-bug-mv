import json, os, re

ROOT = r"D:\Workspace\vocaloid-song"
mel = json.load(open(os.path.join(ROOT, "score", "melody.json"), encoding="utf-8"))
inst = json.load(open(os.path.join(ROOT, "score", "structure.json"), encoding="utf-8"))
bpm = inst["bpm"]
spb = 60.0 / bpm

# original japanese lyrics, in singing order
orig = []
for ln in open(os.path.join(ROOT, "lyrics", "lyrics_ja.txt"), encoding="utf-8"):
    ln = ln.strip()
    if not ln or ln.startswith("#") or ln.startswith("//"):
        continue
    ln = re.sub(r"^\[[^\]]*\]\s*", "", ln)   # drop [Intro] style section tags
    if ln:
        orig.append(ln)

SEC_NAMES = ["Intro", "A1", "B1", "C1", "Interlude", "A2", "B2", "C2", "Bridge", "C3", "Outro"]
rows = []
for sec in SEC_NAMES:
    for row in mel.get(sec, []):
        rows.append(row)

print("melody rows:", len(rows), "original lyric lines:", len(orig))
if len(rows) != len(orig):
    print("!! line count mismatch - falling back to kana text")

def ts(sec):
    m = int(sec // 60); s = sec - m * 60
    return "[%02d:%05.2f]" % (m, s)

out = ["[ti:ハロー、バグ]", "[ar:重音テト]", "[al:HELLO, BUG]", "[by:NullP]", "[offset:0]"]
items = []
for i, row in enumerate(rows):
    notes = row["notes"]
    if not notes:
        continue
    t = ((row["bar"] - 1) * 4 + notes[0]["pos_beat"]) * spb
    text = orig[i] if len(orig) == len(rows) else row["text"]
    items.append((t, text))
items.sort(key=lambda x: x[0])
for t, text in items:
    out.append(ts(t) + text)

p = os.path.join(ROOT, "lyrics", "hello_bug.lrc")
open(p, "w", encoding="utf-8").write("\n".join(out) + "\n")
print("wrote", p, len(items), "lines")
