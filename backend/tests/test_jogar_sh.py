"""`scripts/jogar.sh` com `docker`, `curl`, `ss`, `ip`, `uv`, `pnpm` e `systemd-inhibit`
falsos, numa cópia dos scripts; e o `app.mesa_no_terminal` contra um servidor de verdade.
"""

import os
import shutil
import socket
import subprocess
import textwrap
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import uvicorn

from app import mesa_no_terminal
from app.main import criar_app
from mesa import SENHA, migrar

REPOSITORIO = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    not (REPOSITORIO / "scripts").is_dir(), reason="o contêiner de testes não tem scripts/"
)

FALSOS = {
    "docker": """
        import os

        def imagens():  # Os nomes que o compose.yaml da cópia daria, neste ambiente.
            etiqueta = os.environ.get("CRIPTA_ETIQUETA", "")
            linhas = (base.parent / "repo" / "compose.yaml").read_text().split()
            nomes = [p for p in linhas if p.startswith("cripta-") and "-dev" not in p]
            return [n.replace("${CRIPTA_ETIQUETA:-}", etiqueta) for n in nomes]

        def versao(nome):  # O arquivo diz a versão guardada com esse nome.
            return base / "imagens" / nome

        if args[:1] == ["info"]:
            sys.exit(1 if tem("docker-parado") else 0)
        if args[:2] == ["image", "inspect"]:
            sys.exit(1 if tem("sem-imagens") else 0)
        if args[:2] == ["image", "rm"]:
            versao(args[2]).unlink()
        elif args[:1] == ["tag"]:
            versao(args[2]).write_text(versao(args[1]).read_text())
        elif "config" in args:
            print(*imagens(), sep="\\n")
        elif "build" in args:
            if tem("build-falha"):
                sys.exit(1)
            primeira, segunda = imagens()
            versao(primeira).write_text("nova")
            if tem("build-falha-na-segunda"):
                sys.exit(1)
            if tem("ctrl-c-no-build"):
                ctrl_c()
            versao(segunda).write_text("nova")
        elif "up" in args:
            (base / "no-ar").touch()
        elif "down" in args:
            (base / "no-ar").unlink(missing_ok=True)
        elif "ps" in args and tem("no-ar"):
            print("abc123")
        elif "exec" in args:
            if tem("imagem-antiga"):
                sys.exit("No module named app.mesa_no_terminal")
            print("DADOS DE ENTRADA" if args[-1] == "mostrar" else "Sessão zerada")
    """,
    "curl": "sys.exit(7 if tem('app-fora') else 0)",
    "ss": "print('LISTEN') if tem('porta-ocupada') else None",
    "ip": """
        if not tem("sem-rede"):
            print("2: wlan0    inet 192.168.0.50/24 brd 192.168.0.255 scope global wlan0")
    """,
    "uv": """
        if "uvicorn" in args:
            def sair(*_):
                time.sleep(5)  # Um servidor de verdade leva um instante para fechar.
                (base / "servidor-saiu").touch()
                sys.exit(0)

            signal.signal(signal.SIGTERM, sair)
            time.sleep(30)
        if args[-1:] == ["mostrar"]:
            print("DADOS DE ENTRADA")
    """,
    "node": "pass",
    "systemctl": "sys.exit(0 if tem('ufw-ativo') else 3)",
    "pnpm": """
        if "start" in args:
            time.sleep(30)
    """,
    "systemd-inhibit": """
        if tem("inibidor-recusado"):
            sys.exit(1)
        if tem("tampa-recusada") and any("lid" in a for a in args):
            sys.exit(1)
        time.sleep(30)
    """,
}


