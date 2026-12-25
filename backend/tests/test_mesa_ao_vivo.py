"""Ações da mesa pelo WebSocket: permissões, sessão, personagem, combate, dados e desfazer."""

import time
from contextlib import suppress

import pytest
from starlette.websockets import WebSocketDisconnect

from fichas import FICHAS


class Aparelho:
    """Um WebSocket já identificado. `acao` espera a confirmação do servidor."""

    def __init__(self, mesa, token: str) -> None:
        self.contexto = mesa.cliente.websocket_connect("/ws")
        self.socket = self.contexto.__enter__()
        assert self.socket.receive_json()["tipo"] == "sistema.conectado"
        self.estado = None
        for mensagem in self._pedir("sistema.autenticar", {"token": token}):
            if mensagem["tipo"] == "sessao.estado":
                self.estado = mensagem["dados"]
        assert self.estado is not None

    def fechar(self) -> None:
        with suppress(Exception):
            self.contexto.__exit__(None, None, None)

    def _pedir(self, tipo: str, dados: dict, /) -> list[dict]:
        self.socket.send_json({"tipo": tipo, "dados": dados, "ref": "x"})
        recebidas = []
        while True:
            recebidas.append(self.socket.receive_json())
            if recebidas[-1]["tipo"] in ("acao.confirmada", "sistema.erro"):
                return recebidas

    def acao(self, tipo: str, /, **dados) -> list[dict]:
        recebidas = self._pedir(tipo, dados)
        assert recebidas[-1]["tipo"] == "acao.confirmada", recebidas[-1]
        return recebidas[:-1]

    def recusa(self, tipo: str, /, **dados) -> str:
        recebidas = self._pedir(tipo, dados)
        assert recebidas[-1]["tipo"] == "sistema.erro", recebidas
        assert recebidas[-1]["dados"]["ref"] == "x"
        return recebidas[-1]["dados"]["mensagem"]


class Jogo:
    """Mestre, Ana (bárbaro, 27 PV) e Bia (clérigo), com as fichas finalizadas."""

    def __init__(self, mesa) -> None:
        self.mesa = mesa
        self.token_mestre = mesa.mestre()
        self.token_ana, self.ana_id = self._ficha("Ana", "barbaro")
        self.token_bia, self.bia_id = self._ficha("Bia", "clerigo")
        self.mestre = Aparelho(mesa, self.token_mestre)
        self.ana = Aparelho(mesa, self.token_ana)

    def _ficha(self, nome: str, classe: str) -> tuple[str, str]:
        token = self.mesa.jogador(nome)
        corpo = {"escolhas": FICHAS[classe]}
        ficha = self.mesa.ok("POST", "/api/personagens", token, json=corpo)["personagem"]["id"]
        self.mesa.ok("POST", f"/api/personagens/{ficha}/finalizar", token)
        return token, ficha

    def sessao(self, token: str | None = None) -> dict:
        return self.mesa.ok("GET", "/api/sessao", token or self.token_mestre)

    def ficha(self, id_: str | None = None) -> dict:
        return self.mesa.ok("GET", f"/api/personagens/{id_ or self.ana_id}", self.token_mestre)

    def estado(self, id_: str | None = None) -> dict:
        return self.ficha(id_)["estado"]

    def combatente(self, nome: str, token: str | None = None) -> dict:
        [achado] = [c for c in self.sessao(token)["iniciativa"] if c["nome"] == nome]
        return achado


@pytest.fixture
def jogo(mesa):
    jogo = Jogo(mesa)
    yield jogo
    jogo.ana.fechar()
    jogo.mestre.fechar()


# --- Entrada e permissões ---


def test_sem_autenticar_nao_recebe_estado_nem_age(mesa):
    with mesa.cliente.websocket_connect("/ws") as socket:
        socket.receive_json()
        socket.send_json({"tipo": "sessao.iniciar", "dados": {}})
        resposta = socket.receive_json()
        assert resposta["tipo"] == "sistema.erro"
        assert "autenticar" in resposta["dados"]["mensagem"]


