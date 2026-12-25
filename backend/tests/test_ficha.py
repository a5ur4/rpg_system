"""Cálculo da ficha. Os valores esperados foram calculados à mão pelo SRD 5.2.1."""

import itertools
import json

import pytest

from app.config import RAIZ
from app.ficha.calculo import Catalogo, calcular
from app.schemas.personagem import EscolhasPersonagem
from fichas import FICHAS, escolhas_completas, outros_atributos

CATALOGO = Catalogo.de_pasta(RAIZ / "content")


def calcular_dados(dados: dict):
    return calcular(EscolhasPersonagem.model_validate(dados), CATALOGO)


def ficha(nome: str, **mudancas) -> dict:
    dados = dict(FICHAS[nome])
    opcoes = dados["opcoes"] | mudancas.pop("opcoes", {})
    return dados | mudancas | {"opcoes": opcoes}


def limpa(nome: str, **mudancas):
    resultado = calcular_dados(ficha(nome, **mudancas))
    assert (resultado.erros, resultado.pendencias) == ([], [])
    return resultado


def ataques(derivados) -> list[tuple[str, int, str]]:
    return [(a.nome, a.bonus, a.dano) for a in derivados.ataques]


def usos(derivados) -> list[tuple[str, int, str, int | None]]:
    return [
        (u.id, u.maximo, u.recupera.value, u.recupera_no_descanso_curto) for u in derivados.usos
    ]


def numeros(derivados) -> tuple:
    return (
        derivados.pv_maximo,
        derivados.ca,
        derivados.iniciativa,
        derivados.deslocamento_metros,
        derivados.percepcao_passiva,
    )


def nao_nulas(valores) -> dict[str, int]:
    return {k: v for k, v in valores.model_dump().items() if v}


def test_barbaro_anao_soldado():
    r = limpa("barbaro")
    d = r.derivados
    assert d.atributos.model_dump() == {
        "forca": 17,
        "destreza": 14,
        "constituicao": 16,
        "inteligencia": 8,
        "sabedoria": 10,
        "carisma": 8,
    }
    assert d.bonus_proficiencia == 2
    # PV 12+3 e 7+3, mais 2 da Robustez Anã; CA 10+2+3 sem armadura.
    assert numeros(d) == (27, 15, 2, 9, 12)
    assert nao_nulas(d.salvaguardas) == {
        "forca": 5,
        "destreza": 2,
        "constituicao": 5,
        "inteligencia": -1,
        "carisma": -1,
    }
    assert [d.pericias[p] for p in ("atletismo", "intimidacao", "percepcao")] == [5, 1, 2]
    assert ataques(d) == [
        ("Machado grande", 5, "1d12+3"),
        ("Machadinha", 5, "1d6+3"),
        ("Lança", 5, "1d6+3"),
        ("Arco curto", 4, "1d6+2"),
    ]
    assert d.conjuracao is None and d.espacos_magia == []
    assert usos(d) == [
        ("barbaro-furia", 2, "descanso-longo", 1),
        ("anao-ligacao-com-pedra", 2, "descanso-longo", None),
    ]
    assert "Kit de jogo: dados" in d.proficiencias.ferramentas
    assert r.pecas_de_ouro == 29
    assert {i.nome: i.quantidade for i in r.inventario}["Kit de jogo: dados"] == 1


def test_clerigo_gnomo_acolito():
    r = limpa("clerigo")
    d = r.derivados
    # CA: camisão 13 - 1 de Destreza + 2 do escudo.
    assert numeros(d) == (15, 14, -1, 9, 13)
    assert (d.salvaguardas.sabedoria, d.salvaguardas.carisma) == (5, 3)
    assert [d.pericias[p] for p in ("intuicao", "medicina", "persuasao", "religiao")] == [
        5,
        5,
        3,
        2,
    ]
    assert ataques(d) == [("Maça", 4, "1d6+2")]
    assert (d.conjuracao.atributo.value, d.conjuracao.cd, d.conjuracao.bonus_ataque) == (
        "sabedoria",
        13,
        5,
    )
    assert [(e.circulo, e.total) for e in d.espacos_magia] == [(1, 3)]
    assert d.magias_concedidas == ["ilusao-menor", "falar-com-animais"]
    assert usos(d) == [
        ("clerigo-canalizar-divindade", 2, "descanso-longo", 1),
        ("gnomo-do-bosque", 2, "descanso-longo", None),
        ("iniciado-em-magia-clerigo", 1, "descanso-longo", None),
    ]
    assert d.usos[-1].nome == "Curar Ferimentos sem gastar espaço"
    assert "Armaduras pesadas" in d.proficiencias.armaduras
    assert r.pecas_de_ouro == 15


