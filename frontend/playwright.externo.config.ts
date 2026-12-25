import { defineConfig } from "@playwright/test";

// O link externo precisa do site de produção (o `next dev` usa um WebSocket próprio, que o
// portão não deixa passar), por isso é uma configuração à parte. Portas próprias.
const PORTA_WEB = process.env.E2E_EXTERNO_PORTA_WEB || "3727";
const PORTA_API = process.env.E2E_EXTERNO_PORTA_API || "8727";
process.env.E2E_PORTA_WEB = PORTA_WEB;
process.env.E2E_PORTA_API = PORTA_API;
// O nome que `scripts/acesso_externo.py` procura.
process.env.E2E_BANCO = "cripta.db";

export default defineConfig({
  testDir: "./e2e-externo",
  outputDir: "test-results/externo",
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
    // O certificado do Funnel simulado é feito na hora.
    ignoreHTTPSErrors: true,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "node e2e/api.mjs",
      url: `http://127.0.0.1:${PORTA_API}/api/health`,
      gracefulShutdown: { signal: "SIGTERM", timeout: 10_000 },
      timeout: 120_000,
    },
    {
      command: `pnpm exec next build && pnpm exec next start --hostname 127.0.0.1 --port ${PORTA_WEB}`,
      url: `http://127.0.0.1:${PORTA_WEB}`,
      env: { NEXT_PUBLIC_API_PORT: PORTA_API },
      gracefulShutdown: { signal: "SIGTERM", timeout: 10_000 },
      timeout: 300_000,
    },
  ],
});
