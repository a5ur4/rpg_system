import { comPronto, CONTROLE, expect, test } from "./apoio";

test("gasto de magia: Armadura Arcana e Mísseis Mágicos", async ({ page, mestre }) => {
  await comPronto(page, mestre, "Elisa", "iris");
  await expect(page.getByTestId("ca")).toHaveText("12");

  await page.getByRole("button", { name: "🛡 Lançar Armadura Arcana" }).click();
  await page.getByRole("button", { name: "Usar sem gastar espaço (restam 1)" }).click();
  await expect(page.getByText("Armadura Arcana conjurada.", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Fechar" }).click();
  await expect(page.getByTestId("ca")).toHaveText("15");
  await expect(page.getByTestId("origem-ca")).toContainText("CA 15, com Armadura Arcana");

  await page.getByRole("button", { name: /✨ Mísseis Mágicos/ }).click();
  await page.getByRole("button", { name: "Gastar espaço de magia (restam 3)" }).click();
  await expect(page.getByText("Gastou um espaço de magia.", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Fechar" }).click();

  await page.getByRole("button", { name: "Ficha" }).click();
  await page.getByRole("button", { name: "Magias" }).click();
  await expect(page.getByTestId("espacos")).toContainText("2 de 3");
  const ficha = await mestre.ficha("Elisa");
  expect(ficha.estado?.espacosMagiaGastos).toEqual([{ circulo: 1, gastos: 1 }]);
  expect(ficha.caEmVigor).toBe(15);
});

test("dado físico é digitado; o virtual só aparece quando o mestre libera", async ({
  page,
  mestre,
}) => {
  await comPronto(page, mestre, "Fábio", "rhaskar");
  await page.getByRole("button", { name: "Atacar com Espada grande" }).click();
  const folha = page.getByRole("dialog");
  await expect(folha).toContainText("Role 1d20 e some +5.");
  await folha.getByLabel("O que saiu no dado").fill("12");
  await expect(folha).toContainText("Total: 17");
  await expect(folha.getByRole("button", { name: /Rolar dado virtual/ })).toHaveCount(0);
  await folha.getByRole("button", { name: "Registrar na mesa" }).click();
  await expect(folha).toContainText("Registrado: 12. Total 17");
  await folha.getByRole("button", { name: "Pronto" }).click();

  await mestre.acao("sessao.dados-virtuais", { liberado: true, personagemId: null });
  await page.getByRole("button", { name: "Atacar com Espada grande" }).click();
  await folha.getByRole("button", { name: /Rolar dado virtual/ }).click();
  await expect(folha).toContainText("Dado virtual:");
  await folha.getByRole("button", { name: "Pronto" }).click();
  await mestre.acao("sessao.dados-virtuais", { liberado: false, personagemId: null });
});

test("mudança do mestre aparece sozinha; sem conexão há aviso e o estado volta", async ({
  page,
  context,
  mestre,
}) => {
  let derrubado = false;
  const abertos: { close: () => Promise<void> }[] = [];
  await page.routeWebSocket(/\/ws$/, (ws) => {
    if (derrubado) return void ws.close({ code: 1011 });
    ws.connectToServer();
    abertos.push(ws);
  });
  const id = await comPronto(page, mestre, "Gabi", "rhaskar");
  const aviso = page.getByTestId("sem-conexao");

  await mestre.acao("personagem.dano", {
    personagemId: id,
    valor: 5,
    critico: false,
    reduzMaximo: false,
  });
  await expect(page.getByTestId("pv")).toHaveText("15/20");

  // A conexão cai; o mestre continua jogando.
  derrubado = true;
  await Promise.all(abertos.splice(0).map((ws) => ws.close()));
  await expect(aviso).toBeVisible();
  await mestre.acao("personagem.condicao", {
    personagemId: id,
    condicaoId: "envenenado",
    ativa: true,
  });
  await mestre.acao("personagem.cura", { personagemId: id, valor: 2 });
  await expect(page.getByTestId("pv")).toHaveText("15/20");
  derrubado = false;
  await expect(aviso).toBeHidden();
  await expect(page.getByTestId("pv")).toHaveText("17/20");
  await expect(page.getByRole("button", { name: "⚠ Envenenado" })).toBeVisible();

  // Celular sem rede (troca de Wi-Fi, modo avião).
  await context.setOffline(true);
  await expect(aviso).toBeVisible();
  await context.setOffline(false);
  await expect(aviso).toBeHidden();
});

test("sem conexão, os avisos não cobrem PV, CA nem a faixa de conexão", async ({
  page,
  context,
  mestre,
}) => {
  // A ação sai, mas a resposta nunca chega: fica "em voo" quando a rede cai.
  await page.routeWebSocket(/\/ws$/, (ws) => {
    const servidor = ws.connectToServer();
    ws.onMessage((mensagem) => {
      const { tipo } = JSON.parse(String(mensagem)) as { tipo: string };
      if (!tipo.startsWith("personagem.")) servidor.send(mensagem);
    });
  });
  await comPronto(page, mestre, "Iara", "iris");
  await page.getByRole("button", { name: "🛡 Lançar Armadura Arcana" }).click();
  await page.getByRole("button", { name: "Usar sem gastar espaço (restam 1)" }).click();
  await context.setOffline(true);

  const faixa = page.getByTestId("sem-conexao");
  const recado = page.getByText("Sem conexão. Quando voltar", { exact: false });
  await expect(faixa).toBeVisible();
  await expect(recado).toBeVisible();
  const caixas = {
    faixa: (await faixa.boundingBox())!,
    recado: (await recado.boundingBox())!,
    pv: (await page.getByRole("button", { name: /^Pontos de vida/ }).boundingBox())!,
    ca: (await page.getByRole("button", { name: /^Classe de armadura/ }).boundingBox())!,
  };
  const seCobrem = (a: keyof typeof caixas, b: keyof typeof caixas) =>
    caixas[a].y < caixas[b].y + caixas[b].height && caixas[b].y < caixas[a].y + caixas[a].height;
  for (const numero of ["pv", "ca"] as const) {
    expect(seCobrem("recado", numero), `o recado cobre ${numero}`).toBe(false);
    expect(seCobrem("faixa", numero), `a faixa cobre ${numero}`).toBe(false);
  }
  expect(seCobrem("recado", "faixa"), "o recado cobre a faixa").toBe(false);
});

test("o servidor reinicia e a ficha volta sozinha", async ({ page, mestre }) => {
  const id = await comPronto(page, mestre, "Heitor", "dora");
  const aviso = page.getByTestId("sem-conexao");

  await fetch(`${CONTROLE}/parar`);
  await expect(aviso).toBeVisible();
  // Várias tentativas falham, com espera crescente, sem desistir.
  await page.waitForTimeout(6000);
  await expect(aviso).toBeVisible();
  await expect(page.getByTestId("pv")).toHaveText("19/19");
  await fetch(`${CONTROLE}/iniciar`);
  await expect(aviso).toBeHidden({ timeout: 30_000 });

  await mestre.acao("personagem.dano", {
    personagemId: id,
    valor: 4,
    critico: false,
    reduzMaximo: false,
  });
  await expect(page.getByTestId("pv")).toHaveText("15/19");
});
