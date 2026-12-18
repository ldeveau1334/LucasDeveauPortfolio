"""The 43 brain regions. Each region is one function.

A function is called once per hemisphere per time step. It receives an `Inputs` object `i`:

- `i.signal(source, channel)`: what arrives from a connected region, already scaled by the
  connection's strength, delayed, and negative if the connection is inhibitory;
- `i.feature(name)` / `i.sided(name)`: a feature this region is declared to read directly;
- `i.gain()`: how strongly neuromodulators make this region respond (1 = normal).

It returns its drive, split into channels: what kind of information the region is responding to
and passing on. The simulator adds the channels to get the region's overall activity.
The multipliers inside each function are model settings tuned against the benchmarks, not
measured values (see docs/tuning.md).
"""

from collections.abc import Callable
from dataclasses import dataclass

Drive = dict[str, float]


@dataclass(frozen=True)
class Region:
    id: str
    name: str
    job: str
    tau_ms: float
    band: str
    baseline: float
    reads: tuple[str, ...]
    sources: tuple[str, ...]
    function: Callable


REGIONS: dict[str, Region] = {}


def region(name, job, *, tau, band, sources, reads=(), baseline=0.10):
    """Register a region function together with its metadata."""

    def add(function):
        REGIONS[function.__name__] = Region(
            function.__name__, name, job, tau, band, baseline, tuple(reads), tuple(sources), function
        )
        return function

    return add


def pos(value: float) -> float:
    """Activity carried by a pathway that can only excite."""
    return value if value > 0 else 0.0


# --- Vision -----------------------------------------------------------------------------------


@region(
    "Primary visual cortex (V1)",
    "The first part of the cortex to receive what the eyes see.",
    tau=50, band="sensory", sources=("S41", "S43", "S27"),
)
def primary_visual_cortex(i) -> Drive:
    """First cortical stage of vision; passes scene content on without recognising it. [S41, S43]"""
    th = "thalamus"
    gain = i.gain()
    sight = pos(i.signal(th, "sight"))
    # Danger is only carried by this route if it can be seen.
    return {
        "sight": 4.0 * gain * sight,
        "motion": 1.6 * gain * i.signal(th, "motion"),
        "objects": 1.6 * gain * i.signal(th, "objects"),
        "words": 1.6 * gain * i.signal(th, "words"),
        "faces": 1.6 * gain * i.signal(th, "faces"),
        "places": 1.6 * gain * i.signal(th, "places"),
        "threat": 1.6 * gain * min(i.signal(th, "threat"), sight),
    }


@region(
    "Higher visual cortex (V2-V4)",
    "Picks out shapes, colours and patterns.",
    tau=50, band="sensory", sources=("S41", "S27"),
)
def extrastriate_cortex(i) -> Drive:
    """Intermediate vision: shape and colour, sharpened by spatial attention. [S41, S51]"""
    v1 = "primary_visual_cortex"
    focus = 1 + pos(i.signal("frontal_eye_fields", "attention"))
    return {
        "sight": 0.8 * focus * i.signal(v1, "sight"),
        "objects": 3.2 * focus * i.signal(v1, "objects"),
        "words": 3.2 * focus * i.signal(v1, "words"),
        "faces": 3.2 * focus * i.signal(v1, "faces"),
        "places": 3.2 * focus * i.signal(v1, "places"),
        "threat": 3.0 * i.signal(v1, "threat"),
    }


@region(
    "Motion area (MT/V5)",
    "Detects things moving in view.",
    tau=70, band="sensory", sources=("S41", "S23a", "S23b"),
)
def motion_area(i) -> Drive:
    """Visual motion, mostly through V1 plus a small direct thalamic route. [S41, S23b]"""
    through_v1 = i.signal("primary_visual_cortex", "motion")
    bypass = i.signal("thalamus", "motion")
    return {"motion": 15.0 * (through_v1 + bypass)}


@region(
    "Object area (lateral occipital complex)",
    "Recognises objects by their shape.",
    tau=100, band="association", sources=("S57",),
)
def object_area(i) -> Drive:
    """Recognises objects and passes on whether they look dangerous. [S57]"""
    v2 = "extrastriate_cortex"
    return {"objects": 6.0 * i.signal(v2, "objects"), "threat": 5.0 * i.signal(v2, "threat")}


@region(
    "Visual word form area",
    "Recognises written words. Stronger on the left side.",
    tau=100, band="association", sources=("S4", "S47", "S17"),
)
def word_area(i) -> Drive:
    """Written word forms; left-biased but not exclusively left. [S4, S47, S17]"""
    return {"words": 10.0 * i.lateral(left=1.0, right=0.4) * i.signal("extrastriate_cortex", "words")}


