"use client";

import { Fragment, type ReactNode } from "react";
import type { Magia, Personagem } from "@/lib/api/tipos";
import type { Catalogo } from "@/lib/ficha/catalogo";
import { nomeDeItem } from "@/lib/ficha/catalogo";
import {
  ATRIBUTOS,
  formatarDados,
  metros,
  nomeDoAtributo,
  nomeDoDano,
  sinal,
} from "@/lib/ficha/formato";
import { habilidadesDe } from "@/lib/ficha/habilidades";
import { dadosDaMagia } from "@/lib/ficha/magia";
import { ataquesDe, espacos, magiasDe, usos } from "@/lib/ficha/sessao";
import { Folha } from "./Folha";

const vezes = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

/** Quadradinhos para marcar: os já gastos no app saem preenchidos. */
function Marcas({ total, cheias = 0, redondo }: { total: number; cheias?: number; redondo?: boolean }) {
  return (
    <span aria-label={`${cheias} de ${total} marcados`} className="whitespace-nowrap">
      {vezes(total, (i) => (
        <span
          key={i}
          className={`marcador${redondo ? " redondo" : ""}${i < cheias ? " cheio" : ""}`}
        />
      ))}
    </span>
  );
}

const Linhas = ({ n }: { n: number }) => (
  <>
    {vezes(n, (i) => (
      <div key={i} className="linha-escrita" />
    ))}
  </>
);

function Valor({ rotulo, children, nota }: { rotulo: string; children?: ReactNode; nota?: string }) {
  return (
    <div className="caixa-valor">
      <small>{rotulo}</small>
      <b>{children}</b>
      {nota && <small>{nota}</small>}
    </div>
  );
}

function Bloco({ titulo, children, className = "" }: { titulo: string; children: ReactNode; className?: string }) {
  return (
    <div className={`bloco ${className}`}>
      <h2>{titulo}</h2>
      {children}
    </div>
  );
}

/**
 * A ficha em duas páginas, com os mesmos números do app: o que está gasto sai marcado.
 * Sem `personagem`, é a ficha em branco.
 */
