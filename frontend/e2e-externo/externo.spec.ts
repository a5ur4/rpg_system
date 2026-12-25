import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import type { BrowserContext, Page } from "@playwright/test";
import { API, comPronto, entrar, expect, semRolagemLateral, test } from "../e2e/apoio";
import { png } from "../e2e/imagens";
import { acesso, ligarPortao, ORIGEM, RAIZ, temDocker } from "./funnel";

test.describe.configure({ mode: "serial" });
const CAPTURAS = "test-results/capturas-externo";
test.skip(!temDocker(), "sem Docker ou sem a imagem nginx:1.30.9-alpine");

let desligar: (() => Promise<void>) | null = null;
let link = "";
let codigo = "";
const RETRATO = { name: "eu.png", mimeType: "image/png", buffer: png(600, 800, [90, 60, 140]) };

test.beforeAll(async ({}, info) => {
  info.setTimeout(120_000);
  desligar = await ligarPortao();
});

test.afterAll(async () => {
  await desligar?.();
});

function convidar(): void {
  const [sala, segredo] = acesso("convidar", "--origem", ORIGEM).split(".");
  codigo = sala;
  link = `${ORIGEM}/convite#${sala}.${segredo}`;
}

/** Guarda tudo o que chega ao aparelho: respostas e mensagens do tempo real. */
function escutar(page: Page, recebido: string[]): void {
  page.on("response", (r) => {
    const tipo = r.headers()["content-type"] ?? "";
    if (/json|text|javascript/.test(tipo)) void r.text().then((t) => recebido.push(t), () => {});
  });
  page.on("websocket", (ws) => ws.on("framereceived", (f) => recebido.push(String(f.payload))));
}

/** Textos da aventura que não são também das regras nem das fichas prontas. */
function segredosDaAventura(): string[] {
  const ler = (pasta: string): string =>
    readdirSync(join(RAIZ, "content", pasta))
      .filter((a) => a.endsWith(".json"))
      .map((a) => readFileSync(join(RAIZ, "content", pasta, a), "utf-8"))
      .join("\n");
  const publico = ler("rules") + ler("characters");
  const achados: string[] = [];
  const colher = (valor: unknown, chave = ""): void => {
    if (typeof valor === "string") {
      if (["nome", "texto", "textoLeitura", "aparencia", "titulo"].includes(chave)) {
        achados.push(valor);
      }
    } else if (valor && typeof valor === "object") {
      for (const [c, v] of Object.entries(valor)) colher(v, Array.isArray(valor) ? chave : c);
    }
  };
  for (const pasta of ["adventure", "monsters", "npcs"]) {
    for (const arquivo of readdirSync(join(RAIZ, "content", pasta))) {
      if (!arquivo.endsWith(".json")) continue;
      const dados = JSON.parse(readFileSync(join(RAIZ, "content", pasta, arquivo), "utf-8"));
      // Ataques e habilidades de monstro têm nomes de regra ("Arco curto").
      if (pasta === "monsters") colher({ nome: dados.publico.nome, texto: dados.publico.aparencia });
      else colher(dados);
    }
  }
  // Menos o nome do jogo, que está na capa do site, e palavras soltas das regras.
  return [...new Set(achados)].filter(
    (t) => t.length > 5 && !publico.includes(t) && !t.startsWith("A Cripta do Último Juramento"),
  );
}

function arquivos(pasta: string): string[] {
  return readdirSync(pasta).flatMap((nome) => {
    const caminho = join(pasta, nome);
    return statSync(caminho).isDirectory() ? arquivos(caminho) : [caminho];
  });
}

async function abrirLink(context: BrowserContext, recebido: string[]): Promise<Page> {
  const page = await context.newPage();
  escutar(page, recebido);
  await page.goto(link);
  await expect(page).toHaveURL(`${ORIGEM}/entrar?codigo=${codigo}`);
  await expect(page.getByLabel("Código da sala")).toHaveValue(codigo);
  return page;
}

async function entrarNaMesa(page: Page, nome: string, pin: string): Promise<void> {
  await page.getByLabel("Seu nome").fill(nome);
  await page.getByLabel("PIN (4 números)").fill(pin);
  await page.getByRole("button", { name: "Entrar na mesa" }).click();
  await expect(page).toHaveURL(/\/jogador$/);
}

