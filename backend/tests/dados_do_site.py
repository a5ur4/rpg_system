"""Imprime respostas reais da API para os testes de componente do site (`pnpm test`).

Usa o conteúdo de verdade, um banco temporário e a própria API, para o site não testar
contra dados escritos à mão.

    uv run python tests/dados_do_site.py
"""

import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

# Rodado como arquivo, só `tests/` está no caminho; falta a pasta do `app`.
sys.path.append(str(Path(__file__).resolve().parents[1]))

PASTA = Path(tempfile.mkdtemp(prefix="cripta-dados-"))
URL = f"sqlite+aiosqlite:///{PASTA / 'dados.db'}"
# Antes de qualquer import de `app`: nada toca em `data/`.
os.environ["DATABASE_URL"] = URL
os.environ["DATA_DIR"] = str(PASTA)
os.environ["SENHA_MESTRE"] = "senha-de-teste"


def main() -> None:
    # O servidor escreve avisos ao subir: a saída padrão fica só para o JSON.
    with redirect_stdout(sys.stderr):
        dados = coletar()
    print(json.dumps(dados))


def coletar() -> dict:
    from fastapi.testclient import TestClient

    from app.config import Config
    from app.main import criar_app
    from app.schemas.personagem import EscolhasPersonagem
    from fichas import FICHAS
    from mesa import Mesa, migrar

    migrar(URL)
    config = Config(
        _env_file=None,
        database_url=URL,
        data_dir=PASTA / "data",
        senha_mestre="senha-de-teste",
        endereco_lan="192.168.0.50",
    )
    with TestClient(criar_app(config)) as cliente:
        mesa = Mesa(cliente, config)
        token = mesa.jogador("Ana")

        def previa(escolhas: dict) -> dict:
            return mesa.ok("POST", "/api/personagens/previa", token, json={"escolhas": escolhas})

        regras = mesa.ok("GET", "/api/regras", token)
        prontos = mesa.ok("GET", "/api/personagens/prontos", token)
        iris = mesa.ok("POST", "/api/personagens", token, json={"prontoId": "iris"})
        mesa.ok("POST", f"/api/personagens/{iris['personagem']['id']}/finalizar", token)
        sessao = mesa.ok("GET", "/api/sessao", token)

        mago = FICHAS["mago"]
        sem_magias = mago | {"truques": [], "grimorio": [], "magias": []}
        habilidoso = FICHAS["guerreiro"] | {
            "especieId": "humano",
            "tamanho": "medio",
            "opcoes": {
                "guerreiro-estilo": ["defesa"],
                "humano-talento": ["habilidoso"],
                "habilidoso-proficiencia": ["suprimentos-de-alquimista"],
            },
        }
        dados = {
            "habilidoso": {
                "previa": previa(habilidoso),
                "escolhas": EscolhasPersonagem.model_validate(habilidoso).model_dump(
                    mode="json", by_alias=True
                ),
            },
            "regras": regras,
            "prontos": prontos,
            "sessao": sessao,
            "mago": {
                "semMagias": previa(sem_magias),
                "completo": previa(mago),
                # Com todos os campos, como a API devolve uma ficha salva.
                "escolhas": EscolhasPersonagem.model_validate(sem_magias).model_dump(
                    mode="json", by_alias=True
                ),
            },
        }
    return dados


if __name__ == "__main__":
    main()
