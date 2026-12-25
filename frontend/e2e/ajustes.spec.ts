/** Toques que custam caro no meio do jogo: alvos, telão, imagens e zerar a mesa. */
import type { Browser, Page } from "@playwright/test";
import { comPronto, expect, test } from "./apoio";
import { arquivo } from "./imagens";

async function painel(browser: Browser, baseURL: string) {
  const contexto = await browser.newContext({
    baseURL,
    viewport: { width: 1366, height: 768 },
    locale: "pt-BR",
  });
  const page = await contexto.newPage();
  await page.goto("/mestre");
  await page.getByLabel("Senha do mestre").fill("senha-e2e");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByRole("heading", { name: "No telão agora" })).toBeVisible();
  return page;
}

const aba = (page: Page, nome: string | RegExp) =>
  page.getByRole("navigation", { name: "Partes do painel" }).getByRole("button", { name: nome }).click();

async function celular(browser: Browser, baseURL: string) {
  const contexto = await browser.newContext({
    baseURL,
    viewport: { width: 360, height: 640 },
    isMobile: true,
    hasTouch: true,
  });
  return contexto.newPage();
}

test.afterEach(async ({ mestre }) => {
  await mestre.acao("combate.encerrar", {}).catch(() => {});
  await mestre.acao("sessao.celulares", { alvo: null });
  await mestre.acao("sessao.telao", { modo: "espera", imagemId: null, alvo: null });
  await mestre.apagarImagens();
});

test("combate: alvos saem marcados, um desfazer volta todos e o turno fica à vista", async ({
  browser,
  baseURL,
  mestre,
}) => {
  await comPronto(await celular(browser, baseURL!), mestre, "Ana", "rhaskar");
  await mestre.acao("combate.iniciar", { encontroId: "o-cavaleiro-erguido" });
  await mestre.acao("combate.adicionar", { monstroId: "esqueleto", quantidade: 8 });
  const p = await painel(browser, baseURL!);
  await aba(p, /Combate/);

  // Com outros monstros, o enfraquecer fica na linha do cavaleiro, sem abrir o bloco dele.
  await p.getByRole("button", { name: "Ver o bloco de Esqueleto 1" }).click();
  const chefe = p.getByTestId("combatente-Cavaleiro erguido");
  await expect(chefe.getByRole("button", { name: "↓ Enfraquecer: Cavaleiro erguido" })).toBeVisible();

  const um = p.getByTestId("combatente-Esqueleto 1").getByTestId("pv");
  const dois = p.getByTestId("combatente-Esqueleto 2").getByTestId("pv");
  const antes = [await um.innerText(), await dois.innerText()];
  await p.getByLabel("Alvo: Esqueleto 1").check();
  await p.getByLabel("Alvo: Esqueleto 2").check();
  await p.getByLabel("Quantos PV", { exact: true }).fill("3");
  await p.getByRole("button", { name: "− Dano" }).click();
  await expect(um).not.toHaveText(antes[0]);
  await expect(dois).not.toHaveText(antes[1]);
  await expect(p.getByLabel("Alvo: Esqueleto 1")).not.toBeChecked();
  await expect(p.getByLabel("Alvo: Esqueleto 2")).not.toBeChecked();
  await p.getByRole("button", { name: /^Desfazer: .* e mais 1/ }).click();
  await expect(um).toHaveText(antes[0]);
  await expect(dois).toHaveText(antes[1]);

  // Com a lista rolada até o fim, o turno e as ações continuam na tela.
  await p.getByRole("main").evaluate((m) => m.scrollTo(0, m.scrollHeight));
  await expect(p.getByRole("button", { name: "Começar os turnos ▶" })).toBeInViewport({ ratio: 1 });
  await expect(p.getByLabel("Quantos PV", { exact: true })).toBeInViewport({ ratio: 1 });
  await p.screenshot({ path: "test-results/capturas/painel-combate-rolado.png" });
});

