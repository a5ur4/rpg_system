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

  test("ação em andamento quando cai é recusada, e sem conexão nada sai", async () => {
    const { conexao } = ligar();
    entrar();
    const acao = expect(conexao.enviar("personagem.cura", {})).rejects.toThrow(
      "A conexão caiu",
    );
    conexao.semRede();
    await acao;
    await expect(conexao.enviar("personagem.cura", {})).rejects.toThrow("nada foi enviado");
  });
});
