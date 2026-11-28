import io, re, sys
p = r"D:\Workspace\vocaloid-song\ustx\hello_bug_vocal.ustx"
txt = io.open(p, encoding="utf-8").read().splitlines()
pos = None; dur = None; notes=[]
for ln in txt:
    m = re.match(r"  - position: (\d+)", ln)
    if m: pos = int(m.group(1)); dur=None; continue
    m = re.match(r"    duration: (\d+)", ln)
    if m: dur = int(m.group(1)); notes.append((pos,dur)); continue
notes.sort()
ov = [(a,b) for a,b in zip(notes, notes[1:]) if a[0]+a[1] > b[0]]
print("notes", len(notes), "overlaps", len(ov))
print("first 3", notes[:3], "last", notes[-1])
gaps = [b[0]-(a[0]+a[1]) for a,b in zip(notes, notes[1:])]
import collections
print("gap hist", collections.Counter(gaps).most_common(6))
print("zero-gap notes", sum(1 for g in gaps if g==0))
