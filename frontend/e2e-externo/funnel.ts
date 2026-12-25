/**
 * O link externo de ponta a ponta, neste computador: o portão de verdade (nginx, num contêiner
 * descartável) e, na frente dele, um HTTPS que faz o papel do Tailscale Funnel.
 */
import { execFileSync, spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import http from "node:http";
import https from "node:https";
import net from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const RAIZ = fileURLToPath(new URL("../../", import.meta.url));
const IMAGEM = "nginx:1.30.9-alpine";
const PORTA_API = process.env.E2E_PORTA_API!;
const PORTA_WEB = process.env.E2E_PORTA_WEB!;
const PORTA_PORTAO = Number(PORTA_API) + 2;
const PORTA_HTTPS = Number(PORTA_API) + 16;

export const ORIGEM = `https://127.0.0.1:${PORTA_HTTPS}`;
/** A pasta `data/` do servidor destes testes (ver `e2e/api.mjs`). */
export const DADOS = join(tmpdir(), `cripta-e2e-${PORTA_API}`);

export function temDocker(): boolean {
  try {
    execFileSync("docker", ["image", "inspect", IMAGEM], { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

/** O mesmo que `scripts/acesso-externo.sh` usa para criar e encerrar o convite. */
export function acesso(...argumentos: string[]): string {
  return execFileSync(
    "python3",
    [join(RAIZ, "scripts", "acesso_externo.py"), "--dados", DADOS, ...argumentos],
    { encoding: "utf-8" },
  ).trim();
}

/** Como o Funnel: troca o que vier em X-Forwarded-For pelo endereço de quem chegou. */
function cabecalhos(pedido: http.IncomingMessage): http.OutgoingHttpHeaders {
  return {
    ...pedido.headers,
    "x-forwarded-for": "203.0.113.50",
    "x-forwarded-proto": "https",
    "tailscale-funnel-request": "?1",
  };
}

function funnel(chave: Buffer, certificado: Buffer): https.Server {
  const servidor = https.createServer({ key: chave, cert: certificado }, (pedido, resposta) => {
    const adiante = http.request(
      {
        port: PORTA_PORTAO,
        host: "127.0.0.1",
        method: pedido.method,
        path: pedido.url,
        headers: cabecalhos(pedido),
      },
      (volta) => {
        resposta.writeHead(volta.statusCode!, volta.headers);
        volta.pipe(resposta);
      },
    );
    adiante.on("error", () => resposta.destroy());
    pedido.pipe(adiante);
  });
  servidor.on("upgrade", (pedido, cliente, sobra) => {
    const portao = net.connect(PORTA_PORTAO, "127.0.0.1", () => {
      const linhas = Object.entries(cabecalhos(pedido)).map(([n, v]) => `${n}: ${String(v)}`);
      portao.write(`${pedido.method} ${pedido.url} HTTP/1.1\r\n${linhas.join("\r\n")}\r\n\r\n`);
      portao.write(sobra);
      portao.pipe(cliente).pipe(portao);
    });
    portao.on("error", () => cliente.destroy());
    cliente.on("error", () => portao.destroy());
  });
  return servidor;
}

/** Sobe o portão e o HTTPS; devolve como derrubar os dois. */
export async function ligarPortao(): Promise<() => Promise<void>> {
  acesso("preparar");
  const pasta = mkdtempSync(join(tmpdir(), "cripta-funnel-"));
  const [chave, certificado] = [join(pasta, "chave.pem"), join(pasta, "certificado.pem")];
  execFileSync(
    "openssl",
    ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=127.0.0.1", "-days", "1",
      "-keyout", chave, "-out", certificado],
    { stdio: "ignore" },
  );
  const conteiner: ChildProcess = spawn(
    "docker",
    [
      "run", "--rm", "--init", "--pull=never", "--network", "host",
      "--user", `${process.getuid!()}:${process.getgid!()}`,
      "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
      "-e", `API=127.0.0.1:${PORTA_API}`,
      "-e", `SITE=127.0.0.1:${PORTA_WEB}`,
      "-e", `ESCUTA=127.0.0.1:${PORTA_PORTAO}`,
      "-e", `SAUDE=127.0.0.1:${PORTA_PORTAO + 100}`,
      "-v", `${join(RAIZ, "portao")}:/etc/portao:ro`,
      "-v", `${join(DADOS, "externo")}:/etc/cripta:ro`,
      // Prazo de validade, caso os testes morram sem limpar.
      "--entrypoint", "timeout", IMAGEM, "600", "sh", "/etc/portao/iniciar.sh",
    ],
    { stdio: "ignore" },
  );
  const servidor = funnel(readFileSync(chave), readFileSync(certificado));
  await new Promise<void>((pronto) => servidor.listen(PORTA_HTTPS, "127.0.0.1", pronto));
  const prazo = Date.now() + 30_000;
  for (;;) {
    const no_ar = await fetch(`http://127.0.0.1:${PORTA_PORTAO}/externo/convite.js`, {
      // O portão recusa quem chega sem ele (o Funnel sempre o põe).
      headers: { "x-forwarded-for": "127.0.0.1" },
    }).then(
      (r) => r.ok,
      () => false,
    );
    if (no_ar) break;
    if (Date.now() > prazo || conteiner.exitCode !== null) throw new Error("o portão não subiu");
    await new Promise((r) => setTimeout(r, 200));
  }
  return async () => {
    const saiu = new Promise((r) => conteiner.once("exit", r));
    // O `docker run` repassa o sinal ao contêiner, que sai e é apagado (--rm).
    if (conteiner.exitCode === null) {
      conteiner.kill("SIGTERM");
      await saiu;
    }
    servidor.closeAllConnections();
    servidor.close();
    rmSync(pasta, { recursive: true, force: true });
  };
}
