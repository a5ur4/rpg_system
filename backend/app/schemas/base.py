"""Tipos comuns a todos os contratos."""

import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel


def tem_texto(texto: str) -> bool:
    """Há algo que apareça na tela? Espaços e invisíveis (ex.: U+200B) não contam."""
    return any(unicodedata.category(c)[0] in "LNPS" for c in texto)


class Esquema(BaseModel):
    """Base dos contratos: campos em snake_case no Python e camelCase no JSON."""

    model_config = ConfigDict(
        extra="forbid",
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
        json_schema_serialization_defaults_required=True,
    )


@dataclass(frozen=True)
class Ref:
    """Marca um id que precisa existir em uma das coleções de `content/`."""

    colecoes: tuple[str, ...]


type Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]
type Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
type PaginaSrd = Annotated[int, Field(ge=1, le=364)]
type Dados = Annotated[
    str, StringConstraints(pattern=r"^([0-9]+|[0-9]+d(4|6|8|10|12|20|100)([+-][0-9]+)?)$")
]
"""Expressão de dados: "1d8", "2d4+2" ou um valor fixo como "1"."""

type IdEspecie = Annotated[Id, Ref(("especies",))]
type IdClasse = Annotated[Id, Ref(("classes",))]
type IdAntecedente = Annotated[Id, Ref(("antecedentes",))]
type IdTalento = Annotated[Id, Ref(("talentos",))]
type IdPericia = Annotated[Id, Ref(("pericias",))]
type IdMagia = Annotated[Id, Ref(("magias",))]
type IdArma = Annotated[Id, Ref(("armas",))]
type IdEquipamento = Annotated[Id, Ref(("itens", "armas", "armaduras"))]
type IdCondicao = Annotated[Id, Ref(("condicoes",))]
type IdMaestria = Annotated[Id, Ref(("maestrias",))]
type IdMonstro = Annotated[Id, Ref(("monstros",))]
type IdNpc = Annotated[Id, Ref(("npcs",))]
type IdSala = Annotated[Id, Ref(("salas",))]
type IdPista = Annotated[Id, Ref(("pistas",))]
type IdImagem = Annotated[Id, Ref(("imagens",))]


class Atributo(StrEnum):
    FORCA = "forca"
    DESTREZA = "destreza"
    CONSTITUICAO = "constituicao"
    INTELIGENCIA = "inteligencia"
    SABEDORIA = "sabedoria"
    CARISMA = "carisma"


class Dado(StrEnum):
    D4 = "d4"
    D6 = "d6"
    D8 = "d8"
    D10 = "d10"
    D12 = "d12"
    D20 = "d20"
    D100 = "d100"

    @property
    def faces(self) -> int:
        return int(self.value[1:])


class TipoDano(StrEnum):
    ACIDO = "acido"
    CONTUNDENTE = "contundente"
    CORTANTE = "cortante"
    ELETRICO = "eletrico"
    ENERGIA = "energia"
    FOGO = "fogo"
    FRIO = "frio"
    NECROTICO = "necrotico"
    PERFURANTE = "perfurante"
    PSIQUICO = "psiquico"
    RADIANTE = "radiante"
    TROVEJANTE = "trovejante"
    VENENO = "veneno"


class Tamanho(StrEnum):
    MIUDO = "miudo"
    PEQUENO = "pequeno"
    MEDIO = "medio"
    GRANDE = "grande"
    ENORME = "enorme"
    IMENSO = "imenso"


class Recarga(StrEnum):
    DESCANSO_CURTO = "descanso-curto"
    DESCANSO_LONGO = "descanso-longo"


type Valor = Annotated[int, Field(ge=1, le=30)]


class Atributos(Esquema):
    """Valores de atributo (1 a 30)."""

    forca: Valor
    destreza: Valor
    constituicao: Valor
    inteligencia: Valor
    sabedoria: Valor
    carisma: Valor


class ValoresPorAtributo(Esquema):
    """Um número por atributo: modificadores, salvaguardas ou bônus."""

    forca: int = 0
    destreza: int = 0
    constituicao: int = 0
    inteligencia: int = 0
    sabedoria: int = 0
    carisma: int = 0
