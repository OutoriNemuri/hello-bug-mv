
import json
m = json.load(open(r"D:\Workspace\vocaloid-song\score\melody.json", encoding="utf-8"))
print("sections:", list(m.keys()))
tot = 0
for k, lines in m.items():
    n = sum(len(l["notes"]) for l in lines)
    tot += n
    bars = sorted({l["bar"] for l in lines})
    print(f"{k}: lines={len(lines)} notes={n} bars={bars[:3]}..{bars[-3:]}")
print("total notes", tot)
k0 = list(m)[0]
print(json.dumps(m[k0][0], ensure_ascii=False)[:600])
# per-bar density and gaps for first section
for k in ["Intro","A1","B1","C1"]:
    if k not in m: continue
    for line in m[k][:4]:
        ns = line["notes"]
        print(k, "bar", line["bar"], repr(line["text"])[:30], "n=", len(ns),
              "pos", [round(n["pos_beat"],2) for n in ns][:8],
              "midi", [n["midi"] for n in ns][:8], "dur", [n["dur"] for n in ns][:4])
