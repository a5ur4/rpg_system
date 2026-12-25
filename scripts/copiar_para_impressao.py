#!/usr/bin/env python3
"""Cópia descartável de `data/` (banco e imagens) para gerar os PDFs.

    python3 scripts/copiar_para_impressao.py <data> <destino>

O material sai com o que há no app (fichas, monstros editados, imagens) sem escrever nada em
`data/`: as fichas prontas são criadas só na cópia.
"""

import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from copiar_dados import BANCO, abrir


def main(dados: Path, destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    if (dados / BANCO).is_file():
        # API de backup do SQLite: a cópia sai inteira mesmo com o app no ar.
        with closing(abrir(dados / BANCO)) as origem, closing(sqlite3.connect(destino / BANCO)) as c:
            origem.backup(c)
    if (dados / "uploads").is_dir():
        shutil.copytree(dados / "uploads", destino / "uploads", dirs_exist_ok=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