class Jogo:
    def __init__(self, raiz: Path, base: Path) -> None:
        self.raiz, self.base = raiz, base

    def marcar(self, *nomes: str) -> None:
        for nome in nomes:
            (self.base / nome).touch()

    def rodar(
        self, *args: str, respostas: str = "", sozinho: bool = False, **mais: str
    ) -> subprocess.CompletedProcess:
        ambiente = os.environ | {
            "PATH": f"{self.base / 'bin'}:{os.environ['PATH']}",
            "ENDERECO_LAN": "",
            "SO_REDE_LOCAL": "",
            "CRIPTA_VOLTAS": "1",
            "CRIPTA_INTERVALO": "0",
            "CRIPTA_TENTATIVAS": "2",
            "CRIPTA_ESPERA": "0",
            "CRIPTA_PROVA_INIBIDOR": "0.3",
            "CRIPTA_ENERGIA": str(self.base / "energia"),
        }
        return subprocess.run(
            ["bash", str(self.raiz / "scripts" / "jogar.sh"), *args],
            input=respostas,
            capture_output=True,
            text=True,
            env=ambiente | mais,
            timeout=60,
            # Grupo próprio: o Ctrl+C de um falso não alcança o pytest.
            start_new_session=sozinho,
        )

    def versoes(self) -> dict[str, str]:
        """A versão guardada com cada nome de imagem."""
        return {a.name: a.read_text() for a in (self.base / "imagens").iterdir()}

    def comandos(self, *comeco: str) -> list[str]:
        try:
            linhas = (self.base / "comandos.log").read_text().splitlines()
        except OSError:
            return []
        return [c for c in linhas if not comeco or c.startswith(comeco)]

    def copias(self) -> list[Path]:
        return sorted((self.raiz / "backups").glob("data-*"))

    def na_tomada(self, ligado: bool) -> None:
        fonte = self.base / "energia" / "AC"
        fonte.mkdir(parents=True, exist_ok=True)
        (fonte / "type").write_text("Mains\n")
        (fonte / "online").write_text("1\n" if ligado else "0\n")


@pytest.fixture
def jogo(tmp_path):
    raiz, base = tmp_path / "repo", tmp_path / "falso"
    shutil.copytree(REPOSITORIO / "scripts", raiz / "scripts")
    shutil.copy(REPOSITORIO / "compose.yaml", raiz)
    for pasta in ("data", "backend", "frontend"):
        (raiz / pasta).mkdir()
    shutil.copytree(REPOSITORIO / "backend" / "alembic", raiz / "backend" / "alembic")
    (raiz / "data" / "guardado.txt").write_text("fichas")
    migrar(f"sqlite+aiosqlite:///{raiz / 'data' / 'cripta.db'}")
    (base / "bin").mkdir(parents=True)
    (base / "energia").mkdir()
    (base / "imagens").mkdir()
    for nome in ("cripta-backend", "cripta-frontend"):
        (base / "imagens" / nome).write_text("anterior")
    for nome, corpo in FALSOS.items():
        _falso(base, nome, corpo)
    return Jogo(raiz, base)


def _falso(base: Path, nome: str, corpo: str) -> None:
    """Um programa de mentira no PATH do teste, que anota cada vez que é chamado."""
    arquivo = base / "bin" / nome
    arquivo.write_text(
        "#!/usr/bin/env python3\n"
        "import os, signal, sys, time\n"
        "from pathlib import Path\n"
        f"base = Path({str(base)!r})\n"
        "args = sys.argv[1:]\n"
        "tem = lambda nome: (base / nome).exists()\n"
        "def ctrl_c(sinal=signal.SIGINT):  # Como no terminal: o grupo inteiro recebe.\n"
        "    if signal.getsignal(sinal) is not signal.SIG_IGN:\n"
        "        signal.signal(sinal, signal.SIG_DFL)\n"
        "    os.killpg(0, sinal)\n"
        "with (base / 'comandos.log').open('a') as registro:\n"
        f"    registro.write(' '.join([{nome!r}, *args]) + '\\n')\n" + textwrap.dedent(corpo)
    )
    arquivo.chmod(0o755)


def _compose(jogo) -> list[str]:
    return [c for c in jogo.comandos("docker compose") if " ps " not in c and " config " not in c]


UP = "docker compose up -d --no-build --wait"
MOSTRAR = "docker compose exec -T backend python -m app.mesa_no_terminal mostrar"


