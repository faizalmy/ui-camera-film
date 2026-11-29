// The slide-reel grammar, measured frame by frame from a 1080x1920 30 fps "what you get" reel
// (per-frame opacity / offset fits, see references/slide-reel.md). Every number is in reference
// frames (30 fps) or reference px (1080 wide); the engine converts, so any fps works.
// Only motion lives here. Colours, type and copy are the reel's data (reel.ts).

export const REF_FPS = 30
export const W = 1080
export const H = 1920

export const SPEC = {
  // Slide text (label, counter, headline, body): all together, no stagger.
  text: { fade: 11, rise: 14, riseDur: 16 }, // opacity linear 0->1 over 11 f; y +14 px -> 0, easeOutCubic 16 f (fits 12,10,8,6,6,4,2,2,0)
  // Slide visual: 3 f after the text, slower and further.
  visual: { delay: 3, fade: 12, rise: 30, riseDur: 18 }, // linear 12 f; y +30 -> 0, easeOutCubic 18 f; no scale
  // Exit: text and visual together, linear, no move, no blur. Footer stays.
  exit: { fade: 8.5 },
  // Next slide's text starts this many frames after the exit starts (out 8.5 f + ~3.5 f of empty ground).
  gap: 12,
  // A second visual inside a slide: linear crossfade, at text start + 60 f.
  swap: { at: 60, fade: 14 },
  // Slide length, text start to next text start: 98-99 f plain, 126 f with a swap, 150 f for the busiest.
  hold: { plain: 99, swap: 126, long: 150 },
  // Intro: visual on screen from frame 0 (good first frame), text from frame 4.
  intro: {
    textStart: 4, textFade: 14, rise: 16, riseDur: 14,
    push: { from: 0.91, dur: 90 }, // camera scale 0.91 -> 1, easeOutQuad over 90 f
    count: { start: 4, dur: 40 }, // count-up 0 -> value, easeOutCubic
    hold: 106, // frame 0 to slide 1 text start
  },
  // End card: footer cuts out when the last slide is gone; pieces arrive staggered.
  end: {
    pill: { at: 0, fade: 10 },
    title: { at: 3, fade: 14, rise: 18, riseDur: 16 },
    sub: { at: 14, fade: 11 },
    url: { at: 21, fade: 12, rise: 10, riseDur: 12 },
    hold: 104,
  },
  // Layout (px at 1080x1920).
  // headLead: the reference's 0.93 suits a short-ascender sans; a serif needs ~1.0 or the lines touch.
  layout: { margin: 97, labelTop: 200, headTop: 296, headSize: 92, headLead: 1.0, bodyTop: 508, bodySize: 34,
            // Plate 600..1380 under a one-line body; footer 1412..~1500, clear of the platform UI (bottom 20%, right 12%).
            visualCenter: 990, visualMaxH: 780, footerTop: 1412,
            listTop: 620, listSize: 52, listGap: 56 },
} as const

export const easeOutCubic = (p: number) => 1 - Math.pow(1 - Math.min(Math.max(p, 0), 1), 3)
export const easeOutQuad = (p: number) => 1 - Math.pow(1 - Math.min(Math.max(p, 0), 1), 2)
export const lin = (p: number) => Math.min(Math.max(p, 0), 1)
