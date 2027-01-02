import json
from copy import deepcopy
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from lab import study
from scripts.publish_attribution import build, publish
from scripts.check_forward_record import advance, check


def test_flat_download_and_retry(tmp_path):
    report = build()
    check(Path("."), report["through"])
    if report["through"] == "2026-12-31":
        assert (report["pending"], len(report["history"]), report["independent"]) == (12, 0, 0)
    first = min(report["chain"])
    old = dict(through=first, chain={first: report["chain"][first]}, pending=1)
    dest = tmp_path / "existing.json"
    dest.write_text(json.dumps(old))
    file = tmp_path / "attribution.json"
    with pytest.raises(ValueError, match="Missing"):
        publish(tmp_path, report, dest)
    for key in ("pending", "independent", "history"):
        file.write_text(json.dumps({**report, key: -1}))
        with pytest.raises(ValueError, match="differs"):
            publish(tmp_path, report, dest)
    assert json.loads(dest.read_text()) == old
    file.write_text(json.dumps(old))
    publish(tmp_path, report, dest)
    assert json.loads(dest.read_text()) == report
    stamp = dest.stat().st_mtime_ns
    file.write_text(json.dumps(report))
    publish(tmp_path, report, dest)
    assert dest.stat().st_mtime_ns == stamp
    altered = deepcopy(report)
    altered["chain"][first]["prediction"] = "changed"
    file.write_text(json.dumps(altered))
    with pytest.raises(ValueError):
        publish(tmp_path, report, dest)
    dest.write_text(json.dumps(altered))
    file.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="Prior evidence"):
        publish(tmp_path, report, dest)
    workflow = Path(".github/workflows/attribution.yml").read_text()
    assert "path: ${{ runner.temp }}/audit" in workflow
    assert 'python -m scripts.publish_attribution "$RUNNER_TEMP/audit"' in workflow


def test_first_settlement_boundary(tmp_path):
    # Synthetic prices only, no mutation of any dated records.
    day = "2026-12-11"
    dates = pd.to_datetime([advance(day, i) for i in range(22)])
    rng = np.random.default_rng(333)
    names = [f"T{i}" for i in range(333)]

    def panel(cols):
        return pd.DataFrame(rng.normal(size=(333, len(cols))), index=names, columns=cols).to_dict("index")

    pred = dict(as_of=day, recorded_at="2026-12-14T08:59:59-05:00",
                panel=panel([*study.EXPERTS, "machine", "equal", "adaptive", "core"]))
    signal = dict(features=panel(study.CONTROLS))
    prices = pd.DataFrame(rng.uniform(90, 110, (22, 333)), index=dates, columns=names)
    assert study.settle(pred, prices.iloc[:-1]) is None
    prices.iloc[-1, 317:] = np.nan
    row = study.settle(pred, prices)
    assert (row["entry"], row["end"]) == ("2026-12-14", "2027-01-13")
    assert len(row["returns"]) == 317
    row["loss"], _ = study.measure(pred, signal, row["returns"])
    assert study.allocation([row], row["end"])[1] == 0
    assert study.allocation([row], "2027-01-14")[1] == 1
    study.save(tmp_path / "result.json", row)
    with pytest.raises(ValueError, match="already exists"):
        study.save(tmp_path / "result.json", row)
    row["returns"].pop(names[0])
    with pytest.raises(ValueError, match="95%"):
        study.measure(pred, signal, row["returns"])
    pred["recorded_at"] = "2026-12-14T09:00:00-05:00"
    with pytest.raises(ValueError, match="before entry"):
        study.settle(pred, prices)
