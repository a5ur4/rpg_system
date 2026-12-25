"""O que o ensaio pede da mesa: ação em vários alvos, telão que acompanha a luta, preparação
sem entregar o final, imagem apagada e "zerar a sessão"."""

import pytest
import test_mesa_ao_vivo as ao_vivo
from fastapi.testclient import TestClient

from app.main import criar_app
from fichas import FICHAS
from mesa import Mesa

jogo = ao_vivo.jogo


def _combate(jogo) -> tuple[dict, dict]:
    """Começa o encontro de teste e devolve os dois monstros."""
    jogo.mestre.acao("combate.iniciar", encontroId="encontro-teste")
    return jogo.combatente("Vulto 1"), jogo.combatente("Vulto 2")


def _desfazer(jogo) -> dict:
    return jogo.sessao()["desfazer"][0]


def _pv(jogo) -> tuple[int, int, int]:
    nomes = ["Vulto 1", "Vulto 2"]
    return (*(jogo.combatente(n)["pvAtual"] for n in nomes), jogo.estado()["pvAtual"])


# --- Vários alvos num toque ---


def test_dano_em_varios_alvos_se_desfaz_de_uma_vez(jogo):
    um, dois = _combate(jogo)
    ana = jogo.combatente(jogo.ficha()["escolhas"]["nome"])
    antes = _pv(jogo)
    for alvo in (um, dois, ana):
        jogo.mestre.acao(
            "combate.dano", combatenteId=alvo["id"], danos=[{"valor": 4}], lote="toque1"
        )
    assert _pv(jogo) == tuple(v - 4 for v in antes)
    assert _desfazer(jogo)["descricao"].endswith("e mais 2")

    jogo.mestre.acao("sessao.desfazer", acaoId=_desfazer(jogo)["id"])
    assert _pv(jogo) == antes
    assert _desfazer(jogo)["descricao"] == "Iniciar o combate"
    registro = [item["texto"] for item in jogo.sessao()["registro"]]
    sobras = [t for t in registro if "de dano" in t and not t.startswith("Desfeito")]
    assert not sobras, "o registro dos três golpes sai junto"


def test_toques_diferentes_continuam_separados(jogo):
    um, dois = _combate(jogo)
    antes = _pv(jogo)
    jogo.mestre.acao("combate.dano", combatenteId=um["id"], danos=[{"valor": 4}], lote="toque1")
    jogo.mestre.acao("combate.dano", combatenteId=dois["id"], danos=[{"valor": 4}], lote="toque2")
    jogo.mestre.acao("sessao.desfazer", acaoId=_desfazer(jogo)["id"])
    assert _pv(jogo) == (antes[0] - 4, antes[1], antes[2])


def test_condicao_e_cura_em_varios_tambem_se_juntam(jogo):
    um, dois = _combate(jogo)
    for alvo in (um, dois):
        jogo.mestre.acao(
            "combate.condicao", combatenteId=alvo["id"], condicaoId="caido", ativa=True, lote="c1"
        )
    jogo.mestre.acao("sessao.desfazer", acaoId=_desfazer(jogo)["id"])
    assert [jogo.combatente(n)["condicoes"] for n in ("Vulto 1", "Vulto 2")] == [[], []]


# --- O telão acompanha o combate ---


def _telao(jogo, token) -> tuple[str, str | None]:
    visao = jogo.mesa.ok("GET", "/api/sessao", token)
    return visao["modo"], (visao["imagemTelao"] or {}).get("titulo")


def test_telao_vai_para_o_combate_e_volta_ao_cenario_da_sala(jogo):
    telao = jogo.mesa.telao(jogo.token_mestre)
    jogo.mesa.enviar_imagem(jogo.token_mestre, id="cenario-teste", titulo="O salão")
    jogo.mestre.acao("sessao.iniciar")
    jogo.mestre.acao("sessao.sala", salaId="sala-teste")
    jogo.mestre.acao("combate.iniciar", encontroId="encontro-teste")
    assert _telao(jogo, telao) == ("combate", None)
    jogo.mestre.acao("combate.encerrar")
    assert _telao(jogo, telao) == ("cenario", "O salão")


def test_telao_que_o_mestre_tirou_do_combate_fica_como_esta(jogo):
    telao = jogo.mesa.telao(jogo.token_mestre)
    jogo.mestre.acao("combate.iniciar", encontroId="encontro-teste")
    jogo.mestre.acao("sessao.telao", modo="espera")
    jogo.mestre.acao("combate.encerrar")
    assert _telao(jogo, telao) == ("espera", None)


# --- Preparação ---


