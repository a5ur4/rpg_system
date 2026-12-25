"use client";

import { useCallback, useEffect, useState } from "react";
import { CampoDeRetrato } from "@/components/CampoDeRetrato";
import { FichaImpressa } from "@/components/impressao/FichaImpressa";
import { Sobreposicao } from "@/components/impressao/Folha";
import { Aviso, BarraDeVida, Botao, Cartao, Confirmacao, Etiqueta, Folha, Retrato } from "@/components/ui";
import { urlDoRetrato } from "@/lib/api/cliente";
import type { Jogador, Personagem } from "@/lib/api/tipos";
import { inteiro, soNumero } from "@/lib/combate";
import { ATRIBUTOS, sinal } from "@/lib/ficha/formato";
import { espacos, magiasDe, usos } from "@/lib/ficha/sessao";
import { nomeDeItem } from "@/lib/ficha/catalogo";
import { Morrendo } from "./Combate";
import { BotaoDeAcao, Erro, useAcao, useMestre } from "./contexto";
import { Mostrar } from "./Mostrar";

const nomeDe = (p: Personagem) => p.escolhas.nome || "Sem nome";

/** Os jogadores que entraram, relidos a cada poucos segundos (entrar não muda a sessão). */
function useJogadores() {
  const { api, sessao } = useMestre();
  const [jogadores, setJogadores] = useState<Jogador[] | null>(null);
  const [volta, setVolta] = useState(0);
  const fichas = sessao.grupo.map((p) => `${p.id}:${p.finalizado}`).join();
  useEffect(() => {
    let parado = false;
    const buscar = () =>
      api<Jogador[]>("/api/mestre/jogadores").then(
        (j) => !parado && setJogadores(j),
        () => {},
      );
    void buscar();
    const relogio = setInterval(buscar, 4000);
    return () => {
      parado = true;
      clearInterval(relogio);
    };
  }, [api, fichas, volta]);
  return { jogadores, reler: useCallback(() => setVolta((v) => v + 1), []) };
}

export function Grupo() {
  const { sessao, enviar } = useMestre();
  const { jogadores, reler } = useJogadores();
  const todos = sessao.dadosVirtuais.todos;
  const prontos = sessao.grupo.filter((p) => p.finalizado);
  const rascunhos = sessao.grupo.filter((p) => !p.finalizado);
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-start gap-2">
        <h2 className="flex-1">
          O grupo · {prontos.length} ficha(s) pronta(s)
        </h2>
        <BotaoDeAcao
          ligado={todos}
          variante={todos ? "primario" : "secundario"}
          fazer={() =>
            enviar("sessao.dados-virtuais", { liberado: !todos, personagemId: null })
          }
        >
          🎲 Dados virtuais para todos: {todos ? "ligados" : "desligados"}
        </BotaoDeAcao>
      </div>
      {!prontos.length && (
        <Aviso>Nenhuma ficha pronta ainda. Os jogadores montam as deles pelo celular.</Aviso>
      )}
      <ul className="grid grid-cols-1 gap-2 xl:grid-cols-2">
        {prontos.map((p) => (
          <Heroi key={p.id} p={p} />
        ))}
      </ul>
      <Jogadores jogadores={jogadores} rascunhos={rascunhos} reler={reler} />
    </div>
  );
}

