import type { Metadata } from "next";
import Link from "next/link";

import discovery from "../../../../public/data/discovery.json";
import families from "../../../../public/data/lab_data_families.json";
import { formatDate } from "@/lib/format";

export const metadata: Metadata = {
  title: "Data sources",
  description: "The data behind Salarium: prices, point-in-time index membership, SEC financials, and the new insider, filing-language and estimate-revision families.",
  alternates: { canonical: "/lab/data" },
};

const STATUS: Record<string, { label: string; tone: string }> = {
  in_use: { label: "In use", tone: "good" },
  collecting: { label: "Collecting", tone: "wait" },
  in_preparation: { label: "Being built", tone: "wait" },
};

export default function DataPage() {
  const inputs = discovery.inputs;
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium 2.0 <span aria-hidden="true">/</span> <Link href="/lab">Research lab</Link> <span aria-hidden="true">/</span> Data sources</div>
        <h1>Data sources</h1>
        <p className="research-lead">
          Every source is free and public, and every number is dated by when it became known, not by the period it describes. A new family is used for ideas only once its history can be tested that way.
        </p>
        <p className="hub-status">
          <span>Latest SEC download <b>{formatDate(inputs.fetched.slice(0, 10))}</b></span>
          <span><b>{inputs.companies.toLocaleString("en-US")}</b> companies</span>
          <span><b>{inputs.fact_rows.toLocaleString("en-US")}</b> financial facts</span>
          <span>Latest filing <b>{formatDate(inputs.latest_filing)}</b></span>
        </p>

        <div className="account-scroll rs-section" role="region" aria-label="Data sources" tabIndex={0}>
          <table className="cmp-table portfolio-index">
            <thead><tr><th scope="col">Data</th><th scope="col">Source</th><th scope="col">Used by</th><th scope="col">Status</th></tr></thead>
            <tbody>
              {families.families.map((family) => {
                const status = STATUS[family.status] ?? { label: family.status, tone: "wait" };
                return (
                  <tr key={family.key}>
                    <th scope="row">{family.name}<small>{family.detail}</small></th>
                    <td style={{ textAlign: "left" }}>{family.source}</td>
                    <td style={{ textAlign: "left" }}>{family.used_by}</td>
                    <td><span className="status-word" data-tone={status.tone}>{status.label}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="hp-note">
          Status as of {formatDate(families.updated)}. <a href="/data/lab_data_families.json">This list as JSON</a> · <Link href="/lab/discovery">How the financial data feeds the discovery engine</Link>
        </p>
      </section>
    </main>
  );
}
