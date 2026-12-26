from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import Banco
from app.schemas.sistema import Saude

VERSAO = "1.0.0"

router = APIRouter(prefix="/api")


@router.get("/health")
async def saude(resposta: Response, sessao: Banco) -> Saude:
    try:
        await sessao.execute(select(1))
        banco = True
    except SQLAlchemyError, OSError:
        banco = False
        resposta.status_code = 503
    return Saude(status="ok" if banco else "erro", banco=banco, versao=VERSAO)
