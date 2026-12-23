const PORTA_API = process.env.NEXT_PUBLIC_API_PORT || "8000";

type Pagina = Pick<Location, "protocol" | "hostname">;

/** A API fica no mesmo computador que serviu a página, em outra porta. */
export function urlApi(pagina: Pagina, caminho: string): string {
  return `${pagina.protocol}//${pagina.hostname}:${PORTA_API}${caminho}`;
}

export function urlWebSocket(pagina: Pagina, caminho: string): string {
  const protocolo = pagina.protocol === "https:" ? "wss:" : "ws:";
  return `${protocolo}//${pagina.hostname}:${PORTA_API}${caminho}`;
}
