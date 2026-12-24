import type { Page } from "@playwright/test";
import { alvosPequenos, comPronto, entrar, expect, semRolagemLateral, test } from "./apoio";

const TAMANHOS = [
  { nome: "360x640", width: 360, height: 640 },
  { nome: "390x844", width: 390, height: 844 },
];

function fotografo(page: Page, tamanho: string) {
  const problemas: string[] = [];
  return {
    problemas,
    async tirar(nome: string) {
      await page.evaluate(() => document.fonts.ready);
      await semRolagemLateral(page, `${tamanho} ${nome}`);
      // Dentro dos painéis também.
      const painel = await page
        .locator('[role="dialog"] > div:last-child')
        .evaluateAll((lista) => lista.map((el) => el.scrollWidth - el.clientWidth));
      expect(
        painel.every((sobra) => sobra <= 0),
        `rolagem lateral no painel: ${tamanho} ${nome}`,
      ).toBe(true);
      problemas.push(...(await alvosPequenos(page)).map((a) => `${nome}: ${a}`));
      await page.screenshot({ path: `test-results/capturas/${tamanho}-${nome}.png` });
    },
  };
}

for (const tamanho of TAMANHOS) {
  test(`telas da montagem em ${tamanho.nome}`, async ({ page, mestre }) => {
    // Sem internet externa: nada pode vir de fora do computador do mestre.
    const externos: string[] = [];
    page.on("request", (r) => {
      const { hostname, protocol } = new URL(r.url());
      if (protocol.startsWith("http") && hostname !== "127.0.0.1") externos.push(r.url());
    });
    await page.setViewportSize(tamanho);
    const foto = fotografo(page, tamanho.nome);
    await page.goto(`/entrar?codigo=${await mestre.codigo()}`);
    await foto.tirar("01-entrada");

    await entrar(page, mestre, `Tela ${tamanho.width}`);
    await page.goto("/jogador");
    await expect(page.getByRole("button", { name: "Criar do zero" })).toBeVisible();
    await foto.tirar("02-caminhos");
    await page.getByRole("button", { name: "Escolher um herói pronto" }).click();
    await expect(page.getByRole("button", { name: "Ver Rhaskar" })).toBeVisible();
    await foto.tirar("03-prontos");
    await page.getByRole("button", { name: /^Ver Íris/ }).click();
    await foto.tirar("04-pronto-detalhe");
    await page.getByRole("button", { name: /^Escolher Íris/ }).click();
    await expect(page.getByLabel("Nome do personagem")).toBeVisible();
    await expect(page.getByText("Calculando…")).toHaveCount(0);
    await foto.tirar("05-personalizar");
    await page.getByRole("button", { name: "Trocar de herói" }).click();
    await page.getByRole("button", { name: "Apagar" }).click();

    await page.getByRole("button", { name: "Criar do zero" }).click();
    const titulo = page.getByRole("heading", { level: 1 });
    await expect(titulo).toHaveText("Classe");
    await foto.tirar("06-classe");
    await page.getByRole("button", { name: /^Clérigo/ }).click();
    let numero = 7;
    for (;;) {
      await page.getByRole("button", { name: "Próximo →" }).click();
      const nome = (await titulo.textContent()) ?? "";
      const sugestao = page.getByRole("button", { name: "★ Usar a sugestão" });
      if (await sugestao.count()) {
        await expect(sugestao).toBeEnabled();
        await sugestao.click();
        await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo");
        await expect(page.locator("option:checked").first()).toContainText("✓");
      }
      await foto.tirar(`${String(numero++).padStart(2, "0")}-${nome.replace(/\s/g, "-")}`);
      if (nome === "Revisão") break;
    }
    expect(foto.problemas).toEqual([]);
    expect(externos).toEqual([]);
  });

  test(`telas da sessão em ${tamanho.nome}`, async ({ page, mestre }) => {
    await page.setViewportSize(tamanho);
    const foto = fotografo(page, tamanho.nome);
    const id = await comPronto(page, mestre, `Jogo ${tamanho.width}`, "iris");
    // Sobra de uma execução interrompida.
    await mestre.acao("combate.encerrar", {}).catch(() => {});
    const abas = page.getByRole("navigation", { name: "Partes do app" });
    await foto.tirar("20-agora");

    await mestre.acao("combate.iniciar", {
      encontroId: null,
      monstros: [{ monstroId: "goblin-lacaio", quantidade: 2, oculto: false }],
      personagemIds: null,
    });
    await mestre.acao("personagem.condicao", {
      personagemId: id,
      condicaoId: "envenenado",
      ativa: true,
    });
    await expect(page.getByRole("button", { name: /Rolar iniciativa/ })).toBeVisible();
    await foto.tirar("21-combate");
    await page.getByRole("button", { name: /Rolar iniciativa/ }).click();
    // Envenenada: já abre em desvantagem, com dois dados.
    await page.getByRole("dialog").getByLabel("Dado 1").fill("18");
    await page.getByRole("dialog").getByLabel("Dado 2").fill("19");
    await foto.tirar("22-rolagem");
    await page.getByRole("button", { name: "Registrar na mesa" }).click();
    await expect(page.getByRole("dialog")).toContainText("Iniciativa 22 registrada.");
    await page.getByRole("button", { name: "Pronto" }).click();
    await mestre.acao("combate.proximo-turno", {});

    await page.getByRole("button", { name: /✨ Mísseis Mágicos/ }).click();
    await foto.tirar("23-magia");
    await page.getByRole("button", { name: "Fechar" }).click();

    await page.getByRole("button", { name: /^Pontos de vida/ }).click();
    await foto.tirar("24-vida");
    await page.getByRole("button", { name: "Fechar" }).click();
    await page.getByRole("button", { name: /^Classe de armadura/ }).click();
    await foto.tirar("25-ca");
    await page.getByRole("button", { name: "Fechar" }).click();

    await abas.getByRole("button", { name: "Ficha" }).click();
    await foto.tirar("26-ataques");
    for (const [indice, parte] of ["Magias", "Habilidades", "Perícias", "História"].entries()) {
      await page
        .getByRole("group", { name: "Parte da ficha" })
        .getByRole("button", { name: parte })
        .click();
      await foto.tirar(`${27 + indice}-${parte}`);
    }
    for (const [indice, aba] of ["Mochila", "Mesa", "Ajuda"].entries()) {
      await abas.getByRole("button", { name: aba }).click();
      await foto.tirar(`${31 + indice}-${aba}`);
    }
    await page.getByRole("button", { name: /Combate: o que fazer/ }).click();
    await foto.tirar("34-guia-combate");

    await mestre.acao("personagem.dano", {
      personagemId: id,
      valor: 14,
      critico: false,
      reduzMaximo: false,
    });
    await abas.getByRole("button", { name: "Agora" }).click();
    await expect(page.getByRole("button", { name: /salvaguarda contra a morte/ })).toBeVisible();
    await foto.tirar("35-zero-pv");
    await mestre.acao("combate.encerrar", {});

    expect(foto.problemas).toEqual([]);
  });
}
