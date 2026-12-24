"""Regras do SRD aplicadas na mesa: dano, cura, PV temporários, morte e descansos."""

import pytest

from app.schemas.base import TipoDano
from app.schemas.personagem import Derivados, EstadoSessao
from app.servicos.regras_mesa import (
    Recusa,
    absorver,
    curar,
    dano_em_criatura,
    definir_pv,
    descanso_curto,
    descanso_longo,
    estabilizar,
    mudar_condicao,
    salvaguarda_contra_morte,
    sofrer_dano,
)

MAXIMO = 20
ATRIBUTOS = ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"]
DERIVADOS = Derivados.model_validate(
    {
        "atributos": dict.fromkeys(ATRIBUTOS, 10),
        "modificadores": {"constituicao": 2},
        "bonusProficiencia": 2,
        "pvMaximo": MAXIMO,
        "ca": 14,
        "iniciativa": 0,
        "deslocamentoMetros": 9,
        "salvaguardas": {},
        "pericias": {},
        "percepcaoPassiva": 10,
        "espacosMagia": [{"circulo": 1, "total": 3}],
        "usos": [
            {
                "id": "furia",
                "nome": "Fúria",
                "maximo": 3,
                "recupera": "descanso-longo",
                "recuperaNoDescansoCurto": 1,
            },
            {"id": "surto", "nome": "Surto", "maximo": 2, "recupera": "descanso-curto"},
            {"id": "implacavel", "nome": "Implacável", "maximo": 1, "recupera": "descanso-longo"},
        ],
    }
)


def estado(pv: int = MAXIMO, **outros) -> EstadoSessao:
    return EstadoSessao.model_validate({"pvAtual": pv} | outros)


def contagem(e: EstadoSessao) -> tuple[int, int]:
    return e.testes_contra_morte.sucessos, e.testes_contra_morte.falhas


def caido_a_zero(**outros) -> EstadoSessao:
    return estado(0, condicoes=["inconsciente", "caido"], **outros)


def test_dano_gasta_os_pv_temporarios_primeiro():
    novo = sofrer_dano(estado(pvTemporario=5), MAXIMO, 8)
    assert (novo.pv_temporario, novo.pv_atual) == (0, 17)
    novo = sofrer_dano(estado(pvTemporario=5), MAXIMO, 3)
    assert (novo.pv_temporario, novo.pv_atual) == (2, 20)


def test_cair_a_zero_deixa_inconsciente_e_encerra_a_concentracao():
    novo = sofrer_dano(estado(5, concentracaoMagiaId="bencao"), MAXIMO, 9)
    assert novo.pv_atual == 0 and contagem(novo) == (0, 0)
    assert novo.condicoes == ["inconsciente", "caido"]
    assert novo.concentracao_magia_id is None


def test_dano_que_sobra_igual_ao_maximo_mata():
    assert contagem(sofrer_dano(estado(5), MAXIMO, 5 + MAXIMO)) == (0, 3)
    assert contagem(sofrer_dano(estado(5), MAXIMO, 4 + MAXIMO)) == (0, 0)


def test_dano_a_zero_conta_falha_e_critico_conta_duas():
    assert contagem(sofrer_dano(caido_a_zero(), MAXIMO, 1)) == (0, 1)
    assert contagem(sofrer_dano(caido_a_zero(), MAXIMO, 1, critico=True)) == (0, 2)
    assert contagem(sofrer_dano(caido_a_zero(), MAXIMO, MAXIMO)) == (0, 3)


def test_dano_em_quem_estava_estavel_volta_a_contar():
    estavel = estabilizar(caido_a_zero())
    assert contagem(estavel) == (3, 0)
    assert contagem(sofrer_dano(estavel, MAXIMO, 1)) == (0, 1)


def test_cura_a_partir_de_zero_acorda_e_zera_os_testes_mas_fica_caido():
    ferido = caido_a_zero(testesContraMorte={"sucessos": 2, "falhas": 2})
    novo = curar(ferido, MAXIMO, 7)
    assert (novo.pv_atual, contagem(novo), novo.condicoes) == (7, (0, 0), ["caido"])


def test_cura_nao_passa_do_maximo_nem_soma_pv_temporario():
    novo = curar(estado(18, pvTemporario=4), MAXIMO, 50)
    assert (novo.pv_atual, novo.pv_temporario) == (20, 4)


def test_morto_nao_recebe_cura_nem_descansa():
    morto = caido_a_zero(testesContraMorte={"falhas": 3})
    for acao in (
        lambda: curar(morto, MAXIMO, 5),
        lambda: salvaguarda_contra_morte(morto, 20),
        lambda: estabilizar(morto),
        lambda: sofrer_dano(morto, MAXIMO, 1),
    ):
        with pytest.raises(Recusa):
            acao()
    # O mestre pode corrigir.
    assert contagem(definir_pv(morto, MAXIMO, 1)) == (0, 0)


