"""Nada que alguém digite, nem um dado estragado no banco, deixa a mesa sem saída."""

import asyncio
import io
import json
import zipfile

import httpx2
import pytest
import test_tempo_real as tempo_real
from sqlalchemy import select

from app.db.escrita import escrita
from app.models import EventoDB, PersonagemDB, SessaoDB
from app.realtime import acoes
from app.schemas import acoes as a
from app.servicos.conferencia import MENSAGEM, EstadoInvalido
from app.servicos.visao import ID_SESSAO
from fichas import FICHAS

Cena = tempo_real.Cena
# As fixtures da mesa de seis aparelhos.
cena, servidor = tempo_real.cena, tempo_real.servidor

EM_BRANCO = ["", "   ", "\n\t", "\u200b\u2060", "\ufeff", "\x00", "\x1c", "\u202e \u200d"]
ESTRANHOS = ["a\x00b", "\u202eabc", "  Chefe  ", "🐉", "'; drop table sessoes; --", "{{x}}"]
LONGOS = ["x" * 81, "x" * 121, "x" * 201, "x" * 10_000]
SURROGATE = ["\ud800", "a\udfff"]
TEXTOS = EM_BRANCO + ESTRANHOS + LONGOS + SURROGATE


async def tudo_de_pe(cena: Cena) -> None:
    """Os seis aparelhos respondem, e a API atende os três papéis (`pedir` recusa 4xx e 5xx)."""
    for cliente in cena.todos:
        await cliente.assentar()
    for token in (cena.mestre_token, cena.tokens["Ana"], cena.telao_token):
        await asyncio.to_thread(cena.sessao, token)


def combatente(cena: Cena, nome: str) -> dict:
    return next(c for c in cena.sessao()["iniciativa"] if c["nome"] == nome)


