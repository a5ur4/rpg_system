"""Criar, rascunho, finalizar, reabrir, listar e permissões das fichas."""

import pytest
from fastapi.testclient import TestClient

from app.main import criar_app
from fichas import FICHAS
from mesa import Mesa

COMPLETA = FICHAS["barbaro"]


def test_rascunho_incompleto_e_salvo_e_depois_completado(mesa):
    ana = mesa.jogador("Ana")
    criada = mesa.ok("POST", "/api/personagens", ana, json={})
    ficha = criada["personagem"]
    assert ficha["jogador"] == "Ana" and ficha["derivados"] is None
    assert {p["campo"] for p in criada["pendencias"]} >= {"nome", "classeId"}
    assert mesa.pedir("POST", "/api/personagens", ana, json={}).status_code == 409

    url = f"/api/personagens/{ficha['id']}"
    parcial = mesa.ok("PUT", url, ana, json={"escolhas": {"nome": "Grum"}})
    assert parcial["personagem"]["escolhas"]["nome"] == "Grum"
    recusada = mesa.pedir("POST", f"{url}/finalizar", ana)
    assert recusada.status_code == 422
    assert "Escolha a classe." in [p["mensagem"] for p in recusada.json()["detail"]["pendencias"]]

    ilegal = COMPLETA | {"pericias": ["arcanismo", "percepcao"]}
    salva = mesa.ok("PUT", url, ana, json={"escolhas": ilegal})
    assert any("Arcanismo" in e["mensagem"] for e in salva["erros"])
    recusada = mesa.pedir("POST", f"{url}/finalizar", ana)
    assert recusada.status_code == 422 and recusada.json()["detail"]["erros"]

    salva = mesa.ok("PUT", url, ana, json={"escolhas": COMPLETA})
    assert salva["erros"] == [] and salva["personagem"]["derivados"]["pvMaximo"] == 27
    pronta = mesa.ok("POST", f"{url}/finalizar", ana)
    assert pronta["finalizado"] is True
    assert pronta["estado"]["pvAtual"] == 27 and pronta["estado"]["pecasDeOuro"] == 29
    assert any(i["itemId"] == "machado-grande" for i in pronta["estado"]["inventario"])


def test_ficha_finalizada_so_o_mestre_reabre(mesa):
    ana, mestre = mesa.jogador("Ana"), mesa.mestre()
    ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": COMPLETA})["personagem"]
    url = f"/api/personagens/{ficha['id']}"
    mesa.ok("POST", f"{url}/finalizar", ana)
    for metodo, caminho, corpo in [
        ("PUT", url, {"escolhas": COMPLETA}),
        ("DELETE", url, None),
        ("POST", f"{url}/finalizar", None),
    ]:
        assert mesa.pedir(metodo, caminho, ana, json=corpo).status_code == 409
    assert mesa.pedir("POST", f"{url}/reabrir", ana).status_code == 403
    assert mesa.ok("POST", f"{url}/reabrir", mestre)["finalizado"] is False
    novo = COMPLETA | {"nome": "Outro nome"}
    mesa.ok("PUT", url, ana, json={"escolhas": novo})
    assert mesa.ok("POST", f"{url}/finalizar", ana)["escolhas"]["nome"] == "Outro nome"


def test_um_jogador_nao_mexe_na_ficha_do_outro(mesa):
    ana, bia = mesa.jogador("Ana"), mesa.jogador("Bia")
    ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": COMPLETA})["personagem"]
    url = f"/api/personagens/{ficha['id']}"
    for metodo, caminho in [
        ("GET", url),
        ("PUT", url),
        ("DELETE", url),
        ("POST", f"{url}/finalizar"),
        ("DELETE", f"{url}/retrato"),
    ]:
        resposta = mesa.pedir(metodo, caminho, bia, json={"escolhas": COMPLETA})
        assert resposta.status_code == 403, (metodo, caminho)
    assert mesa.ok("GET", "/api/personagens", bia) == []
    resumo = mesa.ok("GET", "/api/personagens/grupo", bia)
    assert [p["nome"] for p in resumo] == [COMPLETA["nome"]]
    assert "escolhas" not in resumo[0]
    # O jogador não escolhe o dono da ficha.
    dono = mesa.ok("GET", "/api/acesso", bia)["jogadorId"]
    resposta = mesa.pedir("POST", "/api/personagens", ana, json={"jogadorId": dono})
    assert resposta.status_code == 403


