"""WebSocket em `/ws`: entrada, ações da mesa e o tempo real.

O navegador não manda cabeçalhos num WebSocket, e token no endereço iria para os logs.
Por isso a conexão começa anônima (só `sistema.*`) e se identifica na primeira mensagem,
`sistema.autenticar`. O estado só sai depois disso.
"""

import json
import logging
import re
from contextlib import suppress
from datetime import UTC, datetime

import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import TypeAdapter, ValidationError

from app.api.deps import identificar
from app.db.escrita import escrita
from app.realtime.acoes import SemAcesso, executar
from app.realtime.transmissao import (
    SEM_ACESSO,
    Conexao,
    Transmissor,
    acervo_do_app,
    estado_completo,
)
from app.schemas import eventos as ev
from app.schemas.acoes import Autenticar, EventoCliente, Ping
from app.servicos.regras_mesa import Recusa
from app.servicos.seguranca import hash_token
from app.servicos.visao import visoes

router = APIRouter()
log = logging.getLogger(__name__)
CLIENTE = TypeAdapter(EventoCliente)


@router.websocket("/ws")
async def conectar(socket: WebSocket) -> None:
    # O middleware de CORS não vale para WebSocket; a origem é conferida aqui.
    origem = socket.headers.get("origin")
    if origem and not re.fullmatch(socket.app.state.config.cors_origin_regex, origem):
        await socket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await socket.accept()
    transmissor: Transmissor = socket.app.state.transmissor
    conexao = Conexao(socket)
    transmissor.conexoes.add(conexao)
    transmissor.enviar(
        conexao,
        ev.Conectado(
            dados=ev.DadosConectado(mensagem="Conectado à cripta.", servidor_em=datetime.now(UTC))
        ),
    )
    try:
        # Quem terminar primeiro (leitura ou envio) encerra o outro.
        async with anyio.create_task_group() as tarefas:

            async def rodar(funcao, *argumentos) -> None:
                await funcao(*argumentos)
                tarefas.cancel_scope.cancel()

            tarefas.start_soon(rodar, conexao.escrever)
            tarefas.start_soon(rodar, _ler, socket, conexao)
    finally:
        transmissor.conexoes.discard(conexao)
        # O outro lado pode já ter ido embora, ou não estar lendo.
        with anyio.move_on_after(1), suppress(Exception):
            await socket.close(conexao.codigo)


async def _ler(socket: WebSocket, conexao: Conexao) -> None:
    with suppress(WebSocketDisconnect):
        while True:
            # `receive_text` quebra com frame binário, que não traz "text".
            mensagem = await socket.receive()
            if mensagem["type"] == "websocket.disconnect":
                return
            # Uma ação começada vai até o fim, mesmo que a conexão caia no meio.
            with anyio.CancelScope(shield=True):
                await _tratar(socket.app, conexao, mensagem.get("text") or "")


def _erro(app, conexao: Conexao, mensagem: str, ref: str | None = None) -> None:
    app.state.transmissor.enviar(conexao, ev.Erro(dados=ev.DadosErro(mensagem=mensagem, ref=ref)))


def _recusar_mensagem(app, conexao: Conexao, texto: str, erro: ValidationError) -> None:
    try:
        ref = json.loads(texto).get("ref")
    except ValueError, AttributeError, RecursionError:
        ref = None
    primeiro = erro.errors()[0]
    if primeiro["type"] in ("json_invalid", "union_tag_invalid", "union_tag_not_found"):
        mensagem = "Mensagem não reconhecida."
    else:
        campo = ".".join(str(parte) for parte in primeiro["loc"][1:])
        mensagem = f"Dados inválidos em {campo or 'mensagem'}."
    # O `json` da stdlib aceita surrogate solto, que depois não serializa na resposta.
    _erro(app, conexao, mensagem, ref if isinstance(ref, str) and ref.isprintable() else None)


async def _tratar(app, conexao: Conexao, texto: str) -> None:
    transmissor: Transmissor = app.state.transmissor
    try:
        acao = CLIENTE.validate_json(texto)
    except ValidationError as erro:
        _recusar_mensagem(app, conexao, texto, erro)
        return
    if isinstance(acao, Ping):
        transmissor.enviar(conexao, ev.Pong())
        return
    try:
        if isinstance(acao, Autenticar):
            if not await _autenticar(app, conexao, acao.dados.token):
                return
        elif conexao.token_hash is None:
            _erro(app, conexao, "Entre primeiro: mande sistema.autenticar.", acao.ref)
            return
        else:
            await executar(app.state.sessoes, acervo_do_app(app), conexao.token_hash, acao)
    except SemAcesso as recusa:
        _erro(app, conexao, str(recusa), acao.ref)
        conexao.despedir(SEM_ACESSO)
    except Recusa as recusa:
        _erro(app, conexao, str(recusa), acao.ref)
    except Exception:
        log.exception("Falha ao executar %s", acao.tipo)
        _erro(app, conexao, "Não deu para concluir a ação.", acao.ref)
    else:
        transmissor.enviar(conexao, ev.AcaoConfirmada(dados=ev.DadosConfirmada(ref=acao.ref)))


async def _autenticar(app, conexao: Conexao, token: str) -> bool:
    """Identifica a conexão e manda o estado completo do papel dela."""
    transmissor: Transmissor = app.state.transmissor
    async with app.state.sessoes() as db:
        # Com a trava, nenhuma mudança escapa entre montar o estado e passar a receber.
        async with escrita(db):
            quem = await identificar(db, token)
            if quem is None:
                conexao.token_hash = None
                _erro(app, conexao, "Entre de novo.")
                conexao.despedir(SEM_ACESSO)
                return False
            [visao] = await visoes(db, acervo_do_app(app), [quem])
            conexao.quem, conexao.token_hash, conexao.visao = quem, hash_token(token), visao
            transmissor.enviar(conexao, estado_completo(visao))
    return True
