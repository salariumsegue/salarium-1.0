"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { CORE_CONTROL, computeStats, pct, runStrategy, signedPct, type PanelData, type StrategySettings, type Stats } from "@/lib/visitor-tools";

const REBALANCE_OPTIONS = [
  { sessions: 5, label: "Weekly" },
  { sessions: 10, label: "2 weeks" },
  { sessions: 20, label: "Monthly" },
];

export default function StrategyBuilder({ publishedCagr, publishedDrawdown }: { publishedCagr: number; publishedDrawdown: number }) {
  const [panel, setPanel] = useState<PanelData | null>(null);
  const [error, setError] = useState(false);
  const [holdings, setHoldings] = useState(10);
  const [every, setEvery] = useState(10);
  const [exposure, setExposure] = useState(0.75);
  const tried = useRef(new Set<string>());
  const [triedCount, setTriedCount] = useState(1);

  useEffect(() => {
    fetch("/data/visitor/panel.json")
      .then((r) => r.json())
      .then(setPanel)
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    tried.current.add(`${holdings}|${every}|${exposure}`);
    setTriedCount(tried.current.size);
  }, [holdings, every, exposure]);

  const settings: StrategySettings = { holdings, every, exposure, buffer: holdings + 5, costBps: 10 };
  const result = useMemo(() => (panel ? runStrategy(panel, settings) : null), [panel, holdings, every, exposure]); // eslint-disable-line react-hooks/exhaustive-deps
  const control = useMemo(() => (panel ? runStrategy(panel, CORE_CONTROL) : null), [panel]);
  const spy = useMemo(() => {
    if (!panel) return null;
    const returns = panel.spy.map((bp) => bp / 10000);
    const nav = [1];
    for (const r of returns) nav.push(nav[nav.length - 1] * (1 + r));
    const frozenStart = panel.segment.indexOf("f");
    return { nav, stats: computeStats(returns, panel.step_sessions), frozen: frozenStart >= 0 ? computeStats(returns.slice(frozenStart), panel.step_sessions) : null };
  }, [panel]);

  if (error) return <p className="vt-status vt-loss" role="alert">The ranking panel did not load. Refresh to try again.</p>;

  const isControl = holdings === 10 && every === 10 && exposure === 0.75;

  return (
    <div className="vt-panel">
      <div className="vt-controls">
        <div className="vt-control">
          <label className="vt-label" htmlFor="holdings">Holdings</label>
          <output htmlFor="holdings">{holdings} stocks</output>
          <input id="holdings" type="range" min={3} max={50} step={1} value={holdings} onChange={(e) => setHoldings(Number(e.target.value))} />
          <p>Equal weights from the top of the ranking. A holding is kept while it stays within the top {holdings + 5}.</p>
        </div>
        <div className="vt-control">
          <span className="vt-label" id="every-label">Rebalance</span>
          <output>Every {every} sessions</output>
          <div className="vt-segment" role="group" aria-labelledby="every-label">
            {REBALANCE_OPTIONS.map((option) => (
              <button key={option.sessions} type="button" aria-pressed={every === option.sessions} onClick={() => setEvery(option.sessions)}>{option.label}</button>
            ))}
          </div>
          <p>More frequent trades can increase turnover and costs.</p>
        </div>
        <div className="vt-control">
          <label className="vt-label" htmlFor="exposure">Exposure</label>
          <output htmlFor="exposure">{Math.round(exposure * 100)}% invested</output>
          <input id="exposure" type="range" min={0.25} max={1.5} step={0.05} value={exposure} onChange={(e) => setExposure(Number(e.target.value))} />
          <p>Exposure above 100% uses leverage. Uninvested capital stays in cash.</p>
        </div>
      </div>
      <div className="vt-chips">
        <button type="button" className="vt-chip" aria-pressed={isControl} onClick={() => { setHoldings(10); setEvery(10); setExposure(0.75); }}>Reset to Core&apos;s rules</button>
      </div>

      {!panel || !result || !control || !spy ? (
        <p className="vt-status vt-muted">Loading weekly rankings since 2021…</p>
      ) : (
        <>
          <GrowthChart panel={panel} series={[
            { label: "Your strategy", nav: result.nav, color: "var(--gain)" },
            { label: "Core control", nav: control.nav, color: "var(--ink)" },
            { label: "SPY", nav: spy.nav, color: "var(--ink-3)" },
          ]} />
          <div className="vt-table-wrap">
            <table className="vt-table">
              <thead>
                <tr>
                  <th scope="col">{panel.dates[0].slice(0, 4)} to {panel.dates.at(-1)?.slice(0, 4)}</th>
                  <th scope="col" className="n">Per year</th>
                  <th scope="col" className="n">Volatility</th>
                  <th scope="col" className="n">Sharpe</th>
                  <th scope="col" className="n">Max drawdown</th>
                  <th scope="col" className="n">Since training ended</th>
                </tr>
              </thead>
              <tbody>
                <StatsRow label="Your strategy" stats={result.stats} frozen={result.frozen} highlight />
                <StatsRow label="Core control (same data)" stats={control.stats} frozen={control.frozen} />
                <StatsRow label="SPY" stats={spy.stats} frozen={spy.frozen} />
                <tr>
                  <th scope="row" className="vt-muted">Core as published</th>
                  <td className="n vt-muted">{pct(publishedCagr)}</td>
                  <td className="n vt-muted">—</td>
                  <td className="n vt-muted">—</td>
                  <td className="n vt-muted">{pct(publishedDrawdown)}</td>
                  <td className="n vt-muted">—</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="hp-note" style={{ marginTop: "0.75rem" }}>
            Average turnover per rebalance: {pct(result.turnover, 0)} of the account. &ldquo;Since model froze&rdquo; is total return from {formatDate(panel.frozen_training_end)}, the only stretch the model never saw in training.
            {result.holdingsNow.length > 0 && <> Starting fresh today it would buy: {result.holdingsNow.slice(0, 12).join(", ")}{result.holdingsNow.length > 12 ? ` and ${result.holdingsNow.length - 12} more` : ""}.</>}
          </p>
          <div className="vt-warning" role="status" aria-live="polite">
            <strong>{triedCount} setting{triedCount === 1 ? "" : "s"} tried</strong>
            {verdict(result.stats, control.stats, triedCount)}
          </div>
        </>
      )}
    </div>
  );
}