@pytest.mark.parametrize(
    ("d20", "esperado"),
    [(10, (1, 0)), (9, (0, 1)), (1, (0, 2))],
)
def test_salvaguarda_contra_a_morte(d20, esperado):
    assert contagem(salvaguarda_contra_morte(caido_a_zero(), d20)) == esperado


def test_vinte_natural_levanta_com_um_pv():
    novo = salvaguarda_contra_morte(caido_a_zero(testesContraMorte={"falhas": 2}), 20)
    assert (novo.pv_atual, contagem(novo), novo.condicoes) == (1, (0, 0), ["caido"])


def test_tres_sucessos_estabilizam_e_estavel_nao_rola_mais():
    atual = caido_a_zero(testesContraMorte={"sucessos": 2, "falhas": 2})
    atual = salvaguarda_contra_morte(atual, 15)
    assert contagem(atual) == (3, 0)
    with pytest.raises(Recusa):
        salvaguarda_contra_morte(atual, 15)
    with pytest.raises(Recusa):
        salvaguarda_contra_morte(estado(3), 15)


def test_descanso_curto_devolve_so_o_que_o_srd_manda_e_usa_dados_de_vida():
    gasto = estado(
        5,
        usosGastos={"furia": 3, "surto": 2, "implacavel": 1},
        espacosMagiaGastos=[{"circulo": 1, "gastos": 2}],
        pvTemporario=3,
    )
    novo = descanso_curto(gasto, DERIVADOS, faces=12, nivel=2, resultados=[7, 1])
    # 7 + 2 e 1 + 2.
    assert (novo.pv_atual, novo.dados_vida_gastos) == (17, 2)
    assert novo.usos_gastos == {"furia": 2, "implacavel": 1}
    assert [(e.circulo, e.gastos) for e in novo.espacos_magia_gastos] == [(1, 2)]
    assert novo.pv_temporario == 3
    with pytest.raises(Recusa):  # Não sobrou dado de vida.
        descanso_curto(novo, DERIVADOS, faces=12, nivel=2, resultados=[3])
    with pytest.raises(Recusa):  # 13 não sai num d12.
        descanso_curto(gasto, DERIVADOS, faces=12, nivel=2, resultados=[13])


def test_descanso_longo_recupera_tudo_e_tira_um_nivel_de_exaustao():
    gasto = estado(
        3,
        pvTemporario=6,
        dadosVidaGastos=2,
        usosGastos={"furia": 2},
        espacosMagiaGastos=[{"circulo": 1, "gastos": 3}],
        condicoes=["exaustao", "envenenado", "exaustao"],
        concentracaoMagiaId="bencao",
    )
    novo = descanso_longo(gasto, DERIVADOS, humano=True)
    assert (novo.pv_atual, novo.pv_temporario, novo.dados_vida_gastos) == (20, 0, 0)
    assert (novo.usos_gastos, novo.espacos_magia_gastos) == ({}, [])
    assert novo.condicoes == ["envenenado", "exaustao"]
    assert novo.inspiracao and novo.concentracao_magia_id is None
    assert not descanso_longo(estado(), DERIVADOS, humano=False).inspiracao


def test_nao_da_para_descansar_com_zero_pv():
    with pytest.raises(Recusa):
        descanso_longo(caido_a_zero(), DERIVADOS, humano=False)
    with pytest.raises(Recusa):
        descanso_curto(caido_a_zero(), DERIVADOS, faces=8, nivel=2, resultados=[])


def test_condicoes_nao_acumulam_menos_exaustao():
    assert mudar_condicao(["cego"], "cego", True) == ["cego"]
    assert mudar_condicao(["cego"], "cego", False) == []
    assert mudar_condicao(["exaustao"], "exaustao", True) == ["exaustao", "exaustao"]
    assert mudar_condicao(["exaustao", "exaustao"], "exaustao", False) == ["exaustao"]
    with pytest.raises(Recusa):
        mudar_condicao(["exaustao"] * 6, "exaustao", True)


def test_resistencia_vulnerabilidade_e_imunidade_valem_por_tipo():
    danos = [(9, TipoDano.CORTANTE), (7, TipoDano.NECROTICO), (5, TipoDano.VENENO), (4, None)]
    total = dano_em_criatura(
        danos,
        resistencias=[TipoDano.NECROTICO],
        vulnerabilidades=[TipoDano.CORTANTE],
        imunidades=[TipoDano.VENENO],
    )
    assert total == 18 + 3 + 0 + 4
    assert dano_em_criatura([(9, TipoDano.FOGO)], petrificado=True) == 4


def test_pv_temporario_de_criatura_absorve_primeiro():
    assert absorver(pv=10, temporario=5, dano=8) == (7, 0)
    assert absorver(pv=10, temporario=0, dano=30) == (0, 0)
