import fs from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import Link from "next/link";

import { formatDate } from "@/lib/format";
import { ACCOUNT_REGISTRY, type RegistryAccount } from "@/lib/navigation";
import type { PaperAccount } from "@/lib/paper-portfolios";
import { BUILD_TIME_MS } from "@/lib/site-config";
import { pct, usd } from "@/lib/verdict";

export const metadata: Metadata = {
  title: "Paper portfolios",
  description: "Every Salarium paper account in one place: the release accounts, thematic tests and accounts opened by the research lab.",
  alternates: { canonical: "/portfolios" },
};

type SourceFile = { signal_date?: string | null; starting_capital: number; portfolios?: PaperAccount[]; portfolio?: PaperAccount };

function loadAccount(entry: RegistryAccount) {
  const file = path.join(process.cwd(), "public/data", path.basename(entry.source));
  if (!fs.existsSync(file)) return null;
  const data = JSON.parse(fs.readFileSync(file, "utf8")) as SourceFile;
  const account = data.portfolios?.find((item) => item.key === entry.key) ?? (data.portfolio?.key === entry.key ? data.portfolio : undefined);
  if (!account) return null;
  const start = account.starting_capital ?? data.starting_capital;
  const last = account.observations.at(-1);
  return {
    start,
    nav: last?.nav ?? start,
    date: last?.date ?? null,
    closes: account.observations.length,
    opened: account.launch_date ?? null,
    maxDrawdown: account.maximum_drawdown,
  };
}

export default function PortfoliosPage() {
  const rows = ACCOUNT_REGISTRY.accounts.map((entry) => ({ entry, data: loadAccount(entry) }));
  const latest = rows.map((row) => row.data?.date).filter((d): d is string => Boolean(d)).sort().at(-1) ?? null;
  const overdue = latest ? (BUILD_TIME_MS - new Date(`${latest}T00:00:00Z`).getTime()) / 86_400_000 > 5 : false;

  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <h1>Paper portfolios</h1>
        <p className="research-lead">
          Each account starts with $100,000 on paper and follows its own published rules against the same market closes. Nothing is sent to a broker. An account stays listed after its idea fails, so the record shows the misses as well as the hits.
        </p>
        <p className="hub-status" role="status">
          <span><b>{ACCOUNT_REGISTRY.accounts.length}</b> accounts</span>
          <span>{overdue ? <b>Update overdue.</b> : "Latest close"} {latest ? formatDate(latest) : "not yet recorded"}</span>
          <span>Updated after each US close on weekdays</span>
        </p>

        {ACCOUNT_REGISTRY.groups.map((group) => {
          const members = rows.filter((row) => row.entry.group === group.key);
          return (
            <section key={group.key} id={group.key} className="rs-section" aria-labelledby={`${group.key}-title`}>
              <h2 id={`${group.key}-title`}>{group.label}</h2>
              <p>{group.summary}</p>
              {members.length === 0 ? (
                <p className="hub-empty">
                  No lab idea has passed yet. Each week the discovery engine tests new ideas; one that survives every attack and the sealed holdout period gets its own $100,000 paper account here, opened automatically. <Link href="/lab/discovery">See what has been tried</Link>.
                </p>
              ) : (
                <div className="account-scroll" role="region" aria-label={`${group.label} comparison`} tabIndex={0}>
                  <table className="cmp-table portfolio-index">
                    <thead><tr><th scope="col">Account</th><th scope="col">Value</th><th scope="col">Since open</th><th scope="col">Worst drop</th><th scope="col">Status</th></tr></thead>
                    <tbody>
                      {members.map(({ entry, data }) => {
                        const change = data ? data.nav / data.start - 1 : null;
                        return (
                          <tr key={entry.key}>
                            <th scope="row"><Link href={entry.href}>{entry.name}</Link><small>{entry.role}</small></th>
                            <td className="money">{data ? usd(data.nav) : "n/a"}<small>{data?.date ? `${formatDate(data.date)}, ${data.closes} ${data.closes === 1 ? "close" : "closes"}` : "not opened"}</small></td>
                            <td className={change != null && change < 0 ? "neg" : undefined}>{change == null ? "n/a" : pct(change)}</td>
                            <td className={data && data.maxDrawdown < 0 ? "neg" : undefined}>{data ? pct(data.maxDrawdown) : "n/a"}</td>
                            <td>{entry.note}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          );
        })}

        <section className="rs-section" aria-labelledby="rules-title">
          <h2 id="rules-title">How an account gets here</h2>
          <ol className="hub-steps">
            <li><b>Release accounts</b> come from the frozen Salarium 1.0 model and its tested variants. They opened together on October 6, 2026.</li>
            <li><b>Thematic tests</b> turn a public investment thesis into fixed rules, backtest them, then track them on paper. They never feed Core.</li>
            <li><b>Lab accounts</b> are opened automatically by the weekly discovery engine, and only for an idea that passes every attack and the sealed holdout. It is the only pipeline that can open an account: the research intelligence models, symbolic search and forecast study are exploratory. A paper account is the start of the test, not a verdict. <Link href="/methodology#standards">Which pipelines can open accounts</Link>.</li>
          </ol>
          <p className="hp-note" style={{ marginTop: "1rem" }}>
            <Link href="/portfolios/core">Holdings, trades and costs for the release accounts</Link> · <a href="/data/paper_account_registry.json">Account registry (JSON)</a> · <Link href="/disclosures">Disclosures</Link>
          </p>
        </section>
      </section>
    </main>
  );
}
