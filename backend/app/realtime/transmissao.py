"""Quem está conectado e o que cada um precisa receber.

Depois de cada gravação (ver `app.db.escrita`), a visão de cada papel é montada de novo e
só o que mudou é enviado. Nada aqui espera um aparelho: cada conexão tem a própria fila, e
quem não a esvazia é desconectado (ao voltar, recebe o estado completo).
"""

import asyncio
import itertools
import logging
import time
from contextlib import suppress
from datetime import datetime

import anyio
from fastapi import WebSocket
from sqlalchemy import select

from app.models import AcessoDB
from app.schemas import eventos as ev
from app.schemas.api import Identidade
from app.schemas.sessao import SessaoJogador, SessaoMestre, SessaoTelao
from app.servicos import externo
from app.servicos.acervo import acervo_do_app
from app.servicos.externo import Acesso
from app.servicos.seguranca import corte_das_sessoes
from app.servicos.visao import visao_de_fora, visoes

LIMITE_DA_FILA = 256
PRAZO_DE_ENVIO = 10
# Conexões abertas sem `sistema.autenticar`. A mesa cheia são 12 jogadores, mestre e telão.
MAXIMO_SEM_LOGIN = 32
# Códigos de fechamento do WebSocket.
SEM_ACESSO = 4401
SOBRECARGA = 1013
FORA_ENCERRADO = 4403
"""O acesso externo acabou: o site recarrega, e o portão diz o motivo."""

log = logging.getLogger(__name__)

type Visao = SessaoMestre | SessaoJogador | SessaoTelao

_COMBATE = {"rodada", "turno_combatente_id", "iniciativa"}


class Conexao:
    def __init__(self, socket: WebSocket, fora: bool = False, convite: str = "") -> None:
        self.socket = socket
        self.fora = fora
        """Veio pelo portão: recebe só a própria ficha e não age na mesa."""
        self.chegada = time.monotonic_ns()
        self.convite = convite
        self.fila: asyncio.Queue[str | None] = asyncio.Queue(LIMITE_DA_FILA)
        self.dono = ""
        """A pessoa que entrou (jogador, mestre ou telão). Fica depois da despedida."""
        self._quem: Identidade | None = None
        self.token_hash: str | None = None
        self.vence_em: datetime | None = None
        self.visao: Visao | None = None
        self.codigo = 1000
        self.escopo = anyio.CancelScope()

    @property
    def quem(self) -> Identidade | None:
        return self._quem

    @quem.setter
    def quem(self, quem: Identidade | None) -> None:
        self._quem = quem
        if quem:
            self.dono = quem.jogador_id or quem.papel.value

    def enviar(self, texto: str) -> None:
        try:
            self.fila.put_nowait(texto)
        except asyncio.QueueFull:
            self.derrubar(SOBRECARGA)

    def derrubar(self, codigo: int) -> None:
        """Fecha já, descartando o que estava na fila."""
        self.codigo = codigo
        self.visao = self.quem = None
        self.escopo.cancel()

    def despedir(self, codigo: int) -> None:
        """Fecha depois de enviar o que já está na fila."""
        self.codigo = codigo
        self.visao = self.quem = None
        try:
            self.fila.put_nowait(None)
        except asyncio.QueueFull:
            self.derrubar(codigo)

    async def escrever(self) -> None:
        """Manda a fila até a despedida, uma falha, o prazo estourar ou `derrubar`."""
        with self.escopo, suppress(Exception):
            while (texto := await self.fila.get()) is not None:
                with anyio.fail_after(PRAZO_DE_ENVIO):
                    await self.socket.send_text(texto)


