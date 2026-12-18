"""Lesion tests L1-L11 from specs/brainscope.md."""

import pytest
from conftest import SITUATIONS, run

from brainscope.regions import REGIONS
from brainscope.simulate import SIDES, load_connections

V1, WORD, OBJECT, MOTION = "primary_visual_cortex", "word_area", "object_area", "motion_area"
PAG, M1, BROCA, WERNICKE = "periaqueductal_gray", "primary_motor_cortex", "broca_area", "wernicke_area"
STN, RIFC, DLPFC = "subthalamic_nucleus", "right_inferior_frontal_cortex", "dorsolateral_prefrontal_cortex"


def fall(key, lesion, region):
    """Share of the region's score lost when `lesion` is switched off (negative if it rises)."""
    healthy = run(key).score(region)
    assert healthy > 0.01, f"{region} does nothing in {key}, so this would prove nothing"
    return 1 - run(key, off=(lesion,)).score(region) / healthy


def unchanged(key, lesion, region):
    return abs(fall(key, lesion, region)) <= 0.10


def test_l1_amygdala_and_outside_danger():
    assert fall("B1", "amygdala", PAG) >= 0.8
    assert fall("B1", "amygdala", "hypothalamus") >= 0.8
    assert unchanged("B1", "amygdala", V1)


def test_l2_amygdala_and_danger_inside_the_body():
    assert fall("suffocating", "amygdala", PAG) <= 0.10
    assert fall("suffocating", "amygdala", "anterior_insula") <= 0.10


def encoding_signal(sim):
    """Strength of the memory-forming content that cortex holds and receives."""
    cortex = [c for c in load_connections() if c.source == "hippocampus" and "encoding" in c.signals]
    assert cortex
    names = list(REGIONS)
    return sum(
        step[names.index(c.target) * 2 + side].get("encoding", 0.0)
        for c in cortex for side in range(len(SIDES)) for step in sim.history
    )


def test_l3_hippocampus_and_forming_memories():
    healthy = encoding_signal(run("new_memory"))
    assert healthy > 1
    assert encoding_signal(run("new_memory", off=("hippocampus",))) <= 0.2 * healthy


def test_l4_hippocampus_spares_short_term_memory_and_skill():
    assert unchanged("B5", "hippocampus", DLPFC)
    assert unchanged("B5", "hippocampus", "intraparietal_sulcus")
    assert unchanged("motor_skill", "hippocampus", "dorsal_striatum")
    assert unchanged("motor_skill", "hippocampus", "cerebellum")


def test_l5_v1_leaves_some_motion_vision():
    motion = fall("B21", V1, MOTION)
    assert motion >= 0.5
    assert run("B21", off=(V1,)).score(MOTION) > 0
    assert fall("B21", V1, OBJECT) > motion


def test_l6_motion_area_spares_other_vision():
    assert unchanged("B21", MOTION, V1)
    assert unchanged("B21", MOTION, OBJECT)


def test_l7_word_area_affects_only_reading():
    assert fall("B2", WORD, BROCA) >= 0.5
    assert unchanged("B3", WORD, WERNICKE)
    assert unchanged("B11", WORD, "face_area")


def test_l8_broca_lowers_speech_but_not_listening():
    assert fall("B4", BROCA, M1) > 0
    assert unchanged("B3", BROCA, WERNICKE)


def test_l9_subthalamic_nucleus_is_needed_to_stop():
    assert run("B18", off=(STN,)).score(M1) > run("B18").score(M1)


def test_l10_right_inferior_frontal_starts_the_stop():
    lesioned = run("B18", off=(RIFC,))
    assert lesioned.score(STN) < run("B18").score(STN)
    assert lesioned.score(M1) > run("B18").score(M1)


@pytest.mark.parametrize("name", REGIONS)
def test_l11_each_region_matters(name):
    index = list(REGIONS).index(name) * 2
    targets = {c.target for c in load_connections() if c.source == name}
    changes = []
    for key in SITUATIONS:
        healthy = run(key)
        if healthy.relative(name) < 0.25:
            continue
        lesioned = run(key, off=(name,))
        assert all(row[index] == 0 and row[index + 1] == 0 for row in lesioned.activity)
        changes += [abs(lesioned.score(t) - healthy.score(t)) for t in targets]
    assert max(changes) > 0.001
