"use client";

import { useState, type FormEvent } from "react";
import { AreaDeTexto, Botao, Campo, Cartao, Confirmacao, Folha } from "@/components/ui";
import type {
  Acao,
  Atributo,
  BlocoEstatisticas,
  ImagemMestre,
  Monstro,
  Npc,
  Tamanho,
  TipoDano,
} from "@/lib/api/tipos";
import { tipoDeDano } from "@/lib/combate";
import { ATRIBUTOS } from "@/lib/ficha/formato";
import { Erro, useAcao, useMestre } from "./contexto";
import { Mini, Mostrar } from "./Mostrar";

type Tipo = "monstro" | "npc";

export function slug(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 70)
    .replace(/-+$/, "");
}

function idLivre(nome: string, usados: string[], reserva: string): string {
  const base = slug(nome) || reserva;
  let id = base;
  for (let n = 2; usados.includes(id); n++) id = `${base}-${n}`;
  return id;
}

export function Criaturas() {
  const { monstros, npcs, imagens } = useMestre();
  const [editando, setEditando] = useState<{ tipo: Tipo; criatura: Monstro | Npc | null } | null>(
    null,
  );
  return (
    <div className="flex flex-col gap-3">
      {(
        [
          ["monstro", "Monstros", monstros],
          ["npc", "NPCs", npcs],
        ] as const
      ).map(([tipo, titulo, lista]) => (
        <Cartao
          key={tipo}
          titulo={titulo}
          acao={
            <Botao onClick={() => setEditando({ tipo, criatura: null })}>
              ➕ Criar {tipo === "monstro" ? "monstro" : "NPC"}
            </Botao>
          }
        >
          <ul className="grid grid-cols-1 gap-2 xl:grid-cols-2">
            {lista.map((c) => (
              <li
                key={c.id}
                data-testid={`criatura-${c.id}`}
                className="flex flex-col gap-2 rounded-lg border border-borda p-2"
              >
                <div className="flex gap-2">
                  <Mini
                    imagem={imagens.find((i) => i.id === c.publico.imagemId)}
                    semImagem="(sem imagem)"
                    className="h-20 w-16"
                  />
                  <div className="min-w-0 flex-1">
                    <p className="font-bold">
                      {c.publico.nome}
                      {/* Dois com o mesmo nome (o chefe e a versão fraca): o id desempata. */}
                      {lista.filter((x) => x.publico.nome === c.publico.nome).length > 1 && (
                        <span className="font-normal text-suave"> ({c.id})</span>
                      )}
                    </p>
                    <p className="text-sm text-suave">{c.publico.aparencia}</p>
                    {"segredo" in c.mestre && (
                      <details className="text-sm">
                        <summary className="cursor-pointer text-ouro">Voz e segredo</summary>
                        <p>
                          <strong>Voz:</strong> {c.mestre.voz}
                        </p>
                        <p>
                          <strong>Objetivo:</strong> {c.mestre.objetivo}
                        </p>
                        <p>
                          <strong>Segredo:</strong> {c.mestre.segredo}
                        </p>
                        {c.mestre.notas && <p>{c.mestre.notas}</p>}
                      </details>
                    )}
                  </div>
                </div>
                <div className="flex flex-wrap items-start gap-1">
                  <Mostrar alvo={{ tipo, id: c.id }} nome={c.publico.nome} />
                  <Botao
                    onClick={() => setEditando({ tipo, criatura: c })}
                    aria-label={`Editar ${c.publico.nome} (${c.id})`}
                  >
                    Editar
                  </Botao>
                </div>
              </li>
            ))}
          </ul>
        </Cartao>
      ))}
      {editando && (
        <Formulario
          key={`${editando.tipo}:${editando.criatura?.id ?? ""}`}
          tipo={editando.tipo}
          criatura={editando.criatura}
          aoFechar={() => setEditando(null)}
        />
      )}
    </div>
  );
}

type AcaoNoForm = {
  original: Acao | null;
  nome: string;
  descricao: string;
  bonus: string;
  dano: string;
  tipoDano: TipoDano;
};

