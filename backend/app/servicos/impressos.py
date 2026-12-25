"""O que o material impresso do mestre precisa e as outras rotas não dão."""

from pathlib import Path

from app.realtime.acoes_combate import bonus_de_iniciativa
from app.schemas.api import CartaDoJuramento, MaterialImpresso
from app.schemas.criaturas import Monstro

MAPA_ID = "mapa-da-cripta"
"""A imagem esperada pela aventura para o modo mapa do telão."""
MAPA_DOS_JOGADORES = Path("mapas") / "cripta-jogadores.png"
"""O mapa que vem com o app, sem segredos (`pnpm gen:mapa`)."""


def tabela_apos(texto: str, marca: str) -> list[list[str]]:
    """As linhas da primeira tabela Markdown depois de `marca`, sem o cabeçalho."""
    linhas: list[list[str]] = []
    for linha in texto.partition(marca)[2].splitlines():
        if linha.startswith("|"):
            linhas.append([celula.strip() for celula in linha.strip().strip("|").split("|")])
        elif linhas:
            break
    return linhas[2:]


def _ler(caminho: Path) -> str | None:
    return caminho.read_text(encoding="utf-8") if caminho.is_file() else None


def material(content_dir: Path, monstros: dict[str, Monstro]) -> MaterialImpresso:
    docs = content_dir.parent / "docs"
    roteiro = _ler(docs / "aventura.md") or ""
    # A posição certa de cada carta (última coluna) fica de fora: a carta vai para a mesa.
    cartas = tabela_apos(roteiro, "**Cartas do juramento**")
    sussurros = tabela_apos(roteiro, "**O medalhão sussurra**")
    return MaterialImpresso(
        regras_do_mestre=_ler(docs / "regras-do-mestre.md") or "",
        cartas=[CartaDoJuramento(cena=c[1], frase=c[2]) for c in cartas if len(c) >= 3],
        sussurros=[s[1] for s in sussurros if len(s) >= 2],
        folha_de_controle=_ler(docs / "folha-de-controle.md") or "",
        mapa_mestre=_ler(content_dir / "mapas" / "cripta-mestre.svg"),
        mapa_jogadores=_ler(content_dir / "mapas" / "cripta-jogadores.svg"),
        iniciativas={
            id_: bonus_de_iniciativa(monstro)
            for id_, monstro in monstros.items()
            if monstro.mestre.estatisticas
        },
    )
