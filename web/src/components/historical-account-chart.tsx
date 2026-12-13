"use client";

import { useEffect, useMemo, useState, type PointerEvent } from "react";

import history from "../../public/data/continuous.json";
import initial from "../../public/data/continuation.json";
type Point = {date:string;value:number;benchmark_value:number};
type HypotheticalAccountSnapshot = {points:Point[]; starting_balance:number; ending_balance:number; period:{start:string;end:string};benchmark:{ending_balance:number}};
const boundary = history.points.at(-1)!;
const stamp = (d:string) => Date.parse(d+"T00:00:00Z");

const WIDTH = 1200;
const HEIGHT = 440;
const TOP = 28;
const BOTTOM = 42;

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

export default function HistoricalAccountChart() {
  const [tail,setTail] = useState<Point[]>(initial.points);
  const [range,setRange] = useState("Full history");
  const [hover,setHover] = useState<number|null>(null);
  useEffect(()=>{
    async function update(){
      try {
        const response = await fetch("/data/continuation.json",{cache:"no-store"});
        if (!response.ok) return;
        const fresh: typeof initial = await response.json();
        if (fresh.base.date !== boundary.date || fresh.model !== initial.model ||
            !fresh.points.every((p,i)=> p.value>0 && p.benchmark_value>0 &&
              stamp(p.date)>stamp(i===0 ? boundary.date : fresh.points[i-1].date))) return;
        setTail(old=>fresh.points.length>old.length ? fresh.points : old);
      } catch { /* Retain the last verified close if offline. */ }
    }
    void update();
    const timer = setInterval(update,300000);
    window.addEventListener("focus", update);
    return ()=>{clearInterval(timer);window.removeEventListener("focus",update)};
  },[]);
  const snapshot = useMemo(()=>{
    const points = range==="Backtest" ? history.points : range==="Daily replay" ? [boundary,...tail] : [...history.points,...tail];
    const last=points.at(-1)!;
    return {points,starting_balance:100000,ending_balance:last.value,benchmark:{ending_balance:last.benchmark_value},period:{start:points[0].date,end:last.date}};
  },[range,tail]);
  const activeIndex = Math.min(hover ?? snapshot.points.length-1,snapshot.points.length-1);
  const chart = useMemo(() => buildChart(snapshot), [snapshot]);
  const active = snapshot.points[activeIndex];
  const activeX = chart.x(activeIndex);
  const activeY = chart.y(active.value);
  const activeBenchmarkY = chart.y(active.benchmark_value);
  const alignRight = activeX > WIDTH * 0.74;
  const tooltipY = Math.max(58, Math.min(activeY, activeBenchmarkY) - 24);

  function inspect(event: PointerEvent<SVGSVGElement>) {
    const bounds = event.currentTarget.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width));
    const cursor = ratio * WIDTH;
    setHover(snapshot.points.reduce((best,_,i)=>Math.abs(chart.x(i)-cursor)<Math.abs(chart.x(best)-cursor)?i:best,0));
  }

  return (
    <div className="account-chart-shell">
      <div className="range-tabs">{["Full history","Backtest","Daily replay"].map(r=><button key={r} type="button" aria-pressed={range===r} onClick={()=>{setRange(r);setHover(null)}}>{r}</button>)}</div>
      <p className="chart-totals"><b>{formatDate(active.date)}</b> <span>Salarium {currency.format(active.value)}</span> <span>SPY {currency.format(active.benchmark_value)}</span></p>
      <div className="account-chart-legend" aria-hidden="true">
        <span className="account-legend-model"><i />Salarium</span>
        <span className="account-legend-benchmark"><i />S&amp;P 500 / SPY</span>
      </div>
      <svg
        className="account-chart"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Hypothetical Salarium account versus the S&P 500 SPY total-return proxy from ${snapshot.period.start} to ${snapshot.period.end}. Salarium ends at ${currency.format(snapshot.ending_balance)} and SPY ends at ${currency.format(snapshot.benchmark.ending_balance)}.`}
        onPointerMove={inspect}
        onPointerLeave={() => setHover(null)}
      >

        {chart.gridValues.map((value) => (
          <g key={value}>
            <line x1="0" y1={chart.y(value)} x2={WIDTH} y2={chart.y(value)} className="account-grid-line" />
            <text x="0" y={chart.y(value) - 9} className="account-axis-value">{compactCurrency(value)}</text>
          </g>
        ))}

        {chart.yearMarkers.map((marker) => (
          <g key={marker.year}>
            <line x1={marker.x} y1={TOP} x2={marker.x} y2={HEIGHT - BOTTOM} className="account-year-line" />
            <text x={marker.x + 8} y={HEIGHT - 12} className="account-year-label">{marker.year}</text>
          </g>
        ))}

        <line x1="0" y1={chart.y(snapshot.starting_balance)} x2={WIDTH} y2={chart.y(snapshot.starting_balance)} className="account-start-line" />
        {range==="Full history" && <g><rect x={chart.x(history.points.length-1)} y={TOP} width={WIDTH-chart.x(history.points.length-1)} height={HEIGHT-TOP-BOTTOM} fill="#006a58" opacity=".08"/><line x1={chart.x(history.points.length-1)} x2={chart.x(history.points.length-1)} y1={TOP} y2={HEIGHT-BOTTOM} stroke="#006a58" strokeDasharray="4 5"/></g>}
        <path d={chart.benchmarkPath} className="account-benchmark-line" />
        <path d={chart.linePath} className="account-line" />

        <line x1={activeX} y1={TOP} x2={activeX} y2={HEIGHT - BOTTOM} className="account-cursor" />
        <circle cx={activeX} cy={activeY} r="6" className="account-point" />
        <circle cx={activeX} cy={activeBenchmarkY} r="5" className="account-benchmark-point" />
        <g transform={`translate(${alignRight ? activeX - 18 : activeX + 18} ${tooltipY})`} textAnchor={alignRight ? "end" : "start"}>
          <text className="account-tooltip-value">Salarium {currency.format(active.value)}</text>
          <text y="21" className="account-tooltip-benchmark">SPY {currency.format(active.benchmark_value)}</text>
          <text y="42" className="account-tooltip-date">{formatDate(active.date)}</text>
        </g>
      </svg>
      <p className="account-chart-hint">Log scale · Latest close {formatDate(tail.at(-1)!.date)} · Checks for a new close every five minutes. Market prices update after the US close.</p>
      <p className="hp-note">Through June 18, 2026, the chart uses the corrected ten-session backtest. The shaded continuation replays the frozen model at 75% equity with the balance in BIL, next-close trades and 0.10% costs per dollar traded. The model was frozen in August, so earlier replay dates use hindsight. This simulation is separate from the <a href="/portfolios/core">paper accounts</a>.</p>
    </div>
  );
}

function buildChart(snapshot: HypotheticalAccountSnapshot) {
  const values = snapshot.points.flatMap((point) => [point.value, point.benchmark_value]);
  const minimum = Math.min(...values);
  const maximum = Math.max(...values);
  // Log scale, so a 50% fall looks the same size in 2022 as in 2025.
  const floor = Math.log(minimum * 0.92);
  const ceiling = Math.log(maximum * 1.06);
  const start=stamp(snapshot.period.start);
  const x = (index: number) => (stamp(snapshot.points[index].date)-start)/Math.max(1,stamp(snapshot.period.end)-start)*WIDTH;
  const y = (value: number) => TOP + ((ceiling - Math.log(value)) / (ceiling - floor)) * (HEIGHT - TOP - BOTTOM);
  const pathFor = (value: (point: HypotheticalAccountSnapshot["points"][number]) => number) => snapshot.points
    .map((point, index) => `${index ? "L" : "M"}${x(index).toFixed(2)} ${y(value(point)).toFixed(2)}`)
    .join(" ");
  const linePath = pathFor((point) => point.value);
  const benchmarkPath = pathFor((point) => point.benchmark_value);
  const years = new Map<string, number>();
  snapshot.points.forEach((point, index) => {
    const year = point.date.slice(0, 4);
    if (!years.has(year)) years.set(year, index);
  });
  const yearMarkers = [...years].filter(([,i])=>x(i)<WIDTH-52).map(([year, index]) => ({ year, x: x(index) }));
  const gridValues = [25000,50000, 100000, 150000, 200000, 250000, 300000, 400000, 800000].filter((value) => Math.log(value) >= floor && Math.log(value) <= ceiling);
  return { x, y, linePath, benchmarkPath, yearMarkers, gridValues };
}

function compactCurrency(value: number) {
  return `$${Math.round(value / 1000)}K`;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
}
