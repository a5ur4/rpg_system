"""Limite do corpo dos pedidos e erros de validação em português."""

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

MENSAGENS = {
    "missing": "é obrigatório",
    "extra_forbidden": "é um campo desconhecido",
    "greater_than_equal": "deve ser no mínimo {ge}",
    "less_than_equal": "deve ser no máximo {le}",
    "string_too_short": "está vazio ou curto demais",
    "string_too_long": "é longo demais",
    "texto_longo": "{onde} passa de {maximo} caracteres",
    "lista_longa": "{onde} passa de {maximo} itens",
    "string_pattern_mismatch": "está num formato inválido",
    "enum": "deve ser um destes: {expected}",
    "json_invalid": "não é um JSON válido",
}
GRANDE = "O pedido é grande demais."


async def erro_de_validacao(request: Request, erro: RequestValidationError) -> JSONResponse:
    partes = []
    for item in erro.errors():
        campo = ".".join(str(p) for p in item["loc"] if p != "body") or "pedido"
        modelo = MENSAGENS.get(item["type"], "tem um valor inválido")
        partes.append(f"{campo}: {modelo.format_map(item.get('ctx', {}))}")
    return JSONResponse({"detail": f"Pedido inválido: {'; '.join(partes)}."}, status_code=422)


class LimiteDeCorpo:
    """Recusa com 413 o corpo acima de `limite`, antes de o FastAPI gravá-lo em disco."""

    def __init__(self, app: ASGIApp, limite: int, livres: tuple[str, ...] = ()) -> None:
        self.app = app
        self.limite = limite
        self.livres = livres
        """Caminhos que controlam o próprio tamanho."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in self.livres:
            return await self.app(scope, receive, send)
        declarado = dict(scope["headers"]).get(b"content-length", b"0")
        if declarado.isdigit() and int(declarado) > self.limite:
            resposta = JSONResponse({"detail": GRANDE}, status_code=413)
            return await resposta(scope, receive, send)
        total = 0

        async def contar():
            nonlocal total
            mensagem = await receive()
            total += len(mensagem.get("body", b""))
            if total > self.limite:
                raise HTTPException(413, GRANDE)
            return mensagem

        await self.app(scope, contar, send)
