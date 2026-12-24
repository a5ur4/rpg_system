"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao, Cartao, Etiqueta, Retrato, Segmentos } from "@/components/ui";
import { pedir, urlDoRetrato } from "@/lib/api/cliente";
import { ATRIBUTOS, sinal } from "@/lib/ficha/formato";
import type { Teste } from "@/lib/ficha/rolagens";
import { armaduraBarulhenta, ataquesDe, magiasDe } from "@/lib/ficha/sessao";
import { useFicha } from "./contexto";
import { FolhaDeMagia } from "./Magia";
import { CartaoDeAtaque, ContadorDeUsos, EspacosDeMagia } from "./partes";
import { CampoDeRetrato } from "@/components/CampoDeRetrato";

type Parte = "ataques" | "magias" | "habilidades" | "pericias" | "historia";

export function AbaFicha() {
  const catalogo = useCatalogo();
  const { personagem, derivados } = useFicha();
  const temMagia = Object.values(magiasDe(catalogo, personagem)).some((l) => l.length);
  const [parte, setParte] = useState<Parte>("ataques");
  return (
    <div className="flex flex-col gap-3">
      <Segmentos
        rotulo="Parte da ficha"
        valor={parte}
        aoMudar={setParte}
        opcoes={[
          { id: "ataques" as const, nome: "Ataques" },
          ...(temMagia || derivados.conjuracao ? [{ id: "magias" as const, nome: "Magias" }] : []),
          { id: "habilidades" as const, nome: "Habilidades" },
          { id: "pericias" as const, nome: "Perícias" },
          { id: "historia" as const, nome: "História" },
        ]}
      />
      {parte === "ataques" && <Ataques />}
      {parte === "magias" && <Magias />}
      {parte === "habilidades" && <Habilidades />}
      {parte === "pericias" && <Pericias />}
      {parte === "historia" && <Historia />}
    </div>
  );
}

function Ataques() {
  const catalogo = useCatalogo();
  const { derivados, estado } = useFicha();
  const lista = ataquesDe(catalogo, derivados, estado.inventario);
  return (
    <Cartao titulo="Armas">
      <p className="mb-2 text-sm text-suave">
        “Atacar” rola o <Termo id="termo:ataque">ataque</Termo>; se acertar, role o dano. Toque em
        “Pegar” para trocar a arma da mão.
      </p>
      <ul className="flex flex-col gap-2">
        {lista.map((a) => (
          <CartaoDeAtaque key={a.ataque.nome} {...a} />
        ))}
      </ul>
      {!lista.length && <p>Você não tem armas.</p>}
    </Cartao>
  );
}

function Magias() {
  const catalogo = useCatalogo();
  const { personagem, derivados, estado } = useFicha();
  const [aberta, setAberta] = useState<string | null>(null);
  const magias = magiasDe(catalogo, personagem);
  const lista = (ids: string[]) => (
    <ul className="flex flex-col gap-2">
      {ids.map((id) => {
        const magia = catalogo.magias.get(id)!;
        return (
          <li key={id}>
            <Botao className="w-full flex-col items-start! text-left" onClick={() => setAberta(id)}>
              <span className="font-bold">
                {magia.nome}
                {estado.concentracaoMagiaId === id && " (concentrando)"}
              </span>
              <span className="text-sm text-suave">{magia.resumo}</span>
            </Botao>
          </li>
        );
      })}
    </ul>
  );
  return (
    <>
      {derivados.conjuracao && (
        <Cartao titulo="Conjuração">
          <p className="flex flex-wrap gap-x-4">
            <Termo id="termo:ataque-magico">Ataque {sinal(derivados.conjuracao.bonusAtaque)}</Termo>
            <Termo id="termo:cd-magia">CD {derivados.conjuracao.cd}</Termo>
          </p>
          <EspacosDeMagia />
        </Cartao>
      )}
      {magias.truques.length > 0 && (
        <Cartao titulo={<Termo id="termo:truque">Truques</Termo>}>{lista(magias.truques)}</Cartao>
      )}
      {magias.preparadas.length > 0 && (
        <Cartao titulo={<Termo id="termo:preparada">Preparadas</Termo>}>
          {lista(magias.preparadas)}
        </Cartao>
      )}
      {magias.grimorio.length > 0 && (
        <Cartao titulo={<Termo id="termo:grimorio">Só no grimório</Termo>}>
          {lista(magias.grimorio)}
        </Cartao>
      )}
      {aberta && <FolhaDeMagia magiaId={aberta} aoFechar={() => setAberta(null)} />}
    </>
  );
}

