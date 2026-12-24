// API dos testes Playwright: banco e imagens temporários, fora de data/. A porta de controle
// deixa um teste parar e subir o servidor, como num reinício de verdade.
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const PORTA = process.env.E2E_PORTA_API || "8717";
const CONTROLE = process.env.E2E_PORTA_CONTROLE || "8718";
const backend = fileURLToPath(new URL("../../backend", import.meta.url));
const pasta = join(tmpdir(), `cripta-e2e-${PORTA}`);

rmSync(pasta, { recursive: true, force: true });
mkdirSync(pasta, { recursive: true });

const env = {
  ...process.env,
  DATABASE_URL: `sqlite+aiosqlite:///${join(pasta, "e2e.db")}`,
  DATA_DIR: pasta,
  ARQUIVO_ENV: join(pasta, ".env"),
  SENHA_MESTRE: "senha-e2e",
  ENDERECO_LAN: "",
  PORTA_WEB: process.env.E2E_PORTA_WEB || "3717",
};

execFileSync("uv", ["run", "alembic", "upgrade", "head"], { cwd: backend, env, stdio: "inherit" });

let processo = null;

function iniciar() {
  if (processo) return;
  // Grupo próprio: encerrar leva junto o uvicorn que o `uv run` abriu.
  processo = spawn("uv", ["run", "uvicorn", "app.main:app", "--port", PORTA], {
    cwd: backend,
    env,
    stdio: "inherit",
    detached: true,
  });
}

function parar() {
  const atual = processo;
  if (!atual) return Promise.resolve();
  processo = null;
  return new Promise((resolver) => {
    atual.once("exit", resolver);
    process.kill(-atual.pid, "SIGTERM");
  });
}

iniciar();

createServer(async (pedido, resposta) => {
  if (pedido.url === "/parar") await parar();
  if (pedido.url === "/iniciar") iniciar();
  resposta.end("ok");
}).listen(Number(CONTROLE), "127.0.0.1");

for (const sinal of ["SIGINT", "SIGTERM"]) {
  process.on(sinal, () => parar().then(() => process.exit(0)));
}
