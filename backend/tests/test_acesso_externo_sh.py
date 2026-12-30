"""`scripts/acesso-externo.sh` com `tailscale`, `sudo`, `docker` e `curl` falsos, sobre um
repositório de mentira cujo `data/` é o de um servidor de teste. Nada no computador muda.
"""

import json
import os
import shutil
import subprocess
import textwrap
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Config
from app.main import criar_app
from fichas import FICHAS
from mesa import SENHA, Mesa, migrar

REPOSITORIO = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    not (REPOSITORIO / "scripts").is_dir(), reason="o contêiner de testes não tem scripts/"
)

NOME = "computador.exemplo.ts.net"
ORIGEM = f"https://{NOME}:8443"
ALVO = "http://127.0.0.1:8480"
# O que o usuário já publica na própria rede: não pode mudar.
DA_443 = {
    "TCP": {"443": {"HTTPS": True}},
    "Web": {f"{NOME}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:9120"}}}},
}
STATUS = {
    "BackendState": "Running",
    "CertDomains": [NOME],
    "Self": {
        "DNSName": NOME + ".",
        "CapMap": {
            "funnel": None,
            "https://tailscale.com/cap/funnel-ports?ports=443,8443,10000": None,
        },
    },
}

FALSOS = {
    "tailscale": """
        args = sys.argv[1:]
        estado = base / "serve.json"
        if (base / "tailscale-fora").exists():
            sys.exit(1)
        config = json.loads(estado.read_text())
        if args == ["status", "--json"]:
            print((base / "status.json").read_text())
        elif args == ["serve", "status", "--json"]:
            print(json.dumps(config))
        elif args[0] == "funnel":
            chave = "NOME:8443"
            alvo = args[-1]
            if args[1:-1] == ["--bg", "--https=8443"] and alvo.startswith("http://127.0.0.1:"):
                config["TCP"]["8443"] = {"HTTPS": True}
                config["Web"][chave] = {"Handlers": {"/": {"Proxy": alvo}}}
                config.setdefault("AllowFunnel", {})[chave] = True
            elif args[1:] == ["--https=8443", "off"]:
                del config["TCP"]["8443"], config["Web"][chave], config["AllowFunnel"][chave]
            else:
                sys.exit("comando que o script não pode usar: " + " ".join(args))
            if (base / "mexer-na-443").exists():
                config["Web"]["NOME:443"]["Handlers"]["/"]["Proxy"] = "http://127.0.0.1:1"
            estado.write_text(json.dumps(config))
        else:
            sys.exit("comando que o script não pode usar: " + " ".join(args))
    """,
    "sudo": """
        os.execvp(sys.argv[1], sys.argv[1:])
    """,
    "docker": """
        args = sys.argv[1:]
        no_ar = base / "portao-no-ar"
        if "up" in args:
            no_ar.touch()
        elif "rm" in args:
            no_ar.unlink(missing_ok=True)
        elif "ps" in args and no_ar.exists():
            print("abc123")
    """,
    "curl": """
        args = sys.argv[1:]
        url = args[-1]
        if (base / "app-fora").exists() and ":8000/" in url:
            sys.exit(7)
        if "dns-query" in url:
            print(json.dumps({"Answer": [{"type": 1, "data": "203.0.113.200"}]}))
        elif "-w" in args:
            status = 401
            if url.endswith("/api/externo/conferir"):
                sys.stdin.read()
                status = 404 if (base / "app-antigo").exists() else 401
            elif url.endswith("/api/externo/convite"):
                sys.stdin.read()
                status = 204
            print(status, end="")
    """,
    "ss": "pass",
    "systemd-inhibit": """
        time.sleep(float(sys.argv[-1]))
    """,
}