function Heroi({ p }: { p: Personagem }) {
  const { sessao, catalogo, enviar, api } = useMestre();
  const [valor, setValor] = useState("");
  const [condicao, setCondicao] = useState("");
  const [ficha, setFicha] = useState(false);
  const { erro, ocupado, rodar } = useAcao();
  const { derivados, estado } = p;
  if (!derivados || !estado) return null;
  const nome = nomeDe(p);
  const maximo = p.pvMaximoEmVigor ?? 0;
  const virtuais = sessao.dadosVirtuais.porJogador[p.id] ?? sessao.dadosVirtuais.todos;
  const concentrando = estado.concentracaoMagiaId
    ? catalogo.magias.get(estado.concentracaoMagiaId)?.nome
    : null;

  async function aplicar(o: "dano" | "cura" | "temporario" | "corrigir") {
    const ok = await rodar(async () => {
      const numero = inteiro(valor);
      if (o === "dano") {
        return enviar("personagem.dano", {
          personagemId: p.id,
          valor: numero,
          critico: false,
          reduzMaximo: false,
        });
      }
      const tipo =
        o === "cura"
          ? "personagem.cura"
          : o === "temporario"
            ? "personagem.pv-temporario"
            : "personagem.pv";
      return enviar(tipo, { personagemId: p.id, valor: numero });
    });
    if (ok) setValor("");
  }

  return (
    <li className="flex flex-col gap-2 rounded-xl border border-borda bg-superficie p-2">
      <div className="flex items-center gap-2">
        <Retrato
          url={p.retratoImagemId ? urlDoRetrato(p.retratoImagemId) : null}
          nome={nome}
        />
        <p className="min-w-0 flex-1">
          <strong>{nome}</strong>
          <span className="block text-sm text-suave">
            {catalogo.classes.get(p.escolhas.classeId ?? "")?.nome}
            {p.jogador && ` · ${p.jogador}`}
          </span>
        </p>
        <Botao onClick={() => setFicha(true)} aria-label={`Ver a ficha de ${nome}`}>
          Ficha
        </Botao>
      </div>
      <p className="flex flex-wrap gap-x-3" data-testid={`resumo-${nome}`}>
        <span>
          PV{" "}
          <strong>
            {estado.pvAtual}/{maximo}
          </strong>
          {estado.pvTemporario > 0 && ` +${estado.pvTemporario}`}
        </span>
        <span>
          CA <strong>{p.caEmVigor}</strong>
        </span>
        <span title="Percepção passiva">
          Perc. passiva <strong>{derivados.percepcaoPassiva}</strong>
        </span>
        {estado.inspiracao && <Etiqueta tom="ouro">✦ inspiração</Etiqueta>}
        {concentrando && <Etiqueta tom="arcano">concentrando: {concentrando}</Etiqueta>}
      </p>
      <BarraDeVida atual={estado.pvAtual} maximo={maximo} />
      {estado.pvAtual === 0 && (
        <Morrendo
          personagemId={p.id}
          nome={nome}
          sucessos={estado.testesContraMorte.sucessos}
          falhas={estado.testesContraMorte.falhas}
        />
      )}
      {estado.reducaoPvMaximo > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="text-perigo">Máximo de PV reduzido em {estado.reducaoPvMaximo}.</span>
          <BotaoDeAcao
            fazer={() => enviar("personagem.reducao-maximo", { personagemId: p.id, valor: 0 })}
          >
            Restaurar
          </BotaoDeAcao>
        </div>
      )}
      <ul className="flex flex-wrap gap-1 text-sm" aria-label={`Recursos de ${nome}`}>
        {espacos(derivados, estado).map((e) => (
          <li key={e.circulo} className="rounded border border-borda px-2">
            Magia {e.circulo}º: {e.livres}/{e.total}
          </li>
        ))}
        {usos(derivados, estado).map((u) => (
          <li key={u.id} className="rounded border border-borda px-2">
            {u.nome}: {u.livres}/{u.maximo}
          </li>
        ))}
        <li className="rounded border border-borda px-2">
          Dados de Vida: {p.escolhas.nivel - estado.dadosVidaGastos}/{p.escolhas.nivel}
        </li>
        {estado.inventario
          .filter((i) => /poção|água benta/i.test(i.nome))
          .map((i) => (
            <li key={i.nome} className="rounded border border-borda px-2">
              {i.nome}: {i.quantidade}
            </li>
          ))}
        <li className="rounded border border-borda px-2">{estado.pecasDeOuro} PO</li>
      </ul>
      {estado.condicoes.length > 0 && (
        <ul className="flex flex-wrap gap-1" aria-label={`Condições de ${nome}`}>
          {[...new Set(estado.condicoes)].map((id) => (
            <li key={id}>
              <BotaoDeAcao
                variante="perigo"
                className="py-0 text-sm"
                rotulo={`Tirar ${catalogo.condicoes.get(id)?.nome ?? id} de ${nome}`}
                fazer={() =>
                  enviar("personagem.condicao", {
                    personagemId: p.id,
                    condicaoId: id,
                    ativa: false,
                  })
                }
              >
                ⚠ {catalogo.condicoes.get(id)?.nome ?? id} ✕
              </BotaoDeAcao>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-1">
        <input
          className="campo w-16! px-1! text-center"
          aria-label={`Quantos PV em ${nome}`}
          placeholder="PV"
          inputMode="numeric"
          value={valor}
          onChange={(e) => setValor(soNumero(e.target.value, 3))}
        />
        <Botao variante="perigo" className="px-2" disabled={ocupado} onClick={() => aplicar("dano")}>
          − Dano
        </Botao>
        <Botao variante="cura" className="px-2" disabled={ocupado} onClick={() => aplicar("cura")}>
          + Cura
        </Botao>
        <Botao className="px-2" disabled={ocupado} onClick={() => aplicar("temporario")}>
          Temp.
        </Botao>
        <Botao
          className="px-2"
          disabled={ocupado}
          title="Acertar os PV atuais para este número"
          onClick={() => aplicar("corrigir")}
        >
          = PV
        </Botao>
      </div>
      <Erro texto={erro} />
      <details>
        <summary className="min-h-11 cursor-pointer text-ouro">Mais</summary>
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap gap-1">
            <select
              className="campo w-44!"
              aria-label={`Condição para ${nome}`}
              value={condicao}
              onChange={(e) => setCondicao(e.target.value)}
            >
              <option value="">Condição…</option>
              {catalogo.regras.condicoes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nome}
                </option>
              ))}
            </select>
            <BotaoDeAcao
              desligado={!condicao}
              fazer={() =>
                enviar("personagem.condicao", {
                  personagemId: p.id,
                  condicaoId: condicao,
                  ativa: true,
                })
              }
            >
              Aplicar
            </BotaoDeAcao>
          </div>
          <div className="flex flex-wrap items-start gap-1">
            <BotaoDeAcao
              ligado={estado.inspiracao}
              fazer={() =>
                enviar("personagem.inspiracao", {
                  personagemId: p.id,
                  inspiracao: !estado.inspiracao,
                })
              }
            >
              {estado.inspiracao ? "Tirar inspiração" : "✦ Dar inspiração"}
            </BotaoDeAcao>
            <BotaoDeAcao
              ligado={virtuais}
              rotulo={`Dados virtuais de ${nome}: ${virtuais ? "ligados" : "desligados"}`}
              fazer={() =>
                enviar("sessao.dados-virtuais", { liberado: !virtuais, personagemId: p.id })
              }
            >
              🎲 {virtuais ? "virtuais ligados" : "virtuais desligados"}
            </BotaoDeAcao>
            {concentrando && (
              <BotaoDeAcao
                fazer={() =>
                  enviar("personagem.concentracao", { personagemId: p.id, magiaId: null })
                }
              >
                Encerrar concentração
              </BotaoDeAcao>
            )}
            {(["curto", "longo"] as const).map((tipo) => (
              <BotaoDeAcao
                key={tipo}
                fazer={() =>
                  enviar("personagem.descanso", {
                    personagemId: p.id,
                    tipo,
                    resultados: [],
                    virtuais: 0,
                  })
                }
              >
                Descanso {tipo}
              </BotaoDeAcao>
            ))}
          </div>
          <Mostrar alvo={{ tipo: "personagem", id: p.id }} nome={nome} />
          <CampoDeRetrato
            aoEnviar={async (formulario) => {
              await api(`/api/personagens/${p.id}/retrato`, { metodo: "POST", formulario });
            }}
          />
        </div>
      </details>
      {ficha && <FichaDoJogador id={p.id} aoFechar={() => setFicha(false)} />}
    </li>
  );
}

function Jogadores({
  jogadores,
  rascunhos,
  reler,
}: {
  jogadores: Jogador[] | null;
  rascunhos: Personagem[];
  reler: () => void;
}) {
  const { sessao } = useMestre();
  if (!jogadores) return <p className="text-suave">Carregando jogadores…</p>;
  const semDono = rascunhos.filter((p) => !jogadores.some((j) => j.personagemId === p.id));
  return (
    <Cartao titulo={`Jogadores (${jogadores.length})`}>
      {!jogadores.length && <p className="text-suave">Ninguém entrou ainda.</p>}
      <ul className="flex flex-col gap-2">
        {jogadores.map((j) => (
          <LinhaDoJogador
            key={j.id}
            jogador={j}
            ficha={sessao.grupo.find((p) => p.id === j.personagemId)}
            reler={reler}
          />
        ))}
        {semDono.map((p) => (
          <li key={p.id} className="rounded-lg border border-borda p-2">
            Ficha em montagem sem jogador: <strong>{nomeDe(p)}</strong>
          </li>
        ))}
      </ul>
    </Cartao>
  );
}

function LinhaDoJogador({
  jogador,
  ficha,
  reler,
}: {
  jogador: Jogador;
  ficha: Personagem | undefined;
  reler: () => void;
}) {
  const { api } = useMestre();
  const [pin, setPin] = useState<string | null>(null);
  const [confirmando, setConfirmando] = useState<"remover" | "reabrir" | "pin" | null>(null);
  const [aberta, setAberta] = useState(false);
  const [feito, setFeito] = useState("");
  const { erro, rodar } = useAcao();
  const ilegivel = !!jogador.personagemId && !ficha;
  const nomeDaFicha = ficha ? nomeDe(ficha) : null;

  return (
    <li className="flex flex-col gap-1 rounded-lg border border-borda p-2">
      <div className="flex flex-wrap items-center gap-2">
        <strong className="flex-1">{jogador.nome}</strong>
        {!jogador.personagemId ? (
          <Etiqueta>sem ficha</Etiqueta>
        ) : ilegivel ? (
          <Etiqueta tom="perigo">⚠ ficha ilegível</Etiqueta>
        ) : ficha!.finalizado ? (
          <Etiqueta tom="cura">✓ pronta: {nomeDaFicha}</Etiqueta>
        ) : (
          <Etiqueta tom="ouro">montando: {nomeDaFicha}</Etiqueta>
        )}
        {jogador.personagemId && (
          <Botao onClick={() => setAberta(true)} aria-label={`Abrir a ficha de ${jogador.nome}`}>
            Ver
          </Botao>
        )}
        {ficha?.finalizado && (
          <Botao
            onClick={() => setConfirmando("reabrir")}
            aria-label={`Reabrir a ficha de ${jogador.nome}`}
          >
            Reabrir
          </Botao>
        )}
        <Botao onClick={() => setPin("")} aria-label={`Redefinir o PIN de ${jogador.nome}`}>
          PIN
        </Botao>
        <Botao
          variante="perigo"
          onClick={() => setConfirmando("remover")}
          aria-label={`Remover ${jogador.nome}`}
        >
          Remover
        </Botao>
      </div>
      {pin !== null && (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setFeito("");
            setConfirmando("pin");
          }}
        >
          <input
            className="campo w-32!"
            aria-label={`Novo PIN de ${jogador.nome}`}
            placeholder="4 números"
            inputMode="numeric"
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 4))}
          />
          <Botao type="submit" disabled={pin.length !== 4}>
            Gravar PIN
          </Botao>
          <Botao onClick={() => setPin(null)}>Cancelar</Botao>
        </form>
      )}
      {feito && <p role="status">{feito}</p>}
      <Erro texto={erro} />
      {confirmando === "remover" && (
        <Confirmacao
          titulo={`Remover ${jogador.nome}?`}
          confirmar={jogador.personagemId ? "Remover e apagar a ficha" : "Remover"}
          perigo
          aoFechar={() => setConfirmando(null)}
          aoConfirmar={() =>
            void rodar(async () => {
              const extra = jogador.personagemId ? "?apagarFicha=true" : "";
              await api(`/api/mestre/jogadores/${jogador.id}${extra}`, { metodo: "DELETE" });
              reler();
            })
          }
        >
          {jogador.personagemId ? (
            <p>
              A ficha de <strong>{nomeDaFicha ?? "(ilegível)"}</strong> será apagada junto. Não dá
              para desfazer.
            </p>
          ) : (
            <p>Libera a vaga e desconecta os aparelhos dele.</p>
          )}
        </Confirmacao>
      )}
      {confirmando === "pin" && pin !== null && (
        <Confirmacao
          titulo={`Trocar o PIN de ${jogador.nome}?`}
          confirmar="Trocar o PIN"
          aoFechar={() => setConfirmando(null)}
          aoConfirmar={() =>
            void rodar(async () => {
              await api(`/api/mestre/jogadores/${jogador.id}/pin`, {
                metodo: "PUT",
                corpo: { pin },
              });
              setPin(null);
              setFeito("PIN trocado. O jogador entra de novo com ele.");
            })
          }
        >
          <p>
            O novo PIN é <strong>{pin}</strong>. O antigo deixa de valer e {jogador.nome} precisa
            entrar de novo com o novo.
          </p>
        </Confirmacao>
      )}
      {confirmando === "reabrir" && (
        <Confirmacao
          titulo={`Reabrir a ficha de ${nomeDaFicha}?`}
          confirmar="Reabrir"
          aoFechar={() => setConfirmando(null)}
          aoConfirmar={() =>
            void rodar(() =>
              api(`/api/personagens/${jogador.personagemId}/reabrir`, { metodo: "POST" }),
            )
          }
        >
          <p>A ficha volta a rascunho no celular do jogador, para ele editar e finalizar de novo.</p>
        </Confirmacao>
      )}
      {aberta && jogador.personagemId && (
        <FichaDoJogador id={jogador.personagemId} aoFechar={() => setAberta(false)} />
      )}
    </li>
  );
}

