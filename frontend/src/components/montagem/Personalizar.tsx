"use client";

import { useCatalogo } from "@/components/Explicacao";
import { Aviso, Cartao } from "@/components/ui";
import { pedir } from "@/lib/api/cliente";
import type { Personagem } from "@/lib/api/tipos";
import { useRascunho } from "@/lib/montagem/useRascunho";
import { ResumoDaPrevia } from "./Atributos";
import { BotaoFinalizar, EstadoDaGravacao } from "./Finalizar";
import { Recomecar, type PropsDaMontagem } from "./Montagem";
import { PassoIdentidade } from "./Passos";

/** Herói pronto: só nome, aparência, retrato e personalidade. */
export function Personalizar({
  personagem,
  token,
  aoSair,
}: PropsDaMontagem & { personagem: Personagem }) {
  const catalogo = useCatalogo();
  const rascunho = useRascunho(personagem.id, personagem.escolhas, token);
  const { escolhas, mudar, previa, gravacao, motivo, naoSalvo } = rascunho;
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-3 p-4">
      <h1>Deixe do seu jeito</h1>
      <p>
        {catalogo.especies.get(escolhas.especieId ?? "")?.nome}{" "}
        {catalogo.classes.get(escolhas.classeId ?? "")?.nome}. Mude o que quiser; os números já
        estão prontos.
      </p>
      <EstadoDaGravacao gravacao={gravacao} motivo={motivo} naoSalvo={naoSalvo} />
      <PassoIdentidade
        escolhas={escolhas}
        mudar={mudar}
        retratoImagemId={personagem.retratoImagemId}
        enviarRetrato={async (formulario) => {
          await pedir(`/api/personagens/${personagem.id}/retrato`, {
            metodo: "POST",
            formulario,
            token,
          });
        }}
      />
      <Cartao titulo="Seus números">
        {previa ? <ResumoDaPrevia previa={previa} /> : <p>Calculando…</p>}
      </Cartao>
      {previa?.erros.map((e) => (
        <Aviso key={e.mensagem} tom="perigo">
          {e.mensagem}
        </Aviso>
      ))}
      {previa?.pendencias.map((p) => (
        <Aviso key={p.mensagem}>{p.mensagem}</Aviso>
      ))}
      <BotaoFinalizar
        personagem={personagem}
        token={token}
        rascunho={rascunho}
        rotulo="Começar a jogar"
      />
      <Recomecar id={personagem.id} token={token} rotulo="Trocar de herói" />
      <button type="button" className="min-h-11 text-suave underline" onClick={aoSair}>
        Sair
      </button>
    </main>
  );
}