def test_token_invalido_fecha_a_conexao(mesa):
    with mesa.cliente.websocket_connect("/ws") as socket:
        socket.receive_json()
        socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": "nada"}})
        assert socket.receive_json()["tipo"] == "sistema.erro"
        with pytest.raises(WebSocketDisconnect) as fechada:
            socket.receive_json()
        assert fechada.value.code == 4401


def test_redefinir_o_pin_desconecta_o_jogador(jogo):
    [ana, _] = jogo.mesa.ok("GET", "/api/mestre/jogadores", jogo.token_mestre)
    url = f"/api/mestre/jogadores/{ana['id']}/pin"
    jogo.mesa.ok("PUT", url, jogo.token_mestre, json={"pin": "9999"})
    with pytest.raises(WebSocketDisconnect) as fechada:
        while True:
            jogo.ana.socket.receive_json()
    assert fechada.value.code == 4401


def test_jogador_so_mexe_no_que_e_dele(jogo):
    for tipo, dados in [
        ("sessao.iniciar", {}),
        ("revelar.pista", {"pistaId": "pista-segredo"}),
        ("personagem.pv", {"personagemId": jogo.ana_id, "valor": 27}),
        ("combate.iniciar", {}),
        ("personagem.dano", {"personagemId": jogo.bia_id, "valor": 3}),
        ("personagem.dano", {"personagemId": "per-nao-existe", "valor": 3}),
    ]:
        assert jogo.ana.recusa(tipo, **dados) == "Você não tem permissão para isso.", tipo
    assert jogo.estado(jogo.bia_id)["pvAtual"] == jogo.ficha(jogo.bia_id)["derivados"]["pvMaximo"]
    assert jogo.sessao()["situacao"] == "preparacao"


def test_telao_nao_age(jogo):
    telao = Aparelho(jogo.mesa, jogo.mesa.telao(jogo.token_mestre))
    for tipo, dados in [
        ("sessao.iniciar", {}),
        ("personagem.dano", {"personagemId": jogo.ana_id, "valor": 3}),
        ("dados.rolar", {"dado": "d20", "resultados": [3]}),
    ]:
        assert telao.recusa(tipo, **dados) == "Você não tem permissão para isso.", tipo
    telao.fechar()


def test_mensagem_invalida_diz_o_campo_e_nao_derruba(jogo):
    erro = jogo.mestre.recusa("personagem.dano", personagemId=jogo.ana_id, valor=-1)
    assert erro == "Dados inválidos em dados.valor."
    grande = jogo.ana.recusa(
        "personagem.item", personagemId=jogo.ana_id, nome="x" * 121, quantidade=1
    )
    assert grande == "Dados inválidos em dados.nome."
    assert jogo.mestre.recusa("nada.disso") == "Mensagem não reconhecida."
    jogo.mestre.acao("sessao.iniciar")


# --- Sessão ---


def test_iniciar_pausar_encerrar_e_cronometro(jogo):
    assert jogo.mestre.recusa("sessao.pausar")
    jogo.mestre.acao("sessao.sala", salaId="sala-teste")
    jogo.mestre.acao("sessao.iniciar")
    time.sleep(0.25)
    jogo.mestre.acao("sessao.pausar")
    pausada = jogo.sessao()["cronometro"]
    assert pausada["contandoDesde"] is None
    assert 0.2 <= pausada["segundos"] < 5
    [sala] = pausada["salas"]
    assert sala["previstoMinutos"] == 5 and sala["segundos"] == pausada["segundos"]
    time.sleep(0.25)
    assert jogo.sessao()["cronometro"] == pausada  # Pausada não conta.
    jogo.mestre.acao("sessao.iniciar")
    assert jogo.sessao()["cronometro"]["contandoDesde"]
    jogo.mestre.acao("sessao.encerrar")
    assert jogo.sessao()["situacao"] == "encerrada"
    assert "cronometro" not in jogo.sessao(jogo.token_ana)


