/**
 * Mestre, dois jogadores e o telão ao mesmo tempo, cada um no seu navegador.
 * As telas do painel e de cada modo do telão vão para `test-results/capturas/`.
 */
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { tmpdir } from "node:os";
import type { Browser, Locator, Page } from "@playwright/test";
import { alvosPequenos, comPronto, expect, semRolagemLateral, test } from "./apoio";
import { arquivo } from "./imagens";

const CAPTURAS = "test-results/capturas";
const BANCO = join(tmpdir(), `cripta-e2e-${process.env.E2E_PORTA_API || "8717"}`, "e2e.db");

async function capturar(page: Page, nome: string) {
  // Espera a transição e as imagens.
  await page.waitForTimeout(900);
  await page.screenshot({ path: join(CAPTURAS, `${nome}.png`) });
}

/** Cada tela no seu contexto: cookies e armazenamento separados, como aparelhos diferentes. */
async function aparelho(browser: Browser, baseURL: string, largura: number, altura: number) {
  const celular = largura < 500;
  const contexto = await browser.newContext({
    baseURL,
    viewport: { width: largura, height: altura },
    isMobile: celular,
    hasTouch: celular,
    locale: "pt-BR",
  });
  const page = await contexto.newPage();
  const recebido: string[] = [];
  const erros: string[] = [];
  page.on("websocket", (ws) => {
    // Só o da API: o Next em desenvolvimento abre o dele.
    if (!ws.url().endsWith("/ws")) return;
    ws.on("framereceived", ({ payload }) => recebido.push(String(payload)));
  });
  page.on("pageerror", (e) => erros.push(e.message));
  return { page, contexto, recebido, erros };
}

async function painel(browser: Browser, baseURL: string) {
  const tela = await aparelho(browser, baseURL, 1366, 768);
  await tela.page.goto("/mestre");
  await tela.page.getByLabel("Senha do mestre").fill("senha-e2e");
  await tela.page.getByRole("button", { name: "Entrar" }).click();
  await expect(tela.page.getByRole("heading", { name: "No telão agora" })).toBeVisible();
  return tela;
}

const aba = (page: Page, nome: string | RegExp) =>
  page.getByRole("navigation", { name: "Partes do painel" }).getByRole("button", { name: nome }).click();

/** O telão entra pelo link que o mestre gera no painel. */
async function telao(browser: Browser, baseURL: string, mestre: Page) {
  await aba(mestre, "Mesa e backup");
  await mestre.getByRole("button", { name: "Gerar link do telão" }).click();
  const link = new URL(await mestre.getByTestId("link-telao").innerText());
  const tela = await aparelho(browser, baseURL, 1920, 1080);
  await tela.page.goto(`/telao${link.search}`);
  await expect(tela.page.getByTestId("cena")).toBeVisible();
  return tela;
}

