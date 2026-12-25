"use client";

import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type ReactNode } from "react";
import { FichaImpressa } from "@/components/impressao/FichaImpressa";
import { Folha, Protegido } from "@/components/impressao/Folha";
import {
  Atribuicao,
  Cartoes,
  Controle,
  GuiaDoMestre,
  PaginaDoMapa,
  Recortes,
  Texto,
  type DadosDoMestre,
} from "@/components/impressao/Mestre";
import { Aviso, Botao, Carregando } from "@/components/ui";
import { lerEntrada, lerToken } from "@/lib/acesso";
import { pedir } from "@/lib/api/cliente";
import type {
  Aventura,
  ImagemMestre,
  MaterialImpresso,
  Monstro,
  Npc,
  Personagem,
  Regras,
} from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { GUIA, RESUMO } from "@/lib/guia";

/** Endereços de `/imprimir/<documento>`, os mesmos que `scripts/imprimir.sh` transforma em PDF. */
export default function Imprimir() {
  return (
    <Suspense fallback={<Carregando />}>
      <Documento />
    </Suspense>
  );
}

const DO_MESTRE: Record<string, (dados: DadosDoMestre, versao: string | null) => ReactNode> = {
  guia: (dados) => <GuiaDoMestre dados={dados} />,
  controle: (dados) => (
    <div className="fluxo">
      <Controle dados={dados} avulsa />
    </div>
  ),
  cartoes: (dados) => <Cartoes dados={dados} />,
  recortes: (dados) => <Recortes dados={dados} />,
  mapa: ({ material }, versao) =>
    versao === "mestre" ? (
      <PaginaDoMapa svg={material.mapaMestre} />
    ) : (
      <PaginaDoMapa svg={material.mapaJogadores} daMesa />
    ),
};

async function doMestre(): Promise<DadosDoMestre> {
  const token = lerToken("mestre") ?? undefined;
  const ler = <T,>(caminho: string) => pedir<T>(caminho, { token });
  const [regras, aventura, monstros, npcs, imagens, personagens, roteiro, material] =
    await Promise.all([
      ler<Regras>("/api/regras"),
      ler<Aventura>("/api/mestre/aventura"),
      ler<Monstro[]>("/api/monstros"),
      ler<Npc[]>("/api/npcs"),
      ler<ImagemMestre[]>("/api/imagens"),
      ler<Personagem[]>("/api/personagens"),
      ler<{ texto: string }>("/api/mestre/roteiro"),
      ler<MaterialImpresso>("/api/mestre/impressos"),
    ]);
  const catalogo = montarCatalogo(regras);
  return { catalogo, aventura, monstros, npcs, imagens, personagens, roteiro: roteiro.texto, material };
}

async function ficha(id: string | null): Promise<ReactNode> {
  const token = lerToken("mestre") ?? lerEntrada()?.token;
  const [regras, personagem] = await Promise.all([
    pedir<Regras>("/api/regras", { token }),
    id ? pedir<Personagem>(`/api/personagens/${encodeURIComponent(id)}`, { token }) : null,
  ]);
  return <FichaImpressa catalogo={montarCatalogo(regras)} personagem={personagem} />;
}

async function montar(documento: string, busca: URLSearchParams): Promise<ReactNode> {
  if (documento === "ficha") return ficha(busca.get("id"));
  if (documento === "resumo") {
    return (
      <Folha maximo={14} className="resumo">
        <Texto>{RESUMO}</Texto>
        <Atribuicao />
      </Folha>
    );
  }
  if (documento === "guia-do-jogador") {
    return (
      <div className="fluxo" style={{ fontSize: "10.5pt" }}>
        <Texto>{GUIA}</Texto>
        <Atribuicao />
      </div>
    );
  }
  const desenhar = DO_MESTRE[documento];
  if (!desenhar) throw new Error("Esse documento não existe.");
  return desenhar(await doMestre(), busca.get("versao"));
}

/** Avisa quem está gerando o PDF: fontes e imagens já chegaram. */
async function quandoPronto() {
  await document.fonts.ready;
  await Promise.all([...document.images].map((i) => i.decode().catch(() => {})));
  await new Promise((pronto) => requestAnimationFrame(() => requestAnimationFrame(pronto)));
  document.documentElement.dataset.pronto = "sim";
}

function Documento() {
  const { documento } = useParams<{ documento: string }>();
  const busca = useSearchParams().toString();
  const [conteudo, setConteudo] = useState<ReactNode>(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    let parado = false;
    montar(documento, new URLSearchParams(busca)).then(
      (pronto) => !parado && setConteudo(pronto),
      (e: unknown) =>
        !parado && setErro(e instanceof Error ? e.message : "Não deu para montar o material."),
    );
    return () => {
      parado = true;
    };
  }, [documento, busca]);

  useEffect(() => {
    if (conteudo) void quandoPronto();
  }, [conteudo]);

  if (erro) {
    return (
      <main className="mx-auto max-w-xl p-4" data-testid="erro-de-impressao">
        <Aviso tom="perigo">
          {erro} O material do mestre precisa da senha: entre antes em /mestre.
        </Aviso>
      </main>
    );
  }
  if (!conteudo) return <Carregando>Montando o material…</Carregando>;
  return (
    <main className="impresso">
      <p className="nao-imprimir py-2 text-center">
        <Botao variante="primario" onClick={() => window.print()}>
          🖨 Imprimir ou salvar em PDF
        </Botao>
      </p>
      <Protegido>{conteudo}</Protegido>
    </main>
  );
}
