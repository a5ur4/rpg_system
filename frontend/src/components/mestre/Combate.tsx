"use client";

import { useState, type FormEvent } from "react";
import { Aviso, BarraDeVida, Botao, Cartao, Confirmacao, cx, Etiqueta } from "@/components/ui";
import type { CombatenteMestre, Monstro, Npc, TipoDano } from "@/lib/api/tipos";
import { ESTADOS, estadoDe, inteiro, soNumero, tipoDeDano } from "@/lib/combate";
import { ATRIBUTOS, dado, lerDados, nomeDoDano, sinal } from "@/lib/ficha/formato";
import { BotaoDeAcao, Erro, useAcao, useMestre } from "./contexto";
import { AvisoDeImagemEscondida, Mini, Mostrar, useImagemDoAlvo } from "./Mostrar";

const TIPOS_DE_DANO: TipoDano[] = [
  "acido",
  "contundente",
  "cortante",
  "eletrico",
  "energia",
  "fogo",
  "frio",
  "necrotico",
  "perfurante",
  "psiquico",
  "radiante",
  "trovejante",
  "veneno",
];

/**
 * A troca de bloco que a aventura prevê, à vista junto do combatente: a de `x` é o monstro
 * `x-enfraquecido`. Nada da aventura fica escrito aqui: o código do site sai da máquina.
 */
const FRACO = "-enfraquecido";
/** O nome não muda ao enfraquecer, então só a marca (do mestre) diz qual bloco vale. */
const enfraquecido = (id: string) => id.endsWith(FRACO);

export function Combate() {
  const { sessao } = useMestre();
  return sessao.rodada ? <EmCombate /> : <SemCombate />;
}

function SemCombate() {
  const { aventura, sessao, monstros, enviar } = useMestre();
  const sala = aventura?.salas.find((s) => s.id === sessao.salaAtualId);
  const encontros = sala?.mestre.encontros.filter((e) => e.monstros.length) ?? [];
  const nomeDe = (id: string) => monstros.find((m) => m.id === id)?.publico.nome ?? id;
  const [monstroId, setMonstroId] = useState("");
  const [quantidade, setQuantidade] = useState("1");
  return (
    <div className="flex flex-col gap-3">
      <Cartao titulo={sala ? `Encontros: ${sala.publico.nome}` : "Encontros da sala"}>
        {!encontros.length && <p className="text-suave">Esta sala não tem encontro de combate.</p>}
        <ul className="flex flex-col gap-2">
          {encontros.map((e) => (
            <li key={e.id} className="flex flex-col gap-2 rounded-lg border border-borda p-2">
              <p>
                <strong>{e.nome}</strong>:{" "}
                {e.monstros.map((m) => `${m.quantidade}× ${nomeDe(m.monstroId)}`).join(", ")}
              </p>
              <BotaoDeAcao
                variante="perigo"
                rotulo={`Iniciar combate: ${e.nome}`}
                fazer={() =>
                  enviar("combate.iniciar", {
                    encontroId: e.id,
                    monstros: [],
                    personagemIds: null,
                  })
                }
              >
                ⚔ Iniciar combate
              </BotaoDeAcao>
              {e.monstros.map((m) => (
                <AvisoDeImagemEscondida key={m.monstroId} monstroId={m.monstroId} />
              ))}
            </li>
          ))}
        </ul>
      </Cartao>
      <Cartao titulo="Outro combate">
        <p className="mb-2 text-sm text-suave">Entram os personagens prontos e o que escolher.</p>
        <div className="flex flex-wrap items-start gap-2">
          <select
            className="campo w-auto! flex-1"
            aria-label="Monstro do combate"
            value={monstroId}
            onChange={(e) => setMonstroId(e.target.value)}
          >
            <option value="">Só os personagens</option>
            {monstros.map((m) => (
              <option key={m.id} value={m.id}>
                {m.publico.nome} ({m.id})
              </option>
            ))}
          </select>
          <input
            className="campo w-20!"
            aria-label="Quantos"
            inputMode="numeric"
            value={quantidade}
            onChange={(e) => setQuantidade(soNumero(e.target.value, 2))}
          />
          <BotaoDeAcao
            fazer={async () =>
              enviar("combate.iniciar", {
                encontroId: null,
                monstros: monstroId
                  ? [{ monstroId, quantidade: inteiro(quantidade || "1"), oculto: false }]
                  : [],
                personagemIds: null,
              })
            }
          >
            Iniciar
          </BotaoDeAcao>
        </div>
      </Cartao>
    </div>
  );
}

