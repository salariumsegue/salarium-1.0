import Link from "next/link";
import Image from "next/image";
import fs from "node:fs";
import path from "node:path";

import discovery from "../../public/data/discovery.json";
import HistoricalAccountChart from "@/components/historical-account-chart";
import { ComparisonTable, YearTable } from "@/components/verdict";
import type { PaperPortfolios } from "@/lib/paper-portfolios";
import { formatDate } from "@/lib/format";
import { BUILD_TIME_MS, CONTACT_EMAIL, GITHUB_URL, ISSUES_URL, LINKEDIN_URL } from "@/lib/site-config";
import { buildVerdict, pct, usd } from "@/lib/verdict";

// Plain names for the attacks an idea can fail, worst first in the table.
const ATTACK_NAMES: Record<string, string> = {
  coverage: "too few stocks have the data",
  signal: "no reliable link to later returns",
  multiple_testing: "not strong enough for the number of ideas tried",
  placebo: "no better than shuffled months",
  leave_one_year_out: "depends on one year",
  factor_controls: "explained by known factors",
  filing_delay: "disappears if filings are read later",
  costs_25bps: "lost to trading costs",
  costs_50bps: "lost to trading costs",
  survivorship: "only works on survivors",
  ticker_mapping: "sensitive to old ticker matching",
};

const WORDS: [RegExp, string][] = [[/\brnd\b/gi, "R&D"], [/\bfcf\b/gi, "free cash flow"], [/\broa\b/gi, "return on assets"], [/\bcapex\b/gi, "capital spending"]];
const pretty = (name: string) => WORDS.reduce((text, [pattern, word]) => text.replace(pattern, word), name);

