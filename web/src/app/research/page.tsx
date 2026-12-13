import type { Metadata } from "next";
import Link from "next/link";
import report from "../../../public/data/continuous.json";
import ai from "../../../public/data/ai_buildout_research.json";
import ExperimentArchive from "./experiment-archive";

export const metadata: Metadata = {
  title: "Research",
  description:
    "Completed Salarium studies, the oil hedge decision, the AI infrastructure test and the archive of every design experiment, including what failed.",
  alternates: { canonical: "/research" },
};

const destinations = [
  {
    title: "Oil hedge (archived)",
    description: "The case for and against a 20% oil sleeve, the 9 frozen tests it faced, and the recovery test it failed. Its paper account stays open as a visible control.",
    href: "/research/courtroom",
  },
  {
    title: "AI infrastructure build-out (archived)",
    description: `A rules-based version of the AI-infrastructure thesis, tested on point-in-time data against SMH. It passed ${ai.gates.filter((g) => g.passed).length} of ${ai.gates.length} frozen gates and was not promoted.`,
    href: "/research/ai-buildout",
  },
];

const nextIdeas = [
  { code: "R-01", name: "Treasury ballast", sleeve: "20% 3-month T-bills", question: "Does a fixed bill ladder cut equity drawdowns without giving up too much return after costs?", risk: "Reinvestment risk / bill yield changes" },
  { code: "R-02", name: "Developed markets ex-US", sleeve: "20% international equities", question: "Does adding developed-market stocks reduce portfolio concentration after currency and country risk?", risk: "FX, country weights, overlapping sectors" },
  { code: "R-03", name: "Real-rate split", sleeve: "10% T-bills / 10% gold", question: "Can a small gold position diversify the equity book across inflation and real-rate regimes?", risk: "Gold carries no income; regime dependence" },
  { code: "R-04", name: "Listed infrastructure", sleeve: "20% global infrastructure equities", question: "Do infrastructure operators add durable cash flows, or mostly add rate and equity exposure?", risk: "Leverage, rate sensitivity, sector concentration" },
  { code: "R-05", name: "Digital-asset satellite", sleeve: "5% Bitcoin / 15% T-bills", question: "Does a tightly capped bitcoin position improve diversification enough to justify its tail risk?", risk: "Severe drawdowns, custody and market-hour gaps" },
];

export default function ResearchPage() {

  const core = report.core;

  return (
    <main id="main-content" className="site-main research-index">
      <section className="page-section">
        <h1>Completed studies</h1>
        <p className="research-lead">
          Every return on these pages is simulated or paper-tracked; no real money is involved. The backtest covers January 2021 through June 18, 2026 with {core.num_rebalances} out-of-sample rebalances. There is no live track record.
        </p>
        <ul className="hp-links" style={{ marginTop: "2rem" }}>
          {destinations.map((item) => (
            <li key={item.href}><Link href={item.href}>{item.title}</Link><span>{item.description}</span></li>
          ))}
        </ul>
      </section>

      <ExperimentArchive />

      <section className="site-container rs-section">
        <h2>What I would test next</h2>
        <p>Ideas, not scheduled work. Each would start as its own paper account and has to pass the same out-of-sample, cost and risk tests as everything else before it is added. None has started.</p>
        <table className="cmp-table ideas-table">
          <thead><tr><th scope="col">Idea</th><th scope="col">Allocation</th><th scope="col">Question</th><th scope="col">Main risk</th></tr></thead>
          <tbody>
            {nextIdeas.map((idea) => (
              <tr key={idea.code}><th scope="row">{idea.name}</th><td>{idea.sleeve}</td><td>{idea.question}</td><td>{idea.risk}</td></tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  );
}
