// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, inject, test, vi } from "vitest";
import { ProvedorDeExplicacoes } from "@/components/Explicacao";
import { Ficha } from "@/components/ficha/Ficha";
import type { Personagem } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { sinal } from "@/lib/ficha/formato";
import { cortar, FichaImpressa, naMesa } from "./FichaImpressa";
import { Sobreposicao } from "./Folha";

const dados = inject("dados");
const catalogo = montarCatalogo(dados.regras);

afterEach(cleanup);

/** O valor grande do quadro com esse rótulo. */
const valor = (rotulo: string) =>
  screen.getByText(rotulo).closest(".caixa-valor")!.querySelector("b")!.textContent;

function imprimir(personagem: Personagem | null) {
  return render(<FichaImpressa catalogo={catalogo} personagem={personagem} />);
}

test.each(dados.prontos)("$id: os números do papel são os do servidor", (pronto) => {
  const derivados = pronto.derivados!;
  const tela = imprimir(pronto);
  expect(tela.container.querySelectorAll(".folha")).toHaveLength(2);
  expect(valor("PV máximo")).toBe(String(derivados.pvMaximo));
  expect(valor("Classe de Armadura")).toBe(String(derivados.ca));
  expect(valor("Iniciativa")).toBe(sinal(derivados.iniciativa));
  expect(valor("Percepção passiva")).toBe(String(derivados.percepcaoPassiva));
  for (const linha of tela.container.querySelectorAll(".pericia")) {
    const id = [...catalogo.pericias.values()].find((p) =>
      linha.textContent!.includes(`${p.nome} (`),
    )!.id;
    expect(linha.querySelector("strong")!.textContent).toBe(sinal(derivados.pericias[id]));
  }
  for (const ataque of derivados.ataques) {
    const linha = screen.getByText(ataque.nome, { selector: "td strong" }).closest("tr")!;
    expect(linha.textContent).toContain(sinal(ataque.bonus));
    expect(linha.textContent).toContain(ataque.dano);
  }
});

test("o que está gasto no app sai marcado, e o PV atual diferente aparece", () => {
  const iris = dados.sessao.personagem!;
  imprimir({
    ...iris,
    estado: { ...iris.estado!, pvAtual: 3, espacosMagiaGastos: [{ circulo: 1, gastos: 2 }] },
  });
  expect(screen.getByText("no app: 3")).toBeTruthy();
  const espacos = screen.getByText("Espaços de 1º círculo").closest("p")!;
  expect(within(espacos).getByLabelText("2 de 3 marcados")).toBeTruthy();
  expect(screen.getByText(/= já gasto/)).toBeTruthy();
});

test("sem nada gasto, a ficha não traz a legenda dos quadrados", () => {
  imprimir(pronta("iris"));
  expect(screen.queryByText(/= já gasto/)).toBeNull();
});

const pronta = (id: string) => dados.prontos.find((p) => p.id === id)!;
const magia = (tela: ReturnType<typeof imprimir>, id: string) =>
  tela.container.querySelector(`[data-magia="${id}"]`)!.textContent;

test("cada magia diz o que se rola e a regra inteira, sem precisar do app", () => {
  const dora = imprimir(pronta("dora"));
  expect(magia(dora, "comando")).toContain("Salvaguarda de Sabedoria CD 13");
  expect(magia(dora, "raio-guiador")).toContain("Ataque mágico à distância +5");
  expect(magia(dora, "chama-sagrada")).toContain("Salvaguarda de Destreza CD 13");
  expect(magia(dora, "comando")).toContain("fica Caído e encerra o turno");
  // O que só vale em círculos ou níveis que a aventura não alcança fica fora do papel.
  expect(dora.container.textContent).not.toMatch(/círculo maior|nos níveis 5/);
  expect(naMesa("Cura 1d8. Nível 3: Fogo das Fadas. Vale nos níveis 1 e 2.")).toBe(
    "Cura 1d8. Vale nos níveis 1 e 2.",
  );
  expect(dora.container.textContent).toContain("Centelha 1d8+3; CD 13.");
  cleanup();
  const iris = imprimir(pronta("iris"));
  expect(magia(iris, "raio-de-gelo")).toContain("Ataque mágico à distância +5");
  expect(magia(iris, "graxa")).toContain("Salvaguarda de Destreza CD 13");
  expect(magia(iris, "onda-trovejante")).toContain("Salvaguarda de Constituição CD 13");
});

test("habilidades saem com a regra inteira e a condição de uso", () => {
  const texto = (id: string) => imprimir(pronta(id)).container.textContent;
  expect(texto("nico")).toContain("se você tiver vantagem, ou se um aliado");
  expect(texto("grusha")).toContain("se não estiver de armadura pesada");
  expect(texto("rhaskar")).toContain("Para você: CD 12.");
});