def test_na_preparacao_a_sala_escolhida_nao_sai_para_ninguem(jogo):
    telao = jogo.mesa.telao(jogo.token_mestre)
    jogo.mestre.acao("sessao.sala", salaId="sala-teste")
    assert jogo.sessao()["salaAtual"]["publico"]["nome"] == "Salão"
    for token in (jogo.token_ana, telao):
        visao = jogo.sessao(token)
        assert visao["salaAtual"] is None
        assert "Salão" not in str(visao) and "Um salão frio." not in str(visao)

    jogo.mestre.acao("sessao.iniciar")
    for token in (jogo.token_ana, telao):
        assert jogo.sessao(token)["salaAtual"]["nome"] == "Salão"


def test_na_preparacao_nenhuma_imagem_de_sala_sai_sozinha(jogo):
    mestre = jogo.token_mestre
    telao = jogo.mesa.telao(mestre)
    jogo.mesa.enviar_imagem(mestre, id="cenario-teste", titulo="O salão")

    def nada_saiu(passo: str, cliente=None) -> None:
        mesa = cliente or jogo.mesa
        for token in (jogo.token_ana, telao):
            visao = mesa.ok("GET", "/api/sessao", token)
            assert visao["salaAtual"] is None and visao["imagemTelao"] is None, passo
            assert "O salão" not in str(visao) and "cenario-teste" not in str(visao), passo

    def desfazer(passo: str) -> None:
        jogo.mestre.acao("sessao.desfazer", acaoId=_desfazer(jogo)["id"])
        nada_saiu(f"desfazer {passo}")

    # Escolher e trocar de sala, com o telão em espera ou já no modo cenário (sem imagem).
    for modo, de, para in (
        ("espera", None, "sala-teste"),
        ("cenario", None, "sala-teste"),
        ("espera", "sala-teste", None),
    ):
        jogo.mestre.acao("sessao.sala", salaId=de)
        jogo.mestre.acao("sessao.telao", modo=modo)
        jogo.mestre.acao("sessao.sala", salaId=para)
        nada_saiu(f"sala {para} com o telão em {modo}")
        desfazer(f"sala {para}")

    jogo.mestre.acao("sessao.sala", salaId="sala-teste")
    jogo.mestre.acao("combate.iniciar", encontroId="encontro-teste")
    nada_saiu("iniciar o combate")
    jogo.mestre.acao("combate.encerrar")
    nada_saiu("encerrar o combate")
    assert _telao(jogo, telao) == ("espera", None)
    desfazer("encerrar")
    desfazer("iniciar")

    with TestClient(criar_app(jogo.mesa.config)) as religado:
        nada_saiu("reiniciar o servidor", Mesa(religado, jogo.mesa.config))

    # De propósito, pelo botão, continua funcionando; trocar de sala tira do ar.
    jogo.mestre.acao("sessao.telao", modo="cenario")
    assert _telao(jogo, telao) == ("cenario", "O salão")
    jogo.mestre.acao("sessao.sala", salaId=None)
    nada_saiu("sair da sala depois de mostrar o cenário")

    jogo.mesa.ok("POST", "/api/mestre/zerar", mestre)
    nada_saiu("zerar")


# --- Apagar a imagem aberta nos celulares ---


@pytest.mark.parametrize(
    "alvo",
    [{"tipo": "monstro", "id": "vulto-teste"}, {"tipo": "cenario", "id": "sala-teste"}],
    ids=["monstro", "cenario"],
)
def test_apagar_a_imagem_fecha_o_cartao_dos_celulares(jogo, alvo):
    imagem = "monstro-teste" if alvo["tipo"] == "monstro" else "cenario-teste"
    jogo.mesa.enviar_imagem(jogo.token_mestre, id=imagem)
    jogo.mestre.acao("sessao.celulares", alvo=alvo)
    assert jogo.sessao(jogo.token_ana)["destaque"]["imagem"]

    jogo.mesa.ok("DELETE", f"/api/imagens/{imagem}", jogo.token_mestre)
    assert jogo.sessao()["destaqueCelulares"] is None
    assert jogo.sessao(jogo.token_ana)["destaque"] is None


# --- Zerar a sessão ---


