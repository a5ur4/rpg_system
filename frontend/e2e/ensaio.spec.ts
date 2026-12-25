/**
 * A sessão inteira, de ponta a ponta: mestre no notebook, telão na TV e 4 jogadores no
 * celular, cada um no seu navegador. Duas fichas do zero e duas prontas, as cinco etapas,
 * imagem, dado físico e virtual, o combate com o cavaleiro, um personagem a 0 PV, um celular
 * que dorme, o servidor que reinicia e o encerramento. Capturas em `test-results/capturas/`.
 *
 * Nenhum erro no console, na página ou nas respostas, fora as falhas de rede dos dois momentos
 * em que o teste derruba a conexão de propósito.
 */
import { join } from "node:path";
import type { Browser, BrowserContext, Page } from "@playwright/test";
import { expect, reiniciarServidor, semRolagemLateral, test } from "./apoio";
import { arquivo } from "./imagens";

const CAPTURAS = "test-results/capturas";
/** O que o navegador anota quando a rede ou o servidor somem. */
const DE_REDE = /WebSocket|ERR_CONNECTION|ERR_INTERNET_DISCONNECTED|ERR_EMPTY_RESPONSE|Failed to fetch/;

interface Aparelho {
  page: Page;
  contexto: BrowserContext;
  recebido: string[];
  erros: string[];
  /** Ligado só enquanto o teste derruba a rede: falhas de conexão são esperadas. */
  semRede: boolean;
}

async function aparelho(
  browser: Browser,
  baseURL: string,
  nome: string,
  largura: number,
  altura: number,
): Promise<Aparelho> {
  const celular = largura < 500;
  const contexto = await browser.newContext({
    baseURL,
    viewport: { width: largura, height: altura },
    isMobile: celular,
    hasTouch: celular,
    locale: "pt-BR",
  });
  const page = await contexto.newPage();
  const tela: Aparelho = { page, contexto, recebido: [], erros: [], semRede: false };
  const anotar = (erro: string) => {
    if (!(tela.semRede && DE_REDE.test(erro))) tela.erros.push(`${nome}: ${erro}`);
  };
  page.on("websocket", (ws) => {
    // Só o da API: o Next em desenvolvimento abre o dele.
    if (!ws.url().endsWith("/ws")) return;
    ws.on("framereceived", ({ payload }) => tela.recebido.push(String(payload)));
  });
  // O jogo é todo local: nada pode sair para a internet.
  const local = new URL(baseURL).hostname;
  page.on("request", (r) => {
    const { hostname } = new URL(r.url());
    if (hostname && hostname !== local) anotar(`pedido para fora: ${r.url()}`);
  });
  page.on("pageerror", (e) => anotar(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") anotar(`${m.text()} ${m.location().url}`);
  });
  page.on("response", (r) => {
    if (r.status() >= 400) anotar(`HTTP ${r.status()} ${r.request().method()} ${r.url()}`);
  });
  return tela;
}

async function capturar(tela: Aparelho, nome: string) {
  // Espera a transição e as imagens.
  await tela.page.waitForTimeout(900);
  await tela.page.screenshot({ path: join(CAPTURAS, `ensaio-${nome}.png`) });
}

const aba = (page: Page, nome: string | RegExp) =>
  page.getByRole("navigation", { name: "Partes do painel" }).getByRole("button", { name: nome }).click();

const parteDaFicha = (page: Page, nome: string) =>
  page.getByRole("navigation", { name: "Partes do app" }).getByRole("button", { name: nome }).click();

async function entrarNaMesa(tela: Aparelho, codigo: string, nome: string) {
  await tela.page.goto(`/entrar?codigo=${codigo}`);
  await tela.page.getByLabel("Seu nome").fill(nome);
  await tela.page.getByLabel("PIN (4 números)").fill("1234");
  await tela.page.getByRole("button", { name: "Entrar na mesa" }).click();
  await expect(tela.page).toHaveURL(/\/jogador$/);
}

async function confirmarFicha(page: Page, botao: string) {
  await page.getByRole("button", { name: botao }).click();
  await page.getByRole("button", { name: "Terminar", exact: true }).click();
  await expect(page.getByTestId("pv")).toBeVisible();
}

