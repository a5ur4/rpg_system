"""`SO_REDE_LOCAL`: o site e a API publicados só no IP da rede local e em 127.0.0.1.

`scripts/docker.sh` e `scripts/jogar.sh` numa cópia dos scripts, com programas falsos; e o
`docker compose config` de verdade, que junta os arquivos sem criar nada.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import test_jogar_sh
from test_jogar_sh import REPOSITORIO

pytestmark = pytest.mark.skipif(
    not (REPOSITORIO / "scripts").is_dir(), reason="o contêiner de testes não tem scripts/"
)

jogo = test_jogar_sh.jogo

# Endereço de documentação (RFC 5737).
IP = "192.0.2.10"
ARQUIVOS = "-f compose.yaml -f compose.rede-local.yaml"
LIGADA = {"SO_REDE_LOCAL": "sim", "ENDERECO_LAN": IP}


@pytest.fixture
def raiz(tmp_path) -> Path:
    """Um repositório de mentira: o `docker` só anota e o `ip` não acha rede nenhuma."""
    pasta = tmp_path / "repo"
    shutil.copytree(REPOSITORIO / "scripts", pasta / "scripts")
    falsos = tmp_path / "bin"
    falsos.mkdir()
    (falsos / "docker").write_text(
        f'#!/bin/sh\necho "$@" >> "{tmp_path / "docker.log"}"\n'
        f'echo "$CRIPTA_IP_REDE" > "{tmp_path / "ip.log"}"\n'
    )
    (falsos / "ip").write_text("#!/bin/sh\n")
    for falso in falsos.iterdir():
        falso.chmod(0o755)
    return pasta


def _ambiente(**variaveis: str) -> dict[str, str]:
    # Vazio não serve para o compose: ele recusa `COMPOSE_FILE=`.
    limpo = {k: v for k, v in os.environ.items() if k != "COMPOSE_FILE"}
    return limpo | {"SO_REDE_LOCAL": "", "ENDERECO_LAN": ""} | variaveis


def docker_sh(raiz: Path, *argumentos: str, **variaveis: str) -> tuple[int, str, list[str]]:
    caminho = f"{raiz.parent / 'bin'}:{os.environ['PATH']}"
    feito = subprocess.run(
        [str(raiz / "scripts" / "docker.sh"), *argumentos],
        env=_ambiente(PATH=caminho, **variaveis),
        capture_output=True,
        text=True,
        timeout=60,
    )
    registro = raiz.parent / "docker.log"
    chamadas = registro.read_text().splitlines() if registro.exists() else []
    return feito.returncode, feito.stderr, chamadas


@pytest.mark.parametrize(
    ("no_env", "variaveis"),
    [
        ("", LIGADA),
        (f"SO_REDE_LOCAL=sim\nENDERECO_LAN={IP}\n", {}),
        (f"SO_REDE_LOCAL=nao\nENDERECO_LAN={IP}\n", {"SO_REDE_LOCAL": "sim"}),
        # Escrito de outro jeito, continua valendo: ignorar deixaria tudo aberto.
        ('export SO_REDE_LOCAL = "Sim"  # só no Wi-Fi\r\n', {"ENDERECO_LAN": IP}),
    ],
)
def test_ligada_no_ambiente_ou_no_env(raiz, no_env, variaveis):
    (raiz / ".env").write_text(no_env)
    codigo, erros, chamadas = docker_sh(raiz, "up", "-d", **variaveis)

    assert codigo == 0, erros
    assert chamadas == [f"compose {ARQUIVOS} up -d"]
    assert (raiz.parent / "ip.log").read_text() == f"{IP}\n"
    assert f"portas publicadas em {IP} e em 127.0.0.1" in erros


@pytest.mark.parametrize(
    ("no_env", "variaveis"),
    [
        ("", {}),
        ("SO_REDE_LOCAL=\n", {}),
        ("SO_REDE_LOCAL=nao\n", {}),
        ("# SO_REDE_LOCAL=sim\n", {}),
        ("SO_REDE_LOCAL= # sim, para ligar\n", {}),
        ("SO_REDE_LOCAL=sim\n", {"SO_REDE_LOCAL": "nao"}),
        ("SO_REDE_LOCAL=sim\n", {"SO_REDE_LOCAL": "não"}),
    ],
)
def test_desligada_o_compose_e_chamado_como_antes(raiz, no_env, variaveis):
    (raiz / ".env").write_text(no_env)
    codigo, erros, chamadas = docker_sh(raiz, "up", "-d", **variaveis)

    assert codigo == 0, erros
    assert chamadas == ["compose up -d"]
    assert "Só na rede local" not in erros


@pytest.mark.parametrize("valor", ["talvez", "true", "1", "simm"])
@pytest.mark.parametrize("onde", ["ambiente", "env"])
def test_valor_nao_reconhecido_para_antes_de_tudo(raiz, valor, onde):
    variaveis = {"ENDERECO_LAN": IP}
    if onde == "ambiente":
        variaveis["SO_REDE_LOCAL"] = valor
    else:
        (raiz / ".env").write_text(f"SO_REDE_LOCAL={valor}\n")
    codigo, erros, chamadas = docker_sh(raiz, "up", "-d", "--build", **variaveis)

    assert codigo != 0 and f"SO_REDE_LOCAL='{valor}' não vale" in erros
    assert chamadas == [] and not (raiz / "backups").exists()


@pytest.mark.parametrize("comando", ["up", "create", "run", "start", "restart", "config"])
def test_sem_ip_nada_sobe(raiz, comando):
    codigo, erros, chamadas = docker_sh(raiz, comando, SO_REDE_LOCAL="sim")

    assert codigo != 0 and "não achei o endereço" in erros
    assert chamadas == []


@pytest.mark.parametrize(
    "endereco", ["notebook.local", "0.0.0.0", "127.0.0.1", "192.0.2.999", "::", "192.0.2.0/24"]
)
def test_endereco_que_nao_e_ip_da_rede_nao_sobe(raiz, endereco):
    codigo, erros, chamadas = docker_sh(raiz, "up", SO_REDE_LOCAL="sim", ENDERECO_LAN=endereco)

    assert codigo != 0 and f"ENDERECO_LAN é '{endereco}'" in erros
    assert chamadas == []


@pytest.mark.parametrize(
    "comando",
    ["down", "ps -q", "logs -f", "stop", "build", "exec -T backend python -m app.x zerar"],
)
@pytest.mark.parametrize("valor", ["sim", "talvez"])
def test_o_que_nao_publica_porta_funciona_sem_rede(raiz, comando, valor):
    """`jogar.sh parar` não pode depender do Wi-Fi nem de o `.env` estar certo."""
    codigo, erros, chamadas = docker_sh(raiz, *comando.split(), SO_REDE_LOCAL=valor)

    assert codigo == 0, erros
    prefixo = "compose --profile externo " if comando == "down" else "compose "
    assert chamadas == [prefixo + comando]


@pytest.mark.parametrize(
    ("argumentos", "esperado"),
    [
        (
            "-f compose.yaml -f compose.dev.yaml up --build",
            "-f compose.yaml -f compose.dev.yaml -f compose.rede-local.yaml up --build",
        ),
        (
            "--file=compose.yaml up",
            "--file=compose.yaml -f compose.rede-local.yaml up",
        ),
        ("--profile postgres up", f"--profile postgres {ARQUIVOS} up"),
        ("-p outro up", f"-p outro {ARQUIVOS} up"),
    ],
)
def test_as_opcoes_antes_do_comando_sao_respeitadas(raiz, argumentos, esperado):
    codigo, erros, chamadas = docker_sh(raiz, *argumentos.split(), **LIGADA)

    assert codigo == 0, erros
    assert chamadas == [f"compose {esperado}"]


def test_os_arquivos_que_o_compose_leria_sozinho_continuam(raiz):
    (raiz / "compose.override.yaml").write_text("services: {}\n")
    docker_sh(raiz, "up", **LIGADA)
    _, _, chamadas = docker_sh(raiz, "up", COMPOSE_FILE="compose.yaml:meu.yaml", **LIGADA)

    assert chamadas == [
        "compose -f compose.yaml -f compose.override.yaml -f compose.rede-local.yaml up",
        "compose -f compose.yaml -f meu.yaml -f compose.rede-local.yaml up",
    ]


# --- o que o compose de verdade entende --------------------------------------------------


def _tem_compose() -> bool:
    try:
        return not subprocess.run(["docker", "compose", "version"], capture_output=True).returncode
    except OSError:
        return False


def _portas(raiz: Path, **variaveis: str) -> dict[str, set[tuple[str | None, str, int]]]:
    """(IP, porta nesta máquina, porta no contêiner) de cada serviço que publica alguma."""
    ambiente = _ambiente(ENDERECO_LAN=IP, PORTA_API="", PORTA_WEB="", PORTA_PORTAO="")
    feito = subprocess.run(
        [str(raiz / "scripts" / "docker.sh"), "--profile", "externo", "--profile", "postgres"]
        + ["config", "--format", "json"],
        env=ambiente | variaveis,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert feito.returncode == 0, feito.stderr
    servicos = json.loads(feito.stdout)["services"]
    return {
        nome: {(p.get("host_ip"), p["published"], p["target"]) for p in servico["ports"]}
        for nome, servico in servicos.items()
        if servico.get("ports")
    }


@pytest.mark.skipif(not _tem_compose(), reason="sem o Docker Compose")
@pytest.mark.parametrize(("api", "web"), [("8000", "3000"), ("8101", "3101")])
def test_o_compose_publica_so_onde_deve(tmp_path, api, web):
    shutil.copytree(REPOSITORIO / "scripts", tmp_path / "scripts")
    for arquivo in ("compose.yaml", "compose.rede-local.yaml"):
        shutil.copy(REPOSITORIO / arquivo, tmp_path)
    portas = {} if api == "8000" else {"PORTA_API": api, "PORTA_WEB": web}
    portao = {("127.0.0.1", "8480", 8080)}

    # Sem a opção, como sempre foi: sem IP, ou seja, em todas as interfaces (IPv4 e IPv6).
    assert _portas(tmp_path, **portas) == {
        "backend": {(None, api, 8000)},
        "frontend": {(None, web, 3000)},
        "portao": portao,
    }
    assert _portas(tmp_path, SO_REDE_LOCAL="sim", **portas) == {
        "backend": {("127.0.0.1", api, 8000), (IP, api, 8000)},
        "frontend": {("127.0.0.1", web, 3000), (IP, web, 3000)},
        "portao": portao,
    }


# --- jogar.sh ----------------------------------------------------------------------------


@pytest.mark.parametrize("args", [[], ["--atualizar"]])
@pytest.mark.parametrize("onde", ["ambiente", "env"])
def test_jogar_sobe_so_na_rede_local(jogo, args, onde):
    if onde == "env":
        (jogo.raiz / ".env").write_text(f"SO_REDE_LOCAL=sim\nENDERECO_LAN={IP}\n")
        feito = jogo.rodar(*args)
    else:
        feito = jogo.rodar(*args, **LIGADA)

    assert feito.returncode == 0, feito.stderr
    assert jogo.comandos(f"docker compose {ARQUIVOS} up -d --no-build --wait")
    assert not jogo.comandos("docker compose up")
    assert bool(jogo.comandos("docker compose build")) == bool(args)
    assert "Só na rede local" in feito.stderr and "NÃO vale" not in feito.stderr


@pytest.mark.parametrize("args", [[], ["--atualizar"], ["--sem-docker"]])
@pytest.mark.parametrize(
    "variaveis",
    [{"SO_REDE_LOCAL": "talvez", "ENDERECO_LAN": IP}, {"SO_REDE_LOCAL": "sim,"}],
)
def test_jogar_com_a_opcao_errada_nao_faz_nada(jogo, args, variaveis):
    feito = jogo.rodar(*args, **variaveis)

    assert feito.returncode != 0 and "não vale" in feito.stderr
    assert not jogo.copias() and not jogo.comandos("systemd-inhibit")
    assert not jogo.comandos("docker compose") and not jogo.comandos("uv")


@pytest.mark.parametrize("args", [[], ["--atualizar"]])
def test_jogar_com_nome_no_lugar_do_ip_para_antes_de_mexer_no_link(jogo, args):
    externo = jogo.raiz / "data" / "externo"
    externo.mkdir()
    (externo / "porta").write_text("8480\n")
    feito = jogo.rodar(*args, SO_REDE_LOCAL="sim", ENDERECO_LAN="notebook.local")

    assert feito.returncode != 0 and "ENDERECO_LAN é 'notebook.local'" in feito.stderr
    assert "link externo" not in feito.stderr and not jogo.copias()
    assert not jogo.comandos("docker compose")


@pytest.mark.parametrize("endereco", [IP, "notebook.local"])
def test_sem_docker_avisa_que_a_opcao_nao_vale(jogo, endereco):
    feito = jogo.rodar("--sem-docker", SO_REDE_LOCAL="sim", ENDERECO_LAN=endereco)

    assert feito.returncode == 0, feito.stderr
    assert "!!  SO_REDE_LOCAL NÃO vale sem Docker" in feito.stderr
    assert "TODAS as redes" in feito.stderr


def test_sem_docker_e_sem_a_opcao_nao_ha_aviso(jogo):
    feito = jogo.rodar("--sem-docker", SO_REDE_LOCAL="nao")

    assert feito.returncode == 0, feito.stderr
    assert "SO_REDE_LOCAL" not in feito.stderr


@pytest.mark.parametrize("comando", ["parar", "restaurar"])
def test_parar_e_restaurar_desligam_mesmo_com_a_opcao_errada(jogo, comando):
    jogo.marcar("no-ar", "app-fora")
    args = [comando]
    if comando == "restaurar":
        args.append(test_jogar_sh._copia(jogo).name)
    feito = jogo.rodar(*args, respostas="s\n", SO_REDE_LOCAL="talvez")

    assert feito.returncode == 0, feito.stderr
    assert jogo.comandos("docker compose --profile externo down")
    assert not (jogo.base / "no-ar").exists()
