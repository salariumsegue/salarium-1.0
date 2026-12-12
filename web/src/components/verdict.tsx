import { listYears, pct, usd, type Verdict } from "@/lib/verdict";
import { formatDate } from "@/lib/format";

type UniverseRow = Record<string, string | number | boolean | null>;

export function verdictHeadline(v: Verdict): string {
  return `Salarium beat SPY in the backtest. Its worst drawdown was ${(Math.abs(v.salarium.maxDrawdown) / Math.abs(v.spy.maxDrawdown)).toFixed(1)} times as deep. The ranking advantage remains unproven.`;
}

export function VerdictReasons({ v, pit }: { v: Verdict; pit?: UniverseRow }) {
  const signalGap = v.salarium.annualReturn - v.signalOff.annualReturn;
  return (
    <ul>
      <li>
        <b>Returns.</b> Over {v.period.rebalances} out-of-sample rebalances ({formatDate(v.period.start)} to {formatDate(v.period.end)}) the simulated account returned {pct(v.salarium.annualReturn)} a year after modeled costs, against {pct(v.spy.annualReturn)} for SPY. Its Sharpe ratio was {v.salarium.sharpe.toFixed(2)} against {v.spy.sharpe.toFixed(2)}.
      </li>
      <li>
        <b>Risk.</b> It fell {pct(Math.abs(v.salarium.maxDrawdown))} from peak to trough (SPY: {pct(Math.abs(v.spy.maxDrawdown))}) and swung {pct(v.salarium.volatility, 0)} a year against {pct(v.spy.volatility, 0)}. It lost money in {listYears(v.losingYears)}{listYears(v.yearsBehindSpy) === listYears(v.losingYears) ? ", the only years it trailed SPY" : ` and trailed SPY in ${listYears(v.yearsBehindSpy)}`}. All of the gain came after 2022.
      </li>
      <li>
        <b>Position sizing.</b> Both rules selected the same stocks. Using risk weights alone returned {pct(v.signalOff.annualReturn)} annually with a Sharpe ratio of {v.signalOff.sharpe.toFixed(2)}. Blending the score into the weights added {(signalGap * 100).toFixed(1)} percentage points a year. This test leaves selection unchanged.
      </li>
      <li>
        <b>Overlapping returns.</b> The simulation restarts its ten-session schedule each January. Three year-end intervals overlap the next holding period, counting 25 sessions twice in total. The published return and risk estimates are provisional pending a continuous-calendar rerun.
      </li>
      <li>
        <b>Survivorship bias.</b> The 500 stocks are today&apos;s most liquid names, applied to past dates, so companies that later failed are missing.
        {pit && typeof pit.annualized_net_return_liquid500 === "number" && typeof pit.annualized_net_return_broad_pit === "number" && (
          <> When an earlier version was re-run on stocks as they were actually listed at the time, its return fell from {pct(pit.annualized_net_return_liquid500)} to {pct(pit.annualized_net_return_broad_pit)} a year and the ranking correlation turned negative.</>
        )}{" "}The settings were also chosen after looking at this same history.
      </li>
      <li>
        <b>Forward record.</b> The paper accounts have {v.forward.closes} recorded {v.forward.closes === 1 ? "close" : "closes"}{v.forward.lastClose ? `, the last on ${formatDate(v.forward.lastClose)}` : ""}. Gaps between recorded closes remain in the record.
      </li>
    </ul>
  );
}

export function ComparisonTable({ v }: { v: Verdict }) {
  const rows: Array<[string, string, string, boolean]> = [
    ["Annual return, after costs", pct(v.salarium.annualReturn), pct(v.spy.annualReturn), false],
    ["Annual volatility", pct(v.salarium.volatility), pct(v.spy.volatility), true],
    ["Sharpe ratio", v.salarium.sharpe.toFixed(2), v.spy.sharpe.toFixed(2), false],
    ["Max drawdown", pct(v.salarium.maxDrawdown), pct(v.spy.maxDrawdown), true],
    ["$100,000 became", usd(v.salarium.endingValue), usd(v.spy.endingValue), false],
  ];
  return (
    <table className="cmp-table">
      <caption>Simulated, {formatDate(v.period.start)} to {formatDate(v.period.end)}. Sharpe uses 10-day returns with no risk-free rate, the same way for both. SPY is buy-and-hold on adjusted closes. Shaded rows are where Salarium was worse.</caption>
      <thead><tr><th scope="col">Measure</th><th scope="col">Salarium</th><th scope="col">SPY</th></tr></thead>
      <tbody>
        {rows.map(([label, salarium, spy, worse]) => (
          <tr key={label} className={worse ? "worse" : undefined}><th scope="row">{label}</th><td>{salarium}</td><td>{spy}</td></tr>
        ))}
      </tbody>
    </table>
  );
}

export function YearTable({ v }: { v: Verdict }) {
  return (
    <table className="cmp-table">
      <caption>Calendar-year change in the simulated $100,000 account and in SPY over the same rebalance dates. {v.years.at(-1)?.partial ? `${v.years.at(-1)!.year} runs to ${formatDate(v.period.end)}.` : ""}</caption>
      <thead><tr><th scope="col">Year</th><th scope="col">Salarium</th><th scope="col">SPY</th><th scope="col">Difference</th></tr></thead>
      <tbody>
        {v.years.map((row) => {
          const gap = row.salarium - row.spy;
          return (
            <tr key={row.year}>
              <th scope="row">{row.year}{row.partial ? " (to date)" : ""}</th>
              <td className={row.salarium < 0 ? "neg" : undefined}>{pct(row.salarium)}</td>
              <td className={row.spy < 0 ? "neg" : undefined}>{pct(row.spy)}</td>
              <td className={gap < 0 ? "neg" : "pos"}>{gap >= 0 ? "+" : ""}{pct(gap)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
