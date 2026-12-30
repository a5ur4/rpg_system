"""`scripts/docker.sh` guarda uma cópia de `data/` antes de atualizar o app ou o banco."""

import os
import resource
import runpy
import shutil
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from pathlib import Path

import pytest

REPOSITORIO = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    not (REPOSITORIO / "scripts").is_dir(), reason="o contêiner de testes não tem scripts/"
)


@pytest.fixture
def raiz(tmp_path) -> Path:
    """Um repositório de mentira, com um `docker` que só anota como foi chamado."""
    pasta = tmp_path / "repo"
    shutil.copytree(REPOSITORIO / "scripts", pasta / "scripts")
    versoes = pasta / "backend" / "alembic" / "versions"
    versoes.mkdir(parents=True)
    for nome in ("0004_antiga.py", "0005_nova.py"):
        (versoes / nome).touch()
    docker = tmp_path / "bin" / "docker"
    docker.parent.mkdir()
    docker.write_text(f'#!/bin/sh\necho "$@" >> "{tmp_path / "docker.log"}"\n')
    docker.chmod(0o755)
    (pasta / "data" / "uploads").mkdir(parents=True)
    (pasta / "data" / "uploads" / "a.webp").write_bytes(b"imagem")
    (pasta / "data" / "senha-mestre.txt").write_text("segredo")
    (pasta / "data" / "externo").mkdir()
    (pasta / "data" / "externo" / "convite.json").write_text("{}")
    return pasta


def banco(raiz: Path, revisao: str) -> None:
    with sqlite3.connect(raiz / "data" / "cripta.db") as conexao:
        conexao.execute("CREATE TABLE alembic_version (version_num TEXT)")
        conexao.execute("INSERT INTO alembic_version VALUES (?)", (revisao,))
        conexao.execute("CREATE TABLE fichas (nome TEXT)")
        conexao.execute("INSERT INTO fichas VALUES ('Thalia')")


def docker_sh(raiz: Path, *argumentos: str, **resto) -> tuple[subprocess.CompletedProcess, str]:
    ambiente = os.environ | {
        "PATH": f"{raiz.parent / 'bin'}:{os.environ['PATH']}",
        "SO_REDE_LOCAL": "",
    }
    resultado = subprocess.run(
        [str(raiz / "scripts" / "docker.sh"), *argumentos],
        env=ambiente,
        capture_output=True,
        text=True,
        **resto,
    )
    registro = raiz.parent / "docker.log"
    return resultado, registro.read_text() if registro.exists() else ""


def copias(raiz: Path) -> list[Path]:
    return sorted((raiz / "backups").glob("data-*"))


@pytest.mark.parametrize("revisao", ["0004", "0005"])
def test_antes_de_reconstruir_sempre_ha_copia(raiz, revisao):
    """Mesmo sem migração nova: é a atualização do app que põe as fichas em risco."""
    banco(raiz, revisao)
    resultado, chamadas = docker_sh(raiz, "up", "-d", "--build")

    assert resultado.returncode == 0, resultado.stderr
    assert chamadas == "compose up -d --build\n"
    (copia,) = copias(raiz)
    assert str(copia) in resultado.stderr
    assert ("atualiza o banco (0004 -> 0005)" in resultado.stderr) == (revisao == "0004")
    assert (copia / "uploads" / "a.webp").read_bytes() == b"imagem"
    assert (copia / "senha-mestre.txt").read_text() == "segredo"
    with sqlite3.connect(copia / "cripta.db") as conexao:
        assert conexao.execute("SELECT nome FROM fichas").fetchall() == [("Thalia",)]
    assert copia.stat().st_mode & 0o077 == 0
    # O convite do link externo não vai: voltar a cópia não o ressuscita.
    assert not (copia / "externo").exists()


@pytest.mark.parametrize("comando", [("build",), ("run", "--build", "backend")])
def test_outras_formas_de_reconstruir_tambem_copiam(raiz, comando):
    banco(raiz, "0005")
    resultado, _ = docker_sh(raiz, *comando)
    assert resultado.returncode == 0, resultado.stderr
    assert len(copias(raiz)) == 1


def test_banco_antigo_e_copiado_mesmo_sem_reconstruir(raiz):
    banco(raiz, "0004")
    resultado, _ = docker_sh(raiz, "up", "-d")
    assert resultado.returncode == 0, resultado.stderr
    assert len(copias(raiz)) == 1


