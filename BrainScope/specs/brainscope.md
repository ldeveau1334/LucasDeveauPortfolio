# BrainScope

_Status: Draft · Created: 2026-12-16 · Evidence review: 2026-12-16_

## Objective
BrainScope is a web app where a user types a prompt, action or situation and watches which parts of the brain respond, in what order, and why. It serves curious members of the public and students, and must be good enough to show as a portfolio piece. An AI turns the text into features. A Python model, with one function per brain region, then simulates how activity spreads through the brain.

## Background & Context
- New project; the repository was empty when this spec was written.
- The AI must not choose brain regions. It only describes the situation. Region activity comes from the Python model.
- The model is a simplified version of published whole-brain models, in which each region has its own activity and is coupled to others through a connection network [S1].
- This is an educational model. Published evidence informs which regions and connections exist. Cortical connection strengths should start from measured connection probabilities where the data can be used (see Starting Values). The rest are set by hand and tuned, and are not measured values.

## Users & Core Flows
- **Curious visitor**: opens the app → clicks an example or types a situation → presses Run → watches the brain animate → reads the plain-English summary.
- **Student**: does the same → pauses or scrubs the timeline → clicks a region → reads its anatomical name, its job, why it activated for this prompt, and its sources.

## Requirements
### Functional

**Input and AI feature extraction**
- **R1.** The app must provide a text box accepting 1-500 characters (after trimming whitespace) and a Run button.
- **R2.** The app must show at least 4 clickable example prompts. Examples must use feature files stored in the repository, so they work with no AI access.
- **R3.** For any other prompt, the Python server must call Claude Haiku 5.5 (`claude-haiku-5-5`) with structured output matching the Feature Set below. The model name must be a configuration value.
- **R4.** The AI response must contain no brain region names or activation values. The server must validate it against the schema before simulating.
- **R5.** The server must keep extracted features in memory, keyed by the prompt (trimmed, lowercased), and reuse them for repeats until it restarts.

**Brain model**
- **R6.** The model must contain the 43 regions in the Region List, and each must have its own named Python function. A single generic function configured by a lookup table does not satisfy this.
- **R7.** Each region function must compute that region's drive from (a) signals arriving from connected regions, (b) features that region is allowed to read directly, and (c) neuromodulator levels. Its docstring must state the region's role and cite source IDs.
- **R8.** Only regions where a signal plausibly enters the brain, or where an internal state or goal originates, may read features directly. Every other region must be driven only by connections. Each direct feature read must be listed in the region's metadata.
- **R9.** Connections must be stored as data, separate from the region functions. Each must have: source, target, type (excitatory or inhibitory), strength, delay in steps, at least one source ID, and whether its strength is `measured` or `estimated`.
- **R10.** The simulation must run in fixed time steps. All regions must update from the previous step's values, so the order in which functions are called never affects the result.
- **R11.** Activity must stay in the range 0-1, with a non-zero resting baseline per region, so regions can fall below baseline as well as rise above it.
- **R12.** Dopamine, noradrenaline and serotonin regions must act by changing how strongly their target regions respond, not only by adding activity.
- **R13.** Every region must report separate left and right values. They must differ where lateralization applies: speech production and word areas favour the left, speech comprehension is more two-sided [S5], word and face areas are biased to opposite sides but not exclusive [S17], stopping favours right inferior frontal cortex, and body movement or touch drives the opposite primary motor and somatosensory cortex and the same-side cerebellum.
- **R14.** The same features must always produce an identical simulation. Any noise must use a fixed seed.
- **R15.** The model must support switching off any region (output held at 0) through a Python argument. This is for tests only and must not appear in the v1 interface.
- **R16.** The server must return the full simulation in one response, so playback needs no further requests.

**Visualization**
- **R17.** The app must show a stylized 3D brain that can be rotated and zoomed. Each region must be a separate selectable object in an approximately correct anatomical position.
- **R18.** Region colour or glow must track activity at the current time step. Increases and decreases from baseline must look different.
- **R19.** Signals must be shown travelling along active connections.
- **R20.** Deep structures must remain visible when active.
- **R21.** The app must provide play, pause and a scrubbable timeline. Scrubbing must update the brain, connections and region list to the chosen step.
- **R22.** The renderer must depend only on the API response and a separate region-geometry file, so a realistic brain can replace the stylized one without changes to the Python model.

**Explanations**
- **R23.** The app must show a list of the 10 regions with the largest change from baseline, ranked, with decreases labelled as such.
- **R24.** Clicking a region in the 3D view or list must show: anatomical name, plain-English job, why it activated (or did not) for this prompt, and linked sources.
- **R25.** The "why" text must be generated by code from the region's actual strongest inputs in that run, naming the top contributing features or regions.
- **R26.** The app must show a plain-English summary of the whole run, 2-5 sentences long, generated from the simulation result.
- **R27.** The app must always display a notice with this meaning: "Simplified educational model. Not a brain scan, and not medical advice. Timing is slowed down, and connection strengths are estimates."

