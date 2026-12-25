// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, inject, test, vi } from "vitest";
import { ProvedorDeExplicacoes } from "@/components/Explicacao";
import type { Personagem } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { escolhasVazias } from "@/lib/montagem/passos";
import { falsaApi } from "@/teste/falsos";
import { Montagem } from "./Montagem";

const dados = inject("dados");
const catalogo = montarCatalogo(dados.regras);

function montar(personagem: Personagem | null) {
  render(
    <ProvedorDeExplicacoes catalogo={catalogo}>
      <Montagem personagem={personagem} token="t" aoSair={() => {}} />
    </ProvedorDeExplicacoes>,
  );
}

const rascunho = (escolhas: Personagem["escolhas"]): Personagem => ({
  ...dados.sessao.personagem!,
  id: "novo",
  finalizado: false,
  escolhas,
  derivados: null,
  estado: null,
  retratoImagemId: null,
});

beforeEach(() => vi.stubGlobal("scrollTo", () => {}));
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe("herói pronto", () => {
  test("os seis aparecem e o escolhido é pedido à API", async () => {
    const pedidos = falsaApi(({ caminho }) =>
      caminho === "/api/personagens/prontos" ? dados.prontos : {},
    );
    const usuario = userEvent.setup();
    montar(null);

    await usuario.click(screen.getByRole("button", { name: "Escolher um herói pronto" }));
    expect(await screen.findAllByRole("button", { name: /^Ver / })).toHaveLength(6);
    await usuario.click(screen.getByRole("button", { name: "Ver Rhaskar" }));
    const ficha = screen.getByRole("dialog", { name: "Rhaskar" });
    expect(ficha.textContent).toContain("Espada grande: ataque +5");
    await usuario.click(within(ficha).getByRole("button", { name: "Escolher Rhaskar" }));

    await waitFor(() =>
      expect(pedidos).toContainEqual({
        metodo: "POST",
        caminho: "/api/personagens",
        corpo: { prontoId: "rhaskar" },
      }),
    );
  });
});

describe("mago do zero", () => {
  const { escolhas, semMagias, completo } = dados.mago;
  const salvos = (pedidos: ReturnType<typeof falsaApi>) =>
    pedidos.filter((p) => p.metodo === "PUT").map((p) => p.corpo as { escolhas: typeof escolhas });

  test("a escolha da classe é salva sozinha", async () => {
    const pedidos = falsaApi(({ caminho }) =>
      caminho === "/api/personagens/previa" ? semMagias : {},
    );
    const usuario = userEvent.setup();
    montar(rascunho(escolhasVazias()));

    await usuario.click(screen.getByRole("button", { name: /^Mago/ }));
    await waitFor(() => expect(salvos(pedidos).at(-1)?.escolhas.classeId).toBe("mago"));
    expect(await screen.findByTestId("gravacao")).toHaveProperty("textContent", "✓ Salvo");
  });

  test("trocar Sábio por Acólito: o contador aponta a sobra na lista de Mago", async () => {
    // As vagas que a API devolve para o mago acólito: duas listas em cada círculo.
    const vaga = (lista: "mago" | "clerigo", circulo: number, quantidade: number) => ({
      lista,
      circulo,
      quantidade,
      talento: lista === "clerigo" ? "iniciado-em-magia-clerigo" : null,
    });
    const vagasMagia = [
      vaga("mago", 0, 3),
      vaga("clerigo", 0, 2),
      vaga("mago", 1, 5),
      vaga("clerigo", 1, 1),
    ];
    falsaApi(({ caminho }) =>
      caminho === "/api/personagens/previa" ? { ...semMagias, vagasMagia } : {},
    );
    const soDeMago = (circulo: number, quantas: number) =>
      dados.regras.magias
        .filter((m) => m.circulo === circulo && m.classes.includes("mago"))
        .filter((m) => !m.classes.includes("clerigo"))
        .slice(0, quantas)
        .map((m) => m.id);
    localStorage.setItem("cripta.passo.novo", "magias");
    const usuario = userEvent.setup();
    montar(
      rascunho({
        ...escolhas,
        antecedenteId: "acolito",
        truques: soDeMago(0, 5),
        magias: soDeMago(1, 6),
      }),
    );

    const truques = await screen.findByRole("group", { name: "Truques" });
    const contador = (grupo: HTMLElement) => within(grupo).getByRole("status").textContent;
    expect(contador(truques)).toBe("5 de 5 escolhido(s) — desmarque 2 de Mago");
    expect(contador(screen.getByRole("group", { name: "Magias preparadas" }))).toBe(
      "6 de 6 escolhido(s) — desmarque 1 de Mago",
    );

    for (const marcada of within(truques).getAllByRole("button", { pressed: true }).slice(0, 2)) {
      await usuario.click(marcada);
    }
    expect(contador(truques)).toBe("3 de 5 escolhido(s)");
  });

  test("a sugestão preenche as magias e a ficha é finalizada", async () => {
    const pedidos = falsaApi(({ caminho, corpo }) => {
      if (caminho !== "/api/personagens/previa") return {};
      return (corpo as { escolhas: typeof escolhas }).escolhas.magias.length
        ? completo
        : semMagias;
    });
    localStorage.setItem("cripta.passo.novo", "magias");
    const usuario = userEvent.setup();
    montar(rascunho(escolhas));

    const sugerir = screen.getByRole("button", { name: "★ Usar a sugestão" });
    await waitFor(() => expect(sugerir).toHaveProperty("disabled", false));
    await usuario.click(sugerir);
    await waitFor(() => {
      const ultima = salvos(pedidos).at(-1)!.escolhas;
      expect(ultima.truques).toHaveLength(5);
      expect(ultima.grimorio).toHaveLength(8);
      expect(ultima.magias).toHaveLength(6);
    });

    await usuario.selectOptions(screen.getByLabelText("Ir para o passo"), "revisao");
    const terminar = screen.getByRole("button", { name: "Terminar a ficha" });
    await waitFor(() => expect(terminar).toHaveProperty("disabled", false));
    await usuario.click(terminar);
    await usuario.click(screen.getByRole("button", { name: "Terminar" }));
    await waitFor(() =>
      expect(pedidos.map((p) => `${p.metodo} ${p.caminho}`)).toContain(
        "POST /api/personagens/novo/finalizar",
      ),
    );
  });
});