def test_guerreiro_golias_criminoso():
    r = limpa("guerreiro")
    d = r.derivados
    # CA: cota de malha 16 + 1 do estilo Defesa; iniciativa +1 e +2 de Alerta.
    assert numeros(d) == (22, 17, 3, 10.5, 13)
    assert (d.salvaguardas.forca, d.salvaguardas.constituicao) == (5, 5)
    assert d.pericias["atletismo"] == 5 and d.pericias["furtividade"] == 3
    assert ataques(d) == [
        ("Espada grande", 5, "2d6+3"),
        ("Mangual", 5, "1d8+3"),
        ("Azagaia", 5, "1d6+3"),
        ("Adaga", 5, "1d4+3"),
    ]
    assert usos(d) == [
        ("guerreiro-retomar-o-folego", 2, "descanso-longo", 1),
        ("guerreiro-surto-de-acao", 1, "descanso-curto", None),
        ("golias-ancestralidade-gigante", 2, "descanso-longo", None),
    ]
    assert r.pecas_de_ouro == 20


def test_ladino_tiferino_sabio():
    r = limpa("ladino")
    d = r.derivados
    assert numeros(d) == (17, 13, 2, 9, 15)
    assert (d.salvaguardas.destreza, d.salvaguardas.inteligencia) == (4, 4)
    assert [d.pericias[p] for p in ("furtividade", "percepcao", "arcanismo")] == [6, 5, 4]
    assert ataques(d) == [
        ("Adaga", 4, "1d4+2"),
        ("Espada curta", 4, "1d6+2"),
        ("Arco curto", 4, "1d6+2"),
        ("Bordão", 1, "1d6-1"),
    ]
    assert (d.conjuracao.atributo.value, d.conjuracao.cd) == ("inteligencia", 12)
    assert [(c.atributo.value, c.cd, c.bonus_ataque) for c in d.outras_conjuracoes] == [
        ("carisma", 10, 2)
    ]
    assert sorted(d.magias_concedidas) == ["raio-de-fogo", "taumaturgia"]
    assert d.proficiencias.especializacoes == ["furtividade", "percepcao"]
    assert r.pecas_de_ouro == 16


def test_mago_elfo_acolito():
    r = limpa("mago")
    d = r.derivados
    assert numeros(d) == (12, 12, 2, 9, 13)
    assert (d.salvaguardas.inteligencia, d.salvaguardas.sabedoria) == (5, 3)
    assert [d.pericias[p] for p in ("arcanismo", "investigacao", "religiao")] == [7, 5, 5]
    assert ataques(d) == [("Adaga", 4, "1d4+2"), ("Bordão", 1, "1d6-1")]
    assert (d.conjuracao.atributo.value, d.conjuracao.cd, d.conjuracao.bonus_ataque) == (
        "inteligencia",
        13,
        5,
    )
    assert [(c.atributo.value, c.cd) for c in d.outras_conjuracoes] == [("sabedoria", 11)]
    assert [(e.circulo, e.total) for e in d.espacos_magia] == [(1, 3)]
    assert usos(d) == [
        ("mago-recuperacao-arcana", 1, "descanso-longo", None),
        ("iniciado-em-magia-clerigo", 1, "descanso-longo", None),
    ]