@region(
    "Fusiform face area",
    "Recognises faces. Stronger on the right side.",
    tau=100, band="association", sources=("S38", "S17", "S44"),
)
def face_area(i) -> Drive:
    """Faces; right-biased but not exclusively right. [S38, S17]"""
    return {"faces": 11.0 * i.lateral(left=0.65, right=1.0) * i.signal("extrastriate_cortex", "faces")}


@region(
    "Parahippocampal place area",
    "Recognises scenes and landmarks.",
    tau=110, band="association", sources=("S13",),
)
def place_area(i) -> Drive:
    """Scenes and landmarks, also engaged by the hippocampus when finding the way. [S13, S39]"""
    return {
        "places": 12.0 * i.signal("extrastriate_cortex", "places"),
        "navigation": 0.8 * i.signal("hippocampus", "navigation"),
    }


# --- Hearing and language ---------------------------------------------------------------------


@region(
    "Auditory cortex",
    "Processes sounds, including your own voice.",
    tau=50, band="sensory", sources=("S5", "S16", "S36"),
)
def auditory_cortex(i) -> Drive:
    """Sound, on both sides; also responds to one's own speech. [S5, S36]"""
    th = "thalamus"
    gain = i.gain()
    sound = pos(i.signal(th, "sound"))
    return {
        "sound": 3.0 * gain * sound,
        "speech": 2.5 * gain * i.signal(th, "speech"),
        "music": 2.5 * gain * i.signal(th, "music"),
        # Danger is only carried by this route if it can be heard.
        "threat": 1.6 * gain * min(i.signal(th, "threat"), sound),
        "own_voice": 5.0 * i.signal("primary_motor_cortex", "speaking"),
    }


@region(
    "Wernicke's area (posterior superior temporal cortex)",
    "Turns speech sounds into words you understand.",
    tau=120, band="association", sources=("S5", "S6", "S36"),
)
def wernicke_area(i) -> Drive:
    """Speech sounds and comprehension, only slightly stronger on the left. [S5, S6]"""
    return {"speech": 6.0 * i.lateral(left=1.0, right=0.85) * i.signal("auditory_cortex", "speech")}


@region(
    "Broca's area (left inferior frontal gyrus)",
    "Plans speech and handles sentence structure. Stronger on the left side.",
    tau=200, band="prefrontal", sources=("S5", "S4", "S36", "S48"), reads=("speaking",),
)
def broca_area(i) -> Drive:
    """Plans speech and language structure; the intention to speak starts here. [S36, S4, S5]"""
    side = i.lateral(left=1.0, right=0.35)
    return {
        "speaking": 1.2 * side * i.feature("speaking"),
        "words": 14.0 * side * i.signal("word_area", "words"),
        "speech": 2.0 * side * i.signal("wernicke_area", "speech"),
        "meaning": 1.2 * side * i.signal("anterior_temporal_lobe", "meaning"),
    }


@region(
    "Angular gyrus",
    "Combines words, meanings and memories.",
    tau=180, band="association", sources=("S52", "S39"),
)
def angular_gyrus(i) -> Drive:
    """Combines meaning from reading and listening with recollection. [S52, S39]"""
    return {
        "meaning": 12.0 * i.signal("anterior_temporal_lobe", "meaning")
        + 2.5 * i.signal("word_area", "words")
        + 1.5 * i.signal("wernicke_area", "speech"),
        "recall": 7.0 * i.signal("hippocampus", "recall")
        + 1.0 * i.signal("posterior_cingulate_cortex", "recall"),
    }


@region(
    "Anterior temporal lobe",
    "Stores general knowledge and concepts.",
    tau=180, band="association", sources=("S53",), reads=("language_meaning",),
)
def anterior_temporal_lobe(i) -> Drive:
    """Concepts: where stored meaning is brought to mind, from any sense. [S53]"""
    return {
        "meaning": 0.7 * i.feature("language_meaning")
        + 2.0 * i.signal("word_area", "words")
        + 2.0 * i.signal("wernicke_area", "speech")
        + 2.0 * i.signal("object_area", "objects")
        + 1.0 * i.signal("angular_gyrus", "meaning"),
        "others": 2.5 * i.signal("face_area", "faces"),
        "encoding": 1.0 * i.signal("hippocampus", "encoding"),
    }


