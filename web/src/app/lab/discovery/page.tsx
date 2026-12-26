import "../study.css";
import "./discovery.css";
import fs from "node:fs";
import Link from "next/link";
import { GITHUB_URL } from "@/lib/site-config";
import { formatDate } from "@/lib/format";

export const metadata = {
  title: "Tested and rejected ideas",
  description: "The discovery engine's ledger: every machine-generated hypothesis, the attacks each one faced, and why most were rejected.",
};

type Attack = { name: string; passed: boolean; value: number | null; threshold: string; detail: string };
type StateResult = { months: number; mean_ic: number | null; t: number | null };
type Hypothesis = {
  controlled_by_state?: Record<string, StateResult>;
  id: string; name: string; generation: number; parent: string | null; role: string; rationale: string;
  trigger: string | null; family: string[]; ic: number | null; t: number | null; months: number; coverage: number;
  ic_by_year: Record<string, number>; attacks: Attack[]; failed: string[]; status: string;
  holdout: { ic_mean: number; t: number; months: number; passed: boolean; opened: string } | null;
};
type Generation = { generation: number; tested: number; best_t: number | null; best_t_to_date: number | null; survived: number; critical_t: number };
type Discovery = {
  generated: string; trials: number; critical_t: number; holdout_openings: number; promoted: number;
  protocol: { discovery: [string, string]; holdout: [string, string]; lag_days: number; budget_per_generation: number; holdout_rule: string; promotion: string };
  protocol_hash: string; generations: Generation[]; rejection_reasons: Record<string, number>; hypotheses: Hypothesis[];
  inputs?: { fetched: string; sec_status: string; sec_http: number; sec_bytes: number; sec_archive_modified: string;
    companies: number; fact_rows: number; tickers: number; cik_mapped: number; priced: number; prices_last: string;
    latest_filing: string; cash_flow_companies: number };
};
type Estimates = { snapshots: number; first: string | null; earliest_test: string | null;
  weeks: { date: string; tickers: number; upgrade_share_30d?: number | null }[] };
type Accounts = { accounts: { id: string; name: string; created: string; nav: number; since: string | null; positions: number; pending: boolean }[] };
type Universe = {
  last_snapshot: string; tickers_since_2010: number; unpriced_tickers: number; unpriced_examples: string[];
  removed_mapped_by_current_ticker: number;
  months: { date: string; members: number; priced: number; with_filings: number; with_outcome: number }[];
  survivorship: { months: number; pit_monthly: number; survivor_monthly: number; gap_annualized: number; note: string };
};

const ATTACKS: Record<string, string> = {
  coverage: "Too few stocks have the data",
  signal: "No reliable relationship with later returns",
  multiple_testing: "Not strong enough given how many ideas were tried",
  placebo: "No better than shuffled months",
  leave_one_year_out: "Depends on one year",
  factor_controls: "Explained by size, momentum, volatility or beta",
  filing_delay: "Disappears if filings are read later",
  costs_25bps: "Lost to trading costs at 25 bps",
  costs_50bps: "Lost to trading costs at 50 bps",
  survivorship: "Only works on companies that survived",
  ticker_mapping: "Sensitive to how old tickers were matched",
};

function read<T>(file: string): T | null {
  return fs.existsSync(file) ? (JSON.parse(fs.readFileSync(file, "utf8")) as T) : null;
}
const WORDS: [RegExp, string][] = [[/\b(?:rnd|rd)\b/g, "R&D"], [/\bfcf\b/g, "free cash flow"], [/\broa\b/g, "return on assets"]];
const pretty = (name: string) => WORDS.reduce((s, [re, w]) => s.replace(re, w), name);
const num = (v: number | null | undefined, d = 2) => (v == null ? "n/a" : v.toFixed(d));
const signed = (v: number | null | undefined, d = 3) => (v == null ? "n/a" : (v > 0 ? "+" : "") + v.toFixed(d));

type LearningRow = {
  generation: number; tested: number;
  median_t: number | null; median_factor_t: number | null; median_coverage: number | null;
  coverage_pass: number; factor_pass: number; cost_pass: number; cost_assessed: number;
  assessed: Record<string, number>;
};
type Learning = { memory: { generations: LearningRow[] } };