def test_patrulheiro_draconato_criminoso():
    r = limpa("patrulheiro")
    d = r.derivados
    assert numeros(d) == (20, 15, 5, 9, 16)
    assert (d.salvaguardas.forca, d.salvaguardas.destreza) == (2, 5)
    assert ataques(d) == [
        ("Cimitarra", 5, "1d6+3"),
        ("Espada curta", 5, "1d6+3"),
        ("Arco longo", 5, "1d8+3"),
        ("Adaga", 5, "1d4+3"),
    ]
    assert (d.conjuracao.cd, d.conjuracao.bonus_ataque) == (12, 4)
    assert [(e.circulo, e.total) for e in d.espacos_magia] == [(1, 2)]
    assert d.magias_concedidas == ["marca-do-cacador"]
    assert usos(d) == [
        ("patrulheiro-inimigo-favorito", 2, "descanso-longo", None),
        ("draconato-sopro", 2, "descanso-longo", None),
    ]
    assert d.usos[0].nome == "Marca do Caçador sem gastar espaço"


def test_nivel_1_humano_com_arqueria_e_habilidoso():
    r = limpa("guerreiro-nivel-1")
    d = r.derivados
    assert numeros(d) == (13, 14, 2, 9, 11)
    # Arco longo: +2 de Destreza, +2 de proficiência e +2 de Arqueria.
    assert ("Arco longo", 6, "1d8+2") in ataques(d)
    assert ("Cimitarra", 4, "1d6+2") in ataques(d)
    assert [u.id for u in d.usos] == ["guerreiro-retomar-o-folego", "iniciado-em-magia-mago"]
    assert "Kit de herbalismo" in d.proficiencias.ferramentas


def test_guerreiro_fraco_de_cota_de_malha_perde_deslocamento():
    atributos = dict(FICHAS["guerreiro"]["atributosBase"], forca=10)
    assert limpa("guerreiro", atributosBase=atributos).derivados.deslocamento_metros == 7.5


def test_rascunho_vazio_so_tem_pendencias():
    r = calcular_dados({})
    assert r.erros == [] and r.derivados is None
    campos = {p.campo for p in r.pendencias}
    assert {"nome", "especieId", "classeId", "antecedenteId", "metodoAtributos"} <= campos


def test_rascunho_sem_classe_nao_acusa_o_que_depende_dela():
    r = calcular_dados({"truques": ["luz"], "maestriasArma": ["adaga"], "magias": ["sono"]})
    assert r.erros == []


ILEGAIS = {
    "compra-acima-de-27": (
        "barbaro",
        {
            "atributosBase": dict.fromkeys(
                ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"], 15
            )
        },
        "atributosBase",
        "27 pontos",
    ),
    "conjunto-padrao-repetido": (
        "clerigo",
        {
            "atributosBase": dict.fromkeys(
                ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"], 15
            )
        },
        "atributosBase",
        "conjunto padrão",
    ),
    "bonus-fora-do-antecedente": (
        "barbaro",
        {"bonusAntecedente": {"carisma": 2, "forca": 1}},
        "bonusAntecedente",
        "Carisma",
    ),
    "bonus-de-3": ("barbaro", {"bonusAntecedente": {"forca": 3}}, "bonusAntecedente", "+2 e +1"),
    "pericia-fora-da-classe": (
        "barbaro",
        {"pericias": ["arcanismo", "percepcao"]},
        "pericias",
        "Arcanismo",
    ),
    "pericia-do-antecedente": (
        "barbaro",
        {"pericias": ["atletismo", "percepcao"]},
        "pericias",
        "antecedente",
    ),
    "maestria-a-distancia": (
        "barbaro",
        {"maestriasArma": ["arco-curto", "machadinha"]},
        "maestriasArma",
        "corpo a corpo",
    ),
    "equipamento-inexistente": (
        "barbaro",
        {"equipamentoClasse": "z"},
        "equipamentoClasse",
        "não existe",
    ),
    "magia-de-outra-lista": (
        "clerigo",
        {
            "magias": [
                "misseis-magicos",
                "palavra-curativa",
                "raio-guiador",
                "escudo-da-fe",
                "comando",
                "curar-ferimentos",
            ]
        },
        "magias",
        "Mísseis Mágicos",
    ),
    "truques-demais": (
        "clerigo",
        {
            "truques": [
                "chama-sagrada",
                "orientacao",
                "luz",
                "taumaturgia",
                "remendar",
                "resistencia",
            ]
        },
        "truques",
        "não cabe",
    ),
    "preparada-fora-do-grimorio": (
        "mago",
        {
            "magias": [
                "misseis-magicos",
                "escudo-arcano",
                "armadura-arcana",
                "sono",
                "salto",
                "curar-ferimentos",
            ]
        },
        "magias",
        "Salto",
    ),
    "especializacao-sem-proficiencia": (
        "ladino",
        {"opcoes": {"ladino-especializacao": ["furtividade", "religiao"]}},
        "opcoes.ladino-especializacao",
        "Religião",
    ),
    "grupo-de-outra-classe": (
        "barbaro",
        {"opcoes": {"guerreiro-estilo": ["defesa"]}},
        "opcoes.guerreiro-estilo",
        "não se aplica",
    ),
    "talento-nao-concedido": ("barbaro", {"talentos": ["alerta"]}, "talentos", "Alerta"),
    "talento-repetido": (
        "guerreiro-nivel-1",
        {"opcoes": {"humano-talento": ["iniciado-em-magia-mago"]}},
        "opcoes.humano-talento",
        "já tem",
    ),
    "kit-inexistente": (
        "barbaro",
        {"opcoes": {"soldado-kit-de-jogo": ["kit-de-herbalismo"]}},
        "opcoes.soldado-kit-de-jogo",
        "não é uma opção",
    ),
    "tamanho-errado": ("barbaro", {"tamanho": "pequeno"}, "tamanho", "Anão"),
    "nivel-3": ("barbaro", {"nivel": 3}, "nivel", "níveis 1 e 2"),
    "especie-inexistente": ("barbaro", {"especieId": "meio-elfo"}, "especieId", "não existe"),
    "magia-sem-conjurador": ("barbaro", {"truques": ["luz"]}, "truques", "não cabe"),
    "grimorio-sem-ser-mago": ("barbaro", {"grimorio": ["sono"]}, "grimorio", "mago"),
}


