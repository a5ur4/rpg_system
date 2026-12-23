from typing import Literal

from app.schemas.base import Esquema


class Saude(Esquema):
    status: Literal["ok", "erro"]
    banco: bool
    versao: str
