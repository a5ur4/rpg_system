// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { falsaApi, FalsoSocket } from "@/teste/falsos";
import Mestre from "./mestre/page";
import Telao from "./telao/page";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

beforeEach(() => {
  FalsoSocket.criados = [];
  vi.stubGlobal("WebSocket", FalsoSocket);
  falsaApi(() => ({}));
});
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

/** A sessão venceu: o servidor fecha o WebSocket com 4401. */
async function vencer() {
  await waitFor(() => expect(FalsoSocket.criados).toHaveLength(1));
  const [socket] = FalsoSocket.criados;
  act(() => {
    socket.abrir();
    socket.cair(4401);
  });
}

test("o painel do mestre volta a pedir a senha", async () => {
  localStorage.setItem("cripta.mestre", "segredo");
  render(<Mestre />);
  await vencer();
  expect(screen.getByLabelText("Senha do mestre")).toBeTruthy();
  expect(localStorage.getItem("cripta.mestre")).toBeNull();
});

test("o telão explica como entrar de novo", async () => {
  localStorage.setItem("cripta.telao", "segredo");
  render(<Telao />);
  await vencer();
  expect(screen.getByText(/Abra o link do telão de novo/)).toBeTruthy();
  expect(localStorage.getItem("cripta.telao")).toBeNull();
});