def test_renomear_combatente_em_branco_e_recusado(cena):
    async def rodar():
        await cena.ligar()
        mestre = cena.mestre
        await mestre.acao("combate.iniciar", encontroId="encontro-teste")
        vulto = combatente(cena, "Vulto 1")["id"]
        for nome in EM_BRANCO:
            for tipo, dados in [
                ("combate.editar", {"combatenteId": vulto}),
                ("combate.adicionar", {"monstroId": "vulto-teste"}),
            ]:
                resposta = await mestre.pedir(tipo, **dados, nome=nome)
                assert resposta["tipo"] == "sistema.erro", (tipo, nome, resposta)
        await tudo_de_pe(cena)
        await mestre.acao("combate.editar", combatenteId=vulto, nome="  Chefe  ")
        assert combatente(cena, "Chefe")["id"] == vulto
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def test_ficha_com_nome_em_branco_no_meio_do_combate(cena):
    ana, token = cena.fichas["Ana"], cena.tokens["Ana"]
    base = f"{cena.servidor.base}/api/personagens/{ana}"

    def salvar(nome: str) -> httpx2.Response:
        # Corpo montado à mão: o surrogate solto só passa escapado.
        corpo = json.dumps({"escolhas": FICHAS["barbaro"] | {"nome": nome}})
        cabecalhos = {"authorization": f"Bearer {token}", "content-type": "application/json"}
        return httpx2.put(base, content=corpo, headers=cabecalhos, timeout=20)

    async def rodar():
        await cena.ligar()
        mestre = cena.mestre
        await mestre.acao("combate.iniciar", encontroId="encontro-teste")
        reabrir = f"/api/personagens/{ana}/reabrir"
        await asyncio.to_thread(cena.servidor.pedir, "POST", reabrir, cena.mestre_token)
        for nome in ["  ", "\u200b"]:
            assert (await asyncio.to_thread(salvar, nome)).status_code == 200
            await tudo_de_pe(cena)
            # Gravar o combate depois disso não leva o nome em branco para o banco.
            vulto = combatente(cena, "Vulto 1")["id"]
            await mestre.acao("combate.dano", combatenteId=vulto, danos=[{"valor": 1}])
            await mestre.acao("personagem.dano", personagemId=ana, valor=1)
            await tudo_de_pe(cena)
        # Texto que não vira JSON: a gravação inteira é recusada, e ninguém cai.
        resposta = await asyncio.to_thread(salvar, "\ud800")
        assert (resposta.status_code, resposta.json()) == (422, {"detail": MENSAGEM})
        await tudo_de_pe(cena)
        assert (await asyncio.to_thread(salvar, "Grum")).status_code == 200
        assert combatente(cena, "Grum")["referenciaId"] == ana
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def test_varredura_dos_textos_livres(cena):
    """Cada campo de texto das ações, com cada texto esquisito: aceito ou recusado, sem queda."""
    ana = cena.fichas["Ana"]

    async def rodar():
        await cena.ligar()
        mestre = cena.mestre
        await mestre.acao("sessao.iniciar")
        await mestre.acao("combate.iniciar", encontroId="encontro-teste")
        vulto = combatente(cena, "Vulto 1")["id"]
        campos = [
            ("combate.editar", "nome", {"combatenteId": vulto}),
            ("combate.adicionar", "nome", {"monstroId": "vulto-teste"}),
            ("personagem.item", "nome", {"personagemId": ana, "quantidade": 1}),
            ("dados.rolar", "motivo", {"dado": "d6", "resultados": [3]}),
            ("personagem.condicao", "condicaoId", {"personagemId": ana, "ativa": True}),
            ("combate.condicao", "condicaoId", {"combatenteId": vulto, "ativa": True}),
            ("sessao.desfazer", "acaoId", {}),
        ]
        aceitos = set()
        for tipo, campo, dados in campos:
            for texto in TEXTOS:
                resposta = await mestre.pedir(tipo, **dados, **{campo: texto})
                assert resposta["tipo"] in ("acao.confirmada", "sistema.erro"), resposta
                if resposta["tipo"] == "acao.confirmada":
                    aceitos.add((tipo, texto))
                    # Desfazer evita encher o combate e confere que a pilha aguenta o texto.
                    if tipo == "combate.adicionar":
                        acao = mestre.estado["desfazer"][0]["id"]
                        await mestre.acao("sessao.desfazer", acaoId=acao)
            await tudo_de_pe(cena)
        nomes = ("combate.editar", "combate.adicionar", "personagem.item")
        assert not {(t, x) for t, x in aceitos if t in nomes and x in EM_BRANCO + SURROGATE}
        assert ("personagem.item", "🐉") in aceitos and ("combate.editar", "  Chefe  ") in aceitos
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def test_varredura_dos_textos_da_api(cena):
    """Os textos que entram por HTTP e aparecem na sessão: nome da ficha, do jogador e título."""
    mestre_token = cena.mestre_token
    codigo = cena.servidor.pedir("GET", "/api/mestre/sala-de-jogo", mestre_token)["codigo"]
    ficha = cena.fichas["Ana"]
    cena.servidor.pedir("POST", f"/api/personagens/{ficha}/reabrir", mestre_token)

    def mandar(metodo: str, caminho: str, token: str | None, corpo: dict) -> int:
        cabecalhos = {"content-type": "application/json"}
        if token:
            cabecalhos["authorization"] = f"Bearer {token}"
        url = cena.servidor.base + caminho
        dados = json.dumps(corpo)
        return httpx2.request(
            metodo, url, content=dados, headers=cabecalhos, timeout=20
        ).status_code

    async def rodar():
        await cena.ligar()
        await cena.mestre.acao("combate.iniciar", encontroId="encontro-teste")
        for texto in TEXTOS:
            escolhas = {"escolhas": FICHAS["barbaro"] | {"nome": texto}}
            url = f"/api/personagens/{ficha}"
            status = await asyncio.to_thread(mandar, "PUT", url, cena.tokens["Ana"], escolhas)
            assert status in (200, 422), (texto, status)
            await tudo_de_pe(cena)
        # O limite de jogadores é baixo: bastam os nomes que mais ameaçam a tela.
        for texto in ["\u200b", "\x1c", "\ud800", "x" * 80]:
            entrada = {"codigo": codigo, "nome": texto, "pin": "1234"}
            status = await asyncio.to_thread(mandar, "POST", "/api/acesso/jogador", None, entrada)
            # Um surrogate no nome do jogador nem chega ao banco.
            assert status in (200, 401, 409, 422), (texto, status)
            await tudo_de_pe(cena)
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def pedir(ws, tipo: str, /, **dados) -> list[dict]:
    """Manda uma ação e devolve o que chegou até a resposta dela."""
    ws.send_json({"tipo": tipo, "dados": dados, "ref": "r"})
    recebidas = []
    while not recebidas or recebidas[-1]["dados"].get("ref") != "r":
        recebidas.append(ws.receive_json())
    return recebidas


