"use client";

import { useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ATRIBUICAO, AVISO, GUIA } from "@/lib/guia";
import { Botao } from "./ui";

/** O guia cortado nos títulos "##": no celular, abre uma parte de cada vez. */
export function partesDoGuia(texto: string): { titulo: string; corpo: string }[] {
  const [abertura, ...partes] = texto.split(/^## /m);
  return [
    { titulo: "Para começar", corpo: abertura.replace(/^# .*$/m, "").trim() },
    ...partes.map((parte) => {
      const fim = parte.indexOf("\n");
      return { titulo: parte.slice(0, fim).trim(), corpo: parte.slice(fim + 1).trim() };
    }),
  ];
}

export function Guia() {
  const [aberta, setAberta] = useState(0);
  return (
    <div className="flex flex-col gap-2">
      {partesDoGuia(GUIA).map((parte, i) => (
        <section key={parte.titulo}>
          <h3>
            <Botao
              className="w-full justify-between! text-left font-titulo"
              aria-expanded={aberta === i}
              onClick={() => setAberta(aberta === i ? -1 : i)}
            >
              <span>{parte.titulo}</span>
              <span aria-hidden>{aberta === i ? "−" : "+"}</span>
            </Botao>
          </h3>
          {aberta === i && (
            <div className="guia px-1 py-2">
              <Markdown
                remarkPlugins={[remarkGfm]}
                components={{
                  p: (p) => <p className="my-2">{p.children}</p>,
                  ul: (p) => <ul className="my-2 list-disc pl-5">{p.children}</ul>,
                  ol: (p) => <ol className="my-2 list-decimal pl-5">{p.children}</ol>,
                  blockquote: (p) => (
                    <blockquote className="my-2 border-l-4 border-ouro pl-3">
                      {p.children}
                    </blockquote>
                  ),
                  // Três colunas não cabem em 360px: cada linha vira um bloco.
                  table: (p) => <table className="my-2 block">{p.children}</table>,
                  thead: () => null,
                  tbody: (p) => <tbody className="flex flex-col gap-2">{p.children}</tbody>,
                  tr: (p) => (
                    <tr className="flex flex-col rounded-lg border border-borda p-2">{p.children}</tr>
                  ),
                  td: (p) => <td className="first:font-bold first:text-ouro">{p.children}</td>,
                }}
              >
                {parte.corpo}
              </Markdown>
            </div>
          )}
        </section>
      ))}
      <footer className="mt-4 border-t border-borda pt-3 text-sm text-suave">
        <div lang="en">
          <Markdown
            remarkPlugins={[remarkGfm]}
            components={{
              a: (link) => (
                <a href={link.href} target="_blank" rel="noreferrer" className="text-ouro underline">
                  {link.children}
                </a>
              ),
            }}
          >
            {ATRIBUICAO}
          </Markdown>
        </div>
        <p className="mt-2">{AVISO}</p>
      </footer>
    </div>
  );
}