function Habilidades() {
  const catalogo = useCatalogo();
  const { personagem, derivados } = useFicha();
  const { escolhas } = personagem;
  const especie = catalogo.especies.get(escolhas.especieId ?? "");
  const classe = catalogo.classes.get(escolhas.classeId ?? "");
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");
  const daClasse =
    classe?.niveis.filter((n) => n.nivel <= escolhas.nivel).flatMap((n) => n.caracteristicas) ?? [];
  const talentos = [
    ...new Set(
      [antecedente?.talentoId, ...Object.values(escolhas.opcoes).flat(), ...escolhas.talentos]
        .filter((id): id is string => !!id && catalogo.talentos.has(id)),
    ),
  ];
  const caracteristicas = [...daClasse, ...(especie?.tracos ?? [])];
  // Usos que não são de uma característica (talento ou opção escolhida).
  const soltos = derivados.usos.filter((u) => !caracteristicas.some((c) => c.id === u.id));
  const escolhida = (grupos: { id: string; opcoes: { id: string; nome: string; resumo: string }[] }[]) =>
    grupos.flatMap((g) => g.opcoes.filter((o) => escolhas.opcoes[g.id]?.includes(o.id)));

  return (
    <>
      {soltos.length > 0 && (
        <Cartao titulo="Usos grátis">
          {soltos.map((u) => (
            <div key={u.id} className="mb-2">
              <p className="font-bold">{u.nome}</p>
              <ContadorDeUsos id={u.id} />
            </div>
          ))}
        </Cartao>
      )}
      {[
        { titulo: classe?.nome, lista: daClasse },
        { titulo: especie?.nome, lista: especie?.tracos ?? [] },
      ].map(({ titulo, lista }) => (
        <Cartao key={titulo} titulo={titulo}>
          <ul className="flex flex-col gap-2">
            {lista.map((c) => (
              <li key={c.id} className="border-b border-borda pb-2 last:border-0">
                <Termo id={`caracteristica:${c.id}`} className="font-bold">
                  {c.nome}
                </Termo>
                <p className="text-sm text-suave">{c.resumo}</p>
                {escolhida(c.escolhas).map((o) => (
                  <p key={o.id} className="text-sm">
                    Sua escolha: <strong>{o.nome}</strong>. {o.resumo}
                  </p>
                ))}
                <ContadorDeUsos id={c.id} />
              </li>
            ))}
          </ul>
        </Cartao>
      ))}
      <Cartao titulo={<Termo id="termo:talento">Talentos</Termo>}>
        {talentos.map((id) => (
          <div key={id}>
            <Termo id={`talento:${id}`} className="font-bold">
              {catalogo.talentos.get(id)!.nome}
            </Termo>
            <p className="text-sm text-suave">{catalogo.talentos.get(id)!.resumo}</p>
          </div>
        ))}
      </Cartao>
    </>
  );
}

