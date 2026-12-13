import type { Metadata } from "next";
import Link from "next/link";

import discovery from "../../../../public/data/discovery.json";
import { formatDate } from "@/lib/format";
import { GITHUB_URL } from "@/lib/site-config";

export const metadata: Metadata = {
  title: "Weekly research runs",
  description: "The automated weekly schedule of the Salarium research lab and the result of each discovery generation.",
  alternates: { canonical: "/lab/runs" },
};

const schedule = [
  { when: "Saturday, 12:00 UTC", what: "Fetch inputs", detail: "Downloads SEC company financials and prices and stores them on a separate data branch, so a bad download cannot touch the site." },
  { when: "Saturday, 15:00 UTC", what: "Run one generation", detail: "Proposes new ideas from the newest inputs, attacks each one and appends the results to the ledger." },
  { when: "After each run", what: "Publish", detail: "Commits the ledger and this site's data. The site rebuilds from that commit." },
  { when: "Weekdays, 18:30 UTC", what: "Update paper accounts", detail: "Records the latest close for every paper account, including any opened by the lab." },
];

export default function RunsPage() {
  const generations = [...discovery.generations].reverse();
  const inputs = discovery.inputs;

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium 2.0 <span aria-hidden="true">/</span> <Link href="/lab">Research lab</Link> <span aria-hidden="true">/</span> Weekly runs</div>
        <h1>Weekly research runs</h1>
        <p className="research-lead">
          The lab runs on a schedule, not on request. Each run is a public GitHub Actions job, and each idea is logged before its result is known, so ideas that fail stay on the record.
        </p>
        <p className="hub-status">
          <span>Last run <b>{formatDate(discovery.generated.slice(0, 10))}</b></span>
          <span>Inputs fetched <b>{formatDate(inputs.fetched.slice(0, 10))}</b></span>
          <span>Prices through <b>{formatDate(inputs.prices_last)}</b></span>
        </p>

        <section className="rs-section" aria-labelledby="schedule-title">
          <h2 id="schedule-title">Schedule</h2>
          <ul className="history-list">
            {schedule.map((step) => (
              <li key={step.what}><span className="hp-note">{step.when}</span><div><h3>{step.what}</h3><p>{step.detail}</p></div></li>
            ))}
          </ul>
        </section>

        <section className="rs-section" aria-labelledby="generations-title">
          <h2 id="generations-title">Generations</h2>
          <p>The bar is the t-statistic an idea needs after adjusting for every idea tried so far. It rises as the ledger grows.</p>
          <div className="account-scroll" role="region" aria-label="Discovery generations" tabIndex={0}>
            <table className="cmp-table">
              <thead><tr><th scope="col">Generation</th><th scope="col">Ideas tested</th><th scope="col">Best t</th><th scope="col">Bar</th><th scope="col">Passed</th></tr></thead>
              <tbody>
                {generations.map((g) => (
                  <tr key={g.generation}>
                    <th scope="row">{g.generation}</th>
                    <td>{g.tested}</td>
                    <td>{g.best_t == null ? "n/a" : g.best_t.toFixed(2)}</td>
                    <td>{g.critical_t.toFixed(2)}</td>
                    <td>{g.survived}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hp-note">
            {discovery.trials} ideas in all. <Link href="/lab/discovery">Each idea and the attacks it failed</Link> · <a href={`${GITHUB_URL}/tree/main/discovery_ledger`} target="_blank" rel="noreferrer">The ledger on GitHub</a> · <a href={`${GITHUB_URL}/actions`} target="_blank" rel="noreferrer">Run logs</a>
          </p>
        </section>
      </section>
    </main>
  );
}
