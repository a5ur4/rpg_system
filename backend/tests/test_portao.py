"""O portão de verdade (nginx, com o arquivo que vai para o uso real) na frente do servidor.

Precisa do Docker e da imagem já baixada (`docker pull nginx:1.30.9-alpine`); sem isso, pula.
O contêiner sai sozinho: é filho do teste, apagado ao terminar e com prazo de validade.
"""

import http.client
import json
import os
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from pathlib import Path

import pytest
import uvicorn
import yaml
from test_externo import MARCA, ORIGEM, POR_FORA, Link
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

from app.main import criar_app
from mesa import SENHA, imagem

REPOSITORIO = Path(__file__).resolve().parents[2]
IMAGEM = "nginx:1.30.9-alpine"
TELAS = {"/", "/ajuda", "/entrar", "/jogador"}


def _tem_docker() -> bool:
    if not (REPOSITORIO / "portao").is_dir() or not shutil.which("docker"):
        return False
    return (
        subprocess.run(["docker", "image", "inspect", IMAGEM], capture_output=True).returncode == 0
    )


pytestmark = pytest.mark.skipif(not _tem_docker(), reason=f"sem Docker ou sem a imagem {IMAGEM}")


def porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def esperar(condicao, prazo: float = 20) -> None:
    fim = time.monotonic() + prazo
    ultima = None
    while time.monotonic() < fim:
        try:
            if condicao():
                return
        except OSError as erro:
            ultima = erro
        time.sleep(0.05)
    raise RuntimeError(f"Não subiu a tempo. Última falha: {ultima!r}")