def test_duplica_um_personagem_pronto(mesa):
    ana = mesa.jogador("Ana")
    prontos = mesa.ok("GET", "/api/personagens/prontos", ana)
    assert [p["id"] for p in prontos] == ["pronto-teste"]
    # Os valores são calculados pelo app, mesmo que o arquivo não os traga (ou esteja velho).
    assert prontos[0]["derivados"]["usos"][0]["recuperaNoDescansoCurto"] == 1
    copia = mesa.ok("POST", "/api/personagens", ana, json={"prontoId": "pronto-teste"})
    ficha = copia["personagem"]
    assert ficha["id"] != "pronto-teste" and ficha["finalizado"] is False
    assert ficha["derivados"]["ca"] == 15 and copia["erros"] == []
    assert mesa.ok("GET", "/api/personagens", ana) == [ficha]
    mesa.ok("DELETE", f"/api/personagens/{ficha['id']}", ana)
    falta = mesa.pedir("POST", "/api/personagens", ana, json={"prontoId": "nao-existe"})
    assert falta.status_code == 404


def test_previa_calcula_sem_salvar(mesa):
    ana = mesa.jogador("Ana")
    previa = mesa.ok("POST", "/api/personagens/previa", ana, json={"escolhas": COMPLETA})
    assert previa["derivados"]["pvMaximo"] == 27 and previa["pecasDeOuro"] == 29
    assert mesa.ok("GET", "/api/personagens", ana) == []
    fora = {"escolhas": {"atributosBase": {"forca": 19}}}
    resposta = mesa.pedir("POST", "/api/personagens/previa", ana, json=fora)
    assert resposta.status_code == 422
    assert "atributosBase.forca: deve ser no máximo 18" in resposta.json()["detail"]


@pytest.mark.parametrize(
    ("escolhas", "mensagem"),
    [
        ({"nome": "a" * 5_000_000}, "nome passa de 80 caracteres"),
        ({"pericias": ["nao-existe"] * 600_000}, "pericias passa de 100 itens"),
        ({"detalhes": {"aparencia": "a" * 10_001}}, "detalhes.aparencia passa de 10000"),
        ({"detalhes": {"tracos": ["a"] * 101}}, "detalhes.tracos passa de 100 itens"),
        ({"opcoes": {f"g-{i}": [] for i in range(101)}}, "opcoes passa de 100 itens"),
        ({"opcoes": {"g": ["a"] * 101}}, "opcoes.g passa de 100 itens"),
        ({"opcoes": {"g" * 1_000_000: []}}, "opcoes passa de 10000 caracteres"),
    ],
    ids=["nome", "pericias", "historia", "tracos", "grupos", "opcoes", "chave"],
)
def test_textos_e_listas_enormes_sao_recusados(mesa, escolhas, mensagem):
    ana = mesa.jogador("Ana")
    ficha = mesa.ok("POST", "/api/personagens", ana, json={})["personagem"]
    for metodo, caminho in [
        ("POST", "/api/personagens/previa"),
        ("PUT", f"/api/personagens/{ficha['id']}"),
        ("POST", "/api/personagens"),
    ]:
        resposta = mesa.pedir(metodo, caminho, ana, json={"escolhas": escolhas})
        assert resposta.status_code == 422, resposta.text[:300]
        assert mensagem in resposta.json()["detail"]
    assert mesa.ok("GET", f"/api/personagens/{ficha['id']}", ana) == ficha


def test_ficha_no_limite_de_tamanho_e_aceita(mesa):
    ana = mesa.jogador("Ana")
    detalhes = {"aparencia": "a" * 10_000, "tracos": ["b" * 500] * 100}
    escolhas = {"nome": "N" * 80, "detalhes": detalhes}
    salva = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": escolhas})
    assert salva["personagem"]["escolhas"]["nome"] == "N" * 80


def test_regras_para_o_montador(mesa):
    regras = mesa.ok("GET", "/api/regras", mesa.jogador("Ana"))
    assert (len(regras["classes"]), len(regras["especies"]), len(regras["antecedentes"])) == (
        6,
        9,
        4,
    )


def test_dados_persistem_ao_reiniciar(configuracao):
    with TestClient(criar_app(configuracao)) as cliente:
        mesa = Mesa(cliente, configuracao)
        ana, mestre = mesa.jogador("Ana"), mesa.mestre()
        codigo = mesa.codigo(mestre)
        ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": COMPLETA})
        imagem = mesa.enviar_imagem(mestre)
    with TestClient(criar_app(configuracao)) as cliente:
        mesa = Mesa(cliente, configuracao)
        assert mesa.codigo(mestre) == codigo
        assert mesa.ok("GET", "/api/personagens", ana) == [ficha["personagem"]]
        assert mesa.pedir("GET", imagem["url"], mestre).status_code == 200
        assert mesa.jogador("Ana")
