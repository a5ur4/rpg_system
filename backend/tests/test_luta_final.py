"""A luta contra o chefe: trocar o bloco do monstro, Dreno de Vida e CA alterada por magia."""

import asyncio
import json

import pytest
import test_mesa_ao_vivo as ao_vivo
import test_tempo_real as tempo_real
from test_mesa_robusta import no_banco

from app.models import PersonagemDB

Aparelho = ao_vivo.Aparelho
cena, servidor = tempo_real.cena, tempo_real.servidor

SEM_PERMISSAO = "Você não tem permissão para isso."
SEVERIDADE = ["ileso", "ferido", "muito-ferido", "derrotado"]


class Jogo(ao_vivo.Jogo):
    """A mesa dos outros testes (Ana bárbara, 27 PV; Bia clériga) e Íris, maga de CA 12."""

    def __init__(self, mesa) -> None:
        super().__init__(mesa)
        self.token_iris, self.iris_id = self._ficha("Íris", "mago")
        self.iris = Aparelho(mesa, self.token_iris)

    def acao(self, tipo: str, /, **dados) -> None:
        self.mestre.acao(tipo, **dados)

    def desfazer(self) -> None:
        self.acao("sessao.desfazer", acaoId=self.sessao()["desfazer"][0]["id"])

    def resumo(self, id_: str, token: str) -> dict:
        return next(p for p in self.sessao(token)["grupo"] if p["id"] == id_)

    def na_iniciativa(self, id_: str) -> dict:
        return next(c for c in self.sessao()["iniciativa"] if c["referenciaId"] == id_)


@pytest.fixture
def jogo(mesa):
    jogo = Jogo(mesa)
    yield jogo
    for aparelho in (jogo.ana, jogo.iris, jogo.mestre):
        aparelho.fechar()


@pytest.fixture
def telao(jogo):
    return jogo.mesa.telao(jogo.token_mestre)


def _blocos(pedir, token: str, imagem_do_fraco: str = "monstro-teste") -> None:
    """O chefe (82 PV, resiste a necrótico) e o enfraquecido (45 PV), criados pelo mestre."""
    base = pedir("GET", "/api/monstros/vulto-teste", token)
    for id_, nome, imagem, mudancas in [
        (
            "vulto-chefe",
            "Cavaleiro",
            "monstro-teste",
            {"pv": 82, "ca": 14, "resistencias": ["necrotico"]},
        ),
        ("vulto-fraco", "Cavaleiro vacilante", imagem_do_fraco, {"pv": 45, "ca": 11}),
    ]:
        monstro = json.loads(json.dumps(base))
        monstro["id"] = id_
        monstro["nomeOriginal"] = f"SEGREDO-{id_}"
        monstro["publico"] |= {"nome": nome, "imagemId": imagem}
        monstro["mestre"]["estatisticas"] |= mudancas
        pedir("POST", "/api/monstros", token, json=monstro)


def _luta(jogo, **extra) -> str:
    """Combate com Ana e o chefe, que está com a vez. Devolve o id do chefe no combate."""
    _blocos(jogo.mesa.ok, jogo.token_mestre)
    jogo.acao("combate.iniciar", personagemIds=[jogo.ana_id])
    jogo.acao("combate.adicionar", monstroId="vulto-chefe", iniciativa=15, **extra)
    jogo.acao("combate.proximo-turno")
    return jogo.combatente("Cavaleiro")["id"]


def _trocar(jogo, alvo: str, para: str = "vulto-fraco", **extra) -> None:
    dados = {"combatenteId": alvo, "monstroId": para} | extra
    jogo.acao("combate.trocar-bloco", **dados)


def _ferir(jogo, alvo: str, valor: int, tipo: str | None = None) -> None:
    jogo.acao("combate.dano", combatenteId=alvo, danos=[{"valor": valor, "tipoDano": tipo}])


def _publico(jogo, alvo: str) -> dict:
    return next(c for c in jogo.sessao(jogo.token_ana)["iniciativa"] if c["id"] == alvo)


def _mestre(jogo, alvo: str) -> dict:
    return next(c for c in jogo.sessao()["iniciativa"] if c["id"] == alvo)


# --- Troca de bloco ---


