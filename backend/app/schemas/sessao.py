"""Estado da sessão de jogo, com uma visão por papel.

As classes públicas não herdam das do mestre (nem o contrário): passar um objeto
do mestre onde se espera um público é erro de validação.
"""

from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.aventura import Sala, SalaPublico
from app.schemas.base import (
    Dado,
    Esquema,
    Id,
    IdCondicao,
    IdImagem,
    IdNpc,
    IdPista,
    IdSala,
    Texto,
)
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
    modificador: Annotated[int, Field(ge=-999, le=999)] = 0
    modo: ModoRolagem = ModoRolagem.NORMAL
    fonte: FonteRolagem = FonteRolagem.FISICO
    resultados: Annotated[list[int], Field(max_length=20)] | None = None
    motivo: Annotated[str, Field(max_length=200)] = ""
    secreta: bool = False
    """Só o mestre."""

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
    aguardando_iniciativa: bool = False
    """Personagem que ainda não informou a iniciativa."""


class EstadoCriatura(StrEnum):
    """O que jogador e telão sabem da vida de um monstro ou NPC, no lugar dos PV."""

    ILESO = "ileso"
    FERIDO = "ferido"
    MUITO_FERIDO = "muito-ferido"
    DERROTADO = "derrotado"


class CombatentePublico(_Combatente):
    personagem_id: Id | None = None
    estado: EstadoCriatura | None = None
    """Obrigatório para monstro e NPC. Os PV de personagem vão em `grupo`."""

    @model_validator(mode="after")
    def _validar(self) -> Self:
        if self.tipo != TipoCombatente.PERSONAGEM and self.estado is None:
            raise ValueError("monstro e NPC precisam do estado aproximado")
        return self


class CombatenteMestre(_Combatente):
    referencia_id: Id
    """Id do personagem, monstro ou NPC."""
    pv_atual: Annotated[int, Field(ge=0)]
    pv_maximo: Annotated[int, Field(ge=0)]
    """O máximo em vigor. Só chega a 0 num personagem morto por redução do máximo."""
    ca: int
    oculto: bool = False
    pv_temporario: Annotated[int, Field(ge=0)] = 0
    """Só o mestre vê. Não entra no estado aproximado."""
    melhor_estado_publico: EstadoCriatura | None = None
    """Depois de uma troca de bloco: jogador e telão não veem estado melhor que este, até
    a criatura recuperar PV."""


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


class SituacaoSessao(StrEnum):
    PREPARACAO = "preparacao"
    EM_ANDAMENTO = "em-andamento"
    PAUSADA = "pausada"
    ENCERRADA = "encerrada"


class ModoTelao(StrEnum):
    ESPERA = "espera"
    CENARIO = "cenario"
    IMAGEM = "imagem"
    MAPA = "mapa"
    COMBATE = "combate"


class DadosVirtuais(Esquema):
    """Ajuste do mestre. Vale `porJogador[id]`, se houver; senão, `todos`."""

    todos: bool = False
    por_jogador: dict[Id, bool] = {}
    """Id do personagem -> dados virtuais liberados ou não."""


class PistaRevelada(Esquema):
    """O que o mestre registra ao revelar uma pista."""

    id: Id
    """Id que vai para jogador e telão: use um opaco (ex.: "p-1")."""
    pista_id: IdPista


class NpcRevelado(Esquema):
    """O que o mestre registra ao revelar um NPC."""

    id: Id
    """Id que vai para jogador e telão: use um opaco (ex.: "n-1")."""
    npc_id: IdNpc


class PistaPublica(Esquema):
    id: Id
    """O `id` de `PistaRevelada`, nunca o da pista na aventura."""
    texto: Texto


class NpcPublico(Esquema):
    id: Id
    """O `id` de `NpcRevelado`, nunca o do NPC."""
    nome: Texto
    aparencia: Texto
    imagem: ImagemPublica | None = None