def test_down_leva_o_portao_junto(raiz):
    resultado, chamadas = docker_sh(raiz, "down")
    assert resultado.returncode == 0, resultado.stderr
    assert chamadas == "compose --profile externo down\n"


@pytest.mark.parametrize(
    ("revisao", "comando"),
    [
        ("0005", ("up",)),
        ("0004", ("ps",)),
        ("0004", ("logs",)),
        (None, ("up",)),
        (None, ("up", "--build")),
    ],
)
def test_sem_atualizacao_ou_sem_banco_nao_ha_copia(raiz, revisao, comando):
    if revisao:
        banco(raiz, revisao)
    resultado, chamadas = docker_sh(raiz, *comando)
    assert resultado.returncode == 0, resultado.stderr
    assert chamadas == f"compose {' '.join(comando)}\n"
    assert copias(raiz) == []


def backups_de_antes(raiz: Path, ano: int) -> list[str]:
    """Doze cópias do script e, na mesma pasta, coisas do usuário."""
    pasta = raiz / "backups"
    nomes = [f"data-{ano}01{dia:02d}-120000-000000" for dia in range(1, 13)]
    for nome in nomes:
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "cripta.db").write_bytes(b"x")
    for nome in ("meu-backup", "data-20200101-120000-000000-antes-do-jogo", "data-velho"):
        (pasta / nome).mkdir()
    (pasta / "cripta.zip").write_bytes(b"zip")
    (pasta / "data-20200102-120000-000000").write_text("um arquivo, não uma pasta")
    (pasta / "data-20200103-120000-000000").symlink_to(pasta / "meu-backup")
    return nomes


@pytest.mark.parametrize("ano", [2021, 2999])
def test_so_as_dez_copias_mais_novas_ficam(raiz, ano):
    """Em 2999 é o relógio que voltou: a recém-feita fica assim mesmo."""
    banco(raiz, "0005")
    antigas = backups_de_antes(raiz, ano)
    do_usuario = {p.name for p in (raiz / "backups").iterdir()} - set(antigas)

    resultado, _ = docker_sh(raiz, "up", "-d", "--build")

    assert resultado.returncode == 0, resultado.stderr
    ficaram = {p.name for p in (raiz / "backups").iterdir()}
    assert do_usuario <= ficaram
    (nova,) = ficaram - do_usuario - set(antigas)
    assert str(raiz / "backups" / nova) in resultado.stderr
    assert ficaram - do_usuario - {nova} == set(antigas[-9:])


