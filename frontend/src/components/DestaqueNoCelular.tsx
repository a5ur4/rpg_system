"use client";

import { useState } from "react";
import { Botao, Folha } from "@/components/ui";
import { urlDaImagem } from "@/lib/api/cliente";
import type { Destaque } from "@/lib/api/tipos";

/** O miolo do cartão, igual no celular do jogador e na prévia do mestre. */
export function ConteudoDoDestaque({ destaque }: { destaque: Destaque }) {
  const { nome, texto, imagem } = destaque;
  return (
    <>
      {imagem ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={urlDaImagem(imagem.url)} alt={imagem.titulo} className="w-full rounded-lg" />
      ) : (
        destaque.tipo !== "pista" && (
          <p
            aria-hidden
            className="mx-auto flex h-24 w-24 items-center justify-center rounded-full border-4 border-ouro font-titulo text-5xl text-ouro"
          >
            {nome.charAt(0).toUpperCase()}
          </p>
        )
      )}
      {texto && <p className="text-lg">{texto}</p>}
    </>
  );
}

/** O cartão que o mestre mandou para os celulares. Fechado, só volta se ele mandar de novo. */
export function DestaqueNoCelular({ destaque }: { destaque: Destaque | null }) {
  const [fechado, setFechado] = useState("");
  if (!destaque || destaque.id === fechado) return null;
  return (
    <Folha titulo={destaque.nome} aoFechar={() => setFechado(destaque.id)}>
      <ConteudoDoDestaque destaque={destaque} />
      <Botao variante="primario" onClick={() => setFechado(destaque.id)}>
        Entendi
      </Botao>
    </Folha>
  );
}
