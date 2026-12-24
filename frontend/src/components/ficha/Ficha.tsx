"use client";

import { useCallback, useEffect, useState } from "react";
import { Condicoes } from "@/components/Condicoes";
import { useCatalogo } from "@/components/Explicacao";
import { Guia } from "@/components/Guia";
import { BarraDeVida, Botao, Retrato, cx } from "@/components/ui";
import { urlDoRetrato } from "@/lib/api/cliente";
import type { Personagem, SessaoJogador } from "@/lib/api/tipos";
import type { Situacao } from "@/lib/tempo-real/conexao";
import type { Enviar } from "@/lib/tempo-real/useSessao";
import { AbaAgora } from "./AbaAgora";
import { AbaFicha } from "./AbaFicha";
import { AbaMesa } from "./AbaMesa";
import { AbaMochila } from "./AbaMochila";
import { ContextoDaFicha, type DadosDaFicha } from "./contexto";
import { FolhaDeRolagem, novaRolagem, type PedidoRolagem, type Resultado } from "./Rolagem";
import { FolhaDeCA, FolhaDeVida } from "./Vida";

const ABAS = [
  { id: "agora", nome: "Agora", icone: "⚔" },
  { id: "ficha", nome: "Ficha", icone: "📜" },
  { id: "mochila", nome: "Mochila", icone: "🎒" },
  { id: "mesa", nome: "Mesa", icone: "👥" },
  { id: "ajuda", nome: "Ajuda", icone: "❓" },
] as const;

type Aba = (typeof ABAS)[number]["id"];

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
  const [aba, setAba] = useState<Aba>("agora");
  const [folha, setFolha] = useState<"vida" | "ca" | null>(null);
  const [pedido, setPedido] = useState<PedidoRolagem | null>(null);
  const [aviso, setAviso] = useState("");

  useEffect(() => {
    if (!aviso) return;
    const relogio = setTimeout(() => setAviso(""), 6000);
    return () => clearTimeout(relogio);
  }, [aviso]);

  const acao = useCallback<DadosDaFicha["acao"]>(
    async (tipo, dados) => {
      try {
        await enviar(tipo, dados);
        setAviso("");
        return true;
      } catch (erro) {
        setAviso(erro instanceof Error ? erro.message : "Não deu para concluir.");
        return false;
      }
    },
    [enviar],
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
      return (await atual.enviar(resultados, escolhido)) || "Registrado.";
    }
    const antes = new Set(obter()?.rolagens.map((r) => r.id));
    await enviar("dados.rolar", novaRolagem(atual, modo, quantidade, resultados));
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
    enviar,
    obter,
    rolar: setPedido,
    avisar: setAviso,
  };
  const nome = personagem.escolhas.nome || "Sem nome";
  const ajuste = estado.ajustesCa.map((a) => a.nome).join(" e ");

  return (
    <ContextoDaFicha.Provider value={dados}>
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

      {aviso && (
        <div
          role="alert"
          className="fixed inset-x-2 bottom-18 z-50 mx-auto max-w-xl rounded-lg border border-perigo bg-perigo-fundo p-3"
        >
          {aviso}
        </div>
      )}

      <nav
        aria-label="Partes do app"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-borda bg-superficie pb-[env(safe-area-inset-bottom)]"
      >
        <ul className="mx-auto grid max-w-xl grid-cols-5">
          {ABAS.map((a) => (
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
          pedido={pedido}
          virtualLiberado={sessao.dadosVirtuais}
          registrar={registrar}
          aoFechar={() => setPedido(null)}
        />
      )}
    </ContextoDaFicha.Provider>
  );
}