def entrar(ws, token: str) -> dict:
    ws.receive_json()
    recebidas = pedir(ws, "sistema.autenticar", token=token)
    assert recebidas[-1]["tipo"] == "acao.confirmada", recebidas
    return recebidas[0]["dados"]


def no_banco(mesa, funcao):
    """Grava direto, sem a trava: é assim que um estado estragado chegaria lá."""

    async def rodar():
        async with mesa.app.state.sessoes() as db:
            resultado = await funcao(db, await db.get(SessaoDB, ID_SESSAO))
            await db.commit()
            return resultado

    return mesa.cliente.portal.call(rodar)


def sala_gravada(mesa) -> dict:
    async def ler(db, sala):
        return {"iniciativa": sala.iniciativa, "rodada": sala.rodada}

    return no_banco(mesa, ler)


def test_acao_que_estragaria_a_sessao_nao_grava_nem_derruba(mesa, monkeypatch):
    async def estragar(mesa_, _):
        mesa_.sala.iniciativa = [{"id": "c-1", "nome": "   "}]
        return "Estragar"

    monkeypatch.setitem(acoes.ACOES, a.SessaoIniciar, (acoes.SO_MESTRE, estragar))
    mestre = mesa.mestre()
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        [erro] = pedir(ws, "sessao.iniciar")
        assert (erro["tipo"], erro["dados"]["mensagem"]) == ("sistema.erro", MENSAGEM)
        assert sala_gravada(mesa)["iniciativa"] == []
        assert pedir(ws, "sessao.pausar")[-1]["dados"]["mensagem"] != MENSAGEM
    assert mesa.ok("GET", "/api/sessao", mestre)["avisos"] == []

    async def direto():
        async with mesa.app.state.sessoes() as db, escrita(db):
            sala = await db.get(SessaoDB, ID_SESSAO)
            sala.iniciativa = [{"id": "c-1"}]
            await db.commit()

    with pytest.raises(EstadoInvalido):
        mesa.cliente.portal.call(direto)
    assert sala_gravada(mesa)["iniciativa"] == []


def test_backup_que_estragaria_a_sessao_e_recusado(mesa):
    mestre = mesa.mestre()
    mesa.telao(mestre)
    zip_ = mesa.pedir("GET", "/api/mestre/backup", mestre).content
    saida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(zip_)) as antigo, zipfile.ZipFile(saida, "w") as novo:
        dados = json.loads(antigo.read("dados.json"))
        dados["sessoes"][0]["iniciativa"] = [{"id": "c-1", "nome": "   "}]
        novo.writestr("manifest.json", antigo.read("manifest.json"))
        novo.writestr("dados.json", json.dumps(dados))
    recusa = mesa.pedir("POST", "/api/mestre/backup", mestre, content=saida.getvalue())
    assert recusa.status_code == 422, recusa.text
    assert mesa.ok("GET", "/api/sessao", mestre)["avisos"] == []


def test_ref_que_nao_vira_json_nao_derruba_quem_mandou(mesa):
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mesa.mestre())
        ws.send_text('{"tipo": "combate.editar", "dados": {"nome": "\\ud800"}, "ref": "\\ud800"}')
        erro = ws.receive_json()
        assert (erro["tipo"], erro["dados"]["ref"]) == ("sistema.erro", None)
        assert pedir(ws, "sessao.iniciar")[-1]["tipo"] == "acao.confirmada"


def montar_mesa_estragada(mesa) -> tuple[str, str, str, str]:
    """Um combate em andamento e, depois, lixo gravado direto no banco."""
    mestre, ana, telao = mesa.mestre(), mesa.jogador("Ana"), mesa.telao()
    mestre = mesa.mestre()
    corpo = {"escolhas": FICHAS["barbaro"] | {"nome": "Grum"}}
    ficha = mesa.ok("POST", "/api/personagens", ana, json=corpo)["personagem"]["id"]
    mesa.ok("POST", f"/api/personagens/{ficha}/finalizar", ana)
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        pedir(ws, "combate.iniciar", encontroId="encontro-teste")

    async def estragar(db, sala):
        # O nome só de espaços que a versão anterior chegava a gravar.
        primeiro, *resto = sala.iniciativa
        vulto = next(c for c in [primeiro, *resto] if c["nome"] == "Vulto 2")
        outros = [c for c in sala.iniciativa if c["id"] != vulto["id"]]
        sala.iniciativa = [*outros, vulto | {"nome": "   "}]
        sala.turno_combatente_id = vulto["id"]
        sala.historico = [*sala.historico, {"id": "a-999"}]
        sala.pistas_reveladas = [{"semId": True}]
        sala.dados_virtuais = {"todos": "talvez"}
        eventos = list(await db.scalars(select(EventoDB).where(EventoDB.tipo == "registro")))
        eventos[0].dados = {"quebrado": True}

    no_banco(mesa, estragar)
    return mestre, ana, telao, ficha


