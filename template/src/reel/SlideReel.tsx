// Composition "SlideReel": a vertical "what you get" reel. Intro (tilted screen, push-in), numbered
// slides (label, two-weight headline, one line of body, one product visual), a fixed footer, an end card.
// Motion = spec.ts (measured). Look and copy = the Reel object (reel.ts). Pure function of the frame.
import { useEffect, useState, type CSSProperties, type ReactNode } from "react"
import { AbsoluteFill, Audio, Img, Sequence, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion"
import { SPEC, REF_FPS, easeOutCubic, easeOutQuad, lin } from "./spec"

/** A filmed take (scripts/film.py): a PNG sequence of one component in use, played from the visual's entry. */
export type Take = {
  dir: string; size: [number, number] /* CSS px of the clip */; frames: number; fps: number
  cursor?: ([number, number, number] | null)[] // per frame [x, y, down] in clip CSS px: the reel draws the pointer
  clicks?: number[] // take frames where a click pressed (a soft tap plays on each)
  zoom?: number[] // per frame camera zoom (1 = home): the plate feathers its edges while zoomed in
  feather?: boolean // false: crop zoomed frames cleanly (dark frames on a light plate turn a fade into a halo)
}
export type Visual = {
  src?: string // a still under public/, e.g. "shots/map.png" (scripts/shoot.py)
  take?: Take // or a filmed take; plays from the moment the visual starts to enter
  page?: [number, number] // CSS px of the screenshot (default 1440x900); images are 2x
  crop?: [number, number, number, number] // x, y, w, h in those CSS px
  width?: number // shown width in reel px (default 960)
  swap?: string // a second screenshot that crossfades in mid-slide (same page size and crop)
}
/** A slide shows one visual, or a list (e.g. "what you get": title + one line of detail per row). */
export type Slide = { label?: string; head: [string, string]; body?: string; visual?: Visual; list?: { title: string; detail?: string }[]; hold?: number /* s */ }
export type Look = {
  ground: string // CSS background of the whole reel (one surface, start to end)
  ink: string; sub: string; accent: string // headline, body/counter, label
  plate: string; plateEdge: string; shadow: string // frame around each screenshot
  display: string; body: string // font-family stacks
  fonts?: { family: string; src: string; weight: number }[] // self-hosted, under public/
  grain?: number // 0..1 opacity of the ground grain (behind everything)
}
export type Reel = {
  look: Look
  footer: { title: string; stack: string; url: string }
  intro?: { label?: string; head: [string, string]; visual: Visual; tilt?: { rx: number; ry: number; rz: number; x: number; y: number; width: number } }
  slides: Slide[]
  end: { label?: string; title: string; title2?: string; sub?: string; stack?: string; url: string }
  /** Music bed. Slides and the end card start on bar lines; takes filmed on the same bpm (film.py "bpm")
      then click on its beats. `firstBeat`: seconds of beat 0 in the file. `endBeat`: the file's beat the
      end card lands on (e.g. where the kick stops); the file start is worked back from it. */
  music?: { src: string; bpm: number; firstBeat: number; endBeat?: number; startBeat?: number; volume?: number; click?: string; clickVolume?: number
            taps?: string /* scripts/taps.py: every click pre-mixed on the music's beat, sample-accurate; plays from frame 0 */ }
}

const S = SPEC
const r30 = (s: number) => s * REF_FPS

/** Every boundary in reference frames (30 fps). */
export function timeline(reel: Reel) {
  // With music, every boundary rounds up to the next bar line (4 beats).
  const bar = reel.music ? (4 * 60 * REF_FPS) / reel.music.bpm : 0
  const snap = (f: number) => (bar ? Math.ceil(f / bar - 0.02) * bar : f)
  const introHold = reel.intro ? snap(S.intro.hold) : 0
  let e = introHold
  const slides = reel.slides.map((s) => {
    // A take sets its own slide length (the take runs the whole time the visual is on screen).
    const k = s.visual?.take
    const hold = s.hold ? r30(s.hold) : k ? Math.round((k.frames / k.fps) * REF_FPS) : s.visual?.swap || s.list ? S.hold.swap : S.hold.plain
    const row = { start: e, exit: e + snap(hold) - S.gap }
    e += snap(hold)
    return row
  })
  const end = slides.length ? slides[slides.length - 1].exit + S.gap : e
  return { introExit: reel.intro ? introHold - S.gap : -1, slides, end, total: end + snap(S.end.hold), bar }
}
export const reelFrames = (reel: Reel, fps: number) => Math.ceil((timeline(reel).total / REF_FPS) * fps)

const textIn = (r: number, at: number, rise: number = S.text.rise, fade: number = S.text.fade, dur: number = S.text.riseDur) => ({
  opacity: lin((r - at) / fade),
  y: rise * (1 - easeOutCubic((r - at) / dur)),
})
const exitO = (r: number, x: number) => (x < 0 ? 1 : lin(1 - (r - x) / S.exit.fade))
const gone = (r: number, x: number) => x >= 0 && r >= x + S.exit.fade

function useFonts(look: Look) {
  const [hold] = useState(() => delayRender("reel fonts"))
  const [ready, setReady] = useState(false)
  useEffect(() => {
    Promise.all((look.fonts ?? []).map(async (f) => {
      const face = new FontFace(f.family, `url(${staticFile(f.src)})`, { weight: String(f.weight) })
      document.fonts.add(await face.load())
    })).then(() => setReady(true))
  }, [])
  // Release the frame only after a render with the real fonts (headline fitting measures them).
  useEffect(() => { if (ready) continueRender(hold) }, [ready])
  return ready
}

/** Largest size <= max at which the widest headline line fits the text column (no edge kissing). */
let measureCtx: CanvasRenderingContext2D | null = null
function fitSize(look: Look, lines: string[], max: number, width: number) {
  measureCtx ??= document.createElement("canvas").getContext("2d")
  if (!measureCtx) return max
  const w = Math.max(...lines.map((t, i) => {
    measureCtx!.font = `${i === 0 ? 700 : 300} ${max}px ${look.display}`
    return measureCtx!.measureText(t).width * 1.012 // + the -0.012em tracking we take back
  }))
  return w > width ? Math.floor((max * width) / w) : max
}

/** The take frame shown `t` seconds after the visual starts (held on its last frame after the end). */
const takeFrame = (k: Take, t: number) => `${k.dir}/${String(Math.min(k.frames, Math.max(1, Math.floor(t * k.fps) + 1))).padStart(4, "0")}.png`

/** The ReUI dot as the pointer: a solid disc with a light ring, pressed smaller on a click. No trail: at
    reel scale a trail reads as loose dots or a stray line. */
function Dot({ track, i, k }: { track: NonNullable<Take["cursor"]>; i: number; k: number }) {
  const p = track[Math.max(0, Math.min(track.length - 1, i))]
  if (!p) return null
  return (
    <svg style={{ position: "absolute", inset: 0, width: "100%", height: "100%", overflow: "visible" }}>
      <circle cx={p[0] * k} cy={p[1] * k} r={p[2] ? 5.5 : 7} fill="#0a0a0a" stroke="rgba(255,255,255,0.92)" strokeWidth={1.75} />
    </svg>
  )
}

/** While the camera is zoomed in, the cut edges of the page fade out instead of slicing type flat. */
function feather(z: number): CSSProperties {
  const f = Math.round(36 * lin((z - 1) / 0.4))
  if (f < 1) return {}
  const g = (dir: string) => `linear-gradient(${dir}, transparent 0, #000 ${f}px, #000 calc(100% - ${f}px), transparent 100%)`
  const m = `${g("to right")}, ${g("to bottom")}`
  return { maskImage: m, WebkitMaskImage: m, maskComposite: "intersect", WebkitMaskComposite: "source-in" }
}

function Plate({ v, look, frameR = 0, t = 0, maxH = Infinity }: { v: Visual; look: Look; frameR?: number; t?: number; maxH?: number }) {
  const [pw, ph] = v.take ? v.take.size : v.page ?? [1440, 900]
  const [cx, cy, cw, ch] = v.take ? [0, 0, pw, ph] : v.crop ?? [0, 0, pw, ph]
  const pad = 10
  // Tall clips shrink to maxH so the plate never reaches the footer.
  const width = Math.min(v.width ?? W_TEXT, ((maxH - pad * 2) * cw) / ch + pad * 2)
  const inner = width - pad * 2, k = inner / cw
  const fi = v.take ? Math.min(v.take.frames, Math.max(1, Math.floor(t * v.take.fps) + 1)) - 1 : 0
  const img = (src: string, style?: CSSProperties) => (
    <Img src={staticFile(src)} style={{ position: "absolute", left: -cx * k, top: -cy * k, width: pw * k, height: ph * k, ...style }} />
  )
  return (
    <div style={{
      width, padding: pad, borderRadius: 26, background: look.plate,
      // Self-coloured edge + one tight shadow from above; no halo.
      boxShadow: `inset 0 1px 0 rgba(255,255,255,0.55), 0 0 0 1px ${look.plateEdge}, 0 22px 34px -22px ${look.shadow}`,
    }}>
      <div style={{ position: "relative", width: inner, height: ch * k, borderRadius: 16, overflow: "hidden", ...(v.take?.zoom && v.take.feather !== false ? feather(v.take.zoom[fi] ?? 1) : {}) }}>
        {img(v.take ? takeFrame(v.take, t) : v.src!)}
        {v.swap ? img(v.swap, { opacity: frameR }) : null}
        {v.take?.cursor ? <Dot track={v.take.cursor} i={fi} k={k} /> : null}
      </div>
    </div>
  )
}

function Grain({ opacity }: { opacity: number }) {
  return (
    <AbsoluteFill style={{ opacity, mixBlendMode: "overlay" }}>
      <svg width="100%" height="100%">
        <filter id="reel-grain"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7" stitchTiles="stitch" /><feColorMatrix type="saturate" values="0" /></filter>
        <rect width="100%" height="100%" filter="url(#reel-grain)" />
      </svg>
    </AbsoluteFill>
  )
}

const L = S.layout
const abs = (style: CSSProperties): CSSProperties => ({ position: "absolute", ...style })

function Head({ head, look, top }: { head: [string, string]; look: Look; top: number }) {
  const size = fitSize(look, head, L.headSize, W_TEXT)
  const line: CSSProperties = { fontFamily: look.display, fontSize: size, lineHeight: L.headLead, color: look.ink, letterSpacing: "-0.012em", whiteSpace: "nowrap" }
  return (
    <div style={abs({ left: L.margin, top })}>
      <div style={{ ...line, fontWeight: 700 }}>{head[0]}</div>
      <div style={{ ...line, fontWeight: 300 }}>{head[1]}</div>
    </div>
  )
}

function Label({ text, look, right }: { text?: string; look: Look; right?: string }) {
  const s: CSSProperties = { fontFamily: look.body, fontSize: 26, fontWeight: 600, top: L.labelTop }
  return (
    <>
      {text ? <div style={abs({ ...s, left: L.margin, color: look.accent })}>{text}</div> : null}
      {right ? <div style={abs({ ...s, right: L.margin, color: look.sub, fontWeight: 500, fontVariantNumeric: "tabular-nums" })}>{right}</div> : null}
    </>
  )
}

function Fade({ o, y, children }: { o: number; y: number; children: ReactNode }) {
  return <AbsoluteFill style={{ opacity: o, transform: `translateY(${y}px)` }}>{children}</AbsoluteFill>
}

export function SlideReel({ reel }: { reel: Reel }) {
  const ready = useFonts(reel.look)
  const frame = useCurrentFrame()
  const { fps, durationInFrames } = useVideoConfig()
  const r = (frame / fps) * REF_FPS
  const tl = timeline(reel)
  const { look } = reel
  const n = reel.slides.length
  const pad2 = (i: number) => String(i).padStart(2, "0")

  const intro = reel.intro && !gone(r, tl.introExit) ? (() => {
    const it = reel.intro!
    const t = textIn(r, S.intro.textStart, S.intro.rise, S.intro.textFade, S.intro.riseDur)
    const o = exitO(r, tl.introExit)
    const tilt = it.tilt ?? { rx: 30, ry: 0, rz: 13, x: 560, y: 1200, width: 1180 }
    const push = S.intro.push.from + (1 - S.intro.push.from) * easeOutQuad(r / S.intro.push.dur)
    return (
      <AbsoluteFill style={{ opacity: o }}>
        {/* The screen is on frame 0; only the camera pushes in. */}
        <div style={abs({ left: tilt.x - tilt.width / 2, top: tilt.y - 400, width: tilt.width, perspective: 2600 })}>
          <div style={{ transform: `scale(${push}) rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg) rotateZ(${tilt.rz}deg)`, transformOrigin: "50% 50%" }}>
            <Plate v={{ ...it.visual, width: tilt.width }} look={look} t={r / REF_FPS} />
          </div>
        </div>
        <Fade o={t.opacity} y={t.y}>
          <Label text={it.label} look={look} />
          <Head head={it.head} look={look} top={L.headTop} />
        </Fade>
      </AbsoluteFill>
    )
  })() : null

  const slides = reel.slides.map((s, i) => {
    const { start, exit } = tl.slides[i]
    if (r < start || gone(r, exit)) return null
    const o = exitO(r, exit)
    const t = textIn(r, start)
    const v = textIn(r, start + S.visual.delay, S.visual.rise, S.visual.fade, S.visual.riseDur)
    const swap = s.visual?.swap ? lin((r - start - S.swap.at) / S.swap.fade) : 0
    return (
      <AbsoluteFill key={i} style={{ opacity: o }}>
        <Fade o={t.opacity} y={t.y}>
          <Label text={s.label} look={look} right={`${pad2(i + 1)} / ${pad2(n)}`} />
          <Head head={s.head} look={look} top={L.headTop} />
          {s.body ? (
            <div style={abs({ left: L.margin, top: L.bodyTop, width: W_TEXT, fontFamily: look.body, fontSize: L.bodySize, lineHeight: 1.36, color: look.sub })}>{s.body}</div>
          ) : null}
        </Fade>
        <Fade o={v.opacity} y={v.y}>
          {s.visual ? (
            <AbsoluteFill style={{ alignItems: "center" }}>
              <div style={abs({ top: L.visualCenter, left: "50%", transform: "translate(-50%, -50%)" })}>
                <Plate v={s.visual} look={look} frameR={swap} t={(r - start - S.visual.delay) / REF_FPS} maxH={L.visualMaxH} />
              </div>
            </AbsoluteFill>
          ) : null}
          {s.list ? <List rows={s.list} look={look} top={L.listTop} /> : null}
        </Fade>
      </AbsoluteFill>
    )
  })

  // Footer: hard cut in when the intro has gone, hard cut out when the last slide has gone.
  const footerOn = r >= (reel.intro ? tl.introExit + S.exit.fade : 0) && (n === 0 || !gone(r, tl.slides[n - 1].exit))
  // Left column only, above the bottom 20% where the platform puts its caption and buttons.
  const footer = footerOn ? (
    <div style={abs({ left: L.margin, top: L.footerTop })}>
      <div style={{ fontFamily: look.display, fontWeight: 700, fontSize: 40, color: look.ink, lineHeight: 1.1 }}>{reel.footer.title}</div>
      <div style={{ marginTop: 12 }}><Url text={reel.footer.url} look={look} size={28} /></div>
    </div>
  ) : null

  const endCard = r >= tl.end ? (() => {
    const e = reel.end, E = tl.end, en = S.end
    const pill = lin((r - E - en.pill.at) / en.pill.fade)
    const ti = textIn(r, E + en.title.at, en.title.rise, en.title.fade, en.title.riseDur)
    const sub = lin((r - E - en.sub.at) / en.sub.fade)
    const url = textIn(r, E + en.url.at, en.url.rise, en.url.fade, en.url.riseDur)
    const c: CSSProperties = { position: "absolute", left: 0, right: 0, textAlign: "center" }
    return (
      <AbsoluteFill>
        {e.label ? <div style={{ ...c, top: 556, opacity: pill, fontFamily: look.body, fontSize: 28, fontWeight: 600, color: look.accent }}>{e.label}</div> : null}
        <div style={{ ...c, top: 640, opacity: ti.opacity, transform: `translateY(${ti.y}px)` }}>
          {/* Both lines fit the text column (never past the 97 px margin), whatever the product name. */}
          <div style={{ fontFamily: look.display, fontWeight: 700, fontSize: fitSize(look, [e.title], 168, W_TEXT), lineHeight: 0.95, color: look.ink, letterSpacing: "-0.015em" }}>{e.title}</div>
          {e.title2 ? <div style={{ fontFamily: look.display, fontWeight: 300, fontSize: fitSize(look, ["", e.title2] /* index 1 = light weight */, 76, W_TEXT), lineHeight: 1.1, color: look.ink, marginTop: 12 }}>{e.title2}</div> : null}
        </div>
        <div style={{ ...c, top: 970, opacity: sub }}>
          {e.sub ? <div style={{ fontFamily: look.body, fontSize: 34, color: look.sub }}>{e.sub}</div> : null}
          {e.stack ? <div style={{ fontFamily: look.body, fontSize: 25, color: look.sub, marginTop: 18, opacity: 0.8 }}>{e.stack}</div> : null}
        </div>
        <div style={{ ...c, top: 1170, display: "flex", justifyContent: "center", opacity: url.opacity, transform: `translateY(${url.y}px)` }}>
          <Url text={e.url} look={look} size={46} />
        </div>
      </AbsoluteFill>
    )
  })() : null

  return (
    <AbsoluteFill style={{ background: look.ground, overflow: "hidden", visibility: ready ? "visible" : "hidden" }}>
      {look.grain ? <Grain opacity={look.grain} /> : null}
      {intro}
      {slides}
      {footer}
      {endCard}
      {reel.music ? <Music m={reel.music} tl={tl} fps={fps} total={durationInFrames} /> : null}
      {reel.music?.taps ? <Audio src={staticFile(reel.music.taps)} volume={reel.music.clickVolume ?? 0.5} /> : null}
      {reel.music?.click && !reel.music.taps ? reel.slides.flatMap((s, i) => (s.visual?.take?.clicks ?? []).map((c, j) => {
        const k = s.visual!.take!
        const at = Math.round(((tl.slides[i].start + S.visual.delay) / REF_FPS + c / k.fps) * fps)
        return <Sequence key={`${i}-${j}`} from={at} durationInFrames={Math.round(fps)}><Audio src={staticFile(reel.music!.click!)} volume={reel.music!.clickVolume ?? 0.5} /></Sequence>
      })) : null}
    </AbsoluteFill>
  )
}

const W_TEXT = 1080 - L.margin * 2

/** The bed, cut in so the end card's bar lands on `endBeat` (or from `startBeat`), faded out over the last second. */
function Music({ m, tl, fps, total }: { m: NonNullable<Reel["music"]>; tl: ReturnType<typeof timeline>; fps: number; total: number }) {
  const beat = 60 / m.bpm
  const startBeat = m.startBeat ?? (m.endBeat !== undefined ? m.endBeat - Math.round((tl.end / REF_FPS) / beat) : 0)
  const from = Math.max(0, m.firstBeat + startBeat * beat)
  return <Audio src={staticFile(m.src)} trimBefore={Math.round(from * fps)} volume={(f) => (m.volume ?? 0.6) * lin((total - f) / fps)} /* the 15 ms fade-in is done at export */ />
}

/** Rows set by type alone: a display-weight title, one quiet line under it, space between (no rules). */
function List({ rows, look, top }: { rows: { title: string; detail?: string }[]; look: Look; top: number }) {
  return (
    <div style={abs({ left: L.margin, top, width: W_TEXT, display: "flex", flexDirection: "column", gap: L.listGap })}>
      {rows.map((row) => (
        <div key={row.title}>
          <div style={{ fontFamily: look.display, fontWeight: 700, fontSize: L.listSize, lineHeight: 1.05, color: look.ink, letterSpacing: "-0.01em" }}>{row.title}</div>
          {row.detail ? <div style={{ fontFamily: look.body, fontSize: 28, lineHeight: 1.3, color: look.sub, marginTop: 6 }}>{row.detail}</div> : null}
        </div>
      ))}
    </div>
  )
}

/** The link: display weight, with an up-right arrow drawn to match the type. */
function Url({ text, look, size }: { text: string; look: Look; size: number }) {
  const a = size * 0.62
  return (
    <div style={{ display: "flex", alignItems: "center", gap: size * 0.22, fontFamily: look.display, fontWeight: 700, fontSize: size, color: look.ink, lineHeight: 1 }}>
      <span>{text}</span>
      <svg width={a} height={a} viewBox="0 0 20 20" style={{ marginTop: size * 0.06 }}>
        <path d="M5 15 L15 5 M7.5 5 H15 V12.5" fill="none" stroke={look.ink} strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  )
}
