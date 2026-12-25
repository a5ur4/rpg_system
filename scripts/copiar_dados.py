#!/usr/bin/env python3
"""Antes de atualizar o app, guarda uma cópia de `data/` em `backups/`.

Chamado pelo `scripts/docker.sh`: com `--sempre` quando a imagem vai ser reconstruída e, sem
isso, só quando o banco ainda não está na versão deste código. Sai sem fazer nada se não há
banco. Se a cópia falhar, sai com erro, e nada deve ser atualizado. Das cópias que ele mesmo
criou, ficam as `MANTER` mais novas.
"""

import os
import re
import shutil
import sqlite3
import stat
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

BANCO = "cripta.db"
MANTER = 10
NOME_DA_COPIA = re.compile(r"data-\d{8}-\d{6}-\d{6}")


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


def _liberar(pasta: str) -> None:
    """Deixa o dono gravar numa pasta da cópia (a original pode ser só de leitura)."""
    os.chmod(pasta, os.stat(pasta).st_mode | stat.S_IRWXU)


def liberar_pastas(raiz: Path) -> None:
    """A cópia tem de poder ser apagada depois (pela limpeza das antigas)."""
    if raiz.is_dir():
        for pasta, _, _ in os.walk(raiz):
            _liberar(pasta)


def _copiar_arquivo(origem: str, destino: str) -> None:
    try:
        # A segunda passada encontra o que a primeira copiou, inclusive só de leitura.
        _liberar(os.path.dirname(destino))
        if os.path.lexists(destino):
            os.unlink(destino)
        shutil.copy2(origem, destino)
    except FileNotFoundError:
        # Com o app no ar, um arquivo apagado no meio da cópia não é uma falha.
        if os.path.exists(origem):
            raise


def copiar_arquivos(dados: Path, destino: Path) -> None:
    """Tudo menos o banco e `externo/`: voltar uma cópia não pode ressuscitar um convite."""
    shutil.copytree(
        dados,
        destino,
        ignore=shutil.ignore_patterns(f"{BANCO}*", "externo"),
        copy_function=_copiar_arquivo,
        dirs_exist_ok=True,
    )


def copiar(dados: Path, destino: Path) -> None:
    destino.mkdir(mode=0o700)
    # Os arquivos vão antes e depois do banco: com o app gravando, o que o banco copiado cita
    # está em uma das duas passadas.
    copiar_arquivos(dados, destino)
    # O banco vai pela API de backup do SQLite: a cópia sai inteira mesmo com o app no ar.
    with closing(abrir(dados / BANCO)) as origem, closing(sqlite3.connect(destino / BANCO)) as c:
        origem.backup(c)
        if c.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise sqlite3.DatabaseError("a cópia do banco não passou na verificação")
    copiar_arquivos(dados, destino)
    liberar_pastas(destino)
    destino.chmod(0o700)


def apagar_antigas(pasta: Path, recem_feita: Path) -> None:
    """Só o que este script criou (pelo nome); o resto de `backups/` não é tocado."""
    antigas = sorted(
        (
            copia
            for copia in pasta.iterdir()
            # A recém-feita fica sempre, mesmo que o relógio do computador tenha voltado.
            if copia != recem_feita
            and NOME_DA_COPIA.fullmatch(copia.name)
            and copia.is_dir()
            and not copia.is_symlink()
        ),
        reverse=True,
    )
    for sobra in antigas[MANTER - 1 :]:
        shutil.rmtree(sobra, ignore_errors=True)


def main(raiz: Path, sempre: bool = False) -> int:
    dados = raiz / "data"
    if not (dados / BANCO).is_file():
        return 0
    pasta = raiz / "backups"
    destino = pasta / f"data-{datetime.now():%Y%m%d-%H%M%S-%f}"
    # Só ganha o nome de cópia quando está inteira.
    parcial = destino.with_name(f"{destino.name}.parcial")
    try:
        atual, nova = versao_do_banco(dados / BANCO), versao_do_codigo(raiz)
        if atual == nova and not sempre:
            return 0
        pasta.mkdir(mode=0o700, exist_ok=True)
        copiar(dados, parcial)
        parcial.rename(destino)
    except (OSError, shutil.Error, sqlite3.Error, ValueError) as erro:
        # `shutil.Error` traz uma lista, um item por arquivo: a primeira causa basta.
        if isinstance(erro, shutil.Error):
            origem, _, causa = erro.args[0][0]
            causa = f"{origem}: {causa}"
        else:
            causa = str(erro)
        dica = (
            "Falta espaço em disco: libere e tente de novo."
            if "No space left" in causa or "File too large" in causa
            else "Confira o arquivo citado (ele pode ser lido?) e o espaço em disco."
        )
        print(
            f"Não consegui copiar {dados} antes de atualizar.\n{causa}\n{dica}\n"
            "NADA foi atualizado.",
            file=sys.stderr,
        )
        return 1
    finally:
        # Cópia pela metade (falha ou Ctrl-C) não fica: não conta como cópia nem ocupa disco.
        liberar_pastas(parcial)
        shutil.rmtree(parcial, ignore_errors=True)
    if atual != nova:
        print(f"Esta versão atualiza o banco ({atual} -> {nova}).", file=sys.stderr)
    print(
        f"Cópia de data/ guardada em (ficam as {MANTER} mais novas):\n  {destino}",
        file=sys.stderr,
    )
    apagar_antigas(pasta, destino)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parents[1], sempre="--sempre" in sys.argv[1:]))
