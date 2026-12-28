"""Corpos de pedido e de resposta da API REST (ver `docs/api.md`)."""

import re
import unicodedata
from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, BeforeValidator, Field, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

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
    ListaMagia,
    Maestria,
    Magia,
    MetodosAtributos,
    Pericia,
    Talento,
    TermoGlossario,
)

type Pin = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}$")]


# Invisíveis fora das categorias Cc e Cf (seletores de variação, preenchimentos, braille vazio).
_INVISIVEIS = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
    "\U000e0000-\U000e0fff]"
)


def _invisivel(c: str) -> bool:
    return bool(_INVISIVEIS.match(c)) or (
        not c.isspace() and unicodedata.category(c) in ("Cc", "Cf")
    )


def _de_emoji(c: str) -> bool:
    """Símbolo ou tom de pele (o braille vazio também é símbolo, mas não se vê)."""
    return len(c) == 1 and not _invisivel(c) and unicodedata.category(c) in ("So", "Sk")


def arrumar_nome(nome):
    """Sem invisíveis, em NFC e sem espaços repetidos, ANTES do limite (o NFC pode alongar).

    Os invisíveis saem para que dois jogadores não fiquem com nomes de aparência igual. Os
    dois que montam um emoji composto (👨‍👩‍👧, ❤️) ficam quando estão junto de um emoji.
    """
    if not isinstance(nome, str):
        return nome
    letras: list[str] = []
    for i, c in enumerate(nome):
        if _invisivel(c):
            desenha = c == "\ufe0f" and bool(letras) and _de_emoji(letras[-1])
            antes = next((x for x in reversed(letras) if x != "\ufe0f"), "")
            junta = c == "\u200d" and _de_emoji(antes) and _de_emoji(nome[i + 1 : i + 2])
            if not (desenha or junta):
                continue
        letras.append(c)
    return " ".join(unicodedata.normalize("NFC", "".join(letras)).split())


def chave_do_nome(nome: str) -> str:
    """Quem é quem: sem maiúsculas e sem nada invisível, nem o que monta os emojis."""
    return "".join(c for c in nome if not _invisivel(c)).casefold()


# Folga para o que a limpeza ainda vai tirar (espaços e invisíveis).
MAXIMO_A_ARRUMAR = 1000


def _arrumar_nome_recebido(nome):
    """`arrumar_nome` percorre o texto em Python, e o login é aberto: o enorme nem entra."""
    if isinstance(nome, str) and len(nome) > MAXIMO_A_ARRUMAR:
        raise PydanticCustomError("string_too_long", "texto longo demais")
    return arrumar_nome(nome)


type NomeDeEntrada = Annotated[
    str, StringConstraints(min_length=1, max_length=80), BeforeValidator(_arrumar_nome_recebido)
]

# Limites do que se aceita numa ficha, com folga para qualquer uma legal.
MAXIMO_DO_NOME = 80
MAXIMO_DE_TEXTO = 10_000
MAXIMO_DE_ITENS = 100


def _dentro_dos_limites(bruto, onde: str = "", nivel: int = 0):
    """Recusa textos e listas enormes antes de validar item a item e de calcular.

    Vale só para o que chega: o que já está gravado continua sendo lido.
    """
    if isinstance(bruto, str):
        maximo = MAXIMO_DO_NOME if onde == "nome" else MAXIMO_DE_TEXTO
        if len(bruto) > maximo:
            raise PydanticCustomError(
                "texto_longo", "texto longo demais", {"onde": onde, "maximo": maximo}
            )
    elif isinstance(bruto, list | dict):
        if len(bruto) > MAXIMO_DE_ITENS:
            raise PydanticCustomError(
                "lista_longa", "lista longa demais", {"onde": onde, "maximo": MAXIMO_DE_ITENS}
            )
        # Mais fundo que isso não há ficha válida: a validação de tipos recusa.
        if nivel < 3:
            itens = bruto.items() if isinstance(bruto, dict) else enumerate(bruto)
            for chave, valor in itens:
                # A chave volta na mensagem de erro: também é um texto a limitar.
                _dentro_dos_limites(str(chave), onde or "nome de campo", nivel + 1)
                _dentro_dos_limites(valor, f"{onde}.{chave}" if onde else str(chave), nivel + 1)
    return bruto


