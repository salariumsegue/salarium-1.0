import { listYears, pct, usd, type Verdict } from "@/lib/verdict";
import { formatDate } from "@/lib/format";

type UniverseRow = Record<string, string | number | boolean | null>;

export function verdictHeadline(v: Verdict): string {
  return `Not proven. The backtest beat SPY, but with ${Math.round(Math.abs(v.salarium.maxDrawdown) / Math.abs(v.spy.maxDrawdown) * 10) / 10}× its worst loss, and there is no forward record yet to confirm it.`;
}

export function VerdictReasons({ v, pit }: { v: Verdict; pit?: UniverseRow }) {
  const signalGap = v.salarium.annualReturn - v.signalOff.annualReturn;
  return (
    <ul>
      <li>
        <b>For it:</b> over {v.period.rebalances} out-of-sample rebalances ({formatDate(v.period.start)} to {formatDate(v.period.end)}) the simulated account returned {pct(v.salarium.annualReturn)} a year after modeled costs, against {pct(v.spy.annualReturn)} for SPY. Its Sharpe ratio was {v.salarium.sharpe.toFixed(2)} against {v.spy.sharpe.toFixed(2)}.
      </li>
      <li>
        <b>Against it:</b> it fell {pct(Math.abs(v.salarium.maxDrawdown))} from peak to trough (SPY: {pct(Math.abs(v.spy.maxDrawdown))}) and swung {pct(v.salarium.volatility, 0)} a year against {pct(v.spy.volatility, 0)}. It lost money in {listYears(v.losingYears)}{listYears(v.yearsBehindSpy) === listYears(v.losingYears) ? ", the only years it trailed SPY" : ` and trailed SPY in ${listYears(v.yearsBehindSpy)}`}. All of the gain came after 2022.
      </li>
      <li>
        <b>The model added little:</b> the same portfolio with the ranking signal switched off returned {pct(v.signalOff.annualReturn)} with a Sharpe of {v.signalOff.sharpe.toFixed(2)}. The signal added {pct(signalGap)} a year and no risk-adjusted return. Most of the result comes from holding 10 volatile stocks and the risk weighting, not from stock picking.
      </li>
      <li>
        <b>The test flatters itself:</b> the 500 stocks are today&apos;s most liquid names, applied to past dates, so companies that later failed are missing.
        {pit && typeof pit.annualized_net_return_liquid500 === "number" && typeof pit.annualized_net_return_broad_pit === "number" && (
          <> When an earlier version was re-run on stocks as they were actually listed at the time, its return fell from {pct(pit.annualized_net_return_liquid500)} to {pct(pit.annualized_net_return_broad_pit)} a year and the ranking correlation turned negative.</>
        )}{" "}The settings were also chosen after looking at this same history.
      </li>
      <li>
        <b>No forward record yet:</b> the paper accounts have {v.forward.closes} recorded {v.forward.closes === 1 ? "close" : "closes"}{v.forward.lastClose ? `, the last on ${formatDate(v.forward.lastClose)}` : ""}. Until several months of closes exist, nothing here has been tested on data that did not exist when the model was built.
      </li>
    </ul>
  );
}

export function ComparisonTable({ v }: { v: Verdict }) {
  const rows: Array<[string, string, string, boolean]> = [
    ["Annual return, after costs", pct(v.salarium.annualReturn), pct(v.spy.annualReturn), false],
    ["Annual volatility", pct(v.salarium.volatility), pct(v.spy.volatility), true],
    ["Sharpe ratio", v.salarium.sharpe.toFixed(2), v.spy.sharpe.toFixed(2), false],
    ["Worst peak-to-trough loss", pct(v.salarium.maxDrawdown), pct(v.spy.maxDrawdown), true],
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