class TempoSala(Esquema):
    sala_id: IdSala
    nome: Texto
    segundos: float = 0
    previsto_minutos: int


class Cronometro(Esquema):
    """Tempo de jogo, sem as pausas. Com `contandoDesde`, some `agora - contandoDesde` ao
    total e ao tempo da sala atual."""

    segundos: float = 0
    contando_desde: AwareDatetime | None = None
    salas: list[TempoSala] = []


class AcaoDesfazivel(Esquema):
    id: Id
    descricao: Texto
    autor: Texto
    criado_em: AwareDatetime


class TipoDestaque(StrEnum):
    CENARIO = "cenario"
    MONSTRO = "monstro"
    NPC = "npc"
    PERSONAGEM = "personagem"
    PISTA = "pista"
    IMAGEM = "imagem"


class Alvo(Esquema):
    """Só do mestre: o que ele mandou mostrar. `id` é o da sala, monstro, NPC, personagem,
    pista ou imagem, conforme o `tipo`."""

    tipo: TipoDestaque
    id: Id


class Destaque(Esquema):
    """O cartão que o mestre põe na tela, com ou sem imagem."""

    id: Id
    """Muda a cada vez que o mestre manda mostrar. Não diz o que é."""
    tipo: TipoDestaque
    nome: Texto
    texto: str = ""
    """Aparência da criatura ou texto da pista."""
    imagem: ImagemPublica | None = None


type Fracao = Annotated[float, Field(ge=0, le=1)]


class AreaMapa(Esquema):
    """Retângulo revelado do mapa, em frações da largura e da altura da imagem."""

    x: Fracao
    y: Fracao
    largura: Annotated[float, Field(gt=0, le=1)]
    altura: Annotated[float, Field(gt=0, le=1)]


class SessaoMestre(CombateMestre):
    id: Id
    situacao: SituacaoSessao = SituacaoSessao.PREPARACAO
    sala_atual_id: IdSala | None = None
    sala_atual: Sala | None = None
    modo_telao: ModoTelao = ModoTelao.ESPERA
    imagem_telao_id: IdImagem | None = None
    destaque_telao: Alvo | None = None
    destaque_celulares: Alvo | None = None
    areas_mapa: dict[Id, list[AreaMapa]] = {}
    """Id da imagem de mapa -> o que jogador e telão veem dela."""
    imagens_reveladas: list[IdImagem] = []
    pistas_reveladas: list[PistaRevelada] = []
    npcs_revelados: list[NpcRevelado] = []
    dados_virtuais: DadosVirtuais = DadosVirtuais()
    grupo: list[Personagem] = []
    rolagens: list[Rolagem] = []
    registro: list[RegistroEvento] = []
    cronometro: Cronometro = Cronometro()
    desfazer: list[AcaoDesfazivel] = []
    """As últimas ações de sessão, da mais nova para a mais antiga (até 20)."""
    avisos: list[Texto] = []
    """O que está gravado mas não pôde ser lido, e ficou fora das telas."""


class _SessaoPublica(CombatePublico):
    id: Id
    situacao: SituacaoSessao = SituacaoSessao.PREPARACAO
    sala_atual: SalaPublico | None = None
    imagem_telao: ImagemPublica | None = None
    destaque: Destaque | None = None
    """No telão, o que ele mostra no modo `imagem`; no celular, o que o mestre mandou ver."""
    imagens_reveladas: list[ImagemPublica] = []
    pistas: list[PistaPublica] = []
    npcs: list[NpcPublico] = []
    grupo: list[PersonagemResumo] = []
    rolagens: list[RolagemPublica] = []
    registro: list[RegistroPublico] = []


class SessaoJogador(_SessaoPublica):
    personagem: Personagem | None = None
    """A ficha completa do próprio jogador."""
    dados_virtuais: bool = False
    """Se este jogador pode usar dados virtuais."""


class SessaoTelao(_SessaoPublica):
    modo: ModoTelao = ModoTelao.ESPERA
