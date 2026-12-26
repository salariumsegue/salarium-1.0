import type { Metadata } from "next";
import Link from "next/link";

import stream from "../../../../public/data/research_return_stream.json";
import StrategyBuilder from "./strategy-builder";

export const metadata: Metadata = {
  title: "Build a strategy",
  description: "Choose holdings, rebalance frequency and exposure, then compare the backtest with the frozen Core control. Exploratory and prone to overfitting.",
  alternates: { canonical: "/tools/strategy" },
};

export default function StrategyPage() {
  const published = stream.reproduction;
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit"><Link href="/tools">Try it</Link> <span aria-hidden="true">/</span> Build a strategy</div>
        <h1>Build a strategy</h1>
        <p className="research-lead">
          Set your holdings, trading frequency and exposure. Compare results since 2021 with Core’s selection rules and SPY on the same dates.
        </p>
        <div className="vt-warning" role="note">
          <strong>Historical simulation</strong>
          Trying many settings on the same history increases the chance of a good result by luck. These simulations have no effect on paper accounts.
        </div>
        <StrategyBuilder publishedCagr={published.annualized_net_return} publishedDrawdown={published.maximum_drawdown} />
        <p className="hp-note"><Link href="/tools/ticker">Inspect a stock’s individual ranking →</Link></p>
        <details className="vt-panel">
          <summary>How the backtest works, and what it leaves out</summary>
          <p>
            Every week from January 2021 the stocks are ranked by the model. Before June 2026 the ranks come from a yearly walk-forward refit that only used earlier data; after that they come from the frozen Core model itself. On each rebalance date the strategy buys the top-ranked stocks in equal weights and holds them, letting the weights drift, until the next rebalance.
          </p>
          <p>
            Trading costs are 10 basis points of each dollar traded. The uninvested part earns nothing, and any exposure above 100% is borrowed at no cost, so leverage looks better here than it would in practice. Returns use dividend-adjusted closes. Taxes, slippage on large orders and borrowing limits are ignored.
          </p>
          <p>
            The control replays Core&apos;s selection rules (top 10, rebalanced every 10 sessions, a holding is kept while it stays in the top 15, 75% invested) with equal weights. Core itself sizes positions by risk and runs an exposure controller, which is why its published backtest ({(published.annualized_net_return * 100).toFixed(1)}% a year, worst fall {(published.maximum_drawdown * 100).toFixed(1)}%) differs from the control here. The stock list is today&apos;s Liquid-500, so every result here is flattered by survivorship.
          </p>
        </details>
      </section>
    </main>
  );
}
