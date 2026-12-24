"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import type { Catalogo } from "@/lib/ficha/catalogo";
import { explicar, type Explicacao } from "@/lib/ficha/explicacoes";
import { cx, Folha } from "./ui";

type Contexto = { catalogo: Catalogo; abrir: (ref: string) => void };

const ContextoExplicacao = createContext<Contexto | null>(null);

export function ProvedorDeExplicacoes({
  catalogo,
  children,
}: {
  catalogo: Catalogo;
  children: ReactNode;
}) {
  const [aberta, setAberta] = useState<Explicacao | null>(null);
  const abrir = (ref: string) => setAberta(explicar(catalogo, ref));
  return (
    <ContextoExplicacao.Provider value={{ catalogo, abrir }}>
      {children}
      {aberta && (
        <Folha titulo={aberta.titulo} aoFechar={() => setAberta(null)}>
          {aberta.original && <p className="text-sm text-suave">Em inglês: {aberta.original}</p>}
          {aberta.linhas.map((linha, i) => (
            <p key={i}>{linha}</p>
          ))}
        </Folha>
      )}
    </ContextoExplicacao.Provider>
  );
}

function useContexto(): Contexto {
  const contexto = useContext(ContextoExplicacao);
  if (!contexto) throw new Error("Falta o ProvedorDeExplicacoes.");
  return contexto;
}

export function useCatalogo(): Catalogo {
  return useContexto().catalogo;
}

export function useExplicar(): (ref: string) => void {
  return useContexto().abrir;
}

/** Um termo do jogo: tocar mostra a explicação. */
export function Termo({
  id,
  children,
  className,
}: {
  id: string;
  children: ReactNode;
  className?: string;
}) {
  const abrir = useExplicar();
  return (
    <button
      type="button"
      onClick={() => abrir(id)}
      className={cx(
        "inline-flex min-h-11 min-w-11 items-center text-left underline decoration-ouro decoration-dotted underline-offset-4",
        className,
      )}
    >
      {children}
    </button>
  );
}
