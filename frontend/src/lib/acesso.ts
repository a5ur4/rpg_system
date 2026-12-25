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

/** Os tokens do mestre e do telão, guardados à parte: podem estar no mesmo navegador. */
export type Posto = "mestre" | "telao";

export function lerToken(posto: Posto): string | null {
  return window.localStorage.getItem(`cripta.${posto}`);
}

export function guardarToken(posto: Posto, token: string | null): void {
  if (token) window.localStorage.setItem(`cripta.${posto}`, token);
  else window.localStorage.removeItem(`cripta.${posto}`);
}
