import Link from "next/link";
import Image from "next/image";
import fs from "node:fs";
import path from "node:path";

import HistoricalAccountChart from "@/components/historical-account-chart";
import { ComparisonTable, YearTable } from "@/components/verdict";
import type { PaperPortfolios } from "@/lib/paper-portfolios";
import { formatDate } from "@/lib/format";
import { BUILD_TIME_MS, CONTACT_EMAIL, GITHUB_URL, ISSUES_URL, LINKEDIN_URL } from "@/lib/site-config";
import { buildVerdict, pct, usd } from "@/lib/verdict";

export default function HomePage() {
  const paper = JSON.parse(fs.readFileSync(path.join(process.cwd(), "public/data/paper_portfolios.json"), "utf8")) as PaperPortfolios;
  const v = buildVerdict(paper);

  const lastClose = paper.signal_date;
  const daysSinceClose = lastClose ? Math.floor((BUILD_TIME_MS - new Date(`${lastClose}T00:00:00Z`).getTime()) / 86_400_000) : 0;
  const paused = daysSinceClose > 5;

  return (
    <main id="main-content" className="site-main hp">
      <section className="site-container hp-intro" aria-labelledby="home-title">
        <div>
          <div className="research-credit">Equity research <span aria-hidden="true">/</span> Niall Gillen, Indiana University</div>
          <h1 id="home-title">Can ten stocks beat the S&amp;P 500?</h1>
          <p>Every ten trading days, Salarium ranks a universe of 500 US stocks and builds a ten-stock portfolio. Follow the historical test and the paper accounts as new prices arrive.</p>
          <div className="hp-actions">
            <Link className="button-primary" href="/core/results">Explore results</Link>
            <a className="button-secondary" href={GITHUB_URL} target="_blank" rel="noreferrer">Source code</a>
          </div>
        </div>
        <figure>
          <Image src="/salarium-roman-bust.png" alt="Ink drawing of a Roman bust in profile, the Salarium emblem" width={240} height={240} priority />

        </figure>
      </section>

      <section className="site-container hp-section" aria-labelledby="verdict-title">
        <div className="hp-verdict">
          <div>
            <h2 id="verdict-title">Higher returns, twice the drawdown</h2>
            <p className="result-lead">The backtest earned {pct(v.salarium.annualReturn)} a year after costs. At its worst, the account lost {pct(Math.abs(v.salarium.maxDrawdown))} from its peak.</p>
            <p>The corrected test ends June 18, 2026. SPY earned {pct(v.spy.annualReturn)} annually with a higher Sharpe ratio. The stock universe still favors survivors.</p>
            <Link className="close-link" href="#portfolios">Paper record · {v.forward.closes} {v.forward.closes === 1 ? "close" : "closes"}{lastClose && ` through ${formatDate(lastClose)}`} ↘</Link>
          </div>
          <div>
            <ComparisonTable v={v} />
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/core/results">Review the evidence and limitations</Link></p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="history-title">
        <h2 id="history-title">Growth of $100,000</h2>
        <div className="hp-chart"><HistoricalAccountChart /></div>
        <h3 style={{ marginTop: "2rem" }}>Historical test through June 18, 2026</h3>
        <div className="hp-two" style={{ marginTop: "1rem" }}>
          <YearTable v={v} />
          <div>
            <h3>How much did the score matter?</h3>
            <p>Across all {v.period.rebalances} rebalances, the two weighting rules held the same stocks. Annualized returns were {pct(v.salarium.annualReturn, 2)} with the blend and {pct(v.signalOff.annualReturn, 2)} using risk weights alone.</p>
            <p>That comparison isolates sizing. In a separate test, adjusting for momentum and volatility left little evidence of predictive power.</p>
            <a href={GITHUB_URL + "/blob/main/docs/attribution-dec2026.md"}>Read the ranking test</a>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="how-title">
        <div className="hp-two">
          <div>
            <h2 id="how-title">How a portfolio is built</h2>
            <ol className="hp-steps">
              <li><b>Score.</b> A random-forest model, trained on 2018–2026 prices and frozen since August 2026, scores 500 liquid US stocks on how they are likely to rank against each other over the next 20 trading days. The score determines rank.</li>
              <li><b>Pick.</b> The 10 highest-ranked stocks go in. A holding stays as long as it ranks in the top 15, which cuts trading.</li>
              <li><b>Weight.</b> Weights come 75% from a risk model (60-day covariance, so stocks that move together share a budget) and 25% from the score. No stock can be more than 18%.</li>
              <li><b>Scale.</b> The historical regime rule averaged 53% in equities. The daily simulation uses a neutral 75% target.</li>
            </ol>
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/methodology">Every setting, and why it was chosen</Link></p>
          </div>
          <div>
            <h2>Which rules fell short?</h2>
            <p>Of the ideas tested on the same dates and costs, most did not make the cut. A broader universe of stocks as they were listed at the time weakened the signal. Holding 20 or 30 stocks lowered risk but lowered return faster. An oil hedge cut the drawdown but failed the recovery test.</p>
            <p className="hp-note"><Link href="/research/experiments">The full experiment log, including rejections</Link></p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" id="portfolios" aria-labelledby="paper-title">
        <h2 id="paper-title">Paper portfolios</h2>
        <p>Each account started with {usd(paper.starting_capital)} on {formatDate(paper.launch_date ?? lastClose)} and follows its own published rules against the same market closes. There is no broker connection.</p>
        <p className={paused ? "hp-status" : "hp-note"} role="status">
          <b>{paused ? "Update overdue" : "Latest recorded close"}</b> · {formatDate(lastClose)}. Missing closes stay blank. Returns across a gap span the entire interval.
        </p>
        <div className="account-scroll" role="region" aria-label="Paper account comparison" tabIndex={0}>
        <table className="hp-accounts">
          <thead><tr><th scope="col">Account</th><th scope="col">Value</th><th scope="col">Rule</th><th scope="col">Status</th></tr></thead>
          <tbody>
            {paper.portfolios.map((portfolio) => {
              const last = portfolio.observations.at(-1);
              return (
                <tr key={portfolio.key}>
                  <td><Link href="/portfolios">{portfolio.name}</Link></td>
                  <td className="money">{usd(last?.nav ?? paper.starting_capital)}<small>{last ? `${formatDate(last.date)}, ${portfolio.observations.length} ${portfolio.observations.length === 1 ? "close" : "closes"}` : "not opened"}</small></td>
                  <td>{portfolio.description}</td>
                  <td>
                    {portfolio.experimental
                      ? "Experimental. Missed the recovery target."
                      : portfolio.key === "drawdown"
                        ? "Under evaluation."
                        : "Active rules."}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        </div>
        <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/portfolios/core">Holdings, trades and costs for each account</Link> · <Link href="/research/courtroom">Why the oil hedge was rejected</Link></p>
      </section>

      <section className="site-container hp-section" aria-labelledby="more-title">
        <h2 id="more-title">More research</h2>
        <ul className="hp-links">
          <li><Link href="/lab">Research lab</Link><span>Salarium 2.0: new ideas generated and attacked every week, with a paper account for any that survive.</span></li>
          <li><Link href="/core/rebalances">Past rebalances</Link><span>The rankings, holdings and limits the model had on each rebalance date.</span></li>
          <li><Link href="/research/ai-buildout">The AI build-out test</Link><span>How the exposure rule limited participation in the semiconductor rally.</span></li>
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
