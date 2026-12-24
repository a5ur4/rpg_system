// O que só o navegador com o servidor de verdade mostra: a resposta que se perde no meio e as
// sugestões que o servidor precisa aceitar.
import type { Page, WebSocketRoute } from "@playwright/test";
import { comPronto, entrar, expect, test } from "./apoio";

/** Deixa o teste segurar as respostas do servidor e derrubar a conexão. */
async function controlarSocket(page: Page) {
  const rede = { mudo: false, sockets: [] as WebSocketRoute[] };
  await page.routeWebSocket(/\/ws$/, (ws) => {
    const servidor = ws.connectToServer();
    servidor.onMessage((mensagem) => {
      if (!rede.mudo) ws.send(mensagem);
    });
    rede.sockets.push(ws);
  });
  return rede;
}

test("toque duplo e resposta perdida: o dano vale uma vez só e o jogador fica sabendo", async ({
  page,
  mestre,
}) => {
  const rede = await controlarSocket(page);
  await comPronto(page, mestre, "Ivo", "rhaskar");
  await page.getByRole("button", { name: /^Pontos de vida/ }).click();
  await page.getByLabel("Quantos PV").fill("3");

  // O servidor grava, mas nada volta.
  rede.mudo = true;
  const dano = page.getByRole("button", { name: "− Dano" });
  await dano.dblclick();
  const tocado = page.getByRole("button", { name: "Enviando…" });
  await expect(tocado).toBeDisabled();
  await expect(page.getByRole("button", { name: "+ Cura" })).toBeDisabled();
  await expect.poll(async () => (await mestre.ficha("Ivo")).estado?.pvAtual).toBe(17);

  rede.mudo = false;
  await Promise.all(rede.sockets.splice(0).map((ws) => ws.close({ code: 1012 })));
  await expect(page.getByText("mas a mudança valeu")).toBeVisible();
  await expect(dano).toBeEnabled();
  await expect(page.getByTestId("pv-grande")).toHaveText("17/20");
  expect((await mestre.ficha("Ivo")).estado?.pvAtual).toBe(17);
});

async function sugestao(page: Page) {
  const botao = page.getByRole("button", { name: "★ Usar a sugestão" });
  await expect(botao).toBeEnabled();
  await botao.click();
  await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo");
}

async function ir(page: Page, passo: string) {
  await page.getByLabel("Ir para o passo").selectOption(passo);
}

async function montarDoZero(page: Page, classe: RegExp) {
  await page.goto("/jogador");
  await page.getByRole("button", { name: "Criar do zero" }).click();
  await page.getByRole("button", { name: classe }).click();
  await ir(page, "especie");
  await sugestao(page);
  await ir(page, "antecedente");
  await page.getByRole("button", { name: /^Acólito/ }).click();
  for (const passo of ["atributos", "pericias", "equipamento", "magias"]) {
    await ir(page, passo);
    // Guerreiro e Acólito: o antecedente tem a própria pergunta.
    await sugestao(page);
  }
}

test("Mago com Acólito só nas sugestões: o servidor aceita todas as magias", async ({
  page,
  mestre,
}) => {
  await entrar(page, mestre, "Joana");
  await montarDoZero(page, /^Mago/);
  await expect(page.getByText("São 3 de Mago + 2 de Clérigo.")).toBeVisible();
  await expect(page.getByLabel("Ir para o passo").locator("option:checked")).toContainText("✓");
});

test("trocar o antecedente depois das magias não deixa magia órfã", async ({ page, mestre }) => {
  await entrar(page, mestre, "Kaio");
  await montarDoZero(page, /^Guerreiro/);
  await ir(page, "antecedente");
  await page.getByRole("button", { name: /^Soldado/ }).click();
  await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo");
  await expect(page.getByRole("option", { name: /Magias/ })).toHaveCount(0);
  await ir(page, "revisao");
  await expect(page.getByRole("heading", { name: "Falta resolver" })).toBeVisible();
  await expect(page.getByText(/não cabe/)).toHaveCount(0);
});
