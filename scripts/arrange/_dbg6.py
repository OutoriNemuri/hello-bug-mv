
import sys
sys.path.insert(0, r"D:\Workspace\vocaloid-song\scripts\arrange")
import build_song as B
song=B.build()
base=B.tsmp(119,0); n=B.tsmp(129,0)-base
cnt=0; gains=set()
for track,sample,name,kw,g in song.events:
    rel=sample-base
    if rel < -48000 or rel >= n: continue
    cnt+=1; gains.add(round(g,2))
print("n",n,"events in window",cnt)
print("bars", [(b, B.section_trim(b)) for b in range(119,129)])
print("gains", sorted(gains)[:10], "min", min(gains), "max", max(gains))
print("first ev", song.events[0])
print("max sample", max(e[1] for e in song.events))
