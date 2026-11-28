
import sys, os, time
sys.path.insert(0, r"D:\Workspace\vocaloid-song\scripts\arrange")
import build_song as B, mixer, dsp
from dsp import SR
song = B.build()
base = B.tsmp(33,0); n = B.tsmp(35,0)-base
print("n", n, flush=True)
mx = mixer.Mixer(n, SR)
for name, kw in B.TRACKS: mx.track(name, **kw)
t=time.time(); cnt=0
for track, sample, name, kw, gdb in song.events:
    rel = sample - base
    if rel < -SR or rel >= n: continue
    b = B.synth(name, **kw)
    mx[track].add(b, rel, gdb); cnt+=1
    if cnt % 40 == 0: print("events", cnt, round(time.time()-t,1), flush=True)
print("synth done", cnt, round(time.time()-t,1), flush=True)
t=time.time()
y = mx.render(target_lufs=-9.5, ceiling_db=-1.0, target_peak_db=-1.0, fade_out_s=0.35)
print("render done", round(time.time()-t,1), y.shape, mx.info, flush=True)
