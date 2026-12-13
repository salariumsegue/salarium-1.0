import Link from "next/link";
import type { Metadata } from "next";

import { PageIntro, StatusBadge } from "@/components/ui";
import { formatDateTime, percent } from "@/lib/format";
import { loadCrisisDiversifierResearch, loadReleaseSnapshot } from "@/lib/site-data";

export const metadata: Metadata = {
  title: "Research experiments",
  description: "See which portfolio ideas passed, which failed, and the results behind each decision.",
  alternates: { canonical: "/research/experiments" },
};

const gateLabels: Array<[string, string]> = [
  ["drawdown_gate", "Maximum drawdown"],
  ["expected_shortfall_gate", "Expected shortfall"],
  ["recovery_gate", "Recovery time"],
  ["return_drag_gate", "Return drag"],
  ["sharpe_gate", "Net Sharpe"],
  ["yearly_drawdown_gate", "Yearly consistency"],
  ["holdout_drawdown_gate", "Holdout drawdown"],
  ["holdout_sharpe_gate", "Holdout Sharpe"],
  ["cost_stress_gate", "25 bp cost stress"],
];

export default function ExperimentsPage() {
  const release = loadReleaseSnapshot();
  const crisis = loadCrisisDiversifierResearch();
  const comparator = crisis.overall.find((row) => row.policy === crisis.comparator && row.period === "overall");
  const leadingGate = [...crisis.acceptance].sort((left, right) => right.drawdown_absolute_improvement - left.drawdown_absolute_improvement)[0];
  const leading = crisis.robustness.find(
    (row) => row.policy === leadingGate.policy && row.period === "overall" && row.turnover_bps === 10 && row.sleeve_budget === leadingGate.sleeve_budget,
  );
  if (!comparator || !leading) throw new Error("Crisis-diversifier public artifact is incomplete");

  const stressAssets = ["SPY", "GLD", "USO", "TLT"];
  const stressWindows = [...new Map(crisis.stress_windows.map((row) => [row.window, row.window_label])).entries()];

  return (
    <main id="main-content" className="site-main">
      <section className="page-section">
        <div className="research-panel"><Link className="research-link" href="/research/courtroom">Read why the oil sleeve failed ↗</Link><span className="mx-3">·</span><Link className="research-link" href="/portfolios/core">See the paper oil account ↗</Link></div><PageIntro eyebrow="Tests and decisions" title="What each test found" muted="And what we changed." description="Each entry links to the idea, the results, and the decision. A single strong metric does not justify a change to the released model." />

        <section className="crisis-research mt-12" aria-labelledby="crisis-title">
          <header className="crisis-research-header">
            <div>
              <p className="roman-inscription">Open question: crisis diversifiers</p>
              <h2 id="crisis-title">Crisis-diversifier sleeve.</h2>
              <p>Gold, oil, Treasuries, commodities, inflation protection, cash, and cross-asset trend were each tested as an add-on sleeve to the stock portfolio.</p>
            </div>
            <StatusBadge tone="negative">Not promoted</StatusBadge>
          </header>

          <div className="crisis-result-grid">
            <div><span>Leading variant</span><strong>{Math.round(leadingGate.sleeve_budget * 100)}% {leading.policy_label.replace(/^Strategic 10% /, "")}</strong><small>best result in testing, not adopted</small></div>
            <div><span>Annualized net</span><strong>{percent(leading.annualized_net_return)}</strong><small>{percent(comparator.annualized_net_return)} cash-yield comparator</small></div>
            <div><span>Max drawdown</span><strong className="positive-number">{percent(leading.max_drawdown)}</strong><small>{percent(comparator.max_drawdown)} comparator</small></div>
            <div><span>Net Sharpe</span><strong>{leading.net_sharpe.toFixed(3)}</strong><small>{comparator.net_sharpe.toFixed(3)} comparator</small></div>
          </div>

          <div className="crisis-decision-grid">
            <div className="crisis-gates">
              <div className="crisis-subheading"><span>Frozen acceptance gates</span><strong>{gateLabels.filter(([key]) => leadingGate[key as keyof typeof leadingGate] === true).length} / {gateLabels.length} passed</strong></div>
              {gateLabels.map(([key, label]) => {
                const passed = leadingGate[key as keyof typeof leadingGate] === true;
                return <div key={key}><span>{label}</span><b className={passed ? "gate-pass" : "gate-fail"}>{passed ? "PASS" : "FAIL"}</b></div>;
              })}
            </div>
            <div className="crisis-verdict">
              <p className="roman-inscription">Decision: not promoted</p>
              <h3>Improved drawdown.<br />Failed recovery test.</h3>
              <p>The leading 20% oil comparator improved maximum drawdown by {percent(leadingGate.drawdown_absolute_improvement)} and Sharpe by {leadingGate.sharpe_delta.toFixed(3)}, but reduced the longest recovery by only {percent(leadingGate.maximum_recovery_days_relative_reduction)} against a frozen 20% requirement.</p>
              <p>Most of its benefit came from the inflationary part of the sample. That is not reliable enough to change the released model.</p>
            </div>
          </div>

          <div className="crisis-stress-table">
            <div className="crisis-subheading"><span>Pre-specified stress windows / ETF total return</span><strong>2008—2022</strong></div>
            <div className="crisis-stress-row crisis-stress-head"><span>Window</span>{stressAssets.map((asset) => <b key={asset}>{asset}</b>)}</div>
            {stressWindows.map(([window, label]) => <div className="crisis-stress-row" key={window}><span>{label}</span>{stressAssets.map((asset) => { const value = crisis.stress_windows.find((row) => row.window === window && row.asset === asset)?.total_return; return <b className={(value ?? 0) < 0 ? "negative-value" : "positive-number"} key={asset}>{value === undefined ? "—" : percent(value)}</b>; })}</div>)}
          </div>

          <p className="crisis-disclosure">ETF proxies, not contract-level futures. Integrated Salarium evidence covers {crisis.period.rebalances} simulated out-of-sample rebalances from 2021–2026; 2026 is partial. The fair comparator adds Treasury-bill yield to unused capital. No live performance.</p>
        </section>

        <section className="mt-16">
          <p className="roman-inscription">The 6 decisions behind release 1.0</p>
          <div className="mt-7 grid gap-4 lg:grid-cols-2">{release.research.decisions.map((item)=><article key={item.key} className="experiment-card"><div className="flex items-center justify-between gap-4"><span className="tabular-nums text-xs text-ink-3">EXP {item.step}</span><StatusBadge tone={item.status==="rejected"?"negative":"positive"}>{item.status==="rejected"?"REJECTED":"ACCEPTED"}</StatusBadge></div><h2>{item.title}</h2><dl><div><dt>Hypothesis</dt><dd>{item.question}</dd></div><div><dt>Result</dt><dd>{item.finding}</dd></div><div><dt>Decision</dt><dd>{item.decision}</dd></div><div><dt>Evaluation period</dt><dd>{release.research.period}</dd></div><div><dt>Source artifact</dt><dd>{item.source_report}</dd></div><div><dt>Commit / updated</dt><dd>{release.provenance.git_commit.slice(0,12)} · {formatDateTime(release.generated_at_utc)}</dd></div></dl></article>)}</div>
        </section>
      </section>
    </main>
  );
}