def test_trocar_bloco_no_turno_dele_mantem_o_resto(jogo):
    alvo = _luta(jogo, pvTemporario=0)
    _ferir(jogo, alvo, 44, "necrotico")  # Resistência: 22.
    jogo.acao("combate.pv-temporario", combatenteId=alvo, valor=5)
    jogo.acao("combate.condicao", combatenteId=alvo, condicaoId="caido", ativa=True)
    antes, sessao = _mestre(jogo, alvo), jogo.sessao()
    assert (antes["pvAtual"], antes["pvMaximo"], _publico(jogo, alvo)["estado"]) == (
        60,
        82,
        "ferido",
    )
    assert sessao["turnoCombatenteId"] == alvo
    posicao = [c["id"] for c in sessao["iniciativa"]].index(alvo)

    _trocar(jogo, alvo)
    depois = _mestre(jogo, alvo)
    assert depois == antes | {
        "referenciaId": "vulto-fraco",
        "pvAtual": 45,
        "pvMaximo": 45,
        "ca": 11,
        "melhorEstadoPublico": "ferido",
    }
    atual = jogo.sessao()
    assert atual["turnoCombatenteId"] == alvo and atual["rodada"] == sessao["rodada"]
    assert [c["id"] for c in atual["iniciativa"]].index(alvo) == posicao
    assert _publico(jogo, alvo)["estado"] == "ferido"

    # As resistências são as do bloco novo (nenhuma): os 5 temporários saem primeiro.
    _ferir(jogo, alvo, 10, "necrotico")
    assert (_mestre(jogo, alvo)["pvAtual"], _mestre(jogo, alvo)["pvTemporario"]) == (40, 0)

    # Desfazer o dano e a troca, e refazer.
    jogo.desfazer()
    assert _mestre(jogo, alvo) == depois
    jogo.desfazer()
    assert _mestre(jogo, alvo) == antes
    assert jogo.sessao()["turnoCombatenteId"] == alvo
    _ferir(jogo, alvo, 10, "necrotico")
    assert _mestre(jogo, alvo)["pvTemporario"] == 0 and _mestre(jogo, alvo)["pvAtual"] == 60
    jogo.desfazer()
    _trocar(jogo, alvo)
    assert _mestre(jogo, alvo) == depois


@pytest.mark.parametrize(
    ("dano", "antes", "depois"),
    [
        (0, "ileso", "ileso"),
        (22, "ferido", "ferido"),  # 60/82 vira 45/45.
        (42, "muito-ferido", "muito-ferido"),  # 40/82 vira 40/45.
        (52, "muito-ferido", "muito-ferido"),  # 30/82 vira 30/45.
        (82, "derrotado", "derrotado"),
    ],
)
def test_troca_nunca_melhora_o_que_as_telas_veem(jogo, dano, antes, depois):
    alvo = _luta(jogo)
    _ferir(jogo, alvo, dano)
    assert _publico(jogo, alvo)["estado"] == antes
    _trocar(jogo, alvo)
    assert _publico(jogo, alvo)["estado"] == depois
    # Nem indo e voltando entre os blocos.
    pior = SEVERIDADE.index(depois)
    for bloco in ["vulto-chefe", "vulto-fraco", "vulto-fraco", "vulto-teste", "vulto-chefe"]:
        _trocar(jogo, alvo, bloco)
        agora = SEVERIDADE.index(_publico(jogo, alvo)["estado"])
        assert agora >= pior, bloco
        pior = agora


def test_cura_depois_da_troca_volta_a_melhorar_o_estado(jogo):
    alvo = _luta(jogo)
    _ferir(jogo, alvo, 22)
    _trocar(jogo, alvo)
    jogo.acao("combate.cura", combatenteId=alvo, valor=10)  # Já está cheio: nada muda.
    assert _publico(jogo, alvo)["estado"] == "ferido"
    _ferir(jogo, alvo, 5)
    jogo.acao("combate.cura", combatenteId=alvo, valor=99)
    assert _publico(jogo, alvo)["estado"] == "ileso"
    assert _mestre(jogo, alvo)["melhorEstadoPublico"] is None


