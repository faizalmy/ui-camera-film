"""Export a rendered reel for posting: loudness, true peak, a clean first sample, colour tags. Video is copied.

    python3 scripts/export.py out/reel.mp4 ../media/reel-v1.mp4 [--lufs -14] [--tp -1]

Measures integrated loudness, applies the gain to reach --lufs, limits true peak at 4x oversampling and
re-encodes with a lower ceiling until the encoded file measures under --tp (AAC overshoot varies), fades the first 15 ms in (no click at the cut-in), tags bt709 and moves the moov atom to the
front. Then measures the result and fails if it missed. One-pass loudnorm cannot do this: in linear mode it
gives up on the peak target and lands near -0.2 dBFS on a reel with click taps.

Refuses to overwrite: a file a post points to is never replaced; export a new -v<n> instead (--force to override).
"""
import argparse, pathlib, re, subprocess, sys


def measure(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    summary = err[err.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary).group(1))
    return i, tp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--lufs", type=float, default=-14.0); ap.add_argument("--tp", type=float, default=-1.0)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    dst = pathlib.Path(a.dst)
    if dst.exists() and not a.force:
        sys.exit(f"{dst} exists: export a new version (-v<n>) instead of replacing a file a post may point to")
    i0, _ = measure(a.src)
    gain = a.lufs - i0
    # The AAC encoder overshoots the limiter by a varying 0.3-1.5 dB (the same settings measured -0.5 and -1.2
    # dBTP), so encode, measure, and lower the ceiling by the excess until the file itself passes.
    ceiling = a.tp - 0.9
    for attempt in range(5):
        af = (f"afade=t=in:d=0.015,aresample=192000,volume={gain:.2f}dB,"
              f"alimiter=limit={10 ** (ceiling / 20):.4f}:attack=1:release=50:level=false,aresample=48000")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-c:v", "copy",
                        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
                        "-af", af, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst)], check=True)
        i1, tp1 = measure(dst)
        print(f"  try {attempt + 1}: ceiling {ceiling:.1f} dB -> {i1:.1f} LUFS, true peak {tp1:.1f} dBFS")
        if tp1 <= a.tp + 0.05:
            break
        ceiling -= tp1 - a.tp + 0.2
    print(f"{dst}: {i1:.1f} LUFS (from {i0:.1f}, {gain:+.1f} dB), true peak {tp1:.1f} dBFS")
    if abs(i1 - a.lufs) > 0.6 or tp1 > a.tp + 0.05:
        sys.exit(f"missed the target ({a.lufs} LUFS, {a.tp} dBTP): the limiter is eating loudness; check the mix for a hot bus")

if __name__ == "__main__":
    main()
