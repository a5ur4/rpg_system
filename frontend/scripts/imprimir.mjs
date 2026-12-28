// Gera em data/impressos/ todos os PDFs do material de mesa. Chamado por scripts/imprimir.sh.
//
// Sobe uma API e um site só para isto (portas livres, só nesta máquina) sobre uma CÓPIA de
// data/, abre cada página de /imprimir no Chromium e salva o PDF. O app do jogo não é tocado.
// Cada PDF é gerado à parte e só substitui o antigo se sair certo; o que falhar é listado.
import { execFileSync, spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  renameSync,
  rmSync,
} from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const raiz = fileURLToPath(new URL("../../", import.meta.url));
const saida = process.env.PASTA_IMPRESSOS || join(raiz, "data", "impressos");
const temporaria = mkdtempSync(join(tmpdir(), "cripta-impressos-"));
const processos = [];

const portaLivre = () =>
  new Promise((resolver, recusar) => {
    const servidor = createServer();
    servidor.on("error", recusar);
    servidor.listen(0, "127.0.0.1", () => {
      const { port } = servidor.address();
      servidor.close(() => resolver(port));
    });
  });

function iniciar(comando, argumentos, pasta, env) {
  let registro = "";
  // Grupo próprio: encerrar leva junto os filhos.
  const processo = spawn(comando, argumentos, {
    cwd: join(raiz, pasta),
    env,
    detached: true,
    stdio: ["ignore", "pipe", "pipe"],
  });
  for (const saidaDele of [processo.stdout, processo.stderr]) {
    saidaDele.on("data", (dados) => (registro = (registro + dados).slice(-4000)));
  }
  processos.push(processo);
  return () => registro;
}

function encerrar() {
  for (const processo of processos.splice(0)) {
    try {
      process.kill(-processo.pid, "SIGTERM");
    } catch {
      // Já tinha saído.
    }
  }
  rmSync(temporaria, { recursive: true, force: true });
}

for (const sinal of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.on(sinal, () => {
    encerrar();
    process.exit(130);
  });
}

async function esperar(url, registro) {
  for (let tentativa = 0; tentativa < 240; tentativa += 1) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {
      // Ainda subindo.
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`${url} não respondeu.\n${registro()}`);
}

const paginasDe = (caminho) =>
  readFileSync(caminho, "latin1").match(/\/Type\s*\/Page(?![a-zA-Z])/g)?.length ?? 0;

const apelido = (texto) =>
  texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "sem-nome";

