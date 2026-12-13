"""Automatic experimental paper accounts for ideas that pass every gate.

Approved by the project owner on 2026-12-13: an idea that survives every
discovery attack and then passes the sealed holdout is added as a NEW paper
account. It never replaces or changes Core, the four governed accounts or the
AI account, and it never places real orders. Each account is equal weight in
the top 20 current S&P 500 members by its signal, rebalanced monthly at the
next close with 10 bps per dollar traded, starting from $100,000.

Files: discovery_accounts/registry.json and discovery_accounts/<id>.json.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path("discovery_accounts")
PUBLIC = Path("web/public/data/discovery_accounts.json")
SITE_REGISTRY = Path("web/public/data/paper_account_registry.json")
RULES = dict(positions=20, rebalance="monthly, next close", cost_bps=10, starting_capital=100000,
             universe="S&P 500 members on the signal date", paper_only=True)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _save(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    tmp.replace(path)


def promote(hypotheses: list[dict], root: Path = ROOT) -> list[dict]:
    """Register every shadow candidate that has no account yet. Returns the new ones."""
    registry = _load(root / "registry.json", {})
    added = []
    for h in hypotheses:
        if h["status"] != "shadow candidate" or h["id"] in registry:
            continue
        config = dict(hypothesis=h["id"], name=h["name"], spec=h["spec"], rules=RULES,
                      holdout=h.get("holdout"), created=_now())
        config["config_hash"] = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        registry[h["id"]] = config
        _save(root / f"{h['id']}.json", dict(cash=float(RULES["starting_capital"]), positions={},
                                             pending=None, last_month=None, history=[]))
        added.append(config)
    if added:
        _save(root / "registry.json", registry)
    return added


def key(hid: str) -> str:
    return f"discovery_{hid}"


def list_on_site(added: list[dict], site: Path = SITE_REGISTRY) -> None:
    """Append one site-registry entry per new account; existing entries are never changed."""
    if not added or not site.exists():
        return
    reg = json.loads(site.read_text())
    have = {a["key"] for a in reg["accounts"]}
    for cfg in added:
        k = key(cfg["hypothesis"])
        if k in have:
            continue
        reg["accounts"].append(dict(
            key=k, name=cfg["name"], group="discovery", source="discovery_accounts.json",
            href="/portfolios#discovery",
            role="Top 20 S&P 500 members by this idea's signal, equal weight, rebalanced monthly.",
            note=f"Opened automatically on {cfg['created'][:10]} after passing every attack and the sealed holdout.",
            origin="discovery", hypothesis_id=cfg["hypothesis"]))
    reg["updated"] = _now()[:10]
    site.write_text(json.dumps(reg, indent=2) + "\n")


def plan(root: Path, scores: dict[str, pd.Series], signal_date: pd.Timestamp) -> list[str]:
    """Queue a rebalance for each account whose month has turned. scores: id -> score by ticker."""
    registry = _load(root / "registry.json", {})
    queued = []
    month = signal_date.strftime("%Y-%m")
    for hid in registry:
        state = _load(root / f"{hid}.json", None)
        s = scores.get(hid)
        if state is None or s is None or state["last_month"] == month:
            continue
        top = s.dropna().sort_values(ascending=False).head(RULES["positions"])
        if len(top) < RULES["positions"]:
            continue
        state["pending"] = dict(signal_date=str(signal_date.date()), queued=_now(),
                                targets={t: 1 / len(top) for t in top.index})
        state["last_month"] = month
        _save(root / f"{hid}.json", state)
        queued.append(hid)
    return queued


def mark(root: Path, closes: dict[str, float], day: str) -> dict:
    """Execute queued targets at this close, then record the value. Idempotent per day."""
    registry = _load(root / "registry.json", {})
    out = {}
    for hid in registry:
        path = root / f"{hid}.json"
        state = _load(path, None)
        if state is None or (state["history"] and state["history"][-1]["date"] >= day):
            continue
        held = state["positions"]
        if any(t not in closes for t in held):
            out[hid] = "missing price, skipped"
            continue
        nav = state["cash"] + sum(n * closes[t] for t, n in held.items())
        p = state["pending"]
        if p and p["signal_date"] < day:
            targets = {t: w for t, w in p["targets"].items() if t in closes}
            new = {t: w * nav / closes[t] for t, w in targets.items()}
            traded = sum(abs(new.get(t, 0) - held.get(t, 0)) * closes[t] for t in set(new) | set(held))
            cost = traded * RULES["cost_bps"] / 1e4
            scale = (nav - cost) / nav
            state["positions"] = {t: n * scale for t, n in new.items()}
            state["cash"] = nav - cost - sum(n * closes[t] for t, n in state["positions"].items())
            state["pending"] = None
            nav -= cost
        state["history"].append(dict(date=day, nav=round(nav, 2)))
        _save(path, state)
        out[hid] = round(nav, 2)
    return out


def tickers(root: Path = ROOT) -> list[str]:
    names = set()
    for hid in _load(root / "registry.json", {}):
        state = _load(root / f"{hid}.json", {})
        names |= set(state.get("positions", {})) | set((state.get("pending") or {}).get("targets", {}))
    return sorted(names)


def publish(root: Path = ROOT, public: Path = PUBLIC) -> dict:
    registry = _load(root / "registry.json", {})
    accounts = []
    for hid, cfg in registry.items():
        state = _load(root / f"{hid}.json", {})
        hist = state.get("history", [])
        accounts.append(dict(id=hid, key=key(hid), name=cfg["name"], created=cfg["created"], holdout=cfg.get("holdout"),
                             nav=hist[-1]["nav"] if hist else cfg["rules"]["starting_capital"],
                             since=hist[0]["date"] if hist else None, last=hist[-1]["date"] if hist else None,
                             positions=len(state.get("positions", {})), pending=bool(state.get("pending")),
                             history=hist[-260:]))
    data = dict(generated=_now(), rules=RULES, accounts=accounts,
                portfolios=[dict(key=a["key"], name=a["name"]) for a in accounts],
                note="Experimental paper accounts created automatically when an idea passes every gate and the "
                     "holdout. Separate from Core and the four governed accounts. No real orders.")
    _save(public, data)
    return data


def main():
    """Daily mark: fetch closes for held and queued names, execute, publish."""
    import yfinance as yf

    names = tickers()
    if not names:
        publish()
        print("no discovery accounts")
        return
    raw = yf.download([t.replace(".", "-") for t in names], period="7d", auto_adjust=False,
                      progress=False, group_by="column")["Close"]
    raw = raw.dropna(how="all")
    day = str(raw.index[-1].date())
    last = raw.iloc[-1]
    closes = {t: float(last[t.replace(".", "-")]) for t in names
              if t.replace(".", "-") in last and pd.notna(last[t.replace(".", "-")])}
    print(mark(ROOT, closes, day))
    publish()


if __name__ == "__main__":
    main()
