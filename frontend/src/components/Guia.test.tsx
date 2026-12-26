// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, expect, test } from "vitest";
import { Guia } from "./Guia";

afterEach(cleanup);

// Direto do NOTICE.md, para a tela não depender só da cópia em lib/guia.ts.
const [, atribuicao, aviso] = readFileSync(join(__dirname, "../../../NOTICE.md"), "utf8")
  .split(/\n\s*\n/)
  .map((paragrafo) => paragrafo.trim());

test("no fim vêm a atribuição, palavra por palavra, e o aviso de material não oficial", () => {
  const { container } = render(<Guia />);
  const rodape = screen.getByRole("contentinfo");
  expect(container.firstElementChild!.lastElementChild).toBe(rodape);
  expect([...rodape.querySelectorAll("p")].map((p) => p.textContent)).toEqual([atribuicao, aviso]);
  expect(aviso).toContain("não oficial");
  // O ponto final da frase fica fora do endereço.
  expect(
    within(rodape)
      .getAllByRole("link")
      .map((a) => a.getAttribute("href")),
  ).toEqual([
    "https://www.dndbeyond.com/srd",
    "https://creativecommons.org/licenses/by/4.0/legalcode",
  ]);
});
