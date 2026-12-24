import { expect, inject, test } from "vitest";
import { montarCatalogo } from "./catalogo";
import { CUSTOS } from "./custos";

const catalogo = montarCatalogo(inject("dados").regras);

test("toda característica das regras tem o seu lugar no turno", () => {
  const faltam = [...catalogo.caracteristicas.keys()].filter((id) => !(id in CUSTOS));
  expect(faltam).toEqual([]);
});