def test_com_o_app_construido_sobe_sem_construir_e_copia_antes(jogo):
    jogo.na_tomada(True)
    feito = jogo.rodar()

    assert feito.returncode == 0, feito.stderr
    assert _compose(jogo) == [UP, MOSTRAR]
    assert "--atualizar" in feito.stderr
    assert "DADOS DE ENTRADA" in feito.stdout and "Deixe esta janela ABERTA" in feito.stdout
    (copia,) = jogo.copias()
    assert (copia / "guardado.txt").read_text() == "fichas"
    (inibidor,) = jogo.comandos("systemd-inhibit")
    assert "--what=idle:sleep:handle-lid-switch" in inibidor and "sudo" not in feito.stderr
    assert "BATERIA" not in feito.stderr and "!!" not in feito.stderr
    assert not (jogo.raiz / "data" / "jogar.pid").exists()


@pytest.mark.parametrize("args, marcas", [([], ["sem-imagens"]), (["--atualizar"], [])])
def test_constroi_na_primeira_vez_ou_quando_pedem(jogo, args, marcas):
    jogo.marcar(*marcas)
    feito = jogo.rodar(*args)

    assert feito.returncode == 0, feito.stderr
    assert _compose(jogo) == ["docker compose build", UP, MOSTRAR]
    assert len(jogo.copias()) == 1


def test_atualizar_sem_internet_usa_o_que_ja_foi_construido_e_avisa(jogo):
    jogo.marcar("build-falha")
    feito = jogo.rodar("--atualizar")

    assert feito.returncode == 0, feito.stderr
    assert "Não deu para atualizar" in feito.stderr
    assert jogo.comandos("docker compose up")


def test_atualizar_troca_as_duas_imagens_de_uma_vez(jogo):
    feito = jogo.rodar("--atualizar")

    assert feito.returncode == 0, feito.stderr
    assert jogo.versoes() == {"cripta-backend": "nova", "cripta-frontend": "nova"}


def test_atualizar_com_so_uma_imagem_construida_fica_com_as_duas_anteriores(jogo):
    jogo.marcar("build-falha-na-segunda")
    feito = jogo.rodar("--atualizar")

    assert feito.returncode == 0, feito.stderr
    assert "versão anterior" in feito.stderr and jogo.comandos("docker compose up")
    versoes = jogo.versoes()
    assert (versoes["cripta-backend"], versoes["cripta-frontend"]) == ("anterior", "anterior")


def test_ctrl_c_no_meio_da_atualizacao_deixa_as_duas_anteriores(jogo):
    jogo.marcar("ctrl-c-no-build")
    feito = jogo.rodar("--atualizar", sozinho=True)

    assert feito.returncode != 0 and not jogo.comandos("docker compose up")
    versoes = jogo.versoes()
    assert (versoes["cripta-backend"], versoes["cripta-frontend"]) == ("anterior", "anterior")


def test_sem_construir_e_sem_imagens_para_com_erro(jogo):
    jogo.marcar("build-falha", "sem-imagens")
    feito = jogo.rodar()

    assert feito.returncode != 0 and "é preciso internet" in feito.stderr
    assert not jogo.comandos("docker compose up")


@pytest.mark.parametrize("args", [[], ["--atualizar"], ["--sem-docker"]])
def test_se_a_copia_falhar_nada_e_construido_nem_sobe(jogo, args):
    (jogo.raiz / "backups").write_text("um arquivo no lugar da pasta")
    feito = jogo.rodar(*args)

    assert feito.returncode != 0 and "nada foi mudado" in feito.stderr
    assert not _compose(jogo) and not jogo.comandos("uv")


def test_com_um_app_antigo_a_janela_fica_e_segura_a_suspensao(jogo):
    jogo.marcar("imagem-antiga")
    feito = jogo.rodar()

    assert feito.returncode == 0, feito.stderr
    assert "scripts/jogar.sh --atualizar" in feito.stderr
    assert "data/senha-mestre.txt" in feito.stderr and "http://192.168.0.50:3000" in feito.stderr
    assert "Suspensão do computador impedida" in feito.stderr
    assert "Deixe esta janela ABERTA" in feito.stdout
    assert jogo.comandos("systemd-inhibit")


