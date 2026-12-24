"""O que foi feito com cada ação recebida, para quem perdeu a resposta.

O aparelho que ficou sem conexão no meio de uma ação pergunta, ao voltar, se ela entrou
(`sistema.conferir`). A resposta é definitiva: o que o servidor não viu é descartado e não
vale mais, mesmo que chegue atrasado. Fica só na memória; `instancia` muda a cada início,
e quem vem de outra recebe "não sei".
"""

import secrets
from collections import OrderedDict

import anyio

MAXIMO = 5_000
DESCARTADA = "Essa ação não vale mais: a tela já foi avisada de que ela não entrou."


class Recibo:
    def __init__(self) -> None:
        self.pronto = anyio.Event()
        self.aplicada = False
        self.mensagem: str | None = None

    def fechar(self, mensagem: str | None = None) -> None:
        """Sem mensagem, a ação foi gravada."""
        self.aplicada, self.mensagem = mensagem is None, mensagem
        self.pronto.set()


class Recibos:
    def __init__(self) -> None:
        self.instancia = secrets.token_hex(8)
        self._itens: OrderedDict[tuple[str, str], Recibo] = OrderedDict()

    def _guardar(self, chave: tuple[str, str]) -> Recibo:
        recibo = self._itens[chave] = Recibo()
        self._itens.move_to_end(chave)
        while len(self._itens) > MAXIMO:
            self._itens.popitem(last=False)
        return recibo

    def abrir(self, token_hash: str, ref: str) -> Recibo | None:
        """Antes de executar. None: já dissemos que essa ação não entrou."""
        anterior = self._itens.get((token_hash, ref))
        if anterior is not None and anterior.mensagem == DESCARTADA:
            return None
        return self._guardar((token_hash, ref))

    async def conferir(self, token_hash: str, ref: str) -> Recibo:
        recibo = self._itens.get((token_hash, ref))
        if recibo is None:
            recibo = self._guardar((token_hash, ref))
            recibo.fechar(DESCARTADA)
        await recibo.pronto.wait()
        return recibo
