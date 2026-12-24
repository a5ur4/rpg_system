"""Uma escrita por vez: ler, conferir e gravar sem outro pedido no meio.

O servidor é um processo só, então uma trava em memória basta (`SELECT ... FOR UPDATE`
não serve: o SQLite o ignora). Quando usar: ver "Escritas" em `docs/arquitetura.md`.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

_TRAVA = "trava_de_escrita"
_AVISAR = "avisar_apos_escrita"

log = logging.getLogger(__name__)


def info_das_sessoes(avisar: Callable[[], Awaitable[None]] | None = None) -> dict:
    """Para o `async_sessionmaker`: as sessões de um app dividem a mesma trava.

    `avisar` roda depois de cada bloco que terminou bem, ainda com a trava: é o tempo real
    mandando o que mudou, na ordem das gravações.
    """
    return {_TRAVA: asyncio.Lock(), _AVISAR: avisar}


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
        if avisar := db.info.get(_AVISAR):
            try:
                await avisar()
            except Exception:
                # Já está gravado: o pedido não pode falhar por causa do aviso.
                log.exception("Falha ao transmitir a mudança")