function EmCombate() {
  const { sessao, enviar } = useMestre();
  const { iniciativa, turnoCombatenteId, rodada } = sessao;
  const [alvos, setAlvos] = useState<string[]>([]);
  const [aberto, setAberto] = useState("");
  const [encerrando, setEncerrando] = useState(false);
  const fim = useAcao();
  const vez = iniciativa.find((c) => c.id === turnoCombatenteId);
  // O bloco à mão: o que o mestre escolheu, senão o monstro da vez, senão o primeiro.
  const blocoDe =
    iniciativa.find((c) => c.id === aberto) ??
    (vez && vez.tipo !== "personagem" ? vez : iniciativa.find((c) => c.tipo !== "personagem"));
  const marcados = iniciativa.filter((c) => alvos.includes(c.id));
  const monstros = [
    ...new Set(iniciativa.filter((c) => c.tipo === "monstro").map((c) => c.referenciaId)),
  ];
  const faltam = iniciativa.filter((c) => c.aguardandoIniciativa);

  return (
    <div className="flex flex-col gap-2">
      {/* Presos no alto: o turno e os alvos ficam à mão com a lista rolada. */}
      <div className="sticky -top-3 z-10 flex flex-col gap-2 bg-fundo pt-3 pb-1">
        <div className="flex flex-wrap items-start gap-2">
          <h2 className="flex-1">
            Rodada <span data-testid="rodada">{rodada}</span>
            {vez && <span className="font-texto text-base text-suave"> · vez de {vez.nome}</span>}
          </h2>
          <BotaoDeAcao variante="primario" fazer={() => enviar("combate.proximo-turno", {})}>
            {turnoCombatenteId ? "Próximo turno ▶" : "Começar os turnos ▶"}
          </BotaoDeAcao>
          <BotaoDeAcao
            ligado={sessao.modoTelao === "combate"}
            fazer={() => enviar("sessao.telao", { modo: "combate", imagemId: null, alvo: null })}
          >
            📺 Combate no telão
          </BotaoDeAcao>
          <Botao variante="perigo" onClick={() => setEncerrando(true)}>
            Encerrar combate
          </Botao>
        </div>
        <Acoes
          marcados={marcados}
          desmarcar={(ids) => setAlvos((a) => a.filter((x) => !ids.includes(x)))}
        />
      </div>
      <Erro texto={fim.erro} />
      {!turnoCombatenteId && (
        <Aviso>
          Ninguém está na vez: as telas mostram “Preparem-se!”. Com as iniciativas prontas, toque
          em “Começar os turnos ▶”.
        </Aviso>
      )}
      {faltam.length > 0 && (
        <Aviso>Falta a iniciativa de: {faltam.map((c) => c.nome).join(", ")}.</Aviso>
      )}
      {monstros.map((id) => (
        <AvisoDeImagemEscondida key={id} monstroId={id} />
      ))}
      <div className="flex flex-col gap-3 xl:flex-row xl:items-start">
        <ol className="flex min-w-0 flex-[3] flex-col gap-1" aria-label="Ordem de iniciativa">
          {iniciativa.map((c, i) => (
            <Linha
              key={c.id}
              c={c}
              anterior={iniciativa[i - 1]}
              marcado={alvos.includes(c.id)}
              marcar={() =>
                setAlvos((a) => (a.includes(c.id) ? a.filter((x) => x !== c.id) : [...a, c.id]))
              }
              abrir={() => setAberto(c.id)}
              aberto={blocoDe?.id === c.id}
            />
          ))}
        </ol>
        <div className="flex min-w-0 flex-[2] flex-col gap-2">
          {blocoDe && blocoDe.tipo !== "personagem" && <Bloco key={blocoDe.id} c={blocoDe} />}
          <Entrar />
        </div>
      </div>
      {encerrando && (
        <Confirmacao
          titulo="Encerrar o combate?"
          confirmar="Encerrar"
          perigo
          aoFechar={() => setEncerrando(false)}
          aoConfirmar={() => void fim.rodar(() => enviar("combate.encerrar", {}))}
        >
          <p>Os monstros saem da lista. Dá para desfazer.</p>
        </Confirmacao>
      )}
    </div>
  );
}