async function proximo(page: Page, titulo: string) {
  await page.getByRole("button", { name: "Próximo →" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(titulo);
}

async function sugestao(page: Page) {
  const botao = page.getByRole("button", { name: "★ Usar a sugestão" });
  await expect(botao).toBeEnabled();
  await botao.click();
}

async function doZero(page: Page, classe: string, nome: string, retrato: boolean) {
  await page.getByRole("button", { name: "Criar do zero" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Classe");
  await page.getByRole("button", { name: new RegExp(`^${classe}`) }).click();
  if (await page.getByRole("button", { name: "★ Usar a sugestão" }).count()) await sugestao(page);
  for (const titulo of ["Espécie", "Antecedente", "Atributos", "Perícias", "Equipamento"]) {
    await proximo(page, titulo);
    await sugestao(page);
    await expect(page.getByLabel("Ir para o passo").locator("option:checked")).toContainText("✓");
  }
  await page.getByRole("button", { name: "Próximo →" }).click();
  if ((await page.getByRole("heading", { level: 1 }).textContent()) === "Magias") {
    await sugestao(page);
    await proximo(page, "Nome e retrato");
  }
  await page.getByLabel("Nome do personagem").fill(nome);
  if (retrato) {
    await page.locator("input[type=file]").setInputFiles(arquivo("eu.png", 600, 800, [60, 90, 70]));
    await expect(page.getByRole("img", { name: /retrato/i }).first()).toBeVisible();
  }
  await proximo(page, "Revisão");
  await expect(page.getByText("✓ Tudo certo. Pode terminar.")).toBeVisible();
  await confirmarFicha(page, "Terminar a ficha");
}

/** Devolve o nome completo do herói. */
async function pronto(page: Page, heroi: string): Promise<string> {
  await page.getByRole("button", { name: "Escolher um herói pronto" }).click();
  await page.getByRole("button", { name: `Ver ${heroi}` }).click();
  await page.getByRole("button", { name: `Escolher ${heroi}` }).click();
  const campo = page.getByLabel("Nome do personagem");
  await expect(campo).toHaveValue(new RegExp(`^${heroi}`));
  const nome = await campo.inputValue();
  await confirmarFicha(page, "Começar a jogar");
  return nome;
}

/** A janela de rolagem aberta: digita o dado de verdade ou usa o virtual. */
async function rolar(page: Page, dado: number | "virtual") {
  // A janela de rolagem pode abrir por cima de outra (a da magia).
  const janelas = page.getByRole("dialog");
  await expect(janelas.last()).toContainText("Role");
  const abertas = await janelas.count();
  const folha = janelas.last();
  if (dado === "virtual") {
    await folha.getByRole("button", { name: /Rolar dado virtual/ }).click();
    await expect(folha).toContainText("Dado virtual:");
  } else {
    await folha.getByLabel("O que saiu no dado").fill(String(dado));
    await folha.getByRole("button", { name: "Registrar na mesa" }).click();
    await expect(folha).toContainText(/Registrad[oa]|registrada/);
  }
  await folha.getByRole("button", { name: "Pronto" }).click();
  await expect(janelas).toHaveCount(abertas - 1);
}

async function iniciativas(jogadores: Aparelho[]) {
  for (const [i, j] of jogadores.entries()) {
    await parteDaFicha(j.page, "Agora");
    await j.page.getByRole("button", { name: /^Rolar iniciativa \(/ }).click();
    await rolar(j.page, 18 - i * 3);
  }
}

/** Marca os alvos pelo nome e aplica dano ou cura, como o mestre faz. */
async function aplicar(p: Page, alvos: string[], botao: "− Dano" | "+ Cura", quanto: number) {
  for (const nome of alvos) await p.getByLabel(`Alvo: ${nome}`, { exact: true }).check();
  await p.getByLabel("Quantos PV", { exact: true }).fill(String(quanto));
  await p.getByRole("button", { name: botao }).click();
  await expect(p.getByLabel(`Alvo: ${alvos[0]}`, { exact: true })).not.toBeChecked();
}

async function encerrarCombate(p: Page) {
  await p.getByRole("button", { name: "Encerrar combate" }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Encerrar" }).click();
  await expect(p.getByRole("heading", { name: "Outro combate" })).toBeVisible();
}

/** Nada do que é só do mestre pode ter chegado a este aparelho. */
function semSegredos(tela: Aparelho, quem: string) {
  const tudo = tela.recebido.join("\n");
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
}

// Um toque que não acha o botão falha logo, dizendo qual.
test.use({ actionTimeout: 20_000 });

test.beforeEach(async ({ mestre }) => {
  await mestre.limpar();
  await mestre.apagarImagens();
  await mestre.zerar();
});

test.afterEach(async ({ mestre }) => {
  await mestre.apagarImagens();
  await mestre.zerar();
});

test("ensaio: a sessão inteira com mestre, telão e 4 jogadores", async ({
  browser,
  baseURL,
  mestre,
}) => {
  test.setTimeout(600_000);

  // --- Antes do jogo: painel, telão e imagens ------------------------------------------
  const m = await aparelho(browser, baseURL!, "mestre", 1366, 768);
  const p = m.page;
  await p.goto("/mestre");
  await p.getByLabel("Senha do mestre").fill("senha-e2e");
  await p.getByRole("button", { name: "Entrar" }).click();
  await expect(p.getByTestId("situacao")).toHaveText("Preparação");

  await aba(p, "Mesa e backup");
  await p.getByRole("button", { name: "Gerar link do telão" }).click();
  const link = new URL(await p.getByTestId("link-telao").innerText());
  const tv = await aparelho(browser, baseURL!, "telão", 1920, 1080);
  await tv.page.goto(`/telao${link.search}`);
  const cena = tv.page.getByTestId("cena");
  await expect(cena).toHaveAttribute("data-modo", "espera");
  await expect(tv.page.getByRole("img", { name: "QR code para entrar pelo celular" })).toBeVisible();
  const codigo = (await tv.page.getByTestId("codigo").innerText()).trim();

  await aba(p, "Imagens");
  await p
    .getByLabel("Arquivos de imagem")
    .setInputFiles([
      arquivo("cenario-salao-de-entrada.png", 1600, 900, [50, 60, 90]),
      arquivo("monstro-cavaleiro.png", 800, 1200, [70, 40, 40]),
    ]);
  await p.getByRole("button", { name: "Enviar 2 imagem(ns)" }).click();
  await expect(p.getByRole("heading", { name: "Biblioteca (2)" })).toBeVisible();

  // --- Os quatro jogadores entram pelo código do telão e montam as fichas --------------
  const jogadores = await Promise.all(
    ["Ana", "Bruno", "Caio", "Duda"].map((nome, i) =>
      aparelho(browser, baseURL!, nome, i % 2 ? 390 : 360, i % 2 ? 844 : 640),
    ),
  );
  const [ana, bruno, caio, duda] = jogadores;
  await Promise.all(
    ["Ana", "Bruno", "Caio", "Duda"].map((nome, i) => entrarNaMesa(jogadores[i], codigo, nome)),
  );
  const [, , guerreiro, maga] = await Promise.all([
    doZero(ana.page, "Clérigo", "Celina", true),
    doZero(bruno.page, "Ladino", "Vex", false),
    pronto(caio.page, "Rhaskar"),
    pronto(duda.page, "Íris"),
  ]);
  const herois = ["Celina", "Vex", guerreiro!, maga!];
  await capturar(ana, "celular-ficha");
  for (const j of jogadores) await semRolagemLateral(j.page, "a ficha");

  // --- Abertura ------------------------------------------------------------------------
  await aba(p, "Condução");
  await p.getByRole("button", { name: /^▶ Começar a sessão/ }).click();
  await expect(p.getByTestId("situacao")).toHaveText("Em andamento");
  await p.getByRole("button", { name: /^1\. / }).click();
  await expect(p.getByTestId("texto-leitura")).not.toBeEmpty();
  await p.getByRole("button", { name: "Mostrar o cenário no telão" }).click();
  await expect(cena).toHaveAttribute("data-modo", "cenario");
  await expect(tv.page.getByRole("heading", { name: "A porta da cripta" })).toBeVisible();

  // --- Etapa 1: o salão dos goblins, com a imagem enviada no telão ---------------------
  await p.getByRole("button", { name: /^2\. / }).click();
  await p.getByRole("button", { name: "Mostrar o cenário no telão" }).click();
  const fundo = cena.locator("img").first();
  await expect.poll(() => fundo.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBe(1600);
  await capturar(tv, "telao-cenario");
  // Trocar o arquivo de uma imagem que está na TV troca o que se vê, na hora.
  await aba(p, "Imagens");
  await p
    .getByLabel(/^Trocar o arquivo de .*sal[aã]o/i)
    .setInputFiles(arquivo("cenario-novo.png", 1280, 720, [40, 80, 70]));
  await expect.poll(() => fundo.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBe(1280);
  await aba(p, "Condução");
  await p.getByRole("button", { name: "Iniciar combate: Os goblins assustados" }).click();
  await expect(cena).toHaveAttribute("data-modo", "combate");
  await aba(p, /Combate/);
  await iniciativas(jogadores);
  await expect(p.getByText("Falta a iniciativa de")).toHaveCount(0);
  await p.getByRole("button", { name: "Começar os turnos ▶" }).click();
  await expect(tv.page.getByTestId("vez")).toBeVisible();
  // Dado físico num ataque.
  await parteDaFicha(caio.page, "Agora");
  await caio.page.getByRole("button", { name: "Atacar com Espada grande" }).click();
  await expect(caio.page.getByRole("dialog")).toContainText("some +5");
  await rolar(caio.page, 12);
  await p.getByRole("button", { name: "Próximo turno ▶" }).click();
  await capturar(tv, "telao-goblins");
  await capturar(m, "painel-goblins");
  await encerrarCombate(p);
  await expect(cena).toHaveAttribute("data-modo", "cenario");

  // --- Etapa 2: a capela (uma pista vai para os celulares) -----------------------------
  await aba(p, "Condução");
  await p.getByRole("button", { name: /^3\. / }).click();
  const pista = p.getByTestId("aba-conducao").locator("li").filter({ hasText: "Como obter:" }).first();
  await pista.getByRole("button", { name: /^Mostrar nos celulares/ }).click();
  for (const j of jogadores) {
    await expect(j.page.getByRole("dialog")).toContainText("Pista");
    await j.page.getByRole("button", { name: "Entendi" }).click();
  }

  // --- Etapa 3: o ossuário, com o dado virtual liberado e o celular que dorme ----------
  await p.getByRole("button", { name: /^4\. / }).click();
  await aba(p, "Grupo");
  await p.getByRole("button", { name: "🎲 Dados virtuais para todos: desligados" }).click();
  await expect(p.getByRole("button", { name: "🎲 Dados virtuais para todos: ligados" })).toBeVisible();
  await parteDaFicha(duda.page, "Agora");
  await duda.page.getByRole("button", { name: /Raio de Fogo/ }).click();
  await duda.page.getByRole("button", { name: /^Rolar ataque \(/ }).click();
  await rolar(duda.page, "virtual");
  await duda.page.getByRole("button", { name: "Fechar" }).click();
  await p.getByRole("button", { name: "🎲 Dados virtuais para todos: ligados" }).click();

  // A tela apaga: o celular fica sem rede mais tempo do que a conexão aguenta calada.
  const antes = await bruno.page.getByTestId("pv").innerText();
  bruno.semRede = true;
  await bruno.contexto.setOffline(true);
  await expect(bruno.page.getByTestId("sem-conexao")).toBeVisible();
  const vex = await mestre.ficha("Bruno");
  await mestre.acao("personagem.dano", {
    personagemId: vex.id,
    valor: 3,
    critico: false,
    reduzMaximo: false,
  });
  await bruno.page.waitForTimeout(30_000);
  await expect(bruno.page.getByTestId("pv")).toHaveText(antes);
  await bruno.contexto.setOffline(false);
  await expect(bruno.page.getByTestId("sem-conexao")).toBeHidden({ timeout: 30_000 });
  const maximo = vex.derivados.pvMaximo;
  await expect(bruno.page.getByTestId("pv")).toHaveText(`${maximo - 3}/${maximo}`);
  bruno.semRede = false;

  // --- Etapa 4: o cavaleiro erguido ----------------------------------------------------
  await aba(p, "Condução");
  await p.getByRole("button", { name: /^6\. / }).click();
  await p.getByRole("button", { name: "Iniciar combate: O cavaleiro erguido" }).click();
  await expect(cena).toHaveAttribute("data-modo", "combate");
  await aba(p, /Combate/);
  await iniciativas(jogadores);
  await p.getByRole("button", { name: "Começar os turnos ▶" }).click();
  await expect(tv.page.getByTestId("vez")).toBeVisible();

  const ordem = p.getByRole("list", { name: "Ordem de iniciativa" });
  const chefe = ordem
    .locator(":scope > li")
    .filter({ has: p.getByRole("button", { name: /Ver o bloco de/ }) });
  const nomeDoChefe = (await chefe.getAttribute("data-testid"))!.replace("combatente-", "");
  await chefe.getByRole("button", { name: /Ver o bloco de/ }).click();
  // A imagem do cavaleiro aparece para a mesa toda.
  await p.getByRole("button", { name: `Mostrar nos celulares: ${nomeDoChefe}` }).click();
  for (const j of jogadores) {
    const figura = j.page.getByRole("dialog").getByRole("img");
    await expect.poll(() => figura.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  }
  await capturar(ana, "celular-imagem");
  for (const j of jogadores) await j.page.getByRole("button", { name: "Entendi" }).click();

  await aplicar(p, [nomeDoChefe], "− Dano", 12);
  const doChefe = tv.page.getByRole("listitem").filter({ hasText: nomeDoChefe });
  await expect(doChefe).not.toContainText("PV");

  // Um herói cai a 0 PV, o celular mostra a salvaguarda, e a cura o levanta.
  const rhaskar = await mestre.ficha("Caio");
  await aplicar(p, [guerreiro!], "− Dano", rhaskar.derivados.pvMaximo);
  await parteDaFicha(caio.page, "Agora");
  await expect(caio.page.getByTestId("pv")).toHaveText(`0/${rhaskar.derivados.pvMaximo}`);
  await caio.page.getByRole("button", { name: "Fazer a salvaguarda contra a morte" }).click();
  await rolar(caio.page, 14);
  await expect(caio.page.getByText("Sucessos: ●○○ 1 de 3")).toBeVisible();
  await capturar(caio, "celular-zero-pv");
  await capturar(tv, "telao-chefe");
  await capturar(m, "painel-chefe");
  await aplicar(p, [guerreiro!], "+ Cura", 8);
  await expect(caio.page.getByTestId("pv")).toHaveText(`8/${rhaskar.derivados.pvMaximo}`);

  // O servidor reinicia no meio da luta: tudo volta sozinho, sem perder nada.
  const rodada = await p.getByTestId("rodada").innerText();
  const pvDoChefe = await chefe.getByTestId("pv").innerText();
  const todos = [m, tv, ...jogadores];
  for (const t of todos) t.semRede = true;
  await reiniciarServidor(async () => {
    for (const j of jogadores) await expect(j.page.getByTestId("sem-conexao")).toBeVisible();
  });
  for (const j of jogadores) {
    await expect(j.page.getByTestId("sem-conexao")).toBeHidden({ timeout: 40_000 });
  }
  await expect(p.getByTestId("sem-conexao")).toBeHidden({ timeout: 40_000 });
  await expect(tv.page.getByTestId("sem-conexao")).toBeHidden({ timeout: 40_000 });
  for (const t of todos) t.semRede = false;
  await expect(p.getByTestId("rodada")).toHaveText(rodada);
  await expect(chefe.getByTestId("pv")).toHaveText(pvDoChefe);
  await expect(caio.page.getByTestId("pv")).toHaveText(`8/${rhaskar.derivados.pvMaximo}`);
  await p.getByRole("button", { name: "Próximo turno ▶" }).click();
  await expect(tv.page.getByTestId("vez")).toBeVisible();

  // O cavaleiro vacila e cai.
  await chefe.getByRole("button", { name: "↓ Enfraquecer: Cavaleiro erguido" }).click();
  await expect(chefe.getByTestId("pv")).toContainText("/45");
  await aplicar(p, [nomeDoChefe], "− Dano", 999);
  await expect(doChefe).toContainText("Derrotado");
  await encerrarCombate(p);
  await expect(cena).toHaveAttribute("data-modo", "cenario");

  // --- Etapa 5: amanhecer em Pedravau, e fim -------------------------------------------
  await aba(p, "Condução");
  await p.getByRole("button", { name: /^7\. / }).click();
  await p.getByRole("button", { name: "Mostrar o cenário no telão" }).click();
  await expect(tv.page.getByRole("heading", { name: "Amanhecer em Pedravau" })).toBeVisible();
  await capturar(tv, "telao-final");
  await p.getByRole("button", { name: "⏹ Encerrar" }).click();
  await p.getByRole("dialog").getByRole("button", { name: "Encerrar" }).click();
  await expect(p.getByTestId("situacao")).toHaveText("Encerrada");
  await parteDaFicha(ana.page, "Mesa");
  await expect(ana.page.getByText("Sessão encerrada.")).toBeVisible();
  await capturar(ana, "celular-fim");
  await capturar(m, "painel-fim");

  // As quatro fichas continuam inteiras, com o que aconteceu no jogo.
  const fichas = await mestre.fichas();
  expect(fichas.map((f) => f.escolhas.nome).sort()).toEqual([...herois].sort());
  expect(fichas.every((f) => f.finalizado)).toBe(true);

  for (const t of [tv, ...jogadores]) semSegredos(t, "uma tela que não é a do mestre");
  for (const t of todos) expect(t.erros).toEqual([]);
  for (const t of todos) await t.contexto.close();
});