def test_sala_revelacoes_e_telao(jogo):
    mesa, mestre = jogo.mesa, jogo.token_mestre
    cenario = mesa.enviar_imagem(mestre, titulo="O salão", id="cenario-teste")
    telao = mesa.telao(mestre)
    jogo.mestre.acao("sessao.iniciar")
    jogo.mestre.acao("sessao.sala", salaId="sala-teste")
    jogo.mestre.acao("sessao.telao", modo="cenario")
    visao = jogo.sessao(telao)
    assert visao["modo"] == "cenario"
    assert visao["salaAtual"]["cenarioImagemId"] == visao["imagemTelao"]["id"] != cenario["id"]
    assert mesa.pedir("GET", visao["imagemTelao"]["url"], telao).status_code == 200

    jogo.mestre.acao("revelar.pista", pistaId="pista-segredo")
    jogo.mestre.acao("revelar.pista", pistaId="pista-segredo")
    jogo.mestre.acao("revelar.npc", npcId="velho-teste")
    jogo.mestre.acao("revelar.imagem", imagemId=cenario["id"])
    visao = jogo.sessao(telao)
    [pista], [npc], [imagem] = visao["pistas"], visao["npcs"], visao["imagensReveladas"]
    assert pista["id"].startswith("p-") and npc["id"].startswith("n-")
    assert imagem["id"] == visao["imagemTelao"]["id"]
    jogo.mestre.acao("revelar.pista", pistaId="pista-segredo", revelada=False)
    jogo.mestre.acao("revelar.npc", npcId="velho-teste", revelado=False)
    visao = jogo.sessao(telao)
    assert visao["pistas"] == visao["npcs"] == []
    assert jogo.mestre.recusa("sessao.telao", modo="imagem")
    assert jogo.mestre.recusa("sessao.sala", salaId="outra")


# --- Personagem ---


def test_vida_e_morte_pelo_websocket(jogo):
    jogo.ana.acao("personagem.pv-temporario", personagemId=jogo.ana_id, valor=5)
    jogo.ana.acao("personagem.dano", personagemId=jogo.ana_id, valor=8)
    assert (jogo.estado()["pvTemporario"], jogo.estado()["pvAtual"]) == (0, 24)
    jogo.mestre.acao("personagem.dano", personagemId=jogo.ana_id, valor=24)
    assert jogo.estado()["condicoes"] == ["inconsciente", "caido"]
    jogo.ana.acao("personagem.teste-morte", personagemId=jogo.ana_id, resultado=1)
    assert jogo.estado()["testesContraMorte"] == {"sucessos": 0, "falhas": 2}
    rolagem = jogo.sessao(jogo.token_ana)["rolagens"][-1]
    assert (rolagem["fonte"], rolagem["total"], rolagem["autorId"]) == ("fisico", 1, jogo.ana_id)
    jogo.ana.acao("personagem.cura", personagemId=jogo.ana_id, valor=4)
    estado = jogo.estado()
    assert (estado["pvAtual"], estado["condicoes"]) == (4, ["caido"])
    assert estado["testesContraMorte"] == {"sucessos": 0, "falhas": 0}


