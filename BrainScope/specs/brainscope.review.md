# Review: specs/brainscope.md

_Reviewed: 2026-12-16 · Round 3 · Verdict: FAIL_

59 pass, 1 fail, 7 cannot be verified here.

## Requirement results
| Spec item | Verdict | Evidence |
|---|---|---|
| R1 | Pass | `App.tsx` form. Browser: 0, spaces and 501 characters disable Run; 500 emoji and accented characters run. |
| R2 | Pass | 6 examples from `data/examples.json`. Test `test_examples_run_without_the_ai`, and they ran on the server with no AI sign-in. |
| R3 | Pass | `extract.py`: `claude-haiku-5-5`, set by `BRAINSCOPE_MODEL`, with a JSON schema. Checked through the real SDK against a local stand-in. Acceptance by the real service is covered under D8. |
| R4 | Pass | `test_schema_asks_for_features_only`, `test_invalid_answer_is_retried_once` |
| R5 | Pass | `feature_cache` in `api.py`; test sends the same prompt with different case and spaces and sees one AI call |
| R6 | Pass | 43 functions in `regions.py`; `test_43_regions_each_with_its_own_cited_function` |
| R7 | Pass | Same test, plus `test_declared_reads_and_connections_match_what_the_function_uses` |
| R8 | Pass | 19 regions read features, all declared; undeclared reads raise an error |
| R9 | Pass | 143 rows in `connections.csv`, all `estimated`; `test_connections_have_every_required_field` |
| R10 | Pass | `simulate.py` reads only earlier steps; result identical in reversed and rotated call order |
| R11 | Pass | Test with every feature at 1 in three states; 400 random situations stayed within 0-1 |
| R12 | Pass | `test_neuromodulators_change_responses_rather_than_adding_activity` |
| R13 | Pass | `test_sides_differ_where_the_brain_is_lateralized` |
| R14 | Pass | Identical results on repeat; the model uses no randomness |
| R15 | Pass | `simulate(off=...)`; not reachable from the API or interface |
| R16 | Pass | One response of about 700 kB; browser made no request during playback |
| R17 | Pass | Chrome: drag and zoom controls; real mouse clicks reached all 43 regions over four angles |
| R18 | Pass | `brainScene.ts` `paint`: orange and larger when up, blue and smaller when down |
| R19 | Pass | Lines and moving pulses scale with the connection signals; seen in screenshots |
| R20 | Pass | Active deep regions are drawn over surface ones |
| R21 | Pass | Browser: pause holds the time still; scrubbing changes time and list numbers |
| R22 | Pass | `brainScene.ts` uses only API data and `regionGeometry.json` |
| R23 | Pass | 10 ranked items; decreases say "decrease" (globus pallidus in the finger-tapping example) |
| R24 | Pass | All 43 regions showed name, job, why and linked sources in the browser |
| R25 | Pass | Random check: no region with strong inputs is called weakly driven |
| R26 | Pass | 2-5 sentences in all 30 stored and 400 random situations |
| R27 | Pass | Notice ends at the bottom edge of a 1200x500 window |
| N1 | Unverifiable | Needs an Anthropic sign-in. `backend/tools/live_check.py` measures it. |
| N2 | Pass | 54 ms average, 60 ms maximum over 30 situations |
| N3 | Pass | 60.0 fps average, worst second 60 frames, at 1440x900 in headless Chrome |
| N4 | Pass | No key in build, source or logs (searched). The key stays in the server process. |
| N5 | Pass | `test_prompts_are_not_logged`; a real server log held none of the test prompts |
| N6 | Pass | Server listens on 127.0.0.1:8000 only |
| N7 | Pass | Tab reaches every control; arrow and +/- keys move the brain; region menu covers all 43; list shows numbers |
| N8 | Unverifiable | Chrome works. Safari itself was not tested, only WebKit, the engine it uses. Opening the app in Safari would confirm it. |
| Constraints | Pass | FastAPI, Anthropic SDK, React, TypeScript, Three.js; static build works with another API address |
| Out of Scope | Pass | None of the listed items is present |
| Edge: empty input | Pass | Browser and API test |
| Edge: over 500 characters | Pass | Counter shows the limit, Run disabled, API gives 422 |
| Edge: nonsense | Pass | Message with an example; no simulation |
| Edge: self-harm | Pass | Support text, emergency services, 988 and findahelpline.com; no simulation |
| Edge: instructions to the AI | Unverifiable | The schema check is enforced. How the real AI treats such text needs a sign-in to see. |
| Edge: AI timeout, network, rate limit, overload | Pass | Timeout at 10.0 s in the browser with Retry and the prompt kept; others by test |
| Edge: missing or invalid credential | Pass | Real server with no sign-in gives the setup message; examples still work |
| Edge: refusal or invalid data | Pass | Stand-in log: invalid data asked twice, refusal once |
| Edge: server not running | Pass | Browser message; Retry worked after the server came back |
| Edge: Run pressed while loading | Pass | Three presses sent one request |
| Edge: no WebGL | Pass | Chrome with 3D disabled: list, summary and details work |
| Edge: resting quietly | Pass | `test_resting_quietly_says_so` |
| D1 | Unverifiable | Works end to end with a stand-in for the AI; needs a real sign-in to confirm |
| D2 | Pass | See R2 |
| D3 | Pass | See R6 |
| D4 | Pass | See R8, R9 |
| D5 | Pass | See R10, R14 |
| D6 | Pass | `test_benchmarks.py`: B1-B22 and T1-T3 pass |
| D7 | Pass | `test_lesions.py`: L1-L11 pass |
| D8 | Unverifiable | Needs a sign-in; run `backend/tools/live_check.py` |
| D9 | Pass | See R16, R21; playback took 10.05 s |
| D10 | Pass | See R24; `test_explanations_match_the_run` |
| D11 | Pass | See R27 |
| D12 | Fail | The source table still says Abstract or Search for 26 open papers. Relevant passages of most have now been read, but to uneven depth, and S41 could not be obtained in full. The user needs to decide how to record this. |
| D13 | Unverifiable | All rows triggered except the real AI's handling of instructions |
| D14 | Unverifiable | N2 and N3 met and recorded in `docs/measurements.md`; N1 not measured |
| D15 | Pass | See N4, N5 |
| D16 | Pass | Built with another API address and used against it |
| D17 | Pass | Tests, type check, lint and build all pass |
| D18 | Pass | `docs/tuning.md`; order checked by a test |

## Fixes required
1. **[D12]** "Every open-access source marked Abstract [has] been checked in full text." **Fix:** needs the user's decision, not code: either accept passage-level checks and update the table, or have the papers read more fully. **Verify:** the table matches what was done.

Items marked Unverifiable need no code change. N1, D1, D8, D13, D14 and the instructions case need an Anthropic sign-in. N8 needs the app opened in Safari.

## Checks run
- `pytest`: 220 passed
- `ruff check .`, `npm run lint`, `npm run build`: no errors
- 400 random situations through the model and explanations: no crash, no value outside 0-1
- Chrome (headless), WebKit, and a local stand-in for the AI, as described above

## Fixed in earlier rounds
- Round 1: wrong "weak input" wording (R25), and the notice hidden in short windows (R27, D11).
- Round 2: idle connections were drawn as faint black lines and dots (R19). The written verdict for that round missed it; a screenshot showed it.

## Notes (non-blocking, not spec requirements)
- If a prompt mixes deep sleep with waking activity, the model still shows the waking activity strongly.
- T1 and T3 were used to set delays, so they are calibration, not independent evidence.
