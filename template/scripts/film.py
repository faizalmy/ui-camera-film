#!/usr/bin/env python3
"""Frame-stepped takes of a live web app: deterministic 30 fps, 2x sharp, real clicks, drawn cursor.

  python3 scripts/film.py takes.json public/takes [name ...]

The page clock is faked (Date, timers, requestAnimationFrame, performance.now) and every CSS / Web
Animation is paused and stepped, so each PNG is exactly 1/fps after the last however slow the
screenshot is. Motion (rAF) and CSS transitions/animations both follow. Each take is a PNG sequence in out/<name>/ and an entry in out/index.json
({dir, size, frames, fps}), which a SlideReel Visual takes as `take`. To preview one as a clip:
  ffmpeg -framerate 30 -i public/takes/<name>/%04d.png -c:v libx264 -crf 14 -pix_fmt yuv420p /tmp/<name>.mp4

takes.json:
  {"base": "https://robot-fleet.reui.io", "viewport": [1440, 900], "dpr": 2, "fps": 30,
   "storage": {"robot.tour.map": "seen"},
   "takes": [{"name": "missions-tabs", "path": "/missions", "scheme": "light", "dur": 4.0,
              "settle": 2.5,                         # s of page time before frame 0 (entrance done)
              "clip": "main" | [x, y, w, h],         # selector (its box, + "pad" px) or CSS px rect
              "pad": 0, "cursor": [x, y],            # cursor start (omit "cursor" to draw none)
              "dpr": 3,                              # per-take override: zoomed camera beats stay sharp
              "beats": [
                {"at": 1.0, "click": "role=tab[name=/Running/]"},   # cursor glides in (0.55 s), presses
                {"at": 2.0, "move": "text=History", "dur": 0.6},     # glide only (hover states follow)
                {"at": 2.6, "type": "Where is Bolt K44?", "into": "textarea", "cps": 16},
                {"at": 3.4, "key": "Enter"},
                {"at": 0.5, "wheel": [0, 240], "dur": 0.8},          # eased scroll at the cursor
                {"at": 0.0, "js": "document.documentElement.classList.add('dark')"},
                {"at": 1.0, "cam": "[data-slot=widget] >> nth=1", "pad": 16, "dur": 0.7},  # camera eases onto it
                {"at": 3.0, "cam": "home", "dur": 0.7}],    # back to the take's clip (or [x, y, w])
              "build": [                              # the skill's build engine, per frame, in take seconds
                {"sel": "[data-slot=kpi-card]", "kind": "rise", "at": 0.2, "dur": 0.7, "stagger": 0.08},
                {"chart": {"sel": "[data-slot=widget]", "index": 0}, "at": 0.4, "dur": 1.4}]}]}
Camera beats keep the clip's aspect and output size (clip CSS px x 2): a selector frames that element
(+ "pad"), [x, y, w] frames that rect, "home" returns to the clip. Zoomed frames are upscaled from the
page's dpr, so set "dpr": 3 on a take that zooms past 1.5x.
On a beat grid: set "bpm" (and "lead", default 0.1 s = the reel's 3-frame visual delay) at the top, then
write times in beats: "b": 5 on a beat (a click presses on beat 5, its glide takes one beat before it),
"durB": 2 for cam/move/wheel lengths, "bars": 4 for the take length. A take that starts on a bar line in the
reel then clicks on the music's beats.
"drawCursor": false (top level) draws no cursor in the page; its path is logged per frame instead
(index.json "cursor": [x, y, down] in clip CSS px) for the reel to draw its own pointer.
Layers are engine Layers (src/engine/scene.ts); {"chart": Target, "at", ...opts} expands through chartLayers.
The engine is bundled from src/engine/live.ts with esbuild, so run this from the film project root.
"""
import io, json, math, pathlib, subprocess, sys
from PIL import Image
from playwright.sync_api import sync_playwright

_BUNDLE = None
def engine_bundle():
    global _BUNDLE
    if _BUNDLE is None:
        _BUNDLE = subprocess.run(["npx", "esbuild", "src/engine/live.ts", "--bundle", "--format=iife", "--log-level=error"],
                                 check=True, capture_output=True, text=True).stdout
    return _BUNDLE

