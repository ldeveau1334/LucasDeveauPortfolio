"""Structure and behaviour of the model: R6-R15, D3-D5 and D18."""

import csv
import inspect
import json
import re
import time

import pytest
from conftest import features, run

from brainscope.features import FEATURE_NAMES, Features
from brainscope.regions import REGIONS
from brainscope.simulate import DATA, STEP_MS, STEPS, Inputs, load_connections, simulate

SOURCES = json.loads((DATA / "sources.json").read_text())
CITATION = re.compile(r"S\d+[ab]?")


def test_43_regions_each_with_its_own_cited_function():
    assert len(REGIONS) == 43
    assert len({r.function for r in REGIONS.values()}) == 43
    assert len({inspect.getsource(r.function) for r in REGIONS.values()}) == 43
    for name, region in REGIONS.items():
        assert region.function.__name__ == name
        cited = CITATION.findall(region.function.__doc__)
        assert cited, name
        assert set(cited) | set(region.sources) <= set(SOURCES), name


def test_connections_have_every_required_field():
    connections = load_connections()
    assert len(connections) > 100
    for c in connections:
        assert c.source in REGIONS and c.target in REGIONS and c.source != c.target
        assert c.type in ("excitatory", "inhibitory")
        assert 0 < c.strength <= 1
        assert 1 <= c.delay_steps <= 10
        assert c.signals and all(c.signals)
        assert c.crossing in ("same", "opposite")
        assert c.source_ids and set(c.source_ids) <= set(SOURCES)
        assert c.strength_basis in ("measured", "estimated")
    with (DATA / "connections.csv").open() as file:
        assert all(all(row.values()) for row in csv.DictReader(file))


class Spy(Inputs):
    """Records everything a region function asks for."""

    def __init__(self, *args):
        super().__init__(*args)
        self.signals, self.features, self.used_gain = set(), set(), False

    def signal(self, source, channel):
        self.signals.add((source, channel))
        return super().signal(source, channel)

    def _check(self, name):
        super()._check(name)
        self.features.add(name)

    def gain(self):
        self.used_gain = True
        return super().gain()


@pytest.mark.parametrize("name", REGIONS)
def test_declared_reads_and_connections_match_what_the_function_uses(name):
    spy = Spy(name, 0, Features(), [[{} for _ in range(86)]])
    channels = REGIONS[name].function(spy)
    assert spy.features == set(REGIONS[name].reads)
    incoming = [c for c in load_connections() if c.target == name]
    plain = [(c.source, s) for c in incoming if not c.modulatory for s in c.signals]
    assert len(plain) == len(set(plain)), "two connections carry the same signal"
    assert spy.signals == set(plain)
    assert spy.used_gain == any(c.modulatory for c in incoming)
    outgoing = {s for c in load_connections() if c.source == name for s in c.signals}
    assert outgoing <= set(channels), "a connection carries a signal this region never sends"


def test_undeclared_feature_reads_are_refused():
    with pytest.raises(ValueError):
        Inputs("face_area", 0, Features(), []).feature("faces")


def test_every_feature_is_used():
    assert {f for r in REGIONS.values() for f in r.reads} == set(FEATURE_NAMES) | {"state"}


def test_same_features_same_result_in_any_call_order():
    f = features("B1")
    first = simulate(f)
    assert simulate(f).activity == first.activity
    names = list(REGIONS)
    assert simulate(f, order=names[::-1]).activity == first.activity
    assert simulate(f, order=names[20:] + names[:20]).activity == first.activity


@pytest.mark.parametrize("state", ["awake", "deep_sleep", "rem_sleep"])
def test_activity_stays_between_0_and_1(state):
    sim = simulate(Features(**{n: 1.0 for n in FEATURE_NAMES}, body_side="left", state=state))
    assert len(sim.activity) == STEPS == 400 and STEP_MS == 5
    assert all(0 <= v <= 1 for row in sim.activity for v in row)


def test_rest_stays_at_baseline():
    sim = run("rest")
    assert all(abs(sim.score(n)) < 1e-9 for n in REGIONS)
    assert all(r.baseline > 0 for r in REGIONS.values())


def test_neuromodulators_change_responses_rather_than_adding_activity():
    # Alone, arousal does not activate visual cortex; with something to see, it strengthens it.
    assert simulate(Features(arousal=1)).score("primary_visual_cortex") == pytest.approx(0)
    calm = simulate(Features(visual_input=0.4)).score("primary_visual_cortex")
    alert = simulate(Features(visual_input=0.4, arousal=1)).score("primary_visual_cortex")
    assert alert > calm * 1.02
    moving = {"movement": 0.5}
    plain = simulate(Features(**moving)).score("dorsal_striatum")
    assert simulate(Features(**moving, reward_received=1)).score("dorsal_striatum") > plain
    sim, no_serotonin = run("B7"), run("B7", off=("raphe_nuclei",))
    assert no_serotonin.score("periaqueductal_gray") > sim.score("periaqueductal_gray")
    for source in ("dopamine_midbrain", "locus_coeruleus", "raphe_nuclei"):
        assert any(c.modulatory for c in load_connections() if c.source == source)


def test_sides_differ_where_the_brain_is_lateralized():
    def sides(key, name):
        return run(key).score_sides(name)

    left, right = sides("B2", "word_area")
    assert left > right > 0
    left, right = sides("B11", "face_area")
    assert right > left > 0
    speech_l, speech_r = sides("B4", "broca_area")
    listen_l, listen_r = sides("B3", "wernicke_area")
    assert speech_l > speech_r
    assert listen_r / listen_l > speech_r / speech_l
    left, right = sides("B18", "right_inferior_frontal_cortex")
    assert right > left
    for side, main in (("right", 0), ("left", 1)):
        sim = run("B8", body_side=side)
        for name in ("primary_motor_cortex", "primary_somatosensory_cortex"):
            assert sim.best_side(name) == main
        assert sim.best_side("cerebellum") == 1 - main


def test_time_constants_keep_the_published_order():
    bands = {"sensory": (50, 100), "association": (100, 200), "prefrontal": (200, 300), "cingulate": (350, 350)}
    for region in REGIONS.values():
        if region.band in bands:
            low, high = bands[region.band]
            assert low <= region.tau_ms <= high, region.id

    def values(band):
        return [r.tau_ms for r in REGIONS.values() if r.band == band]

    assert max(values("sensory")) <= min(values("association"))
    assert max(values("association")) < min(values("prefrontal"))
    assert max(values("prefrontal")) < min(values("cingulate"))


def test_motion_route_past_v1_is_a_tenth_of_the_main_route():
    strength = {c.source: c.strength for c in load_connections() if c.target == "motion_area"}
    assert strength["thalamus"] == pytest.approx(0.1 * strength["primary_visual_cortex"], rel=0.05)


def test_basal_ganglia_have_go_hold_and_brake_routes():
    routes = {
        (c.source, s): c.type
        for c in load_connections() if c.target == "globus_pallidus" for s in c.signals
    }
    assert routes == {
        ("dorsal_striatum", "go"): "inhibitory",
        ("dorsal_striatum", "hold"): "excitatory",
        ("subthalamic_nucleus", "brake"): "excitatory",
    }


def test_simulation_speed():
    f = features("B1")
    simulate(f)
    start = time.perf_counter()
    for _ in range(5):
        simulate(f)
    assert (time.perf_counter() - start) / 5 < 0.2