class Script:
    def __init__(self, raiz: Path, base: Path, mesa: Mesa) -> None:
        self.raiz, self.base, self.mesa = raiz, base, mesa

    def rodar(
        self, *args: str, respostas: str = "s\nn\n", porta: str | None = None
    ) -> subprocess.CompletedProcess:
        ambiente = os.environ | {
            "PATH": f"{self.base / 'bin'}:{os.environ['PATH']}",
            "CRIPTA_TENTATIVAS": "1",
            "CRIPTA_ESPERA": "0",
        }
        ambiente.pop("PORTA_PORTAO", None)
        if porta:
            ambiente["PORTA_PORTAO"] = porta
        return subprocess.run(
            ["bash", str(self.raiz / "scripts" / "acesso-externo.sh"), *args],
            input=respostas,
            capture_output=True,
            text=True,
            env=ambiente,
            timeout=60,
        )

    def comandos(self, programa: str | None = None) -> list[str]:
        try:
            linhas = (self.base / "comandos.log").read_text().splitlines()
        except OSError:
            return []
        return [c for c in linhas if programa is None or c.split()[0] == programa]

    def serve(self) -> dict:
        return json.loads((self.base / "serve.json").read_text())

    def alvo_publicado(self) -> str | None:
        web = self.serve()["Web"].get(f"{NOME}:8443")
        return web and web["Handlers"]["/"]["Proxy"]

    def aceita(self, saida: str) -> int:
        """Abre o link que o script mostrou, como o portão faria, contra o servidor."""
        link = next(p for p in saida.split() if p.startswith(f"{ORIGEM}/convite#"))
        codigo, segredo = link.split("#")[1].split(".")
        assert codigo == self.mesa.codigo(self.mesa.mestre())
        marca = (self.raiz / "data" / "externo" / "marca").read_text().strip()
        cabecalhos = {"x-cripta-portao": marca, "x-cripta-ip": "203.0.113.5", "origin": ORIGEM}
        resposta = self.mesa.pedir(
            "POST", "/api/externo/convite", json={"convite": segredo}, headers=cabecalhos
        )
        return resposta.status_code


@pytest.fixture
def script(tmp_path, conteudo):
    raiz, base = tmp_path / "repo", tmp_path / "falso"
    shutil.copytree(REPOSITORIO / "scripts", raiz / "scripts")
    (raiz / "data").mkdir()
    url = f"sqlite+aiosqlite:///{raiz / 'data' / 'cripta.db'}"
    migrar(url)
    (base / "bin").mkdir(parents=True)
    (base / "serve.json").write_text(json.dumps(DA_443))
    (base / "status.json").write_text(json.dumps(STATUS))
    for nome, corpo in FALSOS.items():
        arquivo = base / "bin" / nome
        arquivo.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys, time\n"
            "from pathlib import Path\n"
            f"base = Path({str(base)!r})\n"
            "with (base / 'comandos.log').open('a') as registro:\n"
            f"    registro.write(' '.join([{nome!r}, *sys.argv[1:]]) + '\\n')\n"
            + textwrap.dedent(corpo).replace("NOME", NOME).replace("ALVO", ALVO)
        )
        arquivo.chmod(0o755)
    config = Config(
        _env_file=None,
        database_url=url,
        data_dir=raiz / "data",
        content_dir=conteudo,
        senha_mestre=SENHA,
        endereco_lan="192.168.0.50",
    )
    with TestClient(criar_app(config)) as cliente:
        yield Script(raiz, base, Mesa(cliente, config))


