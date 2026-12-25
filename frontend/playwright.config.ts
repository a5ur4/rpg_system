import { defineConfig } from "@playwright/test";

// Portas próprias: não atrapalha um jogo no ar em 3000/8000.
const PORTA_WEB = process.env.E2E_PORTA_WEB || "3717";
const PORTA_API = process.env.E2E_PORTA_API || "8717";

export default defineConfig({
  testDir: "./e2e",
  // Um servidor só, que um dos testes reinicia.
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 15_000 },
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${PORTA_WEB}`,
    viewport: { width: 360, height: 640 },
    hasTouch: true,
    isMobile: true,
    locale: "pt-BR",
    trace: "retain-on-failure",
  },
  // Com `E2E_JA_NO_AR`, os testes usam o app que já está nas portas acima (ex.: no Docker).
  webServer: process.env.E2E_JA_NO_AR ? [] : [
    {
      command: "node e2e/api.mjs",
      url: `http://127.0.0.1:${PORTA_API}/api/health`,
      gracefulShutdown: { signal: "SIGTERM", timeout: 10_000 },
      timeout: 120_000,
    },
    {
      command: `pnpm exec next dev --hostname 127.0.0.1 --port ${PORTA_WEB}`,
      url: `http://127.0.0.1:${PORTA_WEB}`,
      env: { NEXT_PUBLIC_API_PORT: PORTA_API },
      timeout: 120_000,
    },
  ],
});