# --- Touch and movement -----------------------------------------------------------------------


@region(
    "Primary somatosensory cortex (S1)",
    "Feels touch and body position, mainly on the opposite side of the body.",
    tau=60, band="sensory", sources=("S37", "S9", "S27"),
)
def primary_somatosensory_cortex(i) -> Drive:
    """Touch and body position, including the feel of one's own movement. [S37, S9]"""
    th = "thalamus"
    gain = i.gain()
    return {
        "touch": 3.5 * gain * i.signal(th, "touch"),
        "body": 1.5 * gain * i.signal(th, "body"),
        "pain": 1.2 * gain * i.signal(th, "pain"),
        "movement": 2.0 * i.signal("primary_motor_cortex", "movement"),
    }


@region(
    "Secondary somatosensory cortex (S2)",
    "Makes sense of touch and pain.",
    tau=80, band="sensory", sources=("S9",),
)
def secondary_somatosensory_cortex(i) -> Drive:
    """Higher-level touch, and one of the most consistent responses to pain. [S9]"""
    return {
        "touch": 2.0 * i.signal("primary_somatosensory_cortex", "touch")
        + 0.5 * i.signal("thalamus", "touch"),
        "pain": 4.0 * i.signal("thalamus", "pain"),
    }


@region(
    "Primary motor cortex (M1)",
    "Sends movement commands, mainly to the opposite side of the body.",
    tau=80, band="sensory", sources=("S37", "S10", "S32"),
)
def primary_motor_cortex(i) -> Drive:
    """Movement commands: needs a motor plan, and is released or braked via the thalamus. [S37, S12]

    Imagined movement reaches only a fraction of the level of real movement [S32].
    """
    premotor, sma = "premotor_cortex", "supplementary_motor_area"
    plan = i.signal(premotor, "movement") + i.signal(sma, "movement")
    imagery = i.signal(premotor, "imagery") + i.signal(sma, "imagery")
    speech = i.signal(premotor, "speaking")
    # Release from the basal ganglia lets a plan through; braking holds it back.
    gate = pos(1 + 6.0 * i.signal("thalamus", "release"))
    return {
        "movement": 3.2 * plan * gate + 0.15 * i.signal("primary_somatosensory_cortex", "touch"),
        "imagery": 0.75 * imagery,
        "speaking": 5.0 * speech * gate,
    }


@region(
    "Premotor cortex",
    "Prepares movements, real or imagined.",
    tau=90, band="sensory", sources=("S37", "S10", "S36"),
    reads=("movement", "movement_imagined", "coordination", "practised_skill"),
)
def premotor_cortex(i) -> Drive:
    """Movement preparation: where the intention to move is turned into a plan. [S37, S10]"""
    return {
        "movement": 0.9 * i.sided("movement", same_side=0.3),
        "imagery": 0.8 * i.sided("movement_imagined", same_side=0.4),
        "coordination": 0.3 * i.sided("coordination", same_side=0.3),
        "skill": 0.3 * i.sided("practised_skill", same_side=0.3),
        "speaking": 4.5 * i.signal("broca_area", "speaking"),
    }


@region(
    "Supplementary motor area",
    "Starts and orders actions, and gets ready to act.",
    tau=100, band="sensory", sources=("S37", "S7", "S11", "S10"),
    reads=("movement", "movement_imagined"),
)
def supplementary_motor_area(i) -> Drive:
    """Initiates and sequences action; also readiness during memory and reward tasks. [S37, S7, S11]"""
    return {
        "movement": 0.8 * i.sided("movement", same_side=0.5),
        "imagery": 0.8 * i.sided("movement_imagined", same_side=0.5),
        "memory_load": 6.0 * i.signal("dorsolateral_prefrontal_cortex", "memory_load"),
        "planning": 2.5 * i.signal("dorsolateral_prefrontal_cortex", "planning"),
        "reward_expected": 5.0 * i.signal("nucleus_accumbens", "reward_expected"),
    }


# --- Attention --------------------------------------------------------------------------------


@region(
    "Intraparietal sulcus",
    "Handles quantity and directs attention in space.",
    tau=140, band="association", sources=("S8", "S7", "S51"), reads=("numbers",),
)
def intraparietal_sulcus(i) -> Drive:
    """Sense of quantity starts here; also holds attention on places and items. [S8, S51, S7]"""
    dl = "dorsolateral_prefrontal_cortex"
    gain = i.gain()
    return {
        "numbers": gain * (0.9 * i.feature("numbers") + 2.0 * i.signal(dl, "numbers")),
        "memory_load": 11.0 * gain * i.signal(dl, "memory_load"),
        "attention": gain * (10.0 * i.signal(dl, "attention") + 2.0 * i.signal("frontal_eye_fields", "attention")),
        "motion": 1.5 * gain * i.signal("motion_area", "motion"),
    }


