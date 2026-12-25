"use client";

import { Fragment, useState, type ReactNode } from "react";
import type { Derivados, Magia, Personagem } from "@/lib/api/tipos";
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
import { contaDaHabilidade, habilidadesDe } from "@/lib/ficha/habilidades";
import { conjuracaoDaMagia, dadosDaMagia, outroAtributo, testeDaMagia } from "@/lib/ficha/magia";
import { ataquesDe, espacos, magiasDe, usos } from "@/lib/ficha/sessao";
import { Folha } from "./Folha";

const vezes = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

/**
 * Tentativas de caber em duas páginas: a história cede primeiro, com esse máximo de letras
 * por campo. Depois disso, quem tem magia ganha uma terceira página, só das magias.
 */
const CORTES_DA_HISTORIA = [600, 300, 150];
/** Na primeira página, o que o jogador pode esticar: [por linha de "No seu turno", mochila]. */
const CORTES_DA_FRENTE = [
  [300, 600],
  [140, 250],
];

/**
 * O texto de regra só com o que vale na mesa: a aventura vai até o nível 2, então não entram
 * espaços de círculo maior nem o que muda nos níveis 3, 5 e além.
 */
const ACIMA_DA_MESA = /círculo maior|de 3º círculo|nos níveis (3|5)\b|^Nível (3|5):/i;
export const naMesa = (descricao: string) =>
  descricao
    .split(/(?<=\.)\s+/)
    .filter((frase) => !ACIMA_DA_MESA.test(frase))
    .join(" ");

/**
 * O que já está nos números da ficha, nas magias ou nos quadros de usos (e o que ainda não
 * vale no nível 2): no papel basta o resumo.
 */
const BASTA_O_RESUMO =
  /(-conjuracao|-ordem-divina|-estilo-de-luta|-especializacao-em-pericias|-estudioso|-explorador-habil|-maestria-em-arma|-robustez|-voo|-forma-grande|-linhagem-elfica|-linhagem-gnomica|-legado-infero|-sentidos-agucados|-habilidoso|-versatil)$|^habilidoso$|^iniciado-em-magia-/;
const regra = ({ id, resumo, descricao }: { id: string; resumo: string; descricao: string }) =>
  BASTA_O_RESUMO.test(id) ? resumo : naMesa(descricao);

/** Corta num fim de palavra e marca com "…". */
export function cortar(texto: string, maximo: number): string {
  if (texto.length <= maximo) return texto;
  const corte = texto.slice(0, maximo);
  const espaco = corte.lastIndexOf(" ");
  return `${(espaco > maximo * 0.6 ? corte.slice(0, espaco) : corte).trimEnd()}…`;
}

/** A mochila numa frase; o que passar do limite fica contado, não sumido. */
function mochila(itens: string[], maximo: number): string {
  let texto = "";
  for (const [i, item] of itens.entries()) {
    const junto = texto ? `${texto} · ${item}` : item;
    if (junto.length > maximo) {
      return `${texto}… e mais ${itens.length - i} itens (lista completa no app)`;
    }
    texto = junto;
  }
  return texto || "Vazia.";
}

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
 * A ficha em duas páginas (três para quem tem magia demais), com os mesmos números do app:
 * o que está gasto sai marcado. Sem `personagem`, é a ficha em branco.
 */
