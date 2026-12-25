const PORTA_API = process.env.NEXT_PUBLIC_API_PORT || "8000";

type Pagina = Pick<Location, "protocol" | "hostname" | "host">;

/**
 * No Wi-Fi (http), a API fica no computador que serviu a página, em outra porta. Pelo link
 * externo (https), site, API e WebSocket saem do mesmo endereço, pelo portão. A escolha é
 * feita no navegador: a mesma imagem do site serve aos dois.
 */
export function porFora(pagina: Pick<Location, "protocol">): boolean {
  return pagina.protocol === "https:";
}

export function urlApi(pagina: Pagina, caminho: string): string {
  if (porFora(pagina)) return `https://${pagina.host}${caminho}`;
  return `${pagina.protocol}//${pagina.hostname}:${PORTA_API}${caminho}`;
}

export function urlWebSocket(pagina: Pagina, caminho: string): string {
  if (porFora(pagina)) return `wss://${pagina.host}${caminho}`;
  return `ws://${pagina.hostname}:${PORTA_API}${caminho}`;
}
