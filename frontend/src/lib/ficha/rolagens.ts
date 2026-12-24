/**
 * O que as condições fazem com cada teste de d20 (SRD 5.2.1; texto em
 * `content/rules/condicoes.json`). É uma sugestão já marcada: o jogador pode mudar.
 */
import type { Atributo, ModoRolagem } from "@/lib/api/tipos";
import type { Catalogo } from "./catalogo";

export type Teste =
  | { tipo: "ataque" | "iniciativa" | "morte"; atributo?: undefined }
  | { tipo: "teste" | "salvaguarda"; atributo?: Atributo };

/** Algo fora das condições que muda o modo (ex.: a armadura em Furtividade). */
export type Motivo = { modo: "vantagem" | "desvantagem"; texto: string };

export type SituacaoDaRolagem = {
  modo: ModoRolagem;
  /** Quanto a Exaustão tira do total. */
  penalidade: number;
  notas: string[];
  /** Falha automática: não há o que rolar. */
  falha: string | null;
};

type Tipo = Teste["tipo"];
type Efeito = { em: Tipo[]; modo: Motivo["modo"]; quando?: string };

const TESTES: Tipo[] = ["ataque", "teste", "iniciativa"];
const PARADO: Efeito = { em: ["iniciativa"], modo: "desvantagem" };

const EFEITOS: Record<string, Efeito[]> = {
  amedrontado: [
    { em: TESTES, modo: "desvantagem", quando: "enquanto você vir o que o assusta" },
  ],
  agarrado: [{ em: ["ataque"], modo: "desvantagem", quando: "menos contra quem agarra você" }],
  atordoado: [PARADO],
  caido: [{ em: ["ataque"], modo: "desvantagem" }],
  cego: [{ em: ["ataque"], modo: "desvantagem" }],
  contido: [{ em: ["ataque"], modo: "desvantagem" }],
  envenenado: [{ em: TESTES, modo: "desvantagem" }],
  incapacitado: [PARADO],
  inconsciente: [PARADO],
  invisivel: [
    { em: ["iniciativa"], modo: "vantagem" },
    { em: ["ataque"], modo: "vantagem", quando: "a menos que o alvo consiga ver você" },
  ],
  paralisado: [PARADO],
  petrificado: [PARADO],
};

const FALHAM_FORCA_E_DESTREZA = ["atordoado", "inconsciente", "paralisado", "petrificado"];

export function situacaoDaRolagem(
  catalogo: Catalogo,
  condicoes: string[],
  { tipo, atributo }: Teste,
  outros: Motivo[] = [],
): SituacaoDaRolagem {
  const nome = (id: string) => catalogo.condicoes.get(id)?.nome ?? id;
  const unicas = [...new Set(condicoes)];
  const motivos: Motivo[] = [...outros];
  const notas: string[] = [];

  for (const id of unicas) {
    for (const efeito of EFEITOS[id] ?? []) {
      if (!efeito.em.includes(tipo)) continue;
      const quando = efeito.quando ? `, ${efeito.quando}` : "";
      motivos.push({ modo: efeito.modo, texto: `${nome(id)}: ${efeito.modo}${quando}.` });
    }
  }
  if (tipo === "salvaguarda" && atributo === "destreza" && unicas.includes("contido")) {
    motivos.push({ modo: "desvantagem", texto: `${nome("contido")}: desvantagem.` });
  }
  if (tipo === "teste") {
    if (unicas.includes("cego")) notas.push("Cego: se depender de enxergar, você falha sem rolar.");
    if (unicas.includes("surdo")) notas.push("Surdo: se depender de ouvir, você falha sem rolar.");
  }
  if (tipo === "ataque" && unicas.includes("enfeiticado")) {
    notas.push("Enfeitiçado: você não pode atacar quem o enfeitiçou.");
  }

  const vantagem = motivos.some((m) => m.modo === "vantagem");
  const desvantagem = motivos.some((m) => m.modo === "desvantagem");
  if (vantagem && desvantagem) notas.push("Vantagem e desvantagem juntas se anulam: role normal.");

  const niveis = condicoes.filter((c) => c === "exaustao").length;
  if (niveis) notas.push(`Exaustão ${niveis}: −${2 * niveis} (já está na conta).`);

  const falhou =
    tipo === "salvaguarda" && (atributo === "forca" || atributo === "destreza")
      ? unicas.find((id) => FALHAM_FORCA_E_DESTREZA.includes(id))
      : undefined;

  return {
    modo: vantagem === desvantagem ? "normal" : vantagem ? "vantagem" : "desvantagem",
    penalidade: 2 * niveis,
    notas: [...motivos.map((m) => m.texto), ...notas],
    falha: falhou ? `${nome(falhou)}: nesta salvaguarda você falha sem rolar.` : null,
  };
}
