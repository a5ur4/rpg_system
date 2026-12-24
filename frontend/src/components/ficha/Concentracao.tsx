"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao } from "@/components/ui";
import { useFicha } from "./contexto";

/** Perdeu PV concentrado: lembra da salvaguarda, mesmo quando foi o mestre que aplicou. */
export function AvisoDeConcentracao() {
  const catalogo = useCatalogo();
  const { personagem, derivados, estado, acao, rolar } = useFicha();
  const total = estado.pvAtual + estado.pvTemporario;
  const [visto, setVisto] = useState(total);
  const [perdidos, setPerdidos] = useState(0);
  if (total !== visto) {
    setVisto(total);
    if (total < visto) setPerdidos(visto - total);
  }

  const magia = catalogo.magias.get(estado.concentracaoMagiaId ?? "");
  if (perdidos && (!magia || estado.pvAtual === 0)) setPerdidos(0);
  if (!perdidos || !magia) return null;
  // SRD: 10 ou metade do dano (para baixo), o que for maior, até 30.
  const cd = Math.min(30, Math.max(10, Math.floor(perdidos / 2)));

  return (
    <div className="mb-3">
      <Aviso tom="arcano">
        <p>
          Você perdeu {perdidos} PV concentrado em <strong>{magia.nome}</strong>.{" "}
          <Termo id="termo:concentracao">Salvaguarda de Constituição CD {cd}</Termo> para
          manter.
        </p>
        <div className="mt-2 flex flex-wrap gap-2">
          <Botao
            variante="primario"
            className="flex-1"
            onClick={() =>
              rolar({
                titulo: "Salvaguarda de concentração",
                faces: 20,
                quantidade: 1,
                modificador: derivados.salvaguardas.constituicao,
                teste: { tipo: "salvaguarda", atributo: "constituicao" },
                notas: [`Com ${cd} ou mais você mantém ${magia.nome}.`],
              })
            }
          >
            Rolar
          </Botao>
          <Botao className="flex-1" onClick={() => setPerdidos(0)}>
            Passei
          </Botao>
          <Botao
            muda
            className="flex-1"
            onClick={() =>
              void acao("personagem.concentracao", { personagemId: personagem.id, magiaId: null })
            }
          >
            Falhei: encerrar
          </Botao>
        </div>
      </Aviso>
    </div>
  );
}