export function FichaImpressa({
  catalogo,
  personagem,
}: {
  catalogo: Catalogo;
  personagem: Personagem | null;
}) {
  const [tentativa, setTentativa] = useState(0);
  const [frente, setFrente] = useState(0);
  const [maximoDoTurno, maximoDaMochila] = CORTES_DA_FRENTE[frente];
  const derivados = personagem?.derivados ?? null;
  const estado = personagem?.estado ?? null;
  const escolhas = personagem?.escolhas;
  const h = personagem && habilidadesDe(catalogo, personagem);
  const nome = escolhas ? escolhas.nome || "Sem nome" : "";
  const ataques = derivados ? ataquesDe(catalogo, derivados, estado?.inventario ?? []) : [];
  const listaDeUsos = derivados && estado ? usos(derivados, estado) : [];
  const listaDeEspacos = derivados && estado ? espacos(derivados, estado) : [];
  const conjuracao = derivados?.conjuracao;
  // Ficha impressa no meio do jogo: há quadrados preenchidos a explicar.
  const temGasto =
    !!estado?.dadosVidaGastos ||
    [...listaDeUsos.map((u) => u.maximo - u.livres), ...listaDeEspacos.map((e) => e.total - e.livres)]
      .some((gastos) => gastos > 0);
  const pvMaximo = personagem?.pvMaximoEmVigor ?? derivados?.pvMaximo;
  const ca = personagem?.caEmVigor ?? derivados?.ca;
  const pericias = [...catalogo.pericias.values()].sort((a, b) =>
    a.nome.localeCompare(b.nome, "pt-BR"),
  );
  const temMagia =
    !!personagem && Object.values(magiasDe(catalogo, personagem)).some((l) => l.length);
  const comTerceira = temMagia && tentativa >= CORTES_DA_HISTORIA.length;
  const corte = CORTES_DA_HISTORIA[tentativa % CORTES_DA_HISTORIA.length];
  const ultima = CORTES_DA_HISTORIA.length * (temMagia ? 2 : 1) - 1;
  const apertar = () => setTentativa(Math.min(tentativa + 1, ultima));
  const totalDePaginas = comTerceira ? 3 : 2;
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
        Página {pagina} de {totalDePaginas}
      </p>
    </header>
  );

  return (
    <article data-testid="ficha-impressa">
      <Folha aoNaoCaber={() => setFrente(CORTES_DA_FRENTE.length - 1)}>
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
            nota={cortar(estado?.ajustesCa.map((a) => a.nome).join(", ") ?? "", 60) || undefined}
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
            <div className="whitespace-nowrap">
              Contra a morte, sucessos:{" "}
              <Marcas total={3} cheias={estado?.testesContraMorte.sucessos} redondo />
            </div>
            <div className="whitespace-nowrap">
              Contra a morte, falhas:{" "}
              <Marcas total={3} cheias={estado?.testesContraMorte.falhas} redondo />
            </div>
            <div>
              {/* Redondo: cheio quer dizer "tem", e não "gastou" como nos quadrados. */}
              Inspiração Heroica <Marcas total={1} cheias={estado?.inspiracao ? 1 : 0} redondo />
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
                            <div className="miudo">{ataque.observacao}</div>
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
              {temGasto && (
                <p>
                  <span className="marcador cheio" /> = já gasto (aqui e nos Dados de Vida)
                </p>
              )}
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
                  {escolhas?.detalhes.noSeuTurno.slice(0, 5).map((t, i) => (
                    <li key={i}>{cortar(t, maximoDoTurno)}</li>
                  ))}
                </ol>
                {!personagem && <Linhas n={3} />}
              </Bloco>
            )}
            <Bloco titulo="Mochila">
              {estado ? (
                <p>
                  {mochila(
                    estado.inventario
                      .filter((i) => i.quantidade)
                      .map(
                        (i) =>
                          `${i.quantidade > 1 ? `${i.quantidade}× ` : ""}${cortar(i.nome || nomeDeItem(catalogo, i.itemId ?? ""), 60)}${i.equipado ? " (equipado)" : ""}`,
                      ),
                    maximoDaMochila,
                  )}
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
      <Folha aoNaoCaber={personagem ? apertar : undefined}>
        {titulo(2)}
        {!personagem && <MagiasEmBranco />}
        {temMagia && !comTerceira && <Magias catalogo={catalogo} personagem={personagem} />}
        <Bloco titulo="Habilidades e talentos">
          {personagem ? (
            <Habilidades catalogo={catalogo} personagem={personagem} />
          ) : (
            <Linhas n={7} />
          )}
        </Bloco>
        <Historia personagem={personagem} corte={corte} />
        {/* Apertada, a página abre mão do espaço livre: a primeira já tem onde anotar. */}
        {(tentativa === 0 || comTerceira) && (
          <Bloco titulo="Anotações" className="preenche">
            <div className="pautado" />
          </Bloco>
        )}
      </Folha>
      {comTerceira && (
        <Folha>
          {titulo(3)}
          <Magias catalogo={catalogo} personagem={personagem} />
          <Bloco titulo="Anotações" className="preenche">
            <div className="pautado" />
          </Bloco>
        </Folha>
      )}
    </article>
  );
}

