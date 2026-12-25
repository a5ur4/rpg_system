"use client";

import type { ReactNode } from "react";
import { Termo } from "@/components/Explicacao";
import { Botao, Etiqueta, cx } from "@/components/ui";

/** Um cartão grande para escolher uma entre várias (classe, espécie, pacote...). */
export function Opcao({
  nome,
  marcada,
  sugerida,
  aoEscolher,
  explicacao,
  children,
}: {
  nome: string;
  marcada: boolean;
  sugerida?: boolean;
  aoEscolher: () => void;
  /** `ref` da explicação completa. */
  explicacao?: string;
  children?: ReactNode;
}) {
  return (
    <div
      className={cx(
        "rounded-xl border-2 bg-superficie",
        marcada ? "border-ouro" : "border-borda",
      )}
    >
      <button
        type="button"
        aria-pressed={marcada}
        onClick={aoEscolher}
        className="flex min-h-11 w-full flex-col items-start gap-1 p-3 text-left"
      >
        <span className="flex w-full flex-wrap items-center gap-2">
          <span className="font-titulo text-lg font-bold">{nome}</span>
          {sugerida && <Etiqueta tom="ouro">★ Sugestão</Etiqueta>}
          {marcada && <Etiqueta tom="cura">✓ Escolhido</Etiqueta>}
        </span>
        {children}
      </button>
      {explicacao && (
        <div className="px-3">
          <Termo id={explicacao} className="text-sm">
            Saiba mais sobre {nome}
          </Termo>
        </div>
      )}
    </div>
  );
}

export type ItemDaLista = {
  id: string;
  nome: string;
  resumo?: string;
  explicacao?: string;
  detalhe?: string;
};

/** Marcar `quantidade` itens de uma lista. */
export function Lista({
  titulo,
  quantidade,
  itens,
  marcados,
  aoMudar,
  sobra,
}: {
  titulo: string;
  quantidade: number;
  itens: ItemDaLista[];
  marcados: string[];
  aoMudar: (marcados: string[]) => void;
  /** O que desmarcar quando há marcados sem vaga, mesmo sem passar do total ("2 de Mago"). */
  sobra?: string;
}) {
  const cheia = marcados.length >= quantidade;
  const desmarcar = sobra || Math.max(0, marcados.length - quantidade);
  function alternar(id: string) {
    if (marcados.includes(id)) aoMudar(marcados.filter((m) => m !== id));
    // Com uma só vaga, tocar em outra troca.
    else if (quantidade === 1) aoMudar([id]);
    else aoMudar([...marcados, id]);
  }
  return (
    <fieldset className="rounded-xl border border-borda bg-superficie p-3">
      <legend className="px-1 font-titulo font-bold text-ouro">{titulo}</legend>
      <p role="status" className="mb-2 text-sm">
        {marcados.length} de {quantidade} escolhido(s)
        {marcados.length === quantidade && !desmarcar && " ✓"}
        {!!desmarcar && ` — desmarque ${desmarcar}`}
      </p>
      <ul className="flex flex-col gap-2">
        {itens.map((item) => {
          const marcado = marcados.includes(item.id);
          return (
            <li key={item.id} className="flex flex-col">
              <Botao
                className="w-full justify-start! text-left"
                variante={marcado ? "primario" : "secundario"}
                aria-pressed={marcado}
                disabled={!marcado && cheia && quantidade > 1}
                onClick={() => alternar(item.id)}
              >
                <span aria-hidden>{marcado ? "☑" : "☐"}</span>
                <span className="flex-1">
                  {item.nome}
                  {item.detalhe && <span className="font-normal"> ({item.detalhe})</span>}
                  {item.resumo && (
                    <span className="block text-sm font-normal">{item.resumo}</span>
                  )}
                </span>
              </Botao>
              {item.explicacao && (
                <Termo id={item.explicacao} className="self-start text-sm">
                  O que é {item.nome}?
                </Termo>
              )}
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}