def test_sem_docker_avisa_que_ctrl_c_desliga_o_jogo(jogo):
    feito = jogo.rodar("--sem-docker")

    assert "Ctrl+C DESLIGA o jogo" in feito.stdout
    assert "scripts/jogar.sh --sem-docker" in feito.stdout
    assert "O jogo continua no ar" not in feito.stdout


def test_docker_parado_indica_a_reserva(jogo):
    jogo.marcar("docker-parado")
    feito = jogo.rodar()

    assert feito.returncode != 0 and "--sem-docker" in feito.stderr
    assert not jogo.copias()


def test_sem_rede_nao_sobe(jogo):
    jogo.marcar("sem-rede")
    feito = jogo.rodar()

    assert feito.returncode != 0 and "Wi-Fi" in feito.stderr
    assert not jogo.comandos("docker compose")


@pytest.mark.parametrize(
    "recusas, aviso",
    [(["tampa-recusada"], "FECHAR A TAMPA"), (["inibidor-recusado"], "NÃO consegui impedir")],
)
def test_se_nao_der_para_impedir_a_suspensao_avisa_em_destaque(jogo, recusas, aviso):
    jogo.marcar(*recusas)
    feito = jogo.rodar()

    assert feito.returncode == 0, feito.stderr
    assert aviso in feito.stderr and "!!!!" in feito.stderr


def test_na_bateria_avisa_uma_vez_ao_subir_e_de_novo_so_se_mudar(jogo):
    jogo.na_tomada(False)
    feito = jogo.rodar(CRIPTA_VOLTAS="3")

    assert feito.returncode == 0, feito.stderr
    assert feito.stderr.count("NA BATERIA") == 2  # ao subir e na primeira volta


def test_link_das_fichas_ligado_oferece_desligar(jogo):
    externo = jogo.raiz / "data" / "externo"
    externo.mkdir()
    (externo / "porta").write_text("8480\n")
    falso = jogo.raiz / "scripts" / "acesso-externo.sh"
    falso.write_text(f'#!/bin/sh\necho "$@" >> {jogo.base / "externo.log"}\n')

    feito = jogo.rodar(respostas="\n")

    assert feito.returncode == 0, feito.stderr
    assert "link externo das fichas ainda está ligado" in feito.stderr
    assert (jogo.base / "externo.log").read_text() == "desligar\n"

    (jogo.base / "externo.log").unlink()
    recusado = jogo.rodar(respostas="n\n")
    assert recusado.returncode == 0 and not (jogo.base / "externo.log").exists()


def test_sem_docker_copia_antes_de_migrar_e_sobe_em_producao(jogo):
    feito = jogo.rodar("--sem-docker")

    assert feito.returncode == 0, feito.stderr
    assert "DADOS DE ENTRADA" in feito.stdout
    assert len(jogo.copias()) == 1
    assert feito.stderr.index("Copiando os dados") < feito.stderr.index("Preparando o servidor")
    comandos = jogo.comandos("uv", "pnpm")
    assert comandos.index("uv run --no-sync alembic upgrade head") < next(
        i for i, c in enumerate(comandos) if "uvicorn" in c
    )
    assert "pnpm build" in comandos
    assert any(c.startswith("pnpm exec next start --hostname 0.0.0.0") for c in comandos)
    assert not any("--reload" in c or c.startswith("pnpm dev") for c in comandos)


def test_sem_docker_com_a_porta_ocupada_nao_toca_nos_dados(jogo):
    jogo.marcar("porta-ocupada")
    feito = jogo.rodar("--sem-docker")

    assert feito.returncode != 0 and "em uso" in feito.stderr
    assert not jogo.copias() and not jogo.comandos("uv")


def test_so_sem_docker_avisa_que_o_firewall_pode_barrar_os_celulares(jogo):
    jogo.marcar("ufw-ativo")
    com_docker = jogo.rodar()
    sem_docker = jogo.rodar("parar"), jogo.rodar("--sem-docker")

    assert "ufw" not in com_docker.stderr
    assert "sudo ufw allow from 192.168.0.0/24 to any port 3000,8000" in sem_docker[1].stderr
    assert not jogo.comandos("sudo")


