// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, inject, test, vi } from "vitest";
import { ProvedorDeExplicacoes } from "@/components/Explicacao";
import type { Personagem } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import type { Enviar } from "@/lib/tempo-real/useSessao";
import { Ficha } from "./Ficha";

const dados = inject("dados");
const catalogo = montarCatalogo(dados.regras);
const iris = dados.sessao.personagem!;

afterEach(() => {
  cleanup();
  localStorage.clear();
});

function ficha(personagem: Personagem, enviar: Enviar) {
  const sessao = { ...dados.sessao, personagem };
  return (
    <ProvedorDeExplicacoes catalogo={catalogo}>
      <Ficha
        sessao={sessao}
        personagem={personagem}
        token="t"
        situacao="conectado"
        enviar={enviar}
        obter={() => sessao}
        aoSair={() => {}}
      />
    </ProvedorDeExplicacoes>
  );
}

test("gasto de magia: manda a ação e mostra o que sobrou", async () => {
  const enviar = vi.fn(async () => {});
  const usuario = userEvent.setup();
  const tela = render(ficha(iris, enviar as Enviar));

  await usuario.click(screen.getByRole("button", { name: /✨ Mísseis Mágicos/ }));
  await usuario.click(
    screen.getByRole("button", { name: "Gastar espaço de magia (restam 3)" }),
  );
  await waitFor(() =>
    expect(enviar).toHaveBeenCalledWith("personagem.espaco-magia", {
      personagemId: iris.id,
      circulo: 1,
      quantidade: 1,
    }),
  );
  expect(screen.getByRole("dialog").textContent).toContain("Gastou um espaço de magia.");
  await usuario.click(screen.getByRole("button", { name: "Fechar" }));

  // O servidor devolve a ficha com o espaço gasto.
  const gasta = {
    ...iris,
    estado: { ...iris.estado!, espacosMagiaGastos: [{ circulo: 1, gastos: 1 }] },
  };
  tela.rerender(ficha(gasta, enviar as Enviar));
  await usuario.click(screen.getByRole("button", { name: /✨ Mísseis Mágicos/ }));
  expect(screen.getByRole("button", { name: "Gastar espaço de magia (restam 2)" })).toBeTruthy();
});

test("dicas com termos tocáveis, e o erro do dado some ao trocar o modo", async () => {
  const usuario = userEvent.setup();
  render(ficha(iris, vi.fn(async () => {}) as Enviar));

  for (const [termo, titulo] of [
    ["cone", "Cone"],
    ["salvaguarda", "Salvaguarda"],
    ["CD", "CD (Classe de Dificuldade)"],
    ["reação", "Reação"],
  ]) {
    await usuario.click(screen.getByRole("button", { name: termo }));
    expect(screen.getByRole("dialog", { name: titulo })).toBeTruthy();
    await usuario.click(screen.getByRole("button", { name: "Fechar" }));
  }

  await usuario.click(screen.getAllByRole("button", { name: /^Atacar com / })[0]);
  await usuario.click(screen.getByRole("button", { name: "Registrar na mesa" }));
  expect(screen.getByText(/Digite o número que saiu/)).toBeTruthy();
  await usuario.click(screen.getByText("Vantagem"));
  expect(screen.queryByText(/Digite o número que saiu/)).toBeNull();
});

test("recusa do servidor vira um aviso, e nada é dado como feito", async () => {
  const enviar = vi.fn(async () => {
    throw new Error("Não há espaço de magia sobrando.");
  });
  const usuario = userEvent.setup();
  render(ficha(iris, enviar as Enviar));

  await usuario.click(screen.getByRole("button", { name: /✨ Mísseis Mágicos/ }));
  await usuario.click(
    screen.getByRole("button", { name: "Gastar espaço de magia (restam 3)" }),
  );
  expect((await screen.findByRole("alert")).textContent).toContain("Não há espaço de magia");
  expect(screen.getByRole("dialog").textContent).not.toContain("conjurada");
});