test("o telão acompanha o combate sem ninguém tocar nele", async ({ browser, baseURL, mestre }) => {
  const p = await painel(browser, baseURL!);
  const sala = p.getByRole("complementary", { name: "O que a sala está vendo" });
  await aba(p, /Combate/);
  // Com a sessão em andamento: na preparação, o telão volta à espera.
  await mestre.zerar();
  await mestre.acao("sessao.iniciar", {});
  await mestre.acao("combate.iniciar", { encontroId: "goblins-do-salao" });
  await expect(sala.getByTestId("cena")).toHaveAttribute("data-modo", "combate");
  await p.getByRole("button", { name: "Encerrar combate" }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Encerrar" }).click();
  await expect(sala.getByTestId("cena")).toHaveAttribute("data-modo", "cenario");
  await mestre.zerar();
});

test("imagem de NPC conhecido não aparece como escondida, e o envio avisa", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const p = await painel(browser, baseURL!);
  await mestre.acao("revelar.npc", { npcId: "mirela", revelado: true });
  await aba(p, "Imagens");
  await expect(p.getByText(/^Falta enviar/)).toBeVisible();
  // Recolhida, a lista não empurra a biblioteca.
  await expect(p.getByRole("heading", { name: /^Biblioteca/ })).toBeInViewport();
  await p.getByLabel("Arquivos de imagem").setInputFiles(arquivo("npc-alcaidessa.png", 600, 900, [90, 70, 90]));
  await expect(p.getByText(/Aparece nos celulares assim que for enviada: .* já foi revelado/)).toBeVisible();
  await p.getByRole("button", { name: "Enviar 1 imagem(ns)" }).click();
  await expect(p.getByText("👁 os jogadores veem", { exact: true })).toBeVisible();
  await expect(p.getByText("🙈 escondida")).toHaveCount(0);
  await mestre.acao("revelar.npc", { npcId: "mirela", revelado: false });
  await expect(p.getByText("🙈 escondida")).toBeVisible();
});

test("imagem de monstro que está na TV não aparece como escondida", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const p = await painel(browser, baseURL!);
  await aba(p, "Imagens");
  await p.getByLabel("Arquivos de imagem").setInputFiles(arquivo("monstro-goblin-guerreiro.png", 600, 600, [70, 90, 60]));
  await p.getByRole("button", { name: "Enviar 1 imagem(ns)" }).click();
  await expect(p.getByText("🙈 escondida")).toBeVisible();

  await mestre.acao("sessao.telao", { modo: "imagem", alvo: { tipo: "monstro", id: "goblin-guerreiro" } });
  await expect(p.getByText("👁 os jogadores veem", { exact: true })).toBeVisible();
  await expect(p.getByText("Os jogadores veem porque está no telão.")).toBeVisible();
  await expect(p.getByText("🙈 escondida")).toHaveCount(0);

  await mestre.acao("sessao.telao", { modo: "espera" });
  await expect(p.getByText("🙈 escondida")).toBeVisible();
});

test("imagem em pé cabe no celular com o “Entendi”; apagá-la fecha o cartão", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const ana = await celular(browser, baseURL!);
  await comPronto(ana, mestre, "Ana", "rhaskar");
  const p = await painel(browser, baseURL!);
  await aba(p, "Imagens");
  await p.getByLabel("Arquivos de imagem").setInputFiles(arquivo("npc-alcaidessa.png", 500, 1600, [90, 70, 90]));
  await p.getByRole("button", { name: "Enviar 1 imagem(ns)" }).click();
  await expect(p.getByRole("heading", { name: "Biblioteca (1)" })).toBeVisible();

  await mestre.acao("sessao.celulares", { alvo: { tipo: "npc", id: "mirela" } });
  const cartao = ana.getByRole("dialog");
  await expect.poll(() => cartao.getByRole("img").evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  await expect(ana.getByRole("button", { name: "Entendi" })).toBeInViewport({ ratio: 1 });
  await ana.screenshot({ path: "test-results/capturas/celular-cartao-em-pe.png" });

  const sala = p.getByRole("complementary", { name: "O que a sala está vendo" });
  await expect(sala.getByTestId("previa-celulares")).toBeVisible();
  await p.getByRole("button", { name: /^Excluir / }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Excluir" }).click();
  await expect(sala.getByText("Nenhum cartão aberto.")).toBeVisible();
  await expect(sala.getByText("Carregando…")).toHaveCount(0);
  await expect(cartao).toHaveCount(0);
  await mestre.acao("revelar.npc", { npcId: "mirela", revelado: false });
});

test("zerar a sessão pelo painel mantém as fichas", async ({ browser, baseURL, mestre }) => {
  const ana = await celular(browser, baseURL!);
  const id = await comPronto(ana, mestre, "Ana", "rhaskar");
  await mestre.acao("personagem.dano", { personagemId: id, valor: 7 });
  await expect(ana.getByTestId("pv")).toHaveText("13/20");
  const p = await painel(browser, baseURL!);
  await aba(p, "Mesa e backup");
  await p.getByRole("button", { name: "Zerar a sessão" }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Zerar", exact: true }).click();
  await expect(p.getByText("Sessão zerada: pronta para começar.")).toBeVisible();
  await expect(p.getByTestId("situacao")).toHaveText("Preparação");
  await expect(ana.getByTestId("pv")).toHaveText("20/20");
});
