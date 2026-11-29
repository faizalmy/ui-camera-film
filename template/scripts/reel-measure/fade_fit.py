# Per frame, fit frame ~= bg + a * (shift(blur(ref, sigma), dy) - bg) over a region: a = opacity, sigma = blur px, dy = y offset.
import sys, numpy as np
from PIL import Image, ImageFilter
D, ref, bgi, frames = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
x0,y0,x1,y1 = map(int, sys.argv[5].split(","))
img = lambda i: Image.open(f"{D}/{i:04d}.png")
bg = np.asarray(img(bgi), np.float32)[y0:y1, x0:x1]
R = img(ref); cache = {}
def tmpl(s, dy):
    k = (s, dy)
    if k not in cache:
        b = R.filter(ImageFilter.GaussianBlur(s)) if s else R
        a = np.asarray(b, np.float32); cache[k] = a[y0-dy:y1-dy, x0:x1] - bg
    return cache[k]
for i in [int(x) for x in frames.split(",") if x]:
    F = np.asarray(img(i), np.float32)[y0:y1, x0:x1] - bg
    best = None
    for s in [0,1,2,3,4,6,8,10,13,16,20,25,30]:
        for dy in range(-30, 31, 2):
            T = tmpl(s, dy); a = float((T*F).sum() / ((T*T).sum()+1e-6)); e = float(((F-a*T)**2).mean())
            if best is None or e < best[0]: best = (e, a, s, dy)
    print(i, f"t={(i-1)/30:.3f} opacity={best[1]:.2f} blur={best[2]} dy={best[3]} rms={best[0]**.5:.1f}")