EXPAND_JS = """(items) => { window.__filmLayers = items.flatMap(({ chart, at, ...o }) =>
  chart ? window.__film.chartLayers(chart, at, o) : [{ at, ...o }]) }"""
BUILD_JS = "(t) => window.__film.applyBuild(document.body, t, window.__filmLayers)"

# Stepped animations must still *finish*: UI libraries (Base UI, Radix) unmount a closing popup on
# animation.finished, which a paused animation never resolves.
STEP_JS = """(dt) => {
  const m = (window.__filmAnims ??= new Map())
  for (const a of document.getAnimations()) {
    if (!m.has(a)) { a.pause(); a.currentTime = 0; m.set(a, 0); continue }
    const t = m.get(a); if (t === Infinity) continue
    const end = a.effect && a.effect.getComputedTiming().endTime
    if (isFinite(end) && t + dt >= end) { a.finish(); m.set(a, Infinity) }
    else { a.currentTime = t + dt; m.set(a, t + dt) }
  }
}"""
SETTLE_JS = """() => { for (const a of document.getAnimations()) {
  const e = a.effect && a.effect.getComputedTiming(); if (e && isFinite(e.endTime)) a.finish() } }"""
CURSOR_JS = """([x, y, down]) => {
  let c = document.getElementById('__film_cursor')
  if (!c) {
    c = document.createElement('div'); c.id = '__film_cursor'
    c.style.cssText = 'position:fixed;left:0;top:0;width:28px;height:28px;z-index:2147483647;pointer-events:none;transform-origin:4px 3px'
    c.innerHTML = '<svg width="28" height="28" viewBox="0 0 28 28"><path d="M5 3 L5 22 L10 17 L13.5 25 L17 23.5 L13.6 15.8 L20.5 15.5 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>'
    document.documentElement.appendChild(c)
  }
  c.style.transform = `translate(${x - 4}px, ${y - 3}px) scale(${down ? 0.86 : 1})`
}"""


def ease(p):  # easeInOutCubic
    p = min(max(p, 0.0), 1.0)
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def launch(p):
    try:
        return p.chromium.launch(args=["--force-color-profile=srgb"])
    except Exception:
        return p.chromium.launch(channel="chrome", args=["--force-color-profile=srgb"])


def center(page, sel, aim=(0.5, 0.5)):
    # The first *visible* match: responsive layouts often keep a hidden duplicate first in the DOM.
    b = page.locator(sel).filter(visible=True).first.bounding_box()
    if not b:
        raise RuntimeError(f"[film] no box for {sel}")
    return b["x"] + b["width"] * aim[0], b["y"] + b["height"] * aim[1]


def shot(page, **kw):
    """A screenshot, retried once: network-fed canvases (map tiles) sometimes stall one past its 30 s timeout."""
    try:
        return page.screenshot(animations="allow", caret="initial", **kw)
    except Exception as e:  # playwright TimeoutError
        print(f"[film] screenshot retry: {str(e).splitlines()[0]}")
        page.wait_for_timeout(1500)
        return page.screenshot(animations="allow", caret="initial", timeout=90000, **kw)


def on_grid(spec, take):
    """Beat fields to seconds. b = beat index from the take's start; the reel's visual lead is taken off."""
    bpm = spec.get("bpm")
    if not bpm:
        return take
    B = 60 / bpm; lead = spec.get("lead", 0.1); take = dict(take)
    if "bars" in take: take["dur"] = take["bars"] * 4 * B
    beats = []
    for bt in take.get("beats", []):
        bt = dict(bt)
        if "durB" in bt: bt["dur"] = bt["durB"] * B
        if "click" in bt: bt.setdefault("dur", B)  # glide: one beat, landing on the click's beat
        if "b" in bt:
            at = bt["b"] * B - lead
            if "move" in bt: at -= bt.setdefault("dur", B)  # a hover arrives on its beat
            bt["at"] = max(0.0, at - 0.5 / spec.get("fps", 30))  # events fire on the first frame >= at: half a frame early = the nearest frame
        if "type" in bt: bt.setdefault("cps", 8 * bpm / 60)  # 32nd notes
        beats.append(bt)
    take["beats"] = beats
    return take