function Pericias() {
  const catalogo = useCatalogo();
  const { derivados, estado, rolar } = useFicha();
  const barulhenta = armaduraBarulhenta(catalogo, estado.inventario);
  const d20 = (titulo: string, modificador: number, teste: Teste, desvantagem?: string) =>
    rolar({
      titulo,
      faces: 20,
      quantidade: 1,
      modificador,
      teste,
      motivos: desvantagem ? [{ modo: "desvantagem", texto: desvantagem }] : undefined,
    });
  const { proficiencias } = derivados;

  return (
    <>
      <Cartao titulo={<Termo id="termo:atributo">Atributos</Termo>}>
        <ul className="flex flex-col gap-2">
          {ATRIBUTOS.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center gap-2">
              <Termo id={`atributo:${a.id}`} className="w-full">
                {a.nome} {derivados.atributos[a.id]}
              </Termo>
              <Botao
                className="flex-1"
                aria-label={`Teste de ${a.nome}`}
                onClick={() =>
                  d20(`Teste de ${a.nome}`, derivados.modificadores[a.id], {
                    tipo: "teste",
                    atributo: a.id,
                  })
                }
              >
                Teste {sinal(derivados.modificadores[a.id])}
              </Botao>
              <Botao
                className="flex-1"
                aria-label={`Salvaguarda de ${a.nome}`}
                onClick={() =>
                  d20(`Salvaguarda de ${a.nome}`, derivados.salvaguardas[a.id], {
                    tipo: "salvaguarda",
                    atributo: a.id,
                  })
                }
              >
                Salvaguarda {sinal(derivados.salvaguardas[a.id])}
              </Botao>
            </li>
          ))}
        </ul>
        <p className="mt-2 flex flex-wrap gap-x-4">
          <Termo id="termo:salvaguarda">O que é salvaguarda?</Termo>
          <Termo id="termo:percepcao-passiva">
            Percepção passiva {derivados.percepcaoPassiva}
          </Termo>
        </p>
      </Cartao>
      <Cartao titulo={<Termo id="termo:pericia">Perícias</Termo>}>
        <ul className="flex flex-col gap-1">
          {Object.entries(derivados.pericias)
            .map(([id, bonus]) => ({ id, bonus, nome: catalogo.pericias.get(id)?.nome ?? id }))
            .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"))
            .map(({ id, bonus, nome }) => {
              const desvantagem =
                id === "furtividade" && barulhenta
                  ? `Desvantagem em Furtividade por causa da armadura (${barulhenta.nome}).`
                  : undefined;
              return (
                <li key={id} className="flex flex-wrap items-center gap-2">
                  <Termo id={`pericia:${id}`} className="flex-1">
                    {nome}
                  </Termo>
                  {proficiencias.especializacoes.includes(id) ? (
                    <Etiqueta tom="ouro">★★ Especialista</Etiqueta>
                  ) : (
                    proficiencias.pericias.includes(id) && <Etiqueta tom="ouro">★ Treinado</Etiqueta>
                  )}
                  <Botao
                    aria-label={`Rolar ${nome}`}
                    onClick={() => d20(nome, bonus, { tipo: "teste" }, desvantagem)}
                  >
                    {sinal(bonus)}
                  </Botao>
                  {desvantagem && (
                    <span className="w-full text-sm text-perigo">⚠ {desvantagem}</span>
                  )}
                </li>
              );
            })}
        </ul>
      </Cartao>
      <Cartao titulo="Treinamentos">
        <p>Armas: {proficiencias.armas.join(", ") || "nenhuma"}</p>
        <p>Armaduras: {proficiencias.armaduras.join(", ") || "nenhuma"}</p>
        <p>Ferramentas: {proficiencias.ferramentas.join(", ") || "nenhuma"}</p>
      </Cartao>
    </>
  );
}

function Historia() {
  const catalogo = useCatalogo();
  const { personagem, token, avisar } = useFicha();
  const { detalhes, especieId, classeId, antecedenteId, nome } = personagem.escolhas;
  return (
    <Cartao titulo="História">
      <div className="mb-3 flex items-center gap-3">
        <Retrato
          url={personagem.retratoImagemId ? urlDoRetrato(personagem.retratoImagemId) : null}
          nome={nome}
          tamanho="h-20 w-20 text-2xl"
        />
        <p className="flex flex-wrap gap-x-3">
          <Termo id={`especie:${especieId}`}>{catalogo.especies.get(especieId ?? "")?.nome}</Termo>
          <Termo id={`classe:${classeId}`}>{catalogo.classes.get(classeId ?? "")?.nome}</Termo>
          <Termo id={`antecedente:${antecedenteId}`}>
            {catalogo.antecedentes.get(antecedenteId ?? "")?.nome}
          </Termo>
        </p>
      </div>
      <CampoDeRetrato
        aoEnviar={async (formulario) => {
          await pedir(`/api/personagens/${personagem.id}/retrato`, {
            metodo: "POST",
            formulario,
            token,
          });
          avisar("Retrato atualizado.");
        }}
      />
      {[
        ["Conceito", detalhes.conceito],
        ["Papel no grupo", detalhes.papel],
        ["Aparência", detalhes.aparencia],
        ["Personalidade", detalhes.tracos.join(" ")],
        ["Por que entrou", detalhes.motivacao],
        ["Vínculo", detalhes.vinculo],
      ].map(
        ([titulo, texto]) =>
          texto && (
            <div key={titulo} className="mt-2">
              <h3 className="text-ouro">{titulo}</h3>
              <p>{texto}</p>
            </div>
          ),
      )}
      {!detalhes.aparencia && !detalhes.tracos.length && (
        <Aviso>Sem história escrita. Conte ao grupo quem é o seu personagem.</Aviso>
      )}
    </Cartao>
  );
}
