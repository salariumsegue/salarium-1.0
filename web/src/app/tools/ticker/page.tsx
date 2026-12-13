import type { Metadata } from "next";
import Link from "next/link";

import TickerLookup from "./ticker-lookup";

export const metadata: Metadata = {
  title: "Test a ticker",
  description: "Any Liquid-500 stock's current rank from the frozen Core model, the signals behind it, and how earlier forecasts for it turned out.",
  alternates: { canonical: "/tools/ticker" },
};

export default function TickerPage() {
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit"><Link href="/tools">Try it</Link> <span aria-hidden="true">/</span> Test a ticker</div>
        <h1>Test a ticker</h1>
        <p className="research-lead">
          Enter any of the 500 stocks the model covers. You get today&apos;s rank from the frozen Core model, the eleven price signals it reads, and every earlier forecast for that stock next to what the stock actually did over the following 20 trading days.
        </p>
        <TickerLookup />
        <details className="vt-panel">
          <summary className="vt-label" style={{ cursor: "pointer" }}>Where these forecasts come from</summary>
          <p>
            <b>Frozen model</b> forecasts come from the Core model exactly as frozen on 10 June 2026, run on each close since then. None of those closes were in its training data. Forecasts before the nightly job started were scored after the fact from the same frozen file and are marked as backfilled in the data; newer ones are recorded each evening and never rewritten.
          </p>
          <p>
            <b>Walk-forward</b> forecasts, from 2021 to June 2026, come from refitting the same model once a year using only earlier data, with a 20-session gap so no training label overlaps the test year. They reproduce the method behind the published backtest; they are not the archived run itself.
          </p>
          <p>
            A single stock&apos;s record is noisy: a few dozen 20-day windows that overlap each other. Read it as a description, not as evidence the model works for that stock. The stock list is today&apos;s Liquid-500, so past results favour companies that survived.
          </p>
        </details>
      </section>
    </main>
  );
}
