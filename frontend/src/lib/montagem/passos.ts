/**
 * Que perguntas a montagem faz, e em que passo. Só organiza o que está nas regras: quem
 * confere quantidades e legalidade é a rota de cálculo da API.
 */
import type { EscolhasPersonagem, GrupoEscolha, ListaMagia, VagaMagia } from "@/lib/api/tipos";
import type { Catalogo } from "@/lib/ficha/catalogo";

export const PASSOS = [
  { id: "classe", nome: "Classe" },
  { id: "especie", nome: "Espécie" },
  { id: "antecedente", nome: "Antecedente" },
  { id: "atributos", nome: "Atributos" },
  { id: "pericias", nome: "Perícias" },
  { id: "equipamento", nome: "Equipamento" },
  { id: "magias", nome: "Magias" },
  { id: "identidade", nome: "Nome e retrato" },
  { id: "revisao", nome: "Revisão" },
] as const;

export type PassoId = (typeof PASSOS)[number]["id"];

export type Origem = "classe" | "especie" | "antecedente" | "talento";

export type GrupoDaFicha = {
  grupo: GrupoEscolha;
  origem: Origem;
  /** Nome de quem pede a escolha (traço, característica, talento). */
  fonte: string;
  passo: PassoId;
};

const DE_PERICIA = /-(pericia|proficiencia|especializacao)$/;

export function caracteristicasDaClasse(catalogo: Catalogo, escolhas: EscolhasPersonagem) {
  return (
    catalogo.classes
      .get(escolhas.classeId ?? "")
      ?.niveis.filter((n) => n.nivel <= escolhas.nivel)
      .flatMap((n) => n.caracteristicas) ?? []
  );
}

export function talentosDe(catalogo: Catalogo, escolhas: EscolhasPersonagem): string[] {
  const doAntecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "")?.talentoId;
  const escolhidos = Object.entries(escolhas.opcoes)
    .filter(([grupo]) => /-(talento|estilo)$/.test(grupo))
    .flatMap(([, ids]) => ids);
  return [...new Set([doAntecedente, ...escolhidos])].filter(
    (id): id is string => !!id && catalogo.talentos.has(id),
  );
}

export function gruposDe(catalogo: Catalogo, escolhas: EscolhasPersonagem): GrupoDaFicha[] {
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");
  const especie = catalogo.especies.get(escolhas.especieId ?? "");
  const donos = [
    ...(antecedente ? [{ origem: "antecedente" as const, dono: antecedente }] : []),
    ...(especie?.tracos ?? []).map((dono) => ({ origem: "especie" as const, dono })),
    ...caracteristicasDaClasse(catalogo, escolhas).map((dono) => ({
      origem: "classe" as const,
      dono,
    })),
    ...talentosDe(catalogo, escolhas).map((id) => ({
      origem: "talento" as const,
      dono: catalogo.talentos.get(id)!,
    })),
  ];
  return donos.flatMap(({ origem, dono }) =>
    dono.escolhas.map((grupo) => ({
      grupo,
      origem,
      fonte: dono.nome,
      passo: DE_PERICIA.test(grupo.id) ? "pericias" : origem === "talento" ? "magias" : origem,
    })),
  );
}

export function temMagias(catalogo: Catalogo, escolhas: EscolhasPersonagem): boolean {
  const niveis = catalogo.classes
    .get(escolhas.classeId ?? "")
    ?.niveis.filter((n) => n.nivel <= escolhas.nivel);
  return (
    !!niveis?.some((n) => n.truques || n.magiasPreparadas) ||
    talentosDe(catalogo, escolhas).some((t) => t.startsWith("iniciado-em-magia-")) ||
    Object.values(escolhas.opcoes).flat().includes("guerreiro-druidico")
  );
}

const CAMPOS: Record<string, PassoId> = {
  nome: "identidade",
  classeId: "classe",
  especieId: "especie",
  tamanho: "especie",
  antecedenteId: "antecedente",
  metodoAtributos: "atributos",
  atributosBase: "atributos",
  bonusAntecedente: "atributos",
  pericias: "pericias",
  especializacoes: "pericias",
  equipamentoClasse: "equipamento",
  equipamentoAntecedente: "equipamento",
  maestriasArma: "equipamento",
  equipados: "equipamento",
  truques: "magias",
  magias: "magias",
  grimorio: "magias",
};

/** Onde se corrige um erro ou pendência do servidor. */
export function passoDoCampo(campo: string, grupos: GrupoDaFicha[]): PassoId {
  if (campo.startsWith("opcoes.")) {
    const id = campo.slice("opcoes.".length);
    return grupos.find((g) => g.grupo.id === id)?.passo ?? "classe";
  }
  return CAMPOS[campo] ?? "revisao";
}

/** O que a classe e o talento deixam escolher: cada lista de magias envolvida. */
export function listasDeMagia(catalogo: Catalogo, escolhas: EscolhasPersonagem) {
  const classe = catalogo.classes.get(escolhas.classeId ?? "");
  const daClasse: ListaMagia[] = classe?.niveis.some((n) => n.truques || n.magiasPreparadas)
    ? [classe.id as ListaMagia]
    : [];
  const deTalento = talentosDe(catalogo, escolhas)
    .filter((t) => t.startsWith("iniciado-em-magia-"))
    .map((t) => t.replace("iniciado-em-magia-", "") as ListaMagia);
  const druidico: ListaMagia[] = Object.values(escolhas.opcoes).flat().includes("guerreiro-druidico")
    ? ["druida"]
    : [];
  return { daClasse, deTalento, truques: [...daClasse, ...deTalento, ...druidico] };
}