test("sucessos e falhas contra a morte ficam cada um na sua linha", () => {
  imprimir(null);
  for (const rotulo of ["Contra a morte, sucessos:", "Contra a morte, falhas:"]) {
    const linha = screen.getByText(rotulo, { exact: false });
    expect(linha.querySelectorAll(".marcador")).toHaveLength(3);
  }
});

/** A ficha com os textos do jogador no limite da tela de montagem. */
function prolixa(id: string): Personagem {
  const base = pronta(id);
  const longo = "palavra ".repeat(250);
  return {
    ...base,
    escolhas: {
      ...base.escolhas,
      detalhes: {
        ...base.escolhas.detalhes,
        aparencia: longo,
        tracos: [longo],
        motivacao: longo,
        vinculo: longo,
      },
    },
  };
}

test("história comprida é cortada no papel, com aviso", () => {
  const tela = imprimir(prolixa("iris"));
  expect(tela.container.textContent).not.toContain("palavra ".repeat(100));
  expect(screen.getByText(/o texto completo está no app/)).toBeTruthy();
  expect(cortar("um dois três", 8)).toBe("um dois…");
  expect(cortar("curto", 8)).toBe("curto");
});

test("sem caber: a história encolhe e só quem tem magia ganha a terceira folha", () => {
  // O jsdom não mede nada: aqui toda folha "não cabe".
  const altura = vi.spyOn(Element.prototype, "scrollHeight", "get").mockReturnValue(2000);
  for (const [id, folhas] of [
    ["iris", 3],
    ["grusha", 2],
  ] as const) {
    const tela = imprimir(prolixa(id));
    expect(tela.container.querySelectorAll(".folha")).toHaveLength(folhas);
    expect(tela.container.textContent).toContain(`Página ${folhas} de ${folhas}`);
    // Nenhuma magia nem habilidade fica para trás.
    for (const m of pronta(id).escolhas.truques) {
      expect(tela.container.querySelectorAll(`[data-magia="${m}"]`)).toHaveLength(1);
    }
    cleanup();
  }
  altura.mockRestore();
});

test("a ficha em branco não traz número de ninguém", () => {
  imprimir(null);
  expect(valor("PV máximo")).toBe("");
  expect(valor("Classe de Armadura")).toBe("");
  expect(screen.getAllByText("____")).toHaveLength(catalogo.pericias.size);
});

test("a prévia vai direto no body, imprime e fecha", async () => {
  const imprime = vi.fn();
  vi.stubGlobal("print", imprime);
  const fechar = vi.fn();
  const usuario = userEvent.setup();
  render(
    <Sobreposicao aoFechar={fechar}>
      <p>papel</p>
    </Sobreposicao>,
  );
  // Filha do body: é o que o CSS de impressão deixa sair.
  expect(screen.getByRole("dialog").parentElement).toBe(document.body);
  await usuario.click(screen.getByRole("button", { name: /Imprimir/ }));
  expect(imprime).toHaveBeenCalled();
  await usuario.click(screen.getByRole("button", { name: "Fechar" }));
  expect(fechar).toHaveBeenCalled();
  vi.unstubAllGlobals();
});