### Non-Functional
- **N1.** A new prompt must show results within 5 seconds at the 95th percentile, measured over 20 prompts on the user's Mac with a working connection.
- **N2.** One simulation must take under 200 ms on the user's Mac, excluding the AI call.
- **N3.** Playback must average at least 60 fps on the user's Mac at a 1440×900 window, with no drop below 30 fps lasting over 1 second.
- **N4.** The AI credential must never reach the browser, the repository or the logs.
- **N5.** Prompts must be sent only to Anthropic. The app must not write prompts to disk or to logs.
- **N6.** The server must listen only on 127.0.0.1 by default.
- **N7.** All controls must be keyboard-operable, and activity must never be conveyed by colour alone (the list must also show numbers).
- **N8.** The app must work in the current desktop versions of Chrome and Safari.

## Constraints
- **Back end:** Python with FastAPI and the official Anthropic SDK.
- **Front end:** React, TypeScript and Three.js.
- **v1 runs locally only.** The front end must still build to static files with a configurable API address, so it can move to GitHub Pages with the Python server hosted elsewhere.
- An Anthropic API account is required for custom prompts.
- Running well comes before visual polish.

## Out of Scope
- Keyword fallback when the AI is unavailable
- Public hosting, rate limits and spending caps
- Realistic anatomical meshes and detailed visual design
- Accounts, saved history, share links and side-by-side comparison
- Mobile-specific layout
- A user-facing control for switching regions off
- Neuron-level simulation, real imaging data, and clinical or research use

## Data & Interfaces

### Feature Set
Each feature is a number from 0 (absent) to 1 (strong) unless noted.

| Group | Features |
|---|---|
| Senses | `visual_input`, `visual_motion`, `objects_seen`, `written_words`, `faces`, `places`, `sound`, `speech_heard`, `music`, `touch`, `taste`, `smell` |
| Body | `pain`, `body_awareness`, `hunger`, `arousal` |
| Action | `movement`, `movement_imagined`, `coordination`, `practised_skill`, `speaking`, `stopping` |
| Thinking | `language_meaning`, `focused_attention`, `surprise`, `working_memory`, `numbers`, `planning` |
| Memory, self, social | `memory_forming`, `memory_recall`, `navigation`, `self_reflection`, `imagination`, `thinking_about_others` |
| Emotion, motivation | `external_threat`, `internal_threat`, `reward_expected`, `reward_received`, `emotion_regulation` |

Other fields:
- `body_side`: `left`, `right`, `both` or `none`
- `state`: `awake`, `deep_sleep` or `rem_sleep`
- `status`: `ok`, `unclear` or `self_harm`

`external_threat` (a snake) and `internal_threat` (suffocation) must stay separate, because human lesion evidence separates them [S3].

### Region List
Function names are the IDs in `snake_case`.