/** A imagem chegou de verdade (com o cookie do próprio aparelho), não só a etiqueta. */
async function carregada(imagem: Locator) {
  await expect.poll(() => imagem.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
}

/** Nada do que é só do mestre pode ter chegado a este aparelho. */
function semSegredos(recebido: string[], quem: string) {
  const tudo = recebido.join("\n");
  for (const proibido of [
    "seTravar",
    "notasMestre",
    "estatisticas",
    "referenciaId",
    "destaqueCelulares",
    "destaqueTelao",
    "areasMapa",
    '"wight"',
    "monstro-",
  ]) {
    expect(tudo.includes(proibido), `${quem} recebeu ${proibido}`).toBe(false);
  }
  for (const quadro of recebido) {
    const { dados } = JSON.parse(quadro) as {
      dados: { iniciativa?: { tipo: string; pvAtual?: number; pvMaximo?: number; ca?: number }[] };
    };
    for (const c of dados?.iniciativa ?? []) {
      expect([c.pvAtual, c.pvMaximo, c.ca], `${quem}: números de combatente`).toEqual([
        undefined,
        undefined,
        undefined,
      ]);
    }
  }
}

test.afterEach(async ({ mestre }) => {
  // A sessão é uma só para todos os testes: deixa a mesa como estava.
  await mestre.acao("combate.encerrar", {}).catch(() => {});
  await mestre.acao("sessao.celulares", { alvo: null });
  await mestre.acao("sessao.telao", { modo: "espera", imagemId: null, alvo: null });
  await mestre.acao("sessao.dados-virtuais", { liberado: false, personagemId: null });
  await mestre.acao("sessao.iniciar", {}).catch(() => {});
  await mestre.apagarImagens();
});

test("imagem enviada, associada a um monstro e exibida no telão e nos celulares", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const m = await painel(browser, baseURL!);
  const ana = await aparelho(browser, baseURL!, 360, 640);
  const bruno = await aparelho(browser, baseURL!, 390, 844);
  await comPronto(ana.page, mestre, "Ana", "rhaskar");
  await comPronto(bruno.page, mestre, "Bruno", "iris");
  const tv = await telao(browser, baseURL!, m.page);
  await expect(tv.page.getByTestId("codigo")).toHaveText(await mestre.codigo());
  await expect(tv.page.getByRole("img", { name: "QR code para entrar pelo celular" })).toBeVisible();
  await capturar(m.page, "painel-mesa");
  await capturar(tv.page, "telao-1-espera");

  // Várias de uma vez, arrastando.
  await aba(m.page, "Imagens");
  const soltas = await m.page.evaluateHandle(
    ([a, b]) => {
      const dados = new DataTransfer();
      for (const [nome, base64] of [a, b]) {
        const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
        dados.items.add(new File([bytes], nome, { type: "image/png" }));
      }
      return dados;
    },
    [
      ["cavaleiro.png", arquivo("", 600, 800, [70, 90, 140]).buffer.toString("base64")],
      ["salao-antigo.png", arquivo("", 1280, 720, [110, 70, 40]).buffer.toString("base64")],
    ],
  );
  await m.page.getByTestId("soltar-imagens").dispatchEvent("drop", { dataTransfer: soltas });
  await m.page.getByLabel("Título de cavaleiro.png").fill("Um vulto de armadura");
  await m.page.getByLabel("Tipo de cavaleiro.png").selectOption("monstro");
  await m.page.getByRole("button", { name: "Enviar 2 imagem(ns)" }).click();
  await expect(m.page.getByRole("heading", { name: "Biblioteca (2)" })).toBeVisible();
  await m.page.getByLabel("Associar Um vulto de armadura a").selectOption("monstro:wight");
  await expect(m.page.getByRole("button", { name: /Desassociar de Monstro/ })).toBeVisible();
  await capturar(m.page, "painel-imagens");

  // Associar não revela nada.
  await expect(tv.page.getByTestId("cena")).toHaveAttribute("data-modo", "espera");
  semSegredos(tv.recebido, "telão");
  expect(tv.recebido.join()).not.toContain("Um vulto de armadura");
  expect(ana.recebido.join()).not.toContain("Um vulto de armadura");

  await aba(m.page, "Monstros e NPCs");
  const cartao = m.page.getByTestId("criatura-wight");
  await capturar(m.page, "painel-monstros");
  await cartao.getByRole("button", { name: /Mostrar no telão/ }).click();
  const naTv = tv.page.getByRole("img", { name: "Um vulto de armadura" });
  await carregada(naTv);
  await expect(tv.page.getByTestId("cena")).toHaveAttribute("data-modo", "imagem");
  // A prévia do painel mostra a mesma coisa que o telão.
  const previa = m.page.getByRole("complementary", { name: "O que a sala está vendo" });
  await carregada(previa.getByRole("img", { name: "Um vulto de armadura" }));
  await capturar(tv.page, "telao-2-monstro");

  await cartao.getByRole("button", { name: /Mostrar nos celulares/ }).click();
  for (const jogador of [ana, bruno]) {
    const folha = jogador.page.getByRole("dialog");
    await carregada(folha.getByRole("img", { name: "Um vulto de armadura" }));
    await semRolagemLateral(jogador.page, "cartão no celular");
  }
  await capturar(ana.page, "celular-cartao");
  await ana.page.getByRole("button", { name: "Entendi" }).click();
  await expect(ana.page.getByRole("dialog")).toHaveCount(0);

  // Biblioteca: filtrar, trocar o arquivo, excluir.
  await aba(m.page, "Imagens");
  const biblioteca = m.page.getByTestId("aba-imagens");
  await biblioteca.getByRole("button", { name: "Cenário", exact: true }).click();
  await expect(m.page.getByTestId("imagem-salao antigo")).toBeVisible();
  await expect(m.page.getByTestId("imagem-Um vulto de armadura")).toHaveCount(0);
  await biblioteca.getByRole("button", { name: "Todas" }).click();
  const antes = await naTv.getAttribute("src");
  await m.page
    .getByLabel("Trocar o arquivo de Um vulto de armadura")
    .setInputFiles(arquivo("novo.png", 800, 600, [40, 110, 60]));
  await expect.poll(() => naTv.getAttribute("src")).not.toBe(antes);
  await carregada(naTv);
  await m.page.getByRole("button", { name: "Excluir Um vulto de armadura" }).click();
  await m.page.getByRole("dialog").getByRole("button", { name: "Excluir" }).click();
  // Sem a imagem, o cartão continua com o nome.
  await expect(naTv).toHaveCount(0);
  await expect(tv.page.getByRole("heading", { level: 1 })).toBeVisible();
  await capturar(tv.page, "telao-3-sem-imagem");

  for (const t of [ana, bruno, tv, m]) expect(t.erros).toEqual([]);
  semSegredos(tv.recebido, "telão");
  semSegredos(ana.recebido, "jogador");
  for (const t of [ana, bruno, tv, m]) await t.contexto.close();
});

