# Tuning log

The [spec](../specs/brainscope.md#starting-values) lists the starting values and where they come from. This file records what changed, and which settings have no published equivalent.

## Starting values that changed

| Value | Started at | Now | Reason |
|---|---|---|---|
| Strength, thalamus to V1, auditory cortex, S1 and S2 | 0.3 | 0.6 | These are the main routes for the senses. Chosen so the first cortical stage responds strongly. |
| Strength, thalamus to M1 | 0.3 | 0.6 | Chosen so the basal ganglia can hold back or release movement (B18, L9, L10). |
| Delay, thalamus to V1 | 10 ms | 30 ms | Set so that V1 starts at the recorded 50-60 ms (T1). It stands in for processing in the eye. |
| Delay, thalamus to amygdala | 10 ms | 35 ms | Set so that the response to a frightened face starts near the recorded 74 ms (T3). |
| Resting baseline, globus pallidus | 0.10 | 0.50 | It is active at rest and holds movement back [S12], so it needs room to fall. The figure 0.50 is chosen. |
| Imagined movement, share of real movement in M1 | 30% | 35% | The share now comes out of the whole circuit. It stays inside the 20-50% range for B9. |
| Cortical strengths | Measured atlas values | Estimated from distance | The atlas could not be downloaded automatically. |

T1 and T3 were used to set delays, so passing them is calibration and not independent evidence.

## How the remaining connection values were set

- **Cortical strength:** `0.8 x exp(-(distance - 5 mm) / 40 mm)`, never below 0.1. This imitates the fall in connection probability from 0.8 to under 0.2 with distance [S31]. The curve shape and the 40 mm constant are chosen. Hippocampus and amygdala use the same rule.
- **Deep and brainstem strength:** 0.3, except where the table above says otherwise.
- **Delay:** distance divided by 3.9 m/s, the median speed in S29, rounded to 5 ms steps and limited to 5-25 ms. Insula connections use 5 ms. Amygdala to anterior cingulate uses 20 ms.
- **Distance:** straight lines between approximate region centres.
- Every strength is marked `estimated`. None is an individual measurement.
- The sources on each connection support the link in general terms. They were assigned by topic, and were not checked one connection at a time.

## Time constants

The order sensory < association < prefrontal < anterior cingulate holds, and an automated test checks it. Ranges in use: sensory and motor 50-100 ms, association 100-190 ms, prefrontal 200-250 ms, anterior cingulate 350 ms, deep structures 50-220 ms.

## Chosen settings

The multipliers inside each region function in `backend/brainscope/regions.py` were chosen by hand so that the benchmarks, timing checks and lesion tests pass together. Passing therefore shows that the model fits the cited findings. It does not show that the model would predict new ones.

## Known mismatch with a source

The model makes the cerebellum respond mainly on the same side as the moving hand, as the spec requires (R13). The finger-tapping meta-analysis [S37] reported activity on both sides of the anterior cerebellum. B8 checks only that the right side is active, which fits both.