class Problema(Esquema):
    campo: str
    """Campo de `escolhas` (ex.: "pericias" ou "opcoes.<idDoGrupo>")."""
    mensagem: Texto
    quantidade: int | None = None
    """Nas pendências de uma lista: quantas escolhas faltam."""


class VagaMagia(Esquema):
    """Quantas magias de uma lista a ficha escolhe, e de onde vem o direito."""

    lista: ListaMagia
    circulo: int
    quantidade: int
    talento: Id | None = None
    """Nulo: vem da classe (ou do estilo de luta)."""


class Previa(Esquema):
    """Resultado do cálculo. `erros` são escolhas ilegais; `pendencias`, o que falta."""

    derivados: Derivados | None = None
    erros: list[Problema] = []
    pendencias: list[Problema] = []
    inventario: list[ItemInventario] = []
    pecas_de_ouro: int = 0
    vagas_magia: list[VagaMagia] = []


class PedidoPrevia(Esquema):
    escolhas: EscolhasPersonagem

    _limites = field_validator("escolhas", mode="before")(_dentro_dos_limites)


class NovoPersonagem(Esquema):
    """Vazio, com `escolhas`, ou cópia de um pronto (`prontoId`)."""

    escolhas: EscolhasPersonagem | None = None
    pronto_id: Id | None = None
    jogador_id: Id | None = None
    """Só o mestre: dono da ficha."""

    _limites = field_validator("escolhas", mode="before")(_dentro_dos_limites)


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


class EntradaConvite(Esquema):
    convite: Annotated[str, Field(min_length=1, max_length=200)]
    """O segredo do link externo."""


class SituacaoDaFicha(StrEnum):
    PRONTA = "pronta"
    RASCUNHO = "rascunho"
    SEM_FICHA = "sem-ficha"


class JogadorDeCasa(Esquema):
    """Um lugar na mesa e o que falta para a ficha dele."""

    nome: str
    ficha: SituacaoDaFicha
    heroi: str | None = None
    ultima_entrada: AwareDatetime | None = None
    """Última vez que entrou pelo link; nulo se nunca entrou por ele."""


class AcessoExterno(Esquema):
    """O link temporário para montar a ficha de casa."""

    ligado: bool = False
    expira_em: AwareDatetime | None = None
    endereco: str | None = None
    encerrado: str | None = None
    """Por que o último link deixou de valer: `mesa-comecou`, `mestre` ou `desligado`."""
    jogadores: list[JogadorDeCasa] = []
    """Todos os jogadores da mesa, por nome. Vazio se o link nunca foi ligado."""


class Identidade(Esquema):
    papel: Papel
    jogador_id: Id | None = None
    nome: str | None = None


class Acesso(Identidade):
    token: Texto
    """Envie em `Authorization: Bearer <token>`."""


class Roteiro(Esquema):
    texto: str
    """Markdown."""


class CartaDoJuramento(Esquema):
    cena: Texto
    frase: Texto


class MaterialImpresso(Esquema):
    """Só do mestre: o que o material impresso tem além de aventura, monstros e NPCs."""

    regras_do_mestre: str
    """`docs/regras-do-mestre.md`, em Markdown."""
    cartas: list[CartaDoJuramento] = []
    """Sem a ordem certa: são recortadas e entregues aos jogadores."""
    sussurros: list[str] = []
    folha_de_controle: str = ""
    """`docs/folha-de-controle.md`: os campos da folha de controle que são desta aventura."""
    mapa_mestre: str | None = None
    """SVG com os segredos."""
    mapa_jogadores: str | None = None
    iniciativas: dict[Id, int] = {}
    """Id do monstro -> bônus de iniciativa, o mesmo que o combate usa."""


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


class ImagemSemArquivo(Esquema):
    """Imagem registrada cujo arquivo não está no disco: envie o arquivo de novo."""

    id: str
    titulo: str


class ResumoBackup(Esquema):
    """O que foi restaurado."""

    registros: int
    arquivos: int
    imagens_sem_arquivo: list[ImagemSemArquivo] = []
