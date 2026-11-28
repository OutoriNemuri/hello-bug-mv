
import wave, numpy as np
p = r"D:\Workspace\vocaloid-song\audio\vocal_raw.wav"
w = wave.open(p,'rb')
n = w.getnframes(); ch = w.getnchannels(); sw = w.getsampwidth(); sr = w.getframerate()
print("sr", sr, "ch", ch, "sw", sw, "dur", n/sr)
data = np.frombuffer(w.readframes(n), dtype='<i2').astype(np.float32)/32768.0
if ch>1: data = data.reshape(-1, ch).mean(axis=1)
print("peak dBFS", 20*np.log10(np.max(np.abs(data))+1e-9))
print("rms dBFS", 20*np.log10(np.sqrt(np.mean(data**2))+1e-9))
# per 10s window rms
for i in range(0, len(data), sr*10):
    seg = data[i:i+sr*10]
    print(f"{i/sr:6.1f}s rms {20*np.log10(np.sqrt(np.mean(seg**2))+1e-9):7.2f} dBFS peak {20*np.log10(np.max(np.abs(seg))+1e-9):7.2f}")
# silence ratio (below -60dB in 10ms frames)
fr = sr//100
m = len(data)//fr
r = np.sqrt(np.mean(data[:m*fr].reshape(m,fr)**2, axis=1))
print("frames silent(-60dB):", float(np.mean(r<0.001)))
