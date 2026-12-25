import type {
  CombatenteMestre,
  EstadoCriatura,
  ModoTelao,
  SituacaoSessao,
  TipoDano,
} from "@/lib/api/tipos";
import { nomeDoDano } from "@/lib/ficha/formato";

/** O tipo sozinho, para listas e escolhas: "veneno", não "de veneno". */
export const tipoDeDano = (tipo: TipoDano) => nomeDoDano(tipo).replace(/^de /, "");

export const ESTADOS: Record<EstadoCriatura, string> = {
  ileso: "Ileso",
  ferido: "Ferido",
  "muito-ferido": "Muito ferido",
  derrotado: "✕ Derrotado",
};

export const MODOS: Record<ModoTelao, string> = {
  espera: "Espera (QR code)",
  cenario: "Cenário",
  imagem: "Cartão",
  mapa: "Mapa",
  combate: "Combate",
};

export const SITUACOES: Record<SituacaoSessao, string> = {
  preparacao: "Preparação",
  "em-andamento": "Em andamento",
  pausada: "Pausada",
  encerrada: "Encerrada",
};

/** A mesma conta do servidor: o mestre vê o que jogador e telão veem. */
export function estadoDe(c: CombatenteMestre): EstadoCriatura {
  const ordem: EstadoCriatura[] = ["ileso", "ferido", "muito-ferido", "derrotado"];
  const atual: EstadoCriatura =
    c.pvAtual <= 0
      ? "derrotado"
      : c.pvAtual * 2 <= c.pvMaximo
        ? "muito-ferido"
        : c.pvAtual < c.pvMaximo
          ? "ferido"
          : "ileso";
  const marca = c.melhorEstadoPublico ?? atual;
  return ordem[Math.max(ordem.indexOf(atual), ordem.indexOf(marca))];
}

/**
 * O que o mestre digita num campo de número, sem jogar fora vírgula nem sinal: apagá-los
 * calado fazia "2,5" virar 25. Quem grava passa por `inteiro`, que recusa com o motivo.
 */
export const soNumero = (texto: string, casas = 4) =>
  texto.replace(/[^\d.,+-]/g, "").slice(0, casas);

export function inteiro(texto: string, comSinal = false): number {
  if (!texto) throw new Error("Digite o número.");
  if (!(comSinal ? /^[+-]?\d+$/ : /^\d+$/).test(texto)) {
    throw new Error(`“${texto}” não é um número inteiro. Digite só algarismos, como 3.`);
  }
  return Number(texto);
}

/** "1:05:09" ou "12:34". */
export function relogio(segundos: number): string {
  const total = Math.max(0, Math.floor(segundos));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}
