import { both } from "./text";

// Only the server of the website uses this file. The browser never sees the address of the API.
const API = process.env.BANKORA_API ?? "http://127.0.0.1:8000";
const COOKIE = "bankora_chat";
const TIMEOUT = 120_000; // the API itself gives up after 90 seconds
const MAX_BODY = 20_000;

/** Passes a request of the browser on to the API, with the cookie of the conversation and the address of the visitor. */
export async function passOn(request: Request, path: string) {
  const reads = request.method === "GET";
  // A form on another website can not send JSON, so it can not write in the visitor's name
  if (!reads && !request.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({ error: "bad request", message: both("badAnswer") }, { status: 415 });
  }
  const body = reads ? undefined : await request.text();
  if (body && body.length > MAX_BODY) {
    return Response.json({ error: "too long", message: both("tooLong") }, { status: 413 });
  }
  const headers = new Headers({ "content-type": "application/json" });
  const chat = request.headers.get("cookie")?.match(new RegExp(`(?:^|;\\s*)${COOKIE}=([\\w-]+)`))?.[1];
  if (chat) headers.set("cookie", `${COOKIE}=${chat}`);
  for (const name of ["x-forwarded-for", "x-forwarded-proto"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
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
    return Response.json({ error: "offline", message: both("offline") }, { status: 502 });
  }
}