/** Dano, cura, PV temporários e condições em todos os marcados. */
function Acoes({
  marcados,
  desmarcar,
}: {
  marcados: CombatenteMestre[];
  desmarcar: (ids: string[]) => void;
}) {
  const { enviar, catalogo } = useMestre();
  const [valor, setValor] = useState("");
  const [tipoDano, setTipoDano] = useState<TipoDano | "">("");
  const [critico, setCritico] = useState(false);
  const [reduz, setReduz] = useState(false);
  const [condicao, setCondicao] = useState("");
  const { erro, ocupado, rodar } = useAcao();
  const temPersonagem = marcados.some((c) => c.tipo === "personagem");

  /**
   * Um envio por alvo. O `lote` junta todos num passo só do desfazer. Aplicado, o alvo sai da
   * marcação (a ação seguinte não o pega de novo); o recusado continua marcado.
   */
  const emTodos = (preparar: () => (c: CombatenteMestre, lote: string) => Promise<unknown>) =>
    rodar(async () => {
      if (!marcados.length) throw new Error("Marque ao menos um alvo na lista.");
      const fazer = preparar();
      // `randomUUID` não existe em http (o Wi-Fi).
      const lote = Math.random().toString(36).slice(2, 12);
      const feitos: CombatenteMestre[] = [];
      const recusas: string[] = [];
      for (const c of marcados) {
        try {
          await fazer(c, lote);
          feitos.push(c);
        } catch (e) {
          recusas.push(`${c.nome}: ${e instanceof Error ? e.message : "não deu."}`);
        }
      }
      desmarcar(feitos.map((c) => c.id));
      if (!recusas.length) return;
      const ja = feitos.length ? `Já aplicado em: ${feitos.map((c) => c.nome).join(", ")}. ` : "";
      throw new Error(ja + recusas.join(" · "));
    });

  async function aplicar(o: "dano" | "cura" | "temporario") {
    const ok = await emTodos(() => {
      const numero = inteiro(valor);
      return (c, lote) =>
        o === "dano"
          ? enviar("combate.dano", {
              combatenteId: c.id,
              danos: [{ valor: numero, tipoDano: tipoDano || null }],
              critico,
              reduzMaximo: reduz && c.tipo === "personagem",
              lote,
            })
          : enviar(o === "cura" ? "combate.cura" : "combate.pv-temporario", {
              combatenteId: c.id,
              valor: numero,
              lote,
            });
    });
    if (ok) {
      // O tipo não fica marcado: o próximo golpe não herda resistência do anterior.
      setValor("");
      setTipoDano("");
      setCritico(false);
      setReduz(false);
    }
  }

  return (
    <section
      aria-label="Ações nos alvos"
      className="flex flex-col gap-1 rounded-xl border border-ouro bg-superficie p-2"
    >
      <div className="flex flex-wrap items-center gap-1">
        <span className="min-w-28 text-sm">
          {marcados.length ? (
            <>
              <strong>{marcados.length}</strong> alvo(s):{" "}
              {marcados.map((c) => c.nome).join(", ")}{" "}
              <button
                type="button"
                className="min-h-11 text-ouro underline"
                onClick={() => desmarcar(marcados.map((c) => c.id))}
              >
                limpar
              </button>
            </>
          ) : (
            "Marque os alvos."
          )}
        </span>
        <input
          className="campo w-20! text-center text-lg!"
          aria-label="Quantos PV"
          placeholder="PV"
          inputMode="numeric"
          value={valor}
          onChange={(e) => setValor(soNumero(e.target.value))}
        />
        <select
          className="campo w-36!"
          aria-label="Tipo de dano"
          value={tipoDano}
          onChange={(e) => setTipoDano(e.target.value as TipoDano | "")}
        >
          <option value="">Sem tipo</option>
          {TIPOS_DE_DANO.map((t) => (
            <option key={t} value={t}>
              {tipoDeDano(t)}
            </option>
          ))}
        </select>
        <label className="flex min-h-11 items-center gap-1 text-sm">
          <input type="checkbox" checked={critico} onChange={(e) => setCritico(e.target.checked)} />
          crítico
        </label>
        {temPersonagem && (
          <label className="flex min-h-11 items-center gap-1 text-sm">
            <input type="checkbox" checked={reduz} onChange={(e) => setReduz(e.target.checked)} />
            reduz o máximo de PV
          </label>
        )}
        <Botao variante="perigo" disabled={ocupado} onClick={() => aplicar("dano")}>
          − Dano
        </Botao>
        <Botao variante="cura" disabled={ocupado} onClick={() => aplicar("cura")}>
          + Cura
        </Botao>
        <Botao disabled={ocupado} onClick={() => aplicar("temporario")}>
          Temporários
        </Botao>
      </div>
      <div className="flex flex-wrap items-center gap-1">
        <select
          className="campo w-56!"
          aria-label="Condição"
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
        {[true, false].map((ativa) => (
          <Botao
            key={String(ativa)}
            disabled={ocupado || !condicao}
            onClick={() =>
              emTodos(
                () => (c, lote) =>
                  enviar("combate.condicao", {
                    combatenteId: c.id,
                    condicaoId: condicao,
                    ativa,
                    lote,
                  }),
              )
            }
          >
            {ativa ? "Aplicar condição" : "Tirar condição"}
          </Botao>
        ))}
        {condicao && (
          <span className="flex-1 text-sm text-suave">
            {catalogo.condicoes.get(condicao)?.resumo}
          </span>
        )}
      </div>
      <Erro texto={erro} />
    </section>
  );
}

