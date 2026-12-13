import challengeJson from "../../../../public/data/visitor/challenge.json";
import { key, newId, pipeline, storeConfigured, visitorHash } from "@/lib/challenge-store";
import {
  MAX_PICKS,
  closeInstant,
  evaluateEntry,
  validHandle,
  type ChallengeData,
  type ChallengeEntry,
  type EntryStatus,
} from "@/lib/visitor-tools";

export const dynamic = "force-dynamic";

const data = challengeJson as unknown as ChallengeData;
const universe = new Set(data.tickers);
const PER_VISITOR_PER_DAY = 3;
const PER_VISITOR_PER_MINUTE = 6;
const GLOBAL_PER_DAY = 400;
const LEADERBOARD_SIZE = 1000;

const json = (body: unknown, status = 200, cache = "no-store") =>
  Response.json(body, { status, headers: { "Cache-Control": cache } });

function publicStatus(status: EntryStatus) {
  const { entry } = status;
  const base = { id: entry.id, handle: entry.handle, picks: entry.picks, submittedAt: entry.submittedAt, kind: status.kind };
  if (status.kind === "settled") {
    const { lockDate, exitDate, picks, model, spy, modelPicks } = status.result;
    return { ...base, lockDate, exitDate, picksReturn: picks, modelReturn: model, spy, modelPicks };
  }
  if (status.kind === "open") {
    const { lockDate, asOf, sessions, picks, model, modelPicks } = status;
    return { ...base, lockDate, asOf, sessions, picksReturn: picks, modelReturn: model, modelPicks };
  }
  if (status.kind === "void") return { ...base, reason: status.reason };
  return base;
}

export async function GET() {
  if (!storeConfigured()) return json({ configured: false, entries: [] });
  try {
    const [ids] = (await pipeline([["ZREVRANGE", key("entries"), 0, LEADERBOARD_SIZE - 1]])) as [string[]];
    if (!ids.length) return json({ configured: true, dataDate: data.dates.at(-1), entries: [] }, 200, "s-maxage=30, stale-while-revalidate=120");
    const [raw] = (await pipeline([["MGET", ...ids.map((id) => key("entry", id))]])) as [(string | null)[]];
    const entries = raw.filter((value): value is string => Boolean(value)).map((value) => JSON.parse(value) as ChallengeEntry);
    const statuses = entries.map((entry) => evaluateEntry(entry, data));
    // Settled results are written back once, so they survive the closes window moving on.
    const settle = statuses.filter((status) => status.kind === "settled" && !status.entry.result);
    if (settle.length) {
      await pipeline(
        settle.map((status) => {
          const s = status as Extract<EntryStatus, { kind: "settled" }>;
          return ["SET", key("entry", s.entry.id), JSON.stringify({ ...s.entry, result: s.result })];
        }),
      );
    }
    return json(
      { configured: true, dataDate: data.dates.at(-1), entries: statuses.map(publicStatus) },
      200,
      "s-maxage=30, stale-while-revalidate=120",
    );
  } catch {
    return json({ configured: true, error: "The leaderboard is unavailable right now.", entries: [] }, 503);
  }
}

function sameOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  if (!origin || !host) return false;
  try {
    return new URL(origin).host === host;
  } catch {
    return false;
  }
}

export async function POST(request: Request) {
  if (!storeConfigured()) return json({ error: "The challenge is not open yet." }, 503);
  if (!sameOrigin(request)) return json({ error: "Submit from the challenge page." }, 403);
  const length = Number(request.headers.get("content-length") ?? "0");
  if (length > 2048) return json({ error: "Request too large." }, 413);

  let body: { handle?: unknown; picks?: unknown; website?: unknown };
  try {
    body = JSON.parse((await request.text()).slice(0, 2048));
  } catch {
    return json({ error: "Send a name and your picks." }, 400);
  }
  // Honeypot: people never see this field.
  if (typeof body.website === "string" && body.website.trim()) return json({ ok: true, id: "received" }, 201);

  const handle = typeof body.handle === "string" ? validHandle(body.handle) : null;
  if (!handle) return json({ error: "Use 3 to 20 letters, digits, spaces, dots, dashes or underscores, and pick a different name." }, 400);
  const picks = Array.isArray(body.picks) ? [...new Set(body.picks.map((p) => String(p).toUpperCase().trim()))] : [];
  if (!picks.length || picks.length > MAX_PICKS || picks.some((p) => !universe.has(p))) {
    return json({ error: `Choose 1 to ${MAX_PICKS} stocks from the Liquid-500 list.` }, 400);
  }

  const now = Date.now();
  const day = new Date(now).toISOString().slice(0, 10);
  const visitor = visitorHash(request);
  try {
    const [minute, daily, global] = (await pipeline([
      ["INCR", key("rl", "m", visitor)],
      ["INCR", key("rl", "d", visitor, day)],
      ["INCR", key("rl", "g", day)],
      ["EXPIRE", key("rl", "m", visitor), 60, "NX"],
      ["EXPIRE", key("rl", "d", visitor, day), 86_400, "NX"],
      ["EXPIRE", key("rl", "g", day), 86_400, "NX"],
    ])) as number[];
    if (minute > PER_VISITOR_PER_MINUTE) return json({ error: "Too many tries. Wait a minute." }, 429);
    if (daily > PER_VISITOR_PER_DAY) return json({ error: `Up to ${PER_VISITOR_PER_DAY} entries a day from one connection.` }, 429);
    if (global > GLOBAL_PER_DAY) return json({ error: "Today's entries are full. Try again tomorrow." }, 429);

    // One entry per name for each lock date. The lock is the first close after now.
    const nextClose = nextCloseDate(now);
    const [claimed] = (await pipeline([["SET", key("name", handle.toLowerCase(), nextClose), "1", "NX", "EX", 7 * 86_400]])) as [string | null];
    if (claimed !== "OK") return json({ error: "That name already has an entry for this close. Pick another name or wait for the next close." }, 409);

    const entry: ChallengeEntry = { id: newId(), handle, picks, submittedAt: now };
    await pipeline([
      ["SET", key("entry", entry.id), JSON.stringify(entry)],
      ["ZADD", key("entries"), now, entry.id],
    ]);
    return json({ ok: true, id: entry.id, locksAfter: nextClose }, 201);
  } catch {
    return json({ error: "The challenge store is unavailable. Try again shortly." }, 503);
  }
}

/** The calendar date of the next 16:00 New York close on a weekday (holidays resolve later). */
function nextCloseDate(now: number): string {
  for (let i = 0; i < 8; i += 1) {
    const date = new Date(now + i * 86_400_000);
    const ny = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(date);
    const weekday = new Date(`${ny}T12:00:00Z`).getUTCDay();
    if (weekday === 0 || weekday === 6) continue;
    if (closeInstant(ny) > now) return ny;
  }
  return new Date(now).toISOString().slice(0, 10);
}
