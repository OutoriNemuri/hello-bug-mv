
import sys, numpy as np
sys.path.insert(0, r"D:\Workspace\vocaloid-song\scripts\arrange")
import build_song as B, dsp
song=B.build()
y,mx,info=B.render_range(song,119,128,pre_bars=0,post_bars=0)
print("info", info)
print("peak", float(np.max(np.abs(y))), "dtype", y.dtype, "shape", y.shape)
print("first nonzero", np.nonzero(np.abs(y).sum(1))[0][:5])
y2,_,info2=B.render_range(song,119,128,pre_bars=0,post_bars=0,target_lufs=None)
print("no-target peak", dsp.peak_db(y2), info2)
