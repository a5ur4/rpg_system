import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def alembic(url: str, *argumentos: str) -> None:
    resultado = subprocess.run(
        [sys.executable, "-m", "alembic", *argumentos],
        cwd=BACKEND,
        env=os.environ | {"DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_migracoes_sobem_descem_e_batem_com_os_modelos(url_banco):
    alembic(url_banco, "upgrade", "head")
    alembic(url_banco, "check")
    alembic(url_banco, "downgrade", "base")
    alembic(url_banco, "upgrade", "head")
