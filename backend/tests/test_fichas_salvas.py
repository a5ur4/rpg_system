"""Fichas salvas voltam a ser calculadas; escudo guardado não soma na CA."""

from fastapi.testclient import TestClient
from test_prontos import catalogo

from app.ficha.calculo import calcular
from app.main import criar_app
from app.models import PersonagemDB
from app.schemas.personagem import EscolhasPersonagem
from fichas import FICHAS
from mesa import Mesa

# Reaproveita o catálogo real (atribuído, para o ruff não acusar o nome repetido).
catalogo_real = catalogo


def _envelhecer(cliente, id_: str) -> None:
    """Grava a ficha como uma versão antiga do app a teria deixado."""

    async def mudar():
        async with cliente.app.state.sessoes() as db:
            linha = await db.get(PersonagemDB, id_)
            derivados = dict(linha.derivados)
            derivados["ataques"] = [
                {**a, "observacao": "regra antiga"} for a in derivados["ataques"]
            ]
            linha.derivados = derivados
            await db.commit()

    cliente.portal.call(mudar)


def test_ficha_salva_e_recalculada_ao_subir_sem_mexer_no_jogo(configuracao):
    with TestClient(criar_app(configuracao)) as cliente:
        mesa = Mesa(cliente, configuracao)
        ana = mesa.jogador("Ana")
        ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": FICHAS["barbaro"]})
        url = f"/api/personagens/{ficha['personagem']['id']}"
        pronta = mesa.ok("POST", f"{url}/finalizar", ana)
        _envelhecer(cliente, pronta["id"])
        assert mesa.ok("GET", url, ana)["derivados"]["ataques"][0]["observacao"] == "regra antiga"
    with TestClient(criar_app(configuracao)) as cliente:
        mesa = Mesa(cliente, configuracao)
        depois = mesa.ok("GET", url, ana)
        assert depois["derivados"] == pronta["derivados"]
        assert depois["estado"] == pronta["estado"]


def test_pendencias_dizem_quantas_escolhas_faltam(catalogo_real):
    escolhas = EscolhasPersonagem(nome="Íris", classe_id="mago")
    faltam = {p.campo: p.quantidade for p in calcular(escolhas, catalogo_real).pendencias}
    assert (faltam["truques"], faltam["grimorio"], faltam["magias"]) == (3, 8, 5)
    assert faltam["pericias"] == 2
    # O que não é uma lista não tem quantidade.
    assert faltam["antecedenteId"] is None


def _cleriga_soldada(equipados: list[str]) -> EscolhasPersonagem:
    dados = FICHAS["clerigo"] | {"antecedenteId": "soldado", "equipados": equipados}
    return EscolhasPersonagem.model_validate(dados)


def test_escudo_so_soma_se_estiver_na_mao(catalogo_real):
    def ca(equipados):
        return calcular(_cleriga_soldada(equipados), catalogo_real).derivados.ca

    automatica = ca([])
    assert ca(["camisao-de-malha", "escudo", "maca"]) == automatica
    # Arco curto é de duas mãos: o escudo fica guardado.
    assert ca(["camisao-de-malha", "arco-curto"]) == automatica - 2
    # Lista com item que não está no inventário é ignorada: vale a regra automática.
    assert ca(["nao-tenho"]) == automatica