def test_zerar_volta_a_mesa_ao_comeco_e_guarda_o_que_foi_preparado(jogo):
    mestre = jogo.token_mestre
    telao = jogo.mesa.telao(mestre)
    cenario = jogo.mesa.enviar_imagem(mestre, id="cenario-teste")
    retrato = jogo.mesa.enviar_imagem(mestre, tipo="personagem", titulo="Retrato da Ana")
    jogo.mesa.ok(
        "PUT",
        f"/api/imagens/{retrato['id']}/associacao",
        mestre,
        json={"alvoTipo": "personagem", "alvoId": jogo.ana_id},
    )
    ficha_antes = jogo.ficha()
    codigo = jogo.mesa.codigo(mestre)

    jogo.mestre.acao("sessao.iniciar")
    jogo.mestre.acao("sessao.sala", salaId="sala-teste")
    jogo.mestre.acao("revelar.pista", pistaId="pista-segredo")
    jogo.mestre.acao("revelar.npc", npcId="velho-teste")
    jogo.mestre.acao("revelar.imagem", imagemId=cenario["id"], revelada=True)
    jogo.mestre.acao("sessao.celulares", alvo={"tipo": "npc", "id": "velho-teste"})
    jogo.mestre.acao("sessao.dados-virtuais", liberado=True, personagemId=None)
    jogo.mestre.acao("combate.iniciar", encontroId="encontro-teste")
    jogo.mestre.acao("personagem.dano", personagemId=jogo.ana_id, valor=9)
    jogo.mestre.acao(
        "personagem.condicao", personagemId=jogo.ana_id, condicaoId="caido", ativa=True
    )
    jogo.mestre.acao("personagem.ouro", personagemId=jogo.ana_id, quantidade=50)
    jogo.ana.acao("dados.rolar", dado="d20", resultados=[7])
    # Ficha reaberta no meio: ao terminar de novo, começa do zero.
    jogo.mesa.ok("POST", f"/api/personagens/{jogo.bia_id}/reabrir", mestre)

    jogo.mesa.ok("POST", "/api/mestre/zerar", mestre)

    sessao = jogo.sessao()
    assert sessao["situacao"] == "preparacao"
    assert (sessao["salaAtualId"], sessao["modoTelao"], sessao["imagemTelaoId"]) == (
        None,
        "espera",
        None,
    )
    for vazio in (
        "imagensReveladas",
        "pistasReveladas",
        "npcsRevelados",
        "iniciativa",
        "rolagens",
        "registro",
        "desfazer",
    ):
        assert sessao[vazio] == [], vazio
    assert sessao["destaqueCelulares"] is None and sessao["rodada"] == 0
    assert sessao["cronometro"]["segundos"] == 0 and sessao["cronometro"]["contandoDesde"] is None
    assert sessao["dadosVirtuais"] == {"todos": False, "porJogador": {}}

    ficha = jogo.ficha()
    assert ficha["estado"] == ficha_antes["estado"]
    assert ficha["escolhas"] == ficha_antes["escolhas"]
    assert ficha["retratoImagemId"] == retrato["id"]
    assert jogo.ficha(jogo.bia_id)["estado"] is None

    # Jogadores, PINs, imagens, código e telão continuam.
    assert [j["nome"] for j in jogo.mesa.ok("GET", "/api/mestre/jogadores", mestre)] == [
        "Ana",
        "Bia",
    ]
    assert jogo.mesa.jogador("Ana")
    assert jogo.mesa.codigo(mestre) == codigo
    assert {i["id"] for i in jogo.mesa.ok("GET", "/api/imagens", mestre)} == {
        cenario["id"],
        retrato["id"],
    }
    visao = jogo.sessao(jogo.token_ana)
    assert visao["personagem"]["estado"] == ficha["estado"]
    assert visao["salaAtual"] is None and visao["pistas"] == [] and visao["npcs"] == []
    assert jogo.sessao(telao)["modo"] == "espera"
    # A mesa zerada volta a funcionar.
    jogo.mestre.acao("sessao.iniciar")


def test_zerar_vale_para_o_heroi_pronto_e_e_so_do_mestre(jogo):
    token = jogo.mesa.jogador("Caio")
    ficha = jogo.mesa.ok("POST", "/api/personagens", token, json={"prontoId": "pronto-teste"})
    ficha_id = ficha["personagem"]["id"]
    jogo.mesa.ok("POST", f"/api/personagens/{ficha_id}/finalizar", token)
    assert jogo.ficha(ficha_id)["escolhas"]["classeId"] == FICHAS["barbaro"]["classeId"]
    jogo.mestre.acao("personagem.dano", personagemId=ficha_id, valor=5)
    assert jogo.mesa.pedir("POST", "/api/mestre/zerar", token).status_code == 403
    jogo.mesa.ok("POST", "/api/mestre/zerar", jogo.token_mestre)
    zerada = jogo.ficha(ficha_id)
    assert zerada["estado"]["pvAtual"] == zerada["derivados"]["pvMaximo"]
