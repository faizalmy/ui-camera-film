# Skeleton build: live blocks building under a flat, continuous camera

`template/scripts/skeleton_build.py`. Reference: x.com/uiximran/status/2129933172746129593, a supply chain
dashboard "build" film (22.5 s, 1600x1200 4:3, 30 fps, silent, one continuous shot, no cuts). Unlike the
Ultramock rig (tilted 3D camera, cut shots, Remotion), this style keeps the screen flat and never cuts: the
whole film is one camera gliding over one canvas while the UI assembles itself.

```bash
THEME=light python3 template/scripts/skeleton_build.py out \
  https://reui.io/preview/base/solution-ai-ops-1 https://reui.io/preview/base/solution-ai-ops-2 \
  https://reui.io/preview/base/solution-ai-ops-5 https://reui.io/preview/base/solution-ai-ops-9
# add "preview" for 8 sample frames; THEME=dark (default) for the dark version
ffmpeg -framerate 30 -i out/frames/%04d.jpg -vf format=yuv420p -c:v libx264 -crf 17 -preset slow clip.mp4
ffmpeg -i clip.mp4 -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -c:v copy -c:a aac -b:a 128k -shortest -movflags +faststart clip-x.mp4      # X wants an audio track
```

1 to 4 preview URLs, in the order the camera visits them. Four screens took 769 frames (25.6 s) and about
a minute to render; one screen is about 12 s. Python Playwright with installed Chrome (`channel="chrome"`).

## The reference, measured (2 fps contact sheets)

| Time | Beat |
|---|---|
| 0-0.5 s | The finished dashboard, wide: one rounded window floating on light grey |
| 0.5-2.5 | The same window swaps to skeleton: grey bars and blocks where text, charts and images were |
| 2.5-5 | Push into the top left: logo, then the headline writes itself letter by letter |
| 5-6.5 | Stat cards fill and their numbers count up from zero, framed close |
| 7-9 | Pan down to a detail card: its picture and facts fade in |
| 9-11 | Pan to the hero visual: it fades from a grey ghost to full colour, a label types in |
| 11-14.5 | Pan down: bars grow while their values count; a map image fades in |
| 14.5-17 | Pan right: a list fills row by row |
| 17-20 | Close on the search bar: a query types in with a caret |
| 20-22.5 | Pull back to the full, finished dashboard and hold |

Everything outside the focus area is softly blurred in the close-ups (depth of field at the rim). Eases are
slow in-out; nothing snaps.

## How the script does it

- **Host page on the blocks' own origin.** reui.io previews send `X-Frame-Options: SAMEORIGIN`, so the
  script opens the first URL, replaces the document (`document.open/write`) with a canvas, and loads every
  screen into a same-origin iframe at its natural 1440 px width. Everything is driven through Playwright
  `evaluate`, which the page's CSP does not block. Each iframe is cropped to its content (+34 px).
- **Layout:** column A = screens 1 over 3, column B = 2 over 4, so the camera runs 1, 2, 3, 4 in a Z.
- **Skeleton:** per region (whatever sits above the first card, plus every top-level
  `[data-slot=frame]`/`[data-slot=card]`) and per row inside it (`tbody tr`, timeline items, leaf frame
  panels, items, or a grid's children), an opaque cover with bars at every text line, shapes for badges,
  buttons, switches, avatars and inputs, and one block per chart. A cover fades out (0.4-0.5 s, ease-out)
  to reveal the real UI underneath.
- **Per screen:** a close-up of its title (about 2.6x) while the title types at 30 characters a second, then
  one stop per row of cards at about 1.5x. Rows wider than about 980 px are panned left to right while
  they build. Inside a stop, covers lift in reading order (0.2-0.32 s apart) and rows 0.09-0.2 s apart.
  Large figures count up over 1.0 s (ease-out). Recharts charts wipe in left to right (clip-path, 1.2 s).
- **Close:** a 1.3 s pull-back to the whole set, then a 1.9 s hold. Anything never stopped on fills in
  during the pull-back.
- **Opening:** 0.75 s on the finished set, skeleton from 0.6 to 1.1 s; the first title reads by 3 s.
- **Themes:** light uses a `#e3e3e1` canvas with fine dark grain, white screens, a shadow that falls
  downward, and bars `rgba(0,0,0,.065)`. Dark uses `#050505` with fine light grain, a tight shadow, a
  self-coloured edge, and bars `rgba(255,255,255,.085)`.

## Rules this style taught (each one cost a take)

- **Get close enough for a phone.** At about 1x, a row of cards is unreadable at 390 px wide. Titles get
  their own close-up, and the camera pans across wide rows instead of fitting them.
- **Clamp the camera to the current screen.** Never show more than about 56 px of canvas past its edges, or
  a close-up of a top row is half empty canvas. A screen under 900 px of content gets a single stop.
- **Covers are opaque.** Frame cards are `bg-muted/50`: paint the card colour over the page colour, or
  figures show through the skeleton.
- **The page colour comes from `var(--background)`.** Preview pages are transparent in both themes; a
  hard-coded fallback turned three light screens black.
- **The title is the largest text with letters above the first card.** A KPI figure is bigger than the page
  title, and a KPI word like "policies" can win too.
- **Typing never moves the layout.** Split the title into a typed span and a transparent rest.
- **Counters keep their final width** (`min-width` + `tabular-nums`), or the badge beside them shuffles.
- **Depth of field stays on the rim** (mask clear to 70%, at most about 3.2 px), or titles near the frame
  edge go soft.
- **Never match the host frame** when looking up a screen's iframe: the host keeps the first URL.
- **Step each page's own CSS animations** by one frame per frame (spinners), so takes are deterministic.

## Check before handing it over

1. Contact sheets at 2 fps across the whole film: every beat in order, no cover left after its reveal.
2. A strip of 0, 1.5 and 3.0 s at 390 px wide: the first title is legible by 3 s. Frame 0 is the poster.
3. 1:1 crops of each title right after it types: sharp, not in the blur rim.
4. About 12 consecutive frames over one count-up: the badge beside it does not move.
5. The end frame: every screen finished.

## Limits

- Same-origin preview routes only (reui.io blocks and templates' preview pages). Another site needs a host
  page on its own origin, or `capture.py` output served beside the host from one local server.
- On-screen values are the blocks' demo data; keep them out of captions.
- Up to 4 screens per film.
