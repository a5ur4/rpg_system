"""O convite do link externo. Só responde a quem vem pelo portão."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response

from app.api.portao import DeFora, Fora, recusa, situacao_do_convite
from app.schemas.api import EntradaConvite
from app.servicos import externo
from app.servicos.externo import COOKIE_CONVITE, Acesso

router = APIRouter(prefix="/api/externo", tags=["acesso externo"])


def _so_de_fora(fora: Fora) -> DeFora:
    # No Wi-Fi a rota não existe.
    if fora is None:
        raise HTTPException(404, "Não encontrado.")
    return fora


@router.get("/conferir", status_code=204, response_model=None)
async def conferir(request: Request, fora: Fora) -> Response:
    """O portão pergunta aqui antes de entregar cada página, arquivo ou rota."""
    _so_de_fora(fora)
    segredo = request.cookies.get(COOKIE_CONVITE, "")
    acesso = await situacao_do_convite(request.app, segredo)
    return Response(status_code=204) if acesso == Acesso.LIBERADO else recusa(acesso)


@router.post("/convite", status_code=204, response_model=None)
async def aceitar(corpo: EntradaConvite, request: Request, fora: Fora) -> Response:
    """Troca o segredo do link por um cookie, para ele sair da barra de endereço."""
    ip = _so_de_fora(fora).ip
    limitador = request.app.state.limitador
    chave = f"fora-convite:{ip}"
    if espera := limitador.tentar(chave, 20):
        raise HTTPException(
            429,
            "Muitas tentativas. Espere alguns minutos.",
            headers={"Retry-After": str(int(espera) + 1)},
        )
    acesso = await situacao_do_convite(request.app, corpo.convite)
    if acesso != Acesso.LIBERADO:
        return recusa(acesso)
    limitador.acertou(chave)
    # Lido de novo: o arquivo pode ter sido apagado enquanto a mesa era consultada.
    convite = externo.ler_convite(request.app.state.config.data_dir)
    if convite is None:
        return recusa(Acesso.SEM_CONVITE)
    resposta = Response(status_code=204)
    resposta.set_cookie(
        COOKIE_CONVITE,
        corpo.convite,
        max_age=max(1, int((convite.expira_em - datetime.now(UTC)).total_seconds())),
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return resposta
