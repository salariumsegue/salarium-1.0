import fs from "node:fs";
import {GITHUB_URL} from "@/lib/site-config";
import discovery from "../../../public/data/discovery.json";
import "./intel.css";

type Stat={n:number;mean:number|null};
type Formula=string|[string,Formula,Formula];
function expression(t:Formula):string{
 return typeof t==="string"?t.replaceAll("_"," "):t[0]+"("+expression(t[1])+", "+expression(t[2])+")";
}
type State={months:number;mean_ic:number|null};
type Audit={through:string;pending:number;independent:number;required:number;trailing:Record<string,number>;history:{date:string}[]};
type Report={
 generation?:string;
 macro?:{signals:Record<string,{high:State;normal:State;high_minus_normal:number|null}>};
 context?:{signals:Record<string,{high:State;normal:State;high_minus_normal:number|null}>};
 search?:{attempts:number;folds:{year:number;mechanism:string;formula:Formula;mean_ic:number|null;months:number}[]};
 sensitivity?:{coverage:{usable:number;proxy_rows:number};models:{name:string;adjusted:Stat}[]};
 first:string;last:string;coverage:{annual?:{added:number;earlier:number;delayed_instants:number};available:number;classified:number;usable:number;unresolved:number};
 recovery:{before:number;missing:number;recovered:number;symbols:string[]};
 models:{name:string;difference:number;interval:number[]|null;paired_interval:number[]|null;raw:Stat;adjusted:Stat;above:Stat;below:Stat}[];
 folds:{year:number;last_training_exit:string;ideas:Record<string,{driver:string;condition:string;direction:number;reason:string}>}[]};
