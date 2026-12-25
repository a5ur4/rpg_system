#!/usr/bin/env python3
"""Antes de subir uma versão que muda o banco, guarda uma cópia de `data/`.

Chamado pelo `scripts/docker.sh`. Sai sem fazer nada se não há banco ou se ele já está na
versão deste código. Se a cópia falhar, sai com erro, e nada deve ser atualizado.
"""

import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

BANCO = "cripta.db"


def versao_do_codigo(raiz: Path) -> str:
    """A migração mais nova (os nomes começam pelo número: `0005_...py`)."""
    versoes = (raiz / "backend" / "alembic" / "versions").glob("[0-9]*.py")
    return max(v.name.split("_")[0] for v in versoes)


def abrir(caminho: Path) -> sqlite3.Connection:
    # `mode=rw`: não cria um banco vazio no lugar de um que não existe.
    return sqlite3.connect(f"{caminho.resolve().as_uri()}?mode=rw", uri=True, timeout=30)


def versao_do_banco(banco: Path) -> str | None:
    with closing(abrir(banco)) as conexao:
        tem = conexao.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'alembic_version'"
        ).fetchone()
        if not tem:
            return None
        linha = conexao.execute("SELECT version_num FROM alembic_version").fetchone()
        return linha[0] if linha else None


def copiar(dados: Path, destino: Path) -> None:
    destino.parent.mkdir(mode=0o700, exist_ok=True)
    # O banco vai pela API de backup do SQLite: a cópia sai inteira mesmo com o app no ar.
    # `externo/` fica de fora: voltar uma cópia não pode ressuscitar um convite.
    shutil.copytree(dados, destino, ignore=shutil.ignore_patterns(f"{BANCO}*", "externo"))
    destino.chmod(0o700)
    with closing(abrir(dados / BANCO)) as origem, closing(sqlite3.connect(destino / BANCO)) as c:
        origem.backup(c)
        if c.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise sqlite3.DatabaseError("a cópia do banco não passou na verificação")


def main(raiz: Path) -> int:
    dados = raiz / "data"
    if not (dados / BANCO).is_file():
        return 0
    destino = raiz / "backups" / f"data-{datetime.now():%Y%m%d-%H%M%S-%f}"
    try:
        atual, nova = versao_do_banco(dados / BANCO), versao_do_codigo(raiz)
        if atual == nova:
            return 0
        copiar(dados, destino)
    except (OSError, shutil.Error, sqlite3.Error, ValueError) as erro:
        shutil.rmtree(destino, ignore_errors=True)
        print(
            f"Não consegui copiar {dados} antes de atualizar o banco: {erro}\nNADA foi atualizado.",
            file=sys.stderr,
        )
        return 1
    print(
        f"Esta versão atualiza o banco ({atual} -> {nova}). Cópia de data/ guardada em:\n"
        f"  {destino}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parents[1]))