def test_oculto_continua_oculto_depois_da_troca(jogo):
    alvo = _luta(jogo, oculto=True)
    _trocar(jogo, alvo)
    assert _mestre(jogo, alvo)["oculto"] is True
    assert alvo not in [c["id"] for c in jogo.sessao(jogo.token_ana)["iniciativa"]]
    assert jogo.sessao(jogo.token_ana)["turnoCombatenteId"] is None


def test_nome_e_imagem_publicos_so_mudam_se_o_mestre_pedir(jogo):
    token = jogo.token_mestre
    velha = jogo.mesa.enviar_imagem(token, id="monstro-teste", tipo="monstro")["id"]
    nova = jogo.mesa.enviar_imagem(token, tipo="monstro")["id"]
    for imagem in (velha, nova):
        jogo.mesa.ok("PUT", f"/api/imagens/{imagem}/revelada", token, json={"revelada": True})
    _blocos(jogo.mesa.ok, token, imagem_do_fraco=nova)
    jogo.acao("combate.iniciar", personagemIds=[jogo.ana_id])
    jogo.acao("combate.adicionar", monstroId="vulto-chefe", quantidade=2, iniciativa=15)
    alvo = jogo.combatente("Cavaleiro 1")["id"]
    antes = _publico(jogo, alvo)

    _trocar(jogo, alvo)
    mantido = _publico(jogo, alvo)
    assert (mantido["nome"], mantido["imagemId"]) == ("Cavaleiro 1", antes["imagemId"])

    jogo.desfazer()
    _trocar(jogo, alvo, mudarNome=True, mudarImagem=True)
    trocado = _publico(jogo, alvo)
    assert trocado["nome"] == "Cavaleiro vacilante"
    assert trocado["imagemId"] == nova != antes["imagemId"]

    # O nome novo não repete o de outro combatente.
    outro = jogo.combatente("Cavaleiro 2")["id"]
    _trocar(jogo, outro, mudarNome=True)
    assert _publico(jogo, outro)["nome"] == "Cavaleiro vacilante 1"


def test_trocas_recusadas(jogo):
    fora = {"combatenteId": "c-1", "monstroId": "vulto-teste"}
    assert "combate" in jogo.mestre.recusa("combate.trocar-bloco", **fora)
    alvo = _luta(jogo)
    assert jogo.ana.recusa("combate.trocar-bloco", combatenteId=alvo, monstroId="vulto-fraco") == (
        SEM_PERMISSAO
    )
    ana = jogo.na_iniciativa(jogo.ana_id)["id"]
    assert "monstro" in jogo.mestre.recusa(
        "combate.trocar-bloco", combatenteId=ana, monstroId="vulto-fraco"
    )
    assert jogo.mestre.recusa("combate.trocar-bloco", combatenteId=alvo, monstroId="nao-existe")
    assert jogo.mestre.recusa("combate.trocar-bloco", combatenteId="c-999", monstroId="vulto-fraco")


# --- Dreno de Vida ---


def _drenar(jogo, valor: int, id_: str | None = None) -> None:
    dados = {"personagemId": id_ or jogo.ana_id, "valor": valor, "reduzMaximo": True}
    jogo.acao("personagem.dano", **dados)


def _vida(jogo) -> tuple[int, int, int]:
    """PV atuais, máximo em vigor e redução da Ana."""
    ficha = jogo.ficha()
    estado = ficha["estado"]
    return estado["pvAtual"], ficha["pvMaximoEmVigor"], estado["reducaoPvMaximo"]


def test_dreno_reduz_o_maximo_para_todos_sem_mudar_a_ficha(jogo, telao):
    jogo.acao("combate.iniciar", personagemIds=[jogo.ana_id])
    _drenar(jogo, 8)
    assert _vida(jogo) == (19, 19, 8)
    assert jogo.ficha()["derivados"]["pvMaximo"] == 27
    for token in (jogo.token_ana, jogo.token_iris, telao, jogo.token_mestre):
        grupo = jogo.sessao(token)["grupo"]
        ana = next(p for p in grupo if p["id"] == jogo.ana_id)
        assert ana.get("pvMaximo", ana.get("pvMaximoEmVigor")) == 19
    assert jogo.na_iniciativa(jogo.ana_id)["pvMaximo"] == 19
    propria = jogo.sessao(jogo.token_ana)["personagem"]
    assert (propria["pvMaximoEmVigor"], propria["estado"]["reducaoPvMaximo"]) == (19, 8)