async function proximo(page: Page, titulo: string): Promise<void> {
  await page.getByRole("button", { name: "Próximo →" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(titulo);
}

async function sugestao(page: Page): Promise<void> {
  const botao = page.getByRole("button", { name: "★ Usar a sugestão" });
  await expect(botao).toBeEnabled();
  await botao.click();
}

async function fichaDeCasaPronta(page: Page): Promise<void> {
  await expect(page.getByTestId("de-casa")).toContainText("entre pelo Wi-Fi");
  await expect(page.getByRole("navigation", { name: "Partes do app" }).getByRole("button")).toHaveText(
    [/Ficha/, /Mochila/, /Ajuda/],
  );
  await expect(page.getByRole("button", { name: /^Pontos de vida/ })).toBeDisabled();
  await semRolagemLateral(page, "ficha de casa");
  const retrato = page.locator("header img");
  await expect(retrato).toHaveAttribute("src", new RegExp(`^${ORIGEM}/api/imagens/`));
  await expect.poll(() => retrato.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
}

test("sem o convite, só a página neutra", async ({ page }) => {
  convidar();
  for (const caminho of ["/", "/entrar", "/jogador", "/ajuda"]) {
    const resposta = await page.goto(ORIGEM + caminho);
    expect(resposta!.status()).toBe(401);
    await expect(page.getByRole("heading")).toHaveText("Convite necessário");
    await expect(page.locator("body")).not.toContainText(/Cripta|Juramento/);
    await expect(page.locator("input, form")).toHaveCount(0);
  }
  await page.screenshot({ path: `${CAPTURAS}/1-sem-convite.png` });
  await page.goto(`${ORIGEM}/convite#${codigo}.segredo-errado`);
  await expect(page.getByRole("status")).toContainText("não vale mais");
});

test("fichas montadas só pelo link valem depois no Wi-Fi", async ({ browser, mestre }) => {
  // O mestre testou a mesa antes: nada disso pode chegar a quem está de fora.
  await mestre.acao("revelar.pista", { pistaId: primeiraPista(), revelada: true });
  await mestre.acao("revelar.npc", { npcId: "coveiro", revelado: true });
  await mestre.acao("sessao.celulares", { alvo: { tipo: "npc", id: "sir-aldemar" } });

  const recebido: string[] = [];
  const opcoes = { viewport: { width: 360, height: 640 }, isMobile: true, hasTouch: true };
  const ana = await browser.newContext(opcoes);
  const primeira = await abrirLink(ana, recebido);
  // O segredo saiu da barra de endereço, e os cookies são seguros.
  expect(primeira.url()).not.toContain(link.split(".").at(-1)!);
  await entrarNaMesa(primeira, "Ana", "4321");
  const cookies = await ana.cookies();
  expect(cookies.map((c) => c.name).sort()).toEqual(["cripta_convite", "cripta_jogador"]);
  expect(cookies.every((c) => c.secure && c.httpOnly)).toBe(true);

  // Herói pronto, com retrato.
  await primeira.getByRole("button", { name: "Escolher um herói pronto" }).click();
  await primeira.getByRole("button", { name: "Ver Rhaskar" }).click();
  await primeira.getByRole("button", { name: "Escolher Rhaskar" }).click();
  await primeira.getByLabel("Nome do personagem").fill("Rhaskar de Casa");
  await primeira.locator("input[type=file]").setInputFiles(RETRATO);
  await expect(primeira.getByAltText("Retrato de Rhaskar de Casa")).toBeVisible();
  await expect(primeira.getByTestId("gravacao")).toHaveText("✓ Salvo");
  await primeira.getByRole("button", { name: "Começar a jogar" }).click();
  await primeira.getByRole("button", { name: "Terminar", exact: true }).click();
  await fichaDeCasaPronta(primeira);
  await primeira.screenshot({ path: `${CAPTURAS}/2-ficha-de-casa.png` });

  // Do zero, passo a passo, com as sugestões.
  const bia = await browser.newContext(opcoes);
  const segunda = await abrirLink(bia, recebido);
  await entrarNaMesa(segunda, "Bia", "8765");
  await segunda.getByRole("button", { name: "Criar do zero" }).click();
  await segunda.getByRole("button", { name: /^Mago/ }).click();
  for (const titulo of ["Espécie", "Antecedente", "Atributos", "Perícias", "Equipamento", "Magias"]) {
    await proximo(segunda, titulo);
    await sugestao(segunda);
  }
  await proximo(segunda, "Nome e retrato");
  await segunda.getByLabel("Nome do personagem").fill("Mirtes de Casa");
  await segunda.locator("input[type=file]").setInputFiles(RETRATO);
  await expect(segunda.getByAltText("Retrato de Mirtes de Casa")).toBeVisible();
  await proximo(segunda, "Revisão");
  await expect(segunda.getByText("✓ Tudo certo. Pode terminar.")).toBeVisible();
  await segunda.getByRole("button", { name: "Terminar a ficha" }).click();
  await segunda.getByRole("button", { name: "Terminar", exact: true }).click();
  await fichaDeCasaPronta(segunda);
  await expect(segunda.getByTestId("de-casa")).toContainText("Rhaskar de Casa");

  // De casa não se rola dado nem se mexe na mochila; o guia abre.
  await segunda.getByRole("button", { name: "Perícias" }).click();
  await segunda.getByRole("button", { name: "Teste de Força" }).click();
  await expect(segunda.getByText("Isso é do dia do jogo")).toBeVisible();
  await segunda.getByRole("button", { name: "Mochila" }).click();
  await expect(segunda.getByRole("button", { name: /^Mais um: / }).first()).toBeDisabled();
  await segunda.getByRole("button", { name: "Ajuda" }).click();
  await expect(segunda.getByRole("heading", { name: "Guia do jogador" })).toBeVisible();

  // Nada da aventura no que chegou aos dois aparelhos, nem nos arquivos do site.
  const segredos = segredosDaAventura();
  expect(segredos.length).toBeGreaterThan(20);
  const tudo = recebido.join("\n");
  expect(tudo).toContain("Rhaskar de Casa");
  expect(segredos.filter((s) => tudo.includes(s))).toEqual([]);
  const estaticos = join(RAIZ, "frontend", ".next", "static");
  const baixados: string[] = [];
  for (const arquivo of arquivos(estaticos).filter((a) => /\.(js|css)$/.test(a))) {
    const endereco = `${ORIGEM}/_next/static/${relative(estaticos, arquivo)}`;
    const resposta = await ana.request.get(endereco);
    expect(resposta.status(), endereco).toBe(200);
    baixados.push(await resposta.text());
  }
  expect(baixados.length).toBeGreaterThan(3);
  const codigoDoSite = baixados.join("\n");
  expect(segredos.filter((s) => codigoDoSite.includes(s))).toEqual([]);
  expect(codigoDoSite).not.toMatch(/wight|Cavaleiro erguido/i);

  // No Wi-Fi (site na porta dele, API na outra), o mesmo nome e PIN abrem a mesma ficha.
  for (const [nome, pin, heroi] of [
    ["Ana", "4321", "Rhaskar de Casa"],
    ["Bia", "8765", "Mirtes de Casa"],
  ]) {
    const wifi = await browser.newContext(opcoes);
    const page = await wifi.newPage();
    await page.goto(`/entrar?codigo=${codigo}`);
    await entrarNaMesa(page, nome, pin);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(heroi);
    await expect(page.getByRole("button", { name: "Agora" })).toBeVisible();
    await expect(page.getByTestId("de-casa")).toHaveCount(0);
    await expect(page.locator("header img")).toHaveAttribute("src", new RegExp(`^${API}/`));
    await wifi.close();
  }
  await ana.close();
  await bia.close();
});

test("rede lenta e queda no meio de um salvamento: nada se perde", async ({ browser, mestre }) => {
  const contexto = await browser.newContext({ viewport: { width: 360, height: 640 } });
  const page = await abrirLink(contexto, []);
  await entrarNaMesa(page, "Caio", "1111");
  const rede = await contexto.newCDPSession(page);
  await rede.send("Network.enable");
  // Um 3G ruim.
  await rede.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: 600,
    downloadThroughput: 60_000,
    uploadThroughput: 30_000,
  });
  await page.getByRole("button", { name: "Criar do zero" }).click();
  await page.getByRole("button", { name: /^Guerreiro/ }).click();
  await proximo(page, "Espécie");
  await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo");

  // A conexão cai com o salvamento a caminho.
  await page.route(/\/api\/personagens\/per-[0-9a-f]+$/, (rota) => rota.abort("connectionreset"));
  await page.getByRole("button", { name: /^Anão/ }).click();
  await expect(page.getByTestId("gravacao")).toContainText("Sem conexão: guardado neste aparelho");
  // Fecha e abre de novo, ainda sem conseguir salvar: a escolha continua no aparelho.
  await page.reload();
  await expect(page.getByRole("button", { name: /^Anão/ })).toHaveAttribute("aria-pressed", "true");
  await page.unroute(/\/api\/personagens\/per-[0-9a-f]+$/);
  await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo", { timeout: 30_000 });
  await expect
    .poll(async () => (await mestre.ficha("Caio")).escolhas)
    .toMatchObject({ classeId: "guerreiro", especieId: "anao" });
  await contexto.close();
});

test("o painel mostra o link e o encerra na hora", async ({ browser, mestre }) => {
  // Na mesa, pelo Wi-Fi: um com a ficha pronta e outro ainda no rascunho.
  const emCasa = await browser.newContext();
  const celular = await emCasa.newPage();
  await comPronto(celular, mestre, "Gil", "rhaskar");
  const token = await entrar(celular, mestre, "Hugo");
  const rascunho = await celular.request.post(`${API}/api/personagens`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { prontoId: "iris" },
  });
  expect(rascunho.status()).toBe(201);
  await emCasa.close();

  const fora = await browser.newContext({ viewport: { width: 360, height: 640 } });
  const deFora = await abrirLink(fora, []);
  await entrarNaMesa(deFora, "Fabi", "4444");
  await expect(deFora.getByRole("button", { name: "Criar do zero" })).toBeVisible();

  const notebook = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const painel = await notebook.newPage();
  await painel.goto("/mestre");
  await painel.getByLabel("Senha do mestre").fill("senha-e2e");
  await painel.getByRole("button", { name: "Entrar" }).click();
  await painel
    .getByRole("navigation", { name: "Partes do painel" })
    .getByRole("button", { name: "Mesa e backup" })
    .click();
  const cartao = painel.getByTestId("fichas-de-casa");
  await expect(cartao).toContainText("Link externo ligado até");
  await expect(cartao).toContainText(ORIGEM);
  // Quem falta em destaque, e quem já terminou.
  const falta = cartao.getByTestId("falta-terminar");
  await expect(falta).toContainText("Falta terminar (2)");
  await expect(falta.getByRole("listitem")).toHaveText([
    /^Fabi: ainda sem ficha · entrou pelo link/,
    /^Hugo: ficha em rascunho.* · não entrou pelo link$/,
  ]);
  const prontos = cartao.getByTestId("ficha-pronta");
  await expect(prontos.getByRole("listitem")).toHaveText([/^Gil \(.+\) · não entrou pelo link$/]);
  // Os jogadores dos testes anteriores foram removidos: não aparecem mais.
  await expect(cartao).not.toContainText(/Ana|Bia|Caio/);
  await cartao.scrollIntoViewIfNeeded();
  await painel.screenshot({ path: `${CAPTURAS}/3-painel.png` });

  await cartao.getByRole("button", { name: "Encerrar o link agora" }).click();
  await expect(cartao).toContainText("Link externo desligado. Encerrado por você");
  // Quem estava por fora cai sozinho, sem tocar em nada.
  await expect(deFora.getByRole("heading", { level: 1 })).toHaveText("Convite necessário");
  await fora.close();
  await notebook.close();
  convidar();
});

