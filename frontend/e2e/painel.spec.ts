/** O painel do mestre nos pontos em que um toque errado custa caro no meio do jogo. */
import { join } from "node:path";
import { tmpdir } from "node:os";
import { DatabaseSync } from "node:sqlite";
import type { Browser, Page } from "@playwright/test";
import { comPronto, expect, test } from "./apoio";
import { arquivo } from "./imagens";

const BANCO = join(tmpdir(), `cripta-e2e-${process.env.E2E_PORTA_API || "8717"}`, "e2e.db");

async function painel(browser: Browser, baseURL: string, antes?: (page: Page) => Promise<void>) {
  const contexto = await browser.newContext({
    baseURL,
    viewport: { width: 1366, height: 768 },
    locale: "pt-BR",
  });
  const page = await contexto.newPage();
  await antes?.(page);
  await page.goto("/mestre");
  await page.getByLabel("Senha do mestre").fill("senha-e2e");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByRole("heading", { name: "No telão agora" })).toBeVisible();
  return page;
}

const aba = (page: Page, nome: string | RegExp) =>
  page.getByRole("navigation", { name: "Partes do painel" }).getByRole("button", { name: nome }).click();

const camara = (page: Page) => page.getByRole("button", { name: /^6\. / }).click();

async function jogador(browser: Browser, baseURL: string) {
  const contexto = await browser.newContext({ baseURL, viewport: { width: 360, height: 640 } });
  return contexto.newPage();
}

test.afterEach(async ({ mestre }) => {
  await mestre.acao("combate.encerrar", {}).catch(() => {});
  await mestre.acao("sessao.celulares", { alvo: null });
  await mestre.acao("sessao.telao", { modo: "espera", imagemId: null, alvo: null });
  await mestre.apagarImagens();
});

test("o painel diz o que cada envio faz e mostra o cartão como o jogador o recebe", async ({
  browser,
  baseURL,
}) => {
  const p = await painel(browser, baseURL!);
  const sala = p.getByRole("complementary", { name: "O que a sala está vendo" });
  await expect(sala).toContainText("Celulares revela de vez");
  await aba(p, "Imagens");
  await p.getByLabel("Arquivos de imagem").setInputFiles(arquivo("vulto.png", 600, 800, [70, 90, 140]));
  await p.getByRole("button", { name: "Enviar 1 imagem(ns)" }).click();
  await p.getByLabel("Associar vulto a").selectOption("monstro:wight");

  await aba(p, "Condução");
  await camara(p);
  const erguido = p.getByRole("button", { name: /^Mostrar no telão: Cavaleiro erguido/ }).first();
  await expect(erguido).toContainText("só enquanto aparece");
  const aosCelulares = p.getByRole("button", { name: /^Mostrar nos celulares: Cavaleiro/ }).first();
  await expect(aosCelulares).toContainText("revela de vez");

  await expect(sala.getByText("Nenhum cartão aberto.")).toBeVisible();
  await aosCelulares.click();
  const previa = p.getByTestId("previa-celulares");
  await expect(previa).toContainText("Cavaleiro erguido");
  const imagem = previa.getByRole("img", { name: "vulto" });
  await expect.poll(() => imagem.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  await expect(sala).toContainText("continua com os jogadores");

  // Esconder a imagem tira o cartão dos celulares, e revelar de novo não o reabre.
  await aba(p, "Imagens");
  await p.getByRole("button", { name: "Esconder vulto" }).click();
  await expect(sala.getByText("Nenhum cartão aberto.")).toBeVisible();
  await p.getByRole("button", { name: "Revelar vulto" }).click();
  await expect(p.getByRole("button", { name: "Esconder vulto" })).toBeVisible();
  await expect(sala.getByText("Nenhum cartão aberto.")).toBeVisible();
});

test("o combate abre no alto, avisa do primeiro turno e marca o cavaleiro enfraquecido", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const ana = await jogador(browser, baseURL!);
  const id = await comPronto(ana, mestre, "Ana", "rhaskar");
  const p = await painel(browser, baseURL!);
  await camara(p);
  const principal = p.getByRole("main");
  const rolagem = () => principal.evaluate((m) => m.scrollTop);
  const iniciar = p.getByRole("button", { name: "Iniciar combate: O cavaleiro erguido" });
  await principal.evaluate((m) => m.scrollTo(0, m.scrollHeight));
  await iniciar.scrollIntoViewIfNeeded();
  const antes = await rolagem();
  expect(antes).toBeGreaterThan(100);
  await iniciar.click();
  await expect(p.getByTestId("rodada")).toHaveText("1");
  expect(await rolagem()).toBe(0);
  await expect(p.getByRole("button", { name: "Começar os turnos ▶" })).toBeInViewport();
  await expect(p.getByTestId("aba-combate")).toContainText("toque em “Começar os turnos ▶”");

  // Voltando à condução, ela está onde o mestre a deixou.
  await aba(p, "Condução");
  expect(await rolagem()).toBeGreaterThan(100);
  await aba(p, /Combate/);

  await mestre.acao("combate.iniciativa", {
    combatenteId: await mestre.combatente(id),
    valor: 30,
    modo: "normal",
  });
  const chefe = p.getByTestId("combatente-Cavaleiro erguido");
  await p.getByLabel("Alvo: Cavaleiro erguido").check();
  await p.getByLabel("Quantos PV", { exact: true }).fill("50");
  await p.getByRole("button", { name: "− Dano" }).click();
  await expect(chefe.getByTestId("pv")).toHaveText("PV 32/82");
  await expect(chefe).not.toContainText("enfraquecido");

  await p.getByRole("button", { name: "↓ Enfraquecer: Cavaleiro erguido" }).click();
  await expect(chefe.getByTestId("pv")).toHaveText("PV 32/45");
  await expect(chefe).toContainText("↓ enfraquecido");
  await expect(p.getByTestId("bloco")).toContainText("Em uso: o bloco enfraquecido");

  await p.getByRole("button", { name: /^Desfazer:/ }).click();
  await expect(chefe.getByTestId("pv")).toHaveText("PV 32/82");
  await expect(chefe).not.toContainText("enfraquecido");
  await expect(p.getByTestId("bloco")).not.toContainText("Em uso: o bloco enfraquecido");
});