def test_cura_e_descanso_respeitam_o_maximo_reduzido(jogo):
    _drenar(jogo, 8)
    jogo.acao("personagem.cura", personagemId=jogo.ana_id, valor=99)
    assert _vida(jogo) == (19, 19, 8)
    jogo.acao("personagem.pv", personagemId=jogo.ana_id, valor=27)
    assert _vida(jogo) == (19, 19, 8)
    jogo.acao("personagem.dano", personagemId=jogo.ana_id, valor=10)
    jogo.acao("personagem.descanso", personagemId=jogo.ana_id, tipo="curto", resultados=[12, 12])
    assert _vida(jogo) == (19, 19, 8)
    jogo.acao("personagem.descanso", personagemId=jogo.ana_id, tipo="longo")
    assert _vida(jogo) == (27, 27, 0)
    jogo.desfazer()
    assert _vida(jogo) == (19, 19, 8)


def test_pv_temporario_nao_diminui_a_reducao(jogo):
    jogo.acao("personagem.dano", personagemId=jogo.ana_id, valor=17)
    jogo.acao("personagem.pv-temporario", personagemId=jogo.ana_id, valor=5)
    _drenar(jogo, 8)  # 5 nos temporários e 3 nos PV; o máximo cai os 8.
    assert _vida(jogo) == (7, 19, 8)
    assert jogo.estado()["pvTemporario"] == 0

    jogo.desfazer()
    assert _vida(jogo) == (10, 27, 0)
    assert jogo.estado()["pvTemporario"] == 5
    jogo.acao("personagem.pv", personagemId=jogo.ana_id, valor=27)
    jogo.acao("personagem.pv-temporario", personagemId=jogo.ana_id, valor=10)
    _drenar(jogo, 8)  # Tudo nos temporários: os PV só caem até o novo máximo.
    assert _vida(jogo) == (19, 19, 8)
    assert jogo.estado()["pvTemporario"] == 2


def test_mestre_restaura_a_mao_e_jogador_nao(jogo):
    pedidos = [
        ("personagem.dano", {"valor": 3, "reduzMaximo": True}),
        ("personagem.reducao-maximo", {"valor": 0}),
    ]
    for tipo, dados in pedidos:
        assert jogo.ana.recusa(tipo, personagemId=jogo.ana_id, **dados) == SEM_PERMISSAO
    _drenar(jogo, 8)
    jogo.acao("personagem.reducao-maximo", personagemId=jogo.ana_id, valor=3)
    assert _vida(jogo) == (19, 24, 3)
    jogo.acao("personagem.reducao-maximo", personagemId=jogo.ana_id, valor=0)
    assert _vida(jogo) == (19, 27, 0)
    jogo.desfazer()
    assert _vida(jogo) == (19, 24, 3)


def test_maximo_zero_mata(jogo):
    jogo.acao("personagem.reducao-maximo", personagemId=jogo.ana_id, valor=20)
    assert _vida(jogo) == (7, 7, 20)
    _drenar(jogo, 7)
    assert _vida(jogo) == (0, 0, 27)
    estado = jogo.estado()
    assert estado["testesContraMorte"]["falhas"] == 3
    assert {"inconsciente", "caido"} <= set(estado["condicoes"])
    assert any("morreu" in r["texto"] for r in jogo.sessao()["registro"])
    for tipo, dados in [
        ("personagem.cura", {"valor": 5}),
        ("personagem.descanso", {"tipo": "longo"}),
        ("personagem.pv", {"valor": 5}),
    ]:
        assert jogo.mestre.recusa(tipo, personagemId=jogo.ana_id, **dados), tipo
    # Para voltar: o máximo e depois os PV.
    jogo.acao("personagem.reducao-maximo", personagemId=jogo.ana_id, valor=0)
    assert jogo.estado()["testesContraMorte"]["falhas"] == 3
    jogo.acao("personagem.pv", personagemId=jogo.ana_id, valor=5)
    assert _vida(jogo) == (5, 27, 0)
    assert jogo.estado()["testesContraMorte"]["falhas"] == 0


