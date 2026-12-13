import type { Metadata } from "next";
import Link from "next/link";
import report from "../../../public/data/continuous.json";

export const metadata: Metadata = {
  title: "Studies",
  description:
    "Finished Salarium research questions: the experiment log, the oil hedge decision and the AI build-out test, including what failed.",
  alternates: { canonical: "/research" },
};

const destinations = [
  {
    title: "Tests that passed and tests that failed",
    description: "Each design question, the result, and the decision it led to.",
    href: "/research/experiments",
  },
  {
    title: "Why the oil hedge was rejected",
    description: "The case for and against a 20% oil sleeve, the 9 tests it faced, and the one it failed.",
    href: "/research/courtroom",
  },
  {
    title: "The AI build-out test",
    description: "A rules-based version of the AI-infrastructure thesis, tested on point-in-time data against SMH, with its gates.",
    href: "/research/ai-buildout",
  },
];

// Live work lives in other sections; these links point there.
const elsewhere = [
  { title: "Core model results", href: "/core/results", description: "The released model's return and risk against SPY, year by year." },
  { title: "Research lab", href: "/lab", description: "Ideas being generated and tested every week for Salarium 2.0." },
  { title: "Paper portfolios", href: "/portfolios", description: "Every paper account, including those opened for these studies." },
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
        <h1>Finished studies</h1>
        <p className="research-lead">
          Every return on these pages is simulated or paper-tracked; no real money is involved. The backtest covers January 2021 through June 18, 2026 with {core.num_rebalances} out-of-sample rebalances. There is no live track record.
        </p>
        <ul className="hp-links" style={{ marginTop: "2rem" }}>
          {destinations.map((item) => (
            <li key={item.href}><Link href={item.href}>{item.title}</Link><span>{item.description}</span></li>
          ))}
        </ul>
        <h2 style={{ marginTop: "3rem" }}>Elsewhere on the site</h2>
        <ul className="hp-links">
          {elsewhere.map((item) => (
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
