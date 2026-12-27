import Link from "next/link";
import latest from "../../public/data/visitor/latest.json";
import { formatDate } from "@/lib/format";
import SymbolSearch from "./symbol-search";

export function ToolLaunch({ full = false }: { full?: boolean }) {
  return (
    <section className="site-container tool-launch" aria-label="Try it">
      <div className="tool-label">
        <span>{full ? "Core model" : "Try it"}</span>
        <span>{latest.count} stocks <b aria-hidden="true">/</b> Close {formatDate(latest.date)}</span>
      </div>
      <div className="tool-options">
        <div>
          <h2><Link className="tool-title" href="/tools/ticker">Test a ticker</Link></h2>
          <p>See a stock’s rank, the signals behind it and how earlier forecasts performed.</p>
          <SymbolSearch />
        </div>
        <div>
          <h2>Build a strategy</h2>
          <p>Choose holdings, exposure and rebalance frequency. Compare your backtest with Core and SPY.</p>
          <Link className="tool-open" href="/tools/strategy">Open strategy builder <span aria-hidden="true">→</span></Link>
        </div>
      </div>
    </section>
  );
}
