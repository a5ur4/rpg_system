"""Acesso externo (fichas preenchidas de casa): o que o servidor aplica a quem vem pelo portão.

Aqui o portão é simulado pelos cabeçalhos que ele põe. O portão de verdade (nginx) é
testado em `test_portao.py`.
"""

import asyncio
import json
import secrets
from datetime import UTC, datetime, timedelta
from itertools import count

import httpx2
import pytest
from starlette.websockets import WebSocketDisconnect

from app.api import externo as rotas_do_convite
from app.realtime import transmissao
from app.realtime.transmissao import FORA_ENCERRADO, SOBRECARGA
from app.schemas.api import Papel
from app.servicos import externo
from app.servicos.seguranca import hash_token
from fichas import FICHAS
from mesa import Mesa, imagem

ORIGEM = "https://computador.exemplo.ts.net:8443"
MARCA = "ab" * 32
METODOS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
# Tudo o que passa por fora. Rota nova no app fica de fora até entrar aqui e no portão.
POR_FORA = {
    ("POST", "/api/acesso/jogador"),
    ("GET", "/api/acesso"),
    ("DELETE", "/api/acesso"),
    ("GET", "/api/regras"),
    ("GET", "/api/personagens/prontos"),
    ("POST", "/api/personagens/previa"),
    ("POST", "/api/personagens"),
    ("PUT", "/api/personagens/{personagem_id}"),
    ("DELETE", "/api/personagens/{personagem_id}"),
    ("POST", "/api/personagens/{personagem_id}/finalizar"),
    ("POST", "/api/personagens/{personagem_id}/retrato"),
    ("GET", "/api/imagens/{imagem_id}/arquivo"),
    ("GET", "/api/externo/conferir"),
    ("POST", "/api/externo/convite"),
}
# `grupo`, `previa` e `prontos` com PUT ou DELETE caem na rota da ficha (`{personagem_id}`).
MESMA_ROTA = {
    (metodo, f"/api/personagens/{nome}")
    for metodo in ("PUT", "DELETE")
    for nome in ("grupo", "previa", "prontos")
}


class Link:
    """O link ligado, e pedidos como os que o portão encaminha."""

    def __init__(self, mesa: Mesa) -> None:
        self.mesa = mesa
        self.data_dir = mesa.config.data_dir
        (self.data_dir / "externo").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "externo" / "marca").write_text(MARCA + "\n")
        self.ips = count(1)
        self.convidar()

    def convidar(self, vagas: int = 6, dias: float = 7) -> str:
        self.segredo = secrets.token_urlsafe(32)
        agora = datetime.now(UTC)
        externo._gravar(
            self.data_dir,
            externo.Convite(
                hash=hash_token(self.segredo),
                criado_em=agora,
                expira_em=agora + timedelta(days=dias),
                origem=ORIGEM,
                vagas=vagas,
            ),
        )
        return self.segredo

    def cabecalhos(self, token=None, ip="203.0.113.1", convite=None, origem=ORIGEM) -> dict:
        cabecalhos = {
            "x-cripta-portao": MARCA,
            "x-cripta-ip": ip,
            "cookie": f"cripta_convite={self.segredo if convite is None else convite}",
        }
        if origem:
            cabecalhos["origin"] = origem
        if token:
            cabecalhos["authorization"] = f"Bearer {token}"
        return cabecalhos

    def pedir(self, metodo: str, caminho: str, token: str | None = None, **resto):
        de = {k: resto.pop(k) for k in ("ip", "convite", "origem") if k in resto}
        cabecalhos = self.cabecalhos(token, **de) | resto.pop("headers", {})
        return self.mesa.pedir(metodo, caminho, headers=cabecalhos, **resto)

    def ok(self, metodo: str, caminho: str, token: str | None = None, **resto):
        resposta = self.pedir(metodo, caminho, token, **resto)
        assert resposta.status_code < 300, f"{resposta.status_code} {resposta.text}"
        return resposta.json() if resposta.content else None

    def entrar(self, nome: str, pin: str = "1234", ip="203.0.113.1", codigo=None):
        codigo = codigo or self.mesa.codigo(self.mesa.mestre())
        dados = {"codigo": codigo, "nome": nome, "pin": pin}
        return self.pedir("POST", "/api/acesso/jogador", json=dados, ip=ip)

    def jogador(self, nome: str, **resto) -> str:
        resposta = self.entrar(nome, **resto)
        assert resposta.status_code == 200, resposta.text
        return resposta.json()["token"]

    def ws(self, **de):
        return self.mesa.cliente.websocket_connect("/ws", headers=self.cabecalhos(**de))

    def muitos(self, pedidos: list[tuple[dict, str]]) -> list:
        """`(corpo do login, ip)` ao mesmo tempo, no laço do servidor."""

        async def mandar():
            transporte = httpx2.ASGITransport(app=self.mesa.app)
            async with httpx2.AsyncClient(transport=transporte, base_url="http://teste") as c:
                return await asyncio.gather(
                    *(
                        c.post("/api/acesso/jogador", json=corpo, headers=self.cabecalhos(ip=ip))
                        for corpo, ip in pedidos
                    )
                )

        return self.mesa.cliente.portal.call(mandar)


