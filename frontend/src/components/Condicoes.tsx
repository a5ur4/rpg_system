"use client";

import { Termo, useCatalogo } from "./Explicacao";

/** Condições ativas, com nome escrito (não só cor). Exaustão mostra o nível. */
export function Condicoes({ ids }: { ids: string[] }) {
  const catalogo = useCatalogo();
  if (!ids.length) return null;
  return (
    <ul aria-label="Condições" className="flex flex-wrap gap-1">
      {[...new Set(ids)].map((id) => {
        const nivel = ids.filter((x) => x === id).length;
        return (
          <li key={id}>
            <Termo
              id={`condicao:${id}`}
              className="rounded-md border border-perigo bg-perigo-fundo px-2 font-bold no-underline"
            >
              ⚠ {catalogo.condicoes.get(id)?.nome ?? id}
              {nivel > 1 && ` ${nivel}`}
            </Termo>
          </li>
        );
      })}
    </ul>
  );
}
