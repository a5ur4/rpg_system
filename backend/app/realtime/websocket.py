"""WebSocket em `/ws`: entrada, ações da mesa e o tempo real.

O navegador não manda cabeçalhos num WebSocket, e token no endereço iria para os logs.
Por isso a conexão começa anônima (só `sistema.*`) e se identifica na primeira mensagem,
`sistema.autenticar`. O estado só sai depois disso.
"""

import json
import logging
import math
import re
from contextlib import suppress
from datetime import UTC, datetime

import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import buscar_acesso, identificar
from app.api.limites import NUL, tem_nul
from app.api.portao import de_fora, situacao_do_convite
from app.db.escrita import escrita
from app.models import AcessoDB
from app.realtime.acoes import SemAcesso, executar
from app.realtime.recibos import DESCARTADA
from app.realtime.transmissao import (
    FORA_ENCERRADO,
    SEM_ACESSO,
    Conexao,
    Transmissor,
    acervo_do_app,
    estado_completo,
)
from app.schemas import eventos as ev
from app.schemas.acoes import Autenticar, Conferir, EventoCliente, Ping
from app.schemas.api import Papel
from app.servicos import externo
from app.servicos.externo import COOKIE_CONVITE, Acesso
from app.servicos.regras_mesa import Recusa
from app.servicos.seguranca import VALIDADE_DA_SESSAO
from app.servicos.visao import visao_de_fora, visoes

router = APIRouter()
log = logging.getLogger(__name__)
CLIENTE = TypeAdapter(EventoCliente)
# Folga de várias vezes para a maior ação da mesa. O `--ws-max-size` de quem sobe o uvicorn
# é o mesmo número: assim o que passa disso nem chega à memória do app.
MAIOR_MENSAGEM = 64 * 1024
MAIOR_MENSAGEM_DE_FORA = 4096
# Segundos para mandar `sistema.autenticar`. O site manda assim que a conexão abre.
PRAZO_PARA_ENTRAR = 10
SO_NO_DIA = "Por este link só dá para montar a ficha. O jogo é no dia, pelo Wi-Fi."


