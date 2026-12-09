# Skeleton build film (ui-camera-film skill, references/skeleton-build.md), after
# x.com/uiximran/status/2129933172746129593: finished screens -> skeleton -> one continuous flat camera
# visits each screen while it builds (title types in a close-up, cards fade up from skeleton, figures count
# up, charts wipe in, rows fill in order, the camera pans across wide rows) -> pull back to the finished set.
# Frame-stepped: every frame is posed for time t, then shot. Silent, 1600x1200 (4:3), 30 fps.
# usage: [THEME=light|dark] python3 skeleton_build.py <out-dir> <url> [<url> ...up to 4] [preview]
#   urls: reui.io preview routes (https://reui.io/preview/base/<block>), in the order the camera visits them.
#   preview = 8 sample frames only.
import asyncio, json, math, os, sys
from playwright.async_api import async_playwright

OUT = sys.argv[1]
PREVIEW = "preview" in sys.argv[2:]
URLS = [a for a in sys.argv[2:] if a.startswith("http")]
assert 1 <= len(URLS) <= 4, "pass 1 to 4 preview urls"
FPS, VW, VH = 30, 1600, 1200
WINS = [{"url": u} for u in URLS]
THEME = os.environ.get("THEME", "dark")
LIGHT = THEME == "light"
# light follows the reference: soft grey canvas, white screens, a shadow that falls downward
CANVAS_BG = "#e3e3e1" if LIGHT else "#050505"
GRAIN_RGB, GRAIN_A = ("0", "0.035") if LIGHT else ("1", "0.045")
WIN_SHADOW = "0 1px 2px rgba(0,0,0,.06), 0 14px 30px -14px rgba(0,0,0,.22)" if LIGHT else "0 3px 9px -2px rgba(0,0,0,.65)"
WIN_EDGE = "inset 0 0 0 1px rgba(0,0,0,.07)" if LIGHT else "inset 0 0 0 1px rgba(255,255,255,.075), inset 0 1px 0 rgba(255,255,255,.07)"

HOST = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;overflow:hidden;background:%BG%}
body{background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 %GR%  0 0 0 0 %GR%  0 0 0 0 %GR%  0 0 0 %GA% 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")}
#canvas{position:absolute;left:0;top:0;transform-origin:0 0}
.win{position:absolute;overflow:hidden;border-radius:18px;box-shadow:%WS%}
.win::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;
  box-shadow:%WE%}
