"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AvisoDeConexao } from "@/components/AvisoDeConexao";
import { Aviso, Botao, Carregando, Confirmacao, cx } from "@/components/ui";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type {
  Aventura,
  ImagemMestre,
  Monstro,
  Npc,
  Regras,
  SalaDeJogo,
  SessaoMestre,
} from "@/lib/api/tipos";
import { relogio, SITUACOES } from "@/lib/combate";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { useSessao } from "@/lib/tempo-real/useSessao";
import { Combate } from "./Combate";
import { Conducao, useTempo } from "./Conducao";
import {
  BotaoDeAcao,
  ContextoDoMestre,
  useMestre,
  type AbaDoMestre,
  type Acervo,
  type Contexto,
} from "./contexto";
import { Criaturas } from "./Criaturas";
import { Diario } from "./Diario";
import { Grupo } from "./Grupo";
import { Imagens } from "./Imagens";
import { Previa } from "./Previa";
import { SalaEBackup } from "./SalaEBackup";

const ABAS: { id: AbaDoMestre; nome: string; icone: string }[] = [
  { id: "conducao", nome: "Condução", icone: "🗺" },
  { id: "combate", nome: "Combate", icone: "⚔" },
  { id: "grupo", nome: "Grupo", icone: "👥" },
  { id: "imagens", nome: "Imagens", icone: "🖼" },
  { id: "criaturas", nome: "Monstros e NPCs", icone: "🐉" },
  { id: "mesa", nome: "Mesa e backup", icone: "📡" },
  { id: "diario", nome: "Diário e regras", icone: "📖" },
];

export function Painel({ token, aoSair }: { token: string; aoSair: () => void }) {
  const { sessao, situacao, enviar } = useSessao<SessaoMestre>(token, aoSair);
  const [regras, setRegras] = useState<Regras | null>(null);
  const [acervo, setAcervo] = useState<Acervo | null>(null);
  const catalogo = useMemo(() => regras && montarCatalogo(regras), [regras]);
  const [envios, setEnvios] = useState(0);

  const api = useCallback(
    async <T,>(caminho: string, opcoes: Parameters<typeof pedir>[1] = {}): Promise<T> => {
      const envio = opcoes.formulario ? 1 : 0;
      setEnvios((n) => n + envio);
      try {
        return await pedir<T>(caminho, { ...opcoes, token });
      } catch (e) {
        if (e instanceof ErroApi && e.status === 401) aoSair();
        throw e;
      } finally {
        setEnvios((n) => n - envio);
      }
    },
    [token, aoSair],
  );

  const recarregar = useCallback(async () => {
    const [aventura, imagens, monstros, npcs, roteiro, entrada] = await Promise.all([
      api<Aventura>("/api/mestre/aventura").catch((e: unknown) => {
        if (e instanceof ErroApi && e.status === 404) return null;
        throw e;
      }),
      api<ImagemMestre[]>("/api/imagens"),
      api<Monstro[]>("/api/monstros"),
      api<Npc[]>("/api/npcs"),
      api<{ texto: string }>("/api/mestre/roteiro").then(
        (r) => r.texto,
        () => "",
      ),
      api<SalaDeJogo>("/api/mestre/sala-de-jogo"),
    ]);
    setAcervo({ aventura, imagens, monstros, npcs, roteiro, entrada });
  }, [api]);

  // Na entrada, a cada reconexão e quando um jogador troca de retrato.
  const ligado = situacao === "conectado";
  const retratos = sessao?.grupo.map((p) => p.retratoImagemId).join() ?? "";
  useEffect(() => {
    if (!ligado) return;
    let parado = false;
    let repetir: ReturnType<typeof setTimeout>;
    const buscar = () =>
      Promise.all([api<Regras>("/api/regras").then(setRegras), recarregar()]).catch(() => {
        if (!parado) repetir = setTimeout(buscar, 2000);
      });
    void buscar();
    return () => {
      parado = true;
      clearTimeout(repetir);
    };
  }, [api, recarregar, ligado, retratos]);

  if (!sessao || !catalogo || !acervo) {
    return (
      <>
        <AvisoDeConexao situacao={situacao} />
        <Carregando>Abrindo o painel…</Carregando>
      </>
    );
  }

  return (
    <Telas
      contexto={{
        ...acervo,
        sessao,
        catalogo,
        token,
        situacao,
        enviar,
        api,
        recarregar,
      }}
      aoSair={aoSair}
      enviandoImagens={envios > 0}
    />
  );
}

