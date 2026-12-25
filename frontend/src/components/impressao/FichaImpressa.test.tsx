// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, inject, test, vi } from "vitest";
import type { Personagem } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { sinal } from "@/lib/ficha/formato";
import { FichaImpressa } from "./FichaImpressa";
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