function verdict(mine: Stats, control: Stats, tries: number) {
  const ahead = mine.sharpe - control.sharpe;
  const base =
    mine === control || (mine.cagr === control.cagr && mine.maxDrawdown === control.maxDrawdown)
      ? "These are Core's rules, so the two lines match. Move a slider to try your own."
      : Math.abs(ahead) < 0.05
      ? "Your settings perform about the same as the control on a risk-adjusted basis."
      : ahead > 0
        ? `Your settings beat the control's Sharpe ratio by ${ahead.toFixed(2)} on this history.`
        : `Your settings trail the control's Sharpe ratio by ${Math.abs(ahead).toFixed(2)} on this history.`;
  // Rough guide: the best of N tries on noise is inflated by about sqrt(2 ln N) standard errors.
  const years = Math.max(1, mine.years);
  const inflation = tries > 1 ? Math.sqrt(2 * Math.log(tries)) / Math.sqrt(years) : 0;
  const tail =
    tries > 1
      ? ` After ${tries} tries, luck alone would lift the best Sharpe you have seen by roughly ${inflation.toFixed(2)}. A lead smaller than that is not evidence of anything.`
      : " Each new setting you try makes the best result you see less trustworthy.";
  return base + tail;
}

function StatsRow({ label, stats, frozen, highlight = false }: { label: string; stats: Stats; frozen: Stats | null; highlight?: boolean }) {
  return (
    <tr>
      <th scope="row" className={highlight ? "vt-gain" : undefined}>{label}</th>
      <td className="n">{pct(stats.cagr)}</td>
      <td className="n">{pct(stats.vol)}</td>
      <td className="n">{stats.sharpe.toFixed(2)}</td>
      <td className="n vt-loss">{pct(stats.maxDrawdown)}</td>
      <td className={`n ${frozen && frozen.total >= 0 ? "vt-gain" : "vt-loss"}`}>{frozen ? signedPct(frozen.total) : "n/a"}</td>
    </tr>
  );
}

const formatDate = (value: string) =>
  new Date(`${value}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

function GrowthChart({ panel, series }: { panel: PanelData; series: { label: string; nav: number[]; color: string }[] }) {
  const W = 960;
  const H = 320;
  const L = 52;
  const R = 12;
  const T = 14;
  const B = 28;
  const n = series[0].nav.length;
  const values = series.flatMap((s) => s.nav).filter((v) => v > 0);
  const lo = Math.log(Math.min(...values) * 0.95);
  const hi = Math.log(Math.max(...values) * 1.05);
  const x = (i: number) => L + (i / Math.max(1, n - 1)) * (W - L - R);
  const y = (v: number) => T + (1 - (Math.log(Math.max(v, 1e-6)) - lo) / (hi - lo)) * (H - T - B);
  const ticks = [0.5, 1, 2, 4, 8, 16, 32].filter((v) => Math.log(v) >= lo && Math.log(v) <= hi);
  const boundary = panel.segment.indexOf("f");
  const years = panel.dates.map((d, i) => [d.slice(0, 4), i] as const).filter(([year], i, all) => i === 0 || year !== all[i - 1][0]);
  return (
    <>
      <div className="vt-chart-scroll">
      <svg className="vt-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Growth of one dollar for your strategy, the Core control and SPY, log scale">
        {boundary > 0 && <rect x={x(boundary)} y={T} width={W - R - x(boundary)} height={H - T - B} fill="rgba(66,217,139,0.05)" />}
        {ticks.map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="var(--rule)" />
            <text x={L - 8} y={y(v) + 4} textAnchor="end">${v}</text>
          </g>
        ))}
        {years.map(([year, i]) => (i > 0 ? <text key={year} x={x(i)} y={H - 8} textAnchor="middle">{year}</text> : null))}
        {[...series].reverse().map((s) => (
          <polyline key={s.label} fill="none" stroke={s.color} strokeWidth={s.label === "Your strategy" ? 2 : 1.4} points={s.nav.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} />
        ))}
      </svg>
      </div>
      <div className="vt-legend">
        {series.map((s) => <span key={s.label} style={{ ["--c" as string]: s.color }}>{s.label} ${s.nav.at(-1)?.toFixed(2)}</span>)}
        {boundary > 0 && <span style={{ ["--c" as string]: "rgba(66,217,139,0.4)" }}>Shaded: frozen model, never trained on</span>}
      </div>
    </>
  );
}
