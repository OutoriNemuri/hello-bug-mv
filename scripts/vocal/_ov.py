import io, re
p = r"D:\Workspace\vocaloid-song\ustx\hello_bug_vocal.ustx"
lines = io.open(p, encoding="utf-8").read().splitlines()
notes=[]; pos=None
for ln in lines:
    m = re.match(r"  - position: (\d+)", ln)
    if m: pos=int(m.group(1)); continue
    m = re.match(r"    duration: (\d+)", ln)
    if m: notes.append((pos,int(m.group(1))))
    m = re.match(r"    tone: (\d+)", ln)
    if m: notes[-1] += (int(m.group(1)),)
notes.sort()
for a,b in zip(notes, notes[1:]):
    if a[0]+a[1] > b[0]:
        print("A", a, "B", b, "overlap", a[0]+a[1]-b[0])