def test_recursos_inventario_e_descansos(jogo):
    ana, eu = jogo.ana, jogo.ana_id
    ana.acao("personagem.uso", personagemId=eu, usoId="barbaro-furia", quantidade=2)
    assert ana.recusa("personagem.uso", personagemId=eu, usoId="barbaro-furia", quantidade=1)
    ana.acao("personagem.item", personagemId=eu, nome="Poção de cura", quantidade=2)
    ana.acao("personagem.item", personagemId=eu, nome="Poção de cura", quantidade=-1)
    pocoes = [i for i in jogo.estado()["inventario"] if i["nome"] == "Poção de cura"]
    assert [i["quantidade"] for i in pocoes] == [1]
    ana.acao("personagem.item", personagemId=eu, nome="Poção de cura", quantidade=-1)
    assert "Poção de cura" not in [i["nome"] for i in jogo.estado()["inventario"]]
    ouro = jogo.estado()["pecasDeOuro"]
    ana.acao("personagem.ouro", personagemId=eu, quantidade=10)
    assert jogo.estado()["pecasDeOuro"] == ouro + 10
    assert ana.recusa("personagem.ouro", personagemId=eu, quantidade=-9999)
    ana.acao("personagem.condicao", personagemId=eu, condicaoId="envenenado", ativa=True)
    ana.acao("personagem.inspiracao", personagemId=eu, inspiracao=True)
    assert jogo.estado()["condicoes"] == ["envenenado"] and jogo.estado()["inspiracao"]

    ana.acao("personagem.dano", personagemId=eu, valor=20)
    ana.acao("personagem.descanso", personagemId=eu, tipo="curto", resultados=[5])
    estado = jogo.estado()
    constituicao = jogo.ficha()["derivados"]["modificadores"]["constituicao"]
    assert estado["pvAtual"] == 7 + 5 + constituicao
    assert estado["usosGastos"] == {"barbaro-furia": 1}  # O curto devolve 1 uso de Fúria.
    assert estado["dadosVidaGastos"] == 1
    ana.acao("personagem.descanso", personagemId=eu, tipo="longo")
    estado = jogo.estado()
    assert (estado["pvAtual"], estado["usosGastos"], estado["dadosVidaGastos"]) == (27, {}, 0)


def test_espacos_de_magia(jogo):
    bia = {"personagemId": jogo.bia_id, "circulo": 1}
    total = jogo.ficha(jogo.bia_id)["derivados"]["espacosMagia"][0]["total"]
    jogo.mestre.acao("personagem.espaco-magia", **bia, quantidade=total)
    assert jogo.mestre.recusa("personagem.espaco-magia", **bia, quantidade=1)
    assert jogo.estado(jogo.bia_id)["espacosMagiaGastos"] == [{"circulo": 1, "gastos": total}]
    jogo.mestre.acao("personagem.espaco-magia", **bia, quantidade=-total)
    assert jogo.estado(jogo.bia_id)["espacosMagiaGastos"] == []


# --- Combate ---


def test_combate_do_encontro_com_copias_turnos_e_estado_aproximado(jogo):
    mestre = jogo.mestre
    assert mestre.recusa("combate.proximo-turno")
    mestre.acao("combate.iniciar", encontroId="encontro-teste")
    combate = jogo.sessao()
    assert combate["rodada"] == 1 and combate["turnoCombatenteId"] is None
    nomes = [c["nome"] for c in combate["iniciativa"]]
    assert {"Vulto 1", "Vulto 2"} <= set(nomes) and len(nomes) == 4
    assert all(c["id"].startswith("c-") for c in combate["iniciativa"])
    vultos = [c for c in combate["iniciativa"] if c["tipo"] == "monstro"]
    assert vultos[0]["iniciativa"] == vultos[1]["iniciativa"]  # Iguais rolam uma vez.
    assert all(c["aguardandoIniciativa"] for c in combate["iniciativa"] if c not in vultos)

    ana = next(c for c in combate["iniciativa"] if c["referenciaId"] == jogo.ana_id)
    bia = next(c for c in combate["iniciativa"] if c["referenciaId"] == jogo.bia_id)
    jogo.ana.acao("combate.iniciativa", combatenteId=ana["id"], valor=30)
    # Iniciativa se informa uma vez; corrigir é com o mestre.
    assert jogo.ana.recusa("combate.iniciativa", combatenteId=ana["id"], valor=40)
    assert jogo.ana.recusa("combate.iniciativa", combatenteId=bia["id"], valor=30)
    assert jogo.ana.recusa("combate.iniciativa", combatenteId=vultos[0]["id"], valor=1)
    mestre.acao("combate.iniciativa", combatenteId=bia["id"], valor=30)
    assert [c["id"] for c in jogo.sessao()["iniciativa"]][:2] == [ana["id"], bia["id"]]
    ordem = [c["id"] for c in jogo.sessao()["iniciativa"]]
    trocada = [ordem[1], ordem[0], *ordem[2:]]
    mestre.acao("combate.desempate", ids=trocada)
    assert [c["id"] for c in jogo.sessao()["iniciativa"]] == trocada
    assert mestre.recusa("combate.desempate", ids=[*ordem[2:], *ordem[:2]])

    for esperado in trocada:
        mestre.acao("combate.proximo-turno")
        assert jogo.sessao()["turnoCombatenteId"] == esperado
    mestre.acao("combate.proximo-turno")
    assert (jogo.sessao()["rodada"], jogo.sessao()["turnoCombatenteId"]) == (2, trocada[0])

    alvo = jogo.combatente("Vulto 1")["id"]
    for dano, pv, publico in [(1, 76, "ferido"), (38, 38, "muito-ferido"), (38, 0, "derrotado")]:
        mestre.acao("combate.dano", combatenteId=alvo, danos=[{"valor": dano}])
        assert jogo.combatente("Vulto 1")["pvAtual"] == pv
        assert jogo.combatente("Vulto 1", jogo.token_ana)["estado"] == publico
    # Derrotado perde a vez.
    for _ in range(3):
        mestre.acao("combate.proximo-turno")
        assert jogo.sessao()["turnoCombatenteId"] != alvo
    mestre.acao("combate.cura", combatenteId=alvo, valor=999)
    assert jogo.combatente("Vulto 1")["pvAtual"] == 77
    mestre.acao("combate.encerrar")
    assert (jogo.sessao()["rodada"], jogo.sessao()["iniciativa"]) == (0, [])


