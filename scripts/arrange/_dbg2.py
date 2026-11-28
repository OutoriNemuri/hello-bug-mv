
import sys, wave, numpy as np
sys.path.insert(0, r"D:\Workspace\vocaloid-song\scripts\arrange")
import dsp
p = r"D:\Workspace\vocaloid-song\audio\preview_chorus_32bars.wav"
w = wave.open(p); n=w.getnframes(); ch=w.getnchannels(); sw=w.getsampwidth()
raw = w.readframes(n); w.close()
b = np.frombuffer(raw, dtype=np.uint8).reshape(-1,3)
v = (b[:,0].astype(np.int32) | (b[:,1].astype(np.int32)<<8) | (b[:,2].astype(np.int32)<<16))
v = np.where(v >= 1<<23, v - (1<<24), v).astype(np.float32)/8388608.0
y = v.reshape(-1,2)
print("frames", n, "sr", w.getframerate(), "dur", n/48000)
print("peak", dsp.peak_db(y), "rms", dsp.rms_db(y), "lufs", dsp.lufs_integrated(y))
print("clipped", int(np.sum(np.abs(y)>=0.999)))
for name, lo, hi, f in dsp.band_energies(y):
    print(f"  {name:11s} {f*100:5.1f}%")
print("centroid", dsp.spectral_centroid(y))
L,R = y[:,0], y[:,1]
print("corr", float(np.corrcoef(L,R)[0,1]))
# grid: find first kick onset in preview at 45.714s -> offset 0 relative bar33
seg = np.abs(y[:2000,0])
print("first samples peak", float(seg.max()))
