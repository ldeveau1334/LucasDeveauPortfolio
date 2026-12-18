"""Benchmarks B1-B22 and timing checks T1-T3 from specs/brainscope.md."""

import pytest
from conftest import SITUATIONS, run

from brainscope.regions import REGIONS

ACTIVE, QUIET = 0.25, 0.10

V1, WORD, FACE, PLACE = "primary_visual_cortex", "word_area", "face_area", "place_area"
AUDITORY, WERNICKE, BROCA = "auditory_cortex", "wernicke_area", "broca_area"
M1, S1, S2 = "primary_motor_cortex", "primary_somatosensory_cortex", "secondary_somatosensory_cortex"
PREMOTOR, SMA, IPS = "premotor_cortex", "supplementary_motor_area", "intraparietal_sulcus"
DLPFC, OFC, ACC = "dorsolateral_prefrontal_cortex", "orbitofrontal_cortex", "anterior_cingulate_cortex"
PCC, INSULA, STN = "posterior_cingulate_cortex", "anterior_insula", "subthalamic_nucleus"
RIFC, NACC, DOPAMINE = "right_inferior_frontal_cortex", "nucleus_accumbens", "dopamine_midbrain"

# id -> (active regions, quiet regions). "region:side" checks one hemisphere.
EXPECTED = {
    "B1": ([V1, "amygdala", INSULA, ACC, "periaqueductal_gray"], [WORD, BROCA]),
    "B2": ([V1, f"{WORD}:left", f"{BROCA}:left"], [M1]),
    "B3": ([f"{AUDITORY}:left", f"{AUDITORY}:right", f"{WERNICKE}:left", f"{WERNICKE}:right"], [WORD, M1]),
    "B4": ([BROCA, PREMOTOR, M1, AUDITORY], [PLACE]),
    "B5": ([DLPFC, IPS, SMA, INSULA], [FACE]),
    "B6": ([IPS, DLPFC], [FACE, M1]),
    "B7": (["thalamus", S2, ACC], [WORD]),
    "B8": ([f"{M1}:left", f"{S1}:left", SMA, PREMOTOR, "dorsal_striatum", "cerebellum:right"], []),
    "B9": ([PREMOTOR, SMA], []),
    "B10": ([NACC, DOPAMINE, INSULA, SMA], [WORD]),
    "B11": ([V1, FACE], [M1]),
    "B12": ([PLACE, "hippocampus", PCC], [BROCA]),
    "B13": (["hippocampus", PCC], [M1]),
    "B14": (["temporoparietal_junction", "dorsomedial_prefrontal_cortex"], [M1]),
    "B15": ([AUDITORY, NACC], [WORD]),
    "B16": (["piriform_cortex", OFC], [AUDITORY]),
    "B17": ([INSULA, OFC], [AUDITORY]),
    "B18": ([f"{RIFC}:right", STN], []),
    "B19": ([DLPFC], []),
    "B20": (["amygdala", ACC, "thalamus"], []),
    "B21": ([V1, "motion_area"], [WORD]),
    "B22": ([V1, OFC, INSULA], [BROCA]),
}


def relative(sim, name):
    region, _, side = name.partition(":")
    return sim.relative(region, side or None)


def test_every_benchmark_has_a_stored_situation():
    assert set(EXPECTED) == {key for key in SITUATIONS if key[0] == "B" and key[1:].isdigit()}
    assert len(EXPECTED) == 22


@pytest.mark.parametrize("key", EXPECTED)
def test_active_and_quiet_regions(key):
    sim = run(key)
    active, quiet = EXPECTED[key]
    assert {n: relative(sim, n) for n in active if relative(sim, n) < ACTIVE} == {}
    assert {n: relative(sim, n) for n in quiet if relative(sim, n) > QUIET} == {}


def test_b7_either_part_of_the_insula():
    sim = run("B7")
    assert max(sim.relative("posterior_insula"), sim.relative(INSULA)) >= ACTIVE


def test_b8_movement_is_mainly_on_the_opposite_side():
    left, right = run("B8").score_sides(M1)
    assert left > right


def test_b9_imagined_movement_is_a_fraction_of_real_movement():
    left = run("B9").score(M1) / run("B8").score(M1)
    assert 0.2 <= left <= 0.5


def test_b11_word_area_below_face_area():
    sim = run("B11")
    assert sim.score(WORD) < sim.score(FACE)


def test_b13_a_medial_prefrontal_region_is_active():
    sim = run("B13")
    names = ("ventromedial_prefrontal_cortex", "dorsomedial_prefrontal_cortex")
    assert max(sim.relative(n) for n in names) >= ACTIVE


def test_b18_stopping_lowers_the_motor_command():
    assert run("B18").score(M1) < run("B18", stopping=0).score(M1)


def test_b19_regulation_lowers_the_amygdala():
    assert run("B19").score("amygdala") < run("B19", emotion_regulation=0).score("amygdala")


def test_b20_regions_below_their_baseline_while_dreaming():
    assert max(run("B20").score_sides(DLPFC)) < 0
    assert max(run("B20").score_sides(PCC)) < 0


def test_b22_hunger_raises_the_amygdala():
    assert run("B22").score("amygdala") > run("B22", hunger=0).score("amygdala")


VISUAL = [key for key, value in SITUATIONS.items() if value["features"].get("visual_input", 0) > 0]


@pytest.mark.parametrize("key", VISUAL)
def test_t1_visual_cortex_onset(key):
    assert 40 <= run(key).onset_ms(V1) <= 70


def test_t2_face_area_onset():
    assert 80 <= run("B11").onset_ms(FACE) <= 130


def test_t3_amygdala_onset_for_a_frightened_face():
    assert 60 <= run("fearful_face").onset_ms("amygdala") <= 90


def test_t3_fast_route_is_not_used_for_the_snake():
    assert run("B1").onset_ms("amygdala") > 90


def test_every_region_can_become_active():
    """No region is decoration: each is active in at least one stored situation."""
    best = {n: max(run(key).relative(n) for key in SITUATIONS) for n in REGIONS}
    assert {n: v for n, v in best.items() if v < ACTIVE} == {}
