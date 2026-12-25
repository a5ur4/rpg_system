import { describe, expect, inject, test } from "vitest";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { escolhasVazias, magiasQueSobram, trocarAntecedente, trocarEspecie } from "./passos";
import { sugerir } from "./sugestoes";

const dados = inject("dados");
const catalogo = montarCatalogo(dados.regras);
const listas = (id: string) => catalogo.magias.get(id)!.classes;

describe("Mago com Acólito", () => {
  const { escolhas, semMagias } = dados.mago;

  test("a sugestão respeita quantas magias vêm de cada lista", () => {
    const sugerido = sugerir("magias", catalogo, escolhas, semMagias);
    const soDe = (ids: string[], lista: "mago" | "clerigo") =>
      ids.filter((id) => listas(id).includes(lista)).filter((id) => {
        const outra = lista === "mago" ? "clerigo" : "mago";
        return !listas(id).includes(outra);
      }).length;

    expect(sugerido.truques).toHaveLength(5);
    expect(soDe(sugerido.truques, "mago")).toBeLessThanOrEqual(3);
    expect(soDe(sugerido.truques, "clerigo")).toBeLessThanOrEqual(2);
    expect(sugerido.magias).toHaveLength(6);
    expect(soDe(sugerido.magias, "clerigo")).toBeLessThanOrEqual(1);
  });
});

test("a sobra considera que uma magia de duas listas pode trocar de vaga", () => {
  const vagas = [
    { lista: "mago" as const, circulo: 0, quantidade: 1, talento: null },
    { lista: "clerigo" as const, circulo: 0, quantidade: 1, talento: null },
  ];
  // Luz é das duas listas: cede a vaga de Mago ao Raio de Fogo.
  expect(magiasQueSobram(catalogo, ["luz", "raio-de-fogo"], vagas)).toEqual([]);
  expect(magiasQueSobram(catalogo, ["luz", "raio-de-fogo", "chama-sagrada"], vagas)).toEqual([
    "chama-sagrada",
  ]);
});

test("a sobra do mago: só a vaga do talento aceita magia de fora do grimório", () => {
  const vagas = [
    { lista: "mago" as const, circulo: 1, quantidade: 2, talento: null },
    { lista: "mago" as const, circulo: 1, quantidade: 1, talento: "iniciado-em-magia-mago" },
  ];
  const sobram = (marcadas: string[]) =>
    magiasQueSobram(catalogo, marcadas, vagas, ["sono", "graxa"]);
  expect(sobram(["maos-flamejantes", "sono", "graxa"])).toEqual([]);
  expect(sobram(["sono", "maos-flamejantes", "onda-trovejante"])).toEqual(["onda-trovejante"]);
});

describe("trocar tira o que deixou de valer", () => {
  const guerreiro = {
    ...escolhasVazias(),
    classeId: "guerreiro",
    especieId: "humano",
    antecedenteId: "acolito",
    truques: ["chama-sagrada", "luz"],
    magias: ["bencao"],
  };

  test("antecedente sem magia", () => {
    const soldado = trocarAntecedente(catalogo, guerreiro, "soldado");
    expect(soldado.truques).toEqual([]);
    expect(soldado.magias).toEqual([]);
  });

  test("antecedente de outra lista fica só com as que ela também tem", () => {
    const sabio = trocarAntecedente(catalogo, guerreiro, "sabio");
    expect(sabio.truques).toEqual(["luz"]);
    expect(sabio.magias).toEqual([]);
  });

  test("espécie que dava o talento", () => {
    const comTalento = {
      ...guerreiro,
      antecedenteId: "soldado",
      opcoes: { "humano-talento": ["iniciado-em-magia-clerigo"] },
    };
    const orc = trocarEspecie(catalogo, comTalento, "orc");
    expect(orc.truques).toEqual([]);
    expect(orc.magias).toEqual([]);
  });

  test("o que continua valendo fica", () => {
    const mago = dados.mago.escolhas;
    const escolhido = { ...mago, truques: ["raio-de-fogo"], grimorio: ["sono"], magias: ["sono"] };
    const outro = trocarAntecedente(catalogo, escolhido, "sabio");
    expect(outro.truques).toEqual(["raio-de-fogo"]);
    expect(outro.grimorio).toEqual(["sono"]);
    expect(outro.magias).toEqual(["sono"]);
  });
});
