"""Jogador e telão não recebem segredos, PV de monstro nem imagem não revelada."""

from datetime import UTC, datetime

from app.models import EventoDB, SessaoDB
from fichas import FICHAS
from test_acesso import PERMISSOES


def preparar(mesa, mudancas: dict, eventos: list[EventoDB] = ()) -> None:
    """Grava direto no banco o que só o tempo real (próxima etapa) vai escrever."""

    async def gravar():
        async with mesa.app.state.sessoes() as db:
            sala = await db.get_one(SessaoDB, "mesa")
            for campo, valor in mudancas.items():
                setattr(sala, campo, valor)
            db.add_all(eventos)
            await db.commit()

    mesa.cliente.portal.call(gravar)


def combatente(id_, tipo, nome, referencia, pv, imagem=None, oculto=False) -> dict:
    return {
        "id": id_,
        "tipo": tipo,
        "nome": nome,
        "iniciativa": 10,
        "imagemId": imagem,
        "condicoes": [],
        "referenciaId": referencia,
        "pvAtual": pv,
        "pvMaximo": 77,
        "ca": 13,
        "oculto": oculto,
    }


def evento(tipo: str, visibilidade: str, dados: dict) -> EventoDB:
    return EventoDB(sessao_id="mesa", tipo=tipo, visibilidade=visibilidade, dados=dados)


def rolagem(id_: str, motivo: str, secreta: bool) -> dict:
    return {
        "id": id_,
        "autorNome": "Mestre",
        "dado": "d20",
        "quantidade": 1,
        "resultados": [7],
        "total": 7,
        "fonte": "virtual",
        "motivo": motivo,
        "criadoEm": datetime.now(UTC).isoformat(),
        "secreta": secreta,
    }


def registro(id_: str, texto: str, visibilidade: str) -> dict:
    criado = datetime.now(UTC).isoformat()
    return {"id": id_, "texto": texto, "criadoEm": criado, "visibilidade": visibilidade}


def montar_cena(mesa):
    mestre = mesa.mestre()
    ana, telao = mesa.jogador("Ana"), mesa.telao(mestre)
    ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": FICHAS["barbaro"]})
    pc = ficha["personagem"]["id"]
    mesa.ok("POST", f"/api/personagens/{pc}/finalizar", ana)
    escondidas = [
        mesa.enviar_imagem(mestre, titulo="SEGREDO-CENARIO", id="cenario-teste"),
        mesa.enviar_imagem(mestre, titulo="SEGREDO-MONSTRO", tipo="monstro", id="monstro-teste"),
        mesa.enviar_imagem(mestre, titulo="SEGREDO-NA-FILA"),
    ]
    revelada = mesa.enviar_imagem(mestre, titulo="Retrato do velho", tipo="npc", id="npc-teste")
    preparar(
        mesa,
        {
            "situacao": "em-andamento",
            "sala_atual_id": "sala-teste",
            # Escolhida para o telão, mas ainda não exibida.
            "imagem_telao_id": escondidas[2]["id"],
            "modo_telao": "combate",
            "rodada": 1,
            "turno_combatente_id": "c-3",
            "iniciativa": [
                combatente("c-1", "personagem", "Grum", pc, 27),
                combatente("c-2", "monstro", "Vulto", "vulto-teste", 30, "monstro-teste"),
                combatente("c-3", "monstro", "SEGREDO-OCULTO", "vulto-teste", 77, oculto=True),
            ],
            "pistas_reveladas": [{"id": "p-1", "pistaId": "pista-segredo"}],
            "npcs_revelados": [{"id": "n-1", "npcId": "velho-teste"}],
        },
        [
            evento("rolagem", "publico", rolagem("r-1", "Ataque do Vulto", False)),
            evento("rolagem", "mestre", rolagem("r-2", "SEGREDO-ROLAGEM", True)),
            evento("rolagem", "publico", rolagem("r-3", "SEGREDO-MARCADA-ERRADO", True)),
            evento("registro", "publico", registro("e-1", "A porta abriu.", "publico")),
            evento("registro", "mestre", registro("e-2", "SEGREDO-REGISTRO", "mestre")),
        ],
    )
    return mestre, ana, telao, escondidas, revelada