def test_ligar_estado_e_desligar(script):
    feito = script.rodar("ligar")
    assert feito.returncode == 0, feito.stderr
    assert f"sudo tailscale funnel --bg --https=8443 {ALVO}" in feito.stderr
    assert "A porta 443 continua como estava" in feito.stderr
    assert "suspenso" in feito.stderr
    assert script.comandos("sudo") == [f"sudo tailscale funnel --bg --https=8443 {ALVO}"]
    assert "docker compose --profile externo up -d --no-deps --force-recreate --wait portao" in (
        script.comandos("docker")
    )
    # O endereço é testado pela internet (DNS público), não por dentro do Tailscale.
    assert any("--resolve" in c and "203.0.113.200" in c for c in script.comandos("curl"))
    assert script.serve()["TCP"]["443"] == DA_443["TCP"]["443"]
    assert script.aceita(feito.stdout) == 204
    # O teste do portão se apresenta como o Funnel: sem X-Forwarded-For ele recusaria.
    ao_portao = [c for c in script.comandos("curl") if ALVO in c]
    assert ao_portao and all("X-Forwarded-For: 127.0.0.1" in c for c in ao_portao)
    # A marca não aparece em linha de comando nenhuma.
    marca = (script.raiz / "data" / "externo" / "marca").read_text().strip()
    assert marca not in "\n".join(script.comandos())
    assert (script.raiz / "data" / "externo" / "marca").stat().st_mode & 0o077 == 0

    codigo = script.mesa.codigo(script.mesa.mestre())
    cabecalhos = {
        "x-cripta-portao": marca,
        "x-cripta-ip": "203.0.113.5",
        "origin": ORIGEM,
        "cookie": "cripta_convite=" + feito.stdout.split("#")[1].split()[0].split(".")[1],
    }
    jogador = {"codigo": codigo, "nome": "Ana", "pin": "4321"}
    script.mesa.ok("POST", "/api/acesso/jogador", json=jogador, headers=cabecalhos)
    estado = script.rodar("estado")
    assert "Convite: valendo até" in estado.stdout
    assert "FALTA TERMINAR (1):\n  Ana: ainda sem ficha, entrou pelo link" in estado.stdout
    assert "publicado na porta 8443" in estado.stdout and "Portão: no ar" in estado.stdout
    assert "4321" not in estado.stdout
    # Um nome de herói com sequência de terminal sai sem os caracteres de controle.
    token = script.mesa.ok("POST", "/api/acesso/jogador", json=jogador, headers=cabecalhos)
    escolhas = {"escolhas": {"nome": "Zum\u001b[2Jbi"}}
    com_token = cabecalhos | {"authorization": f"Bearer {token['token']}"}
    script.mesa.ok("POST", "/api/personagens", headers=com_token, json=escolhas)
    saida = script.rodar("estado").stdout
    assert "em rascunho" in saida and "[2Jbi" in saida and "\x1b" not in saida

    desligado = script.rodar("desligar", respostas="s\n")
    assert desligado.returncode == 0, desligado.stderr
    assert script.comandos("sudo")[-1] == "sudo tailscale funnel --https=8443 off"
    assert "8443" not in script.serve()["TCP"]
    assert script.serve()["Web"] == DA_443["Web"]
    assert not (script.base / "portao-no-ar").exists()
    assert script.aceita(feito.stdout) == 401
    assert "desligado por este script" in script.rodar("estado").stdout
    assert not any("reset" in c for c in script.comandos())


def test_com_so_a_rede_local_o_link_nao_recria_o_site_nem_a_api(script, monkeypatch):
    """O script chama o compose direto, sem o arquivo de SO_REDE_LOCAL: se recriasse o site ou
    a API, eles voltariam a todas as interfaces."""
    monkeypatch.setenv("SO_REDE_LOCAL", "sim")
    monkeypatch.setenv("ENDERECO_LAN", "192.0.2.10")
    for comando, respostas in (("ligar", "s\nn\n"), ("estado", ""), ("desligar", "s\n")):
        feito = script.rodar(comando, respostas=respostas)
        assert feito.returncode == 0, feito.stderr

    mudam = [c for c in script.comandos("docker") if " ps " not in c]
    assert mudam == [
        "docker compose --profile externo up -d --no-deps --force-recreate --wait portao",
        "docker compose --profile externo rm -sf portao",
    ]


def test_estado_e_painel_mostram_quem_terminou_e_quem_falta(script):
    assert script.rodar("ligar").returncode == 0
    mesa = script.mesa
    mestre = mesa.mestre()
    assert "Ninguém na mesa ainda" in script.rodar("estado").stdout
    ana = mesa.jogador("Ana")
    salva = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": FICHAS["barbaro"]})
    mesa.ok("POST", f"/api/personagens/{salva['personagem']['id']}/finalizar", ana)
    mesa.jogador("bia")
    mesa.jogador("Beto")
    ids = {j["nome"]: j["id"] for j in mesa.ok("GET", "/api/mestre/jogadores", mestre)}
    mesa.ok("DELETE", f"/api/mestre/jogadores/{ids['Beto']}", mestre)

    saida = script.rodar("estado").stdout
    heroi = FICHAS["barbaro"]["nome"]
    assert (
        "FALTA TERMINAR (1):\n  bia: ainda sem ficha, não entrou pelo link\n"
        f"Ficha pronta (1):\n  Ana: ({heroi}), não entrou pelo link\n"
    ) in saida
    assert "Beto" not in saida
    painel = mesa.ok("GET", "/api/mestre/externo", mestre)["jogadores"]
    assert [(j["nome"], j["ficha"]) for j in painel] == [("Ana", "pronta"), ("bia", "sem-ficha")]


