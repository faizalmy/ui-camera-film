// The build engine for a live page (scripts/film.py bundles this and injects it):
// window.__film.applyBuild(document.body, t, layers) per frame, chartLayers to write layers fast.
import { applyBuild } from "./build"
import { chartLayers } from "./charts"

;(window as unknown as { __film: unknown }).__film = { applyBuild, chartLayers }
