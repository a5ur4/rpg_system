"use client";

import type { Situacao } from "@/lib/tempo-real/conexao";

/** Fica por cima de tudo enquanto a tela não está recebendo as mudanças da mesa. */
export function AvisoDeConexao({ situacao }: { situacao: Situacao }) {
  if (situacao !== "reconectando") return null;
  return (
    <div
      role="alert"
      data-testid="sem-conexao"
      className="fixed inset-x-2 bottom-20 z-50 mx-auto max-w-xl rounded-lg border-2 border-perigo bg-perigo-fundo p-3 text-center font-bold"
    >
      ⚠ Sem conexão com a mesa. Tentando voltar… O que você vê pode estar desatualizado.
    </div>
  );
}
