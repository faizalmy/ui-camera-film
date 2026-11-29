"""Check filmed takes before a render: every click visible, readable and on a settled camera.

    python3 scripts/check_takes.py [public/takes] [--sheet out/checks]

Reads public/takes/index.json (film.py with "drawCursor": false). Per take:
  ERROR  a click whose pointer is outside the clip (the viewer never sees the press)
  WARN   a click while the camera is still moving (zoom changed in the 3 frames before it)
  WARN   a click at zoom <= 1.05 on a wide clip: UI text is ~10 px on a phone; add a cam beat onto it
With --sheet, writes <take>-clicks.jpg: each click frame with the dot drawn where the reel will draw it,
to check by eye that the dot leaves the label readable and the result of the click shows.
Exit code 1 when any ERROR.
"""
import json, pathlib, sys


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = pathlib.Path(args[0] if args else "public/takes")
    sheet = pathlib.Path(sys.argv[sys.argv.index("--sheet") + 1]) if "--sheet" in sys.argv else None
    idx = json.loads((root / "index.json").read_text())
    errors = 0
    for name, k in idx.items():
        cur, zoom, (W, H) = k.get("cursor"), k.get("zoom"), k["size"]
        if not cur:
            continue
        tiles = []
        for c in k.get("clicks", []):
            p = cur[c] if c < len(cur) else None
            z = zoom[c] if zoom and c < len(zoom) else 1.0
            if not p or not (0 <= p[0] <= W and 0 <= p[1] <= H):
                print(f"ERROR {name} frame {c}: click outside the clip ({p})"); errors += 1
            if zoom and c >= 3 and abs(zoom[c] - zoom[c - 3]) > 0.005:
                print(f"WARN  {name} frame {c}: click during a cam move (zoom {zoom[c - 3]:.2f} -> {zoom[c]:.2f})")
            if z <= 1.05 and W >= 800:
                print(f"WARN  {name} frame {c}: click at zoom {z:.2f} on a {W} px clip (small on a phone)")
            tiles.append((c, p))
        if sheet and tiles:
            from PIL import Image, ImageDraw
            sheet.mkdir(parents=True, exist_ok=True)
            ims = []
            for c, p in tiles:
                im = Image.open(root / name / f"{c + 1:04d}.png").convert("RGB"); s = im.width / W
                d = ImageDraw.Draw(im)
                if p:
                    r = 7 * s * 1.1  # the reel's dot radius, in take px
                    d.ellipse([p[0] * s - r, p[1] * s - r, p[0] * s + r, p[1] * s + r], fill="#0a0a0a", outline="white", width=max(2, int(s)))
                im.thumbnail((480, 480)); ImageDraw.Draw(im).text((6, 6), f"{name} f{c}", fill="red"); ims.append(im)
            out = Image.new("RGB", (sum(i.width for i in ims), max(i.height for i in ims)), "white")
            x = 0
            for i in ims:
                out.paste(i, (x, 0)); x += i.width
            out.save(sheet / f"{name}-clicks.jpg", quality=82)
    print(f"{len(idx)} takes checked, {errors} error(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