@router.websocket("/ws")
async def conectar(socket: WebSocket) -> None:
    # O middleware de CORS não vale para WebSocket; a origem é conferida aqui.
    origem = socket.headers.get("origin")
    fora = de_fora(socket)
    segredo = socket.cookies.get(COOKIE_CONVITE, "") if fora else ""
    if fora:
        # Só o endereço exato do link.
        convite = externo.ler_convite(socket.app.state.config.data_dir)
        aceita = convite is not None and origem == convite.origem
    else:
        aceita = not origem or re.fullmatch(socket.app.state.config.cors_origin_regex, origem)
    if not aceita:
        await socket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await socket.accept()
    if fora and await situacao_do_convite(socket.app, segredo) != Acesso.LIBERADO:
        await socket.close(FORA_ENCERRADO)
        return
    transmissor: Transmissor = socket.app.state.transmissor
    conexao = Conexao(socket, fora=fora is not None, convite=segredo)
    transmissor.admitir(conexao)
    transmissor.enviar(
        conexao,
        ev.Conectado(
            dados=ev.DadosConectado(
                mensagem="Conectado à cripta.",
                servidor_em=datetime.now(UTC),
                instancia=socket.app.state.recibos.instancia,
            )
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
    prazo = anyio.current_time() + PRAZO_PARA_ENTRAR
    with suppress(WebSocketDisconnect):
        while True:
            # Sem login há prazo, que o ping não renova.
            limite = prazo if conexao.token_hash is None else math.inf
            mensagem = None
            with anyio.CancelScope(deadline=limite):
                # `receive_text` quebra com frame binário, que não traz "text".
                mensagem = await socket.receive()
            # O relógio também vale para quem não para de mandar: ler o que já chegou não dá
            # vez ao cancelamento.
            if mensagem is None or anyio.current_time() >= limite:
                conexao.despedir(status.WS_1008_POLICY_VIOLATION)
                return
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
    if len(texto) > (MAIOR_MENSAGEM_DE_FORA if conexao.fora else MAIOR_MENSAGEM):
        _erro(app, conexao, "Mensagem grande demais.")
        return
    try:
        acao = CLIENTE.validate_json(texto)
    except ValidationError as erro:
        _recusar_mensagem(app, conexao, texto, erro)
        return
    if tem_nul(acao.model_dump()):
        _erro(app, conexao, NUL, acao.ref if acao.ref and acao.ref.isprintable() else None)
        return
    # O convite pode ter vencido ou sido trocado com a conexão aberta: o ping confere.
    if conexao.fora and isinstance(acao, Ping | Autenticar):
        if await situacao_do_convite(app, conexao.convite) != Acesso.LIBERADO:
            conexao.despedir(FORA_ENCERRADO)
            return
    # A sessão pode vencer com a conexão aberta: o ping confere.
    if conexao.vence_em and datetime.now(UTC) >= conexao.vence_em:
        _erro(app, conexao, "Entre de novo.", acao.ref)
        conexao.despedir(SEM_ACESSO)
        return
    if isinstance(acao, Ping):
        transmissor.enviar(conexao, ev.Pong())
        return
    if conexao.fora and not isinstance(acao, Autenticar | Conferir):
        _erro(app, conexao, SO_NO_DIA, acao.ref)
        return
    recibo = None
    try:
        if isinstance(acao, Autenticar):
            if not await _autenticar(app, conexao, acao.dados.token, acao.ref):
                return
        elif conexao.token_hash is None:
            _erro(app, conexao, "Entre primeiro: mande sistema.autenticar.", acao.ref)
            return
        elif isinstance(acao, Conferir):
            await _conferir(app, conexao, acao)
        else:
            if acao.ref:
                recibo = app.state.recibos.abrir(conexao.dono, conexao.token_hash, acao.ref)
                if recibo is None:
                    _erro(app, conexao, DESCARTADA, acao.ref)
                    return
            await executar(app.state.sessoes, acervo_do_app(app), conexao.token_hash, acao)
    except SemAcesso as recusa:
        _falhar(app, conexao, recibo, str(recusa), acao.ref)
        conexao.despedir(SEM_ACESSO)
    except Recusa as recusa:
        _falhar(app, conexao, recibo, str(recusa), acao.ref)
    except Exception:
        log.exception("Falha ao executar %s", acao.tipo)
        _falhar(app, conexao, recibo, "Não deu para concluir a ação.", acao.ref)
    else:
        if recibo:
            recibo.fechar()
        transmissor.enviar(conexao, ev.AcaoConfirmada(dados=ev.DadosConfirmada(ref=acao.ref)))


def _falhar(app, conexao: Conexao, recibo, mensagem: str, ref: str | None) -> None:
    if recibo:
        recibo.fechar(mensagem)
    _erro(app, conexao, mensagem, ref)


async def _conferir(app, conexao: Conexao, pedido: Conferir) -> None:
    """Diz se a ação entrou. Espera a que ainda estiver sendo gravada."""
    ref, aplicada, mensagem = pedido.dados.ref, None, None
    if pedido.dados.instancia == app.state.recibos.instancia:
        recibo = await app.state.recibos.conferir(conexao.dono, conexao.token_hash, ref)
        aplicada = recibo.aplicada
        mensagem = None if recibo.mensagem == DESCARTADA else recibo.mensagem
    dados = ev.DadosConferida(ref=ref, aplicada=aplicada, mensagem=mensagem)
    app.state.transmissor.enviar(conexao, ev.AcaoConferida(dados=dados))


async def _acesso_para_entrar(
    app, conexao: Conexao, db: AsyncSession, token: str
) -> AcessoDB | None:
    """A sessão deste token, se ele vale por esta conexão."""
    acesso = await buscar_acesso(db, token, app.state.senha_mestre)
    # Pelo link externo, token de mestre ou de telão não vale.
    if acesso and conexao.fora and acesso.papel != Papel.JOGADOR:
        return None
    return acesso


def _recusar_entrada(app, conexao: Conexao, ref: str | None) -> None:
    conexao.token_hash = None
    _erro(app, conexao, "Entre de novo.", ref)
    conexao.despedir(SEM_ACESSO)


async def _autenticar(app, conexao: Conexao, token: str, ref: str | None) -> bool:
    """Identifica a conexão e manda o estado completo do papel dela."""
    transmissor: Transmissor = app.state.transmissor
    async with app.state.sessoes() as db:
        # Recusado antes da trava: um token errado não entra na fila das ações da mesa.
        if not await _acesso_para_entrar(app, conexao, db, token):
            _recusar_entrada(app, conexao, ref)
            return False
        # Com a trava, nenhuma mudança escapa entre montar o estado e passar a receber.
        async with escrita(db, so_leitura=True):
            # Durante a espera, o token pode ter sido revogado, e o convite, encerrado.
            acesso = await _acesso_para_entrar(app, conexao, db, token)
            if not acesso:
                _recusar_entrada(app, conexao, ref)
                return False
            if conexao.fora and await situacao_do_convite(app, conexao.convite) != Acesso.LIBERADO:
                conexao.despedir(FORA_ENCERRADO)
                return False
            quem = await identificar(db, acesso)
            if conexao.fora:
                visao = await visao_de_fora(db, acervo_do_app(app), quem)
            else:
                [visao] = await visoes(db, acervo_do_app(app), [quem])
            conexao.quem, conexao.token_hash, conexao.visao = quem, acesso.token_hash, visao
            conexao.vence_em = acesso.criado_em + VALIDADE_DA_SESSAO
            transmissor.enviar(conexao, estado_completo(visao))
    return True
