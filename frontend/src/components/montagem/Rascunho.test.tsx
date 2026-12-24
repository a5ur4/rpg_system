// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, inject, test, vi } from "vitest";
import { ProvedorDeExplicacoes } from "@/components/Explicacao";
import type { EscolhasPersonagem, Personagem, Previa } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { falsaApi, type Pedido } from "@/teste/falsos";
import { Montagem } from "./Montagem";

const dados = inject("dados");
const catalogo = montarCatalogo(dados.regras);
const { escolhas, completo, semMagias } = dados.mago;
const pronta: Previa = { ...completo, erros: [], pendencias: [] };

function montar(doRascunho: EscolhasPersonagem, passo: string) {
  localStorage.setItem("cripta.passo.novo", passo);
  const personagem: Personagem = {
    ...dados.sessao.personagem!,
    id: "novo",
    finalizado: false,
    escolhas: doRascunho,
    derivados: null,
    estado: null,
    retratoImagemId: null,
  };
  render(
    <ProvedorDeExplicacoes catalogo={catalogo}>
      <Montagem personagem={personagem} token="t" aoSair={() => {}} />
    </ProvedorDeExplicacoes>,
  );
}

const previaDe = (previa: Previa) => (pedido: Pedido) =>
  pedido.caminho === "/api/personagens/previa" ? previa : {};

beforeEach(() => vi.stubGlobal("scrollTo", () => {}));
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

test("Habilidoso: a ferramenta marcada continua na lista e pode ser desmarcada", async () => {
  // Como o servidor: a ferramenta só está na ficha enquanto marcada.
  const { previa } = dados.habilidoso;
  falsaApi(({ caminho, corpo }) => {
    if (caminho !== "/api/personagens/previa") return {};
    const marcadas = (corpo as { escolhas: EscolhasPersonagem }).escolhas.opcoes;
    if (marcadas["habilidoso-proficiencia"]?.length) return previa;
    const derivados = previa.derivados!;
    const proficiencias = { ...derivados.proficiencias, ferramentas: [] };
    return { ...previa, derivados: { ...derivados, proficiencias } };
  });
  const usuario = userEvent.setup();
  montar(dados.habilidoso.escolhas, "pericias");
  const opcao = () => screen.queryByRole("button", { name: /Suprimentos de alquimista/ });

  // Só depois da prévia a ferramenta conta entre as que a ficha já tem.
  await screen.findByRole("option", { name: /Perícias (✓|\(falta\))/ });
  expect(opcao()?.getAttribute("aria-pressed")).toBe("true");
  await usuario.click(opcao()!);
  await waitFor(() => expect(opcao()?.getAttribute("aria-pressed")).toBe("false"));
});

test("magias: diz quantas vêm de cada lista", async () => {
  falsaApi(previaDe(semMagias));
  montar(escolhas, "magias");
  expect(await screen.findByText(/3 de Mago \+ 2 de Clérigo/)).toBeTruthy();
  expect(screen.getByText(/5 de Mago \+ 1 de Clérigo/)).toBeTruthy();
});

test("revisão sem prévia não diz que está tudo certo e explica o botão apagado", async () => {
  vi.stubGlobal("fetch", () => new Promise(() => {}));
  montar(escolhas, "revisao");
  expect(screen.queryByText(/Tudo certo/)).toBeNull();
  expect(screen.getByRole("button", { name: "Terminar a ficha" })).toHaveProperty(
    "disabled",
    true,
  );
  expect(screen.getByText(/Esperando o computador do mestre/)).toBeTruthy();
});

test("mudança recusada: mostra o motivo e o que não foi salvo, e não deixa terminar", async () => {
  const pedidos: string[] = [];
  vi.stubGlobal("fetch", async (url: string, opcoes: RequestInit = {}) => {
    const caminho = new URL(url).pathname;
    pedidos.push(`${opcoes.method ?? "GET"} ${caminho}`);
    if (opcoes.method === "PUT") {
      return new Response(JSON.stringify({ detail: "Nome grande demais." }), { status: 422 });
    }
    return new Response(JSON.stringify(pronta), { status: 200 });
  });
  const usuario = userEvent.setup();
  montar(escolhas, "identidade");
  await usuario.type(screen.getByLabelText("Nome do personagem"), "x");

  const aviso = await screen.findByRole("alert");
  expect(aviso.textContent).toContain("Nome grande demais.");
  expect(aviso.textContent).toContain("Não foi salvo: nome");

  await usuario.selectOptions(screen.getByLabelText("Ir para o passo"), "revisao");
  expect(screen.queryByText(/Tudo certo/)).toBeNull();
  expect(screen.getByRole("button", { name: "Terminar a ficha" })).toHaveProperty(
    "disabled",
    true,
  );
  expect(pedidos).not.toContain("POST /api/personagens/novo/finalizar");
});

test("atributos: tocar no que já está escolhido não apaga a distribuição", async () => {
  falsaApi(previaDe(pronta));
  const usuario = userEvent.setup();
  montar(escolhas, "atributos");
  const inteligencia = () => screen.getByRole("combobox", { name: "Inteligência" });

  await usuario.click(screen.getByRole("button", { name: "Conjunto padrão ★" }));
  expect(inteligencia()).toHaveProperty("value", "15");
  const bonus = screen.getByRole("combobox", { name: "Recebe +2" });
  expect(bonus).toHaveProperty("value", "inteligencia");
  await usuario.click(screen.getByRole("button", { name: "+2 e +1" }));
  expect(bonus).toHaveProperty("value", "inteligencia");
});