function efeito(magia: Magia, derivados: Derivados): string {
  const { dano, dardos, todos, curaTotal, faltaModificador } = dadosDaMagia(magia, derivados);
  if (todos && dano) {
    return `${dardos} dardos de ${formatarDados(dano)} (${formatarDados(todos)} no total)`;
  }
  if (dano && magia.tipoDano) return `Dano ${formatarDados(dano)} ${nomeDoDano(magia.tipoDano)}`;
  if (!curaTotal) return "";
  return `Cura ${formatarDados(curaTotal)}${faltaModificador ? " + modificador" : ""} PV`;
}

function Magias({ catalogo, personagem }: { catalogo: Catalogo; personagem: Personagem }) {
  const { derivados } = personagem;
  const { truques, preparadas, grimorio } = magiasDe(catalogo, personagem);
  const grupos = [
    ["Truques (à vontade)", truques],
    ["Magias preparadas (gastam um espaço)", preparadas],
    ["Só no grimório (sem preparar: apenas como ritual, se for ritual)", grimorio],
  ] as const;
  // Rascunho: pode não haver cálculo ainda, ou faltar o atributo.
  const principal = derivados?.conjuracao;
  return (
    <Bloco titulo="Magias">
      <p>
        {principal ? (
          <>
            Com {nomeDoAtributo(principal.atributo)}: ataque mágico{" "}
            <strong>{sinal(principal.bonusAtaque)}</strong>, CD <strong>{principal.cd}</strong>.
            {!!derivados.outrasConjuracoes.length &&
              " A magia que usa outro atributo traz o nome dele junto do número."}
          </>
        ) : (
          "Ficha ainda em montagem: falta escolher o que define o ataque e a CD das magias."
        )}
      </p>
      <div className="colunas">
        {grupos.map(
          ([rotulo, ids]) =>
            ids.length > 0 && (
              <Fragment key={rotulo}>
                <h3>{rotulo}</h3>
                {ids.map((id) => {
                  const m = catalogo.magias.get(id)!;
                  const conjuracao = conjuracaoDaMagia(m, derivados);
                  const teste = testeDaMagia(m, conjuracao);
                  const dados = derivados ? efeito(m, derivados) : "";
                  const atributo = derivados && outroAtributo(conjuracao, derivados);
                  return (
                    <p key={id} className="junto" data-magia={id}>
                      <strong>{m.nome}.</strong>{" "}
                      {teste && <strong className="teste">{teste}. </strong>}
                      {dados && <strong>{dados}. </strong>}
                      {(teste || dados) && atributo && <span>Usa {atributo}. </span>}
                      <span className="miudo">
                        ({[m.tempoConjuracao, m.alcance, m.duracao].join(" · ")})
                      </span>{" "}
                      {naMesa(m.descricao)}
                    </p>
                  );
                })}
              </Fragment>
            ),
        )}
      </div>
    </Bloco>
  );
}

/** Escolhas que só repetem um talento, uma perícia ou um atributo: basta o nome. */
const SO_O_NOME = /-(atributo|pericia|especializacao)$/;
/** Escolhas de criação cujo efeito já está nos números: basta o resumo. */
const JA_NA_FICHA = /-(ordem-divina|estilo-de-luta)$/;

