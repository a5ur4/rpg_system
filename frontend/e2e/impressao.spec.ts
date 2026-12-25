// O material impresso no navegador de verdade: o botão do jogador, o número de páginas em A4
// e os cartões sem segredo.
import { API, comPronto, entrar, expect, test } from "./apoio";

const paginas = (pdf: Buffer) =>
  pdf.toString("latin1").match(/\/Type\s*\/Page(?![a-zA-Z])/g)?.length ?? 0;

const PAPEL = { preferCSSPageSize: true, printBackground: true };

test("o jogador imprime a própria ficha, em duas páginas", async ({ page, mestre }) => {
  await comPronto(page, mestre, "Ana", "iris");
  await page.getByRole("button", { name: /Ficha/ }).click();
  await page.getByRole("button", { name: "🖨 Imprimir a ficha" }).click();
  const previa = page.getByRole("dialog", { name: "Impressão" });
  await expect(previa.getByRole("heading", { name: "Íris Valdarena" }).first()).toBeVisible();

  await page.emulateMedia({ media: "print" });
  // Só a prévia vai para o papel.
  await expect(page.getByRole("navigation", { name: "Partes do app" })).toBeHidden();
  expect(paginas(await page.pdf(PAPEL))).toBe(2);
  await page.emulateMedia({ media: null });

  await previa.getByRole("button", { name: "Fechar" }).click();
  await expect(previa).toBeHidden();
});

test("o mapa que vem com o app vai para o telão pelo painel", async ({ page, mestre, browser }) => {
  await mestre.apagarImagens();
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/mestre");
  await page.getByLabel("Senha do mestre").fill("senha-e2e");
  await page.getByRole("button", { name: "Entrar" }).click();
  // O mapa fica na condução, dentro de uma sala.
  await page.getByRole("button", { name: "2. O salão de entrada" }).click();
  await page.getByRole("button", { name: "🗺 Usar o mapa da cripta que vem com o app" }).click();
  const editor = page.getByTestId("editor-mapa");
  await expect(editor).toBeVisible();
  await page.getByRole("button", { name: "Revelar tudo" }).click();
  await expect(page.getByRole("button", { name: "Cobrir a área 1" })).toBeVisible();
  await page.getByRole("button", { name: "📺 Mostrar mapa" }).click();

  const tv = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await tv.goto(new URL(await mestre.linkDoTelao(), page.url()).href);
  const mapa = tv.getByTestId("cena").getByRole("img", { name: "Mapa da cripta" });
  await expect.poll(() => mapa.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBe(1920);
  await tv.waitForTimeout(900);
  await tv.screenshot({ path: "test-results/capturas/telao-mapa-do-app.png" });
  await tv.close();
  // O banco é o mesmo dos outros testes: a mesa volta ao começo.
  await mestre.apagarImagens();
  await mestre.acao("sessao.telao", { modo: "espera" });
  await mestre.acao("sessao.sala", { salaId: null });
});

test("cartões sem segredo, resumo numa página e mapa em paisagem", async ({ page }) => {
  const token = await page.request
    .post(`${API}/api/acesso/mestre`, { data: { senha: "senha-e2e" } })
    .then(async (r) => ((await r.json()) as { token: string }).token);
  await page.addInitScript((t) => localStorage.setItem("cripta.mestre", t), token);

  await page.goto("/imprimir/cartoes");
  await expect(page.locator("html[data-pronto]")).toBeAttached();
  const cartoes = await page.locator("main").innerText();
  const npcs = (await (
    await page.request.get(`${API}/api/npcs`, { headers: { Authorization: `Bearer ${token}` } })
  ).json()) as { publico: { nome: string }; mestre: { segredo: string; voz: string } }[];
  for (const npc of npcs) {
    expect(cartoes.toLowerCase()).toContain(npc.publico.nome.toLowerCase());
    expect(cartoes).not.toContain(npc.mestre.segredo);
    expect(cartoes).not.toContain(npc.mestre.voz);
  }

  await page.goto("/imprimir/resumo");
  await expect(page.locator("html[data-pronto]")).toBeAttached();
  await expect(page.getByText("This work includes material from")).toBeVisible();
  expect(paginas(await page.pdf(PAPEL))).toBe(1);

  await page.goto("/imprimir/mapa?versao=jogadores");
  await expect(page.locator("html[data-pronto]")).toBeAttached();
  const pdf = await page.pdf(PAPEL);
  expect(paginas(pdf)).toBe(1);
  // Deitada: mais larga que alta.
  const [, largura, altura] = /\/MediaBox\s*\[0 0 ([\d.]+) ([\d.]+)\]/.exec(pdf.toString("latin1"))!;
  expect(Number(largura)).toBeGreaterThan(Number(altura));
  await expect(page.getByText("PODE IR PARA A MESA")).toBeVisible();

  // O do mestre se identifica (no desenho) e continua numa página só.
  await page.goto("/imprimir/mapa?versao=mestre");
  await expect(page.locator("html[data-pronto]")).toBeAttached();
  await expect(page.locator("main svg").getByText("SÓ PARA O MESTRE")).toBeVisible();
  await expect(page.getByText("PODE IR PARA A MESA")).toHaveCount(0);
  expect(paginas(await page.pdf(PAPEL))).toBe(1);
});

test("o mestre imprime uma ficha em montagem que tem magia e não tem o atributo", async ({
  page,
  mestre,
}) => {
  // Guerreiro tiferino sem o atributo do legado: já há derivados, mas não há conjuração.
  const token = await entrar(page, mestre, "Bia");
  const criada = await page.request.post(`${API}/api/personagens`, {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      escolhas: {
        nome: "Rascunho",
        especieId: "tiferino",
        tamanho: "medio",
        classeId: "guerreiro",
        antecedenteId: "soldado",
        metodoAtributos: "conjunto-padrao",
        atributosBase: {
          forca: 15,
          destreza: 14,
          constituicao: 13,
          inteligencia: 12,
          sabedoria: 10,
          carisma: 8,
        },
        bonusAntecedente: { forca: 2, constituicao: 1 },
        opcoes: { "tiferino-legado": ["legado-infernal"] },
      },
    },
  });
  expect(criada.ok()).toBeTruthy();

  const erros: string[] = [];
  page.on("pageerror", (e) => erros.push(e.message));
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/mestre");
  await page.getByLabel("Senha do mestre").fill("senha-e2e");
  await page.getByRole("button", { name: "Entrar" }).click();
  await page.getByRole("button", { name: /Grupo/ }).click();
  await page.getByRole("button", { name: "Abrir a ficha de Bia" }).click();
  await page.getByRole("button", { name: "🖨 Imprimir a ficha" }).click();
  const previa = page.getByRole("dialog", { name: "Impressão" });
  await expect(previa.locator('[data-magia="raio-de-fogo"]')).toContainText(
    "falta escolher o atributo",
  );
  await previa.getByRole("button", { name: "Fechar" }).click();
  // O painel continua de pé.
  await expect(page.getByRole("button", { name: "🖨 Imprimir a ficha" })).toBeVisible();
  expect(erros).toEqual([]);
});
