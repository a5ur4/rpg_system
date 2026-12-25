"use client";

import { useEffect, useState } from "react";
import { CampoDeRetrato } from "@/components/CampoDeRetrato";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { AreaDeTexto, Aviso, Botao, Campo, Cartao, Retrato } from "@/components/ui";
import { urlDoRetrato } from "@/lib/api/cliente";
import type {
  EscolhasPersonagem,
  GrupoEscolha,
  ListaMagia,
  OpcaoEquipamento,
  Previa,
} from "@/lib/api/tipos";
import { nomeDeItem } from "@/lib/ficha/catalogo";
import { metros } from "@/lib/ficha/formato";
import { ehEscudo, maosDaArma } from "@/lib/ficha/maos";
import {
  caracteristicasDaClasse,
  gruposDe,
  listasDeMagia,
  magiasDaLista,
  magiasQueSobram,
  podar,
  trocarAntecedente,
  trocarClasse,
  trocarEspecie,
  type PassoId,
} from "@/lib/montagem/passos";
import { equipadosSugeridos, PARA_QUEM, SUGESTOES } from "@/lib/montagem/sugestoes";
import { Lista, Opcao } from "./Opcoes";

export type PropsDoPasso = {
  escolhas: EscolhasPersonagem;
  mudar: (novas: EscolhasPersonagem) => void;
  previa: Previa | null;
  /** A prévia corresponde às escolhas atuais. */
  emDia: boolean;
};

/** Uma pergunta que vem das regras (linhagem, estilo de luta, talento...). */
function Grupo({
  grupo,
  fonte,
  escolhas,
  mudar,
  excluir = new Set(),
  titulo,
}: {
  grupo: GrupoEscolha;
  fonte: string;
  escolhas: EscolhasPersonagem;
  mudar: PropsDoPasso["mudar"];
  excluir?: Set<string>;
  titulo?: string;
}) {
  const catalogo = useCatalogo();
  const marcados = escolhas.opcoes[grupo.id] ?? [];
  const itens = grupo.opcoes
    .filter((o) => marcados.includes(o.id) || !excluir.has(o.id))
    .map((o) => ({
      id: o.id,
      nome: o.nome,
      // Perícias e talentos já têm explicação própria.
      resumo: catalogo.pericias.has(o.id) ? undefined : o.resumo,
      explicacao: catalogo.pericias.has(o.id)
        ? `pericia:${o.id}`
        : catalogo.talentos.has(o.id)
          ? `talento:${o.id}`
          : undefined,
    }));
  if (!itens.length) return null;
  return (
    <Lista
      titulo={titulo ?? (grupo.nome === fonte ? fonte : `${fonte}: ${grupo.nome}`)}
      quantidade={grupo.quantidade}
      itens={itens}
      marcados={marcados}
      aoMudar={(ids) =>
        mudar(podar(catalogo, { ...escolhas, opcoes: { ...escolhas.opcoes, [grupo.id]: ids } }))
      }
    />
  );
}

function GruposDoPasso({ passo, escolhas, mudar }: PropsDoPasso & { passo: PassoId }) {
  const catalogo = useCatalogo();
  return gruposDe(catalogo, escolhas)
    .filter((g) => g.passo === passo)
    .map((g) => (
      <Grupo key={g.grupo.id} grupo={g.grupo} fonte={g.fonte} escolhas={escolhas} mudar={mudar} />
    ));
}

export function PassoClasse(props: PropsDoPasso) {
  const { escolhas, mudar } = props;
  const catalogo = useCatalogo();
  return (
    <>
      <p>
        A <Termo id="termo:classe">classe</Termo> é o que o seu personagem sabe fazer. Se não
        souber, comece pelo Guerreiro.
      </p>
      {catalogo.regras.classes.map((c) => (
        <Opcao
          key={c.id}
          nome={c.nome}
          marcada={escolhas.classeId === c.id}
          sugerida={c.id === "guerreiro"}
          explicacao={`classe:${c.id}`}
          aoEscolher={() => mudar(trocarClasse(catalogo, escolhas, c.id))}
        >
          <span>{c.resumo}</span>
          <span className="text-sm text-suave">Para {PARA_QUEM[c.id]}.</span>
        </Opcao>
      ))}
      <GruposDoPasso passo="classe" {...props} />
      {escolhas.classeId && (
        <Cartao titulo="O que você ganha no nível 2">
          <ul>
            {caracteristicasDaClasse(catalogo, escolhas).map((c) => (
              <li key={c.id}>
                <Termo id={`caracteristica:${c.id}`}>{c.nome}</Termo>
                <span className="block text-sm text-suave">{c.resumo}</span>
              </li>
            ))}
          </ul>
        </Cartao>
      )}
    </>
  );
}

