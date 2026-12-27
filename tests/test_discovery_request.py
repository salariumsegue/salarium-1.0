from types import SimpleNamespace
import pytest
from lab.discovery import run


def test_rehearsal_batch_must_match_before_registration():
    ledger = SimpleNamespace(registry=[{"id": "old"}], results={"old": {}}, openings=[])
    request = dict(generation=7, prior_trials=1, ids=["a", "b"])
    run.check_request(request, ledger, 7, ["b", "a"])
    for generation, ids in [(7, []), (7, ["a", "new"]), (8, ["a", "b"]), (7, ["b", "b"])]:
        with pytest.raises(ValueError):
            run.check_request(request, ledger, generation, ids)


def test_requested_round_cannot_open_holdout_even_for_survivor(tmp_path, monkeypatch):
    ledger = run.Ledger(tmp_path)
    monkeypatch.setattr(run.adversary, "attack", lambda *a, **k: dict(t=5, failed=[], survived=True))
    monkeypatch.setattr(run.adversary, "holdout", lambda *a: pytest.fail("sealed"))
    h = dict(id="x", name="test", generation=7, spec={"kind": "single"})
    ledger.register([h])
    run.evaluate([h], ledger, {}, {}, {}, {}, tmp_path, sealed=True)
    assert ledger.results["x"]["survived"] and not ledger.holdout_path.exists()