async function main() {
  const [portaApi, portaWeb] = [await portaLivre(), await portaLivre()];
  const api = `http://127.0.0.1:${portaApi}`;
  const site = `http://127.0.0.1:${portaWeb}`;
  const senha = randomUUID();
  const env = {
    ...process.env,
    DATABASE_URL: `sqlite+aiosqlite:///${join(temporaria, "cripta.db")}`,
    DATA_DIR: temporaria,
    ARQUIVO_ENV: join(temporaria, ".env"),
    SENHA_MESTRE: senha,
    ENDERECO_LAN: "",
    PORTA_WEB: String(portaWeb),
  };
  execFileSync("python3", ["scripts/copiar_para_impressao.py", "data", temporaria], {
    cwd: raiz,
    stdio: "inherit",
  });
  execFileSync("uv", ["run", "--frozen", "alembic", "upgrade", "head"], {
    cwd: join(raiz, "backend"),
    env,
    stdio: ["ignore", "ignore", "inherit"],
  });

  console.log("Subindo a API e o site…");
  const argumentosDaApi = ["run", "--frozen", "uvicorn", "app.main:app", "--host", "127.0.0.1"];
  argumentosDaApi.push("--port", String(portaApi), "--ws-max-size", "65536");
  const registroApi = iniciar("uv", argumentosDaApi, "backend", env);
  const registroSite = iniciar(
    "pnpm",
    ["exec", "next", "dev", "--hostname", "127.0.0.1", "--port", String(portaWeb)],
    "frontend",
    // Pasta própria: não disputa com um `scripts/dev.sh` aberto.
    { ...env, NEXT_PUBLIC_API_PORT: String(portaApi), NEXT_DIST_DIR: ".next-impressos" },
  );
  await esperar(`${api}/api/health`, registroApi);
  await esperar(site, registroSite);

  const navegador = await chromium.launch();
  try {
    const contexto = await navegador.newContext({ locale: "pt-BR" });
    const chamar = async (caminho, opcoes) => {
      // Pelo contexto do navegador: o cookie do login deixa as imagens abrirem.
      const resposta = await contexto.request.fetch(api + caminho, opcoes);
      if (!resposta.ok()) {
        throw new Error(`${caminho}: ${resposta.status()} ${await resposta.text()}`);
      }
      return resposta.status() === 204 ? null : resposta.json();
    };
    const { token } = await chamar("/api/acesso/mestre", { method: "POST", data: { senha } });
    await contexto.addInitScript((t) => localStorage.setItem("cripta.mestre", t), token);
    const cabecalhos = { Authorization: `Bearer ${token}` };
    const pagina = await contexto.newPage();
    // Mede e desenha já como no papel.
    await pagina.emulateMedia({ media: "print" });

    mkdirSync(saida, { recursive: true });
    const falhas = [];
    const feitos = [];
    const falhou = (arquivo, erro) => {
      const motivo = (erro instanceof Error ? erro.message : String(erro)).split("\n")[0];
      falhas.push(`${arquivo}.pdf: ${motivo}`);
      console.error(`  FALHOU ${arquivo}.pdf: ${motivo}`);
    };

    /** `maximo`: páginas permitidas; sem ele, o documento corre quantas precisar. */
    const gerar = async (arquivo, caminho, maximo) => {
      try {
        await pagina.goto(`${site}/imprimir/${caminho}`, { timeout: 120_000 });
        const erro = pagina.getByTestId("erro-de-impressao");
        await pagina.locator("html[data-pronto]").or(erro).first().waitFor({ timeout: 120_000 });
        if (await erro.count()) throw new Error(await erro.innerText());
        const rascunho = join(temporaria, `${arquivo}.pdf`);
        await pagina.pdf({ path: rascunho, preferCSSPageSize: true, printBackground: true });
        const paginas = paginasDe(rascunho);
        // A ficha diz quantas folhas tem (3 só para quem tem muita magia): nenhuma estoura.
        const folhas = await pagina.locator(".folha").count();
        const limite = maximo === "folhas" ? Math.min(folhas, 3) : maximo;
        if (limite && paginas > limite) {
          throw new Error(`saiu com ${paginas} páginas; o limite é ${limite}.`);
        }
        const destino = join(saida, `${arquivo}.pdf`);
        // Copia ao lado e renomeia: quem estiver lendo nunca pega um PDF pela metade.
        copyFileSync(rascunho, `${destino}.parte`);
        renameSync(`${destino}.parte`, destino);
        feitos.push(`${arquivo}.pdf`);
        console.log(`  ${arquivo}.pdf (${paginas} pág.)`);
      } catch (erro) {
        falhou(arquivo, erro);
      }
    };

    // O material do mestre primeiro: a folha de controle lista só os heróis que já existem.
    const daMesa = (await chamar("/api/personagens", { headers: cabecalhos })).filter(
      (p) => p.finalizado,
    );
    await gerar("guia-do-mestre", "guia");
    await gerar("controle-de-combate", "controle");
    await gerar("mapa-mestre", "mapa?versao=mestre", 1);
    await gerar("mapa-jogadores", "mapa?versao=jogadores", 1);
    await gerar("recortes", "recortes");
    await gerar("cartoes", "cartoes");
    await gerar("ficha-em-branco", "ficha", 2);
    await gerar("resumo-de-regras", "resumo", 1);
    await gerar("guia-do-jogador", "guia-do-jogador");

    // A ficha em branco também começa com "ficha-" e não é de ninguém: nunca sai na limpeza.
    const fichas = new Set(["ficha-em-branco.pdf"]);
    const nomeDaFicha = (p) => `ficha-${apelido(p.escolhas.nome)}-${p.id.slice(-4)}`;
    for (const p of daMesa) {
      fichas.add(`${nomeDaFicha(p)}.pdf`);
      await gerar(nomeDaFicha(p), `ficha?id=${p.id}`, "folhas");
    }
    // As prontas, montadas pelo app como quando um jogador as escolhe (só na cópia).
    for (const pronta of await chamar("/api/personagens/prontos", { headers: cabecalhos })) {
      const arquivo = `ficha-pronta-${pronta.id}`;
      fichas.add(`${arquivo}.pdf`);
      try {
        const { personagem } = await chamar("/api/personagens", {
          method: "POST",
          headers: cabecalhos,
          data: { prontoId: pronta.id },
        });
        await chamar(`/api/personagens/${personagem.id}/finalizar`, {
          method: "POST",
          headers: cabecalhos,
        });
        await gerar(arquivo, `ficha?id=${personagem.id}`, "folhas");
      } catch (erro) {
        falhou(arquivo, erro);
      }
    }

    // Fichas de quem já não existe (ou mudou de nome) saem da pasta. Se a nova de alguém
    // falhou, a antiga dele fica.
    const semNova = [...fichas].filter((f) => !feitos.includes(f)).map((f) => f.slice(-9));
    for (const arquivo of readdirSync(saida)) {
      if (!/^ficha-.*\.pdf$/.test(arquivo) || fichas.has(arquivo)) continue;
      if (!semNova.includes(arquivo.slice(-9))) rmSync(join(saida, arquivo));
    }

    console.log(`Pronto: ${feitos.length} PDFs em ${saida}`);
    if (falhas.length) {
      throw new Error(
        `Não saíram (o PDF antigo de cada um, se havia, continua lá):\n  ${falhas.join("\n  ")}`,
      );
    }
  } finally {
    await navegador.close();
  }
}

try {
  await main();
} catch (erro) {
  console.error(erro instanceof Error ? erro.message : erro);
  process.exitCode = 1;
} finally {
  encerrar();
}