function GenerationLearning({ ledger }: { ledger: Discovery }) {
  const history = read<Learning>("public/data/discovery_learning.json")?.memory?.generations;
  if (!history?.length) return null;
  const rows = [...history].sort((a, b) => b.generation - a.generation);
  const latest = rows[0];
  // A partial or stale export must not describe a different batch of trials.
  if (rows.length !== ledger.generations.length || rows.some((r, i) => {
    const g = ledger.generations[ledger.generations.length - 1 - i];
    return r.generation !== g.generation || r.tested !== g.tested;
  })) return null;
  const ratio = (count: number, total: number) => total ? `${count}/${total}` : "—";
  const assessed = latest.assessed.coverage;
  return (
    <section aria-labelledby="learning-title" className="disc-learning">
      <h2 id="learning-title">What changed across generations?</h2>
      <p>
        {assessed ? <>In generation {latest.generation}, <strong>{latest.coverage_pass} of {assessed}</strong> ideas met the 50% stock coverage requirement. </> : null}
        A higher median score can reflect a different mix of ideas or better data coverage.
      </p>
      <table className="disc-history" aria-labelledby="learning-title">
        <caption>
          Coverage and t-scores are medians. Adjusted t controls for size, momentum, reversal, volatility and beta.
          Factors and costs show passes out of ideas assessed. Costs require passing at both 25 and 50 basis points.
        </caption>
        <thead><tr>
          <th scope="col">Gen.</th>
          <th scope="col">Coverage</th>
          <th scope="col">Raw t</th>
          <th scope="col"><abbr title="Factor-adjusted t-score">Adj. t</abbr></th>
          <th scope="col">Factors</th>
          <th scope="col">Costs</th>
        </tr></thead>
        <tbody>{rows.map(r => (
          <tr key={r.generation}>
            <th scope="row">{r.generation}</th>
            <td>{r.median_coverage == null ? "—" : <>
              <span className="disc-coverage" aria-hidden="true"><i style={{width: `${r.median_coverage * 100}%`}} /></span>
              {(r.median_coverage * 100).toFixed(1)}%
            </>}</td>
            <td>{num(r.median_t)}</td>
            <td>{num(r.median_factor_t)}</td>
            <td>{ratio(r.factor_pass, r.assessed.factor_controls)}</td>
            <td>{ratio(r.cost_pass, r.cost_assessed)}</td>
          </tr>
        ))}</tbody>
      </table>
    </section>
  );
}

