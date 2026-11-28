import json
d = json.load(open(r"D:\Workspace\vocaloid-song\score\melody.json", encoding="utf-8"))
print(list(d.keys()))
k = "C1"
print(k, d[k][0]["bar"], d[k][0]["text"])
print(json.dumps(d[k][0]["notes"][:6], ensure_ascii=False))
import os
print([p for p in os.listdir(r"D:\Workspace\vocaloid-song\scripts\vocal")])