| # | ID | Anatomical name | Main role in the model |
|---|---|---|---|
| 1 | `primary_visual_cortex` | V1 | First cortical stage of vision |
| 2 | `extrastriate_cortex` | V2-V4 | Shape, colour and intermediate vision |
| 3 | `motion_area` | MT/V5 | Visual motion |
| 4 | `object_area` | Lateral occipital complex | Object recognition |
| 5 | `word_area` | Left ventral occipitotemporal cortex | Written word forms |
| 6 | `face_area` | Fusiform face area | Faces |
| 7 | `place_area` | Parahippocampal place area | Scenes and landmarks |
| 8 | `auditory_cortex` | Primary and belt auditory cortex | Sound |
| 9 | `wernicke_area` | Posterior superior temporal cortex | Speech sounds and comprehension |
| 10 | `broca_area` | Left inferior frontal gyrus | Speech planning and language structure |
| 11 | `angular_gyrus` | Angular gyrus | Combining meaning, recollection |
| 12 | `anterior_temporal_lobe` | Anterior temporal lobe | Concepts and general knowledge |
| 13 | `primary_somatosensory_cortex` | S1 | Touch and body position |
| 14 | `secondary_somatosensory_cortex` | S2 | Higher-level touch and pain |
| 15 | `primary_motor_cortex` | M1 | Movement commands |
| 16 | `premotor_cortex` | Lateral premotor cortex | Movement preparation |
| 17 | `supplementary_motor_area` | SMA and pre-SMA | Sequencing and initiating action |
| 18 | `intraparietal_sulcus` | IPS | Spatial attention, quantity |
| 19 | `frontal_eye_fields` | FEF | Directing gaze and attention |
| 20 | `temporoparietal_junction` | TPJ | Reorienting; others' mental states |
| 21 | `dorsolateral_prefrontal_cortex` | dlPFC | Working memory, control |
| 22 | `right_inferior_frontal_cortex` | Right inferior frontal gyrus | Stopping and inhibition |
| 23 | `ventromedial_prefrontal_cortex` | vmPFC | Value and personal relevance |
| 24 | `dorsomedial_prefrontal_cortex` | dmPFC | Thinking about self and others |
| 25 | `orbitofrontal_cortex` | OFC | Value of sensory outcomes |
| 26 | `anterior_cingulate_cortex` | Anterior and mid-cingulate | Salience, conflict, pain |
| 27 | `posterior_cingulate_cortex` | Posterior cingulate, precuneus, retrosplenial | Recall, inward thought, orientation |
| 28 | `anterior_insula` | Anterior insula and frontal operculum | Salience, felt body state, taste |
| 29 | `posterior_insula` | Posterior insula | Body and pain signals |
| 30 | `piriform_cortex` | Piriform cortex | Smell |
| 31 | `thalamus` | Thalamus | Relays to cortex (smell mainly bypasses it) |
| 32 | `hypothalamus` | Hypothalamus | Hunger, stress response, sleep-wake |
| 33 | `amygdala` | Amygdala | External threat and emotional relevance |
| 34 | `hippocampus` | Hippocampus | Forming and recalling memories, maps |
| 35 | `dorsal_striatum` | Caudate and putamen | Action selection, habit |
| 36 | `nucleus_accumbens` | Ventral striatum | Reward anticipation and receipt |
| 37 | `globus_pallidus` | Globus pallidus | Holds back or releases action |
| 38 | `subthalamic_nucleus` | Subthalamic nucleus | Rapid braking of action |
| 39 | `cerebellum` | Cerebellum | Coordination, timing, error correction |
| 40 | `dopamine_midbrain` | VTA and substantia nigra | Dopamine: motivation and reward |
| 41 | `locus_coeruleus` | Locus coeruleus | Noradrenaline: arousal and gain |
| 42 | `raphe_nuclei` | Raphe nuclei | Serotonin: broad modulation |
| 43 | `periaqueductal_gray` | Periaqueductal gray | Defensive response, pain control |

### Simulation
- 400 steps of 5 ms model time, giving 2 seconds of model time, played back over about 10 seconds by default.
- Features start at step 0 and stay constant for the run.
- Each step, each region moves from its current activity toward the drive returned by its function, at a rate set by its time constant.
- **Activation score:** a region's mean activity over the run minus its baseline. The higher-scoring hemisphere is used unless a side is specified.
- **Relative score:** a region's activation score divided by the largest score in the same run.
- **Onset:** the first step at which a region's change from baseline reaches 10% of its own peak change.
- The basal ganglia must include a "go" route, a "hold back" route and a fast braking route through the subthalamic nucleus [S12].

### Starting Values
**Measured** values come from recordings. **Derived** values are calculated here from published numbers. **Chosen** values have no published equivalent, because they only exist inside this model.

| Parameter | Starting value | Basis | Type |
|---|---|---|---|
| Time constant, sensory and motor regions | 50-100 ms | Timescales span 50-350 ms across cortex; sensory areas are shortest [S27] | Derived |
| Time constant, parietal and temporal association regions | 100-200 ms | Intermediate in the same ordering [S27] | Derived |
| Time constant, prefrontal regions | 200-300 ms | Longer than parietal [S27] | Derived |
| Time constant, anterior cingulate | 350 ms | Consistently the longest measured [S27] | Derived |
| Time constant, striatum, thalamus, cerebellum | Match the cortical regions they connect to | Cortical gradients are mirrored there [S28] | Derived |
| Default connection delay | 10 ms (2 steps) | Median 10.2 ms in 780 patients [S29] | Measured |
| Long-distance connection delay | 20-25 ms (4-5 steps) | Only 16% of delays exceed 20 ms; amygdala to frontal cortex is 20-25 ms [S29] | Measured |
| Insula connection delay | 5 ms (1 step) | Almost all are under 10 ms [S29] | Derived |
| Time step | 5 ms | Half the median delay, so delays can be told apart | Derived |
| Run length | 2 seconds | Over 5 times the longest time constant (5 × 350 ms = 1.75 s), so activity settles | Derived |
| Resting baseline | 0.10 | A published primate model uses 10 Hz at rest and 100 Hz when strongly driven [S30] | Derived |
| Cortical connection strength | Measured connection probability, scaled 0-1 | Falls from 0.8 for near regions to under 0.2 for distant ones [S31] | Measured, if the atlas licence allows |
| Deep and brainstem connection strength | 0.3, then tuned | The stimulation atlas covers only the hippocampus and amygdala among deep structures [S29] | Chosen |
| Visual route to motion area that bypasses V1 | 0.1 × the V1 route | Estimated at about 10% of the V1 projection [S23b] | Derived |
| Primary motor cortex during imagined movement | 30% of executed movement | 30% on average where both activate it; 0.8% against 2.1% signal change overall [S32] | Measured |
| "Active" threshold | Relative score of at least 0.25 | Typical signal change differs about fourfold between engaged regions: 0.98% in the accumbens, 4.03% in supplementary motor cortex [S33] | Derived |
| "Quiet" threshold | Relative score of at most 0.10 | Set well below "active" to leave a clear gap | Chosen |