def test_reducao_a_mao_pode_matar_e_o_valor_para_no_maximo_da_ficha(jogo):
    jogo.acao("combate.iniciar", personagemIds=[jogo.ana_id])
    jogo.acao("personagem.reducao-maximo", personagemId=jogo.ana_id, valor=999)
    assert _vida(jogo) == (0, 0, 27)
    assert jogo.na_iniciativa(jogo.ana_id)["pvMaximo"] == 0
    assert jogo.resumo(jogo.ana_id, jogo.token_iris)["pvMaximo"] == 0
    assert jogo.sessao()["avisos"] == []
    jogo.desfazer()
    assert _vida(jogo) == (27, 27, 0)


def test_dreno_pelo_combate_so_vale_para_personagem(jogo):
    alvo = _luta(jogo)
    ana = jogo.na_iniciativa(jogo.ana_id)["id"]
    dano = {"danos": [{"valor": 6, "tipoDano": "necrotico"}], "reduzMaximo": True}
    jogo.acao("combate.dano", combatenteId=ana, **dano)
    assert _vida(jogo) == (21, 21, 6)
    assert "máximo" in jogo.mestre.recusa("combate.dano", combatenteId=alvo, **dano)


def test_ficha_refeita_durante_o_jogo_mantem_a_reducao(jogo):
    jogo.acao("sessao.iniciar")
    _drenar(jogo, 8)
    url = f"/api/personagens/{jogo.ana_id}"
    jogo.mesa.ok("POST", f"{url}/reabrir", jogo.token_mestre)
    jogo.mesa.ok("POST", f"{url}/finalizar", jogo.token_ana)
    assert _vida(jogo) == (19, 19, 8)


def test_estado_salvo_antes_destes_campos_continua_valendo(jogo):
    async def envelhecer(db, _):
        linha = await db.get(PersonagemDB, jogo.ana_id)
        novos = ("reducaoPvMaximo", "ajustesCa")
        linha.estado = {k: v for k, v in linha.estado.items() if k not in novos}

    no_banco(jogo.mesa, envelhecer)
    assert jogo.sessao()["avisos"] == []
    assert _vida(jogo) == (27, 27, 0)
    _drenar(jogo, 2)
    assert _vida(jogo) == (25, 25, 2)


# --- CA alterada por magia ---


def _ca(jogo, efeito: str, ativo: bool = True, id_: str | None = None, **extra) -> None:
    dados = {"personagemId": id_ or jogo.iris_id, "efeito": efeito, "ativo": ativo} | extra
    jogo.acao("personagem.ajuste-ca", **dados)


def _ca_de(jogo, id_: str | None = None) -> int:
    return jogo.ficha(id_ or jogo.iris_id)["caEmVigor"]


def _concentracao(jogo, id_: str) -> str | None:
    return jogo.estado(id_)["concentracaoMagiaId"]


def test_armadura_arcana_troca_a_base_para_todas_as_telas(jogo, telao):
    assert _ca_de(jogo) == 12
    jogo.acao("combate.iniciar", personagemIds=[jogo.iris_id])
    jogo.iris.acao(
        "personagem.ajuste-ca", personagemId=jogo.iris_id, efeito="armadura-arcana", ativo=True
    )
    ficha = jogo.ficha(jogo.iris_id)
    assert (ficha["caEmVigor"], ficha["derivados"]["ca"]) == (15, 12)
    [ajuste] = ficha["estado"]["ajustesCa"]
    assert ajuste["nome"] == "Armadura Arcana" and ajuste["origem"] == ficha["escolhas"]["nome"]
    for token in (jogo.token_ana, telao):
        assert jogo.resumo(jogo.iris_id, token)["ca"] == 15
    assert jogo.sessao(jogo.token_iris)["personagem"]["caEmVigor"] == 15
    assert jogo.na_iniciativa(jogo.iris_id)["ca"] == 15
    # Ligar de novo não soma outra vez; descanso curto não encerra (dura 8 horas).
    _ca(jogo, "armadura-arcana")
    jogo.acao("personagem.descanso", personagemId=jogo.iris_id, tipo="curto")
    assert _ca_de(jogo) == 15
    jogo.acao("personagem.descanso", personagemId=jogo.iris_id, tipo="longo")
    assert _ca_de(jogo) == 12
    jogo.desfazer()
    assert _ca_de(jogo) == 15
    _ca(jogo, "armadura-arcana", False)
    assert _ca_de(jogo) == 12
    jogo.desfazer()
    assert _ca_de(jogo) == 15


