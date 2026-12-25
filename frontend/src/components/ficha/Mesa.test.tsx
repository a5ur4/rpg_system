// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, inject, test, vi } from "vitest";
import { ProvedorDeExplicacoes } from "@/components/Explicacao";
import type { CombatentePublico, Personagem, SessaoJogador } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import type { Enviar } from "@/lib/tempo-real/useSessao";
import { Ficha } from "./Ficha";

const dados = inject("dados");
const catalogo = montarCatalogo(dados.regras);
const iris = dados.sessao.personagem!;
const nada = (async () => {}) as Enviar;

afterEach(() => {
  cleanup();
  localStorage.clear();
});

function com(estado: Partial<NonNullable<Personagem["estado"]>>): Personagem {
  return { ...iris, estado: { ...iris.estado!, ...estado } };
}

function arvore(personagem: Personagem, extra: Partial<SessaoJogador> = {}, enviar = nada) {
  const sessao = { ...dados.sessao, ...extra, personagem };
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

const combatente = (id: string, personagemId: string | null): CombatentePublico => ({
  id,
  personagemId,
  nome: id,
  tipo: personagemId ? "personagem" : "monstro",
  iniciativa: 10,
  aguardandoIniciativa: false,
  imagemId: null,
  estado: "ileso",
  condicoes: [],
});

/** Um goblin e a Íris; `vez` diz de quem é o turno. */
function combate(rodada: number, vez: "goblin" | "iris" | null, id = "c-iris") {
  return {
    rodada,
    turnoCombatenteId: vez === "iris" ? id : vez,
    iniciativa: rodada ? [combatente("goblin", null), combatente(id, iris.id)] : [],
  } as Partial<SessaoJogador>;
}

const dialogo = () => screen.getByRole("dialog");
const marcado = (nome: string) =>
  within(dialogo()).getByRole("button", { name: nome }).getAttribute("aria-pressed");
const abrirPericias = async (usuario: ReturnType<typeof userEvent.setup>) => {
  await usuario.click(screen.getByRole("button", { name: "Ficha" }));
  await usuario.click(screen.getByRole("button", { name: "Perícias" }));
};

describe("condições mudam a rolagem", () => {
  const aguardando = {
    ...combate(1, null),
    iniciativa: [{ ...combatente("c-iris", iris.id), aguardandoIniciativa: true }],
  };

  test("envenenada: iniciativa, ataque e perícia já abrem em desvantagem, com o motivo", async () => {
    const usuario = userEvent.setup();
    render(arvore(com({ condicoes: ["envenenado"] }), aguardando));

    await usuario.click(screen.getByRole("button", { name: /^Rolar iniciativa/ }));
    expect(marcado("Desvantagem")).toBe("true");
    expect(dialogo().textContent).toContain("Envenenado: desvantagem");
    await usuario.click(screen.getByRole("button", { name: "Fechar" }));

    await usuario.click(screen.getByRole("button", { name: "Atacar com Bordão" }));
    expect(marcado("Desvantagem")).toBe("true");
    await usuario.click(screen.getByRole("button", { name: "Fechar" }));

    await abrirPericias(usuario);
    await usuario.click(screen.getByRole("button", { name: "Rolar Arcanismo" }));
    expect(marcado("Desvantagem")).toBe("true");
    // O jogador pode mudar.
    await usuario.click(within(dialogo()).getByRole("button", { name: "Normal" }));
    expect(marcado("Normal")).toBe("true");
    expect(dialogo().textContent).toContain("Role 1d20");
    await usuario.click(screen.getByRole("button", { name: "Fechar" }));

    // Salvaguarda não é afetada pelo veneno.
    await usuario.click(screen.getByRole("button", { name: "Salvaguarda de Sabedoria" }));
    expect(marcado("Normal")).toBe("true");
  });

  test("vantagem e desvantagem juntas se anulam", async () => {
    const usuario = userEvent.setup();
    render(arvore(com({ condicoes: ["invisivel", "envenenado"] })));
    await usuario.click(screen.getByRole("button", { name: "Atacar com Bordão" }));
    expect(marcado("Normal")).toBe("true");
    expect(dialogo().textContent).toContain("se anulam");
  });

  test("contida: desvantagem na salvaguarda de Destreza; atordoada: falha sozinha", async () => {
    const usuario = userEvent.setup();
    const tela = render(arvore(com({ condicoes: ["contido"] })));
    await abrirPericias(usuario);
    await usuario.click(screen.getByRole("button", { name: "Salvaguarda de Destreza" }));
    expect(marcado("Desvantagem")).toBe("true");
    await usuario.click(screen.getByRole("button", { name: "Fechar" }));

    tela.rerender(arvore(com({ condicoes: ["atordoado"] })));
    await usuario.click(screen.getByRole("button", { name: "Salvaguarda de Destreza" }));
    expect(dialogo().textContent).toContain("falha sem rolar");
    expect(within(dialogo()).queryByLabelText("O que saiu no dado")).toBeNull();
  });

  test("exaustão tira 1,5 m por nível do movimento, sem passar de zero", () => {
    const movimento = () => screen.getByText(/^Até/).textContent;
    const exausta = (niveis: number) => com({ condicoes: Array<string>(niveis).fill("exaustao") });
    expect(iris.derivados!.deslocamentoMetros).toBe(9);

    const { rerender } = render(arvore(iris));
    expect(movimento()).toBe("Até 9 m.");
    rerender(arvore(exausta(2)));
    expect(movimento()).toBe("Até 6 m. Exaustão 2: −3 m (já está na conta).");
    rerender(arvore(exausta(7)));
    expect(movimento()).toContain("Até 0 m.");
  });

  test("exaustão desconta 2 por nível do total e do que vai para a mesa", async () => {
    const enviar = vi.fn(async () => {});
    const usuario = userEvent.setup();
    render(arvore(com({ condicoes: ["exaustao", "exaustao"] }), {}, enviar as Enviar));
    const bonus = iris.derivados!.ataques.find((a) => a.nome === "Bordão")!.bonus - 4;

    await usuario.click(screen.getByRole("button", { name: "Atacar com Bordão" }));
    await usuario.type(screen.getByLabelText("O que saiu no dado"), "10");
    expect(dialogo().textContent).toContain(`Total: ${10 + bonus}`);
    expect(dialogo().textContent).toContain("Exaustão 2");
    await usuario.click(screen.getByRole("button", { name: "Registrar na mesa" }));
    expect(enviar).toHaveBeenCalledWith(
      "dados.rolar",
      expect.objectContaining({ modificador: bonus, modo: "normal" }),
    );
  });

  test("o dado virtual de iniciativa manda o modo escolhido", async () => {
    const enviar = vi.fn(async () => {});
    const usuario = userEvent.setup();
    render(
      arvore(
        com({ condicoes: ["envenenado"] }),
        { ...aguardando, dadosVirtuais: true },
        enviar as Enviar,
      ),
    );
    await usuario.click(screen.getByRole("button", { name: /^Rolar iniciativa/ }));
    await usuario.click(screen.getByRole("button", { name: /Rolar dado virtual/ }));
    expect(enviar).toHaveBeenCalledWith("combate.iniciativa", {
      combatenteId: "c-iris",
      valor: null,
      modo: "desvantagem",
    });
  });
});

test("com 0 PV não oferece Armadura Arcana nem deixa conjurar", async () => {
  const usuario = userEvent.setup();
  const tela = render(arvore(iris));
  expect(screen.queryByRole("button", { name: /Lançar Armadura Arcana/ })).toBeTruthy();

  // Sem as condições: o mestre pode ter só acertado os PV.
  tela.rerender(arvore(com({ pvAtual: 0 })));
  expect(screen.queryByRole("button", { name: /Lançar Armadura Arcana/ })).toBeNull();
  expect(screen.queryByRole("button", { name: /✨ Mísseis Mágicos/ })).toBeNull();
  await usuario.click(screen.getByRole("button", { name: "Ficha" }));
  await usuario.click(screen.getByRole("button", { name: "Magias" }));
  await usuario.click(screen.getByRole("button", { name: /^Mísseis Mágicos/ }));
  const gastar = within(dialogo()).getByRole("button", { name: /^Gastar espaço/ });
  expect(gastar).toHaveProperty("disabled", true);
});

describe("o que já gastei na rodada", () => {
  const reacao = () => screen.getByRole("button", { name: "Reação: marcar como usada" });

  test("volta quando o meu turno começa, mesmo na mesma rodada", async () => {
    const usuario = userEvent.setup();
    const tela = render(arvore(iris, combate(1, "goblin")));
    await usuario.click(reacao());
    expect(reacao().textContent).toContain("Gasta");

    tela.rerender(arvore(iris, combate(1, "iris")));
    expect(reacao().textContent).toContain("Livre");
    // Gasta no meu turno: continua gasta até o próximo.
    await usuario.click(reacao());
    tela.rerender(arvore(iris, combate(2, "goblin")));
    expect(reacao().textContent).toContain("Gasta");
    tela.rerender(arvore(iris, combate(2, "iris")));
    expect(reacao().textContent).toContain("Livre");
  });

  test("some quando o combate termina, mesmo com a aba fechada", async () => {
    const usuario = userEvent.setup();
    const tela = render(arvore(iris, combate(1, "goblin")));
    await usuario.click(reacao());
    await usuario.click(screen.getByRole("button", { name: "Mesa" }));
    tela.rerender(arvore(iris, combate(0, null)));
    tela.rerender(arvore(iris, combate(1, "goblin", "c-outro")));
    await usuario.click(screen.getByRole("button", { name: "Agora" }));
    expect(reacao().textContent).toContain("Livre");
  });
});

test("o começo do combate é avisado em qualquer aba", async () => {
  const usuario = userEvent.setup();
  const esperando = {
    ...combate(1, null),
    iniciativa: [{ ...combatente("c-iris", iris.id), aguardandoIniciativa: true }],
  };
  render(arvore(iris, esperando));
  await usuario.click(screen.getByRole("button", { name: "Mochila" }));
  await usuario.click(screen.getByRole("button", { name: /Começou um combate/ }));
  expect(dialogo().textContent).toContain("Iniciativa");
});

test("Mísseis Mágicos: os três dardos de uma vez, sem crítico", async () => {
  const usuario = userEvent.setup();
  render(arvore(iris));
  await usuario.click(screen.getByRole("button", { name: /✨ Mísseis Mágicos/ }));
  await usuario.click(screen.getByRole("button", { name: /3 dardos \(3d4\+3/ }));
  const folha = screen.getAllByRole("dialog").at(-1)!;
  expect(folha.textContent).toContain("3d4");
  expect(folha.textContent).not.toContain("crítico");
});

test("Bom Fruto é cura, não dano", async () => {
  const usuario = userEvent.setup();
  const druida = {
    ...iris,
    escolhas: { ...iris.escolhas, magias: ["bom-fruto"] },
  };
  render(arvore(druida));
  await usuario.click(screen.getByRole("button", { name: /✨ Bom Fruto/ }));
  await usuario.click(screen.getByRole("button", { name: /Rolar cura/ }));
  const folha = screen.getAllByRole("dialog").at(-1)!;
  expect(folha.textContent).toContain("a cura é 1");
  expect(folha.textContent).not.toContain("dano");
});

test("arma que entrou na mochila durante o jogo aparece em Ataques", async () => {
  const usuario = userEvent.setup();
  const inventario = [
    ...iris.estado!.inventario,
    { itemId: "machadinha", nome: "Machadinha", quantidade: 1, equipado: false },
  ];
  render(arvore(com({ inventario })));
  await usuario.click(screen.getByRole("button", { name: "Ficha" }));
  expect(screen.getByRole("button", { name: "Atacar com Machadinha" })).toBeTruthy();
});

test("o aviso do escudo continua na tela depois de pegá-lo", async () => {
  const usuario = userEvent.setup();
  const escudo = { itemId: "escudo", nome: "Escudo", quantidade: 1, equipado: false };
  const enviar = vi.fn(async () => {});
  const tela = render(
    arvore(com({ inventario: [...iris.estado!.inventario, escudo] }), {}, enviar as Enviar),
  );
  await usuario.click(screen.getByRole("button", { name: "Mochila" }));
  await usuario.click(screen.getAllByRole("button", { name: "Pegar" }).at(-1)!);
  await waitFor(() => expect(enviar).toHaveBeenCalled());
  expect((await screen.findByRole("alert")).textContent).toContain("sem o escudo");

  tela.rerender(
    arvore(com({ inventario: [...iris.estado!.inventario, { ...escudo, equipado: true }] })),
  );
  expect(screen.getByText(/Não conta na CA da ficha/)).toBeTruthy();
});

test("ouro demais de uma vez: o app explica, sem mandar ao servidor", async () => {
  const enviar = vi.fn(async () => {});
  const usuario = userEvent.setup();
  render(arvore(iris, {}, enviar as Enviar));
  await usuario.click(screen.getByRole("button", { name: "Mochila" }));
  await usuario.type(screen.getByLabelText("Quantas peças de ouro"), "50000");
  await usuario.click(screen.getByRole("button", { name: "Ganhei" }));
  expect(screen.getByRole("alert").textContent).toContain("no máximo 9999");
  expect(enviar).not.toHaveBeenCalled();
});

test("perder PV concentrado pede a salvaguarda, com a CD", async () => {
  const concentrada = com({ concentracaoMagiaId: "bencao", pvAtual: 16 });
  const tela = render(arvore(concentrada));
  expect(screen.queryByText(/Salvaguarda de Constituição CD/)).toBeNull();
  tela.rerender(arvore(com({ concentracaoMagiaId: "bencao", pvAtual: 9 })));
  expect(screen.getByText(/CD 10/)).toBeTruthy();
  tela.rerender(
    arvore(com({ concentracaoMagiaId: "bencao", pvAtual: 9, pvTemporario: 30 })),
  );
  tela.rerender(arvore(com({ concentracaoMagiaId: "bencao", pvAtual: 9 })));
  expect(screen.getByText(/CD 15/)).toBeTruthy();
});

test("toque duplo com rede lenta manda uma vez só, e os botões ficam em espera", async () => {
  let responder = () => {};
  const enviar = vi.fn(
    () =>
      new Promise<void>((resolver) => {
        responder = resolver;
      }),
  );
  const usuario = userEvent.setup();
  render(arvore(iris, {}, enviar as Enviar));
  await usuario.click(screen.getByRole("button", { name: /^Pontos de vida/ }));
  await usuario.type(screen.getByLabelText("Quantos PV"), "3");
  const dano = screen.getByRole("button", { name: "− Dano" });
  await usuario.dblClick(dano);
  await usuario.click(screen.getByRole("button", { name: "+ Cura" }));
  expect(enviar).toHaveBeenCalledOnce();
  expect(dano).toHaveProperty("disabled", true);
  expect(dano.textContent).toBe("Enviando…");

  responder();
  await waitFor(() => expect(dano).toHaveProperty("disabled", false));
  expect(dano.textContent).toBe("− Dano");
});
