"""Passa a limpeza da entrada (ver `arrumar_nome`) nos nomes que já estavam gravados.

Sem isso, quem entrou como "Ana ❤️" digitaria o mesmo nome, viraria outro jogador e ficaria
sem a ficha. Vale ao subir o servidor e ao restaurar um backup.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import JogadorDB, PersonagemDB
from app.schemas.api import MAXIMO_DO_NOME, arrumar_nome, chave_do_nome


def _sem_repetir(nome: str, usados: set[str]) -> str:
    novo, numero = nome, 1
    while chave_do_nome(novo) in usados:
        numero += 1
        sufixo = f" ({numero})"
        novo = nome[: MAXIMO_DO_NOME - len(sufixo)].rstrip() + sufixo
    usados.add(chave_do_nome(novo))
    return novo


async def arrumar_nomes(db: AsyncSession) -> list[str]:
    """Devolve os nomes que mudaram, já como ficaram. Sem `commit` (quem chama decide).

    Se dois nomes ficam iguais, o limpo é de quem tem ficha; depois, de quem já o usava;
    depois, do mais antigo. Os outros ganham um número, e o mestre os vê na lista.
    """
    consulta = select(JogadorDB).order_by(JogadorDB.criado_em, JogadorDB.id)
    jogadores = list(await db.scalars(consulta))
    donos = select(PersonagemDB).where(PersonagemDB.jogador_id.is_not(None))
    fichas = {f.jogador_id: f for f in await db.scalars(donos)}
    limpos = {j.id: arrumar_nome(j.nome) or "Jogador" for j in jogadores}
    jogadores.sort(key=lambda j: (j.id not in fichas, limpos[j.id] != j.nome))

    usados: set[str] = set()
    mudancas = []
    for jogador in jogadores:
        nome = _sem_repetir(limpos[jogador.id], usados)
        if (nome, chave_do_nome(nome)) != (jogador.nome, jogador.nome_chave):
            mudancas.append((jogador, nome))
    # Chaves provisórias antes: o nome que um vai ganhar pode ser o que outro está largando.
    for jogador, _ in mudancas:
        jogador.nome_chave = f"~{jogador.id}"
    await db.flush()
    for jogador, nome in mudancas:
        jogador.nome, jogador.nome_chave = nome, chave_do_nome(nome)
        if ficha := fichas.get(jogador.id):
            ficha.jogador = nome
    await db.flush()
    return [nome for _, nome in mudancas]
