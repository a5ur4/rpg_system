"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { AvisoDeConexao } from "@/components/AvisoDeConexao";
import { Condicoes } from "@/components/Condicoes";
import { useCatalogo } from "@/components/Explicacao";
import { Guia } from "@/components/Guia";
import { Aviso, BarraDeVida, Botao, Ocupado, Retrato, cx } from "@/components/ui";
import { urlDoRetrato } from "@/lib/api/cliente";
import { porFora } from "@/lib/enderecos";
import type { Personagem, SessaoJogador } from "@/lib/api/tipos";
import { situacaoDaRolagem } from "@/lib/ficha/rolagens";
import type { Entrega, Situacao } from "@/lib/tempo-real/conexao";
import type { Enviar } from "@/lib/tempo-real/useSessao";
import { AbaAgora } from "./AbaAgora";
import { AbaFicha } from "./AbaFicha";
import { AbaMesa } from "./AbaMesa";
import { AbaMochila } from "./AbaMochila";
import { AvisoDeConcentracao } from "./Concentracao";
import { ContextoDaFicha, type DadosDaFicha } from "./contexto";
import { FolhaDeRolagem, novaRolagem, type PedidoRolagem, type Resultado } from "./Rolagem";
import { useGastos } from "./useGastos";
import { pedidoDeIniciativa } from "./iniciativa";
import { FolhaDeCA, FolhaDeVida } from "./Vida";

const ABAS = [
  { id: "agora", nome: "Agora", icone: "⚔" },
  { id: "ficha", nome: "Ficha", icone: "📜" },
  { id: "mochila", nome: "Mochila", icone: "🎒" },
  { id: "mesa", nome: "Mesa", icone: "👥" },
  { id: "ajuda", nome: "Ajuda", icone: "❓" },
] as const;

type Aba = (typeof ABAS)[number]["id"];

/** Pelo link externo a ficha é só para ler: vida, dados e mesa são do dia do jogo. */
const ABAS_DE_CASA: readonly Aba[] = ["ficha", "mochila", "ajuda"];
export const SO_NO_DIA = "Isso é do dia do jogo, pelo Wi-Fi. Por este link, só a ficha.";

const semAssinatura = () => () => {};

const AINDA_ENVIANDO = "Espere: a mudança anterior ainda está sendo enviada.";

type Props = {
  sessao: SessaoJogador;
  personagem: Personagem;
  token: string;
  situacao: Situacao;
  enviar: Enviar;
  obter: () => SessaoJogador | null;
  aoSair: () => void;
};

