"use client";

import { useMemo, useState } from "react";

import { SearchIcon } from "@/components/icons";
import { humanize, money, number, percent } from "@/lib/format";
import type { Candidate } from "@/lib/site-types";

const FILTERS = ["all", "primary", "internal", "flagged"] as const;
type Filter = (typeof FILTERS)[number];
type SortMode = "rank" | "agentic" | "confidence" | "risk";

export default function CandidateExplorer({ candidates }: { candidates: Candidate[] }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [sortMode, setSortMode] = useState<SortMode>("rank");

  const visible = useMemo(() => {
    const normalized = query.trim().toUpperCase();
    const rows = candidates.filter((candidate) => {
      const matchesQuery = !normalized || candidate.ticker.toUpperCase().includes(normalized) || (candidate.company_name ?? "").toUpperCase().includes(normalized);
      const matchesFilter = filter === "all"
        || (filter === "primary" && candidate.primary_evidence_supported)
        || (filter === "internal" && !candidate.primary_evidence_supported)
        || (filter === "flagged" && candidate.red_flag_count > 0);
      return matchesQuery && matchesFilter;
    });

    return [...rows].sort((a, b) => {
      if (sortMode === "agentic") return (b.scores.agentic ?? -Infinity) - (a.scores.agentic ?? -Infinity);
      if (sortMode === "confidence") return (b.scores.confidence ?? -Infinity) - (a.scores.confidence ?? -Infinity);
      if (sortMode === "risk") return (b.scores.risk ?? -Infinity) - (a.scores.risk ?? -Infinity);
      return a.rank - b.rank;
    });
  }, [candidates, filter, query, sortMode]);

  return (
    <div className="card overflow-hidden">
      <div className="grid gap-4 border-b border-rule p-5 lg:grid-cols-[1fr_auto_auto] lg:items-center">
        <label className="search-field">
          <SearchIcon className="h-4 w-4 text-ink-3" />
          <span className="sr-only">Search candidate</span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search ticker or company"
            className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-3"
          />
        </label>
        <div className="flex flex-wrap gap-2" aria-label="Evidence filters">
          {FILTERS.map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setFilter(value)}
              className={`filter-button ${filter === value ? "filter-button-active" : ""}`}
            >
              {value === "all" ? "All candidates" : humanize(value)}
            </button>
          ))}
        </div>
        <label className="select-field">
          <span className="sr-only">Sort candidates</span>
          <select value={sortMode} onChange={(event) => setSortMode(event.target.value as SortMode)}>
            <option value="rank">Candidate rank</option>
            <option value="agentic">Research review score</option>
            <option value="confidence">Confidence</option>
            <option value="risk">Risk assessment</option>
          </select>
        </label>
      </div>

      <div className="flex items-center justify-between border-b border-rule px-5 py-3 tabular-nums text-xs tracking-normal text-ink-3" aria-live="polite">
        <span>{visible.length} of {candidates.length} candidates</span>
        <span>Open a stock to read its research notes</span>
      </div>

      <div className="divide-y divide-rule">
        {visible.map((candidate) => (
          <details key={candidate.ticker} className="group candidate-row">
            <summary className="list-none cursor-pointer px-5 py-5">
              <div className="grid gap-5 md:grid-cols-[60px_1.25fr_160px_120px_120px] md:items-center">
                <span className="tabular-nums text-sm text-ink-3">{String(candidate.rank).padStart(2, "0")}</span>
                <div>
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="text-base font-semibold tracking-normal">{candidate.ticker}</span>
                    <span className={candidate.primary_evidence_supported ? "status-pill status-pill-positive" : "status-pill"}>
                      {candidate.primary_evidence_supported ? "Primary supported" : "Internal only"}
                    </span>
                    {candidate.red_flag_count > 0 && <span className="status-pill status-pill-risk">{candidate.red_flag_count} flag</span>}
                  </div>
                  <p className="mt-2 truncate text-xs text-ink-3">{candidate.company_name ?? "Research candidate"}</p>
                </div>
                <Metric label="AGENTIC" value={number(candidate.scores.agentic ?? 0)} positive />
                <Metric label="CONFIDENCE" value={percent(candidate.scores.confidence ?? 0)} />
                <div className="flex items-center justify-between gap-4 md:justify-end">
                  <Metric label="EVIDENCE" value={String(candidate.evidence_count)} />
                  <span className="text-lg text-ink-3 transition group-open:rotate-45 group-open:text-gain">+</span>
                </div>
              </div>
            </summary>

            <div className="border-t border-rule bg-ink/[0.03] p-5 sm:p-7">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Fact label="Last price" value={money(candidate.last_price)} />
                <Fact label="Median dollar volume" value={money(candidate.median_dollar_volume)} />
                <Fact label="Drawdown resilience" value={percent(candidate.drawdown_resilience ?? 0)} />
                <Fact label="Model uncertainty" value={candidate.model_uncertainty?.toFixed(5) ?? "—"} />
              </div>

              <div className="mt-6 grid gap-5 lg:grid-cols-3">
                <ResearchBlock label="THESIS" text={candidate.thesis ?? "No thesis text was available in the committed packet."} />
                <ResearchBlock label="Risk review" text={candidate.risk_summary ?? "No risk summary was available in the committed packet."} risk />
                <ResearchBlock label="Catalyst review" text={candidate.catalyst_summary ?? "No catalyst summary was available in the committed packet."} />
              </div>

              <div className="mt-6 grid gap-5 lg:grid-cols-[1.1fr_1fr]">
                <div>
                  <p className="detail-label">Score stack</p>
                  <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <Score label="Quant" value={candidate.scores.quantitative} />
                    <Score label="Model" value={candidate.scores.model} decimals={5} />
                    <Score label="Fundamental" value={candidate.scores.fundamental} />
                    <Score label="Macro fit" value={candidate.scores.macro_fit} />
                    <Score label="Risk" value={candidate.scores.risk} />
                    <Score label="Evidence" value={candidate.scores.evidence} />
                    <Score label="Catalyst" value={candidate.scores.catalyst} />
                    <Score label="Confidence" value={candidate.scores.confidence} />
                  </div>
                </div>
                <div>
                  <p className="detail-label">Source types</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {candidate.source_types.length > 0 ? candidate.source_types.map((source) => <span key={source} className="source-chip">{humanize(source)}</span>) : <span className="text-xs text-ink-3">No governed source type recorded.</span>}
                  </div>
                  <p className="mt-4 text-xs leading-5 text-ink-3">This rank helps order stocks for further research. It is not a portfolio weight or trading recommendation.</p>
                </div>
              </div>
            </div>
          </details>
        ))}

        {visible.length === 0 && (
          <div className="px-6 py-16 text-center">
            <p className="text-sm text-ink-2">No candidates match the current filters.</p>
            <button type="button" className="button-secondary mt-5" onClick={() => { setQuery(""); setFilter("all"); setSortMode("rank"); }}>Reset filters</button>
          </div>
        )}
      </div>
    </div>
  );
}

