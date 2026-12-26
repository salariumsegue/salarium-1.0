import Link from "next/link";

import attribution from "../../../public/data/attribution.json";
import discovery from "../../../public/data/discovery.json";
import { GITHUB_URL } from "@/lib/site-config";

// The one place the research process is explained in full. Other pages give a
// sentence and link here.
const yr = (date: string) => date.slice(0, 4);

// Which pipelines can open a paper account. Only the weekly discovery engine
// can; it was approved to do so on 2026-12-13 and is implemented in
// lab/discovery/accounts.py. Everything else is exploratory.
export const PIPELINES = [
  {
    name: "Discovery engine",
    where: "Weekly signal tests",
    opens: true,
    rule: "Opens a new $100,000 paper account automatically, only for an idea that passes all historical tests and the sealed holdout. It never changes Core or the existing accounts, and a release still needs 12 months of paper record and a human decision.",
  },
  {
    name: "Research intelligence",
    where: "Machine-learning models, sector and regime comparisons",
    opens: false,
    rule: "Exploratory. Reuses development years and has no promotion authority.",
  },
  {
    name: "Symbolic formula search",
    where: "Genetic programming over financial ratios",
    opens: false,
    rule: "Exploratory. Winners carry no significance claim and cannot open accounts.",
  },
  {
    name: "Forward forecast study",
    where: "Frozen protocol, scored by an independent audit",
    opens: false,
    rule: "Scores dated forecasts and a fixed set of comparison accounts registered with the study. No result opens a new account or promotes a model.",
  },
  {
    name: "Strategy builder",
    where: "Visitor tool",
    opens: false,
    rule: "Exploratory simulations use the same market history for every combination of settings.",
  },
];

export default function ResearchStandards() {
  const unpriced = discovery.inputs.tickers - discovery.inputs.priced;

  return (
    <>
      <section id="standards" className="rs-section" aria-labelledby="standards-title">
        <h2 id="standards-title">Statistical standards</h2>
        <ul className="hp-links">
          <li><b>Preregistration</b><span>Every idea is written to an append-only ledger with its reason before any result is seen. Failures are never removed.</span></li>
          <li><b>Multiple testing</b><span>We apply a Bonferroni correction across {discovery.trials} trials with a minimum t-score of 3.0. The current threshold is {discovery.critical_t.toFixed(2)}.</span></li>
          <li><b>Robustness checks</b><span>Placebo months, leave-one-year-out, factor controls, filing delays, 25 and 50 bp trading costs, survivorship and ticker mapping. Failing any one rejects the idea.</span></li>
          <li><b>A sealed holdout</b><span>Ideas are developed on {yr(discovery.protocol.discovery[0])}–{yr(discovery.protocol.discovery[1])} data. The {yr(discovery.protocol.holdout[0])}–{yr(discovery.protocol.holdout[1])} period is opened once per idea, only after all discovery tests pass. A qualifying signal must retain its sign and a Newey-West t of at least 2.0. It has been opened {discovery.holdout_openings} times.</span></li>
          <li><b>Independent forecast validation</b><span>A separate scheduled audit pins each dated forecast and its protocol by SHA-256, then scores it after the outcome settles. {attribution.independent} of {attribution.required} non-overlapping tests are complete. <Link href="/lab/forecasts">The forecast study</Link>.</span></li>
        </ul>

        <h3 style={{ marginTop: "2rem" }}>Which pipelines can open a paper account</h3>
        <div className="account-scroll" role="region" aria-label="Pipelines and account authority" tabIndex={0}>
          <table className="cmp-table">
            <thead><tr><th scope="col">Pipeline</th><th scope="col">Can open an account?</th><th scope="col">Rule</th></tr></thead>
            <tbody>
              {PIPELINES.map((p) => (
                <tr key={p.name}>
                  <th scope="row">{p.name}<small>{p.where}</small></th>
                  <td><span className="status-word" data-tone={p.opens ? "good" : "bad"}>{p.opens ? "Yes" : "No"}</span></td>
                  <td>{p.rule}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section id="data-quality" className="rs-section" aria-labelledby="data-quality-title">
        <h2 id="data-quality-title">Data quality and limitations</h2>
        <ul className="hp-links">
          <li><b>Survivorship</b><span>Core&apos;s Liquid-500 universe is drawn from stocks that exist today, which flatters its backtest. The lab uses dated S&amp;P 500 membership instead, but {unpriced} of {discovery.inputs.tickers} members since 2010 still have no price history, and delisting proceeds are unverified.</span></li>
          <li><b>Point in time</b><span>Filings become eligible the day after publication. We then repeat the test with a further {discovery.protocol.lag_days}-day delay.</span></li>
          <li><b>Historical simulation</b><span>Core&apos;s results are simulated from January 2021 to June 2026. The paper accounts are the only forward record, and no account trades real money.</span></li>
          <li><b>Reuse of historical data</b><span>The development years are reused by every search. Only the sealed holdout and the forward record count as independent evidence.</span></li>
        </ul>
        <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/disclosures">Full disclosures</Link> · <a href={`${GITHUB_URL}/blob/main/docs/phase4.md`} target="_blank" rel="noreferrer">Research evidence and limits</a></p>
      </section>
    </>
  );
}