def film(b, spec, take, out):
    take = on_grid(spec, take)
    fps = spec.get("fps", 30); dt = 1000 / fps
    w, h = spec.get("viewport", [1440, 900])
    dpr = take.get("dpr", spec.get("dpr", 2))
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr,
                        color_scheme=take.get("scheme", "light"))
    ctx.add_init_script(f"Object.entries({json.dumps(spec.get('storage', {}))}).forEach(([k, v]) => localStorage.setItem(k, v))")
    page = ctx.new_page()
    page.clock.install()
    page.goto(spec["base"] + take["path"], wait_until="networkidle", timeout=90000)
    page.clock.run_for(int(take.get("settle", 2.5) * 1000))
    page.wait_for_timeout(600)  # network-backed work (tiles, images) that the fake clock does not own
    page.evaluate(SETTLE_JS)
    for js in take.get("setup", []):
        page.evaluate(js)
    build = take.get("build")
    if build:
        page.add_script_tag(content=engine_bundle())
        page.evaluate(EXPAND_JS, build)

    clip = take.get("clip")
    if isinstance(clip, str):
        bb = page.locator(clip).first.bounding_box(); pad = take.get("pad", 0)
        clip = [bb["x"] - pad, bb["y"] - pad, bb["width"] + 2 * pad, bb["height"] + 2 * pad]
    clip = clip or [0, 0, w, h]
    clip = [max(0, clip[0]), max(0, clip[1]), min(w, clip[0] + clip[2]) - max(0, clip[0]), min(h, clip[1] + clip[3]) - max(0, clip[1])]
    clip_d = dict(zip(["x", "y", "width", "height"], clip))
    aspect = clip[2] / clip[3]; out_size = (round(clip[2] * 2), round(clip[3] * 2))
    cam = list(clip); cam_moves = []  # (t0, t1, from, to)

    def cam_target(bt):
        c = bt["cam"]
        if c == "home": return list(clip)
        if isinstance(c, str):
            bb = page.locator(c).filter(visible=True).first.bounding_box(); pad = bt.get("pad", 16)
            cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
            cw = max(bb["width"] + 2 * pad, (bb["height"] + 2 * pad) * aspect)
        else:
            cx, cy, cw = c[0] + c[2] / 2, c[1] + c[2] / aspect / 2, c[2]
        cw = min(cw, w, h * aspect); ch = cw / aspect
        return [min(max(cx - cw / 2, 0), w - cw), min(max(cy - ch / 2, 0), h - ch), cw, ch]

    # Where in the target a click presses: lower right by default, so a drawn pointer leaves the label readable.
    aim_of = lambda bt: bt.get("aim", spec.get("aim", [0.5, 0.5])) if "click" in bt else [0.5, 0.5]
    beats = sorted(take.get("beats", []), key=lambda x: x["at"])
    cur = list(take["cursor"]) if take.get("cursor") else None
    moves = []  # (t0, t1, (x0,y0), (x1,y1)) resolved lazily when a glide starts
    done = set(); down_until = -1; typing = []
    out.mkdir(parents=True, exist_ok=True)
    n = int(round(take["dur"] * fps))
    draw_cursor = spec.get("drawCursor", True); track = []; clicks = []; zoom = []
    for k in range(n):
        t = k / fps
        for i, bt in enumerate(beats):
            glide = bt.get("dur", 0.55)
            # Glides for click/move start before their beat so the press lands on time.
            if ("click" in bt or "move" in bt) and ("g", i) not in done and t >= bt["at"] - (glide if "click" in bt else 0):
                done.add(("g", i))
                tx, ty = center(page, bt.get("click") or bt.get("move"), aim_of(bt))
                if cur is None: cur = [tx, ty - 120]
                t0 = t; moves.append((t0, t0 + glide, tuple(cur), (tx, ty)))
            if i in done or t < bt["at"]:
                continue
            done.add(i)
            if "click" in bt:
                x, y = center(page, bt["click"], aim_of(bt)); page.mouse.move(x, y); page.mouse.down(); page.mouse.up(); down_until = t + 0.12
                clicks.append(k)
            elif "type" in bt:
                if bt.get("into"): page.locator(bt["into"]).first.click()
                cps = bt.get("cps", 16); typing += [(bt["at"] + j / cps, ch) for j, ch in enumerate(bt["type"])]
            elif "key" in bt:
                page.keyboard.press(bt["key"])
            elif "js" in bt:
                page.evaluate(bt["js"])
            elif "cam" in bt:
                cam_moves.append((t, t + bt.get("dur", 0.7), list(cam), cam_target(bt)))
            elif "wheel" in bt:
                total = bt["wheel"]; steps = max(1, int(bt.get("dur", 0.8) * fps))
                moves.append(("wheel", bt["at"], steps, total))
        for tc, ch in [x for x in typing if x[0] <= t]:
            page.keyboard.type(ch); typing.remove((tc, ch))
        for m in list(moves):
            if m[0] == "wheel":
                _, t0, steps, (dx, dy) = m; j = int(round((t - t0) * fps))
                if 0 < j <= steps:
                    f = ease(j / steps) - ease((j - 1) / steps); page.mouse.wheel(dx * f, dy * f)
                continue
            t0, t1, a, z = m
            if t0 <= t:
                p = ease((t - t0) / max(t1 - t0, 1e-6)); cur = [a[0] + (z[0] - a[0]) * p, a[1] + (z[1] - a[1]) * p]
        if cur is not None:
            page.mouse.move(*cur)
            if draw_cursor: page.evaluate(CURSOR_JS, [cur[0], cur[1], t < down_until])
        page.clock.run_for(int(round(dt)))
        page.evaluate(STEP_JS, dt)
        if build:
            page.evaluate(BUILD_JS, (k + 1) / fps)
        for t0, t1, a, z in cam_moves:
            if t0 <= t:
                p = ease((t - t0) / max(t1 - t0, 1e-6)); cam = [a[i] + (z[i] - a[i]) * p for i in range(4)]
        zoom.append(round(clip[2] / cam[2], 3))
        # the pointer in clip CSS px, through the camera, for a pointer drawn by the reel
        track.append(None if cur is None else [round((cur[0] - cam[0]) * clip[2] / cam[2], 1),
                                               round((cur[1] - cam[1]) * clip[3] / cam[3], 1), int(t < down_until)])
        path = str(out / f"{k + 1:04d}.png")
        if cam_moves or dpr != 2:
            png = shot(page, clip=dict(zip(["x", "y", "width", "height"], cam)))
            Image.open(io.BytesIO(png)).convert("RGB").resize(out_size, Image.LANCZOS).save(path)
        else:
            shot(page, path=path, clip=clip_d)
    # One manifest for the reel: import it and pass {dir, size, frames, fps} as a Visual's `take`.
    idx_p = out.parent / "index.json"
    idx = json.loads(idx_p.read_text()) if idx_p.exists() else {}
    idx[take["name"]] = {"dir": f"{out.parent.name}/{take['name']}", "size": [round(clip[2]), round(clip[3])], "frames": n, "fps": fps,
                         **({} if draw_cursor or not any(track) else {"cursor": track}), "clicks": clicks,
                         **({"zoom": zoom} if cam_moves else {}), **({} if take.get("feather", True) else {"feather": False})}
    idx_p.write_text(json.dumps(idx, indent=1))
    ctx.close()
    print(f"take {take['name']}: {n} frames, clip {[round(v) for v in clip]}")


def main():
    spec = json.loads(pathlib.Path(sys.argv[1]).read_text())
    out = pathlib.Path(sys.argv[2]); only = set(sys.argv[3:])
    with sync_playwright() as p:
        b = launch(p)
        for take in spec["takes"]:
            if not only or take["name"] in only:
                film(b, spec, take, out / take["name"])
        b.close()


if __name__ == "__main__":
    main()