def test_zerar_pede_confirmacao_e_copia_antes(jogo):
    jogo.marcar("no-ar")

    recusado = jogo.rodar("zerar", respostas="\n")
    assert recusado.returncode != 0 and not jogo.copias()
    assert not [c for c in jogo.comandos("docker") if " exec " in c]

    feito = jogo.rodar("zerar", respostas="s\n")
    assert feito.returncode == 0, feito.stderr
    assert jogo.copias()
    assert jogo.comandos("docker compose exec")[-1].endswith("app.mesa_no_terminal zerar")


def _copia(jogo, nome="data-20260101-100000-000000") -> Path:
    copia = jogo.raiz / "backups" / nome
    copia.mkdir(parents=True)
    (copia / "cripta.db").write_bytes(b"banco da copia")
    (copia / "guardado.txt").write_text("fichas de antes")
    return copia


def _nada_mudou(jogo) -> bool:
    return (
        (jogo.raiz / "data" / "guardado.txt").read_text() == "fichas"
        and not list(jogo.raiz.glob("data-*"))
        and not [c for c in jogo.comandos("docker") if " down" in c]
    )


def test_restaurar_sem_nome_lista_as_copias(jogo):
    jogo.marcar("app-fora")
    _copia(jogo)
    _copia(jogo, "data-20260203-184500-000000")
    (jogo.raiz / "backups" / "data-20260301-100000-000000.parcial").mkdir()
    feito = jogo.rodar("restaurar")

    assert feito.returncode == 0, feito.stderr
    nova, antiga = feito.stdout.splitlines()[1:3]
    assert "data-20260203-184500-000000" in nova and "03/02/2026 às 18:45" in nova
    assert "data-20260101-100000-000000" in antiga
    assert "parcial" not in feito.stdout and _nada_mudou(jogo)


@pytest.mark.parametrize(
    "nome",
    ["data-AAAAMMDD-HHMMSS-000000", "data-2026", "../data", "data-20260301-100000-000000"],
)
def test_restaurar_com_o_nome_errado_nao_mexe_em_nada(jogo, nome):
    jogo.marcar("no-ar", "app-fora")
    _copia(jogo)
    (jogo.raiz / "backups" / "data-20260301-100000-000000").mkdir()  # Sem banco dentro.
    feito = jogo.rodar("restaurar", nome, respostas="s\n")

    assert feito.returncode != 0 and "Nada foi mudado" in feito.stderr
    assert "data-20260101-100000-000000" in feito.stderr
    assert _nada_mudou(jogo)


@pytest.mark.parametrize("motivo", ["recusou", "link ligado"])
def test_restaurar_pede_confirmacao_e_o_link_desligado(jogo, motivo):
    jogo.marcar("no-ar", "app-fora")
    copia = _copia(jogo)
    if motivo == "link ligado":
        (jogo.raiz / "data" / "externo").mkdir()
        (jogo.raiz / "data" / "externo" / "porta").write_text("8480\n")
    feito = jogo.rodar("restaurar", copia.name, respostas="s\n" if motivo != "recusou" else "\n")

    assert feito.returncode != 0 and _nada_mudou(jogo)


def test_restaurar_com_o_jogo_que_nao_desliga_nao_mexe_nos_dados(jogo):
    copia = _copia(jogo)
    feito = jogo.rodar("restaurar", copia.name, respostas="s\n")

    assert feito.returncode != 0 and "ainda está no ar" in feito.stderr
    assert (jogo.raiz / "data" / "guardado.txt").read_text() == "fichas"


@pytest.mark.parametrize("prefixo", ["", "backups/"])
def test_restaurar_desliga_volta_a_copia_e_guarda_os_dados_de_agora(jogo, prefixo):
    jogo.marcar("no-ar", "app-fora")
    copia = _copia(jogo)
    feito = jogo.rodar("restaurar", prefixo + copia.name, respostas="s\n")

    assert feito.returncode == 0, feito.stderr
    assert jogo.comandos("docker compose --profile externo down")
    dados = jogo.raiz / "data"
    assert (dados / "guardado.txt").read_text() == "fichas de antes"
    assert (dados / "cripta.db").read_bytes() == b"banco da copia"
    assert (dados / ".gitkeep").exists()
    (guardada,) = jogo.raiz.glob("data-guardada-*")
    assert (guardada / "guardado.txt").read_text() == "fichas"
    assert (copia / "guardado.txt").exists(), "a cópia continua lá"
    assert not (jogo.raiz / "data-restaurando").exists()