function Membership({ u }: { u: Universe }) {
  const yearly = Object.values(
    u.months.reduce<Record<string, { y: string; m: number; p: number; n: number }>>((acc, r) => {
      const y = r.date.slice(0, 4);
      acc[y] ??= { y, m: 0, p: 0, n: 0 };
      acc[y].m += r.members; acc[y].p += r.priced; acc[y].n += 1;
      return acc;
    }, {}),
  );
  return (
    <div className="account-scroll" tabIndex={0} role="region" aria-label="Point-in-time membership coverage">
      <table className="cmp-table">
        <thead><tr><th>Year</th><th>Index members</th><th>With price history</th><th>Coverage</th></tr></thead>
        <tbody>{yearly.map((r) => (
          <tr key={r.y}><th scope="row">{r.y}</th><td>{Math.round(r.m / r.n)}</td><td>{Math.round(r.p / r.n)}</td>
            <td><span className="disc-meter"><i style={{ width: `${(100 * r.p) / r.m}%` }} /></span>{Math.round((100 * r.p) / r.m)}%</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export default function DiscoveryPage() {
  const d = read<Discovery>("public/data/discovery.json");
  const u = read<Universe>("public/data/universe_pit.json");
  const est = read<Estimates>("public/data/estimates_log.json");
  const acc = read<Accounts>("public/data/discovery_accounts.json");
  if (!d) {
    return <main id="main-content" className="site-main lab-report"><section className="page-section">
      <h1>Discovery engine</h1><p>The first research generation has not been published.</p></section></main>;
  }
  const ranked = [...d.hypotheses].sort((a, b) => (b.t ?? -99) - (a.t ?? -99));
  const survivors = d.hypotheses.filter((h) => h.failed.length === 0);
  const reasons = Object.entries(d.rejection_reasons);
  const most = reasons.length ? Math.max(...reasons.map(([, n]) => n)) : 1;
  const best = ranked[0];
  return (
    <main id="main-content" className="site-main lab-report">
      <section className="page-section">
        <div className="research-credit">Salarium / <Link href="/lab">Laboratory</Link> / Tested and rejected ideas</div>
        <h1>Can the lab find a signal that survives its own critic?</h1>
        <p className="research-lead">
          The lab uses prices, trading volume and SEC disclosures to propose new signals. It records each hypothesis before testing it.
          Every trial counts toward the statistical threshold, including failures.
        </p>

        <dl className="lab-summary">
          {[["Ideas tested", d.trials], ["Generations", d.generations.length], ["Bar after all trials", `t ≥ ${d.critical_t.toFixed(2)}`],
            ["Survived every attack", survivors.length], ["Holdout openings", d.holdout_openings], ["Promoted", d.promoted]].map(([label, value]) => (
            <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>

        <h2>Where things stand</h2>
        <p>
          {survivors.length === 0
            ? <>No idea has survived. The strongest so far, <strong>{pretty(best?.name ?? "")}</strong>, reached t = {num(best?.t)} against a bar of {d.critical_t.toFixed(2)}{best?.failed.length ? <>, and it failed on: {best.failed.map((f) => ATTACKS[f] ?? f).join("; ").toLowerCase()}.</> : "."}</>
            : <>{survivors.length} idea{survivors.length > 1 ? "s" : ""} survived every discovery-window attack and went to the sealed holdout. Results are listed below. A holdout pass opens a new paper account.</>}
          {" "}The search uses {formatDate(d.protocol.discovery[0])} to {formatDate(d.protocol.discovery[1])}. Results from {formatDate(d.protocol.holdout[0])} onward stay sealed until an idea passes every attack.
        </p>

        <p className="hp-note"><Link href="/lab#generations">How close each generation came to the bar</Link> · <Link href="/methodology#standards">The statistical standards</Link></p>

        <GenerationLearning ledger={d} />

        <h2>Why ideas were rejected</h2>
        <ul className="disc-reasons">{reasons.map(([k, n]) => (
          <li key={k}><span>{ATTACKS[k] ?? k}</span><b>{n}</b><i style={{ width: `${(100 * n) / most}%` }} /></li>
        ))}</ul>

        <h2>Every idea tested</h2>
        <p>Ranked by strength in the search window. Open an idea to see each attack, its threshold and the year-by-year correlation.</p>
        <div className="disc-list">
          {ranked.map((h) => (
            <details key={h.id} className="disc-item">
              <summary>
                <span className="disc-name">{pretty(h.name)}<small>Generation {h.generation} · {h.role}</small></span>
                <span className="disc-stat">IC {signed(h.ic)}</span>
                <span className="disc-stat">t {num(h.t)}</span>
                <span className={`disc-status disc-${h.status.replace(/\s+/g, "-")}`}>{h.status}</span>
              </summary>
              <p>{h.rationale}{h.trigger && h.parent ? <> Proposed after the adversary flagged <em>{(ATTACKS[h.trigger] ?? h.trigger).toLowerCase()}</em> on {h.parent}.</> : null}</p>
              <table className="cmp-table disc-attacks">
                <thead><tr><th>Attack</th><th>Result</th><th>Value</th><th>Needed</th></tr></thead>
                <tbody>{h.attacks.map((a) => (
                  <tr key={a.name}><th scope="row">{ATTACKS[a.name] ?? a.name}<small>{a.detail}</small></th>
                    <td className={a.passed ? "disc-pass" : "disc-fail"}>{a.passed ? "Survived" : "Failed"}</td>
                    <td>{num(a.value, 3)}</td><td>{a.threshold}</td></tr>
                ))}</tbody>
              </table>
              <p className="hp-note">Rank IC by year: {Object.entries(h.ic_by_year).map(([y, v]) => `${y} ${signed(v)}`).join(" · ")}. Coverage {Math.round(h.coverage * 100)}% of members over {h.months} months. ID {h.id}.</p>
              {h.controlled_by_state?.high_volatility && h.controlled_by_state?.low_volatility && (
                <p className="hp-note">
                  After factor controls, mean rank IC was {signed(h.controlled_by_state.high_volatility.mean_ic)} in
                  {" "}{h.controlled_by_state.high_volatility.months} high-volatility months and
                  {" "}{signed(h.controlled_by_state.low_volatility.mean_ic)} in
                  {" "}{h.controlled_by_state.low_volatility.months} quieter months.
                  These comparisons do not change the verdict.
                </p>
              )}
              {h.holdout && <p><strong>Sealed holdout:</strong> IC {signed(h.holdout.ic_mean)}, t {num(h.holdout.t)} over {h.holdout.months} months. {h.holdout.passed ? "Passed. A new paper account was opened." : "Failed."}</p>}
            </details>
          ))}
        </div>

        {u && <>
          <h2>Point-in-time stock universe</h2>
          <p>
            Each month uses the S&P 500 members on that date, from dated composition records through {formatDate(u.last_snapshot)}.
            Of {u.tickers_since_2010} tickers that were members at some point since 2010, {u.unpriced_tickers} have no free price history,
            mostly companies that were acquired or went bankrupt. The table shows how much of the true index each month covers.
          </p>
          <Membership u={u} />
          <p>
            Testing on today&apos;s members instead adds about <strong>{(u.survivorship.gap_annualized * 100).toFixed(1)}% a year</strong> to
            an equal-weight portfolio ({u.survivorship.months} months). {u.survivorship.note}
          </p>
        </>}

        {d.inputs && <>
          <h2>Financial statement feed</h2>
          <p>
            The engine reads the SEC&apos;s nightly Company Facts archive in one request. The last download returned HTTP {d.inputs.sec_http} with{" "}
            {(d.inputs.sec_bytes / 1e9).toFixed(2)} GB. It covered {d.inputs.companies} companies, {d.inputs.cash_flow_companies} of which report
            operating cash flow, with {d.inputs.fact_rows.toLocaleString("en-US")} facts. The latest filing in the sample is from {formatDate(d.inputs.latest_filing)}.
            {" "}{d.inputs.tickers - d.inputs.cik_mapped} former members could not be matched to SEC filings by ticker.
          </p>
        </>}

        <h2>Experimental paper accounts</h2>
        <p>
          An idea that survives every attack and then passes the sealed holdout gets its own $100,000 paper account automatically.
          It holds the top 20 S&amp;P 500 members by its signal, rebalances monthly at the next close and pays 10 bps per dollar traded.
          These accounts are separate from Core and the four governed accounts, and they never trade real money.
        </p>
        {acc && acc.accounts.length > 0 ? (
          <div className="account-scroll" tabIndex={0} role="region" aria-label="Experimental paper accounts">
            <table className="cmp-table">
              <thead><tr><th>Idea</th><th>Created</th><th>Value</th><th>Positions</th></tr></thead>
              <tbody>{acc.accounts.map((a) => (
                <tr key={a.id}><th scope="row">{pretty(a.name)}</th><td>{formatDate(a.created.slice(0, 10))}</td>
                  <td>${a.nav.toLocaleString("en-US", { maximumFractionDigits: 0 })}</td><td>{a.pending ? "First trade at next close" : a.positions}</td></tr>
              ))}</tbody>
            </table>
          </div>
        ) : <p>No idea has qualified yet.</p>}

        <h2>Earnings revisions, recorded going forward</h2>
        <p>
          There is no free, dated history of analyst estimates, so this signal cannot be tested on the past.
          Each week the lab saves the consensus earnings trend and the count of upward and downward revisions for every current member.
          {est && est.snapshots > 0
            ? <> {est.snapshots} weekly snapshot{est.snapshots > 1 ? "s" : ""} so far, starting {formatDate(est.first!)}, covering {est.weeks[est.weeks.length - 1].tickers} companies in the latest week.
                {" "}The earliest test date is {formatDate(est.earliest_test!)}, after a full year of outcomes has settled.</>
            : <> The first snapshot is pending.</>}
        </p>

        <details className="study-notes">
          <summary>Rules the engine cannot change</summary>
          <p>Each idea is written to an append-only ledger before it is scored. Edited entries stop the run. A filing counts from the day after the SEC filing date. Each fiscal period keeps its first reported value, so later restatements cannot leak back.</p>
          <p>The generator sees only search-window results and the adversary&apos;s reasons. It never sees holdout results. From generation 7, research agents use earlier failures and data availability to propose new interactions. Decision trees train on outcomes that settled before each annual fit. High volatility means 21-session SPY volatility exceeded its preceding 252-session median. {d.protocol.holdout_rule}</p>
          <p>The multiple-testing bar is a Bonferroni correction across every idea ever tried, with a floor of t = 3.0. A holdout pass opens a new $100,000 paper account automatically; a release still needs 12 months of paper record and human approval. The frozen Core model and the registered oil study are untouched.</p>
          <p>Known limits: free price data misses most delisted companies. Insider trades come from SEC quarterly data sets, which lag by a few months. Former members are matched to filings by today&apos;s ticker. There are no sector controls. Signals cover large US companies only.</p>
          <p>Protocol {d.protocol_hash.slice(0, 12)} · Published {d.generated.slice(0, 16).replace("T", " ")} UTC</p>
        </details>
        <p className="study-links">
          <a href={GITHUB_URL + "/blob/main/lab/discovery/protocol.json"}>Protocol</a>
          <a href={GITHUB_URL + "/tree/main/discovery_ledger"}>Ledger</a>
          <a href={GITHUB_URL + "/blob/main/lab/discovery/adversary.py"}>Adversary code</a>
          <a href={GITHUB_URL + "/blob/main/docs/generation7.md"}>Generation 7 methods</a>
          <a href="/data/discovery.json">Data</a>
        </p>
      </section>
    </main>
  );
}
