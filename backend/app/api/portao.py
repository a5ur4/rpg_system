"""O que vem de fora, pelo portão: a segunda tranca (a primeira é o próprio portão).

Um pedido é "de fora" quando traz o cabeçalho com a marca do portão. O portão a põe em tudo o
que encaminha, por cima do que o navegador mandar; no Wi-Fi ninguém a conhece, e um valor
errado é recusado. Por fora, só passa o que está em `LIBERADAS`: rota nova fica bloqueada até
entrar na lista (aqui e em `portao/nginx.conf.template`).
"""

import hmac
import re
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, FastAPI
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.realtime.transmissao import FORA_ENCERRADO
from app.schemas.sessao import SituacaoSessao
from app.servicos import externo
from app.servicos.externo import Acesso
from app.servicos.visao import sala_de_jogo

MARCA = "x-cripta-portao"
IP = "x-cripta-ip"
MOTIVO = "X-Cripta-Fora"
"""Diz ao site por que o pedido de fora foi recusado, para ele recarregar a página."""

_ID = r"[a-z0-9-]+"
# Método e caminho. Nada de GET em `/api/personagens/{id}`: casaria também com `/grupo`.
LIBERADAS = [
    ("POST", r"/api/acesso/jogador"),
    ("GET", r"/api/acesso"),
    ("DELETE", r"/api/acesso"),
    ("GET", r"/api/regras"),
    ("GET", r"/api/personagens/prontos"),
    ("POST", r"/api/personagens/previa"),
    ("POST", r"/api/personagens"),
    ("PUT", rf"/api/personagens/{_ID}"),
    ("DELETE", rf"/api/personagens/{_ID}"),
    ("POST", rf"/api/personagens/{_ID}/finalizar"),
    ("POST", rf"/api/personagens/{_ID}/retrato"),
    ("GET", rf"/api/imagens/{_ID}/arquivo"),
]
# Estas conferem o convite por conta própria: são o caminho para tê-lo.
DO_CONVITE = [
    ("GET", r"/api/externo/conferir"),
    ("POST", r"/api/externo/convite"),
]

MENSAGENS = {
    Acesso.MESA_COMECOU: (403, "A mesa começou: use o Wi-Fi."),
    Acesso.SEM_CONVITE: (401, "O convite não vale mais. Peça um link novo ao mestre."),
}


@dataclass(frozen=True)
class DeFora:
    """Um pedido que veio pelo portão."""

    ip: str


def de_fora(conexao: HTTPConnection) -> DeFora | None:
    return getattr(conexao.state, "fora", None)


Fora = Annotated[DeFora | None, Depends(de_fora)]


def _na_lista(lista: list[tuple[str, str]], metodo: str, caminho: str) -> bool:
    return any(m == metodo and re.fullmatch(c, caminho) for m, c in lista)


async def situacao_do_convite(app: FastAPI, segredo: str) -> Acesso:
    """O que o convite vale agora, com a mesa levada em conta."""
    data_dir = app.state.config.data_dir
    acesso = externo.conferir_convite(externo.ler_convite(data_dir), segredo)
    if acesso != Acesso.LIBERADO:
        return acesso
    async with app.state.sessoes() as db:
        if (await sala_de_jogo(db)).situacao == SituacaoSessao.PREPARACAO:
            return acesso
    await encerrar_de_fora(app, Acesso.MESA_COMECOU)
    return Acesso.MESA_COMECOU


async def encerrar_de_fora(app: FastAPI, motivo: str) -> None:
    """Encerra o convite e derruba quem está conectado por fora. O Wi-Fi segue igual."""
    externo.encerrar(app.state.config.data_dir, motivo)
    app.state.transmissor.despedir_de_fora(FORA_ENCERRADO)


async def encerrar_se_a_mesa_comecou(app: FastAPI) -> None:
    """Depois de cada gravação: começar a sessão encerra o acesso externo na hora."""
    convite = externo.ler_convite(app.state.config.data_dir)
    if convite is None or convite.encerrado:
        return
    async with app.state.sessoes() as db:
        if (await sala_de_jogo(db)).situacao == SituacaoSessao.PREPARACAO:
            return
    await encerrar_de_fora(app, Acesso.MESA_COMECOU)


def recusa(acesso: Acesso) -> JSONResponse:
    status, mensagem = MENSAGENS[acesso]
    return JSONResponse({"detail": mensagem}, status, headers={MOTIVO: acesso.value})


class Portao:
    """Middleware por fora de tudo. No Wi-Fi (sem a marca) não faz nada."""

    def __init__(self, app: ASGIApp, dono: FastAPI) -> None:
        self.app = app
        self.dono = dono

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        conexao = HTTPConnection(scope)
        marcas = conexao.headers.getlist(MARCA)
        if not marcas:
            return await self.app(scope, receive, send)

        certa = externo.ler_marca(self.dono.state.config.data_dir)
        if certa is None or len(marcas) != 1:
            return await self._recusar(scope, receive, send, 403)
        if not hmac.compare_digest(marcas[0].encode(), certa.encode()):
            return await self._recusar(scope, receive, send, 403)
        scope.setdefault("state", {})["fora"] = DeFora(ip=conexao.headers.get(IP, "?")[:64])

        # O WebSocket confere o convite e a origem ao conectar (ver `realtime/websocket.py`).
        if scope["type"] == "websocket":
            if scope["path"] != "/ws":
                return await self._recusar(scope, receive, send, 404)
            return await self.app(scope, receive, send)

        metodo, caminho = scope["method"], scope["path"]
        do_convite = _na_lista(DO_CONVITE, metodo, caminho)
        if not do_convite and not _na_lista(LIBERADAS, metodo, caminho):
            return await self._recusar(scope, receive, send, 404)
        convite = externo.ler_convite(self.dono.state.config.data_dir)
        # Só a origem exata do link, para ler ou gravar. O navegador não manda `Origin` num GET
        # da própria página; para gravar, ele é obrigatório.
        origem = conexao.headers.get("origin")
        estranha = convite is None or origem != convite.origem
        le = metodo in ("GET", "HEAD")
        # Sem convite nenhum, a leitura segue e é recusada logo abaixo, com o motivo.
        if estranha and (not le or (origem is not None and convite is not None)):
            return await self._recusar(scope, receive, send, 403)
        if not do_convite:
            segredo = conexao.cookies.get(externo.COOKIE_CONVITE, "")
            acesso = await situacao_do_convite(self.dono, segredo)
            if acesso != Acesso.LIBERADO:
                return await recusa(acesso)(scope, receive, send)
        await self.app(scope, receive, send)

    async def _recusar(self, scope: Scope, receive: Receive, send: Send, status: int) -> None:
        if scope["type"] == "websocket":
            # Fechar antes de aceitar: o navegador recebe 403.
            await receive()
            return await send({"type": "websocket.close", "code": 1008})
        detalhe = "Não encontrado." if status == 404 else "Pedido recusado."
        await JSONResponse({"detail": detalhe}, status)(scope, receive, send)
