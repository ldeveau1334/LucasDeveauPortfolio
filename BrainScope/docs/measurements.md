# Measurements

Taken on 2026-12-16 on an Apple M5 Pro Mac.

| Check | Target | Result |
|---|---|---|
| N1: new prompt to result, 95th percentile of 20 | Under 5 s | **Not measured.** Needs an Anthropic sign-in: run `backend/tools/live_check.py`. |
| N2: one simulation | Under 200 ms | 54 ms on average, 60 ms at most, over 30 situations. With explanations: 88 ms on average, 99 ms at most. |
| N3: playback at 1440x900, 2x pixel density | 60 fps average, no second below 30 | 60.0 fps average, worst second 60 frames, over two full runs |

Frame rate was measured in headless Chrome using the Mac's graphics chip, not in a visible window. Safari itself was not tested. The app was run once in WebKit, the engine Safari uses: an example ran, playback paused and a region opened.
