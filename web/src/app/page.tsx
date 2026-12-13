import Link from "next/link";
import Image from "next/image";
import fs from "node:fs";
import path from "node:path";

import ai from "../../public/data/ai_buildout_research.json";
import attribution from "../../public/data/attribution.json";
import discovery from "../../public/data/discovery.json";
import HistoricalAccountChart from "@/components/historical-account-chart";
import { ComparisonTable } from "@/components/verdict";
import type { PaperPortfolios } from "@/lib/paper-portfolios";
import { formatDate } from "@/lib/format";
import { ACCOUNT_REGISTRY } from "@/lib/navigation";
import { BUILD_TIME_MS, GITHUB_URL } from "@/lib/site-config";
import { buildVerdict, pct } from "@/lib/verdict";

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

  const latest = discovery.generations.at(-1);
  const best = discovery.hypotheses.reduce((top, h) => (Math.abs(h.t ?? 0) > Math.abs(top.t ?? 0) ? h : top), discovery.hypotheses[0]);
  const survivors = discovery.hypotheses.filter((h) => h.failed.length === 0).length;
  const aiPassed = ai.gates.filter((gate) => gate.passed).length;
  const accounts = ACCOUNT_REGISTRY.accounts.length;

  return (
    <main id="main-content" className="site-main hp">
      <section className="site-container hp-intro hp-console" aria-labelledby="home-title">
        <div>
          <div className="research-credit">Salarium <span aria-hidden="true">/</span> open quantitative research lab</div>
          <h1 id="home-title">Testing stock ideas in public</h1>
          <p>Salarium proposes new ways to pick stocks every week and attacks each one with tests built to kill it. Every idea is logged before its result is known, failures stay on the record, and the frozen Core model is the control every idea must beat.</p>
          <div className="hp-actions">
            <Link className="button-primary" href="/lab">Enter the laboratory</Link>
            <Link className="button-secondary" href="/core/results">See the performance</Link>
          </div>
        </div>
        <figure>
          <Image src="/salarium-roman-bust.png" alt="Ink drawing of a Roman bust in profile, the Salarium emblem" width={432} height={432} priority />
        </figure>
      </section>

      <section className="site-container hp-section" id="status" aria-labelledby="status-title">
        <span className="hp-kicker">Research status</span>
        <h2 id="status-title">Where the research stands</h2>
        <dl className="hp-telemetry" aria-label="Research status">
          <div><dt className="live">Hypotheses tested</dt><dd>{discovery.trials}<small>{discovery.generations.length} generations, last {formatDate(discovery.generated.slice(0, 10)).replace(/, \d{4}$/, "")}</small></dd></div>
          <div><dt>Surviving signals</dt><dd>{survivors}<small>{discovery.promoted} passed the sealed holdout</small></dd></div>
          <div><dt>Threshold</dt><dd>t {discovery.critical_t.toFixed(2)}<small>best so far t {(best.t ?? 0).toFixed(2)}</small></dd></div>
          <div><dt>Forward validation</dt><dd>{attribution.independent}/{attribution.required}<small>independent tests settled, {attribution.pending} pending</small></dd></div>
        </dl>
        <p className="hp-note" style={{ marginTop: "1rem" }}>The threshold rises with every idea tried, so a result has to beat chance across the whole search. <Link href="/lab/discovery">Every hypothesis and why it was rejected</Link></p>
      </section>

      <section className="site-container hp-section" id="performance" aria-labelledby="performance-title">
        <span className="hp-kicker">Performance</span>
        <h2 id="performance-title">Core: growth of $100,000</h2>
        <p className="result-lead">The Core backtest earned {pct(v.salarium.annualReturn)} a year after costs, with {pct(v.salarium.volatility)} volatility and a Sharpe ratio of {v.salarium.sharpe.toFixed(2)}. At its worst it lost {pct(Math.abs(v.salarium.maxDrawdown))} from its peak, against {pct(Math.abs(v.spy.maxDrawdown))} for SPY.</p>
        <div className="hp-chart"><HistoricalAccountChart /></div>
        <div className="hp-two" style={{ marginTop: "2rem" }}>
          <ComparisonTable v={v} />
          <div>
            <h3>Live paper tracking</h3>
            <p>{accounts} paper accounts follow published rules against real closes, with no broker and no real money.</p>
            <p className={paused ? "hp-status" : "hp-note"} role="status">
              <b>{paused ? "Update overdue" : "Latest recorded close"}</b> · {formatDate(lastClose)}, {v.forward.closes} {v.forward.closes === 1 ? "close" : "closes"} since {formatDate(paper.launch_date ?? lastClose)}.
            </p>
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/portfolios">All paper portfolios</Link> · <Link href="/core/results">Year-by-year results and limitations</Link></p>
          </div>
        </div>
      </section>

      <section className="site-container hp-section" id="findings" aria-labelledby="findings-title">
        <span className="hp-kicker">Latest findings</span>
        <h2 id="findings-title">What held up and what did not</h2>
        <ul className="hp-links">
          <li>
            <Link href="/lab/discovery">{latest ? `Generation ${latest.generation}: ${latest.survived} of ${latest.tested} ideas survived` : "No generation yet"}</Link>
            <span>The closest idea so far, {pretty(best.name)}, reached t = {(best.t ?? 0).toFixed(2)} against a bar of {discovery.critical_t.toFixed(2)}{best.failed.length ? <> and was rejected: {ATTACK_NAMES[best.failed[0]] ?? best.failed[0]}</> : <>; status: {best.status}</>}.</span>
          </li>
          <li>
            <a href={GITHUB_URL + "/blob/main/docs/attribution-dec2026.md"}>Core&apos;s edge came from sizing, not ranking</a>
            <span>Holding the same stocks, the score blend earned {pct(v.salarium.annualReturn, 2)} a year and risk weights alone {pct(v.signalOff.annualReturn, 2)}. After adjusting for momentum and volatility, little evidence of predictive power remained.</span>
          </li>
          <li>
            <Link href="/research/ai-buildout">The AI infrastructure thesis was not promoted</Link>
            <span>A rules-based version, tested on point-in-time data against SMH, passed {aiPassed} of {ai.gates.length} frozen gates. It is kept on paper as a thematic test.</span>
          </li>
        </ul>
      </section>

      <section className="site-container hp-section" id="integrity" aria-labelledby="integrity-title">
        <span className="hp-kicker">Research integrity</span>
        <h2 id="integrity-title">How the results are checked, and what they cannot show</h2>
        <div className="hp-two">
          <div>
            <h3>Independent validation</h3>
            <p>Ideas are developed on {discovery.protocol.discovery[0].slice(0, 4)}–{discovery.protocol.discovery[1].slice(0, 4)} data and must pass a sealed {discovery.protocol.holdout[0].slice(0, 4)}–{discovery.protocol.holdout[1].slice(0, 4)} holdout. A separate audit pins each dated forecast by hash and scores it once the outcome settles.</p>
            <p style={{ marginTop: "1rem" }}>Only the weekly discovery engine can open a paper account, and only after every test and the holdout. The machine-learning models and symbolic search are exploratory and cannot.</p>
          </div>
          <div>
            <h3>Known limitations</h3>
            <p>Core&apos;s universe favors stocks that survived to today, and its results are a backtest, not a track record. Many delisted companies have no free price history. Repeated searches reuse the same development years.</p>
            <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/methodology">Methodology and statistical standards</Link> · <Link href="/disclosures">Disclosures</Link> · <a href={GITHUB_URL} target="_blank" rel="noreferrer">Code and data on GitHub</a></p>
          </div>
        </div>
      </section>
    </main>
  );
}