export function Ficha(props: Props) {
  const { sessao, personagem, token, situacao, enviar, obter, aoSair } = props;
  const catalogo = useCatalogo();
  const deCasa = useSyncExternalStore(
    semAssinatura,
    () => porFora(window.location),
    () => false,
  );
  const [escolhida, setAba] = useState<Aba>("agora");
  const aba = deCasa && !ABAS_DE_CASA.includes(escolhida) ? "ficha" : escolhida;
  const abas = deCasa ? ABAS.filter((a) => ABAS_DE_CASA.includes(a.id)) : ABAS;
  const [folha, setFolha] = useState<"vida" | "ca" | null>(null);
  const [pedido, setPedido] = useState<PedidoRolagem | null>(null);
  const [aviso, setAviso] = useState<{ texto: string; recusa?: boolean } | null>(null);
  const avisar = useCallback((texto: string) => setAviso({ texto }), []);
  const [gastos, marcar] = useGastos(personagem.id, sessao);

  // Vindo da montagem, a página ainda está rolada até o botão de terminar.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  useEffect(() => {
    if (!aviso) return;
    const relogio = setTimeout(() => setAviso(null), 8000);
    return () => clearTimeout(relogio);
  }, [aviso]);

  // Uma mudança por vez: um segundo toque antes da resposta não vale.
  const emVoo = useRef(false);
  const [ocupado, setOcupado] = useState(false);
  const enviarUma = useCallback(
    async (tipo: string, dados: unknown) => {
      if (porFora(window.location)) throw new Error(SO_NO_DIA);
      if (emVoo.current) throw new Error(AINDA_ENVIANDO);
      emVoo.current = true;
      setOcupado(true);
      try {
        // Só repassa o que já foi conferido por quem chamou como `Enviar`.
        const entrega = await (enviar as (tipo: string, dados: unknown) => Promise<Entrega>)(
          tipo,
          dados,
        );
        if (entrega?.aposQueda) avisar("A conexão caiu, mas a mudança valeu. Não repita.");
        return entrega;
      } finally {
        emVoo.current = false;
        setOcupado(false);
      }
    },
    [enviar, avisar],
  ) as Enviar;

  const acao = useCallback<DadosDaFicha["acao"]>(
    async (tipo, dados) => {
      try {
        await enviarUma(tipo, dados);
        // Só a recusa anterior deixa de valer: os outros avisos continuam na tela.
        setAviso((atual) => (atual?.recusa ? null : atual));
        return true;
      } catch (erro) {
        const texto = erro instanceof Error ? erro.message : "Não deu para concluir.";
        if (texto !== AINDA_ENVIANDO) setAviso({ texto, recusa: true });
        return false;
      }
    },
    [enviarUma],
  );

  const meu = sessao.iniciativa.find((c) => c.personagemId === personagem.id);
  const minhaVez = !!meu && sessao.turnoCombatenteId === meu.id;
  const vezDe = sessao.iniciativa.find((c) => c.id === sessao.turnoCombatenteId);

  useEffect(() => {
    if (minhaVez) navigator.vibrate?.(300);
  }, [minhaVez]);

  const { derivados, estado } = personagem;
  if (!derivados || !estado) return null;

  async function registrar(
    atual: PedidoRolagem,
    modo: Parameters<typeof novaRolagem>[1],
    quantidade: number,
    resultados: number[] | null,
  ): Promise<Resultado | string> {
    if (atual.enviar) {
      const total = resultados ? resultados[0] + atual.modificador : null;
      const escolhido =
        resultados && resultados.length > 1
          ? (modo === "vantagem" ? Math.max : Math.min)(...resultados) + atual.modificador
          : total;
      return (await atual.enviar(resultados, escolhido, modo)) || "Registrado.";
    }
    const antes = new Set(obter()?.rolagens.map((r) => r.id));
    await enviarUma("dados.rolar", novaRolagem(atual, modo, quantidade, resultados));
    // Os eventos da ação chegam antes da confirmação.
    const minha = obter()
      ?.rolagens.filter((r) => r.autorId === personagem.id && !antes.has(r.id))
      .at(-1);
    if (!minha) return "Registrado.";
    return { resultados: minha.resultados, total: minha.total, virtual: minha.fonte === "virtual" };
  }

  const dados: DadosDaFicha = {
    sessao,
    personagem,
    derivados,
    estado,
    token,
    situacao,
    acao,
    enviar: enviarUma,
    obter,
    rolar: deCasa ? () => avisar(SO_NO_DIA) : setPedido,
    avisar,
    gastos,
    marcar,
  };
  // As condições podem mudar com o painel aberto: a conta é refeita a cada vez.
  let rolagem = pedido;
  if (pedido?.teste) {
    const s = situacaoDaRolagem(catalogo, estado.condicoes, pedido.teste, pedido.motivos);
    rolagem = {
      ...pedido,
      modificador: pedido.modificador - s.penalidade,
      modoInicial: s.modo,
      falha: s.falha,
      notas: [...s.notas, ...(pedido.notas ?? [])],
    };
  }
  const nome = personagem.escolhas.nome || "Sem nome";
  const ajuste = estado.ajustesCa.map((a) => a.nome).join(" e ");

  return (
    <ContextoDaFicha.Provider value={dados}>
      {/* De casa, os botões que mudam a mesa ficam desligados. */}
      <Ocupado.Provider value={ocupado || deCasa}>
      <header className="sticky top-0 z-20 border-b border-borda bg-superficie">
        <div className="mx-auto flex max-w-xl flex-col gap-1 p-2">
          <div className="flex items-center gap-2">
            <Retrato
              url={personagem.retratoImagemId ? urlDoRetrato(personagem.retratoImagemId) : null}
              nome={nome}
              tamanho="h-11 w-11"
            />
            <h1 className="min-w-0 flex-1 truncate text-base!">
              {nome}
              <span className="block truncate font-texto text-sm font-normal text-suave">
                {catalogo.especies.get(personagem.escolhas.especieId ?? "")?.nome}{" "}
                {catalogo.classes.get(personagem.escolhas.classeId ?? "")?.nome}
              </span>
            </h1>
            <Botao
              className="flex-col px-2 py-0 leading-tight"
              aria-label={`Pontos de vida: ${estado.pvAtual} de ${personagem.pvMaximoEmVigor}. Alterar`}
              disabled={deCasa}
              onClick={() => setFolha("vida")}
            >
              <span className="text-xs text-suave">PV</span>
              <strong data-testid="pv">
                {estado.pvAtual}/{personagem.pvMaximoEmVigor}
                {estado.pvTemporario > 0 && ` +${estado.pvTemporario}`}
              </strong>
              <BarraDeVida atual={estado.pvAtual} maximo={personagem.pvMaximoEmVigor ?? 0} />
            </Botao>
            <Botao
              className="flex-col px-2 py-0 leading-tight"
              aria-label={`Classe de armadura ${personagem.caEmVigor}${ajuste ? `, com ${ajuste}` : ""}`}
              disabled={deCasa}
              onClick={() => setFolha("ca")}
            >
              <span className="text-xs text-suave">CA</span>
              <strong data-testid="ca">{personagem.caEmVigor}</strong>
            </Botao>
          </div>
          {ajuste && (
            <p className="text-sm text-arcano" data-testid="origem-ca">
              🛡 CA {personagem.caEmVigor}, com {ajuste}
            </p>
          )}
          {/* Condições e vez dividem a linha: o cabeçalho não pode tomar a tela. */}
          <div className="flex flex-wrap items-center gap-1 empty:hidden">
            <Condicoes ids={estado.condicoes} />
            {minhaVez ? (
              <p
                role="status"
                className="flex-auto rounded-md bg-ouro px-2 py-1 text-center font-bold text-fundo"
              >
                ⚔ É a sua vez!
              </p>
            ) : (
              vezDe && (
                <p role="status" className="flex-auto text-center text-sm text-suave">
                  Vez de {vezDe.nome} · rodada {sessao.rodada}
                </p>
              )
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-xl p-3 pb-28">
        {meu?.aguardandoIniciativa && aba !== "agora" && (
          <Botao
            variante="primario"
            className="mb-3 w-full"
            onClick={() => setPedido(pedidoDeIniciativa(meu.id, derivados.iniciativa, enviarUma))}
          >
            ⚔ Começou um combate! Rolar iniciativa
          </Botao>
        )}
        {deCasa && <DeCasa grupo={sessao.grupo} meu={personagem.id} />}
        <AvisoDeConcentracao />
        {aba === "agora" && <AbaAgora />}
        {aba === "ficha" && <AbaFicha />}
        {aba === "mochila" && <AbaMochila />}
        {aba === "mesa" && <AbaMesa />}
        {aba === "ajuda" && (
          <div className="flex flex-col gap-3">
            <h2>Guia do jogador</h2>
            <Guia />
            <Botao onClick={aoSair}>Sair deste aparelho</Botao>
          </div>
        )}
      </main>

      <AvisoDeConexao situacao={situacao}>
        {ocupado && (
          <p role="status" className="aviso-de-envio rounded-lg border border-ouro bg-superficie p-2">
            {situacao === "conectado"
              ? "Enviando…"
              : "Sem conexão. Quando voltar, o app confere se a mudança valeu."}
          </p>
        )}
        {aviso && (
          <div role="alert" className="rounded-lg border border-perigo bg-perigo-fundo p-3">
            {aviso.texto}
          </div>
        )}
      </AvisoDeConexao>

      <nav
        aria-label="Partes do app"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-borda bg-superficie pb-[env(safe-area-inset-bottom)]"
      >
        <ul className={cx("mx-auto grid max-w-xl", deCasa ? "grid-cols-3" : "grid-cols-5")}>
          {abas.map((a) => (
            <li key={a.id}>
              <button
                type="button"
                aria-current={aba === a.id ? "page" : undefined}
                onClick={() => {
                  setAba(a.id);
                  window.scrollTo(0, 0);
                }}
                className={cx(
                  "flex min-h-14 w-full flex-col items-center justify-center border-t-4 text-sm",
                  aba === a.id ? "border-ouro font-bold text-ouro" : "border-transparent",
                )}
              >
                <span aria-hidden>{a.icone}</span>
                {a.nome}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      {folha === "vida" && <FolhaDeVida aoFechar={() => setFolha(null)} />}
      {folha === "ca" && <FolhaDeCA aoFechar={() => setFolha(null)} />}
      {pedido && (
        <FolhaDeRolagem
          // Cada pedido começa do zero.
          key={pedido.titulo}
          pedido={rolagem!}
          virtualLiberado={sessao.dadosVirtuais}
          registrar={registrar}
          aoFechar={() => setPedido(null)}
        />
      )}
      </Ocupado.Provider>
    </ContextoDaFicha.Provider>
  );
}

function DeCasa({ grupo, meu }: { grupo: SessaoJogador["grupo"]; meu: string }) {
  const catalogo = useCatalogo();
  const outros = grupo.filter((p) => p.id !== meu);
  return (
    <div data-testid="de-casa" className="mb-3">
      <Aviso tom="cura">
        <p className="font-bold">✓ Ficha pronta!</p>
        <p>No dia do jogo, entre pelo Wi-Fi com o mesmo nome e PIN.</p>
        {outros.length > 0 && (
          <p className="mt-2 text-sm">
            Também no grupo:{" "}
            {outros
              .map((p) =>
                [p.nome || p.jogador, catalogo.classes.get(p.classeId ?? "")?.nome]
                  .filter(Boolean)
                  .join(", "),
              )
              .join("; ")}
            .
          </p>
        )}
      </Aviso>
    </div>
  );
}
