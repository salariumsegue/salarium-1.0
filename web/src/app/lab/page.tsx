import Intelligence from "./intelligence";
import type { Metadata } from "next";
import Link from "next/link";

import discovery from "../../../public/data/discovery.json";
import families from "../../../public/data/lab_data_families.json";
import { formatDate } from "@/lib/format";
import { ACCOUNT_REGISTRY } from "@/lib/navigation";

export const metadata: Metadata = {
  title: "Research lab",
  description: "Salarium 2.0: a weekly, automated search for new stock signals, the attacks each idea faces, and the paper accounts opened for any that survive.",
  alternates: { canonical: "/lab" },
};

export default function LabPage() {
  const latest = discovery.generations.at(-1);
  const labAccounts = ACCOUNT_REGISTRY.accounts.filter((account) => account.group === "discovery").length;
  const inUse = families.families.filter((family) => family.status === "in_use").length;

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium 2.0 <span aria-hidden="true">/</span> Research lab</div>
        <h1>Looking for a signal that survives its own critic</h1>
        <p className="research-lead">
          Core showed that sizing mattered more than its ranking. The lab looks for ranking ideas that hold up: every week it fetches new data, proposes ideas, and attacks each one with tests designed to kill it. Nothing here can trade or change Core.
        </p>
        <p className="hub-status" role="status">
          <span><b>{discovery.trials}</b> ideas tested</span>
          <span><b>{discovery.promoted}</b> passed</span>
          <span>Last generation <b>{latest ? latest.generation : "none"}</b>, {formatDate(discovery.generated.slice(0, 10))}</span>
          <span><b>{labAccounts}</b> lab paper accounts</span>
        </p>

        <Intelligence/>
        <section className="rs-section" aria-labelledby="pipeline-title">
          <h2 id="pipeline-title">How an idea becomes a paper account</h2>
          <ol className="hub-steps">
            <li><b>Fetch.</b> Every Saturday a scheduled job downloads new prices and SEC filings. {inUse} of {families.families.length} data sources are in use; the rest are being built.</li>
            <li><b>Propose.</b> The generator writes up to {discovery.protocol.budget_per_generation} ideas a week, each with a stated reason, and records them in an append-only ledger before any result is seen.</li>
            <li><b>Attack.</b> Each idea is tested on {discovery.protocol.discovery[0].slice(0, 4)}–{discovery.protocol.discovery[1].slice(0, 4)} data against placebo months, factor controls, filing delays, trading costs and survivorship. The bar rises with every idea tried; it now stands at t = {discovery.critical_t.toFixed(2)}.</li>
            <li><b>Holdout.</b> Only an idea that passes every attack opens the sealed {discovery.protocol.holdout[0].slice(0, 4)}–{discovery.protocol.holdout[1].slice(0, 4)} period, once. It has been opened {discovery.holdout_openings} times.</li>
            <li><b>Paper account.</b> A holdout pass opens a $100,000 paper account automatically and lists it under <Link href="/portfolios#discovery">Portfolios</Link>. It then needs 12 months of paper record and a human decision before it could join a future release.</li>
          </ol>
        </section>

        <section className="rs-section" aria-labelledby="lab-pages">
          <h2 id="lab-pages">In the lab</h2>
          <ul className="hp-links">
            <li><Link href="/lab/discovery">Discovery engine</Link><span>Every idea tested so far, the attacks it faced and why it was rejected.</span></li>
            <li><Link href="/lab/runs">Weekly runs</Link><span>The automated schedule, each generation&apos;s best result and the bar it had to clear.</span></li>
            <li><Link href="/lab/data">Data sources</Link><span>Prices, company financials, insider buying, filing language and estimate revisions, with what each is used for.</span></li>
            <li><Link href="/lab/forecasts">Forecast study</Link><span>Dated daily forecasts from learning models and momentum, scored against what happened next.</span></li>
          </ul>
        </section>
      </section>
    </main>
  );
}