@pytest.mark.parametrize("sinal", ["SIGINT", "SIGTERM", "SIGHUP"])
def test_restaurar_interrompido_entre_os_dois_mv_nao_fica_sem_data(jogo, sinal):
    jogo.marcar("app-fora")
    copia = _copia(jogo)
    _falso(
        jogo.base,
        "mv",
        f"""
        os.rename(*args)
        if args[0] == "data":  # Os dados de agora saíram do lugar e a cópia ainda não entrou.
            ctrl_c(signal.{sinal})
        """,
    )
    feito = jogo.rodar("restaurar", copia.name, respostas="s\n", sozinho=True)

    assert len(jogo.comandos("mv")) == 2, feito.stderr
    assert (jogo.raiz / "data" / "guardado.txt").read_text() == "fichas de antes"
    (guardada,) = jogo.raiz.glob("data-guardada-*")
    assert (guardada / "guardado.txt").read_text() == "fichas"


def test_restaurar_fecha_a_janela_aberta(jogo):
    copia = _copia(jogo)
    with _janela_aberta(jogo) as janela:
        jogo.marcar("app-fora")
        feito = jogo.rodar("restaurar", copia.name, respostas="s\n")

        assert feito.returncode == 0, feito.stderr
        assert janela.poll() is not None
        assert (jogo.raiz / "data" / "guardado.txt").read_text() == "fichas de antes"


def test_parar_sem_docker_so_volta_depois_de_os_servidores_sairem(jogo):
    with _janela_aberta(jogo, "--sem-docker") as janela:
        assert jogo.rodar("parar").returncode == 0
        assert (jogo.base / "servidor-saiu").exists()
        assert janela.wait(10) is not None


def test_os_dados_postos_de_lado_nao_vao_para_o_git():
    ignorados = (REPOSITORIO / ".gitignore").read_text().splitlines()
    assert {"/data-guardada*", "/data-restaurando/", "/backups/"} <= set(ignorados)


def test_parar_desliga_os_conteineres_e_nao_mata_processo_alheio(jogo):
    jogo.marcar("no-ar")
    alheio = subprocess.Popen(["sleep", "30"])
    try:
        (jogo.raiz / "data" / "jogar.pid").write_text(f"{alheio.pid}\n")
        feito = jogo.rodar("parar")
        assert feito.returncode == 0, feito.stderr
        assert jogo.comandos("docker compose --profile externo down")
        assert alheio.poll() is None
    finally:
        alheio.kill()
        alheio.wait()


