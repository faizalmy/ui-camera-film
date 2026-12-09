# Example: AI Ops skeleton build (4 ReUI Pro blocks)

The first film made with `template/scripts/skeleton_build.py` (9 Dec 2026), for an X post about the screens
an app needs once it runs on more than one model. Style and rules: `references/skeleton-build.md`.

```bash
THEME=light python3 template/scripts/skeleton_build.py out \
  https://reui.io/preview/base/solution-ai-ops-1 \
  https://reui.io/preview/base/solution-ai-ops-2 \
  https://reui.io/preview/base/solution-ai-ops-5 \
  https://reui.io/preview/base/solution-ai-ops-9
```

- Screens, in camera order:
  1. AI Operations (provider health, failover timeline, token chart, routing grid);
  2. Provider Settings (8 providers in priority order);
  3. Routing Rules (4 risk tiers);
  4. Cost Dashboard (spend pace, provider mix, cost activity).
- Result: 769 frames, 25.6 s at 1600x1200, about a minute to render. 11.4 MB light, 12.2 MB dark, after the X encode.
- Takes it needed:
  - Take 1 framed the first stop with half the frame on empty canvas, which is where the camera clamp came from.
  - Take 2 was unreadable at phone width, which is where the title close-ups and panning came from.
  - The first light pass turned three screens black, which is where the `var(--background)` fix came from.
