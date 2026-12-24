"""Uma escrita por vez: ler, conferir e gravar sem outro pedido no meio.

O servidor é um processo só, então uma trava em memória basta (`SELECT ... FOR UPDATE`
não serve: o SQLite o ignora). Quando usar: ver "Escritas" em `docs/arquitetura.md`.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

_TRAVA = "trava_de_escrita"


def info_das_sessoes() -> dict[str, asyncio.Lock]:
    """Para o `async_sessionmaker`: as sessões de um app dividem a mesma trava."""
    return {_TRAVA: asyncio.Lock()}


@asynccontextmanager
async def escrita(db: AsyncSession) -> AsyncIterator[None]:
    """Espera a vez. Dentro do bloco, releia o que for usar e termine com `commit`.

    Não é reentrante: um bloco dentro de outro trava o pedido para sempre.
    """
    async with db.info[_TRAVA]:
        # O que foi lido antes de esperar a vez pode estar velho.
        db.expunge_all()
        await db.rollback()
        try:
            yield
        except BaseException:
            # Desfaz antes de soltar a trava, para o próximo não achar o banco ocupado.
            await db.rollback()
            raise
