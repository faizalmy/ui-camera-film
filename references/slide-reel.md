# Slide reel: a vertical "what you get" reel with live component takes

`template/src/reel/`: `SlideReel.tsx` (the composition), `spec.ts` (motion, measured), and a project
`reel.ts` (look and copy). Every visual is a **take**: a frame-stepped PNG sequence of one page's core
component being used (build-in, then a real click, type or scroll), filmed by `scripts/film.py`.
Plain screenshots (`scripts/shoot.py`) still work as `src`, but a showcase wants takes.

## The grammar (measured, `spec.ts`)

Measured on a 1080x1920 30 fps reel with per-frame least-squares fits (`scripts/reel-measure/`).
Frames are reference frames (30 fps); the engine converts to any fps.

| Piece | In | Out |
|---|---|---|
| Slide text (label, counter, headline, body) | together, no stagger: opacity linear 11 f, rise 14 px easeOutCubic 16 f | linear 8.5 f, no move, no blur |
| Slide visual | 3 f after the text: linear 12 f, rise 30 px easeOutCubic 18 f, **no scale** | with the text |
| Next slide | text starts 12 f after the exit starts | |
| Holds | 99 f plain, 126 f with a swap or an interaction, 150 f for the busiest | |
| Intro | visual on screen at frame 0, camera push 0.91 to 1 easeOutQuad 90 f; text at f 4, 14 f, 16 px | slide 1 text at f 106 |
| Footer | absent in the intro, hard cut in when it has gone | hard cut out after the last slide |
| End card | label E+0 (10 f), title E+3 (14 f, 18 px), sub E+14 (11 f), URL E+21 (12 f, 10 px) | hold 104 f |

Layout at 1080x1920: margin 97, label top 200, headline 92 px from 296 (two lines, bold then light, fitted
so the widest line never touches the margin), body 34 px at 508 (one line), plate 600-1380 (centre 990, max
780 tall, no wider than the text column), footer at 1412 in the left column only. The end card's title and
second line are fitted the same way (max 168 / 76 px), so a long product name shrinks instead of reaching the edge.

**Platform UI zones.** Instagram, TikTok and Shorts lay the caption and buttons over the bottom ~20% (y >= 1536)
and the right ~12% (x >= 950). Nothing that must be read sits there: the footer is the title and the link,
left-aligned, ending by ~1500. The reference reel's footer at 1566 sits under the caption, so it moved up.
No entry blur was found (fits give 0-1 px, within codec softening), so none is drawn.

## Takes (`scripts/film.py`)

```
python3 scripts/film.py takes.json public/takes [name ...]   # run from the project root
```

- The page clock is faked (`page.clock`: Date, timers, rAF, performance.now) and every Web/CSS animation is
  paused and stepped by 1/fps, so each PNG is exactly one frame later however slow the screenshot is.
- Clicks are real (`page.mouse`), glided in with easeInOutCubic over 0.55 s; a cursor is drawn in the page.
- `build`: the engine's own layers (`applyBuild`, bundled from `src/engine/live.ts` with esbuild and
  injected), in take seconds. `{"chart": Target, "at", "dur", "details"?, "numbers"?}` expands through
  `chartLayers`: counts, rows, bars, lines. Use `details: false` when the first frame must look whole.
- Each take writes `public/takes/<name>/0001.png...` and an entry in `public/takes/index.json`
  (`{dir, size, frames, fps}`). In `reel.ts`: `import takes from "../../public/takes/index.json"` and
  `visual: { take: takes.robot }`. The take plays from the moment the visual starts to enter.

### Showing every component on a page (follow camera)

A take can walk through every interactive piece of a page: film the whole main column as the clip,
then add `cam` beats that ease the camera onto each component as it is used and back to `"home"`.
`"cam": "<selector>"` frames that element (+ `pad`), `[x, y, w]` frames a rect; the clip's aspect and
output size never change. Set `"dpr": 3` on such takes so zoomed frames stay sharp.

- List the page's controls first (tabs, radios, buttons with aria-labels, dropdown triggers, map markers)
  and give each a beat about 1.1-1.3 s apart: cam onto the widget, then its control, then the next.
- Frame dialogs one beat after they open (`{"b": click + 1, "cam": "[role=dialog]", "pad": 40, "durB": 1}`)
  and close them the way a person would: click their Cancel button. Escape is fine for menus and popovers.
  The stepper finishes closing animations, so they unmount.
