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
        // Todas no grimório: a sobra é só de lista.
        grimorio: soDeMago(1, 6),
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

  test("Sábio: preparar magias de fora do grimório tem saída", async () => {
    // Iniciado em Magia (Mago): as vagas da classe e do talento são da mesma lista.
    const vaga = (circulo: number, quantidade: number, talento: string | null = null) => ({
      lista: "mago" as const,
      circulo,
      quantidade,
      talento,
    });
    const talento = "iniciado-em-magia-mago";
    const vagasMagia = [vaga(0, 3), vaga(0, 2, talento), vaga(1, 5), vaga(1, 1, talento)];
    falsaApi(({ caminho }) =>
      caminho === "/api/personagens/previa" ? { ...semMagias, vagasMagia } : {},
    );
    localStorage.setItem("cripta.passo.novo", "magias");
    const usuario = userEvent.setup();
    montar(
      rascunho({
        ...escolhas,
        antecedenteId: "sabio",
        grimorio: [
          "misseis-magicos",
          "armadura-arcana",
          "escudo-arcano",
          "sono",
          "detectar-magia",
          "queda-suave",
          "vida-falsa",
          "graxa",
        ],
        magias: [
          "misseis-magicos",
          "escudo-arcano",
          "sono",
          "maos-flamejantes",
          "onda-trovejante",
          "orbe-cromatico",
        ],
      }),
    );

    const preparadas = await screen.findByRole("group", { name: "Magias preparadas" });
    const contador = () => within(preparadas).getByRole("status").textContent;
    const botao = (nome: string) =>
      within(preparadas).getByRole("button", { name: new RegExp(`^${nome}`) });
    await waitFor(() =>
      expect(contador()).toBe(
        "6 de 6 escolhido(s) — desmarque 2 fora do grimório (Onda Trovejante e Orbe Cromático)",
      ),
    );
    expect(screen.getByText(/vêm do seu grimório\. De fora dele, só 1:/)).toBeTruthy();
    expect(botao("Sono").textContent).toContain("(no grimório)");
    expect(botao("Onda Trovejante").textContent).toContain("(fora do grimório)");

    for (const nome of ["Onda Trovejante", "Orbe Cromático", "Armadura Arcana", "Graxa"]) {
      await usuario.click(botao(nome));
    }
    expect(contador()).toBe("6 de 6 escolhido(s) ✓");

    // Tirar do grimório uma magia já preparada também é sobra: a vaga de fora está ocupada.
    const livro = screen.getByRole("group", { name: "Grimório (o seu livro)" });
    await usuario.click(within(livro).getByRole("button", { name: /^Graxa/ }));
    expect(contador()).toBe("6 de 6 escolhido(s) — desmarque 1 fora do grimório (Graxa)");
  });

  test("mago acólito: a magia de clérigo que sobra não é \"fora do grimório\"", async () => {
    const vaga = (lista: "mago" | "clerigo", circulo: number, quantidade: number) => ({
      lista,
      circulo,
      quantidade,
      talento: lista === "clerigo" ? "iniciado-em-magia-clerigo" : null,
    });
    const vagasMagia = [vaga("mago", 0, 3), vaga("clerigo", 0, 2), vaga("mago", 1, 5), vaga("clerigo", 1, 1)];
    falsaApi(({ caminho }) =>
      caminho === "/api/personagens/previa" ? { ...semMagias, vagasMagia } : {},
    );
    localStorage.setItem("cripta.passo.novo", "magias");
    const usuario = userEvent.setup();
    const noLivro = ["misseis-magicos", "escudo-arcano", "sono", "graxa"];
    montar(
      rascunho({
        ...escolhas,
        antecedenteId: "acolito",
        grimorio: [...noLivro, "armadura-arcana", "queda-suave"],
        magias: [...noLivro, "curar-ferimentos", "bencao"],
      }),
    );

    const preparadas = await screen.findByRole("group", { name: "Magias preparadas" });
    const contador = () => within(preparadas).getByRole("status").textContent;
    const botao = (nome: string) =>
      within(preparadas).getByRole("button", { name: new RegExp(`^${nome}`) });
    await waitFor(() =>
      expect(contador()).toBe("6 de 6 escolhido(s) — desmarque 1 de Clérigo (Bênção)"),
    );
    // Magia de outra lista não tem a ver com o grimório.
    expect(botao("Bênção").textContent).toContain("(Clérigo)");
    expect(botao("Sono").textContent).toContain("no grimório");

    await usuario.click(botao("Bênção"));
    expect(contador()).toBe("5 de 6 escolhido(s)");

    // As duas sobras juntas: cada uma diz de onde é.
    await usuario.click(botao("Bênção"));
    await usuario.click(botao("Graxa"));
    await usuario.click(within(screen.getByRole("group", { name: "Grimório (o seu livro)" })).getByRole("button", { name: /^Sono/ }));
    expect(contador()).toBe(
      "5 de 6 escolhido(s) — desmarque 1 fora do grimório (Sono) e 1 de Clérigo (Bênção)",
    );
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