/** Soltar um arquivo fora da área de envio não pode trocar o painel pela imagem. */
function useSemSoltarFora() {
  useEffect(() => {
    const ignorar = (e: globalThis.DragEvent) => {
      if (e.dataTransfer?.types.includes("Files")) e.preventDefault();
    };
    window.addEventListener("dragover", ignorar);
    window.addEventListener("drop", ignorar);
    return () => {
      window.removeEventListener("dragover", ignorar);
      window.removeEventListener("drop", ignorar);
    };
  }, []);
}

function Telas({
  contexto,
  aoSair,
  enviandoImagens,
}: {
  contexto: Omit<Contexto, "irPara">;
  aoSair: () => void;
  enviandoImagens: boolean;
}) {
  useSemSoltarFora();
  const [aba, setAba] = useState<AbaDoMestre>("conducao");
  // Uma aba visitada continua montada: o que foi digitado (e os envios) não se perde.
  const [visitadas, setVisitadas] = useState<AbaDoMestre[]>(["conducao"]);
  const [restaurando, setRestaurando] = useState(false);
  const irPara = useCallback((nova: AbaDoMestre) => {
    setAba(nova);
    setVisitadas((v) => (v.includes(nova) ? v : [...v, nova]));
  }, []);
  const { sessao, situacao } = contexto;

  // Cada aba guarda a sua rolagem, e um combate novo abre no alto, com a ordem à vista.
  const principal = useRef<HTMLElement>(null);
  const rolagens = useRef(new Map<AbaDoMestre, number>());
  const emCombate = sessao.rodada > 0;
  useLayoutEffect(() => {
    if (emCombate) rolagens.current.set("combate", 0);
  }, [emCombate]);
  useLayoutEffect(() => {
    if (principal.current) principal.current.scrollTop = rolagens.current.get(aba) ?? 0;
  }, [aba, emCombate]);

  const conteudo: Record<AbaDoMestre, React.ReactNode> = {
    conducao: <Conducao />,
    combate: <Combate />,
    grupo: <Grupo />,
    imagens: <Imagens restaurando={restaurando} />,
    criaturas: <Criaturas />,
    mesa: (
      <SalaEBackup
        enviandoImagens={enviandoImagens}
        restaurando={restaurando}
        aoRestaurar={setRestaurando}
      />
    ),
    diario: <Diario />,
  };

  return (
    <ContextoDoMestre.Provider value={{ ...contexto, irPara }}>
      <AvisoDeConexao situacao={situacao} />
      {/* Nada se envia nem se muda por cima de uma restauração. */}
      <div className="flex h-dvh flex-col overflow-hidden" inert={restaurando}>
        <Cabecalho aoSair={aoSair} />
        <Avisos />
        <div className="flex min-h-0 flex-1">
          <nav aria-label="Partes do painel" className="w-36 shrink-0 overflow-y-auto border-r border-borda bg-superficie">
            <ul>
              {ABAS.map((a) => (
                <li key={a.id}>
                  <button
                    type="button"
                    aria-current={aba === a.id ? "page" : undefined}
                    onClick={() => irPara(a.id)}
                    className={cx(
                      "flex min-h-14 w-full items-center gap-2 border-l-4 px-2 py-1 text-left",
                      aba === a.id ? "border-ouro bg-realce font-bold text-ouro" : "border-transparent",
                    )}
                  >
                    <span aria-hidden>{a.icone}</span>
                    <span className="leading-tight">{a.nome}</span>
                    {a.id === "combate" && sessao.rodada > 0 && (
                      <span className="rounded-full bg-perigo-fundo px-2 text-sm">
                        {sessao.rodada}
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <main
            ref={principal}
            onScroll={(e) => rolagens.current.set(aba, e.currentTarget.scrollTop)}
            className="min-w-0 flex-1 overflow-y-auto p-3"
          >
            {visitadas.map((id) => (
              <div key={id} hidden={aba !== id} data-testid={`aba-${id}`}>
                {conteudo[id]}
              </div>
            ))}
          </main>
          <aside aria-label="O que a sala está vendo" className="w-80 shrink-0 overflow-y-auto border-l border-borda p-2">
            <Previa />
          </aside>
        </div>
      </div>
      {restaurando && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <p role="status" className="rounded-xl border border-ouro bg-superficie p-6 text-xl">
            Restaurando o backup… Não feche esta página.
          </p>
        </div>
      )}
    </ContextoDoMestre.Provider>
  );
}

function Cabecalho({ aoSair }: { aoSair: () => void }) {
  const { sessao, enviar } = useMestre();
  const [encerrando, setEncerrando] = useState(false);
  const tempo = useTempo(sessao.cronometro, sessao.salaAtualId);
  const { situacao } = sessao;
  const ultima = sessao.desfazer[0];

  return (
    <header className="flex flex-wrap items-center gap-2 border-b border-borda bg-superficie px-3 py-1">
      <h1 className="text-lg!">Painel do mestre</h1>
      <span className="rounded-md border border-borda px-2" data-testid="situacao">
        {SITUACOES[situacao]}
      </span>
      {situacao !== "em-andamento" && (
        <BotaoDeAcao variante="primario" fazer={() => enviar("sessao.iniciar", {})}>
          ▶ {situacao === "preparacao" ? "Começar a sessão" : "Retomar"}
        </BotaoDeAcao>
      )}
      {situacao === "em-andamento" && (
        <BotaoDeAcao fazer={() => enviar("sessao.pausar", {})}>⏸ Pausar</BotaoDeAcao>
      )}
      {situacao !== "encerrada" && situacao !== "preparacao" && (
        <Botao onClick={() => setEncerrando(true)}>⏹ Encerrar</Botao>
      )}
      <span data-testid="tempo-total" title="Tempo de jogo, sem as pausas">
        ⏱ {relogio(tempo.total)}
      </span>
      <span className="flex-1" />
      <BotaoDeAcao
        desligado={!ultima}
        rotulo={ultima ? `Desfazer: ${ultima.descricao} (${ultima.autor})` : "Desfazer"}
        fazer={() => enviar("sessao.desfazer", { acaoId: ultima.id })}
      >
        <span className="block max-w-96 truncate">
          ↩ Desfazer{ultima && `: ${ultima.descricao} (${ultima.autor})`}
        </span>
      </BotaoDeAcao>
      <Botao variante="fantasma" onClick={aoSair}>
        Sair
      </Botao>
      {encerrando && (
        <Confirmacao
          titulo="Encerrar a sessão?"
          confirmar="Encerrar"
          perigo
          aoFechar={() => setEncerrando(false)}
          aoConfirmar={() => void enviar("sessao.encerrar", {}).catch(() => {})}
        >
          <p>O cronômetro para. Dá para retomar depois.</p>
        </Confirmacao>
      )}
    </header>
  );
}

/** O que está gravado e não pôde ser lido, com o que fazer. Não trava o resto. */
function Avisos() {
  const { sessao, irPara } = useMestre();
  if (!sessao.avisos.length) return null;
  const ficha = sessao.avisos.some((a) => a.includes("ficha"));
  return (
    <div className="max-h-40 overflow-y-auto px-3 py-1" data-testid="avisos">
      <Aviso tom="perigo">
        <p className="font-bold">⚠ Algo gravado não pôde ser lido e ficou fora das telas:</p>
        <ul className="list-disc pl-5">
          {sessao.avisos.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
        <p>
          Para resolver: use “Desfazer” (se foi agora), encerre o combate, ou{" "}
          {ficha ? "apague a ficha ilegível." : "grave a informação de novo."}
        </p>
        {ficha && (
          <Botao onClick={() => irPara("grupo")}>Ir para a lista de jogadores</Botao>
        )}
      </Aviso>
    </div>
  );
}
