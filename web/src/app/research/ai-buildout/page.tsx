import type { Metadata } from "next";
import fs from "node:fs";
import path from "node:path";
import Link from "next/link";

import { percent } from "@/lib/format";

export const metadata: Metadata = {
  title: "The AI build-out test",
  description:
    "A rules-based test of the AI-infrastructure thesis: a point-in-time universe of chip, memory, networking and power stocks, tested against SMH with frozen gates.",
  alternates: { canonical: "/research/ai-buildout" },
};

type Metrics = {
  start: string;
  end: string;
  annualized_return: number;
  annualized_volatility: number;
  sharpe: number;
  max_drawdown: number;
  worst_month: number;
  maximum_underwater_days: number;
};
type Gate = { gate: string; value: number; threshold: string; passed: boolean };
type Research = {
  title: string;
  verdict: "passed_all_gates" | "failed_gates";
  hypothesis: string;
  thesis_source: string;
  frozen_at_utc: string;
  period: { start: string; end: string };
  labels: Record<string, string>;
  metrics: Record<string, Metrics>;
  holdout: Record<string, Metrics>;
  calendar_year_returns: Record<string, Record<string, number>>;
  core_comparison: { correlation: number; core_sharpe: number; half_mix_sharpe: number; periods: number };
  bootstrap_vs_smh: Record<string, number>;
  gates: Gate[];
  universe: { tickers_with_sic_history: number; average_members: number; average_eligible: number; minimum_eligible: number };
  portfolio: { rebalances: number; average_turnover: number; average_equity_exposure: number; latest_rebalance: string; latest_holdings: string[] };
  buckets: Record<string, number[]>;
  rules: Record<string, number>;
  limitations: string[];
  monthly_value_of_100k: Array<Record<string, number | string>>;
  provenance: { config_sha256: string; git_commit: string };
};

type PaperAccount = {
  status: string;
  signal_date: string | null;
  launch_after?: string;
  portfolio: { observations: Array<{ date: string; nav: number }>; maximum_drawdown?: number };
  benchmark: Array<{ date: string; nav: number }>;
};

function readJson<T>(file: string): T {
  return JSON.parse(fs.readFileSync(path.join(process.cwd(), "public", "data", file), "utf8")) as T;
}

const ROWS = ["ai_buildout", "ai_buildout_full", "ai_buildout_momentum", "ai_universe_equal", "SMH", "QQQ", "SPY"];
const CHART_SERIES = [
  { key: "ai_buildout", className: "aib-line-strategy" },
  { key: "SMH", className: "aib-line-smh" },
  { key: "ai_universe_equal", className: "aib-line-equal" },
  { key: "SPY", className: "aib-line-spy" },
];
const BUCKET_LABELS: Record<string, string> = {
  semiconductors: "Semiconductors",
  semiconductor_equipment: "Chip equipment",
  memory_storage: "Memory and storage",
  servers_hardware: "Servers and hardware",
  networking_optical: "Networking and optical",
  power_electrical: "Power and electrical",
  compute_hosting: "Compute hosting",
};

