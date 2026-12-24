import { ATRIBUTOS, metros, nomeDoDano } from "./formato";
import type { Catalogo } from "./catalogo";
import { TERMOS } from "./termos";

export type Explicacao = { titulo: string; original?: string; linhas: string[] };

/**
 * `ref` é "tipo:id" (ex.: "magia:luz", "termo:ca"). Por tipo, e não por nome: a magia Luz
 * não abre a explicação da propriedade Leve.
 */
export function explicar(catalogo: Catalogo, ref: string): Explicacao | null {
  const [tipo, id] = [ref.slice(0, ref.indexOf(":")), ref.slice(ref.indexOf(":") + 1)];
  if (tipo === "termo") {
    const termo = TERMOS[id];
    return termo ? { titulo: termo[0], linhas: [termo[1]] } : null;
  }
  if (tipo === "atributo") {
    const atributo = ATRIBUTOS.find((a) => a.id === id);
    return atributo
      ? { titulo: atributo.nome, linhas: [`Vale para ${atributo.para}.`, TERMOS.modificador[1]] }
      : null;
  }
  const colecao = {
    magia: catalogo.magias,
    arma: catalogo.armas,
    armadura: catalogo.armaduras,
    item: catalogo.itens,
    condicao: catalogo.condicoes,
    pericia: catalogo.pericias,
    caracteristica: catalogo.caracteristicas,
    talento: catalogo.talentos,
    maestria: catalogo.maestrias,
    especie: catalogo.especies,
    classe: catalogo.classes,
    antecedente: catalogo.antecedentes,
  }[tipo];
  const achado = colecao?.get(id);
  if (!achado) return null;
  const linhas = [achado.resumo];

  const magia = tipo === "magia" ? catalogo.magias.get(id) : undefined;
  if (magia) {
    linhas.push(
      [
        magia.circulo ? `${magia.circulo}º círculo` : "Truque",
        `tempo: ${magia.tempoConjuracao}`,
        `alcance: ${magia.alcance}`,
        `duração: ${magia.duracao}${magia.concentracao ? " (concentração)" : ""}`,
      ].join(" · "),
    );
  }
  const arma = tipo === "arma" ? catalogo.armas.get(id) : undefined;
  if (arma) {
    const maestria = catalogo.maestrias.get(arma.maestriaId);
    linhas.push(
      `Dano ${arma.dano} ${nomeDoDano(arma.tipoDano)}.` +
        (arma.alcance
          ? ` Alcance ${metros(arma.alcance.normalMetros)}; com desvantagem até ${metros(arma.alcance.longoMetros)}.`
          : ""),
    );
    if (maestria) linhas.push(`Maestria ${maestria.nome}: ${maestria.resumo}`);
  }
  if ("descricao" in achado && achado.descricao !== achado.resumo) linhas.push(achado.descricao);
  return { titulo: achado.nome, original: achado.nomeOriginal, linhas };
}
