import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { FalsoSocket } from "@/teste/falsos";
import { Conexao, ESPERAS_MS, PING_MS, PROVA_MS, type Situacao } from "./conexao";

beforeEach(() => {
  vi.useFakeTimers();
  FalsoSocket.criados = [];
});
afterEach(() => vi.useRealTimers());

function ligar() {
  const situacoes: Situacao[] = [];
  const perdeu = vi.fn();
  const conexao = new Conexao({
    url: "ws://mesa/ws",
    token: "t",
    aoReceber: () => {},
    aoMudarSituacao: (s) => situacoes.push(s),
    aoPerderAcesso: perdeu,
    criarSocket: (url) => new FalsoSocket(url) as unknown as WebSocket,
  });
  conexao.iniciar();
  return { conexao, situacoes, perdeu };
}

const ultimo = () => FalsoSocket.criados.at(-1)!;

function entrar(): FalsoSocket {
  const socket = ultimo();
  socket.abrir();
  socket.mandar("sessao.estado", {});
  return socket;
}

describe("reconexão", () => {
  test.each([1000, 1001, 1006, 1011, 1012, 1013])("reconecta no fechamento %i", (codigo) => {
    const { situacoes, perdeu } = ligar();
    entrar().cair(codigo);
    expect(situacoes).toEqual(["conectado", "reconectando"]);
    vi.advanceTimersByTime(ESPERAS_MS[0]);
    expect(FalsoSocket.criados).toHaveLength(2);
    entrar();
    expect(situacoes.at(-1)).toBe("conectado");
    expect(perdeu).not.toHaveBeenCalled();
  });

  test("a espera cresce até o teto e nunca desiste", () => {
    ligar();
    entrar().cair(1012);
    const esperas = [...ESPERAS_MS, ESPERAS_MS.at(-1)!, ESPERAS_MS.at(-1)!];
    for (const [i, espera] of esperas.entries()) {
      vi.advanceTimersByTime(espera - 1);
      expect(FalsoSocket.criados).toHaveLength(i + 1);
      vi.advanceTimersByTime(1);
      expect(FalsoSocket.criados).toHaveLength(i + 2);
      ultimo().cair(1006);
    }
  });

  test("4401 encerra", () => {
    const { situacoes, perdeu } = ligar();
    entrar().cair(4401);
    expect(perdeu).toHaveBeenCalledOnce();
    expect(situacoes.at(-1)).toBe("encerrado");
    vi.advanceTimersByTime(60_000);
    expect(FalsoSocket.criados).toHaveLength(1);
  });

  test("o celular acordou com um socket morto: a falta de resposta derruba", () => {
    const { conexao, situacoes } = ligar();
    const socket = entrar();
    conexao.conferir();
    expect(socket.enviados.at(-1)?.tipo).toBe("sistema.ping");
    vi.advanceTimersByTime(PROVA_MS);
    expect(situacoes.at(-1)).toBe("reconectando");
  });

  test("com resposta aos pings a conexão segue", () => {
    const { situacoes } = ligar();
    const socket = entrar();
    for (let i = 0; i < 5; i++) {
      vi.advanceTimersByTime(PING_MS);
      socket.mandar("sistema.pong", {});
    }
    expect(situacoes).toEqual(["conectado"]);
  });

  test("sem conexão nada sai", async () => {
    const { conexao } = ligar();
    entrar();
    conexao.semRede();
    await expect(conexao.enviar("personagem.cura", {})).rejects.toThrow("nada foi enviado");
  });
});

describe("ação cuja resposta se perdeu", () => {
  /** Manda uma ação, derruba a conexão e volta: devolve o que o app perguntou. */
  function cairNoMeio() {
    const { conexao } = ligar();
    const antes = ultimo();
    antes.abrir();
    antes.mandar("sistema.conectado", { instancia: "s1" });
    antes.mandar("sessao.estado", {});
    const acao = conexao.enviar("personagem.cura", {});
    const { ref } = antes.enviados.at(-1) as unknown as { ref: string };
    antes.cair(1006);
    vi.advanceTimersByTime(ESPERAS_MS[0]);
    const depois = entrar();
    return { acao, ref, depois, conexao };
  }

  test("pergunta ao servidor e não repete a ação", () => {
    const { ref, depois } = cairNoMeio();
    expect(depois.enviados.filter((m) => m.tipo !== "sistema.autenticar")).toEqual([
      { tipo: "sistema.conferir", dados: { ref, instancia: "s1" } },
    ]);
  });

  test.each([
    [true, null, { aposQueda: true }],
    [false, null, "não entrou. Pode repetir"],
    [false, "Não há tantos.", "Não há tantos."],
    [null, null, "Confira se a mudança entrou"],
  ])("aplicada=%s %s", async (aplicada, mensagem, esperado) => {
    const { acao, ref, depois } = cairNoMeio();
    const conferida =
      typeof esperado === "string"
        ? expect(acao).rejects.toThrow(esperado)
        : expect(acao).resolves.toEqual(esperado);
    depois.mandar("acao.conferida", { ref, aplicada, mensagem });
    await conferida;
  });

  test("os ref não se repetem de uma página para outra", () => {
    const refs = [0, 1].map(() => {
      const { conexao } = ligar();
      const socket = entrar();
      void conexao.enviar("personagem.cura", {});
      return (socket.enviados.at(-1) as unknown as { ref: string }).ref;
    });
    expect(refs[0]).not.toBe(refs[1]);
  });

  test("sair encerra a espera", async () => {
    const { acao, conexao } = cairNoMeio();
    const recusada = expect(acao).rejects.toThrow("A conexão caiu");
    conexao.encerrar();
    await recusada;
  });
});
