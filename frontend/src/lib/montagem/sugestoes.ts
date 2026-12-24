/**
 * Para quem cada opção é indicada e o que sugerir a quem nunca jogou. São só preferências:
 * toda sugestão passa pelo cálculo do servidor como qualquer escolha.
 */
import type { Atributo, EscolhasPersonagem, ListaMagia, Previa } from "@/lib/api/tipos";
import type { Catalogo } from "@/lib/ficha/catalogo";
import { ehEscudo, maosDaArma } from "@/lib/ficha/maos";
import {
  gruposDe,
  talentosDe,
  trocarAntecedente,
  trocarEspecie,
  SEM_BONUS,
  type PassoId,
} from "./passos";

export const PARA_QUEM: Record<string, string> = {
  barbaro: "quem quer lutar de perto sem pensar muito",
  clerigo: "quem gosta de ajudar o grupo e também usar magia",
  guerreiro: "quem está mais inseguro: é forte e simples",
  ladino: "quem gosta de esperteza, furtividade e armadilhas",
  mago: "quem gosta de ler regras e ter muitas opções",
  patrulheiro: "quem quer atirar de longe e explorar a natureza",

  anao: "quem quer aguentar mais dano",
  draconato: "quem quer soprar fogo (ou gelo, ou raio) como um dragão",
  elfo: "quem gosta de sentidos aguçados e um pouco de magia",
  gnomo: "quem quer resistir a magias com bom humor",
  golias: "quem quer ser grande e forte",
  halfling: "quem gosta de ser pequeno, sortudo e sorrateiro",
  humano: "quem quer a opção mais flexível",
  orc: "quem quer ser difícil de derrubar",
  tiferino: "quem quer um visual marcante e magia",

  acolito: "quem serviu num templo: bom para clérigo",
  criminoso: "quem viveu nas sombras: bom para ladino e patrulheiro",
  sabio: "quem estudou muito: bom para mago",
  soldado: "quem lutou num exército: bom para guerreiro e bárbaro",
};

type Sugestao = {
  especie: string;
  antecedente: string;
  /** Ids preferidos de qualquer lista (perícias, opções, magias, armas), em ordem. */
  preferidas: string[];
  atributoDeMagia: Atributo;
  arma: string;
  porqueDaArma: string;
};

export const SUGESTOES: Record<string, Sugestao> = {
  barbaro: {
    especie: "orc",
    antecedente: "soldado",
    preferidas: [
      "percepcao",
      "sobrevivencia",
      "atletismo",
      "natureza",
      "machado-grande",
      "machadinha",
      "kit-de-jogo-dados",
    ],
    atributoDeMagia: "sabedoria",
    arma: "machado-grande",
    porqueDaArma: "é o golpe mais forte que você tem de perto.",
  },
  clerigo: {
    especie: "anao",
    antecedente: "acolito",
    preferidas: [
      "medicina",
      "persuasao",
      "intuicao",
      "protetor",
      "chama-sagrada",
      "orientacao",
      "poupar-os-moribundos",
      "luz",
      "remendar",
      "taumaturgia",
      "bencao",
      "palavra-curativa",
      "raio-guiador",
      "escudo-da-fe",
      "comando",
      "curar-ferimentos",
      "santuario",
    ],
    atributoDeMagia: "sabedoria",
    arma: "maca",
    porqueDaArma: "usa uma mão só e deixa a outra para o escudo.",
  },
  guerreiro: {
    especie: "draconato",
    antecedente: "soldado",
    preferidas: [
      "percepcao",
      "historia",
      "sobrevivencia",
      "atletismo",
      "defesa",
      "dragao-ouro",
      "espada-grande",
      "mangual",
      "azagaia",
      "kit-de-jogo-baralho",
    ],
    atributoDeMagia: "inteligencia",
    arma: "espada-grande",
    porqueDaArma: "causa muito dano e é simples de usar.",
  },
  ladino: {
    especie: "halfling",
    antecedente: "criminoso",
    preferidas: [
      "percepcao",
      "acrobacia",
      "intuicao",
      "investigacao",
      "furtividade",
      "espada-curta",
      "arco-curto",
    ],
    atributoDeMagia: "carisma",
    arma: "arco-curto",
    porqueDaArma: "ataca de longe e aproveita o Ataque Furtivo sem se arriscar.",
  },
  mago: {
    especie: "humano",
    antecedente: "sabio",
    preferidas: [
      "investigacao",
      "religiao",
      "percepcao",
      "arcanismo",
      "alerta",
      "intuicao",
      "raio-de-fogo",
      "luz",
      "maos-magicas",
      "raio-de-gelo",
      "ilusao-menor",
      "misseis-magicos",
      "armadura-arcana",
      "escudo-arcano",
      "maos-flamejantes",
      "onda-trovejante",
      "queda-suave",
      "sono",
      "graxa",
      "detectar-magia",
      "compreender-idiomas",
    ],
    atributoDeMagia: "inteligencia",
    arma: "bordao",
    porqueDaArma: "o bordão também serve de foco para as suas magias.",
  },
  patrulheiro: {
    especie: "elfo",
    antecedente: "criminoso",
    preferidas: [
      "percepcao",
      "sobrevivencia",
      "intuicao",
      "natureza",
      "elfo-silvestre",
      "arqueria",
      "arco-longo",
      "cimitarra",
      "curar-ferimentos",
      "bom-fruto",
      "salto",
    ],
    atributoDeMagia: "sabedoria",
    arma: "arco-longo",
    porqueDaArma: "ataca de longe, e a sua Arqueria deixa a pontaria melhor.",
  },
};