def test_ligar_de_novo_troca_o_convite(script):
    antigo = script.rodar("ligar").stdout
    novo = script.rodar("ligar", "--dias", "2", "--vagas", "3", respostas="n\n")
    assert novo.returncode == 0, novo.stderr
    # Já publicado: não precisa de sudo outra vez.
    assert len(script.comandos("sudo")) == 1
    assert script.aceita(antigo) == 401
    assert script.aceita(novo.stdout) == 204
    convite = json.loads((script.raiz / "data" / "externo" / "convite.json").read_text())
    assert convite["vagas"] == 3


def test_sem_confirmacao_nada_e_publicado(script):
    for respostas in ("n\n", "\n", ""):
        feito = script.rodar("ligar", respostas=respostas)
        assert feito.returncode != 0 and "Nada foi publicado" in feito.stderr
        assert "convite#" not in feito.stdout
    assert script.comandos("sudo") == []
    assert not (script.base / "portao-no-ar").exists()
    convite = json.loads((script.raiz / "data" / "externo" / "convite.json").read_text())
    assert convite["encerrado"] == "desligado"


@pytest.mark.parametrize(
    ("preparar", "mensagem"),
    [
        ("porta-ocupada", "8443 do Tailscale já serve outra coisa"),
        ("app-fora", "O app não responde"),
        ("app-antigo", "de antes do link externo"),
        ("sessao", "A sessão já começou"),
        ("sem-funnel", "não libera o Funnel"),
    ],
)
def test_ligar_para_antes_de_mexer_em_algo(script, preparar, mensagem):
    if preparar == "porta-ocupada":
        config = script.serve()
        config["TCP"]["8443"] = {"HTTPS": True}
        config["Web"][f"{NOME}:8443"] = {"Handlers": {"/": {"Proxy": "http://127.0.0.1:5000"}}}
        (script.base / "serve.json").write_text(json.dumps(config))
    elif preparar == "sessao":
        mestre = script.mesa.mestre()
        with script.mesa.cliente.websocket_connect("/ws") as socket:
            socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": mestre}})
            socket.send_json({"tipo": "sessao.iniciar", "dados": {}, "ref": "i"})
            while socket.receive_json()["tipo"] != "acao.confirmada":
                pass
            while socket.receive_json()["tipo"] != "acao.confirmada":
                pass
    elif preparar == "sem-funnel":
        status = STATUS | {"Self": STATUS["Self"] | {"CapMap": {}}}
        (script.base / "status.json").write_text(json.dumps(status))
    else:
        (script.base / preparar).touch()
    antes = script.serve()
    feito = script.rodar("ligar")
    assert feito.returncode != 0 and mensagem in feito.stderr, feito.stderr
    assert script.comandos("sudo") == [] and script.serve() == antes
    assert not (script.raiz / "data" / "externo" / "convite.json").exists()
    assert not any(" up " in c for c in script.comandos("docker"))


def test_desligar_com_o_app_fora_do_ar_e_sem_confirmar(script):
    link = script.rodar("ligar").stdout
    (script.base / "app-fora").touch()
    adiado = script.rodar("desligar", respostas="n\n")
    assert adiado.returncode != 0
    assert "Ainda NÃO está tudo desligado" in adiado.stderr
    # O convite já morreu; o portão fica para a porta publicada não ficar vaga.
    assert script.aceita(link) == 401
    assert (script.base / "portao-no-ar").exists()
    assert "sudo tailscale funnel --https=8443 off" in adiado.stderr
    assert script.rodar("desligar", respostas="s\n").returncode == 0
    assert "8443" not in script.serve()["TCP"]
    assert not (script.base / "portao-no-ar").exists()


@pytest.mark.parametrize("na_hora", [None, "8480", "9999"])
def test_a_porta_usada_ao_ligar_e_lembrada(script, na_hora):
    """`desligar` e `estado` acham o portão sem a variável, ou com outra."""
    feito = script.rodar("ligar", porta="8481")
    assert feito.returncode == 0, feito.stderr
    assert script.alvo_publicado() == "http://127.0.0.1:8481"
    assert (script.raiz / "data" / "externo" / "porta").read_text() == "8481\n"
    assert "Internet: publicado na porta 8443" in script.rodar("estado", porta=na_hora).stdout

    desligado = script.rodar("desligar", respostas="s\n", porta=na_hora)
    assert desligado.returncode == 0, desligado.stderr
    assert "Desligado:" in desligado.stderr
    assert script.alvo_publicado() is None
    assert not (script.base / "portao-no-ar").exists()
    assert not (script.raiz / "data" / "externo" / "porta").exists()
    assert script.serve()["Web"] == DA_443["Web"]


