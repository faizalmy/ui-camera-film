---
name: ui-camera-film
description: Film any web page or React UI in the Ultramock style with Remotion - a slow tilted 3D camera with shallow depth of field, cut shots that lift from black, component layers that build in one by one (rise, tick fill, wipe, line draw, bar grow, count up, odometer roll), and a slow light wave that lights component outlines during builds, slides and clicks. Works on a captured URL (any site) or a live React component in "drive" mode. Use when asked for "the Ultramock style", a "3D camera on the UI" shot, a cinematic tilted product/website film with depth of field, a build-in or light-wave animation of a page's components, or to reuse the ui-camera-film rig on another page or block. Also makes vertical slide reels (a template or product "what you get" reel) from live filmed component takes, and "skeleton build" films (the uiximran style: finished screens drop to skeleton, then one flat continuous camera tours each live block while it builds - title types, cards fade up, figures count, charts wipe, rows fill - and pulls back; light or dark, 1-4 screens).
metadata:
  author: faizal
---

# UI camera film

Reference grammar: x.com/ultramock/status/2118776590318383538 (camera, DOF, cut shots) and
x.com/nizamdesign/status/2118946555785060781 (component build-in). Everything is a pure function of the
frame: render a frame twice and the PNGs are byte-identical.

## Start a film

1. Copy `template/` to a new folder, `npm i`.
2. **Any web page:** `python3 scripts/capture.py <url> public/page.html --width 1440 --height 900 [--dark] [--full]`
   (Playwright; falls back to installed Chrome). It scrolls once for lazy content, strips scripts and
   inlines every stylesheet, font and image, so the page renders offline, same-origin, identically per frame.
   **A React component** instead: see "React subjects" below.
3. `python3 scripts/list_components.py public/page.html [--all]`: every component with tag, data-slot,
   class, box (page px), border, radius, text, plus `public/page.png`. Pick what builds and what lights.
4. Rewrite the scene (`src/page/scene.ts`, the shipped one targets reui.io): `layers` (build-in) + `sweeps`
   (light waves); set `PAGE.width/height` to the capture's `--width/--height` (with `--full`, the page's full
   height). Write shots and pointer keys (`src/page/PageCamera.tsx`) in page px. A target that matches
   nothing logs `[ui-camera-film] ... matched nothing` in the Studio console: fix it, never ship a static film.
5. Stills, not video: render 6-8 key frames into a contact sheet, zoom crops, render one frame twice and
   `cmp`. Add a `.claude/launch.json` entry (`npx remotion studio src/index.ts --port 3123 --no-open`) and hand
   over the Studio preview. Do not render the mp4 unless asked.

## Engine (`template/src/engine/`)

- `scene.ts`: the choreography as data. `Target` = `sel` under the root, or under the `nth` match of
  `scope` (`sel: ":scope"` = that element), `index` keeps one match.
