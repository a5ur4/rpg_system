/** Imitações do servidor para os testes de componente. */
import { vi } from "vitest";

export type Pedido = { metodo: string; caminho: string; corpo: unknown };

/** Troca o `fetch`: `responder` devolve o corpo da resposta. Devolve os pedidos feitos. */
export function falsaApi(responder: (pedido: Pedido) => unknown): Pedido[] {
  const pedidos: Pedido[] = [];
  vi.stubGlobal("fetch", async (url: string, opcoes: RequestInit = {}) => {
    const pedido = {
      metodo: opcoes.method ?? "GET",
      caminho: new URL(url).pathname,
      corpo: typeof opcoes.body === "string" ? (JSON.parse(opcoes.body) as unknown) : null,
    };
    pedidos.push(pedido);
    return new Response(JSON.stringify(responder(pedido) ?? {}), { status: 200 });
  });
  return pedidos;
}

export class FalsoSocket {
  static criados: FalsoSocket[] = [];
  readyState = 0;
  enviados: { tipo: string; dados: Record<string, unknown> }[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((evento: { data: string }) => void) | null = null;
  onclose: ((evento: { code: number }) => void) | null = null;

  constructor(readonly url: string) {
    FalsoSocket.criados.push(this);
  }

  send(texto: string): void {
    this.enviados.push(JSON.parse(texto) as FalsoSocket["enviados"][number]);
  }

  close(): void {
    this.readyState = 3;
  }

  // O que o servidor faria:
  abrir(): void {
    this.readyState = 1;
    this.onopen?.();
  }

  mandar(tipo: string, dados: unknown): void {
    this.onmessage?.({ data: JSON.stringify({ tipo, dados, seq: 1 }) });
  }

  cair(code: number): void {
    this.readyState = 3;
    this.onclose?.({ code });
  }
}
