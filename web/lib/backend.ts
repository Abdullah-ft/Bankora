import { both } from "./text";

// Only the server of the website uses this file. The browser never sees the address of the API or its key.
const API = (process.env.BANKORA_API ?? "http://127.0.0.1:8000").replace(/\/+$/, ""); // on Vercel it comes from vercel.json
const KEY = process.env.BANKORA_PROXY_KEY; // the API answers only who knows it (src/settings.py)
const COOKIE = "bankora_chat";
const TIMEOUT = 120_000; // the API itself gives up after 90 seconds
const MAX_BODY = 20_000; // bytes, as in src/api/shield.py

/** An answer without the API. The log has the route and the reason, never the message or the address. The other requests are in the log of the API. */
function refuse(path: string, status: number, why: string, text: Parameters<typeof both>[0]) {
  console.warn(JSON.stringify({ time: new Date().toISOString(), at: "website", route: path, status, blocked: why }));
  return Response.json({ error: why, message: both(text) }, { status });
}

/** A page of another website can make the browser of a visitor send a question here. Browsers say in Origin where it comes from. */
function fromElsewhere(request: Request) {
  const origin = request.headers.get("origin");
  if (!origin) return false;
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  return !URL.canParse(origin) || new URL(origin).host !== host;
}

/** The body, or null if it is too large. It stops reading there. */
async function read(request: Request) {
  if (Number(request.headers.get("content-length") ?? 0) > MAX_BODY) return null;
  const parts: Uint8Array[] = [];
  let size = 0;
  const reader = request.body?.getReader();
  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > MAX_BODY) return null;
    parts.push(value);
  }
  return Buffer.concat(parts).toString("utf8");
}

/** The address of the visitor, for the limits. Vercel writes these headers itself, so nobody can make them up there.
    Another host must do the same with X-Forwarded-For. */
function visitor(request: Request) {
  const vercel = process.env.VERCEL && (request.headers.get("x-vercel-forwarded-for") ?? request.headers.get("x-real-ip"));
  return (vercel || request.headers.get("x-forwarded-for"))?.split(",").at(-1)?.trim();
}

/** Passes a request of the browser on to the API, with the cookie of the conversation and the address of the visitor. */
export async function passOn(request: Request, path: string) {
  const reads = request.method === "GET";
  // A form on another website can not send JSON, so it can not write in the visitor's name
  if (!reads && !request.headers.get("content-type")?.startsWith("application/json")) return refuse(path, 415, "bad request", "badAnswer");
  if (!reads && fromElsewhere(request)) return refuse(path, 403, "forbidden", "badAnswer");
  const body = reads ? undefined : await read(request);
  if (body === null) return refuse(path, 413, "too large", "tooLong");
  const headers = new Headers({ "content-type": "application/json" });
  const chat = request.headers.get("cookie")?.match(new RegExp(`(?:^|;\\s*)${COOKIE}=([\\w-]+)`))?.[1];
  if (chat) headers.set("cookie", `${COOKIE}=${chat}`);
  const from = { "x-bankora-key": KEY, "x-bankora-visitor": visitor(request), "x-forwarded-proto": request.headers.get("x-forwarded-proto") };
  for (const [name, value] of Object.entries(from)) if (value) headers.set(name, value);
  try {
    const answer = await fetch(API + path, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT),
    });
    const out = new Headers({ "content-type": "application/json", "cache-control": "no-store" });
    for (const name of ["set-cookie", "retry-after"]) {
      const value = answer.headers.get(name);
      if (value) out.set(name, value);
    }
    return new Response(await answer.text(), { status: answer.status, headers: out });
  } catch {
    return refuse(path, 502, "offline", "offline");
  }
}
