from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import saude
from app.config import obter_config
from app.realtime import websocket


def criar_app() -> FastAPI:
    app = FastAPI(title="A Cripta do Último Juramento", version=saude.VERSAO)
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=obter_config().cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(saude.router)
    app.include_router(websocket.router)
    return app


app = criar_app()