@pytest.mark.parametrize(("base", "mudancas", "campo", "trecho"), ILEGAIS.values(), ids=ILEGAIS)
def test_escolha_ilegal_e_explicada(base, mudancas, campo, trecho):
    erros = calcular_dados(ficha(base, **mudancas)).erros
    assert any(e.campo == campo and trecho in e.mensagem for e in erros), erros


def test_soldado_sem_kit_fica_pendente():
    dados = ficha("barbaro")
    dados["opcoes"] = {}
    r = calcular_dados(dados)
    assert r.erros == []
    assert [p.campo for p in r.pendencias] == ["opcoes.soldado-kit-de-jogo"]


def equipados(resultado) -> set[str]:
    return {i.item_id for i in resultado.inventario if i.equipado}


def test_trespassar_avisa_dos_limites_do_segundo_golpe():
    machado = limpa("barbaro").derivados.ataques[0]
    for trecho in (
        "Uma vez por turno",
        "até 1,5 m do primeiro",
        "no seu alcance",
        "não soma o modificador de atributo (salvo se negativo)",
    ):
        assert trecho in machado.observacao


@pytest.mark.parametrize(
    "arquivo", sorted((RAIZ / "content" / "characters").glob("*.json")), ids=lambda a: a.stem
)
def test_pronto_comeca_equipado_como_no_arquivo(arquivo):
    pronto = json.loads(arquivo.read_text(encoding="utf-8"))
    r = calcular_dados(pronto["escolhas"])
    esperado = {i["itemId"] for i in pronto["estado"]["inventario"] if i.get("equipado")}
    assert equipados(r) == esperado
    assert r.derivados.ca == pronto["derivados"]["ca"]


EQUIPADOS_DO_ZERO = {
    "barbaro": {"machado-grande"},
    "clerigo": {"camisao-de-malha", "escudo", "maca", "simbolo-sagrado"},
    "guerreiro": {"cota-de-malha", "espada-grande"},
    # Ladino (+4) e patrulheiro (+5) empatam: vale a primeira arma de Maestria.
    "ladino": {"armadura-de-couro", "adaga"},
    "mago": {"adaga", "grimorio"},
    "patrulheiro": {"couro-batido", "cimitarra", "ramo-de-visco"},
}


