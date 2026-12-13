import "../study.css";
import fs from "node:fs";
import Link from "next/link";
import results from "../../../../public/data/challengers.json";
import { GITHUB_URL } from "@/lib/site-config";
import { pct, usd } from "@/lib/verdict";
import { formatDate } from "@/lib/format";

export const metadata = { title: "Forward validation", description: "Dated forecasts scored after the fact by an independent audit, shadow accounts and the residual return experiment. Exploratory: no result opens an account." };
type Account = {nav:number;status:string;benchmark:number;rebalance:string|null};
type Lab = {date:string; recorded_at:string; matched:number; eligible:number; grouped:number; forecasts:number; resolved:number; trials:number;
  accounts:Record<string,Account>; agents:Record<string,string>; latest_ic:Record<string,number>|null;
  last_trials:{id:string;parent:string;mask:string[];score:number;reason:string}[]};
const names: Record<string,string> = {core:"Frozen score",expanding:"Expanding history",rolling:"Rolling three years",online:"Online · 90-day half-life",ensemble:"Rank ensemble",search:"Research candidate",momentum:"12–1 momentum",short:"20-session momentum",rsi:"RSI reversal"};
const tests:Record<string,string> = {
  machine:"Can the three price models predict residual returns?",
  quality:"Do profitable firms with lower leverage rank better?",
  adaptive:"Does the adaptive blend predict residual returns?",
  adaptive_minus_equal:"Does learning beat equal weighting?",
  adaptive_minus_core:"Does the blend beat the frozen Core score?"
};
type Study = {
  date:string; recorded_at:string; coverage:number; eligible:number; latest_filed:string;
  forecasts:number; settled:number; weights:Record<string,number>; window:number;
  latest_loss:Record<string,number>|null; hash:string; lock:string; filings:string;
  sensitivity?:Record<string,{lower:number;upper:number;decision:string}>;
  validation:{n:number; required:number; results:Record<string,{
    mean:number; lower:number|null; upper:number|null; decision:string
  }>};
};
function StudyPanel({s,latest}:{s:Study;latest?:string}){
  const {n, required, results:testsRun}=s.validation;
  const labels:Record<string,string> = {expanding:"All history",rolling:"Last three years",online:"Recent data",quality:"Profitability and leverage"};
  return <div className="study-panel">
    {latest && s.date < latest && <p role="status">The study is behind the market ledger. The figures below use the last verified forecast.</p>}
    <div className="study-stamp">
      <strong>Market close · {formatDate(s.date)}</strong>
      <span>Recorded {new Date(s.recorded_at).toISOString().slice(0,16).replace("T"," ")} UTC</span>
    </div>
    <div className="study-split">
      <div>
        <h2>What goes into the ranking</h2>
        <p><strong>{s.coverage} of {s.eligible} stocks</strong> had both market scores and a qualifying annual report. We compare net income and liabilities with assets from the same filing.</p>
        <div className="study-bar" aria-hidden="true">{Object.entries(labels).map(([key])=><i key={key} style={{width:pct(s.weights[key],4)}}/>)}</div>
        <table className="study-weights">
          <thead><tr><th>Input</th><th>Weight</th><th>Last error</th></tr></thead>
          <tbody>{Object.entries(labels).map(([key,label])=><tr key={key}><th scope="row"><i/>{label}</th><td>{pct(s.weights[key])}</td><td>{s.latest_loss?.[key]?.toFixed(3)??"Pending"}</td></tr>)}</tbody>
        </table>
        <p className="hp-note">{s.window ? `Weights use errors from ${s.window} earlier forecasts.` : "Weights start equal until the first outcome is available for training."} Lower mean squared error on adjusted ranks earns more weight. Each input keeps at least 12.5%.</p>
      </div>
      <div>
        <h2>Independent validation</h2>
        <div className="study-count"><b>{n} / {required}</b> periods complete</div>
        <div className="study-clock" aria-hidden="true">{Array.from({length:required},(_,i)=><i key={i} data-done={i<n}/>)}</div>
        <p>Each period covers 20 trading sessions. All five tests use the same stocks within a period. The validator waits for all {required} nonoverlapping periods before judging the five claims together.</p>
        <ol className="study-tests">{Object.entries(tests).map(([key,label])=>{
          const r=testsRun[key];
          const guard=s.sensitivity?.[key];
          return <li key={key}>{label}{r && <div><strong>{guard?.decision??"Awaiting sensitivity check"}</strong><br/>Registered estimate · {r.mean.toFixed(4)} {r.lower!=null && r.upper!=null && `[${r.lower.toFixed(4)}, ${r.upper.toFixed(4)}]`}{guard && <div>Persistence check [{guard.lower.toFixed(4)}, {guard.upper.toFixed(4)}]</div>}</div>}</li>;
        })}</ol>
      </div>
    </div>
    <details className="study-notes">
      <summary>Data sources and statistical safeguards</summary>
      <p>{s.filings}. The most recent filing in this sample was {formatDate(s.latest_filed)}. Missing filings reduce coverage. The stock list favors surviving companies.</p>
      <p>Outcomes run from the next close through the following 20 sessions. We remove the effects of market beta, volatility and two momentum measures from both rankings and realized returns. The test measures their remaining correlation, or the difference between two correlations.</p>
      <p>Of {s.forecasts} dated forecasts, {s.settled} have outcomes. The learning rule uses up to 63 completed daily forecasts, which can overlap. Validation applies a separate calendar, accounts for serial dependence and adjusts for five comparisons. Its approximate intervals target 95% coverage across the family. In simulations, persistent errors made that test too confident. We also require the direction to hold across a range of assumptions about how long errors persist. This second check can only make a result inconclusive. A positive result still needs a separate cost and risk test.</p>
      <p>Forecast {s.hash.slice(0,12)} · Protocol {s.lock.slice(0,12)}</p>
    </details>
    <p className="study-links"><a href={GITHUB_URL+"/blob/main/lab/protocol-v2.md"}>Registered protocol</a>
      <a href={GITHUB_URL+"/blob/main/study_ledger/v2/forecasts/"+s.date+".json"}>Frozen forecast</a>
      <a href={GITHUB_URL+"/blob/main/lab/validation.py"}>Validation code</a>
      <a href={GITHUB_URL+"/blob/main/lab/sensitivity.md"}>Stress tests</a></p>
  </div>;
}
const file = "public/data/lab.json";

