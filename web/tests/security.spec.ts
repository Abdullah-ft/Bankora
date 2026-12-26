import { readdirSync, readFileSync, statSync } from "node:fs";
import { request as plain } from "node:http";
import { join } from "node:path";
import { expect, test } from "@playwright/test";

const PAGES = ["/", "/chat", "/calculator", "/international", "/about"];

test("every page and every answer has the security headers", async ({ request }) => {
  for (const path of [...PAGES, "/nothing", "/api/calculator/options"]) {
    const headers = (await request.get(path)).headers();
    const policy = headers["content-security-policy"] ?? "";
    for (const rule of ["default-src 'self'", "connect-src 'self'", "object-src 'none'", "base-uri 'none'", "form-action 'self'", "frame-ancestors 'none'"]) expect(policy, path).toContain(rule);
    expect(policy, path).not.toContain("unsafe-eval");
    expect(headers, path).toMatchObject({ "x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "strict-origin-when-cross-origin" });
    expect(headers["strict-transport-security"], path).toContain("max-age=");
    expect(headers["permissions-policy"], path).toContain("camera=()");
    expect(headers["x-powered-by"], path).toBeUndefined();
    expect(headers["access-control-allow-origin"], path).toBeUndefined();
  }
});

test("the pages work under this policy", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (line) => line.type() === "error" && problems.push(line.text()));
  page.on("pageerror", (error) => problems.push(String(error)));
  for (const path of PAGES) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
  }
  await page.goto("/chat");
  await page.getByRole("textbox").fill("rule");
  await page.keyboard.press("Enter");
  await expect(page.getByText("The bank gives the reason in writing")).toBeVisible();
  expect(problems).toEqual([]);
});

test("a script from another place is not loaded, and no data can be sent there", async ({ page }) => {
  await page.goto("/about");
  const blocked: string[] = [];
  await page.exposeFunction("refused", (directive: string) => blocked.push(directive));
  await page.evaluate(() => {
    document.addEventListener("securitypolicyviolation", (event) => (window as unknown as { refused(directive: string): void }).refused(event.effectiveDirective));
    const script = document.createElement("script");
    script.src = "https://example.com/x.js";
    document.head.append(script);
    fetch("https://example.com/").catch(() => null);
  });
  await expect.poll(() => blocked.sort()).toEqual(["connect-src", "script-src-elem"]);
});

test("a page of another website can not send a question", async ({ request, baseURL }) => {
  const send = (origin?: string) => request.post("/api/chat", { headers: origin ? { origin } : {}, data: { message: "rule" } });
  for (const origin of ["https://other.example", "http://127.0.0.1:9999", "null"]) {
    const answer = await send(origin);
    expect(answer.status(), origin).toBe(403);
    expect((await answer.json()).message.ur).toBeTruthy();
  }
  expect((await send(baseURL)).status()).toBe(200);
  expect((await send()).status()).toBe(200);
});

/** Sends a body in parts, as fetch can not */
const parts = (headers: Record<string, string>, count: number) =>
  new Promise<number>((done, fail) => {
    const sent = plain("http://127.0.0.1:3100/api/chat", { method: "POST", headers: { "content-type": "application/json", ...headers } }, (answer) => {
      answer.resume();
      done(answer.statusCode ?? 0);
    });
    sent.on("error", fail);
    for (let n = 0; n < count; n++) sent.write("x".repeat(5_000));
    if (count) sent.end();
    else sent.flushHeaders(); // says that much will come, and sends nothing
  });

test("a body that is too large is refused before it is read", async () => {
  expect(await parts({ "transfer-encoding": "chunked" }, 10)).toBe(413);
  expect(await parts({ "content-length": "4000000" }, 0)).toBe(413);
});

test("nothing private is in the files that the browser gets", () => {
  const files = (folder: string): string[] => readdirSync(folder).flatMap((name) => (statSync(join(folder, name)).isDirectory() ? files(join(folder, name)) : [join(folder, name)]));
  const found = files(".next/static").filter((file) => /\.(js|css|json|map|txt|html)$/.test(file));
  expect(found.length).toBeGreaterThan(5);
  expect(found.filter((file) => file.endsWith(".map"))).toEqual([]);
  const secret = /BANKORA_|SUPABASE|supabase\.co|postgres(ql)?:\/\/|sb_secret_|gsk_[A-Za-z0-9]{8}|AIza[\w-]{20}|eyJhbGciOi|x-bankora-key|127\.0\.0\.1:8000/;
  expect(found.filter((file) => secret.test(readFileSync(file, "utf8")))).toEqual([]);
});
