import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { FilaDeGravacao, NOVA_TENTATIVA_MS, type Gravacao } from "./fila";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

function fila(enviar: (valor: string) => Promise<unknown>) {
  const estados: Gravacao[] = [];
  const emDia = vi.fn();
  return { estados, emDia, f: new FilaDeGravacao(enviar, (e) => estados.push(e), emDia) };
}

test("várias mudanças seguidas viram uma gravação, a mais nova", async () => {
  const enviar = vi.fn(async () => {});
  const { f, emDia } = fila(enviar);
  f.agendar("a", 300);
  f.agendar("b", 300);
  await vi.advanceTimersByTimeAsync(300);
  expect(enviar.mock.calls).toEqual([["b"]]);
  expect(emDia).toHaveBeenCalledOnce();
});

test("sem rede, guarda e tenta de novo sozinha", async () => {
  const enviar = vi
    .fn()
    .mockRejectedValueOnce({ status: 0, message: "sem rede" })
    .mockResolvedValue(null);
  const { f, estados, emDia } = fila(enviar);
  f.agendar("a", 0);
  await vi.advanceTimersByTimeAsync(0);
  expect(estados.at(-1)).toBe("sem-conexao");
  expect(emDia).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(NOVA_TENTATIVA_MS);
  expect(enviar.mock.calls).toEqual([["a"], ["a"]]);
  expect(estados.at(-1)).toBe("salvo");
});

test("recusada pelo servidor, não insiste", async () => {
  const enviar = vi.fn().mockRejectedValue({ status: 422, message: "não pode" });
  const { f, estados } = fila(enviar);
  f.agendar("a", 0);
  await vi.advanceTimersByTimeAsync(60_000);
  expect(enviar).toHaveBeenCalledOnce();
  expect(estados.at(-1)).toBe("erro");
});
