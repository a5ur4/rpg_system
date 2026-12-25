"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { EventoCliente, SessaoJogador } from "@/lib/api/tipos";
import { urlWebSocket } from "@/lib/enderecos";
import { Conexao, SEM_CONEXAO, type Entrega, type Situacao } from "./conexao";
import { aplicar, type Evento, type Sessao } from "./estado";

export type Enviar = <T extends EventoCliente["tipo"]>(
  tipo: T,
  dados: Extract<EventoCliente, { tipo: T }>["dados"],
) => Promise<Entrega>;

/** `S` é a visão do papel dono do token. */
export function useSessao<S extends Sessao = SessaoJogador>(
  token: string | null,
  aoPerderAcesso: () => void,
) {
  const [sessao, setSessao] = useState<S | null>(null);
  const [situacao, setSituacao] = useState<Situacao>("conectando");
  // A mesma visão, à mão de quem precisa dela logo depois de uma ação.
  const atual = useRef<S | null>(null);
  const conexao = useRef<Conexao | null>(null);
  const perdeu = useRef(aoPerderAcesso);
  useEffect(() => {
    perdeu.current = aoPerderAcesso;
  }, [aoPerderAcesso]);

  useEffect(() => {
    if (!token) return;
    const nova = new Conexao({
      url: urlWebSocket(window.location, "/ws"),
      token,
      aoReceber: (mensagem) => {
        atual.current = aplicar(atual.current, mensagem as unknown as Evento);
        setSessao(atual.current);
      },
      aoMudarSituacao: setSituacao,
      aoPerderAcesso: () => perdeu.current(),
      // Recarregar mostra a explicação do portão ("a mesa começou").
      // Um respiro: ao ligar o link de novo, o portão reinicia logo depois de encerrar o antigo.
      aoFimDoAcessoDeFora: () => setTimeout(() => window.location.reload(), 4000),
    });
    conexao.current = nova;
    const conferir = () => {
      if (document.visibilityState === "visible") nova.conferir();
    };
    const semRede = () => nova.semRede();
    document.addEventListener("visibilitychange", conferir);
    window.addEventListener("online", conferir);
    window.addEventListener("pageshow", conferir);
    window.addEventListener("offline", semRede);
    nova.iniciar();
    return () => {
      document.removeEventListener("visibilitychange", conferir);
      window.removeEventListener("online", conferir);
      window.removeEventListener("pageshow", conferir);
      window.removeEventListener("offline", semRede);
      nova.encerrar();
      conexao.current = null;
    };
  }, [token]);

  const enviar = useCallback<Enviar>(
    (tipo, dados) =>
      conexao.current?.enviar(tipo, dados) ?? Promise.reject(new Error(SEM_CONEXAO)),
    [],
  );
  const obter = useCallback(() => atual.current, []);

  return { sessao, situacao, enviar, obter };
}
