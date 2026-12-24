"use client";

import { useEffect, useState } from "react";
import type { SessaoJogador } from "@/lib/api/tipos";

const NADA = { acao: false, bonus: false, reacao: false, movimento: false };

export type Gastos = typeof NADA & {
  /** A participação no combate em que foi anotado. */
  combatente: string;
  /** Rodada do último turno meu que começou. */
  vez: number;
};

const ZERO: Gastos = { ...NADA, combatente: "", vez: 0 };

/**
 * O que já foi usado desde o começo do meu último turno: anotação do próprio jogador, guardada
 * no aparelho. Volta tudo quando o meu turno começa e quando o combate termina.
 *
 * Fica na ficha, e não na aba: assim vê a mudança de turno com qualquer tela aberta.
 */
export function useGastos(personagemId: string, sessao: SessaoJogador) {
  const chave = `cripta.turno.${personagemId}`;
  const [gastos, setGastos] = useState<Gastos>(() => {
    try {
      return { ...ZERO, ...JSON.parse(localStorage.getItem(chave) ?? "null") };
    } catch {
      return ZERO;
    }
  });

  const { rodada } = sessao;
  const ordem = sessao.iniciativa;
  const meu = ordem.findIndex((c) => c.personagemId === personagemId);
  const emCombate = rodada > 0 && meu >= 0;
  const daVez = ordem.findIndex((c) => c.id === sessao.turnoCombatenteId);
  /** O meu turno desta rodada já começou (mesmo com o celular dormindo). */
  const comecou = emCombate && daVez >= meu;

  let atual = gastos;
  if (!emCombate) {
    if (gastos.combatente) atual = ZERO;
  } else if (gastos.combatente !== ordem[meu].id) {
    atual = { ...NADA, combatente: ordem[meu].id, vez: comecou ? rodada : 0 };
  } else if (comecou && gastos.vez < rodada) {
    atual = { ...NADA, combatente: gastos.combatente, vez: rodada };
  }
  if (atual !== gastos) setGastos(atual);

  useEffect(() => {
    localStorage.setItem(chave, JSON.stringify(atual));
  });

  return [
    atual,
    (qual: keyof typeof NADA) => setGastos({ ...atual, [qual]: !atual[qual] }),
  ] as const;
}
