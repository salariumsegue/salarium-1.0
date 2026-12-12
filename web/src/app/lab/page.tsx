import fs from "node:fs";
import Link from "next/link";
import results from "../../../public/data/challengers.json";
import { GITHUB_URL } from "@/lib/site-config";
import { pct, usd } from "@/lib/verdict";
import { formatDate } from "@/lib/format";

export const metadata = { title: "Research lab", description: "Dated forecasts, independent shadow accounts and the residual return experiment." };
type Account = {nav:number;status:string;benchmark:number;rebalance:string|null};
type Lab = {date:string; recorded_at:string; matched:number; eligible:number; grouped:number; forecasts:number; resolved:number; trials:number;
  accounts:Record<string,Account>; agents:Record<string,string>; latest_ic:Record<string,number>|null;
  last_trials:{id:string;parent:string;mask:string[];score:number;reason:string}[]};
const names: Record<string,string> = {core:"Frozen score",expanding:"Expanding history",rolling:"Rolling three years",online:"Online · 90-day half-life",ensemble:"Rank ensemble",search:"Research candidate",momentum:"12–1 momentum",short:"20-session momentum",rsi:"RSI reversal"};
const file = "public/data/lab.json";

export default function LabPage(){
 const lab:Lab|null = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file,"utf8")) : null;
 return <main id="main-content" className="site-main lab-report">
  <section className="page-section">
    <div className="research-credit">Research lab / Paper only</div>
    <h1>Does learning from new data improve the rankings?</h1>
    <p className="research-lead">Every close creates a dated set of predictions. Each model must wait for the next close to enter and another 20 trading sessions to learn from the outcome. Core stays frozen.</p>
    {lab ? <>
      <dl className="lab-summary">{[["Signal date",formatDate(lab.date)],["Scored stocks",lab.eligible],["Forecast dates",lab.forecasts],["Resolved dates",lab.resolved],["Feature sets tested",lab.trials]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      <h2>Forward comparison</h2>
      <p>{lab.matched} stocks qualified for a matched comparison. Each account starts with $100,000, targets 20 stocks at 5% each and trades every ten sessions. Costs are 0.10% of traded value. We limit each known two-digit SEC industry to five positions. The filing history covers {lab.grouped} matched stocks. Unclassified names have no industry cap.</p>
      <div className="account-scroll" tabIndex={0} role="region" aria-label="Model accounts"><table className="cmp-table">
       <thead><tr><th>Ranking</th><th>Value</th><th>Latest action</th><th>Residual IC</th></tr></thead>
       <tbody>{Object.entries(lab.accounts).map(([key,a])=><tr key={key}><th scope="row">{names[key]??key}</th><td>{usd(a.nav)}</td><td>{a.status}</td><td>{lab.latest_ic?.[key]?.toFixed(3)??"Pending"}</td></tr>)}</tbody>
      </table></div>
      <p className="hp-note">Recorded {new Date(lab.recorded_at).toISOString().slice(0,16).replace("T"," ")} UTC. The frozen score here uses the same 20-stock construction as its challengers. The original <Link href="/dashboard">ten-stock accounts</Link> remain independent. IC measures the rank correlation with subsequent residual returns.</p>
      <h2>What the agents found</h2>
      <p>These are rule-based analyses. The weekly search changes one input at a time, records the parent and evaluates the change on development data. Its highest-ranked variant gets a separate paper score. No agent can place orders or change Core.</p>
      <dl className="lab-grid">{Object.entries(lab.agents).map(([name,line])=><div key={name}><dt>{name}</dt><dd>{line}</dd></div>)}</dl>
      <h2>Latest generation</h2>
      <div className="account-scroll" role="region" aria-label="Feature trials" tabIndex={0}><table className="cmp-table">
       <thead><tr><th>Trial</th><th>Parent</th><th>Inputs</th><th>Error reduction</th><th>Decision</th></tr></thead>
       <tbody>{lab.last_trials.map(t=><tr key={t.id}><th scope="row">{t.id}</th><td>{t.parent}</td><td>{t.mask.join(", ")}</td><td>{t.score.toFixed(5)}</td><td>{t.reason}</td></tr>)}</tbody>
      </table></div>
      <p className="hp-note">Mean reduction in summed squared prediction error versus predicting zero across 26 development cohorts. Repeated searches reuse data. These scores cannot establish an edge.</p>
    </> : <p>The first dated cohort is awaiting publication.</p>}
    <h2>Historical replay</h2>
    <p>From {formatDate(results.start)} to {formatDate(results.last_exit)}, all seven variants used the same next-close execution, 20 equal positions and {results.periods} holding periods. The two momentum rules led on return. Every adaptive model’s 95% residual correlation interval included zero.</p>
    <div className="account-scroll" role="region" aria-label="Historical results" tabIndex={0}><table className="cmp-table">
      <thead><tr><th>Model</th><th>Return / yr</th><th>Sharpe</th><th>Worst loss</th><th>Return at 50 bps</th><th>Residual IC</th></tr></thead>
      <tbody>{Object.entries(results.models).map(([key,row])=><tr key={key}><th scope="row">{names[key]}</th><td>{pct(row[10].annual)}</td><td>{row[10].sharpe.toFixed(2)}</td><td>{pct(row[10].drawdown)}</td><td>{pct(row[50].annual)}</td><td>{row[10].ic.mean.toFixed(4)}</td></tr>)}</tbody>
    </table></div>
    <p className="hp-note">The replay uses a fixed, survivor-biased universe without historical industry caps. One missing FISV entry stayed in cash. Drawdowns use rebalance marks. Returns are simulations. No variant qualifies for promotion.</p>
    <h2>How the models learn</h2>
    <p>We remove linear exposure to market beta, long and short momentum, and volatility from each 20-session return cross-section. Ridge regressions learn from residuals using reversal, RSI, volatility and trend features. Monthly models use all history or three years. The online model discounts older data each day. The ensemble averages the three ranks.</p>
    <p><a href={GITHUB_URL+"/tree/main/research_ledger"}>Dated records</a> · <a href="/data/challengers.json">Replay data</a> · <a href={GITHUB_URL+"/tree/main/lab"}>Model code</a></p>
  </section></main>;
}