function Habilidades({ catalogo, personagem }: { catalogo: Catalogo; personagem: Personagem }) {
  const h = habilidadesDe(catalogo, personagem);
  const { escolhas, derivados } = personagem;
  const conta = (id: string) => {
    const texto = contaDaHabilidade(id, personagem);
    return texto && <strong> Para você: {texto}</strong>;
  };
  /** As maestrias das armas escolhidas, com a regra inteira. */
  const maestrias = escolhas.maestriasArma.flatMap((id) => {
    const arma = catalogo.armas.get(id);
    const maestria = arma && catalogo.maestrias.get(arma.maestriaId);
    if (!arma || !maestria) return [];
    const ataque = [...(derivados?.ataques ?? []), ...(derivados?.ataquesOutrasArmas ?? [])].find(
      (a) => a.nome === arma.nome,
    );
    const cd = maestria.id === "derrubar" && ataque ? ` CD ${8 + ataque.bonus}.` : "";
    return [{ arma, maestria, cd }];
  });
  return (
    <div className="colunas">
      {[...h.daClasse, ...(h.especie?.tracos ?? [])].map((c) => (
        <Fragment key={c.id}>
          <p className="junto">
            <strong>{c.nome}.</strong> {regra(c)}
            {conta(c.id)}
            {c.escolhas.flatMap((grupo) =>
              h.escolhidas([grupo]).map((o) => (
                <span key={o.id}>
                  {" "}
                  <em>
                    Sua escolha: {o.nome}.
                    {!SO_O_NOME.test(grupo.id) &&
                      !catalogo.talentos.has(o.id) &&
                      ` ${JA_NA_FICHA.test(c.id) ? o.resumo : naMesa(o.descricao)}`}
                  </em>
                  {conta(o.id)}
                </span>
              )),
            )}
          </p>
          {c.id.endsWith("maestria-em-arma") &&
            maestrias.map(({ arma, maestria, cd }) => (
              <p key={arma.id} className="junto">
                <strong>
                  {arma.nome}: {maestria.nome}.
                </strong>{" "}
                {maestria.descricao}
                {cd && <strong>{cd}</strong>}
              </p>
            ))}
        </Fragment>
      ))}
      {h.talentos.map((id) => (
        <p key={id} className="junto">
          <strong>Talento: {catalogo.talentos.get(id)!.nome}.</strong>{" "}
          {regra(catalogo.talentos.get(id)!)}
        </p>
      ))}
    </div>
  );
}

function Historia({ personagem, corte }: { personagem: Personagem | null; corte: number }) {
  if (!personagem) {
    return (
      <Bloco titulo="História">
        {["Conceito", "Aparência", "Personalidade", "Por que entrou", "Vínculo"].map((r) => (
          <div key={r} className="linha-escrita">
            {r}:
          </div>
        ))}
      </Bloco>
    );
  }
  const { detalhes } = personagem.escolhas;
  const campos = (
    [
      ["Conceito", detalhes.conceito],
      ["Papel no grupo", detalhes.papel],
      ["Aparência", detalhes.aparencia],
      ["Personalidade", detalhes.tracos.join(" ")],
      ["Por que entrou", detalhes.motivacao],
      ["Vínculo", detalhes.vinculo],
    ] as const
  ).filter(([, texto]) => texto);
  return (
    <Bloco titulo="História">
      <div className="colunas">
        {campos.map(([rotulo, texto]) => (
          <p key={rotulo}>
            <strong>{rotulo}:</strong> {cortar(texto, corte)}
          </p>
        ))}
        {!campos.length && <p>Conte ao grupo quem é o seu personagem.</p>}
      </div>
      {campos.some(([, texto]) => texto.length > corte) && (
        <p>
          <em>Texto cortado (…): o texto completo está no app.</em>
        </p>
      )}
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
