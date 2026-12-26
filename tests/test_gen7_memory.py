import json
from copy import deepcopy

import pytest

from lab.discovery.memory import build_memory


def test_memory_uses_registered_development_evidence_only():
    entries = [dict(id="a", generation=1, role="Funding", spec=dict(kind="single", metric="x")),
               dict(id="b", generation=2, role="Flows", spec=dict(kind="ml", parts=[["x", 1], ["y", -1]])),
               dict(id="c", generation=3, role="Flows", spec=dict(kind="single", metric="z"))]
    results = {
        "a": dict(t=1.682, coverage=.784, failed=["factor_controls"], attacks=[
            dict(name="factor_controls", passed=False, value=.047),
            dict(name="coverage", passed=True, value=.784),
            dict(name="costs_25bps", passed=True, value=1.5)]),
        "b": dict(t=None, coverage=.3, attacks=[
            dict(name="coverage", passed=False, value=.3),
            dict(name="placebo", passed=False, value=float("inf")),
            dict(name="costs_25bps", passed=True, value=1.5),
            dict(name="costs_50bps", passed=True, value=1.3)]),
        "stray": dict(t=999., coverage=1., survived=True)}
    original = deepcopy((entries,results))
    memory = build_memory(entries,results)
    assert original == (entries,results)
    assert memory["completed"] == 2 and memory["pending"] == 1
    assert memory["failures"] == {"coverage":1, "factor_controls":1, "placebo":1}
    assert memory["trials"]["a"]["factor_t_loss"] == 1.635
    assert memory["trials"]["b"]["placebo_p"] is None
    assert memory["metrics"]["x"]["cost_pass"] == 1
    assert memory["metrics"]["x"]["cost_assessed"] == 1
    assert memory["agents"]["Flows"]["tested"] == 1
    assert memory["generations"][0]["stable_pass"] == 0
    assert memory["generations"][1]["median_t"] is None
    assert memory["generations"][0]["median_factor_t"] == .047
    assert "z" not in memory["metrics"]
    results["a"]["holdout"] = {"t":999.}
    assert build_memory(entries,results) == memory
    assert json.loads(json.dumps(memory, allow_nan=False)) == memory


def test_memory_empty_and_duplicate_guard():
    assert build_memory([], {})["completed"] == 0
    with pytest.raises(ValueError, match="Duplicate trial"):
        build_memory([{"id":"a"},{"id":"a"}], {})

