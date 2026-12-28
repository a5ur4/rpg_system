"""A sessão ao vivo, contra o servidor de verdade (uvicorn em outro processo).

Um mestre, quatro jogadores e um telão, cada um com seu WebSocket.
"""

import asyncio
import json
import os
import socket
import subprocess
import sys
import time

import anyio
import httpx2
import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from app.realtime.transmissao import SOBRECARGA, Conexao, diferencas
from app.realtime.websocket import MAIOR_MENSAGEM
from fichas import FICHAS
from mesa import BACKEND, SENHA, imagem

JOGADORES = {"Ana": "barbaro", "Bia": "clerigo", "Caio": "guerreiro", "Duda": "ladino"}


class Servidor:
    def __init__(self, config) -> None:
        with socket.socket() as livre:
            livre.bind(("127.0.0.1", 0))
            self.porta = livre.getsockname()[1]
        self.base = f"http://127.0.0.1:{self.porta}"
        self.ambiente = os.environ | {
            "DATABASE_URL": config.database_url,
            "DATA_DIR": str(config.data_dir),
            "CONTENT_DIR": str(config.content_dir),
            "SENHA_MESTRE": SENHA,
            "ENDERECO_LAN": "192.168.0.50",
        }
        self.processo = None

    def ligar(self) -> None:
        comando = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(self.porta)]
        comando += ["--ws-max-size", str(MAIOR_MENSAGEM)]
        self.processo = subprocess.Popen(comando, cwd=BACKEND, env=self.ambiente)
        prazo = time.monotonic() + 20
        while time.monotonic() < prazo:
            try:
                if httpx2.get(f"{self.base}/api/health", timeout=1).status_code == 200:
                    return
            except httpx2.HTTPError:
                time.sleep(0.05)
        raise RuntimeError("O servidor de teste não subiu.")

    def desligar(self) -> None:
        self.processo.kill()
        self.processo.wait()

    def pedir(self, metodo: str, caminho: str, token: str | None = None, **resto):
        cabecalhos = {"authorization": f"Bearer {token}"} if token else {}
        resposta = httpx2.request(
            metodo, self.base + caminho, headers=cabecalhos, timeout=20, **resto
        )
        assert resposta.status_code < 300, f"{resposta.status_code} {resposta.text}"
        return resposta.json() if resposta.content else None


class Cliente:
    """Um aparelho: guarda tudo o que recebe e aplica os eventos, como a tela faria."""

    def __init__(self, servidor: Servidor, token: str) -> None:
        self.servidor, self.token = servidor, token
        self.recebidas: list[dict] = []
        self.estado: dict = {}
        self._novidade = asyncio.Event()
        self._refs = 0

    async def ligar(self) -> None:
        self.socket = await connect(f"ws://127.0.0.1:{self.servidor.porta}/ws", max_size=None)
        self.leitor = asyncio.create_task(self._ler())
        resposta = await self.pedir("sistema.autenticar", token=self.token)
        assert resposta["tipo"] == "acao.confirmada", resposta

    async def desligar(self) -> None:
        await self.socket.close()
        await self.leitor

    async def _ler(self) -> None:
        try:
            async for texto in self.socket:
                mensagem = json.loads(texto)
                mensagem["_em"] = time.perf_counter()
                self.recebidas.append(mensagem)
                self._aplicar(mensagem["tipo"], mensagem["dados"])
                self._novidade.set()
        except ConnectionClosed:
            pass

    def _aplicar(self, tipo: str, dados: dict) -> None:
        estado = self.estado
        if tipo == "sessao.estado":
            self.estado = dados
        elif tipo == "combate.atualizado":
            estado.update(dados)
        elif tipo in ("personagem.atualizado", "personagem.resumo"):
            if tipo == "personagem.atualizado" and "personagem" in estado:
                estado["personagem"] = dados
            else:
                outros = [p for p in estado["grupo"] if p["id"] != dados["id"]]
                estado["grupo"] = [*outros, dados]
        elif tipo in ("rolagem.registrada", "registro.adicionado"):
            chave = "rolagens" if tipo == "rolagem.registrada" else "registro"
            estado[chave] = [*estado[chave], dados][-100:]
        elif tipo == "sala.atualizada":
            estado["salaAtual"] = dados["sala"]
            if "salaAtualId" in estado:
                estado["salaAtualId"] = dados["sala"] and dados["sala"]["id"]
        elif tipo == "telao.imagem":
            estado["imagemTelao"] = dados["imagem"]
        elif tipo == "desfazer.atualizado":
            estado["desfazer"] = dados["acoes"]

    async def esperar(self, condicao, prazo: float = 5) -> dict:
        """A primeira mensagem recebida que satisfaz a condição."""
        vistas = 0
        async with asyncio.timeout(prazo):
            while True:
                for mensagem in self.recebidas[vistas:]:
                    if condicao(mensagem):
                        return mensagem
                vistas = len(self.recebidas)
                self._novidade.clear()
                await self._novidade.wait()

    async def pedir(self, tipo: str, /, **dados) -> dict:
        self._refs += 1
        ref = f"{id(self)}-{self._refs}"
        await self.socket.send(json.dumps({"tipo": tipo, "dados": dados, "ref": ref}))
        return await self.esperar(lambda m: m["dados"].get("ref") == ref, 20)

    async def acao(self, tipo: str, /, **dados) -> None:
        resposta = await self.pedir(tipo, **dados)
        assert resposta["tipo"] == "acao.confirmada", (tipo, resposta)

    async def assentar(self) -> None:
        """Depois do pong, já chegou tudo o que o servidor tinha enfileirado antes."""
        marca = len(self.recebidas)
        await self.socket.send(json.dumps({"tipo": "sistema.ping", "dados": {}}))
        vistas = marca
        async with asyncio.timeout(5):
            while not any(m["tipo"] == "sistema.pong" for m in self.recebidas[vistas:]):
                self._novidade.clear()
                await self._novidade.wait()