export function FichaImpressa({
  catalogo,
  personagem,
}: {
  catalogo: Catalogo;
  personagem: Personagem | null;
}) {
  const derivados = personagem?.derivados ?? null;
  const estado = personagem?.estado ?? null;
  const escolhas = personagem?.escolhas;
  const h = personagem && habilidadesDe(catalogo, personagem);
  const nome = escolhas ? escolhas.nome || "Sem nome" : "";
  const ataques = derivados ? ataquesDe(catalogo, derivados, estado?.inventario ?? []) : [];
  const listaDeUsos = derivados && estado ? usos(derivados, estado) : [];
  const listaDeEspacos = derivados && estado ? espacos(derivados, estado) : [];
  const conjuracao = derivados?.conjuracao;
  const pvMaximo = personagem?.pvMaximoEmVigor ?? derivados?.pvMaximo;
  const ca = personagem?.caEmVigor ?? derivados?.ca;
  const pericias = [...catalogo.pericias.values()].sort((a, b) =>
    a.nome.localeCompare(b.nome, "pt-BR"),
  );
  const titulo = (pagina: number) => (
    <header className="ficha-titulo">
      <div>
        {personagem ? (
          <>
            <h1>{nome}</h1>
            <p style={{ margin: 0 }}>
              {[
                h?.especie?.nome,
                h?.classe && `${h.classe.nome} nível ${escolhas!.nivel}`,
                h?.antecedente?.nome,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
          </>
        ) : (
          <>
            <h1>Nome: _______________________</h1>
            <p style={{ margin: 0 }}>Espécie: ___________ Classe: ___________ Nível: ____ Antecedente: ___________</p>
          </>
        )}
      </div>
      <p style={{ margin: 0, textAlign: "right" }}>
        Jogador(a): {personagem?.jogador || "______________"}
        <br />
        Página {pagina} de 2
      </p>
    </header>
  );

  return (
    <article data-testid="ficha-impressa">
      <Folha>
        {titulo(1)}
        <div className="grade grade-6">
          {ATRIBUTOS.map((a) => (
            <div key={a.id} className="caixa-valor">
              <small>
                {a.nome} {derivados?.atributos[a.id]}
              </small>
              <b>{derivados && sinal(derivados.modificadores[a.id])}</b>
              <small>
                <Marcas total={1} cheias={h?.classe?.salvaguardas.includes(a.id) ? 1 : 0} redondo />
                salv. {derivados ? sinal(derivados.salvaguardas[a.id]) : "____"}
              </small>
            </div>
          ))}
        </div>
        <div className="grade grade-6">
          <Valor
            rotulo="Classe de Armadura"
            nota={estado?.ajustesCa.map((a) => a.nome).join(", ") || undefined}
          >
            {ca}
          </Valor>
          <Valor rotulo="Iniciativa">{derivados && sinal(derivados.iniciativa)}</Valor>
          <Valor rotulo="Deslocamento">{derivados && metros(derivados.deslocamentoMetros)}</Valor>
          <Valor rotulo="Proficiência">{derivados && sinal(derivados.bonusProficiencia)}</Valor>
          <Valor rotulo="Percepção passiva">{derivados?.percepcaoPassiva}</Valor>
          <Valor rotulo={conjuracao ? "CD de magia · ataque" : "CD de magia · ataque mágico"}>
            {conjuracao ? `${conjuracao.cd} · ${sinal(conjuracao.bonusAtaque)}` : personagem ? "—" : ""}
          </Valor>
        </div>
        <div className="grade" style={{ gridTemplateColumns: "1fr 1.3fr 1fr 2.4fr" }}>
          <Valor rotulo="PV máximo">{pvMaximo}</Valor>
          <Valor
            rotulo="PV atual"
            nota={estado && estado.pvAtual !== pvMaximo ? `no app: ${estado.pvAtual}` : undefined}
          />
          <Valor
            rotulo="PV temporários"
            nota={estado?.pvTemporario ? `no app: ${estado.pvTemporario}` : undefined}
          />
          <div className="caixa-valor" style={{ textAlign: "left" }}>
            <div>
              Dados de Vida {h?.classe?.dadoDeVida ?? "d__"}:{" "}
              <Marcas total={escolhas?.nivel ?? 2} cheias={estado?.dadosVidaGastos ?? 0} />
            </div>
            <div>
              Contra a morte: sucessos{" "}
              <Marcas total={3} cheias={estado?.testesContraMorte.sucessos} redondo /> falhas{" "}
              <Marcas total={3} cheias={estado?.testesContraMorte.falhas} redondo />
            </div>
            <div>
              Inspiração Heroica <Marcas total={1} cheias={estado?.inspiracao ? 1 : 0} />
            </div>
          </div>
        </div>
        <div className="duas-colunas">
          <div className="pilha">
          <Bloco titulo="Perícias (● treinado, ★ dobro)">
            {pericias.map((p) => (
              <div key={p.id} className="pericia">
                <span>
                  {derivados?.proficiencias.especializacoes.includes(p.id) ? (
                    "★"
                  ) : (
                    <Marcas
                      total={1}
                      cheias={derivados?.proficiencias.pericias.includes(p.id) ? 1 : 0}
                      redondo
                    />
                  )}
                </span>
                <span>
                  {p.nome} <small>({ATRIBUTOS.find((a) => a.id === p.atributo)?.sigla})</small>
                </span>
                <strong>{derivados ? sinal(derivados.pericias[p.id]) : "____"}</strong>
              </div>
            ))}
          </Bloco>
          <Bloco titulo="Treinamentos" className="preenche">
            {derivados ? (
              <>
                <p>
                  <strong>Armas:</strong> {derivados.proficiencias.armas.join(", ") || "nenhuma"}
                </p>
                <p>
                  <strong>Armaduras:</strong>{" "}
                  {derivados.proficiencias.armaduras.join(", ") || "nenhuma"}
                </p>
                <p>
                  <strong>Ferramentas:</strong>{" "}
                  {derivados.proficiencias.ferramentas.join(", ") || "nenhuma"}
                </p>
              </>
            ) : (
              <div className="pautado" />
            )}
          </Bloco>
          </div>
          <div className="pilha">
            <Bloco titulo="Ataques">
              <table>
                <thead>
                  <tr>
                    <th>Arma</th>
                    <th>Ataque</th>
                    <th>Dano</th>
                  </tr>
                </thead>
                <tbody>
                  {ataques.map(({ ataque }) => (
                    <Fragment key={ataque.nome}>
                      <tr>
                        <td>
                          <strong>{ataque.nome}</strong>
                          {ataque.observacao && (
                            <div style={{ fontSize: "0.85em" }}>{ataque.observacao}</div>
                          )}
                        </td>
                        <td>{sinal(ataque.bonus)}</td>
                        <td>
                          {ataque.dano} {nomeDoDano(ataque.tipoDano)}
                        </td>
                      </tr>
                    </Fragment>
                  ))}
                  {!personagem &&
                    vezes(5, (i) => (
                      <tr key={i} style={{ height: "2.2em" }}>
                        <td />
                        <td />
                        <td />
                      </tr>
                    ))}
                </tbody>
              </table>
            </Bloco>
            <Bloco titulo="Usos e espaços de magia">
              {listaDeEspacos.map((e) => (
                <p key={e.circulo}>
                  <strong>Espaços de {e.circulo}º círculo</strong>{" "}
                  <Marcas total={e.total} cheias={e.total - e.livres} />{" "}
                  <small>(voltam no descanso longo)</small>
                </p>
              ))}
              {listaDeUsos.map((u) => (
                <p key={u.id}>
                  {u.nome} <Marcas total={u.maximo} cheias={u.maximo - u.livres} />{" "}
                  <small>
                    {u.recuperaNoDescansoCurto
                      ? `(recupera ${u.recuperaNoDescansoCurto} no descanso curto)`
                      : `(descanso ${u.recupera === "descanso-curto" ? "curto" : "longo"})`}
                  </small>
                </p>
              ))}
              {!personagem && <Linhas n={4} />}
              {personagem && !listaDeUsos.length && !listaDeEspacos.length && <p>Nada a marcar.</p>}
            </Bloco>
            {(!personagem || !!escolhas?.detalhes.noSeuTurno.length) && (
              <Bloco titulo="No seu turno, normalmente você...">
                <ol>
                  {escolhas?.detalhes.noSeuTurno.map((t) => <li key={t}>{t}</li>)}
                </ol>
                {!personagem && <Linhas n={3} />}
              </Bloco>
            )}
            <Bloco titulo="Mochila">
              {estado ? (
                <p>
                  {estado.inventario
                    .filter((i) => i.quantidade)
                    .map(
                      (i) =>
                        `${i.quantidade > 1 ? `${i.quantidade}× ` : ""}${i.nome || nomeDeItem(catalogo, i.itemId ?? "")}${i.equipado ? " (equipado)" : ""}`,
                    )
                    .join(" · ") || "Vazia."}
                  <br />
                  <strong>Peças de ouro:</strong> {estado.pecasDeOuro} <strong>+</strong> ______
                </p>
              ) : (
                <>
                  <Linhas n={3} />
                  <p>Peças de ouro: ______</p>
                </>
              )}
            </Bloco>
            <Bloco titulo="Condições e anotações" className="preenche">
              {!!estado?.condicoes.length && (
                <p>
                  No app:{" "}
                  {estado.condicoes.map((c) => catalogo.condicoes.get(c)?.nome ?? c).join(", ")}
                </p>
              )}
              <div className="pautado" />
            </Bloco>
          </div>
        </div>
      </Folha>
      <Folha>
        {titulo(2)}
        {personagem ? <Magias catalogo={catalogo} personagem={personagem} /> : <MagiasEmBranco />}
        <Bloco titulo="Habilidades e talentos">
          {h ? (
            <div style={{ columns: 2, columnGap: "1.2em" }}>
              {[...h.daClasse, ...(h.especie?.tracos ?? [])].map((c) => (
                <p key={c.id} className="junto">
                  <strong>{c.nome}.</strong> {c.resumo}
                  {h.escolhidas(c.escolhas).map((o) => (
                    <span key={o.id}>
                      {" "}
                      <em>
                        Sua escolha: {o.nome}. {o.resumo}
                      </em>
                    </span>
                  ))}
                </p>
              ))}
              {h.talentos.map((id) => (
                <p key={id} className="junto">
                  <strong>Talento: {catalogo.talentos.get(id)!.nome}.</strong>{" "}
                  {catalogo.talentos.get(id)!.resumo}
                </p>
              ))}
            </div>
          ) : (
            <Linhas n={7} />
          )}
        </Bloco>
        <Bloco titulo="História">
          {personagem ? (
            <div style={{ columns: 2, columnGap: "1.2em" }}>
              {(
                [
                  ["Conceito", escolhas!.detalhes.conceito],
                  ["Papel no grupo", escolhas!.detalhes.papel],
                  ["Aparência", escolhas!.detalhes.aparencia],
                  ["Personalidade", escolhas!.detalhes.tracos.join(" ")],
                  ["Por que entrou", escolhas!.detalhes.motivacao],
                  ["Vínculo", escolhas!.detalhes.vinculo],
                ] as const
              ).map(
                ([rotulo, texto]) =>
                  texto && (
                    <p key={rotulo}>
                      <strong>{rotulo}:</strong> {texto}
                    </p>
                  ),
              )}
              {!Object.values(escolhas!.detalhes).some((v) => v && v.length) && (
                <p>Conte ao grupo quem é o seu personagem.</p>
              )}
            </div>
          ) : (
            ["Conceito", "Aparência", "Personalidade", "Por que entrou", "Vínculo"].map((r) => (
              <div key={r} className="linha-escrita">
                {r}:
              </div>
            ))
          )}
        </Bloco>
        <Bloco titulo="Anotações" className="preenche">
          <div className="pautado" />
        </Bloco>
      </Folha>
    </article>
  );
}

function efeito(magia: Magia, personagem: Personagem): string {
  const { dano, dardos, todos, curaTotal } = dadosDaMagia(magia, personagem.derivados!);
  if (todos && dano) {
    return `${dardos} dardos de ${formatarDados(dano)} (${formatarDados(todos)} no total)`;
  }
  if (dano && magia.tipoDano) return `Dano ${formatarDados(dano)} ${nomeDoDano(magia.tipoDano)}`;
  return curaTotal ? `Cura ${formatarDados(curaTotal)} PV` : "";
}

function Magias({ catalogo, personagem }: { catalogo: Catalogo; personagem: Personagem }) {
  const derivados = personagem.derivados!;
  const { truques, preparadas, grimorio } = magiasDe(catalogo, personagem);
  if (!truques.length && !preparadas.length && !grimorio.length) return null;
  const grupos = [
    ["Truques (à vontade)", truques],
    ["Magias preparadas (gastam um espaço)", preparadas],
    ["Só no grimório (apenas como ritual, se tiver)", grimorio],
  ] as const;
  const conjuracoes = [derivados.conjuracao, ...derivados.outrasConjuracoes].filter((c) => !!c);
  return (
    <Bloco titulo="Magias">
      {conjuracoes.map((c) => (
        <p key={c.atributo}>
          Com {nomeDoAtributo(c.atributo)}: ataque mágico <strong>{sinal(c.bonusAtaque)}</strong>,
          CD <strong>{c.cd}</strong>.
        </p>
      ))}
      <table>
        <tbody>
          {grupos.map(
            ([rotulo, ids]) =>
              ids.length > 0 && (
                <Fragment key={rotulo}>
                  <tr>
                    <th>{rotulo}</th>
                  </tr>
                  {ids.map((id) => {
                    const m = catalogo.magias.get(id)!;
                    const dados = efeito(m, personagem);
                    return (
                      <tr key={id}>
                        <td>
                          <strong>{m.nome}.</strong> {m.resumo}
                          {dados && <strong> {dados}.</strong>}{" "}
                          <span style={{ fontSize: "0.88em" }}>
                            ({[m.tempoConjuracao, m.alcance, m.duracao].join(" · ")})
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </Fragment>
              ),
          )}
        </tbody>
      </table>
    </Bloco>
  );
}

function MagiasEmBranco() {
  return (
    <Bloco titulo="Magias">
      <table>
        <thead>
          <tr>
            <th>Magia</th>
            <th>Círculo</th>
            <th>Tempo e alcance</th>
            <th>O que faz</th>
          </tr>
        </thead>
        <tbody>
          {vezes(9, (i) => (
            <tr key={i} style={{ height: "2em" }}>
              <td style={{ width: "24%" }} />
              <td style={{ width: "9%" }} />
              <td style={{ width: "22%" }} />
              <td />
            </tr>
          ))}
        </tbody>
      </table>
    </Bloco>
  );
}
