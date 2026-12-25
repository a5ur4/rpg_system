"use client";

/* Material do mestre. Tudo vem da API: o código do site não traz nada da aventura. */
import { Fragment } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { urlDaImagem } from "@/lib/api/cliente";
import type {
  Acao,
  Aventura,
  ImagemMestre,
  MaterialImpresso,
  Monstro,
  Npc,
  Personagem,
} from "@/lib/api/tipos";
import { tipoDeDano } from "@/lib/combate";
import type { Catalogo } from "@/lib/ficha/catalogo";
import { ATRIBUTOS, metros, sinal } from "@/lib/ficha/formato";
import { ATRIBUICAO } from "@/lib/guia";
import { secoesDoRoteiro } from "@/lib/mestre/textos";

export type DadosDoMestre = {
  catalogo: Catalogo;
  aventura: Aventura;
  monstros: Monstro[];
  npcs: Npc[];
  imagens: ImagemMestre[];
  personagens: Personagem[];
  roteiro: string;
  material: MaterialImpresso;
};

export const Texto = ({ children }: { children: string }) => (
  <Markdown remarkPlugins={[remarkGfm]}>{children}</Markdown>
);

const semTitulo = (markdown: string) => markdown.replace(/^# .*$/m, "").trim();

export const Atribuicao = () => (
  <p className="junto" style={{ fontSize: "0.85em" }}>
    {ATRIBUICAO}
  </p>
);

// Quem pega a folha sabe se ela pode ir para a mesa: invertido é só do mestre.
const SoParaOMestre = () => <strong className="selo do-mestre">SÓ PARA O MESTRE</strong>;
const ParaAMesa = () => <strong className="selo">PODE IR PARA A MESA</strong>;

/**
 * Um mapa numa página deitada. O SVG vem de `content/`, pela API do mestre. O do mestre já
 * traz o aviso no desenho; o dos jogadores também vai para o telão, então é a página que diz.
 */
export function PaginaDoMapa({ svg, daMesa }: { svg: string | null; daMesa?: boolean }) {
  if (!svg) return <p>O mapa (content/mapas) não está neste computador.</p>;
  return (
    <div className="paisagem">
      {daMesa && (
        <p>
          <ParaAMesa />
        </p>
      )}
      <div dangerouslySetInnerHTML={{ __html: svg }} />
    </div>
  );
}

/** O nome público; dois blocos com o mesmo nome se distinguem pelo id. */
function nomeDoMonstro(monstro: Monstro, todos: Monstro[]): string {
  const { nome } = monstro.publico;
  const repetido = todos.some((m) => m.id !== monstro.id && m.publico.nome === nome);
  return repetido ? `${nome} (${monstro.id.replaceAll("-", " ")})` : nome;
}

const bonusDe = (dados: DadosDoMestre, monstro: Monstro) =>
  dados.material.iniciativas[monstro.id] ??
  Math.floor((monstro.mestre.estatisticas.atributos.destreza - 10) / 2);

function Bloco({ monstro, dados }: { monstro: Monstro; dados: DadosDoMestre }) {
  const b = monstro.mestre.estatisticas;
  const { pericias, condicoes } = dados.catalogo;
  const lista = (rotulo: string, itens: string[]) =>
    itens.length > 0 && (
      <>
        <strong>{rotulo}</strong> {itens.join(", ")}.{" "}
      </>
    );
  const acoes = (rotulo: string, itens: Acao[]) =>
    itens.map((a) => (
      <p key={a.id}>
        <strong>{a.nome}</strong> ({rotulo}): {a.descricao}
      </p>
    ));
  return (
    <div className="bloco junto" style={{ marginBottom: "0.6em" }}>
      <h3 style={{ margin: 0 }}>{nomeDoMonstro(monstro, dados.monstros)}</h3>
      <p>
        <em>
          {b.tipo}, {b.alinhamento}
          {monstro.mestre.paginaSrd && ` · SRD p. ${monstro.mestre.paginaSrd}`}
        </em>
        <br />
        <strong>CA</strong> {b.ca} · <strong>PV</strong> {b.pv} ({b.dadosDeVida}) ·{" "}
        <strong>Iniciativa</strong> {sinal(bonusDe(dados, monstro))} · <strong>Desl.</strong>{" "}
        {metros(b.deslocamentoMetros)} · <strong>ND</strong> {b.nivelDesafio} ({b.xp} XP) ·{" "}
        <strong>Percepção passiva</strong> {b.percepcaoPassiva}
      </p>
      <table>
        <thead>
          <tr>
            <th />
            {ATRIBUTOS.map((a) => (
              <th key={a.id}>{a.sigla}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Valor</td>
            {ATRIBUTOS.map((a) => (
              <td key={a.id}>{b.atributos[a.id]}</td>
            ))}
          </tr>
          <tr>
            <td>Salv.</td>
            {ATRIBUTOS.map((a) => (
              <td key={a.id}>{sinal(b.salvaguardas[a.id])}</td>
            ))}
          </tr>
        </tbody>
      </table>
      <p>
        {lista(
          "Perícias",
          Object.entries(b.pericias).map(
            ([id, bonus]) => `${pericias.get(id)?.nome ?? id} ${sinal(bonus)}`,
          ),
        )}
        {lista("Vulnerável a", b.vulnerabilidades.map(tipoDeDano))}
        {lista("Resiste a", b.resistencias.map(tipoDeDano))}
        {lista("Imune a", b.imunidades.map(tipoDeDano))}
        {lista(
          "Condições imunes:",
          b.imunidadesCondicao.map((id) => condicoes.get(id)?.nome ?? id),
        )}
        {lista("Sentidos:", b.sentidos)}
      </p>
      {acoes("traço", b.tracos)}
      {acoes("ação", b.acoes)}
      {acoes("ação bônus", b.acoesBonus)}
      {acoes("reação", b.reacoes)}
      {monstro.mestre.tatica && (
        <p>
          <em>Tática:</em> {monstro.mestre.tatica}
        </p>
      )}
      {monstro.mestre.notas && <p>{monstro.mestre.notas}</p>}
      {monstro.mestre.adaptacao && <p>{monstro.mestre.adaptacao}</p>}
    </div>
  );
}

function Personagens({ npcs }: { npcs: Npc[] }) {
  return (
    <>
      {npcs.map((n) => (
        <div key={n.id} className="junto">
          <h3>{n.publico.nome}</h3>
          <ul>
            {(
              [
                ["Aparência", n.publico.aparencia],
                ["Voz", n.mestre.voz],
                ["Objetivo", n.mestre.objetivo],
                ["Segredo", n.mestre.segredo],
                ["Como usar", n.mestre.notas],
              ] as const
            ).map(
              ([rotulo, texto]) =>
                texto && (
                  <li key={rotulo}>
                    <strong>{rotulo}:</strong> {texto}
                  </li>
                ),
            )}
          </ul>
        </div>
      ))}
    </>
  );
}

/** Seções do roteiro que o guia monta a partir dos dados do app (com o que o mestre editou). */
const DOS_DADOS = new Set(["NPCs", "Monstros"]);

export function GuiaDoMestre({ dados }: { dados: DadosDoMestre }) {
  const { aventura, roteiro, material, monstros, npcs } = dados;
  return (
    <>
      <PaginaDoMapa svg={material.mapaMestre} />
      <div className="fluxo folhas-do-mestre">
        <h1>{aventura.nome}: guia do mestre</h1>
        <Texto>{semTitulo(roteiro.split(/^## /m)[0])}</Texto>
        {secoesDoRoteiro(roteiro)
          .filter((s) => !DOS_DADOS.has(s.titulo))
          .map((s) => (
            <Fragment key={s.titulo}>
              <h2>{s.titulo}</h2>
              <Texto>{s.corpo}</Texto>
            </Fragment>
          ))}
        <h2>NPCs</h2>
        <Personagens npcs={npcs} />
        <h2>Monstros</h2>
        {monstros.map((m) => (
          <Bloco key={m.id} monstro={m} dados={dados} />
        ))}
        <h2>Regras do mestre</h2>
        <Texto>{semTitulo(material.regrasDoMestre)}</Texto>
        <Controle dados={dados} />
        <h2>Licença</h2>
        <Atribuicao />
      </div>
    </>
  );
}

const vezes = (n: number) => Array.from({ length: n }, (_, i) => i);

/**
 * Folha de iniciativa e PV: os monstros já vêm preenchidos; o resto é a lápis. `avulsa`: a
 * folha impressa sozinha, dividida em duas páginas.
 */
export function Controle({ dados, avulsa }: { dados: DadosDoMestre; avulsa?: boolean }) {
  const { aventura, monstros, personagens, catalogo, material } = dados;
  const herois = personagens.filter((p) => p.finalizado && p.derivados);
  const salas = aventura.salas.filter((s) => s.mestre.encontros.some((e) => e.monstros.length));
  return (
    // Impressa sozinha, a folha marca cada página; dentro do guia, quem marca é o guia.
    <div className={avulsa ? "folhas-do-mestre" : undefined}>
      {/* O título, os heróis e as anotações não se partem entre páginas. */}
      <div className="junto">
        <h2 className={avulsa ? "com-selo" : undefined}>
          Controle de iniciativa e PV {avulsa && <SoParaOMestre />}
        </h2>
        <table>
          <thead>
            <tr>
              <th style={{ width: "22%" }}>Herói (jogador)</th>
              <th>CA</th>
              <th>PV máx.</th>
              <th style={{ width: "11%" }}>PV máx. reduzido</th>
              <th>Percep.</th>
              <th>Inic.</th>
              <th style={{ width: "22%" }}>PV atual</th>
              <th style={{ width: "21%" }}>Condições, espaços, poção</th>
            </tr>
          </thead>
          <tbody>
            {herois.map((p) => (
              <tr key={p.id} style={{ height: "3.2em" }}>
                {/* Um nome sem espaços não pode empurrar a tabela para fora da folha. */}
                <td style={{ overflowWrap: "anywhere" }}>
                  <strong>{p.escolhas.nome || "Sem nome"}</strong>
                  {p.jogador && ` (${p.jogador})`}
                  <br />
                  {catalogo.classes.get(p.escolhas.classeId ?? "")?.nome}
                </td>
                <td>{p.caEmVigor}</td>
                <td>{p.pvMaximoEmVigor}</td>
                <td />
                <td>{p.derivados!.percepcaoPassiva}</td>
                <td>{sinal(p.derivados!.iniciativa)}</td>
                <td />
                <td />
              </tr>
            ))}
            {vezes(Math.max(1, 5 - herois.length)).map((i) => (
              <tr key={i} style={{ height: "3.2em" }}>
                {vezes(8).map((c) => (
                  <td key={c} />
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <Texto>{material.folhaDeControle}</Texto>
      </div>
      {salas.map((sala, indice) => (
        // A primeira página leva os heróis e um combate; a segunda, os outros.
        <div key={sala.id} className={avulsa && indice === 1 ? "junto quebra-antes" : "junto"}>
          <h3>{sala.publico.nome}</h3>
          <p>Rodada: 1 · 2 · 3 · 4 · 5 · 6 · 7 · 8 · 9 · 10 · 11 · 12</p>
          <table>
            <thead>
              <tr>
                <th style={{ width: "9%" }}>Inic.</th>
                <th style={{ width: "34%" }}>Combatente</th>
                <th style={{ width: "6%" }}>CA</th>
                <th style={{ width: "6%" }}>PV</th>
                <th style={{ width: "27%" }}>PV atual</th>
                <th>Condições</th>
              </tr>
            </thead>
            <tbody>
              {sala.mestre.encontros.flatMap((encontro) =>
                encontro.monstros.flatMap(({ monstroId, quantidade }) => {
                  const monstro = monstros.find((m) => m.id === monstroId);
                  if (!monstro) return [];
                  const b = monstro.mestre.estatisticas;
                  return vezes(quantidade).map((i) => (
                    <tr key={`${encontro.id}-${monstroId}-${i}`} style={{ height: "2.6em" }}>
                      <td />
                      <td>
                        {nomeDoMonstro(monstro, monstros)}
                        {quantidade > 1 && ` ${i + 1}`} ({sinal(bonusDe(dados, monstro))})
                        {encontro.opcional && <em> · opcional</em>}
                      </td>
                      <td>{b.ca}</td>
                      <td>{b.pv}</td>
                      <td />
                      <td />
                    </tr>
                  ));
                }),
              )}
              {vezes(4).map((i) => (
                <tr key={i} style={{ height: "2.6em" }}>
                  <td />
                  <td style={{ color: "#555" }}>herói:</td>
                  <td />
                  <td />
                  <td />
                  <td />
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

/**
 * Que versão é cada monstro de nome repetido: o que o id tem a mais que o do irmão
 * ("wight-enfraquecido" é o "enfraquecido" do "wight"). Só o mestre lê.
 */
function versaoDoMonstro(monstro: Monstro, todos: Monstro[]): string | null {
  const irmaos = todos.filter((m) => m.id !== monstro.id && m.publico.nome === monstro.publico.nome);
  if (!irmaos.length) return null;
  const base = irmaos.find((m) => monstro.id.startsWith(`${m.id}-`));
  if (base) return monstro.id.slice(base.id.length + 1).replaceAll("-", " ");
  return irmaos.some((m) => m.id.startsWith(`${monstro.id}-`))
    ? "normal"
    : monstro.id.replaceAll("-", " ");
}

/** Cartões para mostrar à mesa: só a parte pública de cada criatura. */
export function Cartoes({ dados }: { dados: DadosDoMestre }) {
  const criaturas = [
    ...dados.monstros.map((m) => ({
      id: `m-${m.id}`,
      versao: versaoDoMonstro(m, dados.monstros),
      ...m.publico,
    })),
    ...dados.npcs.map((n) => ({ id: `n-${n.id}`, versao: null, ...n.publico })),
  ];
  const paginas = vezes(Math.ceil(criaturas.length / 6)).map((i) =>
    criaturas.slice(i * 6, i * 6 + 6),
  );
  return (
    <div className="fluxo">
      {paginas.map((pagina, i) => (
        <div key={i} className={i ? "quebra-antes" : undefined}>
          {/* Fora da grade: não sai no recorte de nenhum cartão. */}
          <p className="aviso-dos-cartoes">
            <ParaAMesa />
            {pagina.some((c) => c.versao) && " depois de recortar: dobre para trás as abas antes."}
          </p>
          <div className="cartoes">
            {pagina.map((c) => {
              const imagem = dados.imagens.find((x) => x.id === c.imagemId);
              return (
                <div key={c.id} className="cartao-mesa">
                  {imagem ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={urlDaImagem(imagem.url)} alt="" />
                  ) : (
                    <span aria-hidden className="inicial">
                      {c.nome.charAt(0)}
                    </span>
                  )}
                  <h2>{c.nome}</h2>
                  <p>{c.aparencia}</p>
                  {c.versao && (
                    <div className="aba-do-mestre">
                      dobre para trás · só o mestre: versão <strong>{c.versao.toUpperCase()}</strong>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

/** O que o mestre recorta e entrega durante o jogo. */
export function Recortes({ dados }: { dados: DadosDoMestre }) {
  const { cartas, sussurros } = dados.material;
  return (
    <div className="fluxo folhas-do-mestre" style={{ fontSize: "12pt" }}>
      <p>
        <SoParaOMestre /> Recorte antes do jogo. Só o mestre distribui, na hora certa.
      </p>
      <h2>Cartas (entregar embaralhadas)</h2>
      <div className="recortes">
        {cartas.map((c) => (
          <div key={c.frase} className="recorte" style={{ minHeight: "34mm" }}>
            <p>
              <em>{c.cena}</em>
            </p>
            <p style={{ fontSize: "1.2em" }}>
              <strong>{c.frase}</strong>
            </p>
          </div>
        ))}
      </div>
      <h2>Bilhetes (um de cada vez, só a quem o roteiro indicar)</h2>
      {sussurros.map((s) => (
        <div key={s} className="recorte" style={{ minHeight: "20mm" }}>
          <p>
            <em>{s}</em>
          </p>
        </div>
      ))}
      <h2>Marcadores de poção</h2>
      <div className="recortes">
        {vezes(4).map((i) => (
          <div key={i} className="recorte">
            <p>
              <strong>🧪 Poção de cura</strong>
              <br />
              Ação bônus para beber ou dar a alguém a 1,5 m.
              <br />
              Recupera <strong>2d4+2</strong> PV. Entregue ao mestre depois de usar.
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