const TAMANHOS: Tamanho[] = ["miudo", "pequeno", "medio", "grande", "enorme", "imenso"];
const DANOS: TipoDano[] = [
  "cortante",
  "perfurante",
  "contundente",
  "acido",
  "eletrico",
  "energia",
  "fogo",
  "frio",
  "necrotico",
  "psiquico",
  "radiante",
  "trovejante",
  "veneno",
];

function numerosDe(bloco: BlocoEstatisticas | null) {
  const atributo = (a: Atributo) => String(bloco?.atributos[a] ?? 10);
  const salva = (a: Atributo) => String(bloco?.salvaguardas[a] ?? 0);
  return {
    ca: String(bloco?.ca ?? 12),
    pv: String(bloco?.pv ?? 10),
    dadosDeVida: bloco?.dadosDeVida ?? "2d8",
    deslocamentoMetros: String(bloco?.deslocamentoMetros ?? 9),
    percepcaoPassiva: String(bloco?.percepcaoPassiva ?? 10),
    nivelDesafio: bloco?.nivelDesafio ?? "1/4",
    xp: String(bloco?.xp ?? 50),
    bonusProficiencia: String(bloco?.bonusProficiencia ?? 2),
    tipo: bloco?.tipo ?? "Humanoide",
    alinhamento: bloco?.alinhamento ?? "Neutro",
    tamanho: bloco?.tamanho ?? ("medio" as Tamanho),
    atributos: Object.fromEntries(ATRIBUTOS.map((a) => [a.id, atributo(a.id)])),
    salvaguardas: Object.fromEntries(ATRIBUTOS.map((a) => [a.id, salva(a.id)])),
  };
}

function acoesDe(bloco: BlocoEstatisticas | null): AcaoNoForm[] {
  return (bloco?.acoes ?? []).map((a) => ({
    original: a,
    nome: a.nome,
    descricao: a.descricao,
    bonus: a.bonusAtaque === null ? "" : String(a.bonusAtaque),
    dano: a.danos[0]?.dano ?? "",
    tipoDano: a.danos[0]?.tipoDano ?? "cortante",
  }));
}

