from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import obter_sessao
from app.schemas.sistema import Saude

VERSAO = "0.1.0"

router = APIRouter(prefix="/api")


@router.get("/health")
async def saude(
    resposta: Response, sessao: Annotated[AsyncSession, Depends(obter_sessao)]
) -> Saude:
    try:
        await sessao.execute(select(1))
        banco = True
    except SQLAlchemyError, OSError:
        banco = False
        resposta.status_code = 503
    return Saude(status="ok" if banco else "erro", banco=banco, versao=VERSAO)