def copiar_sempre(raiz: Path) -> subprocess.CompletedProcess:
    script = [sys.executable, str(raiz / "scripts" / "copiar_dados.py"), "--sempre"]
    resultado = subprocess.run(script, capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stderr
    return resultado


def test_sem_mudanca_no_jogo_nao_ha_copia_nova(raiz):
    """Ensaiar várias vezes não pode empurrar a cópia boa para fora."""
    banco(raiz, "0005")
    dados = raiz / "data"
    with closing(sqlite3.connect(dados / "cripta.db")) as conexao, conexao:
        conexao.execute("CREATE TABLE acessos (token TEXT)")
    copiar_sempre(raiz)
    (primeira,) = copias(raiz)

    # Um login e o que o app no ar deixa em data/ não são mudança.
    with closing(sqlite3.connect(dados / "cripta.db")) as conexao, conexao:
        conexao.execute("INSERT INTO acessos VALUES ('abc')")
    (dados / "jogar.pid").write_text("123")
    (dados / "registros").mkdir()
    (dados / "registros" / "servidor.log").write_text("linha")
    repetida = copiar_sempre(raiz)

    assert copias(raiz) == [primeira]
    assert "Nada mudou" in repetida.stderr and str(primeira) in repetida.stderr
    assert not list((raiz / "backups").glob("*.parcial"))


@pytest.mark.parametrize("mudanca", ["ficha", "imagem nova", "imagem trocada", "imagem apagada"])
def test_com_mudanca_no_banco_ou_nas_imagens_ha_copia_nova(raiz, mudanca):
    banco(raiz, "0005")
    copiar_sempre(raiz)
    imagens = raiz / "data" / "uploads"
    if mudanca == "ficha":
        with closing(sqlite3.connect(raiz / "data" / "cripta.db")) as conexao, conexao:
            conexao.execute("UPDATE fichas SET nome = 'Grusha'")
    elif mudanca == "imagem nova":
        (imagens / "b.webp").write_bytes(b"outra")
    elif mudanca == "imagem trocada":
        (imagens / "a.webp").write_bytes(b"IMAGEM")  # Mesmo tamanho.
    else:
        (imagens / "a.webp").unlink()
    copiar_sempre(raiz)

    assert len(copias(raiz)) == 2


def test_fica_tambem_a_copia_mais_nova_de_cada_um_dos_ultimos_sete_dias(raiz):
    banco(raiz, "0005")
    pasta = raiz / "backups"
    # Nove dias com duas cópias cada e, no último, doze ensaios.
    antigas = [f"data-202101{d:02d}-{h}0000-000000" for d in range(1, 10) for h in (10, 20)]
    ensaios = [f"data-20210110-12{n:02d}00-000000" for n in range(12)]
    for nome in antigas + ensaios:
        (pasta / nome).mkdir(parents=True)

    copiar_sempre(raiz)

    ficaram = {p.name for p in pasta.iterdir()}
    (nova,) = ficaram - set(antigas) - set(ensaios)
    # A nova é de hoje; os outros seis dias são 10, 9, 8, 7, 6 e 5 de janeiro.
    dos_dias = {f"data-202101{dia:02d}-200000-000000" for dia in range(5, 10)}
    assert ficaram == {nova, *ensaios[-9:], *dos_dias}


@pytest.mark.parametrize("defeito", ["banco-estragado", "pasta-ocupada"])
def test_se_a_copia_falhar_nao_atualiza(raiz, defeito):
    if defeito == "banco-estragado":
        (raiz / "data" / "cripta.db").write_bytes(b"isto nao e um banco" * 100)
    else:
        banco(raiz, "0004")
        (raiz / "backups").write_text("um arquivo no lugar da pasta")
    resultado, chamadas = docker_sh(raiz, "up", "-d", "--build")

    assert resultado.returncode != 0
    assert chamadas == ""
    assert "NADA foi atualizado" in resultado.stderr


@pytest.mark.parametrize("onde", ["arquivo", "banco"])
def test_sem_espaco_nada_e_atualizado_nem_apagado(raiz, onde):
    """O limite de tamanho de arquivo faz a gravação falhar como num disco cheio."""
    banco(raiz, "0005")
    if onde == "banco":
        with sqlite3.connect(raiz / "data" / "cripta.db") as conexao:
            conexao.execute("INSERT INTO fichas VALUES (?)", ("x" * 300_000,))
    else:
        (raiz / "data" / "uploads" / "grande.webp").write_bytes(bytes(300_000))
    antigas = backups_de_antes(raiz, 2021)
    antes = {p.name for p in (raiz / "backups").iterdir()}

    def limitar() -> None:
        resource.setrlimit(resource.RLIMIT_FSIZE, (100_000, 100_000))

    resultado, chamadas = docker_sh(raiz, "up", "-d", "--build", preexec_fn=limitar)

    assert resultado.returncode != 0 and chamadas == "", resultado.stderr
    assert "NADA foi atualizado" in resultado.stderr
    assert "espaço em disco" in resultado.stderr
    # Nem cópia pela metade, nem cópia antiga apagada antes de haver uma nova.
    assert {p.name for p in (raiz / "backups").iterdir()} == antes
    assert all((raiz / "backups" / nome / "cripta.db").exists() for nome in antigas)


def test_arquivo_so_de_leitura_em_data_e_copiado(raiz):
    """Um PDF ou uma imagem que o usuário ponha em `data/` pode não dar para sobrescrever."""
    banco(raiz, "0005")
    impressos = raiz / "data" / "impressos"
    impressos.mkdir()
    (impressos / "guia.pdf").write_bytes(b"pdf")
    (impressos / "guia.pdf").chmod(0o444)
    impressos.chmod(0o555)
    try:
        resultado, chamadas = docker_sh(raiz, "up", "-d", "--build")

        assert resultado.returncode == 0, resultado.stderr
        assert chamadas == "compose up -d --build\n"
        (copia,) = copias(raiz)
        assert (copia / "impressos" / "guia.pdf").read_bytes() == b"pdf"
        # A cópia tem de poder ser apagada depois, pela limpeza das antigas.
        shutil.rmtree(copia)
    finally:
        impressos.chmod(0o755)


@pytest.mark.skipif(os.geteuid() == 0, reason="o root lê qualquer arquivo")
def test_arquivo_ilegivel_aborta_dizendo_qual(raiz):
    banco(raiz, "0005")
    trancado = raiz / "data" / "uploads" / "trancado.webp"
    trancado.write_bytes(b"imagem")
    trancado.chmod(0)

    resultado, chamadas = docker_sh(raiz, "up", "-d", "--build")

    assert resultado.returncode != 0 and chamadas == ""
    assert str(trancado) in resultado.stderr and "Permission denied" in resultado.stderr
    assert "Falta espaço" not in resultado.stderr
    assert list((raiz / "backups").iterdir()) == []


def test_imagem_apagada_no_meio_da_segunda_passada_fica_na_copia(raiz, tmp_path, monkeypatch):
    """O app apaga a imagem já listada e ainda não copiada: fica a da primeira passada."""
    banco(raiz, "0005")
    imagem = raiz / "data" / "uploads" / "a.webp"
    copiar = runpy.run_path(str(raiz / "scripts" / "copiar_dados.py"))["copiar"]
    copiar_de_verdade, vezes = shutil.copy2, []

    def copiar_apagando(origem, destino, **resto):
        if Path(origem) == imagem:
            vezes.append(destino)
            if len(vezes) == 2:
                imagem.unlink()
        return copiar_de_verdade(origem, destino, **resto)

    monkeypatch.setattr(shutil, "copy2", copiar_apagando)
    copia = tmp_path / "copia"
    copiar(raiz / "data", copia)

    assert len(vezes) == 2
    # Só a imagem, inteira: nenhum arquivo provisório fica para trás.
    assert [p.name for p in (copia / "uploads").iterdir()] == ["a.webp"]
    assert (copia / "uploads" / "a.webp").read_bytes() == b"imagem"


def test_copia_com_o_app_gravando(raiz):
    """Fichas e imagens entrando e saindo durante a cópia: o que o banco copiado cita está lá."""
    banco(raiz, "0005")
    dados = raiz / "data"
    with closing(sqlite3.connect(dados / "cripta.db")) as conexao, conexao:
        conexao.execute("CREATE TABLE imagens (arquivo TEXT)")
    parar = threading.Event()
    gravadas, falhas = [], []

    def app() -> None:
        try:
            with closing(sqlite3.connect(dados / "cripta.db", timeout=30)) as conexao:
                for n in range(100_000):
                    if parar.wait(0.002):
                        return
                    # Como o servidor: primeiro o arquivo, depois a linha.
                    (dados / "uploads" / f"{n}.webp").write_bytes(str(n).encode() * 2000)
                    with conexao:
                        conexao.execute("INSERT INTO imagens VALUES (?)", (f"{n}.webp",))
                    gravadas.append(n)
                    # E só apaga o arquivo depois de tirar a linha. A imagem vive bem mais que o
                    # tempo de uma cópia: uma que nasça e morra no meio dela não cabe nas passadas.
                    if (velha := n - 200) >= 0:
                        with conexao:
                            apagar = "DELETE FROM imagens WHERE arquivo = ?"
                            conexao.execute(apagar, (f"{velha}.webp",))
                        (dados / "uploads" / f"{velha}.webp").unlink()
        except Exception as erro:  # a falha tem de aparecer no teste
            falhas.append(erro)

    linha = threading.Thread(target=app)
    linha.start()
    script = [sys.executable, str(raiz / "scripts" / "copiar_dados.py"), "--sempre"]
    try:
        for _ in range(8):
            antes = len(gravadas)
            resultado = subprocess.run(script, capture_output=True, text=True)
            assert resultado.returncode == 0, resultado.stderr
    finally:
        parar.set()
        linha.join(30)
    assert falhas == []
    assert len(gravadas) > antes, "o app não gravou durante a última cópia"

    assert len(copias(raiz)) == 8
    for copia in copias(raiz):
        with closing(sqlite3.connect(copia / "cripta.db")) as conexao:
            assert conexao.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            citadas = [nome for (nome,) in conexao.execute("SELECT arquivo FROM imagens")]
        for nome in citadas:
            esperado = nome.removesuffix(".webp").encode() * 2000
            assert (copia / "uploads" / nome).read_bytes() == esperado, nome
