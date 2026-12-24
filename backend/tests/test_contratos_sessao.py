"""Contratos que as telas de sessão, o combate e a montagem de fichas exigem."""

import pytest
from pydantic import ValidationError

from app.schemas.criaturas import Acao, Monstro
from app.schemas.personagem import EscolhasPersonagem
from app.schemas.sessao import (
    CombatentePublico,
    DadosVirtuais,
    NpcPublico,
    NpcRevelado,
    PistaPublica,
    PistaRevelada,
    SessaoJogador,
    SessaoMestre,
    SessaoTelao,
)

IMAGEM = {"id": "img-1", "tipo": "npc", "titulo": "O coveiro", "url": "/imagens/img-1"}
MONSTRO = {"id": "c-1", "tipo": "monstro", "nome": "X", "iniciativa": 12}
CORTE = {"dano": "1d8+2", "tipoDano": "cortante"}
NECROSE = {"dano": "1d8", "tipoDano": "necrotico"}
ESPADA = {"id": "espada", "nome": "Espada necrótica", "descricao": "Corta e apodrece."}


def invalido(schema, dados):
    with pytest.raises(ValidationError):
        schema.model_validate(dados)


@pytest.mark.parametrize("estado", ["ileso", "ferido", "muito-ferido", "derrotado"])
def test_estado_aproximado_chega_a_jogador_e_telao(estado):
    combate = {"id": "s", "iniciativa": [MONSTRO | {"estado": estado}]}
    for visao in (SessaoJogador, SessaoTelao):
        assert visao.model_validate(combate).iniciativa[0].estado == estado


@pytest.mark.parametrize(
    "mudanca",
    [
        {},
        {"tipo": "npc"},
        {"estado": "quase-morto"},
        {"estado": "ferido", "pvAtual": 3},
        {"estado": "ferido", "ca": 14},
    ],
    ids=["monstro-sem-estado", "npc-sem-estado", "estado-desconhecido", "com-pv", "com-ca"],
)
def test_combatente_publico_invalido(mudanca):
    invalido(CombatentePublico, MONSTRO | mudanca)


def test_personagem_dispensa_estado():
    assert CombatentePublico.model_validate(MONSTRO | {"tipo": "personagem"}).estado is None


def test_dados_virtuais():
    assert SessaoJogador(id="s").dados_virtuais is False
    assert SessaoMestre(id="s").dados_virtuais == DadosVirtuais(todos=False, por_jogador={})
    assert SessaoJogador.model_validate({"id": "s", "dadosVirtuais": True}).dados_virtuais
    ajuste = {"todos": True, "porJogador": {"ana": False}}
    mestre = SessaoMestre.model_validate({"id": "s", "dadosVirtuais": ajuste})
    assert mestre.dados_virtuais.por_jogador == {"ana": False}


@pytest.mark.parametrize(
    ("schema", "valor"),
    [
        (SessaoJogador, {"todos": True}),
        (SessaoMestre, True),
        (SessaoMestre, {"porJogador": {"Com Espaço": True}}),
        (SessaoTelao, False),
    ],
    ids=["ajuste-no-jogador", "booleano-no-mestre", "id-invalido", "telao-nao-tem"],
)
def test_dados_virtuais_invalidos(schema, valor):
    invalido(schema, {"id": "s", "dadosVirtuais": valor})


def test_revelados_nas_visoes_publicas():
    dados = {
        "id": "s",
        "imagensReveladas": [IMAGEM],
        "pistas": [{"id": "p-1", "texto": "Há terra fresca no chão."}],
        "npcs": [{"id": "n-1", "nome": "O coveiro", "aparencia": "Curvado.", "imagem": IMAGEM}],
    }
    for visao in (SessaoJogador, SessaoTelao):
        sessao = visao.model_validate(dados)
        assert sessao.imagens_reveladas[0].url == "/imagens/img-1"
        assert sessao.pistas[0].id == "p-1"
        assert sessao.npcs[0].imagem is not None


def test_mestre_registra_o_revelado():
    mestre = SessaoMestre.model_validate(
        {
            "id": "s",
            "imagensReveladas": ["img-1"],
            "pistasReveladas": [{"id": "p-1", "pistaId": "terra-fresca"}],
            "npcsRevelados": [{"id": "n-1", "npcId": "coveiro"}],
        }
    )
    assert mestre.pistas_reveladas == [PistaRevelada(id="p-1", pista_id="terra-fresca")]
    assert mestre.npcs_revelados == [NpcRevelado(id="n-1", npc_id="coveiro")]


PISTA = {"id": "p-1", "texto": "Terra."}
NPC = {"id": "n-1", "nome": "O coveiro", "aparencia": "Curvado."}


