"use client";

import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { Aviso, Botao, Cartao, Confirmacao, cx, Etiqueta, Segmentos } from "@/components/ui";
import type { Associacao, ImagemEsperada, ImagemMestre, TipoAlvo, TipoImagem } from "@/lib/api/tipos";
import { BotaoDeAcao, Erro, useAcao, useMestre } from "./contexto";
import { AoTelao, AosCelulares, Mini, useVistaSemRevelar } from "./Mostrar";

export const TIPOS: { id: TipoImagem; nome: string }[] = [
  { id: "cenario", nome: "Cenário" },
  { id: "monstro", nome: "Monstro" },
  { id: "npc", nome: "NPC" },
  { id: "personagem", nome: "Personagem" },
  { id: "mapa", nome: "Mapa" },
];
const ACEITOS = "image/png,image/jpeg,image/webp";
const AVISO_DO_TITULO =
  "Jogadores e telão veem este título quando a imagem aparece. Não entregue a surpresa nele.";

type NaFila = {
  chave: number;
  arquivo: File;
  previa: string;
  titulo: string;
  tipo: TipoImagem;
  /** Id da imagem esperada que ela ocupa; vazio: avulsa. */
  id: string;
  erro: string;
};

/** O nome do arquivo sem a extensão. Com o id de uma imagem esperada, ela já vem preenchida. */
export function daFila(nome: string, esperadas: ImagemEsperada[]) {
  const semExtensao = nome.replace(/\.[^.]+$/, "");
  const esperada = esperadas.find((e) => e.id === semExtensao.toLowerCase() && !e.enviada);
  return esperada
    ? { id: esperada.id, titulo: esperada.titulo, tipo: esperada.tipo }
    : {
        id: "",
        titulo: semExtensao.replace(/[-_]+/g, " ").trim().slice(0, 200) || "Sem título",
        tipo: "cenario" as TipoImagem,
      };
}

let proximaChave = 0;

