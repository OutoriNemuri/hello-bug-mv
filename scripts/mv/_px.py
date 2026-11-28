
from PIL import Image
import numpy as np
im = np.array(Image.open(r"D:\Workspace\vocaloid-song\mv\render\probe\probe_0001.png").convert("RGB"))
print("shape", im.shape, "min", im.min(), "max", im.max(), "mean", im.mean().round(2))
print("unique colors (sampled):", len(np.unique(im.reshape(-1,3), axis=0)))
print("rows min/max per channel", im.reshape(-1,3).min(0), im.reshape(-1,3).max(0))