export function escolher(
  opcoes: string[],
  quantidade: number,
  preferidas: string[],
  excluir: Set<string> = new Set(),
): string[] {
  const livres = opcoes.filter((o) => !excluir.has(o));
  const ordem = [...preferidas.filter((p) => livres.includes(p)), ...livres];
  return [...new Set(ordem)].slice(0, Math.max(0, quantidade));
}

function responderGrupos(
  catalogo: Catalogo,
  escolhas: EscolhasPersonagem,
  passo: PassoId,
  preferidas: string[],
  jaTem: Set<string> = new Set(),
): EscolhasPersonagem {
  let atual = escolhas;
  // Duas voltas: um talento escolhido pode abrir outra pergunta.
  for (let volta = 0; volta < 2; volta++) {
    for (const { grupo, passo: onde } of gruposDe(catalogo, atual)) {
      if (onde !== passo || (volta === 1 && atual.opcoes[grupo.id]?.length)) continue;
      const ids = escolher(
        grupo.opcoes.map((o) => o.id),
        grupo.quantidade,
        preferidas,
        grupo.id.endsWith("-especializacao") ? new Set() : jaTem,
      );
      if (!grupo.id.endsWith("-especializacao")) ids.forEach((id) => jaTem.add(id));
      atual = { ...atual, opcoes: { ...atual.opcoes, [grupo.id]: ids } };
    }
  }
  return atual;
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

export function totalDe(previa: Previa | null, campo: string, atuais: number): number {
  const falta = previa?.pendencias.find((p) => p.campo === campo)?.quantidade ?? 0;
  return atuais + falta;
}

function bonusSugerido(catalogo: Catalogo, escolhas: EscolhasPersonagem) {
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");
  if (!antecedente) return SEM_BONUS;
  const primario = catalogo.classes.get(escolhas.classeId ?? "")?.atributosPrimarios ?? [];
  const valor = (a: Atributo) => escolhas.atributosBase[a] ?? 0;
  const ordem = [...antecedente.atributos].sort(
    (a, b) =>
      Number(primario.includes(b)) - Number(primario.includes(a)) ||
      Number(b === "constituicao") - Number(a === "constituicao") ||
      valor(b) - valor(a),
  );
  return { ...SEM_BONUS, [ordem[0]]: 2, [ordem[1]]: 1 };
}

/** O que começa na mão: a armadura, o escudo e o foco que o cálculo marcou, mais uma arma. */
export function equipadosSugeridos(
  catalogo: Catalogo,
  escolhas: EscolhasPersonagem,
  previa: Previa,
): string[] {
  const marcados = previa.inventario.filter((i) => i.equipado && i.itemId).map((i) => i.itemId!);
  const semArma = marcados.filter((id) => !catalogo.armas.has(id));
  const escudo = semArma.some((id) => ehEscudo(catalogo, id));
  const preferida = SUGESTOES[escolhas.classeId ?? ""]?.arma;
  const cabe =
    previa.inventario.some((i) => i.itemId === preferida) &&
    !(escudo && maosDaArma(catalogo, preferida!) > 1);
  const arma = cabe ? preferida : marcados.find((id) => catalogo.armas.has(id));
  return arma ? [...semArma, arma] : semArma;
}

/** Preenche o passo com a sugestão. `previa` precisa ser a das escolhas atuais. */
export function sugerir(
  passo: PassoId,
  catalogo: Catalogo,
  escolhas: EscolhasPersonagem,
  previa: Previa | null,
): EscolhasPersonagem {
  const sugestao = SUGESTOES[escolhas.classeId ?? ""];
  if (!sugestao) return escolhas;
  const preferidas = [...sugestao.preferidas, sugestao.atributoDeMagia];
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");

  switch (passo) {
    case "classe":
      return responderGrupos(catalogo, escolhas, "classe", preferidas);
    case "especie": {
      const nova = trocarEspecie(catalogo, escolhas, sugestao.especie);
      const especie = catalogo.especies.get(sugestao.especie)!;
      return responderGrupos(
        catalogo,
        { ...nova, tamanho: especie.tamanhos.includes("medio") ? "medio" : especie.tamanhos[0] },
        "especie",
        preferidas,
      );
    }
    case "antecedente":
      return responderGrupos(
        catalogo,
        trocarAntecedente(catalogo, escolhas, sugestao.antecedente),
        "antecedente",
        preferidas,
      );
    case "atributos": {
      const base = catalogo.regras.atributos.sugestoes.find(
        (s) => s.classeId === escolhas.classeId,
      )!.atributos;
      const nova = {
        ...escolhas,
        metodoAtributos: "conjunto-padrao" as const,
        atributosBase: { ...base },
      };
      return { ...nova, bonusAntecedente: bonusSugerido(catalogo, nova) };
    }
    case "pericias": {
      const classe = catalogo.classes.get(escolhas.classeId!)!;
      const jaTem = new Set<string>(antecedente?.pericias ?? []);
      const grupos = gruposDe(catalogo, escolhas)
        .filter((g) => g.passo === "pericias")
        .map((g) => g.grupo);
      const especializacao = grupos.filter((g) => g.id.endsWith("-especializacao"));
      // Quem tem menos opções escolhe primeiro: senão a classe leva todas as de um traço.
      const perguntas = [
        { id: "", opcoes: classe.pericias.opcoes, quantidade: classe.pericias.quantidade },
        ...grupos
          .filter((g) => !especializacao.includes(g))
          .map((g) => ({
            id: g.id,
            opcoes: g.opcoes.map((o) => o.id),
            quantidade: g.quantidade,
          })),
      ].sort((a, b) => a.opcoes.length - b.opcoes.length);
      let pericias: string[] = [];
      const opcoes = { ...escolhas.opcoes };
      for (const pergunta of perguntas) {
        const ids = escolher(pergunta.opcoes, pergunta.quantidade, preferidas, jaTem);
        ids.forEach((id) => jaTem.add(id));
        if (pergunta.id) opcoes[pergunta.id] = ids;
        else pericias = ids;
      }
      // A especialização depende das anteriores.
      for (const grupo of especializacao) {
        opcoes[grupo.id] = escolher(
          grupo.opcoes.map((o) => o.id).filter((id) => jaTem.has(id)),
          grupo.quantidade,
          preferidas,
        );
      }
      return { ...escolhas, pericias, opcoes };
    }
    case "equipamento": {
      const nova = {
        ...escolhas,
        equipamentoClasse: "a",
        equipamentoAntecedente: "a",
        equipados: [],
      };
      const classe = catalogo.classes.get(escolhas.classeId!)!;
      const quantas = classe.niveis.filter((n) => n.nivel <= escolhas.nivel).at(-1)?.maestriasArma;
      const itens = [
        ...(classe.equipamentoInicial.find((o) => o.id === "a")?.itens ?? []),
        ...(antecedente?.equipamento.find((o) => o.id === "a")?.itens ?? []),
      ];
      const armas = itens.map((i) => i.itemId).filter((id) => catalogo.armas.has(id));
      return { ...nova, maestriasArma: escolher(armas, quantas ?? 0, preferidas) };
    }
    case "magias": {
      let nova = responderGrupos(catalogo, escolhas, "magias", [sugestao.atributoDeMagia]);
      const listas = listasDeMagia(catalogo, nova);
      const concedidas = new Set(previa?.derivados?.magiasConcedidas ?? []);
      const nivel = catalogo.classes
        .get(nova.classeId!)
        ?.niveis.filter((n) => n.nivel <= nova.nivel)
        .at(-1);
      const ids = (l: ListaMagia[], circulo: number) =>
        magiasDaLista(catalogo, l, circulo).map((m) => m.id);
      nova = {
        ...nova,
        truques: escolher(
          ids(listas.truques, 0),
          totalDe(previa, "truques", nova.truques.length),
          preferidas,
          concedidas,
        ),
      };
      const grimorio = nivel?.magiasGrimorio
        ? escolher(ids(["mago"], 1), nivel.magiasGrimorio, preferidas)
        : [];
      const total = totalDe(previa, "magias", nova.magias.length);
      const daClasse = escolher(
        grimorio.length ? grimorio : ids(listas.daClasse, 1),
        Math.min(total, nivel?.magiasPreparadas ?? 0),
        preferidas,
        concedidas,
      );
      const resto = escolher(
        ids(listas.deTalento, 1),
        total - daClasse.length,
        preferidas,
        new Set([...concedidas, ...daClasse]),
      );
      return { ...nova, grimorio, magias: [...daClasse, ...resto] };
    }
    default:
      return escolhas;
  }
}