Two cautions apply:
- The timescales in S27 and the firing rates in S30 come from monkeys, and a timescale of spontaneous activity is only an approximate stand-in for a response time constant.
- The signal changes in S33 come from different tasks, so the 0.25 threshold is a reasonable starting point, not a measured cut-off.

Tuning may change derived and chosen values. Each change must be recorded with its reason, and time constants must keep the order sensory < association < prefrontal < anterior cingulate.

### API
- `POST /api/simulate`: `{ "prompt": string }` or `{ "example_id": string }`. Returns features, per-step left/right activity for all regions, per-step connection signals, ranked scores, explanations and summary.
- `GET /api/regions`: region metadata, roles, connections and sources.
- `GET /api/examples`: example IDs and text.
- Errors return `{ "error": { "code", "message", "retryable" } }`.

### Benchmarks
Benchmarks run on stored feature files, not live AI calls. "Active" and "quiet" use the thresholds in Starting Values.

"Must be active" claims come from the cited studies. **"Quiet" checks are design checks**: the studies do not report these regions as active, but that is not proof that they are silent.

| ID | Situation | Must be active | Must be quiet, or other check | Sources |
|---|---|---|---|---|
| B1 | A snake appears at your feet | V1, amygdala, anterior insula, anterior cingulate, periaqueductal gray | Word area, Broca's quiet; no rank order required | S2, S34, S35 |
| B2 | Reading a book silently | V1, word area (left), Broca's (left) | M1 quiet | S4 |
| B3 | Listening to someone talk | Auditory cortex and Wernicke's, both sides | Word area, M1 quiet | S5 |
| B4 | Speaking aloud | Broca's, premotor, M1, auditory cortex | Place area quiet | S36 |
| B5 | Holding a phone number in mind | dlPFC, IPS, SMA, anterior insula | Face area quiet | S7 |
| B6 | Mental arithmetic | IPS, dlPFC | Face area, M1 quiet | S8 |
| B7 | Touching a painfully hot pan | Thalamus, S2, posterior or anterior insula, cingulate | Word area quiet | S9 |
| B8 | Tapping right-hand fingers | Left M1, left S1, SMA, premotor, dorsal striatum, right cerebellum | Left M1 above right M1 | S37 |
| B9 | Imagining tapping your fingers | Premotor, SMA | M1 score is 20-50% of its B8 score | S10, S32 |
| B10 | Waiting to see if you won money | Nucleus accumbens, dopamine midbrain, anterior insula, SMA | Word area quiet | S11 |
| B11 | Recognizing a friend's face | V1, face area | Word area below face area; M1 quiet | S17, S38 |
| B12 | Finding your way across town | Place area, hippocampus, posterior cingulate | Broca's quiet | S13, S39 |
| B13 | Remembering your last birthday | Hippocampus, posterior cingulate, vmPFC or dmPFC | M1 quiet | S14, S39 |
| B14 | Working out what a friend is thinking | TPJ, dmPFC | M1 quiet | S15 |
| B15 | Enjoying a favourite song | Auditory cortex, nucleus accumbens | Word area quiet | S16 |
| B16 | Smelling coffee | Piriform cortex, OFC | Auditory cortex quiet | S18 |
| B17 | Tasting something sweet | Anterior insula, OFC | Auditory cortex quiet | S19 |
| B18 | Stopping yourself mid-movement | Right inferior frontal, subthalamic nucleus | M1 lower than the same movement without stopping | S20 |
| B19 | Calming yourself after a scare | dlPFC | Amygdala lower than the same threat without regulation; vmPFC not required | S21 |
| B20 | Dreaming (REM sleep) | Amygdala, anterior cingulate, thalamus | dlPFC and posterior cingulate below their baselines | S22, S40 |
| B21 | Watching fast traffic | V1, motion area | Word area quiet | S41 |
| B22 | Seeing food while very hungry | V1, OFC, anterior insula | Amygdala higher than when not hungry; Broca's quiet | S24, S42 |

