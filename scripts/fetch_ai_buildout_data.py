"""Fetch point-in-time SEC SIC history and Yahoo prices for the AI Compute Build-out study.

Resumable: every SEC response is cached under ``data/ai_buildout/cache``.
Writes ``data/ai_buildout/sic_history.csv`` (tracked) and
``data/ai_buildout/prices.csv.gz`` (untracked).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_sources.yahoo_market_data import drop_unusable_yahoo_rows, reshape_yahoo_download
from src.research.ai_buildout import sic_bucket_map

DEFAULT_USER_AGENT = "Salarium-1.0 research project ngillen@iu.edu"
QUALIFYING_FORMS = {"10-K", "10-Q", "20-F", "40-F", "6-K", "10-K/A", "10-Q/A", "20-F/A"}
SIC_PATTERN = re.compile(r"STANDARD INDUSTRIAL CLASSIFICATION:\s*[^\[\n]*\[(\d{4})\]")
SGML_SIC_PATTERN = re.compile(r"<ASSIGNED-SIC>\s*(\d{4})")


class SecClient:
    def __init__(self, cache: Path, user_agent: str, pause: float = 0.12, strict: bool = False) -> None:
        self.strict = strict
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
        self.pause = pause

    def get(self, url: str, key: str) -> str | None:
        path = self.cache / key
        if path.exists():
            text = path.read_text()
            return None if text == "__missing__" else text
        for attempt in range(5):
            time.sleep(self.pause)
            try:
                response = self.session.get(url, timeout=30)
            except requests.RequestException:
                time.sleep(2 ** attempt)
                continue
            if response.status_code == 404:
                path.write_text("__missing__")
                return None
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(5 * (attempt + 1))
                continue
            response.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(response.text)
            return response.text
        if not self.strict:
            print(f"  giving up on {url}", flush=True)
            return None
        raise RuntimeError(f"SEC request kept failing: {url}")


def normalize_symbol(value: str) -> str:
    return str(value).strip().upper().replace(".", "-").replace("/", "-")


def filings_since(client: SecClient, cik: int, submissions: dict[str, Any], start: pd.Timestamp) -> pd.DataFrame:
    frames = [pd.DataFrame(submissions["filings"]["recent"])]
    for page in submissions["filings"].get("files", []):
        if pd.Timestamp(page.get("filingTo", "1900-01-01")) < start:
            continue
        text = client.get(f"https://data.sec.gov/submissions/{page['name']}", f"submissions/{page['name']}")
        if text:
            frames.append(pd.DataFrame(json.loads(text)))
    frame = pd.concat(frames, ignore_index=True)
    frame = frame.loc[frame["form"].isin(QUALIFYING_FORMS)].copy()
    frame["filingDate"] = pd.to_datetime(frame["filingDate"])
    return frame.loc[frame["filingDate"] >= start - pd.DateOffset(months=6)].sort_values("filingDate")


def sample_half_years(filings: pd.DataFrame) -> pd.DataFrame:
    half = filings["filingDate"].dt.year * 2 + (filings["filingDate"].dt.month > 6).astype(int)
    return filings.assign(half=half).groupby("half", sort=True).head(1)


def header_sic(client: SecClient, cik: int, accession: str) -> int | None:
    compact = accession.replace("-", "")
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{compact}"
    text = client.get(f"{base}/{accession}-index-headers.html", f"headers/{cik}/{accession}.html")
    match = SIC_PATTERN.search(text) if text else None
    if match:
        return int(match.group(1))
    text = client.get(f"{base}/{accession}.hdr.sgml", f"headers/{cik}/{accession}.hdr.sgml")
    match = SGML_SIC_PATTERN.search(text) if text else None
    return int(match.group(1)) if match else None


def build_sic_history(config: dict[str, Any], client: SecClient) -> pd.DataFrame:
    universe = config["universe"]
    start = pd.Timestamp(config["window"]["price_history_start"])
    bucket_by_sic = sic_bucket_map(universe["buckets"])
    candidates = pd.read_csv(ROOT / universe["candidate_source"])
    candidates["symbol"] = candidates["yahoo_symbol"].fillna(candidates["ticker"]).map(normalize_symbol)
    model_universe = ROOT / "data/ai_buildout/model_universe_tickers.txt"
    if universe.get("requires_model_universe_membership") and model_universe.exists():
        # Only tickers the Salarium broad model ever scored can be eligible, so
        # there is no need to classify the rest.
        scored = {normalize_symbol(line) for line in model_universe.read_text().split() if line.strip()}
        candidates = candidates.loc[candidates["symbol"].isin(scored)]
        print(f"Restricted to {len(candidates)} candidates in the model universe", flush=True)

    mapping_text = client.get("https://www.sec.gov/files/company_tickers.json", "company_tickers.json")
    mapping = {normalize_symbol(v["ticker"]): int(v["cik_str"]) for v in json.loads(mapping_text or "{}").values()}
    candidates["cik"] = candidates["symbol"].map(mapping)
    unmapped = int(candidates["cik"].isna().sum())
    print(f"Candidates: {len(candidates)}; without a current SEC CIK: {unmapped}")
    candidates = candidates.dropna(subset=["cik"])

    rows: list[dict[str, Any]] = []
    for count, (cik, group) in enumerate(candidates.groupby("cik"), start=1):
        cik = int(cik)
        text = client.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", f"submissions/CIK{cik:010d}.json")
        if count % 250 == 0:
            print(f"  submissions {count}/{candidates['cik'].nunique()}", flush=True)
        if not text:
            continue
        submissions = json.loads(text)
        try:
            current_sic = int(submissions.get("sic") or 0)
        except ValueError:
            current_sic = 0
        if current_sic not in bucket_by_sic:
            continue
        sampled = sample_half_years(filings_since(client, cik, submissions, start))
        if count % 25 == 0:
            print(f"  classifying {count}: CIK {cik}, {len(sampled)} sampled filings, {len(rows)} rows so far", flush=True)
        for _, filing in sampled.iterrows():
            sic = header_sic(client, cik, str(filing["accessionNumber"]))
            for symbol in group["symbol"]:
                rows.append(
                    {
                        "ticker": symbol,
                        "cik": cik,
                        "filing_date": filing["filingDate"].date().isoformat(),
                        "form": filing["form"],
                        "accession": filing["accessionNumber"],
                        "sic": sic,
                        "current_sic": current_sic,
                    }
                )
    return pd.DataFrame(rows).sort_values(["ticker", "filing_date"]).reset_index(drop=True)


def download_prices(tickers: list[str], start: str, end: str, batch_size: int = 50) -> pd.DataFrame:
    import yfinance as yf

    frames: list[pd.DataFrame] = []
    for index in range(0, len(tickers), batch_size):
        batch = tickers[index : index + batch_size]
        for attempt in range(3):
            try:
                raw = yf.download(
                    tickers=batch, start=start, end=end, auto_adjust=False, actions=False,
                    progress=False, threads=True, group_by="column",
                )
                if os.environ.get("EXPECTED_CLOSE") and pd.Timestamp(end) == pd.Timestamp(os.environ["EXPECTED_CLOSE"]) + pd.Timedelta(days=1):
                    from src.data_sources.paper_close import confirm_closes
                    raw = confirm_closes(raw, pd.Timestamp(os.environ["EXPECTED_CLOSE"]))
                normalized = reshape_yahoo_download(raw=raw, requested_tickers=tuple(batch))
                frames.append(drop_unusable_yahoo_rows(normalized))
                break
            except Exception as exc:  # noqa: BLE001 - retry and report
                print(f"  Yahoo batch {index} attempt {attempt + 1} failed: {exc}", flush=True)
                time.sleep(3)
        print(f"  prices {min(index + batch_size, len(tickers))}/{len(tickers)}", flush=True)
    if not frames:
        raise RuntimeError("Yahoo returned no data")
    return pd.concat(frames, ignore_index=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/ai_buildout_research.json")
    parser.add_argument("--output-directory", default="data/ai_buildout")
    parser.add_argument("--skip-prices", action="store_true")
    args = parser.parse_args()

    config = json.loads((ROOT / args.config).read_text())
    output = ROOT / args.output_directory
    output.mkdir(parents=True, exist_ok=True)
    client = SecClient(output / "cache", os.environ.get("SEC_USER_AGENT", "").strip() or DEFAULT_USER_AGENT)

    history = build_sic_history(config, client)
    history.to_csv(output / "sic_history.csv", index=False)
    print(f"SIC history: {len(history)} filings, {history['ticker'].nunique()} tickers")

    if not args.skip_prices:
        extra = list(config["comparators"]["benchmarks"]) + [config["portfolio"]["cash_proxy"]]
        tickers = sorted(set(history["ticker"]) | set(extra))
        end = (pd.Timestamp.today().normalize() + pd.Timedelta(days=1)).date().isoformat()
        prices = download_prices(tickers, config["window"]["price_history_start"], end)
        prices.to_csv(output / "prices.csv.gz", index=False)
        print(f"Prices: {len(prices)} rows, {prices['ticker'].nunique()} tickers, last {prices['date'].max()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