function Formulario({
  tipo,
  criatura,
  aoFechar,
}: {
  tipo: Tipo;
  criatura: Monstro | Npc | null;
  aoFechar: () => void;
}) {
  const { monstros, npcs, imagens, sessao, api, recarregar } = useMestre();
  const npc = tipo === "npc" ? (criatura as Npc | null) : null;
  // NPC que os jogadores já conhecem: a imagem dele aparece para eles na hora.
  const conhecido = !!npc && sessao.npcsRevelados.some((r) => r.npcId === npc.id);
  const inicial = criatura?.mestre.estatisticas ?? null;
  const [nome, setNome] = useState(criatura?.publico.nome ?? "");
  const [aparencia, setAparencia] = useState(criatura?.publico.aparencia ?? "");
  const [imagemId, setImagemId] = useState(criatura?.publico.imagemId ?? "");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [copiado, setCopiado] = useState<BlocoEstatisticas | null>(inicial);
  const [n, setN] = useState(() => numerosDe(inicial));
  const [acoes, setAcoes] = useState(() => acoesDe(inicial));
  const [comBloco, setComBloco] = useState(tipo === "monstro" || !!inicial);
  const [textos, setTextos] = useState({
    tatica: tipo === "monstro" ? ((criatura as Monstro | null)?.mestre.tatica ?? "") : "",
    notas: criatura?.mestre.notas ?? "",
    voz: npc?.mestre.voz ?? "",
    objetivo: npc?.mestre.objetivo ?? "",
    segredo: npc?.mestre.segredo ?? "",
  });
  const [apagando, setApagando] = useState(false);
  // Um toque fora ou Esc não joga fora o que foi digitado sem perguntar.
  const [mexido, setMexido] = useState(false);
  const [descartando, setDescartando] = useState(false);
  const { erro, ocupado, rodar } = useAcao();
  const caminho = tipo === "monstro" ? "/api/monstros" : "/api/npcs";

  function copiarDe(id: string) {
    const bloco = monstros.find((m) => m.id === id)?.mestre.estatisticas ?? null;
    setCopiado(bloco);
    setN(numerosDe(bloco));
    setAcoes(acoesDe(bloco));
  }

  function montarBloco(): BlocoEstatisticas {
    const numeros = (mapa: Record<string, string>) =>
      Object.fromEntries(
        ATRIBUTOS.map((a) => [a.id, Number(mapa[a.id])]),
      ) as unknown as BlocoEstatisticas["atributos"];
    const usados: string[] = [];
    const montadas = acoes
      .filter((a) => a.nome.trim())
      .map((a): Acao => {
        const id = a.original?.id ?? idLivre(a.nome, usados, "acao");
        usados.push(id);
        // Só o primeiro dano é editado aqui; os outros do bloco original ficam.
        const outros = a.original?.danos.slice(1) ?? [];
        return {
          id,
          nome: a.nome,
          descricao: a.descricao || a.nome,
          bonusAtaque: a.bonus.trim() ? Number(a.bonus) : null,
          cd: a.original?.cd ?? null,
          danos: a.dano.trim()
            ? [{ dano: a.dano.replace(/\s/g, ""), tipoDano: a.tipoDano }, ...outros]
            : [],
        };
      });
    return {
      tamanho: n.tamanho,
      tipo: n.tipo,
      alinhamento: n.alinhamento,
      ca: Number(n.ca),
      pv: Number(n.pv),
      dadosDeVida: n.dadosDeVida,
      deslocamentoMetros: Number(n.deslocamentoMetros.replace(",", ".")),
      atributos: numeros(n.atributos),
      salvaguardas: numeros(n.salvaguardas),
      percepcaoPassiva: Number(n.percepcaoPassiva),
      nivelDesafio: n.nivelDesafio,
      xp: Number(n.xp),
      bonusProficiencia: Number(n.bonusProficiencia),
      pericias: copiado?.pericias ?? {},
      vulnerabilidades: copiado?.vulnerabilidades ?? [],
      resistencias: copiado?.resistencias ?? [],
      imunidades: copiado?.imunidades ?? [],
      imunidadesCondicao: copiado?.imunidadesCondicao ?? [],
      sentidos: copiado?.sentidos ?? [],
      idiomas: copiado?.idiomas ?? [],
      tracos: copiado?.tracos ?? [],
      acoes: montadas,
      acoesBonus: copiado?.acoesBonus ?? [],
      reacoes: copiado?.reacoes ?? [],
    };
  }

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const ok = await rodar(async () => {
      let imagem = imagemId || null;
      if (arquivo) {
        const formulario = new FormData();
        formulario.append("arquivo", arquivo);
        formulario.append("tipo", tipo);
        formulario.append("titulo", nome);
        const enviada = await api<ImagemMestre>("/api/imagens", { metodo: "POST", formulario });
        imagem = enviada.id;
        // Se o resto falhar, a imagem já está na biblioteca: não envie de novo.
        setImagemId(enviada.id);
        setArquivo(null);
      }
      const lista = tipo === "monstro" ? monstros : npcs;
      const id = criatura?.id ?? idLivre(nome, lista.map((c) => c.id), tipo);
      const publico = { nome, aparencia, imagemId: imagem };
      const corpo =
        tipo === "monstro"
          ? {
              id,
              nomeOriginal: criatura?.nomeOriginal ?? null,
              publico,
              mestre: {
                estatisticas: montarBloco(),
                paginaSrd: (criatura as Monstro | null)?.mestre.paginaSrd ?? null,
                adaptacao: (criatura as Monstro | null)?.mestre.adaptacao ?? null,
                tatica: textos.tatica,
                notas: textos.notas,
              },
            }
          : {
              id,
              nomeOriginal: criatura?.nomeOriginal ?? null,
              publico,
              mestre: {
                voz: textos.voz,
                objetivo: textos.objetivo,
                segredo: textos.segredo,
                notas: textos.notas,
                estatisticas: comBloco ? montarBloco() : null,
              },
            };
      await api(criatura ? `${caminho}/${id}` : caminho, {
        metodo: criatura ? "PUT" : "POST",
        corpo,
      });
      await recarregar();
    });
    if (ok) aoFechar();
  }

  const texto = (chave: keyof typeof textos, rotulo: string, obrigatorio = false) => (
    <AreaDeTexto
      rotulo={rotulo}
      required={obrigatorio}
      value={textos[chave]}
      onChange={(e) => setTextos({ ...textos, [chave]: e.target.value })}
    />
  );
  const numero = (chave: Exclude<keyof typeof n, "atributos" | "salvaguardas">, rotulo: string) => (
    <Campo rotulo={rotulo} value={n[chave]} onChange={(e) => setN({ ...n, [chave]: e.target.value })} />
  );
  const mudarAcao = (i: number, mudanca: Partial<AcaoNoForm>) =>
    setAcoes(acoes.map((a, j) => (j === i ? { ...a, ...mudanca } : a)));

  return (
    <Folha
      titulo={criatura ? `Editar ${criatura.publico.nome}` : `Novo ${tipo === "npc" ? "NPC" : "monstro"}`}
      aoFechar={() => (mexido ? setDescartando(true) : aoFechar())}
    >
      <form onSubmit={salvar} onChange={() => setMexido(true)} className="flex flex-col gap-3">
        <Campo
          rotulo="Nome que todos veem"
          required
          value={nome}
          onChange={(e) => setNome(e.target.value)}
        />
        <AreaDeTexto
          rotulo="Aparência (os jogadores podem ler)"
          required
          value={aparencia}
          onChange={(e) => setAparencia(e.target.value)}
        />
        <label className="flex flex-col gap-1 font-bold">
          Imagem da biblioteca
          <select
            className="campo font-normal"
            value={imagemId}
            onChange={(e) => setImagemId(e.target.value)}
          >
            <option value="">Sem imagem</option>
            {imagemId && !imagens.some((i) => i.id === imagemId) && (
              <option value={imagemId}>A da aventura ({imagemId}), ainda não enviada</option>
            )}
            {imagens.map((i) => (
              <option key={i.id} value={i.id}>
                {i.titulo}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 font-bold">
          Ou enviar uma imagem nova
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="campo font-normal"
            onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
          />
        </label>
        {conhecido && (
          <p className="text-sm font-bold text-ouro">
            ⚠ Os jogadores já conhecem este NPC: a imagem escolhida aparece nos celulares ao salvar.
          </p>
        )}
        {tipo === "npc" && (
          <>
            {texto("voz", "Voz", true)}
            {texto("objetivo", "Objetivo", true)}
            {texto("segredo", "Segredo", true)}
            <label className="flex min-h-11 items-center gap-2">
              <input type="checkbox" checked={comBloco} onChange={(e) => setComBloco(e.target.checked)} />
              Tem estatísticas de combate
            </label>
          </>
        )}
        {comBloco && (
          <>
            <label className="flex flex-col gap-1 font-bold">
              Começar do bloco de
              <select className="campo font-normal" value="" onChange={(e) => copiarDe(e.target.value)}>
                <option value="">Escolha para copiar…</option>
                {monstros.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.publico.nome} ({m.id})
                  </option>
                ))}
              </select>
            </label>
            <div className="grid grid-cols-3 gap-2">
              {numero("ca", "CA")}
              {numero("pv", "PV")}
              {numero("dadosDeVida", "Dados de vida")}
              {numero("deslocamentoMetros", "Deslocamento (m)")}
              {numero("percepcaoPassiva", "Percepção passiva")}
              {numero("nivelDesafio", "Nível de desafio")}
              {numero("xp", "XP")}
              {numero("bonusProficiencia", "Proficiência")}
              <label className="flex flex-col gap-1 font-bold">
                Tamanho
                <select
                  className="campo font-normal"
                  value={n.tamanho}
                  onChange={(e) => setN({ ...n, tamanho: e.target.value as Tamanho })}
                >
                  {TAMANHOS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </label>
              {numero("tipo", "Tipo de criatura")}
              {numero("alinhamento", "Alinhamento")}
            </div>
            {(["atributos", "salvaguardas"] as const).map((grupo) => (
              <fieldset key={grupo} className="grid grid-cols-6 gap-1">
                <legend className="font-bold">
                  {grupo === "atributos" ? "Atributos" : "Salvaguardas"}
                </legend>
                {ATRIBUTOS.map((a) => (
                  <label key={a.id} className="text-center text-sm">
                    {a.sigla}
                    <input
                      className="campo px-1! text-center"
                      inputMode="numeric"
                      value={n[grupo][a.id]}
                      onChange={(e) =>
                        setN({ ...n, [grupo]: { ...n[grupo], [a.id]: e.target.value } })
                      }
                    />
                  </label>
                ))}
              </fieldset>
            ))}
            <fieldset className="flex flex-col gap-2">
              <legend className="font-bold">Ações</legend>
              {acoes.map((a, i) => (
                <div key={i} className="flex flex-col gap-1 rounded-lg border border-borda p-2">
                  <div className="flex gap-1">
                    <input
                      className="campo"
                      aria-label={`Nome da ação ${i + 1}`}
                      placeholder="Nome"
                      value={a.nome}
                      onChange={(e) => mudarAcao(i, { nome: e.target.value })}
                    />
                    <Botao
                      aria-label={`Tirar a ação ${i + 1}`}
                      onClick={() => {
                        setMexido(true);
                        setAcoes(acoes.filter((_, j) => j !== i));
                      }}
                    >
                      ✕
                    </Botao>
                  </div>
                  <textarea
                    className="campo"
                    aria-label={`Descrição da ação ${i + 1}`}
                    placeholder="Descrição"
                    value={a.descricao}
                    onChange={(e) => mudarAcao(i, { descricao: e.target.value })}
                  />
                  <div className="flex gap-1">
                    <input
                      className="campo"
                      aria-label={`Bônus de ataque da ação ${i + 1}`}
                      placeholder="Ataque +"
                      value={a.bonus}
                      onChange={(e) => mudarAcao(i, { bonus: e.target.value })}
                    />
                    <input
                      className="campo"
                      aria-label={`Dano da ação ${i + 1}`}
                      placeholder="Dano (1d6+2)"
                      value={a.dano}
                      onChange={(e) => mudarAcao(i, { dano: e.target.value })}
                    />
                    <select
                      className="campo"
                      aria-label={`Tipo de dano da ação ${i + 1}`}
                      value={a.tipoDano}
                      onChange={(e) => mudarAcao(i, { tipoDano: e.target.value as TipoDano })}
                    >
                      {DANOS.map((d) => (
                        <option key={d} value={d}>
                          {tipoDeDano(d)}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              ))}
              <Botao
                onClick={() =>
                  setAcoes([
                    ...acoes,
                    {
                      original: null,
                      nome: "",
                      descricao: "",
                      bonus: "",
                      dano: "",
                      tipoDano: "cortante",
                    },
                  ])
                }
              >
                ➕ Ação
              </Botao>
            </fieldset>
          </>
        )}
        {tipo === "monstro" && texto("tatica", "Tática")}
        {texto("notas", "Notas")}
        <Erro texto={erro} />
        <div className="flex flex-wrap gap-2">
          <Botao type="submit" variante="primario" disabled={ocupado} className="flex-1">
            {ocupado ? "Salvando…" : "Salvar"}
          </Botao>
          {criatura && (
            <Botao variante="perigo" disabled={ocupado} onClick={() => setApagando(true)}>
              Apagar mudanças
            </Botao>
          )}
        </div>
      </form>
      {descartando && (
        <Confirmacao
          titulo="Descartar o que você digitou?"
          confirmar="Descartar"
          perigo
          aoFechar={() => setDescartando(false)}
          aoConfirmar={aoFechar}
        >
          <p>O que não foi salvo se perde.</p>
        </Confirmacao>
      )}
      {apagando && criatura && (
        <Confirmacao
          titulo={`Apagar ${criatura.publico.nome}?`}
          confirmar="Apagar"
          perigo
          aoFechar={() => setApagando(false)}
          aoConfirmar={() =>
            void rodar(async () => {
              await api(`${caminho}/${criatura.id}`, { metodo: "DELETE" });
              await recarregar();
              aoFechar();
            })
          }
        >
          <p>
            O que você criou é apagado. Um original da aventura que foi editado volta a ser como
            veio.
          </p>
        </Confirmacao>
      )}
    </Folha>
  );
}
