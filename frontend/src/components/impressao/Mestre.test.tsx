// @vitest-environment jsdom
// Quem pega uma folha impressa sabe, pela primeira página, se ela pode ir para a mesa.
import { cleanup, render, screen } from "@testing-library/react";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, expect, test } from "vitest";
import {
  Cartoes,
  Controle,
  GuiaDoMestre,
  PaginaDoMapa,
  Recortes,
  type DadosDoMestre,
} from "./Mestre";

afterEach(cleanup);

const monstro = (id: string) => ({ id, publico: { nome: "Wight", aparencia: "Um morto." } });

const dados = (monstros: ReturnType<typeof monstro>[] = []) =>
  ({
    aventura: { salas: [] },
    monstros,
    npcs: [{ id: "bento", publico: { nome: "Bento", aparencia: "Um velho." } }],
    imagens: [],
    personagens: [],
    material: { cartas: [], sussurros: [] },
  }) as unknown as DadosDoMestre;

const SO_MESTRE = "SÓ PARA O MESTRE";
const MESA = "PODE IR PARA A MESA";
const svgDoApp = (versao: string) =>
  readFileSync(join(process.cwd(), "..", "content", "mapas", `cripta-${versao}.svg`), "utf8");

test("controle avulso e recortes dizem que são só do mestre", () => {
  render(<Controle dados={dados()} avulsa />);
  expect(screen.getByText(SO_MESTRE)).toBeTruthy();
  cleanup();
  render(<Recortes dados={dados()} />);
  expect(screen.getByText(SO_MESTRE)).toBeTruthy();
  expect(screen.getByText(/Só o mestre distribui, na hora certa/)).toBeTruthy();
});

test("o mapa do mestre traz o aviso no desenho; o dos jogadores, só na página", () => {
  expect(svgDoApp("mestre")).toContain(`>${SO_MESTRE}</text>`);
  // A imagem dos jogadores também vai para o telão.
  expect(svgDoApp("jogadores")).not.toContain(MESA);
  expect(svgDoApp("jogadores")).not.toContain(SO_MESTRE);

  render(<PaginaDoMapa svg="<svg />" daMesa />);
  expect(screen.getByText(MESA)).toBeTruthy();
  cleanup();
  render(<PaginaDoMapa svg="<svg />" />);
  expect(screen.queryByText(MESA)).toBeNull();
});

test("cada folha de cartões diz que vai para a mesa, fora da área de recorte", () => {
  const muitos = ["a", "b", "c", "d", "e", "f"].map(monstro);
  const tela = render(<Cartoes dados={dados(muitos)} />);
  const folhas = tela.container.querySelectorAll(".cartoes");
  expect(folhas).toHaveLength(2);
  const avisos = screen.getAllByText(MESA);
  expect(avisos).toHaveLength(2);
  for (const aviso of avisos) expect(aviso.closest(".cartoes")).toBeNull();
  expect(screen.queryByText(SO_MESTRE)).toBeNull();
  // A primeira folha tem abas do mestre (nomes repetidos): a mesa não pode vê-las abertas.
  expect(avisos[0].parentElement!.textContent).toContain("dobre para trás as abas");
  expect(avisos[1].parentElement!.textContent).not.toContain("abas");
});

const doRepositorio = (...partes: string[]) =>
  readFileSync(join(process.cwd(), "..", ...partes), "utf8");

/** Os blocos de `content/`, com as listas vazias que o servidor completa. */
const monstrosDoApp = () =>
  readdirSync(join(process.cwd(), "..", "content", "monsters")).map((arquivo) => {
    const m = JSON.parse(doRepositorio("content", "monsters", arquivo));
    const vazias = Object.fromEntries(
      [
        "sentidos",
        "vulnerabilidades",
        "resistencias",
        "imunidades",
        "imunidadesCondicao",
        "tracos",
        "acoes",
        "acoesBonus",
        "reacoes",
      ].map((campo) => [campo, []]),
    );
    m.mestre.estatisticas = { ...vazias, pericias: {}, ...m.mestre.estatisticas };
    return m;
  });

test("monstro editado: a linha do encontro no roteiro não fica com PV ou CA velhos", () => {
  const monstros = monstrosDoApp();
  for (const m of monstros) Object.assign(m.mestre.estatisticas, { ca: 19, pv: 117 });
  const guia = render(
    <GuiaDoMestre
      dados={
        {
          ...dados(),
          aventura: { nome: "A Cripta", salas: [] },
          monstros,
          npcs: [],
          roteiro: doRepositorio("docs", "aventura.md"),
          catalogo: { pericias: new Map(), condicoes: new Map(), classes: new Map() },
          material: { iniciativas: {}, regrasDoMestre: "", folhaDeControle: "", mapaMestre: null },
        } as unknown as DadosDoMestre
      }
    />,
  );
  const linhas = [...guia.container.querySelectorAll("li")]
    .map((li) => li.textContent!)
    .filter((texto) => /^(Goblin|Esqueleto|Wight)[^:]*: /.test(texto));
  expect(linhas).toHaveLength(6);
  for (const linha of linhas) expect(linha).not.toMatch(/\b(CA|PV) \d/);
  // Os números continuam no guia, nos blocos, com o que o mestre editou.
  const blocos = [...guia.container.querySelectorAll(".bloco")];
  expect(blocos).toHaveLength(monstros.length);
  for (const bloco of blocos) expect(bloco.textContent).toMatch(/CA 19 · PV 117 /);
});

test("a folha de controle leva os campos da aventura que vêm do servidor", () => {
  const folha = "| Companheiro | PV atual |\n|---|---|\n| Triz | |";
  render(<Controle dados={{ ...dados(), material: { folhaDeControle: folha } } as never} />);
  expect(screen.getByText("PV máx. reduzido")).toBeTruthy();
  expect(screen.getByText("Triz").closest("table")).toBeTruthy();
});

test("o material do mestre marca todas as páginas; o da mesa, não", () => {
  const marcado = (tela: ReturnType<typeof render>) =>
    tela.container.querySelector(".folhas-do-mestre");
  expect(marcado(render(<Controle dados={dados()} avulsa />))).toBeTruthy();
  cleanup();
  expect(marcado(render(<Recortes dados={dados()} />))).toBeTruthy();
  cleanup();
  expect(marcado(render(<Cartoes dados={dados([monstro("a")])} />))).toBeNull();
  cleanup();
  expect(marcado(render(<PaginaDoMapa svg="<svg />" daMesa />))).toBeNull();
});