/** Os números de um texto de magia, escritos pelo papel ou pelo app. */
function numeros(texto: string) {
  return {
    ataque: /Ataque mágico[^+−.]*([+−]\d+)/.exec(texto)?.[1],
    cd: /CD (\d+)/.exec(texto)?.[1],
    cura: /(?:Cura |Rolar cura \()(\d+d\d+(?:[+−]\d+)?)/.exec(texto)?.[1],
  };
}

/** O que o app mostra ao tocar em cada magia da ficha. */
async function noApp(personagem: Personagem, ids: string[]) {
  const sessao = { ...dados.sessao, personagem };
  const usuario = userEvent.setup();
  render(
    <ProvedorDeExplicacoes catalogo={catalogo}>
      <Ficha
        sessao={sessao}
        personagem={personagem}
        token="t"
        situacao="conectado"
        enviar={async () => {}}
        obter={() => sessao}
        aoSair={() => {}}
      />
    </ProvedorDeExplicacoes>,
  );
  await usuario.click(screen.getByRole("button", { name: /Ficha/ }));
  await usuario.click(screen.getByRole("button", { name: "Magias" }));
  const lidos: Record<string, ReturnType<typeof numeros>> = {};
  for (const id of ids) {
    const { nome } = catalogo.magias.get(id)!;
    await usuario.click(
      screen.getAllByRole("button").find((b) => b.querySelector("span")?.textContent === nome)!,
    );
    lidos[id] = numeros(screen.getByRole("dialog", { name: nome }).textContent!);
    await usuario.click(screen.getByRole("button", { name: "Fechar" }));
  }
  cleanup();
  localStorage.clear();
  return lidos;
}

test.each(Object.keys(dados.conjuradores))(
  "%s: cada magia sai no papel com o mesmo número do app",
  async (nome) => {
    const personagem = dados.conjuradores[nome];
    const tela = imprimir(personagem);
    const noPapel = Object.fromEntries(
      [...tela.container.querySelectorAll<HTMLElement>("[data-magia]")].map((p) => [
        p.dataset.magia!,
        // Só o que está em negrito é número desta ficha; a regra vem depois.
        numeros([...p.querySelectorAll("strong")].map((s) => s.textContent).join(" ")),
      ]),
    );
    cleanup();
    const ids = Object.keys(noPapel);
    expect(ids).toContain("curar-ferimentos");
    const app = await noApp(personagem, ids);
    // A comparação não pode passar por não ter lido nada.
    expect(app["curar-ferimentos"].cura).toMatch(/^2d8/);
    if (ids.includes("raio-de-fogo")) expect(app["raio-de-fogo"].ataque).toBe("+1");
    for (const id of ids) {
      for (const campo of ["ataque", "cd", "cura"] as const) {
        // O app não escreve a CD de quem só cita "sua CD" na regra.
        if (campo === "cd" && app[id].cd === undefined) continue;
        expect([id, campo, noPapel[id][campo]]).toEqual([id, campo, app[id][campo]]);
      }
    }
  },
  20_000,
);

test("magia de espécie ou talento sai com o atributo de quem a deu", () => {
  // Clériga: Sabedoria (+2) na classe, Carisma (+1) na espécie, Inteligência (+3) no talento.
  const tela = imprimir(dados.conjuradores.clerigo);
  expect(magia(tela, "raio-de-fogo")).toContain("Ataque mágico à distância +1. ");
  expect(magia(tela, "raio-de-fogo")).toContain("Usa Carisma.");
  expect(magia(tela, "curar-ferimentos")).toContain("Cura 2d8+1 PV");
  expect(magia(tela, "curar-ferimentos")).toContain("Usa Inteligência.");
  expect(magia(tela, "chama-sagrada")).toContain("Salvaguarda de Destreza CD 10");
  expect(magia(tela, "chama-sagrada")).not.toContain("Usa ");
  cleanup();
  // Dois talentos com atributos diferentes: cada um com o seu.
  const dois = imprimir(dados.conjuradores["barbaro-dois-talentos"]);
  expect(dois.container.textContent).toContain("A magia que usa outro atributo");
  expect(magia(dois, "curar-ferimentos")).not.toContain("Usa ");
  expect(dois.container.textContent).toContain("Usa Carisma.");
});

test.each(Object.keys(dados.rascunhos))("rascunho %s imprime sem erro", (passo) => {
  const rascunho = dados.rascunhos[passo];
  const tela = imprimir(rascunho);
  expect(tela.container.querySelectorAll(".folha").length).toBeGreaterThanOrEqual(2);
  for (const p of tela.container.querySelectorAll<HTMLElement>("[data-magia]")) {
    const d = rascunho.derivados;
    const falta = d?.conjuracaoDasMagias
      ? !d.conjuracaoDasMagias[p.dataset.magia!]
      : !d?.conjuracao;
    // Sem o atributo, a magia não ganha número de outra fonte.
    if (falta) expect(p.querySelector("strong.teste")?.textContent ?? "").not.toMatch(/[+−]\d|CD \d/);
  }
});

test("rascunho com magia e sem atributo de conjuração avisa o que falta", () => {
  for (const nome of ["guerreiro/magias", "barbaro-dois-talentos/magias"]) {
    const rascunho = dados.rascunhos[nome];
    expect(rascunho.derivados!.conjuracao).toBeNull();
    const tela = imprimir(rascunho);
    expect(tela.container.textContent).toContain("Ficha ainda em montagem: falta escolher");
    expect(tela.container.textContent).toContain("(falta escolher o atributo)");
    cleanup();
  }
});

test("erro no papel fica no documento, sem derrubar a tela em volta", () => {
  const aviso = vi.spyOn(console, "error").mockImplementation(() => {});
  const Quebrado = (): never => {
    throw new Error("quebrou");
  };
  render(
    <>
      <p>painel do mestre</p>
      <Sobreposicao aoFechar={() => {}}>
        <Quebrado />
      </Sobreposicao>
    </>,
  );
  expect(screen.getByTestId("erro-de-impressao").textContent).toContain("Não deu para montar");
  expect(screen.getByText("painel do mestre")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Fechar" })).toBeTruthy();
  aviso.mockRestore();
});
