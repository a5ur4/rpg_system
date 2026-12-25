"""Personagem: escolhas do jogador, valores derivados e estado durante a sessão."""

from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, model_validator

from app.schemas.base import (
    Atributo,
    Atributos,
    Dados,
    Esquema,
    Id,
    IdAntecedente,
    IdArma,
    IdClasse,
    IdCondicao,
    IdEquipamento,
    IdEspecie,
    IdImagem,
    IdMagia,
    IdPericia,
    IdTalento,
    Recarga,
    Tamanho,
    Texto,
    TipoDano,
    ValoresPorAtributo,
)
from app.schemas.regras import EspacoMagia, Nivel

type NaoNegativo = Annotated[int, Field(ge=0)]
type NomeJogador = Annotated[str, Field(max_length=80)]
type ValorBase = Annotated[int, Field(ge=3, le=18)]


class MetodoAtributos(StrEnum):
    CONJUNTO_PADRAO = "conjunto-padrao"
    COMPRA_PONTOS = "compra-pontos"
    ROLAGEM = "rolagem"


class AtributosRascunho(Esquema):
    """Atributos base, antes dos bônus. Aceita ficha incompleta."""

    forca: ValorBase | None = None
    destreza: ValorBase | None = None
    constituicao: ValorBase | None = None
    inteligencia: ValorBase | None = None
    sabedoria: ValorBase | None = None
    carisma: ValorBase | None = None


class Dificuldade(StrEnum):
    FACIL = "facil"
    MEDIA = "media"
    DIFICIL = "dificil"


class DetalhesPersonagem(Esquema):
    conceito: str = ""
    dificuldade: Dificuldade | None = None
    papel: str = ""
    aparencia: str = ""
    tracos: list[Texto] = []
    motivacao: str = ""
    vinculo: str = ""
    no_seu_turno: list[Texto] = []


class EscolhasPersonagem(Esquema):
    """O que o jogador escolhe. Tudo opcional para permitir rascunho."""

    nome: str = ""
    nivel: Nivel = 2
    especie_id: IdEspecie | None = None
    tamanho: Tamanho | None = None
    classe_id: IdClasse | None = None
    antecedente_id: IdAntecedente | None = None
    metodo_atributos: MetodoAtributos | None = None
    atributos_base: AtributosRascunho = AtributosRascunho()
    bonus_antecedente: ValoresPorAtributo = ValoresPorAtributo()
    pericias: list[IdPericia] = []
    especializacoes: list[IdPericia] = []
    talentos: list[IdTalento] = []
    opcoes: dict[Id, list[Id]] = {}
    """Id do grupo de escolha -> ids das opções escolhidas."""
    truques: list[IdMagia] = []
    magias: list[IdMagia] = []
    """Magias preparadas, de 1º círculo ou mais."""
    grimorio: list[IdMagia] = []
    """Magias no grimório (só o mago)."""
    maestrias_arma: list[IdArma] = []
    equipamento_classe: Id | None = None
    equipamento_antecedente: Id | None = None
    equipados: list[IdEquipamento] = []
    """O que começa equipado (personagens prontos). Vazio: o cálculo decide."""
    detalhes: DetalhesPersonagem = DetalhesPersonagem()


class Ataque(Esquema):
    nome: Texto
    bonus: int
    dano: Dados
    tipo_dano: TipoDano
    observacao: str = ""


class ConjuracaoDerivada(Esquema):
    atributo: Atributo
    cd: int
    bonus_ataque: int


class UsoHabilidade(Esquema):
    id: Id
    nome: Texto
    maximo: Annotated[int, Field(ge=1)]
    recupera: Recarga
    """Descanso que devolve todos os usos."""
    recupera_no_descanso_curto: Annotated[int, Field(ge=1)] | None = None
    """Usos devolvidos num descanso curto quando `recupera` é o longo. Nulo: nenhum."""


class Proficiencias(Esquema):
    pericias: list[IdPericia] = []
    especializacoes: list[IdPericia] = []
    armas: list[Texto] = []
    armaduras: list[Texto] = []
    ferramentas: list[Texto] = []


class Derivados(Esquema):
    """Calculado pelo servidor a partir das escolhas."""

    atributos: Atributos
    modificadores: ValoresPorAtributo
    bonus_proficiencia: Annotated[int, Field(ge=2, le=6)]
    pv_maximo: Annotated[int, Field(ge=1)]
    ca: Annotated[int, Field(ge=1)]
    iniciativa: int
    deslocamento_metros: Annotated[float, Field(ge=0)]
    salvaguardas: ValoresPorAtributo
    pericias: dict[IdPericia, int]
    percepcao_passiva: int
    ataques: list[Ataque] = []
    """Um por arma do equipamento inicial."""
    ataques_outras_armas: list[Ataque] = []
    """Os das demais armas das regras, para a que entrar no inventário durante o jogo."""
    conjuracao: ConjuracaoDerivada | None = None
    espacos_magia: list[EspacoMagia] = []
    usos: list[UsoHabilidade] = []
    proficiencias: Proficiencias = Proficiencias()
    outras_conjuracoes: list[ConjuracaoDerivada] = []
    """Magias de espécie ou talento que usam outro atributo que não o de `conjuracao`."""
    magias_concedidas: list[IdMagia] = []
    """Truques e magias sempre preparadas que a ficha ganha sem escolher."""
    conjuracao_das_magias: dict[IdMagia, ConjuracaoDerivada] | None = None
    """Só quando alguma magia não usa `conjuracao`: a CD e o ataque de cada uma, pelo
    atributo de quem a deu (classe, espécie ou talento). Magia fora do mapa: falta escolher
    o atributo. Nulo: todas usam `conjuracao`."""


