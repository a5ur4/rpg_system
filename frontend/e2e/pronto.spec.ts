import { entrar, expect, test } from "./apoio";

// PNG 1x1.
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhWpjUAAAAABJRU5ErkJggg==",
  "base64",
);

test("herói pronto: entrar pelo link, personalizar, jogar e voltar de outro aparelho", async ({
  page,
  browser,
  mestre,
}) => {
  await page.goto(`/entrar?codigo=${await mestre.codigo()}`);
  await expect(page.getByLabel("Código da sala")).toHaveValue(await mestre.codigo());
  await page.getByLabel("Seu nome").fill("Bruno");
  await page.getByLabel("PIN (4 números)").fill("4321");
  await page.getByRole("button", { name: "Entrar na mesa" }).click();

  await page.getByRole("button", { name: "Escolher um herói pronto" }).click();
  await page.getByRole("button", { name: "Ver Rhaskar" }).click();
  await page.getByRole("button", { name: "Escolher Rhaskar" }).click();

  await page.getByLabel("Nome do personagem").fill("Rhaskar, o Paciente");
  await page.getByLabel("Aparência").fill("Escamas verdes e um capacete amassado.");
  await page.getByLabel("Personalidade").fill("Fala devagar.\nNunca foge.");
  await page
    .locator("input[type=file]")
    .setInputFiles({ name: "r.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByAltText("Retrato de Rhaskar, o Paciente")).toBeVisible();
  await expect(page.getByTestId("gravacao")).toHaveText("✓ Salvo");

  await page.getByRole("button", { name: "Começar a jogar" }).click();
  await page.getByRole("button", { name: "Terminar", exact: true }).click();

  await expect(page.getByTestId("pv")).toHaveText("20/20");
  await expect(page.getByTestId("ca")).toHaveText("17");
  // A ficha abre no topo, e não onde estava o botão de terminar.
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  const ficha = await mestre.ficha("Bruno");
  expect(ficha.escolhas.nome).toBe("Rhaskar, o Paciente");
  expect(ficha.retratoImagemId).toBeTruthy();

  // A armadura barulhenta aparece junto da perícia.
  await page.getByRole("button", { name: "Ficha" }).click();
  await page.getByRole("button", { name: "Perícias" }).click();
  await expect(page.getByText(/Desvantagem em Furtividade por causa da armadura/)).toBeVisible();

  const outro = await browser.newContext();
  const segunda = await outro.newPage();
  await segunda.goto(`/entrar?codigo=${await mestre.codigo()}`);
  await segunda.getByLabel("Seu nome").fill("bruno");
  await segunda.getByLabel("PIN (4 números)").fill("4321");
  await segunda.getByRole("button", { name: "Entrar na mesa" }).click();
  await expect(segunda.getByTestId("pv")).toHaveText("20/20");
  await expect(segunda.getByRole("heading", { level: 1 })).toContainText("Rhaskar, o Paciente");
  await outro.close();
});

test("PIN errado explica o que houve", async ({ page, mestre }) => {
  await entrar(page, mestre, "Carla");
  const outro = await page.context().browser()!.newContext();
  const nova = await outro.newPage();
  await nova.goto(`/entrar?codigo=${await mestre.codigo()}`);
  await nova.getByLabel("Seu nome").fill("Carla");
  await nova.getByLabel("PIN (4 números)").fill("9999");
  await nova.getByRole("button", { name: "Entrar na mesa" }).click();
  await expect(nova.getByRole("alert").first()).toContainText("PIN não confere");
  await outro.close();
});