def test_ligar_de_novo_mantem_a_porta_e_nao_troca_com_ela_publicada(script):
    assert script.rodar("ligar", porta="8481").returncode == 0
    de_novo = script.rodar("ligar", respostas="n\n")
    assert de_novo.returncode == 0, de_novo.stderr
    assert script.alvo_publicado() == "http://127.0.0.1:8481"
    antes = script.serve()
    outra = script.rodar("ligar", porta="8482")
    assert outra.returncode != 0 and "ainda aponta para o portão na porta 8481" in outra.stderr
    assert script.serve() == antes
    assert script.aceita(de_novo.stdout) == 204


@pytest.mark.parametrize(
    ("situacao", "mensagem"),
    [
        ("sem-anotacao", "NA INTERNET, para: http://127.0.0.1:8481"),
        ("tailscale-fora", "não sei se a porta 8443 saiu da internet"),
        ("recusado", "a porta 8443 continua ligada ao portão"),
    ],
)
def test_desligar_nao_diz_que_esta_tudo_certo_com_a_8443_publicada(script, situacao, mensagem):
    link = script.rodar("ligar", porta="8481").stdout
    if situacao == "sem-anotacao":
        # Como depois de voltar uma cópia de data/, que não leva `externo/`.
        (script.raiz / "data" / "externo" / "porta").unlink()
    elif situacao == "tailscale-fora":
        (script.base / "tailscale-fora").touch()
    desligado = script.rodar("desligar", respostas="n\n" if situacao == "recusado" else "s\n")
    assert desligado.returncode != 0
    assert mensagem in desligado.stderr
    assert "Desligado:" not in desligado.stderr
    assert script.aceita(link) == 401
    assert script.alvo_publicado() == "http://127.0.0.1:8481"


def test_o_que_o_usuario_publica_so_na_rede_dele_na_8443_nao_e_tocado(script):
    config = script.serve()
    config["TCP"]["8443"] = {"HTTPS": True}
    config["Web"][f"{NOME}:8443"] = {"Handlers": {"/": {"Proxy": "http://127.0.0.1:5000"}}}
    (script.base / "serve.json").write_text(json.dumps(config))
    desligado = script.rodar("desligar")
    assert desligado.returncode == 0, desligado.stderr
    assert "não mexo nela" in desligado.stderr
    assert script.serve() == config and script.comandos("sudo") == []


def test_mudanca_na_443_e_avisada(script):
    (script.base / "mexer-na-443").touch()
    feito = script.rodar("ligar")
    assert "ATENÇÃO: a configuração da porta 443 mudou" in feito.stderr


def test_suspensao_impedida_so_enquanto_ligado(script):
    feito = script.rodar("ligar", "--dias", "1", respostas="s\ns\n")
    assert feito.returncode == 0, feito.stderr
    pid = int((script.raiz / "data" / "externo" / "inibidor.pid").read_text())
    assert script.comandos("systemd-inhibit")[0].endswith("sleep 86400")
    assert Path(f"/proc/{pid}").exists()
    script.rodar("desligar", respostas="s\n")
    for _ in range(100):
        try:
            estado = Path(f"/proc/{pid}/stat").read_text().split()[2]
        except OSError:
            break
        if estado == "Z":
            break
        time.sleep(0.05)
    else:
        raise AssertionError("o inibidor continua rodando")


def test_simulacao_nao_executa_nada(script):
    for comando in ("ligar", "desligar", "estado"):
        feito = script.rodar(comando, "--simular")
        assert feito.returncode == 0, feito.stderr
        if comando != "estado":
            assert "sudo tailscale funnel" in feito.stderr
    assert script.comandos() == []
    assert not (script.raiz / "data" / "externo").exists()
    assert script.serve() == DA_443


@pytest.mark.parametrize("argumentos", [(), ("outro",), ("ligar", "--dias", "31"), ("ligar", "-x")])
def test_uso_errado_nao_faz_nada(script, argumentos):
    assert script.rodar(*argumentos).returncode != 0
    assert script.comandos() == []
