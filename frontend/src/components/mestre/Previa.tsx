"use client";

import { useEffect, useState } from "react";
import { ConteudoDoDestaque } from "@/components/DestaqueNoCelular";
import { Cena, Moldura } from "@/components/telao/Cena";
import { Cartao } from "@/components/ui";
import type { Destaque, SessaoTelao } from "@/lib/api/tipos";
import { MODOS } from "@/lib/combate";
import { BotaoDeAcao, useMestre } from "./contexto";

/**
 * O que está no telão agora, desenhado pelo mesmo componente, com a visão que o servidor
 * manda para ele. E o cartão aberto nos celulares, como os jogadores o recebem.
 */
export function Previa() {
  const { sessao, api, enviar, catalogo, monstros, npcs, imagens, aventura, entrada } =
    useMestre();
  const [telao, setTelao] = useState<SessaoTelao | null>(null);
  const [celulares, setCelulares] = useState<Destaque | null>(null);

  // Qualquer mudança na mesa pode mudar o que se vê: busca de novo, juntando as rajadas.
  useEffect(() => {
    let parado = false;
    const espera = setTimeout(() => {
      api<SessaoTelao>("/api/mestre/telao").then(
        (t) => !parado && setTelao(t),
        () => {},
      );
      api<Destaque | null>("/api/mestre/celulares").then(
        (c) => !parado && setCelulares(c),
        () => {},
      );
    }, 100);
    return () => {
      parado = true;
      clearTimeout(espera);
    };
  }, [api, sessao, monstros, npcs, imagens, aventura]);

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
  // Sem cartão aberto, a resposta antiga não fica na tela enquanto a nova não chega.
  const cartao = sessao.destaqueCelulares ? celulares : null;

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
      <p className="rounded-lg border border-ouro bg-ouro-fundo p-2 text-sm">
        <strong>📺 Telão</strong> mostra só enquanto está na tela. <strong>📱 Celulares</strong>{" "}
        revela de vez: a imagem, a pista ou o NPC ficam com os jogadores.
      </p>
      <Cartao titulo="Nos celulares">
        {sessao.destaqueCelulares ? (
          <div className="flex flex-col gap-2">
            {cartao ? (
              <div
                data-testid="previa-celulares"
                className="flex flex-col gap-2 rounded-xl border border-ouro bg-fundo p-2"
              >
                <p className="font-titulo text-lg text-ouro" data-testid="nos-celulares">
                  {cartao.nome}
                </p>
                <ConteudoDoDestaque destaque={cartao} />
              </div>
            ) : (
              <p className="text-sm">Carregando…</p>
            )}
            <BotaoDeAcao fazer={() => enviar("sessao.celulares", { alvo: null })}>
              Fechar o cartão
            </BotaoDeAcao>
            <p className="text-sm text-suave">
              Fechar só tira o cartão da frente: o que foi revelado continua com os jogadores. Para
              esconder, use “Desfazer” ou “Esconder”.
            </p>
          </div>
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
