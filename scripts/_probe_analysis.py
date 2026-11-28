import json,io,os
p=r"D:\Workspace\ref\vocaloid-style-mv-pipeline\examples\zanko\analysis\audio.json"
d=json.load(io.open(p,encoding="utf-8"))
def walk(o,pre="",depth=0):
    if depth>2: return
    if isinstance(o,dict):
        for k,v in o.items():
            if isinstance(v,list):
                print(pre+k, "list len", len(v), "sample:", json.dumps(v[:2],ensure_ascii=False)[:220])
            elif isinstance(v,dict):
                print(pre+k, "dict keys:", list(v.keys())[:12])
                walk(v,pre+k+".",depth+1)
            else:
                print(pre+k,"=",str(v)[:80])
walk(d)
print("---- size", os.path.getsize(p))
