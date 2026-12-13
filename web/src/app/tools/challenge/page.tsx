import type { Metadata } from "next";
import Link from "next/link";

import Challenge from "./challenge-client";

export const metadata: Metadata = {
  title: "Forecast challenge",
  description: "Pick up to five stocks against the Salarium model over 20 trading days. Picks lock at the next close; results go on a public leaderboard.",
  alternates: { canonical: "/tools/challenge" },
};

export default function ChallengePage() {
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit"><Link href="/tools">Try it</Link> <span aria-hidden="true">/</span> Forecast challenge</div>
        <h1>Beat the model</h1>
        <p className="research-lead">
          Pick up to five stocks from the Liquid-500. Your picks lock at the next market close and are held for 20 trading days. The model plays the same game with its top 10 from the close before your lock. Whoever earns more wins, and everything goes on the public leaderboard.
        </p>
        <Challenge />
        <details className="vt-panel">
          <summary className="vt-label" style={{ cursor: "pointer" }}>Rules</summary>
          <ul style={{ paddingLeft: "1.1rem", lineHeight: 1.6 }}>
            <li><b>No lookahead.</b> Your entry price is the first 4:00 pm New York close after you submit, so nobody can pick with a price they have already seen. The model&apos;s picks come from the close before that, which you can also see on the ticker page.</li>
            <li><b>Scoring.</b> Both baskets are equal-weighted and held for 20 trading days. Returns use closing prices adjusted for splits, not dividends. SPY is shown for reference.</li>
            <li><b>Limits.</b> One entry per name per close and up to 3 entries a day from one connection. Names are public, so do not use your real name or an email address. Offensive names are refused.</li>
            <li><b>Privacy.</b> The site stores your chosen name, picks and submission time. Your IP address is reduced to a one-way hash for rate limiting and is not stored.</li>
            <li><b>Just a game.</b> No money changes hands and nothing is traded. Prices update each evening after the close.</li>
          </ul>
        </details>
      </section>
    </main>
  );
}