@pytest.mark.parametrize(("nome", "esperado"), EQUIPADOS_DO_ZERO.items(), ids=EQUIPADOS_DO_ZERO)
def test_ficha_do_zero_empunha_a_arma_de_melhor_ataque(nome, esperado):
    assert equipados(limpa(nome)) == esperado


def test_com_escudo_so_empunha_arma_de_uma_mao():
    # O arco curto do soldado ataca melhor (Destreza 16), mas pede as duas mãos.
    r = calcular_dados(
        ficha(
            "clerigo",
            antecedenteId="soldado",
            atributosBase=dict(FICHAS["clerigo"]["atributosBase"], forca=8, destreza=15),
            bonusAntecedente={"destreza": 1, "forca": 2},
        )
    )
    assert max(r.derivados.ataques, key=lambda a: a.bonus).nome == "Arco curto"
    assert {"escudo", "maca"} <= equipados(r)
    assert "arco-curto" not in equipados(r)


def test_lista_de_equipados_de_outro_equipamento_e_ignorada():
    r = limpa("barbaro", equipados=["bordao", "machadinha"])
    assert equipados(r) == {"machado-grande"}


COMBINACOES = list(
    itertools.product(CATALOGO.especies, CATALOGO.classes, CATALOGO.antecedentes, (1, 2))
)


def test_cobre_todas_as_combinacoes():
    assert len(COMBINACOES) == 9 * 6 * 4 * 2
    for especie, classe, antecedente, nivel in COMBINACOES:
        dados = escolhas_completas(CATALOGO, especie, classe, antecedente, nivel)
        r = calcular_dados(dados)
        onde = (especie, classe, antecedente, nivel)
        assert (r.erros, r.pendencias) == ([], []), onde
        assert r.derivados is not None, onde


@pytest.mark.parametrize(
    ("classe", "especie", "esperado"),
    [
        ("barbaro", "tiferino", {"raio-de-fogo": "carisma", "curar-ferimentos": "inteligencia"}),
        ("clerigo", "tiferino", {"raio-de-fogo": "carisma", "curar-ferimentos": "inteligencia"}),
        ("guerreiro", "tiferino", {"raio-de-fogo": "carisma", "curar-ferimentos": "inteligencia"}),
        ("ladino", "tiferino", {"raio-de-fogo": "carisma", "curar-ferimentos": "inteligencia"}),
        ("mago", "tiferino", {"raio-de-fogo": "carisma", "curar-ferimentos": "sabedoria"}),
        (
            "patrulheiro",
            "tiferino",
            {
                "raio-de-fogo": "carisma",
                "curar-ferimentos": "inteligencia",
                "marca-do-cacador": "sabedoria",
            },
        ),
        ("barbaro", "humano", {"curar-ferimentos": "inteligencia"}),
    ],
)
def test_cada_magia_usa_o_atributo_de_quem_a_deu(classe, especie, esperado):
    dados = outros_atributos(CATALOGO, classe, especie)
    d = calcular_dados(dados).derivados
    das_magias = d.conjuracao_das_magias
    assert {m: das_magias[m].atributo.value for m in esperado} == esperado
    # Nenhuma magia da ficha fica sem número.
    assert set(das_magias) == {
        *dados["truques"],
        *dados["magias"],
        *dados["grimorio"],
        *d.magias_concedidas,
    }
    for c in das_magias.values():
        assert c.bonus_ataque == d.modificadores.model_dump()[c.atributo.value] + 2
        assert c.cd == c.bonus_ataque + 8


def test_magia_sem_atributo_escolhido_fica_sem_numero():
    dados = outros_atributos(CATALOGO, "clerigo")
    del dados["opcoes"]["tiferino-atributo"]
    del dados["opcoes"]["iniciado-em-magia-clerigo-atributo"]
    d = calcular_dados(dados).derivados
    assert "raio-de-fogo" not in d.conjuracao_das_magias
    assert "curar-ferimentos" not in d.conjuracao_das_magias
    # As da classe continuam com o número dela.
    assert d.conjuracao_das_magias[dados["magias"][0]].atributo.value == "sabedoria"


def test_quando_tudo_usa_o_principal_o_mapa_fica_de_fora():
    assert limpa("clerigo").derivados.conjuracao_das_magias is None
