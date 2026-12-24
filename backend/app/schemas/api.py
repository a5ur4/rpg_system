"""Corpos de pedido e de resposta da API REST (ver `docs/api.md`)."""

from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, Field, StringConstraints

from app.schemas.base import Esquema, Id, Texto
from app.schemas.imagem import Imagem, TipoImagem, TituloImagem
from app.schemas.personagem import Derivados, EscolhasPersonagem, ItemInventario, Personagem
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

type Pin = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}$")]
type NomeDeEntrada = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class Problema(Esquema):
    campo: str
    """Campo de `escolhas` (ex.: "pericias" ou "opcoes.<idDoGrupo>")."""
    mensagem: Texto


class Previa(Esquema):
    """Resultado do cálculo. `erros` são escolhas ilegais; `pendencias`, o que falta."""

    derivados: Derivados | None = None
    erros: list[Problema] = []
    pendencias: list[Problema] = []
    inventario: list[ItemInventario] = []
    pecas_de_ouro: int = 0


class PedidoPrevia(Esquema):
    escolhas: EscolhasPersonagem


class NovoPersonagem(Esquema):
    """Vazio, com `escolhas`, ou cópia de um pronto (`prontoId`)."""

    escolhas: EscolhasPersonagem | None = None
    pronto_id: Id | None = None
    jogador_id: Id | None = None
    """Só o mestre: dono da ficha."""


class FichaSalva(Esquema):
    personagem: Personagem
    erros: list[Problema] = []
    pendencias: list[Problema] = []


class FichaRecusada(Esquema):
    """`detail` do 422 de `/finalizar`."""

    mensagem: Texto
    erros: list[Problema] = []
    pendencias: list[Problema] = []


class Papel(StrEnum):
    MESTRE = "mestre"
    JOGADOR = "jogador"
    TELAO = "telao"


class EntradaMestre(Esquema):
    senha: Annotated[str, Field(min_length=1, max_length=200)]


class EntradaJogador(Esquema):
    codigo: Annotated[str, Field(min_length=1, max_length=20)]
    nome: NomeDeEntrada
    pin: Pin


class EntradaTelao(Esquema):
    chave: Annotated[str, Field(min_length=1, max_length=200)]


class Identidade(Esquema):
    papel: Papel
    jogador_id: Id | None = None
    nome: str | None = None


class Acesso(Identidade):
    token: Texto
    """Envie em `Authorization: Bearer <token>`."""


class SalaDeJogo(Esquema):
    codigo: Texto
    url_jogadores: Texto
    """Endereço para o QR code dos celulares."""


class LinkTelao(Esquema):
    url: Texto
    chave: Texto


class Jogador(Esquema):
    id: Id
    nome: Texto
    personagem_id: Id | None = None
    criado_em: AwareDatetime


class NovoPin(Esquema):
    pin: Pin


class TipoAlvo(StrEnum):
    SALA = "sala"
    MONSTRO = "monstro"
    NPC = "npc"
    PERSONAGEM = "personagem"


class Associacao(Esquema):
    alvo_tipo: TipoAlvo
    alvo_id: Id


class ImagemMestre(Imagem):
    url: Texto
    url_miniatura: Texto
    revelada: bool = False
    associacoes: list[Associacao] = []


class ImagemEsperada(Esquema):
    """Imagem que a aventura espera. Envie com este `id` para ocupar o lugar dela."""

    id: Id
    tipo: TipoImagem
    titulo: TituloImagem
    enviada: bool


class MudancaImagem(Esquema):
    titulo: TituloImagem | None = None
    tipo: TipoImagem | None = None


class Revelacao(Esquema):
    revelada: bool


class Regras(Esquema):
    """Tudo o que o montador de fichas precisa."""

    especies: list[Especie]
    classes: list[Classe]
    antecedentes: list[Antecedente]
    talentos: list[Talento]
    pericias: list[Pericia]
    magias: list[Magia]
    armas: list[Arma]
    armaduras: list[Armadura]
    itens: list[Item]
    condicoes: list[Condicao]
    maestrias: list[Maestria]
    glossario: list[TermoGlossario]
    atributos: MetodosAtributos


class ResumoBackup(Esquema):
    """O que foi restaurado."""

    registros: int
    arquivos: int