function Metric({ label, value, positive = false }: { label: string; value: string; positive?: boolean }) {
  return <div><p className={`tabular-nums text-sm ${positive ? "text-gain" : "text-ink"}`}>{value}</p><p className="mt-1 text-xs tracking-normal text-ink-3">{label}</p></div>;
}

function Fact({ label, value }: { label: string; value: string }) {
  return <div className="border border-rule bg-paper p-4"><p className="detail-label">{label}</p><p className="mt-3 tabular-nums text-sm text-ink">{value}</p></div>;
}

function ResearchBlock({ label, text, risk = false }: { label: string; text: string; risk?: boolean }) {
  return <div className={`border p-5 ${risk ? "border-loss/15 bg-loss/[0.02]" : "border-rule bg-paper"}`}><p className={`detail-label ${risk ? "text-loss" : ""}`}>{label}</p><p className="mt-3 text-sm leading-6 text-ink-2">{text}</p></div>;
}

function Score({ label, value, decimals = 3 }: { label: string; value: number | null; decimals?: number }) {
  return <div className="border border-rule px-3 py-3"><p className="tabular-nums text-sm text-ink-2">{typeof value === "number" ? value.toFixed(decimals) : "—"}</p><p className="mt-1 text-xs tracking-normal text-ink-3">{label}</p></div>;
}