def test_visoes_publicas_filtram_a_sessao(mesa):
    mestre, ana, telao, _, revelada = montar_cena(mesa)
    completo = mesa.ok("GET", "/api/sessao", mestre)
    assert completo["iniciativa"][1]["pvAtual"] == 30
    assert len(completo["rolagens"]) == 3 and len(completo["registro"]) == 2
    for token in (ana, telao):
        visao = mesa.ok("GET", "/api/sessao", token)
        assert [c["id"] for c in visao["iniciativa"]] == ["c-1", "c-2"]
        monstro = visao["iniciativa"][1]
        assert monstro["estado"] == "muito-ferido" and monstro["imagemId"] is None
        assert not {"pvAtual", "pvMaximo", "ca", "referenciaId", "oculto"} & set(monstro)
        assert visao["turnoCombatenteId"] is None
        assert visao["salaAtual"] == {
            "nome": "Salão",
            "textoLeitura": "Um salão frio.",
            "cenarioImagemId": None,
        }
        assert visao["imagemTelao"] is None
        assert visao["pistas"] == [{"id": "p-1", "texto": "Há marcas no chão."}]
        # A imagem veio no lugar de uma esperada: o id dela ("npc-...") não sai.
        assert visao["npcs"][0]["imagem"]["id"].startswith("img-")
        assert visao["npcs"][0]["imagem"]["id"] != revelada["id"]
        assert [r["id"] for r in visao["rolagens"]] == ["r-1"]
        assert [r["id"] for r in visao["registro"]] == ["e-1"]
    assert mesa.ok("GET", "/api/sessao", ana)["personagem"]["escolhas"]["nome"]
    assert mesa.ok("GET", "/api/sessao", ana)["dadosVirtuais"] is False
    assert "personagem" not in mesa.ok("GET", "/api/sessao", telao)


def test_nenhuma_rota_entrega_segredo_a_jogador_ou_telao(mesa):
    _, ana, telao, escondidas, _ = montar_cena(mesa)
    proibido = ["SEGREDO", "vulto-teste", "velho-teste", "pista-segredo", "dadosDeVida"]
    # Ids de imagem esperada contam o que ela é.
    proibido += ["cenario-teste", "monstro-teste", "npc-teste"]
    proibido += [i["id"] for i in escondidas] + [i["arquivo"] for i in escondidas]
    consultas = [
        caminho for metodo, caminho in PERMISSOES if metodo == "GET" and "{" not in caminho
    ]
    for token in (ana, telao):
        lidas = 0
        for caminho in consultas:
            resposta = mesa.pedir("GET", caminho, token)
            if resposta.status_code == 403:
                continue
            assert resposta.status_code == 200, (caminho, resposta.text)
            lidas += 1
            # As regras são públicas e falam de "segredo" em textos do SRD.
            if caminho != "/api/regras":
                for trecho in proibido:
                    assert trecho not in resposta.text, (caminho, trecho)
        assert lidas >= 4
        for escondida in escondidas:
            url = f"/api/imagens/{escondida['id']}/arquivo"
            assert mesa.pedir("GET", url, token).status_code == 404


def test_telao_so_ve_a_imagem_quando_o_modo_a_exibe(mesa):
    _, _, telao, escondidas, _ = montar_cena(mesa)
    preparar(mesa, {"modo_telao": "imagem"})
    visao = mesa.ok("GET", "/api/sessao", telao)
    assert visao["imagemTelao"]["id"] == escondidas[2]["id"]
    assert mesa.pedir("GET", visao["imagemTelao"]["url"], telao).status_code == 200


def test_reabrir_durante_o_jogo_preserva_o_dano(mesa):
    mestre, ana, *_ = montar_cena(mesa)
    [ficha] = mesa.ok("GET", "/api/personagens", ana)
    url = f"/api/personagens/{ficha['id']}"

    async def ferir():
        from app.models import PersonagemDB

        async with mesa.app.state.sessoes() as db:
            linha = await db.get_one(PersonagemDB, ficha["id"])
            linha.estado = linha.estado | {"pvAtual": 5, "pecasDeOuro": 3}
            await db.commit()

    mesa.cliente.portal.call(ferir)
    mesa.ok("POST", f"{url}/reabrir", mestre)
    estado = mesa.ok("POST", f"{url}/finalizar", ana)["estado"]
    assert (estado["pvAtual"], estado["pecasDeOuro"]) == (5, 3)