@pytest.mark.parametrize(
    ("schema", "base", "mudanca"),
    [
        (PistaPublica, PISTA, {"comoObter": ["Procurar"]}),
        (PistaPublica, PISTA, {"essencial": True}),
        (PistaPublica, PISTA, {"pistaId": "terra-fresca"}),
        (PistaPublica, PISTA, {"salaId": "cripta-do-chefe"}),
        (NpcPublico, NPC, {"segredo": "Viu tudo"}),
        (NpcPublico, NPC, {"npcId": "traidor"}),
        (NpcPublico, NPC, {"imagemId": "img-1"}),
        (PistaRevelada, {"id": "p-1", "pistaId": "x"}, {"pistaId": None}),
        (NpcRevelado, {"id": "n-1", "npcId": "x"}, {"npcId": "Com Espaço"}),
        (SessaoMestre, {"id": "s"}, {"imagensReveladas": [IMAGEM]}),
        (SessaoJogador, {"id": "s"}, {"imagensReveladas": ["img-1"]}),
        (SessaoJogador, {"id": "s"}, {"pistasReveladas": []}),
        (SessaoTelao, {"id": "s"}, {"npcsRevelados": []}),
    ],
)
def test_revelados_invalidos(schema, base, mudanca):
    schema.model_validate(base)
    invalido(schema, base | mudanca)


@pytest.mark.parametrize("modo", ["espera", "cenario", "imagem", "mapa", "combate"])
def test_modo_do_telao(modo):
    assert SessaoTelao.model_validate({"id": "s", "modo": modo}).modo == modo
    assert SessaoMestre.model_validate({"id": "s", "modoTelao": modo}).modo_telao == modo


@pytest.mark.parametrize(
    ("schema", "dados"),
    [
        (SessaoTelao, {"modo": "video"}),
        (SessaoMestre, {"modoTelao": "video"}),
        (SessaoJogador, {"modo": "combate"}),
    ],
)
def test_modo_do_telao_invalido(schema, dados):
    invalido(schema, {"id": "s"} | dados)


@pytest.mark.parametrize("visao", [SessaoMestre, SessaoJogador, SessaoTelao])
def test_situacao_da_sessao(visao):
    assert visao(id="s").situacao == "preparacao"
    for situacao in ("preparacao", "em-andamento", "pausada", "encerrada"):
        assert visao.model_validate({"id": "s", "situacao": situacao}).situacao == situacao
    invalido(visao, {"id": "s", "situacao": "acabou"})


def test_grimorio_separado_das_preparadas():
    escolhas = EscolhasPersonagem.model_validate(
        {"magias": ["sono"], "grimorio": ["sono", "escudo-arcano"]}
    )
    assert (escolhas.magias, escolhas.grimorio) == (["sono"], ["sono", "escudo-arcano"])
    assert EscolhasPersonagem().grimorio == []
    invalido(EscolhasPersonagem, {"grimorio": ["Com Espaço"]})


def test_acao_com_mais_de_um_dano():
    acao = Acao.model_validate(ESPADA | {"danos": [CORTE, NECROSE]})
    assert [d.tipo_dano for d in acao.danos] == ["cortante", "necrotico"]


@pytest.mark.parametrize(
    "mudanca",
    [
        {"danos": [{"dano": "1d8"}]},
        {"danos": [{"tipoDano": "fogo"}]},
        {"danos": [CORTE | {"tipoDano": "sombrio"}]},
        {"dano": "1d8", "tipoDano": "fogo"},
    ],
    ids=["sem-tipo", "sem-dados", "tipo-desconhecido", "formato-antigo"],
)
def test_dano_invalido(mudanca):
    invalido(Acao, ESPADA | mudanca)


def test_monstro_do_mestre_dispensa_a_origem():
    estatisticas = {
        "tamanho": "medio",
        "tipo": "Fera",
        "alinhamento": "Neutro",
        "ca": 10,
        "pv": 5,
        "dadosDeVida": "1d8",
        "deslocamentoMetros": 9,
        "atributos": dict.fromkeys(
            ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"], 10
        ),
        "salvaguardas": {},
        "percepcaoPassiva": 10,
        "nivelDesafio": "0",
        "xp": 0,
        "bonusProficiencia": 2,
    }
    dados = {
        "id": "rato",
        "publico": {"nome": "Rato", "aparencia": "Cinza."},
        "mestre": {"estatisticas": estatisticas},
    }
    monstro = Monstro.model_validate(dados)
    assert monstro.nome_original is None and monstro.mestre.pagina_srd is None
    invalido(Monstro, dados | {"nomeOriginal": " "})
    invalido(Monstro, dados | {"mestre": {"estatisticas": estatisticas, "paginaSrd": 999}})
