import Link from "next/link";
import Image from "next/image";
import fs from "node:fs";
import path from "node:path";

import HistoricalAccountChart from "@/components/historical-account-chart";
import { ComparisonTable, VerdictReasons, verdictHeadline, YearTable } from "@/components/verdict";
import type { PaperPortfolios } from "@/lib/paper-portfolios";
import { loadHypotheticalAccountSnapshot, loadReleaseSnapshot } from "@/lib/site-data";
import { formatDate } from "@/lib/format";
import { BUILD_TIME_MS, CONTACT_EMAIL, GITHUB_URL, ISSUES_URL, LINKEDIN_URL } from "@/lib/site-config";
import { buildVerdict, usd } from "@/lib/verdict";

// The nightly paper update failed from late October 2026 because a single bad
// price bar from Yahoo rejected the whole 500-stock download. Say so while the
// record still ends on the last good close.
const KNOWN_OUTAGE_LAST_CLOSE = "2026-10-06";

export default function HomePage() {
  const paper = JSON.parse(fs.readFileSync(path.join(process.cwd(), "public/data/paper_portfolios.json"), "utf8")) as PaperPortfolios;
  const release = loadReleaseSnapshot();
  const account = loadHypotheticalAccountSnapshot();
  const v = buildVerdict(account, release, paper);
  const pit = release.research.universe_comparison.find((row) => row.policy === "turnover_buffer_inverse_volatility_risk_scaled");

  const lastClose = paper.signal_date;
  const costBps = paper.transaction_cost_bps ?? 10;
  const daysSinceClose = lastClose ? Math.floor((BUILD_TIME_MS - new Date(`${lastClose}T00:00:00Z`).getTime()) / 86_400_000) : 0;
  const paused = daysSinceClose > 5;

  return (
    <main id="main-content" className="site-main hp">
      <section className="site-container hp-intro" aria-labelledby="home-title">
        <div>
          <h1 id="home-title">Salarium ranks 500 US stocks every 10 trading days and holds the top 10.</h1>
          <p>
            It is a student research project by Niall Gillen at Indiana University. The model, the backtest, 4 paper portfolios and every failed experiment are published here with the code. No real money is invested.
          </p>
          <div className="hp-actions">
            <Link className="button-primary" href="/research/performance">Read the full results</Link>
            <a className="button-secondary" href={GITHUB_URL} target="_blank" rel="noreferrer">Source code</a>
          </div>
        </div>
        <figure>
          <Image src="/salarium-roman-bust.png" alt="Ink drawing of a Roman bust in profile, the Salarium emblem" width={240} height={240} priority />
          <figcaption>The name comes from the Latin salarium, the allowance paid to Roman soldiers.</figcaption>
        </figure>
      </section>

      <section className="site-container hp-section" aria-labelledby="verdict-title">
        <h2 id="verdict-title">Did it work?</h2>
        <div className="hp-verdict">
          <div>
            <p className="hp-verdict-answer">{verdictHeadline(v)}</p>
            <VerdictReasons v={v} pit={pit} />
          </div>
          <div>
            <ComparisonTable v={v} />
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/research/performance">Year-by-year results, the risk rule and the method notes</Link></p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="history-title">
        <h2 id="history-title">$100,000 in the backtest, next to SPY</h2>
        <p className="hp-note">Hover or tap the chart to read any rebalance date. Both lines include dividends; Salarium also pays modeled trading costs. Taxes and market impact beyond those costs are left out.</p>
        <div className="hp-chart"><HistoricalAccountChart snapshot={account} /></div>
        <div className="hp-two" style={{ marginTop: "2rem" }}>
          <YearTable v={v} />
          <div>
            <h3>What the years show</h3>
            <p>
              The record is two different stories. In {v.losingYears.join(" and ")} the portfolio lost money while the market rose or fell less. From 2023 on, the same rules gained far more than the market in 3 straight years. A strategy whose result depends this much on which years you include needs a longer, out-of-sample record before anyone should trust it.
            </p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="how-title">
        <div className="hp-two">
          <div>
            <h2 id="how-title">How a portfolio is built</h2>
            <ol className="hp-steps">
              <li><b>Score.</b> A random-forest model, trained on 2018–2026 prices and frozen since August 2026, scores 500 liquid US stocks on how they are likely to rank against each other over the next 20 trading days. A score is a rank, not a price target.</li>
              <li><b>Pick.</b> The 10 highest-ranked stocks go in. A holding stays as long as it ranks in the top 15, which cuts trading.</li>
              <li><b>Weight.</b> Weights come 75% from a risk model (60-day covariance, so stocks that move together share a budget) and 25% from the score. No stock can be more than 18%.</li>
              <li><b>Scale.</b> When the portfolio&apos;s expected volatility is high, part of it moves to cash. In the backtest it was 53% invested on average.</li>
            </ol>
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/methodology">Every setting, and why it was chosen</Link></p>
          </div>
          <div>
            <h2>What was tried and dropped</h2>
            <p>Of the ideas tested on the same dates and costs, most did not make the cut. A broader universe of stocks as they were listed at the time weakened the signal. Holding 20 or 30 stocks lowered risk but lowered return faster. An oil hedge cut the drawdown but failed the recovery test.</p>
            <p className="hp-note"><Link href="/research/experiments">The full experiment log, including rejections</Link></p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" id="portfolios" aria-labelledby="paper-title">
        <h2 id="paper-title">The 4 paper portfolios</h2>
        <p>Each account started with {usd(paper.starting_capital)} on {formatDate(paper.launch_date ?? lastClose)} and follows its own published rules against the same market closes. There is no broker connection.</p>
        {paused && (
          <p className="hp-status" role="status">
            <b>Tracking is paused.</b> The last recorded close is {formatDate(lastClose)}.{" "}
            {lastClose === KNOWN_OUTAGE_LAST_CLOSE
              ? "After that date the nightly update failed: one bad price bar from the data provider rejected the whole 500-stock download, and a separate test failure blocked it before that. Both are fixed in this release. Missed days are not filled in afterwards, so the record restarts at the next close."
              : "Missed days are not filled in afterwards."}
            {" "}All 4 accounts show the same value because they opened on the same day and paid the same {costBps} basis-point entry cost; they only separate once later closes are recorded.
          </p>
        )}
        <table className="hp-accounts">
          <thead><tr><th scope="col">Account</th><th scope="col">Value</th><th scope="col">Rule</th><th scope="col">Status</th></tr></thead>
          <tbody>
            {paper.portfolios.map((portfolio) => {
              const last = portfolio.observations.at(-1);
              return (
                <tr key={portfolio.key}>
                  <td><Link href="/dashboard">{portfolio.name}</Link></td>
                  <td className="money">{usd(last?.nav ?? paper.starting_capital)}<small>{last ? `${formatDate(last.date)}, ${portfolio.observations.length} ${portfolio.observations.length === 1 ? "close" : "closes"}` : "not opened"}</small></td>
                  <td>{portfolio.description}</td>
                  <td>
                    {portfolio.experimental
                      ? "Rejected idea, tracked on purpose. The oil hedge failed its backtest, so it is not part of the model. It runs here to see whether that verdict holds on new data."
                      : portfolio.key === "drawdown"
                        ? "Candidate rule. Passed its backtest; not added to the model until it holds up on paper."
                        : "Active rules."}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/dashboard">Holdings, trades and costs for each account</Link> · <Link href="/research/courtroom">Why the oil hedge was rejected</Link></p>
      </section>

      <section className="site-container hp-section" aria-labelledby="more-title">
        <h2 id="more-title">Look closer</h2>
        <ul className="hp-links">
          <li><Link href="/replay">Past rebalances</Link><span>The rankings, holdings and limits the model had on each rebalance date.</span></li>
          <li><Link href="/dependencies">Where holdings overlap</Link><span>Holdings that rely on the same customers, suppliers or trends.</span></li>
          <li><Link href="/architecture">How the pipeline fits together</Link><span>From raw prices to a published portfolio, with the source file for each step.</span></li>
          <li><a href="/api/evidence-bundle" download>Download the research bundle</a><span>Model card, saved rebalances and the data behind each number on this page.</span></li>
        </ul>
      </section>

      <section className="site-container hp-section hp-contact" id="contact" aria-labelledby="contact-title">
        <h2 id="contact-title">Questions or corrections</h2>
        <p>I&apos;m Niall Gillen, a finance student at Indiana University&apos;s Kelley School of Business. If a number here looks wrong, or you want to talk through the method, get in touch.</p>
        <dl>
          {CONTACT_EMAIL && <><dt>Email</dt><dd><a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a></dd></>}
          <dt>LinkedIn</dt><dd><a href={LINKEDIN_URL} target="_blank" rel="noreferrer">linkedin.com/in/niallgillen</a></dd>
          <dt>Errors</dt><dd><a href={ISSUES_URL} target="_blank" rel="noreferrer">Open an issue on GitHub</a></dd>
        </dl>
      </section>
    </main>
  );
}