@region(
    "Frontal eye fields",
    "Steers gaze and the focus of attention.",
    tau=200, band="prefrontal", sources=("S51",),
)
def frontal_eye_fields(i) -> Drive:
    """Directs gaze and attention, mostly on instruction from control regions. [S51]"""
    return {
        "attention": i.gain()
        * (
            6.0 * i.signal("dorsolateral_prefrontal_cortex", "attention")
            + 2.0 * i.signal("intraparietal_sulcus", "attention")
            + 1.0 * i.signal("intraparietal_sulcus", "motion")
            + 1.5 * i.signal("extrastriate_cortex", "sight")
        )
    }


@region(
    "Temporoparietal junction",
    "Reacts to the unexpected and works out what others think.",
    tau=150, band="association", sources=("S15", "S51"), reads=("surprise",),
)
def temporoparietal_junction(i) -> Drive:
    """Reorients to unexpected events; represents other people's mental states. [S51, S15]"""
    return {
        "surprise": 0.5 * i.gain() * i.lateral(left=0.8, right=1.0) * i.feature("surprise"),
        "others": 20.0 * i.signal("dorsomedial_prefrontal_cortex", "others"),
    }


# --- Control, value and self ------------------------------------------------------------------


@region(
    "Dorsolateral prefrontal cortex",
    "Holds things in mind and keeps you on task.",
    tau=220, band="prefrontal", sources=("S7", "S21", "S27"),
    reads=("focused_attention", "working_memory", "planning", "emotion_regulation"),
)
def dorsolateral_prefrontal_cortex(i) -> Drive:
    """Working memory and control; deliberate goals start here. Quiet in REM sleep. [S7, S21, S40]"""
    gain = i.gain()
    hypo = "hypothalamus"
    return {
        "attention": 0.6 * gain * i.feature("focused_attention"),
        "memory_load": 0.9 * gain * i.feature("working_memory"),
        "planning": 0.6 * gain * i.feature("planning"),
        "regulation": 1.0 * gain * i.feature("emotion_regulation"),
        "numbers": 8.0 * gain * i.signal("intraparietal_sulcus", "numbers"),
        "conflict": 0.5 * gain * i.signal("anterior_cingulate_cortex", "conflict"),
        "suppression": 1.0 * (i.signal(hypo, "rem") + i.signal(hypo, "sleep")),
    }


@region(
    "Right inferior frontal cortex",
    "Stops actions. Stronger on the right side.",
    tau=200, band="prefrontal", sources=("S20", "S50"), reads=("stopping",),
)
def right_inferior_frontal_cortex(i) -> Drive:
    """The decision to stop starts here, mainly on the right. [S20, S50]"""
    side = i.lateral(left=0.3, right=1.0)
    return {
        "stop": 1.3 * side * i.feature("stopping"),
        "surprise": 2.0 * side * i.signal("temporoparietal_junction", "surprise"),
    }


@region(
    "Ventromedial prefrontal cortex",
    "Judges what things are worth to you.",
    tau=250, band="prefrontal", sources=("S54", "S14", "S35"),
    reads=("self_reflection", "external_threat"),
)
def ventromedial_prefrontal_cortex(i) -> Drive:
    """Value and personal relevance; also danger that is anticipated rather than sensed. [S54, S35]"""
    return {
        "value": 2.0 * i.signal("orbitofrontal_cortex", "value")
        + 1.5 * i.signal("nucleus_accumbens", "reward_received"),
        "self": 0.4 * i.feature("self_reflection")
        + 2.0 * i.signal("dorsomedial_prefrontal_cortex", "self"),
        "recall": 8.0 * i.signal("hippocampus", "recall") + 5.0 * i.signal("hippocampus", "imagination"),
        "threat": 0.3 * i.feature("external_threat"),
    }


