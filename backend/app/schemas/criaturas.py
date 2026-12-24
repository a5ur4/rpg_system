"""Monstros e NPCs. Só `publico` pode chegar a jogadores e telão."""

from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas.base import (
    Atributos,
    Dados,
    Esquema,
    Id,
    IdCondicao,
    IdImagem,
    IdPericia,
    PaginaSrd,
    Tamanho,
    Texto,
    TipoDano,
    ValoresPorAtributo,
)

type NivelDesafio = Annotated[str, StringConstraints(pattern=r"^(0|1/8|1/4|1/2|[1-9][0-9]?)$")]


class Dano(Esquema):
    dano: Dados
    tipo_dano: TipoDano


class Acao(Esquema):
    """Traço, ação, ação bônus ou reação de um bloco de estatísticas."""

    id: Id
    nome: Texto
    descricao: Texto
    bonus_ataque: int | None = None
    danos: list[Dano] = []
    """Um item por tipo de dano do mesmo acerto (ex.: cortante e necrótico)."""
    cd: int | None = None


class BlocoEstatisticas(Esquema):
    tamanho: Tamanho
    tipo: Texto
    alinhamento: Texto
    ca: Annotated[int, Field(ge=1)]
    pv: Annotated[int, Field(ge=1)]
    dados_de_vida: Dados
    deslocamento_metros: Annotated[float, Field(ge=0)]
    atributos: Atributos
    salvaguardas: ValoresPorAtributo
    pericias: dict[IdPericia, int] = {}
    vulnerabilidades: list[TipoDano] = []
    resistencias: list[TipoDano] = []
    imunidades: list[TipoDano] = []
    imunidades_condicao: list[IdCondicao] = []
    sentidos: list[Texto] = []
    percepcao_passiva: int
    idiomas: list[Texto] = []
    nivel_desafio: NivelDesafio
    xp: Annotated[int, Field(ge=0)]
    bonus_proficiencia: Annotated[int, Field(ge=2, le=9)]
    tracos: list[Acao] = []
    acoes: list[Acao] = []
    acoes_bonus: list[Acao] = []
    reacoes: list[Acao] = []


class CriaturaPublico(Esquema):
    nome: Texto
    aparencia: Texto
    imagem_id: IdImagem | None = None


class MonstroMestre(Esquema):
    estatisticas: BlocoEstatisticas
    pagina_srd: PaginaSrd | None = None
    """Nulo em monstro criado pelo mestre. Em `content/`, só em adaptação."""
    adaptacao: Texto | None = None
    """Preenchido quando o bloco é uma adaptação nossa do SRD."""
    tatica: str = ""
    notas: str = ""


class Monstro(Esquema):
    id: Id
    nome_original: Texto | None = None
    publico: CriaturaPublico
    mestre: MonstroMestre


class NpcMestre(Esquema):
    voz: Texto
    objetivo: Texto
    segredo: Texto
    notas: str = ""
    estatisticas: BlocoEstatisticas | None = None


class Npc(Esquema):
    id: Id
    nome_original: Texto | None = None
    publico: CriaturaPublico
    mestre: NpcMestre
