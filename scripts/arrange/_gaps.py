
import sys, json
sys.path.insert(0, r"D:\Workspace\vocaloid-song\scripts\arrange")
import build_song as B
# vocal coverage per bar (ticks 0..32)
rows=[]
for bar in range(1,129):
    occ=[0]*32
    for s,e,m in B.VOCAL:
        for t in range(max(s,(bar-1)*32), min(e,bar*32)):
            occ[t-(bar-1)*32]=1
    gaps=[]
    i=0
    while i<32:
        if not occ[i]:
            j=i
            while j<32 and not occ[j]: j+=1
            if j-i>=3: gaps.append((i,j))
            i=j
        else: i+=1
    if gaps: rows.append((bar,B.BARS[bar][0],gaps))
print("bars with gaps>=3 ticks:", len(rows))
from collections import Counter
c=Counter(b for b,_,_ in rows)
for bar,sec,g in rows[:40]: print(bar,sec,g)
print("...")
for bar,sec,g in rows[-20:]: print(bar,sec,g)
