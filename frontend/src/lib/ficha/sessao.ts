/** Contas do que sobra durante a sessão. Os totais vêm do servidor. */
import type {
  Ataque,
  Derivados,
  EstadoSessao,
  ItemInventario,
  Personagem,
  UsoHabilidade,
} from "@/lib/api/tipos";
import type { Catalogo } from "./catalogo";

export function espacos(derivados: Derivados, estado: EstadoSessao) {
  return derivados.espacosMagia.map((e) => {
    const gastos = estado.espacosMagiaGastos.find((g) => g.circulo === e.circulo)?.gastos ?? 0;
    return { circulo: e.circulo, total: e.total, livres: e.total - gastos };
  });
}

export type UsoLivre = UsoHabilidade & { livres: number };

export function usos(derivados: Derivados, estado: EstadoSessao): UsoLivre[] {
  return derivados.usos.map((u) => ({ ...u, livres: u.maximo - (estado.usosGastos[u.id] ?? 0) }));
}

/** O uso que conjura essa magia sem gastar espaço, se houver. */
export function usoGratis(
  catalogo: Catalogo,
  derivados: Derivados,
  estado: EstadoSessao,
  magiaId: string,
): UsoLivre | undefined {
  const nome = `${catalogo.magias.get(magiaId)?.nome} sem gastar espaço`;
  return usos(derivados, estado).find((u) => u.nome === nome);
}

export function magiasDe(catalogo: Catalogo, { escolhas, derivados }: Personagem) {
  const concedidas = derivados?.magiasConcedidas ?? [];
  const todas = [...new Set([...escolhas.truques, ...escolhas.magias, ...concedidas])].filter(
    (id) => catalogo.magias.has(id),
  );
  return {
    truques: todas.filter((id) => catalogo.magias.get(id)!.circulo === 0),
    preparadas: todas.filter((id) => catalogo.magias.get(id)!.circulo > 0),
    /** No grimório, sem preparar: só as de ritual dão para conjurar. */
    grimorio: escolhas.grimorio.filter((id) => !todas.includes(id) && catalogo.magias.has(id)),
  };
}

/** A armadura vestida que dá desvantagem em Furtividade, se houver. */
export function armaduraBarulhenta(catalogo: Catalogo, inventario: ItemInventario[]) {
  return inventario
    .filter((i) => i.equipado && i.itemId)
    .map((i) => catalogo.armaduras.get(i.itemId!))
    .find((a) => a?.desvantagemFurtividade);
}

export type AtaqueDaFicha = {
  ataque: Ataque;
  armaId: string;
  item: ItemInventario | undefined;
};

/** Todas as armas calculadas, com o item da mochila (se ainda estiver lá). */
export function ataquesDe(
  catalogo: Catalogo,
  derivados: Derivados,
  inventario: ItemInventario[],
): AtaqueDaFicha[] {
  const comItem = (ataque: Ataque) => {
    const armaId = [...catalogo.armas.values()].find((a) => a.nome === ataque.nome)?.id ?? "";
    return { ataque, armaId, item: inventario.find((i) => i.itemId === armaId) };
  };
  // As armas do começo aparecem sempre; as outras, quando entram na mochila.
  return [
    ...derivados.ataques.map(comItem),
    ...derivados.ataquesOutrasArmas.map(comItem).filter((a) => a.item?.quantidade),
  ];
}

export function temArmadura(catalogo: Catalogo, inventario: ItemInventario[]): boolean {
  return inventario.some((i) => {
    const armadura = i.equipado && i.itemId ? catalogo.armaduras.get(i.itemId) : undefined;
    return !!armadura && armadura.categoria !== "escudo";
  });
}
