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
    title: "Oil hedge",
    description: "The case for and against a 20% oil sleeve, the 9 frozen tests it faced, and the recovery test it failed. Its paper account stays open as a visible control.",
    href: "/research/courtroom",
  },
  {
    title: "AI infrastructure portfolio",
    description: `A rules-based version of the AI-infrastructure thesis, tested on point-in-time data against SMH. It passed ${ai.gates.filter((g) => g.passed).length} of ${ai.gates.length} preregistered tests. The portfolio remains experimental.`,
    href: "/research/ai-buildout",
  },
];

export default function ResearchPage() {

  const core = report.core;

  return (
    <main id="main-content" className="site-main research-index">
      <section className="page-section">
        <h1>Research archive</h1>
        <p className="research-lead">
          Review completed studies and their original decisions. The Core backtest covers January 2021 through June 18, 2026 with {core.num_rebalances} out-of-sample rebalances. All portfolios are simulated or paper-tracked.
        </p>
        <ul className="hp-links" style={{ marginTop: "2rem" }}>
          {destinations.map((item) => (
            <li key={item.href}><Link href={item.href}>{item.title}</Link><span>{item.description}</span></li>
          ))}
        </ul>
      </section>

      <ExperimentArchive />
    </main>
  );
}
