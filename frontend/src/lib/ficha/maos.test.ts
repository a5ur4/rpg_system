import { expect, inject, test } from "vitest";
import { montarCatalogo } from "./catalogo";
import { guardarParaOEscudo, maosDemais } from "./maos";

const catalogo = montarCatalogo(inject("dados").regras);
const item = (itemId: string, equipado = true) => ({
  itemId,
  nome: itemId,
  quantidade: 1,
  equipado,
});

test("espada curta e arco curto marcados juntos não cabem nas mãos ao mesmo tempo", () => {
  expect(maosDemais(catalogo, [item("espada-curta"), item("arco-curto")])).toBe(true);
  expect(maosDemais(catalogo, [item("maca"), item("escudo")])).toBe(false);
});

test("pegar o escudo guarda o que a outra mão não segura", () => {
  const nomes = (ids: string[]) =>
    guardarParaOEscudo(
      catalogo,
      ids.map((id) => item(id)),
    ).map((i) => i.itemId);
  expect(nomes(["espada-grande"])).toEqual(["espada-grande"]);
  expect(nomes(["espada-curta", "adaga"])).toEqual(["adaga"]);
  expect(nomes(["maca"])).toEqual([]);
});
