# -*- coding: utf-8 -*-
import io, json, re
KAN = r"D:\Workspace\vocaloid-song\score\lyrics_kana.txt"
SMALL="ゃゅょぁぃぅぇぉゎ"
def split(t):
    out=[]; i=0
    while i < len(t):
        ch=t[i]
        if ch in " 　\t": out.append("|"); i+=1; continue
        if ch=="ー": out.append("ー"); i+=1; continue
        nxt=t[i+1] if i+1<len(t) else ""
        if nxt and nxt in SMALL: out.append(ch+nxt); i+=2; continue
        out.append(ch); i+=1
    return out
secs={}; cur=None
for raw in io.open(KAN,encoding="utf-8"):
    s=raw.strip()
    if not s or s.startswith("#"): continue
    m=re.match(r"^\[(\w+)\]$",s)
    if m: cur=m.group(1); secs[cur]=[]; continue
    if cur: secs[cur].append(s)
res={}
for sec,lines in secs.items():
    res[sec]=[]
    for ln in lines:
        toks=split(ln)
        chunks=[]; buf=[]
        for tk in toks:
            if tk=="|":
                if buf: chunks.append(buf); buf=[]
            else: buf.append(tk)
        if buf: chunks.append(buf)
        n=sum(len(c) for c in chunks)
        res[sec].append({"chunks":chunks,"n":n})
    print(sec, [x["n"] for x in res[sec]])
json.dump(res, io.open(r"D:\Workspace\vocaloid-song\score\lyrics_kana.json","w",encoding="utf-8"), ensure_ascii=False, indent=0)
print("total notes:", sum(sum(x["n"] for x in v) for v in res.values()))