function Iniciativa({ c }: { c: CombatenteMestre }) {
  const { enviar } = useMestre();
  const [valor, setValor] = useState<string | null>(c.aguardandoIniciativa ? "" : null);
  const { erro, ocupado, rodar } = useAcao();

  async function gravarNumero(numero: number | null) {
    await enviar("combate.iniciativa", { combatenteId: c.id, valor: numero, modo: "normal" });
    setValor(null);
  }

  if (valor === null && !c.aguardandoIniciativa) {
    return (
      <Botao
        className="w-12 px-1 font-titulo text-xl"
        aria-label={`Iniciativa de ${c.nome}: ${c.iniciativa}. Corrigir`}
        onClick={() => setValor("")}
      >
        {c.iniciativa}
      </Botao>
    );
  }
  return (
    <form
      className="flex flex-col gap-1"
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        if (valor) void rodar(async () => gravarNumero(inteiro(valor)));
      }}
    >
      <span className="flex gap-1">
        <input
          className="campo w-14! px-1! text-center"
          aria-label={`Iniciativa de ${c.nome}`}
          placeholder="?"
          inputMode="numeric"
          value={valor ?? ""}
          onChange={(e) => setValor(soNumero(e.target.value, 2))}
        />
        <Botao
          type="submit"
          className="px-2"
          disabled={ocupado || !valor}
          aria-label={`Gravar a iniciativa de ${c.nome}`}
        >
          ✓
        </Botao>
        <Botao
          className="px-2"
          disabled={ocupado}
          aria-label={`Rolar a iniciativa de ${c.nome}`}
          onClick={() => rodar(() => gravarNumero(null))}
        >
          🎲
        </Botao>
      </span>
      <Erro texto={erro} />
    </form>
  );
}

