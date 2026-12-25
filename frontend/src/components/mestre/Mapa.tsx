"use client";

import { useRef, useState, type PointerEvent } from "react";
import { Botao, Cartao } from "@/components/ui";
import { urlDaImagem } from "@/lib/api/cliente";
import type { AreaMapa, ImagemMestre } from "@/lib/api/tipos";
import { BotaoDeAcao, Erro, useAcao, useMestre } from "./contexto";
import { AoTelao, AosCelulares } from "./Mostrar";

const TUDO: AreaMapa = { x: 0, y: 0, largura: 1, altura: 1 };
/** Arraste menor que isto (fração da imagem) foi só um toque. */
const MINIMO = 0.02;

type Ponto = { x: number; y: number };

export function retangulo(a: Ponto, b: Ponto): AreaMapa | null {
  const limitar = (v: number) => Math.min(1, Math.max(0, v));
  const [x1, x2] = [limitar(a.x), limitar(b.x)].sort((p, q) => p - q);
  const [y1, y2] = [limitar(a.y), limitar(b.y)].sort((p, q) => p - q);
  const largura = x2 - x1;
  const altura = y2 - y1;
  return largura >= MINIMO && altura >= MINIMO ? { x: x1, y: y1, largura, altura } : null;
}

export function Mapa() {
  const { imagens, sessao, enviar } = useMestre();
  const mapas = imagens.filter((i) => i.tipo === "mapa");
  const [escolhido, setEscolhido] = useState("");
  const mapa = mapas.find((m) => m.id === escolhido) ?? mapas[0];
  const mostrando = sessao.modoTelao === "mapa";

  return (
    <Cartao titulo="Mapa">
      {!mapa ? (
        <div className="flex flex-wrap items-center gap-2">
          <p className="flex-1 text-sm text-suave">
            Nenhuma imagem de mapa enviada (aba Imagens). O telão mostra um cartaz.
          </p>
          <MapaDoApp />
          <BotaoDeAcao
            rotulo="📺 Mostrar mapa"
            fazer={() => enviar("sessao.telao", { modo: "mapa", imagemId: null, alvo: null })}
          >
            <AoTelao nome="📺 Mostrar mapa" />
          </BotaoDeAcao>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {mapas.length > 1 && (
            <label className="flex items-center gap-2">
              Qual mapa
              <select className="campo" value={mapa.id} onChange={(e) => setEscolhido(e.target.value)}>
                {mapas.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.titulo}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Editor key={mapa.id} mapa={mapa} />
          <div className="flex flex-wrap items-start gap-1">
            <BotaoDeAcao
              variante={mostrando ? "primario" : "secundario"}
              ligado={mostrando}
              rotulo="📺 Mostrar mapa"
              fazer={() =>
                enviar("sessao.telao", { modo: "mapa", imagemId: mapa.id, alvo: null })
              }
            >
              <AoTelao nome="📺 Mostrar mapa" />
            </BotaoDeAcao>
            <BotaoDeAcao
              rotulo="Mostrar o mapa nos celulares"
              fazer={() => enviar("sessao.celulares", { alvo: { tipo: "imagem", id: mapa.id } })}
            >
              <AosCelulares />
            </BotaoDeAcao>
          </div>
        </div>
      )}
    </Cartao>
  );
}

/** O mapa dos jogadores que vem com o app: sem os segredos, e coberto até ser revelado. */
function MapaDoApp() {
  const { api, recarregar } = useMestre();
  return (
    <BotaoDeAcao
      fazer={async () => {
        await api("/api/imagens/mapa-do-app", { metodo: "POST" });
        await recarregar();
      }}
    >
      🗺 Usar o mapa da cripta que vem com o app
    </BotaoDeAcao>
  );
}

/** Arraste sobre o mapa para revelar um pedaço. O que está escuro ninguém mais vê. */
function Editor({ mapa }: { mapa: ImagemMestre }) {
  const { sessao, enviar } = useMestre();
  const areas = sessao.areasMapa[mapa.id] ?? [];
  const caixa = useRef<HTMLDivElement>(null);
  const [arraste, setArraste] = useState<{ de: Ponto; ate: Ponto } | null>(null);
  const { erro, ocupado, rodar } = useAcao();
  const gravar = (novas: AreaMapa[]) =>
    rodar(() => enviar("sessao.mapa", { imagemId: mapa.id, areas: novas }));

  function ponto(e: PointerEvent): Ponto {
    const r = caixa.current!.getBoundingClientRect();
    return { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height };
  }

  const rascunho = arraste && retangulo(arraste.de, arraste.ate);
  const estilo = (a: AreaMapa) => ({
    left: `${a.x * 100}%`,
    top: `${a.y * 100}%`,
    width: `${a.largura * 100}%`,
    height: `${a.altura * 100}%`,
  });

  return (
    <>
      <p className="text-sm text-suave">
        Arraste sobre o mapa para revelar um pedaço. Fora dos retângulos, o telão e os celulares
        recebem a imagem já coberta.
      </p>
      <div
        ref={caixa}
        data-testid="editor-mapa"
        className="relative w-full max-w-xl cursor-crosshair touch-none select-none"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture?.(e.pointerId);
          setArraste({ de: ponto(e), ate: ponto(e) });
        }}
        onPointerMove={(e) => arraste && setArraste({ de: arraste.de, ate: ponto(e) })}
        onPointerUp={(e) => {
          const nova = arraste && retangulo(arraste.de, ponto(e));
          setArraste(null);
          if (nova && !ocupado) void gravar([...areas, nova]);
        }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={urlDaImagem(mapa.url)} alt={mapa.titulo} draggable={false} className="w-full" />
        {!areas.length && <div className="pointer-events-none absolute inset-0 bg-black/60" />}
        {areas.map((a, i) => (
          <div
            key={i}
            className="pointer-events-none absolute border-2 border-cura bg-cura/20"
            style={estilo(a)}
          >
            <span className="bg-fundo px-1 text-sm">{i + 1}</span>
          </div>
        ))}
        {rascunho && (
          <div
            className="pointer-events-none absolute border-2 border-dashed border-ouro"
            style={estilo(rascunho)}
          />
        )}
      </div>
      <div className="flex flex-wrap gap-1">
        <Botao disabled={ocupado} onClick={() => gravar([TUDO])}>
          Revelar tudo
        </Botao>
        <Botao disabled={ocupado || !areas.length} onClick={() => gravar([])}>
          Cobrir tudo
        </Botao>
        {areas.map((_, i) => (
          <Botao
            key={i}
            disabled={ocupado}
            aria-label={`Cobrir a área ${i + 1}`}
            onClick={() => gravar(areas.filter((__, j) => j !== i))}
          >
            ✕ área {i + 1}
          </Botao>
        ))}
      </div>
      <Erro texto={erro} />
    </>
  );
}