test("ficha que não abre por queda de rede não oferece apagar", async ({ browser, baseURL, mestre }) => {
  const ana = await jogador(browser, baseURL!);
  const id = await comPronto(ana, mestre, "Ana", "rhaskar");
  const p = await painel(browser, baseURL!);
  await aba(p, "Grupo");
  await p.route(`**/api/personagens/${id}`, (rota) => rota.abort());
  await p.getByRole("button", { name: "Abrir a ficha de Ana", exact: true }).click();
  const folha = p.getByRole("dialog");
  await expect(folha.getByRole("button", { name: "Tentar de novo" })).toBeVisible();
  await expect(folha.getByRole("button", { name: "Apagar esta ficha" })).toHaveCount(0);
  await p.unroute(`**/api/personagens/${id}`);
  await folha.getByRole("button", { name: "Tentar de novo" }).click();
  await expect(folha).toContainText("Percepção passiva");
  await expect(folha.getByRole("button", { name: "Tentar de novo" })).toHaveCount(0);
});

test("dano recusado no segundo alvo não repete no primeiro", async ({ browser, baseURL, mestre }) => {
  const ids: string[] = [];
  for (const [nome, pronto] of [
    ["Ana", "rhaskar"],
    ["Bruno", "iris"],
  ]) {
    ids.push(await comPronto(await jogador(browser, baseURL!), mestre, nome, pronto));
  }
  await mestre.acao("combate.iniciar", { encontroId: "o-cavaleiro-erguido" });
  const segundo = await mestre.combatente(ids[1]);
  // Deixa tudo passar, menos o dano no segundo, que o "servidor" recusa.
  const p = await painel(browser, baseURL!, async (page) => {
    await page.routeWebSocket(/\/ws$/, (ws) => {
      const servidor = ws.connectToServer();
      ws.onMessage((mensagem) => {
        const { tipo, dados, ref } = JSON.parse(String(mensagem));
        if (tipo === "combate.dano" && dados.combatenteId === segundo) {
          ws.send(
            JSON.stringify({ seq: 1, tipo: "sistema.erro", dados: { mensagem: "Recusado no teste.", ref } }),
          );
        } else {
          servidor.send(mensagem);
        }
      });
    });
  });
  await aba(p, /Combate/);
  const nomes = (await mestre.fichas()).map((f) => [f.id, f.escolhas.nome]);
  const [primeiroNome, segundoNome] = ids.map((id) => nomes.find(([i]) => i === id)![1]);
  await p.getByLabel(`Alvo: ${primeiroNome}`).check();
  await p.getByLabel(`Alvo: ${segundoNome}`).check();
  await p.getByLabel("Quantos PV", { exact: true }).fill("3");
  await p.getByRole("button", { name: "− Dano" }).click();
  const erro = p.getByRole("region", { name: "Ações nos alvos" }).getByRole("alert");
  await expect(erro).toContainText(`Já aplicado em: ${primeiroNome}`);
  await expect(erro).toContainText(`${segundoNome}: Recusado no teste.`);
  await expect(p.getByLabel(`Alvo: ${primeiroNome}`)).not.toBeChecked();
  await expect(p.getByLabel(`Alvo: ${segundoNome}`)).toBeChecked();
  await expect(p.getByLabel("Quantos PV", { exact: true })).toHaveValue("3");

  const pv = async () => (await mestre.fichas()).find((f) => f.id === ids[0])!.estado!.pvAtual;
  const depois = await pv();
  await p.getByRole("button", { name: "− Dano" }).click();
  await expect(erro).not.toContainText("Já aplicado");
  expect(await pv()).toBe(depois);
});