export function PassoEspecie(props: PropsDoPasso) {
  const { escolhas, mudar } = props;
  const catalogo = useCatalogo();
  const sugerida = SUGESTOES[escolhas.classeId ?? ""]?.especie;
  const especie = catalogo.especies.get(escolhas.especieId ?? "");
  return (
    <>
      <p>
        A <Termo id="termo:especie">espécie</Termo> é o povo do seu personagem. Todas funcionam com
        todas as classes.
      </p>
      {catalogo.regras.especies.map((e) => (
        <Opcao
          key={e.id}
          nome={e.nome}
          marcada={escolhas.especieId === e.id}
          sugerida={sugerida === e.id}
          explicacao={`especie:${e.id}`}
          aoEscolher={() => mudar(trocarEspecie(catalogo, escolhas, e.id))}
        >
          <span>{e.resumo}</span>
          <span className="text-sm text-suave">
            Para {PARA_QUEM[e.id]}. Anda {metros(e.deslocamentoMetros)}.
          </span>
        </Opcao>
      ))}
      {especie && especie.tamanhos.length > 1 && (
        <Lista
          titulo="Tamanho"
          quantidade={1}
          marcados={escolhas.tamanho ? [escolhas.tamanho] : []}
          aoMudar={([t]) => mudar({ ...escolhas, tamanho: (t as "medio" | "pequeno") ?? null })}
          itens={especie.tamanhos.map((t) => ({
            id: t,
            nome: t === "medio" ? "Médio" : "Pequeno",
          }))}
        />
      )}
      <GruposDoPasso passo="especie" {...props} />
    </>
  );
}

export function PassoAntecedente(props: PropsDoPasso) {
  const { escolhas, mudar } = props;
  const catalogo = useCatalogo();
  const sugerido = SUGESTOES[escolhas.classeId ?? ""]?.antecedente;
  return (
    <>
      <p>
        O <Termo id="termo:antecedente">antecedente</Termo> é o que você fazia antes. Dá perícias,
        um talento e bônus nos atributos.
      </p>
      {catalogo.regras.antecedentes.map((a) => (
        <Opcao
          key={a.id}
          nome={a.nome}
          marcada={escolhas.antecedenteId === a.id}
          sugerida={sugerido === a.id}
          explicacao={`antecedente:${a.id}`}
          aoEscolher={() => mudar(trocarAntecedente(catalogo, escolhas, a.id))}
        >
          <span>{a.resumo}</span>
          <span className="text-sm text-suave">Para {PARA_QUEM[a.id]}.</span>
          <span className="text-sm">
            Perícias: {a.pericias.map((p) => catalogo.pericias.get(p)?.nome).join(" e ")}. Talento:{" "}
            {catalogo.talentos.get(a.talentoId)?.nome}.
          </span>
        </Opcao>
      ))}
      <GruposDoPasso passo="antecedente" {...props} />
    </>
  );
}