def test_estado_ilegivel_no_banco_tem_saida(mesa):
    mestre, ana, telao, ficha = montar_mesa_estragada(mesa)

    for token in (mestre, ana, telao):
        visao = mesa.ok("GET", "/api/sessao", token)
        assert sorted(c["nome"] for c in visao["iniciativa"]) == ["Grum", "Vulto 1"]
        assert ("avisos" in visao) == (token == mestre)
    avisos = " ".join(mesa.ok("GET", "/api/sessao", mestre)["avisos"])
    for trecho in ["combatente", "desfazer", "pista", "dados_virtuais", "registro"]:
        assert trecho in avisos
    assert mesa.ok("GET", "/api/sessao", telao)["turnoCombatenteId"] is None

    with mesa.cliente.websocket_connect("/ws") as ws:
        estado = entrar(ws, mestre)
        assert estado["avisos"]
        vulto = next(c for c in estado["iniciativa"] if c["nome"] == "Vulto 1")
        # O resto do combate continua jogável, sem apagar o que está ilegível.
        dano = {"combatenteId": vulto["id"], "danos": [{"valor": 5}]}
        assert pedir(ws, "combate.dano", **dano)[-1]["tipo"] == "acao.confirmada"
        assert pedir(ws, "combate.proximo-turno")[-1]["tipo"] == "acao.confirmada"
        assert len(sala_gravada(mesa)["iniciativa"]) == 3
        for _ in range(2):
            acao = mesa.ok("GET", "/api/sessao", mestre)["desfazer"][0]["id"]
            assert pedir(ws, "sessao.desfazer", acaoId=acao)[-1]["tipo"] == "acao.confirmada"
        # A saída: encerrar o combate.
        assert pedir(ws, "combate.encerrar")[-1]["tipo"] == "acao.confirmada"
        depois = mesa.ok("GET", "/api/sessao", mestre)
        assert (depois["iniciativa"], depois["rodada"]) == ([], 0)
        assert "combatente" not in " ".join(depois["avisos"])
        # Desfazer o encerramento traria o lixo de volta: a ação só sai da lista.
        acao = depois["desfazer"][0]["id"]
        recusa = pedir(ws, "sessao.desfazer", acaoId=acao)[-1]
        assert "ilegível" in recusa["dados"]["mensagem"]
        assert mesa.ok("GET", "/api/sessao", mestre)["desfazer"][0]["id"] != acao
    assert sala_gravada(mesa) == {"iniciativa": [], "rodada": 0}


def test_ficha_ilegivel_nao_derruba_as_telas(mesa):
    mestre, ana, telao, ficha = montar_mesa_estragada(mesa)

    async def estragar(db, sala):
        linha = await db.get(PersonagemDB, ficha)
        linha.estado = {"pvAtual": -1}

    no_banco(mesa, estragar)
    for token in (mestre, ana, telao):
        assert mesa.ok("GET", "/api/sessao", token)["grupo"] == []
    assert mesa.ok("GET", "/api/sessao", ana)["personagem"] is None
    assert any(ficha in aviso for aviso in mesa.ok("GET", "/api/sessao", mestre)["avisos"])
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        recusa = pedir(ws, "personagem.dano", personagemId=ficha, valor=1)[-1]
        assert "ilegível" in recusa["dados"]["mensagem"]
        for tipo in ["combate.proximo-turno", "combate.encerrar"]:
            assert pedir(ws, tipo)[-1]["tipo"] == "acao.confirmada"
        assert pedir(ws, "combate.iniciar", encontroId="encontro-teste")[-1]["tipo"] == (
            "acao.confirmada"
        )
    # Sem mexer no banco: o mestre apaga a ficha pela API.
    mesa.ok("DELETE", f"/api/personagens/{ficha}", mestre)
    assert "ficha" not in " ".join(mesa.ok("GET", "/api/sessao", mestre)["avisos"]).lower()
