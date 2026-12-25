"use client";

import type { ReactNode } from "react";
import { cx } from "@/components/ui";
import type { Situacao } from "@/lib/tempo-real/conexao";

/**
 * A faixa de baixo da tela: os recados (`children`) e, enquanto a tela não está recebendo
 * as mudanças da mesa, o aviso de conexão. Empilhados, um não cobre o outro, e nenhum
 * chega ao cabeçalho, onde ficam PV e CA.
 */
export function AvisoDeConexao({
  situacao,
  children,
}: {
  situacao: Situacao;
  children?: ReactNode;
}) {
  const caiu = situacao === "reconectando";
  return (
    <div
      className={cx(
        "pointer-events-none fixed inset-x-2 z-50 mx-auto flex max-w-xl flex-col gap-1",
        caiu ? "bottom-20" : "bottom-18",
      )}
    >
      {children}
      {caiu && (
        <div
          role="alert"
          data-testid="sem-conexao"
          className="pointer-events-auto rounded-lg border-2 border-perigo bg-perigo-fundo p-3 text-center font-bold"
        >
          ⚠ Sem conexão com a mesa. Tentando voltar… O que você vê pode estar desatualizado.
        </div>
      )}
    </div>
  );
}