export default function HomePage() {
  const paper = JSON.parse(fs.readFileSync(path.join(process.cwd(), "public/data/paper_portfolios.json"), "utf8")) as PaperPortfolios;
  const v = buildVerdict(paper);

  const lastClose = paper.signal_date;
  const daysSinceClose = lastClose ? Math.floor((BUILD_TIME_MS - new Date(`${lastClose}T00:00:00Z`).getTime()) / 86_400_000) : 0;
  const paused = daysSinceClose > 5;

  const latestGeneration = Math.max(...discovery.hypotheses.map((h) => h.generation));
  const recentIdeas = [...discovery.hypotheses]
    .sort((a, b) => b.generation - a.generation || Math.abs(b.t ?? 0) - Math.abs(a.t ?? 0))
    .slice(0, 6);
  const best = discovery.hypotheses.reduce((top, h) => (Math.abs(h.t ?? 0) > Math.abs(top.t ?? 0) ? h : top), discovery.hypotheses[0]);

  return (
    <main id="main-content" className="site-main hp">
      <section className="site-container hp-intro hp-console" aria-labelledby="home-title">
        <div>
          <div className="research-credit">Salarium 2.0 <span aria-hidden="true">/</span> open research lab</div>
          <h1 id="home-title">Testing stock ideas in public</h1>
          <p>Every week Salarium proposes new ways to pick stocks, then attacks each one with tests built to kill it. Every idea is logged before its result is known. Survivors get a paper account. Failures stay on the record.</p>
          <div className="hp-actions">
            <Link className="button-primary" href="/lab">Enter the lab</Link>
            <Link className="button-secondary" href="/lab/discovery">Every idea tested</Link>
          </div>
        </div>
        <figure>
          <Image src="/salarium-roman-bust.png" alt="Ink drawing of a Roman bust in profile, the Salarium emblem" width={432} height={432} priority />
        </figure>
        <dl className="hp-telemetry" aria-label="Lab status">
          <div><dt className="live">Ideas tested</dt><dd>{discovery.trials}<small>{latestGeneration + 1} generations</small></dd></div>
          <div><dt>Passed</dt><dd>{discovery.promoted}<small>holdout opened {discovery.holdout_openings}×</small></dd></div>
          <div><dt>Bar to pass</dt><dd>t {discovery.critical_t.toFixed(2)}<small>best so far t {(best.t ?? 0).toFixed(2)}</small></dd></div>
          <div><dt>Last run</dt><dd>{formatDate(discovery.generated.slice(0, 10)).replace(/, \d{4}$/, "")}<small>weekly, Saturdays</small></dd></div>
        </dl>
      </section>

      <section className="site-container hp-section" aria-labelledby="record-title">
        <span className="hp-kicker">Live record</span>
        <h2 id="record-title">Latest ideas and their fate</h2>
        <div className="account-scroll" role="region" aria-label="Latest ideas" tabIndex={0}>
          <table className="cmp-table portfolio-index">
            <caption>The most recent ideas, newest generation first. The bar rises with every idea tried, so a result has to beat chance across the whole search, not just once.</caption>
            <thead><tr><th scope="col">Idea</th><th scope="col">Generation</th><th scope="col">t</th><th scope="col">Outcome</th></tr></thead>
            <tbody>
              {recentIdeas.map((idea) => (
                <tr key={idea.id}>
                  <th scope="row">{pretty(idea.name)}<small>{idea.rationale}</small></th>
                  <td>{idea.generation}{idea.generation === latestGeneration ? " (latest)" : ""}</td>
                  <td>{idea.t == null ? "n/a" : idea.t.toFixed(2)}</td>
                  <td>{idea.status === "rejected" ? <><span className="status-word" data-tone="bad">Rejected</span><small>{idea.failed.length} of {idea.attacks.length} attacks failed, including: {ATTACK_NAMES[idea.failed[0]] ?? idea.failed[0]}</small></> : <span className="status-word" data-tone="good">{idea.status}</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="method-title">
        <div className="hp-two">
          <div>
            <span className="hp-kicker">Protocol</span>
            <h2 id="method-title">How an idea is tested</h2>
            <ol className="hp-steps">
              <li><b>Propose.</b> Up to {discovery.protocol.budget_per_generation} ideas a week from SEC financials, prices and index membership, each written down with its reason before any test runs.</li>
              <li><b>Attack.</b> {discovery.protocol.discovery[0].slice(0, 4)}–{discovery.protocol.discovery[1].slice(0, 4)} data only. Placebo months, factor controls, filing delays, costs and survivorship each get a chance to kill it.</li>
              <li><b>Holdout.</b> A survivor opens the sealed {discovery.protocol.holdout[0].slice(0, 4)}–{discovery.protocol.holdout[1].slice(0, 4)} period once. Opened {discovery.holdout_openings} times so far.</li>
              <li><b>Paper.</b> A holdout pass opens a $100,000 paper account automatically. A year of paper record and a human decision come before any release.</li>
            </ol>
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/lab/runs">The weekly schedule</Link> · <Link href="/lab/data">Data sources, including insider buying and filing language</Link></p>
          </div>
          <div>
            <span className="hp-kicker">Origin</span>
            <h2>Why a lab</h2>
            <p>The lab grew out of its first experiment. Salarium 1.0, the Core model, beat SPY in a backtest, but with a much deeper drawdown, and later tests found little evidence that its ranking added anything beyond momentum and volatility.</p>
            <p style={{ marginTop: "1rem" }}>So Core is frozen and kept running as the control. Every new idea has to do better than chance, and better than Core, in the open.</p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="verdict-title">
        <div className="hp-verdict">
          <div>
            <p className="research-credit">The first experiment <span aria-hidden="true">/</span> the control</p>
            <h2 id="verdict-title">Core: higher returns, twice the drawdown</h2>
            <p className="result-lead">The Core backtest earned {pct(v.salarium.annualReturn)} a year after costs. At its worst, the account lost {pct(Math.abs(v.salarium.maxDrawdown))} from its peak.</p>
            <p>The corrected test ends June 18, 2026. SPY earned {pct(v.spy.annualReturn)} annually with a {v.spy.sharpe > v.salarium.sharpe ? "higher" : "lower"} Sharpe ratio. The stock universe still favors survivors.</p>
            <Link className="close-link" href="#portfolios">Paper record · {v.forward.closes} {v.forward.closes === 1 ? "close" : "closes"}{lastClose && ` through ${formatDate(lastClose)}`} ↘</Link>
          </div>
          <div>
            <ComparisonTable v={v} />
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/core">About the Core model</Link> · <Link href="/core/results">Full results and limitations</Link></p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" aria-labelledby="history-title">
        <h2 id="history-title">Core: growth of $100,000</h2>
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

      <section className="site-container hp-section" id="portfolios" aria-labelledby="paper-title">
        <h2 id="paper-title">Core on paper</h2>
        <p>Core and three variants started with {usd(paper.starting_capital)} each on {formatDate(paper.launch_date ?? lastClose)} and follow their own published rules against the same market closes. There is no broker connection. Accounts the lab opens will appear on the <Link href="/portfolios">paper portfolios page</Link>.</p>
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
        <h2 id="more-title">More from the record</h2>
        <ul className="hp-links">
          <li><Link href="/research/experiments">The experiment log</Link><span>Every design test on Core, including the rejections: wider portfolios, a broader universe, the oil hedge.</span></li>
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
