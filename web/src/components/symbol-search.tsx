"use client";

import { useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { TickerIndex } from "@/lib/visitor-tools";

type Props = { index?: TickerIndex | null; onChoose?: (ticker: string) => void };

export default function SymbolSearch({ index, onChoose }: Props) {
  const router = useRouter();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const pending = useRef<Promise<TickerIndex> | null>(null);
  const [loaded, setLoaded] = useState<TickerIndex | null>(null);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const [failure, setFailure] = useState(false);
  const data = index ?? loaded;
  const q = query.trim().toUpperCase();
  const matches = data && q ? [
    ...data.tickers.filter(([t]) => t === q),
    ...data.tickers.filter(([t]) => t !== q && t.startsWith(q)),
    ...data.tickers.filter(([t, n]) => !t.startsWith(q) && n.toUpperCase().includes(q)),
  ].slice(0, 5) : [];

  function load() {
    if (index !== undefined || data || pending.current) return;
    setFailure(false);
    pending.current = fetch("/data/visitor/tickers.json").then((r) => {
      if (!r.ok) throw Error();
      return r.json();
    });
    pending.current.then(setLoaded).catch(() => {
      pending.current = null;
      setFailure(true);
    });
  }

  function select(ticker: string) {
    setOpen(false);
    setQuery("");
    setActive(0);
    if (onChoose) onChoose(ticker);
    else router.push("/tools/ticker?t=" + encodeURIComponent(ticker));
  }

  function search() {
    if (matches[active]) select(matches[active][0]);
    else if (!q && !onChoose) router.push("/tools/ticker");
    else { input.current?.focus(); setOpen(true); load(); }
  }

  const showing = open && matches.length > 0;
  return (
    <form role="search" className="symbol-search" action="/tools/ticker"
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}
      onSubmit={(e) => { e.preventDefault(); search(); }}>
      <label className="sr-only" htmlFor={id}>Stock symbol or company name</label>
      <input id={id} ref={input} type="text" name="t" autoComplete="off" spellCheck={false}
        placeholder="Ticker or company" value={query} role="combobox" aria-autocomplete="list"
        aria-expanded={showing} aria-controls={id + "-list"} aria-activedescendant={showing ? id + "-" + active : undefined}
        onFocus={() => { load(); setOpen(true); }}
        onChange={(e) => { setQuery(e.target.value); setOpen(true); setActive(0); load(); }}
        onKeyDown={(e) => {
          if (e.key === "Escape") { setOpen(false); return; }
          if (!matches.length || !["ArrowDown", "ArrowUp"].includes(e.key)) return;
          e.preventDefault();
          setOpen(true);
          setActive((i) => (i + (e.key === "ArrowDown" ? 1 : -1) + matches.length) % matches.length);
        }} />
      <button type="button" onClick={search} disabled={Boolean(q && !data && !failure)}>Look up <span aria-hidden="true">→</span></button>
      <ul id={id + "-list"} role="listbox" hidden={!showing} aria-label="Matching stocks">
        {matches.map(([ticker, name], i) => (
          <li key={ticker} id={id + "-" + i} role="option" aria-selected={active === i}
            onMouseDown={(e) => e.preventDefault()} onClick={() => select(ticker)}>
            <b>{ticker}</b><span>{name}</span>
          </li>
        ))}
      </ul>
      {open && q && !matches.length && (
        <div className="symbol-message" role="status">
          {failure ? "Couldn’t load stocks. Select Look up to retry." : data ? "No matching stock. Try another ticker or name." : "Loading stocks…"}
        </div>
      )}
    </form>
  );
}
