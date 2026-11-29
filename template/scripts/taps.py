"""Pre-mix every click tap on the music's beat, sample-accurate: public/audio/taps.wav.

A <Sequence> can only start a sound on a whole frame (33 ms at 30 fps), so taps played that way drift
off the beat. This script reads the reel's timeline (src/reel/reel.ts through SlideReel's timeline()),
snaps each logged click to the nearest music beat as the reel will play it, and places the click sound
so its peak lands just on that beat. Point the reel at it with music.taps = "audio/taps.wav".

    python3 scripts/taps.py            # run from the project root, after film.py
"""
import json, subprocess, sys, wave, pathlib
import numpy as np

SR = 48000
PEAK_AFTER = 0.012  # the bed's kick peaks ~12 ms after its grid line: land the tap's peak with it

TIMES_TS = r'''
import { timeline } from "../src/reel/SlideReel"
import { reelWith, LIGHT } from "../src/reel/reel"
import { SPEC, REF_FPS } from "../src/reel/spec"
const reel = reelWith(LIGHT), tl = timeline(reel), m = reel.music!
const beat = 60 / m.bpm, fps = REF_FPS
const startBeat = m.startBeat ?? (m.endBeat !== undefined ? m.endBeat - Math.round((tl.end / REF_FPS) / beat) : 0)
const fromR = Math.round(Math.max(0, m.firstBeat + startBeat * beat) * fps) / fps // trimBefore is whole frames
const taps: number[] = []
reel.slides.forEach((s, i) => (s.visual?.take?.clicks ?? []).forEach((c) => {
  const raw = (tl.slides[i].start + SPEC.visual.delay) / REF_FPS + c / s.visual!.take!.fps
  const j = Math.round((raw + fromR - m.firstBeat) / beat), onBeat = m.firstBeat + j * beat - fromR
  taps.push(Math.abs(onBeat - raw) < 0.07 ? onBeat : raw)
}))
console.log(JSON.stringify({ taps, total: tl.total / REF_FPS, click: m.click }))
'''


def main():
    root = pathlib.Path.cwd()
    entry = root / "out" / ".tap-times.ts"; bundle = root / "out" / ".tap-times.mjs"
    entry.parent.mkdir(exist_ok=True); entry.write_text(TIMES_TS)
    subprocess.run(["npx", "esbuild", str(entry), "--bundle", "--platform=node", "--format=esm", "--packages=external",
                    "--jsx=automatic", "--loader:.json=json", f"--outfile={bundle}", "--log-level=error"], check=True)
    info = json.loads(subprocess.run(["node", str(bundle)], check=True, capture_output=True, text=True).stdout)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(root / "public" / info["click"]), "-ac", "2", "-ar", str(SR),
                          "-f", "s16le", "-"], check=True, capture_output=True).stdout
    click = np.frombuffer(raw, np.int16).reshape(-1, 2).astype(np.float32)
    peak = int(np.argmax(np.abs(click).max(axis=1)))
    mix = np.zeros((int(info["total"] * SR) + SR, 2), np.float32)
    for t in info["taps"]:
        a = int(round((t + PEAK_AFTER) * SR)) - peak
        lo = max(0, -a); mix[a + lo:a + len(click)] += click[lo:len(mix) - a]
    assert np.abs(mix).max() < 32767, "taps overlap and clip"
    out = root / "public" / "audio" / "taps.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(mix.astype(np.int16).tobytes())
    print(f"{len(info['taps'])} taps, click peak at {peak / SR * 1000:.1f} ms, {out}")
    entry.unlink(); bundle.unlink()


if __name__ == "__main__":
    sys.exit(main())