test("a mesa começa: quem está de fora é avisado, o Wi-Fi segue", async ({ browser, mestre }) => {
  const fora = await browser.newContext({ viewport: { width: 360, height: 640 } });
  const deFora = await abrirLink(fora, []);
  await entrarNaMesa(deFora, "Duda", "2222");
  await expect(deFora.getByRole("button", { name: "Criar do zero" })).toBeVisible();
  const wifi = await browser.newContext();
  const noWifi = await wifi.newPage();
  await noWifi.goto(`/entrar?codigo=${codigo}`);
  await entrarNaMesa(noWifi, "Edu", "3333");
  await expect(noWifi.getByRole("button", { name: "Criar do zero" })).toBeVisible();

  await mestre.acao("sessao.iniciar", {});
  await expect(deFora.getByRole("heading", { level: 1 })).toHaveText("A mesa começou: use o Wi-Fi");
  await deFora.screenshot({ path: `${CAPTURAS}/4-mesa-comecou.png` });
  await expect(noWifi.getByRole("button", { name: "Criar do zero" })).toBeVisible();
  await expect(noWifi.getByTestId("sem-conexao")).toBeHidden();
  // O link aberto de novo diz a mesma coisa.
  await deFora.goto(link);
  await expect(deFora.getByRole("status")).toContainText("A mesa começou");
  await fora.close();
  await wifi.close();
});

function primeiraPista(): string {
  const aventura = JSON.parse(
    readFileSync(join(RAIZ, "content", "adventure", "aventura.json"), "utf-8"),
  ) as { salas: { mestre: { pistas: { id: string }[] } }[] };
  return aventura.salas.flatMap((s) => s.mestre.pistas)[0].id;
}
