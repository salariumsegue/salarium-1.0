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
          Take the model&apos;s weekly rankings since 2021 and decide what to do with them: how many stocks to hold, how often to trade and how much of the account to invest. The result is compared with Core&apos;s own rules on exactly the same data.
        </p>
        <div className="vt-warning" role="note">
          <strong>Exploratory, not validated</strong>
          This is a sandbox for building intuition. Every setting you try is another look at the same history, and after enough looks some combination will appear to beat the control by luck alone. That is overfitting. Nothing found here has passed the lab&apos;s tests, and none of it would be traded or promoted. The lab&apos;s own ideas must clear a sealed holdout before they earn even a paper account.
        </div>
        <StrategyBuilder publishedCagr={published.annualized_net_return} publishedDrawdown={published.maximum_drawdown} />
        <details className="vt-panel">
          <summary className="vt-label" style={{ cursor: "pointer" }}>How the backtest works, and what it leaves out</summary>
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
