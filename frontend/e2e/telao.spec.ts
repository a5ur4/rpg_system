/** O telão lido de longe: combate cheio, retratos inteiros. */
import type { Locator } from "@playwright/test";
import { comPronto, expect, test } from "./apoio";
import { png } from "./imagens";

const HEROIS = [
  ["Ana", "thalia"],
  ["Bruno", "dora"],
  ["Caio", "rhaskar"],
  ["Duda", "nico"],
];

/** Nomes com reticências, saindo do cartão (que corta) ou em um cartão fora da tela. */
function nomesCortados(cena: Locator) {
  return cena.evaluate((raiz) => {
    const tela = raiz.getBoundingClientRect();
    const dentro = (a: DOMRect, b: DOMRect) =>
      a.left >= b.left - 1 && a.right <= b.right + 1 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1;
    return [...raiz.querySelectorAll<HTMLElement>("li")].flatMap((li) => {
      const nome = li.querySelector<HTMLElement>("strong")!;
      const cartao = li.getBoundingClientRect();
      const cortado =
        nome.scrollWidth > nome.clientWidth + 1 ||
        !dentro(nome.getBoundingClientRect(), cartao) ||
        !dentro(cartao, tela);
      // O número da iniciativa (o primeiro filho) numa linha só: "20" não vira "2" e "0".
      const numero = li.firstElementChild as HTMLElement;
      const partido = numero.offsetHeight > parseFloat(getComputedStyle(numero).fontSize) * 1.6;
      // Nem a linha de baixo (estado e condições) escapa do cartão.
      const embaixo = nome.nextElementSibling;
      const escapou = embaixo && !dentro(embaixo.getBoundingClientRect(), cartao);
      return cortado || partido || escapou ? [nome.textContent] : [];
    });
  });
}

test.afterEach(async ({ mestre }) => {
  await mestre.acao("combate.encerrar", {}).catch(() => {});
  await mestre.acao("sessao.telao", { modo: "espera", imagemId: null, alvo: null });
  await mestre.apagarImagens();
});

test("no combate do telão, os nomes aparecem inteiros e os retratos sem corte", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const fichas: string[] = [];
  for (const [i, [nome, pronto]] of HEROIS.entries()) {
    const contexto = await browser.newContext({ baseURL, locale: "pt-BR" });
    const id = await comPronto(await contexto.newPage(), mestre, nome, pronto);
    await contexto.close();
    fichas.push(id);
    // Um retrato deitado e um em pé: nenhum pode perder as bordas.
    if (i < 2) await mestre.retrato(id, i ? png(600, 900, [90, 60, 90]) : png(900, 500, [60, 90, 70]));
  }
  await mestre.acao("combate.iniciar", { encontroId: "goblins-do-salao" });
  await mestre.acao("combate.adicionar", { monstroId: "esqueleto", quantidade: 3 });
  await mestre.acao("combate.adicionar", {
    monstroId: "goblin-lacaio",
    quantidade: 2,
    nome: "Goblin lacaio da retaguarda",
  });
  await mestre.acao("sessao.telao", { modo: "combate", imagemId: null, alvo: null });

  const contexto = await browser.newContext({ baseURL, viewport: { width: 1920, height: 1080 } });
  const tv = await contexto.newPage();
  await tv.goto(await mestre.linkDoTelao());
  const cena = tv.getByTestId("cena");
  await expect(cena).toHaveAttribute("data-modo", "combate");
  const itens = cena.getByRole("listitem");
  await expect.poll(() => itens.count()).toBeGreaterThan(11);
  await expect(cena).toContainText("Goblin lacaio da retaguarda 2");

  // Com as iniciativas, aparece a vez, com o retrato grande de quem joga.
  for (const personagemId of fichas) {
    const combatente = await mestre.combatente(personagemId);
    await mestre.acao("combate.iniciativa", { combatenteId: combatente, valor: 30, modo: "normal" });
  }
  await mestre.acao("combate.proximo-turno", {});
  await expect(cena.getByTestId("vez")).toBeVisible();
  await tv.waitForTimeout(900);
  await tv.screenshot({ path: "test-results/capturas/telao-7-combate-cheio.png" });
  expect(await nomesCortados(cena)).toEqual([]);

  const retratos = cena.locator("img");
  await expect.poll(() => retratos.count()).toBeGreaterThanOrEqual(3);
  for (const retrato of await retratos.all()) {
    await expect(retrato).toHaveCSS("object-fit", "contain");
  }

  // Muitas condições no mesmo combatente: todas aparecem, sem reticências.
  const [primeiro] = fichas;
  for (const condicaoId of ["envenenado", "amedrontado", "agarrado", "enfeiticado"]) {
    await mestre.acao("personagem.condicao", { personagemId: primeiro, condicaoId, ativa: true });
  }
  const carregado = cena.getByRole("listitem").filter({ hasText: "Envenenado" });
  for (const nome of ["Envenenado", "Amedrontado", "Agarrado", "Enfeitiçado"]) {
    await expect(carregado).toContainText(nome);
  }
  const condicoes = carregado.getByText(/Envenenado/);
  expect(await condicoes.evaluate((e) => getComputedStyle(e).textOverflow)).not.toBe("ellipsis");
  expect(await condicoes.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(1);
  await tv.waitForTimeout(900);
  await tv.screenshot({ path: "test-results/capturas/telao-9-condicoes.png" });
  expect(await nomesCortados(cena)).toEqual([]);

  // Muito mais gente do que a aventura pede: três colunas, ainda legível.
  await mestre.acao("combate.adicionar", { monstroId: "esqueleto", quantidade: 6 });
  await expect.poll(() => itens.count()).toBeGreaterThan(17);
  await tv.waitForTimeout(900);
  await tv.screenshot({ path: "test-results/capturas/telao-8-combate-18.png" });
  expect(await nomesCortados(cena)).toEqual([]);
  await contexto.close();
});
