"""WebSocket em `/ws`. Por enquanto só saudação e ping/pong.

Sem autenticação ainda: nada além de mensagens de sistema pode sair daqui.
"""

import re
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError

from app.config import obter_config
from app.schemas.eventos import Conectado, DadosConectado, DadosErro, Erro, Ping, Pong

router = APIRouter()


@router.websocket("/ws")
async def conectar(socket: WebSocket) -> None:
    # O middleware de CORS não vale para WebSocket; a origem é conferida aqui.
    origem = socket.headers.get("origin")
    if origem and not re.fullmatch(obter_config().cors_origin_regex, origem):
        await socket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await socket.accept()
    boas_vindas = Conectado(
        dados=DadosConectado(mensagem="Conectado à cripta.", servidor_em=datetime.now(UTC))
    )
    try:
        await socket.send_text(boas_vindas.model_dump_json())
        while True:
            # `receive_text` quebra com frame binário, que não traz "text".
            mensagem = await socket.receive()
            if mensagem["type"] == "websocket.disconnect":
                break
            try:
                Ping.model_validate_json(mensagem.get("text") or "")
                resposta: Pong | Erro = Pong()
            except ValidationError:
                resposta = Erro(dados=DadosErro(mensagem="Mensagem não reconhecida."))
            await socket.send_text(resposta.model_dump_json())
    except WebSocketDisconnect:
        pass
