import type { Acesso } from "@/lib/api/tipos";

const CHAVE = "cripta.jogador";

export type Entrada = Pick<Acesso, "token" | "nome" | "jogadorId">;

export function lerEntrada(): Entrada | null {
  try {
    const bruto = JSON.parse(window.localStorage.getItem(CHAVE) ?? "null") as Entrada | null;
    return bruto?.token ? bruto : null;
  } catch {
    return null;
  }
}

export function guardarEntrada({ token, nome, jogadorId }: Entrada): void {
  window.localStorage.setItem(CHAVE, JSON.stringify({ token, nome, jogadorId }));
}

export function esquecerEntrada(): void {
  window.localStorage.removeItem(CHAVE);
}
