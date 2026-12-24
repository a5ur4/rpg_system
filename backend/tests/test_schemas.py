"""Um caso válido e um inválido por schema principal."""

import pytest
from pydantic import TypeAdapter, ValidationError

from app.schemas.aventura import Aventura
from app.schemas.criaturas import Monstro, Npc
from app.schemas.eventos import EventoCliente, EventoJogador, EventoMestre, EventoTelao
from app.schemas.imagem import Imagem
from app.schemas.personagem import Personagem
from app.schemas.regras import (
    Antecedente,
    Arma,
    Armadura,
    Classe,
    Condicao,
    Especie,
    Item,
    Maestria,
    Magia,
    MetodosAtributos,
    Pericia,
    Talento,
    TermoGlossario,
)
from app.schemas.sessao import NovaRolagem, Rolagem, SessaoJogador, SessaoMestre, SessaoTelao

AGORA = "2026-12-23T20:00:00Z"
REGRA = {
    "id": "exemplo",
    "nome": "Exemplo",
    "nomeOriginal": "Example",
    "resumo": "Resumo.",
    "descricao": "Descrição.",
    "paginaSrd": 10,
}
ATRIBUTOS = {
    "forca": 15,
    "destreza": 14,
    "constituicao": 13,
    "inteligencia": 12,
    "sabedoria": 10,
    "carisma": 8,
}
CRIATURA_PUBLICO = {"nome": "Criatura", "aparencia": "Alta e magra."}
ESTATISTICAS = {
    "tamanho": "medio",
    "tipo": "Morto-vivo",
    "alinhamento": "Neutro",
    "ca": 12,
    "pv": 10,
    "dadosDeVida": "2d8",
    "deslocamentoMetros": 9,
    "atributos": ATRIBUTOS,
    "salvaguardas": {},
    "percepcaoPassiva": 10,
    "nivelDesafio": "1/4",
    "xp": 50,
    "bonusProficiencia": 2,
}
ROLAGEM = {"dado": "d20", "resultados": [17]}
CONECTADO = {
    "tipo": "sistema.conectado",
    "dados": {"mensagem": "Oi", "servidorEm": AGORA, "instancia": "abc"},
}

# (schema, exemplo válido, mudança que o torna inválido)
CASOS = [
    (
        Especie,
        REGRA | {"tamanhos": ["medio"], "deslocamentoMetros": 9},
        {"deslocamentoMetros": 0},
    ),
    (
        Classe,
        REGRA
        | {
            "dadoDeVida": "d10",
            "atributosPrimarios": ["forca"],
            "salvaguardas": ["forca", "constituicao"],
            "pericias": {"quantidade": 1, "opcoes": ["atletismo"]},
            "niveis": [{"nivel": 1, "caracteristicas": [REGRA]}],
        },
        {"dadoDeVida": "d7"},
    ),
    (
        Antecedente,
        REGRA
        | {
            "atributos": ["forca", "destreza", "carisma"],
            "talentoId": "alerta",
            "pericias": ["atletismo", "percepcao"],
            "ferramenta": "Dados",
        },
        {"pericias": ["atletismo"]},
    ),
    (Talento, REGRA | {"categoria": "origem"}, {"categoria": "lendario"}),
    (Pericia, REGRA | {"atributo": "forca"}, {"atributo": "sorte"}),
    (
        Magia,
        REGRA
        | {
            "circulo": 1,
            "escola": "Evocação",
            "tempoConjuracao": "Ação",
            "alcance": "18 m",
            "componentes": ["v", "s"],
            "duracao": "Instantânea",
        },
        {"circulo": 10},
    ),
    (
        Arma,
        REGRA
        | {
            "categoria": "simples",
            "dano": "1d4",
            "tipoDano": "perfurante",
            "maestriaId": "agil",
            "custoPo": 2,
            "pesoKg": 0.5,
        },
        {"dano": "muito"},
    ),
    (
        Armadura,
        REGRA | {"categoria": "leve", "ca": 11, "custoPo": 10, "pesoKg": 5},
        {"ca": 0},
    ),
    (Item, REGRA | {"categoria": "equipamento", "custoPo": 1, "pesoKg": 1}, {"custoPo": -1}),
    (Condicao, REGRA, {"id": "Com Espaço"}),
    (Maestria, REGRA, {"paginaSrd": 999}),
    (TermoGlossario, {"id": "hit-points", "nome": "PV", "nomeOriginal": "HP"}, {"nome": " "}),
    (
        MetodosAtributos,
        {
            "conjuntoPadrao": [15, 14, 13, 12, 10, 8],
            "compraPontos": {"pontos": 27, "custos": {"8": 0}},
            "rolagem": {"quantidade": 4, "dado": "d6", "descartarMenores": 1},
        },
        {"conjuntoPadrao": [15]},
    ),
    (Personagem, {"id": "rascunho", "escolhas": {}}, {"escolhas": {"nivel": 0}}),
    (
        Monstro,
        {
            "id": "esqueleto",
            "nomeOriginal": "Skeleton",
            "publico": CRIATURA_PUBLICO,
            "mestre": {"estatisticas": ESTATISTICAS, "paginaSrd": 325},
        },
        {"publico": CRIATURA_PUBLICO | {"segredo": "não pode aqui"}},
    ),
    (
        Npc,
        {
            "id": "coveiro",
            "publico": CRIATURA_PUBLICO,
            "mestre": {"voz": "Grave", "objetivo": "Paz", "segredo": "Viu tudo"},
        },
        {"mestre": {"voz": "Grave", "objetivo": "Paz"}},
    ),
    (
        Aventura,
        {
            "id": "cripta",
            "nome": "Cripta",
            "premissa": "Entrem.",
            "salas": [
                {
                    "id": "entrada",
                    "publico": {"nome": "Entrada", "textoLeitura": "Frio."},
                    "mestre": {"descricao": "Porta.", "tempoMinutos": 10},
                }
            ],
        },
        {"salas": []},
    ),
    (
        Imagem,
        {"id": "mapa-1", "tipo": "mapa", "arquivo": "mapa.png", "titulo": "Mapa"},
        {"arquivo": "../../etc/passwd"},
    ),
    (SessaoMestre, {"id": "mesa"}, {"rodada": -1}),
    (SessaoJogador, {"id": "mesa"}, {"salaAtualId": "entrada"}),
    (SessaoTelao, {"id": "mesa"}, {"personagem": None}),
    (NovaRolagem, ROLAGEM, {"resultados": [21]}),
    (
        Rolagem,
        ROLAGEM
        | {
            "id": "r1",
            "autorNome": "Mestre",
            "quantidade": 1,
            "total": 17,
            "fonte": "fisico",
            "criadoEm": AGORA,
        },
        {"fonte": "imaginario"},
    ),
    (EventoMestre, CONECTADO, {"tipo": "sistema.desconhecido"}),
    (EventoJogador, CONECTADO, {"dados": {}}),
    (
        EventoTelao,
        {"tipo": "telao.imagem", "dados": {"imagem": None}},
        {"tipo": "personagem.atualizado"},
    ),
    (EventoCliente, {"tipo": "sistema.ping"}, {"tipo": "sistema.pong"}),
]
IDS = [str(getattr(c[0], "__name__", c[0])) for c in CASOS]


