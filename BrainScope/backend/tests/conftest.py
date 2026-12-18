import json
from functools import cache
from pathlib import Path

from brainscope.features import Features
from brainscope.simulate import simulate

FIXTURES = Path(__file__).parent / "fixtures"
SITUATIONS = {
    key: value
    for name in ("benchmarks", "situations")
    for key, value in json.loads((FIXTURES / f"{name}.json").read_text()).items()
}


def features(key, **changes):
    return Features(**{**SITUATIONS[key]["features"], **changes})


@cache
def run(key, off=(), **changes):
    """Simulate a stored situation, optionally with regions switched off or features changed."""
    return simulate(features(key, **changes), off=off)
