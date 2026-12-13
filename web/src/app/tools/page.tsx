import type { Metadata } from "next";
import Link from "next/link";

import latest from "../../../public/data/visitor/latest.json";
import { formatDate } from "@/lib/format";

export const metadata: Metadata = {
  title: "Experimental tools",
  description: "Secondary sandboxes: look up any Liquid-500 stock's Core rank or build your own strategy against the frozen Core control.",
  alternates: { canonical: "/tools" },
};

export default function ToolsPage() {
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium <span aria-hidden="true">/</span> Experimental tools</div>
        <h1>Put the model to work yourself</h1>
        <p className="research-lead">
          Two sandboxes built on the data the lab publishes. They are secondary to the research: useful for intuition, never evidence.
        </p>
        <p className="hub-status" role="status">
          <span><b>{latest.count}</b> stocks scored</span>
          <span>Last close <b>{formatDate(latest.date)}</b></span>
          <span>Model frozen since <b>{formatDate(latest.model.training_end)}</b></span>
        </p>
        <ul className="vt-tools">
          <li>
            <span className="vt-index">01</span>
            <div>
              <h2><Link href="/tools/ticker">Test a ticker</Link></h2>
              <p>Enter a symbol. See where the frozen Core model ranks it today, the signals behind that rank, and how its earlier forecasts for that stock turned out.</p>
            </div>
          </li>
          <li>
            <span className="vt-index">02</span>
            <div>
              <h2><Link href="/tools/strategy">Build a strategy</Link></h2>
              <p>Set the number of holdings, how often to rebalance and how much to invest, then compare your backtest with Core&apos;s rules on the same data. Exploratory only: it invites overfitting.</p>
            </div>
          </li>
        </ul>
        <p className="hp-note" style={{ marginTop: "1.5rem" }}>
          Research and education only. Nothing here is investment advice, and no tool places a trade.
        </p>
      </section>
    </main>
  );
}