@region(
    "Dorsomedial prefrontal cortex",
    "Thinks about yourself and other people.",
    tau=250, band="prefrontal", sources=("S15", "S14", "S21"),
    reads=("thinking_about_others", "self_reflection"),
)
def dorsomedial_prefrontal_cortex(i) -> Drive:
    """Reflecting on one's own and others' minds; also helps reappraise feelings. [S15, S14, S21]"""
    return {
        "others": 1.0 * i.feature("thinking_about_others")
        + 1.5 * i.signal("temporoparietal_junction", "others")
        + 2.0 * i.signal("anterior_temporal_lobe", "others"),
        "self": 0.8 * i.feature("self_reflection"),
        "imagination": 3.0 * i.signal("hippocampus", "imagination"),
        "regulation": 2.0 * i.signal("dorsolateral_prefrontal_cortex", "regulation"),
    }


@region(
    "Orbitofrontal cortex",
    "Works out how good something smells, tastes or feels.",
    tau=220, band="prefrontal", sources=("S18", "S19", "S42", "S54"),
)
def orbitofrontal_cortex(i) -> Drive:
    """Value of sensory outcomes. Objects matter here mostly when hungry. [S18, S19, S42]"""
    hunger = pos(i.signal("hypothalamus", "hunger"))
    objects = pos(i.signal("object_area", "objects"))
    return {
        "smell": 4.5 * i.signal("piriform_cortex", "smell"),
        "taste": 4.5 * i.signal("anterior_insula", "taste"),
        "value": 4.0 * i.signal("dopamine_midbrain", "reward_received")
        + objects * (1.0 + 150.0 * hunger)
        + 1.5 * hunger,
    }


@region(
    "Anterior cingulate cortex",
    "Flags what matters: danger, pain, or effort.",
    tau=350, band="cingulate", sources=("S2", "S9", "S27", "S56"),
)
def anterior_cingulate_cortex(i) -> Drive:
    """Salience, conflict and pain. The slowest-changing cortical region. [S56, S9, S27, S40]"""
    ai = "anterior_insula"
    calm = i.gain()
    return {
        "threat": calm * (7.0 * i.signal("amygdala", "threat") + 4.0 * i.signal(ai, "threat")),
        "pain": 7.0 * calm * i.signal(ai, "pain"),
        "alarm": 5.0 * calm * i.signal(ai, "alarm"),
        "hunger": 2.0 * i.signal(ai, "hunger") + 1.0 * i.signal(ai, "taste"),
        "conflict": 1.0 * i.signal("dorsolateral_prefrontal_cortex", "attention")
        + 1.0 * i.signal("dorsolateral_prefrontal_cortex", "regulation")
        + 3.0 * i.signal("right_inferior_frontal_cortex", "stop"),
        "rem": 4.5 * i.signal("hypothalamus", "rem"),
    }


@region(
    "Posterior cingulate and precuneus",
    "Active when attention turns inward, to memories or places.",
    tau=190, band="association", sources=("S64", "S14", "S39", "S40"),
)
def posterior_cingulate_cortex(i) -> Drive:
    """Recall, inward thought and orientation. Quietens during focused tasks and REM. [S64, S14, S40]"""
    hc = "hippocampus"
    dl = "dorsolateral_prefrontal_cortex"
    sleep = i.signal("hypothalamus", "rem") + i.signal("hypothalamus", "sleep")
    awake = pos(1 + 10.0 * sleep)  # sleep signals are inhibitory, so this falls towards 0
    return {
        "recall": 8.0 * awake * i.signal(hc, "recall")
        + 7.0 * awake * i.signal(hc, "imagination")
        + 0.8 * i.signal("angular_gyrus", "recall")
        + 2.0 * i.signal("ventromedial_prefrontal_cortex", "recall"),
        "navigation": 8.0 * i.signal(hc, "navigation") + 2.0 * i.signal("place_area", "places"),
        "self": 8.0 * i.signal("dorsomedial_prefrontal_cortex", "self")
        + 3.0 * i.signal("dorsomedial_prefrontal_cortex", "others")
        + 2.0 * i.signal("ventromedial_prefrontal_cortex", "self"),
        "meaning": 0.5 * i.signal("angular_gyrus", "meaning"),
        "encoding": 1.0 * i.signal(hc, "encoding"),
        "suppression": 1.5 * (i.signal(dl, "attention") + i.signal(dl, "memory_load"))
        + 1.0 * sleep,
    }


# --- Body state and smell ---------------------------------------------------------------------


