# Fit scale + y offset of the slide visual per frame against a settled frame (opacity and blur invariant-ish).
import sys, numpy as np
from PIL import Image, ImageFilter
D, ref, frames, cx, cy = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
def load(i, blur=5):
    return Image.open(f"{D}/{i:04d}.png").filter(ImageFilter.GaussianBlur(blur))
R = load(ref); W,H = R.size; box = (int(cx-330), int(cy-300), int(cx+330), int(cy+300))
def crop(img, s, dy):  # view of img scaled by s about (cx,cy) then shifted dy
    a = img.transform((W,H), Image.AFFINE, (1/s,0,cx-cx/s, 0,1/s,cy-(cy+dy)/s), Image.BILINEAR)
    c = np.asarray(a.crop(box), np.float32); c -= c.mean(); return c/ (np.linalg.norm(c)+1e-6)
for i in [int(x) for x in frames.split(",")]:
    F = np.asarray(load(i).crop(box), np.float32); F -= F.mean(); F /= np.linalg.norm(F)+1e-6
    best = max(((float((crop(R,s,dy)*F).sum()), s, dy) for s in np.arange(0.90,1.101,0.005) for dy in range(-30,31,2)))
    print(i, f"t={(i-1)/30:.3f} corr={best[0]:.3f} scale={best[1]:.3f} dy={best[2]}")