### Timing checks
| ID | Situation | Expected onset | Sources |
|---|---|---|---|
| T1 | Any visual situation | V1 at 40-70 ms (recorded at about 50-60 ms) | S43 |
| T2 | B11 (face) | Face area at 80-130 ms (recorded at about 100 ms) | S44 |
| T3 | A frightened face appears | Amygdala at 60-90 ms (recorded at 74 ms) | S45 |

T1 is mainly a calibration check, because the delay into V1 is set to match it. T3 applies only to frightened faces: the same study found no fast response to alarming scenes, so B1 must not depend on it. How the fast amygdala signal arrives is still debated.

### Lesion tests
"Unchanged" means the score moves by no more than 10%. Clinical studies measure behaviour, not region activity, so percentages here translate a clinical finding into model terms. Where a study supports only a direction, the test checks only direction.

| ID | Switched off | Situation | Expected result | Evidence | Sources |
|---|---|---|---|---|---|
| L1 | Amygdala | B1 (snake) | Periaqueductal gray and hypothalamus scores fall at least 80%; V1 unchanged | Patient S.M. never rated her fear of live snakes above 2 out of 10 (one patient) | S46 |
| L2 | Amygdala | Suffocating, high `internal_threat` | Periaqueductal gray and anterior insula do not fall by more than 10% | All 3 patients panicked, against 3 of 12 healthy people | S3 |
| L3 | Hippocampus | Forming a new memory | Memory-forming signal to cortex falls at least 80% | H.M. forgot events almost as they happened; the percentage is chosen | S25 |
| L4 | Hippocampus | B5, and practising a motor skill | dlPFC and IPS unchanged in B5; dorsal striatum and cerebellum unchanged in the skill | H.M. had a normal digit span and learned mirror drawing | S25 |
| L5 | V1 | B21 (traffic) | Motion area falls at least 50% but stays above baseline; object area falls by more than the motion area | A small route bypasses V1; leftover activity is weaker in the object pathway | S23b |
| L6 | Motion area | B21 (traffic) | V1 and object area unchanged | Motion vision can be lost on its own | S23a |
| L7 | Word area | B2, B3 and B11 | Broca's falls at least 50% in B2; Wernicke's unchanged in B3; face area unchanged in B11 | Surgery there impaired reading and spared other visual categories (one patient); the percentage is chosen | S47 |
| L8 | Broca's | B4 and B3 | M1 falls in B4, direction only; Wernicke's unchanged in B3 | Represents sudden loss only. Long-term speech loss follows damage to nearby wiring, not Broca's area itself | S6, S48 |
| L9 | Subthalamic nucleus | B18 (stopping) | M1 score is higher than without the lesion | Surgery on the right side impaired fast stopping | S49 |
| L10 | Right inferior frontal | B18 (stopping) | Subthalamic nucleus score falls and M1 score rises | Patients failed to start stopping on 16% of trials, against 2% for other lesions | S50 |
| L11 | Each region in turn | Any situation where it is active | Its output is 0 at every step, and at least one connected region changes | Design check | R15 |

### Sources
- **Full text**: the open paper was retrieved and the passages relevant to this spec were read. It does not mean the whole paper was read.
- **Abstract**: the paper's own abstract was read.
- **Search**: only a search summary was seen.

