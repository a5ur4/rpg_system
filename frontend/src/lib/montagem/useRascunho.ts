"use client";

import { useCallback, useEffect, useState } from "react";
import { pedir } from "@/lib/api/cliente";
import type { EscolhasPersonagem, Previa } from "@/lib/api/tipos";
import { FilaDeGravacao, NOVA_TENTATIVA_MS, type Gravacao } from "./fila";

export type { Gravacao };

export const ESPERA_MS = 300;

/** Como chamar, para o jogador, cada parte que o servidor não aceitou. */
const NOMES: Record<keyof EscolhasPersonagem, string> = {
  nome: "nome",
  nivel: "nível",
  especieId: "espécie",
  tamanho: "tamanho",
  classeId: "classe",
  antecedenteId: "antecedente",
  metodoAtributos: "atributos",
  atributosBase: "atributos",
  bonusAntecedente: "bônus do antecedente",
  pericias: "perícias",
  especializacoes: "especializações",
  talentos: "talentos",
  opcoes: "escolhas de classe, espécie ou talento",
  truques: "truques",
  magias: "magias",
  grimorio: "grimório",
  maestriasArma: "maestria",
  equipamentoClasse: "equipamento",
  equipamentoAntecedente: "equipamento",
  equipados: "o que está na mão",
  detalhes: "aparência e história",
};

function diferencas(salvo: EscolhasPersonagem, atual: EscolhasPersonagem): string[] {
  const campos = Object.keys(NOMES) as (keyof EscolhasPersonagem)[];
  const mudados = campos.filter((c) => JSON.stringify(salvo[c]) !== JSON.stringify(atual[c]));
  return [...new Set(mudados.map((c) => NOMES[c]))];
}

const chaveDe = (id: string) => `cripta.rascunho.${id}`;

/**
 * O rascunho da ficha: cada mudança é salva sozinha no servidor e a prévia é recalculada por
 * ele. Sem rede, fica guardado no aparelho.
 */
export function useRascunho(id: string, doServidor: EscolhasPersonagem, token: string) {
  const [inicio] = useState(() => {
    try {
      const guardado = localStorage.getItem(chaveDe(id));
      if (guardado) return { escolhas: JSON.parse(guardado) as EscolhasPersonagem, sobra: true };
    } catch {
      // Cópia estragada: vale o servidor.
    }
    return { escolhas: doServidor, sobra: false };
  });
  const [escolhas, setEscolhas] = useState(inicio.escolhas);
  const [calculo, setCalculo] = useState<{ de: EscolhasPersonagem; previa: Previa } | null>(null);
  const [gravacao, setGravacao] = useState<Gravacao>("salvo");
  const [motivo, setMotivo] = useState("");
  // A última versão que o servidor aceitou, para dizer o que ficou de fora.
  const [salvo] = useState({ escolhas: doServidor });
  const [naoSalvo, setNaoSalvo] = useState<string[]>([]);
  const [fila] = useState(
    () =>
      new FilaDeGravacao<EscolhasPersonagem>(
        async (atual) => {
          try {
            await pedir(`/api/personagens/${id}`, {
              metodo: "PUT",
              corpo: { escolhas: atual },
              token,
            });
          } catch (erro) {
            setNaoSalvo(diferencas(salvo.escolhas, atual));
            throw erro;
          }
          salvo.escolhas = atual;
        },
        (estado, porque) => {
          setGravacao(estado);
          setMotivo(porque);
        },
        () => localStorage.removeItem(chaveDe(id)),
      ),
  );

  const mudar = useCallback(
    (nova: EscolhasPersonagem) => {
      setEscolhas(nova);
      setGravacao("salvando");
      localStorage.setItem(chaveDe(id), JSON.stringify(nova));
      fila.agendar(nova, ESPERA_MS);
    },
    [fila, id],
  );

  // Sobra de uma visita sem rede, e gravação ao sair da tela.
  useEffect(() => {
    if (inicio.sobra) fila.agendar(inicio.escolhas, 0);
    return () => {
      void fila.gravar();
    };
  }, [fila, inicio]);

  useEffect(() => {
    const controle = new AbortController();
    let repetir: ReturnType<typeof setTimeout>;
    const calcular = () => {
      pedir<Previa>("/api/personagens/previa", {
        metodo: "POST",
        corpo: { escolhas },
        token,
        sinal: controle.signal,
      }).then(
        (previa) => setCalculo({ de: escolhas, previa }),
        () => {
          if (!controle.signal.aborted) repetir = setTimeout(calcular, NOVA_TENTATIVA_MS);
        },
      );
    };
    const espera = setTimeout(calcular, 100);
    return () => {
      controle.abort();
      clearTimeout(espera);
      clearTimeout(repetir);
    };
  }, [escolhas, token]);

  return {
    escolhas,
    mudar,
    previa: calculo?.previa ?? null,
    /** A prévia é a das escolhas atuais (e não a de antes da última mudança). */
    emDia: calculo?.de === escolhas,
    gravacao,
    motivo,
    /** Numa recusa: as partes que o servidor não tem. */
    naoSalvo,
    /** Grava já, antes de finalizar. */
    gravarAgora: () => fila.gravar(),
  };
}

export type Rascunho = ReturnType<typeof useRascunho>;

export function esquecerRascunho(id: string): void {
  localStorage.removeItem(chaveDe(id));
}
