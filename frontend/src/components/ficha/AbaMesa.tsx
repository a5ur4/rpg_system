"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { BarraDeVida, Cartao, Etiqueta, Folha, Retrato, Botao } from "@/components/ui";
import { Condicoes } from "@/components/Condicoes";
import { urlDaImagem, urlDoRetrato } from "@/lib/api/cliente";
import type { EstadoCriatura, ImagemPublica, SituacaoSessao } from "@/lib/api/tipos";
import { useFicha } from "./contexto";

const SITUACAO: Record<SituacaoSessao, string> = {
  preparacao: "Preparação: a sessão ainda não começou.",
  "em-andamento": "Sessão em andamento.",
  pausada: "Sessão pausada.",
  encerrada: "Sessão encerrada.",
};

const ESTADOS: Record<EstadoCriatura, string> = {
  ileso: "Ileso",
  ferido: "Ferido",
  "muito-ferido": "Muito ferido",
  derrotado: "✕ Derrotado",
};

export function AbaMesa() {
  const catalogo = useCatalogo();
  const { sessao, personagem } = useFicha();
  const [aberta, setAberta] = useState<ImagemPublica | null>(null);
  const cenario = sessao.imagensReveladas
    .concat(sessao.imagemTelao ? [sessao.imagemTelao] : [])
    .find((i) => i.id === sessao.salaAtual?.cenarioImagemId);

  const miniatura = (imagem: ImagemPublica, classe = "h-24 w-24") => (
    <button
      type="button"
      onClick={() => setAberta(imagem)}
      className="overflow-hidden rounded-lg border border-borda"
      aria-label={`Ampliar: ${imagem.titulo}`}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={urlDaImagem(imagem.url, true)} alt="" className={`${classe} object-cover`} />
    </button>
  );

  return (
    <div className="flex flex-col gap-3">
      <p className="text-suave">{SITUACAO[sessao.situacao]}</p>

      {sessao.salaAtual && (
        <Cartao titulo={sessao.salaAtual.nome}>
          {cenario && miniatura(cenario, "h-40 w-full")}
          <p>{sessao.salaAtual.textoLeitura}</p>
        </Cartao>
      )}

      {sessao.iniciativa.length > 0 && (
        <Cartao
          titulo={<Termo id="termo:iniciativa">Ordem de iniciativa</Termo>}
          acao={<Etiqueta>Rodada {sessao.rodada}</Etiqueta>}
        >
          <ol className="flex flex-col gap-1">
            {sessao.iniciativa.map((c) => {
              const vez = c.id === sessao.turnoCombatenteId;
              return (
                <li
                  key={c.id}
                  aria-current={vez || undefined}
                  className={`rounded-lg border p-2 ${vez ? "border-ouro bg-ouro-fundo" : "border-borda"}`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <strong>
                      {vez && "▶ "}
                      {c.nome}
                      {c.personagemId === personagem.id && " (você)"}
                    </strong>
                    <span>{c.aguardandoIniciativa ? "rolando…" : c.iniciativa}</span>
                  </div>
                  {c.estado && <Etiqueta>{ESTADOS[c.estado]}</Etiqueta>}
                  <Condicoes ids={c.condicoes} />
                </li>
              );
            })}
          </ol>
        </Cartao>
      )}

      <Cartao titulo="O grupo">
        <ul className="flex flex-col gap-2">
          {sessao.grupo.map((p) => (
            <li key={p.id} className="flex gap-2 rounded-lg border border-borda p-2">
              <Retrato
                url={p.retratoImagemId ? urlDoRetrato(p.retratoImagemId) : null}
                nome={p.nome}
              />
              <div className="min-w-0 flex-1">
                <p>
                  <strong>{p.nome || "Sem nome"}</strong>{" "}
                  <span className="text-sm text-suave">
                    {catalogo.classes.get(p.classeId ?? "")?.nome}
                    {p.jogador && ` · ${p.jogador}`}
                  </span>
                </p>
                {p.pvAtual === null || p.pvMaximo === null ? (
                  <p className="text-sm text-suave">Montando a ficha…</p>
                ) : (
                  <>
                    <p>
                      PV {p.pvAtual}/{p.pvMaximo} · CA {p.ca}
                      {p.inspiracao && " · ✦ inspiração"}
                    </p>
                    <BarraDeVida atual={p.pvAtual} maximo={p.pvMaximo} />
                  </>
                )}
                <Condicoes ids={p.condicoes} />
              </div>
            </li>
          ))}
        </ul>
      </Cartao>

      {sessao.imagensReveladas.length > 0 && (
        <Cartao titulo="Imagens reveladas">
          <div className="flex flex-wrap gap-2">
            {sessao.imagensReveladas.map((i) => (
              <figure key={i.id} className="w-24">
                {miniatura(i)}
                <figcaption className="text-sm">{i.titulo}</figcaption>
              </figure>
            ))}
          </div>
        </Cartao>
      )}

      {sessao.npcs.length > 0 && (
        <Cartao titulo="Quem vocês conheceram">
          {sessao.npcs.map((n) => (
            <div key={n.id} className="mb-2 flex gap-2">
              {n.imagem && miniatura(n.imagem, "h-16 w-16")}
              <p>
                <strong>{n.nome}</strong>
                <span className="block text-sm text-suave">{n.aparencia}</span>
              </p>
            </div>
          ))}
        </Cartao>
      )}

      <Cartao titulo="Pistas">
        {sessao.pistas.length ? (
          <ul className="list-disc pl-5">
            {sessao.pistas.map((p) => (
              <li key={p.id}>{p.texto}</li>
            ))}
          </ul>
        ) : (
          <p className="text-suave">Nenhuma pista ainda.</p>
        )}
      </Cartao>

      <Cartao titulo="Rolagens">
        <ul className="flex flex-col gap-1">
          {[...sessao.rolagens]
            .reverse()
            .slice(0, 15)
            .map((r) => (
              <li key={r.id}>
                <strong>{r.autorNome}</strong>
                {r.motivo && ` · ${r.motivo}`}: {r.total}{" "}
                <span className="text-sm text-suave">
                  ({r.resultados.join(", ")} em {r.dado}
                  {r.fonte === "virtual" ? ", virtual" : ""})
                </span>
              </li>
            ))}
          {!sessao.rolagens.length && <li className="text-suave">Ninguém rolou ainda.</li>}
        </ul>
      </Cartao>

      <Cartao titulo="Registro">
        <ul className="flex flex-col gap-1">
          {[...sessao.registro]
            .reverse()
            .slice(0, 30)
            .map((r) => (
              <li key={r.id}>{r.texto}</li>
            ))}
          {!sessao.registro.length && <li className="text-suave">Nada registrado.</li>}
        </ul>
      </Cartao>

      {aberta && (
        <Folha titulo={aberta.titulo} aoFechar={() => setAberta(null)}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={urlDaImagem(aberta.url)} alt={aberta.titulo} className="w-full rounded-lg" />
          <Botao onClick={() => setAberta(null)}>Voltar</Botao>
        </Folha>
      )}
    </div>
  );
}
