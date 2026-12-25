"""O app FastAPI. Um único processo: o limite de tentativas e o tempo real vivem nele."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api import acesso, criaturas, externo, imagens, jogo, mestre, personagens, saude
from app.api.limites import BACKUP, LimiteDeCorpo, erro_de_validacao, recusar_nul
from app.api.portao import MOTIVO, Portao, encerrar_se_a_mesa_comecou
from app.config import Config, obter_config
from app.db.escrita import escrita, info_das_sessoes
from app.db.session import criar_engine
from app.realtime import websocket
from app.realtime.recibos import Recibos
from app.realtime.transmissao import Transmissor
from app.servicos.acervo import acervo_do_app, carregar_acervo
from app.servicos.conferencia import EstadoInvalido, conferir
from app.servicos.imagens import MAXIMO_BYTES
from app.servicos.nomes import arrumar_nomes
from app.servicos.recalculo import recalcular_fichas
from app.servicos.rede import endereco_do_site
from app.servicos.seguranca import Limitador, preparar_senha
from app.servicos.visao import sala_de_jogo

log = logging.getLogger(__name__)


async def _depois_de_gravar(app: FastAPI) -> None:
    try:
        # Antes de transmitir: quem está por fora não vê a sessão começar.
        await encerrar_se_a_mesa_comecou(app)
    except Exception:
        log.exception("Falha ao encerrar o acesso externo")
    await app.state.transmissor.sincronizar()


async def _gravacao_recusada(request: Request, erro: EstadoInvalido) -> JSONResponse:
    return JSONResponse({"detail": str(erro)}, status_code=422)


@asynccontextmanager
async def _ciclo(app: FastAPI):
    config: Config = app.state.config
    app.state.acervo = await asyncio.to_thread(carregar_acervo, config.content_dir)
    app.state.senha_mestre, aviso = preparar_senha(config)
    print(aviso, flush=True)
    try:
        async with app.state.sessoes() as db:
            codigo = (await sala_de_jogo(db)).codigo
            async with escrita(db):
                if mudados := await arrumar_nomes(db):
                    await db.commit()
                    print(f"Nomes de jogadores limpos: {', '.join(mudados)}", flush=True)
            # Regras atualizadas entre uma execução e outra chegam às fichas já salvas.
            await recalcular_fichas(db, app.state.acervo)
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
        info=info_das_sessoes(
            avisar=lambda: _depois_de_gravar(app),
            conferir=lambda db: conferir(db, acervo_do_app(app)),
        ),
    )
    app.state.acervo = None
    app.state.senha_mestre = config.senha_mestre
    app.state.limitador = Limitador()
    # Os acessos abertos pelo link externo, por jogador (só desde que o app subiu).
    app.state.acessos_de_fora = {}
    app.state.recibos = Recibos()
    app.state.processando = asyncio.Semaphore(2)

    app.add_exception_handler(RequestValidationError, erro_de_validacao)
    app.add_exception_handler(EstadoInvalido, _gravacao_recusada)
    # O último a entrar fica por fora: o 413 também precisa dos cabeçalhos de CORS.
    app.add_middleware(LimiteDeCorpo, limite=MAXIMO_BYTES + 1024 * 1024, livres=(BACKUP,))
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=config.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition", "Retry-After", mestre.SEM_ARQUIVO, MOTIVO],
    )
    # Por fora de todos: o que vem do portão e não está liberado nem chega ao resto.
    app.add_middleware(Portao, dono=app)
    for modulo in (saude, acesso, personagens, imagens, criaturas, jogo, mestre, externo):
        app.include_router(modulo.router, dependencies=[Depends(recusar_nul)])
    app.include_router(mestre.telao, dependencies=[Depends(recusar_nul)])
    app.include_router(websocket.router)
    return app


app = criar_app()
