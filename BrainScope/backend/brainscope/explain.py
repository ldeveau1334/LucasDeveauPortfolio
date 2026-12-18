"""Plain-English text, written by code from what actually happened in a run."""

import json
from functools import lru_cache

from .features import FEATURES
from .regions import REGIONS
from .simulate import DATA, ORDER, SIDES, STEP_MS, STEPS, Inputs, Simulation, combine, load_connections

# What each channel carries, for use after "signals about ...".
CHANNELS = {
    "sight": "what is being seen", "motion": "visible movement", "objects": "objects in view",
    "words": "written words", "faces": "faces", "places": "places and scenes",
    "sound": "sound", "speech": "speech being heard", "music": "music", "own_voice": "your own voice",
    "touch": "touch", "body": "body sensations", "pain": "pain", "taste": "taste", "smell": "smell",
    "threat": "danger", "alarm": "danger inside the body", "relevance": "emotional importance",
    "hunger": "hunger", "value": "how good something is", "reward_expected": "an expected reward",
    "reward_received": "a reward", "movement": "movement", "imagery": "imagined movement",
    "speaking": "speaking", "stop": "stopping", "brake": "braking movement",
    "go": "letting an action go ahead", "hold": "holding an action back",
    "release": "releasing movement", "coordination": "coordination", "timing": "timing",
    "skill": "a practised skill", "meaning": "meaning", "attention": "focused attention",
    "memory_load": "things held in mind", "numbers": "numbers", "planning": "planning",
    "regulation": "calming an emotion", "conflict": "effort and conflict", "surprise": "surprise",
    "encoding": "a new memory", "recall": "a recalled memory", "navigation": "finding the way",
    "imagination": "imagined scenes", "self": "thoughts about oneself",
    "others": "thoughts about other people", "rem": "dreaming sleep", "sleep": "deep sleep",
    "noradrenaline": "alertness", "serotonin": "calming",
}
STATES = {"deep_sleep": "deep sleep", "rem_sleep": "dreaming sleep"}

NEAR_BASELINE = 0.02  # score below which a region counts as unchanged
SAMPLE_STEPS = range(20, STEPS + 1, 20)


@lru_cache
def load_sources() -> dict[str, dict[str, str]]:
    return json.loads((DATA / "sources.json").read_text())


class Probe(Inputs):
    """Inputs that can leave one input out, to measure how much that input mattered."""

    def __init__(self, *args):
        super().__init__(*args)
        self.muted: tuple | None = None
        self.used: set[tuple] = set()

    def signal(self, source, channel):
        key = ("region", source, channel)
        value = super().signal(source, channel)
        if value:
            self.used.add(key)
        return 0.0 if key == self.muted else value

    def feature(self, name):
        key = ("feature", name, name)
        value = super().feature(name)
        if value:
            self.used.add(key)
        return 0.0 if key == self.muted else value

    @property
    def state(self):
        value = super().state
        key = ("feature", "state", value)
        if value != "awake":
            self.used.add(key)
        return "awake" if key == self.muted else value

    def gain(self):
        whole = super().gain()
        kept = self._modulators
        for source, channel, *_ in kept:
            key = ("modulator", source, channel)
            others = [m for m in kept if (m[0], m[1]) != (source, channel)]
            self._modulators = others
            changed = super().gain() != whole
            self._modulators = kept
            if changed:
                self.used.add(key)
            if key == self.muted:
                self._modulators = others
                result = super().gain()
                self._modulators = kept
                return result
        return whole


def contributions(sim: Simulation, name: str) -> list[dict]:
    """How much each input raised (+) or lowered (-) the region's drive, strongest first.

    Measured by leaving one input out at a time and averaging the difference over the run.
    """
    region = REGIONS[name]
    probe = Probe(name, sim.best_side(name), sim.features, sim.history)
    totals: dict[tuple, float] = {}

    def drive() -> float:
        return sum(combine(region.function(probe), region.baseline).values())

    for step in SAMPLE_STEPS:
        probe.step, probe.muted, probe.used = step, None, set()
        whole = drive()
        for key in sorted(probe.used):
            probe.muted = key
            totals[key] = totals.get(key, 0.0) + whole - drive()
        probe.muted = None
    result = [
        {
            "kind": kind, "id": origin, "channel": channel,
            "effect": round(total / len(SAMPLE_STEPS), 4),
        }
        for (kind, origin, channel), total in totals.items()
    ]
    result = [item for item in result if item["effect"]]
    return sorted(result, key=lambda item: (-abs(item["effect"]), item["id"], item["channel"]))


def phrase(item: dict) -> str:
    """What one input was about, e.g. "danger"."""
    if item["kind"] != "feature":
        return CHANNELS[item["channel"]]
    return STATES[item["channel"]] if item["id"] == "state" else FEATURES[item["id"]][0]


def describe(items: list[dict]) -> str:
    """Names inputs in a sentence, mentioning each origin once."""
    grouped: dict[str, list[str]] = {}
    for item in items:
        origin = "the situation itself" if item["kind"] == "feature" else short(item["id"])
        grouped.setdefault(origin, []).append(phrase(item))
    return join(
        [
            f"{origin} ({join(about)})" if origin == "the situation itself"
            else f"{origin} (signals about {join(about)})"
            for origin, about in grouped.items()
        ]
    )


