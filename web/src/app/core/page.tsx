import fs from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import Link from "next/link";

import type { PaperPortfolios } from "@/lib/paper-portfolios";
import { formatDate } from "@/lib/format";
import { loadReleaseSnapshot } from "@/lib/site-data";
import { buildVerdict, pct } from "@/lib/verdict";

export const metadata: Metadata = {
  title: "Core model",
  description: "Salarium 1.0, the frozen Core model: what it does, its backtest return and risk against SPY, and where to check its record.",
  alternates: { canonical: "/core" },
};

export default function CorePage() {
  const release = loadReleaseSnapshot();
  const a = release.architecture;
  const paper = JSON.parse(fs.readFileSync(path.join(process.cwd(), "public/data/paper_portfolios.json"), "utf8")) as PaperPortfolios;
  const v = buildVerdict(paper);
  const rows: [string, (s: typeof v.salarium) => string, boolean][] = [
    ["Annual return, after costs", (s) => pct(s.annualReturn), false],
    ["Annual volatility", (s) => pct(s.volatility), false],
    ["Sharpe ratio", (s) => s.sharpe.toFixed(2), false],
    ["Maximum drawdown", (s) => pct(s.maxDrawdown), true],
  ];

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">{release.release.name} <span aria-hidden="true">/</span> release {release.release.version.toUpperCase()}</div>
        <h1>Core: the first experiment and the control</h1>
        <p className="research-lead">
          Core ranks the {a.universe} universe of US stocks on how they are likely to perform against each other over the next {a.model_horizon_days} trading days, then holds the top {a.top_n}. It was the lab&apos;s first experiment. Frozen in August 2026, it now runs as the control: every idea from the <Link href="/lab">research lab</Link> is measured against it, and none can change it.
        </p>
        <p className="hub-status">
          <span>Frozen since <b>August 2026</b></span>
          <span>Backtest <b>{formatDate(v.period.start)} to {formatDate(v.period.end)}</b></span>
          <span><b>{v.period.rebalances}</b> rebalances</span>
        </p>

        <div className="hp-two rs-section">
          <div>
            <h2>Return with its risk</h2>
            <table className="cmp-table">
              <caption>Simulated, after modeled costs. The stock universe still favors survivors.</caption>
              <thead><tr><th scope="col">Measure</th><th scope="col">Core</th><th scope="col">SPY</th></tr></thead>
              <tbody>
                {rows.map(([label, value, loss]) => (
                  <tr key={label}><th scope="row">{label}</th><td className={loss ? "neg" : undefined}>{value(v.salarium)}</td><td className={loss ? "neg" : undefined}>{value(v.spy)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <h2>What the record shows</h2>
            <p>Core earned {pct(v.salarium.annualReturn)} a year against {pct(v.spy.annualReturn)} for SPY, but its worst drop was {(v.salarium.maxDrawdown / v.spy.maxDrawdown).toFixed(1)} times as deep, and its Sharpe ratio was {v.salarium.sharpe >= v.spy.sharpe ? "higher" : "lower"}. Separate tests found little evidence that the score itself added return, either in how stocks were sized or in how they were ranked once momentum and volatility were accounted for.</p>
            <p style={{ marginTop: "1rem" }}>That is why the verdict on the site is &ldquo;not proven&rdquo;, and why the paper accounts and the research lab exist.</p>
          </div>
        </div>

        <section className="rs-section" aria-labelledby="core-pages">
          <h2 id="core-pages">Check the record</h2>
          <ul className="hp-links">
            <li><Link href="/core/results">Did it work?</Link><span>Return, volatility, Sharpe and drawdown against SPY, year by year, and the reasons the result is not yet proven.</span></li>
            <li><Link href="/core/rebalances">Past rebalances</Link><span>What the model ranked, held and changed on each recorded date, without later information.</span></li>
            <li><Link href="/portfolios/core">Paper accounts</Link><span>Core and its variants on paper since October 6, 2026, with holdings, trades and costs.</span></li>
            <li><Link href="/methodology">Model settings</Link><span>Every setting, why it was chosen and what the tests cannot show.</span></li>
            <li><Link href="/about#history">Model history</Link><span>How Salarium got from its first version to the frozen release and the research lab.</span></li>
          </ul>
        </section>
      </section>
    </main>
  );
}
