"use client";

import { useEffect, useState } from "react";
import { Cena, Moldura } from "@/components/telao/Cena";
import { Cartao } from "@/components/ui";
import type { SalaDeJogo, SessaoTelao } from "@/lib/api/tipos";
import { MODOS } from "@/lib/combate";
import { BotaoDeAcao, useMestre } from "./contexto";

/**
 * O que está no telão agora, desenhado pelo mesmo componente, com a visão que o servidor
 * manda para ele. E o que está aberto nos celulares.
 */
export function Previa() {
  const { sessao, api, enviar, catalogo, monstros, npcs, imagens, aventura } = useMestre();
  const [telao, setTelao] = useState<SessaoTelao | null>(null);
  const [entrada, setEntrada] = useState<SalaDeJogo | null>(null);

  useEffect(() => {
    api<SalaDeJogo>("/api/mestre/sala-de-jogo").then(setEntrada, () => {});
  }, [api]);

  // Qualquer mudança na mesa pode mudar o telão: busca de novo, juntando as rajadas.
  useEffect(() => {
    let parado = false;
    const espera = setTimeout(() => {
      api<SessaoTelao>("/api/mestre/telao").then(
        (t) => !parado && setTelao(t),
        () => {},
      );
    }, 100);
    return () => {
      parado = true;
      clearTimeout(espera);
    };
  }, [api, sessao, monstros, npcs, imagens, aventura]);

  const alvo = sessao.destaqueCelulares;
  const nomeDoCartao = !alvo
    ? null
    : alvo.tipo === "monstro"
      ? monstros.find((m) => m.id === alvo.id)?.publico.nome
      : alvo.tipo === "npc"
        ? npcs.find((n) => n.id === alvo.id)?.publico.nome
        : alvo.tipo === "imagem"
          ? imagens.find((i) => i.id === alvo.id)?.titulo
          : alvo.tipo === "cenario"
            ? aventura?.salas.find((s) => s.id === alvo.id)?.publico.nome
            : alvo.tipo === "personagem"
              ? sessao.grupo.find((p) => p.id === alvo.id)?.escolhas.nome
              : "uma pista";

  const modo = (m: "espera" | "cenario" | "combate", nome: string) => (
    <BotaoDeAcao
      variante={sessao.modoTelao === m ? "primario" : "secundario"}
      ligado={sessao.modoTelao === m}
      rotulo={`Telão em modo ${nome}`}
      className="w-full px-1 text-sm"
      fazer={() => enviar("sessao.telao", { modo: m, imagemId: null, alvo: null })}
    >
      {nome}
    </BotaoDeAcao>
  );

  return (
    <div className="flex flex-col gap-2">
      <Cartao titulo="No telão agora">
        <Moldura>
          {telao ? (
            <Cena sessao={telao} entrada={entrada} condicoes={catalogo.condicoes} />
          ) : (
            <p className="p-2 text-sm">Carregando…</p>
          )}
        </Moldura>
        <p className="my-1 text-sm" data-testid="modo-telao">
          {MODOS[sessao.modoTelao]}
        </p>
        <div className="grid grid-cols-3 gap-1">
          {modo("espera", "Espera")}
          {modo("cenario", "Cenário")}
          {modo("combate", "Combate")}
        </div>
      </Cartao>
      <Cartao titulo="Nos celulares">
        {alvo ? (
          <>
            <p className="mb-1 text-sm">
              Cartão aberto: <strong data-testid="nos-celulares">{nomeDoCartao}</strong>
            </p>
            <BotaoDeAcao fazer={() => enviar("sessao.celulares", { alvo: null })}>
              Fechar nos celulares
            </BotaoDeAcao>
          </>
        ) : (
          <p className="text-sm text-suave">Nenhum cartão aberto.</p>
        )}
        <p className="mt-1 text-sm text-suave">
          Reveladas: {sessao.imagensReveladas.length} imagem(ns), {sessao.pistasReveladas.length}{" "}
          pista(s), {sessao.npcsRevelados.length} NPC(s).
        </p>
      </Cartao>
    </div>
  );
}
