import { porFora, urlApi } from "@/lib/enderecos";

/** `status` 0: não houve resposta (rede caída ou servidor parado). */
export class ErroApi extends Error {
  constructor(
    readonly status: number,
    mensagem: string,
    readonly detalhe?: unknown,
  ) {
    super(mensagem);
  }
}

type Opcoes = {
  metodo?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  corpo?: unknown;
  formulario?: FormData;
  token?: string;
  sinal?: AbortSignal;
};

export const SEM_REDE = "Sem conexão com o computador do mestre. Confira o Wi-Fi.";
export const SEM_INTERNET = "Sem conexão com o computador do mestre. Confira a sua internet.";

function mensagemDe(detalhe: unknown): string {
  if (typeof detalhe === "string") return detalhe;
  if (detalhe && typeof detalhe === "object" && "mensagem" in detalhe) {
    return String(detalhe.mensagem);
  }
  return "O servidor não conseguiu atender. Tente de novo.";
}

export async function pedir<T>(caminho: string, opcoes: Opcoes = {}): Promise<T> {
  const { metodo = "GET", corpo, formulario, token, sinal } = opcoes;
  const cabecalhos: Record<string, string> = {};
  if (token) cabecalhos.Authorization = `Bearer ${token}`;
  if (corpo !== undefined) cabecalhos["Content-Type"] = "application/json";

  let resposta: Response;
  try {
    resposta = await fetch(urlApi(window.location, caminho), {
      method: metodo,
      headers: cabecalhos,
      body: formulario ?? (corpo === undefined ? undefined : JSON.stringify(corpo)),
      // O login grava o cookie que deixa o <img> abrir os retratos.
      credentials: "include",
      signal: sinal,
    });
  } catch (erro) {
    if (sinal?.aborted) throw erro;
    throw new ErroApi(0, porFora(window.location) ? SEM_INTERNET : SEM_REDE);
  }
  // O acesso de fora acabou: recarregar mostra a explicação do portão.
  if (resposta.headers?.get("X-Cripta-Fora")) window.location.reload();
  if (resposta.status === 204) return undefined as T;
  const dados: unknown = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    const detalhe = (dados as { detail?: unknown } | null)?.detail;
    throw new ErroApi(resposta.status, mensagemDe(detalhe), detalhe);
  }
  return dados as T;
}

/** Endereço completo de um caminho da API. */
export function urlDaApi(caminho: string): string {
  return urlApi(window.location, caminho);
}

/** Endereço de uma imagem da API. `url` vem como `/api/imagens/...?v=...`. */
export function urlDaImagem(url: string, miniatura = false): string {
  const extra = miniatura ? `${url.includes("?") ? "&" : "?"}versao=miniatura` : "";
  return urlApi(window.location, url + extra);
}

export function urlDoRetrato(imagemId: string, miniatura = true): string {
  return urlDaImagem(`/api/imagens/${imagemId}/arquivo`, miniatura);
}
