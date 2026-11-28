import json
p = r"D:\Workspace\vocaloid-song\ustx\hello_bug_vocal.ustx"
d = json.load(open(p, encoding="utf-8"))
parts = d["voice_parts"]
print("parts", len(parts), "keys", list(d.keys()))
notes = parts[0]["notes"]
print("notes", len(notes), "example", json.dumps(notes[0], ensure_ascii=False))
# detect overlap (notes are relative to part position? check part keys)
print("part keys", {k: (v if not isinstance(v,(list,dict)) else type(v).__name__) for k,v in parts[0].items()})
ns = sorted(notes, key=lambda n: n["position"])
ov = 0
for a,b in zip(ns, ns[1:]):
    if a["position"] + a["duration"] > b["position"]:
        ov += 1
        if ov <= 8:
            print("overlap:", a["position"], a["duration"], a["lyric"], "->", b["position"], b["lyric"], "by", a["position"]+a["duration"]-b["position"])
print("total overlaps", ov)
# gaps stats
gaps = [b["position"] - (a["position"]+a["duration"]) for a,b in zip(ns, ns[1:])]
import collections
print("gap hist", collections.Counter(gaps).most_common(8))
