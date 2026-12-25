/** Os dados de uma magia, como o app e o papel mostram. */
import type { Derivados, Magia } from "@/lib/api/tipos";
import { lerDados, sinal, type Rolavel } from "./formato";

/** O dado de `dano` é de um projétil só: a magia lança vários. */
const DARDOS: Record<string, number> = { "misseis-magicos": 3 };

export function dadosDaMagia(magia: Magia, derivados: Derivados) {
  const conjuracao = derivados.conjuracao;
  const somaModificador = /modificador/i.test(magia.descricao);
  const modificador = conjuracao ? derivados.modificadores[conjuracao.atributo] : 0;
  const dano = magia.dano ? lerDados(magia.dano) : null;
  const dardos: number | undefined = DARDOS[magia.id];
  const todos: Rolavel | null =
    dano && dardos
      ? {
          quantidade: dano.quantidade * dardos,
          faces: dano.faces,
          modificador: dano.modificador * dardos,
        }
      : null;
  const cura = magia.cura ? lerDados(magia.cura) : null;
  const curaTotal: Rolavel | null = cura && {
    ...cura,
    modificador: cura.modificador + (somaModificador ? modificador : 0),
  };
  return { dano, dardos, todos, curaTotal };
}

/** O que se rola contra o alvo, com o número de quem conjura. Vazio: a magia não pede nada. */
export function testeDaMagia(magia: Magia, { cd, bonusAtaque }: { cd: number; bonusAtaque: number }) {
  const ataque = /ataques? mágicos?( à distância| corpo a corpo)?/i.exec(magia.descricao);
  const salvaguarda =
    /salvaguardas? de (Força|Destreza|Constituição|Inteligência|Sabedoria|Carisma)/.exec(
      magia.descricao,
    );
  const testes = [
    ataque && `Ataque mágico${ataque[1] ?? ""} ${sinal(bonusAtaque)}`,
    salvaguarda && `Salvaguarda de ${salvaguarda[1]} CD ${cd}`,
  ].filter(Boolean);
  if (!testes.length && /sua CD/.test(magia.descricao)) testes.push(`Sua CD: ${cd}`);
  return testes.join(" · ");
}
