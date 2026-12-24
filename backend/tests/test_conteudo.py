import json
from pathlib import Path

import pytest

from app.config import RAIZ
from app.content.carregar import LISTAS, OBJETOS, PASTAS, carregar_conteudo
from app.content.validate import main

PERICIA = {
    "id": "atletismo",
    "nome": "Atletismo",
    "nomeOriginal": "Athletics",
    "resumo": "Força bruta.",
    "descricao": "Escalar, saltar e nadar.",
    "paginaSrd": 10,
    "atributo": "forca",
}


def escrever(raiz: Path, arquivo: str, dados: object) -> None:
    caminho = raiz / arquivo
    caminho.parent.mkdir(parents=True, exist_ok=True)
    texto = dados if isinstance(dados, str) else json.dumps(dados)
    caminho.write_text(texto, encoding="utf-8")


def problemas(raiz: Path) -> list[str]:
    return [str(p) for p in carregar_conteudo(raiz)[1]]


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    pasta = tmp_path / "content"
    pasta.mkdir()
    return pasta


def test_conteudo_do_repositorio_e_valido_e_tem_um_exemplo_de_cada_tipo():
    conteudo, encontrados = carregar_conteudo(RAIZ / "content")
    assert encontrados == []
    for colecao, _ in [*LISTAS.values(), *OBJETOS.values(), *PASTAS.values()]:
        assert conteudo.objetos(colecao), f"sem exemplo de {colecao}"


@pytest.mark.parametrize(
    ("dados", "esperado"),
    [
        ([PERICIA | {"atributo": "sorte"}], "content/rules/pericias.json: [0].atributo:"),
        ([PERICIA | {"extra": 1}], "[0].extra: campo desconhecido"),
        ([PERICIA | {"paginaSrd": "10"}], "[0].paginaSrd:"),
        ('[{"id": }]', "linha 1, coluna 9: JSON inválido"),
        ([PERICIA, PERICIA], '[1].id: id "atletismo" já usado'),
    ],
    ids=["valor", "campo-extra", "tipo", "sintaxe", "id-repetido"],
)
def test_aponta_arquivo_e_campo(raiz, dados, esperado):
    escrever(raiz, "rules/pericias.json", dados)
    assert any(esperado in p for p in problemas(raiz)), problemas(raiz)


def test_referencia_inexistente_em_estrutura_aninhada(raiz):
    escrever(
        raiz,
        "characters/ana.json",
        {
            "id": "ana",
            "escolhas": {"pericias": ["voar"]},
            "estado": {"pvAtual": 1, "inventario": [{"itemId": "nada", "nome": "?"}]},
        },
    )
    encontrados = problemas(raiz)
    assert (
        'content/characters/ana.json: escolhas.pericias[0]: id "voar" não existe em pericias'
        in encontrados
    )
    assert any("estado.inventario[0].itemId" in p for p in encontrados)


def test_referencia_em_chave_de_dicionario(raiz):
    derivados = {
        "atributos": dict.fromkeys(
            ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"], 10
        ),
        "modificadores": {},
        "bonusProficiencia": 2,
        "pvMaximo": 1,
        "ca": 10,
        "iniciativa": 0,
        "deslocamentoMetros": 9,
        "salvaguardas": {},
        "pericias": {"voar": 1},
        "percepcaoPassiva": 10,
    }
    escrever(raiz, "characters/ana.json", {"id": "ana", "escolhas": {}, "derivados": derivados})
    assert any('derivados.pericias.voar: id "voar"' in p for p in problemas(raiz))


def test_nome_do_arquivo_precisa_ser_o_id(raiz):
    escrever(raiz, "characters/outro.json", {"id": "ana", "escolhas": {}})
    assert any('o arquivo deve se chamar "ana.json"' in p for p in problemas(raiz))


def test_arquivo_desconhecido(raiz):
    escrever(raiz, "rules/pericia.json", [])
    assert any("não reconhecido" in p for p in problemas(raiz))


def monstro_do_repositorio() -> dict:
    caminho = RAIZ / "content" / "monsters" / "esqueleto.json"
    monstro = json.loads(caminho.read_text(encoding="utf-8"))
    # Os testes copiam só este arquivo: sem as referências a imagens e condições.
    monstro["publico"].pop("imagemId", None)
    monstro["mestre"]["estatisticas"].pop("imunidadesCondicao", None)
    return monstro


def test_monstro_do_srd_precisa_da_origem(raiz):
    monstro = monstro_do_repositorio()
    del monstro["nomeOriginal"], monstro["mestre"]["paginaSrd"]
    escrever(raiz, "monsters/esqueleto.json", monstro)
    mensagem = "obrigatório para monstro do SRD que não é adaptação"
    for campo in ("nomeOriginal", "mestre.paginaSrd"):
        assert f"content/monsters/esqueleto.json: {campo}: {mensagem}" in problemas(raiz)


def test_adaptacao_dispensa_a_origem(raiz):
    monstro = monstro_do_repositorio()
    del monstro["nomeOriginal"], monstro["mestre"]["paginaSrd"]
    monstro["mestre"]["adaptacao"] = "Versão nossa."
    escrever(raiz, "monsters/esqueleto.json", monstro)
    assert problemas(raiz) == []


def test_magia_do_grimorio_precisa_existir(raiz):
    escrever(raiz, "characters/ana.json", {"id": "ana", "escolhas": {"grimorio": ["nada"]}})
    assert any('escolhas.grimorio[0]: id "nada" não existe em magias' in p for p in problemas(raiz))


def test_pista_nao_repete_id_entre_salas(raiz):
    pista = {"id": "terra", "texto": "Terra.", "comoObter": ["Olhar"]}
    salas = [
        {
            "id": id_,
            "publico": {"nome": id_, "textoLeitura": "Frio."},
            "mestre": {"descricao": "Sala.", "tempoMinutos": 5, "pistas": [pista]},
        }
        for id_ in ("entrada", "fundo")
    ]
    aventura = {"id": "a", "nome": "A", "premissa": "B", "salas": salas}
    escrever(raiz, "adventure/aventura.json", aventura)
    assert any('salas[1].mestre.pistas[0].id: id "terra" já usado' in p for p in problemas(raiz))


def test_comando_sai_com_erro_e_mostra_o_campo(raiz, capsys):
    escrever(raiz, "rules/pericias.json", [PERICIA | {"atributo": "sorte"}])
    assert main([str(raiz)]) == 1
    assert "content/rules/pericias.json: [0].atributo" in capsys.readouterr().err