@region(
    "Anterior insula",
    "Senses how your body feels and flags what is important.",
    tau=150, band="association", sources=("S56", "S2", "S19", "S11", "S7"),
)
def anterior_insula(i) -> Drive:
    """Felt body state, taste and salience. [S56, S19, S24, S11, S7]"""
    pi = "posterior_insula"
    return {
        "pain": 4.0 * i.signal(pi, "pain"),
        "body": 2.5 * i.signal(pi, "body"),
        "alarm": 5.0 * i.signal(pi, "alarm"),
        "taste": 8.0 * i.signal("thalamus", "taste"),
        "smell": 0.6 * i.signal("piriform_cortex", "smell"),
        "threat": 4.0 * i.signal("amygdala", "threat"),
        "hunger": 5.0 * i.signal("hypothalamus", "hunger"),
        "memory_load": 3.0 * i.signal("dorsolateral_prefrontal_cortex", "memory_load"),
        "reward_expected": 5.0 * i.signal("nucleus_accumbens", "reward_expected"),
        "stop": 1.2 * i.signal("right_inferior_frontal_cortex", "stop"),
    }


@region(
    "Posterior insula",
    "Receives signals from inside the body, including pain.",
    tau=90, band="sensory", sources=("S9", "S56", "S3"), reads=("internal_threat",),
)
def posterior_insula(i) -> Drive:
    """Body and pain signals; alarm from inside the body enters here. [S9, S56, S3]"""
    return {
        "pain": 6.0 * i.signal("thalamus", "pain")
        + 0.8 * i.signal("secondary_somatosensory_cortex", "pain"),
        "body": 5.0 * i.signal("thalamus", "body")
        + 0.5 * i.signal("secondary_somatosensory_cortex", "touch"),
        "alarm": 0.9 * i.feature("internal_threat"),
    }


@region(
    "Piriform cortex",
    "The main smell area. Smell reaches it without passing through the thalamus.",
    tau=70, band="sensory", sources=("S18",), reads=("smell",),
)
def piriform_cortex(i) -> Drive:
    """Smell enters the cortex here directly. [S18]"""
    return {"smell": 1.1 * i.feature("smell")}


# --- Deep structures --------------------------------------------------------------------------


@region(
    "Thalamus",
    "The relay station for almost everything you sense, except smell.",
    tau=50, band="deep", sources=("S58", "S12", "S40", "S28"),
    reads=(
        "visual_input", "visual_motion", "objects_seen", "written_words", "faces", "places",
        "sound", "speech_heard", "music", "touch", "body_awareness", "pain", "taste",
        "external_threat", "state",
    ),
)
def thalamus(i) -> Drive:
    """Where the senses (not smell) enter. It relays content without interpreting it. [S58, S12]

    Sleep closes most of the sensory gate. The basal ganglia hold back or release movement here.
    """
    gate = 1.0 if i.state == "awake" else 0.1
    pallidum = "globus_pallidus"
    return {
        "sight": 0.5 * gate * i.feature("visual_input"),
        "motion": 0.3 * gate * i.feature("visual_motion"),
        "objects": 0.2 * gate * i.feature("objects_seen"),
        "words": 0.2 * gate * i.feature("written_words"),
        "faces": 0.2 * gate * i.feature("faces"),
        "places": 0.2 * gate * i.feature("places"),
        "sound": 0.4 * gate * i.feature("sound"),
        "speech": 0.3 * gate * i.feature("speech_heard"),
        "music": 0.3 * gate * i.feature("music"),
        "touch": 0.4 * gate * i.sided("touch", same_side=0.15),
        "body": 0.3 * gate * i.feature("body_awareness"),
        "pain": 0.6 * gate * i.sided("pain", same_side=0.5),
        "taste": 0.4 * gate * i.feature("taste"),
        "threat": 0.2 * gate * i.feature("external_threat"),
        "release": 1.2 * (i.signal(pallidum, "release") + i.signal(pallidum, "hold")),
        "timing": 0.5 * i.signal("cerebellum", "timing"),
        "alarm": 0.5 * i.signal("periaqueductal_gray", "alarm"),
        "rem": 2.5 * i.signal("hypothalamus", "rem"),
        "suppression": 0.8 * i.signal("hypothalamus", "sleep"),
    }


@region(
    "Hypothalamus",
    "Controls hunger, stress responses and sleep.",
    tau=100, band="deep", sources=("S59", "S46", "S42"), reads=("hunger", "state"),
)
def hypothalamus(i) -> Drive:
    """Hunger and sleep state originate here; also turns alarm into a stress response. [S59, S46]"""
    return {
        "hunger": 0.5 * i.feature("hunger"),
        "threat": 6.0 * i.signal("amygdala", "threat"),
        "alarm": 4.0 * i.signal("periaqueductal_gray", "alarm"),
        "rem": 0.6 if i.state == "rem_sleep" else 0.0,
        "sleep": 0.6 if i.state == "deep_sleep" else 0.0,
    }