export function PassoPericias({ escolhas, mudar, previa }: PropsDoPasso) {
  const catalogo = useCatalogo();
  const classe = catalogo.classes.get(escolhas.classeId ?? "");
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");
  const grupos = gruposDe(catalogo, escolhas).filter((g) => g.passo === "pericias");
  const escolhidas = grupos
    .filter((g) => !g.grupo.id.endsWith("-especializacao"))
    .flatMap((g) => escolhas.opcoes[g.grupo.id] ?? []);
  const doAntecedente: string[] = antecedente?.pericias ?? [];
  const proficientes = new Set([
    ...doAntecedente,
    ...escolhas.pericias,
    ...escolhidas,
    ...(previa?.derivados?.proficiencias.pericias ?? []),
  ]);
  const ferramentas = new Set(previa?.derivados?.proficiencias.ferramentas ?? []);
  const pericia = (id: string) => ({
    id,
    nome: catalogo.pericias.get(id)!.nome,
    resumo: catalogo.pericias.get(id)!.resumo,
  });

  return (
    <>
      <p>
        Nas <Termo id="termo:pericia">perícias</Termo> treinadas você soma o{" "}
        <Termo id="termo:proficiencia">bônus de proficiência</Termo>.
      </p>
      {antecedente && (
        <Aviso>
          Você já tem, por {antecedente.nome}:{" "}
          {doAntecedente.map((p) => catalogo.pericias.get(p)?.nome).join(" e ")}.
        </Aviso>
      )}
      {classe && (
        <Lista
          titulo={`Perícias de ${classe.nome}`}
          quantidade={classe.pericias.quantidade}
          marcados={escolhas.pericias}
          aoMudar={(pericias) => mudar({ ...escolhas, pericias })}
          itens={classe.pericias.opcoes
            .filter(
              (id) =>
                escolhas.pericias.includes(id) ||
                (!doAntecedente.includes(id) && !escolhidas.includes(id)),
            )
            .map(pericia)}
        />
      )}
      {grupos.map(({ grupo, fonte }) => {
        const marcados = escolhas.opcoes[grupo.id] ?? [];
        if (grupo.id.endsWith("-especializacao")) {
          return (
            <div key={grupo.id} className="flex flex-col gap-1">
              <p className="text-sm">
                <Termo id="termo:especializacao">Especialização</Termo>: só em perícia que você já
                treinou.
              </p>
              <Grupo
                grupo={grupo}
                fonte={fonte}
                escolhas={escolhas}
                mudar={mudar}
                excluir={
                  new Set(grupo.opcoes.map((o) => o.id).filter((id) => !proficientes.has(id)))
                }
              />
            </div>
          );
        }
        // O que já veio de outro lugar não é oferecido de novo.
        const jaTem = new Set(
          [...doAntecedente, ...escolhas.pericias, ...escolhidas].filter(
            (id) => !marcados.includes(id),
          ),
        );
        for (const o of grupo.opcoes) {
          // A marcada aqui também está entre as da prévia: precisa continuar à vista.
          const deFora = !marcados.includes(o.id) && ferramentas.has(o.nome);
          if (!catalogo.pericias.has(o.id) && deFora) jaTem.add(o.id);
        }
        if (grupo.opcoes.every((o) => jaTem.has(o.id) && !marcados.includes(o.id))) {
          return (
            <Aviso key={grupo.id}>
              {fonte}: você já treinou todas as opções ({grupo.opcoes.map((o) => o.nome).join(", ")}
              ). Desmarque uma delas nas perícias da classe para escolher aqui.
            </Aviso>
          );
        }
        const separado = grupo.opcoes.some((o) => !catalogo.pericias.has(o.id));
        if (!separado) {
          return (
            <Grupo
              key={grupo.id}
              grupo={grupo}
              fonte={fonte}
              escolhas={escolhas}
              mudar={mudar}
              excluir={jaTem}
            />
          );
        }
        // Perícias e ferramentas numa lista só confundem quem está começando.
        const parte = (ehPericia: boolean) => ({
          ...grupo,
          opcoes: grupo.opcoes.filter((o) => catalogo.pericias.has(o.id) === ehPericia),
        });
        const outras = (ehPericia: boolean) =>
          marcados.filter((id) => catalogo.pericias.has(id) !== ehPericia);
        return [true, false].map((ehPericia) => {
          const metade = parte(ehPericia);
          const restantes = grupo.quantidade - outras(ehPericia).length;
          return (
            <Lista
              key={`${grupo.id}-${ehPericia}`}
              titulo={`${fonte}: ${ehPericia ? "perícias" : "ferramentas"}`}
              quantidade={restantes}
              marcados={marcados.filter((id) => catalogo.pericias.has(id) === ehPericia)}
              aoMudar={(ids) =>
                mudar({
                  ...escolhas,
                  opcoes: { ...escolhas.opcoes, [grupo.id]: [...outras(ehPericia), ...ids] },
                })
              }
              itens={metade.opcoes
                .filter((o) => !jaTem.has(o.id))
                .map((o) => ({ id: o.id, nome: o.nome }))}
            />
          );
        });
      })}
    </>
  );
}