def normalizar(estado: dict) -> dict:
    return estado | {"grupo": sorted(estado["grupo"], key=lambda p: p["id"])}


class Cena:
    """A mesa completa, montada pela API como no dia do jogo."""

    def __init__(self, servidor: Servidor) -> None:
        self.servidor = servidor
        pedir = servidor.pedir
        self.mestre_token = pedir("POST", "/api/acesso/mestre", json={"senha": SENHA})["token"]
        codigo = pedir("GET", "/api/mestre/sala-de-jogo", self.mestre_token)["codigo"]
        self.tokens, self.fichas = {}, {}
        for nome, classe in JOGADORES.items():
            corpo = {"codigo": codigo, "nome": nome, "pin": "1234"}
            token = pedir("POST", "/api/acesso/jogador", json=corpo)["token"]
            escolhas = {"escolhas": FICHAS[classe] | {"nome": f"PJ {nome}"}}
            ficha = pedir("POST", "/api/personagens", token, json=escolhas)["personagem"]["id"]
            pedir("POST", f"/api/personagens/{ficha}/finalizar", token)
            self.tokens[nome], self.fichas[nome] = token, ficha
        chave = pedir("POST", "/api/mestre/telao-link", self.mestre_token)["chave"]
        self.telao_token = pedir("POST", "/api/acesso/telao", json={"chave": chave})["token"]

    async def ligar(self) -> None:
        self.mestre = Cliente(self.servidor, self.mestre_token)
        self.jogadores = {n: Cliente(self.servidor, t) for n, t in self.tokens.items()}
        self.telao = Cliente(self.servidor, self.telao_token)
        for cliente in self.todos:
            await cliente.ligar()

    async def desligar(self) -> None:
        for cliente in self.todos:
            await cliente.desligar()

    @property
    def publicos(self) -> list[Cliente]:
        return [*self.jogadores.values(), self.telao]

    @property
    def todos(self) -> list[Cliente]:
        return [self.mestre, *self.publicos]

    def sessao(self, token: str | None = None) -> dict:
        return self.servidor.pedir("GET", "/api/sessao", token or self.mestre_token)

    async def conferir_estados(self) -> None:
        """O que cada tela montou com os eventos é igual ao que a API diz agora."""
        for cliente in self.todos:
            await cliente.assentar()
            esperado = await anyio.to_thread.run_sync(self.sessao, cliente.token)
            assert normalizar(cliente.estado) == normalizar(esperado)


