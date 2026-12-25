import { spawn } from "node:child_process";
import { expect, test as base, type Page } from "@playwright/test";

const PORTA_API = process.env.E2E_PORTA_API || "8717";
export const API = `http://127.0.0.1:${PORTA_API}`;
// A mesma conta do `api.mjs`: a porta de controle é a seguinte à da API.
export const CONTROLE = `http://127.0.0.1:${
  process.env.E2E_PORTA_CONTROLE || Number(process.env.E2E_PORTA_API || "8717") + 1
}`;

async function json<T>(caminho: string, token?: string, corpo?: unknown, metodo?: string): Promise<T> {
  const resposta = await fetch(API + caminho, {
    method: metodo ?? (corpo === undefined ? "GET" : "POST"),
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
  if (!resposta.ok) throw new Error(`${caminho}: ${resposta.status} ${await resposta.text()}`);
  return (resposta.status === 204 ? null : await resposta.json()) as T;
}

class Mestre {
  private token = "";

  async entrar(): Promise<this> {
    this.token = (
      await json<{ token: string }>("/api/acesso/mestre", undefined, { senha: "senha-e2e" })
    ).token;
    return this;
  }

  async codigo(): Promise<string> {
    return (await json<{ codigo: string }>("/api/mestre/sala-de-jogo", this.token)).codigo;
  }

  /** Uma ação pelo mesmo WebSocket que a tela do mestre vai usar. */
  async acao(tipo: string, dados: unknown): Promise<void> {
    const socket = new WebSocket(`${API.replace("http", "ws")}/ws`);
    let enviada = false;
    // Fecha também quando é recusada: aberto, repetiria a ação a cada estado novo.
    await new Promise<void>((resolver, recusar) => {
      socket.onerror = () => recusar(new Error("sem WebSocket"));
      socket.onmessage = ({ data }) => {
        const mensagem = JSON.parse(String(data)) as {
          tipo: string;
          dados: { ref?: string; mensagem?: string };
        };
        if (mensagem.tipo === "sistema.conectado") {
          const autenticar = { tipo: "sistema.autenticar", dados: { token: this.token } };
          socket.send(JSON.stringify(autenticar));
        }
        if (mensagem.tipo === "sessao.estado" && !enviada) {
          enviada = true;
          socket.send(JSON.stringify({ tipo, dados, ref: "a" }));
        }
        if (mensagem.tipo === "sistema.erro") recusar(new Error(mensagem.dados.mensagem));
        if (mensagem.tipo === "acao.confirmada" && mensagem.dados.ref === "a") resolver();
      };
    }).finally(() => socket.close());
  }

  async fichas() {
    return json<
      {
        id: string;
        jogador: string | null;
        finalizado: boolean;
        escolhas: { nome: string; classeId: string };
        derivados: { pvMaximo: number; ca: number };
        estado: {
          pvAtual: number;
          espacosMagiaGastos: { circulo: number; gastos: number }[];
        } | null;
        caEmVigor: number;
        retratoImagemId: string | null;
      }[]
    >("/api/personagens", this.token);
  }

  async ficha(jogador: string) {
    const ficha = (await this.fichas()).find((f) => f.jogador === jogador);
    if (!ficha) throw new Error(`sem ficha de ${jogador}`);
    return ficha;
  }

  /** O id do personagem na ordem de iniciativa. */
  async combatente(personagemId: string): Promise<string> {
    const { iniciativa } = await json<{
      iniciativa: { id: string; referenciaId: string | null }[];
    }>("/api/sessao", this.token);
    const achado = iniciativa.find((c) => c.referenciaId === personagemId);
    if (!achado) throw new Error(`${personagemId} não está no combate`);
    return achado.id;
  }

  /** O endereço do telão neste teste (gerar um link novo derruba os anteriores). */
  async linkDoTelao(): Promise<string> {
    const { chave } = await json<{ chave: string }>("/api/mestre/telao-link", this.token, {});
    return `/telao?chave=${chave}`;
  }

  async retrato(personagemId: string, png: Buffer): Promise<void> {
    const formulario = new FormData();
    formulario.append("arquivo", new Blob([new Uint8Array(png)], { type: "image/png" }), "r.png");
    const resposta = await fetch(`${API}/api/personagens/${personagemId}/retrato`, {
      method: "POST",
      headers: { Authorization: `Bearer ${this.token}` },
      body: formulario,
    });
    if (!resposta.ok) throw new Error(`retrato: ${resposta.status} ${await resposta.text()}`);
  }

  /** As imagens ficam no banco dos testes: cada teste tira as suas. */
  async apagarImagens(): Promise<void> {
    const imagens = await json<{ id: string }[]>("/api/imagens", this.token);
    for (const i of imagens) {
      await json(`/api/imagens/${i.id}`, this.token, undefined, "DELETE");
    }
  }

  /** A mesa volta ao começo (fichas e imagens ficam). */
  async zerar(): Promise<void> {
    await json("/api/mestre/zerar", this.token, {});
  }

  /** A sala só tem 12 vagas: cada teste libera as suas. */
  async limpar(): Promise<void> {
    const jogadores = await json<{ id: string }[]>("/api/mestre/jogadores", this.token);
    for (const j of jogadores) {
      await json(`/api/mestre/jogadores/${j.id}?apagarFicha=true`, this.token, undefined, "DELETE");
    }
  }
}

export const test = base.extend<{ mestre: Mestre }>({
  mestre: async ({}, usar) => {
    const mestre = await new Mestre().entrar();
    await usar(mestre);
    await mestre.limpar();
  },
});

export { expect };

/** Entra pela API, no navegador do teste (o cookie das imagens vai junto). */
export async function entrar(page: Page, mestre: Mestre, nome: string): Promise<string> {
  const resposta = await page.request.post(`${API}/api/acesso/jogador`, {
    data: { codigo: await mestre.codigo(), nome, pin: "1234" },
  });
  const acesso = (await resposta.json()) as { token: string; nome: string; jogadorId: string };
  await page.addInitScript(
    (valor) => localStorage.setItem("cripta.jogador", valor),
    JSON.stringify(acesso),
  );
  return acesso.token;
}

/** Jogador com um herói pronto já finalizado, direto na ficha. */
export async function comPronto(page: Page, mestre: Mestre, nome: string, pronto: string) {
  const token = await entrar(page, mestre, nome);
  const { personagem } = await json<{ personagem: { id: string } }>("/api/personagens", token, {
    prontoId: pronto,
  });
  await json(`/api/personagens/${personagem.id}/finalizar`, token, {});
  await page.goto("/jogador");
  await expect(page.getByTestId("pv")).toBeVisible();
  return personagem.id;
}

export async function semRolagemLateral(page: Page, onde: string): Promise<void> {
  const sobra = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(sobra, `rolagem lateral em ${onde}`).toBeLessThanOrEqual(0);
}

/** Botões e campos visíveis com menos de 44px. */
export async function alvosPequenos(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [
      ...document.querySelectorAll<HTMLElement>(
        "button, select, textarea, a[href], input:not([type=checkbox]):not([type=file])",
      ),
    ]
      // O indicador de desenvolvimento do Next não é do app.
      .filter((el) => !el.closest("nextjs-portal"))
      .map((el) => ({ el, r: el.getBoundingClientRect() }))
      .filter(({ r }) => r.width > 0 && r.height > 0)
      .filter(({ r }) => r.height < 43.5 || r.width < 43.5)
      .map(
        ({ el, r }) =>
          `${el.tagName} "${(el.getAttribute("aria-label") ?? el.textContent ?? "").trim().slice(0, 40)}" ${Math.round(r.width)}x${Math.round(r.height)}`,
      ),
  );
}

/**
 * Reinicia o servidor de verdade, chamando `enquantoFora` com ele no chão. Na API dos testes,
 * pela porta de controle; num app já no ar (Docker), pelo comando de `E2E_REINICIAR`.
 */
export async function reiniciarServidor(enquantoFora: () => Promise<void>): Promise<void> {
  const comando = process.env.E2E_REINICIAR;
  if (comando === "nao") {
    base.info().annotations.push({ type: "sem-reinicio", description: "o servidor não foi reiniciado" });
    return;
  }
  if (!comando) {
    await fetch(`${CONTROLE}/parar`);
    await enquantoFora();
    await fetch(`${CONTROLE}/iniciar`);
    return;
  }
  const processo = spawn(comando, { shell: true, stdio: "inherit" });
  const fim = new Promise<number | null>((resolver) => processo.on("exit", resolver));
  await enquantoFora();
  expect(await fim, comando).toBe(0);
}
