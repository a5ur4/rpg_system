"""Pedidos ao mesmo tempo não se atropelam (ver `app.db.escrita`)."""

from fichas import FICHAS

COMPLETA = FICHAS["barbaro"]
# 54 pontos numa compra de 27.
ILEGAL = COMPLETA | {
    "metodoAtributos": "compra-pontos",
    "atributosBase": dict.fromkeys(COMPLETA["atributosBase"], 15),
}
RODADAS = 5


def test_salvar_junto_com_finalizar_nao_fura_a_validacao(mesa):
    ana, mestre = mesa.jogador("Ana"), mesa.mestre()
    ficha = mesa.ok("POST", "/api/personagens", ana, json={})["personagem"]
    url = f"/api/personagens/{ficha['id']}"
    for escolhas in [ILEGAL, {"nome": "x"}] * RODADAS:
        mesa.ok("PUT", url, ana, json={"escolhas": COMPLETA})
        finalizar, salvar = mesa.juntos(
            ("POST", f"{url}/finalizar", ana),
            ("PUT", url, ana, {"json": {"escolhas": escolhas}}),
        )
        # Quem chegou primeiro vale; o outro é recusado.
        assert (finalizar.status_code, salvar.status_code) in [(200, 409), (422, 200)]
        atual = mesa.ok("GET", url, ana)
        if atual["finalizado"]:
            assert atual["escolhas"]["nome"] == COMPLETA["nome"]
            assert atual["derivados"]["pvMaximo"] == 27
            mesa.ok("POST", f"{url}/reabrir", mestre)


def test_apagar_junto_com_finalizar_nao_quebra(mesa):
    ana = mesa.jogador("Ana")
    for _ in range(RODADAS):
        ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": COMPLETA})
        url = f"/api/personagens/{ficha['personagem']['id']}"
        finalizar, apagar = mesa.juntos(("POST", f"{url}/finalizar", ana), ("DELETE", url, ana))
        assert (finalizar.status_code, apagar.status_code) in [(200, 409), (404, 204)]
        if finalizar.status_code == 200:
            mesa.ok("DELETE", url, mesa.mestre())


def test_revelacoes_ao_mesmo_tempo_nao_se_perdem(mesa):
    mestre = mesa.mestre()
    ids = [mesa.enviar_imagem(mestre)["id"] for _ in range(6)]
    for revelada in (True, False):
        respostas = mesa.juntos(
            *(
                ("PUT", f"/api/imagens/{i}/revelada", mestre, {"json": {"revelada": revelada}})
                for i in ids
            )
        )
        assert [r.status_code for r in respostas] == [200] * 6
        sessao = mesa.ok("GET", "/api/sessao", mestre)
        assert sorted(sessao["imagensReveladas"]) == (sorted(ids) if revelada else [])


def test_apagar_imagens_ao_mesmo_tempo_limpa_a_sessao(mesa):
    mestre = mesa.mestre()
    ids = [mesa.enviar_imagem(mestre)["id"] for _ in range(6)]
    for i in ids:
        mesa.ok("PUT", f"/api/imagens/{i}/revelada", mestre, json={"revelada": True})
    respostas = mesa.juntos(*(("DELETE", f"/api/imagens/{i}", mestre) for i in ids))
    assert [r.status_code for r in respostas] == [204] * 6
    assert mesa.ok("GET", "/api/sessao", mestre)["imagensReveladas"] == []


def test_entradas_ao_mesmo_tempo_respeitam_o_limite_da_mesa(mesa):
    mestre = mesa.mestre()
    codigo = mesa.codigo(mestre)
    respostas = mesa.juntos(
        *(
            (
                "POST",
                "/api/acesso/jogador",
                None,
                {"json": {"codigo": codigo, "nome": f"Jogador {n}", "pin": "1234"}},
            )
            for n in range(10)
        ),
    )
    assert [r.status_code for r in respostas] == [200] * 10
    respostas = mesa.juntos(
        *(
            (
                "POST",
                "/api/acesso/jogador",
                None,
                {"json": {"codigo": codigo, "nome": f"Outro {n}", "pin": "1234"}},
            )
            for n in range(5)
        ),
    )
    assert sorted(r.status_code for r in respostas) == [200, 200, 409, 409, 409]
    assert len(mesa.ok("GET", "/api/mestre/jogadores", mestre)) == 12
