import type { Page } from "@playwright/test";
import { entrar, expect, semRolagemLateral, test } from "./apoio";

async function proximo(page: Page, titulo: string) {
  await page.getByRole("button", { name: "Próximo →" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(titulo);
}

async function sugestao(page: Page) {
  const botao = page.getByRole("button", { name: "★ Usar a sugestão" });
  await expect(botao).toBeEnabled();
  await botao.click();
}

/** O passo está completo quando a lista de passos o marca. */
async function completo(page: Page, numero: number, nome: string) {
  await expect(page.getByLabel("Ir para o passo")).toContainText(`${numero}. ${nome} ✓`);
}

async function comecar(page: Page) {
  await page.goto("/jogador");
  await page.getByRole("button", { name: "Criar do zero" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Classe");
}

async function terminar(page: Page) {
  await expect(page.getByText("✓ Tudo certo. Pode terminar.")).toBeVisible();
  await page.getByRole("button", { name: "Terminar a ficha" }).click();
  await page.getByRole("button", { name: "Terminar", exact: true }).click();
  await expect(page.getByTestId("pv")).toBeVisible();
}

test("mago criado do zero, passo a passo, com uma pausa no meio", async ({ page, mestre }) => {
  await entrar(page, mestre, "Duda");
  await comecar(page);

  await page.getByRole("button", { name: /^Mago/ }).click();
  await proximo(page, "Espécie");
  await page.getByRole("button", { name: /^Humano/ }).click();
  await page.getByRole("button", { name: /^Médio/ }).click();
  await page
    .getByRole("group", { name: /Versátil/ })
    .getByRole("button", { name: /^Alerta/ })
    .click();
  await proximo(page, "Antecedente");
  await page.getByRole("button", { name: /^Sábio/ }).click();
  await proximo(page, "Atributos");
  for (const [atributo, valor] of [
    ["Força", "8"],
    ["Destreza", "14"],
    ["Constituição", "13"],
    ["Inteligência", "15"],
    ["Sabedoria", "12"],
    ["Carisma", "10"],
  ]) {
    await page.getByRole("combobox", { name: atributo, exact: true }).selectOption(valor);
  }
  await page.getByLabel("Recebe +2").selectOption("inteligencia");
  await page.getByLabel("Recebe +1").selectOption("constituicao");
  await expect(page.getByText("Final: 17 (+3)")).toBeVisible();

  // Fecha no meio e volta: o rascunho e o passo continuam.
  await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Atributos");
  await expect(page.getByRole("combobox", { name: "Inteligência", exact: true })).toHaveValue("15");

  await proximo(page, "Perícias");
  const daClasse = page.getByRole("group", { name: "Perícias de Mago" });
  // O que o antecedente já dá não é oferecido.
  await expect(daClasse.getByRole("button", { name: /^Arcanismo/ })).toHaveCount(0);
  await daClasse.getByRole("button", { name: /^Investigação/ }).click();
  await daClasse.getByRole("button", { name: /^Religião/ }).click();
  await page
    .getByRole("group", { name: /Habilidade Humana/ })
    .getByRole("button", { name: /^Percepção/ })
    .click();
  await page
    .getByRole("group", { name: /Estudioso/ })
    .getByRole("button", { name: /^Religião/ })
    .click();
  await completo(page, 5, "Perícias");

  await proximo(page, "Equipamento");
  await sugestao(page);
  const naMao = page.getByRole("group", { name: "O que começa na mão" });
  await expect(naMao.getByRole("button", { name: /Bordão/ })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(page.getByTestId("ca-previa")).toHaveText("12");

  await proximo(page, "Magias");
  await sugestao(page);
  await expect(page.getByRole("group", { name: "Grimório (o seu livro)" })).toContainText(
    "8 de 8 escolhido(s)",
  );
  // Troca um truque à mão.
  const truques = page.getByRole("group", { name: "Truques" });
  await truques.getByRole("button", { name: /^Raio de Gelo/ }).click();
  await expect(truques).toContainText("4 de 5 escolhido(s)");
  await truques.getByRole("button", { name: /^Toque Chocante/ }).click();
  await expect(truques).toContainText("5 de 5 escolhido(s)");

  await proximo(page, "Nome e retrato");
  await page.getByLabel("Nome do personagem").fill("Mirtes");
  await proximo(page, "Revisão");
  await terminar(page);

  await expect(page.getByTestId("pv")).toHaveText("14/14");
  await expect(page.getByTestId("ca")).toHaveText("12");
  const ficha = await mestre.ficha("Duda");
  expect(ficha.finalizado).toBe(true);
  expect(ficha.escolhas).toMatchObject({ nome: "Mirtes", classeId: "mago" });
});

test("mago que prepara magias de fora do grimório sabe o que desmarcar", async ({
  page,
  mestre,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await entrar(page, mestre, "Lia");
  await comecar(page);
  await page.getByRole("button", { name: /^Mago/ }).click();
  for (const titulo of ["Espécie", "Antecedente", "Atributos", "Perícias", "Equipamento"]) {
    await proximo(page, titulo);
    await sugestao(page);
  }
  await proximo(page, "Magias");
  await sugestao(page);

  const preparadas = page.getByRole("group", { name: "Magias preparadas" });
  const livro = page.getByRole("group", { name: "Grimório (o seu livro)" });
  const botao = (grupo: typeof livro, nome: string) =>
    grupo.getByRole("button", { name: new RegExp(`^${nome}`) });
  const marcar = async (grupo: typeof livro, nomes: string[]) => {
    const marcadas = grupo.getByRole("button", { pressed: true });
    while (await marcadas.count()) await marcadas.first().click();
    for (const nome of nomes) await botao(grupo, nome).click();
  };
  await marcar(livro, [
    "Mísseis Mágicos",
    "Armadura Arcana",
    "Escudo Arcano",
    "Sono",
    "Detectar Magia",
    "Queda Suave",
    "Vida Falsa",
    "Graxa",
  ]);
  await marcar(preparadas, [
    "Mísseis Mágicos",
    "Escudo Arcano",
    "Sono",
    "Mãos Flamejantes",
    "Onda Trovejante",
    "Orbe Cromático",
  ]);

  await expect(preparadas.getByRole("status")).toHaveText(
    "6 de 6 escolhido(s) — desmarque 2 fora do grimório (Onda Trovejante e Orbe Cromático)",
  );
  await expect(page.getByText(/^Onda Trovejante não está no seu grimório/)).toBeVisible();
  await semRolagemLateral(page, "magias do mago");

  for (const nome of ["Onda Trovejante", "Orbe Cromático", "Armadura Arcana", "Graxa"]) {
    await botao(preparadas, nome).click();
  }
  await expect(preparadas.getByRole("status")).toHaveText("6 de 6 escolhido(s) ✓");
  await expect(page.getByLabel("Ir para o passo").locator("option:checked")).toContainText("✓");
});

// Os outros cinco, só tocando nas sugestões: nenhuma pode levar a uma ficha recusada.
const CLASSES = [
  ["Bárbaro", "barbaro"],
  ["Clérigo", "clerigo"],
  ["Guerreiro", "guerreiro"],
  ["Ladino", "ladino"],
  ["Patrulheiro", "patrulheiro"],
  ["Mago", "mago"],
];

for (const [nome, id] of CLASSES) {
  test(`${nome} criado do zero só com as sugestões`, async ({ page, mestre }) => {
    await entrar(page, mestre, `Jogador ${id}`);
    await comecar(page);
    await page.getByRole("button", { name: new RegExp(`^${nome}`) }).click();
    const daClasse = page.getByRole("button", { name: "★ Usar a sugestão" });
    if (await daClasse.count()) await sugestao(page);

    const passo = page.getByLabel("Ir para o passo");
    for (const titulo of ["Espécie", "Antecedente", "Atributos", "Perícias", "Equipamento"]) {
      await proximo(page, titulo);
      await sugestao(page);
      await expect(passo.locator("option:checked")).toContainText("✓");
    }
    await page.getByRole("button", { name: "Próximo →" }).click();
    if ((await page.getByRole("heading", { level: 1 }).textContent()) === "Magias") {
      await sugestao(page);
      await expect(passo.locator("option:checked")).toContainText("✓");
      await proximo(page, "Nome e retrato");
    }
    await page.getByLabel("Nome do personagem").fill(`Herói ${nome}`);
    await proximo(page, "Revisão");
    await terminar(page);
    expect((await mestre.ficha(`Jogador ${id}`)).escolhas.classeId).toBe(id);
  });
}
