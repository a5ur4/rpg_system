import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";
import { defineConfig, globalIgnores } from "eslint/config";

export default defineConfig([
  ...nextVitals,
  ...nextTypescript,
  // Gerado por `pnpm gen:types`.
  globalIgnores([
    ".next/**",
    ".next-impressos/**",
    "next-env.d.ts",
    "src/lib/api/tipos.ts",
    "test-results/**",
    "playwright-report/**",
  ]),
]);
