"use client";

import { createContext, useContext } from "react";
import type { Derivados, EstadoSessao, Personagem, SessaoJogador } from "@/lib/api/tipos";
import type { Situacao } from "@/lib/tempo-real/conexao";
import type { Enviar } from "@/lib/tempo-real/useSessao";
import type { PedidoRolagem } from "./Rolagem";
import type { useGastos } from "./useGastos";

export type DadosDaFicha = {
  sessao: SessaoJogador;
  personagem: Personagem;
  derivados: Derivados;
  estado: EstadoSessao;
  token: string;
  situacao: Situacao;
  /** Manda a ação; se for recusada, mostra o motivo e devolve false. */
  acao: (...argumentos: Parameters<Enviar>) => Promise<boolean>;
  enviar: Enviar;
  /** A visão mais recente, para ler o resultado de uma ação. */
  obter: () => SessaoJogador | null;
  rolar: (pedido: PedidoRolagem) => void;
  avisar: (texto: string) => void;
  gastos: ReturnType<typeof useGastos>[0];
  marcar: ReturnType<typeof useGastos>[1];
};

export const ContextoDaFicha = createContext<DadosDaFicha | null>(null);

export function useFicha(): DadosDaFicha {
  const ficha = useContext(ContextoDaFicha);
  if (!ficha) throw new Error("Fora da ficha.");
  return ficha;
}