function GrowthChart({ research }: { research: Research }) {
  const width = 900;
  const height = 320;
  const pad = { top: 16, right: 150, bottom: 28, left: 56 };
  const points = research.monthly_value_of_100k;
  const values = points.flatMap((p) => CHART_SERIES.map((s) => Number(p[s.key])));
  const max = Math.max(...values);
  const min = Math.min(...values, 100000);
  const logMin = Math.log(min * 0.95);
  const logMax = Math.log(max * 1.05);
  const x = (i: number) => pad.left + (i / (points.length - 1)) * (width - pad.left - pad.right);
  const y = (v: number) => pad.top + (1 - (Math.log(v) - logMin) / (logMax - logMin)) * (height - pad.top - pad.bottom);
  const ticks = [50000, 100000, 200000, 400000, 800000].filter((t) => t >= min * 0.95 && t <= max * 1.05);
  const years = points
    .map((p, i) => ({ year: String(p.date).slice(0, 4), month: String(p.date).slice(5, 7), i }))
    .filter((p) => p.month === "01");
  const last = points[points.length - 1];
  const money = (v: number) => `$${Math.round(v / 1000)}k`;
  // Spread end labels so close finishing values do not overlap.
  const labelY: Record<string, number> = {};
  [...CHART_SERIES]
    .map((s) => ({ key: s.key, y: y(Number(last[s.key])) + 4 }))
    .sort((a, b) => a.y - b.y)
    .forEach((item, index, list) => {
      labelY[item.key] = index === 0 ? item.y : Math.max(item.y, labelY[list[index - 1].key] + 16);
    });
  return (
    <svg className="aib-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Growth of $100,000 from ${research.period.start} to ${research.period.end}, log scale`}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} className="aib-grid" />
          <text x={pad.left - 8} y={y(t) + 4} textAnchor="end" className="aib-axis">{money(t)}</text>
        </g>
      ))}
      {years.map((m) => (
        <text key={m.year} x={x(m.i)} y={height - 6} textAnchor="middle" className="aib-axis">{m.year}</text>
      ))}
      {CHART_SERIES.map((s) => (
        <g key={s.key}>
          <polyline className={s.className} fill="none" points={points.map((p, i) => `${x(i)},${y(Number(p[s.key]))}`).join(" ")} />
          <text x={width - pad.right + 8} y={labelY[s.key]} className={`aib-label ${s.className}-text`}>
            {s.key === "ai_buildout" ? "AI Build-out" : s.key === "ai_universe_equal" ? "Whole AI universe" : s.key} {money(Number(last[s.key]))}
          </text>
        </g>
      ))}
    </svg>
  );
}