@pytest.fixture
def servidor(configuracao):
    servidor = Servidor(configuracao)
    servidor.ligar()
    yield servidor
    servidor.desligar()


@pytest.fixture
def cena(servidor) -> Cena:
    return Cena(servidor)


def test_o_servidor_corta_a_mensagem_acima_do_teto(servidor):
    async def rodar():
        async with connect(f"ws://127.0.0.1:{servidor.porta}/ws", max_size=None) as socket:
            assert json.loads(await socket.recv())["tipo"] == "sistema.conectado"
            await socket.send("x" * (MAIOR_MENSAGEM + 1))
            with pytest.raises(ConnectionClosed) as fechada:
                await asyncio.wait_for(socket.recv(), 5)
            # 1009: nem chegou ao app, que responderia "Mensagem grande demais.".
            assert fechada.value.rcvd.code == 1009

    asyncio.run(rodar())


def test_mudanca_de_pv_chega_aos_seis_em_menos_de_500ms(cena):
    async def rodar():
        await cena.ligar()
        await cena.mestre.acao("combate.iniciar", encontroId="encontro-teste")
        ana = cena.fichas["Ana"]
        piores = []
        for rodada in range(10):
            inicio = time.perf_counter()
            await cena.mestre.acao("personagem.dano", personagemId=ana, valor=1)
            pv = 26 - rodada

            def chegou(m, pv=pv, ana=ana):
                return m["tipo"].startswith("personagem.") and (
                    m["dados"]["id"] == ana
                    and m["dados"].get("pvAtual", (m["dados"].get("estado") or {}).get("pvAtual"))
                    == pv
                )

            quem = [cena.mestre, cena.jogadores["Ana"], cena.jogadores["Bia"], cena.telao]
            quem += [cena.jogadores["Caio"], cena.jogadores["Duda"]]
            chegadas = [await c.esperar(chegou) for c in quem]
            piores.append(max(m["_em"] for m in chegadas) - inicio)
        print(f"Pior latência: {max(piores) * 1000:.0f} ms")
        assert max(piores) < 0.5
        for cliente in cena.todos:
            seqs = [m["seq"] for m in cliente.recebidas]
            assert seqs == sorted(set(seqs)), "seq precisa crescer a cada mensagem"
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def test_reconexao_no_meio_do_combate_recupera_o_estado(cena):
    async def rodar():
        await cena.ligar()
        await cena.mestre.acao("combate.iniciar", encontroId="encontro-teste")
        await cena.mestre.acao("combate.proximo-turno")
        caidos = [cena.jogadores["Ana"], cena.telao]
        ultimo = max(m["seq"] for c in caidos for m in c.recebidas)
        for cliente in caidos:
            await cliente.desligar()

        vulto = next(c for c in cena.sessao()["iniciativa"] if c["nome"] == "Vulto 1")
        await cena.mestre.acao("combate.dano", combatenteId=vulto["id"], danos=[{"valor": 50}])
        await cena.mestre.acao("personagem.dano", personagemId=cena.fichas["Ana"], valor=9)
        await cena.mestre.acao("combate.proximo-turno")

        for cliente in caidos:
            cliente.recebidas.clear()
            await cliente.ligar()
            estado = next(m for m in cliente.recebidas if m["tipo"] == "sessao.estado")
            assert estado["seq"] > ultimo
        ana = cena.jogadores["Ana"].estado
        assert ana["personagem"]["estado"]["pvAtual"] == 18
        assert ana["rodada"] == 1 and ana["turnoCombatenteId"]
        estados = {c["nome"]: c.get("estado") for c in cena.telao.estado["iniciativa"]}
        assert estados["Vulto 1"] == "muito-ferido"
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def test_alteracoes_simultaneas_no_mesmo_personagem_nao_se_perdem(cena):
    ana_id = cena.fichas["Ana"]
    token = cena.tokens["Ana"]

    async def rodar():
        await cena.ligar()
        ana, mestre = cena.jogadores["Ana"], cena.mestre
        # Com a sessão iniciada, reabrir e finalizar a ficha mantém o que houve na mesa.
        await mestre.acao("sessao.iniciar")
        base = cena.sessao(token)["personagem"]["estado"]
        url = f"{cena.servidor.base}/api/personagens/{ana_id}"
        do_mestre = {"authorization": f"Bearer {cena.mestre_token}"}

        async with httpx2.AsyncClient(timeout=30) as rest:

            async def refazer():
                for _ in range(5):
                    assert (await rest.post(f"{url}/reabrir", headers=do_mestre)).status_code == 200
                    resposta = await rest.post(f"{url}/finalizar", headers=do_mestre)
                    assert resposta.status_code == 200, resposta.text

            async def retratos():
                arquivo = {"arquivo": ("r.png", imagem(tamanho=(40, 40)), "image/png")}
                for _ in range(5):
                    resposta = await rest.post(f"{url}/retrato", headers=do_mestre, files=arquivo)
                    assert resposta.status_code == 200, resposta.text

            def varias(cliente, tipo, **dados):
                return [cliente.pedir(tipo, personagemId=ana_id, **dados) for _ in range(10)]

            respostas = await asyncio.gather(
                *varias(ana, "personagem.dano", valor=1),
                *varias(mestre, "personagem.dano", valor=1),
                *varias(ana, "personagem.ouro", quantidade=1),
                *varias(mestre, "personagem.ouro", quantidade=2),
                *varias(mestre, "personagem.item", nome="Vela", quantidade=1),
                refazer(),
                retratos(),
            )
        # Uma ação pode pegar a ficha reaberta no meio: ela continua valendo.
        assert [r["tipo"] for r in respostas if r] == ["acao.confirmada"] * 50
        estado = cena.sessao(token)["personagem"]["estado"]
        assert estado["pvAtual"] == base["pvAtual"] - 20
        assert estado["pecasDeOuro"] == base["pecasDeOuro"] + 30
        assert [i["quantidade"] for i in estado["inventario"] if i["nome"] == "Vela"] == [10]
        await cena.conferir_estados()
        await cena.desligar()

    asyncio.run(rodar())


