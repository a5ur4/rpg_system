"""`scripts/docker.sh` guarda uma cópia de `data/` antes de atualizar o banco."""

import os
import shutil
import sqlite3
import subprocess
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


def docker_sh(raiz: Path, *argumentos: str) -> tuple[subprocess.CompletedProcess, str]:
    ambiente = os.environ | {"PATH": f"{raiz.parent / 'bin'}:{os.environ['PATH']}"}
    resultado = subprocess.run(
        [str(raiz / "scripts" / "docker.sh"), *argumentos],
        env=ambiente,
        capture_output=True,
        text=True,
    )
    registro = raiz.parent / "docker.log"
    return resultado, registro.read_text() if registro.exists() else ""


def copias(raiz: Path) -> list[Path]:
    return sorted((raiz / "backups").glob("data-*"))


def test_banco_antigo_e_copiado_antes_de_atualizar(raiz):
    banco(raiz, "0004")
    resultado, chamadas = docker_sh(raiz, "up", "-d", "--build")

    assert resultado.returncode == 0, resultado.stderr
    assert chamadas == "compose up -d --build\n"
    (copia,) = copias(raiz)
    assert str(copia) in resultado.stderr
    assert (copia / "uploads" / "a.webp").read_bytes() == b"imagem"
    assert (copia / "senha-mestre.txt").read_text() == "segredo"
    with sqlite3.connect(copia / "cripta.db") as conexao:
        assert conexao.execute("SELECT nome FROM fichas").fetchall() == [("Thalia",)]
    assert copia.stat().st_mode & 0o077 == 0
    # O convite do link externo não vai: voltar a cópia não o ressuscita.
    assert not (copia / "externo").exists()


def test_down_leva_o_portao_junto(raiz):
    resultado, chamadas = docker_sh(raiz, "down")
    assert resultado.returncode == 0, resultado.stderr
    assert chamadas == "compose --profile externo down\n"


@pytest.mark.parametrize(
    ("revisao", "comando"), [("0005", "up"), ("0004", "ps"), ("0004", "logs"), (None, "up")]
)
def test_sem_atualizacao_do_banco_nao_ha_copia(raiz, revisao, comando):
    if revisao:
        banco(raiz, revisao)
    resultado, chamadas = docker_sh(raiz, comando)
    assert resultado.returncode == 0, resultado.stderr
    assert chamadas == f"compose {comando}\n"
    assert copias(raiz) == []


@pytest.mark.parametrize("defeito", ["banco-estragado", "pasta-ocupada"])
def test_se_a_copia_falhar_nao_atualiza(raiz, defeito):
    if defeito == "banco-estragado":
        (raiz / "data" / "cripta.db").write_bytes(b"isto nao e um banco" * 100)
    else:
        banco(raiz, "0004")
        (raiz / "backups").write_text("um arquivo no lugar da pasta")
    resultado, chamadas = docker_sh(raiz, "up", "-d")

    assert resultado.returncode != 0
    assert chamadas == ""
    assert "NADA foi atualizado" in resultado.stderr
