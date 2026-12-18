"""Runs the model: 43 region functions, two hemispheres, 400 steps of 5 ms."""

import csv
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .features import Features
from .regions import REGIONS

STEP_MS = 5
STEPS = 400
SIDES = ("left", "right")
DATA = Path(__file__).parent / "data"


@dataclass(frozen=True)
class Connection:
    source: str
    target: str
    type: str
    strength: float
    delay_steps: int
    signals: tuple[str, ...]
    crossing: str
    modulatory: bool
    source_ids: tuple[str, ...]
    strength_basis: str

    @property
    def weight(self) -> float:
        return -self.strength if self.type == "inhibitory" else self.strength


@lru_cache
def load_connections() -> tuple[Connection, ...]:
    with (DATA / "connections.csv").open() as file:
        return tuple(
            Connection(
                row["source"], row["target"], row["type"], float(row["strength"]),
                int(row["delay_steps"]), tuple(row["signals"].split("|")), row["crossing"],
                row["modulatory"] == "yes", tuple(row["source_ids"].split("|")),
                row["strength_basis"],
            )
            for row in csv.DictReader(file)
        )


class Inputs:
    """Everything one region function may use, for one hemisphere at one time step."""

    def __init__(self, region: str, side: int, features: Features, history: list):
        self._reads = REGIONS[region].reads
        self._side = side
        self._features = features
        self._history = history
        self.step = 0
        # (source, channel) -> (state index of the source hemisphere, signed strength, delay)
        self._routes: dict[tuple[str, str], tuple[int, float, int]] = {}
        self._modulators: list[tuple[str, str, int, float, int]] = []
        for c in load_connections():
            if c.target != region:
                continue
            source_side = 1 - side if c.crossing == "opposite" else side
            index = ORDER[c.source] * 2 + source_side
            for channel in c.signals:
                if c.modulatory:
                    self._modulators.append((c.source, channel, index, c.weight, c.delay_steps))
                else:
                    self._routes[c.source, channel] = (index, c.weight, c.delay_steps)

    def signal(self, source: str, channel: str) -> float:
        index, weight, delay = self._routes[source, channel]
        step = self.step - delay
        return weight * self._history[step][index].get(channel, 0.0) if step > 0 else 0.0

    def gain(self) -> float:
        """How strongly the region responds: 1 is normal, changed by neuromodulator levels."""
        total = 1.0
        for _, channel, index, weight, delay in self._modulators:
            step = self.step - delay
            if step > 0:
                total += weight * self._history[step][index].get(channel, 0.0)
        return total if total > 0 else 0.0

    @property
    def state(self) -> str:
        self._check("state")
        return self._features.state

    def feature(self, name: str) -> float:
        self._check(name)
        return getattr(self._features, name)

    def sided(self, name: str, same_side: float) -> float:
        """A body feature: full strength opposite the body side used, `same_side` on the same side."""
        value = self.feature(name)
        body = self._features.body_side
        if body in ("both", "none") or body != SIDES[self._side]:
            return value
        return same_side * value

    def lateral(self, left: float, right: float) -> float:
        return right if self._side else left

    def _check(self, name: str) -> None:
        if name not in self._reads:
            raise ValueError(f"Undeclared feature read: {name}")


ORDER = {name: index for index, name in enumerate(REGIONS)}


def combine(drive: dict[str, float], baseline: float) -> dict[str, float]:
    """Scale channels so that baseline + their sum always stays in the range 0-1."""
    up = sum(v for v in drive.values() if v > 0)
    down = -sum(v for v in drive.values() if v < 0)
    room = 1 - baseline
    up_scale = room * (1 - math.exp(-up / room)) / up if up > 0 else 0.0
    down_scale = baseline * (1 - math.exp(-down / baseline)) / down if down > 0 else 0.0
    return {k: v * (up_scale if v > 0 else down_scale) for k, v in drive.items()}


@dataclass
class Simulation:
    features: Features
    history: list  # history[step][region * 2 + side] = {channel: change from baseline}
    activity: list  # activity[step][region * 2 + side], for steps 1-400

    def score_sides(self, region: str) -> tuple[float, float]:
        """Mean activity minus baseline, for the left and right hemisphere."""
        index, base = ORDER[region] * 2, REGIONS[region].baseline
        left = math.fsum(row[index] for row in self.activity) / len(self.activity) - base
        right = math.fsum(row[index + 1] for row in self.activity) / len(self.activity) - base
        return left, right

    def score(self, region: str) -> float:
        return max(self.score_sides(region))

    def relative(self, region: str, side: str | None = None) -> float:
        """Score divided by the largest score in this run."""
        top = max(self.score(name) for name in REGIONS)
        value = self.score(region) if side is None else self.score_sides(region)[SIDES.index(side)]
        return value / top if top > 1e-9 else 0.0

    def best_side(self, region: str) -> int:
        left, right = self.score_sides(region)
        return 1 if right > left else 0

    def onset_ms(self, region: str) -> float | None:
        """Time at which the change from baseline first reaches 10% of its own peak."""
        index, base = ORDER[region] * 2 + self.best_side(region), REGIONS[region].baseline
        change = [abs(row[index] - base) for row in self.activity]
        peak = max(change)
        if peak < 1e-6:
            return None
        return next((n + 1) * STEP_MS for n, value in enumerate(change) if value >= 0.1 * peak)


def simulate(
    features: Features,
    off: Iterable[str] = (),
    order: Sequence[str] | None = None,
) -> Simulation:
    """Run the model. `off` switches regions off and `order` sets the call order (tests only)."""
    off = set(off)
    unknown = off - set(REGIONS)
    if unknown:
        raise ValueError(f"Unknown regions: {sorted(unknown)}")
    history: list = [[{} for _ in range(len(REGIONS) * 2)]]
    units = []
    for name in order or REGIONS:
        region = REGIONS[name]
        for side in (0, 1):
            units.append(
                (
                    ORDER[name] * 2 + side, region.function, Inputs(name, side, features, history),
                    STEP_MS / region.tau_ms, region.baseline, name in off,
                )
            )
    activity = []
    for step in range(1, STEPS + 1):
        before = history[-1]
        after: list = [None] * len(before)
        levels = [0.0] * len(before)
        for index, function, inputs, rate, baseline, is_off in units:
            if is_off:
                after[index] = {}
                continue
            inputs.step = step
            target = combine(function(inputs), baseline)
            old = before[index]
            new = {k: (v0 := old.get(k, 0.0)) + rate * (v - v0) for k, v in target.items()}
            after[index] = new
            levels[index] = min(1.0, max(0.0, baseline + sum(new.values())))
        history.append(after)
        activity.append(levels)
    return Simulation(features, history, activity)