export function Imagens({ restaurando }: { restaurando: boolean }) {
  const { imagens, api, recarregar } = useMestre();
  const vistaSemRevelar = useVistaSemRevelar();
  const [esperadas, setEsperadas] = useState<ImagemEsperada[]>([]);
  const [fila, setFila] = useState<NaFila[]>([]);
  const [filtro, setFiltro] = useState<TipoImagem | "todas">("todas");
  const [busca, setBusca] = useState("");
  const [sobre, setSobre] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const escolher = useRef<HTMLInputElement>(null);
  const enviadas = imagens.map((i) => i.id).join();

  useEffect(() => {
    api<ImagemEsperada[]>("/api/imagens/esperadas").then(setEsperadas, () => {});
  }, [api, enviadas]);

  const acrescentar = useCallback(
    (arquivos: Iterable<File>, esperada?: ImagemEsperada) => {
      const novos = [...arquivos].map((arquivo) => ({
        chave: ++proximaChave,
        arquivo,
        previa: URL.createObjectURL?.(arquivo) ?? "",
        ...(esperada
          ? { id: esperada.id, titulo: esperada.titulo, tipo: esperada.tipo }
          : daFila(arquivo.name, esperadas)),
        erro: "",
      }));
      setFila((f) => [...f, ...novos]);
    },
    [esperadas],
  );

  const mudar = (chave: number, mudanca: Partial<NaFila>) =>
    setFila((f) => f.map((x) => (x.chave === chave ? { ...x, ...mudanca } : x)));
  const tirar = (item: NaFila) => {
    if (item.previa) URL.revokeObjectURL?.(item.previa);
    setFila((f) => f.filter((x) => x.chave !== item.chave));
  };

  async function enviar() {
    setEnviando(true);
    // Um de cada vez; o que falhar fica na fila, com o motivo.
    for (const item of fila) {
      const formulario = new FormData();
      formulario.append("arquivo", item.arquivo);
      formulario.append("tipo", item.tipo);
      formulario.append("titulo", item.titulo);
      if (item.id) formulario.append("id", item.id);
      try {
        await api("/api/imagens", { metodo: "POST", formulario });
        tirar(item);
      } catch (e) {
        mudar(item.chave, { erro: e instanceof Error ? e.message : "Não deu para enviar." });
      }
    }
    await recarregar().catch(() => {});
    setEnviando(false);
  }

  function soltar(e: DragEvent) {
    e.preventDefault();
    setSobre(false);
    if (!restaurando) acrescentar(e.dataTransfer.files);
  }

  const faltam = esperadas.filter((e) => !e.enviada);
  const visiveis = imagens.filter(
    (i) =>
      (filtro === "todas" || i.tipo === filtro) &&
      i.titulo.toLocaleLowerCase("pt-BR").includes(busca.trim().toLocaleLowerCase("pt-BR")),
  );

  return (
    <div className="flex flex-col gap-3">
      <div
        data-testid="soltar-imagens"
        onDragOver={(e) => {
          e.preventDefault();
          setSobre(true);
        }}
        onDragLeave={() => setSobre(false)}
        onDrop={soltar}
        className={cx(
          "flex flex-col items-center gap-2 rounded-xl border-2 border-dashed p-4 text-center",
          sobre ? "border-ouro bg-ouro-fundo" : "border-borda",
        )}
      >
        <p>
          Arraste várias imagens para cá (PNG, JPG ou WebP, até 15 MB). Um arquivo com o id de uma
          imagem da lista “Falta enviar” já vem preenchido.
        </p>
        <Botao disabled={restaurando} onClick={() => escolher.current?.click()}>
          Escolher arquivos
        </Botao>
        <input
          ref={escolher}
          type="file"
          multiple
          accept={ACEITOS}
          aria-label="Arquivos de imagem"
          className="sr-only"
          disabled={restaurando}
          onChange={(e) => {
            acrescentar(e.target.files ?? []);
            e.target.value = "";
          }}
        />
        {restaurando && <p role="status">Restaurando um backup: espere para enviar.</p>}
      </div>

      {fila.length > 0 && (
        <Cartao titulo={`Para enviar (${fila.length})`}>
          <Aviso>{AVISO_DO_TITULO}</Aviso>
          <ul className="my-2 flex flex-col gap-2">
            {fila.map((item) => (
              <li key={item.chave} className="flex flex-wrap items-center gap-2 border-b border-borda pb-2">
                {item.previa && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={item.previa} alt="" className="h-16 w-16 rounded object-contain" />
                )}
                <div className="min-w-60 flex-1">
                  <input
                    className="campo"
                    aria-label={`Título de ${item.arquivo.name}`}
                    value={item.titulo}
                    maxLength={200}
                    disabled={enviando}
                    onChange={(e) => mudar(item.chave, { titulo: e.target.value })}
                  />
                  <p className="text-sm text-suave">
                    Nos celulares aparece: <strong>{item.titulo || "—"}</strong>
                    {item.id && " · ocupa o lugar de uma imagem da aventura"}
                  </p>
                  {item.id && vistaSemRevelar(item.id) && (
                    <p className="text-sm font-bold text-ouro">
                      ⚠ Aparece nos celulares assim que for enviada: {vistaSemRevelar(item.id)}.
                    </p>
                  )}
                </div>
                <select
                  className="campo w-40!"
                  aria-label={`Tipo de ${item.arquivo.name}`}
                  value={item.tipo}
                  disabled={enviando || !!item.id}
                  onChange={(e) => mudar(item.chave, { tipo: e.target.value as TipoImagem })}
                >
                  {TIPOS.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.nome}
                    </option>
                  ))}
                </select>
                <Botao
                  aria-label={`Tirar ${item.arquivo.name} da fila`}
                  disabled={enviando}
                  onClick={() => tirar(item)}
                >
                  ✕
                </Botao>
                <div className="w-full">
                  <Erro texto={item.erro} />
                </div>
              </li>
            ))}
          </ul>
          <Botao
            variante="primario"
            disabled={enviando || restaurando || fila.some((x) => !x.titulo.trim())}
            onClick={enviar}
          >
            {enviando ? "Enviando…" : `Enviar ${fila.length} imagem(ns)`}
          </Botao>
        </Cartao>
      )}

      {/* Recolhida: aberta, empurrava a biblioteca para fora da tela. */}
      <details className="rounded-xl border border-borda bg-superficie p-3">
        <summary className="min-h-11 cursor-pointer text-ouro">
          Falta enviar ({faltam.length} de {esperadas.length})
        </summary>
        <ul className="grid grid-cols-1 gap-1 xl:grid-cols-2">
          {faltam.map((e) => (
            <li key={e.id} className="flex items-center gap-2 rounded-lg border border-borda p-2">
              <p className="min-w-0 flex-1">
                {e.titulo}
                <span className="block truncate text-sm text-suave">
                  {TIPOS.find((t) => t.id === e.tipo)?.nome} · {e.id}
                </span>
              </p>
              <label className="flex min-h-11 cursor-pointer items-center rounded-lg border border-borda bg-realce px-3 focus-within:outline-3 focus-within:outline-ouro">
                Escolher
                <input
                  type="file"
                  accept={ACEITOS}
                  className="sr-only"
                  aria-label={`Arquivo para ${e.titulo}`}
                  disabled={restaurando}
                  onChange={(ev) => {
                    acrescentar(ev.target.files ?? [], e);
                    ev.target.value = "";
                  }}
                />
              </label>
            </li>
          ))}
        </ul>
      </details>

      <div className="flex flex-wrap items-center gap-2">
        <h2 className="flex-1">Biblioteca ({imagens.length})</h2>
        <input
          className="campo w-56!"
          aria-label="Procurar por título"
          placeholder="Procurar…"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>
      <Segmentos
        rotulo="Filtrar por tipo"
        valor={filtro}
        aoMudar={setFiltro}
        opcoes={[{ id: "todas" as const, nome: "Todas" }, ...TIPOS]}
      />
      {!visiveis.length && <p className="text-suave">Nenhuma imagem aqui.</p>}
      <ul className="grid grid-cols-1 gap-2 xl:grid-cols-2">
        {visiveis.map((i) => (
          <ItemDaBiblioteca key={i.id} imagem={i} restaurando={restaurando} />
        ))}
      </ul>
    </div>
  );
}

