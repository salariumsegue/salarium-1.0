// Plain answer to "did Salarium work?", computed from the published artifacts
// so the wording on the site cannot drift away from the numbers.

import type { HypotheticalAccountSnapshot, ReleaseSnapshot } from "@/lib/site-types";
import type { PaperPortfolios } from "@/lib/paper-portfolios";

const PERIODS_PER_YEAR = 252 / 10; // one point per 10-trading-day rebalance

export type SideStats = {
  annualReturn: number;
  volatility: number;
  sharpe: number;
  maxDrawdown: number;
  endingValue: number;
};

export type YearRow = { year: string; salarium: number; spy: number; partial: boolean };

export type Verdict = {
  period: { start: string; end: string; rebalances: number };
  salarium: SideStats;
  spy: SideStats;
  signalOff: { annualReturn: number; sharpe: number; maxDrawdown: number };
  years: YearRow[];
  losingYears: string[];
  yearsBehindSpy: string[];
  forward: { closes: number; lastClose: string | null; launch: string | null };
};

function stats(values: number[]): SideStats {
  const returns = values.slice(1).map((value, index) => value / values[index] - 1);
  const mean = returns.reduce((sum, value) => sum + value, 0) / returns.length;
  const variance = returns.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (returns.length - 1);
  const sd = Math.sqrt(variance);
  let peak = values[0];
  let maxDrawdown = 0;
  for (const value of values) {
    peak = Math.max(peak, value);
    maxDrawdown = Math.min(maxDrawdown, value / peak - 1);
  }
  const years = returns.length / PERIODS_PER_YEAR;
  return {
    annualReturn: (values.at(-1)! / values[0]) ** (1 / years) - 1,
    volatility: sd * Math.sqrt(PERIODS_PER_YEAR),
    sharpe: (mean / sd) * Math.sqrt(PERIODS_PER_YEAR),
    maxDrawdown,
    endingValue: values.at(-1)!,
  };
}

export function buildVerdict(account: HypotheticalAccountSnapshot, release: ReleaseSnapshot, paper: PaperPortfolios): Verdict {
  const points = account.points;
  const core = release.results.core_balanced;
  const anchor = release.results.pure_risk_anchor;
  const spy = stats(points.map((point) => point.benchmark_value));
  const computed = stats(points.map((point) => point.value));

  // Calendar years: from the last point of the previous year to the last point of this one.
  const years: YearRow[] = [];
  let previous = points[0];
  for (let index = 0; index < points.length; index += 1) {
    const point = points[index];
    const next = points[index + 1];
    if (!next || next.date.slice(0, 4) !== point.date.slice(0, 4)) {
      years.push({
        year: point.date.slice(0, 4),
        salarium: point.value / previous.value - 1,
        spy: point.benchmark_value / previous.benchmark_value - 1,
        partial: !next,
      });
      previous = point;
    }
  }

  const closes = Math.max(0, ...paper.portfolios.map((portfolio) => portfolio.observations.length));

  return {
    period: { start: account.period.start, end: account.period.end, rebalances: core.num_rebalances },
    // Headline figures come from the release record itself; volatility is the release's too.
    salarium: {
      annualReturn: core.annualized_net_return,
      volatility: core.annualized_net_volatility,
      sharpe: core.net_sharpe,
      maxDrawdown: core.max_drawdown,
      endingValue: computed.endingValue,
    },
    spy: { ...spy, annualReturn: account.benchmark.statistics.annualized_total_return, maxDrawdown: account.benchmark.statistics.max_drawdown },
    signalOff: { annualReturn: anchor.annualized_net_return, sharpe: anchor.net_sharpe, maxDrawdown: anchor.max_drawdown },
    years,
    losingYears: years.filter((row) => row.salarium < 0).map((row) => row.year),
    yearsBehindSpy: years.filter((row) => row.salarium < row.spy).map((row) => row.year),
    forward: { closes, lastClose: paper.signal_date, launch: paper.launch_date ?? null },
  };
}

export const pct = (value: number, digits = 1) => `${value < 0 ? "−" : ""}${Math.abs(value * 100).toFixed(digits)}%`;
export const usd = (value: number) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
export const listYears = (years: string[]) => years.length <= 1 ? years.join("") : `${years.slice(0, -1).join(", ")} and ${years.at(-1)}`;
