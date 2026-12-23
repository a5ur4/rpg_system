"""Imprime o JSON Schema de todos os contratos (entrada do gerador de TypeScript).

uv run python -m app.schemas.exportar
"""

import json

from app.schemas.aventura import Aventura
from app.schemas.base import Esquema
from app.schemas.criaturas import Monstro, Npc
from app.schemas.eventos import EventoCliente, EventoJogador, EventoMestre, EventoTelao
from app.schemas.imagem import Imagem
from app.schemas.personagem import Personagem
from app.schemas.regras import (
    Antecedente,
    Arma,
    Armadura,
    Classe,
    Condicao,
    Especie,
    Item,
    Maestria,
    Magia,
    MetodosAtributos,
    Pericia,
    Talento,
    TermoGlossario,
)
from app.schemas.sessao import NovaRolagem
from app.schemas.sistema import Saude


class Contratos(Esquema):
    """Raiz que referencia tudo o que o frontend precisa conhecer."""

    saude: Saude
    especie: Especie
    classe: Classe
    antecedente: Antecedente
    talento: Talento
    pericia: Pericia
    magia: Magia
    arma: Arma
    armadura: Armadura
    item: Item
    condicao: Condicao
    maestria: Maestria
    termo_glossario: TermoGlossario
    metodos_atributos: MetodosAtributos
    personagem: Personagem
    monstro: Monstro
    npc: Npc
    aventura: Aventura
    imagem: Imagem
    nova_rolagem: NovaRolagem
    evento_mestre: EventoMestre
    evento_jogador: EventoJogador
    evento_telao: EventoTelao
    evento_cliente: EventoCliente


def esquema_json() -> dict:
    return Contratos.model_json_schema(mode="serialization")


if __name__ == "__main__":
    print(json.dumps(esquema_json(), ensure_ascii=False, sort_keys=True))
