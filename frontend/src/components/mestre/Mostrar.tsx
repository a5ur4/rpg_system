"use client";

import { useState, type ReactNode } from "react";
import { cx, Etiqueta, Folha } from "@/components/ui";
import { urlDaImagem } from "@/lib/api/cliente";
import type { Alvo, ImagemMestre, TipoDestaque } from "@/lib/api/tipos";
import { BotaoDeAcao, useMestre } from "./contexto";

export function useImagemDoAlvo() {
  const { imagens, monstros, npcs, aventura, sessao } = useMestre();
  return (tipo: TipoDestaque, id: string): ImagemMestre | undefined => {
    const imagemId =
      tipo === "monstro"
        ? monstros.find((m) => m.id === id)?.publico.imagemId
        : tipo === "npc"
          ? npcs.find((n) => n.id === id)?.publico.imagemId
          : tipo === "cenario"
            ? aventura?.salas.find((s) => s.id === id)?.publico.cenarioImagemId
            : tipo === "personagem"
              ? sessao.grupo.find((p) => p.id === id)?.retratoImagemId
              : tipo === "imagem"
                ? id
                : null;
    return imagens.find((i) => i.id === imagemId);
  };
}

/** A miniatura do mestre; tocar abre a versão maior. Sem arquivo, diz o que a sala verá. */
export function Mini({
  imagem,
  semImagem = "Sem imagem: as telas mostram o nome.",
  className = "h-16 w-16",
}: {
  imagem: ImagemMestre | undefined;
  semImagem?: ReactNode;
  className?: string;
}) {
  const [aberta, setAberta] = useState(false);
  if (!imagem) return <p className="text-sm text-suave">{semImagem}</p>;
  return (
    <>
      <button
        type="button"
        onClick={() => setAberta(true)}
        aria-label={`Ampliar: ${imagem.titulo}`}
        className={cx("shrink-0 overflow-hidden rounded-lg border border-borda bg-fundo", className)}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={urlDaImagem(imagem.urlMiniatura)} alt="" className="h-full w-full object-contain" />
      </button>
      {aberta && (
        <Folha titulo={imagem.titulo} aoFechar={() => setAberta(false)}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={urlDaImagem(imagem.url)} alt={imagem.titulo} className="max-h-[70dvh] object-contain" />
        </Folha>
      )}
    </>
  );
}

/** "📺 Telão" e "📱 Celulares": um clique para cada. */
export function Mostrar({ alvo, nome }: { alvo: Alvo; nome: string }) {
  const { sessao, enviar } = useMestre();
  const igual = (outro: Alvo | null) => outro?.tipo === alvo.tipo && outro.id === alvo.id;
  const noTelao = sessao.modoTelao === "imagem" && igual(sessao.destaqueTelao);
  const nosCelulares = igual(sessao.destaqueCelulares);
  return (
    <div className="flex flex-wrap items-start gap-1">
      <BotaoDeAcao
        rotulo={`Mostrar no telão: ${nome}`}
        ligado={noTelao}
        variante={noTelao ? "primario" : "secundario"}
        fazer={() => enviar("sessao.telao", { modo: "imagem", imagemId: null, alvo })}
      >
        📺 Telão
      </BotaoDeAcao>
      <BotaoDeAcao
        rotulo={`Mostrar nos celulares: ${nome}`}
        ligado={nosCelulares}
        variante={nosCelulares ? "primario" : "secundario"}
        fazer={() => enviar("sessao.celulares", { alvo })}
      >
        📱 Celulares
      </BotaoDeAcao>
    </div>
  );
}

/** Imagem de monstro que os jogadores ainda não podem ver, com o botão para revelar. */
export function AvisoDeImagemEscondida({ monstroId }: { monstroId: string }) {
  const { sessao, monstros, imagens, enviar, recarregar } = useMestre();
  const monstro = monstros.find((m) => m.id === monstroId);
  const imagem = imagens.find((i) => i.id === monstro?.publico.imagemId);
  if (!monstro || !imagem || sessao.imagensReveladas.includes(imagem.id)) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-ouro bg-ouro-fundo p-2 text-sm">
      <Etiqueta>🙈 escondida</Etiqueta>
      <span className="flex-1">
        A imagem de {monstro.publico.nome} ainda não aparece no telão nem nos celulares.
      </span>
      <BotaoDeAcao
        rotulo={`Revelar a imagem de ${monstro.publico.nome}`}
        fazer={async () => {
          await enviar("revelar.imagem", { imagemId: imagem.id, revelada: true });
          await recarregar();
        }}
      >
        Revelar imagem
      </BotaoDeAcao>
    </div>
  );
}
