/**
 * Antes dos testes, pede ao backend respostas reais da API (regras, sessão, heróis prontos e
 * prévias). Precisa do `uv`, como o `pnpm gen:types`.
 */
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import type { TestProject } from "vitest/node";
import type { DadosDeTeste } from "./dados";

export default function preparar(projeto: TestProject) {
  const saida = execFileSync("uv", ["run", "--frozen", "python", "tests/dados_do_site.py"], {
    cwd: fileURLToPath(new URL("../../../backend", import.meta.url)),
    encoding: "utf8",
    // Os avisos do servidor só interessam se algo falhar (aí vêm no erro).
    stdio: ["ignore", "pipe", "pipe"],
    maxBuffer: 16 * 1024 * 1024,
  });
  projeto.provide("dados", JSON.parse(saida) as DadosDeTeste);
}
