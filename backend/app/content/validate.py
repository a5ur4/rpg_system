"""Valida todos os JSON de `content/`: uv run python -m app.content.validate [pasta]"""

import sys
from pathlib import Path

from app.config import obter_config
from app.content.carregar import carregar_conteudo


def main(argumentos: list[str] | None = None) -> int:
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    raiz = Path(argumentos[0]) if argumentos else obter_config().content_dir
    conteudo, problemas = carregar_conteudo(raiz)
    if problemas:
        for problema in problemas:
            print(problema, file=sys.stderr)
        print(f"\nConteúdo inválido: {len(problemas)} problema(s).", file=sys.stderr)
        return 1
    print(f"Conteúdo válido: {conteudo.arquivos} arquivo(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
