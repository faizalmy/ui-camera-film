// Robot Fleet (reui.io/template/robot-fleet) as a slide reel. Copy is from the template page; every
// visual is a filmed take of that page's core component in use (scripts/film.py takes.json).
// Two looks to choose from: LIGHT and DARK.
import type { Look, Reel, Take } from "./SlideReel"
import takes from "../../public/takes/index.json"

const fonts = [
  { family: "Sentient", src: "fonts/sentient-300.woff2", weight: 300 },
  { family: "Sentient", src: "fonts/sentient-700.woff2", weight: 700 },
]
const type = { display: "Sentient, Georgia, serif", body: "system-ui, -apple-system, 'Segoe UI', sans-serif", fonts }

// Deep ink-green ground with light falling from the top; the light screens carry the colour.
export const DARK: Look = {
  ...type,
  ground: "linear-gradient(180deg, #1c2118 0%, #141812 46%, #0f120d 100%)",
  ink: "#f0eee5", sub: "#a3a897", accent: "#d3c78e",
  plate: "rgba(255,255,255,0.07)", plateEdge: "rgba(255,255,255,0.09)", shadow: "rgba(0,0,0,0.75)",
  grain: 0.16,
}
// Sage fog taken from the template's mint edge; deep olive for the label.
export const LIGHT: Look = {
  ...type,
  ground: "linear-gradient(180deg, #e8ebe3 0%, #dde2d8 55%, #d3d9cd 100%)",
  ink: "#141711", sub: "#596053", accent: "#6a651c",
  plate: "rgba(255,255,255,0.46)", plateEdge: "rgba(36,48,28,0.10)", shadow: "rgba(38,52,30,0.42)",
  grain: 0.22,
}

const take = (name: keyof typeof takes) => ({ take: takes[name] as Take })

export const reelWith = (look: Look): Reel => ({
  look,
  footer: { title: "Robot Fleet", stack: "Next.js · Tailwind · shadcn/ui", url: "reui.io/template/robot-fleet" },
  intro: {
    label: "New ReUI template",
    head: ["Robot Fleet.", "Ten pages, ready to run."],
    visual: take("dashboard"),
  },
  slides: [
    { label: "Inside the template", head: ["The ops dashboard.", "Runs, charts and a map."],
      body: "Delays, uptime and every run in one view.", visual: take("dash-use") },
    { label: "Inside the template", head: ["Stepping in mid-run.", "Pause, resume, recall."],
      body: "Telemetry and service history, per robot.", visual: take("robot") },
    { label: "Inside the template", head: ["Miami in 3D.", "No tile server."],
      body: "Robots, delivery zones and a heatmap.", visual: take("map") },
    { label: "Inside the template", head: ["Runs, step by step.", "Against the typical trip."],
      body: "Each stage on plan, over or stopped.", visual: take("mission") },
    { label: "Inside the template", head: ["Dispatch runs.", "Queue, Running, History."],
      body: "Open a run's steps or start a new one.", visual: take("missions") },
    { label: "Inside the template", head: ["Keep robots running.", "Orders, schedule, parts."],
      body: "Parts checked against their minimums.", visual: take("maintenance") },
    { label: "Inside the template", head: ["A copilot per page.", "Meet Beacon."],
      body: "Ask about a robot, the map flies to it.", visual: take("beacon") },
    { label: "Inside the template", head: ["Light, dark, system.", "One menu, every page."],
      body: "Switch the theme from the account menu.", visual: take("theme") },
    { label: "What you get", head: ["Full source.", "Yours to build on."], hold: 5.8, list: [
      { title: "Ten pages, Next.js 16", detail: "Every page, route and style." },
      { title: "Built from ReUI", detail: "shadcn/ui on Base UI, Tailwind, TypeScript." },
      { title: "A 3D city map", detail: "MapLibre and one PMTiles file, no key." },
    ] },
    { label: "What you get", head: ["Built to extend.", "Plug in your own API."], hold: 5.8, list: [
      { title: "Beacon on every page", detail: "Scripted replies, ready for your assistant." },
      { title: "One place for your API", detail: "Reads in lib/data, commands in one hook." },
      { title: "With ReUI Ultimate", detail: "Every template, lifetime access." },
    ] },
  ],
  // Pixel Lattice (the ReUI Refreshed film's bed), 116 BPM; the end card lands where its kick stops (beat 188).
  music: { src: "audio/pixel-lattice.wav", bpm: 116, firstBeat: 0.012, endBeat: 188, volume: 0.6, click: "audio/click.wav", taps: "audio/taps.wav", clickVolume: 0.7 },
  end: { label: "Now on ReUI", title: "Robot Fleet", title2: "Next.js dashboard template", sub: "Robots, missions, a 3D map and a copilot.",
         stack: "Next.js · Tailwind · shadcn/ui", url: "reui.io/template/robot-fleet" },
})
