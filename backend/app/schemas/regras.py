"""Regras do SRD 5.2.1 usadas na montagem das fichas."""

from enum import StrEnum
from typing import Annotated

from pydantic import Field

from app.schemas.base import (
    Atributo,
    Atributos,
    Dado,
    Dados,
    Esquema,
    Id,
    IdClasse,
    IdEquipamento,
    IdMaestria,
    IdMagia,
    IdPericia,
    IdTalento,
    PaginaSrd,
    Recarga,
    Tamanho,
    Texto,
    TipoDano,
)

type Nivel = Annotated[int, Field(ge=1, le=20)]
type Circulo = Annotated[int, Field(ge=0, le=9)]


class Entidade(Esquema):
    id: Id
    nome: Texto
    nome_original: Texto


class EntidadeRegra(Entidade):
    resumo: Texto
    """Uma ou duas frases simples, para iniciantes."""
    descricao: Texto
    """Texto de regra."""
    pagina_srd: PaginaSrd


class Opcao(EntidadeRegra):
    magias: list[IdMagia] = []
    """Truques e magias sempre preparadas que a opção concede até o nível 2."""


class GrupoEscolha(Esquema):
    """Escolha dentro de uma característica, traço ou talento (ex.: linhagem élfica)."""

    id: Id
    nome: Texto
    quantidade: Annotated[int, Field(ge=1)] = 1
    opcoes: Annotated[list[Opcao], Field(min_length=1)]


class Usos(Esquema):
    maximo: Annotated[int, Field(ge=1)]
    recupera: Recarga
    """Descanso que devolve todos os usos."""
    recupera_no_descanso_curto: Annotated[int, Field(ge=1)] | None = None
    """Usos devolvidos num descanso curto quando `recupera` é o longo. Nulo: nenhum."""


class Caracteristica(EntidadeRegra):
    usos: Usos | None = None
    escolhas: list[GrupoEscolha] = []
    magias: list[IdMagia] = []
    """Truques e magias sempre preparadas que a característica concede."""


class Especie(EntidadeRegra):
    tamanhos: Annotated[list[Tamanho], Field(min_length=1)]
    deslocamento_metros: Annotated[float, Field(gt=0)]
    visao_no_escuro_metros: Annotated[float, Field(ge=0)] = 0
    tracos: list[Caracteristica] = []


class ItemQuantidade(Esquema):
    item_id: IdEquipamento
    quantidade: Annotated[int, Field(ge=1)] = 1


class OpcaoEquipamento(Esquema):
    id: Id
    itens: list[ItemQuantidade] = []
    pecas_de_ouro: Annotated[int, Field(ge=0)] = 0


class EspacoMagia(Esquema):
    circulo: Annotated[int, Field(ge=1, le=9)]
    total: Annotated[int, Field(ge=0)]


class NivelClasse(Esquema):
    nivel: Nivel
    caracteristicas: list[Caracteristica] = []
    truques: Annotated[int, Field(ge=0)] = 0
    magias_preparadas: Annotated[int, Field(ge=0)] = 0
    espacos_magia: list[EspacoMagia] = []
    maestrias_arma: Annotated[int, Field(ge=0)] = 0
    """Total de tipos de arma com maestria liberada neste nível."""
    magias_grimorio: Annotated[int, Field(ge=0)] = 0
    """Total de magias de 1º círculo ou mais no grimório neste nível (só o mago)."""


class EscolhaPericias(Esquema):
    quantidade: Annotated[int, Field(ge=1)]
    opcoes: Annotated[list[IdPericia], Field(min_length=1)]


class Classe(EntidadeRegra):
    dado_de_vida: Dado
    atributos_primarios: Annotated[list[Atributo], Field(min_length=1)]
    salvaguardas: Annotated[list[Atributo], Field(min_length=2, max_length=2)]
    pericias: EscolhaPericias
    proficiencias_armas: list[Texto] = []
    proficiencias_armaduras: list[Texto] = []
    proficiencias_ferramentas: list[Texto] = []
    atributo_conjuracao: Atributo | None = None
    equipamento_inicial: list[OpcaoEquipamento] = []
    niveis: Annotated[list[NivelClasse], Field(min_length=1)]


class Antecedente(EntidadeRegra):
    atributos: Annotated[list[Atributo], Field(min_length=3, max_length=3)]
    talento_id: IdTalento
    pericias: Annotated[list[IdPericia], Field(min_length=2, max_length=2)]
    ferramenta: Texto
    escolhas: list[GrupoEscolha] = []
    """Escolhas do antecedente (ex.: o kit de jogo do soldado)."""
    equipamento: list[OpcaoEquipamento] = []