test("vírgula e sinal são recusados, em vez de sumirem do número", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const id = await comPronto(await jogador(browser, baseURL!), mestre, "Ana", "rhaskar");
  await mestre.acao("combate.iniciar", { encontroId: "o-cavaleiro-erguido" });
  const p = await painel(browser, baseURL!);
  await aba(p, /Combate/);
  const chefe = p.getByTestId("combatente-Cavaleiro erguido");
  await p.getByLabel("Alvo: Cavaleiro erguido").check();
  const campo = p.getByLabel("Quantos PV", { exact: true });
  for (const texto of ["2,5", "-4", "1.5"]) {
    await campo.fill(texto);
    await expect(campo).toHaveValue(texto);
    await p.getByRole("button", { name: "− Dano" }).click();
    await expect(p.getByRole("region", { name: "Ações nos alvos" }).getByRole("alert")).toContainText(
      `“${texto}” não é um número inteiro`,
    );
  }
  await expect(chefe.getByTestId("pv")).toHaveText("PV 82/82");

  await aba(p, "Grupo");
  const nome = (await mestre.fichas()).find((f) => f.id === id)!.escolhas.nome;
  await p.getByLabel(`Quantos PV em ${nome}`).fill("2,5");
  await p.getByTestId("aba-grupo").getByRole("button", { name: "− Dano" }).click();
  await expect(p.getByTestId("aba-grupo").getByRole("alert")).toContainText("não é um número inteiro");
  expect((await mestre.fichas()).find((f) => f.id === id)!.estado!.pvAtual).toBe(20);
});

test("redefinir o PIN pede confirmação", async ({ browser, baseURL, mestre }) => {
  await comPronto(await jogador(browser, baseURL!), mestre, "Ana", "rhaskar");
  const p = await painel(browser, baseURL!);
  await aba(p, "Grupo");
  const trocas: string[] = [];
  p.on("request", (r) => r.method() === "PUT" && r.url().endsWith("/pin") && trocas.push(r.url()));
  await p.getByRole("button", { name: "Redefinir o PIN de Ana" }).click();
  await p.getByLabel("Novo PIN de Ana").fill("9876");
  await p.getByRole("button", { name: "Gravar PIN" }).click();
  const folha = p.getByRole("dialog", { name: "Trocar o PIN de Ana?" });
  await expect(folha).toContainText("9876");
  await folha.getByRole("button", { name: "Cancelar" }).click();
  expect(trocas).toEqual([]);
  await p.getByRole("button", { name: "Gravar PIN" }).click();
  await folha.getByRole("button", { name: "Trocar o PIN" }).click();
  await expect(p.getByText("PIN trocado.", { exact: false })).toBeVisible();
  expect(trocas).toHaveLength(1);
});

