import { createHash, randomBytes } from "node:crypto";

// Minimal Upstash Redis REST client. The Vercel integration provides
// KV_REST_API_URL and KV_REST_API_TOKEN; plain Upstash names also work.
const URL_ = process.env.KV_REST_API_URL ?? process.env.UPSTASH_REDIS_REST_URL ?? "";
const TOKEN = process.env.KV_REST_API_TOKEN ?? process.env.UPSTASH_REDIS_REST_TOKEN ?? "";
// Preview deployments share the store, so their keys live apart from production.
const PREFIX = process.env.VERCEL_ENV === "production" ? "ch:" : `ch-${process.env.VERCEL_ENV ?? "local"}:`;

export const storeConfigured = () => Boolean(URL_ && TOKEN);
export const key = (...parts: string[]) => PREFIX + parts.join(":");

type Command = (string | number)[];

export async function pipeline(commands: Command[]): Promise<unknown[]> {
  const response = await fetch(`${URL_}/pipeline`, {
    method: "POST",
    headers: { Authorization: `Bearer ${TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(commands),
    cache: "no-store",
  });
  if (!response.ok) throw new Error(`Store request failed (${response.status})`);
  const results = (await response.json()) as { result?: unknown; error?: string }[];
  return results.map((item) => {
    if (item.error) throw new Error(item.error);
    return item.result;
  });
}

/** One-way hash of the caller's address; the address itself is never stored. */
export function visitorHash(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
  const address = forwarded || request.headers.get("x-real-ip") || "unknown";
  return createHash("sha256").update(`${address}|${TOKEN.slice(0, 16)}|salarium-challenge`).digest("hex").slice(0, 24);
}

export const newId = () => randomBytes(9).toString("base64url");
