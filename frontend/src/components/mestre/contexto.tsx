"use client";

import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { Botao } from "@/components/ui";
import type { pedir } from "@/lib/api/cliente";
import type {
  Aventura,
  ImagemMestre,
  Monstro,
  Npc,
  SalaDeJogo,
  SessaoMestre,
} from "@/lib/api/tipos";
import type { Catalogo } from "@/lib/ficha/catalogo";
import type { Situacao } from "@/lib/tempo-real/conexao";
import type { Enviar } from "@/lib/tempo-real/useSessao";

/** O que o mestre tem fora da sessão ao vivo. Recarregado depois de cada mudança pela API. */
export type Acervo = {
  aventura: Aventura | null;
  imagens: ImagemMestre[];
  monstros: Monstro[];
  npcs: Npc[];
  /** `docs/aventura.md`, se o servidor o tiver. */
  roteiro: string;
  /** Código da sala e endereço dos jogadores. Muda ao restaurar um backup. */
  entrada: SalaDeJogo | null;
};

export type AbaDoMestre =
  | "conducao"
  | "combate"
  | "grupo"
  | "imagens"
  | "criaturas"
  | "mesa"
  | "diario";

export type Contexto = Acervo & {
  sessao: SessaoMestre;
  catalogo: Catalogo;
  token: string;
  situacao: Situacao;
  enviar: Enviar;
  /** `pedir` com o token do mestre. */
  api: <T>(caminho: string, opcoes?: Parameters<typeof pedir>[1]) => Promise<T>;
  recarregar: () => Promise<void>;
  irPara: (aba: AbaDoMestre) => void;
};

export const ContextoDoMestre = createContext<Contexto | null>(null);

export function useMestre(): Contexto {
  const contexto = useContext(ContextoDoMestre);
  if (!contexto) throw new Error("Fora do painel do mestre.");
  return contexto;
}

/**
 * Uma ação disparada por um controle: uma por vez, e o motivo de uma recusa fica junto dele.
 * Quem chama só limpa o que o mestre digitou se o retorno for `true`.
 */
export function useAcao() {
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const rodar = useCallback(async (fazer: () => Promise<unknown>): Promise<boolean> => {
    setErro("");
    setOcupado(true);
    try {
      await fazer();
      return true;
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não deu para concluir.");
      return false;
    } finally {
      setOcupado(false);
    }
  }, []);
  return { erro, ocupado, rodar, limpar: useCallback(() => setErro(""), []) };
}

export function Erro({ texto }: { texto: string }) {
  if (!texto) return null;
  return (
    <p role="alert" className="rounded-lg border border-perigo bg-perigo-fundo px-2 py-1 text-sm">
      {texto}
    </p>
  );
}

/** Um botão que dispara uma ação e mostra, logo abaixo, por que ela foi recusada. */
export function BotaoDeAcao({
  fazer,
  children,
  className,
  variante,
  desligado,
  rotulo,
  titulo,
  ligado,
}: {
  fazer: () => Promise<unknown>;
  children: ReactNode;
  className?: string;
  variante?: "primario" | "secundario" | "perigo" | "cura" | "fantasma";
  desligado?: boolean;
  rotulo?: string;
  titulo?: string;
  ligado?: boolean;
}) {
  const { erro, ocupado, rodar } = useAcao();
  return (
    <span className="inline-flex flex-col items-stretch gap-1">
      <Botao
        className={className}
        variante={variante}
        disabled={desligado || ocupado}
        aria-label={rotulo}
        aria-pressed={ligado}
        title={titulo}
        onClick={() => rodar(fazer)}
      >
        {children}
      </Botao>
      <Erro texto={erro} />
    </span>
  );
}
