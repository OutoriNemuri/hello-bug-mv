import wave, numpy as np
p = r"D:\Workspace\vocaloid-song\audio\inst_master.wav"
w = wave.open(p,'rb'); n=w.getnframes(); ch=w.getnchannels(); sw=w.getsampwidth(); sr=w.getframerate()
print("sr",sr,"ch",ch,"sw",sw,"dur",n/sr,"bytes",n*ch*sw)
raw = w.readframes(n)
b = np.frombuffer(raw, dtype=np.uint8).reshape(-1,3).astype(np.int32)
v = (b[:,0] | (b[:,1]<<8) | (b[:,2]<<16))
v = np.where(v>=1<<23, v-(1<<24), v).astype(np.float32)/(1<<23)
v = v.reshape(-1,ch).mean(axis=1)
print("peak dBFS %.2f" % (20*np.log10(np.max(np.abs(v))+1e-9)))
print("rms dBFS %.2f" % (20*np.log10(np.sqrt(np.mean(v.astype(np.float64)**2))+1e-9)))
for i in range(0, len(v), sr*10):
    seg=v[i:i+sr*10]
    print("%6.1fs rms %6.2f peak %6.2f" % (i/sr, 20*np.log10(np.sqrt(np.mean(seg.astype(np.float64)**2))+1e-9), 20*np.log10(np.max(np.abs(seg))+1e-9)))