export default function LabPage(){
 const lab:Lab|null = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file,"utf8")) : null;
 const studyFile="public/data/study.json";
 const study:Study|null=fs.existsSync(studyFile) ? JSON.parse(fs.readFileSync(studyFile,"utf8")) : null;
 return <main id="main-content" className="site-main lab-report">
  <section className="page-section">
    <div className="research-credit">Salarium / Performance / Forward validation</div>
    <h1>Can financial statements improve stock rankings?</h1>
    <p className="research-lead">Three machine learning models study price movements. A fourth signal uses annual reports. Each day the lab records a prediction, measures past errors and adjusts how much each signal counts.</p>
    <p className="study-links"><Link href="/lab/discovery">Discovery engine: machine-generated fundamental ideas and why each was rejected</Link></p>
    {study ? <StudyPanel s={study} latest={lab?.date}/> : <p>The first qualifying forecast is pending. <a href={GITHUB_URL+"/blob/main/lab/protocol-v2.md"}>Read the registered test</a></p>}
    {lab ? <>
      <h2>Separate paper accounts</h2>
      <p>These eight accounts compare price signals across the broader stock list. The financial statement experiment above only ranks stocks. It has no trading authority.</p>
      <dl className="lab-summary">{[["Signal date",formatDate(lab.date)],["Scored stocks",lab.eligible],["Forecast dates",lab.forecasts],["Resolved dates",lab.resolved],["Feature sets tested",lab.trials]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>

      <p>{lab.matched} stocks qualified for a matched comparison. Each account starts with $100,000, targets 20 stocks at 5% each and trades every ten sessions. Costs are 0.10% of traded value. We limit each known two-digit SEC industry to five positions. The filing history covers {lab.grouped} matched stocks. Unclassified names have no industry cap.</p>
      <div className="account-scroll" tabIndex={0} role="region" aria-label="Model accounts"><table className="cmp-table">
       <thead><tr><th>Ranking</th><th>Value</th><th>Latest action</th><th>Residual IC</th></tr></thead>
       <tbody>{Object.entries(lab.accounts).map(([key,a])=><tr key={key}><th scope="row">{names[key]??key}</th><td>{usd(a.nav)}</td><td>{a.status}</td><td>{lab.latest_ic?.[key]?.toFixed(3)??"Pending"}</td></tr>)}</tbody>
      </table></div>
      <p className="hp-note">Recorded {new Date(lab.recorded_at).toISOString().slice(0,16).replace("T"," ")} UTC. The frozen score here uses the same 20-stock construction as its challengers. The original <Link href="/portfolios/core">ten-stock accounts</Link> remain independent. IC measures the rank correlation with subsequent residual returns.</p>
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