class CategoriaTalento(StrEnum):
    ORIGEM = "origem"
    GERAL = "geral"
    ESTILO_DE_LUTA = "estilo-de-luta"
    DADIVA_EPICA = "dadiva-epica"


class Talento(EntidadeRegra):
    categoria: CategoriaTalento
    pre_requisito: Texto | None = None
    repetivel: bool = False
    escolhas: list[GrupoEscolha] = []


class Pericia(EntidadeRegra):
    atributo: Atributo


class Componente(StrEnum):
    VERBAL = "v"
    SOMATICO = "s"
    MATERIAL = "m"


class ListaMagia(StrEnum):
    """Listas de magia do SRD usadas aqui. A de druida não é uma classe jogável."""

    CLERIGO = "clerigo"
    DRUIDA = "druida"
    MAGO = "mago"
    PATRULHEIRO = "patrulheiro"


class Magia(EntidadeRegra):
    circulo: Circulo
    """0 para truques."""
    escola: Texto
    tempo_conjuracao: Texto
    alcance: Texto
    componentes: list[Componente]
    material: Texto | None = None
    duracao: Texto
    concentracao: bool = False
    ritual: bool = False
    classes: list[ListaMagia] = []
    """Listas de magia em que aparece (só as usadas por este conteúdo)."""
    dano: Dados | None = None
    tipo_dano: TipoDano | None = None
    cura: Dados | None = None


class CategoriaArma(StrEnum):
    SIMPLES = "simples"
    MARCIAL = "marcial"


class PropriedadeArma(StrEnum):
    ACUIDADE = "acuidade"
    ALCANCE = "alcance"
    ARREMESSO = "arremesso"
    DUAS_MAOS = "duas-maos"
    LEVE = "leve"
    MUNICAO = "municao"
    PESADA = "pesada"
    RECARGA = "recarga"
    VERSATIL = "versatil"


class AlcanceArma(Esquema):
    normal_metros: Annotated[float, Field(gt=0)]
    longo_metros: Annotated[float, Field(gt=0)]


class Maestria(EntidadeRegra):
    pass


class Arma(EntidadeRegra):
    categoria: CategoriaArma
    a_distancia: bool = False
    dano: Dados
    dano_versatil: Dados | None = None
    tipo_dano: TipoDano
    propriedades: list[PropriedadeArma] = []
    maestria_id: IdMaestria
    alcance: AlcanceArma | None = None
    custo_po: Annotated[float, Field(ge=0)]
    peso_kg: Annotated[float, Field(ge=0)]


class CategoriaArmadura(StrEnum):
    LEVE = "leve"
    MEDIA = "media"
    PESADA = "pesada"
    ESCUDO = "escudo"


class Armadura(EntidadeRegra):
    categoria: CategoriaArmadura
    ca: Annotated[int, Field(ge=1)]
    """CA base; para escudo, o bônus somado."""
    soma_destreza: bool = False
    maximo_destreza: Annotated[int, Field(ge=0)] | None = None
    forca_minima: Annotated[int, Field(ge=1)] | None = None
    desvantagem_furtividade: bool = False
    custo_po: Annotated[float, Field(ge=0)]
    peso_kg: Annotated[float, Field(ge=0)]


class CategoriaItem(StrEnum):
    EQUIPAMENTO = "equipamento"
    FERRAMENTA = "ferramenta"
    POCAO = "pocao"
    MUNICAO = "municao"
    PACOTE = "pacote"
    FOCO = "foco"


class Item(EntidadeRegra):
    categoria: CategoriaItem
    cura: Dados | None = None
    custo_po: Annotated[float, Field(ge=0)]
    peso_kg: Annotated[float, Field(ge=0)]


class Condicao(EntidadeRegra):
    pass


class TermoGlossario(Entidade):
    """`nome` é a tradução adotada e `nomeOriginal` o termo em inglês."""

    pagina_srd: PaginaSrd | None = None


class CompraPontos(Esquema):
    pontos: Annotated[int, Field(ge=1)]
    custos: Annotated[dict[int, int], Field(min_length=1)]
    """Valor do atributo -> custo em pontos."""


class RolagemAtributos(Esquema):
    quantidade: Annotated[int, Field(ge=1)]
    dado: Dado
    descartar_menores: Annotated[int, Field(ge=0)]


class SugestaoAtributos(Esquema):
    classe_id: IdClasse
    atributos: Atributos


class MetodosAtributos(Esquema):
    conjunto_padrao: Annotated[list[int], Field(min_length=6, max_length=6)]
    compra_pontos: CompraPontos
    rolagem: RolagemAtributos
    sugestoes: list[SugestaoAtributos] = []
    pagina_srd: PaginaSrd | None = None
