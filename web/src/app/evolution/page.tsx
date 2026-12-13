import type { Metadata } from "next";
import Link from "next/link";

import discovery from "../../../public/data/discovery.json";
import { formatDate } from "@/lib/format";
import { GITHUB_URL, RELEASE_NOTES_URL } from "@/lib/site-config";

export const metadata: Metadata = {
  title: "Model history",
  description: "How Salarium changed: from a small stock-ranking experiment to the frozen 1.0 release, its paper accounts, and the Salarium 2.0 research lab.",
  alternates: { canonical: "/evolution" },
};

export default function EvolutionPage() {
  const events = [
    {
      when: "Earlier",
      title: "A small ranking experiment",
      body: "Salarium began as a technical stock-ranking model with a 5-day forecast and a weekly rebalance, then grew walk-forward validation, risk models and a research log.",
    },
    {
      when: "Before the freeze",
      title: "Salarium 1.0 release candidate",
      body: "Tests moved the design to a 20-day forecast, a 10-day rebalance, 10 stocks from the Liquid-500 universe, covariance-based weights with a 25% score blend, and a 1.25x exposure ceiling.",
      link: { href: "/methodology", label: "Every setting and why" },
    },
    {
      when: "August 2026",
      title: "Core frozen",
      body: "The model and its settings were locked. From here on, new ideas are tested beside Core, never inside it.",
    },
    {
      when: "October 6, 2026",
      title: "Paper accounts open",
      body: "Core, Defensive, Drawdown Control and the Oil Diversifier each started with $100,000 on paper against the same closes. The oil hedge was kept on paper after failing its recovery test, as a visible control.",
      link: { href: "/portfolios", label: "All paper accounts" },
    },
    {
      when: "October to December 2026",
      title: "Paper record stalled, then fixed",
      body: "The accounts stopped updating, first because of a failing contract test and then because a single bad price bar failed the whole download. Unusable bars are now dropped and the gap is shown rather than filled.",
    },
    {
      when: "December 2026",
      title: "Results corrected and the score tested",
      body: "A continuous-calendar rerun replaced the earlier 48.2% annual backtest figure, which had counted some sessions twice. A separate test found little evidence that the score added return beyond momentum and volatility.",
      link: { href: "/core/results", label: "The corrected results" },
    },
    {
      when: "December 11, 2026",
      title: "AI build-out account",
      body: "A rules-based test of the AI-infrastructure thesis opened its own paper account, measured against SMH and kept apart from Core.",
      link: { href: "/research/ai-buildout", label: "The AI build-out test" },
    },
    {
      when: formatDate(discovery.protocol.registered),
      title: "Salarium 2.0 research lab",
      body: `The discovery protocol was registered and weekly automated runs began. ${discovery.trials} ideas have been tested so far and ${discovery.promoted === 0 ? "none has" : `${discovery.promoted} have`} passed.`,
      link: { href: "/lab", label: "The research lab" },
    },
    {
      when: "Next",
      title: "New data families",
      body: "Insider buying, changes in annual-report language and earnings estimate revisions are being added as inputs to the discovery engine.",
      link: { href: "/lab/data", label: "Data sources and their status" },
    },
  ];

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <h1>Model history</h1>
        <p className="research-lead">
          What changed, when, and why. Mistakes stay in the record next to the improvements, and the frozen Core model is only ever replaced by a new numbered release.
        </p>

        <ul className="history-list">
          {events.map((event) => (
            <li key={event.title}>
              <time>{event.when}</time>
              <div>
                <h3>{event.title}</h3>
                <p>{event.body}{event.link && <> <Link href={event.link.href}>{event.link.label}</Link>.</>}</p>
              </div>
            </li>
          ))}
        </ul>

        <section className="rs-section" aria-labelledby="rules-title">
          <h2 id="rules-title">What does not change</h2>
          <ul className="hp-links">
            <li><b>Core stays frozen</b><span>Research results never edit the released model. A change ships only as a new numbered release.</span></li>
            <li><b>Ideas are logged first</b><span>Every lab idea is recorded before its result is known, and failures stay published.</span></li>
            <li><b>Paper before promotion</b><span>An idea that passes the holdout gets a paper account and needs 12 months of record plus a human decision.</span></li>
          </ul>
          <p className="hp-note" style={{ marginTop: "1rem" }}>
            <a href={RELEASE_NOTES_URL} target="_blank" rel="noreferrer">Release notes</a> · <a href={`${GITHUB_URL}/commits/main`} target="_blank" rel="noreferrer">Full change history on GitHub</a>
          </p>
        </section>
      </section>
    </main>
  );
}
