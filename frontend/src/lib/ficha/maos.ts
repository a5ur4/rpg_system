/**
 * Quem tem duas mãos segura um escudo e uma arma de uma mão, duas armas de uma mão ou uma
 * arma de duas mãos. Só organiza o que está equipado; os números vêm do servidor.
 */
import type { ItemInventario } from "@/lib/api/tipos";
import type { Catalogo } from "./catalogo";

export function ehEscudo(catalogo: Catalogo, itemId: string | null): boolean {
  return !!itemId && catalogo.armaduras.get(itemId)?.categoria === "escudo";
}

export function maosDaArma(catalogo: Catalogo, itemId: string): number {
  return catalogo.armas.get(itemId)?.propriedades.includes("duas-maos") ? 2 : 1;
}

/** Mais coisas "na mão" do que há mãos: estão à mão, uma por vez (ex.: espada e arco). */
export function maosDemais(catalogo: Catalogo, inventario: ItemInventario[]): boolean {
  const ocupadas = inventario
    .filter((i) => i.equipado && i.quantidade && i.itemId)
    .reduce((soma, i) => {
      if (ehEscudo(catalogo, i.itemId)) return soma + 1;
      return catalogo.armas.has(i.itemId!) ? soma + maosDaArma(catalogo, i.itemId!) : soma;
    }, 0);
  return ocupadas > 2;
}

/** As armas que precisam ser guardadas para uma mão segurar o escudo. */
export function guardarParaOEscudo(
  catalogo: Catalogo,
  inventario: ItemInventario[],
): ItemInventario[] {
  let ocupadas = 1;
  return inventario.filter((i) => {
    if (!i.equipado || !i.itemId || !catalogo.armas.has(i.itemId)) return false;
    const maos = maosDaArma(catalogo, i.itemId);
    if (ocupadas + maos > 2) return true;
    ocupadas += maos;
    return false;
  });
}

/** O escudo conta na CA da ficha se estava equipado quando ela foi calculada. */
export function escudoNaCa(equipados: string[], itemId: string): boolean {
  return !equipados.length || equipados.includes(itemId);
}

export type Troca =
  | { erro: string; guardar?: undefined }
  | { erro?: undefined; guardar: ItemInventario[] };

/** O que precisa sair da mão para `arma` entrar, ou por que não dá. */
export function empunhar(
  catalogo: Catalogo,
  inventario: ItemInventario[],
  arma: ItemInventario,
): Troca {
  const precisa = maosDaArma(catalogo, arma.itemId ?? "");
  const comEscudo = inventario.some((i) => i.equipado && ehEscudo(catalogo, i.itemId));
  const livres = comEscudo ? 1 : 2;
  if (precisa > livres) {
    return {
      erro: "Essa arma usa as duas mãos, e uma delas está no escudo. Peça ao mestre se quiser largar o escudo.",
    };
  }
  const naMao = inventario.filter(
    (i) => i.equipado && i !== arma && i.itemId && catalogo.armas.has(i.itemId),
  );
  let ocupadas = naMao.reduce((soma, i) => soma + maosDaArma(catalogo, i.itemId!), precisa);
  const guardar: ItemInventario[] = [];
  for (const item of naMao) {
    if (ocupadas <= livres) break;
    guardar.push(item);
    ocupadas -= maosDaArma(catalogo, item.itemId!);
  }
  return { guardar };
}