function Pacotes({
  titulo,
  pacotes,
  escolhido,
  aoEscolher,
}: {
  titulo: string;
  pacotes: OpcaoEquipamento[];
  escolhido: string | null;
  aoEscolher: (id: string) => void;
}) {
  const catalogo = useCatalogo();
  return (
    <section className="flex flex-col gap-2">
      <h2>{titulo}</h2>
      {pacotes.map((p) => (
        <Opcao
          key={p.id}
          nome={p.itens.length ? `Pacote ${p.id.toUpperCase()}` : "Só o ouro"}
          marcada={escolhido === p.id}
          sugerida={p.id === "a"}
          aoEscolher={() => aoEscolher(p.id)}
        >
          <span className="text-sm">
            {p.itens
              .map(
                (i) =>
                  `${nomeDeItem(catalogo, i.itemId)}${i.quantidade > 1 ? ` ×${i.quantidade}` : ""}`,
              )
              .concat(`${p.pecasDeOuro} PO`)
              .join(", ")}
          </span>
        </Opcao>
      ))}
    </section>
  );
}

export function PassoEquipamento({ escolhas, mudar, previa, emDia }: PropsDoPasso) {
  const catalogo = useCatalogo();
  const classe = catalogo.classes.get(escolhas.classeId ?? "");
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");
  const maestrias =
    classe?.niveis.filter((n) => n.nivel <= escolhas.nivel).at(-1)?.maestriasArma ?? 0;
  const inventario = previa?.inventario ?? [];
  const armas = inventario.filter((i) => i.itemId && catalogo.armas.has(i.itemId));
  const sugestao = SUGESTOES[escolhas.classeId ?? ""];
  const comEscudo = inventario.some((i) => ehEscudo(catalogo, i.itemId));
  const naMao = escolhas.equipados.find((id) => catalogo.armas.has(id));

  // Já vem uma sugestão marcada para o que começa na mão.
  useEffect(() => {
    if (!emDia || !previa || escolhas.equipados.length || !armas.length) return;
    const equipados = equipadosSugeridos(catalogo, escolhas, previa);
    if (equipados.length) mudar({ ...escolhas, equipados });
  });

  function empunhar(armaId: string) {
    const resto = inventario
      .filter((i) => i.itemId && !catalogo.armas.has(i.itemId))
      .filter((i) => i.equipado || ehEscudo(catalogo, i.itemId))
      .map((i) => i.itemId!)
      // Duas mãos: o escudo fica guardado.
      .filter((id) => !(ehEscudo(catalogo, id) && maosDaArma(catalogo, armaId) > 1));
    mudar({ ...escolhas, equipados: [...resto, armaId] });
  }

  const armasParaMaestria = [...new Set([...armas.map((a) => a.itemId!), ...escolhas.maestriasArma])];
  const itemDeArma = (id: string) => {
    const arma = catalogo.armas.get(id)!;
    return {
      id,
      nome: arma.nome,
      resumo: `Maestria ${catalogo.maestrias.get(arma.maestriaId)?.nome}: ${catalogo.maestrias.get(arma.maestriaId)?.resumo}`,
      explicacao: `arma:${id}`,
    };
  };

  return (
    <>
      <p>Escolha o que você leva. O pacote A é o mais simples para começar.</p>
      {classe && (
        <Pacotes
          titulo={`Da classe (${classe.nome})`}
          pacotes={classe.equipamentoInicial}
          escolhido={escolhas.equipamentoClasse}
          aoEscolher={(id) => mudar({ ...escolhas, equipamentoClasse: id, equipados: [] })}
        />
      )}
      {antecedente && (
        <Pacotes
          titulo={`Do antecedente (${antecedente.nome})`}
          pacotes={antecedente.equipamento}
          escolhido={escolhas.equipamentoAntecedente}
          aoEscolher={(id) => mudar({ ...escolhas, equipamentoAntecedente: id, equipados: [] })}
        />
      )}

      {armas.length > 0 && (
        <fieldset className="rounded-xl border border-borda bg-superficie p-3">
          <legend className="px-1 font-titulo font-bold text-ouro">O que começa na mão</legend>
          {sugestao && (
            <p className="mb-2 text-sm">
              Sugestão: <strong>{catalogo.armas.get(sugestao.arma)?.nome}</strong>, porque{" "}
              {sugestao.porqueDaArma}
            </p>
          )}
          <div className="flex flex-col gap-2">
            {armas.map((a) => {
              const duas = maosDaArma(catalogo, a.itemId!) > 1;
              return (
                <Botao
                  key={a.itemId}
                  variante={naMao === a.itemId ? "primario" : "secundario"}
                  aria-pressed={naMao === a.itemId}
                  className="justify-start! text-left"
                  onClick={() => empunhar(a.itemId!)}
                >
                  <span aria-hidden>{naMao === a.itemId ? "◉" : "○"}</span>
                  {a.nome}
                  {duas && (comEscudo ? " (duas mãos: guarda o escudo)" : " (duas mãos)")}
                </Botao>
              );
            })}
          </div>
          {previa?.derivados && (
            <p role="status" className="mt-2">
              Sua <Termo id="termo:ca">CA</Termo> começando assim:{" "}
              <strong data-testid="ca-previa">{previa.derivados.ca}</strong>
            </p>
          )}
        </fieldset>
      )}

      {maestrias > 0 && (
        <>
          <p className="text-sm">
            <Termo id="termo:maestria">Maestria em Arma</Termo>: um efeito extra nas armas que você
            escolher.
          </p>
          <Lista
            titulo="Maestria"
            quantidade={maestrias}
            marcados={escolhas.maestriasArma}
            aoMudar={(maestriasArma) => mudar({ ...escolhas, maestriasArma })}
            itens={armasParaMaestria.filter((id) => catalogo.armas.has(id)).map(itemDeArma)}
          />
          {armasParaMaestria.length < maestrias && (
            <label className="flex flex-col gap-1">
              Outra arma para a maestria
              <select
                className="campo"
                value=""
                onChange={(e) =>
                  mudar({
                    ...escolhas,
                    maestriasArma: [...escolhas.maestriasArma, e.target.value],
                  })
                }
              >
                <option value="">Escolher…</option>
                {catalogo.regras.armas.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.nome}
                  </option>
                ))}
              </select>
            </label>
          )}
        </>
      )}
    </>
  );
}