def test_armadura_arcana_nao_vale_com_armadura(jogo):
    vestir = {"personagemId": jogo.iris_id, "nome": "Couro", "itemId": "armadura-de-couro"}
    jogo.acao("personagem.item", **vestir, quantidade=1, equipado=True)
    recusa = jogo.mestre.recusa(
        "personagem.ajuste-ca", personagemId=jogo.iris_id, efeito="armadura-arcana", ativo=True
    )
    assert "armadura" in recusa
    jogo.acao("personagem.item", **vestir, equipado=False)
    _ca(jogo, "armadura-arcana")
    assert _ca_de(jogo) == 15
    # Vestir encerra a magia, no mesmo passo do desfazer.
    jogo.acao("personagem.item", **vestir, equipado=True)
    assert _ca_de(jogo) == 12
    jogo.desfazer()
    assert _ca_de(jogo) == 15


def test_escudo_arcano_acaba_no_comeco_do_proximo_turno(jogo):
    jogo.acao("combate.iniciar", personagemIds=[jogo.iris_id, jogo.ana_id])
    for id_, valor in [(jogo.iris_id, 20), (jogo.ana_id, 10)]:
        jogo.acao("combate.iniciativa", combatenteId=jogo.na_iniciativa(id_)["id"], valor=valor)
    jogo.acao("combate.proximo-turno")  # Vez de Íris.
    _ca(jogo, "escudo-arcano")
    assert _ca_de(jogo) == 17 and jogo.na_iniciativa(jogo.iris_id)["ca"] == 17
    jogo.acao("combate.proximo-turno")  # Vez de Ana: ainda vale.
    assert _ca_de(jogo) == 17
    jogo.acao("combate.proximo-turno")  # Volta para Íris.
    assert _ca_de(jogo) == 12
    jogo.desfazer()
    assert _ca_de(jogo) == 17
    jogo.acao("combate.encerrar")
    assert _ca_de(jogo) == 12


def test_escudo_arcano_acaba_quando_a_vez_chega_por_remocao(jogo):
    jogo.acao("combate.iniciar", personagemIds=[jogo.ana_id, jogo.iris_id])
    for id_, valor in [(jogo.ana_id, 20), (jogo.iris_id, 10)]:
        jogo.acao("combate.iniciativa", combatenteId=jogo.na_iniciativa(id_)["id"], valor=valor)
    jogo.acao("combate.proximo-turno")
    _ca(jogo, "escudo-arcano")
    jogo.acao("combate.remover", combatenteId=jogo.na_iniciativa(jogo.ana_id)["id"])
    assert _ca_de(jogo) == 12
    _ca(jogo, "escudo-arcano")
    jogo.acao("combate.remover", combatenteId=jogo.na_iniciativa(jogo.iris_id)["id"])
    assert _ca_de(jogo) == 12


def test_escudo_arcano_so_protege_quem_conjura(jogo):
    assert jogo.mestre.recusa(
        "personagem.ajuste-ca",
        personagemId=jogo.ana_id,
        efeito="escudo-arcano",
        ativo=True,
        conjuradorId=jogo.iris_id,
    )