export default function AiBuildoutPage() {
  const research = readJson<Research>("ai_buildout_research.json");
  const paper = readJson<PaperAccount>("paper_portfolio_ai.json");
  const passed = research.gates.filter((g) => g.passed).length;
  const strategy = research.metrics.ai_buildout;
  const smh = research.metrics.SMH;
  const years = Object.keys(research.calendar_year_returns.ai_buildout).sort();
  const lastObservation = paper.portfolio.observations.at(-1);
  const lastBenchmark = paper.benchmark.at(-1);

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <h1>
          AI infrastructure
          <br />
          {research.verdict === "passed_all_gates" ? "It cleared every gate." : `It passed ${passed} of ${research.gates.length} gates.`}
        </h1>
        <p className="research-lead">
          A rules-based version of the thesis that compute, memory and power are the bottlenecks of AI. It holds the 10 best-ranked stocks from a universe of chip, equipment, memory, networking, server, power and hosting companies, chosen by the industry code each company filed with the SEC at the time. From {research.period.start} to {research.period.end} it returned {percent(strategy.annualized_return)} a year with a {percent(strategy.max_drawdown)} worst drawdown, against {percent(smh.annualized_return)} and {percent(smh.max_drawdown)} for SMH.
        </p>
        <div className="verdict-banner">
          <strong>{research.verdict === "passed_all_gates" ? "Gates cleared; paper tracking before any promotion" : "Not promoted; tracked as an experimental paper account"}</strong>
          <span>{passed} / {research.gates.length} gates passed · rules frozen {research.frozen_at_utc.slice(0, 10)}</span>
        </div>

        <section className="rs-section" aria-labelledby="aib-thesis">
          <h2 id="aib-thesis">Where the idea comes from</h2>
          <p>
            Leopold Aschenbrenner&apos;s Situational Awareness essays and his fund&apos;s November 2026 letter argue that AI progress is speeding up and that markets still price it too slowly, with the bottlenecks in memory, compute and power. That is a forecast. A backtest cannot confirm it, and his fund&apos;s own results came from concentrated, leveraged and discretionary bets, including a 65% loss in one quarter.
          </p>
          <p>
            What this page tests is narrower: would a rule written today, applied only to information available at each date, have beaten the semiconductor index after costs? 2021 to 2026 was one AI boom, so even a pass shows the rule rode that boom, not that it will ride the next one.
          </p>
        </section>

        <section className="rs-section" aria-labelledby="aib-growth">
          <h2 id="aib-growth">Growth of $100,000</h2>
          <GrowthChart research={research} />
          <p className="research-muted">Log scale, month-end values, after 10 bps trading costs. The strategy averaged {percent(research.portfolio.average_equity_exposure, 0)} in stocks. SMH, QQQ and SPY stayed fully invested.</p>
          <h3>Why exposure fell so far</h3>
          <p>At a portfolio high, the rule puts three times the 22% cushion into stocks. That caps the target at 66% even though the stated limit is 75%. After a 15% loss, the target falls to 24.7%. After a 20% loss, it falls to 7.5%. The rest earns the Treasury bill return, so a market rebound can take a long time to reach the portfolio.</p>
          <p>The controller held less than 10% in stocks for 588 of 1,367 sessions. Raising exposure improved returns but reduced Sharpe and more than doubled the worst loss.</p>
          <table className="cmp-table">
            <caption>Exploratory replay, January 2021 to June 2026. All 137 baskets matched. Fixed targets reset at each rebalance. All variants include the same 10 basis point trading cost rate.</caption>
            <thead><tr><th scope="col">Equity rule</th><th scope="col">Annual return</th><th scope="col">Sharpe</th><th scope="col">Max drawdown</th></tr></thead>
            <tbody>
              <tr><th scope="row">Controller</th><td>14.1%</td><td>0.89</td><td>−21.9%</td></tr>
              <tr><th scope="row">Fixed 66%</th><td>18.8%</td><td>0.69</td><td>−51.5%</td></tr>
              <tr><th scope="row">Fixed 75%</th><td>20.2%</td><td>0.68</td><td>−56.7%</td></tr>
              <tr><th scope="row">Fixed 100%</th><td>22.6%</td><td>0.66</td><td>−68.8%</td></tr>
            </tbody>
          </table>
        </section>

        <section className="rs-section" aria-labelledby="aib-compare">
          <h2 id="aib-compare">Against the benchmarks</h2>
          <table className="cmp-table">
            <thead>
              <tr><th scope="col">Portfolio</th><th scope="col">Return / yr</th><th scope="col">Volatility</th><th scope="col">Sharpe</th><th scope="col">Max drawdown</th><th scope="col">Holdout Sharpe 2024-26</th></tr>
            </thead>
            <tbody>
              {ROWS.map((key) => {
                const m = research.metrics[key];
                return (
                  <tr key={key}>
                    <th scope="row">{research.labels[key]}</th>
                    <td>{percent(m.annualized_return)}</td>
                    <td>{percent(m.annualized_volatility)}</td>
                    <td>{m.sharpe.toFixed(2)}</td>
                    <td className="neg">{percent(m.max_drawdown)}</td>
                    <td>{research.holdout[key].sharpe.toFixed(2)}</td>
                  </tr>
                );
              })}
            </tbody>
            <caption>
              The fully invested row drops the cash and drawdown rules to show the stock picks on their own. The momentum row swaps the Salarium model score for plain 12-1 month momentum as a model-free check. The whole-universe row holds every eligible AI stock equally, with the same cash and drawdown rules, and shows whether picking 10 added anything.
            </caption>
          </table>
        </section>

        <section className="rs-section" aria-labelledby="aib-years">
          <h2 id="aib-years">Year by year</h2>
          <table className="cmp-table">
            <thead><tr><th scope="col">Year</th><th scope="col">AI Build-out</th><th scope="col">Whole AI universe</th><th scope="col">SMH</th><th scope="col">SPY</th></tr></thead>
            <tbody>
              {years.map((year) => (
                <tr key={year}>
                  <th scope="row">{year}{year === research.period.end.slice(0, 4) ? " (part)" : ""}</th>
                  {["ai_buildout", "ai_universe_equal", "SMH", "SPY"].map((key) => {
                    const value = research.calendar_year_returns[key][year];
                    return <td key={key} className={value < 0 ? "neg" : ""}>{percent(value)}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <h2 className="research-section-title">The acceptance gates, frozen before the test</h2>
        <div className="gate-grid">
          {research.gates.map((g) => (
            <div className={`gate ${g.passed ? "" : "gate-failed"}`} key={g.gate}>
              <span>{g.gate}</span>
              <b>{g.passed ? "Pass" : "Fail"}</b>
            </div>
          ))}
        </div>
        <p className="research-muted">
          Correlation with Core was {research.core_comparison.correlation.toFixed(2)} over {research.core_comparison.periods} shared rebalance periods. A 50/50 mix with Core had a Sharpe of {research.core_comparison.half_mix_sharpe.toFixed(2)} against {research.core_comparison.core_sharpe.toFixed(2)} for Core alone. A block bootstrap puts the probability that the strategy&apos;s Sharpe beat SMH&apos;s at {percent(research.bootstrap_vs_smh.sharpe_delta_probability_positive, 0)}.
        </p>

        <section className="rs-section" aria-labelledby="aib-rules">
          <h2 id="aib-rules">The rules</h2>
          <ul>
            <li>Universe: US-listed stocks whose latest SEC filing before each date carries an industry code in one of {Object.keys(research.buckets).length} groups: {Object.keys(research.buckets).map((b) => BUCKET_LABELS[b] ?? b).join(", ")}. On average {Math.round(research.universe.average_eligible)} stocks passed the price, liquidity and history checks.</li>
            <li>Signal: the Salarium model&apos;s out-of-sample score from its broad point-in-time universe, using the prior day&apos;s data.</li>
            <li>Selection: top {research.rules.top_n}, keeping current holdings while they stay in the top {research.rules.buffer_rank}, every {research.rules.rebalance_sessions} trading days.</li>
            <li>Weights: maximum diversification with a {percent(research.rules.signal_blend, 0)} signal blend, at most {percent(research.rules.maximum_stock_weight, 0)} per stock and {percent(research.rules.maximum_bucket_weight, 0)} per group.</li>
            <li>Risk: {percent(research.rules.baseline_equity_exposure, 0)} in stocks, the rest in T-bills, a drawdown controller, no leverage, no options, {research.rules.transaction_cost_bps} bps per trade.</li>
          </ul>
        </section>

        <section className="rs-section" aria-labelledby="aib-paper">
          <h2 id="aib-paper">The paper account</h2>
          {paper.status === "active_paper" && lastObservation ? (
            <p>
              This account uses 12–1 momentum for selection. The account started with $100,000 and was worth ${Math.round(lastObservation.nav).toLocaleString("en-US")} on {lastObservation.date}
              {lastBenchmark ? `, against $${Math.round(lastBenchmark.nav).toLocaleString("en-US")} in SMH` : ""}. It is marked experimental and never feeds Core. <Link href="/portfolios/core">See all paper portfolios</Link>.
            </p>
          ) : (
            <p>
              The account is waiting for its first verified close after {paper.launch_after}, with $100,000 and the same costs as the other accounts. No earlier results are backfilled. Because the Salarium broad model is not run every night, the paper account ranks by 12-1 momentum, the model-free check in the table above.
            </p>
          )}
        </section>

        <details className="research-panel">
          <summary>What this test cannot tell you</summary>
          <ul>
            {research.limitations.map((item) => <li key={item}>{item}</li>)}
          </ul>
          <p className="hash-text">
            Source commit: {research.provenance.git_commit}
            <br />
            Configuration SHA-256: {research.provenance.config_sha256}
          </p>
          <a href="/data/ai_buildout_research.json">Read the full results file ↗</a>
        </details>
      </section>
    </main>
  );
}
