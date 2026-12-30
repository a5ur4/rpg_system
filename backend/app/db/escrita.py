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
_CONFERIR = "conferir_antes_de_gravar"

log = logging.getLogger(__name__)


def info_das_sessoes(
    avisar: Callable[[], Awaitable[None]] | None = None,
    conferir: Callable[[AsyncSession], Awaitable[None]] | None = None,
) -> dict:
    """Para o `async_sessionmaker`: as sessões de um app dividem a mesma trava.

    `conferir` roda antes de cada `commit` feito dentro da trava e levanta para recusar a
    gravação. `avisar` roda depois de cada bloco que terminou bem (menos os `so_leitura`),
    ainda com a trava: é o tempo real mandando o que mudou, na ordem das gravações.
    """
    return {_TRAVA: asyncio.Lock(), _AVISAR: avisar, _CONFERIR: conferir}


@asynccontextmanager
async def escrita(db: AsyncSession, *, so_leitura: bool = False) -> AsyncIterator[None]:
    """Espera a vez. Dentro do bloco, releia o que for usar e termine com `commit`.

    `so_leitura` é para quem precisa que nada mude enquanto lê e não grava nada: o bloco
    não chama `avisar`.

    Não é reentrante: um bloco dentro de outro trava o pedido para sempre.
    """
    # O que foi lido antes pode estar velho. E quem espera a vez não pode ficar segurando
    # uma conexão: quem está com a trava precisa de outras (conferência e tempo real).
    db.expunge_all()
    await db.rollback()
    async with db.info[_TRAVA]:
        gravar = db.commit
        if conferir := db.info.get(_CONFERIR):

            async def conferir_e_gravar() -> None:
                await db.flush()
                # Quem monta as visões não pode gravar no meio da conferência.
                db.commit = db.flush
                try:
                    await conferir(db)
                finally:
                    db.commit = conferir_e_gravar
                await gravar()

            db.commit = conferir_e_gravar
        try:
            yield
        except BaseException:
            # Desfaz antes de soltar a trava, para o próximo não achar o banco ocupado.
            await db.rollback()
            raise
        finally:
            db.commit = gravar
        if not so_leitura and (avisar := db.info.get(_AVISAR)):
            try:
                await avisar()
            except Exception:
                # Já está gravado: o pedido não pode falhar por causa do aviso.
                log.exception("Falha ao transmitir a mudança")
