"use client";

import { useState, type ReactNode } from "react";
import { cx, Etiqueta, Folha } from "@/components/ui";
import { urlDaImagem } from "@/lib/api/cliente";
import type { Alvo, ImagemMestre, TipoDestaque } from "@/lib/api/tipos";
import { BotaoDeAcao, useMestre } from "./contexto";

/** O id da imagem que um cartão usa, mesmo que o arquivo ainda não tenha sido enviado. */
function useIdDaImagemDoAlvo() {
  const { monstros, npcs, aventura, sessao } = useMestre();
  return (tipo: TipoDestaque, id: string) =>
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
}

export function useImagemDoAlvo() {
  const { imagens } = useMestre();
  const idDaImagem = useIdDaImagemDoAlvo();
  return (tipo: TipoDestaque, id: string): ImagemMestre | undefined => {
    const imagemId = idDaImagem(tipo, id);
    return imagens.find((i) => i.id === imagemId);
  };
}

/**
 * Por que os jogadores veem uma imagem sem ela ter sido revelada (NPC conhecido, retrato ou o
 * que está na TV, que também passa a valer na lista de combate dos celulares).
 * Vazio: não veem. Vale também para uma imagem esperada que ainda vai ser enviada.
 */
export function useVistaSemRevelar() {
  const { sessao, npcs } = useMestre();
  const idDaImagem = useIdDaImagemDoAlvo();
  return (imagemId: string): string => {
    const npc = npcs.find(
      (n) =>
        n.publico.imagemId === imagemId && sessao.npcsRevelados.some((r) => r.npcId === n.id),
    );
    if (npc) return `${npc.publico.nome} já foi revelado`;
    const heroi = sessao.grupo.find((p) => p.retratoImagemId === imagemId);
    if (heroi) return `é o retrato de ${heroi.escolhas.nome}`;
    const { modoTelao, destaqueTelao: cartao } = sessao;
    const noCartao =
      modoTelao === "imagem" && !!cartao && idDaImagem(cartao.tipo, cartao.id) === imagemId;
    // Fora desses modos o telão não mostra imagem, mesmo que uma tenha ficado gravada.
    const sozinha = ["cenario", "imagem", "mapa"].includes(modoTelao) && sessao.imagemTelaoId === imagemId;
    return noCartao || sozinha ? "está no telão" : "";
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

/*
 * O que cada envio faz vai escrito no próprio botão: o telão esquece, os celulares não.
 */
function Envio({ nome, efeito }: { nome: string; efeito: string }) {
  return (
    <span className="flex flex-col items-center leading-tight">
      <span className="whitespace-nowrap">{nome}</span>
      <span className="text-xs font-normal whitespace-nowrap">{efeito}</span>
    </span>
  );
}

export const AoTelao = ({ nome = "📺 Telão" }: { nome?: string }) => (
  <Envio nome={nome} efeito="só enquanto aparece" />
);

export const AosCelulares = () => <Envio nome="📱 Celulares" efeito="revela de vez" />;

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
        className="px-2"
        fazer={() => enviar("sessao.telao", { modo: "imagem", imagemId: null, alvo })}
      >
        <AoTelao />
      </BotaoDeAcao>
      <BotaoDeAcao
        rotulo={`Mostrar nos celulares: ${nome}`}
        ligado={nosCelulares}
        variante={nosCelulares ? "primario" : "secundario"}
        className="px-2"
        fazer={() => enviar("sessao.celulares", { alvo })}
      >
        <AosCelulares />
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
