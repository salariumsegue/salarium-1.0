import type { Metadata } from "next";
import Link from "next/link";

import discovery from "../../../../public/data/discovery.json";
import families from "../../../../public/data/lab_data_families.json";
import learning from "../../../../public/data/discovery_learning.json";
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
  const inputs: typeof discovery.inputs & { cash_flow_tickers?: number } = discovery.inputs;
  const cashTickers = inputs.cash_flow_tickers ?? inputs.cash_flow_companies;
  const sources = learning.memory.completed === discovery.trials &&
    discovery.hypotheses.every((idea) => Object.hasOwn(learning.memory.trials, idea.id))
    ? learning.memory.sources : null;
  const names: Record<string, string> = {
    financials: "Financials", prices: "Prices", insider: "Insider trades",
    filing_language: "Annual report text", estimate_revisions: "Earnings revisions",
  };
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium <span aria-hidden="true">/</span> <Link href="/lab">Laboratory</Link> <span aria-hidden="true">/</span> Data sources</div>
        <h1>Data sources</h1>
        <p className="research-lead">
          We date financial information by its publication date. Each test uses the index membership and filings available at the time.
        </p>
        <p className="hub-status">
          <span>SEC update <b>{formatDate(inputs.fetched.slice(0, 10))}</b></span>
          <span><b>{inputs.companies.toLocaleString("en-US")}</b> issuers</span>
          <span><b>{inputs.fact_rows.toLocaleString("en-US")}</b> financial facts</span>
          <span>Latest filing <b>{formatDate(inputs.latest_filing)}</b></span>
        </p>

        <p>Operating cash flow is available for {cashTickers.toLocaleString("en-US")} ticker symbols{inputs.cash_flow_tickers != null ? <> across {inputs.cash_flow_companies.toLocaleString("en-US")} issuers</> : null}. A company can have more than one symbol. We could not link {inputs.tickers - inputs.cik_mapped} symbols to SEC identifiers.</p>

        {sources && (
          <section className="rs-section" aria-labelledby="usage-title">
            <h2 id="usage-title">Data used in {discovery.trials} completed trials</h2>
            <p>Each row counts signals that used a source as an input. A signal can use several sources. The last three columns count passes on individual tests.</p>
            <div className="account-scroll" role="region" aria-label="Results by source" tabIndex={0}>
              <table className="cmp-table portfolio-index">
                <thead><tr>{["Source", "Trials", "Last generation", "Median adjusted t", "Factor controls", "Stability", "Costs"].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
                <tbody>{Object.entries(sources).sort((a,b) => b[1].tested - a[1].tested).map(([key,row]) => (
                  <tr key={key}>
                    <th scope="row">{names[key] ?? key}</th>
                    <td>{row.tested}</td><td>{row.last_generation ?? "—"}</td>
                    <td>{row.median_factor_t?.toFixed(2) ?? "—"}</td>
                    <td>{row.tested ? row.factor_pass : "—"}</td>
                    <td>{row.tested ? row.stable_pass : "—"}</td>
                    <td>{row.tested ? row.cost_pass : "—"}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <p className="hp-note"><Link href="/lab/discovery">Compare generations and review the tests</Link></p>
          </section>
        )}
        <h2 className="rs-section">Source directory</h2>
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
          Status as of {formatDate(families.updated)}. <a href="/data/lab_data_families.json">This list as JSON</a>
        </p>
      </section>
    </main>
  );
}
