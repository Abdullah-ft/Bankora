import { both } from "./text";
import type { Failure } from "./types";

/** Asks the website's own server, which passes it on to the API. With a body it is a POST. It never throws.
    seconds: after this time without an answer it is a failure. */
export async function askApi<T extends object>(path: string, body?: object, seconds?: number): Promise<T | Failure> {
  const stop = new AbortController();
  const timer = seconds && setTimeout(() => stop.abort(), seconds * 1000);
  try {
    const response = await fetch(path, { signal: stop.signal, ...(body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }) });
    const data = await response.json().catch(() => null); // not JSON: an error page
    if (data && (response.ok || data.message?.en)) return data;
  } catch {
    return { error: "offline", message: both("offline") };
  } finally {
    if (timer) clearTimeout(timer);
  }
  return { error: "error", message: both("badAnswer") };
}