@pytest.fixture
def link(mesa) -> Link:
    mesa.cliente.cookies.clear()
    return Link(mesa)


def autenticar(socket, token: str) -> dict:
    """Devolve o primeiro estado."""
    assert socket.receive_json()["tipo"] == "sistema.conectado"
    socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": token}, "ref": "a"})
    estado = socket.receive_json()
    assert estado["tipo"] == "sessao.estado", estado
    assert socket.receive_json()["tipo"] == "acao.confirmada"
    return estado


def agir(socket, tipo: str, **dados) -> None:
    socket.send_json({"tipo": tipo, "dados": dados, "ref": tipo})
    while (mensagem := socket.receive_json())["tipo"] != "acao.confirmada":
        assert mensagem["tipo"] != "sistema.erro", (tipo, mensagem)


def fechamento(socket) -> int:
    with pytest.raises(WebSocketDisconnect) as fim:
        for _ in range(20):
            socket.receive_json()
    return fim.value.code


def pronta(link: Link, token: str, classe: str = "barbaro", **de) -> dict:
    """Uma ficha criada e finalizada só por fora."""
    salva = link.ok("POST", "/api/personagens", token, json={"escolhas": FICHAS[classe]}, **de)
    id_ = salva["personagem"]["id"]
    return link.ok("POST", f"/api/personagens/{id_}/finalizar", token, **de)


# --- a lista ----------------------------------------------------------------------------


