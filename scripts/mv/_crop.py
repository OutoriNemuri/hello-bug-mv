
from PIL import Image
im = Image.open(r"D:\Workspace\vocaloid-song\mv\render\dbg\scene_12_6.png").convert("RGB")
for p in [(960,540),(1100,480),(100,100),(1850,1000),(300,800),(1700,300)]:
    print(p, im.getpixel(p))
st = Image.open(r"D:\Workspace\vocaloid-song\mv\render\stills\probe_0002.png").convert("RGB")
print("--- composited still")
for p in [(960,540),(1100,480),(100,100),(1850,1000),(300,800),(1700,300)]:
    print(p, st.getpixel(p))
