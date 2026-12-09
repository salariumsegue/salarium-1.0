import { humanize, number, percent, signedNumber } from "@/lib/format";
import type { ResearchDecision, ResearchResult, RobustnessRow } from "@/lib/site-types";
import { StatusBadge } from "@/components/ui";

export function MandateCard({
  title,
  subtitle,
  result,
  featured = false,
  defensive = false,
}: {
  title: string;
  subtitle: string;
  result: ResearchResult;
  featured?: boolean;
  defensive?: boolean;
}) {
  return (
    <article className={`relative overflow-hidden border p-6 ${featured ? "border-gain/30 bg-gain/[0.045]" : defensive ? "border-rule bg-ink/[0.03]" : "border-rule bg-ink/[0.03]"}`}>
      {featured && <div className="absolute inset-x-0 top-0 h-px bg-gain" />}
      <div className="flex items-start justify-between gap-5">
        <div>
          <p className="text-lg font-medium tracking-[-0.02em]">{title}</p>
          <p className={`mt-2 text-xs tracking-normal ${featured ? "text-gain" : "text-ink-3"}`}>{subtitle}</p>
        </div>
        <span className="tabular-nums text-xs text-ink-3">{result.avg_exposure.toFixed(3)}x AVG</span>
      </div>
      <div className="mt-7 grid grid-cols-2 gap-x-5 gap-y-6">
        <ResultMetric label="Net return" value={percent(result.annualized_net_return)} positive />
        <ResultMetric label="Net Sharpe" value={number(result.net_sharpe)} />
        <ResultMetric label="SORTINO" value={number(result.net_sortino)} />
        <ResultMetric label="Max drawdown" value={percent(result.max_drawdown)} negative />
      </div>
      <div className="mt-6 border-t border-rule pt-4 text-xs leading-5 text-ink-3">
        {humanize(result.risk_anchor)} · {Math.round(result.signal_blend * 100)}% signal blend · {humanize(result.exposure_policy)}
      </div>
    </article>
  );
}

export function DecisionCard({ decision }: { decision: ResearchDecision }) {
  const badgeTone = decision.status === "locked" ? "positive" : decision.status === "rejected" ? "negative" : "neutral";
  return (
    <article className="card card-hover p-6 sm:p-7">
      <div className="flex items-start justify-between gap-5">
        <span className="tabular-nums text-sm text-gain">{decision.step}</span>
        <StatusBadge tone={badgeTone}>{decision.status}</StatusBadge>
      </div>
      <h3 className="mt-8 text-xl font-medium tracking-[-0.025em]">{decision.title}</h3>
      <p className="mt-3 text-xs font-medium normal-case tracking-normal text-ink-3">{decision.question}</p>
      <p className="mt-5 text-sm leading-6 text-ink-2">{decision.finding}</p>
      <div className="mt-5 border-l border-gain/35 pl-4">
        <p className="text-xs tracking-normal text-gain">DECISION</p>
        <p className="mt-2 text-sm leading-6 text-ink-2">{decision.decision}</p>
      </div>
      <div className="mt-6 grid grid-cols-2 gap-3">
        {decision.metrics.map((metric) => (
          <div key={`${decision.key}-${metric.label}`} className="border border-rule bg-paper p-3">
            <p className={`tabular-nums text-sm ${metric.tone === "positive" ? "text-gain" : metric.tone === "negative" ? "text-loss" : "text-ink"}`}>
              {formatMetric(metric.value, metric.format)}
            </p>
            <p className="mt-1 text-xs tracking-normal text-ink-3">{metric.label}</p>
          </div>
        ))}
      </div>
      <p className="mt-5 break-all tabular-nums text-xs leading-4 text-ink-3">SOURCE · {decision.source_report}</p>
    </article>
  );
}

export function RobustnessGrid({
  rows,
  title,
}: {
  rows: RobustnessRow[];
  title: string;
}) {
  return (
    <div className="card overflow-hidden">
      <div className="border-b border-rule px-5 py-4">
        <p className="text-sm font-medium">{title}</p>
        <p className="mt-1 text-xs text-ink-3">Signal blend versus the same-anchor 0% signal baseline.</p>
      </div>
      <div className="grid grid-cols-[90px_repeat(3,1fr)] border-b border-rule px-5 py-3 text-xs tracking-normal text-ink-3">
        <span>BLEND</span><span>Sharpe wins</span><span>Return wins</span><span>Median return δ</span>
      </div>
      <div className="divide-y divide-rule">
        {rows.map((row) => (
          <div key={`${row.exposure_policy}-${row.signal_blend}`} className="grid grid-cols-[90px_repeat(3,1fr)] items-center px-5 py-4 tabular-nums text-xs text-ink-2">
            <span className="text-gain">{percent(row.signal_blend, 0)}</span>
            <span>{row.years_beating_anchor_sharpe}/{row.years}</span>
            <span>{row.years_beating_anchor_return}/{row.years}</span>
            <span className={row.median_return_delta_vs_anchor >= 0 ? "text-gain" : "text-loss"}>{percent(row.median_return_delta_vs_anchor, 1)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ComparisonBar({
  label,
  value,
  max,
  display,
  tone = "positive",
}: {
  label: string;
  value: number;
  max: number;
  display: string;
  tone?: "positive" | "negative" | "neutral";
}) {
  const width = Math.max(2, Math.min(100, Math.abs(value / max) * 100));
  const fill = tone === "negative" ? "bg-loss" : tone === "neutral" ? "bg-rule" : "bg-gain";
  return (
    <div>
      <div className="flex items-center justify-between gap-4 text-xs">
        <span className="text-ink-2">{label}</span>
        <span className="tabular-nums text-ink">{display}</span>
      </div>
      <div className="mt-2 h-1 bg-rule"><div className={`h-1 ${fill}`} style={{ width: `${width}%` }} /></div>
    </div>
  );
}

function ResultMetric({ label, value, positive = false, negative = false }: { label: string; value: string; positive?: boolean; negative?: boolean }) {
  return (
    <div>
      <p className="text-xs tracking-normal text-ink-3">{label}</p>
      <p className={`mt-2 tabular-nums text-lg ${positive ? "text-gain" : negative ? "text-loss" : "text-ink"}`}>{value}</p>
    </div>
  );
}

function formatMetric(value: number | string, format: "percent" | "number" | "text") {
  if (typeof value === "string") return value;
  if (format === "percent") return percent(value);
  if (format === "number") return signedNumber(value);
  return String(value);
}
