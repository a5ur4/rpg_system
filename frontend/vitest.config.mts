import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    // Os testes de tela fazem muitos cliques na ficha inteira: cerca de 1 s com a máquina
    // livre, mas acima dos 5 s padrão com a CPU disputada (como num runner do CI).
    testTimeout: 30_000,
    setupFiles: ["./src/teste/esperas.ts"],
    // Respostas reais da API, geradas pelo backend.
    globalSetup: "./src/teste/preparar.ts",
  },
});