const labels:Record<string,string>={ridge:"Linear baseline",forest:"Random forest",boosting:"Gradient boosting",quality:"Cash quality",investment:"Investment",fragility:"Balance sheet"};
function cell(s:Stat){
 return <td>{s.mean==null?"—":s.mean.toFixed(4)} <small>({s.n})</small></td>;
}
export default function Intelligence(){
 const file="public/data/intelligence.json";
 const report:Report|null=fs.existsSync(file)?JSON.parse(fs.readFileSync(file,"utf8")):null;
 const archiveFile="public/data/archive-coverage.json";
 const archive:{symbols:number;rows:number}|null=fs.existsSync(archiveFile)?JSON.parse(fs.readFileSync(archiveFile,"utf8")):null;
 const auditFile="public/data/attribution.json";
 const audit:Audit|null=fs.existsSync(auditFile)?JSON.parse(fs.readFileSync(auditFile,"utf8")):null;
 const retired=JSON.parse(fs.readFileSync("public/data/retired.json","utf8")) as {checked:string[];matched:number;rows:number};
 const runs=discovery.generations;
 const scale=Math.max(3.5,...runs.map(g=>Math.max(g.critical_t,g.best_t)));
 return <section className="rs-section intel" aria-labelledby="intel-title">
   <div className="research-credit">Research intelligence / Development sample</div>
   <h2 id="intel-title">How close did each generation get?</h2>
   <p>Each green bar shows the strongest result in that generation. The white tick marks its statistical threshold. A higher score alone cannot pass the other checks.</p>
   <div className="intel-runs">
    {runs.map(g=><div key={g.generation}><b>Gen {g.generation}</b><span aria-hidden="true"><i style={{width:Math.max(0,g.best_t)/scale*100+"%"}}/><em style={{left:g.critical_t/scale*100+"%"}}/></span><strong>{g.best_t.toFixed(2)} / {g.critical_t.toFixed(2)}</strong><small>{g.survived} of {g.tested} passed</small></div>)}
   </div>
   <p>Earlier screens could use a return ending after the development cutoff. Their original scores remain on record. <a href={GITHUB_URL+"/blob/main/docs/phase3-audit.md"}>Read the independent audit</a>.</p>
   {audit && <>
     <h2>How are the forecasts holding up?</h2>
     <p>Verified through {audit.through} · {audit.pending} pending · {audit.history.length} settled · {audit.independent} of {audit.required} non-overlapping tests.</p>
     {audit.history.length>0?<details><summary>Mean squared error over the last {Math.min(63,audit.history.length)} settled forecasts</summary>
       <p>Errors compare standardized ranks after risk controls. Lower is better. Daily observations overlap.</p>
       {Object.entries(audit.trailing).map(([name,v])=><p key={name}>{name} · {v.toFixed(4)}</p>)}
     </details>:<p>The first forecast must reach its scheduled exit before we can measure error.</p>}
     <a href={GITHUB_URL+"/blob/main/web/public/data/attribution.json"}>Forecast hashes and loss attribution</a>
   </>}
   <h2>Do the rankings survive sector controls?</h2>
   {report ? <>
    <p>Annual walk-forward tests from {report.first} to {report.last}. Each entry shows mean monthly rank correlation with next-close, 21-session returns and the number of months in parentheses. Higher is better. These exploratory results cannot open accounts.</p>
    <div className="intel-scroll" tabIndex={0} role="region" aria-label="Model and regime results"><table>
    <thead><tr><th>Model or idea</th><th>Risk adjusted</th><th>With sectors</th><th>Above trend</th><th>Below trend</th></tr></thead>
    <tbody>{report.models.map(m=><tr key={m.name}><th>{labels[m.name]??m.name}</th>{cell(m.raw)}{cell(m.adjusted)}{cell(m.above)}{cell(m.below)}</tr>)}</tbody></table></div>
    <p>Both comparisons remove volatility, beta and short and long momentum. The sector test also removes broad SEC industry differences. Trend splits use that adjusted score and SPY’s trailing 200-session average. Small samples can be misleading.</p>
    <details><summary>Does any approach improve on the linear model?</summary>
    <p>Paired monthly differences after sector controls. Approximate 95% simultaneous intervals cover six model scores and five comparisons with the baseline. Intervals spanning zero leave the direction unresolved.</p>
    {report.models.filter(m=>m.name!=="ridge").map(m=><p key={m.name}><b>{labels[m.name]}</b> · {m.difference.toFixed(4)} {m.paired_interval ? "["+m.paired_interval.map(x=>x.toFixed(4)).join(", ")+"]":"Insufficient history"}</p>)}
    <a href={GITHUB_URL+"/blob/main/web/public/data/intelligence.json"}>Monthly scores and input hashes</a>
    </details>
    <details><summary>What the research agents proposed</summary>
      {report.folds.slice().reverse().map(f=><div key={f.year}><h3>{f.year} · trained through {f.last_training_exit}</h3>
      {Object.entries(f.ideas).map(([key,h])=><p key={key}><b>{labels[key]}</b> · {h.direction>0?"+":"−"} ({h.driver.replaceAll("_"," ")} × {h.condition.replaceAll("_"," ")})<br/>{h.reason}</p>)}</div>)}
    </details>
    {report.context && <>
    <h2>What changes when volatility rises?</h2>
    <p>High volatility means SPY’s prior 21-session volatility exceeded its trailing 252-session median. The table shows sector-adjusted rank correlations and months observed. These comparisons are exploratory.</p>
    <div className="intel-scroll" tabIndex={0} role="region" aria-label="Volatility comparisons"><table>
    <thead><tr><th>Signal</th><th>Normal</th><th>High</th><th>Difference</th></tr></thead>
    <tbody>{Object.entries(report.context.signals).map(([name,s])=><tr key={name}><th>{name.replaceAll("_"," ")}</th>
    {cell({mean:s.normal.mean_ic,n:s.normal.months})}{cell({mean:s.high.mean_ic,n:s.high.months})}<td>{s.high_minus_normal?.toFixed(4)??"—"}</td></tr>)}</tbody>
    </table></div></>}
    {report.macro && <details><summary>Does a flattening Treasury curve matter?</summary>
    <p>We compare months when the 10-year minus 2-year spread narrowed over the previous 63 observations with all other months. The archive may include revisions.</p>
    <div className="intel-scroll" tabIndex={0} role="region" aria-label="Yield curve comparisons"><table><thead><tr><th>Signal</th><th>Other</th><th>Flattening</th><th>Difference</th></tr></thead><tbody>
    {Object.entries(report.macro.signals).map(([name,s])=><tr key={name}><th>{name.replaceAll("_"," ")}</th>{cell({mean:s.normal.mean_ic,n:s.normal.months})}{cell({mean:s.high.mean_ic,n:s.high.months})}<td>{s.high_minus_normal?.toFixed(4)??"—"}</td></tr>)}</tbody></table></div></details>}
    {report.search && <details><summary>Symbolic search · {report.search.attempts} candidate evaluations</summary>
    <p>Each year, three agents evolve formulas using earlier outcomes. Here are their selections and subsequent monthly rank correlations. Repeated searches on the same years cannot establish independent evidence.</p>
    {report.search.folds.map(f=><p key={f.year+f.mechanism}><b>{f.year} · {f.mean_ic?.toFixed(4)??"—"}</b> ({f.months} months) · {expression(f.formula)}</p>)}
    <a href={GITHUB_URL+"/blob/main/research_search/"+report.generation+".json"}>All training trials</a></details>}
    <details><summary>Historical coverage and unresolved gaps</summary>
    <p>Repaired {report.recovery.recovered} of {report.recovery.before} missing membership symbols using verified issuer continuity. {report.recovery.symbols.join(", ")}. {report.recovery.missing} remain unresolved. Delisting proceeds are unverified.</p>
    <p>BHGE history starts with the combined issuer in July 2017. A separate audit matched {retired.rows.toLocaleString("en-US")} quotes across {retired.matched} candidate symbols before this round of repairs. {retired.checked.length} passed the return comparison. These counts overlap the other archives. <a href={GITHUB_URL+"/blob/main/web/public/data/retired.json"}>Review archive evidence</a>.</p>
    {archive && <p>A separate archive matched {archive.rows.toLocaleString("en-US")} daily prices across {archive.symbols} missing symbols by ticker and membership dates. These quotes stay outside the models until issuer identity, corporate actions and delisting proceeds are verified.</p>}
    <p>{report.coverage.classified.toLocaleString("en-US")} of {report.coverage.available.toLocaleString("en-US")} priced stock-months have dated industry codes. {report.coverage.usable.toLocaleString("en-US")} meet input and group-size requirements. {report.coverage.unresolved} of these lack outcomes. Missing exits can still bias estimates.</p>
    {report.coverage.annual && <p>Public fiscal periods yielded {report.coverage.annual.added} additional annual figures and {report.coverage.annual.earlier} earlier observations. We delayed {report.coverage.annual.delayed_instants} balance-sheet figures until the fiscal year was identifiable.</p>}
    {report.sensitivity && <p>A separate sensitivity test uses assets less parent equity for {report.sensitivity.coverage.proxy_rows} rows. This includes minority claims and is excluded from the main scores. <a href={GITHUB_URL+"/blob/main/docs/phase4.md"}>Methods and limits</a></p>}
    </details>
   </>:<p>Awaiting the first verified development run.</p>}
 </section>;
}
