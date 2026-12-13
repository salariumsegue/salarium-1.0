"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { MAX_PICKS, pct, signedPct, validHandle, type ChallengeData } from "@/lib/visitor-tools";

type Row = {
  id: string;
  handle: string;
  picks: string[];
  submittedAt: number;
  kind: "waiting" | "open" | "settled" | "void";
  lockDate?: string;
  exitDate?: string;
  asOf?: string;
  sessions?: number;
  picksReturn?: number;
  modelReturn?: number;
  spy?: number | null;
  modelPicks?: string[];
  reason?: string;
};
type Board = { configured: boolean; dataDate?: string; error?: string; entries: Row[] };

const MINE = "salarium-challenge-mine";
const day = (value?: string) =>
  value ? new Date(`${value}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" }) : "";

export default function Challenge() {
  const [data, setData] = useState<ChallengeData | null>(null);
  const [board, setBoard] = useState<Board | null>(null);
  const [handle, setHandle] = useState("");
  const [query, setQuery] = useState("");
  const [picks, setPicks] = useState<string[]>([]);
  const [website, setWebsite] = useState("");
  const [status, setStatus] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [mine, setMine] = useState<string[]>([]);

  const loadBoard = useCallback(() => {
    fetch("/api/challenge", { cache: "no-store" })
      .then((r) => r.json())
      .then((b: Board) => setBoard({ ...b, entries: b.entries }))
      .catch(() => setBoard({ configured: true, error: "The leaderboard did not load.", entries: [] }));
  }, []);

  useEffect(() => {
    fetch("/data/visitor/challenge.json").then((r) => r.json()).then(setData).catch(() => setData(null));
    loadBoard();
    void Promise.resolve().then(() => {
      try {
        setMine(JSON.parse(localStorage.getItem(MINE) ?? "[]"));
      } catch {
        setMine([]);
      }
    });
  }, [loadBoard]);

  const matches = useMemo(() => {
    if (!data || !query.trim()) return [];
    const q = query.trim().toUpperCase();
    const rows = data.tickers.map((t, i) => [t, data.names[i]] as const);
    return [...rows.filter(([t]) => t.startsWith(q)), ...rows.filter(([t, n]) => !t.startsWith(q) && n.toUpperCase().includes(q))]
      .filter(([t]) => !picks.includes(t))
      .slice(0, 6);
  }, [data, query, picks]);

  const add = (ticker: string) => {
    if (picks.length >= MAX_PICKS) return;
    setPicks((current) => [...current, ticker]);
    setQuery("");
  };

  const cleanHandle = validHandle(handle);
  const canSubmit = Boolean(cleanHandle && picks.length && !busy && board?.configured);

  async function submit() {
    if (!canSubmit) return;
    setBusy(true);
    setStatus(null);
    try {
      const response = await fetch("/api/challenge", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ handle: cleanHandle, picks, website }),
      });
      const body = await response.json();
      if (!response.ok) {
        setStatus({ tone: "error", text: body.error ?? "That did not go through." });
      } else {
        const next = [...mine, body.id];
        setMine(next);
        localStorage.setItem(MINE, JSON.stringify(next.slice(-50)));
        setStatus({ tone: "ok", text: `Entered. Your picks lock at the ${day(body.locksAfter)} close (4:00 pm New York) and settle 20 trading days later.` });
        setPicks([]);
        loadBoard();
      }
    } catch {
      setStatus({ tone: "error", text: "Network error. Try again." });
    } finally {
      setBusy(false);
    }
  }

  const settled = (board?.entries ?? [])
    .filter((e) => e.kind === "settled")
    .sort((a, b) => (b.picksReturn! - b.modelReturn!) - (a.picksReturn! - a.modelReturn!));
  const open = (board?.entries ?? [])
    .filter((e) => e.kind === "open")
    .sort((a, b) => (b.picksReturn! - b.modelReturn!) - (a.picksReturn! - a.modelReturn!));
  const waiting = (board?.entries ?? []).filter((e) => e.kind === "waiting");
  const wins = settled.filter((e) => e.picksReturn! > e.modelReturn!).length;
  const latestTop = data ? data.model_top10[data.dates[data.dates.length - 1]] ?? [] : [];

  return (
    <>
      <dl className="vt-readout">
        <div><dt>Settled entries</dt><dd>{settled.length}<small>20 trading days complete</small></dd></div>
        <div><dt>Beat the model</dt><dd className={wins > settled.length / 2 ? "vt-gain" : undefined}>{settled.length ? pct(wins / settled.length, 0) : "n/a"}<small>{wins} of {settled.length}</small></dd></div>
        <div><dt>In play</dt><dd>{open.length}<small>Locked, not yet settled</small></dd></div>
        <div><dt>Waiting to lock</dt><dd>{waiting.length}<small>Lock at the next close</small></dd></div>
      </dl>

      <section className="vt-panel" aria-labelledby="enter-title">
        <h2 id="enter-title">Enter</h2>
        {board && !board.configured ? (
          <p className="vt-status vt-muted">Entries are closed while the leaderboard store is offline.</p>
        ) : (
          <div className="vt-form">
            <div>
              <label className="vt-label" htmlFor="handle">Public name</label>
              <input id="handle" className="vt-input vt-plain" value={handle} maxLength={20} autoComplete="nickname" placeholder="3 to 20 characters" onChange={(e) => setHandle(e.target.value)} />
              {handle && !cleanHandle && <p className="vt-status vt-loss">Use 3 to 20 letters, digits, spaces, dots, dashes or underscores. Some names are reserved.</p>}
            </div>
            <div className="vt-honey" aria-hidden="true">
              <label htmlFor="website">Website</label>
              <input id="website" tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
            </div>
            <div>
              <label className="vt-label" htmlFor="pick-search">Your picks ({picks.length} of {MAX_PICKS})</label>
              <input
                id="pick-search"
                className="vt-input"
                value={query}
                placeholder={picks.length >= MAX_PICKS ? "Five picks chosen" : "Symbol or company"}
                disabled={!data || picks.length >= MAX_PICKS}
                autoComplete="off"
                spellCheck={false}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && matches[0]) add(matches[0][0]);
                }}
              />
              {matches.length > 0 && (
                <ul className="vt-suggest">
                  {matches.map(([t, n]) => (
                    <li key={t}><button type="button" onClick={() => add(t)}><b>{t}</b><span>{n}</span></button></li>
                  ))}
                </ul>
              )}
              {picks.length > 0 && (
                <div className="vt-chips">
                  {picks.map((t) => (
                    <button key={t} type="button" className="vt-chip" aria-pressed="true" aria-label={`Remove ${t}`} onClick={() => setPicks((p) => p.filter((x) => x !== t))}>{t} ×</button>
                  ))}
                </div>
              )}
            </div>
            <button type="button" className="vt-submit" disabled={!canSubmit} onClick={submit}>{busy ? "Sending" : "Lock in at the next close"}</button>
            {status && <p className={`vt-status ${status.tone === "ok" ? "vt-gain" : "vt-loss"}`} role="status">{status.text}</p>}
            {latestTop.length > 0 && (
              <p className="hp-note">
                The model&apos;s current top 10 ({day(data?.dates.at(-1))} close): {latestTop.join(", ")}. Copying it gives you a tie at best.
              </p>
            )}
          </div>
        )}
      </section>

      <section className="vt-panel" aria-labelledby="board-title">
        <h2 id="board-title">Leaderboard</h2>
        {board?.error && <p className="vt-status vt-loss">{board.error}</p>}
        {!board && <p className="vt-status vt-muted">Loading…</p>}
        {board && !settled.length && !open.length && !waiting.length && !board.error && (
          <p className="vt-status vt-muted">No entries yet. The first results settle 20 trading days after the first lock.</p>
        )}
        {settled.length > 0 && <BoardTable title="Settled" rows={settled} mine={mine} settledView />}
        {open.length > 0 && <BoardTable title={`In play (marked to the ${day(board?.dataDate)} close)`} rows={open} mine={mine} />}
        {waiting.length > 0 && (
          <p className="hp-note" style={{ marginTop: "1rem" }}>
            Waiting to lock: {waiting.slice(0, 30).map((w) => `${w.handle}${mine.includes(w.id) ? " (you)" : ""}`).join(", ")}{waiting.length > 30 ? ` and ${waiting.length - 30} more` : ""}.
          </p>
        )}
      </section>
    </>
  );
}

function BoardTable({ title, rows, mine, settledView = false }: { title: string; rows: Row[]; mine: string[]; settledView?: boolean }) {
  return (
    <>
      <h3 style={{ marginTop: "1.5rem" }}>{title}</h3>
      <div className="vt-table-wrap">
        <table className="vt-table">
          <thead>
            <tr>
              <th scope="col" className="n">#</th>
              <th scope="col">Name</th>
              <th scope="col">Picks</th>
              <th scope="col">{settledView ? "Held" : "Locked"}</th>
              <th scope="col" className="n">Picks</th>
              <th scope="col" className="n">Model</th>
              <th scope="col" className="n">Difference</th>
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, 100).map((row, i) => {
              const diff = row.picksReturn! - row.modelReturn!;
              return (
                <tr key={row.id}>
                  <td className="n">{i + 1}</td>
                  <th scope="row">{row.handle}{mine.includes(row.id) && <span className="vt-gain"> · you</span>}</th>
                  <td className="vt-mono">{row.picks.join(" ")}</td>
                  <td className="vt-mono">{settledView ? `${day(row.lockDate)} – ${day(row.exitDate)}` : `${day(row.lockDate)} · ${row.sessions}/20`}</td>
                  <td className="n">{signedPct(row.picksReturn)}</td>
                  <td className="n vt-muted" title={row.modelPicks?.join(", ")}>{signedPct(row.modelReturn)}</td>
                  <td className={`n ${diff >= 0 ? "vt-gain" : "vt-loss"}`}>{signedPct(diff)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
