"""O que a tela do jogador precisa do servidor: rolagens, ataques, vagas de magia e a
conferência de uma ação cuja resposta se perdeu."""

import test_mesa_ao_vivo as ao_vivo

from fichas import FICHAS

jogo = ao_vivo.jogo
EXAUSTAO = {"condicaoId": "exaustao", "ativa": True}


def _caida(jogo) -> None:
    jogo.ana.acao("personagem.dano", personagemId=jogo.ana_id, valor=27)


# --- Exaustão e desvantagem ---


def test_exaustao_desconta_da_salvaguarda_contra_a_morte(jogo):
    _caida(jogo)
    jogo.ana.acao("personagem.condicao", personagemId=jogo.ana_id, **EXAUSTAO)
    jogo.ana.acao("personagem.teste-morte", personagemId=jogo.ana_id, resultado=11)
    assert jogo.estado()["testesContraMorte"] == {"sucessos": 0, "falhas": 1}
    rolagem = jogo.sessao(jogo.token_ana)["rolagens"][-1]
    assert (rolagem["modificador"], rolagem["total"]) == (-2, 9)
    jogo.ana.acao("personagem.teste-morte", personagemId=jogo.ana_id, resultado=12)
    assert jogo.estado()["testesContraMorte"] == {"sucessos": 1, "falhas": 1}
    # O 20 no dado continua valendo, com qualquer exaustão.
    jogo.ana.acao("personagem.teste-morte", personagemId=jogo.ana_id, resultado=20)
    assert jogo.estado()["pvAtual"] == 1


def test_iniciativa_virtual_respeita_desvantagem_e_exaustao(jogo):
    jogo.mestre.acao("sessao.dados-virtuais", liberado=True)
    jogo.mestre.acao("combate.iniciar", personagemIds=[jogo.ana_id])
    jogo.ana.acao("personagem.condicao", personagemId=jogo.ana_id, **EXAUSTAO)
    combatente = jogo.sessao(jogo.token_ana)["iniciativa"][0]
    jogo.ana.acao(
        "combate.iniciativa", combatenteId=combatente["id"], valor=None, modo="desvantagem"
    )
    rolagem = jogo.sessao(jogo.token_ana)["rolagens"][-1]
    bonus = jogo.ficha()["derivados"]["iniciativa"]
    assert rolagem["modo"] == "desvantagem" and len(rolagem["resultados"]) == 2
    assert rolagem["modificador"] == bonus - 2
    assert rolagem["total"] == min(rolagem["resultados"]) + bonus - 2
    assert jogo.sessao()["iniciativa"][0]["iniciativa"] == rolagem["total"]


# --- Concentração ---


def test_conjurar_de_novo_encerra_o_escudo_da_fe_anterior(jogo):
    base = jogo.ficha(jogo.bia_id)["caEmVigor"]
    escudo = {"efeito": "escudo-da-fe", "ativo": True}
    jogo.mestre.acao("personagem.ajuste-ca", personagemId=jogo.bia_id, **escudo)
    assert jogo.ficha(jogo.bia_id)["caEmVigor"] == base + 2
    # Novo lançamento, desta vez num aliado: o jogador marca a concentração.
    jogo.mestre.acao("personagem.concentracao", personagemId=jogo.bia_id, magiaId="escudo-da-fe")
    assert jogo.ficha(jogo.bia_id)["caEmVigor"] == base
    base_ana = jogo.ficha()["caEmVigor"]
    jogo.ana.acao(
        "personagem.ajuste-ca", personagemId=jogo.ana_id, conjuradorId=jogo.bia_id, **escudo
    )
    assert jogo.ficha()["caEmVigor"] == base_ana + 2


# --- Armas que entram durante o jogo ---


def test_ficha_traz_o_ataque_de_arma_que_nao_veio_no_inicio(jogo):
    derivados = jogo.ficha()["derivados"]
    do_inicio = {a["nome"] for a in derivados["ataques"]}
    outras = {a["nome"]: a for a in derivados["ataquesOutrasArmas"]}
    assert not do_inicio & outras.keys()
    # Bárbara com Força +3: a adaga (Acuidade) usa o maior modificador e a proficiência.
    forca = derivados["modificadores"]["forca"]
    destreza = derivados["modificadores"]["destreza"]
    assert outras["Adaga"]["bonus"] == max(forca, destreza) + 2
    assert outras["Adaga"]["dano"] == f"1d4+{max(forca, destreza)}"


# --- Vagas de magia na prévia ---


