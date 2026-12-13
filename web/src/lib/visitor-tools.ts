// Shared types and pure calculations for the visitor tools under /tools.
// The data comes from scripts/export_visitor_tools.py via web/public/data/visitor.

export type LatestRow = { t: string; n: string; r: number; s: number | null; c: number | null; f: (number | null)[] };
export type LatestFeature = { key: string; label: string; importance: number | null; median: number | null };
export type LatestData = {
  generated_at_utc: string;
  date: string;
  mode: string;
  count: number;
  model: { configuration: string; sha256: string; training_end: string; horizon_days: number };
  features: LatestFeature[];
  rows: LatestRow[];
};

// [date, rank, of, realized_20d, universe_median_20d, segment]
export type HistoryRow = [string, number, number, number | null, number | null, "w" | "f"];
export type TickerData = { ticker: string; name: string; history: HistoryRow[]; recent: [string, number, number][] };
export type TickerIndex = { tickers: [string, string, string][] };

export type PanelData = {
  generated_at_utc: string;
  step_sessions: number;
  frozen_training_end: string;
  tickers: string[];
  dates: string[];
  segment: ("w" | "f")[];
  top: number[][];
  returns: (number | null)[][];
  spy: number[];
};

export type ChallengeData = {
  generated_at_utc: string;
  horizon_sessions: number;
  dates: string[];
  tickers: string[];
  names: string[];
  closes: (number | null)[][];
  spy: (number | null)[];
  model_top10: Record<string, string[]>;
};

export const pct = (value: number | null | undefined, digits = 1) =>
  value == null || !Number.isFinite(value) ? "n/a" : `${(value * 100).toFixed(digits)}%`;
export const signedPct = (value: number | null | undefined, digits = 1) =>
  value == null || !Number.isFinite(value) ? "n/a" : `${value > 0 ? "+" : ""}${(value * 100).toFixed(digits)}%`;

// ---------------------------------------------------------------------------
// Strategy builder

export type StrategySettings = { holdings: number; every: number; exposure: number; buffer: number; costBps: number };
export type StrategyResult = {
  nav: number[];
  blockReturns: number[];
  turnover: number;
  stats: Stats;
  frozen: Stats | null;
  holdingsNow: string[];
};
export type Stats = { cagr: number; vol: number; sharpe: number; maxDrawdown: number; total: number; years: number };

export function computeStats(returns: number[], stepSessions: number): Stats {
  const perYear = 252 / stepSessions;
  let nav = 1;
  let peak = 1;
  let maxDrawdown = 0;
  for (const r of returns) {
    nav *= 1 + r;
    peak = Math.max(peak, nav);
    maxDrawdown = Math.min(maxDrawdown, nav / peak - 1);
  }
  const years = returns.length / perYear;
  const mean = returns.reduce((a, b) => a + b, 0) / Math.max(1, returns.length);
  const variance = returns.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(1, returns.length - 1);
  const vol = Math.sqrt(variance * perYear);
  const cagr = years > 0 && nav > 0 ? nav ** (1 / years) - 1 : 0;
  return { cagr, vol, sharpe: vol > 0 ? (mean * perYear) / vol : 0, maxDrawdown, total: nav - 1, years };
}

/** Replays a top-N strategy on the weekly panel. Rebalances every `every` sessions. */
export function runStrategy(panel: PanelData, settings: StrategySettings): StrategyResult {
  const blocksPerRebalance = Math.max(1, Math.round(settings.every / panel.step_sessions));
  let weights = new Map<number, number>();
  const blockReturns: number[] = [];
  const nav = [1];
  let turnoverSum = 0;
  let rebalances = 0;
  for (let b = 0; b < panel.dates.length; b += 1) {
    let cost = 0;
    if (b % blocksPerRebalance === 0) {
      const ranked = panel.top[b];
      const rankOf = new Map(ranked.map((index, position) => [index, position + 1]));
      const keep = [...weights.keys()].filter((index) => (rankOf.get(index) ?? Infinity) <= settings.buffer);
      const chosen: number[] = keep.slice(0, settings.holdings);
      for (const index of ranked) {
        if (chosen.length >= settings.holdings) break;
        if (!chosen.includes(index)) chosen.push(index);
      }
      const target = new Map(chosen.map((index) => [index, 1 / chosen.length]));
      let turnover = 0;
      for (const index of new Set([...weights.keys(), ...target.keys()])) {
        turnover += Math.abs((target.get(index) ?? 0) - (weights.get(index) ?? 0));
      }
      // From cash at the start: one full purchase.
      turnover *= settings.exposure;
      cost = turnover * (settings.costBps / 10000);
      turnoverSum += turnover;
      rebalances += 1;
      weights = target;
    }
    const row = panel.returns[b];
    let equity = 0;
    const drifted = new Map<number, number>();
    let total = 0;
    for (const [index, weight] of weights) {
      const r = (row[index] ?? 0) / 10000;
      equity += weight * r;
      drifted.set(index, weight * (1 + r));
      total += weight * (1 + r);
    }
    for (const [index, value] of drifted) drifted.set(index, value / total);
    weights = drifted;
    const r = settings.exposure * equity - cost;
    blockReturns.push(r);
    nav.push(nav[nav.length - 1] * (1 + r));
  }
  const frozenStart = panel.segment.indexOf("f");
  const latestRanked = panel.top[panel.top.length - 1] ?? [];
  return {
    nav,
    blockReturns,
    turnover: rebalances ? turnoverSum / rebalances : 0,
    stats: computeStats(blockReturns, panel.step_sessions),
    frozen: frozenStart >= 0 ? computeStats(blockReturns.slice(frozenStart), panel.step_sessions) : null,
    holdingsNow: latestRanked.slice(0, settings.holdings).map((index) => panel.tickers[index]),
  };
}

