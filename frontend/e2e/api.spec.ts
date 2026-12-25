/** O `e2e/api.mjs` sobe o servidor dos testes: não pode deixar um uvicorn para trás. */
import { spawn, type ChildProcess } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const PORTA = 8797;

function subir(porta: number) {
  const env: NodeJS.ProcessEnv = { ...process.env, E2E_PORTA_API: String(porta) };
  delete env.E2E_PORTA_CONTROLE;
  return spawn("node", [fileURLToPath(new URL("./api.mjs", import.meta.url))], {
    env,
    stdio: "ignore",
  });
}

const responde = (porta: number) =>
  fetch(`http://127.0.0.1:${porta}/api/health`).then(
    (r) => r.ok,
    () => false,
  );

async function encerrar(filho: ChildProcess) {
  if (filho.exitCode !== null) return;
  const fim = once(filho, "exit");
  filho.kill("SIGTERM");
  await fim;
}

test("a porta de controle acompanha a da API, e encerrar não deixa servidor", async () => {
  const filho = subir(PORTA);
  try {
    await expect.poll(() => responde(PORTA), { timeout: 60_000 }).toBe(true);
    await fetch(`http://127.0.0.1:${PORTA + 1}/parar`);
    expect(await responde(PORTA)).toBe(false);
    await fetch(`http://127.0.0.1:${PORTA + 1}/iniciar`);
    await expect.poll(() => responde(PORTA), { timeout: 60_000 }).toBe(true);
  } finally {
    await encerrar(filho);
  }
  expect(await responde(PORTA)).toBe(false);
});

test("com a porta de controle ocupada, desiste sem deixar um uvicorn órfão", async () => {
  const ocupante = createServer().listen(PORTA + 1, "127.0.0.1");
  await once(ocupante, "listening");
  const filho = subir(PORTA);
  try {
    await expect.poll(() => filho.exitCode, { timeout: 60_000 }).toBe(1);
    // Um órfão levaria alguns segundos para começar a responder.
    await new Promise((resolver) => setTimeout(resolver, 8_000));
    expect(await responde(PORTA)).toBe(false);
  } finally {
    await encerrar(filho);
    ocupante.close();
  }
});