def test_previa_diz_quantas_magias_vem_de_cada_lista(mesa):
    token = mesa.jogador("Ana")
    escolhas = FICHAS["mago"] | {"antecedenteId": "acolito", "truques": [], "magias": []}
    previa = mesa.ok("POST", "/api/personagens/previa", token, json={"escolhas": escolhas})
    vagas = [
        (v["lista"], v["circulo"], v["quantidade"], v["talento"]) for v in previa["vagasMagia"]
    ]
    assert vagas == [
        ("mago", 0, 3, None),
        ("clerigo", 0, 2, "iniciado-em-magia-clerigo"),
        ("mago", 1, 5, None),
        ("clerigo", 1, 1, "iniciado-em-magia-clerigo"),
    ]


def test_previa_explica_a_magia_de_mago_que_falta_no_grimorio(mesa):
    token = mesa.jogador("Ana")
    mago = FICHAS["mago"]
    # Sábio dá Iniciado em Magia (Mago): uma preparada pode ser de fora do grimório.
    escolhas = mago | {
        "antecedenteId": "sabio",
        "grimorio": [m for m in mago["grimorio"] if m != "maos-flamejantes"],
        "magias": [
            "misseis-magicos",
            "escudo-arcano",
            "sono",
            "maos-flamejantes",
            "onda-trovejante",
            "orbe-cromatico",
        ],
    }
    previa = mesa.ok("POST", "/api/personagens/previa", token, json={"escolhas": escolhas})
    erros = [e["mensagem"] for e in previa["erros"] if e["campo"] == "magias"]
    for nome, erro in zip(["Onda Trovejante", "Orbe Cromático"], erros, strict=True):
        assert erro.startswith(f"{nome} não está no seu grimório.")
        assert "só 1 (pelo talento Iniciado em Magia)" in erro
        assert erro.endswith(f"Desmarque {nome}.")


# --- A resposta que se perdeu ---


def _entrar(socket, token) -> str:
    """Autentica e devolve a instância do servidor."""
    instancia = socket.receive_json()["dados"]["instancia"]
    socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": token}, "ref": "entrada"})
    _ate(socket, "acao.confirmada")
    return instancia


def _ate(socket, tipo: str) -> dict:
    while True:
        mensagem = socket.receive_json()
        if mensagem["tipo"] == tipo:
            return mensagem["dados"]


def _conferir(socket, ref: str, instancia: str) -> dict:
    dados = {"ref": ref, "instancia": instancia}
    socket.send_json({"tipo": "sistema.conferir", "dados": dados})
    return _ate(socket, "acao.conferida")


def test_conferir_diz_se_a_acao_entrou(jogo):
    dano = {"tipo": "personagem.dano", "dados": {"personagemId": jogo.ana_id, "valor": 3}}
    with jogo.mesa.cliente.websocket_connect("/ws") as socket:
        instancia = _entrar(socket, jogo.token_ana)
        socket.send_json(dano | {"ref": "a1"})
        _ate(socket, "acao.confirmada")
        cura = {"personagemId": jogo.bia_id, "valor": 3}
        socket.send_json({"tipo": "personagem.cura", "dados": cura, "ref": "a2"})
        _ate(socket, "sistema.erro")

    # Outra conexão, como depois de uma queda.
    with jogo.mesa.cliente.websocket_connect("/ws") as socket:
        assert _entrar(socket, jogo.token_ana) == instancia
        assert _conferir(socket, "a1", instancia) == {
            "ref": "a1",
            "aplicada": True,
            "mensagem": None,
        }
        recusada = _conferir(socket, "a2", instancia)
        assert recusada["aplicada"] is False and "permissão" in recusada["mensagem"]
        # O que o servidor não viu não vale mais, nem se chegar atrasado.
        assert _conferir(socket, "a3", instancia)["aplicada"] is False
        socket.send_json(dano | {"ref": "a3"})
        assert "não vale mais" in _ate(socket, "sistema.erro")["mensagem"]
        # Servidor reiniciado no meio: não dá para saber.
        assert _conferir(socket, "a4", "outra")["aplicada"] is None
    assert jogo.estado()["pvAtual"] == 24


def test_conferir_so_vale_para_as_acoes_do_proprio_aparelho(jogo):
    jogo.ana.acao("personagem.dano", personagemId=jogo.ana_id, valor=3)
    with jogo.mesa.cliente.websocket_connect("/ws") as socket:
        instancia = _entrar(socket, jogo.token_bia)
        assert _conferir(socket, "x", instancia)["aplicada"] is False