def test_escudo_da_fe_segue_a_concentracao_de_quem_conjurou(jogo):
    base = _ca_de(jogo, jogo.ana_id)
    base_iris = _ca_de(jogo)
    _ca(jogo, "escudo-da-fe", id_=jogo.ana_id, conjuradorId=jogo.bia_id)
    assert _ca_de(jogo, jogo.ana_id) == base + 2
    assert _concentracao(jogo, jogo.bia_id) == "escudo-da-fe"
    # Acabar a concentração desliga, e o desfazer traz os dois de volta.
    jogo.acao("personagem.concentracao", personagemId=jogo.bia_id, magiaId=None)
    assert _ca_de(jogo, jogo.ana_id) == base
    jogo.desfazer()
    assert _ca_de(jogo, jogo.ana_id) == base + 2
    # Outra magia de concentração também.
    jogo.acao("personagem.concentracao", personagemId=jogo.bia_id, magiaId="bencao")
    assert _ca_de(jogo, jogo.ana_id) == base
    jogo.desfazer()
    # Conjurar em outro alvo tira do primeiro.
    _ca(jogo, "escudo-da-fe", conjuradorId=jogo.bia_id)
    assert (_ca_de(jogo, jogo.ana_id), _ca_de(jogo)) == (base, base_iris + 2)
    # Quem conjurou cai a 0 PV.
    jogo.acao("personagem.dano", personagemId=jogo.bia_id, valor=18)
    assert jogo.estado(jogo.bia_id)["pvAtual"] == 0
    assert _ca_de(jogo) == base_iris
    assert jogo.mestre.recusa(
        "personagem.ajuste-ca",
        personagemId=jogo.ana_id,
        efeito="escudo-da-fe",
        ativo=True,
        conjuradorId=jogo.bia_id,
    )


def test_escudo_da_fe_pelo_jogador(jogo):
    base = _ca_de(jogo, jogo.ana_id)
    ligar = {"personagemId": jogo.ana_id, "efeito": "escudo-da-fe", "conjuradorId": jogo.bia_id}
    # Sem a clériga concentrada, o jogador não marca a concentração dela.
    assert "concentração" in jogo.ana.recusa("personagem.ajuste-ca", **ligar, ativo=True)
    assert (
        jogo.ana.recusa(
            "personagem.ajuste-ca", personagemId=jogo.bia_id, efeito="escudo-da-fe", ativo=True
        )
        == SEM_PERMISSAO
    )
    jogo.acao("personagem.concentracao", personagemId=jogo.bia_id, magiaId="escudo-da-fe")
    jogo.ana.acao("personagem.ajuste-ca", **ligar, ativo=True)
    assert _ca_de(jogo, jogo.ana_id) == base + 2
    # Quem só recebeu não encerra a concentração alheia; o mestre encerra.
    jogo.ana.acao("personagem.ajuste-ca", **ligar, ativo=False)
    assert _concentracao(jogo, jogo.bia_id) == "escudo-da-fe"
    jogo.ana.acao("personagem.ajuste-ca", **ligar, ativo=True)
    _ca(jogo, "escudo-da-fe", False, id_=jogo.ana_id)
    assert _ca_de(jogo, jogo.ana_id) == base
    assert _concentracao(jogo, jogo.bia_id) is None


def test_ajuste_livre_do_mestre_e_soma_de_tudo(jogo):
    livre = {"personagemId": jogo.iris_id, "efeito": "livre", "nome": "Cobertura"}
    assert jogo.iris.recusa("personagem.ajuste-ca", **livre, ativo=True, valor=2) == SEM_PERMISSAO
    assert jogo.mestre.recusa("personagem.ajuste-ca", **livre, ativo=True)  # Sem valor.
    _ca(jogo, "armadura-arcana")
    _ca(jogo, "escudo-arcano")
    _ca(jogo, "escudo-da-fe", conjuradorId=jogo.bia_id)
    _ca(jogo, "livre", nome="Cobertura", valor=5)
    _ca(jogo, "livre", nome="Cobertura", valor=2)  # O mesmo nome troca o valor.
    assert _ca_de(jogo) == 15 + 5 + 2 + 2
    _ca(jogo, "livre", nome="Maldição", valor=-1, origem="Altar")
    assert _ca_de(jogo) == 23
    assert jogo.iris.recusa("personagem.ajuste-ca", **livre, ativo=False) == SEM_PERMISSAO
    jogo.acao("personagem.descanso", personagemId=jogo.iris_id, tipo="curto")
    assert _ca_de(jogo) == 16  # Armadura Arcana e os livres ficam.
    jogo.acao("personagem.descanso", personagemId=jogo.iris_id, tipo="longo")
    assert _ca_de(jogo) == 13  # Só os ajustes livres do mestre.
    _ca(jogo, "livre", False, nome="Cobertura")
    assert _ca_de(jogo) == 11
    jogo.desfazer()
    assert _ca_de(jogo) == 13
    assert jogo.sessao()["avisos"] == []


# --- Segredos e reinício ---