@pytest.mark.parametrize(("schema", "valido", "mudanca"), CASOS, ids=IDS)
def test_valido_e_invalido(schema, valido, mudanca):
    adaptador = TypeAdapter(schema)
    adaptador.validate_python(valido)
    with pytest.raises(ValidationError):
        adaptador.validate_python(valido | mudanca)


@pytest.mark.parametrize(
    "dados",
    [
        {"dado": "d6"},
        {"dado": "d6", "fonte": "virtual", "resultados": [3]},
        {"dado": "d6", "quantidade": 2, "resultados": [3]},
    ],
    ids=["fisico-sem-resultado", "virtual-com-resultado", "quantidade-diferente"],
)
def test_rolagem_incoerente(dados):
    with pytest.raises(ValidationError):
        NovaRolagem.model_validate(dados)


REGISTRADA = {
    "id": "r1",
    "autorNome": "Mestre",
    "dado": "d20",
    "quantidade": 1,
    "fonte": "fisico",
    "criadoEm": AGORA,
}


@pytest.mark.parametrize(("modo", "total"), [("vantagem", 19), ("desvantagem", 7)])
def test_vantagem_e_desvantagem_levam_os_dois_d20(modo, total):
    NovaRolagem.model_validate({"dado": "d20", "modo": modo, "resultados": [5, 17]})
    NovaRolagem.model_validate({"dado": "d20", "modo": modo, "fonte": "virtual"})
    dados = {"modo": modo, "resultados": [5, 17], "modificador": 2, "total": total}
    Rolagem.model_validate(REGISTRADA | dados)


@pytest.mark.parametrize(
    "dados",
    [
        {"dado": "d20", "modo": "vantagem", "resultados": [17]},
        {"dado": "d20", "modo": "vantagem", "quantidade": 2, "resultados": [5, 17]},
        {"dado": "d6", "modo": "vantagem", "resultados": [2, 5]},
        {"dado": "d6", "modo": "desvantagem", "fonte": "virtual"},
        {"dado": "d20", "modo": "normal", "resultados": [5, 17]},
        {"dado": "d20", "modo": "vantagem", "resultados": [5, 21]},
    ],
    ids=["um-so", "quantidade-2", "d6", "d6-virtual", "normal-com-dois", "fora-do-dado"],
)
def test_vantagem_incoerente(dados):
    with pytest.raises(ValidationError):
        NovaRolagem.model_validate(dados)


@pytest.mark.parametrize(
    "dados",
    [
        {"modo": "vantagem", "resultados": [5, 17], "total": 22},
        {"modo": "desvantagem", "resultados": [5, 17], "total": 17},
        {"modo": "normal", "quantidade": 2, "resultados": [5, 17], "total": 17},
        {"modo": "normal", "resultados": [5], "modificador": 3, "total": 5},
    ],
    ids=["vantagem-somada", "desvantagem-com-o-maior", "normal-sem-soma", "sem-modificador"],
)
def test_total_incoerente(dados):
    with pytest.raises(ValidationError, match="total deve ser"):
        Rolagem.model_validate(REGISTRADA | dados)


@pytest.mark.parametrize(
    ("schema", "base", "campo", "limite"),
    [
        (Imagem, {"id": "m", "tipo": "mapa", "arquivo": "m.png"}, "titulo", 200),
        (Personagem, {"id": "p", "escolhas": {}}, "jogador", 80),
    ],
)
def test_textos_cabem_nas_colunas(schema, base, campo, limite):
    schema.model_validate(base | {campo: "a" * limite})
    with pytest.raises(ValidationError):
        schema.model_validate(base | {campo: "a" * (limite + 1)})


def test_json_sai_em_camel_case():
    personagem = Personagem.model_validate({"id": "p", "escolhas": {"especieId": "humano"}})
    dados = personagem.model_dump(mode="json")
    assert dados["escolhas"]["especieId"] == "humano"
    assert dados["retratoImagemId"] is None
