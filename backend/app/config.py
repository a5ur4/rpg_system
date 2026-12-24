"""Configuração lida do ambiente e do `.env` na raiz do repositório."""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]

# Origens aceitas: a própria máquina, faixas de IP privadas e nomes `.local`.
ORIGEM_REDE_LOCAL = (
    r"^https?://("
    r"localhost|127\.0\.0\.1|"
    r"10(\.\d{1,3}){3}|"
    r"192\.168(\.\d{1,3}){2}|"
    r"172\.(1[6-9]|2\d|3[01])(\.\d{1,3}){2}|"
    r"[a-zA-Z0-9-]+\.local"
    r")(:\d+)?$"
)


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", env_ignore_empty=True, extra="ignore")

    database_url: str = f"sqlite+aiosqlite:///{RAIZ / 'data' / 'cripta.db'}"
    content_dir: Path = RAIZ / "content"
    cors_origin_regex: str = ORIGEM_REDE_LOCAL
    # IP ou nome deste computador na rede, para CORS, QR code e links. Um contêiner não
    # o descobre sozinho: quem preenche é `scripts/endereco-lan.sh`.
    endereco_lan: str = ""
    # Banco padrão, imagens enviadas e senha gerada ficam aqui.
    data_dir: Path = RAIZ / "data"
    # Vazia: o servidor gera uma, mostra no terminal e a grava (ver `preparar_senha`).
    senha_mestre: str = ""
    arquivo_env: Path = RAIZ / ".env"
    porta_web: int = 3000

    @model_validator(mode="after")
    def _aceitar_endereco_lan(self) -> Config:
        if self.endereco_lan:
            origem = rf"https?://{re.escape(self.endereco_lan)}(:\d+)?"
            self.cors_origin_regex = f"(?:{self.cors_origin_regex})|{origem}"
        return self


@lru_cache
def obter_config() -> Config:
    return Config()
