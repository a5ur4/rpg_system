/** O que a ficha ganha da classe, da espécie e dos talentos. */
import type { Personagem } from "@/lib/api/tipos";
import type { Catalogo } from "./catalogo";
import { sinal } from "./formato";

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
  const escolhidas = <O extends { id: string }>(grupos: { id: string; opcoes: O[] }[]) =>
    grupos.flatMap((g) => g.opcoes.filter((o) => escolhas.opcoes[g.id]?.includes(o.id)));
  return { especie, classe, antecedente, daClasse, talentos, escolhidas };
}

/** As contas de uma habilidade com o número do personagem, para quem joga só no papel. */
export function contaDaHabilidade(id: string, { derivados, escolhas }: Personagem): string {
  if (!derivados) return "";
  const { modificadores, bonusProficiencia, conjuracao } = derivados;
  switch (id) {
    case "clerigo-canalizar-divindade":
      return `Centelha 1d8${sinal(modificadores.sabedoria)}; CD ${conjuracao?.cd}.`;
    case "guerreiro-retomar-o-folego":
      return `recupera 1d10+${escolhas.nivel} PV.`;
    case "draconato-sopro":
      return `CD ${8 + modificadores.constituicao + bonusProficiencia}.`;
    case "resistencia-da-pedra":
      return `reduz 1d12${sinal(modificadores.constituicao)}.`;
    default:
      return "";
  }
}
