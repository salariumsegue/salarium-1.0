import Intelligence from "./intelligence";
import type { Metadata } from "next";
import Link from "next/link";

import discovery from "../../../public/data/discovery.json";
import families from "../../../public/data/lab_data_families.json";
import { formatDate } from "@/lib/format";
import { GITHUB_URL } from "@/lib/site-config";
import { ACCOUNT_REGISTRY } from "@/lib/navigation";

export const metadata: Metadata = {
  title: "Laboratory",
  description: "Salarium's research lab: autonomous weekly discovery, machine-learning and symbolic searches, each generation's result and every rejected hypothesis.",
  alternates: { canonical: "/lab" },
};

const schedule = [
  { when: "Saturday, 12:00 UTC", what: "Fetch inputs", detail: "SEC company financials, insider filings and prices go to a separate data branch, so a bad download cannot touch the site." },
  { when: "Saturday, after the fetch", what: "Run one generation", detail: "The discovery engine proposes new ideas from the newest inputs, attacks each one and appends the results to the ledger." },
  { when: "Sunday, 18:40 UTC", what: "Research intelligence", detail: "Refits the exploratory models, regime comparisons and symbolic search. Results are published but cannot open accounts." },
  { when: "Tuesday to Saturday, 08:15 UTC", what: "Audit forecasts", detail: "An independent job verifies and scores the frozen forecast study." },
  { when: "Weekdays, 18:30 and 21:45 UTC", what: "Update paper accounts", detail: "Records the latest close for the Core accounts, then for any account opened by the discovery engine." },
];

export default function LabPage() {
  const latest = discovery.generations.at(-1);
  const labAccounts = ACCOUNT_REGISTRY.accounts.filter((account) => account.group === "discovery").length;
  const inUse = families.families.filter((family) => family.status === "in_use").length;

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium <span aria-hidden="true">/</span> Laboratory</div>
        <h1>Looking for a signal that survives its own critic</h1>
        <p className="research-lead">
          Core showed that sizing mattered more than its ranking. The lab looks for ranking ideas that hold up: every week it fetches new data, proposes ideas, and attacks each one with tests designed to kill it. Nothing here can trade or change Core, and only the discovery engine can open a paper account.
        </p>
        <p className="hub-status" role="status">
          <span><b>{discovery.trials}</b> ideas tested</span>
          <span><b>{discovery.promoted}</b> passed</span>
          <span>Last generation <b>{latest ? latest.generation : "none"}</b>, {formatDate(discovery.generated.slice(0, 10))}</span>
          <span><b>{labAccounts}</b> lab paper accounts</span>
        </p>

        <section className="rs-section" aria-labelledby="pipeline-title">
          <h2 id="pipeline-title">Two kinds of research</h2>
          <ul className="hp-links">
            <li><Link href="/lab/discovery">Discovery engine: can open an account</Link><span>Up to {discovery.protocol.budget_per_generation} ideas a week, each logged before testing and attacked on {discovery.protocol.discovery[0].slice(0, 4)}–{discovery.protocol.discovery[1].slice(0, 4)} data. An idea that passes every attack and the sealed holdout gets a new $100,000 paper account automatically under <Link href="/portfolios#discovery">Performance</Link>. The holdout has been opened {discovery.holdout_openings} times.</span></li>
            <li><b>Research intelligence and symbolic search: exploratory only</b><span>The machine-learning models, regime comparisons and formula search below reuse development years. They inform the next ideas but can never open an account.</span></li>
          </ul>
          <p className="hp-note" style={{ marginTop: "1rem" }}><Link href="/methodology#standards">The statistical standards and each pipeline&apos;s authority</Link> · <Link href="/lab/data">{inUse} of {families.families.length} data sources in use</Link></p>
        </section>

        <div id="generations"><Intelligence/></div>

        <section className="rs-section" id="schedule" aria-labelledby="schedule-title">
          <h2 id="schedule-title">The weekly schedule</h2>
          <ul className="history-list">
            {schedule.map((step) => (
              <li key={step.what}><span className="hp-note">{step.when}</span><div><h3>{step.what}</h3><p>{step.detail}</p></div></li>
            ))}
          </ul>
          <p className="hp-note">
            <a href={`${GITHUB_URL}/tree/main/discovery_ledger`} target="_blank" rel="noreferrer">The ledger on GitHub</a> · <a href={`${GITHUB_URL}/actions`} target="_blank" rel="noreferrer">Run logs</a>
          </p>
        </section>
      </section>
    </main>
  );
}
