"""O que foi feito com cada ação recebida, para quem perdeu a resposta.

O aparelho que ficou sem conexão no meio de uma ação pergunta, ao voltar, se ela entrou
(`sistema.conferir`). A resposta é definitiva: o que o servidor não viu é descartado e não
vale mais, mesmo que chegue atrasado. Fica só na memória; `instancia` muda a cada início,
e quem vem de outra recebe "não sei".

Cada token tem a própria cota: passando dela, sai o mais antigo dele. Como cada entrada cria
um token, há também um teto por pessoa (jogador, mestre ou telão), e nele perde o token que
mais guarda. Assim, quem pergunta ou entra muitas vezes só apaga o que é da própria pessoa.
O que ainda está sendo gravado não entra na conta nem é descartado: há no máximo um por
conexão.
"""

import secrets
from collections import OrderedDict
from collections.abc import Callable

import anyio

# Um aparelho só pergunta pelo que estava sem resposta quando caiu, e sem conexão não manda
# mais nada: num combate cheio são dezenas. Sobra para outras abas, que usam o mesmo token.
COTA_DO_TOKEN = 500
# Duas listas cheias: o mesmo jogador (ou o mestre) em mais de um aparelho.
COTA_DA_PESSOA = 2 * COTA_DO_TOKEN
# A mesa tem 14 (12 jogadores, mestre e telão). A folga é para quem o mestre remove e entra de
# novo, que conta como outra pessoa. No total: até 32.000 recibos.
MAXIMO_DE_PESSOAS = 32
DESCARTADA = "Essa ação não vale mais: a tela já foi avisada de que ela não entrou."

type Chave = tuple[str, str, str]
"""Pessoa, hash do token e `ref`."""


class Recibo:
    def __init__(self, ao_fechar: Callable[[Recibo], None]) -> None:
        self.pronto = anyio.Event()
        self.aplicada = False
        self.mensagem: str | None = None
        self._ao_fechar = ao_fechar

    def fechar(self, mensagem: str | None = None) -> None:
        """Sem mensagem, a ação foi gravada."""
        self.aplicada, self.mensagem = mensagem is None, mensagem
        self._ao_fechar(self)
        self.pronto.set()


class Recibos:
    def __init__(self) -> None:
        self.instancia = secrets.token_hex(8)
        self._abertos: dict[Chave, Recibo] = {}
        # Pessoa → token → `ref`, só os fechados, do mais antigo para o mais novo.
        self._fechados: OrderedDict[str, dict[str, OrderedDict[str, Recibo]]] = OrderedDict()

    def __len__(self) -> int:
        fechados = (len(lista) for tokens in self._fechados.values() for lista in tokens.values())
        return len(self._abertos) + sum(fechados)

    def _achar(self, chave: Chave) -> Recibo | None:
        dono, token_hash, ref = chave
        fechado = self._fechados.get(dono, {}).get(token_hash, {}).get(ref)
        return self._abertos.get(chave) or fechado

    def _novo(self, chave: Chave) -> Recibo:
        recibo = self._abertos[chave] = Recibo(lambda fechado: self._arquivar(chave, fechado))
        return recibo

    def _arquivar(self, chave: Chave, recibo: Recibo) -> None:
        # O mesmo `ref` mandado de novo antes de terminar: vale o recibo mais novo.
        if self._abertos.get(chave) is not recibo:
            return
        del self._abertos[chave]
        dono, token_hash, ref = chave
        tokens = self._fechados.setdefault(dono, {})
        self._fechados.move_to_end(dono)
        lista = tokens.setdefault(token_hash, OrderedDict())
        lista.pop(ref, None)
        lista[ref] = recibo
        if len(lista) > COTA_DO_TOKEN:
            lista.popitem(last=False)
        elif sum(map(len, tokens.values())) > COTA_DA_PESSOA:
            # No empate, o primeiro é o token mais velho; o recibo que acabou de chegar fica.
            maior = max(tokens, key=lambda token: len(tokens[token]))
            tokens[maior].popitem(last=False)
            if not tokens[maior]:
                del tokens[maior]
        # Só o mestre, removendo jogadores, cria pessoas além das da mesa.
        while len(self._fechados) > MAXIMO_DE_PESSOAS:
            self._fechados.popitem(last=False)

    def abrir(self, dono: str, token_hash: str, ref: str) -> Recibo | None:
        """Antes de executar. None: já dissemos que essa ação não entrou."""
        chave = (dono, token_hash, ref)
        anterior = self._achar(chave)
        if anterior is not None and anterior.mensagem == DESCARTADA:
            return None
        return self._novo(chave)

    async def conferir(self, dono: str, token_hash: str, ref: str) -> Recibo:
        chave = (dono, token_hash, ref)
        recibo = self._achar(chave)
        if recibo is None:
            recibo = self._novo(chave)
            recibo.fechar(DESCARTADA)
        await recibo.pronto.wait()
        return recibo