/** A ficha lida na hora. A ilegível responde com erro: aí o mestre pode apagá-la. */
export function FichaDoJogador({ id, aoFechar }: { id: string; aoFechar: () => void }) {
  const { api, catalogo, sessao } = useMestre();
  // A sessão deixa de fora a ficha que o servidor não conseguiu ler.
  const fora = !sessao.grupo.some((p) => p.id === id);
  const [ficha, setFicha] = useState<Personagem | null>(null);
  const [falha, setFalha] = useState("");
  const [tentativa, setTentativa] = useState(0);
  const [apagando, setApagando] = useState(false);
  const [imprimindo, setImprimindo] = useState(false);
  const fechar = useCallback(() => setImprimindo(false), []);
  const { erro, rodar } = useAcao();

  useEffect(() => {
    let parado = false;
    api<Personagem>(`/api/personagens/${id}`).then(
      (lida) => {
        if (parado) return;
        setFicha(lida);
        setFalha("");
      },
      (e: unknown) =>
        !parado && setFalha(e instanceof Error ? e.message : "Não deu para abrir a ficha."),
    );
    return () => {
      parado = true;
    };
  }, [api, id, fora, tentativa]);

  const { derivados, estado, escolhas } = ficha ?? {};
  return (
    <Folha titulo={ficha ? `Ficha de ${nomeDe(ficha)}` : "Ficha"} aoFechar={aoFechar}>
      {/* Só a ficha que a sessão não conseguiu ler pode ser apagada daqui. Uma queda de
          rede ao abrir uma ficha boa pede outra tentativa, não a exclusão. */}
      {falha && fora && (
        <>
          {/* O erro 500 chega ao navegador como falha de rede (sem CORS): quem diz é a sessão. */}
          <Aviso tom="perigo">
            Esta ficha está ilegível no banco e não dá para abrir. A sessão continua sem ela.
          </Aviso>
          <Botao variante="perigo" onClick={() => setApagando(true)}>
            Apagar esta ficha
          </Botao>
        </>
      )}
      {falha && !fora && (
        <>
          <Aviso tom="perigo">{falha}</Aviso>
          <Botao
            onClick={() => {
              setFalha("");
              setTentativa((t) => t + 1);
            }}
          >
            Tentar de novo
          </Botao>
        </>
      )}
      <Erro texto={erro} />
      {!ficha && !falha && <p>Carregando…</p>}
      {ficha && escolhas && (
        <>
          {derivados && (
            <Botao onClick={() => setImprimindo(true)}>🖨 Imprimir a ficha</Botao>
          )}
          {imprimindo && (
            <Sobreposicao aoFechar={fechar}>
              <FichaImpressa catalogo={catalogo} personagem={ficha} />
            </Sobreposicao>
          )}
          <p>
            {catalogo.especies.get(escolhas.especieId ?? "")?.nome}{" "}
            {catalogo.classes.get(escolhas.classeId ?? "")?.nome} nível {escolhas.nivel} ·{" "}
            {catalogo.antecedentes.get(escolhas.antecedenteId ?? "")?.nome}
            {!ficha.finalizado && " · ainda em montagem"}
          </p>
          {derivados && (
            <>
              <p>
                PV máximo {derivados.pvMaximo} · CA {derivados.ca} · Iniciativa{" "}
                {sinal(derivados.iniciativa)} · Percepção passiva {derivados.percepcaoPassiva}
                {derivados.conjuracao &&
                  ` · Magia: ataque ${sinal(derivados.conjuracao.bonusAtaque)}, CD ${derivados.conjuracao.cd}`}
              </p>
              <ul className="grid grid-cols-3 gap-1 text-center">
                {ATRIBUTOS.map((a) => (
                  <li key={a.id} className="rounded border border-borda">
                    <strong>
                      {a.sigla} {derivados.atributos[a.id]}
                    </strong>
                    <span className="block text-sm">
                      teste {sinal(derivados.modificadores[a.id])} · salv.{" "}
                      {sinal(derivados.salvaguardas[a.id])}
                    </span>
                  </li>
                ))}
              </ul>
              <p>
                <strong>Perícias treinadas:</strong>{" "}
                {derivados.proficiencias.pericias
                  .map(
                    (x) => `${catalogo.pericias.get(x)?.nome ?? x} ${sinal(derivados.pericias[x])}`,
                  )
                  .join(", ") || "nenhuma"}
              </p>
              <p>
                <strong>Ataques:</strong>{" "}
                {derivados.ataques.map((a) => `${a.nome} ${sinal(a.bonus)} (${a.dano})`).join(", ")}
              </p>
              {[...Object.values(magiasDe(catalogo, ficha)).flat()].length > 0 && (
                <p>
                  <strong>Magias:</strong>{" "}
                  {[...Object.values(magiasDe(catalogo, ficha)).flat()]
                    .map((x) => catalogo.magias.get(x)?.nome)
                    .join(", ")}
                </p>
              )}
            </>
          )}
          {estado && (
            <p>
              <strong>Mochila:</strong>{" "}
              {estado.inventario
                .map((i) => `${i.quantidade}× ${i.nome || nomeDeItem(catalogo, i.itemId ?? "")}`)
                .join(", ") || "vazia"}
            </p>
          )}
          {(
            [
              ["Conceito", escolhas.detalhes.conceito],
              ["Aparência", escolhas.detalhes.aparencia],
              ["Personalidade", escolhas.detalhes.tracos.join(" ")],
              ["Por que entrou", escolhas.detalhes.motivacao],
              ["Vínculo", escolhas.detalhes.vinculo],
            ] as const
          ).map(
            ([titulo, texto]) =>
              texto && (
                <p key={titulo}>
                  <strong>{titulo}:</strong> {texto}
                </p>
              ),
          )}
        </>
      )}
      {apagando && (
        <Confirmacao
          titulo="Apagar a ficha?"
          confirmar="Apagar"
          perigo
          aoFechar={() => setApagando(false)}
          aoConfirmar={() =>
            void rodar(async () => {
              await api(`/api/personagens/${id}`, { metodo: "DELETE" });
              aoFechar();
            })
          }
        >
          <p>O jogador continua na mesa e pode montar outra. Não dá para desfazer.</p>
        </Confirmacao>
      )}
    </Folha>
  );
}
