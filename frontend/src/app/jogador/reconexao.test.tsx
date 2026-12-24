// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, inject, test, vi } from "vitest";
import { falsaApi, FalsoSocket } from "@/teste/falsos";
import Jogador from "./page";

const rota = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => rota }));

const dados = inject("dados");
const iris = dados.sessao.personagem!;
const comPv = (pvAtual: number) => ({
  ...dados.sessao,
  personagem: { ...iris, estado: { ...iris.estado!, pvAtual } },
});

beforeEach(() => {
  FalsoSocket.criados = [];
  rota.replace.mockClear();
  vi.stubGlobal("WebSocket", FalsoSocket);
  vi.stubGlobal("scrollTo", () => {});
  falsaApi(({ caminho }) => (caminho === "/api/regras" ? dados.regras : {}));
  localStorage.setItem(
    "cripta.jogador",
    JSON.stringify({ token: "segredo", nome: "Ana", jogadorId: "j1" }),
  );
});
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

async function conectar(numero: number, pvAtual: number) {
  await waitFor(() => expect(FalsoSocket.criados).toHaveLength(numero), { timeout: 3000 });
  const socket = FalsoSocket.criados[numero - 1];
  act(() => {
    socket.abrir();
    socket.mandar("sessao.estado", comPv(pvAtual));
  });
  expect(socket.enviados[0]).toEqual({ tipo: "sistema.autenticar", dados: { token: "segredo" } });
  return socket;
}

test("caiu a conexão: avisa, volta sozinho e troca o estado", async () => {
  render(<Jogador />);
  const primeiro = await conectar(1, 14);
  expect((await screen.findByTestId("pv")).textContent).toBe("14/14");
  expect(screen.queryByTestId("sem-conexao")).toBeNull();

  // O servidor reiniciou.
  act(() => primeiro.cair(1012));
  expect(screen.getByTestId("sem-conexao")).toBeTruthy();
  expect(screen.getByTestId("pv").textContent).toBe("14/14");

  await conectar(2, 9);
  expect(screen.queryByTestId("sem-conexao")).toBeNull();
  expect(screen.getByTestId("pv").textContent).toBe("9/14");
});

test("acesso que não vale mais volta para a entrada, sem insistir", async () => {
  render(<Jogador />);
  const socket = await conectar(1, 14);
  act(() => socket.cair(4401));
  expect(rota.replace).toHaveBeenCalledWith("/entrar?motivo=saiu");
  expect(localStorage.getItem("cripta.jogador")).toBeNull();
  await new Promise((resolver) => setTimeout(resolver, 700));
  expect(FalsoSocket.criados).toHaveLength(1);
});
