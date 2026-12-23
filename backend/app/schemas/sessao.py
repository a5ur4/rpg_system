"""Estado da sessão de jogo, com uma visão por papel.

As classes públicas não herdam das do mestre (nem o contrário): passar um objeto
do mestre onde se espera um público é erro de validação.
"""

from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.aventura import Sala, SalaPublico
from app.schemas.base import Dado, Esquema, Id, IdCondicao, IdImagem, IdSala, Texto
from app.schemas.imagem import ImagemPublica
from app.schemas.personagem import Personagem, PersonagemResumo

type Quantidade = Annotated[int, Field(ge=1, le=20)]


class FonteRolagem(StrEnum):
    FISICO = "fisico"
    VIRTUAL = "virtual"


class ModoRolagem(StrEnum):
    NORMAL = "normal"
    VANTAGEM = "vantagem"
    DESVANTAGEM = "desvantagem"


def _conferir_modo(dado: Dado, quantidade: int, modo: ModoRolagem) -> None:
    if modo != ModoRolagem.NORMAL and (dado != Dado.D20 or quantidade != 1):
        raise ValueError("vantagem e desvantagem só valem para um d20 (quantidade 1)")


def _conferir_resultados(
    dado: Dado, quantidade: int, modo: ModoRolagem, resultados: list[int]
) -> None:
    esperados = quantidade if modo == ModoRolagem.NORMAL else 2
    if len(resultados) != esperados:
        raise ValueError(f"esperados {esperados} resultados, vieram {len(resultados)}")
    if any(not 1 <= r <= dado.faces for r in resultados):
        raise ValueError(f"resultado fora do intervalo de um {dado.value}")


class NovaRolagem(Esquema):
    """Enviada pelo cliente. Dado físico informa os resultados; no virtual o servidor sorteia.

    Com vantagem ou desvantagem: só d20, `quantidade` 1 e `resultados` com os dois d20.
    """

    dado: Dado
    quantidade: Quantidade = 1
    modificador: int = 0
    modo: ModoRolagem = ModoRolagem.NORMAL
    fonte: FonteRolagem = FonteRolagem.FISICO
    resultados: list[int] | None = None
    motivo: str = ""
    secreta: bool = False

    @model_validator(mode="after")
    def _validar(self) -> Self:
        _conferir_modo(self.dado, self.quantidade, self.modo)
        if self.fonte == FonteRolagem.VIRTUAL:
            if self.resultados is not None:
                raise ValueError("rolagem virtual não recebe resultados do cliente")
        elif self.resultados is None:
            raise ValueError("rolagem com dado físico precisa dos resultados")
        else:
            _conferir_resultados(self.dado, self.quantidade, self.modo, self.resultados)
        return self


class _Rolagem(Esquema):
    """Rolagem registrada. `total` é a soma dos `resultados` mais o `modificador`.

    Com vantagem ou desvantagem, `resultados` traz os dois d20 e `total` usa só o maior
    ou o menor deles.
    """

    id: Id
    autor_id: Id | None = None
    """Id do personagem; nulo quando é o mestre."""
    autor_nome: Texto
    dado: Dado
    quantidade: Quantidade
    resultados: list[int]
    modificador: int = 0
    modo: ModoRolagem = ModoRolagem.NORMAL
    total: int
    fonte: FonteRolagem
    motivo: str = ""
    criado_em: AwareDatetime

    @model_validator(mode="after")
    def _validar(self) -> Self:
        _conferir_modo(self.dado, self.quantidade, self.modo)
        _conferir_resultados(self.dado, self.quantidade, self.modo, self.resultados)
        escolher = {
            ModoRolagem.NORMAL: sum,
            ModoRolagem.VANTAGEM: max,
            ModoRolagem.DESVANTAGEM: min,
        }[self.modo]
        total = escolher(self.resultados) + self.modificador
        if self.total != total:
            raise ValueError(f"total deve ser {total}, veio {self.total}")
        return self


class Rolagem(_Rolagem):
    secreta: bool = False


class RolagemPublica(_Rolagem):
    pass


class TipoCombatente(StrEnum):
    PERSONAGEM = "personagem"
    MONSTRO = "monstro"
    NPC = "npc"


class _Combatente(Esquema):
    id: Id
    """Id desta criatura no combate. Vai para a visão pública: use um id opaco (ex.: "c-3"),
    nunca um que revele o monstro."""
    tipo: TipoCombatente
    nome: Texto
    iniciativa: int
    imagem_id: IdImagem | None = None
    condicoes: list[IdCondicao] = []


class CombatentePublico(_Combatente):
    personagem_id: Id | None = None


class CombatenteMestre(_Combatente):
    referencia_id: Id
    """Id do personagem, monstro ou NPC."""
    pv_atual: Annotated[int, Field(ge=0)]
    pv_maximo: Annotated[int, Field(ge=1)]
    ca: int
    oculto: bool = False


class Visibilidade(StrEnum):
    PUBLICO = "publico"
    MESTRE = "mestre"


class RegistroPublico(Esquema):
    id: Id
    texto: Texto
    criado_em: AwareDatetime


class RegistroEvento(Esquema):
    id: Id
    texto: Texto
    criado_em: AwareDatetime
    visibilidade: Visibilidade = Visibilidade.MESTRE


class _Combate(Esquema):
    rodada: Annotated[int, Field(ge=0)] = 0
    """0 fora de combate."""
    turno_combatente_id: Id | None = None
    """Nulo fora de combate ou, na visão pública, no turno de uma criatura oculta."""


class CombateMestre(_Combate):
    iniciativa: list[CombatenteMestre] = []


class CombatePublico(_Combate):
    iniciativa: list[CombatentePublico] = []


class SessaoMestre(CombateMestre):
    id: Id
    sala_atual_id: IdSala | None = None
    sala_atual: Sala | None = None
    imagem_telao_id: IdImagem | None = None
    imagens_reveladas: list[IdImagem] = []
    grupo: list[Personagem] = []
    rolagens: list[Rolagem] = []
    registro: list[RegistroEvento] = []


class _SessaoPublica(CombatePublico):
    id: Id
    sala_atual: SalaPublico | None = None
    imagem_telao: ImagemPublica | None = None
    grupo: list[PersonagemResumo] = []
    rolagens: list[RolagemPublica] = []
    registro: list[RegistroPublico] = []


class SessaoJogador(_SessaoPublica):
    personagem: Personagem | None = None
    """A ficha completa do próprio jogador."""


class SessaoTelao(_SessaoPublica):
    pass
