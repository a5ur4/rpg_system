"use client";

import { useState } from "react";
import { Aviso, Botao, Confirmacao } from "@/components/ui";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type { Personagem, Problema } from "@/lib/api/tipos";
import { esquecerRascunho, type Gravacao, type Rascunho } from "@/lib/montagem/useRascunho";

export function EstadoDaGravacao({
  gravacao,
  motivo,
  naoSalvo,
}: {
  gravacao: Gravacao;
  motivo: string;
  naoSalvo: string[];
}) {
  if (gravacao === "erro") {
    return (
      // Largura toda: ao lado do número do passo, o motivo ficaria espremido.
      <div className="w-full">
        <Aviso tom="perigo">
          <p>Não salvou: {motivo}</p>
          {naoSalvo.length > 0 && <p>Não foi salvo: {naoSalvo.join(", ")}.</p>}
          <p>Corrija e o app salva de novo.</p>
        </Aviso>
      </div>
    );
  }
  return (
    <p role="status" data-testid="gravacao" className="text-sm text-suave">
      {gravacao === "salvo" && "✓ Salvo"}
      {gravacao === "salvando" && "Salvando…"}
      {gravacao === "sem-conexao" && "⚠ Sem conexão: guardado neste aparelho"}
    </p>
  );
}

/** Grava o que falta e finaliza. A ficha pronta chega pelo tempo real. */
export function BotaoFinalizar({
  personagem,
  token,
  rascunho,
  rotulo,
}: {
  personagem: Personagem;
  token: string;
  rascunho: Rascunho;
  rotulo: string;
}) {
  const [confirmando, setConfirmando] = useState(false);
  const [problemas, setProblemas] = useState<string[]>([]);
  const [enviando, setEnviando] = useState(false);

  async function finalizar() {
    setProblemas([]);
    setEnviando(true);
    try {
      if (!(await rascunho.gravarAgora())) {
        setProblemas(["Ainda não deu para salvar. Confira os avisos e a conexão."]);
        setEnviando(false);
        return;
      }
      await pedir(`/api/personagens/${personagem.id}/finalizar`, { metodo: "POST", token });
      esquecerRascunho(personagem.id);
    } catch (e) {
      const detalhe =
        e instanceof ErroApi
          ? (e.detalhe as { erros?: Problema[]; pendencias?: Problema[] } | undefined)
          : undefined;
      const lista = [...(detalhe?.erros ?? []), ...(detalhe?.pendencias ?? [])];
      setProblemas(lista.length ? lista.map((p) => p.mensagem) : [(e as Error).message]);
      setEnviando(false);
    }
  }

  const porQueNao =
    rascunho.gravacao === "erro"
      ? "A última mudança não foi salva: veja o aviso e corrija."
      : !rascunho.emDia
        ? "Esperando o computador do mestre calcular a ficha. Confira a conexão se demorar."
        : rascunho.previa?.erros.length || rascunho.previa?.pendencias.length
          ? "Ainda falta resolver o que está apontado acima."
          : null;

  return (
    <>
      {problemas.length > 0 && (
        <Aviso tom="perigo">
          <ul>
            {problemas.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </Aviso>
      )}
      <Botao
        variante="primario"
        disabled={!!porQueNao || enviando}
        onClick={() => setConfirmando(true)}
      >
        {enviando ? "Criando a ficha…" : rotulo}
      </Botao>
      {porQueNao && <p className="text-sm text-suave">{porQueNao}</p>}
      {confirmando && (
        <Confirmacao
          titulo="Terminar a ficha?"
          confirmar="Terminar"
          aoFechar={() => setConfirmando(false)}
          aoConfirmar={() => void finalizar()}
        >
          <p>Depois disso, só o mestre consegue reabrir a ficha para mudar.</p>
        </Confirmacao>
      )}
    </>
  );
}
