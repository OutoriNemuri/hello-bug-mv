import wave, numpy as np
def rd(p, want24=True):
    w = wave.open(p,'rb'); n=w.getnframes(); ch=w.getnchannels(); sw=w.getsampwidth(); sr=w.getframerate()
    raw = w.readframes(n)
    b = np.frombuffer(raw, dtype=np.uint8).reshape(-1,3).astype(np.int32)
    v = (b[:,0] | (b[:,1]<<8) | (b[:,2]<<16)); v = np.where(v>=1<<23, v-(1<<24), v).astype(np.float32)/(1<<23)
    return v.reshape(-1,ch), sr
fin, sr = rd(r"D:\Workspace\vocaloid-song\audio\final_master.wav")
ins, sr2 = rd(r"C:\Users\Akamaru\AppData\Local\Temp\inst_snapshot.wav")
print(fin.shape, ins.shape, sr, sr2)
n = min(len(fin), len(ins)); fin=fin[:n]; ins=ins[:n]
secs = [("Intro",0,11.429),("A1",11.429,34.286),("B1",34.286,45.714),("C1",45.714,68.571),
        ("Interlude",68.571,80.0),("A2",80.0,102.857),("B2",102.857,114.286),("C2",114.286,137.143),
        ("Bridge",137.143,148.571),("C3",148.571,171.429),("Outro",171.429,182.857)]
def band_rms(x, lo, hi):
    X = np.fft.rfft(x.mean(axis=1).astype(np.float64))
    f = np.fft.rfftfreq(len(x), 1/sr)
    m = (f>=lo)&(f<hi)
    return np.sqrt(np.sum(np.abs(X[m])**2))/len(x)
print(f"{'sec':10s} {'1-4k fin':>9s} {'1-4k inst':>9s} {'ratio dB':>9s} {'rms fin':>8s} {'rms inst':>9s}")
for name,a,b in secs:
    i,j = int(a*sr), int(b*sr)
    bf = band_rms(fin[i:j], 1000, 4000); bi = band_rms(ins[i:j], 1000, 4000)
    rf = 20*np.log10(np.sqrt(np.mean(fin[i:j].astype(np.float64)**2))+1e-12)
    ri = 20*np.log10(np.sqrt(np.mean(ins[i:j].astype(np.float64)**2))+1e-12)
    print(f"{name:10s} {20*np.log10(bf+1e-12):9.2f} {20*np.log10(bi+1e-12):9.2f} {20*np.log10(bf/(bi+1e-12)):9.2f} {rf:8.2f} {ri:9.2f}")
