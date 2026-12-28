// API dos testes Playwright: banco e imagens temporários, fora de data/. A porta de controle
// deixa um teste parar e subir o servidor, como num reinício de verdade.
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const PORTA = process.env.E2E_PORTA_API || "8717";
// A de controle acompanha a da API: duas suítes em portas diferentes não se esbarram.
const CONTROLE = process.env.E2E_PORTA_CONTROLE || String(Number(PORTA) + 1);
const backend = fileURLToPath(new URL("../../backend", import.meta.url));
const pasta = join(tmpdir(), `cripta-e2e-${PORTA}`);

const env = {
  ...process.env,
  DATABASE_URL: `sqlite+aiosqlite:///${join(pasta, process.env.E2E_BANCO || "e2e.db")}`,
  DATA_DIR: pasta,
  ARQUIVO_ENV: join(pasta, ".env"),
  SENHA_MESTRE: "senha-e2e",
  ENDERECO_LAN: "",
  PORTA_WEB: process.env.E2E_PORTA_WEB || "3717",
};

let processo = null;

function iniciar() {
  if (processo) return;
  // Grupo próprio: encerrar leva junto o uvicorn que o `uv run` abriu.
  const argumentos = ["run", "uvicorn", "app.main:app", "--port", PORTA, "--ws-max-size", "65536"];
  const novo = spawn("uv", argumentos, {
    cwd: backend,
    env,
    stdio: "inherit",
    detached: true,
  });
  novo.once("exit", () => {
    if (processo === novo) processo = null;
  });
  processo = novo;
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

const controle = createServer(async (pedido, resposta) => {
  if (pedido.url === "/parar") await parar();
  if (pedido.url === "/iniciar") iniciar();
  resposta.end("ok");
});

// A porta de controle vem antes de tudo: ocupada, nada é apagado nem iniciado.
controle.on("error", (erro) => {
  console.error(`Porta de controle ${CONTROLE} indisponível: ${erro.message}`);
  process.exit(1);
});
controle.listen(Number(CONTROLE), "127.0.0.1", () => {
  rmSync(pasta, { recursive: true, force: true });
  mkdirSync(pasta, { recursive: true });
  execFileSync("uv", ["run", "alembic", "upgrade", "head"], { cwd: backend, env, stdio: "inherit" });
  iniciar();
});

for (const sinal of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.on(sinal, () => parar().then(() => process.exit(0)));
}
// Qualquer outra saída (um erro não tratado) ainda leva o uvicorn junto.
process.on("exit", () => {
  if (processo) process.kill(-processo.pid, "SIGKILL");
});