function Linha({
  c,
  anterior,
  marcado,
  marcar,
  aberto,
  abrir,
}: {
  c: CombatenteMestre;
  anterior: CombatenteMestre | undefined;
  marcado: boolean;
  marcar: () => void;
  aberto: boolean;
  abrir: () => void;
}) {
  const { sessao, catalogo, enviar, monstros, recarregar } = useMestre();
  const vez = c.id === sessao.turnoCombatenteId;
  const personagem = c.tipo === "personagem";
  // A troca que a aventura prevê fica na linha dele: é um momento da história.
  const troca = c.tipo === "monstro" ? monstros.find((m) => m.id === c.referenciaId + FRACO) : null;
  const ficha = personagem ? sessao.grupo.find((p) => p.id === c.referenciaId) : undefined;
  const empate = anterior && anterior.iniciativa === c.iniciativa;
  const subir = () => {
    const ids = sessao.iniciativa.map((x) => x.id);
    const i = ids.indexOf(c.id);
    [ids[i - 1], ids[i]] = [ids[i], ids[i - 1]];
    return enviar("combate.desempate", { ids });
  };
  return (
    <li
      aria-current={vez || undefined}
      data-testid={`combatente-${c.nome}`}
      className={cx(
        "flex flex-col gap-1 rounded-lg border-2 p-1",
        vez ? "border-ouro bg-ouro-fundo" : "border-borda bg-superficie",
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex min-h-11 min-w-11 items-center justify-center">
          <input
            type="checkbox"
            className="h-6 w-6"
            aria-label={`Alvo: ${c.nome}`}
            checked={marcado}
            onChange={marcar}
          />
        </label>
        <Iniciativa key={String(c.aguardandoIniciativa)} c={c} />
        <div className="min-w-40 flex-1">
          {personagem ? (
            <strong>
              {vez && "▶ "}
              {c.nome}
            </strong>
          ) : (
            <button
              type="button"
              className={cx("min-h-11 text-left font-bold underline", aberto && "text-ouro")}
              onClick={abrir}
              aria-label={`Ver o bloco de ${c.nome}`}
            >
              {vez && "▶ "}
              {c.nome}
            </button>
          )}
          {enfraquecido(c.referenciaId) && (
            <Etiqueta tom="arcano">↓ enfraquecido</Etiqueta>
          )}
          <p className="text-sm">
            <span data-testid="pv">
              PV {c.pvAtual}/{c.pvMaximo}
            </span>
            {c.pvTemporario > 0 && ` +${c.pvTemporario} temp.`} · CA {c.ca}
            {!personagem && ` · telas: ${ESTADOS[estadoDe(c)]}`}
          </p>
          <BarraDeVida atual={c.pvAtual} maximo={c.pvMaximo} />
        </div>
        {empate && (
          <BotaoDeAcao rotulo={`${c.nome} age antes de ${anterior.nome}`} fazer={subir}>
            ↑
          </BotaoDeAcao>
        )}
        {!personagem && (
          <BotaoDeAcao
            rotulo={`${c.oculto ? "Mostrar" : "Ocultar"} ${c.nome}`}
            ligado={c.oculto}
            fazer={() =>
              enviar("combate.editar", { combatenteId: c.id, nome: null, oculto: !c.oculto })
            }
          >
            {c.oculto ? "🙈 oculto" : "👁"}
          </BotaoDeAcao>
        )}
        <BotaoDeAcao
          rotulo={`Tirar ${c.nome} do combate`}
          fazer={() => enviar("combate.remover", { combatenteId: c.id })}
        >
          ✕
        </BotaoDeAcao>
      </div>
      {troca && (
        <BotaoDeAcao
          variante="primario"
          fazer={async () => {
            await enviar("combate.trocar-bloco", {
              combatenteId: c.id,
              monstroId: troca.id,
              mudarNome: false,
              mudarImagem: true,
            });
            await recarregar();
          }}
        >
          ↓ Enfraquecer: {troca.publico.nome}
        </BotaoDeAcao>
      )}
      {c.condicoes.length > 0 && (
        <ul className="flex flex-wrap gap-1" aria-label={`Condições de ${c.nome}`}>
          {[...new Set(c.condicoes)].map((id) => (
            <li key={id}>
              <BotaoDeAcao
                variante="perigo"
                rotulo={`Tirar ${catalogo.condicoes.get(id)?.nome ?? id} de ${c.nome}`}
                titulo={catalogo.condicoes.get(id)?.resumo}
                className="py-0 text-sm"
                fazer={() =>
                  enviar("combate.condicao", {
                    combatenteId: c.id,
                    condicaoId: id,
                    ativa: false,
                    lote: null,
                  })
                }
              >
                ⚠ {catalogo.condicoes.get(id)?.nome ?? id}
                {id === "exaustao" && ` ${c.condicoes.filter((x) => x === id).length}`} ✕
              </BotaoDeAcao>
            </li>
          ))}
        </ul>
      )}
      {ficha?.estado && c.pvAtual === 0 && (
        <Morrendo
          personagemId={ficha.id}
          nome={c.nome}
          sucessos={ficha.estado.testesContraMorte.sucessos}
          falhas={ficha.estado.testesContraMorte.falhas}
        />
      )}
    </li>
  );
}

export function Morrendo({
  personagemId,
  nome,
  sucessos,
  falhas,
}: {
  personagemId: string;
  nome: string;
  sucessos: number;
  falhas: number;
}) {
  const { enviar } = useMestre();
  const [d20, setD20] = useState("");
  const morto = falhas >= 3;
  const estavel = sucessos >= 3;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {morto ? (
        <Etiqueta tom="perigo">✝ morto</Etiqueta>
      ) : estavel ? (
        <Etiqueta tom="cura">estável</Etiqueta>
      ) : (
        <>
          <span>
            Contra a morte: {sucessos} sucesso(s), {falhas} falha(s)
          </span>
          <input
            className="campo w-16!"
            aria-label={`d20 contra a morte de ${nome}`}
            placeholder="d20"
            inputMode="numeric"
            value={d20}
            onChange={(e) => setD20(soNumero(e.target.value, 2))}
          />
          <BotaoDeAcao
            fazer={async () => {
              await enviar("personagem.teste-morte", {
                personagemId,
                resultado: d20 ? inteiro(d20) : null,
              });
              setD20("");
            }}
          >
            {d20 ? "Anotar" : "🎲 Rolar"}
          </BotaoDeAcao>
          <BotaoDeAcao fazer={() => enviar("personagem.estabilizar", { personagemId })}>
            Estabilizar
          </BotaoDeAcao>
        </>
      )}
    </div>
  );
}

/** O bloco de estatísticas do monstro ou NPC, com rolagens secretas. */
function Bloco({ c }: { c: CombatenteMestre }) {
  const { monstros, npcs, enviar, sessao, catalogo, recarregar } = useMestre();
  const imagemDoAlvo = useImagemDoAlvo();
  const criatura: Monstro | Npc | undefined =
    c.tipo === "monstro"
      ? monstros.find((m) => m.id === c.referenciaId)
      : npcs.find((n) => n.id === c.referenciaId);
  const bloco = criatura?.mestre.estatisticas;
  const [outro, setOutro] = useState("");
  const [mudarNome, setMudarNome] = useState(false);
  const ultima = sessao.rolagens.filter((r) => r.secreta && r.motivo.startsWith(`${c.nome}:`)).at(-1);
  if (!criatura || !bloco) return <Aviso>Sem bloco de estatísticas para {c.nome}.</Aviso>;

  const rolar = (motivo: string, faces: number, quantidade: number, modificador: number) =>
    enviar("dados.rolar", {
      dado: dado(faces),
      quantidade,
      modificador,
      modo: "normal",
      fonte: "virtual",
      resultados: null,
      motivo: `${c.nome}: ${motivo}`.slice(0, 200),
      secreta: true,
    });
  const trocar = async (monstroId: string, comNome: boolean) => {
    await enviar("combate.trocar-bloco", {
      combatenteId: c.id,
      monstroId,
      mudarNome: comNome,
      mudarImagem: true,
    });
    await recarregar();
  };
  const secoes = [
    { titulo: "Traços", lista: bloco.tracos },
    { titulo: "Ações", lista: bloco.acoes },
    { titulo: "Ações bônus", lista: bloco.acoesBonus },
    { titulo: "Reações", lista: bloco.reacoes },
  ];
  const tipo = c.tipo === "monstro" ? ("monstro" as const) : ("npc" as const);

  return (
    <div data-testid="bloco">
    <Cartao titulo={`Bloco: ${c.nome}`}>
      {enfraquecido(c.referenciaId) && (
        <p className="mb-2 rounded-lg border border-arcano bg-arcano-fundo px-2 py-1 font-bold">
          ↓ Em uso: o bloco enfraquecido (ND {bloco.nivelDesafio}). Só você vê esta marca.
        </p>
      )}
      <div className="flex flex-wrap items-start gap-2">
        <Mini imagem={imagemDoAlvo(tipo, c.referenciaId)} semImagem="(sem imagem)" />
        <p className="flex-1 text-sm">
          CA {bloco.ca} · PV {bloco.pv} ({bloco.dadosDeVida}) · {bloco.deslocamentoMetros} m
          <br />
          Percepção passiva {bloco.percepcaoPassiva} · ND {bloco.nivelDesafio}
        </p>
      </div>
      <Mostrar alvo={{ tipo, id: c.referenciaId }} nome={c.nome} />
      <ul className="mt-2 grid grid-cols-6 gap-1 text-center text-sm">
        {ATRIBUTOS.map((a) => (
          <li key={a.id} className="rounded border border-borda">
            <strong className="block">{a.sigla}</strong>
            {sinal(Math.floor((bloco.atributos[a.id] - 10) / 2))}
            <span className="block text-xs text-suave" title="salvaguarda">
              sv {sinal(bloco.salvaguardas[a.id])}
            </span>
          </li>
        ))}
      </ul>
      {(
        [
          ["Vulnerável a", bloco.vulnerabilidades.map(tipoDeDano)],
          ["Resiste a", bloco.resistencias.map(tipoDeDano)],
          [
            "Imune a",
            [
              ...bloco.imunidades.map(tipoDeDano),
              ...bloco.imunidadesCondicao.map((id) => catalogo.condicoes.get(id)?.nome ?? id),
            ],
          ],
        ] as const
      ).map(
        ([rotulo, lista]) =>
          lista.length > 0 && (
            <p key={rotulo} className="text-sm">
              <strong>{rotulo}</strong> {lista.join(", ")}
            </p>
          ),
      )}
      {secoes.map(
        ({ titulo, lista }) =>
          lista.length > 0 && (
            <section key={titulo} className="mt-2">
              <h3 className="text-ouro">{titulo}</h3>
              {lista.map((a) => (
                <div key={a.id} className="mb-2 text-sm">
                  <p>
                    <strong>{a.nome}.</strong> {a.descricao}
                  </p>
                  <div className="flex flex-wrap gap-1">
                    {a.bonusAtaque !== null && (
                      <BotaoDeAcao
                        rotulo={`Rolar ataque: ${a.nome}`}
                        fazer={() => rolar(`ataque com ${a.nome}`, 20, 1, a.bonusAtaque!)}
                      >
                        🎲 d20{sinal(a.bonusAtaque)}
                      </BotaoDeAcao>
                    )}
                    {a.danos.map((d, i) => {
                      const r = lerDados(d.dano);
                      return (
                        r &&
                        r.quantidade > 0 && (
                          <BotaoDeAcao
                            key={i}
                            rotulo={`Rolar dano ${d.dano} de ${a.nome}`}
                            fazer={() =>
                              rolar(
                                `dano ${nomeDoDano(d.tipoDano)} de ${a.nome}`,
                                r.faces,
                                r.quantidade,
                                r.modificador,
                              )
                            }
                          >
                            🎲 {d.dano} {nomeDoDano(d.tipoDano)}
                          </BotaoDeAcao>
                        )
                      );
                    })}
                  </div>
                </div>
              ))}
            </section>
          ),
      )}
      {ultima && (
        <p role="status" className="rounded-lg border border-arcano bg-arcano-fundo p-2">
          🎲 (secreta) {ultima.motivo}: <strong>{ultima.total}</strong>{" "}
          <span className="text-sm">({ultima.resultados.join(", ")})</span>
        </p>
      )}
      {"tatica" in criatura.mestre && criatura.mestre.tatica && (
        <p className="mt-2 text-sm">
          <strong>Tática:</strong> {criatura.mestre.tatica}
        </p>
      )}
      {criatura.mestre.notas && <p className="text-sm text-suave">{criatura.mestre.notas}</p>}
      {c.tipo === "monstro" && (
        <details className="mt-2">
          <summary className="min-h-11 cursor-pointer text-ouro">Trocar o bloco</summary>
          <div className="flex flex-col gap-1">
            <select
              className="campo"
              aria-label="Novo bloco"
              value={outro}
              onChange={(e) => setOutro(e.target.value)}
            >
              <option value="">Escolha o monstro…</option>
              {monstros
                .filter((m) => m.id !== c.referenciaId)
                .map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.publico.nome} ({m.id})
                  </option>
                ))}
            </select>
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={mudarNome}
                onChange={(e) => setMudarNome(e.target.checked)}
              />
              As telas passam a ver o nome novo
            </label>
            <BotaoDeAcao desligado={!outro} fazer={() => trocar(outro, mudarNome)}>
              Trocar
            </BotaoDeAcao>
          </div>
        </details>
      )}
    </Cartao>
    </div>
  );
}

