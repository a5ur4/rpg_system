"use client";

import { useEffect, useState } from "react";
import { Botao, Cartao, cx, Etiqueta, Folha } from "@/components/ui";
import type { Cronometro, Encontro, Sala } from "@/lib/api/tipos";
import { relogio } from "@/lib/combate";
import { nomeDoAtributo } from "@/lib/ficha/formato";
import { paragrafosDasNotas, roteiroDaSala, secoesDoRoteiro } from "@/lib/mestre/textos";
import { BotaoDeAcao, useMestre } from "./contexto";
import { Mapa } from "./Mapa";
import { AoTelao, AosCelulares, AvisoDeImagemEscondida, Mini, Mostrar, useImagemDoAlvo } from "./Mostrar";
import { Texto } from "./Texto";

/** O tempo jogado, andando de segundo em segundo enquanto a sessão está em andamento. */
export function useTempo(cronometro: Cronometro, salaId: string | null) {
  const [agora, setAgora] = useState(() => Date.now());
  const desde = cronometro.contandoDesde;
  useEffect(() => {
    if (!desde) return;
    const relogio = setInterval(() => setAgora(Date.now()), 1000);
    return () => clearInterval(relogio);
  }, [desde]);
  const corrido = desde ? Math.max(0, (agora - Date.parse(desde)) / 1000) : 0;
  const sala = cronometro.salas.find((s) => s.salaId === salaId);
  return {
    total: cronometro.segundos + corrido,
    sala: sala ? sala.segundos + corrido : 0,
    previsto: sala ? sala.previstoMinutos * 60 : 0,
  };
}

export function Conducao() {
  const { sessao, aventura, enviar } = useMestre();
  if (!aventura) return <p>Não há aventura em content/.</p>;
  const sala = aventura.salas.find((s) => s.id === sessao.salaAtualId);
  return (
    <div className="flex flex-col gap-3">
      <nav aria-label="Salas da aventura" className="flex flex-wrap gap-1">
        {aventura.salas.map((s, i) => (
          <BotaoDeAcao
            key={s.id}
            variante={s.id === sala?.id ? "primario" : "secundario"}
            ligado={s.id === sala?.id}
            fazer={() => enviar("sessao.sala", { salaId: s.id })}
          >
            {i + 1}. {s.publico.nome}
          </BotaoDeAcao>
        ))}
        {/* Ocupa o que sobra ao lado dos botões, em até duas linhas, sem descer a sala. */}
        <p className="min-w-44 flex-1 self-center px-1 text-sm leading-tight text-ouro">
          {sessao.situacao === "preparacao"
            ? "Os jogadores ainda não veem a sala aberta aqui."
            : "Tocar numa sala leva todos para ela."}
        </p>
      </nav>
      {sala ? (
        <SalaAtual key={sala.id} sala={sala} />
      ) : (
        <Cartao titulo={aventura.nome}>
          <p className="mb-2">{aventura.premissa}</p>
          <p className="mb-2 text-suave">{aventura.notasMestre}</p>
          <p className="font-bold">Escolha a sala acima para começar.</p>
        </Cartao>
      )}
    </div>
  );
}