export function magiasDaLista(catalogo: Catalogo, listas: ListaMagia[], circulo: number) {
  return catalogo.regras.magias.filter(
    (m) => m.circulo === circulo && m.classes.some((c) => listas.includes(c)),
  );
}

/**
 * As magias marcadas que não cabem em nenhuma vaga da prévia: a mesma sobra que a API acusa.
 * Uma magia de duas listas ocupa a vaga de qualquer uma (caminhos aumentantes, como lá).
 * Com `grimorio` (mago), a vaga de 1º círculo da classe só aceita as que estão nele.
 */
export function magiasQueSobram(
  catalogo: Catalogo,
  marcadas: string[],
  vagas: VagaMagia[],
  grimorio: string[] | null = null,
): string[] {
  const unidades = vagas.flatMap((v) => Array<VagaMagia>(v.quantidade).fill(v));
  const donas = new Map<number, string>();
  function encaixar(id: string, vistas: Set<number>): boolean {
    const listas = catalogo.magias.get(id)?.classes ?? [];
    for (const [i, { lista, circulo, talento }] of unidades.entries()) {
      if (vistas.has(i) || !listas.includes(lista)) continue;
      if (grimorio && circulo > 0 && !talento && !grimorio.includes(id)) continue;
      vistas.add(i);
      const dona = donas.get(i);
      if (dona === undefined || encaixar(dona, vistas)) {
        donas.set(i, id);
        return true;
      }
    }
    return false;
  }
  return marcadas.filter((id) => !encaixar(id, new Set()));
}

/**
 * Tira o que deixou de valer (trocou de classe, espécie, antecedente...): respostas de
 * perguntas que sumiram e magias de listas que a ficha não tem mais.
 */
export function podar(catalogo: Catalogo, escolhas: EscolhasPersonagem): EscolhasPersonagem {
  let atual = escolhas;
  // Duas voltas: um grupo de talento some depois que o grupo que dava o talento some.
  for (let volta = 0; volta < 2; volta++) {
    const validos = new Set(gruposDe(catalogo, atual).map((g) => g.grupo.id));
    atual = {
      ...atual,
      opcoes: Object.fromEntries(Object.entries(atual.opcoes).filter(([id]) => validos.has(id))),
    };
  }
  const listas = listasDeMagia(catalogo, atual);
  const validas = (ids: string[], doCirculo: ListaMagia[], circulo: number) => {
    const possiveis = new Set(magiasDaLista(catalogo, doCirculo, circulo).map((m) => m.id));
    return ids.filter((id) => possiveis.has(id));
  };
  const temGrimorio = catalogo.classes
    .get(atual.classeId ?? "")
    ?.niveis.some((n) => n.magiasGrimorio);
  return {
    ...atual,
    truques: validas(atual.truques, listas.truques, 0),
    magias: validas(atual.magias, [...listas.daClasse, ...listas.deTalento], 1),
    grimorio: temGrimorio ? atual.grimorio : [],
  };
}

export function trocarClasse(
  catalogo: Catalogo,
  escolhas: EscolhasPersonagem,
  classeId: string,
): EscolhasPersonagem {
  if (classeId === escolhas.classeId) return escolhas;
  return podar(catalogo, {
    ...escolhas,
    classeId,
    pericias: [],
    maestriasArma: [],
    truques: [],
    magias: [],
    grimorio: [],
    equipamentoClasse: null,
    equipados: [],
  });
}

export function trocarEspecie(
  catalogo: Catalogo,
  escolhas: EscolhasPersonagem,
  especieId: string,
): EscolhasPersonagem {
  if (especieId === escolhas.especieId) return escolhas;
  const especie = catalogo.especies.get(especieId);
  return podar(catalogo, {
    ...escolhas,
    especieId,
    tamanho: especie && especie.tamanhos.length === 1 ? especie.tamanhos[0] : null,
  });
}

export const SEM_BONUS = {
  forca: 0,
  destreza: 0,
  constituicao: 0,
  inteligencia: 0,
  sabedoria: 0,
  carisma: 0,
};

export function trocarAntecedente(
  catalogo: Catalogo,
  escolhas: EscolhasPersonagem,
  antecedenteId: string,
): EscolhasPersonagem {
  if (antecedenteId === escolhas.antecedenteId) return escolhas;
  return podar(catalogo, {
    ...escolhas,
    antecedenteId,
    bonusAntecedente: SEM_BONUS,
    equipamentoAntecedente: null,
    equipados: [],
  });
}

export function escolhasVazias(): EscolhasPersonagem {
  return {
    nome: "",
    nivel: 2,
    especieId: null,
    tamanho: null,
    classeId: null,
    antecedenteId: null,
    metodoAtributos: "conjunto-padrao",
    atributosBase: {
      forca: null,
      destreza: null,
      constituicao: null,
      inteligencia: null,
      sabedoria: null,
      carisma: null,
    },
    bonusAntecedente: SEM_BONUS,
    pericias: [],
    especializacoes: [],
    talentos: [],
    opcoes: {},
    truques: [],
    magias: [],
    grimorio: [],
    maestriasArma: [],
    equipamentoClasse: null,
    equipamentoAntecedente: null,
    equipados: [],
    detalhes: {
      aparencia: "",
      conceito: "",
      dificuldade: null,
      motivacao: "",
      noSeuTurno: [],
      papel: "",
      tracos: [],
      vinculo: "",
    },
  };
}
