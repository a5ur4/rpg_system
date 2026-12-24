"use client";

import { useEffect, useState, type ReactNode } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao, Cartao, Etiqueta, cx } from "@/components/ui";
import { CUSTOS, custoDaMagia, impedeAgir, impedeAndar, type Custo } from "@/lib/ficha/custos";
import { metros, sinal } from "@/lib/ficha/formato";
import { ataquesDe, espacos, magiasDe, temArmadura, usoGratis, usos } from "@/lib/ficha/sessao";
import { useFicha } from "./contexto";
import { FolhaDeMagia } from "./Magia";
import { CartaoDeAtaque, TestesContraMorte } from "./partes";

type Gastos = { rodada: number; acao: boolean; bonus: boolean; reacao: boolean; movimento: boolean };
const NADA = { acao: false, bonus: false, reacao: false, movimento: false };

/** O que já foi usado nesta rodada: anotação do próprio jogador, guardada no aparelho. */
function useGastos(personagemId: string, rodada: number, minhaVez: boolean) {
  const chave = `cripta.turno.${personagemId}`;
  const [gastos, setGastos] = useState<Gastos>(() => {
    try {
      return JSON.parse(localStorage.getItem(chave)!) ?? { rodada, ...NADA };
    } catch {
      return { rodada, ...NADA };
    }
  });
  // Começou o meu turno numa rodada nova: tudo volta.
  const atual =
    rodada === 0 || (minhaVez && gastos.rodada !== rodada) ? { rodada, ...NADA } : gastos;
  useEffect(() => {
    localStorage.setItem(chave, JSON.stringify(atual));
  });
  if (atual !== gastos && minhaVez) setGastos(atual);
  return [
    atual,
    (qual: keyof typeof NADA) => setGastos({ ...atual, rodada, [qual]: !atual[qual] }),
  ] as const;
}

const PADRAO = [
  ["atacar", "Atacar"],
  ["disparada", "Disparada"],
  ["desengajar", "Desengajar"],
  ["esquivar", "Esquivar"],
  ["ajudar", "Ajudar"],
  ["esconder-se", "Esconder-se"],
  ["procurar", "Procurar"],
  ["estudar", "Estudar"],
  ["influenciar", "Influenciar"],
  ["preparar", "Preparar"],
  ["usar-objeto", "Usar um Objeto"],
];

function Secao({
  titulo,
  termo,
  gasto,
  impedimento,
  aoMarcar,
  children,
}: {
  titulo: string;
  termo: string;
  gasto: boolean;
  impedimento: string | null;
  aoMarcar?: () => void;
  children: ReactNode;
}) {
  return (
    <Cartao>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2>
          <Termo id={`termo:${termo}`} className="font-titulo">
            {titulo}
          </Termo>
        </h2>
        {aoMarcar && !impedimento && (
          <Botao aria-pressed={gasto} aria-label={`${titulo}: marcar como usada`} onClick={aoMarcar}>
            {gasto ? "✕ Gasta" : "✓ Livre"}
          </Botao>
        )}
      </div>
      {impedimento ? (
        <Etiqueta tom="perigo">⛔ Indisponível: {impedimento}</Etiqueta>
      ) : (
        <div className={cx("flex flex-col gap-2", gasto && "opacity-60")}>{children}</div>
      )}
    </Cartao>
  );
}

