# Two-slide fit per frame: F - bg = a1*(blur(prev,s1) shifted dy1 - bg) + a2*(blur(next,s2) shifted dy2 - bg).
# Works on 1/4-scale grayscale. Prints opacity/blur(px full-res)/dy(px full-res) for the outgoing and incoming slide.
import sys, numpy as np
from PIL import Image, ImageFilter
D, BG = sys.argv[1], int(sys.argv[2]); prev, nxt, f0, f1 = map(int, sys.argv[3:7]); y0, y1 = map(int, sys.argv[7].split(","))
K = 4
def load(i): return Image.open(f"{D}/{i:04d}.png").resize((270, 480), Image.BILINEAR)
y0, y1 = y0//K, y1//K
bgI = load(BG); bg = np.asarray(bgI, np.float32)
S = [0, 0.5, 1, 1.5, 2, 3, 4, 6]; DY = list(range(-8, 9))
def temps(i):
    out = {}; img = load(i)
    for s in S:
        a = np.asarray(img.filter(ImageFilter.GaussianBlur(s)) if s else img, np.float32) - bg
        for dy in DY: out[(s,dy)] = a[y0-dy:y1-dy, 2:-2].ravel()
    return out
T1, T2 = temps(prev), temps(nxt)
k1, k2 = list(T1), list(T2)
A1 = np.stack([T1[k] for k in k1]); A2 = np.stack([T2[k] for k in k2])
G11 = (A1*A1).sum(1); G22 = (A2*A2).sum(1); G12 = A1 @ A2.T
for i in range(f0, f1+1):
    F = (np.asarray(load(i), np.float32) - bg)[y0:y1, 2:-2].ravel()
    b1 = A1 @ F; b2 = A2 @ F; FF = F @ F
    det = G11[:,None]*G22[None,:] - G12**2 + 1e-6
    a1 = (b1[:,None]*G22[None,:] - b2[None,:]*G12) / det
    a2 = (b2[None,:]*G11[:,None] - b1[:,None]*G12) / det
    a1 = np.clip(a1, 0, 1.05); a2 = np.clip(a2, 0, 1.05)
    err = FF - 2*a1*b1[:,None] - 2*a2*b2[None,:] + a1**2*G11[:,None] + a2**2*G22[None,:] + 2*a1*a2*G12
    j1, j2 = np.unravel_index(np.argmin(err), err.shape)
    (s1,d1),(s2,d2) = k1[j1], k2[j2]
    o1 = a1[j1,j2]; o2 = a2[j1,j2]
    fmt = lambda o,s,d: f"{o:4.2f} b{s*K:>4.0f} dy{d*K:>4d}" if o > 0.02 else "   -            "
    print(f"{i:4d} t={(i-1)/30:6.3f}  OUT {fmt(o1,s1,d1)}   IN {fmt(o2,s2,d2)}   rms={max(err[j1,j2],0)**.5/np.sqrt(F.size):.2f}")