test("a aventura inteira pelo painel, com o combate contra o wight e 4 personagens", async ({
  browser,
  baseURL,
  mestre,
}) => {
  test.setTimeout(240_000);
  const m = await painel(browser, baseURL!);
  const p = m.page;
  const ana = await aparelho(browser, baseURL!, 360, 640);
  const bruno = await aparelho(browser, baseURL!, 360, 640);
  await comPronto(ana.page, mestre, "Ana", "rhaskar");
  await comPronto(bruno.page, mestre, "Bruno", "iris");
  for (const [nome, pronto] of [
    ["Caio", "dora"],
    ["Duda", "thalia"],
  ]) {
    const outro = await aparelho(browser, baseURL!, 360, 640);
    await comPronto(outro.page, mestre, nome, pronto);
    await outro.contexto.close();
  }
  const herois = (await mestre.fichas()).map((f) => f.escolhas.nome);
  const tv = await telao(browser, baseURL!, p);

  // Imagem de mapa, para o modo mapa.
  await aba(p, "Imagens");
  await p.getByLabel("Arquivos de imagem").setInputFiles(arquivo("mapa-da-cripta.png", 1280, 720, [150, 130, 90]));
  await p.getByRole("button", { name: "Enviar 1 imagem(ns)" }).click();
  await expect(p.getByRole("heading", { name: "Biblioteca (1)" })).toBeVisible();

  await aba(p, "Condução");
  const comecar = p.getByRole("button", { name: /Começar a sessão|Retomar/ });
  if (await comecar.count()) await comecar.click();
  await expect(p.getByTestId("situacao")).toHaveText("Em andamento");

  // Todas as salas: texto para ler, e o cenário no telão (sem imagem, com o nome).
  const salas = p.getByRole("navigation", { name: "Salas da aventura" }).getByRole("button");
  const total = await salas.count();
  expect(total).toBeGreaterThanOrEqual(5);
  for (let i = 0; i < total; i++) {
    await salas.nth(i).click();
    const nome = (await salas.nth(i).innerText()).replace(/^\d+\.\s*/, "");
    await expect(p.getByTestId("aba-conducao").getByRole("heading", { name: nome, exact: true })).toBeVisible();
    await expect(p.getByTestId("texto-leitura")).not.toBeEmpty();
    await expect(p.getByRole("heading", { name: "Se travar, faça isto" })).toBeVisible();
    await expect(p.getByTestId("tempo-da-sala")).toContainText("min");
    await p.getByRole("button", { name: "Mostrar o cenário no telão" }).click();
    await expect(tv.page.getByRole("heading", { name: nome })).toBeVisible();
    await semRolagemLateral(p, nome);
  }

  // Capela: revelar uma pista e mandá-la para os celulares.
  await p.getByRole("button", { name: /^3\. / }).click();
  await expect(p.getByTestId("aba-conducao").getByRole("heading", { name: "A capela" })).toBeVisible();
  const pista = p.getByTestId("aba-conducao").locator("li").filter({ hasText: "Como obter:" }).first();
  await pista.getByRole("button", { name: /^Mostrar nos celulares/ }).click();
  await expect(pista).toContainText("✓ revelada");
  await expect(ana.page.getByRole("dialog")).toContainText("Pista");
  await ana.page.getByRole("button", { name: "Entendi" }).click();
  await pista.getByRole("button", { name: /^Mostrar no telão/ }).click();
  await expect(tv.page.getByText("Uma pista")).toBeVisible();
  await capturar(tv.page, "telao-4-cartao");
  await capturar(p, "painel-conducao");

  // Mapa: nada revelado, depois um retângulo arrastado.
  await p.getByRole("button", { name: "📺 Mostrar mapa" }).click();
  await expect(tv.page.getByTestId("cena")).toHaveAttribute("data-modo", "mapa");
  const noTelao = tv.page.getByTestId("cena").getByRole("img", { name: "mapa da cripta" });
  await carregada(noTelao);
  const coberto = await noTelao.getAttribute("src");
  const editor = p.getByTestId("editor-mapa");
  await editor.scrollIntoViewIfNeeded();
  const caixa = (await editor.boundingBox())!;
  await p.mouse.move(caixa.x + caixa.width * 0.1, caixa.y + caixa.height * 0.1);
  await p.mouse.down();
  await p.mouse.move(caixa.x + caixa.width * 0.6, caixa.y + caixa.height * 0.7, { steps: 5 });
  await p.mouse.up();
  await expect(p.getByRole("button", { name: "Cobrir a área 1" })).toBeVisible();
  await expect.poll(() => noTelao.getAttribute("src")).not.toBe(coberto);
  await carregada(noTelao);
  await capturar(tv.page, "telao-5-mapa");

  // Câmara do cavaleiro: o combate.
  await p.getByRole("button", { name: /^6\. |A câmara do cavaleiro/ }).first().click();
  await p.getByRole("button", { name: "Iniciar combate: O cavaleiro erguido" }).click();
  await expect(p.getByTestId("rodada")).toHaveText("1");
  const ordem = p.getByRole("list", { name: "Ordem de iniciativa" });
  await expect(ordem.locator(":scope > li")).toHaveCount(5);
  await p.getByRole("button", { name: "📺 Combate no telão" }).click();
  await expect(tv.page.getByTestId("cena")).toHaveAttribute("data-modo", "combate");

  const wight = ordem.locator(":scope > li").filter({ has: p.getByRole("button", { name: /Ver o bloco de/ }) });
  const nomeDoWight = (await wight.getAttribute("data-testid"))!.replace("combatente-", "");
  // O monstro já entra com a iniciativa rolada: dá para corrigir rolando de novo.
  await p.getByRole("button", { name: new RegExp(`^Iniciativa de ${nomeDoWight}: `) }).click();
  await p.getByRole("button", { name: `Rolar a iniciativa de ${nomeDoWight}` }).click();
  for (const [i, nome] of herois.entries()) {
    await p.getByLabel(`Iniciativa de ${nome}`, { exact: true }).fill(String(18 - i));
    await p.getByRole("button", { name: `Gravar a iniciativa de ${nome}` }).click();
  }
  await expect(p.getByText("Falta a iniciativa de")).toHaveCount(0);
  await expect(tv.page.getByRole("listitem")).toHaveCount(5);
  await expect(tv.page.getByText("Preparem-se!")).toBeVisible();
  await p.getByRole("button", { name: "Começar os turnos ▶" }).click();
  await expect(tv.page.getByTestId("vez")).toBeVisible();

  // Condição em dois alvos de uma vez.
  const primeiro = p.getByTestId(`combatente-${herois[0]}`);
  const segundo = p.getByTestId(`combatente-${herois[1]}`);
  await p.getByLabel(`Alvo: ${herois[0]}`).check();
  await p.getByLabel(`Alvo: ${herois[1]}`).check();
  await p.getByLabel("Condição", { exact: true }).selectOption({ label: "Caído" });
  await p.getByRole("button", { name: "Aplicar condição" }).click();
  await expect(primeiro).toContainText("Caído");
  await expect(segundo).toContainText("Caído");
  await expect(tv.page.getByRole("listitem").filter({ hasText: herois[0] })).toContainText("Caído");
  // Aplicado, ninguém fica marcado.
  await expect(p.getByLabel(`Alvo: ${herois[0]}`)).not.toBeChecked();

  // Dano no wight: o telão só diz o estado; desfazer devolve.
  const pvDoWight = () => wight.getByTestId("pv").innerText();
  const inteiro = await pvDoWight();
  await p.getByLabel(`Alvo: ${nomeDoWight}`).check();
  await p.getByLabel("Quantos PV", { exact: true }).fill("50");
  await p.getByRole("button", { name: "− Dano" }).click();
  await expect.poll(pvDoWight).not.toBe(inteiro);
  const doWight = tv.page.getByRole("listitem").filter({ hasText: nomeDoWight });
  await expect(doWight).toContainText("Muito ferido");
  await expect(doWight).not.toContainText("PV");
  await p.getByRole("button", { name: /^Desfazer:/ }).click();
  await expect.poll(pvDoWight).toBe(inteiro);

  // Dreno de vida no personagem: o dano reduz o máximo.
  await p.getByLabel(`Alvo: ${herois[0]}`).check();
  await p.getByLabel("Quantos PV", { exact: true }).fill("5");
  await p.getByLabel("Tipo de dano").selectOption("necrotico");
  await p.getByLabel("reduz o máximo de PV").check();
  await p.getByRole("button", { name: "− Dano" }).click();
  const max = (await mestre.fichas()).find((f) => f.escolhas.nome === herois[0])!.derivados.pvMaximo;
  // Rhaskar resiste a parte dos danos; o necrótico entra inteiro.
  await expect(primeiro.getByTestId("pv")).toHaveText(`PV ${max - 5}/${max - 5}`);

  // O bloco à mão, a rolagem secreta e a troca para o cavaleiro enfraquecido.
  await wight.getByRole("button", { name: /Ver o bloco de/ }).click();
  await p.getByRole("button", { name: /^Rolar ataque:/ }).first().click();
  await expect(p.getByText("(secreta)").first()).toBeVisible();
  await p.getByRole("button", { name: "↓ Enfraquecer: Cavaleiro erguido" }).click();
  await expect.poll(pvDoWight).toContain("/45");
  await capturar(p, "painel-combate");
  await capturar(tv.page, "telao-6-combate");

  // Uma volta inteira de turnos.
  for (let i = 0; i < 5; i++) await p.getByRole("button", { name: "Próximo turno ▶" }).click();
  await expect(p.getByTestId("rodada")).toHaveText("2");

  // Os quatro personagens na visão do grupo.
  await aba(p, "Grupo");
  for (const nome of herois) {
    await expect(p.getByTestId(`resumo-${nome}`)).toContainText("Perc. passiva");
  }
  await capturar(p, "painel-grupo");
  await semRolagemLateral(p, "grupo");

  // Fim: o wight cai e o combate é encerrado.
  await aba(p, /Combate/);
  await p.getByLabel(`Alvo: ${nomeDoWight}`).check();
  await p.getByLabel("Tipo de dano").selectOption("");
  await p.getByLabel("Quantos PV", { exact: true }).fill("999");
  await p.getByRole("button", { name: "− Dano" }).click();
  await expect(doWight).toContainText("Derrotado");
  await p.getByRole("button", { name: "Encerrar combate" }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Encerrar" }).click();
  await expect(p.getByRole("heading", { name: "Outro combate" })).toBeVisible();
  // O telão volta sozinho ao cenário da sala.
  await expect(tv.page.getByTestId("cena")).toHaveAttribute("data-modo", "cenario");
  await expect(tv.page.getByRole("heading", { name: "A câmara do cavaleiro" })).toBeVisible();

  // Última sala.
  await aba(p, "Condução");
  await salas.nth(total - 1).click();
  await expect(p.getByTestId("texto-leitura")).not.toBeEmpty();

  await aba(p, "Diário e regras");
  await expect(p.getByRole("heading", { name: "Registro da sessão" })).toBeVisible();
  await p.getByRole("button", { name: "Consulta de regras" }).click();
  await p.getByLabel("Procurar nas regras").fill("caido");
  await expect(p.getByRole("heading", { name: "Caído" })).toBeVisible();
  await capturar(p, "painel-regras");

  semSegredos(tv.recebido, "telão");
  semSegredos(ana.recebido, "jogador");
  semSegredos(bruno.recebido, "jogador");
  for (const t of [ana, bruno, tv, m]) expect(t.erros).toEqual([]);
  for (const t of [ana, bruno, tv, m]) await t.contexto.close();
});

test("avisos de dado ilegível, ficha que não abre, jogador removido e backup", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const m = await painel(browser, baseURL!);
  const p = m.page;
  const ana = await aparelho(browser, baseURL!, 360, 640);
  const id = await comPronto(ana.page, mestre, "Ana", "rhaskar");
  await ana.contexto.close();

  // Estraga o banco por fora, como um arquivo mexido à mão.
  const banco = new DatabaseSync(BANCO);
  banco.exec("PRAGMA busy_timeout = 5000");
  banco.prepare("UPDATE personagens SET escolhas = ? WHERE id = ?").run('"lixo"', id);
  banco.close();
  // O WebSocket novo relê tudo.
  await p.reload();
  await expect(p.getByTestId("avisos")).toContainText("ficha");
  await capturar(p, "painel-avisos");
  // O resto do painel continua valendo.
  await p.getByRole("button", { name: /^1\. / }).click();
  await expect(p.getByTestId("texto-leitura")).not.toBeEmpty();
  await p.getByRole("button", { name: "Ir para a lista de jogadores" }).click();
  await expect(p.getByText("⚠ ficha ilegível")).toBeVisible();
  await p.getByRole("button", { name: "Abrir a ficha de Ana" }).click();
  const folha = p.getByRole("dialog", { name: "Ficha" });
  await expect(folha).toContainText("ilegível");
  await folha.getByRole("button", { name: "Apagar esta ficha" }).click();
  await p.getByRole("dialog", { name: "Apagar a ficha?" }).getByRole("button", { name: "Apagar" }).click();
  await expect(p.getByTestId("avisos")).toHaveCount(0);

  await p.getByRole("button", { name: "Redefinir o PIN de Ana" }).click();
  await p.getByLabel("Novo PIN de Ana").fill("9876");
  await p.getByRole("button", { name: "Gravar PIN" }).click();
  await p.getByRole("button", { name: "Trocar o PIN" }).click();
  await expect(p.getByText("PIN trocado.", { exact: false })).toBeVisible();

  // Recusa do servidor: o motivo aparece junto do controle e o digitado fica.
  await aba(p, /Combate/);
  await p.getByLabel("Monstro do combate").selectOption("wight");
  await p.getByLabel("Quantos", { exact: true }).fill("99");
  await p.getByRole("button", { name: "Iniciar", exact: true }).click();
  await expect(p.getByTestId("aba-combate").getByRole("alert")).toBeVisible();
  await expect(p.getByLabel("Quantos", { exact: true })).toHaveValue("99");

  await aba(p, "Mesa e backup");
  const [baixado] = await Promise.all([
    p.waitForEvent("download"),
    p.getByRole("button", { name: "⬇ Exportar tudo (ZIP)" }).click(),
  ]);
  const zip = await baixado.path();
  await p.getByLabel("Restaurar de um arquivo").setInputFiles(zip);
  await p.getByRole("button", { name: "Restaurar", exact: true }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Substituir tudo" }).click();
  await expect(p.getByText("Backup restaurado:", { exact: false })).toBeVisible();

  await aba(p, "Grupo");
  await p.getByRole("button", { name: "Remover Ana" }).click();
  await p.getByRole("dialog").getByRole("button", { name: /^Remover/ }).click();
  await expect(p.getByText("Ninguém entrou ainda.")).toBeVisible();

  // Alvos de toque nas abas principais.
  for (const nome of ["Condução", "Grupo", "Imagens", "Mesa e backup"]) {
    await aba(p, nome);
    await semRolagemLateral(p, nome);
    expect(await alvosPequenos(p), nome).toEqual([]);
  }
  expect(m.erros).toEqual([]);
  await m.contexto.close();
});

test("monstros e NPCs, fichas, dados e os controles menos usados do combate", async ({
  browser,
  baseURL,
  mestre,
}) => {
  const m = await painel(browser, baseURL!);
  const p = m.page;
  const ana = await aparelho(browser, baseURL!, 360, 640);
  await comPronto(ana.page, mestre, "Ana", "rhaskar");
  const tv = await telao(browser, baseURL!, p);

  // Monstro novo, a partir de um bloco, com imagem; depois editado.
  await aba(p, "Monstros e NPCs");
  await p.getByRole("button", { name: "➕ Criar monstro" }).click();
  const folha = p.getByRole("dialog");
  await folha.getByLabel("Nome que todos veem").fill("Rato de Teste");
  await folha.getByLabel("Aparência (os jogadores podem ler)").fill("Um rato do tamanho de um cão.");
  await folha.getByLabel("Ou enviar uma imagem nova").setInputFiles(arquivo("rato.png", 600, 800, [90, 60, 60]));
  await folha.getByLabel("Começar do bloco de").selectOption("goblin-lacaio");
  await folha.getByLabel("PV", { exact: true }).fill("11");
  await folha.getByRole("button", { name: "Salvar" }).click();
  await expect(folha).toHaveCount(0);
  const rato = p.getByTestId("criatura-rato-de-teste");
  await expect(rato.getByRole("button", { name: "Ampliar: Rato de Teste" })).toBeVisible();
  await rato.getByRole("button", { name: "Editar Rato de Teste (rato-de-teste)" }).click();
  await expect(folha.getByLabel("PV", { exact: true })).toHaveValue("11");
  await folha.getByLabel("Aparência (os jogadores podem ler)").fill("Um rato cinzento.");
  await folha.getByRole("button", { name: "Salvar" }).click();
  await expect(rato).toContainText("Um rato cinzento.");

  // NPC sem estatísticas e sem imagem.
  await p.getByRole("button", { name: "➕ Criar NPC" }).click();
  await folha.getByLabel("Nome que todos veem").fill("Vendedora de Teste");
  await folha.getByLabel("Aparência (os jogadores podem ler)").fill("Avental remendado.");
  await folha.getByLabel("Voz").fill("rouca");
  await folha.getByLabel("Objetivo").fill("vender velas");
  await folha.getByLabel("Segredo").fill("guarda uma chave");
  await folha.getByRole("button", { name: "Salvar" }).click();
  await expect(folha).toHaveCount(0);
  const vendedora = p.getByTestId("criatura-vendedora-de-teste");
  await vendedora.getByRole("button", { name: /Mostrar no telão/ }).click();
  await expect(tv.page.getByRole("heading", { name: "Vendedora de Teste" })).toBeVisible();
  expect(tv.recebido.join()).not.toContain("guarda uma chave");

  // Ficha do jogador: ver, dar inspiração, mostrar o personagem e reabrir.
  await aba(p, "Grupo");
  await p.getByRole("button", { name: "Ver a ficha de Rhaskar" }).click();
  await expect(folha).toContainText("Percepção passiva");
  await folha.getByRole("button", { name: "Fechar" }).click();
  await p.getByText("Mais", { exact: true }).click();
  await p.getByRole("button", { name: "✦ Dar inspiração" }).click();
  await expect(p.getByText("✦ inspiração", { exact: true })).toBeVisible();
  await p.getByLabel("Quantos PV em Rhaskar").fill("4");
  await p.getByTestId("aba-grupo").getByRole("button", { name: "− Dano" }).click();
  await expect(p.getByTestId("resumo-Rhaskar")).toContainText("PV 16/20");
  await expect(ana.page.getByTestId("pv")).toHaveText("16/20");
  await p.getByRole("button", { name: /^🎲 Dados virtuais para todos: desligados/ }).click();
  await expect(p.getByRole("button", { name: /^🎲 Dados virtuais para todos: ligados/ })).toBeVisible();
  await p.getByRole("button", { name: "Dados virtuais de Rhaskar: ligados" }).click();
  await expect(p.getByRole("button", { name: "Dados virtuais de Rhaskar: desligados" })).toBeVisible();

  // Rolagem secreta: fica no painel e não chega ao telão nem ao celular.
  await aba(p, "Diário e regras");
  await p.getByRole("button", { name: "Dados", exact: true }).click();
  await p.getByLabel("Para quê").fill("armadilha escondida");
  await p.getByRole("button", { name: "🎲 Rolar virtual" }).click();
  await expect(p.getByTestId("aba-diario").getByRole("listitem").first()).toContainText("armadilha escondida");
  expect(tv.recebido.join() + ana.recebido.join()).not.toContain("armadilha escondida");

  // Combate montado à mão: entra o monstro novo no meio, oculto, e depois aparece.
  await aba(p, /Combate/);
  await p.getByRole("button", { name: "Iniciar", exact: true }).click();
  await expect(p.getByTestId("rodada")).toHaveText("1");
  await p.getByRole("button", { name: "📺 Combate no telão" }).click();
  await p.getByText("➕ Alguém entra no combate").click();
  await p.getByLabel("Quem entra").selectOption("monstro:rato-de-teste");
  await p.getByLabel("Oculto das telas").check();
  await p.getByRole("button", { name: "Adicionar ao combate" }).click();
  const linha = p.getByTestId("combatente-Rato de Teste");
  await expect(linha).toBeVisible();
  await expect(tv.page.getByRole("listitem")).toHaveCount(1);
  expect(tv.recebido.join()).not.toContain('"Rato de Teste"');
  await p.getByRole("button", { name: "Mostrar Rato de Teste" }).click();
  await expect(tv.page.getByRole("listitem")).toHaveCount(2);
  // A imagem do monstro novo ainda está escondida: o painel avisa e revela ali mesmo.
  await p.getByRole("button", { name: "Revelar a imagem de Rato de Teste" }).click();
  await carregada(tv.page.getByRole("listitem").filter({ hasText: "Rato de Teste" }).locator("img"));
  await p.getByRole("button", { name: "Tirar Rato de Teste do combate" }).click();
  await expect(linha).toHaveCount(0);
  await p.getByRole("button", { name: "Encerrar combate" }).click();
  await folha.getByRole("button", { name: "Encerrar" }).click();

  // Reabrir a ficha e acompanhar quem está montando.
  await aba(p, "Grupo");
  await p.getByRole("button", { name: "Reabrir a ficha de Ana" }).click();
  await folha.getByRole("button", { name: "Reabrir" }).click();
  await expect(p.getByText("montando: Rhaskar")).toBeVisible();
  await expect(p.getByRole("heading", { name: "O grupo · 0 ficha(s) pronta(s)" })).toBeVisible();

  // Pausar aparece no telão; encerrar para o relógio.
  const comecar = p.getByRole("button", { name: /Começar a sessão|Retomar/ });
  if (await comecar.count()) await comecar.click();
  await p.getByRole("button", { name: "⏸ Pausar" }).click();
  await expect(tv.page.getByText("⏸ Pausa")).toBeVisible();
  await p.getByRole("button", { name: "⏹ Encerrar" }).click();
  await folha.getByRole("button", { name: "Encerrar" }).click();
  await expect(p.getByTestId("situacao")).toHaveText("Encerrada");

  // Apaga o que o teste criou.
  await aba(p, "Monstros e NPCs");
  for (const [id, nome] of [
    ["rato-de-teste", "Rato de Teste"],
    ["vendedora-de-teste", "Vendedora de Teste"],
  ]) {
    await p.getByRole("button", { name: `Editar ${nome} (${id})` }).click();
    await folha.getByRole("button", { name: "Apagar mudanças" }).click();
    await p.getByRole("dialog", { name: `Apagar ${nome}?` }).getByRole("button", { name: "Apagar" }).click();
    await expect(p.getByTestId(`criatura-${id}`)).toHaveCount(0);
  }
  semSegredos(ana.recebido, "jogador");
  for (const t of [ana, tv, m]) expect(t.erros).toEqual([]);
  for (const t of [ana, tv, m]) await t.contexto.close();
});

test("a sessão começa na primeira sala, mesmo com a última aberta na preparação", async ({
  browser,
  baseURL,
  mestre,
}) => {
  await mestre.zerar();
  const m = await painel(browser, baseURL!);
  const p = m.page;
  await p.setViewportSize({ width: 1920, height: 1080 });
  const ana = await aparelho(browser, baseURL!, 360, 640);
  await comPronto(ana.page, mestre, "Ana", "rhaskar");
  await ana.page.getByRole("navigation", { name: "Partes do app" }).getByRole("button", { name: /Mesa/ }).click();
  const tv = await telao(browser, baseURL!, p);

  await aba(p, "Condução");
  const conducao = p.getByTestId("aba-conducao");
  const salas = p.getByRole("navigation", { name: "Salas da aventura" });
  const botoes = salas.getByRole("button");
  const nomeDaSala = async (botao: Locator) => (await botao.innerText()).replace(/^\d+\.\s*/, "");
  const primeira = await nomeDaSala(botoes.first());
  const ultima = await nomeDaSala(botoes.last());

  // Preparação: o mestre relê o final e testa o cenário na TV.
  await botoes.last().click();
  await expect(conducao.getByRole("heading", { name: ultima, exact: true })).toBeVisible();
  const textoDoFinal = (await p.getByTestId("texto-leitura").innerText()).slice(0, 40);
  await p.getByRole("button", { name: "Mostrar o cenário no telão" }).click();
  await expect(tv.page.getByTestId("cena")).toHaveAttribute("data-modo", "cenario");
  await expect(salas).toContainText("Os jogadores ainda não veem a sala aberta aqui.");
  await semRolagemLateral(p, "a condução em preparação");
  await capturar(p, "painel-conducao-preparacao");

  await p.getByRole("button", { name: /^▶ Começar a sessão/ }).click();
  await expect(p.getByTestId("situacao")).toHaveText("Em andamento");
  await expect(conducao.getByRole("heading", { name: primeira, exact: true })).toBeVisible();
  await expect(salas).toContainText("Tocar numa sala leva todos para ela.");
  await expect(tv.page.getByRole("heading", { name: primeira })).toBeVisible();
  await expect(ana.page.getByRole("heading", { name: primeira })).toBeVisible();
  await semRolagemLateral(p, "a condução em andamento");
  await capturar(p, "painel-conducao-andamento");
  await capturar(tv.page, "telao-comeco");
  await capturar(ana.page, "celular-comeco");

  for (const aparelhoDaMesa of [tv, ana]) {
    const recebido = aparelhoDaMesa.recebido.join("\n");
    expect(recebido).not.toContain(ultima);
    expect(recebido).not.toContain(textoDoFinal);
    expect(aparelhoDaMesa.erros).toEqual([]);
  }
  for (const t of [ana, tv, m]) await t.contexto.close();
  await mestre.zerar();
});