export function AbaAgora() {
  const catalogo = useCatalogo();
  const { sessao, personagem, derivados, estado, enviar, rolar } = useFicha();
  const [magiaAberta, setMagiaAberta] = useState<string | null>(null);

  const meu = sessao.iniciativa.find((c) => c.personagemId === personagem.id);
  const minhaVez = !!meu && sessao.turnoCombatenteId === meu.id;
  const emCombate = sessao.iniciativa.length > 0 && sessao.rodada > 0;
  const [gastos, marcar] = useGastos(personagem.id, sessao.rodada, minhaVez);

  const condicao = (id: string | null) => (id ? (catalogo.condicoes.get(id)?.nome ?? id) : null);
  const semAgir = condicao(impedeAgir(estado.condicoes));
  const semAndar = condicao(impedeAndar(estado.condicoes));

  const magias = magiasDe(catalogo, personagem);
  const listaDeUsos = usos(derivados, estado);
  const ids = [
    ...(catalogo.especies.get(personagem.escolhas.especieId ?? "")?.tracos ?? []),
    ...(catalogo.classes
      .get(personagem.escolhas.classeId ?? "")
      ?.niveis.filter((n) => n.nivel <= personagem.escolhas.nivel)
      .flatMap((n) => n.caracteristicas) ?? []),
  ].map((c) => c.id);

  function habilidades(custo: Custo) {
    return ids
      .filter((id) => CUSTOS[id] === custo)
      .map((id) => {
        const caracteristica = catalogo.caracteristicas.get(id)!;
        const uso = listaDeUsos.find((u) => u.id === id);
        return (
          <div key={id} className="flex flex-wrap items-center justify-between gap-2">
            <Termo id={`caracteristica:${id}`}>{caracteristica.nome}</Termo>
            {uso && (
              <Etiqueta tom={uso.livres ? "neutro" : "perigo"}>
                {uso.livres ? `${uso.livres} de ${uso.maximo}` : "✕ sem usos"}
              </Etiqueta>
            )}
            <span className="w-full text-sm text-suave">{caracteristica.resumo}</span>
          </div>
        );
      });
  }

  function botoesDeMagia(custo: Custo) {
    return [...magias.truques, ...magias.preparadas]
      .map((id) => catalogo.magias.get(id)!)
      .filter((m) => custoDaMagia(m.tempoConjuracao) === custo)
      .map((m) => {
        const acabou =
          m.circulo > 0 &&
          !espacos(derivados, estado).some((e) => e.circulo === m.circulo && e.livres) &&
          !usoGratis(catalogo, derivados, estado, m.id)?.livres;
        return (
          <Botao key={m.id} className="justify-between! text-left" onClick={() => setMagiaAberta(m.id)}>
            <span>✨ {m.nome}</span>
            <span className="text-sm text-suave">
              {acabou ? "✕ sem espaços" : m.circulo ? "gasta espaço" : "truque"}
            </span>
          </Botao>
        );
      });
  }

  const naMao = ataquesDe(catalogo, derivados, estado.inventario).filter(
    (a) => a.item?.equipado && a.item.quantidade,
  );
  const sabeArmaduraArcana = magias.preparadas.includes("armadura-arcana");
  const ligada = estado.ajustesCa.some((a) => a.efeito === "armadura-arcana");

  return (
    <div className="flex flex-col gap-3">
      {estado.pvAtual === 0 && <TestesContraMorte />}

      {meu?.aguardandoIniciativa && (
        <Aviso>
          <p className="mb-2">
            <strong>Começou um combate!</strong> Role a sua iniciativa.
          </p>
          <Botao
            variante="primario"
            className="w-full"
            onClick={() =>
              rolar({
                titulo: "Iniciativa",
                faces: 20,
                quantidade: 1,
                modificador: derivados.iniciativa,
                comVantagem: true,
                enviar: async (resultados, total) => {
                  await enviar("combate.iniciativa", { combatenteId: meu.id, valor: total });
                  return resultados ? `Iniciativa ${total} registrada.` : "Iniciativa rolada.";
                },
              })
            }
          >
            Rolar iniciativa ({sinal(derivados.iniciativa)})
          </Botao>
        </Aviso>
      )}

      {sabeArmaduraArcana && !ligada && !temArmadura(catalogo, estado.inventario) && (
        <Aviso>
          <p className="mb-2">Sua Armadura Arcana está desligada. Ligue antes do perigo.</p>
          <Botao
            variante="primario"
            className="w-full"
            onClick={() => setMagiaAberta("armadura-arcana")}
          >
            🛡 Lançar Armadura Arcana
          </Botao>
        </Aviso>
      )}

      <h2>O que posso fazer agora</h2>
      {!emCombate && (
        <p className="text-suave">Fora de combate: diga ao mestre o que quer fazer.</p>
      )}

      <Secao
        titulo="Ação"
        termo="acao"
        gasto={emCombate && gastos.acao}
        impedimento={semAgir}
        aoMarcar={emCombate ? () => marcar("acao") : undefined}
      >
        {naMao.length > 0 && (
          <ul className="flex flex-col gap-2">
            {naMao.map((a) => (
              <CartaoDeAtaque key={a.ataque.nome} {...a} />
            ))}
          </ul>
        )}
        {botoesDeMagia("acao")}
        {habilidades("acao")}
        <div className="flex flex-wrap gap-x-4">
          {PADRAO.map(([id, nome]) => (
            <Termo key={id} id={`termo:${id}`}>
              {nome}
            </Termo>
          ))}
        </div>
      </Secao>

      <Secao
        titulo="Ação bônus"
        termo="acao-bonus"
        gasto={emCombate && gastos.bonus}
        impedimento={semAgir}
        aoMarcar={emCombate ? () => marcar("bonus") : undefined}
      >
        {botoesDeMagia("acao-bonus")}
        {habilidades("acao-bonus")}
        {estado.inventario.some((i) => i.itemId?.startsWith("pocao-de-cura") && i.quantidade) && (
          <p>Beber ou dar uma poção de cura (use na aba Mochila).</p>
        )}
        {!botoesDeMagia("acao-bonus").length && !habilidades("acao-bonus").length && (
          <p className="text-sm text-suave">Você não tem nada especial de ação bônus.</p>
        )}
      </Secao>

      <Secao
        titulo="Reação"
        termo="reacao"
        gasto={emCombate && gastos.reacao}
        impedimento={semAgir}
        aoMarcar={emCombate ? () => marcar("reacao") : undefined}
      >
        {botoesDeMagia("reacao")}
        {habilidades("reacao")}
        <Termo id="termo:ataque-oportunidade">Ataque de oportunidade</Termo>
      </Secao>

      <Secao
        titulo="Movimento"
        termo="movimento"
        gasto={emCombate && gastos.movimento}
        impedimento={semAndar}
        aoMarcar={emCombate ? () => marcar("movimento") : undefined}
      >
        <p>
          Até <strong>{metros(derivados.deslocamentoMetros)}</strong>.
          {estado.condicoes.includes("caido") &&
            " Você está caído: levantar gasta metade disso."}
          {estado.condicoes.includes("exaustao") && " A exaustão reduz este valor."}
        </p>
      </Secao>

      {habilidades("junto").length > 0 && (
        <Cartao titulo="Junto com outra coisa">{habilidades("junto")}</Cartao>
      )}

      {personagem.escolhas.detalhes.noSeuTurno.length > 0 && (
        <Cartao titulo="No seu turno, normalmente você…">
          <ol className="list-decimal pl-5">
            {personagem.escolhas.detalhes.noSeuTurno.map((dica) => (
              <li key={dica} className="mb-1">
                {dica}
              </li>
            ))}
          </ol>
        </Cartao>
      )}
      {magiaAberta && (
        <FolhaDeMagia magiaId={magiaAberta} aoFechar={() => setMagiaAberta(null)} />
      )}
    </div>
  );
}