def test_pv_temporario_resistencia_condicao_oculto_e_remocao(jogo):
    mestre, token = jogo.mestre, jogo.token_mestre
    monstro = jogo.mesa.ok("GET", "/api/monstros/vulto-teste", token)
    monstro["id"] = "vulto-resistente"
    monstro["mestre"]["estatisticas"] |= {
        "resistencias": ["necrotico"],
        "vulnerabilidades": ["contundente"],
        "imunidadesCondicao": ["envenenado"],
    }
    jogo.mesa.ok("POST", "/api/monstros", token, json=monstro)
    mestre.acao("combate.iniciar", personagemIds=[jogo.ana_id])
    mestre.acao(
        "combate.adicionar",
        monstroId="vulto-resistente",
        nome="Cavaleiro",
        iniciativa=15,
        pvTemporario=10,
    )
    alvo = jogo.combatente("Cavaleiro")["id"]
    assert jogo.combatente("Cavaleiro")["pvTemporario"] == 10
    # 9 necrótico vira 4; 3 contundente vira 6. Os 10 temporários saem primeiro.
    danos = [{"valor": 9, "tipoDano": "necrotico"}, {"valor": 3, "tipoDano": "contundente"}]
    mestre.acao("combate.dano", combatenteId=alvo, danos=danos)
    cavaleiro = jogo.combatente("Cavaleiro")
    assert (cavaleiro["pvAtual"], cavaleiro["pvTemporario"]) == (77, 0)
    assert jogo.combatente("Cavaleiro", jogo.token_ana)["estado"] == "ileso"
    mestre.acao("combate.pv-temporario", combatenteId=alvo, valor=5)
    mestre.acao("combate.pv-temporario", combatenteId=alvo, valor=3)
    assert jogo.combatente("Cavaleiro")["pvTemporario"] == 3  # Não se somam.
    mestre.acao("combate.cura", combatenteId=alvo, valor=5)
    assert jogo.combatente("Cavaleiro")["pvTemporario"] == 3
    assert "pvTemporario" not in jogo.combatente("Cavaleiro", jogo.token_ana)

    assert mestre.recusa("combate.condicao", combatenteId=alvo, condicaoId="envenenado", ativa=True)
    mestre.acao("combate.condicao", combatenteId=alvo, condicaoId="caido", ativa=True)
    assert jogo.combatente("Cavaleiro", jogo.token_ana)["condicoes"] == ["caido"]

    mestre.acao("combate.proximo-turno")  # O Cavaleiro (15) antes de Ana, sem iniciativa.
    assert jogo.sessao()["turnoCombatenteId"] == alvo
    mestre.acao("combate.editar", combatenteId=alvo, oculto=True)
    visao = jogo.sessao(jogo.token_ana)
    assert visao["turnoCombatenteId"] is None
    assert "Cavaleiro" not in [c["nome"] for c in visao["iniciativa"]]
    mestre.acao("combate.remover", combatenteId=alvo)
    atual = jogo.sessao()
    assert atual["turnoCombatenteId"] == atual["iniciativa"][0]["id"]
    mestre.acao("combate.remover", combatenteId=atual["turnoCombatenteId"])
    assert jogo.sessao()["iniciativa"] == [] and jogo.sessao()["turnoCombatenteId"] is None


