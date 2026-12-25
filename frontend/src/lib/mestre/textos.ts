/** Os textos longos da aventura, cortados para dar para ler de relance. */

/** As notas trazem assuntos marcados em maiúsculas ("MEDALHÃO:", "SE DOIS... CAÍREM:"). */
export function paragrafosDasNotas(notas: string): { titulo: string; texto: string }[] {
  const CORTE = /(?<=[.!?”")] )(?=(?:(?:O|A|OS|AS|SE) )?[A-ZÀ-Ý]{4,}[ :(.,])/u;
  return notas
    .split(CORTE)
    .map((parte) => parte.trim())
    .filter(Boolean)
    .map((parte) => {
      const titulo = /^(?:[A-ZÀ-Ý]{1,}[ ]?)*[A-ZÀ-Ý]{4,}(?: [A-ZÀ-Ý]+)*(?=[ :(.,])/u.exec(parte);
      return titulo
        ? { titulo: titulo[0].trim(), texto: parte.slice(titulo[0].length).replace(/^[:.]/, "") }
        : { titulo: "", texto: parte };
    });
}

export type Secao = { titulo: string; corpo: string };

/** O roteiro cortado nos títulos "##". */
export function secoesDoRoteiro(texto: string): Secao[] {
  return texto
    .split(/^## /m)
    .slice(1)
    .map((parte) => {
      const fim = parte.indexOf("\n");
      return { titulo: parte.slice(0, fim).trim(), corpo: parte.slice(fim + 1).trim() };
    });
}

const semMarcas = (texto: string) => texto.replace(/^> ?/gm, "").replace(/\s+/g, " ");

/**
 * A parte do roteiro de uma sala: a que traz o mesmo texto de leitura. Na última sala, vão
 * junto os finais.
 */
export function roteiroDaSala(secoes: Secao[], textoLeitura: string, ultima: boolean): Secao[] {
  const comeco = semMarcas(textoLeitura).slice(0, 50);
  const achadas = secoes.filter((s) => semMarcas(s.corpo).includes(comeco));
  return ultima ? [...achadas, ...secoes.filter((s) => /finais/i.test(s.titulo))] : achadas;
}