@region(
    "Amygdala",
    "Responds to danger and anything emotionally important.",
    tau=90, band="deep", sources=("S34", "S35", "S45", "S42", "S40"),
)
def amygdala(i) -> Drive:
    """External threat and emotional relevance, turned down by deliberate control. [S34, S21, S3]

    Frightened faces have a faster route through the thalamus [S45]. Alarming scenes do not.
    Danger from inside the body is handled elsewhere, so it is not an input here [S3].
    """
    th = "thalamus"
    frightened_face = min(pos(i.signal(th, "threat")), pos(i.signal(th, "faces")))
    hunger = pos(i.signal("hypothalamus", "hunger"))
    objects = pos(i.signal("object_area", "objects"))
    danger = (
        10.0 * frightened_face
        + 24.0 * i.signal("object_area", "threat")
        + 10.0 * i.signal("auditory_cortex", "threat")
        + 9.0 * i.signal("ventromedial_prefrontal_cortex", "threat")
    )
    # Deliberate regulation turns the response down rather than adding to it.
    control = 1 / (1 - 14.0 * i.signal("dorsolateral_prefrontal_cortex", "regulation"))
    gain = i.gain() * control
    return {
        "threat": gain * danger,
        "relevance": gain
        * (
            1.5 * i.signal("face_area", "faces")
            + 2.0 * i.signal("auditory_cortex", "music")
            + 0.5 * i.signal("piriform_cortex", "smell")
            + 0.4 * i.signal("orbitofrontal_cortex", "smell")
            + 0.4 * i.signal("orbitofrontal_cortex", "taste")
            + 0.3 * i.signal("anterior_insula", "taste")
            + 60.0 * hunger * objects
        ),
        "rem": 4.0 * i.signal("hypothalamus", "rem"),
    }


@region(
    "Hippocampus",
    "Forms new memories, recalls old ones and keeps mental maps.",
    tau=150, band="deep", sources=("S25", "S39", "S13"),
    reads=("memory_forming", "memory_recall", "navigation", "imagination"),
)
def hippocampus(i) -> Drive:
    """Forming and recalling memories, imagining scenes and mapping space. [S25, S39, S13]"""
    return {
        "encoding": (0.8 + 0.6 * pos(i.signal("amygdala", "threat"))) * i.feature("memory_forming")
        + 0.4 * i.signal("object_area", "objects"),
        "recall": 1.1 * i.feature("memory_recall"),
        "navigation": 0.9 * i.feature("navigation")
        + 0.8 * i.signal("place_area", "places")
        + 0.5 * i.signal("posterior_cingulate_cortex", "navigation"),
        "imagination": 0.6 * i.feature("imagination"),
    }


@region(
    "Dorsal striatum (caudate and putamen)",
    "Selects actions and runs habits.",
    tau=120, band="deep", sources=("S62", "S12", "S37", "S28"), reads=("practised_skill",),
)
def dorsal_striatum(i) -> Drive:
    """Action selection with a 'go' and a 'hold back' output; learned habits live here. [S12, S62]

    Dopamine strengthens 'go' and weakens 'hold back'.
    """
    dopamine = i.gain()
    request = i.signal("premotor_cortex", "movement") + i.signal("supplementary_motor_area", "movement")
    habit = 0.5 * i.feature("practised_skill") + 1.5 * i.signal("premotor_cortex", "skill")
    return {
        "go": dopamine * (3.5 * request + habit),
        "hold": 0.6 * request / dopamine,
        "planning": 2.0 * i.signal("dorsolateral_prefrontal_cortex", "planning"),
    }


@region(
    "Nucleus accumbens (ventral striatum)",
    "Responds to rewards, expected or received.",
    tau=220, band="deep", sources=("S11", "S54", "S16", "S28"),
)
def nucleus_accumbens(i) -> Drive:
    """Reward anticipation and receipt, led by dopamine. [S11, S54, S16]"""
    da = "dopamine_midbrain"
    return {
        "reward_expected": 8.0 * i.signal(da, "reward_expected"),
        "reward_received": 6.0 * i.signal(da, "reward_received")
        + 1.5 * i.signal("orbitofrontal_cortex", "value")
        + 1.0 * i.signal("ventromedial_prefrontal_cortex", "value")
        + 1.5 * i.signal("auditory_cortex", "music"),
    }


