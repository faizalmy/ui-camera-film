// Merge into src/Root.tsx: two looks of the same reel, 1080x1920 at 30 fps.
import { Composition } from "remotion"
import { SlideReel, reelFrames } from "./reel/SlideReel"
import { DARK, LIGHT, reelWith } from "./reel/reel"
import { W, H, REF_FPS } from "./reel/spec"

const REEL_LIGHT = reelWith(LIGHT)
const REEL_DARK = reelWith(DARK)

export const ReelCompositions = () => (
  <>
    <Composition id="SlideReel" component={SlideReel} defaultProps={{ reel: REEL_LIGHT }} durationInFrames={reelFrames(REEL_LIGHT, REF_FPS)} fps={REF_FPS} width={W} height={H} />
    <Composition id="SlideReelDark" component={SlideReel} defaultProps={{ reel: REEL_DARK }} durationInFrames={reelFrames(REEL_DARK, REF_FPS)} fps={REF_FPS} width={W} height={H} />
  </>
)
