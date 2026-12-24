import type { Atributo, Dado, TipoDano } from "@/lib/api/tipos";

export const ATRIBUTOS: { id: Atributo; nome: string; sigla: string; para: string }[] = [
  { id: "forca", nome: "Força", sigla: "For", para: "golpes, empurrões, escalar" },
  { id: "destreza", nome: "Destreza", sigla: "Des", para: "agilidade, pontaria, esconder-se" },
  { id: "constituicao", nome: "Constituição", sigla: "Con", para: "saúde e Pontos de Vida" },
  { id: "inteligencia", nome: "Inteligência", sigla: "Int", para: "memória e estudo" },
  { id: "sabedoria", nome: "Sabedoria", sigla: "Sab", para: "atenção e bom senso" },
  { id: "carisma", nome: "Carisma", sigla: "Car", para: "presença e lábia" },
];

export function nomeDoAtributo(id: Atributo): string {
  return ATRIBUTOS.find((a) => a.id === id)?.nome ?? id;
}

/** "+3", "−1", "+0": sempre com sinal. */
export function sinal(valor: number): string {
  return valor < 0 ? `−${Math.abs(valor)}` : `+${valor}`;
}

export function metros(valor: number): string {
  return `${String(valor).replace(".", ",")} m`;
}

const DANOS: Record<TipoDano, string> = {
  acido: "ácido",
  contundente: "contundente",
  cortante: "cortante",
  eletrico: "elétrico",
  energia: "de energia",
  fogo: "de fogo",
  frio: "de frio",
  necrotico: "necrótico",
  perfurante: "perfurante",
  psiquico: "psíquico",
  radiante: "radiante",
  trovejante: "trovejante",
  veneno: "de veneno",
};

export function nomeDoDano(tipo: TipoDano): string {
  return DANOS[tipo];
}

export type Rolavel = { quantidade: number; faces: number; modificador: number };

export function dado(faces: number): Dado {
  return `d${faces}` as Dado;
}

/** Lê "2d6+3", "1d4-1", "d8" ou um valor fixo ("1": quantidade 0). */
export function lerDados(texto: string): Rolavel | null {
  const limpo = texto.replace(/\s/g, "").replace("−", "-");
  const achado = /^(\d*)d(\d+)([+-]\d+)?$/.exec(limpo);
  if (achado) {
    return {
      quantidade: Number(achado[1] || 1),
      faces: Number(achado[2]),
      modificador: Number(achado[3] ?? 0),
    };
  }
  return /^\d+$/.test(limpo) ? { quantidade: 0, faces: 0, modificador: Number(limpo) } : null;
}

export function formatarDados({ quantidade, faces, modificador }: Rolavel): string {
  if (!quantidade) return String(modificador);
  const bonus = modificador ? sinal(modificador) : "";
  return `${quantidade}d${faces}${bonus}`;
}

/** O número digitado, se for um resultado possível do dado. */
export function resultadoValido(texto: string, faces: number): number | null {
  const valor = Number(texto);
  return /^\d+$/.test(texto.trim()) && valor >= 1 && valor <= faces ? valor : null;
}