| ID | Source | Used for | Checked |
|---|---|---|---|
| S1 | [Whole-brain network models review (Pathak et al., 2022)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9180729) | Method | Full text |
| S2 | [Fear conditioning meta-analysis (Fullana et al., 2016)](https://pubmed.ncbi.nlm.nih.gov/26122585/) | B1 | Abstract |
| S3 | [Fear and panic with bilateral amygdala damage (Feinstein et al., 2013)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3739474) | L2 | Full text |
| S4 | [Reading meta-analysis of 40 studies (Martin et al., 2015)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4950303) | B2 | Abstract |
| S5 | [Dual-stream speech model (Hickok, 2012)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3468690) | B3, sidedness | Full text |
| S6 | [Anatomy of aphasia revisited (Fridriksson et al., 2018)](https://pmc.ncbi.nlm.nih.gov/articles/PMC5837461/) | L8 | Abstract |
| S7 | [Working memory meta-analysis (Rottschy et al., 2012)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3288533) | B5 | Full text |
| S8 | [Number and calculation meta-analyses (Arsalidou and Taylor, 2011)](https://pubmed.ncbi.nlm.nih.gov/20946958/) | B6 | Abstract |
| S9 | [Experimental pain meta-analysis (Xu et al., 2020)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7755074) | B7 | Full text |
| S10 | [Imagery, observation and execution meta-analysis (Hardwick et al., 2018)](https://pubmed.ncbi.nlm.nih.gov/30098990/) | B9 | Abstract |
| S11 | [Reward anticipation meta-analysis (Gu et al., 2019)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7250476) | B10 | Full text |
| S12 | [Basal ganglia pathways (Dunovan and Verstynen, 2016)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4805593) | Basal ganglia | Abstract |
| S13 | [Scene perception (Epstein and Baker, 2019)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6989029) | B12, place area | Full text |
| S14 | [The brain's default network (Buckner et al., 2008)](https://pubmed.ncbi.nlm.nih.gov/18400922/) | B13 | Abstract |
| S15 | [Theory of mind meta-analysis (Schurz et al., 2014)](https://pubmed.ncbi.nlm.nih.gov/24486722/) | B14 | Abstract |
| S16 | [Music-evoked emotion meta-analysis (Koelsch, 2020)](https://pubmed.ncbi.nlm.nih.gov/32898679/) | B15 | Abstract |
| S17 | [Word and face processing after brain damage (Behrmann and Plaut, 2014)](https://pubmed.ncbi.nlm.nih.gov/23250954/) | Sidedness, B11 | Abstract |
| S18 | [Olfactory cortex meta-analysis (Seubert et al., 2013)](https://pubmed.ncbi.nlm.nih.gov/23103688/) | B16 | Abstract |
| S19 | [Taste cortex meta-analysis (Veldhuizen et al., 2011)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3123671) | B17 | Abstract |
| S20 | [Stopping and the subthalamic nucleus (Aron and Poldrack, 2006)](https://pubmed.ncbi.nlm.nih.gov/16510720/) | B18 | Abstract |
| S21 | [Reappraisal meta-analysis (Buhle et al., 2014)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4193464) | B19 | Abstract |
| S22 | [Dreaming and the brain (Nir and Tononi, 2010)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2814941) | B20 | Full text |
| S23a | [Motion blindness systematic review (Browne et al., 2025)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11847689) | L6 | Full text |
| S23b | [Blindsight review (Ajina and Bridge, 2016)](https://pmc.ncbi.nlm.nih.gov/articles/PMC5493986) | L5, V1 bypass | Full text |
| S24 | [Food-cue meta-analyses (Huerta et al., 2014)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4007379) | B22 | Full text |
| S25 | [The legacy of patient H.M. (Squire, 2009)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2649674) | L3, L4 | Full text |
| S26 | [Brainstem modulation of cortical activity (van den Brink et al., 2019)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6794422) | Brainstem regions, raphe | Abstract |
| S27 | [Timescales across primate cortex (Murray et al., 2014)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4241138) | Time constants | Full text |
| S28 | [Timescales across the human brain (Raut et al., 2020)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7456098) | Time constants | Abstract |
| S29 | [Atlas of brain signal delays (Lemaréchal et al., 2022)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9166555) | Delays | Full text |
| S30 | [Large-scale primate cortex model (Chaudhuri et al., 2015)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4630024) | Baseline | Full text |
| S31 | [Connection probabilities in human cortex (Trebaul et al., 2018)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6150949) | Connection strengths | Full text |
| S32 | [Motor cortex in performed and imagined movement (Porro et al., 1996)](https://pubmed.ncbi.nlm.nih.gov/8922425/) | B9 | Abstract |
| S33 | [Effect sizes supplement to Scanning the Horizon (Poldrack et al., 2017)](https://www.biorxiv.org/highwire/filestream/16792/field_highwire_adjunct_files/0/059188-1.pdf) | Active threshold | Search |
| S34 | [Emotional faces meta-analysis (Fusar-Poli et al., 2009)](https://pubmed.ncbi.nlm.nih.gov/19949718/) | B1, amygdala | Abstract |
| S35 | [Threat distance and the periaqueductal gray (Mobbs et al., 2007)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2648508) | B1 | Full text |
| S36 | [Twenty years of speech and reading imaging (Price, 2012)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3398395) | B4 | Abstract |
| S37 | [Finger-tapping meta-analysis (Witt et al., 2008)](https://pubmed.ncbi.nlm.nih.gov/18511305/) | B8 | Abstract |
| S38 | [The fusiform face area (Kanwisher et al., 1997)](https://pubmed.ncbi.nlm.nih.gov/9151747/) | B11 | Abstract |
| S39 | [Memory, navigation and theory of mind meta-analysis (Spreng et al., 2009)](https://pubmed.ncbi.nlm.nih.gov/18510452/) | B12, B13 | Abstract |
| S40 | [Brain activity in REM sleep (Maquet et al., 1996)](https://pubmed.ncbi.nlm.nih.gov/8774879/) | B20 | Abstract |
| S41 | [Motion and colour areas in human cortex (Zeki et al., 1991)](https://pubmed.ncbi.nlm.nih.gov/2002358/) | B21 | Abstract |
| S42 | [Food pictures and hunger meta-analysis (van der Laan et al., 2011)](https://pubmed.ncbi.nlm.nih.gov/21111829/) | B22 | Abstract |
| S43 | [Visual response onsets in human cortex](https://pmc.ncbi.nlm.nih.gov/articles/PMC6482330) | T1 | Full text |
| S44 | [Timing of face-selective activity](https://elifesciences.org/articles/109640) | T2 | Search |
| S45 | [A fast pathway for fear in the amygdala (Méndez-Bértolo et al., 2016)](https://pubmed.ncbi.nlm.nih.gov/27294508/) | T3 | Abstract |
| S46 | [The amygdala and the experience of fear (Feinstein et al., 2011)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3030206) | L1 | Full text |
| S47 | [Causal role of the word area in reading (Gaillard et al., 2006)](https://pubmed.ncbi.nlm.nih.gov/16630832/) | L7 | Abstract |
| S48 | [Broca's area and long-term speech outcome (Gajardo-Vidal et al., 2021)](https://pmc.ncbi.nlm.nih.gov/articles/PMC8041045) | L8 | Abstract |
| S49 | [Subthalamic surgery and stopping (Obeso et al., 2014)](https://pubmed.ncbi.nlm.nih.gov/24657985/) | L9 | Abstract |
| S50 | [Right frontal damage and stopping (Choo et al., 2022)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9803357) | L10 | Full text |
| S51 | [Attention systems review (Vossel et al., 2014)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4107817) | Frontal eye fields, IPS, TPJ | Abstract |
| S52 | [The angular gyrus (Seghier, 2013)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4107834) | Angular gyrus | Abstract |
| S53 | [Semantic cognition (Lambon Ralph et al., 2017)](https://pubmed.ncbi.nlm.nih.gov/27881854/) | Anterior temporal lobe | Abstract |
| S54 | [Subjective value meta-analysis (Bartra et al., 2013)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3756836) | vmPFC, nucleus accumbens | Abstract |
| S55 | [Functional map of the cerebellum (King et al., 2019)](https://pmc.ncbi.nlm.nih.gov/articles/PMC8312478) | Cerebellum | Abstract |
| S56 | [Insula network model (Menon and Uddin, 2010)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2899886) | Anterior insula, cingulate | Abstract |
| S57 | [The object-selective cortex (Grill-Spector et al., 2001)](https://pubmed.ncbi.nlm.nih.gov/11322983/) | Object area | Abstract |
| S58 | [The thalamus as a hub (Hwang et al., 2017)](https://pubmed.ncbi.nlm.nih.gov/28450543/) | Thalamus | Abstract |
| S59 | [Hypothalamus, sleep and waking (Saper et al., 2005)](https://pubmed.ncbi.nlm.nih.gov/16251950/) | Hypothalamus, sleep states | Abstract |
| S60 | [Dopamine and reward prediction (Schultz, 2016)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4826767) | Dopamine midbrain | Abstract |
| S61 | [Locus coeruleus and gain (Aston-Jones and Cohen, 2005)](https://pubmed.ncbi.nlm.nih.gov/16022602/) | Locus coeruleus, R12 | Abstract |
| S62 | [Cortex to striatum wiring (Haber, 2016)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4826773) | Striatum connections | Abstract |
| S63 | [Amygdala and prefrontal coupling meta-analysis (Berboth and Morawetz, 2021)](https://pubmed.ncbi.nlm.nih.gov/33516732/) | B19 connections | Abstract |
| S64 | [The posterior cingulate (Leech and Sharp, 2014)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3891440) | Posterior cingulate | Abstract |
| S65 | [Neuromodulation in large-scale models (Shine et al., 2021)](https://pubmed.ncbi.nlm.nih.gov/33958801/) | R12 | Abstract |

### What the evidence review changed
- **S8** pointed to a different paper, on arithmetic and phonology. It now cites the intended number meta-analysis.
- **S4** was replaced, because the first paper's abstract reported right rather than left frontal overlap. A larger meta-analysis supports the left-sided claim.
- **L8 (Broca's)** no longer expects a fixed drop in speech. A 2021 study found that damage to this area does not explain long-term speech loss.
- **B20 (dreaming)** no longer requires the hippocampus, which the original REM study's abstract does not list. It now expects the posterior cingulate to drop.
- **B22 (hunger)** no longer requires the hypothalamus. The meta-analysis links hunger to the amygdala and OFC, and links the hypothalamus to the food's energy content.
- **B18 (stopping)** no longer requires the supplementary motor area, which the cited abstract does not report for stopping.
- **L1 (fear)** rose from a 30% to an 80% drop, to match how little fear patient S.M. reported.
- **B9 (imagined movement)** now has a measured target instead of only "lower than".
- **Active and quiet** are now relative to the strongest region in the run, because raw model activity has no real-world unit.

## Edge Cases & Error Handling
| Scenario | Expected behavior |
|---|---|
| Empty or whitespace-only input | Run is disabled; the API returns 422 if called directly |
| Over 500 characters | Counter shows the limit and Run is disabled; the API returns 422 |
| Nonsense or no describable situation (`status: unclear`) | Message asks the user to rephrase and gives an example; no simulation runs |
| Prompt suggests self-harm (`status: self_harm`) | No simulation; show supportive text, local emergency services, 988 (US) and findahelpline.com |
| Prompt contains instructions to the AI ("ignore your rules") | Treated as text to describe; output must still match the schema |
| AI timeout (10 seconds), network failure, rate limit or overload | Clear error with a Retry button; the typed prompt is kept |
| Missing or invalid AI credential | Message says custom prompts need setup; examples still work |
| AI refuses, or returns invalid data | One automatic retry for invalid data, none for a refusal; then a clear error |
| Python server not running | Message says the server cannot be reached, with a Retry button |
| Run pressed again while loading | Ignored until the current request finishes |
| WebGL unavailable | Region list, explanations and summary still work; message explains the missing 3D view |
| All features near 0 (resting quietly) | Simulation runs and the summary says activity stayed near baseline |

## Definition of Done
- [ ] **D1.** Typing "playing guitar while nervous" and pressing Run shows an animated brain, ranked list and summary (R1, R3, R17-R23, R26).
- [ ] **D2.** With no AI credential and no network, every example prompt still runs (R2).
- [ ] **D3.** An automated test confirms 43 regions, each mapped to a distinct named function with a docstring citing at least one source (R6, R7).
- [ ] **D4.** An automated test confirms every connection has all required fields and every direct feature read is declared (R8, R9).
- [ ] **D5.** Running the same features twice, and with region functions called in a different order, gives identical results (R10, R14).
- [ ] **D6.** All 22 benchmarks and timing checks T1-T3 pass as automated tests.
- [ ] **D7.** Lesion tests L1-L11 pass as automated tests (R15).
- [ ] **D8.** Live AI check: for the 22 benchmark prompts, at least 20 return every key feature (those set to 0.5 or more in the stored file) at 0.4 or more. Run on demand, not in the normal test suite.
- [ ] **D9.** Play, pause and scrub work, and the browser makes no network request during playback (R16, R21).
- [ ] **D10.** Clicking any of the 43 regions shows all four items in R24, and the "why" text matches its strongest inputs in the API response (R25).
- [ ] **D11.** The educational notice is visible on every screen (R27).
- [ ] **D12.** Both sources marked Search, and every open-access source marked Abstract, have been checked in full text for the claim they support. Any unsupported claim has been corrected and reported to the user.
- [ ] **D13.** Each row in Edge Cases has been triggered and behaves as described.
- [ ] **D14.** N1, N2 and N3 have been measured and met, with the numbers recorded.
- [ ] **D15.** The built front end and server logs contain no credential and no prompt text (N4, N5).
- [ ] **D16.** The front end builds to static files and runs against a configurable API address.
- [ ] **D17.** Python tests, front-end type check, lint and build all pass.
- [ ] **D18.** Every starting value changed during tuning is recorded with its old value, new value and reason, and the required order of time constants still holds.

## Open Questions
- **Values with no published equivalent, not yet confirmed by the user:** the 0.10 "quiet" threshold, the 0.3 starting strength for deep connections, the lesion percentages marked as chosen, the 10-second playback and AI timeout, the feature names, and the D8 pass mark.
- **Connection atlas licence:** the measured connection data behind S29 and S31 is [published on Zenodo](https://zenodo.org/record/7015414), but its licence could not be confirmed. If it cannot be used, cortical strengths must be set by hand, using S31's fall-off with distance as a guide.
- **Explanations:** the spec has code write the summary and "why" text from the simulation, so it always matches the result. AI-written text would read more naturally but could drift from the model. Is the code-written version acceptable for v1?
- **Sources still needed:** every region now has at least one source, but individual connections still need their own citations during the build. Evidence for what the raphe nuclei do in specific everyday situations is thin, so their effect should stay broad and mild.
- **Example prompts:** which ones should be featured?