/** Quem entra no meio do combate. */
function Entrar() {
  const { monstros, npcs, sessao, enviar } = useMestre();
  const [quem, setQuem] = useState("");
  const [quantidade, setQuantidade] = useState("1");
  const [oculto, setOculto] = useState(false);
  const foraDoCombate = sessao.grupo.filter(
    (p) => p.finalizado && !sessao.iniciativa.some((c) => c.referenciaId === p.id),
  );
  return (
    <details className="rounded-xl border border-borda bg-superficie p-3">
      <summary className="min-h-11 cursor-pointer text-ouro">➕ Alguém entra no combate</summary>
      <div className="flex flex-col gap-2">
        <select
          className="campo"
          aria-label="Quem entra"
          value={quem}
          onChange={(e) => setQuem(e.target.value)}
        >
          <option value="">Escolha…</option>
          <optgroup label="Monstros">
            {monstros.map((m) => (
              <option key={m.id} value={`monstro:${m.id}`}>
                {m.publico.nome} ({m.id})
              </option>
            ))}
          </optgroup>
          <optgroup label="NPCs com estatísticas">
            {npcs
              .filter((n) => n.mestre.estatisticas)
              .map((n) => (
                <option key={n.id} value={`npc:${n.id}`}>
                  {n.publico.nome}
                </option>
              ))}
          </optgroup>
          <optgroup label="Personagens">
            {foraDoCombate.map((p) => (
              <option key={p.id} value={`personagem:${p.id}`}>
                {p.escolhas.nome}
              </option>
            ))}
          </optgroup>
        </select>
        <label className="flex items-center gap-2">
          Quantos
          <input
            className="campo w-20!"
            inputMode="numeric"
            value={quantidade}
            onChange={(e) => setQuantidade(soNumero(e.target.value, 2))}
          />
        </label>
        <label className="flex min-h-11 items-center gap-2">
          <input type="checkbox" checked={oculto} onChange={(e) => setOculto(e.target.checked)} />
          Oculto das telas
        </label>
        <BotaoDeAcao
          desligado={!quem}
          fazer={async () => {
            const [tipo, id] = quem.split(":");
            await enviar("combate.adicionar", {
              monstroId: tipo === "monstro" ? id : null,
              npcId: tipo === "npc" ? id : null,
              personagemId: tipo === "personagem" ? id : null,
              quantidade: tipo === "personagem" ? 1 : inteiro(quantidade || "1"),
              nome: null,
              iniciativa: null,
              oculto,
              pvTemporario: 0,
            });
            setQuem("");
          }}
        >
          Adicionar ao combate
        </BotaoDeAcao>
      </div>
    </details>
  );
}
