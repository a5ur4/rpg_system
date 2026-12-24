"use client";

import { useState } from "react";
import { useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao, Cartao } from "@/components/ui";
import { pedir } from "@/lib/api/cliente";
import type { Personagem } from "@/lib/api/tipos";
import { gruposDe, PASSOS, passoDoCampo, temMagias, type PassoId } from "@/lib/montagem/passos";
import { sugerir } from "@/lib/montagem/sugestoes";
import { useRascunho } from "@/lib/montagem/useRascunho";
import { PassoAtributos, ResumoDaPrevia } from "./Atributos";
import { BotaoFinalizar, EstadoDaGravacao } from "./Finalizar";
import { Recomecar, type PropsDaMontagem } from "./Montagem";
import {
  PassoAntecedente,
  PassoClasse,
  PassoEquipamento,
  PassoEspecie,
  PassoIdentidade,
  PassoMagias,
  PassoPericias,
} from "./Passos";

export function Montador({
  personagem,
  token,
  aoSair,
}: PropsDaMontagem & { personagem: Personagem }) {
  const catalogo = useCatalogo();
  const rascunho = useRascunho(personagem.id, personagem.escolhas, token);
  const { escolhas, mudar, previa, emDia, gravacao, motivo, naoSalvo } = rascunho;
  const chave = `cripta.passo.${personagem.id}`;
  const [guardado, setGuardado] = useState<PassoId>(
    () => (localStorage.getItem(chave) as PassoId | null) ?? "classe",
  );

  const passos = PASSOS.filter((p) => p.id !== "magias" || temMagias(catalogo, escolhas));
  const indice = Math.max(
    0,
    passos.findIndex((p) => p.id === guardado),
  );
  const passo = passos[indice];
  const grupos = gruposDe(catalogo, escolhas);
  const problemas = [...(previa?.erros ?? []), ...(previa?.pendencias ?? [])];
  const comProblema = new Set(problemas.map((p) => passoDoCampo(p.campo, grupos)));

  function ir(id: PassoId) {
    localStorage.setItem(chave, id);
    setGuardado(id);
    window.scrollTo(0, 0);
  }

  const props = { escolhas, mudar, previa, emDia };
  const sugerivel = !["classe", "identidade", "revisao"].includes(passo.id);
  // Na classe, a sugestão só responde às perguntas dela (estilo, ordem divina).
  const temPergunta = grupos.some((g) => g.passo === "classe");
  const errosDoPasso =
    previa?.erros.filter((e) => passoDoCampo(e.campo, grupos) === passo.id) ?? [];
  const faltaNoPasso =
    previa?.pendencias.filter((e) => passoDoCampo(e.campo, grupos) === passo.id) ?? [];

  return (
    <>
      <main className="mx-auto flex max-w-xl flex-col gap-3 p-3 pb-28">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-suave">
            Passo {indice + 1} de {passos.length}
          </p>
          <EstadoDaGravacao gravacao={gravacao} motivo={motivo} naoSalvo={naoSalvo} />
        </div>
        <h1>{passo.nome}</h1>
        <label className="flex flex-col gap-1 text-sm">
          Ir para o passo
          <select
            className="campo"
            value={passo.id}
            onChange={(e) => ir(e.target.value as PassoId)}
          >
            {passos.map((p, i) => (
              <option key={p.id} value={p.id}>
                {i + 1}. {p.nome}
                {p.id !== "revisao" && previa && (comProblema.has(p.id) ? " (falta)" : " ✓")}
              </option>
            ))}
          </select>
        </label>

        {(sugerivel || (passo.id === "classe" && temPergunta)) && (
          <Botao
            disabled={!emDia || !escolhas.classeId}
            onClick={() => mudar(sugerir(passo.id, catalogo, escolhas, previa))}
          >
            ★ Usar a sugestão
          </Botao>
        )}
        {sugerivel && !escolhas.classeId && (
          <Aviso>Escolha a classe primeiro: as sugestões dependem dela.</Aviso>
        )}
        {errosDoPasso.map((e) => (
          <Aviso key={e.mensagem} tom="perigo">
            {e.mensagem}
          </Aviso>
        ))}

        {passo.id === "classe" && <PassoClasse {...props} />}
        {passo.id === "especie" && <PassoEspecie {...props} />}
        {passo.id === "antecedente" && <PassoAntecedente {...props} />}
        {passo.id === "atributos" && <PassoAtributos {...props} />}
        {passo.id === "pericias" && <PassoPericias {...props} />}
        {passo.id === "equipamento" && <PassoEquipamento {...props} />}
        {passo.id === "magias" && <PassoMagias {...props} />}
        {passo.id === "identidade" && (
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
        )}
        {passo.id === "revisao" && (
          <>
            <Cartao titulo={escolhas.nome || "Sem nome"}>
              <p className="mb-2">
                {[
                  catalogo.especies.get(escolhas.especieId ?? "")?.nome,
                  catalogo.classes.get(escolhas.classeId ?? "")?.nome,
                  catalogo.antecedentes.get(escolhas.antecedenteId ?? "")?.nome,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              {previa && <ResumoDaPrevia previa={previa} />}
              {previa && previa.inventario.length > 0 && (
                <p className="mt-2 text-sm">
                  Mochila:{" "}
                  {previa.inventario.map((i) => `${i.nome} ×${i.quantidade}`).join(", ")} e{" "}
                  {previa.pecasDeOuro} PO.
                </p>
              )}
            </Cartao>
            {problemas.length > 0 ? (
              <Cartao titulo="Falta resolver">
                <ul className="flex flex-col gap-2">
                  {problemas.map((p) => {
                    const destino = passoDoCampo(p.campo, grupos);
                    return (
                      <li key={p.campo + p.mensagem}>
                        <Botao
                          className="w-full justify-between! text-left"
                          onClick={() => ir(destino)}
                        >
                          <span>{p.mensagem}</span>
                          <span className="text-ouro">
                            {PASSOS.find((x) => x.id === destino)?.nome} →
                          </span>
                        </Botao>
                      </li>
                    );
                  })}
                </ul>
              </Cartao>
            ) : (
              previa &&
              emDia &&
              gravacao !== "erro" && <Aviso tom="cura">✓ Tudo certo. Pode terminar.</Aviso>
            )}
            <BotaoFinalizar
              personagem={personagem}
              token={token}
              rascunho={rascunho}
              rotulo="Terminar a ficha"
            />
            <Recomecar id={personagem.id} token={token} rotulo="Recomeçar do zero" />
            <Botao variante="fantasma" onClick={aoSair}>
              Sair
            </Botao>
          </>
        )}
        {passo.id !== "revisao" && faltaNoPasso.length > 0 && (
          <Aviso>
            <p className="font-bold">Falta neste passo:</p>
            <ul>
              {faltaNoPasso.map((p) => (
                <li key={p.campo + p.mensagem}>{p.mensagem}</li>
              ))}
            </ul>
          </Aviso>
        )}
      </main>

      <nav
        aria-label="Passos"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-borda bg-superficie p-2"
      >
        <div className="mx-auto flex max-w-xl gap-2">
          <Botao className="flex-1" disabled={indice === 0} onClick={() => ir(passos[indice - 1].id)}>
            ← Anterior
          </Botao>
          <Botao
            className="flex-1"
            variante="primario"
            disabled={indice === passos.length - 1}
            onClick={() => ir(passos[indice + 1].id)}
          >
            Próximo →
          </Botao>
        </div>
      </nav>
    </>
  );
}
