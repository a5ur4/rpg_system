"""O app FastAPI. Um único processo: o limite de tentativas e o tempo real vivem nele."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api import acesso, criaturas, imagens, jogo, mestre, personagens, saude
from app.api.limites import LimiteDeCorpo, erro_de_validacao
from app.config import Config, obter_config
from app.db.escrita import info_das_sessoes
from app.db.session import criar_engine
from app.realtime import websocket
from app.realtime.transmissao import Transmissor
from app.servicos.acervo import carregar_acervo
from app.servicos.imagens import MAXIMO_BYTES
from app.servicos.rede import endereco_do_site
from app.servicos.seguranca import Limitador, preparar_senha
from app.servicos.visao import sala_de_jogo


@asynccontextmanager
async def _ciclo(app: FastAPI):
    config: Config = app.state.config
    app.state.acervo = await asyncio.to_thread(carregar_acervo, config.content_dir)
    app.state.senha_mestre, aviso = preparar_senha(config)
    print(aviso, flush=True)
    try:
        async with app.state.sessoes() as db:
            codigo = (await sala_de_jogo(db)).codigo
        print(f"Sala {codigo}: {endereco_do_site(config)}/entrar", flush=True)
    except SQLAlchemyError:
        print("Banco sem tabelas: rode `uv run alembic upgrade head`.", flush=True)
    yield
    await app.state.engine.dispose()


def criar_app(config: Config | None = None) -> FastAPI:
    config = config or obter_config()
    app = FastAPI(title="A Cripta do Último Juramento", version=saude.VERSAO, lifespan=_ciclo)
    app.state.config = config
    app.state.engine = criar_engine(config.database_url)
    app.state.transmissor = Transmissor(app)
    app.state.sessoes = async_sessionmaker(
        app.state.engine,
        expire_on_commit=False,
        info=info_das_sessoes(avisar=app.state.transmissor.sincronizar),
    )
    app.state.acervo = None
    app.state.senha_mestre = config.senha_mestre
    app.state.limitador = Limitador()
    app.state.processando = asyncio.Semaphore(2)

    app.add_exception_handler(RequestValidationError, erro_de_validacao)
    # O último a entrar fica por fora: o 413 também precisa dos cabeçalhos de CORS.
    app.add_middleware(
        LimiteDeCorpo, limite=MAXIMO_BYTES + 1024 * 1024, livres=("/api/mestre/backup",)
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=config.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition", "Retry-After"],
    )
    for modulo in (saude, acesso, personagens, imagens, criaturas, jogo, mestre):
        app.include_router(modulo.router)
    app.include_router(websocket.router)
    return app


app = criar_app()
