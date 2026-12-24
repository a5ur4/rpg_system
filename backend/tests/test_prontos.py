"""Os seis personagens prontos: o que o app calcula confere com o que está em `content/`."""

import json
from pathlib import Path

import pytest

from app.ficha.calculo import Catalogo, calcular
from app.schemas.personagem import Personagem

CONTEUDO = Path(__file__).resolve().parents[2] / "content"
PRONTOS = ["dora", "grusha", "iris", "nico", "rhaskar", "thalia"]


@pytest.fixture(scope="module")
def catalogo() -> Catalogo:
    return Catalogo.de_pasta(CONTEUDO)


def _comparavel(derivados) -> dict:
    """Sem o que é texto livre ou não tem ordem."""
    # Os ataques das armas que não vieram no início não são gravados nos arquivos.
    dados = derivados.model_dump(mode="json", by_alias=False, exclude={"ataques_outras_armas"})
    for ataque in dados["ataques"]:
        # A observação do arquivo é escrita à mão; a do app é gerada.
        del ataque["observacao"]
    dados["ataques"].sort(key=lambda a: a["nome"])
    dados["usos"].sort(key=lambda u: u["id"])
    dados["magias_concedidas"].sort()
    for chave, lista in dados["proficiencias"].items():
        dados["proficiencias"][chave] = sorted(lista)
    return dados


def test_sao_os_seis():
    assert sorted(p.stem for p in (CONTEUDO / "characters").glob("*.json")) == PRONTOS


@pytest.mark.parametrize("id_", PRONTOS)
def test_calculo_confere_com_o_arquivo(catalogo, id_):
    bruto = json.loads((CONTEUDO / "characters" / f"{id_}.json").read_text(encoding="utf-8"))
    gravado = Personagem.model_validate(bruto)
    resultado = calcular(gravado.escolhas, catalogo)

    assert (resultado.erros, resultado.pendencias) == ([], [])
    assert _comparavel(resultado.derivados) == _comparavel(gravado.derivados)
    assert resultado.derivados.pv_maximo == gravado.estado.pv_atual
    assert resultado.pecas_de_ouro == gravado.estado.pecas_de_ouro

    def mochila(itens):
        return sorted((i.item_id, i.quantidade, i.equipado) for i in itens)

    assert mochila(resultado.inventario) == mochila(gravado.estado.inventario)