function SalaAtual({ sala }: { sala: Sala }) {
  const { sessao, aventura, enviar, roteiro } = useMestre();
  const imagemDoAlvo = useImagemDoAlvo();
  const [lendo, setLendo] = useState(false);
  const tempo = useTempo(sessao.cronometro, sala.id);
  const { publico, mestre } = sala;
  const estourou = tempo.sala > tempo.previsto;
  const noTelao = sessao.modoTelao === "cenario";
  const secoes = roteiroDaSala(
    secoesDoRoteiro(roteiro),
    publico.textoLeitura,
    mestre.saidas.length === 0,
  );

  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="flex-1">{publico.nome}</h2>
        <span
          data-testid="tempo-da-sala"
          className={cx(
            "rounded-lg border px-2 py-1",
            estourou ? "border-perigo bg-perigo-fundo font-bold" : "border-borda",
          )}
        >
          ⏱ {relogio(tempo.sala)} de {mestre.tempoMinutos} min{estourou && " — passou do previsto"}
        </span>
        {secoes.length > 0 && <Botao onClick={() => setLendo(true)}>📖 Roteiro desta parte</Botao>}
      </div>

      <Cartao titulo="Leia em voz alta">
        <div className="flex flex-wrap gap-3">
          <p data-testid="texto-leitura" className="min-w-72 flex-1 text-lg leading-relaxed">
            {publico.textoLeitura}
          </p>
          <div className="flex w-52 flex-col gap-2">
            <Mini
              imagem={imagemDoAlvo("cenario", sala.id)}
              className="h-28 w-full"
              semImagem="Cenário sem imagem: o telão mostra o nome da sala."
            />
            <BotaoDeAcao
              variante={noTelao ? "primario" : "secundario"}
              ligado={noTelao}
              rotulo="Mostrar o cenário no telão"
              fazer={() => enviar("sessao.telao", { modo: "cenario", imagemId: null, alvo: null })}
            >
              <AoTelao nome="📺 Cenário no telão" />
            </BotaoDeAcao>
            <BotaoDeAcao
              rotulo="Mostrar o cenário nos celulares"
              fazer={() => enviar("sessao.celulares", { alvo: { tipo: "cenario", id: sala.id } })}
            >
              <AosCelulares />
            </BotaoDeAcao>
          </div>
        </div>
      </Cartao>

      <Cartao titulo="Se travar, faça isto" className="border-ouro!">
        <p>{mestre.seTravar || "—"}</p>
      </Cartao>

      <Cartao titulo="Notas do mestre">
        <p className="mb-2">{mestre.descricao}</p>
        {paragrafosDasNotas(mestre.notas).map((p, i) => (
          <p key={i} className="mb-2">
            {p.titulo && <strong className="text-ouro">{p.titulo}</strong>} {p.texto}
          </p>
        ))}
      </Cartao>

      {mestre.encontros.length > 0 && (
        <Cartao titulo="Encontros">
          <ul className="flex flex-col gap-3">
            {mestre.encontros.map((e) => (
              <ItemDeEncontro key={e.id} encontro={e} />
            ))}
          </ul>
        </Cartao>
      )}

      {mestre.testes.length > 0 && (
        <Cartao titulo="Testes">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr>
                <th className="border border-borda p-1 text-left">Quando</th>
                <th className="border border-borda p-1">Teste e CD</th>
                <th className="border border-borda p-1 text-left">Sucesso</th>
                <th className="border border-borda p-1 text-left">Falha</th>
              </tr>
            </thead>
            <tbody>
              {mestre.testes.map((t) => (
                <tr key={t.descricao}>
                  <td className="border border-borda p-1">{t.descricao}</td>
                  <td className="border border-borda p-1 text-center whitespace-nowrap">
                    <NomeDoTeste atributo={t.atributo} periciaId={t.periciaId} />
                    <strong className="block text-base">CD {t.cd}</strong>
                  </td>
                  <td className="border border-borda p-1">{t.sucesso}</td>
                  <td className="border border-borda p-1">{t.falha || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Cartao>
      )}

      {mestre.pistas.length > 0 && <Pistas sala={sala} />}

      <Mapa />

      {mestre.saidas.length > 0 && (
        <Cartao titulo="Saídas">
          <ul className="flex flex-col gap-2">
            {mestre.saidas.map((s) => (
              <li key={s.salaId} className="flex flex-wrap items-center gap-2">
                <span className="flex-1">{s.descricao}</span>
                <BotaoDeAcao fazer={() => enviar("sessao.sala", { salaId: s.salaId })}>
                  Ir para {aventura?.salas.find((x) => x.id === s.salaId)?.publico.nome} →
                </BotaoDeAcao>
              </li>
            ))}
          </ul>
        </Cartao>
      )}

      {lendo && (
        <Folha titulo="Roteiro desta parte" aoFechar={() => setLendo(false)}>
          {secoes.map((s) => (
            <section key={s.titulo}>
              <h3 className="text-ouro">{s.titulo}</h3>
              <Texto>{s.corpo}</Texto>
            </section>
          ))}
        </Folha>
      )}
    </>
  );
}

function NomeDoTeste({
  atributo,
  periciaId,
}: {
  atributo: Parameters<typeof nomeDoAtributo>[0];
  periciaId: string | null;
}) {
  const { catalogo } = useMestre();
  const pericia = periciaId ? catalogo.pericias.get(periciaId)?.nome : null;
  return <>{pericia ?? nomeDoAtributo(atributo)}</>;
}

function Pistas({ sala }: { sala: Sala }) {
  const { sessao, enviar } = useMestre();
  return (
    <Cartao titulo="Pistas">
      <ul className="flex flex-col gap-3">
        {sala.mestre.pistas.map((p) => {
          const revelada = sessao.pistasReveladas.some((r) => r.pistaId === p.id);
          return (
            <li key={p.id} className="rounded-lg border border-borda p-2">
              <p>
                {p.essencial && <Etiqueta tom="ouro">essencial</Etiqueta>}{" "}
                {revelada && <Etiqueta tom="cura">✓ revelada</Etiqueta>} {p.texto}
              </p>
              <p className="mb-1 text-sm text-suave">Como obter: {p.comoObter.join(" · ")}</p>
              <div className="flex flex-wrap items-start gap-1">
                <BotaoDeAcao
                  rotulo={`${revelada ? "Esconder" : "Revelar"} a pista: ${p.texto.slice(0, 40)}`}
                  fazer={() =>
                    enviar("revelar.pista", { pistaId: p.id, revelada: !revelada })
                  }
                >
                  {revelada ? "Esconder" : "Revelar"}
                </BotaoDeAcao>
                <Mostrar alvo={{ tipo: "pista", id: p.id }} nome={p.texto.slice(0, 40)} />
              </div>
            </li>
          );
        })}
      </ul>
    </Cartao>
  );
}

const DIFICULDADES = { baixa: "baixa", moderada: "moderada", alta: "alta" };

function ItemDeEncontro({ encontro }: { encontro: Encontro }) {
  const { sessao, monstros, npcs, enviar, irPara } = useMestre();
  const imagemDoAlvo = useImagemDoAlvo();
  return (
    <li className="rounded-lg border border-borda p-2">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="flex-1 text-ouro">{encontro.nome}</h3>
        {encontro.dificuldade && (
          <Etiqueta>dificuldade {DIFICULDADES[encontro.dificuldade]}</Etiqueta>
        )}
        {encontro.opcional && <Etiqueta>opcional</Etiqueta>}
      </div>
      <p className="text-sm">{encontro.descricao}</p>
      {encontro.saidaSemCombate && (
        <p className="text-sm text-suave">Sem combate: {encontro.saidaSemCombate}</p>
      )}
      <ul className="my-2 flex flex-col gap-2">
        {encontro.monstros.map((m) => {
          const nome = monstros.find((x) => x.id === m.monstroId)?.publico.nome ?? m.monstroId;
          return (
            <li key={m.monstroId} className="flex flex-wrap items-center gap-2">
              <Mini imagem={imagemDoAlvo("monstro", m.monstroId)} semImagem="(sem imagem)" />
              <span className="flex-1">
                {m.quantidade}× <strong>{nome}</strong>
              </span>
              <Mostrar alvo={{ tipo: "monstro", id: m.monstroId }} nome={nome} />
            </li>
          );
        })}
        {encontro.npcs.map((id) => {
          const nome = npcs.find((n) => n.id === id)?.publico.nome ?? id;
          const revelado = sessao.npcsRevelados.some((n) => n.npcId === id);
          return (
            <li key={id} className="flex flex-wrap items-center gap-2">
              <Mini imagem={imagemDoAlvo("npc", id)} semImagem="(sem imagem)" />
              <span className="flex-1">
                <strong>{nome}</strong> {revelado && <Etiqueta tom="cura">✓ apresentado</Etiqueta>}
              </span>
              <Mostrar alvo={{ tipo: "npc", id }} nome={nome} />
            </li>
          );
        })}
      </ul>
      {encontro.monstros.length > 0 && (
        <BotaoDeAcao
          variante="perigo"
          desligado={sessao.rodada > 0}
          titulo={sessao.rodada > 0 ? "Já há um combate em andamento." : undefined}
          rotulo={`Iniciar combate: ${encontro.nome}`}
          fazer={async () => {
            await enviar("combate.iniciar", {
              encontroId: encontro.id,
              monstros: [],
              personagemIds: null,
            });
            irPara("combate");
          }}
        >
          ⚔ Iniciar combate
        </BotaoDeAcao>
      )}
      {encontro.monstros.map((m) => (
        <AvisoDeImagemEscondida key={m.monstroId} monstroId={m.monstroId} />
      ))}
    </li>
  );
}