const NOME_DA_LISTA: Record<ListaMagia, string> = {
  clerigo: "Clérigo",
  druida: "Druida",
  mago: "Mago",
  patrulheiro: "Patrulheiro",
};

export function PassoMagias(props: PropsDoPasso) {
  const { escolhas, mudar, previa } = props;
  const catalogo = useCatalogo();
  const listas = listasDeMagia(catalogo, escolhas);
  const nivel = catalogo.classes
    .get(escolhas.classeId ?? "")
    ?.niveis.filter((n) => n.nivel <= escolhas.nivel)
    .at(-1);
  const concedidas = new Set(previa?.derivados?.magiasConcedidas ?? []);
  // Só quem tem grimório (mago); nulo para as outras classes.
  const grimorio = nivel?.magiasGrimorio ? escolhas.grimorio : null;
  const magias = (ids: string[], dizSeEstaNoGrimorio = false) =>
    ids.map((id) => {
      const m = catalogo.magias.get(id)!;
      const de = m.classes.filter((c) => dasVagas.has(c)).map((c) => NOME_DA_LISTA[c]);
      // Com mais de uma lista, cada magia diz de qual é.
      const detalhes = dasVagas.size > 1 && de.length ? [de.join(" ou ")] : [];
      // Grimório é assunto das magias de mago: as de outra lista não entram nele.
      if (dizSeEstaNoGrimorio && grimorio && (grimorio.includes(id) || m.classes.includes("mago"))) {
        detalhes.push(grimorio.includes(id) ? "no grimório" : "fora do grimório");
      }
      const detalhe = detalhes.join(", ") || undefined;
      return { id, nome: m.nome, resumo: m.resumo, detalhe, explicacao: `magia:${id}` };
    });
  const disponiveis = (ids: string[], marcadas: string[]) =>
    ids.filter((id) => marcadas.includes(id) || !concedidas.has(id));
  const truques = disponiveis(
    [
      ...new Set([
        ...magiasDaLista(catalogo, listas.truques, 0).map((m) => m.id),
        ...escolhas.truques,
      ]),
    ],
    escolhas.truques,
  );
  // O mago prepara as do grimório; o talento traz uma de fora dele.
  const preparaveis = disponiveis(
    [
      ...new Set([
        ...(grimorio ?? magiasDaLista(catalogo, listas.daClasse, 1).map((m) => m.id)),
        ...magiasDaLista(catalogo, listas.deTalento, 1).map((m) => m.id),
        ...escolhas.magias,
      ]),
    ],
    escolhas.magias,
  );
  const vagas = previa?.vagasMagia ?? [];
  const dasVagas = new Set(vagas.map((v) => v.lista));
  const doCirculo = (circulo: number) => vagas.filter((v) => v.circulo === circulo);
  const total = (circulo: number) =>
    doCirculo(circulo).reduce((soma, v) => soma + v.quantidade, 0);
  const deOndeVem = (circulo: number) => {
    // Classe e talento da mesma lista somam: a divisão só importa entre listas diferentes.
    const porLista = new Map<ListaMagia, number>();
    for (const v of doCirculo(circulo)) {
      porLista.set(v.lista, (porLista.get(v.lista) ?? 0) + v.quantidade);
    }
    if (porLista.size < 2) return null;
    return (
      <p className="text-sm">
        São{" "}
        <strong>
          {[...porLista].map(([lista, n]) => `${n} de ${NOME_DA_LISTA[lista]}`).join(" + ")}
        </strong>
        .
      </p>
    );
  };
  // Total certo com lista errada (troca de antecedente) ou com magia demais de fora do
  // grimório também é sobra: diz de qual lista, ou quais são as de fora.
  const sobra = (circulo: number, marcadas: string[]) => {
    const livro = circulo ? grimorio : null;
    const sobram = magiasQueSobram(catalogo, marcadas, doCirculo(circulo), livro);
    const deMago = (id: string) => catalogo.magias.get(id)!.classes.includes("mago");
    const fora = sobram.filter((id) => livro && !livro.includes(id) && deMago(id));
    const listas = new Set(doCirculo(circulo).map((v) => v.lista));
    if (listas.size < 2 && !fora.length) return undefined;
    const nomesDe = (ids: string[]) =>
      new Intl.ListFormat("pt-BR").format(ids.map((id) => catalogo.magias.get(id)!.nome));
    const porLista = new Map<string, string[]>();
    for (const id of sobram.filter((id) => !fora.includes(id))) {
      const nome = catalogo.magias
        .get(id)!
        .classes.filter((c) => listas.has(c))
        .map((c) => NOME_DA_LISTA[c])
        .join(" ou ");
      porLista.set(nome, [...(porLista.get(nome) ?? []), id]);
    }
    const partes = [...porLista].map(([nome, ids]) => {
      const parte = nome ? `${ids.length} de ${nome}` : `${ids.length}`;
      // Com grimório na ficha, a de outra lista é fácil de confundir com uma "de fora".
      return livro && !ids.some(deMago) ? `${parte} (${nomesDe(ids)})` : parte;
    });
    if (fora.length) partes.unshift(`${fora.length} fora do grimório (${nomesDe(fora)})`);
    return partes.join(" e ");
  };
  const deForaDoGrimorio = doCirculo(1).filter((v) => v.talento);
  const talentos = vagas
    .filter((v) => v.talento && v.circulo === 0)
    .map((v) => catalogo.talentos.get(v.talento!)!.nome);

  return (
    <>
      <p>
        <Termo id="termo:truque">Truques</Termo> não gastam nada. As outras magias gastam um{" "}
        <Termo id="termo:espaco-magia">espaço de magia</Termo>.
      </p>
      {talentos.length > 0 && (
        <Aviso>Parte das magias vem do talento {talentos.join(" e ")}.</Aviso>
      )}
      {concedidas.size > 0 && (
        <Aviso>
          Você já ganha: {[...concedidas].map((id) => catalogo.magias.get(id)?.nome).join(", ")}.
        </Aviso>
      )}
      <GruposDoPasso passo="magias" {...props} />
      {total(0) > 0 && (
        <>
          {deOndeVem(0)}
          <Lista
            titulo="Truques"
            quantidade={total(0)}
            itens={magias(truques)}
            marcados={escolhas.truques}
            sobra={sobra(0, escolhas.truques)}
            aoMudar={(ids) => mudar({ ...escolhas, truques: ids })}
          />
        </>
      )}
      {!!nivel?.magiasGrimorio && (
        <Lista
          titulo="Grimório (o seu livro)"
          quantidade={nivel.magiasGrimorio}
          itens={magias(magiasDaLista(catalogo, ["mago"], 1).map((m) => m.id))}
          marcados={escolhas.grimorio}
          aoMudar={(grimorio) => mudar({ ...escolhas, grimorio })}
        />
      )}
      {total(1) > 0 && (
        <>
          {deOndeVem(1)}
          {grimorio && (
            <p className="text-sm">
              As magias preparadas do mago vêm do seu grimório.
              {deForaDoGrimorio.length > 0 &&
                ` De fora dele, só ${deForaDoGrimorio.reduce((n, v) => n + v.quantidade, 0)}: ` +
                  deForaDoGrimorio
                    .map((v) => `a do talento ${catalogo.talentos.get(v.talento!)!.nome}`)
                    .join(" e ") +
                  "."}
            </p>
          )}
          <Lista
            titulo="Magias preparadas"
            quantidade={total(1)}
            itens={magias(preparaveis, true)}
            marcados={escolhas.magias}
            sobra={sobra(1, escolhas.magias)}
            aoMudar={(ids) => mudar({ ...escolhas, magias: ids })}
          />
        </>
      )}
    </>
  );
}

