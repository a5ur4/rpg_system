/** Os dados de uma magia, como o app e o papel mostram. */
import type { ConjuracaoDerivada, Derivados, Magia } from "@/lib/api/tipos";
import { lerDados, nomeDoAtributo, sinal, type Rolavel } from "./formato";

/** O dado de `dano` é de um projétil só: a magia lança vários. */
const DARDOS: Record<string, number> = { "misseis-magicos": 3 };

/**
 * O atributo, a CD e o ataque desta magia nesta ficha: os de quem a deu (classe, espécie ou
 * talento). Nulo: ainda falta escolher o atributo. O app e o papel usam só esta conta.
 */
export function conjuracaoDaMagia(
  magia: Magia,
  derivados: Derivados | null,
): ConjuracaoDerivada | null {
  if (!derivados) return null;
  // Sem o mapa, a ficha foi calculada antes dele: vale o atributo principal.
  if (!derivados.conjuracaoDasMagias) return derivados.conjuracao;
  return derivados.conjuracaoDasMagias[magia.id] ?? null;
}

/** O nome do atributo, só quando não é o principal da ficha. */
export function outroAtributo(conjuracao: ConjuracaoDerivada | null, derivados: Derivados): string {
  return conjuracao && conjuracao.atributo !== derivados.conjuracao?.atributo
    ? nomeDoAtributo(conjuracao.atributo)
    : "";
}

export function dadosDaMagia(magia: Magia, derivados: Derivados) {
  const conjuracao = conjuracaoDaMagia(magia, derivados);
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
  /** A cura soma um modificador que a ficha ainda não sabe qual é. */
  const faltaModificador = !!cura && somaModificador && !conjuracao;
  return { dano, dardos, todos, curaTotal, faltaModificador };
}

/** O que se rola contra o alvo, com o número de quem conjura. Vazio: a magia não pede nada. */
export function testeDaMagia(magia: Magia, conjuracao: ConjuracaoDerivada | null) {
  const ataque = /ataques? mágicos?( à distância| corpo a corpo)?/i.exec(magia.descricao);
  const salvaguarda =
    /salvaguardas? de (Força|Destreza|Constituição|Inteligência|Sabedoria|Carisma)/.exec(
      magia.descricao,
    );
  const falta = "(falta escolher o atributo)";
  const bonus = conjuracao ? sinal(conjuracao.bonusAtaque) : falta;
  const cd = conjuracao ? conjuracao.cd : falta;
  const testes = [
    ataque && `Ataque mágico${ataque[1] ?? ""} ${bonus}`,
    salvaguarda && `Salvaguarda de ${salvaguarda[1]} CD ${cd}`,
  ].filter(Boolean);
  if (!testes.length && /sua CD/.test(magia.descricao)) testes.push(`Sua CD: ${cd}`);
  return testes.join(" · ");
}
