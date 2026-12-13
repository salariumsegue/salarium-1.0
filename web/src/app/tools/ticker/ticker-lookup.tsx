"use client";

import { useEffect, useMemo, useState } from "react";

import { pct, signedPct, type HistoryRow, type LatestData, type TickerData, type TickerIndex } from "@/lib/visitor-tools";

const FORMAT: Record<string, (v: number) => string> = {
  rsi_14d: (v) => v.toFixed(1),
  volatility_20d: (v) => `${(v * 100).toFixed(2)}%/day`,
};
const formatFeature = (key: string, value: number | null) =>
  value == null ? "n/a" : (FORMAT[key] ?? ((v: number) => signedPct(v, 2)))(value);

const date = (value: string) =>
  new Date(`${value}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

function readTickerFromUrl(): string | null {
  if (typeof window === "undefined") return null;
  const value = new URLSearchParams(window.location.search).get("t");
  return value ? value.toUpperCase().slice(0, 10) : null;
}

export default function TickerLookup() {
  const [index, setIndex] = useState<TickerIndex | null>(null);
  const [latest, setLatest] = useState<LatestData | null>(null);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<TickerData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetch("/data/visitor/tickers.json").then((r) => r.json()), fetch("/data/visitor/latest.json").then((r) => r.json())])
      .then(([i, l]) => {
        setIndex(i);
        setLatest(l);
        const initial = readTickerFromUrl();
        if (initial && (i as TickerIndex).tickers.some(([t]) => t === initial)) setSelected(initial);
      })
      .catch(() => setError("The ranking data did not load. Refresh to try again."));
  }, []);

  useEffect(() => {
    if (!selected || !index) return;
    const entry = index.tickers.find(([t]) => t === selected);
    if (!entry) return;
    let cancelled = false;
    fetch(`/data/visitor/tickers/${entry[2]}`)
      .then((r) => r.json())
      .then((d: TickerData) => !cancelled && setDetail(d))
      .catch(() => !cancelled && setError("That stock's history did not load."));
    const url = new URL(window.location.href);
    url.searchParams.set("t", selected);
    window.history.replaceState(null, "", url);
    return () => {
      cancelled = true;
    };
  }, [selected, index]);

  const matches = useMemo(() => {
    if (!index || !query.trim()) return [];
    const q = query.trim().toUpperCase();
    const exact = index.tickers.filter(([t]) => t.startsWith(q));
    const byName = index.tickers.filter(([t, n]) => !t.startsWith(q) && n.toUpperCase().includes(q));
    return [...exact, ...byName].slice(0, 8);
  }, [index, query]);

  const choose = (ticker: string) => {
    setSelected(ticker);
    setQuery("");
    setError(null);
  };

  const row = latest?.rows.find((r) => r.t === selected) ?? null;

  return (
    <div className="vt-panel">
      <label className="vt-label" htmlFor="ticker-search">Stock symbol or company name</label>
      <input
        id="ticker-search"
        className="vt-input"
        value={query}
        placeholder={index ? "e.g. NVDA" : "Loading the Liquid-500"}
        autoComplete="off"
        spellCheck={false}
        disabled={!index}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && matches[0]) choose(matches[0][0]);
        }}
        aria-controls="ticker-suggestions"
      />
      {matches.length > 0 && (
        <ul id="ticker-suggestions" className="vt-suggest">
          {matches.map(([t, n]) => (
            <li key={t}>
              <button type="button" onClick={() => choose(t)}><b>{t}</b><span>{n}</span></button>
            </li>
          ))}
        </ul>
      )}
      {query.trim() && index && matches.length === 0 && (
        <p className="vt-status vt-muted">No match in the Liquid-500. The model only covers these 500 stocks.</p>
      )}
      {!selected && latest && (
        <div className="vt-chips" aria-label="Today's top ranked stocks">
          <span className="vt-label" style={{ width: "100%" }}>Top 5 today</span>
          {latest.rows.slice(0, 5).map((r) => (
            <button key={r.t} type="button" className="vt-chip" onClick={() => choose(r.t)}>{r.t}</button>
          ))}
        </div>
      )}
      {error && <p className="vt-status vt-loss" role="alert">{error}</p>}
      {selected && latest && row && <Snapshot latest={latest} row={row} />}
      {selected && latest && !row && <p className="vt-status">{selected} was not scored on the last close, usually because a price was missing.</p>}
      {detail && detail.ticker === selected && <History detail={detail} />}
    </div>
  );
}

function Snapshot({ latest, row }: { latest: LatestData; row: LatestData["rows"][number] }) {
  const percentile = 1 - (row.r - 1) / Math.max(1, latest.count - 1);
  const featurePercentiles = latest.features.map((_, i) => {
    const value = row.f[i];
    if (value == null) return null;
    const values = latest.rows.map((r) => r.f[i]).filter((v): v is number => v != null);
    return values.filter((v) => v < value).length / Math.max(1, values.length - 1);
  });
  const maxImportance = Math.max(...latest.features.map((f) => f.importance ?? 0), 0.0001);
  const verdict = row.r <= 10 ? "Inside the model's top 10" : row.r <= 50 ? "Top 10% of the universe" : row.r > latest.count - 50 ? "Bottom 10% of the universe" : percentile >= 0.5 ? "Upper half" : "Lower half";

  return (
    <section aria-labelledby="snapshot-title" style={{ marginTop: "2rem" }}>
      <h2 id="snapshot-title">{row.t} <span className="vt-muted" style={{ fontFamily: "var(--sans)", textTransform: "none", letterSpacing: 0, fontSize: "1rem", fontWeight: 400 }}>{row.n}</span></h2>
      <dl className="vt-readout">
        <div><dt>Rank today</dt><dd>{row.r}<small>of {latest.count} · {verdict}</small></dd></div>
        <div><dt>Percentile</dt><dd>{Math.round(percentile * 100)}<small>100 = model&apos;s favourite</small></dd></div>
        <div><dt>Model score</dt><dd className={row.s != null && row.s >= 0 ? "vt-gain" : "vt-loss"}>{signedPct(row.s, 2)}<small>Predicted 20-day return, used to rank</small></dd></div>
        <div><dt>Close</dt><dd>{row.c == null ? "n/a" : `$${row.c.toFixed(2)}`}<small>{date(latest.date)}</small></dd></div>
      </dl>
      <p className="hp-note" style={{ marginTop: "0.75rem" }}>
        The score is the model&apos;s estimate of the next 20 trading days&apos; return. Only the order matters: Core buys from the top of the list. The scores are small and noisy, and a high rank is not a prediction that the stock will rise.
      </p>

      <h3 style={{ marginTop: "2rem" }}>The signals behind the rank</h3>
      <p className="vt-muted" style={{ marginTop: "0.4rem" }}>All eleven inputs are built from prices and volume only. Weight is how much the frozen model leans on each input overall.</p>
      <div className="vt-table-wrap">
        <table className="vt-table">
          <thead>
            <tr><th scope="col">Signal</th><th scope="col" className="n">{row.t}</th><th scope="col" className="n">Universe median</th><th scope="col" className="n">Percentile</th><th scope="col">Model weight</th></tr>
          </thead>
          <tbody>
            {latest.features
              .map((feature, i) => ({ feature, i }))
              .sort((a, b) => (b.feature.importance ?? 0) - (a.feature.importance ?? 0))
              .map(({ feature, i }) => (
                <tr key={feature.key}>
                  <th scope="row">{feature.label}</th>
                  <td className="n">{formatFeature(feature.key, row.f[i])}</td>
                  <td className="n vt-muted">{formatFeature(feature.key, feature.median)}</td>
                  <td className="n">{featurePercentiles[i] == null ? "n/a" : Math.round((featurePercentiles[i] as number) * 100)}</td>
                  <td><div className="vt-bar" title={pct(feature.importance)}><i style={{ width: `${((feature.importance ?? 0) / maxImportance) * 100}%` }} /></div></td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function History({ detail }: { detail: TickerData }) {
  const settled = detail.history.filter((h) => h[3] != null && h[4] != null);
  const buckets = [
    { label: "Top 10%", test: (p: number) => p >= 0.9 },
    { label: "Next 20%", test: (p: number) => p >= 0.7 && p < 0.9 },
    { label: "Middle 40%", test: (p: number) => p >= 0.3 && p < 0.7 },
    { label: "Bottom 30%", test: (p: number) => p < 0.3 },
  ].map((bucket) => {
    const rows = settled.filter((h) => bucket.test(1 - (h[1] - 1) / Math.max(1, h[2] - 1)));
    const excess = rows.map((h) => (h[3] as number) - (h[4] as number));
    return {
      ...bucket,
      count: rows.length,
      realized: rows.length ? rows.reduce((a, h) => a + (h[3] as number), 0) / rows.length : null,
      excess: excess.length ? excess.reduce((a, b) => a + b, 0) / excess.length : null,
      beat: excess.length ? excess.filter((x) => x > 0).length / excess.length : null,
    };
  });
  const frozen = detail.history.filter((h) => h[5] === "f");
  const lastFrozen = [...frozen].reverse().slice(0, 12);

  return (
    <section aria-labelledby="history-title" style={{ marginTop: "2.5rem" }}>
      <h3 id="history-title">Past forecasts for {detail.ticker} and what happened</h3>
      <p className="vt-muted" style={{ marginTop: "0.4rem" }}>
        One dot per week. Height is the model&apos;s rank (top of the chart is rank 1). Green means the stock beat the universe median over the next 20 trading days; red means it lagged; grey is still pending.
      </p>
      <RankChart history={detail.history} />
      <div className="vt-legend">
        <span style={{ ["--c" as string]: "var(--gain)" }}>Beat median</span>
        <span style={{ ["--c" as string]: "var(--loss)" }}>Lagged median</span>
        <span style={{ ["--c" as string]: "var(--ink-3)" }}>Pending</span>
        <span style={{ ["--c" as string]: "var(--rule-strong)" }}>Right of the line: frozen model</span>
      </div>

      <h3 style={{ marginTop: "2rem" }}>Did the rank mean anything for this stock?</h3>
      <div className="vt-table-wrap">
        <table className="vt-table">
          <thead>
            <tr><th scope="col">When ranked in the</th><th scope="col" className="n">Weeks</th><th scope="col" className="n">Avg next 20 days</th><th scope="col" className="n">Vs universe median</th><th scope="col" className="n">Beat median</th></tr>
          </thead>
          <tbody>
            {buckets.map((b) => (
              <tr key={b.label}>
                <th scope="row">{b.label}</th>
                <td className="n">{b.count}</td>
                <td className="n">{signedPct(b.realized)}</td>
                <td className={`n ${b.excess == null ? "" : b.excess >= 0 ? "vt-gain" : "vt-loss"}`}>{signedPct(b.excess)}</td>
                <td className="n">{b.beat == null ? "n/a" : pct(b.beat, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hp-note" style={{ marginTop: "0.75rem" }}>
        If the model works, the top rows should beat the median more often than the bottom rows. Weekly forecasts overlap (each looks 4 weeks ahead), so {settled.length} settled forecasts hold far fewer independent observations.
      </p>

      {lastFrozen.length > 0 && (
        <>
          <h3 style={{ marginTop: "2rem" }}>Latest forecasts from the frozen model</h3>
          <div className="vt-table-wrap">
            <table className="vt-table">
              <thead>
                <tr><th scope="col">Forecast close</th><th scope="col" className="n">Rank</th><th scope="col" className="n">Next 20 days</th><th scope="col" className="n">Universe median</th><th scope="col">Outcome</th></tr>
              </thead>
              <tbody>
                {lastFrozen.map((h) => {
                  const excess = h[3] != null && h[4] != null ? h[3] - h[4] : null;
                  return (
                    <tr key={h[0]}>
                      <th scope="row">{date(h[0])}</th>
                      <td className="n">{h[1]} / {h[2]}</td>
                      <td className="n">{signedPct(h[3])}</td>
                      <td className="n vt-muted">{signedPct(h[4])}</td>
                      <td className={excess == null ? "vt-muted" : excess >= 0 ? "vt-gain" : "vt-loss"}>
                        {excess == null ? "Pending" : `${excess >= 0 ? "Beat" : "Lagged"} by ${pct(Math.abs(excess))}`}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

function RankChart({ history }: { history: HistoryRow[] }) {
  const W = 960;
  const H = 260;
  const L = 44;
  const R = 12;
  const T = 12;
  const B = 28;
  if (!history.length) return null;
  const times = history.map((h) => Date.parse(`${h[0]}T00:00:00Z`));
  const t0 = times[0];
  const t1 = times[times.length - 1];
  const x = (t: number) => L + ((t - t0) / Math.max(1, t1 - t0)) * (W - L - R);
  const y = (p: number) => T + (1 - p) * (H - T - B);
  const boundary = history.findIndex((h) => h[5] === "f");
  const years = Array.from(new Set(history.map((h) => h[0].slice(0, 4))));
  return (
    <div className="vt-chart-scroll">
    <svg className="vt-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Weekly model rank over time, coloured by outcome">
      {[0, 0.5, 1].map((p) => (
        <g key={p}>
          <line x1={L} x2={W - R} y1={y(p)} y2={y(p)} stroke="var(--rule)" />
          <text x={L - 8} y={y(p) + 4} textAnchor="end">{p === 1 ? "1st" : p === 0.5 ? "mid" : "last"}</text>
        </g>
      ))}
      {years.map((year) => {
        const t = Date.parse(`${year}-01-01T00:00:00Z`);
        if (t < t0) return null;
        return <text key={year} x={x(t)} y={H - 8} textAnchor="middle">{year}</text>;
      })}
      {boundary > 0 && <line x1={x(times[boundary])} x2={x(times[boundary])} y1={T} y2={H - B} stroke="var(--rule-strong)" strokeDasharray="4 4" />}
      {history.map((h, i) => {
        const p = 1 - (h[1] - 1) / Math.max(1, h[2] - 1);
        const color = h[3] == null || h[4] == null ? "var(--ink-3)" : h[3] >= h[4] ? "var(--gain)" : "var(--loss)";
        return <circle key={h[0]} cx={x(times[i])} cy={y(p)} r={h[5] === "f" ? 3.2 : 2.4} fill={color} opacity={h[5] === "f" ? 1 : 0.75} />;
      })}
    </svg>
    </div>
  );
}
