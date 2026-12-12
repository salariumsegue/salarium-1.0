import type { Metadata } from "next";
import Link from "next/link";
import report from "../../../public/data/continuous.json";

export const metadata: Metadata = {
  title: "Research",
  description:
    "Browse Salarium's portfolio policies, research evidence, rejected experiments, historical results, and model decisions.",
  alternates: { canonical: "/research" },
};

const destinations = [
  { title: "Adaptive research lab", href: "/lab", description: "Follow the prediction ledger, competing models and weekly research trials." },
  {
    title: "Did it work? Returns and risk",
    description:
      "The plain verdict, the backtest against SPY year by year, and the separate drawdown-rule test.",
    href: "/research/performance",
  },
  {
    title: "Compare the paper portfolios",
    description:
      "Core, Defensive, Drawdown Control, the experimental Oil account, and the experimental AI Compute Build-out account.",
    href: "/dashboard",
  },
  {
    title: "Why the oil hedge was rejected",
    description:
      "The case for and against a 20% oil sleeve, the 9 tests it faced, and the one it failed.",
    href: "/research/courtroom",
  },
  {
    title: "The AI build-out test",
    description:
      "A rules-based version of the AI-infrastructure thesis, tested on point-in-time data against SMH, with its gates.",
    href: "/research/ai-buildout",
  },
  {
    title: "Tests that passed and tests that failed",
    description:
      "Each design question, the result, and the decision it led to.",
    href: "/research/experiments",
  },
  {
    title: "Replay a past rebalance",
    description:
      "What the model ranked, held, and changed on a recorded date.",
    href: "/replay",
  },
  {
    title: "Read the method",
    description:
      "Follow the data, ranking, weighting, and risk controls behind the research portfolio.",
    href: "/methodology",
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
        <h1>What I tested and how it turned out</h1>
        <p className="research-lead">
          Every return on these pages is simulated or paper-tracked; no real money is involved. The backtest covers January 2021 through June 18, 2026 with {core.num_rebalances} out-of-sample rebalances. There is no live track record.
        </p>
        <ul className="hp-links" style={{ marginTop: "2rem" }}>
          {destinations.map((item) => (
            <li key={item.href}><Link href={item.href}>{item.title}</Link><span>{item.description}</span></li>
          ))}
          <li><Link href="/disclosures">Disclosures</Link><span>What a historical return can and cannot tell you, and what these figures leave out.</span></li>
        </ul>
      </section>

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
