/** Os dados de uma magia, como o app e o papel mostram. */
import type { Derivados, Magia } from "@/lib/api/tipos";
import { lerDados, type Rolavel } from "./formato";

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