- Finish every cam move before the next click starts its glide (a click glides for the beat before it): a
  press during a move can land outside the frame, and the viewer never sees the dot reach it.
- Frame whole widgets. A cam rect that cuts through a line of text is softened by the plate's edge feather
  (film.py logs the zoom per frame; the plate fades its cut edges while zoomed), but pick edges that fall
  between columns or rows where you can. Set `"feather": false` on a take whose zoomed frames are dark
  (a dark theme on a light plate): the fade then reads as a muddy halo, and a clean crop is better. The zoom
  is still logged (check_takes.py reads it).
- A click on an unzoomed 900 px clip shows UI text at about 10 px on a phone. Give every click a cam beat
  onto its widget unless the change it makes is big (a whole panel, a theme); check_takes.py lists the rest.
- Every claim in a slide's headline or body needs its click in the take (a "recall" needs Return to hub).
  Leave out tabs whose panel is empty or still loading in the demo.
- Selectors resolve to the first *visible* match (responsive layouts keep hidden duplicates).
- Some clicks remove other controls (opening a detail can hide sibling buttons): order beats so each
  target still exists, and run one `film.py` per take in a loop so a missing target fails only that take:
  `for t in a b c; do python3 scripts/film.py takes.json public/takes $t 2>&1 | grep -E "^take |Error"; done`
  (run it in the background: a 4-bar take at dpr 3 takes a few minutes). A line with no `take <name>` means
  that take failed and index.json still holds its old entry; re-run that one.