.win iframe{position:absolute;border:0;display:block;background:transparent}
#dof{position:absolute;inset:0;pointer-events:none;backdrop-filter:blur(0px);
  -webkit-mask-image:radial-gradient(ellipse 72% 70% at 50% 50%, transparent 70%, #000 100%);
  mask-image:radial-gradient(ellipse 72% 70% at 50% 50%, transparent 70%, #000 100%)}
</style></head><body><div id="canvas"></div><div id="dof"></div></body></html>""".replace("%BG%", CANVAS_BG).replace("%GR%", GRAIN_RGB).replace("%GA%", GRAIN_A).replace("%WS%", WIN_SHADOW).replace("%WE%", WIN_EDGE)

# Runs inside each block's document: measure the content, pick regions (cards), rows, KPI
# figures, the title and charts, then build an opaque skeleton part per region and per row.
IFRAME_SETUP = r"""
async (theme) => {
  const d = document, w = window
  d.documentElement.classList.toggle('dark', theme === 'dark'); d.documentElement.classList.toggle('light', theme === 'light'); d.documentElement.style.colorScheme = theme
  await d.fonts.ready
  await new Promise(r => setTimeout(r, 300))
  const root = d.querySelector('[data-slot=block-preview-canvas]') || d.body
  const pageBg = (() => { for (const el of [root, d.body, d.documentElement]) { const c = getComputedStyle(el).backgroundColor; if (c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c)) return c }
    // preview pages are transparent: use the app's own background token for this theme
    const probe = d.createElement('div'); probe.style.background = 'var(--background)'; d.body.appendChild(probe)
    const c = getComputedStyle(probe).backgroundColor; probe.remove()
    return c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c) ? c : (theme === 'light' ? 'rgb(255,255,255)' : 'rgb(10,10,10)') })()
  d.documentElement.style.background = pageBg; d.body.style.background = pageBg
  const st = d.createElement('style'); st.textContent = '*{scrollbar-width:none}*::-webkit-scrollbar{display:none} nextjs-portal{display:none!important}'; d.head.appendChild(st)
  const R = el => { const r = el.getBoundingClientRect(); return { x: r.left + w.scrollX, y: r.top + w.scrollY, w: r.width, h: r.height } }
  const visible = el => { const r = el.getBoundingClientRect(); return r.width > 2 && r.height > 2 }
  const cards = [...root.querySelectorAll('[data-slot=frame],[data-slot=card]')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 60 && r.height > 40 })
  const top = cards.filter(e => !cards.some(o => o !== e && o.contains(e)))
  // text nodes for measuring the content box and the title
  const texts = []; const tw = d.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  while (tw.nextNode()) { const n = tw.currentNode; if (!n.nodeValue.trim()) continue; const p = n.parentElement; if (!p || !visible(p)) continue; texts.push(n) }
  const rng = d.createRange()
  const textRects = n => { rng.selectNodeContents(n); return [...rng.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5).map(r => ({ x: r.left + w.scrollX, y: r.top + w.scrollY, w: r.width, h: r.height })) }
  let bx0 = 1e9, by0 = 1e9, bx1 = -1e9, by1 = -1e9
  const grow = r => { bx0 = Math.min(bx0, r.x); by0 = Math.min(by0, r.y); bx1 = Math.max(bx1, r.x + r.w); by1 = Math.max(by1, r.y + r.h) }
  top.forEach(e => grow(R(e))); texts.forEach(n => textRects(n).forEach(grow))
  const PAD = 34, docW = d.documentElement.scrollWidth, docH = d.documentElement.scrollHeight
  const crop = { x: Math.max(0, Math.floor(bx0 - PAD)), y: Math.max(0, Math.floor(by0 - PAD)) }
  crop.w = Math.min(docW, Math.ceil(bx1 + PAD)) - crop.x; crop.h = Math.min(docH, Math.ceil(by1 + PAD)) - crop.y
  // title: the largest type in the top quarter of the content
  const firstCardTop = Math.min(...top.map(e => R(e).y))
  let big = texts.map(n => ({ n, fs: parseFloat(getComputedStyle(n.parentElement).fontSize), r: textRects(n)[0] })).filter(o => o.r && /[A-Za-z]{3,}/.test(o.n.nodeValue))
  const above = big.filter(o => o.r.y + o.r.h <= firstCardTop + 2)
  big = above.length ? above : big.filter(o => o.r.y < by0 + (by1 - by0) * 0.3)
  big.sort((a, b) => b.fs - a.fs || a.r.y - b.r.y)
  const titleNode = big.length ? big[0].n : null
  // regions: a header (whatever sits above the first card) plus each top-level card
  const regions = []
  const minTop = Math.min(...top.map(e => R(e).y))
  if (minTop - by0 > 24) regions.push({ kind: 'header', el: null, rect: { x: crop.x + 8, y: by0 - 10, w: crop.w - 16, h: minTop - by0 + 2 } })
  top.forEach(e => regions.push({ kind: 'card', el: e, rect: R(e) }))
  const SHAPES = '[data-slot=avatar],[data-slot=avatar-group-count],[data-slot=badge],[data-slot=button],[data-slot=switch],[role=switch],[data-slot=checkbox],[data-slot=select-trigger],input,[data-slot=progress],[data-slot=spinner],[data-slot=tabs-trigger],[data-slot=filter-chip]'
  const CHART = '.recharts-wrapper,[data-slot=chart]'
  const rowsOf = el => {
    if (!el) return []
    const pick = q => [...el.querySelectorAll(q)].filter(visible)
    let rows = pick('tbody tr'); if (rows.length >= 2) return rows
    rows = pick('[data-slot=timeline-item]'); if (rows.length >= 2) return rows
    rows = pick('[data-slot=frame-panel]').filter(p => !p.querySelector('[data-slot=frame-panel]')); if (rows.length >= 3) return rows
    rows = pick('[data-slot=item]'); if (rows.length >= 3) return rows
    const grids = [...el.querySelectorAll('div')].filter(g => { const s = getComputedStyle(g); return s.display === 'grid' && g.children.length >= 3 && g.children.length <= 12 && visible(g) })
    if (grids.length) { const g = grids.sort((a, b) => R(b).w * R(b).h - R(a).w * R(a).h)[0]; return [...g.children].filter(visible) }
    return []
  }
  const host = d.createElement('div'); host.id = '__sk'; host.style.cssText = 'position:absolute;left:0;top:0;width:0;height:0;z-index:2147483000;pointer-events:none'
  d.body.appendChild(host)
  const BAR = theme === 'light' ? 'rgba(0,0,0,0.065)' : 'rgba(255,255,255,0.085)', BLOCK = theme === 'light' ? 'rgba(0,0,0,0.035)' : 'rgba(255,255,255,0.05)'
  const bgOf = el => { let e = el; for (let i = 0; e && i < 6; i++, e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c)) return c } return pageBg }
  const parts = []
  const buildPart = (rect, scope, exclude, bg, radius, inset) => {
    const p = d.createElement('div')
    const x = rect.x + inset, y = rect.y + inset, W = rect.w - inset * 2, H = rect.h - inset * 2
    p.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${W}px;height:${H}px;background:linear-gradient(${bg},${bg}),${pageBg};border-radius:${Math.max(0, radius - inset)}px;overflow:hidden;opacity:0`
    const add = (r, rad, fill) => { const L = r.x - x, T = r.y - y; if (L + r.w < 0 || T + r.h < 0 || L > W || T > H) return
      const b = d.createElement('div'); b.style.cssText = `position:absolute;left:${L}px;top:${T}px;width:${r.w}px;height:${r.h}px;border-radius:${rad}px;background:${fill}`; p.appendChild(b) }
    const inside = (node, list) => list.some(e => e.contains(node))
    const scopeEls = scope ? [scope] : [root]
    const inRect = r => r.x + r.w > rect.x && r.x < rect.x + rect.w && r.y + r.h > rect.y && r.y < rect.y + rect.h
    const charts = scopeEls.flatMap(s => [...s.querySelectorAll(CHART)]).filter(c => visible(c) && !inside(c, exclude) && !(c.parentElement && c.parentElement.closest(CHART)))
    charts.forEach(c => { const r = R(c); if (inRect(r)) add(r, 12, BLOCK) })
    const shapes = scopeEls.flatMap(s => [...s.querySelectorAll(SHAPES)]).filter(e => visible(e) && !inside(e, exclude) && !inside(e, charts) && !(e.parentElement && e.parentElement.closest(SHAPES)))
    shapes.forEach(e => { const r = R(e); if (!inRect(r)) return; const br = parseFloat(getComputedStyle(e).borderTopLeftRadius) || 6; add(r, Math.min(br, r.h / 2), BAR) })
    texts.forEach(n => { if (!scopeEls.some(s => s.contains(n))) return; if (inside(n, exclude) || inside(n, charts) || inside(n, shapes)) return
      textRects(n).forEach(r => { if (!inRect(r)) return; add({ x: r.x, y: r.y + r.h * 0.18, w: r.w, h: r.h * 0.64 }, Math.min(6, r.h * 0.32), BAR) }) })
    const icons = scopeEls.flatMap(s => [...s.querySelectorAll('svg')]).filter(s => visible(s) && R(s).w <= 26 && !inside(s, exclude) && !inside(s, charts) && !inside(s, shapes))
    icons.forEach(s => { const r = R(s); if (inRect(r)) add(r, 5, BAR) })
    const imgs = scopeEls.flatMap(s => [...s.querySelectorAll('img')]).filter(e => visible(e) && !inside(e, exclude) && !inside(e, shapes))
    imgs.forEach(e => { const r = R(e); if (inRect(r)) add(r, 8, BAR) })
    host.appendChild(p); parts.push(p); return parts.length - 1
  }
  const out = []
  regions.forEach((rg, ri) => {
    const el = rg.el, rows = rowsOf(el)
    const radius = el ? (parseFloat(getComputedStyle(el).borderTopLeftRadius) || 12) : 0
    const base = buildPart(rg.rect, el, rows, el ? bgOf(el) : pageBg, radius, el ? 1 : 0)
    const rowParts = rows.map(r => { const rr = R(r); return buildPart(rr, r, [], bgOf(r), parseFloat(getComputedStyle(r).borderTopLeftRadius) || 0, 0) })
    // KPI figures: large numeric text in this region (count up on reveal)
    const nums = []
    texts.forEach(n => { if (el ? !el.contains(n) : !(textRects(n)[0] && textRects(n)[0].y < rg.rect.y + rg.rect.h)) return
      if (rows.some(r => r.contains(n))) return
      const fs = parseFloat(getComputedStyle(n.parentElement).fontSize); const v = n.nodeValue
      const m = v.match(/^(\s*[^\d\s]*)([\d,]*\.?\d+)(.*)$/)
      if (fs >= 20 && m && n !== titleNode) { const pe = n.parentElement, wd = pe.getBoundingClientRect().width
        if (getComputedStyle(pe).display === 'inline') pe.style.display = 'inline-block'
        pe.style.minWidth = Math.ceil(wd) + 'px'; pe.style.fontVariantNumeric = 'tabular-nums'
        nums.push({ i: (w.__nodes = w.__nodes || []).push(n) - 1, pre: m[1], num: m[2], suf: m[3] }) } })
    const charts = el ? [...el.querySelectorAll('.recharts-wrapper')].filter(visible).map(c => (w.__nodes = w.__nodes || []).push(c) - 1) : []
    out.push({ kind: rg.kind, rect: rg.rect, base, rows: rowParts.map((p, k) => ({ part: p, rect: R(rows[k]) })), nums, charts })
  })
  // title -> two spans so typing never shifts the layout
  let title = null
  if (titleNode) { const full = titleNode.nodeValue, a = d.createElement('span'), b = d.createElement('span')
    b.style.color = 'transparent'; a.textContent = full; b.textContent = ''
    const frag = d.createDocumentFragment(); frag.append(a, b); titleNode.replaceWith(frag)
    w.__title = { a, b, full }; title = { rect: R(a.parentElement), full } }
  w.__parts = parts
  return { crop, docW, docH, pageBg, regions: out, title }
}
"""

# Host-side renderer: camera, depth of field, skeleton parts, count-ups, typing, chart wipes.
HOST_RENDER = r"""
(S) => {
  window.__S = S
  const ease = (k, u) => { u = Math.min(1, Math.max(0, u)); return k === 'out' ? 1 - Math.pow(1 - u, 3) : k === 'in' ? u * u * u : (u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2) }
  const lerp = (a, b, u) => a + (b - a) * u
  window.__camAt = (t) => {
    const K = S.cam; if (t <= K[0].t) return K[0]; if (t >= K[K.length - 1].t) return K[K.length - 1]
    for (let i = 0; i < K.length - 1; i++) { const a = K[i], b = K[i + 1]; if (t >= a.t && t <= b.t) {
      const u = (t - a.t) / (b.t - a.t), e = b.hold ? u : ease('io', u)
      // travel in log-zoom space so a pull-back and push-in feel even
      return { cx: lerp(a.cx, b.cx, e), cy: lerp(a.cy, b.cy, e), z: Math.exp(lerp(Math.log(a.z), Math.log(b.z), e)) } } }
  }
  const fmt = (o, u) => { const target = parseFloat(o.num.replace(/,/g, '')), dec = (o.num.split('.')[1] || '').length
    let s = (target * u).toFixed(dec); if (o.num.includes(',')) s = Number(s).toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }); return o.pre + s + o.suf }
  window.__frame = (t) => {
    const c = window.__camAt(t), cv = document.getElementById('canvas')
    cv.style.transform = `translate(${S.VW / 2 - c.cx * c.z}px, ${S.VH / 2 - c.cy * c.z}px) scale(${c.z})`
    const blur = Math.max(0, Math.min(1, (c.z - S.wideZ * 1.35) / (S.wideZ * 1.6))) * 3.2
    document.getElementById('dof').style.backdropFilter = `blur(${blur.toFixed(2)}px)`
    S.wins.forEach((W, wi) => {
      const fw = document.getElementById('f' + wi).contentWindow; if (!fw || !fw.__parts) return
      // skeleton cover: 0 while the opening shows the finished screens, 1 once the build starts
      const cover = ease('io', (t - S.skelIn[0]) / (S.skelIn[1] - S.skelIn[0]))
      W.parts.forEach(p => { const rev = p.t0 == null ? 0 : ease('out', (t - p.t0) / p.dur); fw.__parts[p.part].style.opacity = (cover * (1 - rev)).toFixed(3) })
      W.nums.forEach(o => { const n = fw.__nodes[o.i]; if (t < S.skelIn[1]) { n.nodeValue = o.pre + o.num + o.suf; return }
        const u = ease('out', (t - o.t0) / o.dur); n.nodeValue = u >= 1 ? o.pre + o.num + o.suf : fmt(o, u) })
      W.charts.forEach(o => { const el = fw.__nodes[o.i]; const u = t < S.skelIn[1] ? 1 : ease('io', (t - o.t0) / o.dur); el.style.clipPath = u >= 1 ? '' : `inset(-2px ${((1 - u) * 100).toFixed(2)}% -2px -2px)` })
      if (fw.__title && W.title) { const T = fw.__title; let k = T.full.length
        if (t >= S.skelIn[1]) k = Math.max(0, Math.min(T.full.length, Math.floor((t - W.title.t0) * W.title.cps)))
        T.a.textContent = T.full.slice(0, k); T.b.textContent = T.full.slice(k) }
    })
  }
}
"""

STEP_ANIMS = r"""
(dt) => { for (let i = 0; i < 8; i++) { const f = document.getElementById('f' + i); if (!f || !f.contentDocument) continue
  for (const a of f.contentDocument.getAnimations()) { a.pause(); a.__t = (a.__t ?? a.currentTime ?? 0) + dt
    const end = a.effect && a.effect.getComputedTiming().endTime; if (Number.isFinite(end) && a.__t >= end) a.finish(); else a.currentTime = a.__t } } }
"""


def union(rects):
    x0 = min(r["x"] for r in rects); y0 = min(r["y"] for r in rects)
    x1 = max(r["x"] + r["w"] for r in rects); y1 = max(r["y"] + r["h"] for r in rects)
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


async def main():
    os.makedirs(f"{OUT}/frames", exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width": VW, "height": VH}, device_scale_factor=1, color_scheme=THEME)
        await ctx.add_init_script("try{localStorage.setItem('theme','%s')}catch(e){}" % THEME)
        pg = await ctx.new_page()
        await pg.goto(WINS[0]["url"], wait_until="networkidle")
        await pg.evaluate("(h) => { document.open(); document.write(h); document.close() }", HOST)
        # load each block in a same-origin iframe at its natural 1440 width
        await pg.evaluate("""(urls) => { const cv = document.getElementById('canvas')
          urls.forEach((u, i) => { const w = document.createElement('div'); w.className = 'win'; w.id = 'w' + i
            const f = document.createElement('iframe'); f.id = 'f' + i; f.src = u; f.style.width = '1440px'; f.style.height = '1500px'
            w.appendChild(f); cv.appendChild(w) }) }""", [x["url"] for x in WINS])
        for i in range(len(WINS)):
            fr = None
            for _ in range(120):
                fr = next((f for f in pg.frames if f != pg.main_frame and f.url.startswith(WINS[i]["url"])), None)
                if fr:
                    try:
                        if await fr.evaluate("!!document.querySelector('[data-slot=frame],[data-slot=card]')"):
                            break
                    except Exception:
                        pass
                await pg.wait_for_timeout(250)
            WINS[i]["frame"] = fr
        await pg.wait_for_timeout(2500)
        info = []
        for i, W in enumerate(WINS):
            # size the iframe to the full document first, so nothing scrolls inside it
            dh = await W["frame"].evaluate("document.documentElement.scrollHeight")
            await pg.evaluate("([i,h]) => { document.getElementById('f'+i).style.height = h + 'px' }", [i, dh])
        await pg.wait_for_timeout(1500)
        for i, W in enumerate(WINS):
            info.append(await W["frame"].evaluate(IFRAME_SETUP, THEME))
        # layout for 1-4 screens: column A = 1 over 3, column B = 2 over 4 (the camera runs 1 -> 2 -> 3 -> 4)
        M, G = 120, 96
        c = [x["crop"] for x in info]
        n = len(c)
        colA = [k for k in (0, 2) if k < n]; colB = [k for k in (1, 3) if k < n]
        wA = max(c[k]["w"] for k in colA); wB = max((c[k]["w"] for k in colB), default=0)
        hA = sum(c[k]["h"] for k in colA) + G * (len(colA) - 1)
        hB = sum(c[k]["h"] for k in colB) + G * (len(colB) - 1) if colB else 0
        H = max(hA, hB)
        pos = [None] * n
        y = M + (H - hA) / 2
        for k in colA:
            pos[k] = (M + (wA - c[k]["w"]) / 2, y); y += c[k]["h"] + G
        y = M + (H - hB) / 2
        for k in colB:
            pos[k] = (M + wA + G + (wB - c[k]["w"]) / 2, y); y += c[k]["h"] + G
        CW, CH = M * 2 + wA + (G + wB if colB else 0), M * 2 + H
        await pg.evaluate("""([pos, crops, bgs]) => pos.forEach((p, i) => { const w = document.getElementById('w' + i), f = document.getElementById('f' + i), c = crops[i]
            w.style.left = p[0] + 'px'; w.style.top = p[1] + 'px'; w.style.width = c.w + 'px'; w.style.height = c.h + 'px'; w.style.background = bgs[i]
            f.style.left = -c.x + 'px'; f.style.top = -c.y + 'px' })""", [pos, c, [x["pageBg"] for x in info]])

        def to_canvas(i, r):  # iframe page rect -> canvas rect
            return {"x": pos[i][0] + r["x"] - c[i]["x"], "y": pos[i][1] + r["y"] - c[i]["y"], "w": r["w"], "h": r["h"]}

        def fit(r, fill=0.86):
            z = min(VW * fill / r["w"], VH * fill / r["h"])
            return {"cx": r["x"] + r["w"] / 2, "cy": r["y"] + r["h"] / 2, "z": max(0.3, min(2.2, z))}

        wide = fit({"x": 0, "y": 0, "w": CW, "h": CH}, 0.94)
        wideZ = wide["z"]
        # ---- schedule ----
        cam = []
        def key(at, f, hold=False):
            cam.append({"t": at, **f, "hold": hold})
        def clampv(i, f, m_px=56):
            Wr = {"x": pos[i][0], "y": pos[i][1], "w": c[i]["w"], "h": c[i]["h"]}
            hw, hh, m = VW / (2 * f["z"]), VH / (2 * f["z"]), m_px / f["z"]
            g = dict(f)
            g["cy"] = Wr["y"] + Wr["h"] / 2 if 2 * hh >= Wr["h"] + 2 * m else min(max(f["cy"], Wr["y"] - m + hh), Wr["y"] + Wr["h"] + m - hh)
            g["cx"] = Wr["x"] + Wr["w"] / 2 if 2 * hw >= Wr["w"] + 2 * m else min(max(f["cx"], Wr["x"] - m + hw), Wr["x"] + Wr["w"] + m - hw)
            return g
        key(0.0, {**wide, "z": wideZ * 0.99})
        key(0.75, {**wide, "z": wideZ * 1.01}, hold=True)          # opening: the finished set
        skel_in = (0.6, 1.1)                                       # finished -> skeleton
        t = 0.75
        wins_out, late = [], []
        for i, I in enumerate(info):
            regs = I["regions"]
            heads = [r for r in regs if r["kind"] == "header"]
            cards = [r for r in regs if r["kind"] == "card"]
            bands = []
            for r in sorted(cards, key=lambda r: (r["rect"]["y"], r["rect"]["x"])):
                if bands and abs(bands[-1][0]["rect"]["y"] - r["rect"]["y"]) < 60:
                    bands[-1].append(r)
                else:
                    bands.append([r])
            if heads:
                bands = [heads] + bands
            whole = union([x["rect"] for b2 in bands for x in b2])
            if whole["h"] <= 900:
                bands = [[x for b2 in bands for x in b2]]
            stops = []
            for band in bands:
                if stops and union([x["rect"] for x in stops[-1] + band])["h"] < 520:
                    stops[-1] = stops[-1] + band
                else:
                    stops.append(list(band))
            if n == 4 and i == 3 and len(stops) > 2:                          # screen 4's last grid fills during the pull-back
                late += stops[2:]; stops = stops[:2]
            parts, nums, charts = [], [], []
            title_t0 = None
            first_region = stops[0][0]
            # 1) title close-up while it types
            travel = 1.15 if i == 0 else 1.0
            if I["title"]:
                tr = to_canvas(i, I["title"]["rect"])
                ft = clampv(i, {"cx": tr["x"] + 250, "cy": tr["y"] + tr["h"] / 2 + 34, "z": 2.6}, 40)
                arrive = t + travel
                key(arrive, ft)
                parts.append({"part": first_region["base"], "t0": arrive - 0.25, "dur": 0.4})
                title_t0 = arrive - 0.05
                for o in first_region["nums"]:
                    nums.append({**o, "t0": arrive + 0.35, "dur": 1.0})
                tdone = title_t0 + len(I["title"]["full"]) / 30 + 0.35
                key(tdone, {**ft, "z": ft["z"] * 1.03}, hold=True)
                t = tdone
                travel = 0.7
            # 2) stops: close enough to read, panning across rows wider than the view
            for si, stop in enumerate(stops):
                rr = union([to_canvas(i, r["rect"]) for r in stop])
                z = min(VW * 0.9 / min(rr["w"], 980), VH * 0.86 / rr["h"], 2.3)
                z = max(z, wideZ * 1.6)
                hw = VW / (2 * z)
                pan = rr["w"] * z > VW * 0.94
                f0 = clampv(i, {"cx": (rr["x"] + hw - 30 / z) if pan else rr["x"] + rr["w"] / 2, "cy": rr["y"] + rr["h"] / 2, "z": z})
                f1 = clampv(i, {"cx": (rr["x"] + rr["w"] - hw + 30 / z) if pan else f0["cx"], "cy": f0["cy"], "z": z * 1.03})
                arrive = t + travel
                key(arrive, f0)
                order = sorted(stop, key=lambda r: (r["rect"]["x"], r["rect"]["y"]))
                for j, r in enumerate(order):
                    if r is first_region and I["title"]:
                        row_t0 = arrive - 0.2
                    else:
                        r_t0 = arrive - 0.15 + j * (0.32 if pan else 0.2)
                        parts.append({"part": r["base"], "t0": r_t0, "dur": 0.45})
                        for o in r["nums"]:
                            nums.append({**o, "t0": r_t0 + 0.1, "dur": 1.0})
                        row_t0 = r_t0 + 0.28
                    for ci in r["charts"]:
                        charts.append({"i": ci, "t0": row_t0 + 0.05, "dur": 1.2})
                    gap = 0.2 if len(r["rows"]) <= 4 else 0.09
                    for k, rw in enumerate(r["rows"]):
                        parts.append({"part": rw["part"], "t0": row_t0 + k * gap, "dur": 0.4})
                last = max([p["t0"] + p["dur"] for p in parts] + [x["t0"] + x["dur"] for x in charts])
                dwell = max(1.0, min(1.6 if pan else 1.35, last - arrive + 0.2))
                key(arrive + dwell, f1, hold=not pan)
                t = arrive + dwell
                travel = 0.65
            wins_out.append({"parts": parts, "nums": nums, "charts": charts,
                             "title": {"t0": title_t0, "cps": 30} if title_t0 is not None else None})
        key(t + 1.3, {**wide, "z": wideZ * 1.0})
        key(t + 1.3 + 1.9, {**wide, "z": wideZ * 1.02}, hold=True)
        DUR = t + 1.3 + 1.9
        # anything the camera did not stop on reveals during the pull-back, in reading order
        for i, I in enumerate(info):
            done = {p["part"] for p in wins_out[i]["parts"]}
            k = 0
            for r in I["regions"]:
                for pid in [r["base"]] + [rw["part"] for rw in r["rows"]]:
                    if pid not in done:
                        wins_out[i]["parts"].append({"part": pid, "t0": t + 0.15 + k * 0.06, "dur": 0.45}); k += 1
                done.add(r["base"])
                for o in r["nums"]:
                    if not any(x["i"] == o["i"] for x in wins_out[i]["nums"]):
                        wins_out[i]["nums"].append({**o, "t0": t + 0.2, "dur": 0.9})
                for ci in r["charts"]:
                    if not any(x["i"] == ci for x in wins_out[i]["charts"]):
                        wins_out[i]["charts"].append({"i": ci, "t0": t + 0.2, "dur": 1.0})
        S = {"VW": VW, "VH": VH, "cam": cam, "wideZ": wideZ, "skelIn": skel_in, "wins": wins_out}
        json.dump({"S": S, "info": info, "pos": pos, "canvas": [CW, CH], "dur": DUR}, open(f"{OUT}/plan.json", "w"), indent=1)
        await pg.evaluate(HOST_RENDER, S)
        N = round(DUR * FPS)
        frames = range(N) if not PREVIEW else sorted({round(x * FPS) for x in [0.0, 1.5, 2.5, 3.0, 4.6, DUR * 0.4, DUR * 0.62, DUR * 0.8]})
        dt = 1000 / FPS
        prev = -1
        for f in frames:
            await pg.evaluate(STEP_ANIMS, (f - prev) * dt if prev >= 0 else dt)
            prev = f
            await pg.evaluate("(t) => window.__frame(t)", f / FPS)
            await pg.wait_for_timeout(16)
            await pg.screenshot(path=f"{OUT}/frames/{f:04d}.jpg", type="jpeg", quality=92)
            if f % 60 == 0:
                print(f"{f}/{N}", end=" ", flush=True)
        print("\nframes", len(list(frames)), "dur", round(DUR, 2))
        await b.close()

asyncio.run(main())