def test_reiniciar_o_servidor_no_meio_do_combate_mantem_tudo(cena):
    async def preparar():
        await cena.ligar()
        mestre = cena.mestre
        await mestre.acao("sessao.sala", salaId="sala-teste")
        await mestre.acao("sessao.iniciar")
        await mestre.acao("combate.iniciar", encontroId="encontro-teste")
        for _ in range(8):  # Seis combatentes: entra na rodada 2.
            await mestre.acao("combate.proximo-turno")
        vulto = next(c for c in cena.sessao()["iniciativa"] if c["nome"] == "Vulto 2")
        await mestre.acao("combate.dano", combatenteId=vulto["id"], danos=[{"valor": 13}])
        await mestre.acao("combate.pv-temporario", combatenteId=vulto["id"], valor=4)
        await mestre.acao("personagem.dano", personagemId=cena.fichas["Caio"], valor=5)
        return max(m["seq"] for m in mestre.recebidas)

    async def depois(ultimo):
        await cena.ligar()
        assert min(m["seq"] for m in cena.mestre.recebidas if m["tipo"] == "sessao.estado") > ultimo
        # Desfazer continua valendo depois de reiniciar.
        acao = cena.mestre.estado["desfazer"][0]["id"]
        await cena.mestre.acao("sessao.desfazer", acaoId=acao)
        await cena.conferir_estados()
        await cena.desligar()

    ultimo = asyncio.run(preparar())
    antes = cena.sessao()
    cena.servidor.desligar()
    cena.servidor.ligar()
    depois_de_reiniciar = cena.sessao()
    assert depois_de_reiniciar == antes
    assert antes["rodada"] == 2 and antes["turnoCombatenteId"]
    assert antes["cronometro"]["contandoDesde"]
    vulto = next(c for c in antes["iniciativa"] if c["nome"] == "Vulto 2")
    assert (vulto["pvAtual"], vulto["pvTemporario"]) == (64, 4)
    asyncio.run(depois(ultimo))