def test_troca_nao_leva_segredo_para_jogador_nem_telao(cena):
    _blocos(cena.servidor.pedir, cena.mestre_token)

    async def rodar():
        await cena.ligar()
        mestre = cena.mestre
        await mestre.acao("combate.iniciar", personagemIds=[cena.fichas["Ana"]])
        await mestre.acao("combate.adicionar", monstroId="vulto-chefe", iniciativa=15)
        await mestre.acao("combate.proximo-turno")
        alvo = next(c["id"] for c in cena.sessao()["iniciativa"] if c["nome"] == "Cavaleiro")
        await mestre.acao("combate.dano", combatenteId=alvo, danos=[{"valor": 22}])
        troca = {"combatenteId": alvo, "monstroId": "vulto-fraco"}
        await mestre.acao("combate.trocar-bloco", **troca)
        await mestre.acao("combate.dano", combatenteId=alvo, danos=[{"valor": 30}])
        for _ in range(2):
            await mestre.acao("sessao.desfazer", acaoId=cena.sessao()["desfazer"][0]["id"])
        await mestre.acao("combate.trocar-bloco", **troca)
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())

    proibidos = ["vulto-chefe", "vulto-fraco", "vulto-teste", "SEGREDO", "vacilante"]
    for cliente in cena.publicos:
        for mensagem in cliente.recebidas:
            texto = json.dumps({k: v for k, v in mensagem.items() if k != "_em"})
            for trecho in [*proibidos, "45/45", "/82", "melhorEstadoPublico"]:
                assert trecho not in texto, (mensagem["tipo"], trecho)
            for no in tempo_real.percorrer(mensagem["dados"]):
                if isinstance(no, dict) and "aguardandoIniciativa" in no:
                    assert no.keys() <= tempo_real.CAMPOS_DO_COMBATENTE, no


def test_reiniciar_mantem_a_troca_a_reducao_e_os_ajustes(cena):
    _blocos(cena.servidor.pedir, cena.mestre_token)
    ana = cena.fichas["Ana"]

    async def rodar():
        await cena.ligar()
        mestre = cena.mestre
        await mestre.acao("combate.iniciar", personagemIds=[ana])
        await mestre.acao("combate.adicionar", monstroId="vulto-chefe", iniciativa=15)
        alvo = next(c["id"] for c in cena.sessao()["iniciativa"] if c["nome"] == "Cavaleiro")
        await mestre.acao("combate.dano", combatenteId=alvo, danos=[{"valor": 22}])
        await mestre.acao("combate.trocar-bloco", combatenteId=alvo, monstroId="vulto-fraco")
        await mestre.acao("personagem.dano", personagemId=ana, valor=8, reduzMaximo=True)
        await mestre.acao(
            "personagem.ajuste-ca",
            personagemId=ana,
            efeito="livre",
            ativo=True,
            nome="Cobertura",
            valor=2,
        )
        await cena.desligar()

    asyncio.run(rodar())
    tokens = (cena.mestre_token, cena.telao_token, cena.tokens["Ana"])
    antes = [cena.sessao(t) for t in tokens]
    cena.servidor.desligar()
    cena.servidor.ligar()
    assert [cena.sessao(t) for t in tokens] == antes
    chefe = next(c for c in antes[0]["iniciativa"] if c["nome"] == "Cavaleiro")
    assert (chefe["referenciaId"], chefe["pvAtual"]) == ("vulto-fraco", 45)
    assert next(c for c in antes[1]["iniciativa"] if c["id"] == chefe["id"])["estado"] == "ferido"
    assert antes[2]["personagem"]["estado"]["reducaoPvMaximo"] == 8
    assert antes[2]["personagem"]["caEmVigor"] == antes[2]["personagem"]["derivados"]["ca"] + 2

    async def desfazer_depois():
        await cena.ligar()
        for _ in range(3):
            acao = cena.sessao()["desfazer"][0]["id"]
            await cena.mestre.acao("sessao.desfazer", acaoId=acao)
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(desfazer_depois())
    depois = cena.sessao()
    chefe = next(c for c in depois["iniciativa"] if c["nome"] == "Cavaleiro")
    assert (chefe["referenciaId"], chefe["pvAtual"], chefe["pvMaximo"]) == ("vulto-chefe", 60, 82)
