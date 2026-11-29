# Per-frame presence, blur and scale of each slide region in a reference reel (30 fps).
import sys, numpy as np
from PIL import Image
D = sys.argv[1]  # folder of gray frames 0001.png..
N = int(sys.argv[2]); BLANK = int(sys.argv[3])
f = lambda i: np.asarray(Image.open(f"{D}/{i:04d}.png"), dtype=np.float32)
bg = f(BLANK)
R = {"label": (97, 198, 330, 250), "head": (97, 300, 870, 470), "body": (97, 505, 970, 590),
     "vis": (120, 640, 960, 1510), "foot": (97, 1560, 990, 1650)}
def lap(a):  # mean abs laplacian: sharpness
    return np.abs(4*a[1:-1,1:-1]-a[:-2,1:-1]-a[2:,1:-1]-a[1:-1,:-2]-a[1:-1,2:]).mean()
print("frame t " + " ".join(f"{k}_pres" for k in R) + " vis_sharp vis_w vis_h vis_cx vis_cy head_cy")
for i in range(1, N+1):
    a = f(i); out = [i, (i-1)/30]
    for k,(x0,y0,x1,y1) in R.items():
        out.append(np.abs(a[y0:y1,x0:x1]-bg[y0:y1,x0:x1]).mean())
    x0,y0,x1,y1 = R["vis"]; v = a[y0:y1,x0:x1]; d = np.abs(v-bg[y0:y1,x0:x1]) > 6
    out.append(lap(v))
    cols = np.where(d.mean(0) > 0.08)[0]; rows = np.where(d.mean(1) > 0.08)[0]
    out += [int(np.ptp(cols)) if len(cols) else 0, int(np.ptp(rows)) if len(rows) else 0,
            x0+cols.mean() if len(cols) else 0, y0+rows.mean() if len(rows) else 0]
    hx0,hy0,hx1,hy1 = R["head"]; hd = np.abs(a[hy0:hy1,hx0:hx1]-bg[hy0:hy1,hx0:hx1]).mean(1)
    out.append(hy0 + (hd*np.arange(len(hd))).sum()/hd.sum() if hd.sum() > 1 else 0)
    print(" ".join(f"{x:.2f}" if isinstance(x,float) or isinstance(x,np.floating) else str(x) for x in out))