def test_por_fora_so_passa_o_que_esta_na_lista(link):
    app = link.mesa.app
    # Uma rota criada depois: bloqueada sem ninguém precisar lembrar.
    app.add_api_route("/api/nova-rota", lambda: {"segredo": 1}, methods=["GET", "POST"])
    esquema = app.openapi()["paths"]
    caminhos = set(esquema) | {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json", "/"}
    caminhos |= {r.path for r in app.routes if isinstance(getattr(r, "path", None), str)}
    caminhos -= {"/ws"}
    assert "/api/nova-rota" in caminhos and len(caminhos) > 40
    assert {caminho for _, caminho in POR_FORA} <= caminhos

    mestre = link.mesa.mestre()
    for caminho in sorted(caminhos):
        url = caminho
        for parametro in ("personagem_id", "imagem_id", "criatura_id", "jogador_id"):
            url = url.replace(f"{{{parametro}}}", "x")
        for metodo in METODOS:
            resposta = link.pedir(metodo, url, mestre)
            bloqueada = resposta.status_code == 404 and (
                metodo == "HEAD" or resposta.json() == {"detail": "Não encontrado."}
            )
            assert bloqueada != ((metodo, caminho) in POR_FORA | MESMA_ROTA), (
                metodo,
                caminho,
                resposta.text,
            )


def test_marca_forjada_no_wifi_nao_da_vantagem(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    for marca in ("0" * 64, "", "1", MARCA.upper()):
        resposta = mesa.pedir("GET", "/api/acesso", mestre, headers={"x-cripta-portao": marca})
        assert resposta.status_code == 403, marca
        with pytest.raises(WebSocketDisconnect):
            with mesa.cliente.websocket_connect("/ws", headers={"x-cripta-portao": marca}):
                pass
    duas = [("x-cripta-portao", MARCA), ("x-cripta-portao", MARCA)]
    assert mesa.cliente.get("/api/regras", headers=duas).status_code == 403
    # Sem o arquivo da marca, ninguém passa por "portão".
    (link.data_dir / "externo" / "marca").unlink()
    assert link.pedir("GET", "/api/externo/conferir").status_code == 403


def test_ip_informado_no_wifi_e_ignorado(link):
    mesa = link.mesa
    for tentativa in range(10):
        resposta = mesa.pedir(
            "POST",
            "/api/acesso/jogador",
            json={"codigo": "ERRADO", "nome": "Zé", "pin": "1234"},
            headers={"x-cripta-ip": f"198.51.100.{tentativa}"},
        )
        assert resposta.status_code == 401
    resposta = mesa.pedir(
        "POST",
        "/api/acesso/jogador",
        json={"codigo": "ERRADO", "nome": "Zé", "pin": "1234"},
        headers={"x-cripta-ip": "198.51.100.99"},
    )
    assert resposta.status_code == 429


def test_no_wifi_as_rotas_do_convite_nao_existem(link):
    assert link.mesa.pedir("GET", "/api/externo/conferir").status_code == 404
    resposta = link.mesa.pedir("POST", "/api/externo/convite", json={"convite": link.segredo})
    assert resposta.status_code == 404


# --- mestre e telão por fora ------------------------------------------------------------


def test_token_de_mestre_e_de_telao_nao_vale_por_fora(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    imagem_id = mesa.enviar_imagem(mestre)["id"]
    for token in (mestre, mesa.telao(mestre)):
        assert link.pedir("GET", "/api/acesso", token).status_code == 403
        assert link.pedir("GET", "/api/regras", token).status_code == 403
        arquivo = f"/api/imagens/{imagem_id}/arquivo"
        assert link.pedir("GET", arquivo, token).status_code == 401
        # Nem pelo cookie que o <img> usa.
        for papel in ("mestre", "telao"):
            cookie = f"cripta_convite={link.segredo}; cripta_{papel}={token}"
            assert link.pedir("GET", arquivo, headers={"cookie": cookie}).status_code == 401
        with link.ws() as socket:
            socket.receive_json()
            socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": token}})
            assert socket.receive_json()["tipo"] == "sistema.erro"
            assert fechamento(socket) == 4401
        # No Wi-Fi o mesmo token segue valendo.
        assert mesa.pedir("GET", "/api/regras", token).status_code == 200


# --- convite ----------------------------------------------------------------------------


def test_convite_ausente_errado_antigo_e_vencido(link):
    antigo = link.segredo
    assert link.pedir("GET", "/api/externo/conferir").status_code == 204
    link.convidar()
    for convite in ("", "outro", antigo):
        resposta = link.pedir("GET", "/api/regras", convite=convite)
        assert resposta.status_code == 401
        assert resposta.headers["x-cripta-fora"] == "sem-convite"
        corpo = {"convite": convite or "x"}
        assert link.pedir("POST", "/api/externo/convite", json=corpo).status_code == 401
    link.convidar(dias=-0.001)
    assert link.pedir("GET", "/api/externo/conferir").status_code == 401
    assert link.entrar("Ana").status_code == 401
    link.convidar()
    (link.data_dir / "externo" / "convite.json").write_text("{estragado")
    assert link.pedir("GET", "/api/externo/conferir").status_code == 401


def test_convite_apagado_no_meio_do_pedido_e_recusado(link, monkeypatch):
    conferir = rotas_do_convite.situacao_do_convite

    async def conferir_e_apagar(app, segredo):
        acesso = await conferir(app, segredo)
        (link.data_dir / "externo" / "convite.json").unlink()
        return acesso

    monkeypatch.setattr(rotas_do_convite, "situacao_do_convite", conferir_e_apagar)
    resposta = link.pedir("POST", "/api/externo/convite", json={"convite": link.segredo})
    assert resposta.status_code == 401
    assert resposta.headers["x-cripta-fora"] == "sem-convite"
    assert "set-cookie" not in resposta.headers


def test_convite_vira_cookie_seguro(link):
    resposta = link.pedir(
        "POST", "/api/externo/convite", json={"convite": link.segredo}, convite=""
    )
    assert resposta.status_code == 204
    cookie = resposta.headers["set-cookie"].lower()
    for parte in ("httponly", "secure", "samesite=lax", "path=/", "max-age=60"):
        assert parte in cookie
    # Só o hash fica no computador.
    pasta = link.data_dir / "externo"
    assert all(link.segredo not in a.read_text() for a in pasta.iterdir())


def test_cookie_do_jogador_e_secure_so_por_fora(link):
    de_fora = link.entrar("Ana")
    assert "Secure" in de_fora.headers["set-cookie"]
    assert "HttpOnly" in de_fora.headers["set-cookie"]
    codigo = link.mesa.codigo(link.mesa.mestre())
    no_wifi = link.mesa.pedir(
        "POST", "/api/acesso/jogador", json={"codigo": codigo, "nome": "Ana", "pin": "1234"}
    )
    assert "Secure" not in no_wifi.headers["set-cookie"]


def test_so_a_origem_exata_do_link(link):
    token = link.jogador("Ana")
    outras = [None, "http://192.168.0.50:3000", "http://localhost:3000", "null"]
    outras += [ORIGEM.replace("https", "http"), ORIGEM + ".mal"]
    for origem in outras:
        assert (
            link.pedir("POST", "/api/personagens", token, json={}, origem=origem).status_code == 403
        )
        with pytest.raises(WebSocketDisconnect):
            with link.ws(origem=origem):
                pass
        if origem is None:
            continue
        # Também para ler: nenhuma outra origem recebe os cabeçalhos de CORS.
        for metodo, caminho in [
            ("GET", "/api/regras"),
            ("GET", "/api/acesso"),
            ("GET", "/api/personagens/prontos"),
            ("GET", "/api/externo/conferir"),
            ("HEAD", "/api/regras"),
        ]:
            resposta = link.pedir(metodo, caminho, token, origem=origem)
            assert resposta.status_code in (403, 404), (metodo, caminho, origem)
            assert "access-control-allow-origin" not in resposta.headers
    # Sem `Origin` (como o navegador faz num GET da própria página) e com a do link, passa.
    for origem in (None, ORIGEM):
        assert link.pedir("GET", "/api/regras", token, origem=origem).status_code == 200
    # Pelas portas do Wi-Fi, a origem do link não é aceita.
    preflight = link.mesa.pedir(
        "OPTIONS",
        "/api/regras",
        headers={"origin": ORIGEM, "access-control-request-method": "GET"},
    )
    assert "access-control-allow-origin" not in preflight.headers
    with pytest.raises(WebSocketDisconnect):
        with link.mesa.cliente.websocket_connect("/ws", headers={"origin": ORIGEM}):
            pass


# --- começo do jogo ---------------------------------------------------------------------


def test_de_fora_o_teto_da_mensagem_continua_sendo_4096(link):
    with link.ws() as socket:
        assert socket.receive_json()["tipo"] == "sistema.conectado"
        socket.send_text("x" * 4097)
        assert socket.receive_json()["dados"]["mensagem"] == "Mensagem grande demais."
        socket.send_text("x" * 4096)
        assert socket.receive_json()["dados"]["mensagem"] == "Mensagem não reconhecida."


def test_conexoes_sem_login_de_fora_nao_tiram_o_lugar_de_quem_esta_no_wifi(link, monkeypatch):
    monkeypatch.setattr("app.realtime.transmissao.MAXIMO_SEM_LOGIN", 1)
    with link.mesa.cliente.websocket_connect("/ws") as no_wifi, link.ws() as primeira:
        assert no_wifi.receive_json()["tipo"] == "sistema.conectado"
        assert primeira.receive_json()["tipo"] == "sistema.conectado"
        with link.ws() as segunda:
            assert segunda.receive_json()["tipo"] == "sistema.conectado"
            assert fechamento(primeira) == SOBRECARGA
            no_wifi.send_json({"tipo": "sistema.ping", "dados": {}})
            assert no_wifi.receive_json()["tipo"] == "sistema.pong"


def test_iniciar_a_sessao_derruba_os_de_fora_e_nao_os_do_wifi(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    fora = link.jogador("Ana")
    perto = mesa.jogador("Bia")
    with (
        mesa.cliente.websocket_connect("/ws") as do_mestre,
        mesa.cliente.websocket_connect("/ws") as no_wifi,
        link.ws() as por_fora,
    ):
        autenticar(do_mestre, mestre)
        autenticar(no_wifi, perto)
        autenticar(por_fora, fora)
        agir(do_mestre, "sessao.iniciar")
        assert fechamento(por_fora) == 4403
        while (mensagem := no_wifi.receive_json())["tipo"] != "sessao.estado":
            pass
        assert mensagem["dados"]["situacao"] == "em-andamento"
        no_wifi.send_json({"tipo": "sistema.ping", "dados": {}})
        while no_wifi.receive_json()["tipo"] != "sistema.pong":
            pass

    resposta = link.pedir("GET", "/api/regras", fora)
    assert resposta.status_code == 403
    assert resposta.headers["x-cripta-fora"] == "mesa-comecou"
    with link.ws() as socket:
        assert fechamento(socket) == 4403
    assert link.entrar("Ana").status_code == 403
    assert mesa.pedir("GET", "/api/sessao", perto).status_code == 200
    estado = mesa.ok("GET", "/api/mestre/externo", mestre)
    assert estado["ligado"] is False and estado["encerrado"] == "mesa-comecou"

    # Desfazer o começo não ressuscita o convite: é preciso ligar de novo.
    acao = mesa.ok("GET", "/api/sessao", mestre)["desfazer"][0]["id"]
    with mesa.cliente.websocket_connect("/ws") as do_mestre:
        autenticar(do_mestre, mestre)
        agir(do_mestre, "sessao.desfazer", acaoId=acao)
    assert mesa.ok("GET", "/api/sessao", mestre)["situacao"] == "preparacao"
    assert link.pedir("GET", "/api/regras", fora).status_code == 403


def test_o_mestre_ve_o_link_e_o_encerra_na_hora(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    token = link.jogador("Ana")
    estado = mesa.ok("GET", "/api/mestre/externo", mestre)
    assert estado["ligado"] is True
    assert [j["nome"] for j in estado["jogadores"]] == ["Ana"]
    assert estado["endereco"] == ORIGEM and estado["expiraEm"]
    with link.ws() as socket:
        autenticar(socket, token)
        mesa.ok("DELETE", "/api/mestre/externo", mestre)
        assert fechamento(socket) == 4403
    assert link.pedir("GET", "/api/regras", token).status_code == 401
    assert mesa.ok("GET", "/api/mestre/externo", mestre)["encerrado"] == "mestre"
    assert mesa.pedir("GET", "/api/regras", token).status_code == 200


def test_o_mestre_ve_quem_terminou_e_quem_falta(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    pronta(link, link.jogador("Ana"))
    rascunho = link.jogador("bia")
    link.ok("POST", "/api/personagens", rascunho, json={"escolhas": {"nome": "  Zumbi  "}})
    link.jogador("Caio")
    link.jogador("Beto")
    # Quem só entrou pelo Wi-Fi também falta: é um lugar na mesa sem ficha pronta.
    mesa.jogador("Duda")
    # Um erro de PIN não conta como entrada.
    assert link.entrar("Duda", pin="0000").status_code == 401
    ids = {j["nome"]: j["id"] for j in mesa.ok("GET", "/api/mestre/jogadores", mestre)}
    mesa.ok("DELETE", f"/api/mestre/jogadores/{ids['Beto']}", mestre)

    jogadores = mesa.ok("GET", "/api/mestre/externo", mestre)["jogadores"]
    assert [(j["nome"], j["ficha"], j["heroi"]) for j in jogadores] == [
        ("Ana", "pronta", FICHAS["barbaro"]["nome"]),
        ("bia", "rascunho", "Zumbi"),
        ("Caio", "sem-ficha", None),
        ("Duda", "sem-ficha", None),
    ]
    assert [bool(j["ultimaEntrada"]) for j in jogadores] == [True, True, True, False]
    # A lista continua depois de o link acabar: é quando o mestre cobra quem faltou.
    mesa.ok("DELETE", "/api/mestre/externo", mestre)
    assert len(mesa.ok("GET", "/api/mestre/externo", mestre)["jogadores"]) == 4
    # Sem nunca ter ligado, o painel não muda em nada no Wi-Fi.
    (link.data_dir / "externo" / "convite.json").unlink()
    assert mesa.ok("GET", "/api/mestre/externo", mestre)["jogadores"] == []


def test_o_ping_derruba_quem_ficou_com_o_convite_antigo(link):
    token = link.jogador("Ana")
    with link.ws() as socket:
        autenticar(socket, token)
        link.convidar()
        socket.send_json({"tipo": "sistema.ping", "dados": {}})
        assert fechamento(socket) == 4403


def test_convite_encerrado_pelo_script_nao_recebe_mais_nada_mesmo_sem_ping(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    token = link.jogador("Ana")
    with mesa.cliente.websocket_connect("/ws") as do_mestre, link.ws() as por_fora:
        autenticar(do_mestre, mestre)
        autenticar(por_fora, token)
        # O script encerra por fora do servidor: ninguém é avisado na hora.
        externo.encerrar(link.data_dir, "desligado")
        agir(do_mestre, "sessao.iniciar")
        with pytest.raises(WebSocketDisconnect) as fim:
            recebida = por_fora.receive_json()
            raise AssertionError(f"recebeu {recebida}")
        assert fim.value.code == 4403


@pytest.mark.parametrize(("cai_o_de_fora", "codigo"), [(False, SOBRECARGA), (True, FORA_ENCERRADO)])
def test_quem_cai_durante_a_leitura_do_banco_nao_derruba_os_outros(
    link, monkeypatch, cai_o_de_fora, codigo
):
    """A fila de um aparelho enche, ou o convite vence, com o envio da mudança no meio."""
    mesa = link.mesa
    mestre = mesa.mestre()
    perto, fora = mesa.jogador("Bia"), link.jogador("Ana")
    ler = transmissao.acervo_do_app

    def cair_e_ler(app):
        # Chamado depois da primeira leitura do banco, antes de montar as visões.
        for c in app.state.transmissor.conexoes:
            if c.quem and c.quem.papel == Papel.JOGADOR and c.fora == cai_o_de_fora:
                (c.despedir if c.fora else c.derrubar)(codigo)
        return ler(app)

    with (
        mesa.cliente.websocket_connect("/ws") as do_mestre,
        mesa.cliente.websocket_connect("/ws") as no_wifi,
        link.ws() as por_fora,
    ):
        autenticar(do_mestre, mestre)
        autenticar(no_wifi, perto)
        autenticar(por_fora, fora)
        monkeypatch.setattr(transmissao, "acervo_do_app", cair_e_ler)
        agir(do_mestre, "dados.rolar", dado="d6", resultados=[4])
        caiu, ficou = (por_fora, no_wifi) if cai_o_de_fora else (no_wifi, por_fora)
        assert fechamento(caiu) == codigo
        ficou.send_json({"tipo": "sistema.ping", "dados": {}})
        while ficou.receive_json()["tipo"] != "sistema.pong":
            pass


def test_por_fora_nao_se_age_na_mesa(link):
    token = link.jogador("Ana")
    ficha = pronta(link, token)
    with link.ws() as socket:
        autenticar(socket, token)
        rolagem = {
            "dado": "d20",
            "quantidade": 1,
            "modificador": 0,
            "modo": "normal",
            "fonte": "fisico",
            "resultados": [20],
            "motivo": "",
            "secreta": False,
        }
        for tipo, dados in (
            ("dados.rolar", rolagem),
            ("personagem.dano", {"personagemId": ficha["id"], "valor": 1}),
            ("sessao.iniciar", {}),
        ):
            socket.send_json({"tipo": tipo, "dados": dados, "ref": "x"})
            erro = socket.receive_json()
            assert erro["tipo"] == "sistema.erro" and "no dia" in erro["dados"]["mensagem"]
        socket.send_text(" " * 5000)
        assert "grande" in socket.receive_json()["dados"]["mensagem"]


# --- limites ----------------------------------------------------------------------------


def test_os_erros_de_um_nao_bloqueiam_os_outros(link):
    codigo = link.mesa.codigo(link.mesa.mestre())
    ips = [f"203.0.113.{n}" for n in range(1, 6)]
    for _ in range(10):
        assert link.entrar("Zé", ip=ips[0], codigo="ERRADO").status_code == 401
    assert link.entrar("Zé", ip=ips[0], codigo=codigo).status_code == 429
    for numero, ip in enumerate(ips[1:]):
        for _ in range(3):
            assert link.entrar(f"P{numero}", ip=ip, codigo="ERRADO").status_code == 401
        assert link.entrar(f"P{numero}", ip=ip, codigo=codigo).status_code == 200


def test_pin_errado_de_fora_nao_tranca_a_conta_no_wifi(link):
    mesa = link.mesa
    mesa.jogador("Ana")
    codigo = mesa.codigo(mesa.mestre())
    certo = {"codigo": codigo, "nome": "Ana", "pin": "1234"}
    for _ in range(5):
        assert link.entrar("Ana", pin="0000").status_code == 401
    assert link.entrar("Ana").status_code == 429
    assert mesa.pedir("POST", "/api/acesso/jogador", json=certo).status_code == 200
    # Muitos lugares no mesmo nome: a conta fecha por fora, e continua aberta no Wi-Fi.
    for numero in range(25):
        assert link.entrar("Ana", pin="0000", ip=f"198.51.100.{numero}").status_code == 401
    assert link.entrar("Ana", ip="192.0.2.200").status_code == 429
    assert mesa.pedir("POST", "/api/acesso/jogador", json=certo).status_code == 200
    # O mestre destrava trocando o PIN.
    mestre = mesa.mestre()
    id_ = mesa.ok("GET", "/api/mestre/jogadores", mestre)[0]["id"]
    mesa.ok("PUT", f"/api/mestre/jogadores/{id_}/pin", mestre, json={"pin": "5678"})
    assert link.entrar("Ana", pin="5678", ip="192.0.2.201").status_code == 200


def test_nome_trancado_diz_o_prazo_e_quem_libera(link):
    link.mesa.jogador("Ana")
    for numero in range(30):
        assert link.entrar("Ana", pin="0000", ip=f"198.51.100.{numero}").status_code == 401
    trancado = link.entrar("Ana", ip="192.0.2.200")
    assert trancado.status_code == 429 and int(trancado.headers["retry-after"]) > 23 * 3600
    mensagem = trancado.json()["detail"]
    assert "24 h" in mensagem and "mestre" in mensagem and "minutos" not in mensagem
    # O erro comum, de poucos minutos, continua dizendo o que dizia.
    for _ in range(10):
        link.entrar("Bia", ip="192.0.2.210", codigo="ERRADO")
    assert "alguns minutos" in link.entrar("Bia", ip="192.0.2.210").json()["detail"]


def test_login_certo_repetido_por_fora_nao_acumula_acessos(link):
    mesa = link.mesa
    do_wifi = mesa.jogador("Ana")
    de_fora_ = [link.jogador("Ana", ip=f"203.0.113.{n}") for n in range(1, 6)]
    vivos = [link.pedir("GET", "/api/acesso", token=t).status_code for t in de_fora_]
    assert vivos == [401, 401, 200, 200, 200]
    assert mesa.pedir("GET", "/api/acesso", do_wifi).status_code == 200


@pytest.mark.parametrize("erro", ["codigo", "pin"])
def test_200_tentativas_em_paralelo_sao_contidas(link, erro):
    mesa = link.mesa
    for nome in ("Ana", "Bia", "Caio"):
        mesa.jogador(nome)
    codigo = "ERRADO" if erro == "codigo" else mesa.codigo(mesa.mestre())
    pedidos = [
        ({"codigo": codigo, "nome": ("Ana", "Bia", "Caio")[n % 3], "pin": "0000"}, f"10.9.0.{n}")
        for n in range(200)
    ]
    respostas = [r.status_code for r in link.muitos(pedidos)]
    assert set(respostas) == {401, 429}
    # O total de fora é 60 em 5 minutos.
    assert respostas.count(401) <= 60


def test_vagas_para_jogadores_novos_por_fora(link):
    mesa = link.mesa
    mesa.jogador("Do Wi-Fi")
    link.convidar(vagas=2)
    link.jogador("Um", ip="203.0.113.11")
    link.jogador("Dois", ip="203.0.113.12")
    cheio = link.entrar("Três", ip="203.0.113.13")
    assert cheio.status_code == 409 and "vagas pelo link" in cheio.json()["detail"]
    # Quem já existe continua entrando, e o Wi-Fi não usa as vagas do link.
    link.jogador("Um")
    link.jogador("Do Wi-Fi")
    mesa.jogador("Três")
    # Ligar de novo não zera a conta; remover um jogador libera a vaga.
    link.convidar(vagas=2)
    assert link.entrar("Quatro", ip="203.0.113.14").status_code == 409
    mestre = mesa.mestre()
    um = next(j for j in mesa.ok("GET", "/api/mestre/jogadores", mestre) if j["nome"] == "Um")
    mesa.ok("DELETE", f"/api/mestre/jogadores/{um['id']}", mestre)
    link.jogador("Quatro", ip="203.0.113.14")


def test_muitos_nomes_novos_em_paralelo_respeitam_as_vagas(link):
    codigo = link.mesa.codigo(link.mesa.mestre())
    pedidos = [
        ({"codigo": codigo, "nome": f"N{n}", "pin": "1234"}, f"10.8.0.{n}") for n in range(40)
    ]
    respostas = [r.status_code for r in link.muitos(pedidos)]
    assert respostas.count(200) == 6
    assert len(link.mesa.ok("GET", "/api/mestre/jogadores", link.mesa.mestre())) == 6


def test_registro_de_entradas_sem_pin_nem_convite(link):
    link.jogador("Ana", pin="7391")
    link.entrar("Ana", pin="8264")
    link.entrar("Ana", codigo="ERRADO")
    arquivo = link.data_dir / "externo" / "entradas.jsonl"
    linhas = [json.loads(linha) for linha in arquivo.read_text().splitlines()]
    assert [e["resultado"] for e in linhas] == ["novo", "recusado", "recusado"]
    assert [e.get("motivo") for e in linhas] == [None, "pin", "codigo"]
    for linha in linhas:
        assert set(linha) <= {"quando", "resultado", "ip", "nome", "jogadorId", "motivo"}
        valores = [str(v) for chave, v in linha.items() if chave not in ("quando", "jogadorId")]
        assert not {"7391", "8264", link.segredo} & set(valores)
    assert link.segredo not in arquivo.read_text()


# --- o que chega a quem está por fora ---------------------------------------------------


def test_ficha_montada_de_casa_vale_no_wifi(link):
    mesa = link.mesa
    token = link.jogador("Ana")
    rascunho = link.ok("POST", "/api/personagens", token, json={"escolhas": {"nome": "Meio"}})
    link.ok("DELETE", f"/api/personagens/{rascunho['personagem']['id']}", token)
    assert [p["id"] for p in link.ok("GET", "/api/personagens/prontos", token)] == ["pronto-teste"]
    salva = link.ok("POST", "/api/personagens", token, json={"prontoId": "pronto-teste"})
    id_ = salva["personagem"]["id"]
    escolhas = salva["personagem"]["escolhas"] | {"nome": "Brasa"}
    link.ok("POST", "/api/personagens/previa", token, json={"escolhas": escolhas})
    link.ok("PUT", f"/api/personagens/{id_}", token, json={"escolhas": escolhas})
    com_retrato = link.ok(
        "POST",
        f"/api/personagens/{id_}/retrato",
        token,
        files={"arquivo": ("eu.png", imagem(), "image/png")},
    )
    retrato = com_retrato["retratoImagemId"]
    assert link.pedir("GET", f"/api/imagens/{retrato}/arquivo", token).status_code == 200
    assert link.ok("POST", f"/api/personagens/{id_}/finalizar", token)["finalizado"]
    # Só a própria ficha.
    outro = link.jogador("Bia", ip="203.0.113.2")
    assert (
        link.pedir("PUT", f"/api/personagens/{id_}", outro, json={"escolhas": {}}).status_code
        == 403
    )
    assert link.pedir("GET", f"/api/imagens/{retrato}/arquivo", outro).status_code == 404

    no_wifi = mesa.jogador("Ana")
    fichas = mesa.ok("GET", "/api/personagens", no_wifi)
    assert [(f["id"], f["escolhas"]["nome"], f["retratoImagemId"]) for f in fichas] == [
        (id_, "Brasa", retrato)
    ]


def test_nada_da_aventura_chega_a_quem_esta_por_fora(link):
    mesa = link.mesa
    mestre = mesa.mestre()
    token = link.jogador("Ana")
    ficha = pronta(link, token)
    biblioteca = [
        mesa.enviar_imagem(mestre, tipo=tipo, titulo=f"BIBLIOTECA-{tipo}", id=f"{tipo}-teste")["id"]
        for tipo in ("cenario", "monstro", "npc")
    ]
    biblioteca.append(mesa.enviar_imagem(mestre, titulo="BIBLIOTECA-solta", tipo="mapa")["id"])
    biblioteca.append(
        mesa.enviar_imagem(mestre, titulo="BIBLIOTECA-retrato", tipo="personagem")["id"]
    )
    # O mestre testa a mesa antes da sessão: revela, mostra, luta e mexe na ficha.
    mesa.ok(
        "PUT",
        f"/api/imagens/{biblioteca[-1]}/associacao",
        mestre,
        json={"alvoTipo": "personagem", "alvoId": ficha["id"]},
    )
    with mesa.cliente.websocket_connect("/ws") as do_mestre, link.ws() as por_fora:
        autenticar(do_mestre, mestre)
        primeiro = autenticar(por_fora, token)
        agir(do_mestre, "sessao.sala", salaId="sala-teste")
        agir(do_mestre, "revelar.pista", pistaId="pista-segredo", revelada=True)
        agir(do_mestre, "revelar.npc", npcId="velho-teste", revelado=True)
        for id_ in biblioteca:
            agir(do_mestre, "revelar.imagem", imagemId=id_, revelada=True)
        agir(do_mestre, "sessao.celulares", alvo={"tipo": "npc", "id": "velho-teste"})
        agir(do_mestre, "sessao.telao", modo="imagem", imagemId=biblioteca[0], alvo=None)
        agir(
            do_mestre,
            "combate.iniciar",
            encontroId=None,
            monstros=[{"monstroId": "vulto-teste", "quantidade": 1, "oculto": False}],
            personagemIds=[ficha["id"]],
        )
        agir(do_mestre, "personagem.dano", personagemId=ficha["id"], valor=5)
        agir(
            do_mestre,
            "personagem.item",
            personagemId=ficha["id"],
            nome="AMULETO-SEGREDO",
            itemId=None,
            quantidade=1,
            equipado=None,
        )
        por_fora.send_json({"tipo": "sistema.ping", "dados": {}})
        recebidas = [primeiro]
        while (mensagem := por_fora.receive_json())["tipo"] != "sistema.pong":
            recebidas.append(mensagem)

    with link.ws() as outra:
        recebidas.append(autenticar(outra, token))
    recebidas += [
        link.ok("GET", "/api/regras", token),
        link.ok("GET", "/api/acesso", token),
        link.ok("GET", "/api/personagens/prontos", token),
    ]
    no_wifi = mesa.jogador("Ana")
    ids_publicos = [i["id"] for i in mesa.ok("GET", "/api/imagens/visiveis", no_wifi)]
    do_wifi = json.dumps(mesa.ok("GET", "/api/sessao", no_wifi), ensure_ascii=False)
    proibidos = [
        "SEGREDO",
        "Há marcas",
        "Velho Anselmo",
        "Barba branca",
        "Vulto",
        "Uma sombra",
        "Um salão frio",
        "Salão",
        "BIBLIOTECA",
        *biblioteca,
        *ids_publicos,
    ]
    # O cenário montado revela de fato: no Wi-Fi o jogador vê tudo isso.
    assert all(texto in do_wifi for texto in ("Há marcas", "Velho Anselmo", "Vulto", "BIBLIOTECA"))
    tudo = json.dumps(recebidas, ensure_ascii=False)
    assert [texto for texto in proibidos if texto in tudo] == []
    # As imagens da biblioteca também não abrem, nem pelo id.
    for id_ in {*biblioteca, *ids_publicos}:
        assert link.pedir("GET", f"/api/imagens/{id_}/arquivo", token).status_code == 404, id_
    # A ficha vai como no primeiro dia: sem o dano e o item do teste.
    final = next(
        m for m in reversed(recebidas) if isinstance(m, dict) and m.get("tipo") == "sessao.estado"
    )
    meu = final["dados"]["personagem"]
    assert meu["estado"]["pvAtual"] == meu["derivados"]["pvMaximo"]
    assert meu["retratoImagemId"] is None
    assert [set(p) >= {"nome", "classeId"} and p["pvAtual"] for p in final["dados"]["grupo"]] == [
        None
    ]
