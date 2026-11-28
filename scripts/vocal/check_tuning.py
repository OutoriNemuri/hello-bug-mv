import wave, numpy as np
def rd(p):
    w = wave.open(p,'rb'); n=w.getnframes(); ch=w.getnchannels(); sw=w.getsampwidth(); sr=w.getframerate()
    raw = w.readframes(n)
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1,3).astype(np.int32)
        v = (b[:,0] | (b[:,1]<<8) | (b[:,2]<<16)); v = np.where(v>=1<<23, v-(1<<24), v).astype(np.float32)/(1<<23)
    else:
        v = np.frombuffer(raw, dtype=np.int16).astype(np.float32)/32768.0
    return v.reshape(-1,ch), sr
a, sr1 = rd(r"D:\Workspace\vocaloid-song\audio\vocal_raw.wav")
b, sr2 = rd(r"D:\Workspace\vocaloid-song\audio\vocal_tuned.wav")
print("raw", a.shape, sr1, "tuned", b.shape, sr2)
secs = [("Intro",0,11.429),("A1",11.429,34.286),("B1",34.286,45.714),("C1",45.714,68.571),
        ("A2",80.0,102.857),("B2",102.857,114.286),("C2",114.286,137.143),
        ("Bridge",137.143,148.571),("C3",148.571,171.429),("Outro",171.429,182.857)]
print(f"{'sec':9s} {'rms raw':>8s} {'rms tun':>8s} {'d':>6s} {'cent raw':>9s} {'cent tun':>9s}")
def cent(x, sr):
    X = np.abs(np.fft.rfft(x.astype(np.float64)))
    f = np.fft.rfftfreq(len(x), 1/sr)
    return float(np.sum(f*X)/max(np.sum(X),1e-9))
for name,s0,s1 in secs:
    i,j = int(s0*sr1), int(s1*sr1)
    x = a[i:j].mean(axis=1); y = b[i:j].mean(axis=1)
    rx = 20*np.log10(np.sqrt(np.mean(x.astype(np.float64)**2))+1e-12)
    ry = 20*np.log10(np.sqrt(np.mean(y.astype(np.float64)**2))+1e-12)
    print(f"{name:9s} {rx:8.2f} {ry:8.2f} {ry-rx:6.2f} {cent(x,sr1):9.0f} {cent(y,sr2):9.0f}")
print("peak raw %.2f tuned %.2f" % (20*np.log10(np.max(np.abs(a))+1e-12), 20*np.log10(np.max(np.abs(b))+1e-12)))