function ItemDaBiblioteca({
  imagem,
  restaurando,
}: {
  imagem: ImagemMestre;
  restaurando: boolean;
}) {
  const { sessao, api, enviar, recarregar, monstros, npcs, aventura } = useMestre();
  const [titulo, setTitulo] = useState(imagem.titulo);
  const [apagando, setApagando] = useState(false);
  const { erro, ocupado, rodar } = useAcao();
  const revelada = sessao.imagensReveladas.includes(imagem.id);
  const noTelao = sessao.imagemTelaoId === imagem.id;
  const semRevelar = useVistaSemRevelar()(imagem.id);

  /** Muda pela API e relê a biblioteca. */
  const mudar = (fazer: () => Promise<unknown>) =>
    rodar(async () => {
      await fazer();
      await recarregar();
    });

  const alvos: { tipo: TipoAlvo; id: string; nome: string }[] = [
    ...(aventura?.salas ?? []).map((s) => ({
      tipo: "sala" as const,
      id: s.id,
      nome: `Cenário: ${s.publico.nome}`,
    })),
    ...monstros.map((m) => ({
      tipo: "monstro" as const,
      id: m.id,
      nome: `Monstro: ${m.publico.nome} (${m.id})`,
    })),
    ...npcs.map((n) => ({ tipo: "npc" as const, id: n.id, nome: `NPC: ${n.publico.nome}` })),
    ...(imagem.tipo === "personagem" ? sessao.grupo : []).map((p) => ({
      tipo: "personagem" as const,
      id: p.id,
      nome: `Personagem: ${p.escolhas.nome}`,
    })),
  ];
  const nomeDoAlvo = (a: Associacao) =>
    alvos.find((x) => x.tipo === a.alvoTipo && x.id === a.alvoId)?.nome ??
    `${a.alvoTipo}: ${a.alvoId}`;
  const caminho = `/api/imagens/${imagem.id}`;

  return (
    <li
      data-testid={`imagem-${imagem.titulo}`}
      className="flex flex-col gap-2 rounded-xl border border-borda bg-superficie p-2"
    >
      <div className="flex gap-2">
        <Mini imagem={imagem} className="h-24 w-24" />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <form
            className="flex gap-1"
            onSubmit={(e) => {
              e.preventDefault();
              void mudar(() => api(caminho, { metodo: "PATCH", corpo: { titulo, tipo: null } }));
            }}
          >
            <input
              className="campo"
              aria-label={`Título de ${imagem.titulo}`}
              title={AVISO_DO_TITULO}
              value={titulo}
              maxLength={200}
              onChange={(e) => setTitulo(e.target.value)}
            />
            {titulo !== imagem.titulo && (
              <Botao type="submit" disabled={ocupado || !titulo.trim()}>
                Gravar
              </Botao>
            )}
          </form>
          {titulo !== imagem.titulo && (
            <p className="text-sm text-ouro">{AVISO_DO_TITULO}</p>
          )}
          <div className="flex flex-wrap items-center gap-1">
            <select
              className="campo w-40!"
              aria-label={`Tipo de ${imagem.titulo}`}
              value={imagem.tipo}
              disabled={ocupado}
              onChange={(e) =>
                mudar(() =>
                  api(caminho, {
                    metodo: "PATCH",
                    corpo: { titulo: null, tipo: e.target.value },
                  }),
                )
              }
            >
              {TIPOS.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.nome}
                </option>
              ))}
            </select>
            {revelada ? (
              <Etiqueta tom="cura">👁 revelada</Etiqueta>
            ) : semRevelar ? (
              <Etiqueta tom="cura">👁 os jogadores veem</Etiqueta>
            ) : (
              <Etiqueta>🙈 escondida</Etiqueta>
            )}
            {noTelao && <Etiqueta tom="ouro">📺 no telão</Etiqueta>}
          </div>
          {!revelada && semRevelar && (
            <p className="text-sm text-suave">Os jogadores veem porque {semRevelar}.</p>
          )}
          {(revelada || semRevelar || noTelao) && (
            <p className="text-sm text-suave">Um arquivo trocado aparece na hora.</p>
          )}
        </div>
      </div>
      <div className="flex flex-wrap items-start gap-1">
        <BotaoDeAcao
          rotulo={`Mostrar no telão: ${imagem.titulo}`}
          ligado={noTelao}
          className="px-2"
          fazer={() =>
            enviar("sessao.telao", {
              modo: imagem.tipo === "mapa" ? "mapa" : "imagem",
              imagemId: imagem.id,
              alvo: null,
            })
          }
        >
          <AoTelao />
        </BotaoDeAcao>
        <BotaoDeAcao
          rotulo={`Mostrar nos celulares: ${imagem.titulo}`}
          className="px-2"
          fazer={async () => {
            await enviar("sessao.celulares", { alvo: { tipo: "imagem", id: imagem.id } });
            await recarregar();
          }}
        >
          <AosCelulares />
        </BotaoDeAcao>
        <BotaoDeAcao
          rotulo={`${revelada ? "Esconder" : "Revelar"} ${imagem.titulo}`}
          fazer={async () => {
            await enviar("revelar.imagem", { imagemId: imagem.id, revelada: !revelada });
            await recarregar();
          }}
        >
          {revelada ? "Esconder" : "Revelar"}
        </BotaoDeAcao>
        <label className="flex min-h-11 cursor-pointer items-center rounded-lg border border-borda bg-realce px-3 focus-within:outline-3 focus-within:outline-ouro">
          Trocar arquivo
          <input
            type="file"
            accept={ACEITOS}
            className="sr-only"
            aria-label={`Trocar o arquivo de ${imagem.titulo}`}
            disabled={restaurando || ocupado}
            onChange={(e) => {
              const arquivo = e.target.files?.[0];
              e.target.value = "";
              if (!arquivo) return;
              const formulario = new FormData();
              formulario.append("arquivo", arquivo);
              void mudar(() => api(`${caminho}/arquivo`, { metodo: "PUT", formulario }));
            }}
          />
        </label>
        <Botao
          variante="perigo"
          aria-label={`Excluir ${imagem.titulo}`}
          onClick={() => setApagando(true)}
        >
          Excluir
        </Botao>
      </div>
      <div className="flex flex-wrap items-center gap-1">
        <select
          className="campo"
          aria-label={`Associar ${imagem.titulo} a`}
          value=""
          disabled={ocupado}
          onChange={(e) => {
            const [alvoTipo, alvoId] = e.target.value.split(":");
            if (!alvoId) return;
            void mudar(() =>
              api(`${caminho}/associacao`, { metodo: "PUT", corpo: { alvoTipo, alvoId } }),
            );
          }}
        >
          <option value="">Associar a cenário, personagem, monstro ou NPC…</option>
          {alvos.map((a) => (
            <option key={`${a.tipo}:${a.id}`} value={`${a.tipo}:${a.id}`}>
              {a.nome}
            </option>
          ))}
        </select>
        {imagem.associacoes.map((a) => (
          <Botao
            key={`${a.alvoTipo}:${a.alvoId}`}
            className="text-sm"
            disabled={ocupado}
            aria-label={`Desassociar de ${nomeDoAlvo(a)}`}
            onClick={() =>
              mudar(() =>
                api(`${caminho}/associacao?alvoTipo=${a.alvoTipo}&alvoId=${a.alvoId}`, {
                  metodo: "DELETE",
                }),
              )
            }
          >
            🔗 {nomeDoAlvo(a)} ✕
          </Botao>
        ))}
      </div>
      <Erro texto={erro} />
      {apagando && (
        <Confirmacao
          titulo={`Excluir “${imagem.titulo}”?`}
          confirmar="Excluir"
          perigo
          aoFechar={() => setApagando(false)}
          aoConfirmar={() => void mudar(() => api(caminho, { metodo: "DELETE" }))}
        >
          <p>O arquivo é apagado e sai de onde estiver associado. Não dá para desfazer.</p>
        </Confirmacao>
      )}
    </li>
  );
}
