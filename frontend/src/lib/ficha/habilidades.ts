/** O que a ficha ganha da classe, da espécie e dos talentos. */
import type { Personagem } from "@/lib/api/tipos";
import type { Catalogo } from "./catalogo";

export function habilidadesDe(catalogo: Catalogo, { escolhas }: Personagem) {
  const especie = catalogo.especies.get(escolhas.especieId ?? "");
  const classe = catalogo.classes.get(escolhas.classeId ?? "");
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");
  const daClasse =
    classe?.niveis.filter((n) => n.nivel <= escolhas.nivel).flatMap((n) => n.caracteristicas) ?? [];
  const talentos = [
    ...new Set(
      [antecedente?.talentoId, ...Object.values(escolhas.opcoes).flat(), ...escolhas.talentos]
        .filter((id): id is string => !!id && catalogo.talentos.has(id)),
    ),
  ];
  const escolhidas = (grupos: { id: string; opcoes: { id: string; nome: string; resumo: string }[] }[]) =>
    grupos.flatMap((g) => g.opcoes.filter((o) => escolhas.opcoes[g.id]?.includes(o.id)));
  return { especie, classe, antecedente, daClasse, talentos, escolhidas };
}
