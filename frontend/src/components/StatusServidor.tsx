"use client";

import { useEffect, useState } from "react";
import type { EventoTelao, Saude } from "@/lib/api/tipos";
import { urlApi, urlWebSocket } from "@/lib/enderecos";
import { fecharSocket } from "@/lib/socket";

export function StatusServidor() {
  const [saude, setSaude] = useState("Consultando…");
  const [mensagem, setMensagem] = useState("Conectando…");

  useEffect(() => {
    const controle = new AbortController();
    fetch(urlApi(window.location, "/api/health"), { signal: controle.signal })
      .then((resposta) => resposta.json() as Promise<Saude>)
      .then(({ status, banco, versao }) =>
        setSaude(`${status} (banco ${banco ? "ok" : "fora do ar"}, versão ${versao})`),
      )
      .catch(() => {
        if (!controle.signal.aborted) setSaude("Sem resposta da API.");
      });

    const socket = new WebSocket(urlWebSocket(window.location, "/ws"));
    socket.onmessage = ({ data }) => {
      const evento = JSON.parse(String(data)) as EventoTelao;
      if (evento.tipo === "sistema.conectado") setMensagem(evento.dados.mensagem);
    };
    socket.onclose = () => setMensagem("Conexão encerrada.");

    return () => {
      controle.abort();
      fecharSocket(socket);
    };
  }, []);

  return (
    <dl className="grid gap-4 rounded-lg border border-stone-700 p-4">
      <div>
        <dt className="text-sm text-stone-400">API (/api/health)</dt>
        <dd>{saude}</dd>
      </div>
      <div>
        <dt className="text-sm text-stone-400">Mensagem em tempo real (WebSocket)</dt>
        <dd>{mensagem}</dd>
      </div>
    </dl>
  );
}