def esperar_portao(condicao, porta: int, registro: Path) -> None:
    """Se não subir, a falha leva o estado e o registro do contêiner: é o que explica."""
    try:
        esperar(condicao)
    except RuntimeError as erro:
        estado = subprocess.run(
            ["docker", "inspect", "-f", "{{json .State}}", nome_do_conteiner(porta)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        raise RuntimeError(
            f"{erro}\nContêiner: {estado.stdout or estado.stderr}\n{registro.read_text()[-3000:]}"
        ) from erro


class SiteDeMentira(ThreadingHTTPServer):
    """Responde 200 a tudo: o que o portão deixar passar, aparece em `pedidos`."""

    def __init__(self) -> None:
        pedidos = self.pedidos = []

        class Resposta(BaseHTTPRequestHandler):
            def do_GET(self):
                pedidos.append((self.command, self.path, dict(self.headers)))
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Cache-Control", "s-maxage=31536000")
                self.send_header("Content-Length", "4")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(b"SITE")

            do_HEAD = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_GET

            def log_message(self, *args):
                pass

        super().__init__(("127.0.0.1", 0), Resposta)
        threading.Thread(target=self.serve_forever, daemon=True).start()


def nome_do_conteiner(porta: int) -> str:
    return f"cripta-teste-portao-{porta}"


def subir_portao(
    dados: Path, api: int, site: int, porta: int, registro, saude: int | None = None
) -> subprocess.Popen:
    comando = [
        *("docker", "run", "--rm", "--init", "--pull=never", "--network", "host"),
        *("--name", nome_do_conteiner(porta)),
        *("--user", f"{os.getuid()}:{os.getgid()}", "--read-only", "--tmpfs", "/tmp"),
        *("--cap-drop", "ALL"),
        *("-e", f"API=127.0.0.1:{api}", "-e", f"SITE=127.0.0.1:{site}"),
        *("-e", f"ESCUTA=127.0.0.1:{porta}"),
        *("-e", f"SAUDE=127.0.0.1:{saude or porta_livre()}"),
        *("-v", f"{REPOSITORIO / 'portao'}:/etc/portao:ro", "-v", f"{dados}:/etc/cripta:ro"),
        # O prazo é a garantia caso o teste morra sem limpar.
        *("--entrypoint", "timeout", IMAGEM, "120", "sh", "/etc/portao/iniciar.sh"),
    ]
    return subprocess.Popen(comando, stdout=registro, stderr=subprocess.STDOUT)


class Portao:
    def __init__(self, porta: int, link: Link, site: SiteDeMentira, registro: Path) -> None:
        self.porta, self.link, self.site, self.registro = porta, link, site, registro
        self._ips = count(1)

    def ip(self) -> str:
        """Um endereço novo: o limite de pedidos do portão é por pessoa."""
        n = next(self._ips)
        return f"198.18.{n // 250}.{n % 250 + 1}"

    def pedir(self, metodo="GET", caminho="/", corpo=None, ip=None, convite=True, **cabecalhos):
        """Como o Funnel entrega: caminho sem mexer, IP em X-Forwarded-For. Com `ip=""`,
        sem o cabeçalho."""
        todos = {"Origin": ORIGEM}
        if ip != "":
            todos["X-Forwarded-For"] = ip or self.ip()
        if convite:
            todos["Cookie"] = f"cripta_convite={self.link.segredo}"
        todos |= {k.replace("__", "_").replace("_", "-"): v for k, v in cabecalhos.items()}
        if isinstance(corpo, dict):
            corpo = json.dumps(corpo)
            todos["Content-Type"] = "application/json"
        conexao = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
        conexao.request(metodo, caminho, body=corpo, headers=todos)
        resposta = conexao.getresponse()
        resposta.corpo = resposta.read()
        conexao.close()
        return resposta

    def ws(self, ip=None):
        return connect(
            f"ws://127.0.0.1:{self.porta}/ws",
            origin=ORIGEM,
            additional_headers={
                "Cookie": f"cripta_convite={self.link.segredo}",
                "X-Forwarded-For": ip or self.ip(),
            },
        )


class _NaMesa:
    """O mínimo de `Mesa` que o `Link` usa, falando com o uvicorn de verdade."""

    def __init__(self, config, app) -> None:
        self.config, self.app = config, app


@pytest.fixture
def portao(configuracao, tmp_path):
    app = criar_app(configuracao)
    porta_api = porta_livre()
    servidor = uvicorn.Server(uvicorn.Config(app, port=porta_api, log_level="warning"))
    linha = threading.Thread(target=servidor.run, daemon=True)
    linha.start()
    site = SiteDeMentira()
    contêiner = None
    try:
        esperar(lambda: servidor.started)
        link = Link(_NaMesa(configuracao, app))
        porta, saude = porta_livre(), porta_livre()
        registro = tmp_path / "portao.log"
        with registro.open("w") as saida:
            dados = configuracao.data_dir / "externo"
            contêiner = subir_portao(dados, porta_api, site.server_port, porta, saida, saude)
        portao = Portao(porta, link, site, registro)
        portao.api, portao.saude = porta_api, saude

        def no_ar():
            assert contêiner.poll() is None, registro.read_text()
            return portao.pedir(caminho="/externo/convite.js").status == 200

        esperar_portao(no_ar, porta, registro)
        yield portao
    finally:
        if contêiner:
            contêiner.terminate()
            contêiner.wait(30)
        site.shutdown()
        site.server_close()
        servidor.should_exit = True
        linha.join(10)


def direto(portao: Portao, metodo: str, caminho: str, corpo=None, token=None) -> dict:
    """Pela porta do Wi-Fi, sem o portão."""
    cabecalhos = {"Content-Type": "application/json"}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    conexao = http.client.HTTPConnection("127.0.0.1", portao.api, timeout=20)
    conexao.request(metodo, caminho, body=json.dumps(corpo) if corpo else None, headers=cabecalhos)
    resposta = conexao.getresponse()
    dados = resposta.read()
    assert resposta.status < 300, (caminho, resposta.status, dados)
    return json.loads(dados) if dados else {}


def mestre_e_codigo(portao: Portao) -> tuple[str, str]:
    mestre = direto(portao, "POST", "/api/acesso/mestre", {"senha": SENHA})["token"]
    return mestre, direto(portao, "GET", "/api/mestre/sala-de-jogo", token=mestre)["codigo"]


def entrar(portao: Portao, nome: str, codigo: str, ip=None, pin="1234"):
    corpo = {"codigo": codigo, "nome": nome, "pin": pin}
    return portao.pedir("POST", "/api/acesso/jogador", corpo, ip=ip)


def bloqueado(resposta, metodo: str) -> bool:
    """O 404 do próprio portão (o do servidor é JSON)."""
    tipo = resposta.getheader("Content-Type") or ""
    if resposta.status != 404 or not tipo.startswith("text/plain"):
        return False
    return metodo == "HEAD" or resposta.corpo == b"Not found\n"


def telas_do_site() -> set[str]:
    app = REPOSITORIO / "frontend" / "src" / "app"
    achados = [*app.rglob("page.tsx"), *app.rglob("route.ts")]
    return {"/" + a.parent.relative_to(app).as_posix().removeprefix(".") for a in achados}


def test_toda_rota_do_app_e_do_site_fora_da_lista_e_404(portao):
    app = portao.link.mesa.app
    app.add_api_route("/api/nova-rota", lambda: {"segredo": 1}, methods=["GET", "POST"])
    caminhos = set(app.openapi()["paths"]) | {r.path for r in app.routes if hasattr(r, "path")}
    caminhos |= {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
    telas = telas_do_site()
    assert {"/mestre", "/telao"} | TELAS <= telas
    do_next = {
        "/_next/image",
        "/_next/data/x/mestre.json",
        "/_next/webpack-hmr",
        "/_next/hmr",
        "/_next/static/chunks/a.js",
        "/favicon.ico",
        "/robots.txt",
        "/sitemap.xml",
        "/mestre.rsc",
        "/pagina-nova",
        "/convite",
        "/externo/convite.js",
        "/externo/neutra.html",
        "/_conferir",
        # O material impresso: nenhuma página nem o desenho dos mapas.
        "/imprimir",
        "/imprimir/guia",
        "/imprimir/ficha",
        "/imprimir/mapa?versao=mestre",
        "/content/mapas/cripta-mestre.svg",
        "/mapas/cripta-mestre.svg",
    }
    # A lista do portão: telas e arquivos do site, o convite e a API do jogador.
    liberadas = {(m, c) for m, c in POR_FORA if (m, c) != ("GET", "/api/externo/conferir")}
    liberadas |= {(m, c) for m in ("GET", "HEAD") for c in TELAS}
    liberadas |= {(m, "/_next/static/chunks/a.js") for m in ("GET", "HEAD")}
    liberadas |= {("GET", "/convite"), ("GET", "/externo/convite.js"), ("GET", "/ws")}
    liberadas |= {
        (m, f"/api/personagens/{n}")
        for m in ("PUT", "DELETE")
        for n in ("grupo", "previa", "prontos")
    }
    mestre, _ = mestre_e_codigo(portao)
    errados = []
    for caminho in sorted(caminhos | telas | do_next):
        url = caminho
        for parametro in ("personagem_id", "imagem_id", "criatura_id", "jogador_id"):
            url = url.replace(f"{{{parametro}}}", "x")
        for metodo in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            resposta = portao.pedir(metodo, url, Authorization=f"Bearer {mestre}")
            if bloqueado(resposta, metodo) == ((metodo, caminho) in liberadas):
                errados.append((metodo, caminho, resposta.status))
    assert errados == []
    # Ao site só chegaram as telas e os arquivos liberados.
    assert {p for _, p, _ in portao.site.pedidos} == {
        "/entrar",
        "/jogador",
        "/ajuda",
        "/_next/static/chunks/a.js",
    }


@pytest.mark.parametrize(
    "caminho",
    [
        "//mestre",
        "/entrar/../mestre",
        "/jogador/%2e%2e/mestre",
        "/%6Destre",
        "/MESTRE",
        "/entrar/",
        "/mestre?volta=/entrar",
        "/_next/static/../../mestre",
        "/_next/static/%2e%2e/%2e%2e/mestre",
        "/_next/static/..%2f..%2fmestre",
        "/api/regras/../mestre/backup",
        "/api/personagens/..%2F..%2Fmestre%2Fbackup",
        "/api//mestre/backup",
        "/_next/image?url=%2Fmestre&w=640&q=75",
        "/ws/../docs",
    ],
)
def test_truques_no_caminho_sao_404(portao, caminho):
    mestre, _ = mestre_e_codigo(portao)
    resposta = portao.pedir(caminho=caminho, Authorization=f"Bearer {mestre}")
    assert bloqueado(resposta, "GET"), (caminho, resposta.status, resposta.corpo[:200])
    assert portao.site.pedidos == []


def test_sem_convite_so_a_pagina_neutra(portao):
    for caminho in ("/", "/entrar", "/jogador", "/ajuda", "/_next/static/chunks/a.js"):
        resposta = portao.pedir(caminho=caminho, convite=False)
        assert resposta.status == 401, caminho
        texto = resposta.corpo.decode()
        assert "Convite necessário" in texto
        assert not any(x in texto for x in ("Cripta", "Juramento", "<form", "<input", "RPG"))
        assert resposta.getheader("Referrer-Policy") == "no-referrer"
    api = portao.pedir(caminho="/api/regras", convite=False)
    assert (api.status, api.getheader("X-Cripta-Fora")) == (401, "sem-convite")
    pagina = portao.pedir(caminho="/convite", convite=False)
    assert pagina.status == 200 and b"Cripta" not in pagina.corpo
    assert portao.site.pedidos == []


def test_com_convite_as_telas_saem_sem_cache_e_o_site_nao_ve_segredos(portao):
    aceito = portao.pedir(
        "POST", "/api/externo/convite", {"convite": portao.link.segredo}, convite=False
    )
    assert aceito.status == 204
    assert "Secure" in aceito.getheader("Set-Cookie")
    raiz = portao.pedir(caminho="/")
    assert (raiz.status, raiz.getheader("Location")) == (302, "/entrar")
    tela = portao.pedir(
        caminho="/entrar?codigo=ABC",
        Authorization="Bearer token",
        X_Cripta_Portao="forjada",
        X_Cripta_Ip="1.1.1.1",
    )
    assert (tela.status, tela.corpo) == (200, b"SITE")
    assert tela.headers.get_all("Cache-Control") == ["no-store"]
    assert tela.getheader("X-Content-Type-Options") == "nosniff"
    assert tela.getheader("X-Frame-Options") == "DENY"
    assert "frame-ancestors 'none'" in tela.getheader("Content-Security-Policy")
    assert tela.getheader("Server") == "nginx"
    [(_, _, recebidos)] = portao.site.pedidos
    nomes = {n.lower() for n in recebidos}
    assert not nomes & {"cookie", "authorization", "x-cripta-portao", "x-cripta-ip"}
    assert MARCA not in str(recebidos)
    # O registro do portão não leva consulta, cookie nem marca. Ele chega pelo Docker com um
    # pequeno atraso: a linha do último pedido é esperada, e as anteriores vêm antes dela.
    esperar(lambda: '"GET /entrar" 200' in portao.registro.read_text())
    registro = portao.registro.read_text()
    assert not any(x in registro for x in ("codigo=", portao.link.segredo, MARCA))


def test_a_marca_e_o_ip_sao_os_do_portao(portao):
    mestre, codigo = mestre_e_codigo(portao)
    # Tentar tirar ou trocar a marca não muda nada: o mestre continua barrado.
    for cabecalhos in ({}, {"X_Cripta_Portao": ""}, {"X_Cripta_Portao": "0" * 64}):
        resposta = portao.pedir(
            caminho="/api/acesso", Authorization=f"Bearer {mestre}", **cabecalhos
        )
        assert resposta.status == 403
    # O IP que vale é o que o Funnel informa, não o que o navegador inventar.
    corpo = {"codigo": codigo, "nome": "Ana", "pin": "1234"}
    assert (
        portao.pedir(
            "POST", "/api/acesso/jogador", corpo, ip="203.0.113.77", X_Cripta_Ip="1.1.1.1"
        ).status
        == 200
    )
    registro = portao.link.data_dir / "externo" / "entradas.jsonl"
    assert json.loads(registro.read_text().splitlines()[-1])["ip"] == "203.0.113.77"


def test_sem_o_endereco_de_quem_pede_o_portao_recusa(portao):
    """O Funnel sempre informa o IP em X-Forwarded-For. Sem ele todos pareceriam a mesma
    pessoa, e os erros de uma trancariam as outras."""
    _, codigo = mestre_e_codigo(portao)
    errado = {"codigo": "ERRADO", "nome": "Zé", "pin": "1234"}
    for _ in range(12):
        assert portao.pedir("POST", "/api/acesso/jogador", errado, ip="").status == 403
    certo = {"codigo": codigo, "nome": "Ana", "pin": "1234"}
    for ip in ("", " ", "desconhecido", "203.0.113.5, lixo", "unknown-cafe"):
        for metodo, caminho in [
            ("GET", "/entrar"),
            ("GET", "/_next/static/chunks/a.js"),
            ("GET", "/externo/convite.js"),
            ("GET", "/convite"),
            ("POST", "/api/externo/convite"),
            ("POST", "/api/acesso/jogador"),
            ("GET", "/api/regras"),
            ("GET", "/ws"),
        ]:
            corpo = certo if metodo == "POST" else None
            resposta = portao.pedir(metodo, caminho, corpo, ip=ip)
            assert resposta.status == 403, (ip, metodo, caminho, resposta.status)
    assert portao.site.pedidos == []
    # Ninguém ficou trancado, e nenhum jogador nasceu daqueles pedidos.
    assert not (portao.link.data_dir / "externo" / "entradas.jsonl").exists()
    assert entrar(portao, "Ana", codigo, ip="203.0.113.5").status == 200
    # Vale o último da lista, inclusive IPv6.
    assert portao.pedir(caminho="/entrar", ip="lixo, 2001:db8::7").status == 200


def perguntar_a_saude(porta: int, saude: int) -> subprocess.CompletedProcess:
    """O healthcheck do compose, rodado dentro do contêiner do teste."""
    compose = yaml.safe_load((REPOSITORIO / "compose.yaml").read_text())
    tipo, comando = compose["services"]["portao"]["healthcheck"]["test"]
    assert tipo == "CMD-SHELL" and ":8081/api" in comando and ":8081/site" in comando
    dentro = ["docker", "exec", nome_do_conteiner(porta), "sh", "-c"]
    return subprocess.run(
        [*dentro, comando.replace(":8081/", f":{saude}/")],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_o_healthcheck_do_compose_passa(portao):
    resultado = perguntar_a_saude(portao.porta, portao.saude)
    assert resultado.returncode == 0, resultado.stderr


def test_sem_o_servidor_o_portao_nao_se_diz_saudavel_e_pede_para_tentar_de_novo(tmp_path):
    dados = tmp_path / "externo"
    dados.mkdir()
    (dados / "marca").write_text(MARCA + "\n")
    site = SiteDeMentira()
    porta, saude, sem_ninguem = porta_livre(), porta_livre(), porta_livre()
    registro = tmp_path / "portao.log"
    with registro.open("w") as saida:
        contêiner = subir_portao(dados, sem_ninguem, site.server_port, porta, saida, saude)

    def pedir(caminho: str):
        conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=20)
        conexao.request("GET", caminho, headers={"X-Forwarded-For": "203.0.113.1"})
        resposta = conexao.getresponse()
        resposta.corpo = resposta.read().decode()
        conexao.close()
        return resposta

    try:
        esperar_portao(lambda: pedir("/externo/convite.js").status == 200, porta, registro)
        assert perguntar_a_saude(porta, saude).returncode != 0
        for caminho in ("/", "/entrar", "/_next/static/x.js"):
            tela = pedir(caminho)
            assert tela.status == 503, (caminho, tela.status)
            assert "Tente de novo em instantes" in tela.corpo
        api = pedir("/api/regras")
        assert api.status == 503 and "em instantes" in json.loads(api.corpo)["detail"]
    finally:
        contêiner.terminate()
        contêiner.wait(30)
        site.shutdown()
        site.server_close()


def test_outra_origem_nao_le_por_fora(portao):
    _, codigo = mestre_e_codigo(portao)
    token = json.loads(entrar(portao, "Ana", codigo).corpo)["token"]
    autorizacao = {"Authorization": f"Bearer {token}"}
    for origem in ("http://localhost:3000", "http://192.168.0.5:3000", "null"):
        resposta = portao.pedir(caminho="/api/regras", Origin=origem, **autorizacao)
        assert resposta.status == 403, origem
        assert resposta.getheader("Access-Control-Allow-Origin") is None
        # Uma recusa do pedido, não o aviso de que a mesa começou.
        assert resposta.getheader("X-Cripta-Fora") is None
        assert json.loads(resposta.corpo) == {"detail": "Pedido recusado."}
    # O navegador não manda `Origin` num GET da própria página.
    conexao = http.client.HTTPConnection("127.0.0.1", portao.porta, timeout=20)
    cabecalhos = autorizacao | {
        "X-Forwarded-For": portao.ip(),
        "Cookie": f"cripta_convite={portao.link.segredo}",
    }
    conexao.request("GET", "/api/regras", headers=cabecalhos)
    assert conexao.getresponse().status == 200
    conexao.close()


def test_cinco_pessoas_atras_do_portao(portao):
    _, codigo = mestre_e_codigo(portao)
    ips = [f"203.0.113.{n}" for n in range(1, 6)]
    for _ in range(10):
        assert entrar(portao, "Zé", "ERRADO", ip=ips[0]).status == 401
    assert entrar(portao, "Zé", codigo, ip=ips[0]).status == 429
    for numero, ip in enumerate(ips[1:]):
        assert entrar(portao, f"P{numero}", codigo, ip=ip).status == 200


def test_200_em_paralelo_pelo_portao(portao):
    _, codigo = mestre_e_codigo(portao)
    respostas = []

    def tentar(n):
        certo = codigo if n % 2 else "ERRADO"
        respostas.append(entrar(portao, f"N{n % 3}", certo, ip=f"10.7.0.{n}", pin="0000").status)

    linhas = [threading.Thread(target=tentar, args=(n,)) for n in range(200)]
    for linha in linhas:
        linha.start()
    for linha in linhas:
        linha.join(60)
    assert len(respostas) == 200
    # Cada nome novo entra uma vez (201/200) e o PIN certo dele é "0000": o resto é contido.
    assert respostas.count(401) <= 60
    assert set(respostas) <= {200, 401, 409, 429}


def test_tamanho_e_ritmo_por_pessoa(portao):
    grande = portao.pedir("POST", "/api/personagens/previa", "x" * 300_000)
    assert grande.status == 413
    retrato = portao.pedir("POST", "/api/personagens/x/retrato", "x" * 2_000_000)
    assert retrato.status == 401, portao.registro.read_text()[-3000:]
    enorme = portao.pedir("POST", "/api/personagens/x/retrato", "x" * 17_000_000)
    assert enorme.status == 413
    seguidos = [portao.pedir(caminho="/entrar", ip="203.0.113.9").status for _ in range(300)]
    assert seguidos[:100] == [200] * 100
    assert 429 in seguidos
    assert portao.pedir(caminho="/entrar", ip="203.0.113.10").status == 200


def test_websocket_e_o_comeco_do_jogo(portao):
    mestre, codigo = mestre_e_codigo(portao)
    token = json.loads(entrar(portao, "Ana", codigo).corpo)["token"]

    def ate(ws, tipo):
        while (mensagem := json.loads(ws.recv(10)))["tipo"] != tipo:
            pass
        return mensagem

    def autenticar(ws, quem):
        ws.send(json.dumps({"tipo": "sistema.autenticar", "dados": {"token": quem}}))

    with portao.ws() as de_mestre:
        autenticar(de_mestre, mestre)
        ate(de_mestre, "sistema.erro")
        with pytest.raises(ConnectionClosed) as fim:
            de_mestre.recv(10)
        assert fim.value.rcvd.code == 4401

    with portao.ws() as por_fora, connect(f"ws://127.0.0.1:{portao.api}/ws") as no_wifi:
        autenticar(por_fora, token)
        assert ate(por_fora, "sessao.estado")["dados"]["situacao"] == "preparacao"
        autenticar(no_wifi, mestre)
        ate(no_wifi, "sessao.estado")
        no_wifi.send(json.dumps({"tipo": "sessao.iniciar", "dados": {}, "ref": "i"}))
        ate(no_wifi, "acao.confirmada")
        with pytest.raises(ConnectionClosed) as fim:
            while True:
                por_fora.recv(10)
        assert fim.value.rcvd.code == 4403

    tela = portao.pedir(caminho="/jogador")
    assert tela.status == 403 and "A mesa começou: use o Wi-Fi" in tela.corpo.decode()
    api = portao.pedir(caminho="/api/regras", Authorization=f"Bearer {token}")
    assert (api.status, api.getheader("X-Cripta-Fora")) == (403, "mesa-comecou")
    assert direto(portao, "GET", "/api/sessao", token=token)["situacao"] == "em-andamento"


def test_retrato_e_ficha_pelo_portao(portao):
    _, codigo = mestre_e_codigo(portao)
    token = json.loads(entrar(portao, "Ana", codigo).corpo)["token"]
    autorizacao = {"Authorization": f"Bearer {token}"}
    criada = portao.pedir("POST", "/api/personagens", {"prontoId": "pronto-teste"}, **autorizacao)
    assert criada.status == 201
    id_ = json.loads(criada.corpo)["personagem"]["id"]
    # Do tamanho de uma foto de celular: bem maior que o limite das outras rotas. O que vem
    # depois do fim do PNG é ignorado.
    foto = imagem() + bytes(3_000_000)
    corpo = (
        b'--x\r\nContent-Disposition: form-data; name="arquivo"; filename="eu.png"\r\n'
        b"Content-Type: image/png\r\n\r\n" + foto + b"\r\n--x--\r\n"
    )
    enviado = portao.pedir(
        "POST",
        f"/api/personagens/{id_}/retrato",
        corpo,
        Content_Type="multipart/form-data; boundary=x",
        **autorizacao,
    )
    assert enviado.status == 200, enviado.corpo
    retrato = json.loads(enviado.corpo)["retratoImagemId"]
    arquivo = portao.pedir(
        caminho=f"/api/imagens/{retrato}/arquivo?versao=miniatura", **autorizacao
    )
    assert (arquivo.status, arquivo.getheader("Content-Type")) == (200, "image/webp")
    assert portao.pedir("POST", f"/api/personagens/{id_}/finalizar", **autorizacao).status == 200


def test_sem_a_marca_o_portao_nao_sobe(tmp_path):
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    with (tmp_path / "log").open("w") as saida:
        contêiner = subir_portao(vazio, 1, 2, porta_livre(), saida)
        assert contêiner.wait(60) != 0
    assert "marca do portão" in (tmp_path / "log").read_text()
