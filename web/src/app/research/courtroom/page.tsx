import type { Metadata } from "next";
import { loadCrisisDiversifierResearch } from "@/lib/site-data";
import { evaluateGates } from "@/lib/evidence";
import { percent } from "@/lib/format";
export const metadata: Metadata = {
  title: "Oil sleeve case",
  alternates: { canonical: "/research/courtroom" },
};
export default function CourtroomPage() {
  const research = loadCrisisDiversifierResearch();
  const row = research.acceptance.find(
    (r) => r.policy === "strategic_oil_10" && r.sleeve_budget === 0.2,
  );
  if (!row) throw new Error("Oil sleeve acceptance record missing");
  const verdict = evaluateGates(row as unknown as Record<string, unknown>);
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <h1>
          Oil cut the drawdown.
          <br />
          It failed the recovery test.
        </h1>
        <p className="research-lead">
          In this historical test, a 20% oil sleeve reduced the largest loss but
          missed the required improvement in recovery time. It remains experimental.
        </p>
        <div className="verdict-banner">
          <strong>
            {verdict.eligible
              ? "Gates cleared; release approval still required"
              : "Not promoted"}
          </strong>
          <span>
            {verdict.passed} / {verdict.gates.length} recorded gates passed
          </span>
        </div>
        <div className="court-columns">
          <article className="research-panel">
            <p className="eyebrow">The case for</p>
            <h2>The portfolio fell less.</h2>
            <p>
              Maximum drawdown improved by{" "}
              {(row.drawdown_absolute_improvement * 100).toFixed(1)} percentage
              points against the cash-yield comparator. Net Sharpe improved by{" "}
              {row.sharpe_delta.toFixed(3)}.
            </p>
            <p>
              Drawdown improved in {row.years_with_drawdown_improvement}{" "}
              evaluated years. The candidate also cleared the published holdout
              and cost-stress gates.
            </p>
          </article>
          <article className="research-panel objection">
            <p className="eyebrow">The case against</p>
            <h2>It did not recover much faster.</h2>
            <p>
              The longest recovery shortened by{" "}
              {percent(row.maximum_recovery_days_relative_reduction)}, below the
              protocol’s 20% requirement. Annualized return drag was{" "}
              {(row.annualized_return_drag * 100).toFixed(1)} percentage points.
            </p>
            <p>
              Oil is not a general crisis hedge. ETF proxy behavior in
              inflationary conditions does not establish protection during
              deflationary or liquidity shocks.
            </p>
          </article>
        </div>
        <h2 className="research-section-title">
          The recorded acceptance tests
        </h2>
        <div className="gate-grid">
          {verdict.gates.map((g) => (
            <div
              className={`gate ${g.passed ? "" : "gate-failed"}`}
              key={g.key}
            >
              <span>{g.label}</span>
              <b>{g.passed ? "Pass" : "Fail"}</b>
            </div>
          ))}
        </div>
        <p className="research-muted">
          The result uses all 9 published tests, and a missing test counts as a fail. Passing all 9 would still need a separate release decision. The two summaries above are my reading of the saved research.
        </p>
        <section className="rs-section" aria-labelledby="still-tracked">
          <h2 id="still-tracked">Why it is still a paper account</h2>
          <p>
            A backtest verdict is itself a guess about the future. The oil sleeve came close: it passed {verdict.passed} of {verdict.gates.length} tests and missed the recovery-time target. Rather than delete it, I kept it running as a fourth paper account, with the same start date and costs as Core, so there is a forward record of whether the rejection was right.
          </p>
          <p>
            It does not feed any other portfolio, it is labelled experimental everywhere it appears, and it can only be added to the model by passing all {verdict.gates.length} tests again on new data and a separate release decision.
          </p>
        </section>
        <details className="research-panel">
          <summary>Timing and limits of the evidence</summary>
          <p>
            The artifact claims a frozen protocol, but its generated timestamp (
            {research.generated_at_utc}) precedes its stated freeze time (
            {research.experiment.frozen_at_utc}). These timestamps alone do not
            independently establish preregistration.
          </p>
          <p>
            Integrated evidence is historical simulation across{" "}
            {research.period.rebalances} rebalances. ETF proxies are not
            contract-level futures execution. No live hedge was deployed.
          </p>
          <p className="hash-text">
            Source commit: {research.provenance.git_commit}
            <br />
            Configuration SHA-256: {research.provenance.config_sha256}
          </p>
          <a href="/data/crisis_diversifier_research.json">
            Read the complete case evidence ↗
          </a>
        </details>
        <a className="research-link" href="/api/evidence-bundle" download>
          Download the research bundle ↓
        </a>
      </section>
    </main>
  );
}
