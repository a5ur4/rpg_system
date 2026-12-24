"""O mestre remove um jogador (nome digitado errado, lugar ocupado)."""

from app.db.escrita import escrita
from app.models import SessaoDB
from app.servicos.visao import ID_SESSAO
from fichas import FICHAS
from mesa import imagem


def arquivos(mesa) -> list:
    return list((mesa.config.data_dir / "uploads").glob("*"))


def jogadores(mesa, mestre) -> list[str]:
    return [j["nome"] for j in mesa.ok("GET", "/api/mestre/jogadores", mestre)]


def quem(mesa, token) -> str:
    return mesa.ok("GET", "/api/acesso", token)["jogadorId"]


def test_remove_jogador_sem_ficha_e_desconecta_os_aparelhos(mesa):
    mestre = mesa.mestre()
    celular, tablet = mesa.jogador("Anna"), mesa.jogador("Anna")
    bia = mesa.jogador("Bia")
    url = f"/api/mestre/jogadores/{quem(mesa, celular)}"
    for token, status in [(bia, 403), (celular, 403), (mesa.telao(mestre), 403), (None, 401)]:
        assert mesa.pedir("DELETE", url, token).status_code == status
    assert mesa.pedir("DELETE", url, mestre).status_code == 204
    for token in (celular, tablet):
        assert mesa.pedir("GET", "/api/acesso", token).status_code == 401
    assert jogadores(mesa, mestre) == ["Bia"]
    assert mesa.pedir("DELETE", url, mestre).status_code == 404
    # O nome fica livre, até com outro PIN.
    assert mesa.jogador("Anna", "9999")


def test_jogador_com_ficha_so_sai_com_confirmacao(mesa):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    corpo = {"escolhas": FICHAS["barbaro"]}
    ficha = mesa.ok("POST", "/api/personagens", ana, json=corpo)["personagem"]
    envio = {"arquivo": ("eu.png", imagem(), "image/png")}
    base = f"/api/personagens/{ficha['id']}"
    retrato = mesa.ok("POST", f"{base}/retrato", ana, files=envio)["retratoImagemId"]
    mesa.ok("POST", f"{base}/finalizar", ana)
    do_mestre = mesa.enviar_imagem(mestre, tipo="personagem")
    mesa.ok("PUT", f"/api/imagens/{retrato}/revelada", mestre, json={"revelada": True})
    url = f"/api/mestre/jogadores/{quem(mesa, ana)}"
    combatente = {
        "id": "c-1",
        "tipo": "personagem",
        "referenciaId": ficha["id"],
        "nome": "Grum",
        "iniciativa": 12,
        "pvAtual": 20,
        "pvMaximo": 25,
        "ca": 14,
    }

    async def em_combate():
        async with mesa.app.state.sessoes() as db, escrita(db):
            sala = await db.get_one(SessaoDB, ID_SESSAO)
            sala.iniciativa = [combatente]
            sala.turno_combatente_id = "c-1"
            sala.dados_virtuais = {"todos": False, "porJogador": {ficha["id"]: True}}
            await db.commit()

    mesa.cliente.portal.call(em_combate)

    recusa = mesa.pedir("DELETE", url, mestre)
    assert recusa.status_code == 409 and "apagarFicha=true" in recusa.json()["detail"]
    assert mesa.ok("GET", base, ana)["retratoImagemId"] == retrato
    assert len(arquivos(mesa)) == 6

    assert mesa.pedir("DELETE", f"{url}?apagarFicha=true", mestre).status_code == 204
    assert jogadores(mesa, mestre) == []
    assert mesa.pedir("GET", base, mestre).status_code == 404
    assert mesa.ok("GET", "/api/personagens/grupo", mestre) == []
    # O retrato que ele enviou some; a imagem do mestre fica.
    assert [i["id"] for i in mesa.ok("GET", "/api/imagens", mestre)] == [do_mestre["id"]]
    assert len(arquivos(mesa)) == 3
    sessao = mesa.ok("GET", "/api/sessao", mestre)
    assert sessao["imagensReveladas"] == [] and sessao["iniciativa"] == []
    assert sessao["turnoCombatenteId"] is None
    assert sessao["dadosVirtuais"]["porJogador"] == {}


def test_remover_junto_com_o_login_dele_nao_quebra(mesa):
    mestre = mesa.mestre()
    codigo = mesa.codigo(mestre)
    entrada = {"json": {"codigo": codigo, "nome": "Ana", "pin": "1234"}}
    for _ in range(5):
        url = f"/api/mestre/jogadores/{quem(mesa, mesa.jogador('Ana'))}"
        login, remocao = mesa.juntos(
            ("POST", "/api/acesso/jogador", None, entrada), ("DELETE", url, mestre)
        )
        assert login.status_code == 200 and remocao.status_code == 204
        # Ou o login veio antes (e caiu), ou veio depois (e criou o jogador de novo).
        ainda_entra = mesa.pedir("GET", "/api/acesso", login.json()["token"]).status_code == 200
        assert jogadores(mesa, mestre) == (["Ana"] if ainda_entra else [])
        for j in mesa.ok("GET", "/api/mestre/jogadores", mestre):
            mesa.ok("DELETE", f"/api/mestre/jogadores/{j['id']}", mestre)