def short(name: str) -> str:
    """Region name for use inside a sentence, without the part in brackets."""
    label = REGIONS[name].name.split(" (")[0]
    proper = ("Broca", "Wernicke")
    return f"the {label[0].lower()}{label[1:]}" if not label.startswith(proper) else label


def join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def why(name: str, score: float, inputs: list[dict]) -> str:
    """Explains a region's activity from its strongest inputs in this run."""
    if abs(score) < NEAR_BASELINE:
        if not inputs:
            return "It stayed near its resting level, because nothing in this situation reached it."
        raising = [item for item in inputs if item["effect"] > 0][:1]
        lowering = [item for item in inputs if item["effect"] < 0][:1]
        if abs(inputs[0]["effect"]) >= NEAR_BASELINE and raising and lowering:
            return (
                "It stayed near its resting level, because its inputs largely cancelled out: "
                f"raised by {describe(raising)}, lowered by {describe(lowering)}."
            )
        if abs(inputs[0]["effect"]) >= NEAR_BASELINE:
            return f"It stayed near its resting level, with only a slight effect from {describe(inputs[:1])}."
        return f"It stayed near its resting level. Its strongest input was weak: {describe(inputs[:1])}."
    rising = score > 0
    main = [item for item in inputs if (item["effect"] > 0) == rising][:3]
    against = [item for item in inputs if (item["effect"] > 0) != rising][:1]
    direction = "became more active" if rising else "dropped below its resting level"
    text = f"It {direction}, mainly because of {describe(main)}."
    if against:
        text += f" {'Held back' if rising else 'Partly offset'} by {describe(against)}."
    return text


def names(regions: list[str]) -> str:
    return join([short(name) for name in regions])


def sentence(text: str) -> str:
    return text[0].upper() + text[1:]


def summarize(sim: Simulation, scores: dict[str, float]) -> str:
    """Two to five sentences about the whole run."""
    ranked = sorted(scores, key=lambda n: -scores[n])
    up = [n for n in ranked if scores[n] >= NEAR_BASELINE]
    down = [n for n in reversed(ranked) if scores[n] <= -NEAR_BASELINE]
    if not up and not down:
        return (
            "Activity stayed near baseline across the whole brain. "
            "Nothing in this situation called strongly on any region."
        )
    sentences = []
    if up:
        sentences.append(f"The strongest response{'s were' if len(up) > 1 else ' was'} in {names(up[:3])}.")
        strong = [n for n in up if scores[n] >= 0.25 * scores[up[0]]]
        timed = sorted(strong, key=lambda n: (sim.onset_ms(n), ORDER[n]))
        first, last = timed[0], timed[-1]
        if sim.onset_ms(first) < sim.onset_ms(last):
            sentences.append(
                f"{sentence(short(first))} reacted first, at about {sim.onset_ms(first)} ms, "
                f"and {short(last)} was the last strong region to join in, at about {sim.onset_ms(last)} ms."
            )
    values = sim.features
    top = sorted(
        (n for n in FEATURES if getattr(values, n) > 0), key=lambda n: -getattr(values, n)
    )[:3]
    if values.state != "awake":
        sentences.append(f"The whole pattern was shaped by {STATES[values.state]}.")
    if top:
        sentences.append(f"The main driver{'s were' if len(top) > 1 else ' was'} {join([FEATURES[n][0] for n in top])}.")
    if down:
        sentences.append(f"{sentence(names(down[:2]))} dropped below resting level.")
    if len(sentences) == 1:
        sentences.append("Other regions stayed closer to their resting level.")
    return " ".join(sentences)


def connection_signals(sim: Simulation) -> list[list[float]]:
    """signals[step][connection * 2 + side]: signed signal arriving at the target hemisphere."""
    routes = []
    for c in load_connections():
        for side in range(len(SIDES)):
            origin = 1 - side if c.crossing == "opposite" else side
            routes.append((ORDER[c.source] * 2 + origin, c.weight, c.delay_steps, c.signals))
    steps = []
    for step in range(1, STEPS + 1):
        row = []
        for index, weight, delay, channels in routes:
            total = 0.0
            if step > delay:
                state = sim.history[step - delay][index]
                for channel in channels:
                    total += state.get(channel, 0.0)
            row.append(round(weight * total, 3))
        steps.append(row)
    return steps


def build_result(sim: Simulation) -> dict:
    """Everything the interface needs for playback, as one JSON-ready dictionary."""
    scores = {name: sim.score(name) for name in REGIONS}
    details = []
    for name in sorted(REGIONS, key=lambda n: (-abs(scores[n]), ORDER[n])):
        left, right = sim.score_sides(name)
        inputs = contributions(sim, name)
        details.append(
            {
                "id": name,
                "score": round(scores[name], 4),
                "left": round(left, 4),
                "right": round(right, 4),
                "onset_ms": sim.onset_ms(name),
                "why": why(name, scores[name], inputs),
                "inputs": inputs[:5],
            }
        )
    return {
        "features": sim.features.model_dump(),
        "step_ms": STEP_MS,
        "steps": STEPS,
        "region_ids": list(REGIONS),
        "activity": [[round(v, 3) for v in row] for row in sim.activity],
        "connection_signals": connection_signals(sim),
        "regions": details,
        "summary": summarize(sim, scores),
    }