# Só existem na visão do mestre.
CAMPOS_PROIBIDOS = {
    "oculto",
    "secreta",
    "referenciaId",
    "salaAtualId",
    "pistaId",
    "npcId",
    "monstroId",
    "porJogador",
    "cronometro",
    "desfazer",
    "tatica",
    "segredo",
    "notas",
    "estatisticas",
}
CAMPOS_DO_COMBATENTE = {
    "id",
    "tipo",
    "nome",
    "iniciativa",
    "imagemId",
    "condicoes",
    "aguardandoIniciativa",
    "personagemId",
    "estado",
}


def percorrer(no):
    """Todos os objetos e valores de uma mensagem."""
    yield no
    if isinstance(no, dict):
        for valor in no.values():
            yield from percorrer(valor)
    elif isinstance(no, list):
        for valor in no:
            yield from percorrer(valor)


def test_nada_secreto_chega_a_jogador_ou_telao(cena):
    pedir, token = cena.servidor.pedir, cena.mestre_token

    def enviar(id_, tipo, titulo):
        arquivo = {"arquivo": ("i.png", imagem(tamanho=(40, 40)), "image/png")}
        dados = {"tipo": tipo, "titulo": titulo} | ({"id": id_} if id_ else {})
        return pedir("POST", "/api/imagens", token, data=dados, files=arquivo)["id"]

    enviar("cenario-teste", "cenario", "O salão")
    enviar("monstro-teste", "monstro", "Uma sombra")
    enviar("npc-teste", "npc", "Um velho")
    escondida = enviar(None, "cenario", "SEGREDO-TITULO")

    async def rodar():
        await cena.ligar()
        mestre, ana = cena.mestre, cena.jogadores["Ana"]
        eu = cena.fichas["Ana"]
        await mestre.acao("sessao.iniciar")
        await mestre.acao("sessao.sala", salaId="sala-teste")
        await mestre.acao("sessao.telao", modo="cenario")
        await mestre.acao("revelar.pista", pistaId="pista-segredo")
        await mestre.acao("revelar.npc", npcId="velho-teste")
        await mestre.acao("revelar.imagem", imagemId="monstro-teste")
        await mestre.acao("combate.iniciar", encontroId="encontro-teste")
        await mestre.acao(
            "combate.adicionar", monstroId="vulto-teste", nome="SEGREDO-EMBOSCADO", oculto=True
        )
        lista = {c["nome"]: c["id"] for c in cena.sessao()["iniciativa"]}
        oculto, vulto = lista["SEGREDO-EMBOSCADO"], lista["Vulto 1"]
        await mestre.acao("combate.iniciativa", combatenteId=oculto, valor=50)
        await mestre.acao("combate.proximo-turno")  # A vez é do combatente oculto.
        await mestre.acao("combate.iniciativa", combatenteId=vulto, valor=None)
        for alvo in (vulto, oculto):
            await mestre.acao("combate.dano", combatenteId=alvo, danos=[{"valor": 13}])
            await mestre.acao("combate.pv-temporario", combatenteId=alvo, valor=9)
            await mestre.acao("combate.condicao", combatenteId=alvo, condicaoId="caido", ativa=True)
        await mestre.acao("combate.cura", combatenteId=vulto, valor=2)
        await mestre.acao(
            "dados.rolar", dado="d20", resultados=[11], secreta=True, motivo="SEGREDO-ROLAGEM"
        )
        await mestre.acao(
            "dados.rolar",
            dado="d100",
            fonte="virtual",
            secreta=True,
            motivo="SEGREDO-ROLAGEM-VIRTUAL",
        )
        await mestre.acao("dados.rolar", dado="d6", resultados=[4], motivo="Queda")
        await mestre.acao("sessao.dados-virtuais", personagemId=eu, liberado=True)
        await ana.acao("dados.rolar", dado="d20", fonte="virtual")
        await ana.acao("personagem.dano", personagemId=eu, valor=3)
        await mestre.acao("personagem.pv", personagemId=eu, valor=20)
        await mestre.acao("sessao.desfazer", acaoId=cena.mestre.estado["desfazer"][0]["id"])
        assert (await ana.pedir("combate.dano", combatenteId=oculto, danos=[{"valor": 1}]))[
            "tipo"
        ] == "sistema.erro"
        assert (await ana.pedir("combate.iniciativa", combatenteId=oculto, valor=1))["dados"][
            "mensagem"
        ] == "Você não tem permissão para isso."
        await mestre.acao("combate.editar", combatenteId=vulto, oculto=True)
        await mestre.acao("combate.remover", combatenteId=oculto)
        await mestre.acao("sessao.pausar")
        await cena.conferir_estados()
        # Quem entra depois também recebe só o que pode.
        tardio = Cliente(cena.servidor, cena.telao_token)
        await tardio.ligar()
        await tardio.desligar()
        await mestre.acao("combate.encerrar")
        await mestre.acao("sessao.encerrar")
        await cena.conferir_estados()
        await cena.desligar()
        return tardio

    tardio = asyncio.run(rodar())

    proibidos = [
        "SEGREDO",
        "vulto-teste",
        "velho-teste",
        "pista-segredo",
        "sala-teste",
        "encontro-teste",
        "cenario-teste",
        "monstro-teste",
        "npc-teste",
        escondida,
    ]
    tipos = set()
    for cliente in [*cena.publicos, tardio]:
        for mensagem in cliente.recebidas:
            tipos.add(mensagem["tipo"])
            texto = json.dumps({k: v for k, v in mensagem.items() if k != "_em"})
            for trecho in proibidos:
                assert trecho not in texto, (mensagem["tipo"], trecho)
            for no in percorrer(mensagem["dados"]):
                if not isinstance(no, dict):
                    continue
                assert not CAMPOS_PROIBIDOS & no.keys(), (mensagem["tipo"], no)
                # Combatente: só o estado aproximado, nunca PV, CA ou temporários.
                if "aguardandoIniciativa" in no:
                    assert no.keys() <= CAMPOS_DO_COMBATENTE, no
    # O próprio script exercitou os eventos que as telas públicas recebem.
    assert {
        "sessao.estado",
        "combate.atualizado",
        "rolagem.registrada",
        "registro.adicionado",
        "personagem.resumo",
        "personagem.atualizado",
        "sala.atualizada",
        "telao.imagem",
    } <= tipos
    assert any(m["tipo"] == "personagem.atualizado" for m in cena.jogadores["Ana"].recebidas)
    bia = cena.jogadores["Bia"].recebidas
    atualizadas = [m["dados"]["id"] for m in bia if m["tipo"] == "personagem.atualizado"]
    assert set(atualizadas) <= {cena.fichas["Bia"]}