export const CORE_CONTROL: StrategySettings = { holdings: 10, every: 10, exposure: 0.75, buffer: 15, costBps: 10 };

// ---------------------------------------------------------------------------
// Forecast challenge

export type ChallengeEntry = { id: string; handle: string; picks: string[]; submittedAt: number; result?: SettledResult };
export type SettledResult = {
  lockDate: string;
  exitDate: string;
  picks: number;
  model: number;
  spy: number | null;
  modelPicks: string[];
};
export type EntryStatus =
  | { kind: "waiting"; entry: ChallengeEntry }
  | { kind: "open"; entry: ChallengeEntry; lockDate: string; asOf: string; sessions: number; picks: number; model: number; modelPicks: string[] }
  | { kind: "settled"; entry: ChallengeEntry; result: SettledResult }
  | { kind: "void"; entry: ChallengeEntry; reason: string };

/** UTC instant of 16:00 New York time on a calendar date (YYYY-MM-DD). */
export function closeInstant(date: string): number {
  const noonUtc = new Date(`${date}T12:00:00Z`);
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", timeZoneName: "shortOffset" }).formatToParts(noonUtc);
  const offset = parts.find((part) => part.type === "timeZoneName")?.value ?? "GMT-5";
  const match = offset.match(/GMT([+-]\d+)(?::(\d+))?/);
  const hours = match ? Number(match[1]) : -5;
  const minutes = match?.[2] ? Number(match[2]) * Math.sign(hours) : 0;
  return Date.parse(`${date}T16:00:00Z`) - (hours * 60 + minutes) * 60_000;
}

function basketReturn(data: ChallengeData, tickers: string[], from: number, to: number): number | null {
  const values: number[] = [];
  for (const ticker of tickers) {
    const column = data.tickers.indexOf(ticker);
    if (column < 0) return null;
    const start = data.closes[from][column];
    const end = data.closes[to][column];
    // A stock with no close is held flat at its last known price.
    if (start == null || start <= 0) return null;
    let last = end;
    for (let i = to; last == null && i > from; i -= 1) last = data.closes[i][column];
    values.push((last ?? start) / start - 1);
  }
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
}

/** Works out where an entry stands. Entry price is the first close after submission. */
export function evaluateEntry(entry: ChallengeEntry, data: ChallengeData): EntryStatus {
  if (entry.result) return { kind: "settled", entry, result: entry.result };
  const lock = data.dates.findIndex((date) => closeInstant(date) > entry.submittedAt);
  if (lock < 0) return { kind: "waiting", entry };
  if (lock === 0 && closeInstant(data.dates[0]) - entry.submittedAt > 5 * 86_400_000) {
    return { kind: "void", entry, reason: "Older than the published closes" };
  }
  // The model's picks are the top 10 from the last close before the lock: what a visitor could see.
  const modelDate = data.dates[Math.max(0, lock - 1)];
  const modelPicks = data.model_top10[modelDate] ?? data.model_top10[data.dates[lock]] ?? [];
  if (!modelPicks.length) return { kind: "void", entry, reason: "No model forecast for the lock date" };
  const horizon = data.horizon_sessions;
  const exit = lock + horizon;
  const last = Math.min(exit, data.dates.length - 1);
  const picks = basketReturn(data, entry.picks, lock, last);
  const model = basketReturn(data, modelPicks, lock, last);
  if (picks == null || model == null) return { kind: "void", entry, reason: "Missing closing prices" };
  if (exit <= data.dates.length - 1) {
    const spyStart = data.spy[lock];
    const spyEnd = data.spy[exit];
    return {
      kind: "settled",
      entry,
      result: {
        lockDate: data.dates[lock],
        exitDate: data.dates[exit],
        picks,
        model,
        spy: spyStart && spyEnd ? spyEnd / spyStart - 1 : null,
        modelPicks,
      },
    };
  }
  return { kind: "open", entry, lockDate: data.dates[lock], asOf: data.dates[last], sessions: last - lock, picks, model, modelPicks };
}

export const HANDLE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9 _.-]{1,18}[A-Za-z0-9]$/;
const RESERVED = ["salarium", "admin", "model", "core", "moderator", "official"];
const BLOCKED = ["nigg", "fagg", "retard", "cunt", "kike", "spic", "chink", "hitler", "nazi"];

export function validHandle(raw: string): string | null {
  const handle = raw.normalize("NFKC").trim().replace(/\s+/g, " ");
  if (!HANDLE_PATTERN.test(handle)) return null;
  const folded = handle.toLowerCase().replace(/[^a-z0-9]/g, "").replace(/0/g, "o").replace(/1/g, "i").replace(/3/g, "e").replace(/4/g, "a").replace(/5/g, "s");
  if (RESERVED.some((word) => folded.includes(word))) return null;
  if (BLOCKED.some((word) => folded.includes(word))) return null;
  return handle;
}

export const MAX_PICKS = 5;