@contextmanager
def _janela_aberta(jogo, *args):
    """Um `jogar.sh` que fica vigiando, como no dia do jogo."""
    ambiente = os.environ | {
        "PATH": f"{jogo.base / 'bin'}:{os.environ['PATH']}",
        "ENDERECO_LAN": "",
        "SO_REDE_LOCAL": "",
        "CRIPTA_INTERVALO": "20",
        "CRIPTA_PROVA_INIBIDOR": "0.3",
        "CRIPTA_ENERGIA": str(jogo.base / "energia"),
    }
    janela = subprocess.Popen(
        ["bash", str(jogo.raiz / "scripts" / "jogar.sh"), *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        env=ambiente,
    )
    try:
        for linha in janela.stdout:
            if "libera a suspensão" in linha:
                break
        # Como o terminal de verdade, recolhe a janela assim que ela termina.
        threading.Thread(target=janela.wait, daemon=True).start()
        yield janela
    finally:
        jogo.rodar("parar")
        janela.kill()
        janela.wait()


def test_uma_segunda_janela_e_recusada_e_a_primeira_continua(jogo):
    with _janela_aberta(jogo) as janela:
        for args in ([], ["--atualizar"], ["--sem-docker"]):
            segunda = jogo.rodar(*args)
            assert segunda.returncode != 0 and "outra janela" in segunda.stderr, args
        assert janela.poll() is None
        assert (jogo.raiz / "data" / "jogar.pid").read_text() == f"{janela.pid}\n"
        assert len(jogo.comandos("systemd-inhibit")) == 1
        assert len(jogo.comandos("docker compose up")) == 1


def test_parar_fecha_a_janela_do_jogo_e_libera_a_suspensao(jogo):
    with _janela_aberta(jogo) as janela:
        (inibidor,) = [
            int(p.name)
            for p in Path("/proc").iterdir()
            if p.name.isdigit() and _pai(p) == janela.pid and _e_o_inibidor(p)
        ]
        assert jogo.rodar("parar").returncode == 0
        janela.wait(10)
        assert not Path(f"/proc/{inibidor}").exists() or _estado(inibidor) == "Z"
        assert not (jogo.raiz / "data" / "jogar.pid").exists()


def _campos(pid: int | str) -> list[str]:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except OSError:
        return ["", "0"]


def _pai(processo: Path) -> int:
    return int(_campos(processo.name)[1])


def _estado(pid: int) -> str:
    return _campos(pid)[0]


def _e_o_inibidor(processo: Path) -> bool:
    try:
        return b"systemd-inhibit" in (processo / "cmdline").read_bytes()
    except OSError:
        return False


# --- o que aparece no terminal ----------------------------------------------------------


@pytest.fixture
def no_ar(configuracao, monkeypatch):
    migrar(configuracao.database_url)
    with socket.socket() as livre:
        livre.bind(("127.0.0.1", 0))
        porta = livre.getsockname()[1]
    config = configuracao.model_copy(update={"endereco_lan": "192.168.0.50", "porta_web": 3111})
    servidor = uvicorn.Server(uvicorn.Config(criar_app(config), port=porta, log_level="warning"))
    linha = threading.Thread(target=servidor.run, daemon=True)
    linha.start()
    fim = time.monotonic() + 20
    while not servidor.started and time.monotonic() < fim:
        time.sleep(0.05)
    monkeypatch.setenv("CRIPTA_API", f"http://127.0.0.1:{porta}")
    monkeypatch.setattr(mesa_no_terminal, "obter_config", lambda: config)
    yield config
    servidor.should_exit = True
    linha.join(10)


def _link_do_telao(saida: str) -> str:
    return next(p for p in saida.split() if "/telao?chave=" in p)


def test_mostra_endereco_senha_qr_e_um_link_do_telao_que_nao_muda(no_ar, capsys):
    assert mesa_no_terminal.main([]) == 0
    primeira = capsys.readouterr().out
    assert "http://192.168.0.50:3111/entrar?codigo=" in primeira
    assert SENHA in primeira and "http://localhost:3111/mestre" in primeira
    link = _link_do_telao(primeira)
    assert link.startswith("http://192.168.0.50:3111/telao?chave=")
    chave = parse_qs(urlsplit(link).query)["chave"][0]

    # A TV aberta continua valendo: rodar de novo não troca o link.
    tv = mesa_no_terminal._pedir("POST", "/api/acesso/telao", corpo={"chave": chave})["token"]
    assert mesa_no_terminal.main(["mostrar"]) == 0
    assert _link_do_telao(capsys.readouterr().out) == link
    assert mesa_no_terminal._pedir("GET", "/api/acesso", tv)["papel"] == "telao"
    arquivo = no_ar.data_dir / "telao-chave.txt"
    assert arquivo.stat().st_mode & 0o777 == 0o600

    # O painel gerou outro link: o guardado não vale mais, e sai um novo.
    mestre = mesa_no_terminal._pedir("POST", "/api/acesso/mestre", corpo={"senha": SENHA})
    mesa_no_terminal._pedir("POST", "/api/mestre/telao-link", mestre["token"])
    assert mesa_no_terminal.main([]) == 0
    assert _link_do_telao(capsys.readouterr().out) != link


def test_zerar_pelo_terminal(no_ar, capsys):
    assert mesa_no_terminal.main(["zerar"]) == 0
    assert "Sessão zerada" in capsys.readouterr().out
    assert mesa_no_terminal.main(["outra-coisa"]) == 2
