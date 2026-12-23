"""Quantidades e referências cruzadas das regras em `content/rules` (SRD 5.2.1)."""

import pytest

from app.config import RAIZ
from app.content.carregar import carregar_conteudo

CLASSES = {"barbaro", "clerigo", "guerreiro", "ladino", "mago", "patrulheiro"}
ESPECIES = {
    "anao",
    "draconato",
    "elfo",
    "gnomo",
    "golias",
    "halfling",
    "humano",
    "orc",
    "tiferino",
}
ANTECEDENTES = {"acolito", "criminoso", "sabio", "soldado"}
TALENTOS_ORIGEM = {
    "alerta",
    "atacante-selvagem",
    "habilidoso",
    "iniciado-em-magia-clerigo",
    "iniciado-em-magia-druida",
    "iniciado-em-magia-mago",
}
ESTILOS_DE_LUTA = {"arqueria", "defesa", "luta-com-armas-grandes", "luta-com-duas-armas"}
# p. 93 e 94: cada variante de kit de jogo e de instrumento é uma proficiência separada
FERRAMENTAS = {
    "suprimentos-de-alquimista",
    "suprimentos-de-cervejeiro",
    "suprimentos-de-caligrafo",
    "ferramentas-de-carpinteiro",
    "ferramentas-de-cartografo",
    "ferramentas-de-sapateiro",
    "utensilios-de-cozinheiro",
    "ferramentas-de-vidreiro",
    "ferramentas-de-joalheiro",
    "ferramentas-de-coureiro",
    "ferramentas-de-pedreiro",
    "suprimentos-de-pintor",
    "ferramentas-de-oleiro",
    "ferramentas-de-ferreiro",
    "ferramentas-de-funileiro",
    "ferramentas-de-tecelao",
    "ferramentas-de-entalhador",
    "kit-de-disfarce",
    "kit-de-falsificacao",
    "kit-de-herbalismo",
    "ferramentas-de-navegador",
    "kit-de-envenenador",
    "ferramentas-de-ladrao",
    "kit-de-jogo-dados",
    "kit-de-jogo-xadrez-dragao",
    "kit-de-jogo-baralho",
    "kit-de-jogo-aposta-dos-tres-dragoes",
    "gaita-de-foles",
    "tambor",
    "dulcimer",
    "flauta",
    "trompa",
    "alaude",
    "lira",
    "flauta-de-pa",
    "charamela",
    "viola",
}
# lista -> (truques, magias de 1º círculo), como nas listas das p. 38, 44, 60 e 79
MAGIAS_POR_LISTA = {
    "clerigo": (7, 15),
    "druida": (11, 18),
    "mago": (15, 30),
    "patrulheiro": (0, 13),
}


@pytest.fixture(scope="module")
def regras():
    conteudo, problemas = carregar_conteudo(RAIZ / "content")
    assert problemas == []
    return conteudo


def por_id(regras, colecao):
    return {objeto.id: objeto for objeto in regras.objetos(colecao)}


def donos_de_escolhas(regras):
    """Traços de espécie, características de classe e talentos."""
    for especie in regras.objetos("especies"):
        yield from especie.tracos
    for classe in regras.objetos("classes"):
        for nivel in classe.niveis:
            yield from nivel.caracteristicas
    yield from regras.objetos("talentos")


def grupos(regras):
    for dono in donos_de_escolhas(regras):
        yield from dono.escolhas


def test_quantidades(regras):
    assert set(por_id(regras, "classes")) == CLASSES
    assert set(por_id(regras, "especies")) == ESPECIES
    assert set(por_id(regras, "antecedentes")) == ANTECEDENTES
    talentos = regras.objetos("talentos")
    assert {t.id for t in talentos if t.categoria == "origem"} == TALENTOS_ORIGEM
    assert {t.id for t in talentos if t.categoria == "estilo-de-luta"} == ESTILOS_DE_LUTA
    contagem = {"pericias": 18, "condicoes": 15, "maestrias": 8, "armas": 38, "armaduras": 13}
    for colecao, total in contagem.items():
        assert len(regras.objetos(colecao)) == total, colecao


def test_toda_entrada_tem_nome_original_pagina_e_texto(regras):
    entradas = [
        objeto
        for colecao, lista in regras.colecoes.items()
        if colecao
        in {
            "especies",
            "classes",
            "antecedentes",
            "talentos",
            "pericias",
            "magias",
            "armas",
            "armaduras",
            "itens",
            "condicoes",
            "maestrias",
            "glossario",
        }
        for objeto in (entrada.objeto for entrada in lista)
    ]
    entradas += list(donos_de_escolhas(regras))
    entradas += [opcao for grupo in grupos(regras) for opcao in grupo.opcoes]
    for entrada in entradas:
        assert entrada.nome_original and entrada.pagina_srd, entrada.id
        textos = f"{getattr(entrada, 'resumo', '')} {getattr(entrada, 'descricao', '')}"
        assert "Exemplo mínimo" not in textos, entrada.id


def test_classes_completas_nos_niveis_1_e_2(regras):
    for classe in regras.objetos("classes"):
        assert [n.nivel for n in classe.niveis] == [1, 2], classe.id
        assert all(n.caracteristicas for n in classe.niveis), classe.id
        assert {o.id for o in classe.equipamento_inicial} >= {"a", "b"}, classe.id
        assert classe.pericias.quantidade <= len(classe.pericias.opcoes), classe.id