class Transmissor:
    def __init__(self, app) -> None:
        self.app = app
        self.conexoes: set[Conexao] = set()
        # Começa no relógio para continuar crescendo depois de reiniciar o servidor.
        self._seq = itertools.count(time.time_ns() // 1_000_000)

    def admitir(self, conexao: Conexao) -> None:
        """Conexão nova, ainda sem login. Cheio o teto, sai a que espera há mais tempo: quem é
        da mesa se identifica na hora, e conexões paradas não trancam a porta dele. O Wi-Fi e o
        link externo têm cada um o seu teto."""
        sem_login = [c for c in self.conexoes if c.token_hash is None and c.fora == conexao.fora]
        if len(sem_login) >= MAXIMO_SEM_LOGIN:
            antiga = min(sem_login, key=lambda c: c.chegada)
            # Sai da conta já: o fechamento demora um instante.
            self.conexoes.discard(antiga)
            antiga.derrubar(SOBRECARGA)
        self.conexoes.add(conexao)

    def despedir_de_fora(self, codigo: int) -> None:
        for conexao in [c for c in self.conexoes if c.fora]:
            conexao.despedir(codigo)

    def enviar(self, conexao: Conexao, evento) -> None:
        evento.seq = next(self._seq)
        conexao.enviar(evento.model_dump_json())

    def _despedir_sem_convite(self) -> None:
        """Quem está por fora com um convite que deixou de valer (vencido, trocado ou
        encerrado pelo script) sai antes de receber qualquer coisa, mesmo sem mandar ping."""
        de_fora = [c for c in self.conexoes if c.fora]
        if not de_fora:
            return
        convite = externo.ler_convite(self.app.state.config.data_dir)
        for conexao in de_fora:
            if externo.conferir_convite(convite, conexao.convite) != Acesso.LIBERADO:
                conexao.despedir(FORA_ENCERRADO)

    async def sincronizar(self) -> None:
        """Chamado com a trava de escrita: a ordem das mensagens é a das gravações."""
        self._despedir_sem_convite()
        conectados = [c for c in self.conexoes if c.quem]
        if not conectados:
            return
        try:
            await self._sincronizar(conectados)
        except Exception:
            # Sem saber o que cada um tem, é melhor reconectar e receber tudo.
            for conexao in conectados:
                conexao.derrubar(1011)
            raise

    async def _sincronizar(self, conectados: list[Conexao]) -> None:
        async with self.app.state.sessoes() as db:
            vigentes = select(AcessoDB.token_hash).where(AcessoDB.criado_em > corte_das_sessoes())
            validos = set(await db.scalars(vigentes))
            for conexao in [c for c in conectados if c.token_hash not in validos]:
                # PIN redefinido, jogador removido, link novo do telão, saída ou prazo vencido.
                conexao.despedir(SEM_ACESSO)
                conectados.remove(conexao)
            acervo = acervo_do_app(self.app)
            # Uma conexão pode cair a cada espera, e aí fica sem `quem`: daqui em diante,
            # vale o que foi anotado antes de montar as visões.
            presentes = [(c, c.quem) for c in conectados if c.quem]
            quens = {(q.papel, q.jogador_id): q for c, q in presentes if not c.fora}
            novas = await visoes(db, acervo, list(quens.values()))
            de_fora = {
                jogador_id: await visao_de_fora(db, acervo, quem)
                for jogador_id, quem in {q.jogador_id: q for c, q in presentes if c.fora}.items()
            }
        por_chave = dict(zip(quens, novas, strict=True))
        for conexao, quem in presentes:
            # Caiu enquanto as visões eram montadas.
            if conexao.visao is None:
                continue
            if conexao.fora:
                nova = de_fora[quem.jogador_id]
            else:
                nova = por_chave[quem.papel, quem.jogador_id]
            for evento in diferencas(conexao.visao, nova):
                self.enviar(conexao, evento)
            conexao.visao = nova


def estado_completo(visao: Visao):
    if isinstance(visao, SessaoMestre):
        return ev.EstadoMestre(dados=visao)
    if isinstance(visao, SessaoJogador):
        return ev.EstadoJogador(dados=visao)
    return ev.EstadoTelao(dados=visao)


def _acrescentados(antes: list, depois: list) -> list | None:
    """Os itens novos no fim de um histórico, ou None se algo sumiu do meio (ou do fim)."""
    ids = [item.id for item in depois]
    velhos = {item.id for item in antes}
    novos = [item for item in depois if item.id not in velhos]
    mantidos = [item.id for item in antes if item.id in set(ids)]
    # Só os mais antigos podem sair (a lista é cortada no limite).
    if mantidos != [item.id for item in antes][len(antes) - len(mantidos) :]:
        return None
    if ids != mantidos + [item.id for item in novos]:
        return None
    return novos


def diferencas(antes: Visao, depois: Visao) -> list:
    """Os eventos que levam `antes` a `depois`.

    O que não tem evento próprio (ou que sumiu) vai num `sessao.estado` completo.
    """
    mudou = {
        nome for nome in type(depois).model_fields if getattr(antes, nome) != getattr(depois, nome)
    }
    if not mudou:
        return []
    completo = [estado_completo(depois)]
    mestre = isinstance(depois, SessaoMestre)
    lista = []

    if mudou & _COMBATE:
        combate = {n: getattr(depois, n) for n in _COMBATE}
        lista.append(
            ev.CombateAtualizadoMestre(dados=ev.CombateMestre(**combate))
            if mestre
            else ev.CombateAtualizadoPublico(dados=ev.CombatePublico(**combate))
        )
        mudou -= _COMBATE

    if "grupo" in mudou:
        velhos = {p.id: p for p in antes.grupo}
        if velhos.keys() - {p.id for p in depois.grupo}:
            return completo
        if mestre:
            lista += [
                ev.PersonagemAtualizado(dados=p) for p in depois.grupo if velhos.get(p.id) != p
            ]
        else:
            lista += [
                ev.PersonagemResumoAtualizado(dados=p)
                for p in depois.grupo
                if velhos.get(p.id) != p
            ]
        mudou.remove("grupo")

    if isinstance(depois, SessaoJogador) and "personagem" in mudou:
        if depois.personagem is None:
            return completo
        lista.append(ev.PersonagemAtualizado(dados=depois.personagem))
        mudou.remove("personagem")

    historicos = {
        "rolagens": ev.RolagemRegistradaMestre if mestre else ev.RolagemRegistradaPublica,
        "registro": ev.RegistroAdicionadoMestre if mestre else ev.RegistroAdicionadoPublico,
    }
    for nome, tipo in historicos.items():
        if nome not in mudou:
            continue
        novos = _acrescentados(getattr(antes, nome), getattr(depois, nome))
        if novos is None:
            return completo
        lista += [tipo(dados=item) for item in novos]
        mudou.remove(nome)

    if mudou & {"sala_atual", "sala_atual_id"}:
        lista.append(
            ev.SalaAtualizadaMestre(dados=ev.DadosSala(sala=depois.sala_atual))
            if mestre
            else ev.SalaAtualizadaPublica(dados=ev.DadosSalaPublica(sala=depois.sala_atual))
        )
        mudou -= {"sala_atual", "sala_atual_id"}

    if mestre and "desfazer" in mudou:
        lista.append(ev.DesfazerAtualizado(dados=ev.DadosDesfazivel(acoes=depois.desfazer)))
        mudou.remove("desfazer")

    if not mestre and "imagem_telao" in mudou:
        lista.append(ev.ImagemTelao(dados=ev.DadosImagemTelao(imagem=depois.imagem_telao)))
        mudou.remove("imagem_telao")

    return completo if mudou else lista