- `build.ts` `applyBuild(root, t, layers)`: kinds `rise` (fade up `dist` px), `tick` (grow from bottom),
  `wipe` (reveal left to right), `draw` (an SVG line draws along its path), `grow` (bars grow from their own
  base: `from` bottom by default, `left` for horizontal bars, `top` for negative ones), `count` (first number in the text counts from 0, keeps its format),
  `roll` (odometer digit strips, left digits settle first; assumes Tailwind odometer markup: `.sr-only`
  value + `[aria-hidden] .flex-col` strips, else use `count`). `count` rewrites only the first text node
  holding a digit, so icons survive. `stagger` or `spread`, `children: true` for
  nodes that own their inline opacity (motion/AnimatePresence items), `riders` (e.g. separators) take no
  stagger slot. Touched nodes are marked `data-build` with their original inline values, and every marked
  node not mid-build this frame is restored, so frames never depend on render order (checked: a PNG
  sequence's last frame equals a fresh still).
- `wave.ts` `applyWave(root, layer, t, sweeps)`: a soft warm band (sine eased) crosses `x0..x1` and lights
  the outlines it passes (border-only rings, mask exclude, gradient in root coordinates = one front).
  `seed` + `keep` light a deterministic random share; `always` for card panels. `clickSweep(at, pick)` =
  a 1.4 s wave across the pressed element only. On a light fill (luminance > 0.6) the ring turns dark.
- `PageSubject.tsx`: the capture in an iframe; holds the render until load, fonts and images; applies both.
- `charts.ts` `chartLayers(card, at, { dur, step, numbers })`: the whole chart motion of one card in one line,
  e.g. `...chartLayers({ sel: '[data-slot="frame"]', index: 2 }, 4.2)`. Numbers (`.tabular-nums`) count,
  progress wipes, tick rows (`[role="img"] > span`) grow, lines draw, area fills wipe, bars grow, pie/radial
  slices land one by one, dots land last; parts the card lacks are skipped silently (`optional` targets).
  Start here, then add hand-written layers for anything it misses (a big value without `tabular-nums`, rows).
  Limits: negative bars grow from the bottom (write a `grow` layer with `from: "top"`); canvas charts are images.
- Charts: SVG charts (Recharts, Nivo, visx) build per part. Line: `draw` on the path itself
  (`path.recharts-line-curve`), not its `g` (a group falls back to `wipe`); a dashed line draws solid and snaps
  to dashed on landing, so `wipe` it. Bars: `grow` on `.recharts-bar-rectangle path` or any rect/div. Dots, area
  fills and pie slices are separate elements: `rise` or `wipe` them. Canvas charts are one image: `wipe` or `rise`.
- Positions use offsetLeft/Top: the 3D camera breaks getBoundingClientRect.

## Direction (what the user asked for, keep it)

- **Slow, smooth, steady.** Ease-in-out everywhere, 0.7-1.8 s per layer, no snaps, no whip pans.
- **Wide first shot = shells only** (cards, header, titles). Never land the parts there.
- **Parts build in zoomed shots**, one region per shot (~4-4.6 s), camera gliding with the build.
- **Light wave:** only in zoomed shots, after that shot's parts land, over a random subset (never all).
  Also one per click (on the pressed part) and one slow sweep during a slide/drag (across the card,
  NOT following the thumb, never on the rail/thumb). Never in the wide shot.
- **Check every wave is visible in its shot:** the `always` picks must be inside that shot's frame and in
  focus (a tight drag shot hides the panel edge: light the pill under the thumb instead). Check `seed`
  picks (compute `rand(seed, n)`) so the subset is never all and never empty. Click waves (1.4 s) must end
  before their shot cuts; frame each click target inside its shot and near the focus centre.
- The last shot runs to the end of the film (no frozen tail).
- Shot grammar (ref v1): cut, not swept; each shot lifts from near-black in ~0.35 s; mean luma 9-15/255;
  front near-static, macro ~7 %w/s pan, tilted wide ~2 %w/s. Close shots `dof` 5-12, `focusScale` 1.6.

## Camera rig (`template/src/CameraRig.tsx`, `rig.ts`)

`CameraRig` props: `cam` (`rx ry rz s lx ly dof`), `panel()` (rendered twice for DOF, keep it pure),
`pointer`, `width`, `zoom`, `radius`, `slab`, `fade`, `focusScale`. `shotAt(shots, t)`, `shotFade(shots, t)`,
`pointerFrom(keys, clicks, t, holds)`, `clickKeys`. Layout zoom 1.5-2.5 so text stays sharp up close.

| # | Layer | File |
|---|---|---|
| 0 | bay `#050505` + grain (background only) | `CameraRig.tsx`, `layers/Finish.tsx` |
| 1 | subject: captured page or React component | `engine/PageSubject.tsx` or your panel |
| 2 | build-in cascade | `engine/build.ts` + scene |
| 3 | light-wave outlines | `engine/wave.ts` + scene |
| 4 | 3D plane, slab, DOF (blurred copy + sharp copy masked at the look point) | `CameraRig.tsx` |
| 5 | pointer inside the plane, press dip on clicks | `layers/Pointer.tsx` |
| 6 | vignette, per-shot fade | `layers/Finish.tsx`, `rig.ts` |

## React subjects (live state, real clicks)

A captured page is static: clicks are visual (pointer + wave). For state that changes on click, render the
component itself in "drive" mode: add an optional `drive` prop that overrides its state and turns every
timer off; keep markup, classes and durations. `examples/` holds two worked films on ReUI Pro blocks (the
choreography only; install the blocks yourself with the shadcn CLI and a license): `reui-ai-usage`
(ruler drag, radio card, chip toggles, switch, Save, all on the engine via `scene.ts`) and
`reui-agent-activity` (steps ticking, typing, approvals).

- **Seeked CSS transitions:** inside ~0.4 s after each state change, render the prior state with `.freeze`
  (transition none), flush style, commit the new state, pause every `CSSTransition` and seek it to
  (t - event). See `examples/reui-ai-usage/UsagePanel.tsx`. Each drag step is an event.
- **motion/react** runs on wall time: `MotionGlobalConfig.skipAnimations = true` in Root; OR it into any
  `useReducedMotion()` check.
- **Network images** race the screenshot: `delayRender` until the `<img>` is complete, with no wall-clock
  fallback (a timeout must fail the render, never swap content).
- **Toasts** fired from events cannot be replayed; end the click on its press or a state the UI shows.
- **Dark theme on `<html>`** (tokens resolve at `:root`). Load the UI's own fonts (`@remotion/google-fonts`).
- **Translucent panels glow through the DOF blur:** both copies sit on the same opaque plate (built in).
- **Multi-card subjects:** `slab={false}`, so the gap between cards stays bay colour.

## Slide reel (vertical "what you get" reel, live component takes)

A second composition for 1080x1920 reels: an intro (tilted screen, push-in), numbered slides (label,
two-weight headline, one line of body, one visual), a fixed footer and an end card, all on one ground.
Motion is measured frame by frame from a reference reel (`src/reel/spec.ts`); look and copy live in the
project's `reel.ts`. Each visual is a **take**: `scripts/film.py` films the page's core component in use
(the engine's build-in injected into the live page, then real clicks, typing, scrolls, a drawn cursor),
frame-stepped on a faked page clock, so takes are smooth at any screenshot speed. A follow camera (`cam` beats) eases onto each
component as it is used, so one take can show every control on a page; a `list` slide covers "what you get". On a music bed (`music` in
`reel.ts`, `bpm` in `takes.json`) slides start on bar lines, every click lands on a beat with a soft tap
(`scripts/taps.py` pre-mixes them sample-accurate), and the ReUI dot replaces the arrow cursor. The footer stays
clear of the platform caption zone (bottom 20%, right 12%); zoomed takes feather their cut edges.
Before posting: `scripts/check_takes.py` (every click visible and readable), render at 10 Mbps,
`scripts/export.py` (-14 LUFS, true peak under -1 dBTP, bt709, never overwrites), then the review checklist.
Full spec, take recipe, export and verification: `references/slide-reel.md`. Worked example:
`examples/reui-robot-fleet-reel/` (a ReUI template, nine takes).

## Skeleton build (flat camera, live blocks, no Remotion)

A different grammar from the tilted rig: one continuous flat camera over a canvas of 1-4 live screens, after
x.com/uiximran/status/2129933172746129593. The finished screens float on a plain canvas, drop to skeleton,
then each screen builds while the camera visits it: a title close-up while the title types, then a glide
across each row of cards (panning wide rows) as covers lift, figures count up, charts wipe in and rows fill.
It ends on a pull-back to the finished set. Silent, 1600x1200, 30 fps, light or dark (`THEME`).
`THEME=light python3 template/scripts/skeleton_build.py out <preview-url> [...]` (Playwright, frame-stepped,
no checkout). Measured beats, how it works, the rules it taught and the check list are in
`references/skeleton-build.md`; worked example: `examples/reui-ai-ops-build/`.

## Gotchas

- Grain sits under the plane, never over the UI.
- Captures can be large (tens of MB with inlined images); fine for Remotion's static server. capture.py parks
  CSS animations on their end state, turns canvases into images, writes CSS-in-JS rules out, keeps `<link
  media>`, and warns about remote assets it could not inline. Not captured: shadow DOM, adoptedStyleSheets,
  video. Use `--full` + a taller `PAGE.height` to film below the fold.
- The wave layer is appended to `<body>`: avoid `body > :last-child` style selectors in a page scene.
- Use `--image-format=png` for sequences when comparing frames (the config renders JPEG).
- Fixed/sticky elements in a capture have offsetParent null: target their children or skip them.
- `rm` of a glob after `cd` is blocked by the safety check: write stills into a fresh `out/` folder.
- zsh reads `$v:a`, `$v:h`, `$v:t` as path modifiers: in a loop over filter values write `${v}:attack=...`,
  or every ffmpeg call fails and a stale output file gets measured instead.
