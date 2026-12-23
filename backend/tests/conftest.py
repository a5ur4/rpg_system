import os
import tempfile
from pathlib import Path

# Antes de qualquer import de `app`: os testes não tocam no banco de `data/`.
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(tempfile.mkdtemp()) / 'teste.db'}"
