import { describe, expect, it } from "vitest";
import type { CombatenteMestre } from "@/lib/api/tipos";
import { estadoDe, relogio, tipoDeDano } from "@/lib/combate";
import { retangulo } from "@/components/mestre/Mapa";
import { daFila } from "@/components/mestre/Imagens";
import { slug } from "@/components/mestre/Criaturas";
import { paragrafosDasNotas, roteiroDaSala, secoesDoRoteiro } from "./textos";

const combatente = (mudanca: Partial<CombatenteMestre>) =>
  ({ pvAtual: 45, pvMaximo: 45, melhorEstadoPublico: null, ...mudanca }) as CombatenteMestre;

describe("estado que as telas veem", () => {
  it("acompanha os PV", () => {
    expect(estadoDe(combatente({}))).toBe("ileso");
    expect(estadoDe(combatente({ pvAtual: 44 }))).toBe("ferido");
    expect(estadoDe(combatente({ pvAtual: 22 }))).toBe("muito-ferido");
    expect(estadoDe(combatente({ pvAtual: 0 }))).toBe("derrotado");
  });

  it("não melhora depois da troca de bloco", () => {
    expect(estadoDe(combatente({ melhorEstadoPublico: "muito-ferido" }))).toBe("muito-ferido");
  });
});

describe("textos curtos", () => {
  it("tempo e tipo de dano", () => {
    expect(relogio(754)).toBe("12:34");
    expect(relogio(3909)).toBe("1:05:09");
    expect(tipoDeDano("veneno")).toBe("veneno");
  });

  it("notas cortadas nos assuntos em maiúsculas", () => {
    const partes = paragrafosDasNotas(
      "Ele acorda devagar. MEDALHÃO: enfraquece o cavaleiro. SE DOIS PERSONAGENS CAÍREM: pare.",
    );
    expect(partes.map((p) => p.titulo)).toEqual(["", "MEDALHÃO", "SE DOIS PERSONAGENS CAÍREM"]);
  });

  it("acha a parte do roteiro pelo texto de leitura", () => {
    const secoes = secoesDoRoteiro(
      "# T\n\n## Capela\n\n> Quatro estátuas olham\n> para o altar.\n\n## Finais\n\nx\n",
    );
    expect(roteiroDaSala(secoes, "Quatro estátuas olham para o altar.", false)).toHaveLength(1);
    expect(
      roteiroDaSala(secoes, "Quatro estátuas olham para o altar.", true).map((s) => s.titulo),
    ).toEqual(["Capela", "Finais"]);
  });
});

describe("preparação", () => {
  it("arquivo com o id de uma imagem esperada já vem preenchido", () => {
    const esperadas = [
      { id: "cenario-capela", titulo: "A capela", tipo: "cenario" as const, enviada: false },
    ];
    expect(daFila("Cenario-Capela.png", esperadas).titulo).toBe("A capela");
    expect(daFila("foto_do-salao.jpg", esperadas)).toMatchObject({
      id: "",
      titulo: "foto do salao",
    });
  });

  it("id de criatura sem acento e área do mapa dentro da imagem", () => {
    expect(slug("Goblin Ancião!")).toBe("goblin-anciao");
    expect(retangulo({ x: 0.8, y: 1.4 }, { x: 0.2, y: 0.5 })).toEqual({
      x: 0.2,
      y: 0.5,
      largura: expect.closeTo(0.6),
      altura: 0.5,
    });
    expect(retangulo({ x: 0.5, y: 0.5 }, { x: 0.505, y: 0.9 })).toBeNull();
  });
});