@region(
    "Globus pallidus",
    "Keeps movements held back until it is told to let go.",
    tau=80, band="deep", baseline=0.50, sources=("S12", "S28"),
)
def globus_pallidus(i) -> Drive:
    """Active at rest, which holds movement back. 'Go' quietens it; braking raises it. [S12]"""
    striatum = "dorsal_striatum"
    return {
        "release": 2.5 * i.signal(striatum, "go"),
        "hold": 2.5 * i.signal(striatum, "hold") + 6.0 * i.signal("subthalamic_nucleus", "brake"),
    }


@region(
    "Subthalamic nucleus",
    "The brain's emergency brake for movement.",
    tau=70, band="deep", sources=("S20", "S12", "S49"),
)
def subthalamic_nucleus(i) -> Drive:
    """Fast braking of action, on command from right inferior frontal cortex. [S20, S12]"""
    return {
        "brake": 7.0 * i.signal("right_inferior_frontal_cortex", "stop")
        + 0.4 * i.signal("supplementary_motor_area", "movement")
    }


@region(
    "Cerebellum",
    "Fine-tunes timing, balance and coordination, mainly for the same side of the body.",
    tau=90, band="deep", sources=("S37", "S55", "S28"),
)
def cerebellum(i) -> Drive:
    """Coordination and timing, from a copy of the motor command on the opposite side. [S37, S55]"""
    premotor, motor = "premotor_cortex", "primary_motor_cortex"
    return {
        "timing": 5.0 * i.signal(motor, "movement")
        + 2.0 * i.signal(motor, "speaking")
        + 5.0 * i.signal(premotor, "coordination")
        + 2.0 * i.signal(premotor, "imagery"),
        "memory_load": 1.5 * i.signal("dorsolateral_prefrontal_cortex", "memory_load"),
    }


# --- Brainstem and neuromodulators ------------------------------------------------------------


@region(
    "Dopamine midbrain (VTA and substantia nigra)",
    "Sends dopamine, which drives motivation and reward.",
    tau=100, band="deep", sources=("S60", "S11"), reads=("reward_expected", "reward_received"),
)
def dopamine_midbrain(i) -> Drive:
    """Dopamine signals reward, especially reward that is still being predicted. [S60, S11]"""
    return {
        "reward_expected": 0.9 * i.feature("reward_expected"),
        "reward_received": 0.6 * i.feature("reward_received")
        + 0.5 * i.signal("hypothalamus", "hunger"),
    }


@region(
    "Locus coeruleus",
    "Sends noradrenaline, which makes other regions more alert and responsive.",
    tau=100, band="deep", sources=("S61", "S65"), reads=("arousal", "surprise"),
)
def locus_coeruleus(i) -> Drive:
    """Noradrenaline: alertness, released by arousal, surprise and alarm. Falls in sleep. [S61, S59]"""
    acc = "anterior_cingulate_cortex"
    hypo = "hypothalamus"
    return {
        "noradrenaline": 0.5 * i.feature("arousal")
        + 0.3 * i.feature("surprise")
        + 1.0 * i.signal("amygdala", "threat")
        + 1.0 * i.signal("periaqueductal_gray", "alarm")
        + 0.5 * (i.signal(acc, "threat") + i.signal(acc, "pain") + i.signal(acc, "alarm"))
        + 1.0 * (i.signal(hypo, "rem") + i.signal(hypo, "sleep")),
    }


@region(
    "Raphe nuclei",
    "Send serotonin, which has broad and mostly mild effects.",
    tau=120, band="deep", sources=("S26", "S65", "S59"),
)
def raphe_nuclei(i) -> Drive:
    """Serotonin: broad, mild dampening. Evidence for specific everyday roles is thin. [S26, S65]"""
    hypo = "hypothalamus"
    return {
        "serotonin": 2.5 * i.signal("dorsolateral_prefrontal_cortex", "regulation")
        + 2.0 * i.signal("periaqueductal_gray", "pain")
        + 1.0 * (i.signal(hypo, "rem") + i.signal(hypo, "sleep")),
    }


@region(
    "Periaqueductal gray",
    "Triggers defensive reactions and helps control pain.",
    tau=100, band="deep", sources=("S35", "S9", "S3", "S46"), reads=("internal_threat",),
)
def periaqueductal_gray(i) -> Drive:
    """Defensive response to danger outside or inside the body, and pain control. [S35, S3, S9]"""
    gain = i.gain()
    return {
        "threat": 7.0 * gain * i.signal("amygdala", "threat"),
        "alarm": 0.9 * gain * i.feature("internal_threat"),
        "pain": 4.0 * gain * i.signal("thalamus", "pain"),
    }