/** O texto digitado fica aqui: o servidor não aceita traço vazio (a linha nova, por ora). */
function Personalidade({
  tracos,
  aoMudar,
}: {
  tracos: string[];
  aoMudar: (tracos: string[]) => void;
}) {
  const [texto, setTexto] = useState(() => tracos.join("\n"));
  return (
    <AreaDeTexto
      rotulo="Personalidade"
      dica="Um traço por linha."
      value={texto}
      maxLength={2000}
      onChange={(e) => {
        setTexto(e.target.value);
        aoMudar(
          e.target.value
            .split("\n")
            .map((linha) => linha.trim())
            .filter(Boolean),
        );
      }}
    />
  );
}

/** Nome, retrato e personalidade: vale para o pronto e para o criado do zero. */
export function PassoIdentidade({
  escolhas,
  mudar,
  retratoImagemId,
  enviarRetrato,
}: Pick<PropsDoPasso, "escolhas" | "mudar"> & {
  retratoImagemId: string | null;
  enviarRetrato: (formulario: FormData) => Promise<void>;
}) {
  const { detalhes } = escolhas;
  const detalhar = (novo: Partial<typeof detalhes>) =>
    mudar({ ...escolhas, detalhes: { ...detalhes, ...novo } });
  return (
    <>
      <Campo
        rotulo="Nome do personagem"
        value={escolhas.nome}
        maxLength={80}
        autoComplete="off"
        onChange={(e) => mudar({ ...escolhas, nome: e.target.value })}
      />
      <div className="flex items-center gap-3">
        <Retrato
          url={retratoImagemId ? urlDoRetrato(retratoImagemId) : null}
          nome={escolhas.nome}
          tamanho="h-20 w-20 text-2xl"
        />
        <div className="flex-1">
          <CampoDeRetrato aoEnviar={enviarRetrato} />
        </div>
      </div>
      <AreaDeTexto
        rotulo="Aparência"
        dica="Como as pessoas veem você."
        value={detalhes.aparencia}
        maxLength={2000}
        onChange={(e) => detalhar({ aparencia: e.target.value })}
      />
      <Personalidade tracos={detalhes.tracos} aoMudar={(tracos) => detalhar({ tracos })} />
      <AreaDeTexto
        rotulo="Por que entrou nesta aventura?"
        value={detalhes.motivacao}
        maxLength={2000}
        onChange={(e) => detalhar({ motivacao: e.target.value })}
      />
      <AreaDeTexto
        rotulo="Vínculo com alguém do grupo"
        value={detalhes.vinculo}
        maxLength={2000}
        onChange={(e) => detalhar({ vinculo: e.target.value })}
      />
    </>
  );
}
