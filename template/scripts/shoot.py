#!/usr/bin/env python3
"""Screenshots for a slide reel: one PNG per shot from a JSON shot list.

  python3 scripts/shoot.py shots.json public/shots [--discover]

shots.json:
  {"base": "https://robot-fleet.reui.io", "viewport": [1440, 900], "dpr": 2,
   "storage": {"robot.tour.map": "seen"},          # set before every page loads (tours, cookie banners)
   "shots": [{"name": "map", "path": "/map", "scheme": "light",
              "clicks": ["text=Running"],             # Playwright selectors, clicked in order
              "hide": [".toast"],                     # hidden before the shot
              "wait": 2500, "crop": [x, y, w, h]}]}   # crop in CSS px of the viewport

--discover prints every localStorage key each page sets, so you can add tour/banner keys to "storage".
Uses Playwright's Chromium, or installed Chrome when the bundled one is missing.
"""
import json, sys, pathlib
from playwright.sync_api import sync_playwright


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="chrome")


def main():
    spec = json.loads(pathlib.Path(sys.argv[1]).read_text())
    out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    discover = "--discover" in sys.argv
    w, h = spec.get("viewport", [1440, 900])
    storage = json.dumps(spec.get("storage", {}))
    with sync_playwright() as p:
        b = launch(p)
        for s in spec["shots"]:
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=spec.get("dpr", 2),
                                color_scheme=s.get("scheme", "light"), reduced_motion="reduce")
            if not discover:
                ctx.add_init_script(f"Object.entries({storage}).forEach(([k, v]) => localStorage.setItem(k, v))")
            pg = ctx.new_page()
            pg.goto(spec["base"] + s["path"], wait_until="networkidle", timeout=90000)
            pg.wait_for_timeout(s.get("wait", 2500))
            if discover:
                print(s["path"], pg.evaluate("JSON.stringify(Object.keys(localStorage))"))
                ctx.close(); continue
            for sel in s.get("clicks", []):
                pg.locator(sel).first.click(); pg.wait_for_timeout(s.get("clickWait", 900))
            for sel in s.get("hide", []):
                pg.add_style_tag(content=f"{sel}{{visibility:hidden !important}}")
            clip = dict(zip(["x", "y", "width", "height"], s["crop"])) if s.get("crop") else None
            pg.screenshot(path=str(out / f"{s['name']}.png"), clip=clip)
            print("shot", s["name"], s["path"])
            ctx.close()
        b.close()


if __name__ == "__main__":
    main()
