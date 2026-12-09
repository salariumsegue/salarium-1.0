"use client";

import { useMemo, useState, type PointerEvent } from "react";

import type { HypotheticalAccountSnapshot } from "@/lib/site-types";

const WIDTH = 1200;
const HEIGHT = 440;
const TOP = 28;
const BOTTOM = 42;

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

export default function HistoricalAccountChart({ snapshot }: { snapshot: HypotheticalAccountSnapshot }) {
  const [activeIndex, setActiveIndex] = useState(snapshot.points.length - 1);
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
    setActiveIndex(Math.round(ratio * (snapshot.points.length - 1)));
  }

  return (
    <div className="account-chart-shell">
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
        onPointerLeave={() => setActiveIndex(snapshot.points.length - 1)}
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
      <p className="account-chart-hint">Log scale: equal heights are equal percentage moves, so the 2021–2022 losses are drawn at their true size.</p>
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
  const x = (index: number) => (index / (snapshot.points.length - 1)) * WIDTH;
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
  const yearMarkers = [...years].map(([year, index]) => ({ year, x: x(index) }));
  const gridValues = [50000, 100000, 200000, 400000, 800000].filter((value) => Math.log(value) >= floor && Math.log(value) <= ceiling);
  return { x, y, linePath, benchmarkPath, yearMarkers, gridValues };
}

function compactCurrency(value: number) {
  return `$${Math.round(value / 1000)}K`;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
}