test("o formulário de monstro não se perde com um toque fora ou Esc", async ({ browser, baseURL }) => {
  const p = await painel(browser, baseURL!);
  await aba(p, "Monstros e NPCs");
  const formulario = p.getByRole("dialog", { name: "Novo monstro" });
  // Sem nada digitado, fecha direto.
  await p.getByRole("button", { name: "➕ Criar monstro" }).click();
  await p.keyboard.press("Escape");
  await expect(formulario).toHaveCount(0);

  await p.getByRole("button", { name: "➕ Criar monstro" }).click();
  await formulario.getByLabel("Nome que todos veem").fill("Rato guardado");
  const pergunta = p.getByRole("dialog", { name: "Descartar o que você digitou?" });
  await p.keyboard.press("Escape");
  await expect(pergunta).toBeVisible();
  await p.keyboard.press("Escape");
  await expect(pergunta).toHaveCount(0);
  await p.mouse.click(5, 5);
  await expect(pergunta).toBeVisible();
  await pergunta.getByRole("button", { name: "Cancelar" }).click();
  await expect(formulario.getByLabel("Nome que todos veem")).toHaveValue("Rato guardado");
  await p.keyboard.press("Escape");
  await pergunta.getByRole("button", { name: "Descartar" }).click();
  await expect(formulario).toHaveCount(0);
});

test("título e tipo ficam travados enquanto a fila é enviada", async ({ browser, baseURL }) => {
  const p = await painel(browser, baseURL!);
  await aba(p, "Imagens");
  let soltar = () => {};
  const preso = new Promise<void>((resolver) => (soltar = resolver));
  await p.route("**/api/imagens", async (rota) => {
    if (rota.request().method() === "POST") await preso;
    await rota.continue();
  });
  await p.getByLabel("Arquivos de imagem").setInputFiles([
    arquivo("um.png", 300, 200, [90, 40, 40]),
    arquivo("dois.png", 300, 200, [40, 90, 40]),
  ]);
  await p.getByRole("button", { name: "Enviar 2 imagem(ns)" }).click();
  for (const nome of ["um.png", "dois.png"]) {
    await expect(p.getByLabel(`Título de ${nome}`)).toBeDisabled();
    await expect(p.getByLabel(`Tipo de ${nome}`)).toBeDisabled();
  }
  soltar();
  await expect(p.getByRole("heading", { name: "Biblioteca (2)" })).toBeVisible();
});

test("restaurar um backup com outro código atualiza o código, o QR e o link", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const original = await mestre.codigo();
  const gravar = (codigo: string) => {
    const banco = new DatabaseSync(BANCO);
    banco.exec("PRAGMA busy_timeout = 5000");
    banco.prepare("UPDATE sessoes SET codigo = ?").run(codigo);
    banco.close();
  };
  const p = await painel(browser, baseURL!);
  await aba(p, "Mesa e backup");
  gravar("OUTRO2");
  const [baixado] = await Promise.all([
    p.waitForEvent("download"),
    p.getByRole("button", { name: "⬇ Exportar tudo (ZIP)" }).click(),
  ]);
  const zip = await baixado.path();
  gravar(original);
  await expect(p.getByTestId("codigo-sala")).toHaveText(original);
  const previa = p.getByRole("complementary", { name: "O que a sala está vendo" });
  await expect(previa.getByTestId("codigo")).toHaveText(original);
  await p.getByRole("button", { name: "Gerar link do telão" }).click();
  await expect(p.getByTestId("link-telao")).toBeVisible();

  await p.getByLabel("Restaurar de um arquivo").setInputFiles(zip);
  await p.getByRole("button", { name: "Restaurar", exact: true }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Substituir tudo" }).click();
  await expect(p.getByText("Backup restaurado:", { exact: false })).toBeVisible();
  await expect(p.getByTestId("codigo-sala")).toHaveText("OUTRO2");
  await expect(previa.getByTestId("codigo")).toHaveText("OUTRO2");
  await expect(p.getByTestId("link-telao")).toHaveCount(0);
  gravar(original);
});
