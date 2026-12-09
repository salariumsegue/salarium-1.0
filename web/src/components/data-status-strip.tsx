import { formatDate, formatDateTime } from "@/lib/format";
import type { ReleaseSnapshot } from "@/lib/site-types";

export default function DataStatusStrip({ snapshot }: { snapshot: ReleaseSnapshot }) {
  const ranking = snapshot.data_status.ranking_snapshot;
  const candidate = snapshot.data_status.candidate_snapshot;

  return (
    <section className="border-y border-rule bg-paper" aria-label="Research data status">
      <div className="site-container grid gap-px bg-rule sm:grid-cols-2 lg:grid-cols-4">
        <StatusItem
          label="Release data made"
          value={formatDateTime(snapshot.generated_at_utc)}
          note="Built from saved research reports"
          tone="positive"
        />
        <StatusItem
          label="Stock ranking date"
          value={formatDate(ranking.signal_date)}
          note={`${ranking.count} stocks · saved research · not live`}
        />
        <StatusItem
          label="Watchlist date"
          value={formatDate(candidate.as_of_date)}
          note={`${candidate.count} stocks · not live`}
        />
        <StatusItem
          label="Trading status"
          value="No live trading"
          note="No broker connection or order placement"
          tone="risk"
        />
      </div>
    </section>
  );
}

function StatusItem({
  label,
  value,
  note,
  tone = "neutral",
}: {
  label: string;
  value: string;
  note: string;
  tone?: "neutral" | "positive" | "risk";
}) {
  const valueClass = tone === "positive" ? "text-gain" : tone === "risk" ? "text-loss" : "text-ink";
  return (
    <div className="bg-paper px-5 py-5 sm:px-6">
      <p className="text-xs font-medium normal-case tracking-normal text-ink-3">{label}</p>
      <p className={`mt-2 tabular-nums text-sm ${valueClass}`}>{value}</p>
      <p className="mt-2 text-[11px] leading-5 text-ink-3">{note}</p>
    </div>
  );
}