class SocketParado:
    """Um aparelho que parou de ler: o envio nunca termina."""

    async def send_text(self, texto: str) -> None:
        await anyio.sleep_forever()


def test_aparelho_parado_e_descartado_sem_travar_os_outros(mesa):
    mestre = mesa.mestre()
    transmissor = mesa.app.state.transmissor
    with mesa.cliente.websocket_connect("/ws") as bom:
        bom.receive_json()
        bom.send_json({"tipo": "sistema.autenticar", "dados": {"token": mestre}})
        while bom.receive_json()["tipo"] != "acao.confirmada":
            pass
        [real] = transmissor.conexoes

        async def parar() -> Conexao:
            parado = Conexao(SocketParado())
            parado.fila = asyncio.Queue(3)
            parado.quem, parado.token_hash, parado.visao = real.quem, real.token_hash, real.visao
            transmissor.conexoes.add(parado)
            return parado

        parado = mesa.cliente.portal.call(parar)
        escrita = mesa.cliente.portal.start_task_soon(parado.escrever)
        inicio = time.perf_counter()
        for tipo in ["sessao.iniciar", "sessao.pausar"] * 3:
            bom.send_json({"tipo": tipo, "dados": {}})
            while bom.receive_json()["tipo"] != "acao.confirmada":
                pass
        # Quem lê recebeu tudo sem esperar o outro, que encheu a fila e saiu.
        assert time.perf_counter() - inicio < 3
        escrita.result(timeout=2)
        assert (parado.codigo, parado.quem) == (SOBRECARGA, None)


def test_mesma_visao_nao_gera_evento():
    from app.schemas.sessao import SessaoTelao

    assert diferencas(SessaoTelao(id="mesa"), SessaoTelao(id="mesa")) == []