def test_dano_no_personagem_pelo_combate_e_o_mesmo_da_ficha(jogo):
    jogo.mestre.acao("combate.iniciar")
    nome = jogo.ficha()["escolhas"]["nome"]
    [ana] = [c for c in jogo.sessao()["iniciativa"] if c["referenciaId"] == jogo.ana_id]
    jogo.mestre.acao("combate.dano", combatenteId=ana["id"], danos=[{"valor": 7}])
    assert jogo.estado()["pvAtual"] == 20
    jogo.ana.acao("personagem.condicao", personagemId=jogo.ana_id, condicaoId="cego", ativa=True)
    [ana] = [c for c in jogo.sessao()["iniciativa"] if c["nome"] == nome]
    assert (ana["pvAtual"], ana["condicoes"]) == (20, ["cego"])


# --- Dados ---


def test_dado_fisico_e_o_padrao_e_virtual_so_liberado(jogo):
    ana = jogo.ana
    ana.acao("dados.rolar", dado="d20", modo="vantagem", resultados=[4, 17], modificador=3)
    rolagem = jogo.sessao()["rolagens"][-1]
    assert (rolagem["fonte"], rolagem["total"], rolagem["secreta"]) == ("fisico", 20, False)
    assert ana.recusa("dados.rolar", dado="d20", fonte="virtual")
    assert ana.recusa("dados.rolar", dado="d20", resultados=[3], secreta=True)
    assert ana.recusa("personagem.teste-morte", personagemId=jogo.ana_id)

    jogo.mestre.acao("sessao.dados-virtuais", liberado=True)
    assert jogo.sessao(jogo.token_ana)["dadosVirtuais"] is True
    for dado in ("d4", "d6", "d8", "d10", "d12", "d20", "d100"):
        ana.acao("dados.rolar", dado=dado, quantidade=3, fonte="virtual")
        rolagem = jogo.sessao()["rolagens"][-1]
        assert len(rolagem["resultados"]) == 3 and rolagem["fonte"] == "virtual"
        assert all(1 <= r <= int(dado[1:]) for r in rolagem["resultados"])
    ana.acao("dados.rolar", dado="d20", modo="desvantagem", fonte="virtual")
    rolagem = jogo.sessao()["rolagens"][-1]
    assert rolagem["total"] == min(rolagem["resultados"]) and len(rolagem["resultados"]) == 2

    jogo.mestre.acao("sessao.dados-virtuais", personagemId=jogo.ana_id, liberado=False)
    assert ana.recusa("dados.rolar", dado="d20", fonte="virtual")
    jogo.mestre.acao("sessao.dados-virtuais", liberado=False)
    jogo.mestre.acao("sessao.dados-virtuais", personagemId=jogo.ana_id, liberado=True)
    ana.acao("dados.rolar", dado="d20", fonte="virtual")