- Screenshots are retried once (map tiles can stall one past Playwright's 30 s timeout).
- The slide's hold follows the take's length when `hold` is not set.

### On the beat, with the ReUI dot as the pointer

The ReUI films (the Refreshed identity film) use the logo's dot as the cursor and put every move on the
music's beat. The reel does the same:

- `takes.json` top level: `"bpm": 116, "lead": 0.1, "drawCursor": false`. Write beats as `"b"` (beat from
  the take's start), lengths as `"durB"`, take length as `"bars"`. A click glides for exactly one beat, so
  the dot sets off on one beat and presses on the next; a cam move starts and ends on beats.
- film.py then draws no cursor; it logs the pointer per frame (through the camera) and the click frames
  into `index.json`. The reel draws the dot over the take (solid ink disc, 2 px light ring so it reads on
  dark UI, smaller while pressed; no trail, which reads as loose dots at reel scale) and plays a tap on
  every click. Top-level `"aim": [0.8, 0.8]` presses each click at the target's lower right, so the dot
  does not sit on the button's label (a beat's own `"aim"` overrides it).
- Taps: `python3 scripts/taps.py` (after film.py) pre-mixes every click sound into `public/audio/taps.wav`,
  snapped to the nearest music beat as the reel plays it, the click's peak landing with the kick's. Set
  `music.taps: "audio/taps.wav"`. Without it the reel falls back to one `<Sequence>` per click, which can only
  start on a whole frame (up to 33 ms off the beat). Re-run taps.py whenever a take or a hold changes.
- film.py fires every beat on the nearest frame (half a frame early), so a press is never a frame late.
- `reel.ts`: `music: { src, bpm, firstBeat, endBeat, volume, click }`. Every slide and the end card start on
  a bar line, so a take's beat n plays on the music's beat. `endBeat` lands the end card where the track
  changes (Pixel Lattice: beat 188, where the kick stops); the file start is worked back from it.
- Find a track's grid once: `firstBeat` is the first kick in seconds; a per-bar RMS/low-band table shows
  the phrase breaks (Pixel Lattice drops its kick for one bar every 32 beats).
- Holds round up to whole bars, so a 4-bar take (8.28 s at 116 BPM) is a 4-bar slide.

### A list slide ("what you get")

`{ label: "What you get", head: [...], list: [{ title, detail }], hold: 5.8 }` instead of `visual`: rows
set by type alone (display title, one quiet line), entering with the visual's timing. Take every line
from the product page; no claims it does not make. Three rows per slide, details under ~45 characters:
a viewer reads about 4 words a second, so six rows in one slide cannot be read. Split into two slides.

### Writing a take

- **One core component per page, clipped to it** (`clip: [x, y, w, h]` in CSS px, or a selector). Aim for
  an aspect between 1.0 and 1.6 so the plate is big on a phone; a 900 px wide clip shows at ~1x.
- **Timeline inside a 4.2 s slide** (hold 126 f, ~4.0 s visible): build-in 0.1-1.3 s, the interaction at
  ~2.0 s, its result on screen for at least 1.5 s before the exit. Type at ~20 cps. Beats go in `beats`.
- Take length >= the visual's time on screen: `(hold - 12 - 3 + 8.5) / 30` s (intro: `(106 - 12 + 8.5) / 30`).
- Find hooks first: data-slot boxes (`[data-slot=widget]`, `kpi-card`, `tabs-content`), `role=tab` names,
  button labels, menu radios. Dismiss product tours with `storage` (run `scripts/shoot.py --discover`).
- Toasts that land outside the clip do not show: pick a state change inside it (a badge, a button that
  changes label) as the proof of the click.
- Maps (MapLibre) and other network-fed canvases: give `settle` 4 s, and check the frames for blank tiles.

## Before you publish

Order: film, `check_takes.py`, `taps.py`, render, `export.py`, review. Every step is cheap next to a re-post.

1. `python3 scripts/check_takes.py public/takes --sheet out/checks`: ERROR = a click the viewer cannot see
   (fix the beat); WARN = a click mid-cam-move or on unzoomed small UI. Look at `out/checks/<take>-clicks.jpg`:
   the dot must leave the control's label readable and the click's result must show.
2. Render (`--video-bitrate=10M`; Remotion's default ~2 Mbps smears small UI text), in the background: an
   87 s reel of PNG takes renders in about 10 minutes.
3. A contact sheet every 2.5 s (`ffmpeg -i out/reel.mp4 -vf "fps=1/2.5,scale=270:-1,tile=9x4" -frames:v 1 sheet.jpg`)
   plus full-size frames of the end card and one slide with its footer.
4. Review against the checklist below, ideally by a fresh agent given the file, the copy, the product's
   facts and this list (not your own conclusions). A first pass found 3 blockers in a reel that "looked done".

**Checklist** (each item failed at least once on a real reel):
- Copy: every claim is on the product page, in its words ("ready to run", not "ready to ship"); a demo with
  no backend never "works"; no em dashes. Headline and body name what is shown, not a list of clicks.
- Every claim in a slide is shown in its take, long enough to read (about 1.5 s or more for a result).
- Nothing important in the platform zones (bottom 20%, right 12%); nothing within 97 px of an edge.
- No text sliced by a zoom edge for more than a moment; no dialog title cropped.
- No empty, zeroed or loading panel on screen for more than a beat; skip tabs that are empty in the demo.
- Lists: at most three rows a slide, about 4 words a second of reading.
- The dot never covers the label it presses; every click shows a visible press.
- Frame 0 and the cover: the intro once its numbers have counted (about 2 s in), not an empty chart.
- Technical: H.264 1080x1920 CFR, 7+ Mbps, -14 LUFS, true peak under -1 dBTP, a 15 ms fade-in, bt709 tags,
  taps within ~15 ms of the kick (taps.py places them; measure if the take timing changed).

## Export

`python3 scripts/export.py out/reel.mp4 <post>/media/<name>-v1.mp4`: copies the video, sets bt709 tags and
faststart, fades the first 15 ms in, gains to -14 LUFS and limits true peak to -1 dBTP. The AAC encoder
overshoots a limiter by a varying 0.3-1.5 dB, so it re-encodes with a lower ceiling until the encoded file
measures under the target, and fails loudly if it cannot. One-pass `loudnorm` is not enough: in linear mode
it drops the peak target and lands near -0.2 dBFS on a reel with click taps.

It refuses to overwrite: once a post points to `-v1`, a fix is `-v2` (the old file stays as the record).

## Verify

Render PNG frames around each boundary (`npx remotion render <id> --sequence --image-format=png
--frames=a-b`) and run `reel-measure/fade_fit.py` / `xfade_fit.py` on them: the fitted opacity and offset
per frame should sit within ~1 frame and ~2 px of the table above. Then a contact sheet of every take.

## Licence hygiene

Fonts, shots and takes are project data (`public/fonts/`, `public/shots/`, `public/takes/` are ignored).
Never commit someone else's reel frames or copy; the spec numbers are measurements, the rest is yours.
