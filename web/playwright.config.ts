import { defineConfig } from "@playwright/test";

// The built website against the stand-in API, in the Edge that Windows has already
export default defineConfig({
  testDir: "tests",
  fullyParallel: true,
  workers: 3,
  timeout: 20_000,
  expect: { timeout: 5_000 },
  use: { baseURL: "http://127.0.0.1:3100", channel: "msedge" },
  webServer: [
    { command: "node tests/stand-in.mjs", url: "http://127.0.0.1:8001/health" },
    { command: "npx next start -p 3100 -H 127.0.0.1", url: "http://127.0.0.1:3100/chat", env: { BANKORA_API: "http://127.0.0.1:8001/", BANKORA_PROXY_KEY: "made-up-key-for-the-tests" } },
  ],
});