def test_rolagem_secreta_so_o_mestre_ve(jogo):
    jogo.mestre.acao("dados.rolar", dado="d20", resultados=[9], secreta=True, motivo="emboscada")
    jogo.mestre.acao("dados.rolar", dado="d6", fonte="virtual", secreta=True)
    jogo.mestre.acao("dados.rolar", dado="d8", resultados=[2])
    assert len(jogo.sessao()["rolagens"]) == 3
    assert [r["dado"] for r in jogo.sessao(jogo.token_ana)["rolagens"]] == ["d8"]
    assert jogo.sessao()["desfazer"] == []  # Rolagem avulsa não é ação de sessão.


# --- Desfazer ---


def _sem_volatil(sessao: dict) -> dict:
    return {k: v for k, v in sessao.items() if k not in ("desfazer", "registro", "rolagens")}


def test_desfazer_restaura_o_estado_exato(jogo):
    mestre = jogo.mestre
    mestre.acao("combate.iniciar", encontroId="encontro-teste")
    antes = []
    vulto = jogo.combatente("Vulto 1")["id"]
    acoes = [
        ("sessao.iniciar", {}),
        ("personagem.dano", {"personagemId": jogo.ana_id, "valor": 99}),
        ("combate.dano", {"combatenteId": vulto, "danos": [{"valor": 50}]}),
        ("revelar.pista", {"pistaId": "pista-segredo"}),
        ("sessao.sala", {"salaId": "sala-teste"}),
        ("combate.proximo-turno", {}),
        ("sessao.pausar", {}),
        ("combate.encerrar", {}),
    ]
    for tipo, dados in acoes:
        antes.append((_sem_volatil(jogo.sessao()), jogo.sessao()["registro"]))
        mestre.acao(tipo, **dados)
    for foto, registro in reversed(antes):
        mestre.acao("sessao.desfazer", acaoId=jogo.sessao()["desfazer"][0]["id"])
        assert _sem_volatil(jogo.sessao()) == foto
        # O registro volta ao que era, mais a anotação (só do mestre) de cada desfazer.
        atual = jogo.sessao()["registro"]
        assert [r for r in atual if not r["texto"].startswith("Desfeito")] == registro


def test_desfazer_avisa_quando_outro_agiu_depois(jogo):
    jogo.mestre.acao("personagem.dano", personagemId=jogo.ana_id, valor=3)
    vista = jogo.sessao()["desfazer"][0]["id"]
    jogo.ana.acao("personagem.cura", personagemId=jogo.ana_id, valor=1)
    erro = jogo.mestre.recusa("sessao.desfazer", acaoId=vista)
    assert "Ana" in erro and "Cura" in erro
    assert jogo.estado()["pvAtual"] == 25
    assert jogo.ana.recusa("sessao.desfazer", acaoId=vista)


def test_desfazer_guarda_so_as_ultimas_vinte(jogo):
    for _ in range(22):
        jogo.mestre.acao("personagem.dano", personagemId=jogo.ana_id, valor=1)
    assert len(jogo.sessao()["desfazer"]) == 20
    for _ in range(20):
        jogo.mestre.acao("sessao.desfazer", acaoId=jogo.sessao()["desfazer"][0]["id"])
    assert jogo.estado()["pvAtual"] == 25
    assert jogo.mestre.recusa("sessao.desfazer", acaoId="a-1") == "Não há o que desfazer."


def test_desfazer_nao_apaga_o_que_mudou_por_outro_caminho(jogo):
    mesa, mestre = jogo.mesa, jogo.token_mestre
    um, dois = (mesa.enviar_imagem(mestre)["id"] for _ in range(2))
    jogo.mestre.acao("revelar.imagem", imagemId=um)
    mesa.ok("PUT", f"/api/imagens/{dois}/revelada", mestre, json={"revelada": True})
    acao = jogo.sessao()["desfazer"][0]["id"]
    assert "outro caminho" in jogo.mestre.recusa("sessao.desfazer", acaoId=acao)
    assert jogo.sessao()["imagensReveladas"] == [um, dois]
    assert jogo.sessao()["desfazer"] == []