@pytest.mark.parametrize(
    ("classe_id", "esperado"),
    [
        # (truques, preparadas, espaços, grimório) nos níveis 1 e 2
        ("barbaro", [(0, 0, 0, 0), (0, 0, 0, 0)]),
        ("clerigo", [(3, 4, 2, 0), (3, 5, 3, 0)]),
        ("guerreiro", [(0, 0, 0, 0), (0, 0, 0, 0)]),
        ("ladino", [(0, 0, 0, 0), (0, 0, 0, 0)]),
        ("mago", [(3, 4, 2, 6), (3, 5, 3, 8)]),
        ("patrulheiro", [(0, 2, 2, 0), (0, 3, 2, 0)]),
    ],
)
def test_progressao_de_magia(regras, classe_id, esperado):
    niveis = por_id(regras, "classes")[classe_id].niveis
    obtido = [
        (
            n.truques,
            n.magias_preparadas,
            sum(e.total for e in n.espacos_magia),
            n.magias_grimorio,
        )
        for n in niveis
    ]
    assert obtido == esperado


def test_maestrias_de_arma_por_classe(regras):
    obtido = {c.id: [n.maestrias_arma for n in c.niveis] for c in regras.objetos("classes")}
    assert obtido == {
        "barbaro": [2, 2],
        "clerigo": [0, 0],
        "guerreiro": [3, 3],
        "ladino": [2, 2],
        "mago": [0, 0],
        "patrulheiro": [2, 2],
    }


def test_listas_de_magia(regras):
    magias = regras.objetos("magias")
    assert all(m.circulo in (0, 1) and m.classes for m in magias)
    for lista, esperado in MAGIAS_POR_LISTA.items():
        circulos = [m.circulo for m in magias if lista in m.classes]
        assert (circulos.count(0), circulos.count(1)) == esperado, lista


def test_cada_antecedente_usa_um_talento_de_origem(regras):
    for antecedente in regras.objetos("antecedentes"):
        assert antecedente.talento_id in TALENTOS_ORIGEM
        assert len(set(antecedente.pericias)) == 2
        assert [o.id for o in antecedente.equipamento] == ["a", "b"]
        assert antecedente.equipamento[1].pecas_de_ouro == 50


def test_grupos_de_escolha_apontam_para_entradas_certas(regras):
    """A validação de conteúdo não confere ids de opções; a convenção é conferida aqui."""
    pericias = set(por_id(regras, "pericias"))
    talentos = set(por_id(regras, "talentos"))
    todos = list(grupos(regras))
    ids = [g.id for g in todos]
    assert len(ids) == len(set(ids))
    for grupo in todos:
        opcoes = [o.id for o in grupo.opcoes]
        assert len(opcoes) == len(set(opcoes)) >= grupo.quantidade, grupo.id
        if grupo.id.endswith(("-pericia", "-especializacao")):
            assert set(opcoes) <= pericias, grupo.id
        elif grupo.id.endswith("-talento"):
            assert set(opcoes) <= talentos, grupo.id
        elif grupo.id.endswith("-estilo"):
            assert set(opcoes) - {"guerreiro-druidico"} == ESTILOS_DE_LUTA, grupo.id


def test_habilidoso_aceita_pericias_e_ferramentas(regras):
    """SRD p. 87: qualquer combinação de três perícias ou ferramentas."""
    [grupo] = por_id(regras, "talentos")["habilidoso"].escolhas
    assert (grupo.id, grupo.quantidade) == ("habilidoso-proficiencia", 3)
    pericias = set(por_id(regras, "pericias"))
    assert {o.id for o in grupo.opcoes} == pericias | FERRAMENTAS
    termos = {(t.nome_original, t.nome) for t in regras.objetos("glossario")}
    itens = por_id(regras, "itens")
    for opcao in grupo.opcoes:
        if opcao.id in FERRAMENTAS:
            assert (opcao.nome_original, opcao.nome) in termos, opcao.id
            if opcao.id in itens:
                assert opcao.nome == itens[opcao.id].nome


def test_toda_maestria_e_usada(regras):
    usadas = {arma.maestria_id for arma in regras.objetos("armas")}
    assert usadas == set(por_id(regras, "maestrias"))


def test_metodos_de_atributos(regras):
    [metodos] = regras.objetos("atributos")
    assert metodos.conjunto_padrao == [15, 14, 13, 12, 10, 8]
    assert metodos.compra_pontos.pontos == 27
    assert metodos.compra_pontos.custos == {
        8: 0,
        9: 1,
        10: 2,
        11: 3,
        12: 4,
        13: 5,
        14: 7,
        15: 9,
    }
    assert (metodos.rolagem.quantidade, metodos.rolagem.dado) == (4, "d6")
    assert metodos.rolagem.descartar_menores == 1
    assert sorted(s.classe_id for s in metodos.sugestoes) == sorted(CLASSES)
    for sugestao in metodos.sugestoes:
        valores = sorted(sugestao.atributos.model_dump().values(), reverse=True)
        assert valores == metodos.conjunto_padrao, sugestao.classe_id


def test_guia_do_jogador_cabe_em_4_paginas():
    # 4 páginas A4 a 11 pt comportam cerca de 1.800 palavras com as tabelas do guia.
    palavras = (RAIZ / "docs" / "guia-do-jogador.md").read_text(encoding="utf-8").split()
    assert len(palavras) <= 1800
