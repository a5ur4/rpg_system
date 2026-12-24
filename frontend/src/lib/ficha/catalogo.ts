import type {
  Antecedente,
  Arma,
  Armadura,
  Caracteristica,
  Classe,
  Condicao,
  Especie,
  Item,
  Maestria,
  Magia,
  Pericia,
  Regras,
  Talento,
} from "@/lib/api/tipos";

function indice<T extends { id: string }>(lista: T[]): Map<string, T> {
  return new Map(lista.map((x) => [x.id, x]));
}

export type Catalogo = {
  regras: Regras;
  classes: Map<string, Classe>;
  especies: Map<string, Especie>;
  antecedentes: Map<string, Antecedente>;
  talentos: Map<string, Talento>;
  pericias: Map<string, Pericia>;
  magias: Map<string, Magia>;
  armas: Map<string, Arma>;
  armaduras: Map<string, Armadura>;
  itens: Map<string, Item>;
  condicoes: Map<string, Condicao>;
  maestrias: Map<string, Maestria>;
  /** Traços de espécie, características de classe e opções de escolha. */
  caracteristicas: Map<string, Caracteristica>;
};

export function montarCatalogo(regras: Regras): Catalogo {
  const caracteristicas = [
    ...regras.especies.flatMap((e) => e.tracos),
    ...regras.classes.flatMap((c) => c.niveis.flatMap((n) => n.caracteristicas)),
  ];
  return {
    regras,
    classes: indice(regras.classes),
    especies: indice(regras.especies),
    antecedentes: indice(regras.antecedentes),
    talentos: indice(regras.talentos),
    pericias: indice(regras.pericias),
    magias: indice(regras.magias),
    armas: indice(regras.armas),
    armaduras: indice(regras.armaduras),
    itens: indice(regras.itens),
    condicoes: indice(regras.condicoes),
    maestrias: indice(regras.maestrias),
    caracteristicas: indice(caracteristicas),
  };
}

export function nomeDeItem(catalogo: Catalogo, id: string): string {
  return (
    catalogo.armas.get(id)?.nome ??
    catalogo.armaduras.get(id)?.nome ??
    catalogo.itens.get(id)?.nome ??
    id
  );
}
