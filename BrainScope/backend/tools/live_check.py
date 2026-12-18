"""Live AI checks that cost money and need an Anthropic sign-in. Run on demand, not in the tests.

    python tools/live_check.py

D8: for the 22 benchmark prompts, at least 20 return every key feature (0.5 or more in the stored
    file) at 0.4 or more.
N1: the 95th percentile time from prompt to result, over 20 new prompts, is under 5 seconds.
"""

import json
import math
import sys
import time
from pathlib import Path

from brainscope.explain import build_result
from brainscope.extract import ExtractionError, extract
from brainscope.simulate import simulate

FIXTURES = Path(__file__).parents[1] / "tests" / "fixtures" / "benchmarks.json"


def main() -> int:
    matched, seconds = 0, []
    benchmarks = json.loads(FIXTURES.read_text())
    for key, case in benchmarks.items():
        start = time.perf_counter()
        try:
            found = extract(case["prompt"])
        except ExtractionError as error:
            print(f"{key}: {error.code}: {error.message}")
            if error.code == "ai_not_configured":
                return 2
            continue
        json.dumps(build_result(simulate(found)))
        seconds.append(time.perf_counter() - start)
        wanted = {n: v for n, v in case["features"].items() if isinstance(v, float | int) and v >= 0.5}
        missing = {n: getattr(found, n) for n in wanted if getattr(found, n) < 0.4}
        if found.status != "ok" or found.state != case["features"].get("state", "awake"):
            missing["status/state"] = f"{found.status}/{found.state}"
        matched += not missing
        print(f"{key}: {'ok' if not missing else f'missing {missing}'} ({seconds[-1]:.1f} s)")
    timed = sorted(seconds[:20])
    p95 = timed[math.ceil(0.95 * len(timed)) - 1] if len(timed) == 20 else math.inf
    print(f"\nD8: {matched} of {len(benchmarks)} matched (needs 20)")
    print(f"N1: 95th percentile {p95:.1f} s over {len(timed)} prompts (needs under 5)")
    return 0 if matched >= 20 and p95 < 5 else 1


if __name__ == "__main__":
    sys.exit(main())