class ItemInventario(Esquema):
    item_id: IdEquipamento | None = None
    """Nulo para item que não está nas regras (ex.: achado na aventura)."""
    nome: Texto
    quantidade: NaoNegativo = 1
    equipado: bool = False


class TestesContraMorte(Esquema):
    """3 sucessos: estável. 3 falhas: morto."""

    sucessos: Annotated[int, Field(ge=0, le=3)] = 0
    falhas: Annotated[int, Field(ge=0, le=3)] = 0


class EspacoGasto(Esquema):
    circulo: Annotated[int, Field(ge=1, le=9)]
    gastos: NaoNegativo


class EfeitoCA(StrEnum):
    """O que muda a CA durante a sessão. Os três primeiros são os ids das magias."""

    ARMADURA_ARCANA = "armadura-arcana"
    ESCUDO_DA_FE = "escudo-da-fe"
    ESCUDO_ARCANO = "escudo-arcano"
    LIVRE = "livre"
    """Ajuste do mestre para o que não está na lista (ex.: cobertura)."""


class AjusteCA(Esquema):
    efeito: EfeitoCA
    nome: Texto
    origem: Texto
    """Quem conjurou, ou de onde vem o ajuste livre."""
    conjurador_id: Id | None = None
    """Personagem que conjurou a magia."""
    bonus: int = 0
    """Soma na CA."""
    base: int | None = None
    """Outra CA base, antes da Destreza (Armadura Arcana: 13, mais o escudo, se houver)."""


class EstadoSessao(Esquema):
    pv_atual: NaoNegativo
    pv_temporario: NaoNegativo = 0
    espacos_magia_gastos: list[EspacoGasto] = []
    usos_gastos: dict[Id, NaoNegativo] = {}
    dados_vida_gastos: NaoNegativo = 0
    """Gastos em descansos curtos; o total é o nível."""
    inventario: list[ItemInventario] = []
    pecas_de_ouro: NaoNegativo = 0
    condicoes: list[IdCondicao] = []
    testes_contra_morte: TestesContraMorte = TestesContraMorte()
    inspiracao: bool = False
    concentracao_magia_id: IdMagia | None = None
    reducao_pv_maximo: NaoNegativo = 0
    """Quanto o máximo de PV diminuiu (ex.: Dreno de Vida). O descanso longo zera."""
    ajustes_ca: list[AjusteCA] = []

    def pv_maximo(self, derivados: Derivados) -> int:
        """O máximo em vigor. `derivados.pvMaximo` é o da ficha e não muda."""
        return max(0, derivados.pv_maximo - self.reducao_pv_maximo)

    def ca(self, derivados: Derivados) -> int:
        """A CA em vigor: só uma base vale (a maior), e os bônus somam sobre ela."""
        destreza = derivados.modificadores.destreza
        outras = [a.base + destreza for a in self.ajustes_ca if a.base is not None]
        return max([derivados.ca, *outras]) + sum(a.bonus for a in self.ajustes_ca)


class Personagem(Esquema):
    id: Id
    jogador: NomeJogador | None = None
    retrato_imagem_id: IdImagem | None = None
    finalizado: bool = False
    escolhas: EscolhasPersonagem
    derivados: Derivados | None = None
    """Nulo enquanto o rascunho não permite o cálculo."""
    estado: EstadoSessao | None = None
    pv_maximo_em_vigor: NaoNegativo | None = None
    """Calculado pelo servidor: o de `derivados` menos `estado.reducaoPvMaximo`."""
    ca_em_vigor: int | None = None
    """Calculada pelo servidor: a de `derivados` com os `estado.ajustesCa`."""

    @model_validator(mode="after")
    def _em_vigor(self) -> Self:
        if d := self.derivados:
            self.pv_maximo_em_vigor = self.estado.pv_maximo(d) if self.estado else d.pv_maximo
            self.ca_em_vigor = self.estado.ca(d) if self.estado else d.ca
        return self


class PersonagemResumo(Esquema):
    """O que os outros jogadores e o telão veem de um personagem."""

    id: Id
    nome: str
    jogador: NomeJogador | None = None
    especie_id: IdEspecie | None = None
    classe_id: IdClasse | None = None
    retrato_imagem_id: IdImagem | None = None
    pv_atual: NaoNegativo | None = None
    pv_maximo: NaoNegativo | None = None
    ca: int | None = None
    condicoes: list[IdCondicao] = []
    inspiracao: bool = False
